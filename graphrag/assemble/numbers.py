# graphrag/assemble/numbers.py — 숫자 검증 (책 9.12)
from __future__ import annotations

import re
from datetime import datetime

from llm.contract import GroundedAnswer
from llm.ledger import EvidenceLedger
from llm.verify import Problem, strip_identifiers

NUM = re.compile(r"(?<![\w.:])(\d+(?:\.\d+)?)\s*(개|건|mm/s|℃|%|분|초)?")
HM = re.compile(r"(\d{1,2})시\s*(\d{1,2})분|(?<!\d)(\d{2}):(\d{2})(?::(\d{2}))?")


def extract_datetimes(text: str) -> tuple[str, list[tuple[int, int]]]:
    times = []
    for m in HM.finditer(text):
        h, mi = (m[1], m[2]) if m[1] else (m[3], m[4])
        times.append((int(h), int(mi)))
    return HM.sub(" ", text), times


def close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.005, 0.005 * abs(b))


def same_instant(t: tuple[int, int], v: datetime) -> bool:
    return (v.hour, v.minute) == t


def verify_numbers(answer: GroundedAnswer, ledger: EvidenceLedger) -> list[Problem]:
    problems = []
    for i, claim in enumerate(answer.claims):
        cited = [ledger.get(r.ledger_id) for r in claim.evidence]
        allowed = {v for e in cited if e for v in e.numeric_values()}
        text = strip_identifiers(claim.text)          # 8.10의 패턴으로 식별자 제거
        text = re.sub(r"\d{1,2}월\s*\d{1,2}일|\b20\d{2}-\d{2}-\d{2}\b", " ", text)
        text, times = extract_datetimes(text)         # "6시 48분" 등은 시각 값으로 따로 비교
        for t in times:
            if not any(same_instant(t, v) for e in cited if e for v in e.datetime_values()):
                problems.append(Problem(i, "unsupported_time", f"{t[0]:02d}:{t[1]:02d}"))
        for raw, unit in NUM.findall(text):
            if not any(close(float(raw), v) for v in allowed):
                problems.append(Problem(i, "unsupported_number", raw + (unit or "")))
    return problems
