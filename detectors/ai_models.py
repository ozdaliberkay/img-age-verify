"""US-3: Neural network architectures for AI-generated image detection.

Two independent algorithms are defined here and shared by both the training script
(scripts/train_ai_detectors.py) and the runtime detectors, so preprocessing is identical:

* ``ForgeryCNN``  - convolutional network that learns local texture / upsampling artifacts.
* ``ForgeryLSTM`` - bidirectional LSTM that reads the image row by row as a sequence and
                    learns long-range statistical regularities across rows.

Both output a single logit: sigmoid(logit) = probability that the image is AI-generated (FAKE).
PyTorch is imported lazily so the rest of the application runs without it.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
from PIL import Image

# Normalisation constants (per channel, RGB), shared by training and inference.
CHANNEL_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
CHANNEL_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

ARCHITECTURES = ("cnn", "lstm")


def preprocess(rgb: np.ndarray, input_size: int) -> np.ndarray:
    """Resize an RGB uint8 image to (input_size, input_size) and return a normalised CHW float32 array."""
    img = Image.fromarray(rgb).convert("RGB").resize((input_size, input_size), Image.Resampling.BILINEAR)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    arr = (arr - CHANNEL_MEAN) / CHANNEL_STD
    return np.ascontiguousarray(arr.transpose(2, 0, 1))


def build_model(arch: str, input_size: int) -> Any:
    """Factory that builds an untrained model for the given architecture name."""
    import torch.nn as nn

    class ForgeryCNN(nn.Module):
        """Compact VGG-style CNN: 3 conv blocks -> global average pooling -> classifier."""

        def __init__(self) -> None:
            super().__init__()

            def block(c_in: int, c_out: int) -> nn.Sequential:
                return nn.Sequential(
                    nn.Conv2d(c_in, c_out, 3, padding=1, bias=False),
                    nn.BatchNorm2d(c_out),
                    nn.ReLU(inplace=True),
                    nn.Conv2d(c_out, c_out, 3, padding=1, bias=False),
                    nn.BatchNorm2d(c_out),
                    nn.ReLU(inplace=True),
                    nn.MaxPool2d(2),
                )

            self.features = nn.Sequential(block(3, 32), block(32, 64), block(64, 128))
            self.pool = nn.AdaptiveAvgPool2d(1)
            self.classifier = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(128, 1))

        def forward(self, x):  # noqa: D401 - torch convention
            return self.classifier(self.pool(self.features(x))).squeeze(1)

    class ForgeryLSTM(nn.Module):
        """Bidirectional 2-layer LSTM over image rows (each row = one time step of W*3 features)."""

        def __init__(self, size: int) -> None:
            super().__init__()
            self.row_proj = nn.Linear(size * 3, 128)
            self.lstm = nn.LSTM(128, 96, num_layers=2, batch_first=True, bidirectional=True, dropout=0.2)
            self.classifier = nn.Sequential(nn.Dropout(0.3), nn.Linear(96 * 2, 1))

        def forward(self, x):
            b, c, h, w = x.shape
            seq = x.permute(0, 2, 3, 1).reshape(b, h, w * c)  # (B, rows, row_features)
            out, _ = self.lstm(self.row_proj(seq).relu())
            return self.classifier(out.mean(dim=1)).squeeze(1)

    if arch == "cnn":
        return ForgeryCNN()
    if arch == "lstm":
        return ForgeryLSTM(input_size)
    raise ValueError(f"Bilinmeyen mimari: {arch}. Seçenekler: {', '.join(ARCHITECTURES)}")


def save_checkpoint(model: Any, path: str, arch: str, input_size: int, metrics: Dict[str, Any]) -> None:
    """Persist weights together with the metadata needed to rebuild the model."""
    import torch

    torch.save(
        {"arch": arch, "input_size": input_size, "metrics": metrics, "state_dict": model.state_dict()},
        path,
    )


def load_checkpoint(path: str, expected_arch: str) -> Dict[str, Any]:
    """Load a checkpoint, rebuild the model in eval mode and return {'model', 'input_size', 'metrics'}."""
    import torch

    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    arch = ckpt.get("arch")
    if arch != expected_arch:
        raise ValueError(f"Ağırlık dosyası '{arch}' mimarisine ait, beklenen '{expected_arch}'.")
    input_size = int(ckpt.get("input_size", 32))
    model = build_model(arch, input_size)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return {"model": model, "input_size": input_size, "metrics": ckpt.get("metrics", {})}
