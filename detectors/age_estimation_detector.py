"""US-6: Per-person age estimation.

Pipeline
1. Face detection with OpenCV's ResNet-10 SSD (DNN module).
   When US-5 person boxes are available, each person crop is searched separately so that small
   faces in group photos are found and every face is linked to a person number.
2. Age classification with the Levi & Hassner CNN (8 age groups, Adience dataset).
   The expected value over the group probabilities gives a single age estimate; the most likely
   group is reported as the age range.

Both networks are loaded once through the Singleton ModelManager.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from config import Config
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.image_utils import ImageDecodeError, decode_rgb, rgb_to_bgr
from detectors.model_downloader import ensure_model_file
from detectors.model_manager import ModelManager

AGE_BUCKETS: Tuple[str, ...] = ("0-2", "4-6", "8-12", "15-20", "25-32", "38-43", "48-53", "60-100")
AGE_MIDPOINTS = np.array([1, 5, 10, 17.5, 28.5, 40.5, 50.5, 70], dtype=np.float32)
AGE_MEAN_BGR = (78.4263377603, 87.7689143744, 114.895847746)
FACE_MEAN_BGR = (104.0, 117.0, 123.0)
ADULT_AGE = 18
FACE_PADDING = 0.25  # extra context around the face crop, as a fraction of face size
NMS_IOU = 0.4

FACE_MODEL_KEY = "opencv_face_ssd"
AGE_MODEL_KEY = "levi_hassner_age_net"

Box = List[float]


def _load_face_net() -> Any:
    import cv2

    return cv2.dnn.readNetFromTensorflow(ensure_model_file("face_model"), ensure_model_file("face_config"))


def _load_age_net() -> Any:
    import cv2

    return cv2.dnn.readNetFromCaffe(ensure_model_file("age_config"), ensure_model_file("age_model"))


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    """Intersection over union of two [x1, y1, x2, y2] boxes."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / area if area > 0 else 0.0


def summarise_age(probs: np.ndarray) -> Dict[str, Any]:
    """Turn 8 bucket probabilities into an age estimate, range and confidence."""
    probs = np.asarray(probs, dtype=np.float32).ravel()
    probs = probs / max(float(probs.sum()), 1e-9)
    top = int(np.argmax(probs))
    estimate = float((probs * AGE_MIDPOINTS).sum())
    return {
        "age_estimate": int(round(estimate)),
        "age_range": AGE_BUCKETS[top],
        "confidence": round(float(probs[top]), 4),
        "is_minor": estimate < ADULT_AGE,
        # List (not dict) so the age-group order survives JSON serialisation.
        "bucket_probabilities": [{"range": b, "p": round(float(p), 4)} for b, p in zip(AGE_BUCKETS, probs)],
    }


