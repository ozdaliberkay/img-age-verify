"""US-3 / Algorithm 1: CNN-based AI-generated image detector."""

from __future__ import annotations

from config import Config
from detectors.torch_classifier_detector import TorchClassifierDetector


class AICNNDetector(TorchClassifierDetector):
    """Convolutional network that learns local texture and upsampling artifacts of generators."""

    detector_id = "ai_cnn_detector"
    name = "Derin Öğrenme (CNN) ile AI Sahtecilik Tespiti"
    arch = "cnn"
    algorithm_label = "CNN"

    def default_weights_path(self) -> str:
        return Config.AI_CNN_WEIGHTS
