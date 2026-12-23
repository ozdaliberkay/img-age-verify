"""US-6 white-box tests: per-person age estimation with fake OpenCV networks (no downloads)."""

from __future__ import annotations

import numpy as np
import pytest

from detectors import AgeEstimationDetector, DetectorStatus, ModelManager
from detectors.age_estimation_detector import (
    AGE_BUCKETS,
    REGRESSION_BUCKETS,
    iou,
    is_plausible_face,
    summarise_age,
    summarise_regression,
)
from detectors.age_estimation_detector import AgeEstimationDetector as _Age
from tests.helpers import encode, natural_like_image


class FakeFaceNet:
    """Returns the given faces (normalised to the *input region*) for every forward pass."""

    def __init__(self, faces_per_call):
        self.faces_per_call = list(faces_per_call)
        self.calls = 0

    def setInput(self, _blob):  # pylint: disable=invalid-name  # OpenCV DNN API
        pass

    def forward(self):
        faces = self.faces_per_call[min(self.calls, len(self.faces_per_call) - 1)]
        self.calls += 1
        rows = [[0, 1, conf, *box] for conf, box in faces] or [[0, 1, 0.0, 0, 0, 0, 0]]
        return np.array(rows, dtype=np.float32).reshape((1, 1, -1, 7))


class FakeAgeNet:
    def __init__(self, bucket: int):
        self.bucket = bucket

    def setInput(self, _blob):  # pylint: disable=invalid-name  # OpenCV DNN API
        pass

    def forward(self):
        probs = np.full((1, 8), 0.02, dtype=np.float32)
        probs[0, self.bucket] = 0.86
        return probs


@pytest.fixture(autouse=True)
def _clean_cache():
    ModelManager().clear()
    yield
    ModelManager().clear()


def _detector(face_net, age_bucket=4):
    return AgeEstimationDetector(
        face_conf=0.5,
        face_net_loader=lambda: face_net,
        age_net_loader=lambda: FakeAgeNet(age_bucket),
    )


IMAGE = encode(natural_like_image(200))


def test_single_face_without_person_boxes():
    det = _detector(FakeFaceNet([[(0.95, (0.25, 0.25, 0.5, 0.5))]]))
    result = det.analyze(IMAGE)

    assert result.status == DetectorStatus.COMPLETED
    assert result.details["face_count"] == 1
    face = result.details["ages"][0]
    assert face["age_range"] == "25-32"
    assert 25 <= face["age_estimate"] <= 34
    assert face["person_index"] is None
    assert face["face_bbox"] == [50.0, 50.0, 100.0, 100.0]


def test_faces_are_linked_to_person_boxes_and_missing_faces_reported():
    # Call 1 = full image (one face), calls 2-3 = person crops (same face again, then nothing).
    face_net = FakeFaceNet([
        [(0.9, (0.1, 0.1, 0.2, 0.2))],
        [(0.9, (0.1, 0.0556, 0.3, 0.1667))],  # same face, in crop coordinates of person 1
        [],
    ])
    context = {"person_detections": [{"bbox": [10, 10, 110, 190]}, {"bbox": [120, 10, 190, 190]}]}
    result = _detector(face_net).analyze(IMAGE, context)

    ages = result.details["ages"]
    assert len(ages) == 1, "duplicate detections of the same face must be merged by NMS"
    assert ages[0]["person_index"] == 1
    assert result.details["persons_without_face"] == [2]


def test_minor_is_counted():
    det = _detector(FakeFaceNet([[(0.99, (0.3, 0.3, 0.6, 0.6))]]), age_bucket=2)  # 8-12
    result = det.analyze(IMAGE)
    assert result.details["minor_count"] == 1
    assert "18 yaş altında" in result.summary


def test_no_face_found():
    result = _detector(FakeFaceNet([[]])).analyze(IMAGE)
    assert result.status == DetectorStatus.COMPLETED
    assert result.details["face_count"] == 0
    assert "bulunamadı" in result.summary


def test_model_load_failure_is_controlled():
    def broken():
        raise RuntimeError("indirme başarısız")

    det = AgeEstimationDetector(face_net_loader=broken, age_net_loader=broken)
    result = det.analyze(IMAGE)
    assert result.status == DetectorStatus.ERROR
    assert "indirme başarısız" in result.summary


