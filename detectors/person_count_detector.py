"""US-5: Detect and count persons in an image (YOLO via ModelManager)."""

from __future__ import annotations

from typing import Any

from config import Config
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.image_utils import ImageDecodeError, decode_rgb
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
    except Exception as exc:  # pylint: disable=broad-exception-caught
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
        model_manager: ModelManager | None = None,
        conf_threshold: float | None = None,
        iou_threshold: float | None = None,
        model_path: str | None = None,
    ) -> None:
        self.model_manager = model_manager or ModelManager()
        self.conf_threshold = (
            float(Config.PERSON_DETECT_CONF) if conf_threshold is None else float(conf_threshold)
        )
        self.iou_threshold = (
            float(Config.PERSON_DETECT_IOU) if iou_threshold is None else float(iou_threshold)
        )
        self.model_path = model_path or Config.PERSON_DETECT_MODEL

    def analyze(self, image_bytes: bytes, context: dict[str, Any] | None = None) -> DetectorResult:
        try:
            image_array = decode_rgb(image_bytes)
        except ImageDecodeError as exc:
            return self._error_result(str(exc))
        height, width = image_array.shape[:2]

        try:
            model = self.model_manager.get_or_load(
                PERSON_MODEL_KEY,
                lambda: _load_yolo_model(self.model_path),
            )
        except Exception as exc:  # pylint: disable=broad-exception-caught
            return self._error_result(f"Kişi tespit modeli hazırlanamadı: {exc}")

        try:
            detections = self._run_detection(model, image_array)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            return self._error_result(f"Kişi tespiti sırasında hata oluştu: {exc}")

        person_count = len(detections)
        findings = self._build_findings(person_count, detections)
        summary = self._build_summary(person_count)
        avg_confidence = (
            round(sum(d["confidence"] for d in detections) / person_count, 4)
            if person_count > 0
            else None
        )

        return self.make_result(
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

    def publish(self, result: DetectorResult, context: dict[str, Any]) -> None:
        """Expose person boxes to US-6 age estimation."""
        if result.status == DetectorStatus.COMPLETED:
            context["person_count"] = result.details.get("person_count", 0)
            context["person_detections"] = result.details.get("detections", [])

    def _run_detection(self, model: Any, image_array: Any) -> list[dict[str, Any]]:
        """Run YOLO inference and return filtered person detections."""
        results = model.predict(
            source=image_array,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            classes=[PERSON_CLASS_ID],
            verbose=False,
        )

        detections: list[dict[str, Any]] = []
        for result in results or []:
            boxes = getattr(result, "boxes", None)
            if boxes is None or len(boxes) == 0:
                continue
            for box in boxes:
                parsed = self._parse_person_box(box)
                if parsed is not None:
                    detections.append(parsed)
        return detections

    def _parse_person_box(self, box: Any) -> dict[str, Any] | None:
        """Extract and filter a single YOLO bounding box for the person class."""
        xyxy = box.xyxy[0].tolist()
        raw_conf = box.conf[0]
        raw_cls = box.cls[0]
        confidence = float(raw_conf.item() if hasattr(raw_conf, "item") else raw_conf)
        class_id = int(raw_cls.item() if hasattr(raw_cls, "item") else raw_cls)
        if class_id != PERSON_CLASS_ID or confidence < self.conf_threshold:
            return None
        return {
            "bbox": [round(float(coord), 2) for coord in xyxy[:4]],
            "confidence": round(confidence, 4),
            "class_id": PERSON_CLASS_ID,
            "label": "person",
        }

    @staticmethod
    def _build_summary(person_count: int) -> str:
        if person_count == 0:
            return "Görüntüde kişi tespit edilmedi."
        if person_count == 1:
            return "Görüntüde 1 kişi tespit edildi."
        return f"Görüntüde {person_count} kişi tespit edildi."

    @staticmethod
    def _build_findings(person_count: int, detections: list[dict[str, Any]]) -> list[str]:
        findings = [f"Tespit edilen kişi sayısı: {person_count}"]
        for idx, det in enumerate(detections, start=1):
            x1, y1, x2, y2 = det["bbox"]
            findings.append(
                f"Kişi #{idx}: bbox=[{x1}, {y1}, {x2}, {y2}], güven={det['confidence']:.2f}"
            )
        return findings

    def _error_result(self, message: str) -> DetectorResult:
        return self.error_result(
            message,
            person_count=None,
            detections=[],
            conf_threshold=self.conf_threshold,
            iou_threshold=self.iou_threshold,
            model_path=self.model_path,
        )
