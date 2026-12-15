"""Shared test helpers (synthetic images, fake image info)."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image

from services.image_validator import ImageInfo


def natural_like_image(size: int = 256, seed: int = 0) -> np.ndarray:
    """Smooth gradients + mild noise: statistically close to a natural photo, no periodic pattern."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    base = 120 + 60 * np.sin(xx / 37.0) * np.cos(yy / 53.0) + 0.2 * xx
    noise = rng.normal(0, 6, (size, size)).astype(np.float32)
    gray = np.clip(base + noise, 0, 255)
    return np.repeat(gray[:, :, None], 3, axis=2).astype(np.uint8)


def with_grid_artifact(rgb: np.ndarray, period: int = 8, amplitude: float = 6.0) -> np.ndarray:
    """Add a generator-like periodic fingerprint (checkerboard from transposed convolutions)."""
    yy, xx = np.indices(rgb.shape[:2])
    pattern = amplitude * np.cos(2 * np.pi * xx / period) * np.cos(2 * np.pi * yy / period)
    return np.clip(rgb.astype(np.float32) + pattern[..., None], 0, 255).astype(np.uint8)


def encode(rgb: np.ndarray, fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format=fmt)
    return buf.getvalue()


def image_info(fmt: str = "PNG", width: int = 64, height: int = 64) -> ImageInfo:
    return ImageInfo(
        filename=f"test.{fmt.lower()}",
        image_format=fmt,
        mime_type=f"image/{fmt.lower()}",
        file_size_bytes=100,
        file_size_human="100 B",
        width=width,
        height=height,
        mode="RGB",
    )
