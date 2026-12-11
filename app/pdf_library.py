"""PDF lesson library: import, text extraction, search and AI context building."""
from __future__ import annotations

import os
import re
import shutil
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .database import Database
from .security import file_sha256, safe_filename, validate_pdf

DEFAULT_CATEGORIES = [
    "Général",
    "Price Action",
    "Support / Résistance",
    "Trend Following",
    "Breakout / Retest",
    "Supply & Demand",
    "Indicateurs",
    "Gestion du risque",
    "Psychologie",
    "Stratégies",
]


class PdfError(ValueError):
    """Raised when a PDF cannot be read or imported."""


def extract_text(path: str, max_pages: int = 500) -> Tuple[str, int]:
    """Extract text with PyMuPDF when available, otherwise pypdf."""
    errors: List[str] = []
    try:
        import fitz  # type: ignore  # PyMuPDF

        document = fitz.open(path)
        try:
            page_count = min(document.page_count, max_pages)
            chunks: List[str] = []
            for index in range(page_count):
                chunks.append(document.load_page(index).get_text("text") or "")
            return "\n".join(chunks).strip(), document.page_count
        finally:
            document.close()
    except ImportError:
        errors.append("PyMuPDF non disponible")
    except Exception as exc:  # pragma: no cover - depends on the PDF
        errors.append(f"PyMuPDF : {exc}")

    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(path)
        total = len(reader.pages)
        chunks = []
        for index, page in enumerate(reader.pages[:max_pages]):
            try:
                chunks.append(page.extract_text() or "")
            except Exception as exc:  # pragma: no cover
                errors.append(f"page {index + 1} : {exc}")
        text = "\n".join(chunks).strip()
        if not text:
            raise PdfError(
                "Aucun texte exploitable dans ce PDF (document scanné ou protégé ?). "
                "Utilisez un PDF textuel ou convertissez-le avec un OCR."
            )
        return text, total
    except PdfError:
        raise
    except ImportError:
        errors.append("pypdf non disponible")
    except Exception as exc:
        errors.append(f"pypdf : {exc}")

    raise PdfError(
        "Impossible d'extraire le texte du PDF. " + " | ".join(errors)
        + " Installez PyMuPDF ou pypdf."
    )


def import_pdf(
    db: Database,
    source_path: str,
    dest_dir: str,
    title: str = "",
    category: str = "Général",
) -> Dict[str, Any]:
    validate_pdf(source_path)
    os.makedirs(dest_dir, exist_ok=True)

    original = os.path.basename(source_path)
    clean = safe_filename(original)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    destination = os.path.join(dest_dir, f"{stamp}-{clean}")
    counter = 1
    while os.path.exists(destination):
        stem, ext = os.path.splitext(destination)
        destination = f"{stem}-{counter}{ext}"
        counter += 1

    shutil.copy2(source_path, destination)
    try:
        text, pages = extract_text(destination)
        digest = file_sha256(destination)
        clean_title = (title or os.path.splitext(original)[0]).strip()[:180]
        pdf_id = db.add_pdf(
            title=clean_title or "Document sans titre",
            category=(category or "Général").strip()[:80],
            path=destination,
            pages=pages,
            text_content=text[:2_000_000],
            sha256=digest,
        )
        return db.get_pdf(pdf_id) or {}
    except Exception:
        try:
            os.remove(destination)
        except OSError:
            pass
        raise


def delete_pdf(db: Database, pdf_id: int) -> None:
    record = db.get_pdf(pdf_id)
    if record:
        try:
            path = record.get("path")
            if path and os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass
    db.delete_pdf(pdf_id)


def _split_chunks(text: str, size: int = 1400, overlap: int = 200) -> List[str]:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks


def _keywords(query: str) -> List[str]:
    words = re.findall(r"[a-zA-ZÀ-ÿ0-9]{4,}", (query or "").lower())
    stop = {
        "dans", "pour", "avec", "cette", "cela", "quel", "quelle", "quoi", "comment",
        "pourquoi", "est-ce", "sont", "être", "avoir", "plus", "moins", "entre",
        "trade", "trading", "analyse", "stratégie", "strategie",
    }
    return [word for word in words if word not in stop][:12]


def build_context(query: str, pdfs: Iterable[Dict[str, Any]], max_chars: int = 6000) -> str:
    """Select the most relevant PDF excerpts for an AI prompt."""
    query_words = _keywords(query)
    scored: List[Tuple[float, str]] = []

    for pdf in pdfs:
        title = pdf.get("title", "PDF")
        category = pdf.get("category", "Général")
        chunks = _split_chunks(pdf.get("text_content") or "")
        for index, chunk in enumerate(chunks):
            lowered = chunk.lower()
            score = 0.0
            for word in query_words:
                score += lowered.count(word) * 2.0
            if title.lower() and title.lower() in lowered:
                score += 1.0
            if index == 0:
                score += 0.5
            scored.append((score, f"[PDF : {title} | Catégorie : {category}]\n{chunk}"))

    if not scored:
        return ""

    scored.sort(key=lambda item: item[0], reverse=True)
    selected: List[str] = []
    total = 0
    for score, chunk in scored:
        if total >= max_chars:
            break
        if score <= 0 and selected:
            continue
        remaining = max_chars - total
        piece = chunk[:remaining]
        selected.append(piece)
        total += len(piece)
    return "\n\n".join(selected)


def search_pdfs(db: Database, query: str, category: Optional[str] = None) -> List[Dict[str, Any]]:
    return db.list_pdfs(category=category, query=query)


def categories(db: Database) -> List[str]:
    values = list(DEFAULT_CATEGORIES)
    for item in db.pdf_categories():
        if item not in values:
            values.append(item)
    return values