def test_summarise_age_expected_value_and_order():
    probs = np.zeros(8)
    probs[[4, 5]] = 0.5  # half 25-32, half 38-43
    out = summarise_age(probs)
    assert out["age_estimate"] == round((28.5 + 40.5) / 2)
    assert [b["range"] for b in out["bucket_probabilities"]] == list(AGE_BUCKETS)


class FakeMiVOLO:
    def __init__(self, age: float, disagreement: float = 1.0):
        self.age = age
        self.disagreement = disagreement
        self.bodies = []

    def predict(self, _face, body=None):
        self.bodies.append(body is not None)
        return self.age, self.disagreement


def test_mivolo_regression_is_used_and_receives_person_crop():
    model = FakeMiVOLO(54.0)
    det = AgeEstimationDetector(
        face_conf=0.5,
        face_net_loader=lambda: FakeFaceNet([[(0.95, (0.25, 0.25, 0.5, 0.5))]]),
        mivolo_loader=lambda: model,
    )
    result = det.analyze(IMAGE, {"person_detections": [{"bbox": [20, 20, 180, 190]}]})

    face = result.details["ages"][0]
    assert face["age_estimate"] == 54
    assert face["age_range"] == "46-56"
    assert face["person_index"] == 1
    assert model.bodies == [True]
    assert result.details["models"]["age_classifier"].startswith("MiVOLO")
    assert [b["range"] for b in face["bucket_probabilities"]] == list(REGRESSION_BUCKETS)


def test_mivolo_failure_falls_back_to_bucket_classifier():
    def broken():
        raise RuntimeError("indirilemedi")

    det = AgeEstimationDetector(
        face_conf=0.5,
        face_net_loader=lambda: FakeFaceNet([[(0.95, (0.25, 0.25, 0.5, 0.5))]]),
        age_net_loader=lambda: FakeAgeNet(4),
        mivolo_loader=broken,
    )
    result = det.analyze(IMAGE)
    assert result.status == DetectorStatus.COMPLETED
    assert result.details["ages"][0]["age_range"] == "25-32"
    assert result.details["models"]["age_classifier"].startswith("Levi")


def test_regression_range_contains_estimate_in_old_gaps():
    for age in (3, 14, 23, 36, 46, 55, 58):
        out = summarise_regression(age, 0.5)
        low, high = (int(v) for v in out["age_range"].split("-"))
        assert low <= out["age_estimate"] <= high


def test_overlapping_people_match_face_in_upper_part_of_body():
    # Adult box covers the child sitting in front; the child's face is near the bottom of the adult box.
    adult = [2134.81, 1272.76, 2957.38, 2256.18]
    child = [2070.0, 1959.95, 3065.79, 2869.32]
    boxes = [adult, child]
    assert _Age._match_person([2372.7, 1345.7, 2617.8, 1697.1], boxes) == 1  # pylint: disable=protected-access
    assert _Age._match_person([2693.2, 2048.6, 2984.9, 2398.1], boxes) == 2  # pylint: disable=protected-access


def test_implausible_face_shapes_are_rejected():
    assert is_plausible_face([1115.1, 1244.5, 1143.0, 1353.0]) is False  # 28x108
    assert is_plausible_face([2372.7, 1345.7, 2617.8, 1697.1]) is True

    det = _detector(FakeFaceNet([[(0.99, (0.45, 0.1, 0.5, 0.8)), (0.95, (0.1, 0.1, 0.3, 0.35))]]))
    result = det.analyze(IMAGE)
    assert result.details["face_count"] == 1


def test_exif_orientation_is_applied_to_decoded_pixels():
    import io

    from PIL import Image

    from detectors.image_utils import decode_rgb
    from services.image_validator import validate_and_extract_image_info

    img = Image.new("RGB", (80, 40), (10, 20, 30))
    exif = Image.Exif()
    exif[274] = 6  # rotate 90 degrees clockwise for display
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    data = buf.getvalue()

    assert decode_rgb(data).shape[:2] == (80, 40)
    info = validate_and_extract_image_info("rotated.jpg", data)
    assert (info.width, info.height) == (40, 80)


def test_iou():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)
