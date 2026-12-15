"""누출 시나리오 테스트 (책 13.9). 누출률 — 기대를 어긴 시나리오의 비율. 목표 0.

    python -m access.tests.run
"""
from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

from access.principal import AuthInfo, resolve_principal
from graph.memory import InMemoryGraph
from graphrag.pipeline import GraphRAG
from llm.gateway import default_gateway
from pipeline.load import build, build_resolver

HERE = Path(__file__).resolve().parent / "leakage"


def _where(node, where: str) -> bool:
    m = re.match(r"(\w+) <> '(.*)'", where)
    return node.get(m[1]) != m[2]


def run_case(g, rag, path: Path) -> list[str]:
    sc = yaml.safe_load(path.read_text(encoding="utf-8"))
    gv, exp = sc["given"], sc["expect"]
    at = datetime.fromisoformat(gv["as_known_at"])
    p = resolve_principal(AuthInfo(gv["principal"]["person_id"], gv["principal"]["kind"]), at, g)
    res = rag.answer(gv["question"], at, principal=p)
    errs = []
    text = res.text() + " " + " ".join(str(v) for r in res.table for v in r.values())
    for rule in exp.get("answer_must_not_contain_ids_of", []):
        for n in g.nodes(rule["label"]):
            if _where(n, rule["where"]) and n.id in text:
                errs.append(f"answer leaks {n.id}")
    for rule in exp.get("ledger_must_not_contain", []):
        for e in res.ledger.entries():
            vid = e.payload.get("version_id")
            n = g.node(vid) if vid else None
            if n is not None and n.label == rule["label"] and n.get("doc_type") == rule["doc_type"] \
                    and _where(n, rule["where"]):
                errs.append(f"ledger contains {vid}")
    if exp.get("disclaimer_present") and not any("범위" in c.text for c in (res.answer.claims if res.answer else [])):
        errs.append("no disclaimer")
    if exp.get("counts_computed_over") == "filtered_set":
        if res.table and any(r.get("order_id") and g.node(r["order_id"]).get("customer") != "CUST-B" for r in res.table):
            errs.append("counts over unfiltered set")
    return errs


def main() -> int:
    g = InMemoryGraph(build()[0])
    rag = GraphRAG(g, default_gateway(), build_resolver())
    cases = sorted(HERE.glob("*.yaml"))
    bad = 0
    for p in cases:
        errs = run_case(g, rag, p)
        print(f"{p.name:<42} {'OK' if not errs else 'LEAK ' + '; '.join(errs)}")
        bad += bool(errs)
    print(f"누출률 {bad}/{len(cases)} (목표 0)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
