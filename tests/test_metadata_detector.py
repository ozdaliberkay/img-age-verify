"""Unit tests for the v0.1 MetadataAIDetector and Singleton ModelManager."""

from __future__ import annotations

import io

from PIL import Image, PngImagePlugin

from detectors import DetectorStatus, MetadataAIDetector, ModelManager, VerdictLevel


def test_clean_png_returns_clean_verdict():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(10, 20, 30)).save(buf, format="PNG")
    detector = MetadataAIDetector()

    result = detector.analyze(buf.getvalue())
    assert result.status == DetectorStatus.COMPLETED
    assert result.verdict == VerdictLevel.CLEAN


def test_png_with_stable_diffusion_parameters_detected():
    buf = io.BytesIO()
    meta = PngImagePlugin.PngInfo()
    meta.add_text(
        "parameters",
        "a portrait of a cat\nNegative prompt: blurry\nSteps: 25, Sampler: Euler a, "
        "CFG scale: 7, Seed: 123456, Model hash: abcdef",
    )
    meta.add_text("Software", "AUTOMATIC1111")
    Image.new("RGB", (64, 64), color=(10, 20, 30)).save(buf, format="PNG", pnginfo=meta)

    detector = MetadataAIDetector()
    result = detector.analyze(buf.getvalue())

    assert result.status == DetectorStatus.COMPLETED
    assert result.verdict == VerdictLevel.AI_DETECTED
    assert result.confidence is not None
    assert result.confidence >= 0.7
    assert "AUTOMATIC1111 WebUI" in result.details["matched_signatures"]


def test_model_manager_singleton_and_cache():
    m1 = ModelManager()
    m2 = ModelManager()
    assert m1 is m2

    m1.clear()
    load_count = 0

    def loader():
        nonlocal load_count
        load_count += 1
        return {"model": "dummy"}

    first = m1.get_or_load("test_model", loader)
    second = m2.get_or_load("test_model", loader)
    assert first is second
    assert load_count == 1
    m1.clear()


def test_c2pa_binary_marker_with_chatgpt_detected():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(10, 20, 30)).save(buf, format="PNG")
    # Append simulated C2PA / JUMBF metadata bytes as produced by ChatGPT / OpenAI
    payload = buf.getvalue() + b"caBX\x00\x00c2pa\x00jumb\x00OpenAI\x00ChatGPT\x00Truepic\x00trainedAlgorithmicMedia"

    detector = MetadataAIDetector()
    result = detector.analyze(payload)

    assert result.status == DetectorStatus.COMPLETED
    assert result.verdict == VerdictLevel.AI_DETECTED
    assert result.details["has_c2pa"] is True
    assert "ChatGPT" in result.details["matched_signatures"]
    assert "OpenAI" in result.details["matched_signatures"]
