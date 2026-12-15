"""실적 리포트와 강등 규칙 (책 16.3, 16.5). 단계를 올리는 근거도, 내리는 근거도 실적이다."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta


def track_record(g, action: str, since: datetime) -> dict:
    props = [p for p in g.nodes("Proposal") if p.get("action_id") == action and p.get("proposed_at") >= since]
    appr = Counter()
    for p in props:
        for e in g.inn(p.id, "DECIDES"):
            appr[g.node(e.src).get("decision")] += 1
    execs = [x for x in g.nodes("Execution") if any(g.node(e.dst).get("action_id") == action
                                                    for e in g.out(x.id, "EXECUTES"))]
    revs = [r for r in g.nodes("Reversal") if any(e.dst in {x.id for x in execs} for e in g.out(r.id, "REVERSES"))]
    return {"action": action, "proposals": len(props), "approved": appr["approved"], "rejected": appr["rejected"],
            "executions": len(execs), "autonomous": sum(1 for x in execs if x.get("mode") == "execute_and_report"),
            "reversals_new_info": sum(1 for r in revs if r.get("kind") == "new_information"),
            "reversals_wrong_execution": sum(1 for r in revs if r.get("kind") == "wrong_execution")}


def demotion_check(policy: dict, record: dict) -> str | None:
    """야간 배치: 강등 조건에 걸리면 정책 파일 변경 요청을 낸다(자동으로 고치지 않는다)."""
    rule = policy.get("demote_when") or {}
    if record["reversals_wrong_execution"] >= rule.get("reversals_wrong_execution_30d", 10 ** 9):
        return f"{policy['id']}: 잘못된 실행 번복 {record['reversals_wrong_execution']}건 → 4단계로 강등 변경 요청"
    return None
