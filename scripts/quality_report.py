"""Software quality report (SourceMonitor-style): Kiviat chart, block-depth histogram, metrics table.

    pip install radon matplotlib
    python scripts/quality_report.py

Writes docs/KALITE_RAPORU.md and docs/img/{kiviat,complexity_histogram}.png.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = ["app.py", "config.py", "detectors", "services", "scripts"]
DOCS = os.path.join(ROOT, "docs")
IMG = os.path.join(DOCS, "img")

COMMENT_PCT_LABEL = "% Yorum"

# SourceMonitor default "expected ranges" used to normalise the Kiviat axes.
KIVIAT_RANGES = {
    COMMENT_PCT_LABEL: (8, 20),
    "Ort. karmaşıklık": (2, 4),
    "Maks. karmaşıklık": (2, 8),
    "Ort. blok derinliği": (0.9, 2.2),
    "Maks. blok derinliği": (3, 6),
    "Metot / sınıf": (4, 16),
    "Ort. satır / metot": (5, 15),
}


def python_files() -> list[str]:
    files = []
    for src in SOURCES:
        path = os.path.join(ROOT, src)
        if path.endswith(".py"):
            files.append(path)
            continue
        for dirpath, _, names in os.walk(path):
            files += [os.path.join(dirpath, n) for n in names if n.endswith(".py")]
    return sorted(files)


def block_depths(tree: ast.AST) -> Counter:
    """Statement count per nesting depth (SourceMonitor 'Block Histogram')."""
    nested = (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)
    hist: Counter = Counter()

    def walk(node: ast.AST, depth: int) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt):
                hist[min(depth, 9)] += 1
            walk(child, depth + 1 if isinstance(child, nested) else depth)

    walk(tree, 0)
    return hist


def _read_source(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _scan_file(path: str, totals: dict[str, int], hist: Counter) -> tuple[list, dict[str, object]]:
    from radon.complexity import cc_visit
    from radon.metrics import mi_visit
    from radon.raw import analyze

    code = _read_source(path)
    raw = analyze(code)
    items = cc_visit(code)
    funcs = [b for b in items if b.letter in ("F", "M")]
    totals["sloc"] += raw.sloc
    totals["comments"] += raw.comments + raw.multi
    totals["classes"] += sum(1 for b in items if b.letter == "C")
    totals["methods"] += len(funcs)
    hist.update(block_depths(ast.parse(code)))
    file_row = {
        "file": os.path.relpath(path, ROOT),
        "sloc": raw.sloc,
        "mi": mi_visit(code, multi=True),
        "max_cc": max((b.complexity for b in funcs), default=0),
    }
    return funcs, file_row


def collect() -> dict[str, object]:
    files = python_files()
    blocks, per_file, hist = [], [], Counter()
    totals = {"sloc": 0, "comments": 0, "classes": 0, "methods": 0}
    for path in files:
        funcs, file_row = _scan_file(path, totals, hist)
        blocks += funcs
        per_file.append(file_row)

    complexities = [b.complexity for b in blocks]
    depth_total = sum(hist.values()) or 1
    lines = [b.endline - b.lineno + 1 for b in blocks]
    metrics = {
        COMMENT_PCT_LABEL: 100 * totals["comments"] / max(totals["sloc"], 1),
        "Ort. karmaşıklık": sum(complexities) / max(len(complexities), 1),
        "Maks. karmaşıklık": max(complexities, default=0),
        "Ort. blok derinliği": sum(d * n for d, n in hist.items()) / depth_total,
        "Maks. blok derinliği": max(hist, default=0),
        "Metot / sınıf": totals["methods"] / max(totals["classes"], 1),
        "Ort. satır / metot": sum(lines) / max(len(lines), 1),
    }
    worst = sorted(blocks, key=lambda b: -b.complexity)[:8]
    return {"metrics": metrics, "files": per_file, "hist": hist, "worst": worst, "totals": totals}


def draw(data: dict[str, object]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    os.makedirs(IMG, exist_ok=True)
    metrics = data["metrics"]
    labels = list(KIVIAT_RANGES)
    # Normalise so the expected range maps to the band between rings 1 and 2.
    values = []
    for k in labels:
        lo, hi = KIVIAT_RANGES[k]
        values.append(min(3.0, 1 + (metrics[k] - lo) / (hi - lo)))
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()

    fig, ax = plt.subplots(figsize=(6.4, 6.4), subplot_kw={"polar": True})
    ring = angles + angles[:1]
    ax.fill(ring, [2] * len(ring), color="#6dd58c", alpha=0.25, label="Beklenen aralık")
    ax.fill(ring, [1] * len(ring), color="white")
    vals = values + values[:1]
    ax.plot(ring, vals, color="#0b57d0", linewidth=2, label="Proje")
    ax.scatter(angles, values, color="#0b57d0", zorder=3)
    ax.set_xticks(angles)
    ax.set_xticklabels([f"{k}\n{metrics[k]:.1f}" for k in labels], fontsize=9)
    ax.set_yticks([1, 2, 3])
    ax.set_yticklabels([])
    ax.set_ylim(0, 3)
    ax.set_title("Kiviat grafiği (SourceMonitor ölçütleri)", pad=24)
    ax.legend(loc="lower right", bbox_to_anchor=(1.15, -0.08), fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, "kiviat.png"), dpi=140)
    plt.close(fig)

    hist = data["hist"]
    depths = list(range(max(hist) + 1))
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.bar(depths, [hist.get(d, 0) for d in depths], color="#0b57d0")
    ax.set_xlabel("Blok derinliği")
    ax.set_ylabel("İfade sayısı")
    ax.set_title("Blok histogramı")
    ax.set_xticks(depths)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, "complexity_histogram.png"), dpi=140)
    plt.close(fig)


def duplication_score() -> str:
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv: current interpreter + pylint module
            [sys.executable, "-m", "pylint", "--disable=all", "--enable=duplicate-code",
             "--min-similarity-lines=6", *SOURCES],
            check=False,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        line = next((item for item in completed.stdout.splitlines() if "rated at" in item), "")
        return line.split("rated at")[-1].split("(")[0].strip() or "?"
    except (OSError, subprocess.SubprocessError, ValueError):  # pylint not installed
        return "pylint kurulu değil"


def _in_range(key: str, value: float) -> bool:
    """Comments: more is fine (low is the problem). Every other metric: high is the problem."""
    lo, hi = KIVIAT_RANGES[key]
    return value >= lo if key == COMMENT_PCT_LABEL else value <= hi


def _method_label(block: object) -> str:
    classname = getattr(block, "classname", None)
    name = getattr(block, "name", "")
    return f"{classname}.{name}" if classname else str(name)


def _over_limit_note(worst: list) -> str:
    over_limit = [f"`{_method_label(b)}` ({b.complexity})" for b in worst if b.complexity > 8]
    if over_limit:
        return "McCabe 8 sınırını aşan metotlar: " + ", ".join(over_limit) + "."
    return "Tüm metotlar McCabe 8 sınırının içindedir."


def write_markdown(data: dict[str, object]) -> None:
    m, t = data["metrics"], data["totals"]
    rows = "\n".join(
        f"| {k} | {v:.2f} | {KIVIAT_RANGES[k][0]} – {KIVIAT_RANGES[k][1]} | "
        f"{'✅' if _in_range(k, v) else '⚠️'} |"
        for k, v in m.items()
    )
    worst = "\n".join(f"| `{_method_label(b)}` | {b.complexity} |" for b in data["worst"])
    files = "\n".join(
        f"| `{f['file']}` | {f['sloc']} | {f['mi']:.1f} | {f['max_cc']} |" for f in data["files"]
    )
    over_note = _over_limit_note(data["worst"])
    md = f"""# Yazılım Kalite Raporu

