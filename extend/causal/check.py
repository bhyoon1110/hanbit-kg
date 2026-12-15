"""가설 명세 검사 (책 15.6 인과). 불가능한 화살표가 있으면 추정을 돌리지 않고 명세를 돌려보낸다."""
from __future__ import annotations

from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
TIME_ORDER = ["stop_before_change", "roll_change", "warmup_coils", "roll_temperature", "vib_rise"]


def load(hid: str) -> dict:
    return yaml.safe_load((HERE / "hypotheses" / f"{hid}.yaml").read_text(encoding="utf-8"))


def check_spec(h: dict) -> list[str]:
    errs = []
    for a in h["arrows"]:
        if a["from"] in TIME_ORDER and a["to"] in TIME_ORDER and TIME_ORDER.index(a["from"]) > TIME_ORDER.index(a["to"]):
            errs.append(f"arrow {a['from']} → {a['to']} points backwards in time")
        if not a.get("basis"):
            errs.append(f"arrow {a['from']} → {a['to']} has no basis")
    if set(h.get("adjust_for", [])) & set(h.get("do_not_adjust", [])):
        errs.append("variable both adjusted and not adjusted")
    return errs
