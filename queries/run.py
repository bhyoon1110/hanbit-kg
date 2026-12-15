"""역량 질문 회귀 테스트 실행기 (책 7.10, 부록 C-4).

    python -m queries.run              # 메모리 그래프 + 오라클
    python -m queries.run --neo4j      # NEO4J_URI의 그래프 DB에서 Cypher로
"""
from __future__ import annotations

import argparse
import sys

from queries.expect import cases, check, load_case, query_text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neo4j", action="store_true")
    a = ap.parse_args()
    if a.neo4j:
        from graph import neo4j_backend as nb
        drv = nb.connect()
        runner = lambda case: nb.run(drv, query_text(case), case["params"])
    else:
        from graph.memory import InMemoryGraph
        from pipeline.load import build
        from queries import oracle
        g = InMemoryGraph(build()[0])
        runner = lambda case: oracle.run(g, case["cq_id"], case["params"])
    bad = 0
    for p in cases():
        case = load_case(p)
        rows = runner(case)
        errs = check(rows, case["expect"])
        print(f"{p.name:<32} rows={len(rows):<4} {'OK' if not errs else 'FAIL ' + '; '.join(errs)}")
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
