"""US-6: Per-person age estimation.

Pipeline
1. Face detection with OpenCV's ResNet-10 SSD (DNN module).
   When US-5 person boxes are available, each person crop is searched separately so that small
   faces in group photos are found and every face is linked to a person number.
2. Age regression with MiVOLO v2, which predicts age in years directly. The prediction of the
   face crop and of its mirror image are averaged. If MiVOLO cannot be loaded, the older
   Levi & Hassner CNN (8 age groups, Adience dataset) is used instead.
3. Face boxes with an implausible shape are discarded, and each face is linked to the person
   box in whose upper part it lies.

Both networks are loaded once through the Singleton ModelManager.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from config import Config
from detectors.base import BaseDetector, DetectorResult, DetectorStatus, VerdictLevel
from detectors.image_utils import ImageDecodeError, decode_rgb, rgb_to_bgr
from detectors.model_downloader import ensure_model_file
from detectors.model_manager import ModelManager

AGE_BUCKETS: tuple[str, ...] = ("0-2", "4-6", "8-12", "15-20", "25-32", "38-43", "48-53", "60-100")
AGE_MIDPOINTS = np.array([1, 5, 10, 17.5, 28.5, 40.5, 50.5, 70], dtype=np.float32)
AGE_MEAN_BGR = (78.4263377603, 87.7689143744, 114.895847746)
FACE_MEAN_BGR = (104.0, 117.0, 123.0)
ADULT_AGE = 18
FACE_PADDING = 0.25  # extra context around the face crop, as a fraction of face size
MIVOLO_FACE_PADDING = 0.10  # MiVOLO was trained on tight face crops
NMS_IOU = 0.4
MIN_FACE_ASPECT = 0.45  # width / height outside this range is not a plausible face box
MAX_FACE_ASPECT = 2.2
# Faces sit in the upper part of a person box; a face centre lower than this fraction is penalised.
FACE_UPPER_LIMIT = 0.5

FACE_MODEL_KEY = "opencv_face_ssd"
AGE_MODEL_KEY = "levi_hassner_age_net"
MIVOLO_MODEL_KEY = "mivolo_v2_age"

# Upper bounds (exclusive) that assign a regression age to one of AGE_BUCKETS.
AGE_BUCKET_LIMITS = (3.5, 7.5, 13.5, 22.5, 35.5, 45.5, 56.5)
# The original Adience labels leave gaps (for example 54-59). Regression ages can fall into
# those gaps, so the regression report uses ranges that cover every age without a gap.
REGRESSION_BUCKETS: tuple[str, ...] = ("0-3", "4-7", "8-13", "14-22", "23-35", "36-45", "46-56", "57-100")
MIVOLO_LABEL = "MiVOLO v2 (yaş regresyonu)"
LEVI_LABEL = "Levi & Hassner CNN (Adience, 8 yaş grubu)"
LOGGER = logging.getLogger(__name__)

Box = list[float]


def _load_face_net() -> Any:
    import cv2

    return cv2.dnn.readNetFromTensorflow(ensure_model_file("face_model"), ensure_model_file("face_config"))


def _load_age_net() -> Any:
    import cv2

    return cv2.dnn.readNetFromCaffe(ensure_model_file("age_config"), ensure_model_file("age_model"))


def _load_mivolo() -> Any:
    from detectors.mivolo_age import MiVOLOAgeModel

    return MiVOLOAgeModel(ensure_model_file("mivolo_age_model"))


def bucket_for_age(age: float) -> int:
    """Index of the age group that contains ``age``."""
    for idx, limit in enumerate(AGE_BUCKET_LIMITS):
        if age < limit:
            return idx
    return len(AGE_BUCKETS) - 1


def summarise_regression(age: float, disagreement: float) -> dict[str, Any]:
    """Turn a regression age into the same report format as the bucket classifier."""
    age = float(np.clip(age, 0.0, 100.0))
    top = bucket_for_age(age)
    # Spread the estimate over the groups with a Gaussian whose width reflects flip disagreement.
    sigma = max(3.0, disagreement)
    weights = np.exp(-0.5 * ((AGE_MIDPOINTS - age) / sigma) ** 2)
    weights[top] = max(weights[top], weights.max())
    weights = weights / weights.sum()
    confidence = float(np.clip(1.0 - disagreement / 20.0, 0.05, 0.99))
    return {
        "age_estimate": int(round(age)),
        "age_range": REGRESSION_BUCKETS[top],
        "confidence": round(confidence, 4),
        "is_minor": age < ADULT_AGE,
        "bucket_probabilities": [
            {"range": b, "p": round(float(p), 4)} for b, p in zip(REGRESSION_BUCKETS, weights, strict=True)
        ],
    }


def is_plausible_face(bbox: Sequence[float]) -> bool:
    width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    if width <= 0 or height <= 0:
        return False
    return MIN_FACE_ASPECT <= width / height <= MAX_FACE_ASPECT


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    """Intersection over union of two [x1, y1, x2, y2] boxes."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / area if area > 0 else 0.0


