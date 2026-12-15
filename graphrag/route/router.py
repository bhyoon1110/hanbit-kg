# graphrag/route/router.py — ③ 질의 라우팅 (책 9.9)
# 모델은 템플릿을 **고르기만** 한다. 매개변수는 코드가 진입점과 시점에서 채우고 검증한다.
from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel

from graphrag.entry.resolve import EntryResult
from graphrag.route.registry import Template, render_menu
from llm.gateway import Gateway, load_prompt


class RouteChoice(BaseModel):
    cq_id: str | None                  # None이면 템플릿 없음
    params: dict[str, str]             # 진입점 ID 또는 확정된 시점만
    confidence: Literal["high", "low"]
    reason: str


def compose(question: str, entries: list[EntryResult], menu: str) -> str:
    return json.dumps({"question": question,
                       "entries": [{"surface": e.surface, "id": e.target_id, "type": e.target_type} for e in entries],
                       "menu": menu}, ensure_ascii=False)


def validate_choice(choice: RouteChoice, entries: list[EntryResult], registry: dict[str, Template]) -> RouteChoice:
    if choice.cq_id is None or choice.cq_id not in registry:
        return RouteChoice(cq_id=None, params={}, confidence="low", reason=f"unknown template {choice.cq_id}")
    t = registry[choice.cq_id]
    # 모델이 넣은 매개변수 가운데 진입점으로 확정되지 않은 ID는 버린다
    allowed_ids = {e.target_id for e in entries if e.status == "ok"}
    params = {k: v for k, v in choice.params.items() if v in allowed_ids}
    return RouteChoice(cq_id=t.cq_id, params=params, confidence=choice.confidence, reason=choice.reason)


def route(gw: Gateway, question: str, entries: list[EntryResult],
          registry: dict[str, Template]) -> RouteChoice:
    menu = render_menu(registry)       # cq_id, 질문 문장, 답 형태, 매개변수
    choice = gw.structured(
        purpose="route",
        system=load_prompt("route"),
        messages=[{"role": "user",
                   "content": compose(question, entries, menu)}],
        schema=RouteChoice,
    )
    return validate_choice(choice, entries, registry)
