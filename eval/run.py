"""Graph-RAG 평가 실행기 (책 9.13 — 표 9-5 단계별 지표, 표 9-6 지연, 표 8-4 D행).

    python -m eval.run                  # 오프라인 규칙 클라이언트
    HANBIT_LLM=anthropic python -m eval.run --repeat 5
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import yaml

from graph.memory import InMemoryGraph
from graphrag.pipeline import GraphRAG
from llm.gateway import default_gateway
from llm.ledger import ID_ANY
from pipeline.load import build, build_resolver
from queries.expect import QDIR, check, load_case

ROOT = Path(__file__).resolve().parents[1]


def load_cases() -> list[dict]:
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "eval/cases").glob("*.yaml"))]


def evaluate(rag: GraphRAG, case: dict, variant: str) -> dict:
    exp = (case.get("expect_on") or {}).get(variant, {})
    res = rag.answer(variant, case["as_known_at"])
    out = {"cq": case["cq_id"], "variant": variant, "status": res.status, "template": res.cq_id,
           "timings_ms": res.timings_ms, "problems": len(res.problems)}
    want_status = exp.get("status")
    if want_status:
        out["status_ok"] = res.status == want_status
        return out
    gold_entry = exp.get("entry") or case["gold"].get("entry") or []
    got = [e.target_id for e in res.entries if e.status == "ok"]
    out["entry_ok"] = all(x in got for x in gold_entry)
    out["route_ok"] = res.cq_id == case["gold"]["template"]
    if "row_count" in exp:
        out["answer_ok"] = res.cq_id == case["gold"]["template"] and len(res.table) == exp["row_count"]
    elif case["gold"].get("answer_from"):
        expected = load_case(ROOT / case["gold"]["answer_from"])["expect"]
        expected = {k: v for k, v in expected.items() if k in ("row_count", "count_where")}
        out["answer_ok"] = res.cq_id == case["gold"]["template"] and not check(res.table, expected)
    # 식별자 날조: 답변 속 식별자 중 대장에 없는 것
    ids = [i for c in (res.answer.claims if res.answer else []) for i in ID_ANY.findall(c.text)]
    known = res.ledger.all_identifiers()
    out["ids"] = len(ids)
    out["fabricated_ids"] = sum(1 for i in ids if i not in known)
    out["verified"] = not res.problems
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--out", default="out/eval.jsonl")
    a = ap.parse_args()
    g = InMemoryGraph(build()[0])
    gw = default_gateway()
    rag = GraphRAG(g, gw, build_resolver())
    rows = []
    for _ in range(a.repeat):
        for case in load_cases():
            for v in case["variants"]:
                rows.append(evaluate(rag, case, v))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def rate(key):
        xs = [r[key] for r in rows if key in r]
        return f"{sum(xs) / len(xs):.0%} ({sum(xs)}/{len(xs)})" if xs else "-"

    print(f"모델: {gw.model_id}  반복: {a.repeat}  문항: {len(rows)}")
    print("표 9-5. 단계별 평가 지표")
    for k, label in [("entry_ok", "진입점 정확도"), ("route_ok", "라우팅 정확도"), ("answer_ok", "답 정확도"),
                     ("status_ok", "되묻기·유보가 정답인 문항"), ("verified", "검증 통과")]:
        print(f"  {label:<22}{rate(k)}")
    ids = sum(r.get("ids", 0) for r in rows)
    fab = sum(r.get("fabricated_ids", 0) for r in rows)
    print(f"  {'식별자 날조율':<22}{(fab / ids if ids else 0):.1%} ({fab}/{ids})")
    print("표 9-6. 단계별 지연 (ms, 중앙값)")
    per = defaultdict(list)
    for r in rows:
        for k, v in r["timings_ms"].items():
            per[k].append(v)
    for k, v in per.items():
        print(f"  {k:<10}{statistics.median(v):>6}")
    print(f"결과: {a.out}")


if __name__ == "__main__":
    main()
