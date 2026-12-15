"""실험 진행 리포트 (책 15.6). 효과 추정치보다 사례 수를 먼저 보인다."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def progress(exp_id: str, cases: list[dict]) -> dict:
    e = yaml.safe_load((HERE / "experiments" / f"{exp_id}.yaml").read_text(encoding="utf-8"))
    start = datetime.fromisoformat(e["start"])
    arms = {"treatment": [], "control": []}
    for c in cases:
        if c["ts"] < start or not c["long_stop"]:
            continue
        week = (c["ts"] - start).days // 7
        arms["treatment" if week % 2 == 0 else "control"].append(c)
    rep = {arm: {"cases": len(xs), "vib_rise": sum(x["y"] for x in xs),
                 "remaining": max(0, e["planned_cases_per_arm"] - len(xs))} for arm, xs in arms.items()}
    rep["ready_for_estimate"] = all(v["remaining"] == 0 for v in rep.values() if isinstance(v, dict))
    return rep
