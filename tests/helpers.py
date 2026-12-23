"""Shared test helpers (synthetic images, fake image info)."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image

from services.image_validator import ImageInfo


def natural_like_image(size: int = 256, seed: int = 0) -> np.ndarray:
    """Smooth gradients + mild noise: statistically close to a natural photo, no periodic pattern."""
    rng = np.random.default_rng(seed)
    grid = np.mgrid[0:size, 0:size]
    yy = grid[0].astype(np.float32)
    xx = grid[1].astype(np.float32)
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


# --------------------------------------------------------------------------- US-2 (copy-move) helpers
def textured_image(size: int = 512, seed: int = 0) -> np.ndarray:
    """Photo-like RGB image with multi-scale texture and random shapes (rich in keypoints, no repetition)."""
    import cv2

    rng = np.random.default_rng(seed)
    gray = np.zeros((size, size), np.float32)
    for sigma in (2, 6, 16, 40):
        noise = rng.normal(0, 1, (size, size)).astype(np.float32)
        gray += cv2.GaussianBlur(noise, (0, 0), sigma) * sigma * 6
    gray = (gray - gray.min()) / (gray.max() - gray.min()) * 200 + 25
    img = np.repeat(gray[..., None], 3, axis=2).astype(np.uint8).copy()
    for _ in range(25):
        colour = tuple(int(v) for v in rng.integers(0, 255, 3))
        x, y = (int(v) for v in rng.integers(0, size, 2))
        r = int(rng.integers(5, 30))
        if rng.random() < 0.5:
            cv2.circle(img, (x, y), r, colour, -1)
        else:
            cv2.rectangle(img, (x, y), (x + r, y + r // 2 + 3), colour, -1)
    return img


def paste_copy(rgb: np.ndarray, src_xy=(80, 60), dst_xy=(320, 300), size: int = 110) -> np.ndarray:
    """Copy-move forgery: copy a size x size block from src_xy (x, y) and paste it at dst_xy."""
    out = rgb.copy()
    (sx, sy), (dx, dy) = src_xy, dst_xy
    out[dy : dy + size, dx : dx + size] = rgb[sy : sy + size, sx : sx + size]
    return out


def paste_rotated_copy(
    rgb: np.ndarray, src_xy=(80, 60), dst_xy=(300, 300), size: int = 120, angle: float = 30.0
) -> np.ndarray:
    """Copy-move with rotation: a round patch is rotated by ``angle`` degrees before pasting."""
    import cv2

    out = rgb.copy()
    (sx, sy), (dx, dy) = src_xy, dst_xy
    patch = rgb[sy : sy + size, sx : sx + size]
    matrix = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 1.0)
    rotated = cv2.warpAffine(patch, matrix, (size, size), borderMode=cv2.BORDER_REFLECT)
    mask = np.zeros((size, size), np.uint8)
    cv2.circle(mask, (size // 2, size // 2), size // 2 - 8, 255, -1)
    region = out[dy : dy + size, dx : dx + size]
    region[mask > 0] = rotated[mask > 0]
    return out


def encode_jpeg(rgb: np.ndarray, quality: int = 90) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=quality)
    return buf.getvalue()
