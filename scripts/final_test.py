"""고정 후보를 Test에 한 번 적용하고 재검산에 쓸 예측을 저장한다."""

import argparse
import hashlib
import io
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from extract_features import extract
from modeling import (
    OUT, ROOT, evaluate, fit_model, load_features, prediction_rows, read_json,
    score_people, sha256, versions, write_json,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", required=True, choices=["최종 판정"])
    parser.parse_args()
    result_path = OUT / "test_result.json"
    lock = OUT / ".test_started"
    if result_path.exists() or lock.exists():
        parser.error("이미 Test를 사용했습니다. 저장한 예측을 검산하세요.")

    spec = read_json(OUT / "frozen_candidate.json")
    valid = read_json(OUT / "validation.json")
    if valid["candidate"] != spec or spec["versions"] != versions():
        raise ValueError("후보 설정 또는 라이브러리 버전을 확인하세요.")
    lengths = spec["length"]
    columns = spec["features"]
    train = load_features("train", lengths)
    validation = load_features("valid", lengths)
    for split in ("train", "valid"):
        if sha256(ROOT / f"data/features/{split}_L{lengths}.csv") != spec[f"{split}_features_sha256"]:
            raise ValueError(f"{split} 특징 자료가 후보 확정 때와 다릅니다.")
    model = fit_model(spec["model"], train, columns)

    # 파일을 읽기 전에 독점 기록을 만든다. 동시 실행도 한 번만 통과한다.
    now = datetime.now(tz=ZoneInfo("Asia/Seoul")).isoformat(timespec="seconds")
    with lock.open("x", encoding="utf-8") as marker:
        marker.write(now + "\n")
    split = read_json(ROOT / "metadata/split_report.json")["splits"]["test"]
    data = (ROOT / split["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != split["sha256"]:
        raise ValueError("고정한 Test 파일의 해시가 다릅니다.")
    raw = pd.read_csv(io.BytesIO(data))
    if (len(raw) != split["rows"] or not raw["group_id"].is_unique
            or not set(raw["group_id"]).isdisjoint(set(train["group_id"]) | set(validation["group_id"]))):
        raise ValueError("Test의 행 수 또는 그룹이 사전 분할과 다릅니다.")
    digits = [f"digit_{i:03}" for i in range(1, lengths + 1)]
    inputs = pd.DataFrame([extract(list(row)) for row in raw[digits].itertuples(index=False, name=None)])
    frame = pd.concat([raw[["sample_id", "label"]], inputs], axis=1)
    scores = score_people(model, frame, columns)
    metrics = evaluate(frame["label"], scores, spec["threshold"])
    write_json(result_path, {
        "finished_at": now, "candidate": spec, "test_sha256": split["sha256"],
        "metrics": metrics, "predictions": prediction_rows(frame, scores, spec["threshold"]),
    })
    print(f"Test {metrics['n']}개, 균형 정확도 {metrics['balanced_accuracy']:.4f}")


if __name__ == "__main__":
    main()
