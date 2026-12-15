"""운영 평가 리포트 (책 14.9~14.10, 표 14-4·14-7).

    python -m ops.eval.report

오프라인 평가 묶음(역량 질문 회귀, 평가 세트, 시나리오, 후보 평가, 누출)과 데이터 상태 경보,
시범 운영 로그의 지표를 한 화면에 낸다. ROI 틀(표 14-4)의 칸 가운데 이 저장소의 데이터로 셀 수
없는 것은 '운영 기록 필요'로 남긴다 — 숫자를 지어내지 않는다.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from graph.memory import InMemoryGraph
from ops.metrics import data_state, pilot, structural
from pipeline.load import build

KST = timezone(timedelta(hours=9))


def main() -> None:
    built = build()
    g = InMemoryGraph(built[0])
    print("== 구조 경보 지표 넷 (목표 0) ==")
    for k, v in structural.compute(g, built).items():
        print(f"  {k:<34}{v:.1%}")
    print("== 데이터 상태 경보 ==")
    for at in ("2026-07-07T12:00:00+09:00", "2026-07-21T12:00:00+09:00"):
        drift = data_state.standards_drift(datetime.fromisoformat(at))
        print(f"  {at[:10]} 관리 기준 불일치 {len(drift)}건"
              + (f" — 예: {drift[0]['tag']} {drift[0]['used']} ≠ {drift[0]['current']} ({drift[0]['source']})" if drift else ""))
    up, tot = data_state.upper_registered_ratio(g, datetime(2026, 7, 1, tzinfo=KST), datetime(2026, 9, 1, tzinfo=KST))
    print(f"  상위 기능위치에 등록된 베어링 작업 {up}/{tot}")
    print("== 표 14-7. 시범 운영 지표 ==")
    for w in (1, 3, 8):
        m = pilot.week_metrics(w)
        print(f"  {w}주 차: 질문 {m['questions']}, 역할별 {m['by_role']}, 상태 {m['status']}, 채택률 {m['adoption']},"
              f" 별칭 미스 {m['alias_miss']}")
    print(f"  공급자 장애일: {', '.join(pilot.provider_outage_days())}")
    print("== 표 14-4. ROI 산정의 틀 ==")
    print("  이상 사건당 경보에서 첫 대응 결정까지 걸린 시간: 기준선 40분 (1장) / 시범 운영: 운영 기록 필요")
    print("  출하 보류 중 사후 해제 비율: 운영 기록 필요 (MES 보류 해제 사유 연동 후)")
    print("  원인 확인까지의 정지 횟수: 3월 9일 1회 (오후 정지) — 정비 기록에서 셈")
    print("  운영 인력·모델 호출 비용: 추적 기록의 호출 수 × 단가, 층 주인 검토 시간 포함")


if __name__ == "__main__":
    main()
