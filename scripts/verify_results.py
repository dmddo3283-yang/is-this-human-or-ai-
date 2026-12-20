"""원자료 일부와 저장한 예측을 이용해 보고서 숫자를 별도로 계산한다."""

import csv
import math
from pathlib import Path

from modeling import OUT, ROOT, read_json, write_json


def read_rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def close(left, right):
    if not math.isclose(left, right, rel_tol=0, abs_tol=1e-12):
        raise ValueError(f"재계산한 값 {left}와 기록값 {right}가 다릅니다.")


def verify_predictions(rows, metrics, threshold):
    counts = [0, 0, 0, 0]
    for row in rows:
        close(row["prediction"], int(row["score"] >= threshold))
        counts[row["actual"] * 2 + row["prediction"]] += 1
    tn, fp, fn, tp = counts
    for name, count in zip(("tn", "fp", "fn", "tp"), counts, strict=True):
        close(count, metrics[name])
    balanced = (tp / (tp + fn) + tn / (tn + fp)) / 2
    top = sorted(rows, key=lambda row: row["score"], reverse=True)[:50]
    top_count = sum(row["actual"] for row in top)
    close(balanced, metrics["balanced_accuracy"])
    close(top_count, metrics["top_k_tp"])
    close(top_count / len(top), metrics["precision_at_k"])
    return {"tn": tn, "fp": fp, "fn": fn, "tp": tp, "balanced_accuracy": balanced,
            "top50_actual_human": top_count, "precision_at_50": top_count / len(top)}


def main():
    training = read_rows(ROOT / "data/splits/train.csv")
    counts = {label: sum(row["label"] == label for row in training) for label in ("0", "1")}
    if counts != {"0": 498, "1": 498}:
        raise ValueError("Train 클래스 수를 확인하세요.")
    # 인접 비교를 직접 펼쳐 사람 표본 하나의 반복률과 두 집단 평균을 구한다.
    repeats = {"0": [], "1": []}
    hand_check = None
    for row in training:
        positions = [j for j in range(1, 100) if row[f"digit_{j:03}"] == row[f"digit_{j+1:03}"]]
        repeats[row["label"]].append(len(positions) / 99)
        if hand_check is None and row["label"] == "1" and len(positions) >= 2:
            hand_check = {"sample_id": row["sample_id"], "matching_left_positions": positions,
                          "numerator": len(positions), "denominator": 99, "repeat_rate": len(positions) / 99}
    if hand_check is None:
        raise ValueError("손검산 표본을 찾을 수 없습니다.")
    stored = {row["sample_id"]: float(row["repeat_rate"])
              for row in read_rows(ROOT / "data/features/train_L100.csv")}
    close(stored[hand_check["sample_id"]], hand_check["repeat_rate"])
    means = {label: math.fsum(values) / len(values) for label, values in repeats.items()}
    eda = read_json(ROOT / "results/eda/metrics.json")
    for row in eda["features"]:
        if row["feature"] == "repeat_rate":
            close(means[str(row["label"])], row["mean"])

    validation = read_json(OUT / "validation.json")
    spec = validation["candidate"]
    at_half = [row for row in validation["scoreboard"] if row["key"] == spec["model"]][0]
    stored_board = read_rows(ROOT / "scoreboard.csv")
    board_row = next(row for row in stored_board if row["key"] == spec["model"])
    half_result = dict(at_half)
    predictions = [dict(row, prediction=int(row["score"] >= .5)) for row in validation["predictions"]]
    checked = verify_predictions(predictions, half_result, .5)
    close(checked["balanced_accuracy"], float(board_row["balanced_accuracy"]))

    result = {"train_counts": counts, "one_row_repeat": hand_check, "train_repeat_means": means,
              "scoreboard_candidate_at_0_5": checked,
              "valid_at_frozen_threshold": verify_predictions(validation["predictions"], validation["valid"], spec["threshold"])}
    if (OUT / "test_result.json").is_file():
        final = read_json(OUT / "test_result.json")
        if final["candidate"] != spec:
            raise ValueError("최종 예측의 고정 설정이 다릅니다.")
        result["saved_test_predictions"] = verify_predictions(final["predictions"], final["metrics"], spec["threshold"])
    write_json(OUT / "verification.json", result)
    print("Train 클래스 수, 표본 반복률, 집단 평균, 혼동행렬, 균형 정확도와 상위 50개 적중수를 검산했습니다.")


if __name__ == "__main__":
    main()
