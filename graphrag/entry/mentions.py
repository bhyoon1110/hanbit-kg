# graphrag/entry/mentions.py — ① 대상 이름 추출 (책 9.8)
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from llm.gateway import Gateway, load_prompt


class Mention(BaseModel):
    surface: str                       # 질문에 나온 그대로
    type_hint: Literal["equipment", "product", "event",
                       "order", "document", "unknown"]
    time_hint: str | None = None       # "3월 9일 아침", "그때" 등 원문 그대로


class MentionSet(BaseModel):
    mentions: list[Mention]
    question_time: str | None          # 질문 전체가 가리키는 시점 표현


def extract_mentions(gw: Gateway, question: str) -> MentionSet:
    return gw.structured(
        purpose="extract_mentions",
        system=load_prompt("extract_mentions"),
        messages=[{"role": "user", "content": question}],
        schema=MentionSet,
    )
