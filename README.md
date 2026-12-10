# 사람과 컴퓨터의 무작위 숫자열 분류 데이터

수집일: 2026-12-01 (Asia/Seoul)

## 먼저 사용할 파일

`data/processed/human_vs_computer.csv`

- 총 1,660개 표본: 공개 연구의 사람 숫자열 830개 + 이 프로젝트에서 생성한 컴퓨터 의사난수 830개.
- 한 행은 한 개의 숫자열이며, 각 숫자열은 1~9의 정수 200개입니다.
- `label=1`은 사람, `label=0`은 컴퓨터입니다.
- 사람 숫자열은 실제 공개 연구 자료입니다. 컴퓨터 숫자열은 Python `random.Random(42)`의 MT19937을 사용해 각 숫자를 독립적으로 균등 추출한 합성 자료입니다.
- Train 996개·Valid 332개·Test 332개로 분할했습니다(60:20:20, seed=42). 각 분할에서 사람과 컴퓨터 비율은 1:1입니다. 2026-12-10에 Train/Valid의 길이 20·50·100 특징 6개와 Train 탐색 그래프 2개를 만들었습니다. 모델 학습과 Test 평가는 아직 하지 않았습니다.
- 학습을 시작할 때는 `data/splits/train.csv`와 `data/splits/valid.csv`를 사용하세요. 분할 이유와 Test 사용 규칙은 [분할 설명](docs/data_split.md)에 기록했습니다.

## 파일 구성

| 경로 | 내용 |
| --- | --- |
| `data/raw/osf/data.csv` | 연구진이 공개한 원본 851행. 수정하지 않음 |
| `data/raw/osf/codebook.txt` | 원본 열 설명 |
| `data/raw/osf/Readme.txt` | 연구진의 파일 안내 |
| `data/raw/osf/publication_randomness_measures_corrected.Rmd` | 정제 기준 확인에 사용한 연구진의 수정 분석 코드. 실행하지 않음 |
| `data/raw/osf/true_random_sequences.csv` | 연구에 사용한 대기 잡음 기반 난수 원본 830개 |
| `data/processed/human_sequences.csv` | 원저자 기준을 적용한 사람 숫자열 830개 |
| `data/generated/computer_sequences_seed42.csv` | 이 프로젝트에서 생성한 컴퓨터 의사난수 830개 |
| `data/processed/human_vs_computer.csv` | 프로젝트의 기본 비교 자료 1,660개 |
| `data/splits/train.csv`, `data/splits/valid.csv`, `data/splits/test.csv` | 60:20:20으로 고정한 학습·검증·시험 자료 |
| `data/processed/reference_atmospheric_sequences.csv` | 대기 잡음 난수 830개를 같은 열 구조로 변환한 참고 자료 |
| `metadata/exclusions.csv` | 제외된 21개 원본 행과 사유 |
| `metadata/data_dictionary.csv` | 작업용 자료의 열 설명 |
| `metadata/download_manifest.json` | 내려받은 파일별 원본 URL, 수집 시각, 크기, SHA-256 |
| `metadata/validation_report.json` | 행 수, 값 범위, 중복, 출력 파일 해시 검증 결과 |
| `metadata/split_assignments.csv`, `metadata/split_report.json` | 표본별 고정 배정, 분할별 수량과 무결성 확인 결과 |
| `metadata/osf_project.json`, `metadata/osf_license.json` | 수집 당시 OSF 출처·라이선스 정보 |
| `scripts/prepare_data.py` | 저장된 원본에서 작업용 자료를 다시 만드는 코드 |
| `scripts/split_data.py` | 같은 seed로 분할을 재현하는 코드 |
| `docs/data_split.md` | 분할 비율의 이유, 누수 방지, Test 사용 규칙 |

대기 잡음 난수는 컴퓨터 의사난수와 생성 방식이 다릅니다. 기본 자료에는 컴퓨터 의사난수만 들어 있습니다. 대기 잡음과 비교할 때는 사람 자료와 참고용 대기 잡음 자료를 조합해 별도 실험으로 기록하세요.

## 열과 사용 방법

