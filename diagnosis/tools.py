"""근거 규칙이 부르는 도구 (책 12.10). 결과는 모두 근거 대장에 기록된다."""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from graphrag.timeseries.summary import read, summarize
from queries import oracle

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
CHI2_05 = {1: 3.841, 2: 5.991, 3: 7.815, 4: 9.488, 5: 11.07, 6: 12.59, 7: 14.07}
ROLE_CHANNEL = {"load_deviation": "CH-HIST-LOAD_DEV_R6", "lube_pressure": "CH-HIST-LUB_SYS02_PRES",
                "bearing_temperature": "CH-HIST-L2_R6_DS_TMP"}


def template_params(g, cq: str, ctx) -> dict:
    an = ctx.anomaly
    ak = ctx.as_known_at.isoformat()
    loc = ctx.location_id
    stand = ctx.stand_id
    onset = an.get("onset_estimated").isoformat()
    return {
        "CQ-01": {"standId": stand, "at": onset, "asKnownAt": ak},
        "CQ-04": {"scopeId": stand, "before": onset, "windowHours": 72, "asKnownAt": ak},
        "CQ-06": {"locationId": loc, "anomalyId": an.id, "at": onset, "asKnownAt": ak},
        "Q-VENDOR-EARLY-ANOMALY": {"mfr": ctx.bearing_mfr or "SKF", "asKnownAt": ak},
    }[cq]


def ts_summary(role: str, window: str, ctx) -> dict:
    an = ctx.anomaly
    onset, end = an.get("onset_estimated"), an.get("ended_at") or ctx.as_known_at
    if window == "anomaly_plus_2h":
        end = min(end + timedelta(hours=2), ctx.as_known_at)
    ch = ROLE_CHANNEL.get(role) or ctx.channel_id
    s = summarize(ch, onset, end).model_dump()
    series = read(ch, onset, end)
    s["min"] = min(v for _, v in series)
    if role == "vibration":
        peak_t = s["peak_at"]
        after = [(t, v) for t, v in series if t > peak_t]
        s["trend_after_peak"] = "declining" if after and after[-1][1] < 0.6 * s["peak"] else "flat_or_rising"
        back = next((t for t, v in after if s["baseline_p95"] and v <= s["baseline_p95"]), None)
        ref = an.get("ended_at") or peak_t
        s["return_to_baseline_min"] = round((back - ref).total_seconds() / 60, 1) if back else None
    if role == "bearing_temperature":
        pre = read(ch, onset - timedelta(minutes=30), onset)
        base = sum(v for _, v in pre) / len(pre) if pre else s["mean"]
        rise = next((t for t, v in series if v > base + 1.0), None)
        s["pre_onset_mean"] = round(base, 2)
        s["rise_after_onset_min"] = round((rise - onset).total_seconds() / 60, 1) if rise else None
    return s


def upstream_mix(g, ctx) -> dict:
    """diag.upstream_mix: 이상 구간 통과 코일의 강종·두께 구간 분포 vs 90일 기준 (카이제곱)."""
    pu = ctx.unit_id
    an = ctx.anomaly
    rows = oracle.cq02(g, pu, **{"windowFrom": an.get("onset_estimated").isoformat(),
                                 "windowTo": (an.get("ended_at") or ctx.as_known_at).isoformat(),
                                 "asKnownAt": ctx.as_known_at.isoformat()})
    coils = [g.node(r["coil_id"]) for r in rows]
    band = lambda t: "2.0-3.0" if t < 3.0 else "3.0-4.0"
    with (SRC / "mes/coil_mix_90d.csv").open(encoding="utf-8") as f:
        base = list(csv.DictReader(f))
    tests = {}
    for name, key, bkey in (("grade", lambda c: c.get("grade"), "GRADE"),
                            ("thickness_band", lambda c: band(c.get("thickness_mm")), "THK_BAND")):
        obs = Counter(key(c) for c in coils)
        tot_b = Counter()
        for r in base:
            tot_b[r[bkey]] += int(r["COILS_90D"])
        N, B = sum(obs.values()), sum(tot_b.values())
        chi2 = sum((obs.get(k, 0) - N * v / B) ** 2 / (N * v / B) for k, v in tot_b.items())
        df = len(tot_b) - 1
        tests[name] = {"chi2": round(chi2, 3), "df": df, "critical_05": CHI2_05[df],
                       "significant": chi2 > CHI2_05[df], "observed": dict(obs)}
    return {"n_coils": len(coils), "tests": tests, "significant": any(t["significant"] for t in tests.values())}


def outcome_current(g, ctx) -> list[dict]:
    rows = []
    for e in g.inn(ctx.anomaly.id, "ADDRESSES"):
        w = g.node(e.src)
        if w.get("recorded_at") > ctx.as_known_at:
            continue
        for x in g.out(w.id, "RESULTED_IN"):
            o = g.node(x.dst)
            if o.get("recorded_at") <= ctx.as_known_at:
                rows.append({"work": w.id, "conclusion": w.get("conclusion_code"), "effective": o.get("effective"),
                             "attribution": o.get("attribution"), "assertion": o.get("assertion")})
    return rows
