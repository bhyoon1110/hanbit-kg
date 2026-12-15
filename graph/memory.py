"""순수 Python 속성 그래프. 질의 오라클(queries/oracle.py)과 4부 이후 모듈의 단위 테스트가 쓴다.

Neo4j의 대용품이 아니라 **기대값의 두 번째 구현**이다. 같은 질문을 Cypher와 Python으로
따로 구현하고, 둘이 같은 숫자를 내는지를 CI가 확인한다(tests/test_neo4j_parity.py).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from graph.model import Edge, GraphRecords, Node


class InMemoryGraph:
    def __init__(self, records: GraphRecords):
        self.records = records
        self._out: dict[tuple[str, str], list[Edge]] = defaultdict(list)
        self._in: dict[tuple[str, str], list[Edge]] = defaultdict(list)
        self._by_label: dict[str, list[Node]] = defaultdict(list)
        self.reindex()

    def reindex(self) -> None:
        self._out.clear(); self._in.clear(); self._by_label.clear()
        for e in self.records.edges:
            self._out[(e.src, e.type)].append(e)
            self._in[(e.dst, e.type)].append(e)
        for n in self.records.nodes.values():
            for l in n.labels:
                self._by_label[l].append(n)

    # ---- 노드 ----
    def node(self, id_: str) -> Node | None:
        return self.records.nodes.get(id_)

    def nodes(self, label: str) -> list[Node]:
        return self._by_label.get(label, [])

    def has_label(self, id_: str, label: str) -> bool:
        n = self.node(id_)
        return bool(n and label in n.labels)

    # ---- 관계 ----
    def out(self, id_: str, type_: str) -> list[Edge]:
        return self._out.get((id_, type_), [])

    def inn(self, id_: str, type_: str) -> list[Edge]:
        return self._in.get((id_, type_), [])

    def edges(self, type_: str) -> Iterable[Edge]:
        return (e for e in self.records.edges if e.type == type_)

    def descendants(self, id_: str, type_: str = "CONTAINS", max_depth: int = 3) -> list[tuple[str, int]]:
        """(id)-[:TYPE*0..max_depth]->(x) 의 x들과 깊이."""
        out, frontier, seen = [(id_, 0)], [id_], {id_}
        for d in range(1, max_depth + 1):
            nxt = []
            for f in frontier:
                for e in self.out(f, type_):
                    if e.dst not in seen:
                        seen.add(e.dst); nxt.append(e.dst); out.append((e.dst, d))
            frontier = nxt
        return out

    def ancestors(self, id_: str, type_: str = "CONTAINS", max_depth: int = 3) -> list[tuple[str, int]]:
        """(x)-[:TYPE*0..max_depth]->(id) 의 x들과 깊이."""
        out, frontier, seen = [(id_, 0)], [id_], {id_}
        for d in range(1, max_depth + 1):
            nxt = []
            for f in frontier:
                for e in self.inn(f, type_):
                    if e.src not in seen:
                        seen.add(e.src); nxt.append(e.src); out.append((e.src, d))
            frontier = nxt
        return out
