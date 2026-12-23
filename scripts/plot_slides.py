"""저장된 Train·Valid 결과로 발표 슬라이드에 넣을 그림을 만든다."""

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter

from modeling import ROOT, load_features, read_json
from plot_models import style


OUT = ROOT / "results/presentation"
NAVY = "#142D3B"
CREAM = "#F5F3ED"
CORAL = "#E56F51"
MINT = "#BDE5D0"
GRAY = "#72818A"
GRID = "#DBDED8"


def finish(fig, name, background=CREAM):
    fig.savefig(OUT / name, dpi=180, bbox_inches="tight", facecolor=background)
    plt.close(fig)


def repeat_distribution():
    frame = load_features("train", 100)
    fig, ax = plt.subplots(figsize=(10.5, 5.6), layout="constrained")
    ax.set_facecolor(CREAM)
    bins = np.arange(-0.5, 31.5, 1)
    for label, name, color in ((1, "사람", CORAL), (0, "컴퓨터", NAVY)):
        values = frame.loc[frame["label"] == label, "repeat_rate"] * 100
        ax.hist(values, bins=bins, label=name, color=color, alpha=0.75)
    ax.set(xlim=(-0.5, 30.5), xlabel="같은 숫자가 연달아 나온 비율 (%)",
           ylabel="숫자열 수", xticks=range(0, 31, 5))
    ax.spines[["left", "bottom"]].set_color(GRAY)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right", fontsize=18)
    clipped = int(((frame["label"] == 1) & (frame["repeat_rate"] * 100 > 30)).sum())
    fig.text(0.98, -0.025, f"30% 초과 사람 표본 {clipped}개는 표시 범위 밖",
             ha="right", color=GRAY, fontsize=12)
    finish(fig, "repeat_distribution.png")


def model_comparison(rows):
    fig, ax = plt.subplots(figsize=(10.0, 6.6), layout="constrained")
    ax.set_facecolor(CREAM)
    values = [100 * row["balanced_accuracy"] for row in rows]
    names = ["모두 컴퓨터" if row["key"] == "none" else row["name"] for row in rows]
    colors = [CORAL if row["key"] == "svm" else NAVY if row["kind"] == "model" else "#A8B2B7"
              for row in rows]
    bars = ax.barh(names, values, height=0.64, color=colors)
    ax.bar_label(bars, [f"{value:.2f}%" for value in values], padding=8, fontsize=16)
    ax.invert_yaxis()
    ax.set(xlim=(0, 110), xticks=range(0, 101, 25), xlabel="Valid 균형 정확도 (%)")
    ax.spines[["left", "bottom"]].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    finish(fig, "model_comparison.png")


def tree_depth(rows):
    fig, ax = plt.subplots(figsize=(10.8, 5.7), layout="constrained")
    ax.set_facecolor(CREAM)
    x = list(range(len(rows)))
    for part, name, color in (("train", "Train", NAVY), ("valid", "Valid", CORAL)):
        ax.plot(x, [r[part] for r in rows], marker="o", ms=8, linewidth=3,
                color=color, label=name)
    ax.set(xticks=x, xticklabels=[r["depth"] or "제한 없음" for r in rows],
           xlabel="결정 트리 최대 깊이", ylabel="균형 정확도", ylim=(0.875, 1.012))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.spines[["left", "bottom"]].set_color(GRAY)
    ax.legend(frameon=False, ncols=2, loc="upper left", fontsize=18)
    finish(fig, "tree_depth.png")


def confusion_matrix(metrics):
    fig, ax = plt.subplots(figsize=(7.4, 6.1), layout="constrained")
    ax.set_facecolor(NAVY)
    values = np.array([[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]])
    for row, col in np.ndindex(values.shape):
        correct = row == col
        ax.add_patch(plt.Rectangle((col - 0.5, row - 0.5), 1, 1,
                                  facecolor=MINT if correct else CORAL))
        ax.text(col, row, str(values[row, col]), ha="center", va="center",
                fontsize=46, color=NAVY)
    ax.set(xlim=(-0.5, 1.5), ylim=(1.5, -0.5), xticks=[0, 1], yticks=[0, 1],
           xticklabels=["컴퓨터", "사람"], yticklabels=["컴퓨터", "사람"],
           xlabel="예측 출처", ylabel="실제 출처", aspect="equal")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors=CREAM, length=0, pad=14, labelsize=22)
    ax.xaxis.label.set_color(CREAM)
    ax.yaxis.label.set_color(CREAM)
    ax.xaxis.labelpad = 14
    ax.yaxis.labelpad = 18
    finish(fig, "confusion_matrix.png", NAVY)


def main():
    style()
    plt.rcParams.update({"font.size": 17, "text.color": NAVY, "axes.labelcolor": NAVY,
                         "xtick.color": GRAY, "ytick.color": NAVY})
    OUT.mkdir(parents=True, exist_ok=True)
    valid = read_json(ROOT / "results/modeling/validation.json")
    repeat_distribution()
    model_comparison(valid["scoreboard"])
    tree_depth(valid["depths"])
    confusion_matrix(valid["valid"])


if __name__ == "__main__":
    main()
