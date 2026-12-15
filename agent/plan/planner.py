# agent/plan/planner.py — 계획기 (책 10.10)
# 모델은 계획을 계약(Plan)으로 낸다. 오프라인 클라이언트는 라우팅 결과와 행동 핵심어로 같은 계약을 채운다.
from __future__ import annotations

from dataclasses import dataclass

from agent.actions.compile import compile_tool, load_actions
from agent.plan.contract import Plan, Step
from graphrag.route.registry import load_registry

ACTION_WORDS = {"place_shipping_hold": ("보류 걸", "보류해", "보류를 걸"),
                "request_vendor_session": ("원격 진단", "세션"),
                "draft_inspection_order": ("점검 작업지시",)}


@dataclass(frozen=True)
class TemplateTool:
    name: str
    kind: str = "template"


def tool_registry() -> dict:
    tools = {cq: TemplateTool(cq) for cq in load_registry()}
    for a in load_actions().values():
        t = compile_tool(a)
        tools[t.name] = t
    return tools


def plan_offline(question: str, cq_id: str | None) -> Plan:
    steps = []
    if cq_id:
        steps.append(Step(id="s1", tool=cq_id, args={}, why="질문의 대상과 시점에서 근거를 모은다"))
    for action, words in ACTION_WORDS.items():
        if any(w in question for w in words) and steps:
            steps.append(Step(id=f"s{len(steps) + 1}", tool=f"propose_{action}",
                              args={"target_refs": "$s1.rows", "evidence": "$s1"}, depends_on=["s1"],
                              why="요청된 조치를 근거와 함께 제안한다 (실행하지 않는다)"))
            return Plan(goal=question, steps=steps, ends_with="propose")
    return Plan(goal=question, steps=steps, ends_with="answer")
