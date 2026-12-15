"""엔터티 해석 단계별 비율과 문서 추출 결과 (책 표 6-3, 6-5).

    python -m pipeline.report
"""
from __future__ import annotations

from pipeline.load import build

STAGES = [("alias", "1단 별칭표"), ("rule", "2단 명명 규칙"), ("similarity", "3단 유사도"),
          ("review", "4단 사람 검토(확정분)"), ("ambiguous", "모호 → 검토 큐"), ("unresolved", "미해석 → 검토 큐")]


def main() -> None:
    _, rep = build(cache=False)
    total = sum(rep.resolution.values()) or 1
    print("표 6-3. 엔터티 해석 단계별 비율 (합성 데이터)")
    print(f"{'단계':<22}{'건수':>6}{'비율':>8}")
    for k, label in STAGES:
        n = rep.resolution.get(k, 0)
        print(f"{label:<22}{n:>6}{n / total:>8.1%}")
    print(f"{'합계':<22}{total:>6}")
    print()
    print("표 6-5. 정비보고서 추출 (규칙 추출기)")
    print(f"{'보고서':<18}{'대상 표기':<16}{'해석':<16}{'방식':<12}{'근거 위치 있는 필드':>8}")
    for x in rep.extraction:
        print(f"{x['report']:<18}{x['subject']:<16}{str(x['resolved_to']):<16}{str(x['method']):<12}{x['fields_with_span']:>8}/6")
    print()
    print(f"검토 큐 {len(rep.review_queue)}건, 적재 차단(C-01/C-02) {len(rep.violations)}건, 경고 {len(rep.warnings)}건")


if __name__ == "__main__":
    main()
