#!/usr/bin/env python3
"""원본 숫자열 그룹을 유지하며 클래스별로 60:20:20 분할합니다.

특징 계산, 스케일링, 모델 학습, 평가 점수 계산은 하지 않습니다.
"""

import csv
import hashlib
import json
import platform
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/processed/human_vs_computer.csv"
DESTINATION = ROOT / "data/splits"
SEED = 42
SPLITS = ("train", "valid", "test")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    with SOURCE.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    assert len(rows) == 1660
    assert len({row["sample_id"] for row in rows}) == len(rows)
    source_hash = sha256(SOURCE)
    report_path = ROOT / "metadata/split_report.json"
    if report_path.exists():
        old_report = json.loads(report_path.read_text(encoding="utf-8"))
        if old_report["source_sha256"] != source_hash:
            raise RuntimeError("입력 자료가 변경되었습니다. 기존 분할을 자동 교체하지 않습니다.")

    groups = defaultdict(list)
    for row in rows:
        groups[row["group_id"]].append(row)
    by_label = defaultdict(list)
    for group_id, members in groups.items():
        labels = {row["label"] for row in members}
        assert len(labels) == 1, "같은 그룹 안에 서로 다른 정답이 있습니다."
        # 현재 수집 자료는 원본 숫자열 하나가 행 하나입니다.
        assert len(members) == 1, "길이별 표본은 이 분할 이후에 만드세요."
        by_label[next(iter(labels))].append(group_id)
    assert {label: len(ids) for label, ids in by_label.items()} == {"0": 830, "1": 830}

    generator = random.Random(SEED)
    assignments = {}
    outputs = {name: [] for name in SPLITS}
    for label in sorted(by_label):
        ids = sorted(by_label[label])
        generator.shuffle(ids)
        # 클래스마다 830 × 0.6 = 498, 830 × 0.2 = 166입니다.
        partitions = {"train": ids[:498], "valid": ids[498:664], "test": ids[664:]}
        for name, selected in partitions.items():
            for group_id in selected:
                assignments[group_id] = name
                outputs[name].extend(groups[group_id])
    for name in SPLITS:
        generator.shuffle(outputs[name])

    ids_by_split = {name: {row["sample_id"] for row in part} for name, part in outputs.items()}
    groups_by_split = {name: {row["group_id"] for row in part} for name, part in outputs.items()}
    digit_fields = [f"digit_{i:03d}" for i in range(1, 201)]
    sequences_by_split = {
        name: {tuple(row[column] for column in digit_fields) for row in part}
        for name, part in outputs.items()
    }
    for i, left in enumerate(SPLITS):
        for right in SPLITS[i + 1:]:
            assert ids_by_split[left].isdisjoint(ids_by_split[right])
            assert groups_by_split[left].isdisjoint(groups_by_split[right])
            assert sequences_by_split[left].isdisjoint(sequences_by_split[right])
    assert set.union(*ids_by_split.values()) == {row["sample_id"] for row in rows}

    split_report = {}
    for name in SPLITS:
        expected = 996 if name == "train" else 332
        part = outputs[name]
        assert len(part) == expected
        assert Counter(row["label"] for row in part) == Counter({"0": expected // 2, "1": expected // 2})
        destination = DESTINATION / f"{name}.csv"
        write_csv(destination, fields, part)
        with destination.open(encoding="utf-8", newline="") as handle:
            saved = list(csv.DictReader(handle))
        assert saved == part
        split_report[name] = {
            "file": str(destination.relative_to(ROOT)),
            "rows": len(part), "groups": len(groups_by_split[name]),
            "human_rows": sum(row["label"] == "1" for row in part),
            "computer_rows": sum(row["label"] == "0" for row in part),
            "sha256": sha256(destination),
        }

    assignment_rows = [{"sample_id": row["sample_id"], "group_id": row["group_id"],
                        "split": assignments[row["group_id"]]}
                       for row in sorted(rows, key=lambda row: row["sample_id"])]
    write_csv(ROOT / "metadata/split_assignments.csv",
              ["sample_id", "group_id", "split"], assignment_rows)
    report = {
        "source_file": str(SOURCE.relative_to(ROOT)),
        "source_sha256": source_hash,
        "seed": SEED, "random_state": SEED,
        "method": "stratified_group_shuffle_with_exact_per_class_counts",
        "implementation": "Python random.Random / MT19937; sorted labels and group IDs before shuffle",
        "python_version": platform.python_version(),
        "ratios": {"train": 0.6, "valid": 0.2, "test": 0.2},
        "splits": split_report,
        "checks": {"all_original_rows_preserved": True, "rows_unchanged": True,
                   "sample_overlap": 0, "group_overlap": 0, "exact_sequence_overlap": 0,
                   "all_splits_class_balanced": True},
        "preprocessing_fitted": False, "models_trained": False,
        "test_predictions_or_scores_computed": False,
        "test_access_during_split": "creation and structural integrity verification only",
        "assignment_file": "metadata/split_assignments.csv",
        "validation": "passed",
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
