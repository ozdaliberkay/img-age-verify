"""US-3 white-box tests: CNN and Bi-LSTM AI-generated image detectors."""

from __future__ import annotations

import numpy as np
import pytest

from detectors import (
    AICNNDetector,
    AISecondaryDetector,
    DetectorStatus,
    ModelManager,
    VerdictLevel,
)
from detectors.torch_classifier_detector import score_to_verdict, tta_views
from tests.helpers import encode, natural_like_image

torch = pytest.importorskip("torch")

from detectors.ai_models import (  # noqa: E402  # pylint: disable=wrong-import-position,ungrouped-imports
    build_model,
    load_checkpoint,
    preprocess,
    save_checkpoint,
)


@pytest.fixture(autouse=True)
def _clean_cache():
    ModelManager().clear()
    yield
    ModelManager().clear()


def _checkpoint(tmp_path, arch: str, size: int = 32) -> str:
    torch.manual_seed(0)
    path = tmp_path / f"{arch}.pt"
    save_checkpoint(build_model(arch, size), str(path), arch, size, {"val_accuracy": 0.9})
    return str(path)


@pytest.mark.parametrize("detector_cls", [AICNNDetector, AISecondaryDetector])
def test_missing_weights_returns_not_ready_with_training_hint(tmp_path, detector_cls):
    result = detector_cls(weights_path=str(tmp_path / "missing.pt")).analyze(encode(natural_like_image(64)))

    assert result.status == DetectorStatus.NOT_READY
    assert result.verdict == VerdictLevel.UNAVAILABLE
    assert result.score is None
    assert any("train_ai_detectors.py" in f for f in result.findings)


@pytest.mark.parametrize("detector_cls,arch", [(AICNNDetector, "cnn"), (AISecondaryDetector, "lstm")])
def test_trained_model_returns_probability(tmp_path, detector_cls, arch):
    detector = detector_cls(weights_path=_checkpoint(tmp_path, arch))
    result = detector.analyze(encode(natural_like_image(96)))

    assert result.status == DetectorStatus.COMPLETED
    assert 0.0 <= result.score <= 1.0
    assert result.verdict == score_to_verdict(result.score)
    assert len(result.details["view_probabilities"]) == 3
    assert result.details["training_metrics"]["val_accuracy"] == 0.9
    # Second call must reuse the Singleton-cached model.
    assert ModelManager().is_loaded(detector.model_key)


def test_corrupt_image_returns_error(tmp_path):
    detector = AICNNDetector(weights_path=_checkpoint(tmp_path, "cnn"))
    result = detector.analyze(b"definitely-not-an-image")
    assert result.status == DetectorStatus.ERROR


def test_checkpoint_architecture_mismatch_is_rejected(tmp_path):
    path = _checkpoint(tmp_path, "cnn")
    with pytest.raises(ValueError):
        load_checkpoint(path, expected_arch="lstm")
    result = AISecondaryDetector(weights_path=path).analyze(encode(natural_like_image(64)))
    assert result.status == DetectorStatus.ERROR


@pytest.mark.parametrize(
    "score,expected",
    [
        (0.95, VerdictLevel.AI_DETECTED),
        (0.70, VerdictLevel.AI_DETECTED),
        (0.6, VerdictLevel.SUSPICIOUS),
        (0.2, VerdictLevel.CLEAN),
    ],
)
def test_score_to_verdict_thresholds(score, expected):
    assert score_to_verdict(score) == expected


def test_preprocess_and_views_shapes():
    rgb = natural_like_image(80)[:60]  # non-square
    views = tta_views(rgb)
    assert [v.shape[:2] for v in views] == [(60, 80), (60, 80), (60, 60)]
    arr = preprocess(rgb, 32)
    assert arr.shape == (3, 32, 32)
    assert arr.dtype == np.float32


@pytest.mark.parametrize("arch", ["cnn", "lstm"])
def test_models_output_one_logit_per_image(arch):
    model = build_model(arch, 32).eval()
    with torch.no_grad():
        out = model(torch.zeros(4, 3, 32, 32))
    assert out.shape == (4,)
