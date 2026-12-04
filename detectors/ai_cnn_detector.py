"""v0.2+ placeholder: Deep learning (CNN) AI-generated image detector."""

from __future__ import annotations

from typing import Any, Dict, Optional

from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.model_manager import ModelManager


class AICNNDetector(BaseDetector):
    """CNN-based AI forgery detector (scheduled for v0.2)."""

    detector_id = "ai_cnn_detector"
    name = "Derin Öğrenme (CNN) Sahtecilik Tespiti"
    category = "ai_detection"
    version_target = "v0.2"
    enabled = True

    def __init__(self, model_manager: Optional[ModelManager] = None) -> None:
        self.model_manager = model_manager or ModelManager()

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            status=DetectorStatus.PLANNED,
            verdict=VerdictLevel.UNAVAILABLE,
            confidence=None,
            summary="Bu modül v0.2 sürümünde aktif edilecektir (Singleton ModelManager ile CNN tabanlı analiz).",
            findings=[
                "Ağır CNN modeli ilk çağrıda ModelManager üzerinden tek seferlik yüklenecek ve önbelleklenecektir."
            ],
            details={"model_cached": self.model_manager.is_loaded("ai_cnn_model")},
        )
