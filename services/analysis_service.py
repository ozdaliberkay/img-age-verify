"""Orchestration service (business layer) that runs the detector pipeline on an uploaded image."""

from __future__ import annotations

import logging
import time
from typing import Any

from detectors import (
    AgeEstimationDetector,
    AICNNDetector,
    AISecondaryDetector,
    BaseDetector,
    DetectorResult,
    DetectorStatus,
    FrequencyAIDetector,
    MetadataAIDetector,
    ModelManager,
    OpenCVForgeryDetector,
    PersonCountDetector,
    VerdictLevel,
)
from services.image_validator import ImageInfo
from services.verdict_engine import VerdictEngine

LOGGER = logging.getLogger(__name__)


def default_detectors(model_manager: ModelManager | None = None) -> list[BaseDetector]:
    """Default pipeline. Order matters: person detection runs before age estimation."""
    manager = model_manager or ModelManager()
    return [
        MetadataAIDetector(),
        AICNNDetector(model_manager=manager),
        AISecondaryDetector(model_manager=manager),
        FrequencyAIDetector(),
        OpenCVForgeryDetector(),
        PersonCountDetector(model_manager=manager),
        AgeEstimationDetector(model_manager=manager),
    ]


class ImageAnalysisService:
    """Runs every enabled detector, shares context between them and aggregates the results."""

    def __init__(
        self,
        detectors: list[BaseDetector] | None = None,
        verdict_engine: VerdictEngine | None = None,
    ) -> None:
        self._detectors = detectors if detectors is not None else default_detectors()
        self._verdict_engine = verdict_engine or VerdictEngine()

    @property
    def detectors(self) -> list[BaseDetector]:
        return list(self._detectors)

    def register_detector(self, detector: BaseDetector) -> None:
        """Register an additional detector without modifying existing pipeline code (Open/Closed)."""
        self._detectors.append(detector)

    def analyze_image(self, image_bytes: bytes, image_info: ImageInfo) -> dict[str, Any]:
        """Execute enabled detectors and return the structured analysis payload."""
        context: dict[str, Any] = {"image_info": image_info.to_dict()}
        results: list[DetectorResult] = []

        for detector in self._detectors:
            if not detector.enabled:
                continue
            started = time.perf_counter()
            result = self._run_safely(detector, image_bytes, context)
            result.details.setdefault("elapsed_ms", round((time.perf_counter() - started) * 1000, 1))
            detector.publish(result, context)
            results.append(result)

        return {
            "image": image_info.to_dict(),
            "overall": self._build_overall_summary(results),
            "people": self._people_summary(results),
            "results": [r.to_dict() for r in results],
        }

    @staticmethod
    def _run_safely(detector: BaseDetector, image_bytes: bytes, context: dict[str, Any]) -> DetectorResult:
        try:
            return detector.analyze(image_bytes, context=context)
        except Exception as exc:  # pylint: disable=broad-exception-caught  # one faulty module must never break the whole analysis
            LOGGER.exception("Detector %s failed", detector.detector_id)
            return detector.error_result(f"Modül çalıştırılırken beklenmeyen hata oluştu: {exc}")

    @staticmethod
    def _status_count(results: list[DetectorResult], status: DetectorStatus) -> int:
        return sum(1 for result in results if result.status == status)

    def _build_overall_summary(self, results: list[DetectorResult]) -> dict[str, Any]:
        overall = self._verdict_engine.combine(results)
        overall.update(
            {
                "active_detector_count": self._status_count(results, DetectorStatus.COMPLETED),
                "planned_detector_count": self._status_count(results, DetectorStatus.PLANNED),
                "not_ready_detector_count": self._status_count(results, DetectorStatus.NOT_READY),
                "error_detector_count": self._status_count(results, DetectorStatus.ERROR),
            }
        )
        return overall

    @staticmethod
    def _people_summary(results: list[DetectorResult]) -> dict[str, Any]:
        """Merge US-5 and US-6 outputs into one block the UI can draw directly."""
        by_id = {r.detector_id: r for r in results}
        person = by_id.get("person_count_detector")
        age = by_id.get("age_estimation_detector")
        person_ok = person is not None and person.status == DetectorStatus.COMPLETED
        age_ok = age is not None and age.status == DetectorStatus.COMPLETED
        return {
            "person_count": person.details.get("person_count") if person_ok else None,
            "person_boxes": person.details.get("detections", []) if person_ok else [],
            "faces": age.details.get("ages", []) if age_ok else [],
            "minor_count": age.details.get("minor_count") if age_ok else None,
            "age_available": age_ok,
        }


__all__ = ["ImageAnalysisService", "VerdictLevel", "default_detectors"]
