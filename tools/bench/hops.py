"""홉 수별 응답 시간 (책 표 5-1).

    python -m tools.bench.hops            # 메모리 그래프
    python -m tools.bench.hops --neo4j    # NEO4J_URI

질문은 같다: '이상 구간에서 출발해 k홉 안에 닿는 객체 수'. 값은 하드웨어와 데이터 크기에 따라 달라지므로
부록 C-5에는 실행 환경과 함께 적는다.
"""
from __future__ import annotations

import argparse
import statistics
import time


def bench_memory(g, start: str, k: int, repeat: int = 20) -> tuple[float, int]:
    ts, n = [], 0
    for _ in range(repeat):
        t0 = time.perf_counter()
        seen, frontier = {start}, [start]
        for _ in range(k):
            nxt = []
            for f in frontier:
                for e in [x for (s, _), xs in g._out.items() if s == f for x in xs] + \
                         [x for (d, _), xs in g._in.items() if d == f for x in xs]:
                    o = e.dst if e.src == f else e.src
                    if o not in seen:
                        seen.add(o); nxt.append(o)
            frontier = nxt
        n = len(seen)
        ts.append((time.perf_counter() - t0) * 1000)
    return statistics.median(ts), n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neo4j", action="store_true")
    ap.add_argument("--start", default="AI-20260309-07")
    a = ap.parse_args()
    print("표 5-1. 홉 수별 응답 시간")
    if a.neo4j:
        from graph import neo4j_backend as nb
        drv = nb.connect()
        for k in range(1, 5):
            q = f"MATCH (s:Entity {{id: $id}})-[*1..{k}]-(x) RETURN count(DISTINCT x) AS n"
            ts = []
            for _ in range(5):
                t0 = time.perf_counter()
                n = nb.run(drv, q, {"id": a.start})[0]["n"]
                ts.append((time.perf_counter() - t0) * 1000)
            print(f"  {k}홉  {statistics.median(ts):8.1f} ms  도달 {n}")
        return
    from graph.memory import InMemoryGraph
    from pipeline.load import build
    g = InMemoryGraph(build()[0])
    for k in range(1, 5):
        ms, n = bench_memory(g, a.start, k, repeat=3)
        print(f"  {k}홉  {ms:8.1f} ms  도달 {n}  (메모리 그래프)")


if __name__ == "__main__":
    main()
