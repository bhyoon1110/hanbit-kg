"""시범 운영 기간 지표 (책 표 14-7) — 7월 1일~8월 31일 질의 로그."""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / "data/sources/ops/pilot_query_log.csv"
START = datetime.fromisoformat("2026-07-01T00:00:00+09:00")
ROLE_KO = {"shift_supervisor": "운전반", "quality_engineer": "품질기술", "reliability_engineer": "설비 신뢰성"}


def rows() -> list[dict]:
    with LOG.open(encoding="utf-8") as f:
        out = list(csv.DictReader(f))
    for r in out:
        r["TS"] = datetime.fromisoformat(r["TS"])
        r["week"] = (r["TS"] - START).days // 7 + 1
    return out


def week_metrics(week: int) -> dict:
    rs = [r for r in rows() if r["week"] == week]
    status = Counter(r["STATUS"] for r in rs)
    up = sum(r["FEEDBACK"] == "up" for r in rs)
    down = sum(r["FEEDBACK"] == "down" for r in rs)
    return {"week": week, "questions": len(rs),
            "by_role": {ROLE_KO[k]: v for k, v in Counter(r["USER_ROLE"] for r in rs).items()},
            "status": dict(status), "adoption": round(up / (up + down), 2) if up + down else None,
            "alias_miss": sum(1 for r in rs if r["ALIAS_MISS"]),
            "latency_p50_ms": sorted(int(r["LATENCY_MS"]) for r in rs)[len(rs) // 2] if rs else None}


def provider_outage_days() -> list[str]:
    return sorted({r["TS"].date().isoformat() for r in rows() if r["STATUS"] == "provider_unavailable"})
