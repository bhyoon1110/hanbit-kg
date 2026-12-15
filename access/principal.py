# access/principal.py — 주체 해석: 인증 정보 → 역할·범위 (책 13.9)
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from access.scope import POLICY


@dataclass(frozen=True)
class AuthInfo:
    person_id: str
    kind: Literal["employee", "vendor"]


@dataclass(frozen=True)
class Principal:
    id: str
    kind: Literal["employee", "vendor"]
    roles: frozenset[str]              # 기준 시각의 역할 배속에서
    scopes: frozenset[str]             # 접근 범위 (아래 정책에서 계산)
    policy_version: str

    def can_see(self, node) -> bool:
        if node is None:
            return True
        if node.get("hidden"):
            return False
        sc = node.get("access_scope")
        return sc is None or any(s in self.scopes for s in sc)

    def filter_rows(self, rows):            # graphrag.pipeline.access_filter가 부른다
        from access.filter import filter_rows
        return filter_rows(rows, self, self._graph)


class Policy:
    version = str(POLICY["version"])

    @staticmethod
    def scopes_for(person, roles: set[str]) -> frozenset[str]:
        out = set()
        kind = person.get("kind")
        if kind == "employee" and person.get("unit_scope") == "hot_strip_mill":
            out.add("plant_hsm")
        if kind == "employee" and roles & {"quality_engineer", "sales_engineer"} and person.get("assigned_customer"):
            out.add(f"customer:{person.get('assigned_customer')}")
        if kind == "vendor" and person.get("contract"):
            out.add(f"vendor_contract:{person.get('contract')}")
        return frozenset(out)


POLICY_OBJ = Policy()


def roles_held(graph, person_id: str, at: datetime) -> frozenset[str]:
    out = set()
    for e in graph.out(person_id, "HOLDS_ROLE"):          # HOLDS_ROLE 유효 구간
        if e.get("valid_from") <= at and (e.get("valid_to") is None or e.get("valid_to") > at) \
                and e.get("recorded_at") <= at:
            out.add(graph.node(e.dst).get("name"))
    return frozenset(out)


def resolve_principal(auth: AuthInfo, at: datetime, graph) -> Principal:
    roles = roles_held(graph, auth.person_id, at)
    scopes = POLICY_OBJ.scopes_for(graph.node(auth.person_id), set(roles))
    p = Principal(auth.person_id, auth.kind, roles, scopes, POLICY_OBJ.version)
    object.__setattr__(p, "_graph", graph)
    return p
