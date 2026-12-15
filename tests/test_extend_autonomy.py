"""15·16장: 확장 도구의 경계, 자율성 정책과 실행 관문."""
import copy
from datetime import datetime

from tests.conftest import kst


def test_table_15_1():
    from extend.causal.stratify import table_15_1
    t = {a: pct for a, _, _, pct in table_15_1()}
    assert list(t.values()) == [0.9, 2.8, 1.4, 4.6]


def test_hypothesis_spec_rejects_backward_arrow():
    from extend.causal.check import check_spec, load
    h = load("H-THERMAL-RESTART")
    assert check_spec(h) == []
    h["arrows"].append({"from": "vib_rise", "to": "roll_change", "basis": "x"})
    assert any("backwards" in e for e in check_spec(h))


def test_prediction_is_an_object_not_a_relation(built):
    from extend.learn.model import record, train
    from graph.memory import InMemoryGraph
    g = InMemoryGraph(copy.deepcopy(built[0]))
    before = len(g.records.edges)
    res = train(kst("2025-09-01T00:00"))
    pid = record(g, res, "RC-04000", kst("2026-01-01T00:00"), kst("2026-01-01T00:00"))
    assert g.node(pid).get("assertion") == "predicted" and g.node(pid).get("review_state") == "unreviewed"
    assert len(g.records.edges) == before + 1                     # PRODUCED_BY 하나뿐


def test_joint_attribution_stops_counting_individual_effect(built):
    """15.5: 3월 9일 오후 두 조치는 공동 귀속 — R-OUT-01이 더 이상 각 후보의 지지 근거가 아니다."""
    from diagnosis.run import assess
    from extend.outcome_attribution import apply
    from graph.memory import InMemoryGraph
    g = InMemoryGraph(copy.deepcopy(built[0]))
    assert apply(g) == 2
    _, results, _, _ = assess(g, "AI-20260309-07", "2026-03-09T18:00:00+09:00")
    for r in results:
        assert "R-OUT-01" not in {a.rule_id for a in r.assessments}


def test_scenario_records_simulated_object(built):
    from extend.sim.adapter import run_scenario
    from extend.sim.snapshot import snapshot
    from graph.memory import InMemoryGraph
    from pipeline.load import build_resolver
    g = InMemoryGraph(copy.deepcopy(built[0]))
    snap = snapshot(g, "FL-01HQZ3", kst("2026-11-09T06:40"))
    sid = run_scenario(g, build_resolver(), snap, stop_min=190, speed_factor=0.95, stand_no=6, now=kst("2026-11-09T06:45"))
    assert g.node(sid).get("assertion") == "simulated" and g.out(sid, "BASED_ON_STATE")[0].dst == "FL-01HQZ3"


def test_monday_morning_eight_months_later(built):
    """16.1: 작업지시 초안은 자동, 보류는 승인 대기, 운전 판단은 제안조차 승인 대상이 아니다."""
    from autonomy.run import morning
    from graph.memory import InMemoryGraph
    g = InMemoryGraph(copy.deepcopy(built[0]))
    m = morning(g, "AI-20261109-02", "2026-11-09T06:55:00+09:00")
    assert len(m.affected) == 10 and sum(r["boundary"] for r in m.affected) == 1
    assert m.decisions["draft_inspection_order"].mode == "execute_and_report"
    assert m.decisions["place_shipping_hold"].mode == "approve_then_execute"
    assert len(m.decisions["place_shipping_hold"].approval_targets) == 9
    assert m.decisions["change_operating_condition"].mode == "propose"


def test_policy_is_a_time_interval():
    from autonomy.gateway.gate import decide
    tg = [{"id": "c1", "boundary": False, "state_at": "in_yard"}, {"id": "c2", "boundary": True, "state_at": "in_yard"}]
    assert decide("place_shipping_hold", tg, kst("2026-11-09T07:00")).auto_targets == []
    d = decide("place_shipping_hold", tg, kst("2027-01-11T07:00"))
    assert d.auto_targets == ["c1"] and d.approval_targets == ["c2"]
    assert decide("stop_line", [{"id": "x"}], kst("2027-01-11T07:00")).mode == "explain"
