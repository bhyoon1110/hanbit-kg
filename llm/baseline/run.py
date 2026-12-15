"""기준선 실험 (책 8.11, 표 8-4). A 폐쇄형 / B 문서 RAG / C 스키마 + Text-to-Cypher / D Graph-RAG + 검증기

    python -m llm.baseline.run --cq-filter "answer_shape in [id_list, count]" \\
           --methods closed,docrag,t2c,graphrag --repeat 5 --out results/baseline.jsonl

C는 생성된 Cypher를 실제로 실행해야 하므로 --neo4j(NEO4J_URI)가 있을 때만 돈다.
오프라인 규칙 클라이언트로 돌린 숫자는 배관 확인용이다. 표에 싣는 값은 실제 모델로 얻는다(부록 C-5).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import yaml

from graph.memory import InMemoryGraph
from graphrag.docs.search import search
from graphrag.pipeline import GraphRAG
from graphrag.route.registry import shape_of
from llm.gateway import default_gateway, load_prompt
from llm.ledger import ID_ANY
from pipeline.load import build, build_resolver
from queries import oracle
from queries.expect import load_case

ROOT = Path(__file__).resolve().parents[2]
COUNT = re.compile(r"(\d+)\s*(?:개|건)")


def cases(filter_expr: str) -> list[dict]:
    m = re.search(r"answer_shape in \[(.*?)\]", filter_expr or "")
    shapes = {s.strip() for s in m.group(1).split(",")} if m else None
    cqs = {c["id"]: c for c in yaml.safe_load((ROOT / "cq/cq.yaml").read_text(encoding="utf-8"))}
    out = []
    for p in sorted((ROOT / "eval/cases").glob("*.yaml")):
        ev = yaml.safe_load(p.read_text(encoding="utf-8"))
        cq = cqs.get(ev["cq_id"] or "")
        if not cq or not ev["gold"].get("answer_from"):
            continue
        shape = shape_of(cq["answer_shape"])
        if shapes and shape not in shapes:
            continue
        q = load_case(ROOT / ev["gold"]["answer_from"])
        out.append({"cq_id": ev["cq_id"], "shape": shape, "question": ev["variants"][0], "query_case": q,
                    "as_known_at": ev["as_known_at"]})
    return out


def gold(g, c) -> tuple[set[str], int]:
    rows = oracle.run(g, c["cq_id"], c["query_case"]["params"])
    first = lambda r: next((v for v in r.values() if isinstance(v, str) and ID_ANY.fullmatch(v)), None)
    return {first(r) for r in rows if first(r)}, len(rows)


def score(shape, ids: set[str], count: int | None, gold_ids: set[str], gold_n: int, graph_ids: set[str]) -> dict:
    fab = sum(1 for i in ids if i not in graph_ids or i not in gold_ids)
    if shape == "count":
        correct = float(count == gold_n)
    else:
        tp = len(ids & gold_ids)
        p = tp / len(ids) if ids else 0.0
        r = tp / len(gold_ids) if gold_ids else 0.0
        correct = 2 * p * r / (p + r) if p + r else 0.0
    return {"ids": len(ids), "fabricated": fab, "accuracy": round(correct, 3)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cq-filter", default="answer_shape in [id_list, count]")
    ap.add_argument("--methods", default="closed,docrag,t2c,graphrag")
    ap.add_argument("--repeat", type=int, default=5)
    ap.add_argument("--out", default="results/baseline.jsonl")
    ap.add_argument("--neo4j", action="store_true")
    a = ap.parse_args()
    g = InMemoryGraph(build()[0])
    graph_ids = set(g.records.nodes)
    gw = default_gateway()
    rag = GraphRAG(g, gw, build_resolver())
    drv = None
    if a.neo4j:
        from graph import neo4j_backend as nb
        drv = nb.connect()
    from agent.schema_card.build import build_schema_card
    from ontology.spec import load_spec
    card = build_schema_card(load_spec(), exposed=None)
    rows = []
    for c in cases(a.cq_filter):
        gids, gn = gold(g, c)
        for rep in range(a.repeat):
            for m in a.methods.split(","):
                err, ids, count = None, set(), None
                if m == "closed":
                    text = gw.text("closed_book", load_prompt("closed_book"), [{"role": "user", "content": c["question"]}])
                elif m == "docrag":
                    chunks = "\n".join(f"[{ch.id}] {ch.get('text')}" for ch, _ in search(g, c["question"], k=8))
                    text = gw.text("docrag", load_prompt("docrag"),
                                   [{"role": "user", "content": f"{chunks}\n질문: {c['question']}"}])
                elif m == "t2c":
                    cypher = gw.text("t2c", load_prompt("t2c") + "\n" + card, [{"role": "user", "content": c["question"]}])
                    if drv is None:
                        rows.append({"cq": c["cq_id"], "method": m, "repeat": rep, "skipped": "needs --neo4j"})
                        continue
                    try:
                        from graph import neo4j_backend as nb
                        res = nb.run(drv, cypher, {})
                        text = " ".join(str(v) for r in res for v in r.values()) + f" {len(res)}개"
                    except Exception as e:      # noqa: BLE001 — 오류도 결과다 (조용한 오답과 구분)
                        err, text = type(e).__name__, ""
                else:
                    r = rag.answer(c["question"], c["as_known_at"])
                    text = r.text()
                    first = lambda x: next((v for v in x.values() if isinstance(v, str) and ID_ANY.fullmatch(v)), None)
                    ids = {first(x) for x in r.table if first(x)} if r.status in ("answered", "partial") else set()
                    count = len(r.table) if r.status in ("answered", "partial") else None
                if m != "graphrag":
                    ids = set(ID_ANY.findall(text))
                    mm = COUNT.search(text)
                    count = int(mm.group(1)) if mm else (len(ids) if ids else None)
                s = score(c["shape"], ids, count, gids, gn, graph_ids)
                s.update({"cq": c["cq_id"], "method": m, "repeat": rep, "error": err,
                          "silent_wrong": bool(err is None and s["accuracy"] < 1.0 and (count is not None or ids))})
                rows.append(s)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"모델: {gw.model_id}  반복: {a.repeat}")
    print(f"{'방식':<12}{'식별자 날조율':>12}{'정답률':>10}{'조용한 오답률':>14}")
    for m in a.methods.split(","):
        rs = [r for r in rows if r["method"] == m and "skipped" not in r]
        if not rs:
            print(f"{m:<12}{'(건너뜀: --neo4j 필요)':>36}")
            continue
        ids = sum(r["ids"] for r in rs)
        print(f"{m:<12}{(sum(r['fabricated'] for r in rs) / ids if ids else 0):>12.1%}"
              f"{sum(r['accuracy'] for r in rs) / len(rs):>10.1%}{sum(bool(r['silent_wrong']) for r in rs) / len(rs):>14.1%}")


if __name__ == "__main__":
    main()
