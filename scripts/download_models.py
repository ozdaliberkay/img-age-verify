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

from config import Config  # noqa: E402  # pylint: disable=wrong-import-position
from detectors.model_downloader import MODEL_FILES, ensure_model_file  # noqa: E402  # pylint: disable=wrong-import-position


def main() -> int:
    failed = False
    for key in MODEL_FILES:
        try:
            path = ensure_model_file(key, allow_download=True)
            print(f"✓ {key:16s} {os.path.relpath(path, ROOT)}", flush=True)
        except Exception as exc:  # pylint: disable=broad-exception-caught  # network dependent; report and continue
            # ModelDownloadError and unexpected loader failures are both reported to the operator.
            failed = True
            print(f"! {key:16s} indirilemedi: {exc}", flush=True)

    try:
        from ultralytics import YOLO

        YOLO(Config.PERSON_DETECT_MODEL)
        print(f"✓ {'yolo':16s} {Config.PERSON_DETECT_MODEL}", flush=True)
    except Exception as exc:  # pylint: disable=broad-exception-caught  # pragma: no cover - network dependent
        failed = True
        print(f"! YOLO modeli indirilemedi: {exc}", flush=True)

    for label, path in (("CNN", Config.AI_CNN_WEIGHTS), ("Bi-LSTM", Config.AI_LSTM_WEIGHTS)):
        if os.path.isfile(path):
            state = "hazır"
        else:
            failed = True
            state = (
                "yok -> CIFAKE veri setini indirip eğitin: "
                "python scripts/train_ai_detectors.py --data <CIFAKE_klasörü>"
            )
        print(f"• {label:16s} {state}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
