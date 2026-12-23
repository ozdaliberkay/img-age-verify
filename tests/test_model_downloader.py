"""Model download checks: existing files are verified and corrupt copies are replaced."""

from __future__ import annotations

import hashlib

import pytest

from detectors import model_downloader
from detectors.model_downloader import ModelDownloadError, ModelFile, ensure_model_file

CONTENT = b"verified-model-bytes"


@pytest.fixture
def registered(monkeypatch, tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(CONTENT)
    spec = ModelFile("demo_model.bin", source.as_uri(), hashlib.sha256(CONTENT).hexdigest())
    monkeypatch.setitem(model_downloader.MODEL_FILES, "demo", spec)
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    return model_dir


def test_valid_existing_file_is_kept(registered):  # pylint: disable=redefined-outer-name
    path = registered / "demo_model.bin"
    path.write_bytes(CONTENT)
    assert ensure_model_file("demo", str(registered), allow_download=False) == str(path)


def test_corrupt_existing_file_is_downloaded_again(registered):  # pylint: disable=redefined-outer-name
    path = registered / "demo_model.bin"
    path.write_bytes(b"truncated")
    assert ensure_model_file("demo", str(registered), allow_download=True) == str(path)
    assert path.read_bytes() == CONTENT


def test_corrupt_existing_file_without_download_is_reported(registered):  # pylint: disable=redefined-outer-name
    (registered / "demo_model.bin").write_bytes(b"truncated")
    with pytest.raises(ModelDownloadError, match="bozuk"):
        ensure_model_file("demo", str(registered), allow_download=False)


def test_missing_file_is_downloaded_and_verified(registered):  # pylint: disable=redefined-outer-name
    path = ensure_model_file("demo", str(registered), allow_download=True)
    with open(path, "rb") as fh:
        assert fh.read() == CONTENT


def test_http_download_scheme_is_rejected(monkeypatch, tmp_path):
    spec = ModelFile("blocked.bin", "http://example.invalid/blocked.bin", hashlib.sha256(CONTENT).hexdigest())
    monkeypatch.setitem(model_downloader.MODEL_FILES, "blocked", spec)
    with pytest.raises(ModelDownloadError, match="şema"):
        ensure_model_file("blocked", str(tmp_path), allow_download=True)
