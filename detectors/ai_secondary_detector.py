"""v0.2+ placeholder: Secondary AI forgery detector (e.g., Frequency/FFT + ViT approach)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.model_manager import ModelManager


class AISecondaryDetector(BaseDetector):
    """Second independent AI approach for forgery detection (scheduled for v0.2)."""

    detector_id = "ai_secondary_detector"
    name = "İkincil AI Yaklaşımı (Frekans / Transformer)"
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
            summary="Bu modül v0.2 sürümünde aktif edilecektir (CNN dışındaki ikinci AI/spektral yaklaşım).",
            findings=[
                "İki farklı AI yaklaşımının skorları birleştirilerek daha yüksek doğruluk hedeflenecektir."
            ],
            details={"model_cached": self.model_manager.is_loaded("ai_secondary_model")},
        )
