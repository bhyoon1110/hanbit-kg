from datetime import datetime, timedelta, timezone

from quality import metrics
from quality.derive.coil_passed_part import derive


def test_quality_finds_scene_b_registration(graph):
    """14.9 장면 B: 3번 스탠드 구동측 베어링이 상위 자리에 걸린 것을 품질 질의가 찾는다."""
    assert [x[:2] for x in metrics.parts_at_non_leaf(graph)] == [("FL-01HQX9", "PT-SKF-4502")]


def test_no_overlaps_and_full_traversal_coverage(graph):
    now = datetime(2026, 3, 10, tzinfo=timezone(timedelta(hours=9)))
    r = metrics.report(graph, now)
    assert r["overlapping_installs"] == [] and r["coils_without_traversal"] == 0 and r["alias_conflicts"] == []


def test_passed_part_derivation(built):
    from graph.memory import InMemoryGraph
    import copy
    g = InMemoryGraph(copy.deepcopy(built[0]))
    derive(g, datetime(2026, 3, 10, tzinfo=timezone(timedelta(hours=9))))
    parts = {e.dst for e in g.out("HR-26-0309-0331", "PASSED_PART")}
    assert "PT-SKF-4417" in parts and "PT-HMR-WR6131" in parts
