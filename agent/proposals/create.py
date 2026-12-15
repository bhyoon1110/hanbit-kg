# agent/proposals/create.py — 조치 제안 생성 (책 10.11). 제안은 그래프의 객체다.
from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from agent.actions.compile import ActionSpec
from agent.proposals.eligibility import judge


@dataclass
class ProposalResult:
    proposal_id: str
    action_id: str
    targets: list[str]
    excluded: dict[str, int]
    executable: bool
    evidence_ledger_ids: list[str] = field(default_factory=list)


def create_proposal(g, action: ActionSpec, candidates: list[str], *, anomaly_id: str, as_known_at, plan_id: str,
                    run_id: str, evidence: list[str], now: datetime, require_evidence_from: str | None = None) -> ProposalResult:
    if require_evidence_from is not None and require_evidence_from not in action.templates:
        raise PermissionError(f"{action.id}: evidence must come from {action.templates}, got {require_evidence_from}")
    verdicts = judge(g, action, candidates, as_known_at)
    eligible = [v["coil_id"] for v in verdicts if v["excluded_reason"] is None]
    excluded = dict(Counter(v["excluded_reason"] for v in verdicts if v["excluded_reason"]))
    pid = "PR-" + hashlib.sha1(f"{action.id}|{run_id}|{plan_id}".encode()).hexdigest()[:8]
    r = g.records
    r.merge_node(pid, "Proposal", action_id=action.id, state="proposed", proposed_at=now, proposed_by="agent",
                 plan_id=plan_id, ledger_run_id=run_id, as_known_at=as_known_at, executable=action.executable,
                 evidence=evidence, excluded=excluded)
    r.merge_edge("BASED_ON", pid, anomaly_id)
    for c in eligible:
        r.merge_edge("TARGETS", pid, c)
    g.reindex()
    return ProposalResult(pid, action.id, eligible, excluded, action.executable, evidence)
