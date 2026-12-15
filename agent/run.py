# agent/run.py — Agent 조율 (책 10장). 답하고, 필요하면 제안한다. 실행은 승인 뒤에만 한다.
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from agent.actions.compile import load_actions
from agent.plan.contract import Plan
from agent.plan.planner import plan_offline, tool_registry
from agent.plan.validate import validate_plan
from agent.proposals.create import ProposalResult, create_proposal
from graphrag.pipeline import AnswerResult, GraphRAG


@dataclass
class AgentResult:
    question: str
    answer: AnswerResult
    plan: Plan | None = None
    plan_errors: list[str] = field(default_factory=list)
    proposals: list[ProposalResult] = field(default_factory=list)


class Agent:
    def __init__(self, g, gw, resolver):
        self.g, self.gw = g, gw
        self.rag = GraphRAG(g, gw, resolver)
        self.tools = tool_registry()
        self.actions = load_actions()

    def handle(self, question: str, as_known_at: str, principal=None, now: datetime | None = None) -> AgentResult:
        ak = datetime.fromisoformat(as_known_at)
        now = now or ak
        ans = self.rag.answer(question, ak, principal)
        res = AgentResult(question, ans)
        if ans.status in ("ask", "degraded") or ans.cq_id is None:
            return res
        plan = plan_offline(question, ans.cq_id)
        res.plan, res.plan_errors = plan, validate_plan(plan, self.tools)
        if res.plan_errors or plan.ends_with != "propose":
            return res
        from ops.deploy.switches import is_on
        if is_on("proposals_off"):                 # 운영 스위치: 조회와 설명만 남긴다
            res.plan_errors.append("proposals_off")
            return res
        step = plan.steps[-1]
        action = self.actions[step.tool.removeprefix("propose_")]
        candidates = [r["coil_id"] for r in ans.table if "coil_id" in r]
        evidence = [e.ledger_id for e in ans.ledger.entries() if e.tool == ans.cq_id]
        p = create_proposal(self.g, action, candidates, anomaly_id=ans.params.get("anomalyId"), as_known_at=ak,
                            plan_id=f"PLAN-{ans.ledger.run_id}", run_id=ans.ledger.run_id, evidence=evidence, now=now,
                            require_evidence_from=ans.cq_id)
        res.proposals.append(p)
        # 보완 제안: 사전조건 때문에 빠진 대상 가운데, 다른 행동의 사전조건을 만족하는 것이 있으면 함께 제안한다
        if p.excluded.get("state_not_allowed"):
            for other in self.actions.values():
                if other.id == action.id or other.target != action.target or ans.cq_id not in other.templates:
                    continue
                if any(getattr(pc, "op", None) == "eq" for pc in other.preconditions):
                    q = create_proposal(self.g, other, candidates, anomaly_id=ans.params.get("anomalyId"),
                                        as_known_at=ak, plan_id=f"PLAN-{ans.ledger.run_id}-c",
                                        run_id=ans.ledger.run_id + "-c", evidence=evidence, now=now)
                    if q.targets:
                        res.proposals.append(q)
        return res
