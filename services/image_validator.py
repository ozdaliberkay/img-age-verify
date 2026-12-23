"""Image validation and basic metadata extraction service."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageOps

from config import Config


class ImageValidationError(ValueError):
    """Raised when an uploaded file fails extension, format, or integrity checks."""


@dataclass
class ImageInfo:
    """Basic validated properties of an uploaded image."""

    filename: str
    image_format: str
    mime_type: str
    file_size_bytes: int
    file_size_human: str
    width: int
    height: int
    mode: str
    is_animated: bool = False
    frame_count: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "filename": self.filename,
            "format": self.image_format,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "file_size_human": self.file_size_human,
            "width": self.width,
            "height": self.height,
            "resolution": f"{self.width} × {self.height}",
            "mode": self.mode,
            "is_animated": self.is_animated,
            "frame_count": self.frame_count,
        }


def format_file_size(num_bytes: int) -> str:
    """Format byte count into a human-readable string."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def _clean_filename(filename: str) -> str:
    clean_name = (filename or "").strip()
    if not clean_name:
        raise ImageValidationError("Lütfen geçerli bir dosya seçin.")
    if "." not in clean_name:
        raise ImageValidationError(
            "Dosya uzantısı bulunamadı. Desteklenen formatlar: PNG, JPG, JPEG, GIF, WEBP, BMP, TIFF."
        )
    return clean_name


def _require_allowed_extension(filename: str, allowed_ext: set[str] | frozenset[str]) -> None:
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in allowed_ext:
        raise ImageValidationError(
            f"Geçersiz dosya uzantısı (.{ext}). Desteklenen uzantılar: {', '.join(sorted(allowed_ext)).upper()}."
        )


def _verify_structure(file_bytes: bytes) -> None:
    """Reject files that Pillow cannot parse as an image container."""
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.verify()
    # ImportError: ultralytics patches Image.open and may try to import optional HEIF plugins on failure.
    except (OSError, SyntaxError, ImportError) as exc:
        raise ImageValidationError("Dosya bozuk veya geçerli bir görsel formatında değil.") from exc


def _decode_properties(
    file_bytes: bytes, allowed_fmt: set[str] | frozenset[str]
) -> tuple[str, str, int, int, str, bool, int]:
    """Re-open the image, decode pixels, and return extracted properties."""
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.load()
            detected_format = (img.format or "").upper()
            if detected_format not in allowed_fmt:
                raise ImageValidationError(
                    f"Desteklenmeyen görsel formatı ({detected_format or 'Bilinmiyor'})."
                )
            width, height = ImageOps.exif_transpose(img).size
            mode = img.mode
            is_animated = bool(getattr(img, "is_animated", False))
            frame_count = int(getattr(img, "n_frames", 1))
            mime_type = Image.MIME.get(detected_format, "application/octet-stream")
    except ImageValidationError:
        raise
    except (OSError, SyntaxError, ValueError, ImportError) as exc:
        raise ImageValidationError("Görsel içeriği okunamadı; dosya bozuk veya eksik olabilir.") from exc
    return detected_format, mime_type, width, height, mode, is_animated, frame_count


def validate_and_extract_image_info(
    filename: str,
    file_bytes: bytes,
    allowed_extensions: set[str] | frozenset[str] | None = None,
    allowed_formats: set[str] | frozenset[str] | None = None,
) -> ImageInfo:
    """Validate uploaded image bytes and return ImageInfo, or raise ImageValidationError."""
    allowed_ext = allowed_extensions or Config.ALLOWED_EXTENSIONS
    allowed_fmt = allowed_formats or Config.ALLOWED_FORMATS

    clean_name = _clean_filename(filename)
    _require_allowed_extension(clean_name, allowed_ext)

    if not file_bytes:
        raise ImageValidationError("Yüklenen dosya boş.")

    _verify_structure(file_bytes)
    detected_format, mime_type, width, height, mode, is_animated, frame_count = _decode_properties(
        file_bytes, allowed_fmt
    )

    return ImageInfo(
        filename=clean_name,
        image_format=detected_format,
        mime_type=mime_type,
        file_size_bytes=len(file_bytes),
        file_size_human=format_file_size(len(file_bytes)),
        width=width,
        height=height,
        mode=mode,
        is_animated=is_animated,
        frame_count=frame_count,
    )
