"""4부: Agent — 탐색 검증, 계획 검증, 제안·승인·실행 (10장)."""
import copy
from datetime import datetime

import pytest

from agent.explore.validate import validate_generated


@pytest.mark.parametrize("q,reason", [
    ("MATCH (c:Coil) DETACH DELETE c", "write_clause"),
    ("MATCH (a)-[:CONTAINS*]->(b) RETURN b", "unbounded_path"),
    ("MATCH (a)-[:CONTAINS*1..9]->(b) RETURN b", "unbounded_path"),
])
def test_explore_validator_rejects(q, reason):
    assert validate_generated(q, {}).reason == reason


def test_explore_validator_adds_limit():
    v = validate_generated("MATCH (a)-[:CONTAINS*0..2]->(b) RETURN b", {})
    assert v.ok and v.cypher.strip().endswith("LIMIT 200")


def test_plan_validator_rejects_proposal_in_the_middle():
    from agent.plan.contract import Plan, Step
    from agent.plan.planner import tool_registry
    from agent.plan.validate import validate_plan
    p = Plan(goal="x", ends_with="propose", steps=[
        Step(id="s1", tool="propose_place_shipping_hold", args={}, why=""),
        Step(id="s2", tool="CQ-11", args={"a": "$s3.rows"}, why="")])
    errs = validate_plan(p, tool_registry())
    assert any("final step" in e for e in errs) and any("forward reference" in e for e in errs)


def test_scenarios():
    from agent.tests.run import SCEN, run_scenario
    for p in sorted(SCEN.glob("*.yaml")):
        assert run_scenario(p) == [], p.name


def test_wrong_role_cannot_approve_and_unapproved_cannot_execute(built):
    from agent.execution.decide import NotAuthorized, decide
    from agent.execution.executor import execute
    from agent.run import Agent
    from graph.memory import InMemoryGraph
    from llm.gateway import default_gateway
    from pipeline.load import build_resolver
    g = InMemoryGraph(copy.deepcopy(built[0]))
    agent = Agent(g, default_gateway(), build_resolver())
    res = agent.handle("6번 스탠드 진동 때 지나간 코일 중에 이 공정에 남아 있는 거 출하 보류 걸어 줘",
                       "2026-03-09T09:00:00+09:00")
    p = res.proposals[0]
    now = datetime.fromisoformat("2026-03-09T09:10:00+09:00")
    with pytest.raises(PermissionError):
        execute(g, p.proposal_id, replay=True, now=now)
    with pytest.raises(NotAuthorized):
        decide(g, p.proposal_id, [{"coil_id": p.targets[0], "decision": "approved"}], user_id="P-0101",
               role="shift_supervisor", approver_role="quality_engineer", now=now)
    decide(g, p.proposal_id, [{"coil_id": c, "decision": "approved"} for c in p.targets], user_id="P-0103",
           role="quality_engineer", approver_role="quality_engineer", now=now)
    assert execute(g, p.proposal_id, replay=True, now=now) == 36
    g.node(p.proposal_id).props["state"] = "approved"
    assert execute(g, p.proposal_id, replay=True, now=now) == 0        # 멱등 — 두 번 실행해도 한 번


def test_eligibility_cypher_embeds_the_same_fragment():
    from agent.proposals.eligibility import eligibility_cypher
    q = eligibility_cypher()
    assert "OPTIONAL MATCH (h:QualityHold)" in q and "/*FRAGMENT" not in q
