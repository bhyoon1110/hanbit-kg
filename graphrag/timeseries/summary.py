# graphrag/timeseries/summary.py — 시계열 요약 도구 (책 9.11)
# 원시 시계열은 그래프에도 모델에도 넣지 않는다. 구간 요약과 기준 분포만 근거가 된다.
from __future__ import annotations

import csv
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

SRC = Path(__file__).resolve().parents[2] / "data" / "sources" / "historian"


class OperatingCondition(BaseModel):
    grade_group: str = "SPHC"
    exit_thickness_band: str = "2.0-3.0"

    def key(self) -> str:
        return f"grade_group={self.grade_group};exit_thickness_band={self.exit_thickness_band}"

    def as_dict(self) -> dict:
        return self.model_dump()


class WindowSummary(BaseModel):
    channel_id: str            # CH-HIST-L2_R6_DS_VIB
    start: datetime
    end: datetime
    peak: float
    peak_at: datetime
    mean: float
    unit: str
    baseline_p95: float | None # 동일 운전조건의 과거 95백분위
    baseline_condition: dict   # 강종, 두께 구간, 속도 구간
    n_samples: int
    range_low: float | None = None
    range_high: float | None = None
    rise_at: datetime | None = None   # 기준 95백분위를 처음 넘은 시각


@lru_cache(maxsize=1)
def _series() -> list[dict]:
    rows = []
    with (SRC / "series_20260309.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = {"TS": datetime.fromisoformat(r["TS"])}
            for k, v in r.items():
                if k != "TS":
                    d[k] = float(v)
            d["LOAD_DEV_R6"] = abs(d["L2_R6_DS_LOAD"] - d["L2_R6_OS_LOAD"])
            rows.append(d)
    return rows


@lru_cache(maxsize=1)
def _baseline() -> dict:
    with (SRC / "baseline_90d.csv").open(encoding="utf-8") as f:
        return {(r["TAG"], r["CONDITION"]): r for r in csv.DictReader(f)}


def _tag(channel_id: str) -> str:
    return channel_id.removeprefix("CH-HIST-")


def read(channel_id: str, start: datetime, end: datetime) -> list[tuple[datetime, float]]:
    tag = _tag(channel_id)
    return [(r["TS"], r[tag]) for r in _series() if start <= r["TS"] < end and tag in r]


def summarize(channel_id: str, start: datetime, end: datetime,
              condition: OperatingCondition | None = None) -> WindowSummary:
    condition = condition or OperatingCondition()
    tag = _tag(channel_id)
    series = read(channel_id, start, end)
    if not series:
        raise ValueError(f"no samples for {channel_id} in [{start}, {end})")
    b = _baseline().get((tag, condition.key())) or _baseline().get((tag, "running"))
    p95 = float(b["P95"]) if b else None
    peak_at, peak = max(series, key=lambda x: x[1])
    rise = next((t for t, v in series if p95 is not None and v > p95), None)
    return WindowSummary(channel_id=channel_id, start=start, end=end, peak=round(peak, 2), peak_at=peak_at,
                         mean=round(sum(v for _, v in series) / len(series), 2), unit=(b or {}).get("UNIT", ""),
                         baseline_p95=p95, baseline_condition=condition.as_dict(), n_samples=len(series),
                         range_low=float(b["RANGE_LOW"]) if b and b.get("RANGE_LOW") else None,
                         range_high=float(b["RANGE_HIGH"]) if b and b.get("RANGE_HIGH") else None,
                         rise_at=rise)
