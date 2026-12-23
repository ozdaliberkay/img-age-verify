"""Generate sample images for the manual US-2 test cases (docs/STD_US2_KLASIK_SAHTECILIK.md).

    python scripts/make_forgery_samples.py            # writes to samples/us2/

The images are synthetic (no copyrighted photos) and deterministic (fixed seeds), so every team
member gets exactly the same files when running the STD test cases through the web UI.
"""

from __future__ import annotations

import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tests.helpers import (  # noqa: E402  # pylint: disable=wrong-import-position
    encode,
    encode_jpeg,
    paste_copy,
    paste_rotated_copy,
    textured_image,
)

OUT_DIR = os.path.join(ROOT, "samples", "us2")


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    clean = textured_image(seed=3)
    samples = {
        "tc201_temiz.png": encode(clean),
        "tc202_kopya.png": encode(paste_copy(textured_image(seed=0), (80, 60), (320, 300), 110)),
        "tc202b_sola_kopya.png": encode(paste_copy(textured_image(seed=3), (320, 300), (80, 60), 110)),
        "tc203_kopya_jpeg85.jpg": encode_jpeg(paste_copy(textured_image(seed=1), (80, 60), (320, 300), 110), 85),
        "tc204_dondurulmus_kopya.png": encode(paste_rotated_copy(textured_image(seed=2), angle=30)),
        "tc205_duz_renk.png": encode(np.full((240, 320, 3), 90, np.uint8)),
    }
    for name, data in samples.items():
        with open(os.path.join(OUT_DIR, name), "wb") as fh:
            fh.write(data)
    with open(os.path.join(OUT_DIR, "tc206_bozuk.png"), "wb") as fh:
        fh.write(b"bu bir resim degil")
    print(f"{len(samples) + 1} örnek dosya yazıldı: {OUT_DIR}")


if __name__ == "__main__":
    main()
