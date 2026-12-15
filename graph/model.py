"""적재 기록: 노드와 관계. 파이프라인의 출력이고 두 백엔드의 공통 입력이다."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


@dataclass
class Node:
    id: str
    labels: tuple[str, ...]
    props: dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return self.labels[0]

    def get(self, k, default=None):
        if k == "id":
            return self.id
        return self.props.get(k, default)

    def __getitem__(self, k):
        return self.get(k)


@dataclass
class Edge:
    type: str
    src: str
    dst: str
    props: dict[str, Any] = field(default_factory=dict)

    def get(self, k, default=None):
        return self.props.get(k, default)

    def __getitem__(self, k):
        return self.props.get(k)


class GraphRecords:
    """노드는 id로 병합(MERGE)하고, 관계는 (종류, 시작, 끝, 병합 키)로 병합한다."""

    def __init__(self):
        self.nodes: dict[str, Node] = {}
        self._edges: dict[tuple, Edge] = {}

    # ---- 쓰기 ----
    def merge_node(self, id_: str, labels: Iterable[str] | str, **props) -> Node:
        labels = (labels,) if isinstance(labels, str) else tuple(labels)
        n = self.nodes.get(id_)
        if n is None:
            n = self.nodes[id_] = Node(id_, labels, {})
        else:
            n.labels = tuple(dict.fromkeys(n.labels + labels))
        n.props.update({k: v for k, v in props.items() if v is not None})
        return n

    def merge_edge(self, type_: str, src: str, dst: str, key: tuple = (), **props) -> Edge:
        k = (type_, src, dst, key)
        e = self._edges.get(k)
        if e is None:
            e = self._edges[k] = Edge(type_, src, dst, {})
        e.props.update({kk: v for kk, v in props.items() if v is not None})
        return e

    def remove_edge(self, e: Edge) -> None:
        for k, v in list(self._edges.items()):
            if v is e:
                del self._edges[k]

    # ---- 읽기 ----
    @property
    def edges(self) -> list[Edge]:
        return list(self._edges.values())

    def stats(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for n in self.nodes.values():
            out[n.label] = out.get(n.label, 0) + 1
        for e in self._edges.values():
            out[f"[:{e.type}]"] = out.get(f"[:{e.type}]", 0) + 1
        return dict(sorted(out.items()))
