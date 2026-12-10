#!/usr/bin/env python3
"""전체 구조 무결성 확인과 Train L=100 탐색. Test 특징/점수는 계산하지 않습니다."""

import csv
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

from extract_features import FEATURES, extract

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/eda"


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = read(ROOT / "data/processed/human_vs_computer.csv")
    original_hash = hashlib.sha256((ROOT / "data/processed/human_vs_computer.csv").read_bytes()).hexdigest()
    split_report = json.loads((ROOT / "metadata/split_report.json").read_text())
    assert original_hash == split_report["source_sha256"]
    digits = [f"digit_{i:03d}" for i in range(1, 201)]
    missing = sum(row.get(k) in (None, "") for row in rows for k in row)
    invalid = sum(not row[k].isdigit() or not 1 <= int(row[k]) <= 9 for row in rows for k in digits)
    assert missing == invalid == 0
    sequences = [tuple(int(row[k]) for k in digits) for row in rows]
    audit = {"rows": len(rows), "columns": len(rows[0]), "digit_columns": len(digits),
             "metadata_columns": 5, "label_counts": dict(Counter(r["label"] for r in rows)),
             "missing_cells": missing, "invalid_digit_cells": invalid,
             "duplicate_sequences": len(rows) - len(set(sequences)),
             "source_sha256": original_hash,
             "scope": "All-data structural checks only; descriptive features use Train only."}
    # 고정 분할을 재생성하지 않고 기존 파일 해시와 행 수를 확인한다.
    split_rows = {name: read(ROOT / f"data/splits/{name}.csv") for name in ("train", "valid")}
    for name, part in split_rows.items():
        assert hashlib.sha256((ROOT / f"data/splits/{name}.csv").read_bytes()).hexdigest() == split_report["splits"][name]["sha256"]
        assert len(part) == split_report["splits"][name]["rows"]
    # Test 파일에는 특징 계산을 하지 않고 기존 분할의 해시만 확인한다.
    assert hashlib.sha256((ROOT / "data/splits/test.csv").read_bytes()).hexdigest() == split_report["splits"]["test"]["sha256"]
    audit["unchanged_split_hashes"] = True
    train = read(ROOT / "data/features/train_L100.csv")
    values = {label: np.array([[float(r[k]) for k in FEATURES] for r in train if int(r["label"]) == label]) for label in (0, 1)}
    summary = []
    for label in (1, 0):
        for i, feature in enumerate(FEATURES):
            x = values[label][:, i]
            summary.append(dict(label=label, source="사람" if label else "컴퓨터", feature=feature,
                                n=len(x), mean=float(x.mean()), std=float(x.std(ddof=1)),
                                median=float(np.median(x)), q1=float(np.quantile(x, .25)),
                                q3=float(np.quantile(x, .75)), min=float(x.min()), max=float(x.max())))
    with (OUT / "train_L100_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0])); w.writeheader(); w.writerows(summary)
    # 다른 구현(NumPy 배열)으로 저장된 모든 Train/Valid 특징과 교차 확인한다.
    checked = 0
    for split, part in split_rows.items():
        for length in (20, 50, 100):
            x = np.array([[int(r[f"digit_{i:03d}"]) for i in range(1, length + 1)] for r in part])
            y = np.array([[float(r[k]) for k in FEATURES] for r in read(ROOT / f"data/features/{split}_L{length}.csv")])
            dif = np.diff(x, axis=1)
            freq = np.stack([(x == d).mean(axis=1) for d in range(1, 10)], axis=1)
            codes = (x[:, :-1] - 1) * 9 + x[:, 1:] - 1
            expected = np.column_stack(((dif == 0).mean(axis=1), (x[:, 2:] == x[:, :-2]).mean(axis=1),
                        (np.abs(dif) == 1).mean(axis=1), np.abs(freq - 1/9).sum(axis=1)/2,
                        1 - np.array([len(np.unique(c)) for c in codes])/(length - 1), np.abs(dif).mean(axis=1)))
            assert np.allclose(y, expected, rtol=0, atol=1e-12)
            checked += y.size
    # 손으로 검산 가능한 경계 사례.
    assert extract([1, 1, 1])["repeat_rate"] == 1
    assert extract([1, 2, 1, 2])["lag2_repeat_rate"] == 1
    assert extract([1, 2, 1, 2])["pair_repeat_rate"] == 1/3
    assert extract([1, 2, 3, 4, 5, 6, 7, 8, 9])["frequency_imbalance"] == 0
    report = {"analysis_date": "2026-12-10", "length": 100, "eda_split": "train",
              "n_each_class": {str(k): len(v) for k, v in values.items()}, "audit": audit,
              "features": summary, "independent_feature_values_checked": checked,
              "validation": "passed", "preprocessing_fitted": False, "models_trained": False,
              "test_feature_statistics_or_predictions": False,
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "matplotlib": matplotlib.__version__}}
    (OUT / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    available = {f.name for f in font_manager.fontManager.ttflist}
    for font in ("AppleGothic", "NanumGothic", "Noto Sans CJK KR", "Arial Unicode MS"):
        if font in available:
            plt.rcParams["font.family"] = font
            break
    else:
        raise RuntimeError("한글 표시용 글꼴이 필요합니다.")
    plt.rcParams.update({"axes.unicode_minus": False, "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    colors = {1: "#336B87", 0: "#9C7956"}
    names = {1: "사람", 0: "컴퓨터"}
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    max_count = int(np.ceil(max(v[:, 0].max() for v in values.values()) * 99))
    bins = np.arange(-.5, max_count + 3, 2) / 99 * 100
    for label in (1, 0):
        x = values[label][:, 0]*100
        ax.hist(x, bins=bins, alpha=.48, color=colors[label], label=f"{names[label]} (n=498, 평균 {x.mean():.2f}%)", edgecolor="white", linewidth=.4)
        ax.axvline(x.mean(), color=colors[label], linestyle="--", linewidth=1.4)
    ax.axvline(100/9, color="#4b5563", linestyle=":", label="독립 균등 난수 기대값 11.11%")
    ax.set(title="그림 1. 같은 숫자의 연속 반복률 분포", xlabel="연속 반복률 (%)", ylabel="숫자열 수 (개)")
    ax.legend(frameon=False, fontsize=9)
    ax.text(0, -0.23, "Train 996개만 사용. 숫자열 앞 100개, 인접 비교 99쌍. 분포의 겹침은 오분류 가능성을 뜻함.", transform=ax.transAxes, fontsize=8.5, color="#4b5563")
    ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True)
    fig.savefig(OUT / "01_repeat_rate.png", dpi=180, bbox_inches="tight"); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    data = [values[k][:, 3]*100 for k in (1, 0)]
    boxes = ax.boxplot(data, tick_labels=["사람 (n=498)", "컴퓨터 (n=498)"], widths=.42, patch_artist=True,
                       medianprops={"color":"#111827", "linewidth":1.5}, flierprops={"marker":".","markersize":3,"alpha":.4})
    for box, label in zip(boxes["boxes"], (1,0)): box.set(facecolor=colors[label], alpha=.45)
    for pos, x in enumerate(data, 1):
        ax.scatter([pos], [x.mean()], marker="D", color="#111827", s=24, zorder=4)
        ax.annotate(f"평균 {x.mean():.2f}%\n중앙값 {np.median(x):.2f}%", (pos+.25, x.mean()), fontsize=9, va="center")
    ax.set(title="그림 2. 숫자별 사용 빈도의 불균형", ylabel="빈도 불균형 (총변동거리, %)", ylim=(0, max(max(x) for x in data)*1.18))
    ax.text(0, -.22, "Train, L=100. 0%면 9개 숫자의 비율이 균등. 상자는 25~75%, 수염은 1.5 IQR, 점은 극단값, ◆는 평균.", transform=ax.transAxes, fontsize=8.3, color="#4b5563")
    ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True)
    fig.savefig(OUT / "02_frequency_imbalance.png", dpi=180, bbox_inches="tight"); plt.close(fig)
    print(json.dumps({"audit": audit, "summary": summary, "independent_values_checked": checked}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
