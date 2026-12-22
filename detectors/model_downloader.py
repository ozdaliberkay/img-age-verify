"""Downloads pretrained model files on first use and verifies them by SHA-256.

Keeping URLs and checksums in one registry means weights never need to be committed to git
(they are large and git-ignored) while every install still gets byte-identical files.
"""

from __future__ import annotations

import hashlib
import os
import urllib.request
from dataclasses import dataclass
from typing import Dict

from config import Config

_AGE_REPO = "https://raw.githubusercontent.com/smahesh29/Gender-and-Age-Detection/master"


@dataclass(frozen=True)
class ModelFile:
    filename: str
    url: str
    sha256: str


MODEL_FILES: Dict[str, ModelFile] = {
    # OpenCV ResNet-10 SSD face detector (TensorFlow export)
    "face_model": ModelFile(
        "opencv_face_detector_uint8.pb",
        f"{_AGE_REPO}/opencv_face_detector_uint8.pb",
        "5c71d752ef2cbf2f457ac82fdd580fcb2522fd04c5efdaed18eb6d9e2843fbed",
    ),
    "face_config": ModelFile(
        "opencv_face_detector.pbtxt",
        f"{_AGE_REPO}/opencv_face_detector.pbtxt",
        "2e2c720657684a43c7c99f321cd872138aa3e68cb036f6103c1d8a4f732608e0",
    ),
    # Levi & Hassner (2015) age classification CNN, Adience dataset, 8 age groups (Caffe)
    "age_model": ModelFile(
        "age_net.caffemodel",
        f"{_AGE_REPO}/age_net.caffemodel",
        "6dde5d07df5ca1d66ff39e525693f05ccfb9d2c437e188fdd1a10d42e57fabd6",
    ),
    "age_config": ModelFile(
        "age_deploy.prototxt",
        f"{_AGE_REPO}/age_deploy.prototxt",
        "af2a268d12bda7821140461319828a8560ce7739db9568d6b3827a60487a6333",
    ),
    # MiVOLO v2 age regression (Apache-2.0), ONNX export of iitolstykh/mivolo_v2
    "mivolo_age_model": ModelFile(
        "mivolo_v2_age.onnx",
        "https://huggingface.co/Sam-Apostel/mivolo-v2-age-onnx/resolve/main/mivolo_v2_age.onnx",
        "2db5e05be33b3f120518a86f29a4a65eb0a01c2967219b8787a7dead9b796951",
    ),
}


class ModelDownloadError(RuntimeError):
    """Raised when a model file is missing and cannot be downloaded or fails verification."""


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_model_file(key: str, model_dir: str | None = None, allow_download: bool | None = None) -> str:
    """Return the local path of a registered model file, downloading it if necessary."""
    spec = MODEL_FILES[key]
    model_dir = model_dir or Config.MODEL_DIR
    allow_download = Config.AGE_MODEL_AUTO_DOWNLOAD if allow_download is None else allow_download
    path = os.path.join(model_dir, spec.filename)
    if os.path.isfile(path):
        if _sha256(path) == spec.sha256:
            return path
        if not allow_download:
            raise ModelDownloadError(
                f"Model dosyası bozuk (SHA-256 uyuşmuyor): {spec.filename}. "
                "Yeniden indirmek için: python scripts/download_models.py"
            )
        # A truncated or modified local copy is replaced by a verified download.
        os.remove(path)
    if not allow_download:
        raise ModelDownloadError(
            f"Model dosyası eksik: {spec.filename}. İndirmek için: python scripts/download_models.py"
        )

    os.makedirs(model_dir, exist_ok=True)
    tmp_path = path + ".part"
    try:
        urllib.request.urlretrieve(spec.url, tmp_path)  # noqa: S310 - fixed https URL from registry
    except Exception as exc:
        raise ModelDownloadError(f"{spec.filename} indirilemedi: {exc}") from exc
    actual = _sha256(tmp_path)
    if actual != spec.sha256:
        os.remove(tmp_path)
        raise ModelDownloadError(f"{spec.filename} doğrulanamadı (SHA-256 uyuşmuyor).")
    os.replace(tmp_path, path)
    return path
