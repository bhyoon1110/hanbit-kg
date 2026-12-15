"""적재 시 접근 범위 계산 (책 13.9). 노드마다 access_scope 목록을 붙인다."""
from __future__ import annotations

from pathlib import Path

import yaml

from graph.model import GraphRecords

POLICY = yaml.safe_load((Path(__file__).resolve().parent / "policies.yaml").read_text(encoding="utf-8"))


def _cited_by(records: GraphRecords) -> dict[str, list[str]]:
    """절차서 문서 → 그것을 인용하는 계약 문서들"""
    out: dict[str, list[str]] = {}
    for e in records.edges:
        if e.type != "CITES":
            continue
        src, dst = records.nodes[e.src], records.nodes.get(e.dst)
        if dst is None:
            continue
        contract, proc = src.get("doc_id"), dst.get("doc_id")
        out.setdefault(proc, []).append(contract)
    return out


def _expand(templates, ctx: dict) -> list[str]:
    out = []
    for t in templates:
        if "{" not in t:
            out.append(t)
            continue
        key = t[t.index("{") + 1:t.index("}")]
        vals = ctx.get(key)
        for v in (vals if isinstance(vals, list) else [vals]):
            if v:
                out.append(t[:t.index("{")] + str(v) + t[t.index("}") + 1:])
    return out


def apply_scopes(records: GraphRecords) -> None:
    cited = _cited_by(records)
    labels = POLICY["labels"]
    for n in records.nodes.values():
        rule = labels.get(n.label, POLICY["default"])
        if n.label == "DocumentVersion":
            rule = rule["by_doc_type"].get(n.get("doc_type"), POLICY["default"])
        ctx = {"order.customer": n.get("customer"), "doc.counterparty": n.get("counterparty"),
               "doc.id": n.get("doc_id"), "doc.cited_by_contract": cited.get(n.get("doc_id"), [])}
        n.props["access_scope"] = _expand(rule["scope_from"], ctx)
        if rule.get("hidden"):
            n.props["hidden"] = True
    # 청크·조항은 자기 판본의 범위를 따른다
    for n in records.nodes.values():
        if n.label in ("Chunk", "Clause") and n.get("version_id") in records.nodes:
            n.props["access_scope"] = records.nodes[n.get("version_id")].get("access_scope")
