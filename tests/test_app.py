"""Integration tests for Flask routes and API responses."""

from __future__ import annotations

import io
import re

from PIL import Image, PngImagePlugin

from app import create_app


def _get_csrf_token(client) -> str:
    html = client.get("/").get_data(as_text=True)
    match = re.search(r'<meta name="csrf-token" content="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def test_index_and_health():
    app = create_app()
    client = app.test_client()

    res = client.get("/")
    assert res.status_code == 200
    assert "Görsel Doğrulama" in res.get_data(as_text=True)

    health = client.get("/api/health")
    assert health.status_code == 200
    data = health.get_json()
    assert data["status"] == "ok"
    assert data["version"] == "0.2.1"
    assert len(data["detectors"]) == 7
    detector_ids = {d["id"] for d in data["detectors"]}
    assert {"person_count_detector", "age_estimation_detector", "frequency_ai_detector"} <= detector_ids


def test_analyze_valid_ai_png():
    app = create_app()
    client = app.test_client()

    buf = io.BytesIO()
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Software", "Midjourney")
    Image.new("RGB", (80, 60)).save(buf, format="PNG", pnginfo=meta)
    buf.seek(0)

    token = _get_csrf_token(client)
    res = client.post(
        "/api/analyze",
        data={"image": (buf, "mj_sample.png")},
        headers={"X-CSRFToken": token},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["image"]["format"] == "PNG"
    assert payload["image"]["resolution"] == "80 × 60"
    assert payload["overall"]["verdict"] == "ai_detected"
    assert payload["overall"]["planned_detector_count"] == 0  # US-2 (SIFT/ORB/AKAZE) is now active
    forgery = next(r for r in payload["results"] if r["detector_id"] == "opencv_forgery_detector")
    assert forgery["status"] == "completed"  # flat 80x60 image: evaluated, but no vote (score None)
    assert payload["overall"]["metadata_evidence"] is True
    assert "people" in payload
    # Metadata is always active; person count is COMPLETED when the model loads, else ERROR.
    assert payload["overall"]["active_detector_count"] >= 1
    person = next(r for r in payload["results"] if r["detector_id"] == "person_count_detector")
    assert person["status"] in {"completed", "error"}
    if person["status"] == "completed":
        assert isinstance(person["details"]["person_count"], int)
        assert person["details"]["person_count"] >= 0


def test_analyze_invalid_file_returns_400():
    app = create_app()
    client = app.test_client()

    token = _get_csrf_token(client)
    res = client.post(
        "/api/analyze",
        data={"image": (io.BytesIO(b"corrupt"), "bad.txt")},
        headers={"X-CSRFToken": token},
        content_type="multipart/form-data",
    )
    assert res.status_code == 400
    assert "error" in res.get_json()
