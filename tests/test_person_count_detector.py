"""Unit tests for US-5 PersonCountDetector (mocked YOLO inference)."""

from __future__ import annotations

import io
from types import SimpleNamespace
from typing import Any, List

import pytest
from PIL import Image

from detectors import DetectorStatus, ModelManager, PersonCountDetector, VerdictLevel
from detectors.person_count_detector import PERSON_MODEL_KEY
from services.analysis_service import ImageAnalysisService
from services.image_validator import ImageInfo


@pytest.fixture(autouse=True)
def _clear_model_cache():
    manager = ModelManager()
    manager.clear()
    yield
    manager.clear()


class _FakeTensor:
    """Minimal stand-in for a torch tensor element used by ultralytics boxes."""

    def __init__(self, value: Any) -> None:
        self._value = value

    def tolist(self) -> Any:
        return self._value

    def item(self) -> Any:
        return self._value


class _FakeBoxes:
    def __init__(self, rows: List[dict]) -> None:
        self._rows = rows

    def __len__(self) -> int:
        return len(self._rows)

    def __iter__(self):
        for row in self._rows:
            yield SimpleNamespace(
                xyxy=[_FakeTensor(row["xyxy"])],
                conf=[_FakeTensor(row["conf"])],
                cls=[_FakeTensor(row["cls"])],
            )


class _FakeYOLO:
    """Predictable YOLO stub for unit tests (no network / no weights)."""

    def __init__(self, rows: List[dict] | None = None) -> None:
        self.rows = rows or []

    def predict(self, **_kwargs):
        return [SimpleNamespace(boxes=_FakeBoxes(self.rows))]


def _png_bytes(size=(64, 64), color=(40, 80, 120)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format="PNG")
    return buf.getvalue()


def _detector_with_fake_model(
    rows: List[dict] | None = None,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
) -> PersonCountDetector:
    manager = ModelManager()
    manager.clear()
    manager.get_or_load(PERSON_MODEL_KEY, lambda: _FakeYOLO(rows or []))
    return PersonCountDetector(
        model_manager=manager,
        conf_threshold=conf_threshold,
        iou_threshold=iou_threshold,
        model_path="fake-yolo.pt",
    )


def test_empty_bytes_returns_error():
    detector = _detector_with_fake_model()
    result = detector.analyze(b"")

    assert result.status == DetectorStatus.ERROR
    assert result.verdict == VerdictLevel.UNAVAILABLE
    assert result.details["person_count"] is None
    assert "boş" in result.summary.lower()


def test_corrupt_image_returns_error():
    detector = _detector_with_fake_model()
    result = detector.analyze(b"not-an-image")

    assert result.status == DetectorStatus.ERROR
    assert result.details["person_count"] is None
    assert result.details["detections"] == []


def test_no_person_image_returns_zero():
    detector = _detector_with_fake_model(rows=[])
    result = detector.analyze(_png_bytes())

    assert result.status == DetectorStatus.COMPLETED
    assert result.verdict == VerdictLevel.CLEAN
    assert result.details["person_count"] == 0
    assert result.details["detections"] == []
    assert "kişi tespit edilmedi" in result.summary.lower()


def test_single_person_detection():
    detector = _detector_with_fake_model(
        rows=[{"xyxy": [10.0, 20.0, 50.0, 80.0], "conf": 0.91, "cls": 0}]
    )
    result = detector.analyze(_png_bytes())

    assert result.status == DetectorStatus.COMPLETED
    assert result.details["person_count"] == 1
    assert len(result.details["detections"]) == 1
    det = result.details["detections"][0]
    assert det["bbox"] == [10.0, 20.0, 50.0, 80.0]
    assert det["confidence"] == 0.91
    assert det["label"] == "person"
    assert result.confidence == 0.91


def test_multiple_persons_and_non_person_filter():
    detector = _detector_with_fake_model(
        rows=[
            {"xyxy": [1.0, 2.0, 30.0, 40.0], "conf": 0.80, "cls": 0},
            {"xyxy": [50.0, 10.0, 90.0, 70.0], "conf": 0.70, "cls": 0},
            {"xyxy": [5.0, 5.0, 15.0, 15.0], "conf": 0.99, "cls": 16},  # dog — ignored
            {"xyxy": [8.0, 8.0, 18.0, 18.0], "conf": 0.10, "cls": 0},  # below threshold
        ],
        conf_threshold=0.25,
    )
    result = detector.analyze(_png_bytes())

    assert result.status == DetectorStatus.COMPLETED
    assert result.details["person_count"] == 2
    assert all(d["class_id"] == 0 for d in result.details["detections"])
    assert result.confidence == 0.75


def test_model_load_failure_returns_controlled_error():
    manager = ModelManager()
    detector = PersonCountDetector(
        model_manager=manager,
        model_path="missing-weights.pt",
    )
    original = manager.get_or_load

    def failing_get_or_load(_key, _loader_fn):
        raise RuntimeError("ağırlık dosyası bulunamadı")

    manager.get_or_load = failing_get_or_load  # type: ignore[method-assign]
    try:
        result = detector.analyze(_png_bytes())
    finally:
        manager.get_or_load = original  # type: ignore[method-assign]

    assert result.status == DetectorStatus.ERROR
    assert "model" in result.summary.lower()


def test_pipeline_shares_person_detections_with_age_module():
    manager = ModelManager()
    manager.clear()
    manager.get_or_load(
        PERSON_MODEL_KEY,
        lambda: _FakeYOLO(
            [{"xyxy": [0.0, 0.0, 10.0, 10.0], "conf": 0.88, "cls": 0}]
        ),
    )
    person_detector = PersonCountDetector(
        model_manager=manager,
        model_path="fake-yolo.pt",
    )

    from detectors import AgeEstimationDetector
    from tests.test_age_estimation import FakeAgeNet, FakeFaceNet

    age_detector = AgeEstimationDetector(
        model_manager=manager,
        face_net_loader=lambda: FakeFaceNet([[(0.9, (0.0, 0.0, 0.15, 0.15))]]),
        age_net_loader=lambda: FakeAgeNet(4),
    )
    service = ImageAnalysisService(detectors=[person_detector, age_detector])
    image_info = ImageInfo(
        filename="crowd.png",
        image_format="PNG",
        mime_type="image/png",
        file_size_bytes=100,
        file_size_human="100 B",
        width=64,
        height=64,
        mode="RGB",
    )
    payload = service.analyze_image(_png_bytes(), image_info)
    age_result = next(r for r in payload["results"] if r["detector_id"] == "age_estimation_detector")

    assert age_result["status"] == "completed"
    assert age_result["details"]["person_count"] == 1
    assert age_result["details"]["ages"][0]["person_index"] == 1
    assert payload["people"]["person_count"] == 1
    assert len(payload["people"]["faces"]) == 1
    manager.clear()
