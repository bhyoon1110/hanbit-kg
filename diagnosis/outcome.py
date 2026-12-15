"""결과 기록 — 환류의 첫 형태 (책 12.13). 그날의 판단을 CauseCandidate 묶음으로 그래프에 남긴다."""
from __future__ import annotations

from datetime import datetime


def record_assessment(g, ctx, results, *, saved_by: str, now: datetime) -> str:
    bid = f"CB-{ctx.anomaly.id}-{ctx.as_known_at:%Y%m%dT%H%M}"
    r = g.records
    r.merge_node(bid, "CauseAssessment", anomaly_id=ctx.anomaly.id, as_known_at=ctx.as_known_at, saved_by=saved_by,
                 saved_at=now, ledger_run_id=ctx.ledger.run_id, assertion="asserted")
    r.merge_edge("ASSESSES", bid, ctx.anomaly.id)
    for res in results:
        cid = f"{res.cand.id}@{ctx.as_known_at:%Y%m%dT%H%M}"
        r.merge_node(cid, "CauseCandidate", category=res.cand.category, status=res.status, summary=res.cand.summary,
                     rules=[a.rule_id for a in res.assessments], as_known_at=ctx.as_known_at, recorded_at=now)
        r.merge_edge("INCLUDES", bid, cid)
    g.reindex()
    return bid
