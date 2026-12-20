"""숫자열 분류에 공통으로 쓰는 데이터, 모델, 평가 함수."""

import hashlib
import json
from importlib.metadata import version

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from extract_features import FEATURES, ROOT

SEED = 42
K = 50
OUT = ROOT / "results" / "modeling"
MODELS = {
    "logistic": "로지스틱 회귀",
    "knn": "KNN",
    "svm": "SVM",
    "tree": "결정 트리",
    "forest": "랜덤 포레스트",
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
}
BASELINES = {"none": "아무것도 안 함", "rule": "반복률 규칙"}
FEATURE_NAMES = dict(zip(FEATURES, (
    "연속 반복률", "두 칸 반복률", "차이 1 비율", "빈도 불균형",
    "숫자쌍 반복률", "평균 절대 차이",
)))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def versions():
    names = ("numpy", "pandas", "scipy", "scikit-learn", "xgboost", "lightgbm", "matplotlib")
    return {name: version(name) for name in names}


def load_features(split, length):
    if split not in {"train", "valid"}:
        raise ValueError("모델 선택에는 Train과 Valid를 사용합니다.")
    path = ROOT / "data" / "features" / f"{split}_L{length}.csv"
    relative = str(path.relative_to(ROOT))
    info = read_json(ROOT / "metadata/feature_report.json")["outputs"][relative]
    if sha256(path) != info["sha256"]:
        raise ValueError(f"특징 파일의 해시가 다릅니다: {relative}")
    frame = pd.read_csv(path)
    expected = ["sample_id", "group_id", "label", "length", *FEATURES]
    if (list(frame.columns) != expected or len(frame) != info["rows"]
            or not frame["group_id"].is_unique or not frame["sample_id"].is_unique
            or not frame["length"].eq(length).all()
            or set(frame["label"]) != {0, 1}
            or not np.isfinite(frame[list(FEATURES)]).all().all()):
        raise ValueError(f"특징 자료 구조를 확인하세요: {relative}")
    return frame


def data_pair(length):
    train = load_features("train", length)
    valid = load_features("valid", length)
    if not set(train["group_id"]).isdisjoint(valid["group_id"]):
        raise ValueError("Train과 Valid가 같은 원본 그룹을 공유합니다.")
    return train, valid


def make_model(key, tree_depth=3):
    # 확률을 쓰는 모델의 열 이름과 순서도 원래 특징 이름으로 유지한다.
    if key == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
    if key == "knn":
        return make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))
    if key == "svm":
        return make_pipeline(StandardScaler(), SVC(C=1.0, kernel="rbf", probability=True, random_state=SEED))
    if key == "tree":
        return make_pipeline(DecisionTreeClassifier(max_depth=tree_depth, random_state=SEED))
    if key == "forest":
        return make_pipeline(RandomForestClassifier(
            n_estimators=300, min_samples_leaf=5, random_state=SEED, n_jobs=1,
        ))
    if key == "xgboost":
        return make_pipeline(XGBClassifier(
            n_estimators=300, learning_rate=0.05, max_depth=4, random_state=SEED,
            n_jobs=1, eval_metric="logloss",
        ))
    if key == "lightgbm":
        return make_pipeline(LGBMClassifier(
            n_estimators=300, learning_rate=0.05, num_leaves=7, random_state=SEED,
            verbosity=-1, n_jobs=1, deterministic=True, force_col_wise=True,
        ))
    raise ValueError(f"지원하지 않는 모델: {key}")


def fit_model(key, train, columns=FEATURES, tree_depth=3):
    model = make_model(key, tree_depth)
    model.fit(train[list(columns)], train["label"])
    return model


def score_people(model, frame, columns=FEATURES):
    return model.predict_proba(frame[list(columns)])[:, 1]


def evaluate(y, scores, threshold=0.5, predictions=None):
    y, scores = np.asarray(y), np.asarray(scores)
    predictions = np.asarray(predictions) if predictions is not None else (scores >= threshold)
    tn, fp, fn, tp = (int(n) for n in confusion_matrix(y, predictions, labels=[0, 1]).ravel())
    sensitivity = tp / (tp + fn)
    specificity = tn / (tn + fp)
    precision = tp / (tp + fp) if tp + fp else 0.0
    # 동점은 이미 섞인 고정 분할의 행 순서를 사용한다.
    top = np.argsort(-scores, kind="stable")[: min(K, len(y))]
    true_top = int(y[top].sum())
    expected_top = len(top) * float(y.mean())
    return {
        "n": len(y), "balanced_accuracy": (sensitivity + specificity) / 2,
        "accuracy": (tp + tn) / len(y), "precision": precision, "recall": sensitivity,
        "specificity": specificity, "f1": 2 * tp / (2 * tp + fp + fn),
        "roc_auc": float(roc_auc_score(y, scores)), "average_precision": float(average_precision_score(y, scores)),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp, "errors": fp + fn,
        "top_k": len(top), "top_k_tp": true_top, "precision_at_k": true_top / len(top),
        "random_expected_tp": expected_top, "lift_at_k": true_top / expected_top,
    }


def baseline_metrics(frame, threshold=1 / 9):
    repeat = frame["repeat_rate"].to_numpy()
    y = frame["label"]
    return {
        "none": evaluate(y, np.zeros(len(frame))),
        "rule": evaluate(y, -repeat, predictions=repeat < threshold),
    }


def prediction_rows(frame, scores, threshold):
    return [
        {"sample_id": row.sample_id, "actual": int(row.label), "score": float(score),
         "prediction": int(score >= threshold), **{key: float(getattr(row, key)) for key in FEATURES}}
        for row, score in zip(frame.itertuples(index=False), scores, strict=True)
    ]
