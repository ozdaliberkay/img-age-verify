"""Detector package exports."""

from detectors.age_estimation_detector import AgeEstimationDetector
from detectors.ai_cnn_detector import AICNNDetector
from detectors.ai_secondary_detector import AISecondaryDetector
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.frequency_detector import FrequencyAIDetector
from detectors.metadata_detector import MetadataAIDetector
from detectors.model_manager import ModelManager
from detectors.opencv_forgery_detector import OpenCVForgeryDetector
from detectors.person_count_detector import PersonCountDetector

__all__ = [
    "AICNNDetector",
    "AISecondaryDetector",
    "AgeEstimationDetector",
    "BaseDetector",
    "DetectorResult",
    "DetectorStatus",
    "FrequencyAIDetector",
    "MetadataAIDetector",
    "ModelManager",
    "OpenCVForgeryDetector",
    "PersonCountDetector",
    "VerdictLevel",
]