def summarise_age(probs: np.ndarray) -> dict[str, Any]:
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
        "bucket_probabilities": [
            {"range": b, "p": round(float(p), 4)} for b, p in zip(AGE_BUCKETS, probs, strict=True)
        ],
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
        model_manager: ModelManager | None = None,
        face_conf: float | None = None,
        face_net_loader: Callable[[], Any] = _load_face_net,
        age_net_loader: Callable[[], Any] | None = None,
        mivolo_loader: Callable[[], Any] | None = None,
    ) -> None:
        self.model_manager = model_manager or ModelManager()
        self.face_conf = Config.FACE_DETECT_CONF if face_conf is None else float(face_conf)
        self._face_net_loader = face_net_loader
        # An explicitly supplied legacy loader (tests) selects the bucket classifier.
        self._legacy_only = age_net_loader is not None and mivolo_loader is None
        self._age_net_loader = age_net_loader or _load_age_net
        self._mivolo_loader = mivolo_loader or _load_mivolo
        self._age_model_label = LEVI_LABEL

    def _load_age_model(self) -> tuple[Any, bool]:
        """Return (model, is_mivolo). Falls back to the bucket classifier if MiVOLO is unavailable."""
        if not self._legacy_only:
            try:
                model = self.model_manager.get_or_load(MIVOLO_MODEL_KEY, self._mivolo_loader)
                self._age_model_label = MIVOLO_LABEL
                return model, True
            except Exception as exc:  # pylint: disable=broad-exception-caught
                # MiVOLO could not be downloaded or loaded; continue with the bucket classifier.
                LOGGER.warning("MiVOLO yüklenemedi, kova sınıflandırıcı kullanılacak: %s", exc)
        model = self.model_manager.get_or_load(AGE_MODEL_KEY, self._age_net_loader)
        self._age_model_label = LEVI_LABEL
        return model, False

    # ------------------------------------------------------------------ public API
    def analyze(self, image_bytes: bytes, context: dict[str, Any] | None = None) -> DetectorResult:
        context = context or {}
        try:
            bgr = rgb_to_bgr(decode_rgb(image_bytes))
        except ImageDecodeError as exc:
            return self.error_result(str(exc), ages=[])

        try:
            face_net = self.model_manager.get_or_load(FACE_MODEL_KEY, self._face_net_loader)
            age_net, use_mivolo = self._load_age_model()
        except Exception as exc:  # pylint: disable=broad-exception-caught
            return self.error_result(f"Yaş tahmini modelleri hazırlanamadı: {exc}", ages=[])

        person_boxes: list[Box] = [d["bbox"] for d in context.get("person_detections") or []]
        try:
            people = self._estimate_people(face_net, age_net, bgr, person_boxes, use_mivolo)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            return self.error_result(f"Yaş tahmini sırasında hata oluştu: {exc}", ages=[])

        unmatched_persons = self._persons_without_face(len(person_boxes), people)
        return self._build_result(people, unmatched_persons, len(person_boxes))

    def _estimate_people(
        self,
        face_net: Any,
        age_net: Any,
        bgr: np.ndarray,
        person_boxes: list[Box],
        use_mivolo: bool,
    ) -> list[dict[str, Any]]:
        faces = self._find_faces(face_net, bgr, person_boxes)
        people = [self._estimate(age_net, bgr, face, person_boxes, use_mivolo) for face in faces]
        people.sort(key=lambda p: (p["person_index"] is None, p["person_index"] or 0, p["face_bbox"][0]))
        return people

    # ------------------------------------------------------------------ face detection
    def _find_faces(self, face_net: Any, bgr: np.ndarray, person_boxes: list[Box]) -> list[dict[str, Any]]:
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

    def _detect_in_region(
        self, face_net: Any, bgr: np.ndarray, region: tuple[int, int, int, int]
    ) -> list[dict[str, Any]]:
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
            bbox = [x1 + rx1, y1 + ry1, x2 + rx1, y2 + ry1]
            if not is_plausible_face(bbox):
                continue
            found.append({"bbox": bbox, "face_confidence": conf})
        return found

    @staticmethod
    def _nms(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        kept: list[dict[str, Any]] = []
        for cand in sorted(candidates, key=lambda c: c["face_confidence"], reverse=True):
            if all(iou(cand["bbox"], k["bbox"]) < NMS_IOU for k in kept):
                kept.append(cand)
        return kept

    @staticmethod
    def _match_cost(face_box: Box, person_box: Box) -> float | None:
        """How well a face fits a person box; ``None`` when the face centre is outside it.

        A face normally lies near the top of its person box and close to its horizontal centre.
        Overlapping people (for example a child sitting in front of an adult) are separated by
        this position instead of by box area.
        """
        cx, cy = (face_box[0] + face_box[2]) / 2, (face_box[1] + face_box[3]) / 2
        x1, y1, x2, y2 = person_box
        if not (x1 <= cx <= x2 and y1 <= cy <= y2):
            return None
        pw, ph = max(x2 - x1, 1e-6), max(y2 - y1, 1e-6)
        rel_y = (cy - y1) / ph
        rel_x = abs(cx - (x1 + x2) / 2) / pw
        face_h = max(face_box[3] - face_box[1], 1e-6)
        # A person box is typically several face heights tall; very small ratios mean the box
        # is barely larger than the face, which is still acceptable.
        cost = rel_y + 0.5 * rel_x
        if rel_y > FACE_UPPER_LIMIT:
            cost += 2.0 * (rel_y - FACE_UPPER_LIMIT)
        if face_h > ph:
            cost += 1.0
        return cost

    @classmethod
    def _match_person(cls, face_box: Box, person_boxes: list[Box]) -> int | None:
        """1-based index of the person box that best contains the face."""
        best, best_cost = None, float("inf")
        for idx, box in enumerate(person_boxes, start=1):
            cost = cls._match_cost(face_box, box)
            if cost is not None and cost < best_cost:
                best, best_cost = idx, cost
        return best

    # ------------------------------------------------------------------ age estimation
    @staticmethod
    def _crop(bgr: np.ndarray, box: Sequence[float], padding: float) -> np.ndarray:
        h, w = bgr.shape[:2]
        x1, y1, x2, y2 = box
        pad_x, pad_y = (x2 - x1) * padding, (y2 - y1) * padding
        cx1, cy1 = int(max(0, x1 - pad_x)), int(max(0, y1 - pad_y))
        cx2, cy2 = int(min(w, x2 + pad_x)), int(min(h, y2 + pad_y))
        return bgr[cy1:cy2, cx1:cx2]

    @classmethod
    def _estimate(
        cls,
        age_net: Any,
        bgr: np.ndarray,
        face: dict[str, Any],
        person_boxes: list[Box] | None = None,
        use_mivolo: bool = False,
    ) -> dict[str, Any]:
        import cv2

        if use_mivolo:
            crop = cls._crop(bgr, face["bbox"], MIVOLO_FACE_PADDING)
            body = None
            idx = face.get("person_index")
            if idx and person_boxes and 0 < idx <= len(person_boxes):
                body = cls._crop(bgr, person_boxes[idx - 1], 0.0)
            age_years, disagreement = age_net.predict(crop, body)
            age = summarise_regression(age_years, disagreement)
        else:
            crop = cls._crop(bgr, face["bbox"], FACE_PADDING)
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
    def _persons_without_face(person_count: int, people: list[dict[str, Any]]) -> list[int]:
        matched = {p["person_index"] for p in people if p["person_index"] is not None}
        return [i for i in range(1, person_count + 1) if i not in matched]

    @staticmethod
    def _describe(people: list[dict[str, Any]], unmatched: list[int]) -> list[str]:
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
    def _summarise(people: list[dict[str, Any]], minors: int) -> str:
        if not people:
            return "Görüntüde yaş tahmini yapılabilecek bir yüz bulunamadı."
        ages = ", ".join(f"~{p['age_estimate']}" for p in people)
        summary = f"{len(people)} yüz için yaş tahmini yapıldı: {ages} yaş."
        if minors:
            summary += f" {minors} kişi 18 yaş altında görünüyor."
        return summary

    def _build_result(self, people: list[dict[str, Any]], unmatched: list[int], person_count: int) -> DetectorResult:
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
                    "age_classifier": self._age_model_label,
                },
            },
        )
