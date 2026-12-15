# llm/contract.py — 답변 계약 (책 8.9)
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ClaimKind(StrEnum):
    # 앞의 넷은 그래프의 assertion 값을 그대로 쓴다
    OBSERVED  = "observed"    # 원천에서 확인된 사실
    ASSERTED  = "asserted"    # 사람의 판단 (예: 이서윤이 판정한 별칭)
    INFERRED  = "inferred"    # 규칙으로 도출된 사실 (7.7절 등)
    ESTIMATED = "estimated"   # 모델이 추정해 적재한 사실 (6.9절 문서 추출 등)
    DOCUMENT  = "document"    # 문서 청크에서 온 진술
    GENERAL   = "general"     # 모델의 일반 지식 (8.2절 첫째 층)
    # 15.5절이 더한다 — 그래프 바깥에서 계산된 말
    PREDICTED = "predicted"   # 학습된 모델의 예측
    SIMULATED = "simulated"   # 시뮬레이션의 결과
    HYPOTHESIS = "hypothesis" # 아직 검증되지 않은 인과 가설


class EvidenceRef(BaseModel):
    ledger_id: str            # 근거 대장 항목 ID. 그래프 ID가 아니다


class Claim(BaseModel):
    text: str
    kind: ClaimKind
    evidence: list[EvidenceRef] = Field(default_factory=list)


class GroundedAnswer(BaseModel):
    status: Literal["answered", "partial", "withheld"]
    claims: list[Claim]
    withheld_reason: str | None = None   # 답변 유보 사유
    follow_up: str | None = None         # 사용자에게 되묻는 질문
