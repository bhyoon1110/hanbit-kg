"""명세 로더 — core.yaml, events.yaml, documents.yaml, org.yaml, 모듈을 하나의 명세로 읽는다.

명세가 원천이다(3.6). 투영기, 경로 검사, 스키마 카드, 행동 정의 컴파일러가 모두 이 객체를 쓴다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from collections import deque

import yaml

ROOT = Path(__file__).resolve().parent


def rel_type(rel_id: str) -> str:
    """명세의 관계 id(camelCase) → 그래프의 관계 이름(UPPER_SNAKE). installedIn → INSTALLED_IN"""
    if rel_id.isupper():
        return rel_id
    return re.sub(r"(?<!^)(?=[A-Z])", "_", rel_id).upper()


@dataclass
class Relation:
    id: str
    domain: list[str]
    range: list[str]
    temporal: str | None = None
    bitemporal: bool = False
    derived: bool = False
    label: str = ""

    @property
    def name(self) -> str:
        return rel_type(self.id)


@dataclass
class ObjectType:
    id: str
    label: str = ""
    definition: str = ""
    id_pattern: str | None = None
    properties: dict = field(default_factory=dict)
    abstract: bool = False
    extends: str | None = None


@dataclass
class EventType:
    id: str
    label: str
    participants: list[dict]
    times: list
    open_ended: bool = False
    kind: str = "interval"


class OntologySpec:
    def __init__(self, root: Path = ROOT):
        self.root = root
        core = yaml.safe_load((root / "core.yaml").read_text(encoding="utf-8"))
        events = yaml.safe_load((root / "events.yaml").read_text(encoding="utf-8"))
        self.version: str = core["version"]
        self.base_iri: str = core["base_iri"]
        self.temporal_conventions: list[str] = core.get("temporal_conventions", [])
        self.assertion_values: list[str] = core.get("assertion_values", [])
        self.classes: dict[str, ObjectType] = {}
        for o in core["object_types"]:
            self.classes[o["id"]] = ObjectType(
                id=o["id"], label=o.get("label", ""), definition=o.get("definition", ""),
                id_pattern=o.get("id_pattern"), properties=o.get("properties", {}) or {},
                abstract=o.get("abstract", False))
        self.relations: dict[str, Relation] = {}
        for r in core["relations"]:
            self._add_rel(r)
        for extra in ("documents.yaml", "org.yaml"):
            p = root / extra
            if p.exists():
                for r in yaml.safe_load(p.read_text(encoding="utf-8")).get("relations", []):
                    self._add_rel(r)
        self.events: dict[str, EventType] = {}
        for e in events["events"]:
            self.events[e["id"]] = EventType(
                id=e["id"], label=e.get("label", ""), participants=e.get("participants", []),
                times=e.get("times", []), open_ended=e.get("open_ended", False), kind=e.get("kind", "interval"))
        self.work_types: list[str] = events.get("work_types", [])
        # 도메인 모듈 (11.6): 핵심을 확장할 수 있지만 고칠 수 없다
        self.modules: dict[str, dict] = {}
        for mod in sorted((root / "modules").glob("*/module.yaml")):
            m = yaml.safe_load(mod.read_text(encoding="utf-8"))
            self.modules[m["module"]] = m
            for cid, c in (m.get("classes") or {}).items():
                if cid in self.classes and not self.classes[cid].extends:
                    raise ValueError(f"module {m['module']} redefines core class {cid}")
                parent = (c.get("extends") or "").replace("core.", "") or None
                self.classes[cid] = ObjectType(id=cid, id_pattern=c.get("id_pattern"),
                                               properties=c.get("properties", {}) or {}, extends=parent)
        self.part_classes: list[str] = (self.modules.get("steel_hot_rolling", {})
                                        .get("enumerations", {}).get("part_class", []))

    def _add_rel(self, r: dict) -> None:
        as_list = lambda v: v if isinstance(v, list) else [v]
        self.relations[r["id"]] = Relation(
            id=r["id"], domain=as_list(r["from"]), range=as_list(r["to"]), temporal=r.get("temporal"),
            bitemporal=r.get("bitemporal", False), derived=r.get("derived", False), label=r.get("label", ""))

    # ---- 조회 ----
    def relation(self, rel_id: str) -> Relation:
        return self.relations[rel_id]

    def has_type_or_relation(self, name: str) -> bool:
        return name in self.classes or name in self.relations or name in self.events

    def node_types(self) -> list[str]:
        return list(self.classes) + list(self.events)

    def subtypes(self, t: str) -> set[str]:
        out = {t}
        for c in self.classes.values():
            if c.extends == t:
                out |= self.subtypes(c.id)
        return out

    def id_patterns(self) -> dict[str, str]:
        pats = {c.id: c.id_pattern for c in self.classes.values() if c.id_pattern}
        for e in yaml.safe_load((self.root / "events.yaml").read_text(encoding="utf-8"))["events"]:
            if e.get("id_pattern"):
                pats[e["id"]] = e["id_pattern"]
        return pats

    def check_reference(self, name: str) -> None:
        if not (self.has_type_or_relation(name) or name in self.work_types or name in self.part_classes):
            raise KeyError(f"명세에 없는 이름: {name}")

    # ---- 명세 그래프: 경로 검사(5.10)가 쓴다 ----
    def schema_graph(self) -> "SchemaGraph":
        edges: list[tuple[str, str, str, bool]] = []   # (from, to, via, temporal)
        for r in self.relations.values():
            for d in r.domain:
                for g in r.range:
                    for dd in self.subtypes(d) if d in self.classes else {d}:
                        for gg in self.subtypes(g) if g in self.classes else {g}:
                            edges.append((dd, gg, r.id, r.temporal == "interval"))
        for e in self.events.values():
            for p in e.participants:
                for t in p["types"]:
                    for tt in self.subtypes(t) if t in self.classes else {t}:
                        # 사건은 구간(또는 시점)을 스스로 가지므로 시간이 있는 관계로 본다
                        edges.append((e.id, tt, f"{e.id}.{p['role']}", True))
        return SchemaGraph(edges)


@dataclass
class Path_:
    nodes: list[str]
    relations: list[str]


class SchemaGraph:
    def __init__(self, edges):
        self.adj: dict[str, list[tuple[str, str, bool]]] = {}
        for a, b, via, temporal in edges:
            self.adj.setdefault(a, []).append((b, via, temporal))
            self.adj.setdefault(b, []).append((a, via, temporal))   # 관계는 양방향으로 따라갈 수 있다

    def shortest_path(self, starts, goal, allowed=None) -> Path_ | None:
        allowed = set(allowed or [])

        def ok(via: str, node: str) -> bool:
            if not allowed:
                return True
            base = via.split(".")[0]
            return (via in allowed or base in allowed) and (node in allowed or node == goal)

        q = deque([(s, [s], []) for s in starts])
        seen = set(starts)
        while q:
            node, path, rels = q.popleft()
            if node == goal:
                return Path_(path, rels)
            for nxt, via, _ in self.adj.get(node, []):
                if nxt in seen or not ok(via, nxt):
                    continue
                seen.add(nxt)
                q.append((nxt, path + [nxt], rels + [via]))
        return None


def load_spec() -> OntologySpec:
    return OntologySpec()
