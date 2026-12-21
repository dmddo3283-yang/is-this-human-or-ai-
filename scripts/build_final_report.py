"""수업 보고서 양식과 저장한 실험 결과로 DOCX를 만든다."""

import argparse
import json
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/modeling"
NAVY = RGBColor.from_string("28466A")
FONT = "맑은 고딕"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pct(number):
    return f"{number:.2%}"


def put_font(run, size, bold=False):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    run.bold = bold


def p(doc, text, size=10.5, bold=False, after=6):
    para = doc.add_paragraph()
    para.paragraph_format.line_spacing = 1.14
    para.paragraph_format.space_after = Pt(after)
    put_font(para.add_run(text), size, bold)
    return para


def heading(doc, text, level=1, *, new_page=False):
    para = doc.add_heading(text, level=level)
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(6)
    para.paragraph_format.page_break_before = new_page
    for run in para.runs:
        put_font(run, 15 if level == 1 else 11.5, True)
        run.font.color.rgb = NAVY
    return para


def table(doc, headers, rows, widths):
    grid = doc.add_table(rows=0, cols=len(headers))
    grid.autofit = False
    for col, width in zip(grid.columns, widths, strict=True):
        col.width = Cm(width)
    for i, row in enumerate([headers, *rows]):
        record = grid.add_row()
        record._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if i == 0:
            record._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for j, text in enumerate(row):
            cell = record.cells[j]
            cell.width = Cm(widths[j])
            cp = cell._tc.get_or_add_tcPr()
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), "DAE6F1" if i == 0 else ("F2F6FA" if i % 2 == 0 else "FFFFFF"))
            cp.append(shade)
            para = cell.paragraphs[0]
            para.paragraph_format.space_before = Pt(3)
            para.paragraph_format.space_after = Pt(3)
            para.paragraph_format.line_spacing = 1.05
            if j and i and len(str(text)) < 18:
                para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            put_font(para.add_run(str(text)), 9.25, i == 0)
    return grid


def figure(doc, path, caption, width=15.4):
    o = doc.add_paragraph()
    o.alignment = WD_ALIGN_PARAGRAPH.CENTER
    o.paragraph_format.space_before = Pt(5)
    o.paragraph_format.space_after = Pt(2)
    o.paragraph_format.keep_with_next = True
    o.add_run().add_picture(str(path), width=Cm(width))
    p(doc, caption, size=9.25, after=7)


