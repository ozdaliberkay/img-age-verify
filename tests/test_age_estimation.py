"""US-6 white-box tests: per-person age estimation with fake OpenCV networks (no downloads)."""

from __future__ import annotations

import numpy as np
import pytest

from detectors import AgeEstimationDetector, DetectorStatus, ModelManager
from detectors.age_estimation_detector import AGE_BUCKETS, iou, summarise_age
from tests.helpers import encode, natural_like_image


class FakeFaceNet:
    """Returns the given faces (normalised to the *input region*) for every forward pass."""

    def __init__(self, faces_per_call):
        self.faces_per_call = list(faces_per_call)
        self.calls = 0

    def setInput(self, _blob):  # noqa: N802 - OpenCV API name
        pass

    def forward(self):
        faces = self.faces_per_call[min(self.calls, len(self.faces_per_call) - 1)]
        self.calls += 1
        rows = [[0, 1, conf, *box] for conf, box in faces] or [[0, 1, 0.0, 0, 0, 0, 0]]
        return np.array(rows, dtype=np.float32).reshape(1, 1, -1, 7)


class FakeAgeNet:
    def __init__(self, bucket: int):
        self.bucket = bucket

    def setInput(self, _blob):  # noqa: N802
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


def test_iou():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)
