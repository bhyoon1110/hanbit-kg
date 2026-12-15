# graphrag/assemble/context.py — ⑤ 컨텍스트 조립 (책 9.12)
# 개수는 모델이 세지 않는다. 코드가 세고, 센 결과도 근거 대장의 항목이 된다.
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from llm.ledger import ID_ANY, EvidenceLedger, LedgerEntry

STATE_KO = {"held": "보류", "allocated": "주문 배정", "in_yard": "미배정 야드", "in_downstream_process": "다음 공정 투입"}


@dataclass
class Block:
    ledger_id: str
    kind: str
    summary: str | None
    rows: list[dict] = field(default_factory=list)
    total: int | None = None
    assertion: str | None = None

    def as_dict(self) -> dict:
        return {"ledger_id": self.ledger_id, "kind": self.kind, "summary": self.summary,
                "rows": [{k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in r.items()} for r in self.rows],
                "total": self.total, "assertion": self.assertion}


@dataclass
class Context:
    blocks: list[Block]

    def to_message(self, question: str) -> str:
        return json.dumps({"question": question, "blocks": [b.as_dict() for b in self.blocks]}, ensure_ascii=False,
                          default=str)


def aggregate(entry: LedgerEntry) -> dict:
    rows = entry.rows
    agg = {"total": len(rows)}
    if rows and "state_at" in rows[0]:
        agg["by_state"] = dict(Counter(r["state_at"] for r in rows))
    if rows and "boundary" in rows[0]:
        agg["boundary"] = sum(1 for r in rows if r["boundary"])
    if rows and "order_id" in rows[0]:
        agg["with_order"] = sum(1 for r in rows if r.get("order_id"))
    return agg


def summary_sentence(tool: str, agg: dict, rows: list[dict] | None = None) -> str:
    n = agg["total"]
    if "by_state" in agg:
        st = ", ".join(f"{STATE_KO.get(k, k)} {v}개" for k, v in sorted(agg["by_state"].items(), key=lambda x: -x[1]))
        return f"영향 대상 코일은 {n}개이고 그중 {agg.get('boundary', 0)}개는 시간 불확실성 때문에 포함된 경계 코일이다. 기준 시각의 상태는 {st}이다."
    if "with_order" in agg:
        return f"조건에 맞는 코일은 {n}개이고 그중 {agg['with_order']}개가 주문에 배정되어 있다."
    return f"조회 결과는 {n}건이다{_listed(rows or [])}."


def render(entry: LedgerEntry) -> Block:
    p = entry.payload
    if entry.source == "timeseries":
        s = p["summary"]
        text = (f"{s['channel_id']}의 구간 최댓값은 {s['peak']} {s['unit']}이고, 같은 운전조건 기준 p95는 "
                f"{s['baseline_p95']} {s['unit']}이다.")
        return Block(entry.ledger_id, "timeseries", text, assertion="observed")
    if entry.source == "document":
        return Block(entry.ledger_id, "document", None, [{"chunk": p.get("chunk_id"), "text": p.get("text")}],
                     assertion="document")
    rows = entry.rows
    if len(rows) == 1:
        r = rows[0]
        return Block(entry.ledger_id, "row", f"조회 결과는 1건이다{_listed(rows)}.", rows, 1, entry.assertion)
    return Block(entry.ledger_id, "rows", f"조회 결과는 {len(rows)}건이다{_listed(rows)}.", rows[:5], len(rows),
                 entry.assertion)


PRIMARY = ("coil_id", "part_id", "work_id", "anomaly_id", "person_id", "clause_id", "id", "target_id", "location_id")


def _primary_id(r: dict) -> str | None:
    for k in PRIMARY:
        v = r.get(k)
        if isinstance(v, str) and ID_ANY.fullmatch(v):
            return v
    return next((v for v in r.values() if isinstance(v, str) and ID_ANY.fullmatch(v)), None)


def _listed(rows: list[dict], limit: int = 8) -> str:
    ids = [i for i in (_primary_id(r) for r in rows) if i]
    return f": {', '.join(ids)}" if ids and len(rows) <= limit else ""


def assemble(ledger: EvidenceLedger, shape: str, budget_tokens: int = 6000) -> Context:
    blocks: list[Block] = []
    for entry in list(ledger.entries()):
        if entry.source == "derived":
            continue
        if entry.source == "graph" and shape in ("id_list", "table", "count") and len(entry.rows) > 1:
            agg = aggregate(entry)                  # 상태별 개수 등은 코드가 센다
            agg_id = ledger.add_derived(entry, agg) # 집계 결과도 대장 항목이 된다
            blocks.append(Block(agg_id, "table", summary_sentence(entry.tool, agg, entry.rows), [agg], 1, "inferred"))
            blocks.append(Block(entry.ledger_id, "sample", None, entry.rows[:5], len(entry.rows), entry.assertion))
        else:
            blocks.append(render(entry))
    return fit_to_budget(blocks, budget_tokens)


def fit_to_budget(blocks: list[Block], budget_tokens: int) -> Context:
    out, used = [], 0
    for b in blocks:
        cost = len(json.dumps(b.as_dict(), ensure_ascii=False, default=str)) // 3
        if used + cost > budget_tokens and out:
            b = Block(b.ledger_id, b.kind, b.summary, [], b.total, b.assertion)   # 행을 덜어 내고 요약만
            cost = 40
        out.append(b)
        used += cost
    return Context(out)
