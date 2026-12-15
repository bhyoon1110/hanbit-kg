"""실행 관문 (책 16.5). 행동 요청 → 그 시각 유효한 정책 → 범위·상한 → 제안/승인 후 실행/자율 실행·사후 보고.

모든 행동은 이 관문을 지난다. 단계는 코드가 아니라 정책 파일에 있고, 정책은 시간 위의 구간이다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parents[1] / "policies"
MODES = {1: "query", 2: "explain", 3: "propose", 4: "approve_then_execute", 5: "execute_and_report"}


@dataclass
class Decision:
    action: str
    policy_id: str | None
    level: int
    mode: str
    auto_targets: list[str] = field(default_factory=list)       # 5단계로 바로 실행할 대상
    approval_targets: list[str] = field(default_factory=list)   # 승인이 필요한 대상
    reasons: list[str] = field(default_factory=list)


def load_policies() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for p in sorted(HERE.glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        if "action" in d:
            out[d["action"]] = [dict(x, action=d["action"]) for x in d["policies"]]
        for a, x in (d.get("actions") or {}).items():
            out[a] = [dict(x, id=f"AP-{a}", action=a, scope={})]
    return out


def _valid(p, at):
    f = datetime.fromisoformat(p["valid_from"])
    t = datetime.fromisoformat(p["valid_to"]) if p.get("valid_to") else None
    return f <= at and (t is None or t > at)


def _in_scope(p, target: dict) -> bool:
    for k, v in (p.get("scope") or {}).items():
        val = target.get(k)
        if isinstance(v, list):
            if val not in v:
                return False
        elif val != v:
            return False
    return True


def decide(action: str, targets: list[dict], at: datetime, executed_today: int = 0) -> Decision:
    pols = [p for p in load_policies().get(action, []) if _valid(p, at)]
    if not pols:
        return Decision(action, None, 3, "propose", [], [t["id"] for t in targets], ["no policy — default to propose"])
    pols.sort(key=lambda p: -p["level"])
    top = pols[0]
    d = Decision(action, top["id"], top["level"], MODES[min(top["level"], top.get("max_level", 5))])
    base = next((p for p in pols if not p.get("scope")), pols[-1])
    for t in targets:
        p5 = next((p for p in pols if p["level"] == 5 and _in_scope(p, t)), None)
        if p5:
            caps = p5.get("caps", {})
            if executed_today + len(d.auto_targets) >= caps.get("per_day", 10 ** 9) or \
                    len(d.auto_targets) >= caps.get("per_request", 10 ** 9):
                d.reasons.append(f"{t['id']}: cap reached → approval")
                d.approval_targets.append(t["id"])
                continue
            d.auto_targets.append(t["id"])
        else:
            d.approval_targets.append(t["id"])
    if not d.auto_targets:
        d.level = base["level"]
        d.mode = MODES[base["level"]]
        d.policy_id = base["id"]
    return d
