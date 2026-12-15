"""US-3 / Algorithm 2: Bidirectional LSTM AI-generated image detector."""

from __future__ import annotations

from config import Config
from detectors.torch_classifier_detector import TorchClassifierDetector


class AISecondaryDetector(TorchClassifierDetector):
    """Reads the image row by row as a sequence; independent of the CNN's convolutional features."""

    detector_id = "ai_secondary_detector"
    name = "Sıralı Model (Bi-LSTM) ile AI Sahtecilik Tespiti"
    arch = "lstm"
    algorithm_label = "Bi-LSTM"

    def default_weights_path(self) -> str:
        return Config.AI_LSTM_WEIGHTS
