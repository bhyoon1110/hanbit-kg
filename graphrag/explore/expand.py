"""문서 우선 확장의 메모리 그래프 구현 (doc_first_expand.cypher와 같은 규칙)."""
from __future__ import annotations

from pathlib import Path

import yaml

from graph.memory import InMemoryGraph
from graphrag.docs.search import search

LIMITS = yaml.safe_load((Path(__file__).parent / "limits.yaml").read_text(encoding="utf-8"))


def doc_first_expand(g: InMemoryGraph, query: str, at, as_known_at, require_effective=False) -> list[dict]:
    L = LIMITS["doc_first"]
    hits = search(g, query, k=L["k"], at=at, require_effective=require_effective)
    by_entity: dict[str, dict] = {}
    for ch, score in hits:
        for m in g.out(ch.id, "MENTIONS"):
            e = g.node(m.dst)
            if e is None or (m.get("confidence") or 0) < L["min_mention"]:
                continue
            if m.get("recorded_at") and m.get("recorded_at") > as_known_at:
                continue
            if not any(l in L["entry_labels"] for l in e.labels):
                continue
            slot = by_entity.setdefault(e.id, {"entity": e.id, "label": e.label, "via": [], "neighbors": []})
            if len(slot["via"]) < 3:
                slot["via"].append({"chunk": ch.id, "score": score, "version": ch.get("version_id")})
    for eid, slot in by_entity.items():
        nb = []
        for rel in L["rel_whitelist"]:
            for x in g.out(eid, rel) + g.inn(eid, rel):
                other = x.dst if x.src == eid else x.src
                if g.has_label(other, "Traversal"):
                    continue                 # 연결이 아주 많은 노드는 이 경로에서 펼치지 않는다
                nb.append({"node": other, "rel": rel})
        slot["neighbors"] = nb[:L["fanout"]]
    return list(by_entity.values())
