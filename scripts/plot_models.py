"""저장된 실험 수치로 보고서와 발표용 그림을 생성한다."""

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.ticker import PercentFormatter

from modeling import FEATURE_NAMES, OUT, read_json

BLUE = "#265C77"
BROWN = "#A66A45"
GRAY = "#667280"
GRID = "#DCE4EB"


def style():
    installed = {font.name for font in font_manager.fontManager.ttflist}
    for name in ("AppleGothic", "Malgun Gothic", "Noto Sans CJK KR", "NanumGothic", "Arial Unicode MS"):
        if name in installed:
            plt.rcParams["font.family"] = name
            break
    else:
        raise RuntimeError("한글 글꼴을 설치한 뒤 다시 실행하세요 (예: Noto Sans CJK KR).")
    plt.rcParams.update({"font.size": 11, "axes.unicode_minus": False,
                        "axes.spines.top": False, "axes.spines.right": False,
                        "text.color": "#1F2933", "axes.labelcolor": "#1F2933"})


def save(fig, name):
    fig.savefig(OUT / name, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def rankings(rows):
    fig, ax = plt.subplots(figsize=(8.5, 4.4), layout="constrained")
    values = [100 * row["balanced_accuracy"] for row in rows]
    bars = ax.barh([row["name"] for row in rows], values,
                   color=[BLUE if row["kind"] == "model" else GRAY for row in rows], height=.66)
    ax.invert_yaxis()
    ax.bar_label(bars, [f"{n:.2f}%" for n in values], padding=4, fontsize=9)
    ax.set(xlim=(0, 107), xticks=range(0, 101, 20), xlabel="균형 정확도 (%)",
           title="같은 Valid 332개로 비교한 모델과 기준선")
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    save(fig, "03_model_ranking.png")


def overfit(rows):
    fig, ax = plt.subplots(figsize=(8.5, 3.7), layout="constrained")
    x = range(len(rows))
    for part, color in (("train", BLUE), ("valid", BROWN)):
        ax.plot(x, [row[part] for row in rows], "o-", label=part.title(), color=color, lw=2)
    ax.set(xticks=list(x), xticklabels=[row["depth"] or "제한 없음" for row in rows],
           ylim=(.875, 1.012), xlabel="결정 트리 최대 깊이", ylabel="균형 정확도",
           title="깊이 제한을 풀면 Train과 Valid 점수의 격차가 커진다")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", color=GRID)
    ax.legend(frameon=False)
    save(fig, "04_tree_depth.png")


def matrix(metrics, split_name, name, threshold):
    fig, ax = plt.subplots(figsize=(5.25, 3.85), layout="constrained")
    values = np.array([[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]])
    image = ax.imshow(values, cmap="Blues", vmin=0, vmax=max(values.ravel()))
    fig.colorbar(image, ax=ax, shrink=.73, label="숫자열 수 (개)")
    for (r, c), n in np.ndenumerate(values):
        ax.text(c, r, str(n), ha="center", va="center", fontsize=22,
                color="white" if n > .6 * values.max() else "#1F2933")
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["컴퓨터", "사람"], yticklabels=["컴퓨터", "사람"],
           xlabel="예측 출처", ylabel="실제 출처", title=f"{split_name} 혼동행렬  |  {name}, 임계값 {threshold:.2f}")
    save(fig, "05_confusion_matrix.png")


def threshold_plot(rows, threshold):
    fig, ax = plt.subplots(figsize=(8.5, 3.7), layout="constrained")
    for key, label, color in (("precision", "사람 정밀도", BLUE), ("recall", "사람 재현율", BROWN),
                              ("balanced_accuracy", "균형 정확도", GRAY)):
        ax.plot([r["threshold"] for r in rows], [r[key] for r in rows], label=label, color=color, lw=2)
    ax.axvline(threshold, color="#212D37", ls=":", label=f"선택 {threshold:.2f}")
    ax.set(xlabel="사람으로 분류하는 점수 기준", ylabel="Valid 점수", ylim=(0, 1.025),
           title="임계값에 따라 달라지는 오분류")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", color=GRID)
    ax.legend(frameon=False, ncols=2, loc="lower left")
    save(fig, "06_threshold.png")


def importance_plot(rows):
    fig, ax = plt.subplots(figsize=(8.5, 3.6), layout="constrained")
    ax.barh([FEATURE_NAMES[r["name"]] for r in rows], [100 * r["mean"] for r in rows],
            xerr=[100 * r["std"] for r in rows], color=BLUE, capsize=3, height=.65)
    ax.invert_yaxis()
    ax.axvline(0, color=GRAY, lw=.8)
    ax.set(xlabel="특징을 섞었을 때 균형 정확도 하락 (퍼센트포인트)",
           title="Valid 순열 중요도 (25회 평균과 표준편차)")
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    save(fig, "07_permutation_importance.png")


def main():
    style()
    valid = read_json(OUT / "validation.json")
    spec = valid["candidate"]
    rankings(valid["scoreboard"])
    overfit(valid["depths"])
    threshold_plot(valid["thresholds"], spec["threshold"])
    importance_plot(valid["importance"])
    if (OUT / "test_result.json").exists():
        final = read_json(OUT / "test_result.json")
        if final["candidate"] != spec:
            raise ValueError("그래프의 최종 설정이 후보 설정과 다릅니다.")
        matrix(final["metrics"], "Test", spec["name"], spec["threshold"])
    else:
        matrix(valid["valid"], "Valid", spec["name"], spec["threshold"])


if __name__ == "__main__":
    main()
