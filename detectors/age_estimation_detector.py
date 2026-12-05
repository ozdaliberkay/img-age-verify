"""v0.2+ placeholder: Per-person age estimation (US-6); consumes US-5 person detections when available."""

from __future__ import annotations

from typing import Any, Dict, Optional

from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.model_manager import ModelManager


class AgeEstimationDetector(BaseDetector):
    """Estimates age per detected person (scheduled for v0.2+ / US-6)."""

    detector_id = "age_estimation_detector"
    name = "Kişi Bazlı Yaş Tahmini"
    category = "face_age"
    version_target = "v0.2"
    enabled = True

    def __init__(self, model_manager: Optional[ModelManager] = None) -> None:
        self.model_manager = model_manager or ModelManager()

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        context = context or {}
        upstream_count = context.get("person_count")
        upstream_detections = context.get("person_detections") or []

        findings = [
            "US-5 kişi tespiti çıktısındaki bounding box'lar üzerinden her kişi için yaş tahmini üretilecektir."
        ]
        if upstream_count is not None:
            findings.append(f"Upstream kişi sayısı (US-5): {upstream_count}")

        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            status=DetectorStatus.PLANNED,
            verdict=VerdictLevel.UNAVAILABLE,
            confidence=None,
            summary="Bu modül v0.2+ sürümünde aktif edilecektir (her tespit edilen kişi için yaş tahmini).",
            findings=findings,
            details={
                "detected_people": upstream_count,
                "upstream_detections": upstream_detections,
                "ages": [],
            },
        )
