#!/usr/bin/env python3
"""사용자의 보고서 양식에서 2번만 지표·그림으로 채운다. docx 패키지 필요."""
import argparse
import copy
import json
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    d = Document(args.source)
    body = d._element.body
    start = next(p for p in d.paragraphs if p.text.strip() == "2. 데이터")
    end = next(p for p in d.paragraphs if p.text.strip().startswith("3. 기준선과 모델 비교"))
    title_properties = copy.deepcopy(start._p.pPr)
    title_run_properties = copy.deepcopy(start.runs[0]._r.rPr) if start.runs else None
    children = list(body)
    for node in children[children.index(start._p):children.index(end._p)]:
        body.remove(node)

    def insert_p(text="", heading=False):
        p = d.add_paragraph()
        end._p.addprevious(p._p)
        pf = p.paragraph_format
        pf.space_before = Pt(5 if heading else 0)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.1
        pf.keep_with_next = heading
        r = p.add_run(text)
        r.font.name = "맑은 고딕"
        r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "맑은 고딕")
        r.font.size = Pt(10)
        r.font.bold = heading
        r.font.color.rgb = RGBColor.from_string("222222")
        return p

    h = insert_p("2. 데이터", True)
    if title_properties is not None:
        h._p.remove(h._p.pPr)
        h._p.insert(0, title_properties)
    if title_run_properties is not None:
        h.runs[0]._r.remove(h.runs[0]._r.rPr)
        h.runs[0]._r.insert(0, title_run_properties)
    h.paragraph_format.keep_with_next = True

    def table(headers, rows, widths):
        t = d.add_table(rows=1, cols=len(headers))
        end._p.addprevious(t._tbl)
        t.autofit = False
        for col, width in zip(t.columns, widths):
            col.width = Cm(width)
        for row_data in [headers] + rows:
            cells = t.rows[0].cells if row_data is headers else t.add_row().cells
            for i, (c, text) in enumerate(zip(cells, row_data)):
                c.width = Cm(widths[i])
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.line_spacing = 1.05
                r = p.add_run(text)
                r.font.name = "맑은 고딕"
                r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "맑은 고딕")
                r.font.size = Pt(9.5)
                r.bold = row_data is headers
                if row_data is headers:
                    shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), "DCE6F1")
                    c._tc.get_or_add_tcPr().append(shd)
                borders = OxmlElement("w:tcBorders")
                for side in ("top", "left", "bottom", "right"):
                    b = OxmlElement("w:"+side); b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:color"), "AEB5BD"); borders.append(b)
                c._tc.get_or_add_tcPr().append(borders)
            cant_split = OxmlElement("w:cantSplit"); cells[0]._tc.getparent().get_or_add_trPr().append(cant_split)
        repeat = OxmlElement("w:tblHeader"); t.rows[0]._tr.get_or_add_trPr().append(repeat)
        insert_p().paragraph_format.space_after = Pt(0)
        return t

    table(["항목", "값"], [
        ["출처 및 라이선스", "사람: Angelike·Musch(2024) 공개 연구, OSF xwzup, CC BY 4.0. 컴퓨터: Python random.Random(42)의 MT19937에서 1~9를 독립 균등 추출한 합성 자료."],
        ["행 수 / 열 수", "기본 자료 1,660행 × 205열(숫자 200열, 정답·추적용 5열). 한 행은 숫자열 하나. 특징 파일은 입력 특징 6열과 보조 4열로 총 10열."],
        ["정답과 양성 비율", "사람=1, 컴퓨터=0. 사람 830 / 전체 1,660 = 50.0%."],
        ["Train / Valid / Test", "996 / 332 / 332개(60:20:20). 각 집합에서 사람·컴퓨터 수는 각각 498·166·166개. 클래스별 원본 그룹 단위 층화 분할, seed=42. 모델·길이 비교와 최종 평가를 위해 Valid와 Test를 각각 확보했다."],
    ], [3.4, 13.6])
    insert_p("출처: https://osf.io/xwzup/ . 논문: https://doi.org/10.3758/s13428-024-02456-7")
    insert_p("자료 정제와 품질 확인", True)
    insert_p("사람 원자료 851명에서 원저자 기준으로 21명을 제외했다. 주사위 사용 1명, 비성실 응답 16명, 9개 숫자 미사용 1명, 동일 숫자 50회 이상 연속 1명, 응답 간격 중앙값 2초 이상 2명이다. 정제 후 결측 셀 0개, 허용 범위 밖 숫자 0개, 완전 동일 숫자열 중복 0개를 확인했다. 극단적인 특징값도 실제 행동일 수 있어 추가 삭제·대체하지 않았다. 연구 참여 조건과 정제에 따른 표본 선택의 한계가 있다.")
    insert_p("주요 열과 파생 특징", True)
    insert_p("digit_001~digit_200은 순서별 숫자(정수 1~9, 단위 없음), label은 출처 정답이다. sample_id는 표본 식별자, group_id는 분할 그룹, source와 source_row는 출처 추적용이다. 숫자열 앞 L=100개에서 아래 6개 특징을 계산했다. L=20·50도 같은 정의로 저장했다.")
    table(["특징", "계산 및 선택 이유"], [
        ["연속 반복률", "같은 숫자가 이웃한 횟수 ÷ (L−1). 반복 회피 습관을 살핀다. 비율 0~1."],
        ["두 칸 간격 반복률", "한 칸을 건너 같은 숫자가 나온 횟수 ÷ (L−2). 교대 반복을 살핀다. 비율 0~1."],
        ["차이 1 비율", "이웃 숫자의 절대 차이가 1인 횟수 ÷ (L−1). 연속된 숫자 선택을 살핀다. 비율 0~1."],
        ["빈도 불균형", "½×Σ|p(d)−1/9|, d=1~9. p(d)는 숫자 d의 비율이다. 사용량의 균등함을 살피며 0이면 균등, 범위 0~8/9."],
        ["숫자쌍 반복률", "((L−1)−서로 다른 순서쌍 수) ÷ (L−1). 이미 나온 쌍의 재사용을 살핀다. 비율 0~1."],
        ["평균 절대 차이", "이웃 숫자 간 절대 차이의 합 ÷ (L−1). 선택 사이 이동 폭을 살핀다. 범위 0~8."],
    ], [3.5, 13.5])
    insert_p("데이터 누수 방지", True)
    insert_p("고정한 원본 그룹 분할을 길이별 특징에도 유지했다. label은 정답으로만 쓰며 식별자·출처·원본 행 번호와 길이는 모델 입력에서 제외한다. 특징 계산 자체에는 학습할 기준값이 없다. 향후 스케일링 등은 Train에서만 학습한다. 전체 자료는 구조 검사만 하고, 아래 수치와 그래프는 Train 996개(사람·컴퓨터 각 498개)의 앞 100개로만 구했다. Valid는 특징 저장까지만 진행했으며, Test의 특징 통계·예측 점수는 계산하지 않았다.")
    insert_p("탐색 결과 (Train, L=100)", True)
    metrics = json.loads((ROOT / "results/eda/metrics.json").read_text())
    summary = {(x["label"],x["feature"]):x for x in metrics["features"]}
    feature_names = [("연속 반복률","repeat_rate"),("두 칸 간격 반복률","lag2_repeat_rate"),("차이 1 비율","adjacent_step_rate"),("빈도 불균형","frequency_imbalance"),("숫자쌍 반복률","pair_repeat_rate"),("평균 절대 차이","mean_abs_difference")]
    rows = []
    for name, key in feature_names:
        def fmt(label):
            v = summary[(label,key)]["mean"]
            return f"{v:.4f}" if key == "mean_abs_difference" else f"{v*100:.2f}%"
        rows.append([name,fmt(1),fmt(0)])
    table(["특징", "사람 평균 (n=498)", "컴퓨터 평균 (n=498)"], rows, [7,5,5])
    insert_p("비율은 숫자열별 계산값의 평균이다. 빈도 불균형의 %는 총변동거리를 100배 표시한 값으로 정답률이 아니다.")

    def figure(file, caption):
        p = insert_p()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(ROOT / "results/eda" / file), width=Cm(16.8))
        insert_p(caption)
    figure("01_repeat_rate.png", "그림 1. 사람의 연속 반복률 평균은 4.29%, 컴퓨터는 11.16%로 6.86%p 차이가 났다(반올림 전 차이). 컴퓨터는 독립 균등 추출의 기대값 11.11%에 가까웠다. 분포가 겹치므로 이 특징만으로 완벽하게 구분된다고 볼 수 없다. 출처: 고정 Train 자료에서 직접 계산.")
    figure("02_frequency_imbalance.png", "그림 2. 사람의 빈도 불균형 평균은 8.92%, 컴퓨터는 11.08%로 사람이 2.16%p 낮았다. 이 표본에서는 사람 쪽의 숫자별 사용 비율이 평균적으로 더 균등했다. 집단 간 겹침과 개인차가 있으므로 심리적 원인이나 분류 성능까지 확정하지 않는다. 출처: 고정 Train 자료에서 직접 계산.")
    insert_p("재현과 검산", True)
    insert_p("2026-12-10에 특징 추출·탐색 코드를 실행했다. Python 반복 계산과 별도의 NumPy 배열 계산으로 Train/Valid 특징값 23,904개가 오차 10⁻¹² 이내에서 일치함을 확인했다. 코드·특징 CSV·그림·지표를 프로젝트에 저장했다. 모델 학습과 성능 평가는 다음 단계이며, 위 계산 검산을 학생이 직접 수행한 검증으로 기록하지 않았다.")
    insert_p()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    d.save(args.output)
    check = Document(args.output)
    assert sum(p.text.strip() == "2. 데이터" for p in check.paragraphs) == 1
    assert len(check.inline_shapes) == 2
    assert any("23,904" in p.text for p in check.paragraphs)
    print(args.output)


if __name__ == "__main__":
    main()
