"""White-box tests for the weighted soft-voting VerdictEngine."""

from __future__ import annotations

from detectors import DetectorResult, DetectorStatus, VerdictLevel
from services.verdict_engine import VerdictEngine

WEIGHTS = {"ai_cnn_detector": 0.5, "ai_secondary_detector": 0.3, "frequency_ai_detector": 0.2}


def _vote(detector_id, score, status=DetectorStatus.COMPLETED, verdict=VerdictLevel.CLEAN):
    return DetectorResult(detector_id, detector_id, "ai_detection", "v0.2", status, verdict, score=score)


def _metadata(verdict):
    return DetectorResult("metadata_ai_detector", "Metadata", "ai_detection", "v0.1",
                          DetectorStatus.COMPLETED, verdict, confidence=0.92)


def test_weighted_average_of_votes():
    out = VerdictEngine(WEIGHTS).combine([_vote("ai_cnn_detector", 0.9), _vote("ai_secondary_detector", 0.8),
                                          _vote("frequency_ai_detector", 0.2)])
    assert out["ai_probability"] == round(0.5 * 0.9 + 0.3 * 0.8 + 0.2 * 0.2, 4)
    assert out["verdict"] == "ai_detected"  # 0.45 + 0.24 + 0.04 = 0.73 >= 0.70


def test_missing_models_are_excluded_and_weights_renormalised():
    out = VerdictEngine(WEIGHTS).combine([
        _vote("ai_cnn_detector", None, status=DetectorStatus.NOT_READY, verdict=VerdictLevel.UNAVAILABLE),
        _vote("frequency_ai_detector", 0.3),
    ])
    assert out["ai_probability"] == 0.3
    assert out["verdict"] == "clean"
    assert [v["detector_id"] for v in out["votes"]] == ["frequency_ai_detector"]


def test_metadata_evidence_overrides_low_scores():
    out = VerdictEngine(WEIGHTS).combine([_metadata(VerdictLevel.AI_DETECTED), _vote("ai_cnn_detector", 0.1)])
    assert out["verdict"] == "ai_detected"
    assert out["metadata_evidence"] is True
    assert out["ai_probability"] == 0.92


def test_suspicious_metadata_upgrades_clean_average():
    out = VerdictEngine(WEIGHTS).combine([_metadata(VerdictLevel.SUSPICIOUS), _vote("ai_cnn_detector", 0.1)])
    assert out["verdict"] == "suspicious"


def test_no_active_modules():
    out = VerdictEngine(WEIGHTS).combine([])
    assert out["verdict"] == "unavailable"
    assert out["ai_probability"] is None


def _forgery(verdict, score):
    return DetectorResult("opencv_forgery_detector", "OpenCV", "forensics", "v0.2",
                          DetectorStatus.COMPLETED, verdict, score=score)


def test_copy_move_evidence_lifts_clean_average_to_suspicious():
    # US-2: AI models say "real" but SIFT/ORB/AKAZE found a pasted region -> never report "clean".
    weights = dict(WEIGHTS, opencv_forgery_detector=0.2)
    out = VerdictEngine(weights).combine([_vote("ai_cnn_detector", 0.1), _forgery(VerdictLevel.AI_DETECTED, 0.98)])
    assert out["verdict"] == "suspicious"


def test_clean_forensics_result_does_not_change_verdict():
    weights = dict(WEIGHTS, opencv_forgery_detector=0.2)
    out = VerdictEngine(weights).combine([_vote("ai_cnn_detector", 0.1), _forgery(VerdictLevel.CLEAN, 0.08)])
    assert out["verdict"] == "clean"
