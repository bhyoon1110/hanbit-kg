"""PASSED_PART 도출의 Python 구현 (coil_passed_part.cypher와 같은 규칙)."""
from __future__ import annotations

from datetime import datetime

from graph.memory import InMemoryGraph


def derive(g: InMemoryGraph, now: datetime) -> int:
    n = 0
    for t in g.nodes("Traversal"):
        coil = g.out(t.id, "SUBJECT")[0].dst
        pu = g.out(t.id, "OCCURRED_AT")[0].dst
        for l in g.out(pu, "LOCATED_AT"):
            if not (l.get("valid_from") <= t.get("started_at") and
                    (l.get("valid_to") is None or l.get("valid_to") > t.get("started_at"))):
                continue
            for loc, _ in g.descendants(l.dst, "CONTAINS", 2):
                for r in g.inn(loc, "INSTALLED_IN"):
                    end = t.get("ended_at") or t.get("started_at")
                    if r.get("valid_from") <= t.get("started_at") and (r.get("valid_to") is None or r.get("valid_to") > end):
                        g.records.merge_edge("PASSED_PART", coil, r.src, key=(t.id,), basis_traversal_id=t.id,
                                             location_id=loc, method="rule", rule_id="coil_passed_part.v1",
                                             assertion="inferred", recorded_at=now)
                        n += 1
    g.reindex()
    return n