def sources_line(doc, number, label, url):
    para = p(doc, f"[{number}] {label} ", size=9.5, after=5)
    relationship = para.part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True,
    )
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), relationship)
    run = OxmlElement("w:r")
    prop = OxmlElement("w:rPr")
    style = OxmlElement("w:rStyle")
    style.set(qn("w:val"), "Hyperlink")
    prop.append(style)
    run.append(prop)
    span = OxmlElement("w:t")
    span.text = "원문"
    run.append(span)
    link.append(run)
    para._p.append(link)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--template", type=Path, default=ROOT / "docs/data_report.docx")
    parser.add_argument("--submission-date", type=date.fromisoformat, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    v = load(RESULTS / "validation.json")
    ver = load(RESULTS / "verification.json")
    final_path = RESULTS / "test_result.json"
    final = load(final_path) if final_path.exists() else None
    spec, measured = v["candidate"], v["valid"]
    student_path = ROOT / "docs/student_input.json"
    student = load(student_path) if student_path.exists() else {}
    if final and final["candidate"] != spec:
        raise ValueError("보고서의 최종 설정과 검증 결과가 다릅니다.")
    status = "Test" if final else "Valid"
    metrics = final["metrics"] if final else measured
    cases = final["predictions"] if final else v["predictions"]
    chosen = spec["name"]
    selected_row = next(r for r in v["scoreboard"] if r["key"] == spec["model"])
    depths = v["depths"]
    document = Document(args.template)
    # 작성이 끝난 제목·학번 표시와 하이퍼링크, 문서 양식의 스타일/머리말/꼬리말을 둔다.
    body = document._element.body
    title_and_author = {para._p for para in document.paragraphs[:2]}
    for child in list(body):
        if child.tag != qn("w:sectPr") and child not in title_and_author:
            body.remove(child)
    for para in document.paragraphs[:2]:
        para.paragraph_format.space_after = Pt(10)
    if args.submission_date:
        date_field = "제출일: ____________"
        date_run = next((run for run in document.paragraphs[1].runs if date_field in run.text), None)
        if date_run is None:
            parser.error("보고서 양식에서 제출일 빈칸을 찾지 못했습니다.")
        date_run.text = date_run.text.replace(date_field, f"제출일: {args.submission_date.isoformat()}")

    heading(document, "요약")
    overview = f"사람과 컴퓨터가 고른 숫자열 1,660개를 모아 출처를 구분했다. 앞 100개에서 계산한 특징 여섯 개로 기준선 두 개와 수업 모델 일곱 개를 비교했다. {chosen}의 Valid 균형 정확도는 임계값 {spec['threshold']:.2f}에서 {pct(measured['balanced_accuracy'])}였다."
    if final:
        overview += f" 고정한 설정으로 Test {metrics['n']}개를 평가한 균형 정확도는 {pct(metrics['balanced_accuracy'])}였다."
    p(document, overview)
    heading(document, "1. 문제 정의")
    p(document, student.get("problem", "사람에게 무작위로 숫자를 고르라고 하면 같은 숫자가 연달아 나오는 걸 피할까? 이를 확인하기 위해 사람이 고른 숫자열과 컴퓨터가 만든 숫자열의 반복 패턴을 비교했다."))
    heading(document, "평가 기준", 2)
    p(document, student.get("cost", "두 종류의 오분류에 각각 비용 1을 주고, 두 집단의 재현율을 같은 비중으로 반영하는 균형 정확도를 썼다. Valid 목표는 75% 이상이면서 반복률 기준선을 넘는 것이다. 사람 점수 상위 50개에 실제 사람 숫자열이 몇 개 있는지도 셌다."))
    heading(document, "2. 데이터")
    table(document, ["항목", "내용"], [
        ["출처", "사람 830개는 공개 연구 자료 [1]. 컴퓨터 830개는 Python MT19937에서 각 자리를 1~9 균등 추출."],
        ["관측 단위", "원본 숫자열 하나가 한 행이다. 숫자 200개, 표본 정보와 정답 5열. 양성은 사람(1), 전체의 50%."],
        ["분할", "Train 996, Valid 332, Test 332. 각 집합의 사람과 컴퓨터 수가 같다. 원본 숫자열 단위로 나눴다."],
        ["정제", "연구진 기준으로 사람 원자료 851개 중 21개를 제외했다. 정제 자료에서 결측·범위 벗어남·완전 중복은 각 0건."],
    ], [3.1, 13.9])
    p(document, "자료를 나눈 뒤 숫자열마다 앞 20자리, 50자리, 100자리에서 특징을 계산했다. 표본 ID와 출처, 원자료의 행 번호, 정답은 모델 입력에서 뺐다. 표준화에 필요한 값은 학습 자료에서 구했다.", after=0)

    heading(document, "2. 데이터와 탐색 그래프", new_page=True)
    p(document, "특징은 연속 반복률, 두 칸 간격 반복률, 이웃 차이가 1인 비율, 숫자 사용 빈도의 불균형, 숫자쌍 반복률, 이웃 숫자의 평균 절대 차이다. 연속 반복률은 같은 숫자가 붙어 나온 횟수를 가능한 인접쌍 수로 나눠 구했다.")
    figure(document, ROOT / "results/eda/01_repeat_rate.png",
           "그림 1. Train에서 연속 반복률 평균은 사람 4.29%, 컴퓨터 11.16%였다. 사람 숫자열에 낮은 반복률이 많지만 두 분포가 겹치는 구간도 있다.", 14.6)
    figure(document, ROOT / "results/eda/02_frequency_imbalance.png",
           "그림 2. 숫자별 빈도 불균형은 사람 8.92%, 컴퓨터 11.08%였다. 이 표본에서는 사람이 숫자들을 평균적으로 더 고르게 사용했다.", 14.6)

    heading(document, "3. 기준선과 모델 비교", new_page=True)
    repeat_rule = "내가 채택한 반복률 규칙" if student.get("rule_accepted") else "연속 반복률을 이용한 규칙"
    p(document, f"먼저 모든 숫자열을 컴퓨터로 분류하는 방법과 {repeat_rule}을 비교했다. 이 규칙에서는 연속 반복률이 {pct(spec['rule_threshold'])} 미만인 숫자열을 사람으로 분류했다. 1~9에서 숫자를 하나씩 독립적으로 고를 때 직전과 같은 숫자가 나올 확률은 1/9이다. 그다음 일곱 모델을 같은 Valid 332개에 적용했다.")
    rows = [[r["rank"], r["name"], pct(r["balanced_accuracy"]), pct(r["precision"]),
             pct(r["recall"]), f"{r['f1']:.3f}", f"{r['roc_auc']:.3f}"]
            for r in v["scoreboard"]]
    table(document, ["순위", "모델 / 기준선", "균형 정확도", "정밀도", "재현율", "F1", "ROC-AUC"], rows,
          [1.1, 4.5, 2.6, 2.2, 2.2, 2.1, 2.3])
    p(document, "모델의 임계값은 0.50이다. 정밀도와 재현율은 사람 클래스 기준이며, 사람으로 예측한 표본이 없으면 정밀도를 0으로 표시했다.", size=9.25)
    figure(document, RESULTS / "03_model_ranking.png",
           "그림 3. 모델과 두 기준선의 Valid 균형 정확도.", 14.7)
    p(document, "Valid에서 반복률이 낮은 순서로 고른 50개는 모두 사람 숫자열이었다. 검토할 표본을 먼저 좁힐 때는 반복률 규칙도 쓸 수 있었다.", after=0)

    heading(document, "4. 과적합과 임계값", new_page=True)
    figure(document, RESULTS / "04_tree_depth.png",
           f"그림 4. 결정 트리의 깊이 제한(3)을 없애자 Train은 {pct(depths[2]['train'])}에서 {pct(depths[-1]['train'])}로 올랐고 Valid는 {pct(depths[2]['valid'])}에서 {pct(depths[-1]['valid'])}로 떨어져 과적합 양상이 나타났다.", 15.2)
    heading(document, "관측 길이와 특징 제거", 2)
    table(document, ["비교", "Valid 균형 정확도"], [
        ["앞 20 / 50 / 100개", " / ".join(pct(r["balanced_accuracy"]) for r in v["lengths"])],
        ["기본 특징 6개", pct(v["ablation"][0]["balanced_accuracy"])],
        ["연속 반복률 제거", pct(v["ablation"][1]["balanced_accuracy"])],
        ["연속 반복률과 두 칸 반복률 함께 제거", pct(v["ablation"][2]["balanced_accuracy"])],
    ], [11.1, 5.9])
    p(document, "길이를 비교할 때는 같은 숫자열을 쓰고 앞에서부터 읽는 자리 수만 바꿨다.")
    heading(document, "후보와 임계값 선택", 2)
    contenders = [r for r in v["scoreboard"] if r["kind"] == "model"][:2]
    cv = selected_row["cv_mean"]
    p(document, f"기본 임계값에서 {chosen}의 Valid 점수는 {pct(selected_row['balanced_accuracy'])}, Train 5겹 교차검증 평균은 {pct(cv)}였다. Valid 1위와 2위의 차이는 {(contenders[0]['balanced_accuracy'] - contenders[1]['balanced_accuracy'])*100:.2f}%p였다. 점수 차이가 작아서 두 모델의 성능은 비슷하다고 봤고, Valid 점수가 조금 더 높았던 {chosen}을 후보로 골랐다.")
    checks = [r for r in v["thresholds"] if r["threshold"] in (.4, .5, .6, .7, .8)]
    table(document, ["임계값", "정밀도", "재현율", "균형 정확도", "FP", "FN"], [
        [f"{r['threshold']:.2f}", pct(r["precision"]), pct(r["recall"]), pct(r["balanced_accuracy"]), r["fp"], r["fn"]]
        for r in checks], [2.6, 3.0, 3.0, 3.8, 2.3, 2.3])
    p(document, f"Valid에서 0.05 간격으로 임계값을 비교했다. 균형 정확도가 가장 높았던 {spec['threshold']:.2f}을 최종 임계값으로 정했다.", after=0)

    heading(document, "5. 판정 결과와 해석", new_page=True)
    if final:
        p(document, f"{chosen}을 Train에서 학습한 뒤 Test에서 한 번 평가했다. 균형 정확도는 {pct(metrics['balanced_accuracy'])}였다. 임계값을 고른 Valid의 {pct(measured['balanced_accuracy'])}와 차이는 {abs(metrics['balanced_accuracy']-measured['balanced_accuracy'])*100:.2f}%p다.")
    else:
        p(document, f"아래 혼동행렬은 숫자열의 앞 {spec['length']}자리에서 구한 특징을 바탕으로 {chosen}이 임계값 {spec['threshold']:.2f}에서 Valid를 분류한 결과다. Test 자료는 평가에 사용하지 않았다.")
    figure(document, RESULTS / "05_confusion_matrix.png",
           f"그림 5. {status} {metrics['n']}개 중 사람 {metrics['tp']}개와 컴퓨터 {metrics['tn']}개를 맞혔다. 컴퓨터를 사람으로 본 경우는 {metrics['fp']}개, 사람을 컴퓨터로 본 경우는 {metrics['fn']}개였다.", 10.5)
    top_count = metrics["top_k"]
    top_human = metrics["top_k_tp"]
    if top_human == top_count:
        top_summary = f"{chosen} 점수가 가장 높은 {top_count}개는 모두 사람이 만든 숫자열이었다."
    else:
        top_summary = f"{chosen} 점수가 가장 높은 {top_count}개 중 사람이 만든 숫자열은 {top_human}개였다."
    p(document, f"{top_summary} 같은 {status}에서 {top_count}개를 무작위로 골랐다면 사람 숫자열은 평균 {metrics['random_expected_tp']:.0f}개 나온다.")
    flag = v["importance"][0]
    p(document, f"Valid에서 특징별로 값의 순서를 섞어 봤다. 두 칸 반복률을 섞었을 때 균형 정확도가 평균 {flag['mean']*100:.2f}%p 떨어져 하락 폭이 가장 컸다.")
    examples = []
    for actual in (0, 1):
        errors = [r for r in cases if r["actual"] == actual and r["prediction"] != actual]
        if errors:
            sample = max(errors, key=lambda r: abs(r["score"] - spec["threshold"]))
            examples.append([sample["sample_id"], "컴퓨터 → 사람" if actual == 0 else "사람 → 컴퓨터",
                             f"{sample['score']:.3f}", pct(sample["repeat_rate"]), pct(sample["lag2_repeat_rate"])])
    table(document, [f"{status} 표본", "실제 → 예측", "사람 점수", "연속 반복률", "두 칸 반복률"],
          examples, [3, 4.5, 3, 3.25, 3.25])
    p(document, "틀린 사례 중 사람 점수가 판정 기준과 가장 멀었던 표본을 오류 유형별로 골랐다. 컴퓨터가 만든 숫자열에도 반복이 적은 경우가 있었고, 사람이 고른 숫자열에도 반복이 많은 경우가 있었다.")
    p(document, student.get("proposal", "이 방법을 수업에서 써 본다면 분류 결과와 두 반복률을 나란히 보여 주고, 틀린 표본도 같이 살펴보고 싶다. 다른 참가자나 다른 난수 생성기로 만든 자료에서도 비슷한 결과가 나올지는 확인이 필요하다."), after=0)

    heading(document, "6. AI 활용과 숫자 검증", new_page=True)
    p(document, "Codex에 데이터 처리와 모델 학습 코드, 그래프 제작, 표 정리를 맡겼다. Codex로 작성한 별도 검산 코드가 원본 Train CSV와 저장된 예측을 읽어 아래 수치를 다시 계산했다.")
    hand = ver["one_row_repeat"]
    checked = ver["saved_test_predictions"] if final else ver["valid_at_frozen_threshold"]
    table(document, ["확인한 숫자", "다른 방법으로 확인", "결과"], [
        ["Train의 사람 표본 수", "원본 Train CSV의 label=1 행을 따로 셈", f"{ver['train_counts']['1']}개"],
        [f"{hand['sample_id']}의 연속 반복률", f"독립 코드로 왼쪽 위치 {', '.join(map(str, hand['matching_left_positions']))}의 인접쌍을 찾아 {hand['denominator']}로 나눔", f"{pct(hand['repeat_rate'])}"],
        [f"{status} 균형 정확도", f"저장 예측에서 (TP {checked['tp']} ÷ 166 + TN {checked['tn']} ÷ 166) ÷ 2", pct(checked["balanced_accuracy"])],
        [f"{status} 상위 50개 적중수", "저장한 점수의 내림차순으로 행을 정리해 실제 사람을 셈", f"{checked['top50_actual_human']}개"],
    ], [4.5, 9.7, 2.8])
    if student.get("verification"):
        p(document, student["verification"])
    heading(document, "7. 회고", 1)
    if student.get("reflection"):
        p(document, student["reflection"])
    else:
        p(document, f"연속 반복률을 빼면 점수가 떨어질 거라는 예상과 달리 Valid 균형 정확도는 {pct(v['ablation'][1]['balanced_accuracy'])}로 같았다. 두 칸 반복률까지 빼자 {pct(v['ablation'][2]['balanced_accuracy'])}로 떨어졌다. 한 특징을 빼도 다른 특징에 반복 습관을 보여 주는 정보가 남아 있었을 수 있다고 생각했다.")
    heading(document, "참고문헌")
    sources_line(document, 1, "Angelike, T., & Musch, J. (2024). A comparative evaluation of measures to assess randomness in human-generated sequences. Behavior Research Methods, 56, 7831–7848.", "https://doi.org/10.3758/s13428-024-02456-7")
    sources_line(document, 2, "공개 데이터와 코드, OSF xwzup, CC BY 4.0.", "https://osf.io/xwzup/")
    sources_line(document, 3, "인공지능 모델링 2학기 프로젝트 안내.", "https://sour-tile-80c.notion.site/2-4246919f29fd80619de4c9034bc73431")
    sources_line(document, 4, "분류와 모델 평가, 수업 노션.", "https://abrupt-hedge-9ed.notion.site/3f107f28b1a481baa794f2228581b5d3")
    sources_line(document, 5, "scikit-learn 1.8 사용 설명서.", "https://scikit-learn.org/1.8/user_guide.html")

    heading(document, "부록", new_page=True)
    p(document, "실험 규칙은 저장소의 CLAUDE.md, 파이썬 패키지 버전은 requirements-lock.txt, 실행 순서와 자료 위치는 README.md에 있다. 아래는 ai_log.md의 실행 전 예상과 결과 기록이다.")
    log = (ROOT / "ai_log.md").read_text(encoding="utf-8")
    # Markdown 표를 양식의 표로 옮긴다. 실험 전 예상과 사후 관찰은 원래 순서대로 둔다.
    block = []
    for line in [*log.splitlines(), ""]:
        if line.startswith("|"):
            cells = [part.strip() for part in line.strip("|").split("|")]
            if not all(set(cell) <= {"-", ":", " "} for cell in cells):
                block.append(cells)
            continue
        if block:
            width = {5: [2.5, 3.5, 2.7, 5.3, 3], 2: [4.2, 12.8]}[len(block[0])]
            table(document, block[0], block[1:], width)
            block = []
        if line and not line.startswith("# "):
            p(document, line.lstrip("# "), size=9.25, after=4)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    document.save(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
