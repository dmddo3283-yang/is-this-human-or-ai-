#!/usr/bin/env python3
"""공개 원자료에서 숫자열을 추출하고 컴퓨터 비교 자료를 생성합니다.

원저자 R 코드는 실행하지 않고, 명시된 제외 기준만 옮겼습니다.
학습, 특징 추출, 데이터 분할은 수행하지 않습니다.
"""

import csv
import hashlib
import json
import platform
import random
import statistics
from collections import Counter
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/osf"
SEED = 42
LENGTH = 200
DIGITS = [f"digit_{i:03d}" for i in range(1, LENGTH + 1)]
FIELDS = ["sample_id", "group_id", "source", "label", "source_row"] + DIGITS


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def numbers(text):
    return [int(value.strip()) for value in text.split(",")]


def make_record(sample_id, source, label, source_row, sequence):
    assert len(sequence) == LENGTH
    assert all(isinstance(number, int) and 1 <= number <= 9 for number in sequence)
    return dict(sample_id=sample_id, group_id=sample_id, source=source,
                label=label, source_row=source_row, **dict(zip(DIGITS, sequence)))


def sequence(record):
    return tuple(int(record[column]) for column in DIGITS)


def main():
    raw_humans = read_csv(RAW / "data.csv")
    humans, excluded = [], []
    for source_row, row in enumerate(raw_humans, start=1):
        values = numbers(row["number_choices"])
        latencies = numbers(row["number_choices_latencies"])
        assert len(values) == LENGTH and all(1 <= value <= 9 for value in values)
        # 제외 순서는 원저자 corrected.Rmd의 plausibility_checks와 같습니다.
        reason = None
        if source_row == 474:
            reason = "reported_using_ten_sided_die"
        elif row["seriousness_check"] != "1":
            reason = "self_reported_not_serious"
        elif len(set(values)) != 9:
            reason = "did_not_use_all_nine_values"
        elif max(sum(1 for _ in run) for _, run in groupby(values)) >= 50:
            reason = "same_value_for_at_least_50_consecutive_trials"
        elif statistics.median(latencies) >= 2000:
            reason = "median_response_interval_at_least_2000_ms"
        if reason:
            excluded.append({"source_row": source_row, "reason": reason})
        else:
            humans.append(make_record(f"H{source_row:04d}", "human_osf", 1,
                                      source_row, values))

    assert len(raw_humans) == 851, "원자료가 변경되었으므로 제외 기준을 재확인하세요."
    assert len(humans) == 830 and len(excluded) == 21

    generator = random.Random(SEED)
    computers = [make_record(f"C{i:04d}", "computer_mt19937_seed42", 0, i,
                             [generator.randrange(1, 10) for _ in range(LENGTH)])
                 for i in range(1, len(humans) + 1)]
    reference_raw = read_csv(RAW / "true_random_sequences.csv")
    reference = [make_record(f"R{i:04d}", "atmospheric_noise_osf", 0, i,
                             [int(row[f"V{j}"]) for j in range(1, LENGTH + 1)])
                 for i, row in enumerate(reference_raw, start=1)]
    assert len(reference) == 830
    combined = humans + computers

    outputs = {
        "data/processed/human_sequences.csv": humans,
        "data/generated/computer_sequences_seed42.csv": computers,
        "data/processed/human_vs_computer.csv": combined,
        "data/processed/reference_atmospheric_sequences.csv": reference,
    }
    for relative, records in outputs.items():
        write_csv(ROOT / relative, records, FIELDS)
        saved = read_csv(ROOT / relative)
        assert len(saved) == len(records)
        assert len({row["sample_id"] for row in saved}) == len(saved)
        assert [sequence(row) for row in saved] == [sequence(row) for row in records]

    assert set(row["group_id"] for row in humans).isdisjoint(
        row["group_id"] for row in computers)
    for row in humans:
        assert sequence(row) == tuple(numbers(raw_humans[row["source_row"] - 1]["number_choices"]))

    write_csv(ROOT / "metadata/exclusions.csv", excluded, ["source_row", "reason"])
    dictionary = [
        {"column": "sample_id", "type": "string", "use_as_feature": "no", "description_ko": "표본 식별자. H=사람, C=컴퓨터, R=대기 잡음. 입력에서 제외"},
        {"column": "group_id", "type": "string", "use_as_feature": "no", "description_ko": "분할용 그룹. 동일 원본에서 자른 모든 길이 버전에 이 값을 유지"},
        {"column": "source", "type": "string", "use_as_feature": "no", "description_ko": "자료 생성 출처. 정답을 드러내므로 입력에서 제외"},
        {"column": "label", "type": "integer", "use_as_feature": "target", "description_ko": "정답: 사람=1, 컴퓨터 또는 참고용 대기 잡음=0"},
        {"column": "source_row", "type": "integer", "use_as_feature": "no", "description_ko": "헤더를 제외한 원본의 1부터 시작하는 행 번호. 추적용이며 입력에서 제외"},
    ] + [{"column": column, "type": "integer", "use_as_feature": "yes",
          "description_ko": f"숫자열의 {i}번째 값. 정수 1~9"}
         for i, column in enumerate(DIGITS, start=1)]
    write_csv(ROOT / "metadata/data_dictionary.csv", dictionary,
              ["column", "type", "use_as_feature", "description_ko"])

    report = {
        "raw_human_rows": len(raw_humans),
        "included_human_rows": len(humans),
        "excluded_human_rows": len(excluded),
        "exclusions_by_reason": dict(Counter(row["reason"] for row in excluded)),
        "generated_computer_rows": len(computers),
        "main_dataset_rows": len(combined),
        "main_labels": dict(Counter(row["label"] for row in combined)),
        "reference_atmospheric_rows": len(reference),
        "sequence_length": LENGTH,
        "allowed_values": list(range(1, 10)),
        "generator": "Python random.Random / MT19937 / randrange(1, 10)",
        "seed": SEED,
        "python_version": platform.python_version(),
        "duplicate_main_sequences": len(combined) - len({sequence(row) for row in combined}),
        "human_computer_exact_overlaps": len({sequence(row) for row in humans} & {sequence(row) for row in computers}),
        "prepared_files": {
            relative: {"rows": len(records), "sha256": hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()}
            for relative, records in outputs.items()
        },
        "splitting_performed_by_this_script": False,
        "model_training_performed_by_this_script": False,
        "validation": "passed",
    }
    (ROOT / "metadata/validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