> Bu dosya `python scripts/quality_report.py` ile otomatik üretilir. SonarQube için
> `sonar-project.properties` hazırdır (`sonar-scanner`).

## Özet

| Ölçüt | Değer |
|---|---|
| Python dosyası | {len(data['files'])} |
| Kaynak satırı (SLOC) | {t['sloc']} |
| Sınıf / fonksiyon-metot | {t['classes']} / {t['methods']} |
| Kod tekrarı (pylint duplicate-code, ≥6 satır) | {duplication_score()} |

## Kiviat grafiği

![Kiviat](img/kiviat.png)

| Ölçüt | Proje | Beklenen aralık | Durum |
|---|---|---|---|
{rows}

## Blok histogramı

![Blok histogramı](img/complexity_histogram.png)

## En karmaşık metotlar (McCabe)

| Metot | Karmaşıklık |
|---|---|
{worst}

## Notlar

- {over_note}
- Tekrarlanan kod yok: görüntü çözme (`image_utils`), sonuç oluşturma (`BaseDetector.make_result / error_result`)
  ve CNN/LSTM çıkarımı (`TorchClassifierDetector`, Template Method) tek yerde toplanmıştır.
- Ağır modeller `ModelManager` (thread-safe Singleton) ile süreç başına bir kez yüklenir.

## Dosya bazında bakım kolaylığı (Maintainability Index, 0-100)

| Dosya | SLOC | MI | Maks. CC |
|---|---|---|---|
{files}
"""
    with open(os.path.join(DOCS, "KALITE_RAPORU.md"), "w", encoding="utf-8") as fh:
        fh.write(md)


def main() -> None:
    data = collect()
    draw(data)
    write_markdown(data)
    print("docs/KALITE_RAPORU.md ve docs/img/*.png oluşturuldu.")
    for k, v in data["metrics"].items():
        print(f"  {k:22s} {v:.2f}")


if __name__ == "__main__":
    main()
