"""같은 기대값을 Neo4j의 Cypher로 — CI의 Neo4j 서비스에서만 돈다 (NEO4J_URI)."""
import pytest

from graph import neo4j_backend as nb
from queries import oracle
from queries.expect import cases, check, load_case, query_text


@pytest.mark.parametrize("path", cases(), ids=lambda p: p.stem)
def test_cypher_meets_expectations(neo4j_driver, path):
    case = load_case(path)
    rows = nb.run(neo4j_driver, query_text(case), case["params"])
    assert check(rows, case["expect"]) == []


@pytest.mark.parametrize("path", cases(), ids=lambda p: p.stem)
def test_cypher_and_oracle_return_same_rows(neo4j_driver, graph, path):
    case = load_case(path)
    a = nb.run(neo4j_driver, query_text(case), case["params"])
    b = oracle.run(graph, case["cq_id"], case["params"])
    key = lambda r: tuple(str(r.get(k)) for k in sorted(r) if not isinstance(r.get(k), (list, dict)))
    first = lambda rows: sorted(str(next(iter(r.values()))) for r in rows)
    assert len(a) == len(b)
    assert first(a) == first(b)


def test_quality_queries_run(neo4j_driver):
    from pathlib import Path
    text = (Path(__file__).parents[1] / "quality/queries.cypher").read_text(encoding="utf-8")
    from tools.bootstrap import statements
    for st in statements(text):
        nb.run(neo4j_driver, st, {"now": "2026-03-10T00:00:00+09:00"})
