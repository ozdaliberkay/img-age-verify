"""Orchestration service that runs all registered detectors on an uploaded image."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from detectors import (
    AgeEstimationDetector,
    AICNNDetector,
    AISecondaryDetector,
    BaseDetector,
    DetectorResult,
    DetectorStatus,
    MetadataAIDetector,
    ModelManager,
    OpenCVForgeryDetector,
    PersonCountDetector,
    VerdictLevel,
)
from services.image_validator import ImageInfo


class ImageAnalysisService:
    """Runs active and planned detectors and aggregates results for the API/UI."""

    def __init__(self, detectors: Optional[List[BaseDetector]] = None) -> None:
        if detectors is not None:
            self._detectors = detectors
        else:
            model_manager = ModelManager()
            self._detectors = [
                MetadataAIDetector(),
                AICNNDetector(model_manager=model_manager),
                AISecondaryDetector(model_manager=model_manager),
                OpenCVForgeryDetector(),
                PersonCountDetector(model_manager=model_manager),
                AgeEstimationDetector(model_manager=model_manager),
            ]

    @property
    def detectors(self) -> List[BaseDetector]:
        return list(self._detectors)

    def register_detector(self, detector: BaseDetector) -> None:
        """Register an additional detector without modifying existing pipeline code."""
        self._detectors.append(detector)

    def analyze_image(self, image_bytes: bytes, image_info: ImageInfo) -> Dict[str, Any]:
        """Execute enabled detectors and return structured analysis payload."""
        context: Dict[str, Any] = {"image_info": image_info.to_dict()}
        results: List[DetectorResult] = []

        for detector in self._detectors:
            if not detector.enabled:
                continue
            try:
                result = detector.analyze(image_bytes, context=context)
            except Exception as exc:
                result = DetectorResult(
                    detector_id=detector.detector_id,
                    name=detector.name,
                    category=detector.category,
                    version_target=detector.version_target,
                    status=DetectorStatus.ERROR,
                    verdict=VerdictLevel.UNAVAILABLE,
                    summary=f"Modül çalıştırılırken beklenmeyen hata oluştu: {exc}",
                )
            # Share person detections with downstream modules (e.g. US-6 age estimation).
            if (
                result.detector_id == "person_count_detector"
                and result.status == DetectorStatus.COMPLETED
            ):
                context["person_count"] = result.details.get("person_count", 0)
                context["person_detections"] = result.details.get("detections", [])
            results.append(result)

        overall = self._build_overall_summary(results)

        return {
            "image": image_info.to_dict(),
            "overall": overall,
            "results": [r.to_dict() for r in results],
        }

    @staticmethod
    def _build_overall_summary(results: List[DetectorResult]) -> Dict[str, Any]:
        active_results = [r for r in results if r.status == DetectorStatus.COMPLETED]
        planned_count = sum(1 for r in results if r.status == DetectorStatus.PLANNED)

        if any(r.verdict == VerdictLevel.AI_DETECTED for r in active_results):
            verdict = VerdictLevel.AI_DETECTED.value
            label = "AI Üretimi İzi Tespit Edildi"
            description = "Aktif v0.1 metadata taraması, görselde yapay zeka üretimine işaret eden etiket/parametreler buldu."
        elif any(r.verdict == VerdictLevel.SUSPICIOUS for r in active_results):
            verdict = VerdictLevel.SUSPICIOUS.value
            label = "Şüpheli Bulgular Var"
            description = "Metadata içinde kısmi üretim izleri bulundu. Derin AI ve OpenCV doğrulamaları v0.2 ile eklenecektir."
        else:
            verdict = VerdictLevel.CLEAN.value
            label = "Metadata Açısından Temiz"
            description = "v0.1 metadata taramasında doğrudan AI izi bulunmadı. Görsel piksel/frekans analizi v0.2 ile aktif olacaktır."

        return {
            "verdict": verdict,
            "label": label,
            "description": description,
            "active_detector_count": len(active_results),
            "planned_detector_count": planned_count,
        }
