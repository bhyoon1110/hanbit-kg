"""품질 지표 (책 7.8, 14.5). 같은 지표를 메모리 그래프에서 계산한다.

    python -m quality.metrics
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from graph.memory import InMemoryGraph


def coils_without_traversal(g: InMemoryGraph, now: datetime, days: int = 30) -> list[str]:
    return sorted(c.id for c in g.nodes("Coil")
                  if c.get("produced_at") and c.get("produced_at") > now - timedelta(days=days)
                  and not any(g.node(e.src).label == "Traversal" for e in g.inn(c.id, "SUBJECT"))
                  and not g.out(c.id, "DERIVED_FROM"))          # 분할 코일은 부모의 통과를 물려받는다


def alias_conflicts(g: InMemoryGraph) -> list[tuple]:
    groups = defaultdict(list)
    for a in g.nodes("Alias"):
        groups[(a.get("notation"), a.get("source_system"))].append(a)
    out = []
    for (nota, sys), xs in groups.items():
        if sys == "VERNACULAR":
            continue        # 현장 명칭은 여러 대상을 포괄하는 것이 정상이다 (4.10) — 해석 시 모호성으로 다룬다
        for i, a in enumerate(xs):
            for b in xs[i + 1:]:
                if a.get("target_id") == b.get("target_id"):
                    continue
                af, at = a.get("valid_from"), a.get("valid_to")
                bf, bt = b.get("valid_from"), b.get("valid_to")
                if (af is None or bt is None or af < bt) and (bf is None or at is None or bf < at):
                    out.append((nota, sys, a.get("target_id"), b.get("target_id")))
    return out


def overlapping_installs(g: InMemoryGraph) -> list[tuple]:
    out = []
    for fl in g.nodes("FunctionalLocation"):
        es = g.inn(fl.id, "INSTALLED_IN")
        for i, a in enumerate(es):
            for b in es[i + 1:]:
                if (b.get("valid_to") is None or a.get("valid_from") < b.get("valid_to")) and \
                        (a.get("valid_to") is None or b.get("valid_from") < a.get("valid_to")):
                    out.append((fl.id, a.src, b.src))
    return out


def parts_at_non_leaf(g: InMemoryGraph) -> list[tuple]:
    out = []
    for e in g.edges("INSTALLED_IN"):
        p = g.node(e.src)
        if p.get("part_class") == "bearing" and g.out(e.dst, "CONTAINS"):
            out.append((e.dst, e.src, e.get("valid_from")))
    return out


def report(g: InMemoryGraph, now: datetime) -> dict:
    return {
        "coils_without_traversal": len(coils_without_traversal(g, now)),
        "alias_conflicts": alias_conflicts(g),
        "overlapping_installs": overlapping_installs(g),
        "parts_at_non_leaf": parts_at_non_leaf(g),
    }


if __name__ == "__main__":
    from datetime import timezone
    from pipeline.load import build
    g = InMemoryGraph(build()[0])
    for k, v in report(g, datetime(2026, 3, 10, tzinfo=timezone(timedelta(hours=9)))).items():
        print(f"{k:<28} {v}")
