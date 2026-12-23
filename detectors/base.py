"""Base interfaces and data models for all image analysis detectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from config import Config


class DetectorStatus(str, Enum):
    """Execution status of a detector module."""

    COMPLETED = "completed"
    PLANNED = "planned"  # Reserved for upcoming versions
    NOT_READY = "not_ready"  # Module implemented but its model weights are not available yet
    ERROR = "error"


class VerdictLevel(str, Enum):
    """High-level risk / verdict classification."""

    AI_DETECTED = "ai_detected"
    SUSPICIOUS = "suspicious"
    CLEAN = "clean"
    UNAVAILABLE = "unavailable"


def score_to_verdict(score: float) -> VerdictLevel:
    """Map an authenticity probability to a verdict using the configured thresholds."""
    if score >= Config.AI_THRESHOLD_DETECTED:
        return VerdictLevel.AI_DETECTED
    if score >= Config.AI_THRESHOLD_SUSPICIOUS:
        return VerdictLevel.SUSPICIOUS
    return VerdictLevel.CLEAN


@dataclass
class DetectorResult:
    """Standardized output returned by every detector."""

    detector_id: str
    name: str
    category: str  # e.g. "ai_detection", "forensics", "face_age"
    version_target: str  # e.g. "v0.1", "v0.2"
    status: DetectorStatus
    verdict: VerdictLevel
    confidence: float | None = None  # 0.0 - 1.0 when available
    # Probability (0.0 - 1.0) that the image is AI-generated / manipulated.
    # Only detectors that vote on authenticity fill this; it feeds the VerdictEngine.
    score: float | None = None
    summary: str = ""
    findings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize result to JSON-friendly dictionary."""
        return {
            "detector_id": self.detector_id,
            "name": self.name,
            "category": self.category,
            "version_target": self.version_target,
            "status": self.status.value,
            "verdict": self.verdict.value,
            "confidence": self.confidence,
            "score": self.score,
            "summary": self.summary,
            "findings": self.findings,
            "details": self.details,
        }


class BaseDetector(ABC):
    """Abstract base class that all v0.1 and v0.2+ detectors must implement."""

    detector_id: str = "base"
    name: str = "Base Detector"
    category: str = "general"
    version_target: str = "v0.1"
    enabled: bool = True

    def make_result(self, **kwargs: Any) -> DetectorResult:
        """Build a DetectorResult pre-filled with this detector's identity fields (avoids repetition)."""
        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            **kwargs,
        )

    def error_result(self, message: str, **details: Any) -> DetectorResult:
        """Standard error result used by all detectors."""
        return self.make_result(
            status=DetectorStatus.ERROR,
            verdict=VerdictLevel.UNAVAILABLE,
            summary=message,
            findings=[message],
            details=dict(details),
        )

    def publish(self, result: DetectorResult, context: dict[str, Any]) -> None:
        """Share outputs with downstream detectors through the pipeline context (default: nothing)."""
        del result, context

    @abstractmethod
    def analyze(self, image_bytes: bytes, context: dict[str, Any] | None = None) -> DetectorResult:
        """Analyze raw image bytes and return a standardized DetectorResult."""
        raise NotImplementedError
