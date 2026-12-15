"""데이터 상태 경보 (책 14.1 두 장면, 14.9).

장면 A — 퍼지지 않은 기준: 관리 기준이 바뀌었는데 등록된 사용처가 옛 값을 쓰고 있다.
장면 B — 한 칸 위에 걸린 작업: 하위 자리가 있는 자리에 작업·부품이 등록되어 자리 이력 조회만 빈다.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def standard_value_at(std: dict, at: datetime):
    for v in std["versions"]:
        f = datetime.fromisoformat(v["effective_from"])
        t = datetime.fromisoformat(v["effective_to"]) if v.get("effective_to") else None
        if f <= at and (t is None or t > at):
            return v
    return None


def standards_drift(at: datetime) -> list[dict]:
    stds = {s["id"]: s for s in (yaml.safe_load(p.read_text(encoding="utf-8"))
                                 for p in sorted((ROOT / "ontology/standards").glob("*.yaml")))}
    out = []
    for u in yaml.safe_load((ROOT / "ops/change/usages.yaml").read_text(encoding="utf-8"))["usages"]:
        cur = standard_value_at(stds[u["standard"]], at)
        if cur is None:
            continue
        rx = re.compile(u["filter"]["TAG_regex"])
        with (ROOT / u["where"]).open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if rx.match(r["TAG"]) and r.get(u["column"]) and float(r[u["column"]]) != float(cur["value"]):
                    out.append({"usage": u["id"], "tag": r["TAG"], "used": float(r[u["column"]]),
                                "standard": u["standard"], "current": cur["value"], "source": cur["source_clause"],
                                "owner": u["owner"]})
    return out


def upper_registered_ratio(g, frm: datetime, to: datetime, work_types=("bearing_replacement",)) -> tuple[int, int]:
    total = upper = 0
    for w in g.nodes("WorkExecution"):
        if w.get("work_type") not in work_types or not (frm <= w.get("started_at") < to):
            continue
        total += 1
        subj = [e.dst for e in g.out(w.id, "SUBJECT")]
        if any(g.out(s, "CONTAINS") for s in subj):
            upper += 1
    return upper, total
