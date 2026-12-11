import os

import pytest

from app.security import (
    SecurityError,
    assert_https_url,
    is_https_url,
    redact_secret,
    safe_filename,
    validate_image,
    validate_pdf,
)


def test_valid_png(tmp_path):
    path = tmp_path / "chart.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 100)
    assert validate_image(str(path)) == "image/png"


def test_valid_jpeg(tmp_path):
    path = tmp_path / "chart.jpg"
    path.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 100)
    assert validate_image(str(path)) == "image/jpeg"


def test_invalid_image(tmp_path):
    path = tmp_path / "bad.png"
    path.write_bytes(b"not an image")
    with pytest.raises(SecurityError):
        validate_image(str(path))


def test_empty_image(tmp_path):
    path = tmp_path / "empty.png"
    path.write_bytes(b"")
    with pytest.raises(SecurityError):
        validate_image(str(path))


def test_pdf_validation(tmp_path):
    good = tmp_path / "lesson.pdf"
    good.write_bytes(b"%PDF-1.7\n" + b"0" * 100)
    validate_pdf(str(good))

    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"hello")
    with pytest.raises(SecurityError):
        validate_pdf(str(bad))


def test_https_enforcement():
    assert is_https_url("https://api.openai.com/v1")
    assert not is_https_url("http://api.openai.com/v1")
    assert assert_https_url("https://example.com/api/") == "https://example.com/api"
    with pytest.raises(SecurityError):
        assert_https_url("http://example.com/api")
    assert assert_https_url("http://127.0.0.1:8000", allow_localhost=True)


def test_safe_filename_blocks_traversal():
    name = safe_filename("../../etc/passwd")
    assert "/" not in name
    assert ".." not in name


def test_redact_secret():
    assert redact_secret("") == "(non défini)"
    value = redact_secret("sk-abcdefghijklmnop")
    assert "abcdefghijkl" not in value
    assert value.startswith("sk-a") and value.endswith("mnop")
