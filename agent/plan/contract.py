# agent/plan/contract.py — 계획 계약 (책 10.10)
from typing import Literal

from pydantic import BaseModel


class Step(BaseModel):
    id: str                               # "s1", "s2" ...
    tool: str                             # 템플릿 cq_id 또는 도구 이름
    args: dict[str, str]                  # 값 또는 "$s1.coils" 같은 앞 단계 참조
    depends_on: list[str] = []
    why: str                              # 이 단계가 필요한 이유 (감사 기록용)


class Plan(BaseModel):
    goal: str
    steps: list[Step]
    ends_with: Literal["answer", "propose"]
