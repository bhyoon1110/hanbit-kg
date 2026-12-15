# llm/ledger.py — 근거 대장 (책 8.10, 9장에서 확장)
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

ID_ANY = re.compile(r"\b(?:FL-[0-9A-Z]{6}(?:-[A-Z]{2})?|PT-[A-Z]+-[0-9A-Z]+|CH-[A-Z]+-[0-9A-Z_]+|"
                    r"HR-\d{2}-\d{4}-\d{4}(?:-\d)?|SO-\d{8}|WE-\d{8}-\d{4}|AI-\d{8}-\d{2}|CU-[A-Z0-9]+-\d+|"
                    r"PU-[A-Z]+-\d+|SN-[A-Z]+-\d+|CC-\d{8}-\d{4}|[A-Z]{2,4}-[A-Z]{2,4}-\d{3}(?:-r\d)?)\b")


def _walk(x: Any):
    if isinstance(x, dict):
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            yield from _walk(v)
    else:
        yield x


@dataclass(frozen=True)
class LedgerEntry:
    ledger_id: str            # "E-07" 같은 짧은 ID. 모델이 쓰기 쉽게
    source: Literal["graph", "document", "timeseries", "derived", "explore"]
    tool: str                 # 어느 질의 템플릿 또는 도구에서 왔는가
    params: dict
    graph_version: int | None
    payload: dict             # 결과 행 또는 청크 원문
    identifiers: frozenset[str]   # payload 안의 업무 식별자 전부
    assertion: str | None     # observed / asserted / inferred / estimated
    method: str | None        # direct_load / rule / similarity / human / llm_extraction
    as_known_at: datetime | None  # 재현 기준 시각
    principal: str | None     # 누가 물었는가 (9.6절, 13장 권한의 자리)
    derived_from: str | None = None

    @property
    def rows(self) -> list[dict]:
        return self.payload.get("rows", [])

    def numeric_values(self) -> set[float]:
        out = set()
        for v in _walk(self.payload):
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                out.add(float(v))
        if "rows" in self.payload:
            out.add(float(len(self.rows)))
        return out

    def datetime_values(self) -> set[datetime]:
        return {v for v in _walk(self.payload) if isinstance(v, datetime)}


def identifiers_in(payload: Any) -> frozenset[str]:
    out = set()
    for v in _walk(payload):
        if isinstance(v, str):
            out.update(ID_ANY.findall(v))
    return frozenset(out)


@dataclass
class EvidenceLedger:
    run_id: str = "run"
    _entries: dict[str, LedgerEntry] = field(default_factory=dict)

    def _next_id(self) -> str:
        return f"E-{len(self._entries) + 1:02d}"

    def add(self, entry: LedgerEntry) -> str:
        if entry.ledger_id in self._entries or not entry.ledger_id:
            entry = LedgerEntry(**{**entry.__dict__, "ledger_id": self._next_id()})
        self._entries[entry.ledger_id] = entry
        return entry.ledger_id

    def record(self, source, tool, params, payload, *, assertion=None, method=None, as_known_at=None,
               principal=None, graph_version=None, derived_from=None) -> str:
        return self.add(LedgerEntry("", source, tool, params, graph_version, payload, identifiers_in(payload),
                                    assertion, method, as_known_at, principal, derived_from))

    def add_derived(self, entry: LedgerEntry, payload: dict) -> str:
        return self.record("derived", entry.tool, entry.params, payload, assertion="inferred", method="aggregate",
                           as_known_at=entry.as_known_at, principal=entry.principal, derived_from=entry.ledger_id)

    def get(self, ledger_id: str) -> LedgerEntry | None:
        return self._entries.get(ledger_id)

    def entries(self) -> list[LedgerEntry]:
        return list(self._entries.values())

    def all_identifiers(self) -> frozenset[str]:
        out = set()
        for e in self._entries.values():
            out |= e.identifiers
        return frozenset(out)
