"""Template-method base class for PyTorch binary classifiers (shared by the CNN and LSTM detectors)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import numpy as np

from config import Config
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.image_utils import ImageDecodeError, decode_rgb
from detectors.model_manager import ModelManager

TRAIN_HINT = "python scripts/train_ai_detectors.py --data <CIFAKE_klasörü>"


def score_to_verdict(score: float) -> VerdictLevel:
    """Map an AI probability to a verdict using the configured thresholds."""
    if score >= Config.AI_THRESHOLD_DETECTED:
        return VerdictLevel.AI_DETECTED
    if score >= Config.AI_THRESHOLD_SUSPICIOUS:
        return VerdictLevel.SUSPICIOUS
    return VerdictLevel.CLEAN


def tta_views(rgb: np.ndarray) -> List[np.ndarray]:
    """Full frame, its mirror and a centre crop: averaging them makes the prediction more stable."""
    h, w = rgb.shape[:2]
    side = min(h, w)
    top, left = (h - side) // 2, (w - side) // 2
    centre = rgb[top : top + side, left : left + side]
    return [rgb, rgb[:, ::-1], centre]


class TorchClassifierDetector(BaseDetector):
    """Loads a checkpoint once via ModelManager and returns P(AI-generated) for the image.

    Subclasses only declare identity fields, ``arch`` and ``weights_path`` (Template Method pattern).
    """

    category = "ai_detection"
    version_target = "v0.2"
    arch: str = ""
    algorithm_label: str = ""

    def __init__(self, model_manager: Optional[ModelManager] = None, weights_path: Optional[str] = None) -> None:
        self.model_manager = model_manager or ModelManager()
        self.weights_path = weights_path or self.default_weights_path()

    def default_weights_path(self) -> str:  # pragma: no cover - overridden
        raise NotImplementedError

    @property
    def model_key(self) -> str:
        return f"ai_{self.arch}::{os.path.abspath(self.weights_path)}"

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        if not os.path.isfile(self.weights_path):
            return self._not_ready_result()

        try:
            rgb = decode_rgb(image_bytes)
        except ImageDecodeError as exc:
            return self.error_result(str(exc))

        try:
            bundle = self.model_manager.get_or_load(self.model_key, self._load)
            views = self._predict_views(bundle, rgb)
        except Exception as exc:  # model/torch failures must not break the pipeline
            return self.error_result(f"{self.algorithm_label} modeli çalıştırılamadı: {exc}")

        score = float(np.mean(views))
        verdict = score_to_verdict(score)
        metrics = bundle.get("metrics", {})
        findings = [
            f"AI üretimi olasılığı: %{score * 100:.1f}",
            f"Test-time augmentation (tam kare, ayna, merkez kırpma): "
            + ", ".join(f"%{v * 100:.0f}" for v in views),
        ]
        if metrics.get("val_accuracy") is not None:
            findings.append(f"Modelin doğrulama doğruluğu: %{metrics['val_accuracy'] * 100:.1f}")

        return self.make_result(
            status=DetectorStatus.COMPLETED,
            verdict=verdict,
            confidence=round(abs(score - 0.5) * 2, 4),
            score=round(score, 4),
            summary=self._summary(verdict, score),
            findings=findings,
            details={
                "algorithm": self.algorithm_label,
                "ai_probability": round(score, 4),
                "view_probabilities": [round(v, 4) for v in views],
                "input_size": bundle["input_size"],
                "training_metrics": metrics,
                "model_cached": self.model_manager.is_loaded(self.model_key),
            },
        )

    def _load(self) -> Dict[str, Any]:
        from detectors.ai_models import load_checkpoint

        return load_checkpoint(self.weights_path, self.arch)

    @staticmethod
    def _predict_views(bundle: Dict[str, Any], rgb: np.ndarray) -> List[float]:
        import torch

        from detectors.ai_models import preprocess

        batch = np.stack([preprocess(v, bundle["input_size"]) for v in tta_views(rgb)])
        with torch.no_grad():
            probs = torch.sigmoid(bundle["model"](torch.from_numpy(batch))).tolist()
        return [float(p) for p in probs]

    def _summary(self, verdict: VerdictLevel, score: float) -> str:
        pct = f"%{score * 100:.0f}"
        if verdict == VerdictLevel.AI_DETECTED:
            return f"{self.algorithm_label} modeli görselin yapay zeka ile üretildiğini öngörüyor ({pct})."
        if verdict == VerdictLevel.SUSPICIOUS:
            return f"{self.algorithm_label} modeli kararsız; AI üretimi olasılığı {pct}."
        return f"{self.algorithm_label} modeli görseli gerçek fotoğraf olarak sınıflandırdı (AI olasılığı {pct})."

    def _not_ready_result(self) -> DetectorResult:
        message = f"{self.algorithm_label} model ağırlığı bulunamadı ({os.path.basename(self.weights_path)})."
        return self.make_result(
            status=DetectorStatus.NOT_READY,
            verdict=VerdictLevel.UNAVAILABLE,
            summary=message,
            findings=[message, f"Modeli eğitmek için: {TRAIN_HINT}"],
            details={"algorithm": self.algorithm_label, "weights_path": self.weights_path},
        )
