"""수업 보고서 양식과 저장한 실험 결과로 DOCX를 만든다."""

import argparse
import json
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

    heading(document, "요약")
    result_sentence = (f"고정한 설정으로 Test {metrics['n']}개를 평가한 균형 정확도는 {pct(metrics['balanced_accuracy'])}였다."
                       if final else "최종 Test 성적은 최종 판정 요청 후 같은 설정으로 기록한다.")
    p(document, f"사람과 컴퓨터가 고른 숫자열 1,660개를 모아 출처를 구분했다. 앞 100개에서 계산한 특징 여섯 개로 기준선 두 개와 수업 모델 일곱 개를 비교했다. {chosen}의 Valid 균형 정확도는 임계값 {spec['threshold']:.2f}에서 {pct(measured['balanced_accuracy'])}였다. {result_sentence}")
    heading(document, "1. 문제 정의")
    p(document, "2024년 홍콩에서는 재무책임자를 사칭한 딥페이크 화상회의 뒤 약 2억 홍콩달러가 송금된 사건이 있었다[6]. 이 사례를 보고 화면에 나타난 결과만으로 그 출처를 판단하는 일이 얼마나 어려운지 궁금해졌다. 이번에는 출처를 아는 두 집단을 비교할 수 있도록, 사람이 고른 숫자열과 컴퓨터가 뽑은 숫자열로 범위를 좁혔다.")
    p(document, student.get("problem", "무작위로 숫자를 고르라고 하면 사람은 같은 수가 이어지는 순간을 의식할 수 있다. 반대로 독립적으로 숫자를 뽑는 컴퓨터에서는 방금 뽑은 수가 다시 나와도 이상할 이유가 없다. 이 차이가 처음 보는 숫자열에도 남는지 확인했다. 교육 활동의 진행자는 한 숫자열을 보고 사람 또는 컴퓨터로 분류한 뒤, 판단할 때 어떤 특징을 참고했는지 설명한다."))
    p(document, student.get("cost", "실제 사람의 숫자열을 컴퓨터로 보는 오류와, 컴퓨터의 숫자열을 사람으로 보는 오류에 각각 비용 1을 주었다. 두 집단의 재현율을 같은 비중으로 반영하는 균형 정확도를 주 지표로 삼았다. Valid 목표는 75% 이상이면서 반복률 기준선을 넘는 것이다. 또한 사람이 만든 것으로 보이는 상위 50개를 검토할 때 실제 사람 숫자열이 몇 개 드는지도 따로 셌다."))
    heading(document, "2. 데이터")
    table(document, ["항목", "내용"], [
        ["출처", "사람 830개는 공개 연구 자료 [1]. 컴퓨터 830개는 Python MT19937에서 각 자리를 1~9 균등 추출."],
        ["관측 단위", "원본 숫자열 하나가 한 행이다. 숫자 200개, 표본 정보와 정답 5열. 양성은 사람(1), 전체의 50%."],
        ["분할", "Train 996, Valid 332, Test 332. 각 집합의 사람과 컴퓨터 수가 같다. 원본 숫자열 단위로 나눴다."],
        ["정제", "연구진 기준으로 사람 원자료 851개 중 21개를 제외했다. 정제 자료에서 결측·범위 벗어남·완전 중복은 각 0건."],
    ], [3.1, 13.9])
    p(document, "분할을 고정한 뒤 각 행의 앞 20개, 50개, 100개를 사용했다. 모델에 넣은 것은 숫자열에서 계산한 특징뿐이다. 표본 ID, 출처, 행 번호와 정답을 입력에서 뺐고 표준화는 각 모델의 학습 자료 안에서 맞췄다.", after=0)

    heading(document, "2. 데이터와 탐색 그래프", new_page=True)
    p(document, "특징은 연속 반복률, 두 칸 간격 반복률, 이웃 차이가 1인 비율, 숫자 사용 빈도의 불균형, 숫자쌍 반복률, 이웃 숫자의 평균 절대 차이다. 연속 반복률은 같은 숫자가 붙어 나온 횟수를 가능한 인접쌍 수로 나눠 구했다.")
    figure(document, ROOT / "results/eda/01_repeat_rate.png",
           "그림 1. Train에서 연속 반복률 평균은 사람 4.29%, 컴퓨터 11.16%였다. 사람 숫자열에 낮은 반복률이 많지만 두 분포가 겹치는 구간도 있다.", 14.6)
    figure(document, ROOT / "results/eda/02_frequency_imbalance.png",
           "그림 2. 숫자별 빈도 불균형은 사람 8.92%, 컴퓨터 11.08%였다. 이 표본에서는 사람이 숫자들을 평균적으로 더 고르게 사용했다.", 14.6)

    heading(document, "3. 기준선과 모델 비교", new_page=True)
    rule_ownership = ("학생이 채택한" if student.get("rule_accepted") else "준비 단계에서 제안한")
    p(document, f"모든 숫자열을 컴퓨터로 분류하는 기준선과 {rule_ownership} 반복률 규칙을 먼저 계산했다. 두 번째 규칙은 연속 반복률이 {pct(spec['rule_threshold'])} 미만이면 사람으로 분류한다. 독립 균등 추출에서 다음 숫자가 이전과 같을 확률은 1/9다. 이어서 일곱 모델을 같은 Valid 332개에 적용했다.")
    rows = [[r["rank"], r["name"], pct(r["balanced_accuracy"]), pct(r["precision"]),
             pct(r["recall"]), f"{r['f1']:.3f}", f"{r['roc_auc']:.3f}"]
            for r in v["scoreboard"]]
    table(document, ["순위", "모델 / 기준선", "균형 정확도", "정밀도", "재현율", "F1", "ROC-AUC"], rows,
          [1.1, 4.5, 2.6, 2.2, 2.2, 2.1, 2.3])
    figure(document, RESULTS / "03_model_ranking.png",
           "그림 3. Valid 순위표. 수업 모델은 기본 임계값 0.50, 반복률 규칙은 1/9 기준이다. 정밀도와 재현율은 사람 클래스 기준이며, 양성 예측이 0건인 경우 정밀도를 0으로 표시했다.", 14.7)
    p(document, "로지스틱 회귀부터 부스팅까지 모두 반복률 기준선을 넘었다. 사람 규칙은 모델보다 전체 분류 성적이 낮았지만, 반복률이 특히 낮은 순서로 검토한 상위 50개에는 사람 숫자열이 50개 있었다. 전체 분류와 상위 몇 건만 검토하는 일은 평가 결과가 달라질 수 있다.", after=0)

    heading(document, "4. 과적합과 임계값", new_page=True)
    figure(document, RESULTS / "04_tree_depth.png",
           f"그림 4. 결정 트리 깊이 3은 Train {pct(depths[2]['train'])}, Valid {pct(depths[2]['valid'])}였다. 깊이 제한을 풀자 Train {pct(depths[-1]['train'])}, Valid {pct(depths[-1]['valid'])}로 간격이 벌어졌다.", 15.2)
    p(document, "깊은 트리는 학습 표본의 세부 패턴까지 외울 수 있다. 이번에는 깊이 3을 넘기자 Train 점수가 더 오르는 동안 Valid 점수가 내려갔다.")
    heading(document, "관측 길이와 특징 제거", 2)
    table(document, ["비교", "Valid 균형 정확도"], [
        ["앞 20 / 50 / 100개", " / ".join(pct(r["balanced_accuracy"]) for r in v["lengths"])],
        ["기본 특징 6개", pct(v["ablation"][0]["balanced_accuracy"])],
        ["연속 반복률 제거", pct(v["ablation"][1]["balanced_accuracy"])],
        ["연속 반복률과 두 칸 반복률 함께 제거", pct(v["ablation"][2]["balanced_accuracy"])],
    ], [11.1, 5.9])
    p(document, "길이를 바꿔도 같은 사람과 컴퓨터 표본을 비교했다. 연속 반복률 한 개를 빼도 이번 점수는 같았지만, 두 칸 반복률까지 빼자 점수가 떨어졌다. 반복 관련 정보가 서로 일부 보완한다는 해석과 맞는 결과다.")
    heading(document, "후보와 임계값 선택", 2)
    contenders = [r for r in v["scoreboard"] if r["kind"] == "model"][:2]
    cv = selected_row["cv_mean"]
    p(document, f"{chosen}의 기본 Valid 점수는 {pct(selected_row['balanced_accuracy'])}, Train 5겹 교차검증 평균은 {pct(cv)}였다. Valid 상위 두 모델의 차이는 {(contenders[0]['balanced_accuracy'] - contenders[1]['balanced_accuracy'])*100:.2f}%p로 작았다. {chosen}을 쓴 이유는 같은 자료와 설정에서 비교했을 때 검증 결과가 가장 앞선 후보였기 때문이다.")
    checks = [r for r in v["thresholds"] if r["threshold"] in (.4, .5, .6, .7, .8)]
    table(document, ["임계값", "정밀도", "재현율", "균형 정확도", "FP", "FN"], [
        [f"{r['threshold']:.2f}", pct(r["precision"]), pct(r["recall"]), pct(r["balanced_accuracy"]), r["fp"], r["fn"]]
        for r in checks], [2.6, 3.0, 3.0, 3.8, 2.3, 2.3])
    p(document, f"Valid에서 0.05 간격으로 임계값을 비교했다. {spec['threshold']:.2f}에서 균형 정확도가 {pct(measured['balanced_accuracy'])}로 가장 높았으며, 이 값을 후보 설정에 저장했다.", after=0)

    heading(document, "5. 판정 결과와 해석", new_page=True)
    if final:
        p(document, f"{chosen}을 Train에서 학습한 뒤 Test에서 한 번 평가했다. 균형 정확도는 {pct(metrics['balanced_accuracy'])}였다. 임계값을 고른 Valid의 {pct(measured['balanced_accuracy'])}와 차이는 {abs(metrics['balanced_accuracy']-measured['balanced_accuracy'])*100:.2f}%p다.")
    else:
        p(document, f"현재 혼동행렬은 후보를 고르는 데 쓴 Valid 결과다. 고정 후보는 {chosen}, 길이 {spec['length']}, 임계값 {spec['threshold']:.2f}다. 최종 판정 전까지 Test 점수는 보류했다.")
    figure(document, RESULTS / "05_confusion_matrix.png",
           f"그림 5. {status} {metrics['n']}개 중 사람 {metrics['tp']}개와 컴퓨터 {metrics['tn']}개를 맞혔다. 컴퓨터를 사람으로 본 경우는 {metrics['fp']}개, 사람을 컴퓨터로 본 경우는 {metrics['fn']}개였다.", 10.5)
    p(document, f"검토 예산 50개를 적용하면 모델 점수 상위 50개 중 실제 사람 숫자열은 {metrics['top_k_tp']}개였다. Precision@50은 {pct(metrics['precision_at_k'])}이고, 같은 집합에서 무작위로 50개를 골랐을 때의 기대값 {metrics['random_expected_tp']:.0f}개와 비교하면 {metrics['lift_at_k']:.2f}배다.")
    flag = v["importance"][0]
    p(document, f"Valid에서 두 칸 반복률을 섞었을 때 균형 정확도가 평균 {flag['mean']*100:.2f}%p 내려 가장 큰 변화가 나타났다. 이 값은 나머지 특징을 유지했을 때 모델이 그 열에 얼마나 의존했는지를 보여 준다.")
    examples = []
    for actual in (0, 1):
        errors = [r for r in cases if r["actual"] == actual and r["prediction"] != actual]
        if errors:
            sample = max(errors, key=lambda r: abs(r["score"] - spec["threshold"]))
            examples.append([sample["sample_id"], "컴퓨터 → 사람" if actual == 0 else "사람 → 컴퓨터",
                             f"{sample['score']:.3f}", pct(sample["repeat_rate"]), pct(sample["lag2_repeat_rate"])])
    table(document, [f"{status} 표본", "실제 → 예측", "사람 점수", "연속 반복률", "두 칸 반복률"],
          examples, [3, 4.5, 3, 3.25, 3.25])
    p(document, "틀린 사례는 각 오류 방향에서 점수가 판정 기준과 가장 멀었던 표본이다. 컴퓨터 표본에서도 반복이 우연히 적을 수 있고, 사람 표본에서도 반복이 많이 나올 수 있다. 이런 겹침이 개별 판정을 어렵게 만든다.")
    p(document, student.get("proposal", "수업 활동에서는 판정과 함께 두 반복률을 보여 주고, 틀린 표본도 함께 살펴보는 방식을 제안한다. 다른 참가자나 난수원에 같은 결과가 나오는지는 새 자료로 확인할 필요가 있다."), after=0)

    heading(document, "6. AI 활용과 숫자 검증", new_page=True)
    p(document, "Codex에 데이터 처리와 모델 학습 코드, 그래프 제작, 표 정리를 맡겼다. 아래에는 별도 계산으로 비교한 결과를 적었다. 학생이 직접 확인한 숫자는 본인이 수행한 방법과 결과가 있는 경우에만 기록한다.")
    hand = ver["one_row_repeat"]
    checked = ver["saved_test_predictions"] if final else ver["valid_at_frozen_threshold"]
    table(document, ["확인한 숫자", "다른 방법으로 확인", "결과"], [
        ["Train의 사람 표본 수", "원본 Train CSV의 label=1 행을 따로 셈", f"{ver['train_counts']['1']}개"],
        [f"{hand['sample_id']}의 연속 반복률", f"독립 코드로 왼쪽 위치 {', '.join(map(str, hand['matching_left_positions']))}의 인접쌍을 찾아 {hand['denominator']}로 나눔", f"{pct(hand['repeat_rate'])}"],
        [f"{status} 균형 정확도", f"저장 예측에서 (TP {checked['tp']} ÷ 166 + TN {checked['tn']} ÷ 166) ÷ 2", pct(checked["balanced_accuracy"])],
        [f"{status} 상위 50개 적중수", "저장한 점수의 내림차순으로 행을 정리해 실제 사람을 셈", f"{checked['top50_actual_human']}개"],
    ], [4.5, 9.7, 2.8])
    p(document, student.get("verification", "위 표는 AI가 작성한 별도 계산으로 검산한 값이다. 학생 직접 검산은 확인 기록을 받을 때 추가한다."))
    heading(document, "7. 회고", 1)
    if student.get("reflection"):
        p(document, student["reflection"])
    else:
        p(document, "실험에서 연속 반복률만 빼도 점수가 떨어질 것으로 예상했지만, 두 칸 반복률이 남아 있을 때는 같은 점수가 나왔다. 특징이 모델에서 중요하다는 것과 그 특징 하나가 꼭 필요하다는 것을 구분해야 한다. 이 항목의 학생 개인 회고는 본인 기록을 받을 때 추가한다.")
    heading(document, "참고문헌")
    sources_line(document, 1, "Angelike, T., & Musch, J. (2024). A comparative evaluation of measures to assess randomness in human-generated sequences. Behavior Research Methods, 56, 7831–7848.", "https://doi.org/10.3758/s13428-024-02456-7")
    sources_line(document, 2, "공개 데이터와 코드, OSF xwzup, CC BY 4.0.", "https://osf.io/xwzup/")
    sources_line(document, 3, "인공지능 모델링 2학기 프로젝트 안내.", "https://sour-tile-80c.notion.site/2-4246919f29fd80619de4c9034bc73431")
    sources_line(document, 4, "분류와 모델 평가, 수업 노션.", "https://abrupt-hedge-9ed.notion.site/3f107f28b1a481baa794f2228581b5d3")
    sources_line(document, 5, "scikit-learn 1.8 사용 설명서.", "https://scikit-learn.org/1.8/user_guide.html")
    sources_line(document, 6, "홍콩 정부(2024.6.26), 딥페이크 사기 대응 관련 입법회 답변.", "https://www.info.gov.hk/gia/general/202406/26/P2024062600192.htm")
    p(document, "AI 도움은 Codex로 받았다. 데이터 탐색과 보고서 2번 작업은 2026-12-10, 모델 비교와 보고서 정리는 2026-12-20에 진행했다.", size=9.25)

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
