"""Shared image helpers used by every pixel-based detector (single place for decoding logic)."""

from __future__ import annotations

import base64
import io
from typing import Tuple

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


class ImageDecodeError(ValueError):
    """Raised when image bytes cannot be decoded into pixels."""


def decode_rgb(image_bytes: bytes) -> np.ndarray:
    """Decode raw bytes into an RGB uint8 array of shape (H, W, 3). Animated images use the first frame."""
    if not image_bytes:
        raise ImageDecodeError("Görüntü verisi boş veya okunamadı.")
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.seek(0)
            img.load()
            # Browsers display photos according to the EXIF orientation; analyse the same upright pixels
            # so faces are not fed sideways to the models and boxes line up with the preview.
            rgb = ImageOps.exif_transpose(img).convert("RGB")
    # ImportError: ultralytics patches Image.open and may try to import optional HEIF plugins on failure.
    except (UnidentifiedImageError, OSError, SyntaxError, EOFError, ImportError) as exc:
        raise ImageDecodeError("Görüntü okunamadı; dosya bozuk veya geçersiz formatta.") from exc
    if rgb.width <= 0 or rgb.height <= 0:
        raise ImageDecodeError("Görüntü boyutları geçersiz.")
    return np.asarray(rgb, dtype=np.uint8)


def rgb_to_bgr(rgb: np.ndarray) -> np.ndarray:
    """Convert RGB array to OpenCV's BGR channel order."""
    return np.ascontiguousarray(rgb[:, :, ::-1])


def to_gray(rgb: np.ndarray) -> np.ndarray:
    """Luma (ITU-R BT.601) as float32 in range 0-255."""
    rgb_f = rgb.astype(np.float32)
    return 0.299 * rgb_f[:, :, 0] + 0.587 * rgb_f[:, :, 1] + 0.114 * rgb_f[:, :, 2]


def resize_max_side(rgb: np.ndarray, max_side: int) -> Tuple[np.ndarray, float]:
    """Downscale so the longest side is at most max_side. Returns (image, scale)."""
    h, w = rgb.shape[:2]
    longest = max(h, w)
    if longest <= max_side:
        return rgb, 1.0
    scale = max_side / float(longest)
    new_size = (max(1, round(w * scale)), max(1, round(h * scale)))
    resized = Image.fromarray(rgb).resize(new_size, Image.Resampling.LANCZOS)
    return np.asarray(resized), scale


def array_to_png_data_url(array: np.ndarray) -> str:
    """Encode a uint8 grayscale/RGB array as a PNG data URL for the UI."""
    buf = io.BytesIO()
    Image.fromarray(array).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
