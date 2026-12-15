"""US-3 / Approach 3 (model-free): Fourier spectrum analysis for generator artifacts.

Generative models (GAN / diffusion decoders) upsample feature maps with transposed convolutions
or interpolation. That leaves two measurable traces in the 2-D Fourier spectrum:

1. **Periodic peaks** - isolated bright points on a regular grid (upsampling checkerboard).
2. **Abnormal high-frequency tail** - natural photos follow a ~1/f^a power law; generated
   images deviate from it at the highest frequencies.

JPEG's 8x8 block grid also creates peaks (at multiples of N/8); those positions are ignored for
JPEG files so ordinary camera photos are not flagged. The result is a heuristic and therefore has
the lowest weight in the final verdict.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import numpy as np

from detectors.base import BaseDetector, DetectorResult, DetectorStatus
from detectors.image_utils import (
    ImageDecodeError,
    array_to_png_data_url,
    decode_rgb,
    to_gray,
)
from detectors.torch_classifier_detector import score_to_verdict

ANALYSIS_SIZE = 512  # square FFT window (pixels)
PEAK_SIGMA = 6.0  # robust z-score above which a spectral point counts as a peak
LOW_FREQ_RADIUS = 0.08  # fraction of Nyquist ignored around DC (image content lives there)


def _square_crop(gray: np.ndarray, size: int) -> np.ndarray:
    """Centre crop of size x size pixels at native resolution."""
    h, w = gray.shape
    top, left = (h - size) // 2, (w - size) // 2
    return gray[top : top + size, left : left + size].astype(np.float32)


def log_spectrum(gray: np.ndarray) -> np.ndarray:
    """Centred log-magnitude spectrum of a Hann-windowed, mean-removed image."""
    n = gray.shape[0]
    window = np.outer(np.hanning(n), np.hanning(n)).astype(np.float32)
    spectrum = np.fft.fftshift(np.fft.fft2((gray - gray.mean()) * window))
    return np.log1p(np.abs(spectrum)).astype(np.float32)


def radial_profile(spec: np.ndarray) -> np.ndarray:
    """Azimuthally averaged spectrum (index = radius in frequency bins)."""
    n = spec.shape[0]
    yy, xx = np.indices(spec.shape)
    r = np.hypot(yy - n // 2, xx - n // 2).astype(np.int32)
    sums = np.bincount(r.ravel(), weights=spec.ravel())
    counts = np.maximum(np.bincount(r.ravel()), 1)
    return (sums / counts)[: n // 2]


def _jpeg_grid_mask(n: int) -> np.ndarray:
    """True on rows/columns that align with JPEG 8x8 block harmonics (multiples of n/8, +-1 bin)."""
    centre = n // 2
    mask_1d = np.zeros(n, dtype=bool)
    step = n // 8
    for k in range(-4, 5):
        for d in (-1, 0, 1):
            idx = centre + k * step + d
            if 0 <= idx < n:
                mask_1d[idx] = True
    return mask_1d[:, None] | mask_1d[None, :]


def count_periodic_peaks(spec: np.ndarray, ignore_jpeg_grid: bool) -> Tuple[int, float]:
    """Count isolated spectral peaks outside the low-frequency disk. Returns (count, strongest z)."""
    import cv2

    n = spec.shape[0]
    background = cv2.medianBlur(spec.astype(np.float32), 5)
    residual = spec - background
    mad = float(np.median(np.abs(residual - np.median(residual)))) or 1e-6
    z = residual / (1.4826 * mad)

    yy, xx = np.indices(spec.shape)
    radius = np.hypot(yy - n // 2, xx - n // 2) / (n / 2)
    valid = radius > LOW_FREQ_RADIUS
    # Spectrum is symmetric; also ignore the central cross (image border effects).
    valid &= np.abs(yy - n // 2) > 2
    valid &= np.abs(xx - n // 2) > 2
    if ignore_jpeg_grid:
        valid &= ~_jpeg_grid_mask(n)

    peaks = (z > PEAK_SIGMA) & valid
    strongest = float(z[valid].max()) if valid.any() else 0.0
    return int(peaks.sum() // 2), strongest  # //2: each peak has a symmetric twin


def high_freq_tail_deviation(profile: np.ndarray) -> Tuple[float, float]:
    """Fit log-power vs log-frequency on the mid band and measure the tail residual.

    Returns (slope, tail_residual). Positive residual = excess high-frequency energy (grid artifacts),
    strongly negative = unnaturally smooth (typical of diffusion decoders / heavy denoising).
    """
    n = len(profile)
    freqs = np.arange(n, dtype=np.float64)
    mid = slice(max(2, n // 10), n // 2)
    tail = slice(int(n * 0.75), n)
    x_mid = np.log(freqs[mid])
    slope, intercept = np.polyfit(x_mid, profile[mid], 1)
    predicted_tail = slope * np.log(freqs[tail]) + intercept
    residual = float(np.mean(profile[tail] - predicted_tail))
    return float(slope), residual


def combine_features(peak_count: int, tail_residual: float) -> float:
    """Heuristic logistic combination of the two spectral features into P(AI)."""
    peak_term = min(peak_count, 20) / 4.0  # 0 .. 5
    # Only deviation beyond the natural spread of real photos (~0.5) counts, in either direction.
    tail_term = max(0.0, abs(tail_residual) - 0.5) / 0.5
    logit = -2.0 + 0.9 * peak_term + 1.0 * tail_term
    return float(1.0 / (1.0 + np.exp(-logit)))


class FrequencyAIDetector(BaseDetector):
    """FFT-based, training-free detector of generator upsampling artifacts."""

    detector_id = "frequency_ai_detector"
    name = "Frekans Spektrumu (FFT) Analizi"
    category = "ai_detection"
    version_target = "v0.2"
    enabled = True

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        context = context or {}
        try:
            rgb = decode_rgb(image_bytes)
        except ImageDecodeError as exc:
            return self.error_result(str(exc))

        if min(rgb.shape[:2]) < 64:
            return self.error_result("Frekans analizi için görsel çok küçük (en az 64×64 piksel gerekir).")

        # Native-resolution crop: resampling would wash out the periodic artifacts we look for.
        size = min(ANALYSIS_SIZE, min(rgb.shape[:2]))
        size -= size % 8
        gray = _square_crop(to_gray(rgb), size)
        spec = log_spectrum(gray)

        is_jpeg = (context.get("image_info") or {}).get("format") == "JPEG"
        peak_count, strongest = count_periodic_peaks(spec, ignore_jpeg_grid=is_jpeg)
        slope, tail_residual = high_freq_tail_deviation(radial_profile(spec))
        score = combine_features(peak_count, tail_residual)
        verdict = score_to_verdict(score)

        findings = [
            f"Periyodik spektral tepe sayısı: {peak_count} (en güçlü z={strongest:.1f})",
            f"Güç yasası eğimi: {slope:.2f} · yüksek frekans sapması: {tail_residual:+.2f}",
            f"Sezgisel AI olasılığı: %{score * 100:.1f}",
        ]
        if is_jpeg:
            findings.append("JPEG 8×8 blok ızgarasının harmonikleri analiz dışında bırakıldı.")

        return self.make_result(
            status=DetectorStatus.COMPLETED,
            verdict=verdict,
            confidence=round(abs(score - 0.5) * 2, 4),
            score=round(score, 4),
            summary=self._summary(peak_count, tail_residual),
            findings=findings,
            details={
                "algorithm": "2D FFT + radyal güç spektrumu",
                "ai_probability": round(score, 4),
                "peak_count": peak_count,
                "strongest_peak_z": round(strongest, 2),
                "power_law_slope": round(slope, 3),
                "tail_residual": round(tail_residual, 3),
                "analysis_size": size,
                "spectrum_image": array_to_png_data_url(self._render_spectrum(spec)),
            },
        )

    @staticmethod
    def _summary(peak_count: int, tail_residual: float) -> str:
        notes = []
        if peak_count >= 5:
            notes.append("spektrumda düzenli tekrar eden tepeler (yukarı örnekleme izi)")
        if abs(tail_residual) >= 1.0:  # same level where the score starts to rise noticeably
            notes.append("yüksek frekanslarda doğal fotoğraflardan sapma")
        if not notes:
            return "Frekans spektrumu doğal fotoğraf istatistikleriyle uyumlu."
        return "Bulunan izler: " + "; ".join(notes) + "."

    @staticmethod
    def _render_spectrum(spec: np.ndarray) -> np.ndarray:
        """Colour-mapped spectrum (256 px) for display in the UI."""
        import cv2

        lo, hi = np.percentile(spec, [1, 99.8])
        norm = np.clip((spec - lo) / max(hi - lo, 1e-6), 0, 1)
        img = (norm * 255).astype(np.uint8)
        img = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)
        return cv2.applyColorMap(img, cv2.COLORMAP_INFERNO)[:, :, ::-1].copy()