class AgeEstimationDetector(BaseDetector):
    """Detects faces (optionally inside US-5 person boxes) and estimates an age for each."""

    detector_id = "age_estimation_detector"
    name = "Kişi Bazlı Yaş Tahmini"
    category = "face_age"
    version_target = "v0.2"
    enabled = True

    def __init__(
        self,
        model_manager: Optional[ModelManager] = None,
        face_conf: Optional[float] = None,
        face_net_loader: Callable[[], Any] = _load_face_net,
        age_net_loader: Callable[[], Any] = _load_age_net,
    ) -> None:
        self.model_manager = model_manager or ModelManager()
        self.face_conf = Config.FACE_DETECT_CONF if face_conf is None else float(face_conf)
        self._face_net_loader = face_net_loader
        self._age_net_loader = age_net_loader

    # ------------------------------------------------------------------ public API
    def analyze(self, image_bytes: bytes, context: Optional[Dict[str, Any]] = None) -> DetectorResult:
        context = context or {}
        try:
            bgr = rgb_to_bgr(decode_rgb(image_bytes))
        except ImageDecodeError as exc:
            return self.error_result(str(exc), ages=[])

        try:
            face_net = self.model_manager.get_or_load(FACE_MODEL_KEY, self._face_net_loader)
            age_net = self.model_manager.get_or_load(AGE_MODEL_KEY, self._age_net_loader)
        except Exception as exc:
            return self.error_result(f"Yaş tahmini modelleri hazırlanamadı: {exc}", ages=[])

        person_boxes: List[Box] = [d["bbox"] for d in context.get("person_detections") or []]
        try:
            faces = self._find_faces(face_net, bgr, person_boxes)
            people = [self._estimate(age_net, bgr, face) for face in faces]
        except Exception as exc:
            return self.error_result(f"Yaş tahmini sırasında hata oluştu: {exc}", ages=[])

        people.sort(key=lambda p: (p["person_index"] is None, p["person_index"] or 0, p["face_bbox"][0]))
        unmatched_persons = self._persons_without_face(len(person_boxes), people)
        return self._build_result(people, unmatched_persons, len(person_boxes))

    # ------------------------------------------------------------------ face detection
    def _find_faces(self, face_net: Any, bgr: np.ndarray, person_boxes: List[Box]) -> List[Dict[str, Any]]:
        """Run face detection on the whole image and inside every person box, then merge (NMS)."""
        h, w = bgr.shape[:2]
        candidates = self._detect_in_region(face_net, bgr, (0, 0, w, h))
        for box in person_boxes:
            x1, y1, x2, y2 = (int(round(v)) for v in box)
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
            if x2 - x1 >= 24 and y2 - y1 >= 24:
                candidates += self._detect_in_region(face_net, bgr, (x1, y1, x2, y2))

        faces = self._nms(candidates)
        for face in faces:
            face["person_index"] = self._match_person(face["bbox"], person_boxes)
        return faces

    def _detect_in_region(self, face_net: Any, bgr: np.ndarray, region: Tuple[int, int, int, int]) -> List[Dict[str, Any]]:
        import cv2

        rx1, ry1, rx2, ry2 = region
        crop = bgr[ry1:ry2, rx1:rx2]
        ch, cw = crop.shape[:2]
        blob = cv2.dnn.blobFromImage(crop, 1.0, (300, 300), FACE_MEAN_BGR, swapRB=False, crop=False)
        face_net.setInput(blob)
        detections = np.asarray(face_net.forward()).reshape(-1, 7)

        found = []
        for det in detections:
            conf = float(det[2])
            if conf < self.face_conf:
                continue
            x1, y1, x2, y2 = (np.clip(det[3:7], 0, 1) * [cw, ch, cw, ch]).tolist()
            if x2 - x1 < 8 or y2 - y1 < 8:
                continue
            found.append({"bbox": [x1 + rx1, y1 + ry1, x2 + rx1, y2 + ry1], "face_confidence": conf})
        return found

    @staticmethod
    def _nms(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        kept: List[Dict[str, Any]] = []
        for cand in sorted(candidates, key=lambda c: c["face_confidence"], reverse=True):
            if all(iou(cand["bbox"], k["bbox"]) < NMS_IOU for k in kept):
                kept.append(cand)
        return kept

    @staticmethod
    def _match_person(face_box: Box, person_boxes: List[Box]) -> Optional[int]:
        """1-based index of the person box containing the face centre (smallest box wins)."""
        cx, cy = (face_box[0] + face_box[2]) / 2, (face_box[1] + face_box[3]) / 2
        best, best_area = None, float("inf")
        for idx, (x1, y1, x2, y2) in enumerate(person_boxes, start=1):
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                area = (x2 - x1) * (y2 - y1)
                if area < best_area:
                    best, best_area = idx, area
        return best

    # ------------------------------------------------------------------ age estimation
    @staticmethod
    def _estimate(age_net: Any, bgr: np.ndarray, face: Dict[str, Any]) -> Dict[str, Any]:
        import cv2

        h, w = bgr.shape[:2]
        x1, y1, x2, y2 = face["bbox"]
        pad_x, pad_y = (x2 - x1) * FACE_PADDING, (y2 - y1) * FACE_PADDING
        cx1, cy1 = int(max(0, x1 - pad_x)), int(max(0, y1 - pad_y))
        cx2, cy2 = int(min(w, x2 + pad_x)), int(min(h, y2 + pad_y))
        crop = bgr[cy1:cy2, cx1:cx2]

        blob = cv2.dnn.blobFromImage(crop, 1.0, (227, 227), AGE_MEAN_BGR, swapRB=False)
        age_net.setInput(blob)
        age = summarise_age(np.asarray(age_net.forward()))
        return {
            "person_index": face["person_index"],
            "face_bbox": [round(v, 1) for v in face["bbox"]],
            "face_confidence": round(face["face_confidence"], 4),
            **age,
        }

    # ------------------------------------------------------------------ result
    @staticmethod
    def _persons_without_face(person_count: int, people: List[Dict[str, Any]]) -> List[int]:
        matched = {p["person_index"] for p in people if p["person_index"] is not None}
        return [i for i in range(1, person_count + 1) if i not in matched]

    @staticmethod
    def _describe(people: List[Dict[str, Any]], unmatched: List[int]) -> List[str]:
        findings = []
        for n, p in enumerate(people, start=1):
            who = f"Kişi #{p['person_index']}" if p["person_index"] else f"Yüz #{n}"
            findings.append(
                f"{who}: ~{p['age_estimate']} yaş (aralık {p['age_range']}, güven %{p['confidence'] * 100:.0f})"
            )
        if unmatched:
            findings.append("Yüzü görünmeyen/tespit edilemeyen kişiler: " + ", ".join(f"#{i}" for i in unmatched))
        return findings

    @staticmethod
    def _summarise(people: List[Dict[str, Any]], minors: int) -> str:
        if not people:
            return "Görüntüde yaş tahmini yapılabilecek bir yüz bulunamadı."
        ages = ", ".join(f"~{p['age_estimate']}" for p in people)
        summary = f"{len(people)} yüz için yaş tahmini yapıldı: {ages} yaş."
        if minors:
            summary += f" {minors} kişi 18 yaş altında görünüyor."
        return summary

    def _build_result(self, people: List[Dict[str, Any]], unmatched: List[int], person_count: int) -> DetectorResult:
        minors = sum(1 for p in people if p["is_minor"])
        avg_conf = round(float(np.mean([p["confidence"] for p in people])), 4) if people else None
        return self.make_result(
            status=DetectorStatus.COMPLETED,
            verdict=VerdictLevel.CLEAN,
            confidence=avg_conf,
            summary=self._summarise(people, minors),
            findings=self._describe(people, unmatched),
            details={
                "face_count": len(people),
                "person_count": person_count,
                "minor_count": minors,
                "ages": people,
                "persons_without_face": unmatched,
                "models": {
                    "face_detector": "OpenCV ResNet-10 SSD",
                    "age_classifier": "Levi & Hassner CNN (Adience, 8 yaş grubu)",
                },
            },
        )
