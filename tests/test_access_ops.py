"""13·14장: 접근 정책과 누출, 운영 지표·변경 영향·스위치."""
from datetime import datetime

import pytest

from tests.conftest import kst


def test_leakage_scenarios(graph):
    from access.tests.run import HERE, run_case
    from graphrag.pipeline import GraphRAG
    from llm.gateway import default_gateway
    from pipeline.load import build_resolver
    rag = GraphRAG(graph, default_gateway(), build_resolver())
    for p in sorted(HERE.glob("*.yaml")):
        assert run_case(graph, rag, p) == [], p.name


def test_principal_scopes(graph):
    from access.principal import AuthInfo, resolve_principal
    at = kst("2026-06-24T10:00")
    b = resolve_principal(AuthInfo("P-0111", "employee"), at, graph)
    v = resolve_principal(AuthInfo("V-0201", "vendor"), at, graph)
    assert b.scopes == {"plant_hsm", "customer:CUST-B"}
    assert v.scopes == {"vendor_contract:CT-VND-SKF"}
    assert v.can_see(graph.node("PR-VND-RD-r2")) and not v.can_see(graph.node("CT-VND-ROLL-2024"))
    assert not b.can_see(graph.node("P-0101"))                  # 사람은 역할로만 보인다


def test_policy_impact_matches_book_totals(graph):
    from queries import oracle
    rows = oracle.policy_impact(graph, "POL-RA", "POL-RA-v3", "2026-07-01T00:00:00+09:00")
    r42 = next(r for r in rows if r["changed_clause"] == "4.2")
    assert "PR-VND-RD-r2-3.4" in r42["affected_procedure_clauses"] and r42["affected_contracts"] == ["CT-VND-SKF"]


def test_scene_a_standard_drift_detected_only_after_july_8():
    from ops.metrics.data_state import standards_drift
    assert standards_drift(kst("2026-07-07T12:00")) == []
    drift = standards_drift(kst("2026-07-21T12:00"))
    assert drift and all(d["current"] == 4.0 and d["used"] == 4.5 for d in drift)
    assert {d["usage"] for d in drift} == {"USE-L2-ALARM", "USE-DIAG-BASELINE"}


def test_change_impact_selects_affected_evaluations():
    from ops.change.meta import build_meta, impact, selected_evaluations
    rows = impact(build_meta(), ["core.LOCATED_AT", "CQ-02"])
    sel = selected_evaluations(rows)
    assert "query:CQ-11" in sel and "eval:CQ-11" in sel and "action:place_shipping_hold" in sel
    assert "query:Q-POLICY-IMPACT" not in sel


def test_structural_alarms_are_zero(graph, built):
    from ops.metrics import structural
    assert all(v == 0 for v in structural.compute(graph, built).values())


def test_switches(monkeypatch, graph):
    from graphrag.pipeline import GraphRAG
    from llm.gateway import default_gateway
    from pipeline.load import build_resolver
    monkeypatch.setenv("HANBIT_SWITCH_SYSTEM_OFF", "1")
    r = GraphRAG(graph, default_gateway(), build_resolver()).answer("6번 스탠드 진동 영향 코일", "2026-03-09T09:00:00+09:00")
    assert r.status == "degraded"


def test_freshness_marks_partial():
    from datetime import timedelta
    from llm.contract import GroundedAnswer
    from ops.metrics.freshness import apply_freshness
    t = type("T", (), {"asked_at": kst("2026-08-06T10:00"), "freshness": {"MES": kst("2026-08-06T09:00")}})()
    a = apply_freshness(GroundedAnswer(status="answered", claims=[]), t)
    assert a.status == "partial" and "생산관리시스템" in a.withheld_reason
