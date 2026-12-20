"""기준선, 수업 모델 비교와 진단을 실행해 Valid 기준 후보를 고정한다."""

import argparse

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score

from modeling import (
    BASELINES, FEATURES, MODELS, OUT, ROOT, SEED, baseline_metrics, data_pair,
    evaluate, fit_model, make_model, prediction_rows, score_people, sha256,
    versions, write_json,
)


def balanced_at_half(estimator, inputs, labels):
    return balanced_accuracy_score(labels, estimator.predict_proba(inputs)[:, 1] >= .5)


def compare(train, valid, rule_threshold):
    train_baselines = baseline_metrics(train, rule_threshold)
    valid_baselines = baseline_metrics(valid, rule_threshold)
    rows = []
    for key, name in BASELINES.items():
        rows.append({"key": key, "name": name, "kind": "baseline", **valid_baselines[key],
                     "train_balanced_accuracy": train_baselines[key]["balanced_accuracy"],
                     "cv_mean": None, "cv_std": None})
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    models = {}
    for key, name in MODELS.items():
        model = fit_model(key, train)
        models[key] = model
        cv = cross_val_score(
            make_model(key), train[list(FEATURES)], train["label"], groups=train["group_id"],
            cv=folds, scoring=balanced_at_half, n_jobs=1, error_score="raise",
        )
        result = evaluate(valid["label"], score_people(model, valid))
        train_result = evaluate(train["label"], score_people(model, train))
        rows.append({
            "key": key, "name": name, "kind": "model", **result,
            "train_balanced_accuracy": train_result["balanced_accuracy"],
            "cv_mean": float(cv.mean()), "cv_std": float(cv.std(ddof=1)),
        })
    ranks = sorted(rows, key=lambda r: (-r["balanced_accuracy"], -r["roc_auc"], r["key"]))
    for rank, row in enumerate(ranks, 1):
        row["rank"] = rank
    return ranks, models


def choose_model(rows):
    models = [row for row in rows if row["kind"] == "model"]
    best_valid = models[0]["balanced_accuracy"]
    close = [row for row in models if best_valid - row["balanced_accuracy"] <= .01 + 1e-12]
    # Valid 차이가 1%p 안이면 Train 교차검증 평균으로 구분한다.
    complexity_order = {name: i for i, name in enumerate(MODELS)}
    return max(close, key=lambda row: (row["cv_mean"], row["balanced_accuracy"], -complexity_order[row["key"]]))


def diagnostic_runs(key, model, train, valid):
    lengths = []
    for length in (20, 50, 100):
        small_train, small_valid = (train, valid) if length == 100 else data_pair(length)
        for actual, original in ((small_train, train), (small_valid, valid)):
            if not actual[["sample_id", "group_id", "label"]].equals(original[["sample_id", "group_id", "label"]]):
                raise ValueError("길이에 따라 원본 표본의 순서 또는 배정이 다릅니다.")
        fitted = model if length == 100 else fit_model(key, small_train)
        result = evaluate(small_valid["label"], score_people(fitted, small_valid))
        lengths.append({"length": length, "balanced_accuracy": result["balanced_accuracy"]})
    ablation = []
    for removed in ([], ["repeat_rate"], ["repeat_rate", "lag2_repeat_rate"]):
        columns = [name for name in FEATURES if name not in removed]
        fitted = fit_model(key, train, columns) if removed else model
        result = evaluate(valid["label"], score_people(fitted, valid, columns))
        ablation.append({"removed": removed, "balanced_accuracy": result["balanced_accuracy"]})
    depths = []
    for depth in (1, 2, 3, 4, 6, 8, None):
        tree = fit_model("tree", train, tree_depth=depth)
        a = evaluate(train["label"], score_people(tree, train))
        b = evaluate(valid["label"], score_people(tree, valid))
        depths.append({"depth": depth, "train": a["balanced_accuracy"], "valid": b["balanced_accuracy"]})
    return lengths, ablation, depths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule-threshold", type=float, default=1 / 9)
    parser.add_argument("--select-model", choices=MODELS, help="학생이 모델을 직접 지정할 때 사용")
    args = parser.parse_args()
    if not 0 <= args.rule_threshold <= 1:
        parser.error("반복률 기준은 0~1이어야 합니다.")
    if (OUT / "test_result.json").exists() or (OUT / ".test_started").exists():
        parser.error("최종 판정 뒤의 재현은 README의 별도 작업 사본 절차를 사용하세요.")
    OUT.mkdir(parents=True, exist_ok=True)
    train, valid = data_pair(100)
    rows, models = compare(train, valid, args.rule_threshold)
    scoreboard = pd.DataFrame(rows).set_index("rank")
    scoreboard.to_csv(ROOT / "scoreboard.csv", encoding="utf-8-sig")
    print(scoreboard[["name", "kind", "balanced_accuracy", "roc_auc", "cv_mean"]].to_string())

    chosen = choose_model(rows)
    key = args.select_model or chosen["key"]
    model = models[key]
    lengths, ablation, depths = diagnostic_runs(key, model, train, valid)
    scores = score_people(model, valid)
    thresholds = [{"threshold": step / 100, **evaluate(valid["label"], scores, step / 100)}
                  for step in range(5, 96, 5)]
    best = max(thresholds, key=lambda row: (row["balanced_accuracy"], -abs(row["threshold"] - .5)))
    threshold = best["threshold"]

    def score_at_threshold(estimator, inputs, labels):
        return balanced_accuracy_score(labels, estimator.predict_proba(inputs)[:, 1] >= threshold)

    permutation = permutation_importance(
        model, valid[list(FEATURES)], valid["label"], scoring=score_at_threshold,
        n_repeats=25, random_state=SEED, n_jobs=1,
    )
    importance = sorted(
        ({"name": name, "mean": float(mean), "std": float(std)} for name, mean, std
         in zip(FEATURES, permutation.importances_mean, permutation.importances_std, strict=True)),
        key=lambda x: -x["mean"],
    )
    prediction = prediction_rows(valid, scores, threshold)
    spec = {
        "model": key, "name": MODELS[key], "length": 100, "features": list(FEATURES),
        "selection": "student" if args.select_model else "valid_with_train_cv_tiebreak",
        "threshold": threshold, "seed": SEED, "rule_threshold": args.rule_threshold, "versions": versions(),
        "train_features_sha256": sha256(ROOT / "data/features/train_L100.csv"),
        "valid_features_sha256": sha256(ROOT / "data/features/valid_L100.csv"),
    }
    write_json(OUT / "frozen_candidate.json", spec)
    write_json(OUT / "validation.json", {
        "candidate": spec, "scoreboard": rows, "lengths": lengths, "ablation": ablation,
        "depths": depths, "thresholds": thresholds, "importance": importance,
        "valid": best, "predictions": prediction,
    })
    print(f"후보 {MODELS[key]}, 임계값 {threshold:.2f}, Valid 균형 정확도 {best['balanced_accuracy']:.4f}")


if __name__ == "__main__":
    main()
