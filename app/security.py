"""Security helpers: file validation, safe file names and HTTPS checks."""
from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from typing import Optional
from urllib.parse import urlparse

MAX_IMAGE_BYTES = 12 * 1024 * 1024
MAX_PDF_BYTES = 30 * 1024 * 1024
ALLOWED_IMAGE_MAGIC = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (b"RIFF",),
}


class SecurityError(ValueError):
    """Raised when an uploaded file or URL fails validation."""


def safe_filename(name: str, max_length: int = 120) -> str:
    base = os.path.basename(name or "fichier")
    base = unicodedata.normalize("NFKD", base)
    base = re.sub(r"[^\w.\- ]+", "_", base, flags=re.UNICODE)
    base = base.strip().replace(" ", "_")
    if not base or base in {".", ".."}:
        base = "fichier"
    stem, ext = os.path.splitext(base)
    stem = stem[: max(1, max_length - len(ext))]
    return stem + ext.lower()


def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def detect_image_mime(path: str) -> str:
    size = os.path.getsize(path)
    if size <= 0:
        raise SecurityError("Le fichier image est vide.")
    if size > MAX_IMAGE_BYTES:
        raise SecurityError(
            f"Image trop volumineuse ({size / 1024 / 1024:.1f} Mo). "
            f"Maximum autorisé : {MAX_IMAGE_BYTES // (1024 * 1024)} Mo."
        )
    with open(path, "rb") as handle:
        header = handle.read(16)
    for mime, signatures in ALLOWED_IMAGE_MAGIC.items():
        for signature in signatures:
            if header.startswith(signature):
                if mime == "image/webp" and header[8:12] != b"WEBP":
                    continue
                return mime
    raise SecurityError(
        "Format d'image non pris en charge. Utilisez une capture PNG, JPEG ou WEBP."
    )


def validate_image(path: str) -> str:
    if not path or not os.path.isfile(path):
        raise SecurityError("Aucune image sélectionnée.")
    return detect_image_mime(path)


def validate_pdf(path: str) -> None:
    if not path or not os.path.isfile(path):
        raise SecurityError("Aucun fichier PDF sélectionné.")
    size = os.path.getsize(path)
    if size <= 0:
        raise SecurityError("Le fichier PDF est vide.")
    if size > MAX_PDF_BYTES:
        raise SecurityError(
            f"PDF trop volumineux ({size / 1024 / 1024:.1f} Mo). "
            f"Maximum autorisé : {MAX_PDF_BYTES // (1024 * 1024)} Mo."
        )
    with open(path, "rb") as handle:
        header = handle.read(1024)
    if b"%PDF-" not in header[:1024]:
        raise SecurityError("Le fichier ne semble pas être un PDF valide.")


def is_https_url(url: str) -> bool:
    try:
        parsed = urlparse((url or "").strip())
    except ValueError:
        return False
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.username


def assert_https_url(url: str, allow_localhost: bool = False) -> str:
    normalized = (url or "").strip().rstrip("/")
    if not normalized:
        raise SecurityError("URL vide.")
    if is_https_url(normalized):
        return normalized
    if allow_localhost:
        parsed = urlparse(normalized)
        if parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "10.0.2.2"}:
            return normalized
    raise SecurityError(
        "Seules les URL HTTPS sont autorisées (sauf localhost en développement)."
    )


def redact_secret(value: Optional[str], keep: int = 4) -> str:
    if not value:
        return "(non défini)"
    if len(value) <= keep * 2:
        return "*" * len(value)
    return value[:keep] + "*" * (len(value) - keep * 2) + value[-keep:]


def ensure_within(directory: str, path: str) -> str:
    directory_abs = os.path.abspath(directory)
    path_abs = os.path.abspath(path)
    if os.path.commonpath([directory_abs, path_abs]) != directory_abs:
        raise SecurityError("Chemin de fichier non autorisé.")
    return path_abs
