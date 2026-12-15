"""Download every pretrained model file in advance (useful before an offline demo).

    python scripts/download_models.py

The app also downloads them automatically on first use. CNN / LSTM weights are not downloaded:
they are produced by scripts/train_ai_detectors.py.
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from config import Config  # noqa: E402
from detectors.model_downloader import MODEL_FILES, ensure_model_file  # noqa: E402


def main() -> None:
    for key in MODEL_FILES:
        path = ensure_model_file(key, allow_download=True)
        print(f"✓ {key:12s} {os.path.relpath(path, ROOT)}")

    try:
        from ultralytics import YOLO

        YOLO(Config.PERSON_DETECT_MODEL)
        print(f"✓ yolo         {Config.PERSON_DETECT_MODEL}")
    except Exception as exc:  # pragma: no cover - network dependent
        print(f"! YOLO modeli indirilemedi: {exc}")

    for label, path in (("CNN", Config.AI_CNN_WEIGHTS), ("Bi-LSTM", Config.AI_LSTM_WEIGHTS)):
        state = "hazır" if os.path.isfile(path) else "yok -> python scripts/train_ai_detectors.py --data <klasör>"
        print(f"• {label:12s} {state}")


if __name__ == "__main__":
    main()
