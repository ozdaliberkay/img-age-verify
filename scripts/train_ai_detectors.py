"""US-3: Train the CNN and Bi-LSTM AI-generated image detectors.

Expected dataset layout (same as the public CIFAKE dataset on Kaggle):

    <data>/train/REAL/*.jpg   <data>/train/FAKE/*.jpg
    <data>/test/REAL/*.jpg    <data>/test/FAKE/*.jpg

Usage examples:

    python scripts/train_ai_detectors.py --data ~/datasets/cifake
    python scripts/train_ai_detectors.py --data ~/datasets/cifake --arch cnn --epochs 8 --limit 20000

Weights are written to models/ai_cnn.pt and models/ai_lstm.pt (picked up automatically by the app),
plus a JSON metrics report for the project documentation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import Config  # noqa: E402  # pylint: disable=wrong-import-position
from detectors.ai_models import ARCHITECTURES, build_model, preprocess, save_checkpoint  # noqa: E402  # pylint: disable=wrong-import-position

CLASSES = {"REAL": 0.0, "FAKE": 1.0}
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


def list_split(data_dir: str, split: str, limit: int | None) -> list[tuple[str, float]]:
    """Return (path, label) pairs for one split, balanced by taking up to `limit` files per class."""
    items: list[tuple[str, float]] = []
    for cls_name, label in CLASSES.items():
        folder = os.path.join(data_dir, split, cls_name)
        if not os.path.isdir(folder):
            raise SystemExit(f"Klasör bulunamadı: {folder}")
        files = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXTS))
        if limit:
            files = files[:limit]
        items += [(os.path.join(folder, f), label) for f in files]
    return items


def load_tensors(items: list[tuple[str, float]], size: int):
    """Load and preprocess every image into memory (CIFAKE at 32px is ~1 GB as float32 for 100k)."""
    import torch

    xs = np.empty((len(items), 3, size, size), dtype=np.float32)
    ys = np.empty(len(items), dtype=np.float32)
    for i, (path, label) in enumerate(items):
        with Image.open(path) as img:
            xs[i] = preprocess(np.asarray(img.convert("RGB")), size)
        ys[i] = label
    return torch.from_numpy(xs), torch.from_numpy(ys)


def evaluate(model, x, y, batch_size: int) -> dict[str, float]:
    """Accuracy, precision, recall and F1 for the FAKE class."""
    import torch

    model.eval()
    preds = []
    with torch.no_grad():
        for i in range(0, len(x), batch_size):
            preds.append(torch.sigmoid(model(x[i : i + batch_size])) >= 0.5)
    pred = torch.cat(preds).float()
    tp = float(((pred == 1) & (y == 1)).sum())
    tn = float(((pred == 0) & (y == 0)).sum())
    fp = float(((pred == 1) & (y == 0)).sum())
    fn = float(((pred == 0) & (y == 1)).sum())
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    return {
        "val_accuracy": round((tp + tn) / max(len(y), 1), 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(2 * precision * recall / max(precision + recall, 1e-9), 4),
        "confusion_matrix": {"tp": int(tp), "tn": int(tn), "fp": int(fp), "fn": int(fn)},
    }


def train_one(arch: str, data, args) -> dict[str, float]:
    import torch

    torch.manual_seed(args.seed)
    (x_train, y_train), (x_val, y_val) = data
    model = build_model(arch, args.size)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    loss_fn = torch.nn.BCEWithLogitsLoss()
    out_path = Config.AI_CNN_WEIGHTS if arch == "cnn" else Config.AI_LSTM_WEIGHTS
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    best: dict[str, float] = {"val_accuracy": -1.0}
    history = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        start = time.time()
        order = torch.randperm(len(x_train))
        total_loss = 0.0
        for i in range(0, len(order), args.batch_size):
            idx = order[i : i + args.batch_size]
            xb, yb = x_train[idx], y_train[idx]
            flip = torch.rand(len(xb)) < 0.5  # horizontal flip augmentation
            xb = torch.where(flip[:, None, None, None], xb.flip(3), xb)
            optimizer.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(idx)
        scheduler.step()

        metrics = evaluate(model, x_val, y_val, args.batch_size)
        metrics["train_loss"] = round(total_loss / len(order), 4)
        metrics["epoch"] = epoch
        history.append(metrics)
        print(
            f"[{arch}] epoch {epoch}/{args.epochs}  loss={metrics['train_loss']:.4f}  "
            f"val_acc={metrics['val_accuracy']:.4f}  f1={metrics['f1']:.4f}  ({time.time() - start:.0f}s)"
        )
        if metrics["val_accuracy"] > best["val_accuracy"]:
            best = dict(metrics)
            save_checkpoint(model, out_path, arch, args.size, best)

    print(f"[{arch}] en iyi doğrulama doğruluğu {best['val_accuracy']:.4f} -> {out_path}")
    return {"best": best, "history": history, "weights": os.path.relpath(out_path, ROOT)}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="US-3 CNN / Bi-LSTM AI görsel dedektörlerini eğitir.")
    parser.add_argument("--data", required=True, help="train/ ve test/ alt klasörlerini içeren veri seti klasörü")
    parser.add_argument("--arch", choices=[*ARCHITECTURES, "both"], default="both")
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--size", type=int, default=32, help="Model giriş boyutu (CIFAKE için 32)")
    parser.add_argument("--limit", type=int, default=None, help="Sınıf başına en fazla görsel (hızlı deneme için)")
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    val_limit = max(args.limit // 5, 1) if args.limit else None
    print("Veri yükleniyor...")
    data = (
        load_tensors(list_split(args.data, "train", args.limit), args.size),
        load_tensors(list_split(args.data, "test", val_limit), args.size),
    )
    print(f"Eğitim: {len(data[0][1])} görsel · Doğrulama: {len(data[1][1])} görsel")

    archs = ARCHITECTURES if args.arch == "both" else (args.arch,)
    report = {arch: train_one(arch, data, args) for arch in archs}
    report_path = os.path.join(Config.MODEL_DIR, "training_report.json")
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"Eğitim raporu: {report_path}")


if __name__ == "__main__":
    main()
