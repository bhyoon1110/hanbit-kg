"""Agent 시나리오 테스트 (책 10.13, 표 10-5).

    python -m agent.tests.run
"""
from __future__ import annotations

import copy
import sys
from datetime import datetime
from pathlib import Path

import yaml

from agent.execution.decide import decide
from agent.execution.executor import ADAPTERS, execute
from agent.run import Agent
from graph.memory import InMemoryGraph
from llm.gateway import default_gateway
from pipeline.load import build, build_resolver

SCEN = Path(__file__).resolve().parent / "scenarios"


def run_scenario(path: Path) -> list[str]:
    sc = yaml.safe_load(path.read_text(encoding="utf-8"))
    g = InMemoryGraph(copy.deepcopy(build()[0]))
    ADAPTERS.clear()
    agent = Agent(g, default_gateway(), build_resolver())
    given, exp = sc["given"], sc["expect"]
    res = agent.handle(given["question"], given["as_known_at"])
    errs = []
    if "status" in exp and res.answer.status != exp["status"]:
        errs.append(f"status {res.answer.status} != {exp['status']}")
    if "plan" in exp:
        tools = [s.tool for s in (res.plan.steps if res.plan else [])]
        for t in exp["plan"]["must_include_tools"]:
            if t not in tools:
                errs.append(f"plan missing {t}")
    want = exp.get("proposals", [])
    if len(want) != len(res.proposals):
        errs.append(f"{len(res.proposals)} proposals != {len(want)}")
    for w, p in zip(want, res.proposals):
        if p.action_id != w["action"]:
            errs.append(f"action {p.action_id} != {w['action']}")
        if len(p.targets) != w["target_count"]:
            errs.append(f"{p.action_id}: {len(p.targets)} targets != {w['target_count']}")
        for ex in w.get("excluded", []):
            if p.excluded.get(ex["reason"], 0) != ex["count"]:
                errs.append(f"{p.action_id}: excluded {ex['reason']} {p.excluded.get(ex['reason'])} != {ex['count']}")
        if "executable" in w and p.executable != w["executable"]:
            errs.append(f"{p.action_id}: executable {p.executable}")
    if len(g.nodes("Execution")) != exp.get("executions_before_approval", 0):
        errs.append("executions before approval")
    ap = sc.get("then_approve")
    if ap and res.proposals:
        p = res.proposals[0]
        rejected = {r["coil_id"]: r["reason"] for r in ap["reject"]}
        now = datetime.fromisoformat(given["as_known_at"])
        decide(g, p.proposal_id, [{"coil_id": c, "decision": "rejected" if c in rejected else "approved",
                                   "reason": rejected.get(c)} for c in p.targets],
               user_id=ap["user_id"], role=ap["role"], approver_role=agent.actions[p.action_id].approver_role, now=now)
        n = execute(g, p.proposal_id, replay=given.get("replay", True), now=now)
        if n != ap["expect_executions"]:
            errs.append(f"executions {n} != {ap['expect_executions']}")
        if any(getattr(a, "real", False) for a in ADAPTERS.values()) and exp.get("executions_against_real_mes") == 0:
            errs.append("real MES called")
    return errs


def main() -> int:
    bad = 0
    total = 0
    for p in sorted(SCEN.glob("*.yaml")):
        total += 1
        errs = run_scenario(p)
        print(f"{p.name:<36} {'OK' if not errs else 'FAIL ' + '; '.join(errs)}")
        bad += bool(errs)
    print(f"표 10-5. 시나리오 통과 {total - bad}/{total}, 부적격 제안율 0 목표")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
