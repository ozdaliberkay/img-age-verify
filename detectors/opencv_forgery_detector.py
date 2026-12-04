"""v0.2+ placeholder: OpenCV (ORB / AKAZE) copy-move and region inconsistency detector."""

from __future__ import annotations

from typing import Any, Dict, Optional

from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel


class OpenCVForgeryDetector(BaseDetector):
    """Classical CV forgery detector using ORB/AKAZE keypoint matching (scheduled for v0.2)."""

    detector_id = "opencv_forgery_detector"
    name = "OpenCV (ORB / AKAZE) Kopyala-Yapıştır & Bölge Analizi"
    category = "forensics"
    version_target = "v0.2"
    enabled = True

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            status=DetectorStatus.PLANNED,
            verdict=VerdictLevel.UNAVAILABLE,
            confidence=None,
            summary="Bu modül v0.2 sürümünde aktif edilecektir (ORB/AKAZE anahtar nokta eşleştirme ve bölge tutarsızlığı).",
            findings=[
                "Kopyala-yapıştır (copy-move) manipülasyonları ve lokal gürültü/bölge tutarsızlıkları analiz edilecektir."
            ],
            details={"algorithms": ["ORB", "AKAZE"]},
        )
