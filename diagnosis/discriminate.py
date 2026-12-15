# diagnosis/discriminate.py — 판별 확인 (책 12.12)
from __future__ import annotations

from dataclasses import dataclass

COST_ORDER = {"low": 0, "medium": 1, "high": 2}


@dataclass(frozen=True)
class CheckOption:
    check_id: str
    label_ko: str
    covered: frozenset
    cost: str
    needs_stop: bool
    state: str               # 'done' / 'no_record' / 'available'


def check_state(check_id: str, results) -> str:
    for r in results:
        for a in r.assessments:
            if a.check == check_id:
                return "no_record" if a.direction == "unknown" else "done"
    return "available"


def discriminating_checks(results, catalog: dict) -> list[CheckOption]:
    alive = {r.cand.category for r in results if r.status in ("likely", "possible")}
    if len(alive) < 2:
        return []
    options = []
    for check_id, chk in catalog["checks"].items():
        covered = alive & set(chk["discriminates"])
        if len(covered) < 2:
            continue
        state = check_state(check_id, results)     # 'done' / 'no_record' / 'available'
        options.append(CheckOption(check_id, chk.get("label_ko", check_id), frozenset(covered), chk["cost"],
                                   chk["needs_stop"], state))
    return sorted(options, key=lambda o: (o.state != "available",
                                          COST_ORDER[o.cost], -len(o.covered)))
