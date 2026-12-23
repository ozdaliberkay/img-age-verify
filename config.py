"""Application configuration for the modular image verification platform."""

from __future__ import annotations

import os
from typing import ClassVar

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    return default if raw is None or raw == "" else float(raw)


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return default if raw is None or raw == "" else int(raw)


class Config:
    """Base configuration. Every tunable value lives here (no magic numbers inside detectors)."""

    APP_NAME = "Görsel Doğrulama & Analiz Platformu"
    APP_VERSION = "0.2.1"
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size

    ALLOWED_EXTENSIONS: ClassVar[frozenset[str]] = frozenset(
        {"png", "jpg", "jpeg", "gif", "webp", "bmp", "tiff"}
    )
    ALLOWED_FORMATS: ClassVar[frozenset[str]] = frozenset({"PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF"})

    # Folder for downloaded / trained model weights (git-ignored).
    MODEL_DIR = os.environ.get("MODEL_DIR", os.path.join(BASE_DIR, "models"))

    # US-5: Person count detection (YOLO)
    PERSON_DETECT_MODEL = os.environ.get("PERSON_DETECT_MODEL", "yolov8n.pt")
    PERSON_DETECT_CONF = _env_float("PERSON_DETECT_CONF", 0.25)
    PERSON_DETECT_IOU = _env_float("PERSON_DETECT_IOU", 0.45)

    # US-3: AI-generated image detection (CNN + LSTM trained with scripts/train_ai_detectors.py)
    AI_CNN_WEIGHTS = os.environ.get("AI_CNN_WEIGHTS", os.path.join(MODEL_DIR, "ai_cnn.pt"))
    AI_LSTM_WEIGHTS = os.environ.get("AI_LSTM_WEIGHTS", os.path.join(MODEL_DIR, "ai_lstm.pt"))
    AI_THRESHOLD_DETECTED = _env_float("AI_THRESHOLD_DETECTED", 0.70)
    AI_THRESHOLD_SUSPICIOUS = _env_float("AI_THRESHOLD_SUSPICIOUS", 0.50)

    # US-6: Face detection + age estimation (OpenCV DNN, downloaded on first use)
    FACE_DETECT_CONF = _env_float("FACE_DETECT_CONF", 0.60)
    AGE_MODEL_AUTO_DOWNLOAD = os.environ.get("AGE_MODEL_AUTO_DOWNLOAD", "1") == "1"

    # US-2: Classical copy-move forgery detection (SIFT / ORB / AKAZE + RANSAC)
    FORGERY_ALGORITHMS = tuple(
        a.strip().upper() for a in os.environ.get("FORGERY_ALGORITHMS", "SIFT,ORB,AKAZE").split(",") if a.strip()
    )
    FORGERY_MAX_SIDE = _env_int("FORGERY_MAX_SIDE", 1024)  # analysis resolution (longest side)
    FORGERY_MAX_KEYPOINTS = _env_int("FORGERY_MAX_KEYPOINTS", 4000)
    FORGERY_RATIO = _env_float("FORGERY_RATIO", 0.6)  # Lowe 2NN ratio test
    FORGERY_MIN_SHIFT = _env_float("FORGERY_MIN_SHIFT", 20.0)  # px; closer pairs are just neighbours
    FORGERY_MIN_INLIERS = _env_int("FORGERY_MIN_INLIERS", 10)  # pairs needed for one copy region
    FORGERY_MAX_CLUSTERS = _env_int("FORGERY_MAX_CLUSTERS", 3)
    FORGERY_RANSAC_THRESHOLD = _env_float("FORGERY_RANSAC_THRESHOLD", 4.0)  # px reprojection error
    FORGERY_AKAZE_THRESHOLD = _env_float("FORGERY_AKAZE_THRESHOLD", 0.0001)
    # Source/copy direction from the paste seam (see estimate_copy_direction)
    FORGERY_SEAM_TOLERANCE = _env_float("FORGERY_SEAM_TOLERANCE", 10.0)  # gray levels; "same pixel" after warp
    FORGERY_SEAM_RATIO = _env_float("FORGERY_SEAM_RATIO", 1.15)  # stronger seam must be this much larger

    # Weights of each authenticity vote in the final verdict (VerdictEngine).
    VERDICT_WEIGHTS: ClassVar[dict[str, float]] = {
        "ai_cnn_detector": 0.35,
        "ai_secondary_detector": 0.30,
        "frequency_ai_detector": 0.15,
        "opencv_forgery_detector": 0.20,
    }
