"""Application configuration for the modular image verification platform."""

from __future__ import annotations

import os


class Config:
    """Base configuration."""

    APP_NAME = "Görsel Doğrulama & Analiz Platformu"
    APP_VERSION = "0.1.0"
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size

    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "bmp", "tiff"}
    ALLOWED_FORMATS = {"PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF"}

    # US-5: Person count detection (YOLO)
    PERSON_DETECT_MODEL = os.environ.get("PERSON_DETECT_MODEL", "yolov8n.pt")
    PERSON_DETECT_CONF = float(os.environ.get("PERSON_DETECT_CONF", "0.25"))
    PERSON_DETECT_IOU = float(os.environ.get("PERSON_DETECT_IOU", "0.45"))
