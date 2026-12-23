"""US-3 white-box tests: model-free FFT spectrum detector."""

from __future__ import annotations

import numpy as np

from detectors import DetectorStatus, FrequencyAIDetector
from detectors.frequency_detector import (
    combine_features,
    count_periodic_peaks,
    log_spectrum,
)
from tests.helpers import encode, natural_like_image, with_grid_artifact


def test_natural_image_gets_low_score():
    result = FrequencyAIDetector().analyze(encode(natural_like_image(512)))
    assert result.status == DetectorStatus.COMPLETED
    assert result.score < 0.5
    assert result.details["spectrum_image"].startswith("data:image/png;base64,")


def test_periodic_generator_fingerprint_produces_spectral_peaks():
    clean = natural_like_image(512)
    fake = with_grid_artifact(clean, period=4, amplitude=8)
    clean_peaks, _ = count_periodic_peaks(log_spectrum(clean[:, :, 0].astype(np.float32)), ignore_jpeg_grid=False)
    fake_peaks, _ = count_periodic_peaks(log_spectrum(fake[:, :, 0].astype(np.float32)), ignore_jpeg_grid=False)
    assert fake_peaks > clean_peaks

    det = FrequencyAIDetector()
    assert det.analyze(encode(fake)).score > det.analyze(encode(clean)).score


def test_jpeg_block_grid_is_ignored_for_jpeg_files():
    # A period-8 pattern coincides with JPEG's 8x8 block harmonics and must not be counted for JPEGs.
    img = with_grid_artifact(natural_like_image(512), period=8, amplitude=8)
    spec = log_spectrum(img[:, :, 0].astype(np.float32))
    as_png, _ = count_periodic_peaks(spec, ignore_jpeg_grid=False)
    as_jpeg, _ = count_periodic_peaks(spec, ignore_jpeg_grid=True)
    assert as_jpeg < as_png


def test_too_small_image_returns_error():
    result = FrequencyAIDetector().analyze(encode(natural_like_image(32)))
    assert result.status == DetectorStatus.ERROR
    assert "küçük" in result.summary


def test_combine_features_is_monotonic():
    assert combine_features(0, 0.0) < combine_features(10, 0.0) < combine_features(20, 1.5)
    assert 0.0 < combine_features(0, 0.0) < 0.2
