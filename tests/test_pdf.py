import pytest

from app.pdf_library import PdfError, _split_chunks, build_context, extract_text


def test_split_chunks():
    text = "a" * 3000
    chunks = _split_chunks(text, size=1000, overlap=100)
    assert len(chunks) >= 3
    assert all(len(chunk) <= 1000 for chunk in chunks)


def test_build_context_prefers_query():
    pdfs = [
        {
            "title": "Price Action",
            "category": "Price Action",
            "text_content": "support resistance tendance " * 50
            + "gestion du risque " * 10,
        },
        {
            "title": "Psychologie",
            "category": "Psychologie",
            "text_content": "discipline emotion patience " * 50,
        },
    ]
    context = build_context("support resistance", pdfs, max_chars=800)
    assert "Price Action" in context
    assert len(context) <= 900


def test_build_context_empty():
    assert build_context("test", [], max_chars=1000) == ""


def test_extract_text_invalid_file(tmp_path):
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"not a pdf")
    with pytest.raises(PdfError):
        extract_text(str(path))
