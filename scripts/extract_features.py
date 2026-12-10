#!/usr/bin/env python3
"""고정된 Train/Valid에서 길이별 숫자열 특징을 계산합니다. Test는 읽지 않습니다."""

import csv
import hashlib
import json
import math
import platform
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LENGTHS = (20, 50, 100)
FEATURES = (
    "repeat_rate", "lag2_repeat_rate", "adjacent_step_rate",
    "frequency_imbalance", "pair_repeat_rate", "mean_abs_difference",
)


def extract(sequence):
    """앞 L개만 입력. 비율의 분모와 정의는 docs/features_and_eda.md 참조."""
    n = len(sequence)
    if n < 3 or any(type(x) is not int or not 1 <= x <= 9 for x in sequence):
        raise ValueError("1~9 정수로 구성한 길이 3 이상의 숫자열이 필요합니다.")
    pairs = list(zip(sequence, sequence[1:]))
    counts = Counter(sequence)
    return {
        "repeat_rate": sum(a == b for a, b in pairs) / (n - 1),
        "lag2_repeat_rate": sum(sequence[i] == sequence[i + 2] for i in range(n - 2)) / (n - 2),
        "adjacent_step_rate": sum(abs(a - b) == 1 for a, b in pairs) / (n - 1),
        "frequency_imbalance": sum(abs(counts[d] / n - 1 / 9) for d in range(1, 10)) / 2,
        "pair_repeat_rate": (len(pairs) - len(set(pairs))) / len(pairs),
        "mean_abs_difference": sum(abs(a - b) for a, b in pairs) / (n - 1),
    }


def main():
    split_report = json.loads((ROOT / "metadata/split_report.json").read_text())
    report = {"lengths": LENGTHS, "features": FEATURES, "python": platform.python_version(),
              "test_read": False, "fitted_preprocessing": False, "models_trained": False,
              "inputs": {}, "outputs": {}}
    for split in ("train", "valid"):
        source = ROOT / f"data/splits/{split}.csv"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != split_report["splits"][split]["sha256"]:
            raise ValueError(f"{split}: 기존 분할 파일이 변경되었습니다.")
        with source.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        report["inputs"][split] = {"sha256": digest, "rows": len(rows)}
        for length in LENGTHS:
            records = []
            for row in rows:
                values = [int(row[f"digit_{i:03d}"]) for i in range(1, length + 1)]
                feature = extract(values)
                assert all(math.isfinite(v) for v in feature.values())
                records.append({"sample_id": row["sample_id"], "group_id": row["group_id"],
                                "label": int(row["label"]), "length": length, **feature})
            destination = ROOT / f"data/features/{split}_L{length}.csv"
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=("sample_id", "group_id", "label", "length", *FEATURES))
                writer.writeheader()
                writer.writerows(records)
            report["outputs"][str(destination.relative_to(ROOT))] = {
                "rows": len(records), "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()}
    (ROOT / "metadata/feature_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("Train/Valid 6개 특징 × 길이 20/50/100 저장 완료. Test 미접근, 모델 미학습.")


if __name__ == "__main__":
    main()
