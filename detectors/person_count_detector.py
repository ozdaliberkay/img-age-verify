"""US-5: Detect and count persons in an image (YOLO via ModelManager)."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional

from PIL import Image, UnidentifiedImageError

from config import Config
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.model_manager import ModelManager

PERSON_CLASS_ID = 0  # COCO "person"
PERSON_MODEL_KEY = "yolo_person_detector"


def _load_yolo_model(model_path: str) -> Any:
    """Load a YOLO model; raise RuntimeError with a clear message on failure."""
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError(
            "ultralytics kütüphanesi yüklü değil. Kurulum: pip install ultralytics"
        ) from exc

    try:
        return YOLO(model_path)
    except Exception as exc:
        raise RuntimeError(
            f"Kişi tespit modeli yüklenemedi ({model_path}): {exc}"
        ) from exc


class PersonCountDetector(BaseDetector):
    """Counts people in an image and returns bounding boxes + confidence scores."""

    detector_id = "person_count_detector"
    name = "Görüntüdeki Kişi Sayısı Tespiti"
    category = "face_age"
    version_target = "v0.2"
    enabled = True

    def __init__(
        self,
        model_manager: Optional[ModelManager] = None,
        conf_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
        model_path: Optional[str] = None,
    ) -> None:
        self.model_manager = model_manager or ModelManager()
        self.conf_threshold = (
            float(Config.PERSON_DETECT_CONF) if conf_threshold is None else float(conf_threshold)
        )
        self.iou_threshold = (
            float(Config.PERSON_DETECT_IOU) if iou_threshold is None else float(iou_threshold)
        )
        self.model_path = model_path or Config.PERSON_DETECT_MODEL

    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        if not image_bytes:
            return self._error_result("Görüntü verisi boş veya okunamadı.")

        try:
            image_array, width, height = self._decode_image(image_bytes)
        except ValueError as exc:
            return self._error_result(str(exc))

        try:
            model = self.model_manager.get_or_load(
                PERSON_MODEL_KEY,
                lambda: _load_yolo_model(self.model_path),
            )
        except Exception as exc:
            return self._error_result(f"Kişi tespit modeli hazırlanamadı: {exc}")

        try:
            detections = self._run_detection(model, image_array)
        except Exception as exc:
            return self._error_result(f"Kişi tespiti sırasında hata oluştu: {exc}")

        person_count = len(detections)
        findings = self._build_findings(person_count, detections)
        summary = self._build_summary(person_count)
        avg_confidence = (
            round(sum(d["confidence"] for d in detections) / person_count, 4)
            if person_count > 0
            else None
        )

        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            status=DetectorStatus.COMPLETED,
            verdict=VerdictLevel.CLEAN,
            confidence=avg_confidence,
            summary=summary,
            findings=findings,
            details={
                "person_count": person_count,
                "detections": detections,
                "conf_threshold": self.conf_threshold,
                "iou_threshold": self.iou_threshold,
                "model_path": self.model_path,
                "model_cached": self.model_manager.is_loaded(PERSON_MODEL_KEY),
                "image_size": {"width": width, "height": height},
            },
        )

    def _run_detection(self, model: Any, image_array: Any) -> List[Dict[str, Any]]:
        """Run YOLO inference and return filtered person detections."""
        results = model.predict(
            source=image_array,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            classes=[PERSON_CLASS_ID],
            verbose=False,
        )

        detections: List[Dict[str, Any]] = []
        for result in results or []:
            boxes = getattr(result, "boxes", None)
            if boxes is None or len(boxes) == 0:
                continue
            for box in boxes:
                xyxy = box.xyxy[0].tolist()
                confidence = float(box.conf[0].item() if hasattr(box.conf[0], "item") else box.conf[0])
                class_id = int(box.cls[0].item() if hasattr(box.cls[0], "item") else box.cls[0])
                if class_id != PERSON_CLASS_ID:
                    continue
                if confidence < self.conf_threshold:
                    continue
                detections.append(
                    {
                        "bbox": [
                            round(float(xyxy[0]), 2),
                            round(float(xyxy[1]), 2),
                            round(float(xyxy[2]), 2),
                            round(float(xyxy[3]), 2),
                        ],
                        "confidence": round(confidence, 4),
                        "class_id": PERSON_CLASS_ID,
                        "label": "person",
                    }
                )
        return detections

    @staticmethod
    def _decode_image(image_bytes: bytes) -> tuple[Any, int, int]:
        """Decode image bytes to an RGB numpy array; raise ValueError on failure."""
        try:
            import numpy as np
        except ImportError as exc:
            raise ValueError(
                "numpy kütüphanesi yüklü değil. Kurulum: pip install numpy"
            ) from exc

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                img.load()
                rgb = img.convert("RGB")
                width, height = rgb.size
                if width <= 0 or height <= 0:
                    raise ValueError("Görüntü boyutları geçersiz.")
                return np.asarray(rgb), width, height
        except ValueError:
            raise
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            raise ValueError("Görüntü okunamadı; dosya bozuk veya geçersiz formatta.") from exc

    @staticmethod
    def _build_summary(person_count: int) -> str:
        if person_count == 0:
            return "Görüntüde kişi tespit edilmedi."
        if person_count == 1:
            return "Görüntüde 1 kişi tespit edildi."
        return f"Görüntüde {person_count} kişi tespit edildi."

    @staticmethod
    def _build_findings(person_count: int, detections: List[Dict[str, Any]]) -> List[str]:
        findings = [f"Tespit edilen kişi sayısı: {person_count}"]
        for idx, det in enumerate(detections, start=1):
            x1, y1, x2, y2 = det["bbox"]
            findings.append(
                f"Kişi #{idx}: bbox=[{x1}, {y1}, {x2}, {y2}], güven={det['confidence']:.2f}"
            )
        return findings

    def _error_result(self, message: str) -> DetectorResult:
        return DetectorResult(
            detector_id=self.detector_id,
            name=self.name,
            category=self.category,
            version_target=self.version_target,
            status=DetectorStatus.ERROR,
            verdict=VerdictLevel.UNAVAILABLE,
            summary=message,
            findings=[message],
            details={
                "person_count": None,
                "detections": [],
                "conf_threshold": self.conf_threshold,
                "iou_threshold": self.iou_threshold,
                "model_path": self.model_path,
            },
        )
