"""적재 단계의 제약 강제 (책 5.10 표 5-5).

C-01, C-02는 적재 단계에서 **막는다**: 겹치는 설치 구간이 들어오면 나중에 기록된 쪽을 적재하지 않고
위반으로 남긴다. 막지 못한 것은 quality/의 품질 질의가 **찾는다**. C-03은 경고만 한다.
"""
from __future__ import annotations

from collections import defaultdict

from graph.model import GraphRecords


def _overlap(a, b) -> bool:
    a1, a2 = a.get("valid_from"), a.get("valid_to")
    b1, b2 = b.get("valid_from"), b.get("valid_to")
    return (b2 is None or a1 < b2) and (a2 is None or b1 < a2)


def exclusivity_violations(records: GraphRecords, key: str) -> list[tuple]:
    groups = defaultdict(list)
    for e in records.edges:
        if e.type == "INSTALLED_IN":
            groups[e.dst if key == "to" else e.src].append(e)
    out = []
    for k, es in groups.items():
        es.sort(key=lambda e: (e.get("recorded_at"), e.get("valid_from")))
        for i, a in enumerate(es):
            for b in es[i + 1:]:
                if _overlap(a, b):
                    out.append((k, a, b))
    return out


def enforce_on_load(records: GraphRecords) -> tuple[list[dict], list[dict]]:
    violations, warnings = [], []
    for cid, key in (("C-01", "to"), ("C-02", "from")):
        for k, first, later in exclusivity_violations(records, key):
            violations.append({"constraint": cid, "key": k, "kept": (first.src, first.dst, str(first.get("valid_from"))),
                               "blocked": (later.src, later.dst, str(later.get("valid_from")))})
            records.remove_edge(later)
    for n in records.nodes.values():
        if n.label == "AnomalyInterval" and n.get("first_observed") and n.get("onset_estimated") \
                and n.get("first_observed") < n.get("onset_estimated"):
            warnings.append({"constraint": "C-03", "anomaly": n.id})
    return violations, warnings
