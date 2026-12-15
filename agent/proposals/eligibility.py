# agent/proposals/eligibility.py — 행동 사전조건 판정 (책 10.11)
# CQ-11 4단계와 **같은** 상태 계산(queries/fragments/coil_state_at)을 쓴다. 두 번 구현하지 않는다.
from __future__ import annotations

from pathlib import Path

from agent.actions.compile import ActionSpec, Exists, NotExists, StateAt
from queries.oracle import coil_state_at

HERE = Path(__file__).resolve().parent
QDIR = HERE.parents[1] / "queries"


def eligibility_cypher() -> str:
    frag = (QDIR / "fragments/coil_state_at.cypher").read_text(encoding="utf-8")
    body = "\n".join(l for l in frag.splitlines() if not l.startswith("WITH c, boundary") or "count" in l)
    return (HERE / "eligibility.cypher").read_text(encoding="utf-8").replace("/*FRAGMENT coil_state_at*/", body)


def judge(g, action: ActionSpec, coil_ids: list[str], as_known_at) -> list[dict]:
    out = []
    for cid in coil_ids:
        s = coil_state_at(g, cid, as_known_at)
        reason = None
        for pc in action.preconditions:
            if isinstance(pc, NotExists) and pc.name == "active_quality_hold" and s["held"]:
                reason = "active_quality_hold"
                break
            if isinstance(pc, Exists) and pc.name == "active_quality_hold" and not s["held"]:
                reason = "no_active_quality_hold"
                break
            if isinstance(pc, StateAt):
                ok = s["state_at"] in pc.value if pc.op == "in" else s["state_at"] == pc.value[0]
                if not ok:
                    reason = "state_not_allowed"
                    break
        out.append({"coil_id": cid, "excluded_reason": reason, "state_at": s["state_at"]})
    return out
