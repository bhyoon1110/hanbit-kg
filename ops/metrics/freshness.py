# ops/metrics/freshness.py — 원천별 적재 지연과 답변의 신선도 표시 (책 14.9)
from __future__ import annotations

from datetime import timedelta

from llm.contract import GroundedAnswer

SOURCE_LABEL = {"CMMS": "설비관리시스템", "MES": "생산관리시스템", "L2": "L2 추적", "HISTORIAN": "시계열 시스템",
                "QMS": "품질시스템", "DMS": "문서관리시스템", "PLC": "제어시스템"}
BUDGETS = {"CMMS": timedelta(hours=1), "MES": timedelta(minutes=15), "L2": timedelta(minutes=5),
           "HISTORIAN": timedelta(minutes=5), "QMS": timedelta(minutes=30), "DMS": timedelta(hours=24),
           "PLC": timedelta(minutes=5)}


def fmt(d: timedelta) -> str:
    m = int(d.total_seconds() // 60)
    return f"{m // 60}시간 {m % 60}분" if m >= 60 else f"{m}분"


def apply_freshness(answer: GroundedAnswer, trace, budgets: dict[str, timedelta] = BUDGETS) -> GroundedAnswer:
    stale = {src: trace.asked_at - t for src, t in trace.freshness.items()
             if trace.asked_at - t > budgets[src]}
    if not stale or answer.status == "withheld":
        return answer
    worst = max(stale, key=stale.get)
    return answer.model_copy(update={
        "status": "partial",
        "withheld_reason": f"{SOURCE_LABEL[worst]} 적재가 {fmt(stale[worst])} 지연되어 "
                           f"그 이후 기록이 빠졌을 수 있습니다.",
    })


def last_loaded(graph) -> dict:
    """원천별 최종 기록 시각 (적재 기록의 recorded_at 최댓값)."""
    out = {}
    for n in graph.records.nodes.values():
        s, t = n.get("source"), n.get("recorded_at")
        if s in SOURCE_LABEL and t is not None and (s not in out or t > out[s]):
            out[s] = t
    return out
