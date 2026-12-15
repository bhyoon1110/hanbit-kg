# agent/plan/validate.py — 계획 검증기 (책 10.10)
from __future__ import annotations

from agent.plan.contract import Plan

MAX_STEPS = 6


def validate_plan(plan: Plan, tools: dict) -> list[str]:
    errors, seen = [], set()
    for st in plan.steps:
        if st.tool not in tools:
            errors.append(f"{st.id}: unknown tool {st.tool}")
            continue
        for d in st.depends_on:
            if d not in seen:
                errors.append(f"{st.id}: depends on later/unknown step {d}")
        for v in st.args.values():
            if v.startswith("$") and v[1:].split(".")[0] not in seen:
                errors.append(f"{st.id}: forward reference {v}")
        if tools[st.tool].kind == "action_proposal" and st is not plan.steps[-1]:
            errors.append(f"{st.id}: proposal must be the final step")
        seen.add(st.id)
    if len(plan.steps) > MAX_STEPS:
        errors.append("too many steps")
    return errors
