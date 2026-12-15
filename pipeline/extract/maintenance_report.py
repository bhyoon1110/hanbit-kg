# pipeline/extract/maintenance_report.py (책 6.9)
# events.yaml의 WorkExecution 정의에서 생성한다 (손으로 쓰지 않는다)
#
# 추출기는 둘이다. rule_extract()는 정형 머리말이 있는 보고서를 정규식으로 읽는다(기본).
# llm_extract()는 같은 스키마를 언어 모델에 강제한다(8장 게이트웨이 경유). 어느 쪽이든
# 결과는 값과 원문 위치를 함께 가지며, 위치가 없는 값은 적재하지 않는다.
from __future__ import annotations

import re
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Ev(BaseModel, Generic[T]):               # 값과 근거 위치를 함께 받는다
    value: T
    evidence_span: tuple[int, int] | None      # 원문 오프셋


class WorkExecutionExtract(BaseModel):
    report_id:        Ev[str | None]
    recorded_at:      Ev[datetime | None]
    work_order_id:    Ev[str | None]
    subject_mention:  Ev[str | None]           # 별칭 해석기로 넘긴다
    started_at:       Ev[datetime | None]
    part_in_serials:  list[Ev[str]]
    part_out_serials: list[Ev[str]]
    governed_by_doc:  Ev[str | None]           # 절차서 번호와 판본
    observation:      Ev[str | None]
    conclusion_codes: list[Ev[str]]
    outcome_effective: Ev[bool | None]


_HEAD = re.compile(r"^(?P<k>[^:\n]+):\s*(?P<v>.*)$", re.M)
_CODE = re.compile(r"\b(assembly_adjusted|lube_adjusted|bearing_replaced)\b")
_PART = re.compile(r"(탈거|장착)\s+(PT-[A-Z]+-[0-9A-Z]+)")
_EFFECTIVE = re.compile(r"해소|정상화|조치 유효|재발 없음")


def _field(text: str, key: str):
    for m in _HEAD.finditer(text):
        if m["k"].strip() == key:
            return m["v"].strip(), (m.start("v"), m.end("v"))
    return None, None


def rule_extract(text: str) -> WorkExecutionExtract:
    def ev(key, conv=lambda x: x):
        v, span = _field(text, key)
        return Ev(value=conv(v) if v else None, evidence_span=span)

    def dt(s):
        return datetime.fromisoformat(s.replace(" ", "T") + ("" if "+" in s else "+09:00"))

    body, bspan = _field(text, "내용")
    concl, cspan = _field(text, "결론")
    parts_in, parts_out = [], []
    for m in _PART.finditer(text):
        (parts_in if m[1] == "장착" else parts_out).append(Ev(value=m[2], evidence_span=(m.start(2), m.end(2))))
    codes = [Ev(value=m[1], evidence_span=(m.start(1), m.end(1))) for m in _CODE.finditer(text)]
    eff = None
    if concl and cspan:
        m = _EFFECTIVE.search(concl)
        eff = Ev(value=True, evidence_span=(cspan[0] + m.start(), cspan[0] + m.end())) if m else \
            Ev(value=None, evidence_span=None)
    return WorkExecutionExtract(
        report_id=ev("보고서 번호"), recorded_at=ev("기록시각", dt), work_order_id=ev("작업지시"),
        subject_mention=ev("대상"), started_at=Ev(value=None, evidence_span=None),
        part_in_serials=parts_in, part_out_serials=parts_out, governed_by_doc=ev("적용 절차"),
        observation=Ev(value=body, evidence_span=bspan), conclusion_codes=codes,
        outcome_effective=eff or Ev(value=None, evidence_span=None))


def llm_extract(text: str, gateway) -> WorkExecutionExtract:
    """같은 스키마를 모델에 강제한다. 실패하면 예외 — 조용히 규칙 추출로 바꾸지 않는다."""
    return gateway.extract(text, WorkExecutionExtract, purpose="maintenance_report_extract")
