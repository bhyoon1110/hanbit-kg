# agent/execution/decide.py — 승인 기록 (책 10.12). 일괄 승인은 없다. 대상마다 결정한다.
from __future__ import annotations

from datetime import datetime


class NotAuthorized(PermissionError):
    pass


def decide(g, proposal_id: str, decisions: list[dict], *, user_id: str, role: str, approver_role: str,
           now: datetime) -> str:
    p = g.node(proposal_id)
    if p is None or p.get("state") != "proposed":
        raise ValueError(f"{proposal_id} is not in state 'proposed'")
    if role != approver_role:
        raise NotAuthorized(f"role {role} cannot approve (needs {approver_role})")
    targets = {e.dst for e in g.out(proposal_id, "TARGETS")}
    r = g.records
    for i, d in enumerate(decisions):
        if d["coil_id"] not in targets:
            raise ValueError(f"{d['coil_id']} is not a target of {proposal_id}")
        aid = d.get("approval_id") or f"AP-{proposal_id[3:]}-{i + 1:03d}"
        r.merge_node(aid, "Approval", decision=d["decision"], reason=d.get("reason"), user_id=user_id, role=role,
                     opened_at=d.get("opened_at"), decided_at=now, viewed_evidence=d.get("viewed_ledger_ids", []))
        r.merge_edge("DECIDES", aid, proposal_id)
        r.merge_edge("ON", aid, d["coil_id"])
    approved = any(x.get("decision") == "approved" for x in (r.nodes[e.src] for e in r.edges
                                                               if e.type == "DECIDES" and e.dst == proposal_id))
    p.props["state"] = "approved" if approved else "closed"
    g.reindex()
    return p.props["state"]


def approved_targets(g, proposal_id: str) -> list[str]:
    out = []
    for e in g.inn(proposal_id, "DECIDES"):
        a = g.node(e.src)
        if a.get("decision") == "approved":
            out += [x.dst for x in g.out(a.id, "ON")]
    return sorted(out)
