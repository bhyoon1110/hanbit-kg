"""12장: 원인 후보 평가."""
import copy
from datetime import datetime

import pytest

from diagnosis.compile import load_rules


def test_rules_load_and_have_owners():
    rs = load_rules()
    assert {r.id for r in rs.rules} >= {"R-ASM-01", "R-ASM-02", "R-ASM-03", "R-HIST-01", "R-LUB-01", "R-LUB-02",
                                         "R-LUB-03", "R-UPM-01", "R-BRG-W-01", "R-BRG-E-01", "R-BRG-E-02"}
    assert all(r.author and r.rationale for r in rs.rules)


def test_only_strong_contradiction_can_exclude(tmp_path, monkeypatch):
    import diagnosis.compile as dc
    (tmp_path / "rules").mkdir()
    (tmp_path / "categories.yaml").write_text((dc.HERE / "categories.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "rules/bad.yaml").write_text(
        "rules:\n  R-X:\n    category: bearing_wear\n    query: {template: CQ-01}\n    when: 'True'\n"
        "    direction: contradict\n    strength: medium\n    excludes: true\n    accept_assertions: [observed]\n"
        "    rationale: x\n    author: x\n    owner: x\n", encoding="utf-8")
    monkeypatch.setattr(dc, "HERE", tmp_path)
    with pytest.raises(ValueError, match="excludes"):
        dc.load_rules()


def test_case_table_12_6(graph):
    from diagnosis.eval.run import run_case
    import yaml
    from pathlib import Path
    for c in yaml.safe_load((Path(__file__).parents[1] / "diagnosis/eval/cases.yaml").read_text(encoding="utf-8")):
        assert run_case(graph, c) == []


def test_no_double_counting_and_ledger_backing(graph):
    from diagnosis.run import assess
    ctx, results, _, _ = assess(graph, "AI-20260309-07", "2026-03-09T09:00:00+09:00")
    for r in results:
        ids = [a.rule_id for a in r.assessments]
        assert len(ids) == len(set(ids))
        for a in r.assessments:
            assert all(ctx.ledger.get(l) for l in a.ledger_ids)


def test_outcome_bundle_is_recorded(built):
    from diagnosis.outcome import record_assessment
    from diagnosis.run import assess
    from graph.memory import InMemoryGraph
    g = InMemoryGraph(copy.deepcopy(built[0]))
    ctx, results, _, _ = assess(g, "AI-20260309-07", "2026-03-09T18:00:00+09:00")
    bid = record_assessment(g, ctx, results, saved_by="P-0104", now=datetime.fromisoformat("2026-03-09T18:05:00+09:00"))
    assert len(g.out(bid, "INCLUDES")) == 5