- `digit_001`~`digit_200`: 모델 입력 또는 특징 계산에 사용할 숫자입니다.
- `label`: 예측할 정답입니다.
- `sample_id`, `group_id`, `source`, `source_row`: 자료 추적·분할용입니다. 모델 입력에 넣지 마세요. 식별자와 출처는 정답을 드러냅니다.
- `source_row`: 헤더를 제외하고 1부터 센 원본 행 번호입니다.
- 사람 파일과 컴퓨터 파일의 기본 자료를 단순 연결했으므로 행 순서로 앞뒤를 자르지 마세요. 클래스 비율과 그룹을 고려해 분할해야 합니다.
- 길이 20·50·100 실험을 할 때는 원본 표본을 먼저 분할하고, 각 표본의 앞부분을 사용하세요. 같은 `group_id`의 길이별 버전을 서로 다른 분할에 넣으면 안 됩니다.
- 원본의 나이·성별·교육·성격 문항·응답 시간은 작업용 자료에서 제거했습니다. 응답 시간과 성실 응답 여부는 원저자의 품질 제외 기준을 재현할 때만 사용했습니다.

## 사람 자료의 제외 기준

원저자 수정 코드의 `plausibility_checks`와 같은 순서로 적용했습니다. 여러 기준에 해당하더라도 첫 사유로 한 번만 기록합니다.

1. 원본 474행: 주사위를 사용했다고 보고한 참가자 1명 제외.
2. `seriousness_check != 1`: 진지하게 참여하지 않았다고 응답한 16명 제외.
3. 숫자 1~9를 모두 사용하지 않은 참가자 1명 제외.
4. 같은 숫자를 50회 이상 연속 사용한 참가자 1명 제외.
5. 응답 간격 중앙값이 2,000ms 이상인 참가자 2명 제외.

851명에서 21명을 제외해 830명이 남습니다. 이 정제 자료는 해당 연구 과제의 참여 조건과 품질 기준을 반영합니다. 모든 사람이나 모든 상황에 대한 판별 성능을 보장하지 않습니다.

## 다시 만들기

Python 3.12.14에서 확인했습니다. 외부 패키지는 필요하지 않습니다.

```sh
python3 scripts/prepare_data.py
python3 scripts/split_data.py
```

첫 명령은 저장된 원본을 읽고 작업용 CSV와 데이터 준비 검증 보고서를 다시 생성합니다. 둘째 명령은 고정한 Train·Valid·Test 분할과 분할 검증 보고서를 생성합니다. 원본을 수정하거나 모델을 학습하지 않습니다. 의사난수 생성과 분할의 시드는 각각 42입니다.

## 출처와 이용 조건

- 원자료 및 코드: https://osf.io/xwzup/
- 논문: Angelike, T., & Musch, J. (2024). *A comparative evaluation of measures to assess randomness in human-generated sequences*. Behavior Research Methods, 56, 7831–7848. https://doi.org/10.3758/s13428-024-02456-7
- OSF 프로젝트에 표시된 원자료·코드 라이선스: CC BY 4.0. 수집 당시 응답은 `metadata/osf_license.json`, 본문은 `SOURCE_LICENSE.txt`에 보관했습니다.
- 이 프로젝트에서 한 변경: 원저자 제외 기준 적용, 숫자열 열 분리, 추적용 ID와 분류 정답 추가, 컴퓨터 의사난수 생성. 원본은 그대로 보관했습니다.

연구진의 전체 분석은 실행하지 않았고, 논문 점수의 재현을 주장하지 않습니다. 현재 완료 범위는 원자료 수집, 작업용 데이터 준비, 데이터 분할, 구조와 값 검증, Train/Valid 특징 추출 및 Train 탐색입니다. Test 모델 평가는 아직 하지 않았습니다.

## 특징 추출과 그래프

정의·수치·그래프 해석·검증은 [특징 추출과 탐색](docs/features_and_eda.md)에 있습니다. Test에는 특징 계산이나 분포 탐색을 하지 않았습니다.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/extract_features.py
.venv/bin/python scripts/analyze_data.py
```

`data/features/`에 길이별 Train/Valid 특징 CSV를, `results/eda/`에 그래프 PNG·지표 JSON·요약 CSV를 저장합니다. 특징 계산 자체에는 외부 패키지가 필요 없고, 교차 검산과 그래프에는 NumPy·Matplotlib을 사용합니다. 전체 버전은 `requirements-lock.txt`에 기록했습니다.
