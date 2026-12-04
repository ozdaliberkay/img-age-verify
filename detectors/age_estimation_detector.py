"""v0.2+ placeholder: Person detection/counting and per-person age estimation."""

from __future__ import annotations

from typing import Any, Dict, Optional

from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.model_manager import ModelManager


class AgeEstimationDetector(BaseDetector):
    """Detects number of people in the image and estimates age per person (scheduled for v0.2+)."""

    detector_id = "age_estimation_detector"
    name = "Kişi Sayımı & Yaş Tahmini"
    category = "face_age"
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
            summary="Bu modül v0.2+ sürümünde aktif edilecektir (görseldeki kişi sayısı ve her kişi için yaş tahmini).",
            findings=[
                "Yüz/kişi tespiti sonrası her tespit edilen kişi için ayrı yaş aralığı/tahmini üretilecektir."
            ],
            details={"detected_people": None, "ages": []},
        )
