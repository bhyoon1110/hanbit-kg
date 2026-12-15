"""관찰 데이터 추정 — 정지 시간으로 층화한 비교 (책 표 15-1).

결과에는 반드시 단서가 붙는다: 기록되지 않은 교란 요인이 없다면.
    python -m extend.causal.stratify
"""
from __future__ import annotations

import csv
from pathlib import Path

from extend.learn.features import feature_table

SRC = Path(__file__).resolve().parents[2] / "data/sources/extend/random_windows.csv"


def table_15_1() -> list[tuple[str, int, int, float]]:
    rows = feature_table()
    with SRC.open(encoding="utf-8") as f:
        rw = next(csv.DictReader(f))
    out = [("교체와 무관한 임의의 2시간", int(rw["WINDOWS"]), int(rw["VIB_RISE_2H"]))]
    out.append(("교체 후 2시간, 전체", len(rows), sum(r["y"] for r in rows)))
    s = [r for r in rows if not r["long_stop"]]
    l = [r for r in rows if r["long_stop"]]
    out.append(("교체 후 2시간, 교체 전 정지 40분 미만", len(s), sum(r["y"] for r in s)))
    out.append(("교체 후 2시간, 교체 전 정지 40분 이상", len(l), sum(r["y"] for r in l)))
    return [(a, n, k, round(100 * k / n, 1)) for a, n, k in out]


def confounder_candidates() -> list[str]:
    """원인(교체)과 결과(진동 상승)에 공통으로 연결된 사건 종류 — 탐색기의 제안 (명세에 자동 반영하지 않는다)."""
    return ["stop_before_change (line_restart → roll_change, line_restart → 냉각)", "warmup_coils (편성)"]


if __name__ == "__main__":
    print("표 15-1. 정지 시간으로 나누어 본 교체 후 진동 상승 비율 (합성 데이터 기준)")
    for a, n, k, pct in table_15_1():
        print(f"  {a:<30} {k:>4}/{n:<6} {pct:>4}%")
    print("  단서: 기록되지 않은 교란 요인이 없다면.")
