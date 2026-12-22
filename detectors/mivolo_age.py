"""MiVOLO v2 age regression (face input), run through ONNX Runtime.

The model takes a 6-channel tensor: the face crop followed by a body crop, each letterboxed
to 384x384 and normalised with ImageNet statistics. When no body crop is supplied, MiVOLO
expects an all-black body image normalised the same way.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

INPUT_SIZE = 384
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def letterbox(bgr: np.ndarray, size: int = INPUT_SIZE) -> np.ndarray:
    """Resize keeping the aspect ratio and pad with black, centred, to a square."""
    import cv2

    h, w = bgr.shape[:2]
    scale = min(size / h, size / w)
    new_w, new_h = int(round(w * scale)), int(round(h * scale))
    dw, dh = (size - new_w) / 2, (size - new_h) / 2
    if (w, h) != (new_w, new_h):
        bgr = cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    return cv2.copyMakeBorder(bgr, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(0, 0, 0))


def prepare_crop(bgr: Optional[np.ndarray]) -> np.ndarray:
    """Return a normalised CHW float32 tensor; ``None`` becomes MiVOLO's empty body input."""
    import cv2

    if bgr is None or bgr.size == 0:
        arr = np.zeros((3, INPUT_SIZE, INPUT_SIZE), dtype=np.float32)
    else:
        rgb = cv2.cvtColor(letterbox(bgr), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        arr = np.ascontiguousarray(rgb.transpose(2, 0, 1))
    return (arr - IMAGENET_MEAN[:, None, None]) / IMAGENET_STD[:, None, None]


class MiVOLOAgeModel:
    """Predicts age in years for a face crop, averaging the crop and its mirror image."""

    def __init__(self, model_path: str) -> None:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.log_severity_level = 3
        self.session = ort.InferenceSession(model_path, sess_options=options, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name

    def _run(self, face_bgr: np.ndarray, body_bgr: Optional[np.ndarray]) -> float:
        tensor = np.concatenate([prepare_crop(face_bgr), prepare_crop(body_bgr)], axis=0)[None].astype(np.float32)
        return float(self.session.run(None, {self.input_name: tensor})[0].ravel()[0])

    def predict(self, face_bgr: np.ndarray, body_bgr: Optional[np.ndarray] = None) -> tuple[float, float]:
        """Return (age, disagreement between the crop and its mirror), both in years."""
        original = self._run(face_bgr, body_bgr)
        mirrored_body = None if body_bgr is None else body_bgr[:, ::-1]
        mirrored = self._run(np.ascontiguousarray(face_bgr[:, ::-1]), mirrored_body)
        return (original + mirrored) / 2.0, abs(original - mirrored)
