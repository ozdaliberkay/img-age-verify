"""Unit tests for image validation and basic metadata extraction."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from services.image_validator import (
    ImageValidationError,
    validate_and_extract_image_info,
)


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (64, 48)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=(40, 120, 200))
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_valid_png_and_gif():
    png_bytes = _make_image_bytes("PNG", (120, 80))
    info = validate_and_extract_image_info("sample.png", png_bytes)
    assert info.image_format == "PNG"
    assert info.width == 120
    assert info.height == 80
    assert info.mode == "RGB"

    gif_bytes = _make_image_bytes("GIF", (50, 50))
    gif_info = validate_and_extract_image_info("anim.gif", gif_bytes)
    assert gif_info.image_format == "GIF"


def test_invalid_extension_rejected():
    with pytest.raises(ImageValidationError, match="Geçersiz dosya uzantısı"):
        validate_and_extract_image_info("script.exe", b"dummy")


def test_missing_extension_rejected():
    with pytest.raises(ImageValidationError, match="uzantısı bulunamadı"):
        validate_and_extract_image_info("noextension", b"dummy")


def test_empty_file_rejected():
    with pytest.raises(ImageValidationError, match="boş"):
        validate_and_extract_image_info("empty.png", b"")


def test_corrupted_bytes_rejected():
    with pytest.raises(ImageValidationError, match="bozuk"):
        validate_and_extract_image_info("broken.jpg", b"not-a-real-jpeg-file")
