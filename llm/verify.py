# llm/verify.py — 근거 검증기 (책 8.10)
from __future__ import annotations

import re
from dataclasses import dataclass, field

from llm.contract import ClaimKind, GroundedAnswer
from llm.ledger import EvidenceLedger

ID_PATTERNS = {                      # core.yaml의 id_pattern에서 생성한다 (tests가 둘을 대조한다)
    "floc":    re.compile(r"\bFL-[0-9A-Z]{6}(?:-[A-Z]{2})?\b"),
    "part":    re.compile(r"\bPT-[A-Z]+-[0-9A-Z]+\b"),
    "channel": re.compile(r"\bCH-[A-Z]+-[0-9A-Z_]+\b"),
    "coil":    re.compile(r"\bHR-\d{2}-\d{4}-\d{4}(?:-\d)?\b"),
    "order":   re.compile(r"\bSO-\d{8}\b"),
    "work":    re.compile(r"\bWE-\d{8}-\d{4}\b"),
    "anomaly": re.compile(r"\bAI-\d{8}-\d{2}\b"),
    "change":  re.compile(r"\bCC-\d{8}-\d{4}\b"),
    "control": re.compile(r"\bCU-[A-Z0-9]+-\d+\b"),
    "unit":    re.compile(r"\bPU-[A-Z]+-\d+\b"),
    "sensor":  re.compile(r"\bSN-[A-Z]+-\d+\b"),
}


@dataclass
class Problem:
    claim_index: int
    kind: str
    detail: str = ""


@dataclass
class VerifyReport:
    ok: bool
    problems: list[Problem] = field(default_factory=list)


def strip_identifiers(text: str) -> str:
    for pat in ID_PATTERNS.values():
        text = pat.sub(" ", text)
    return text


def verify(answer: GroundedAnswer, ledger: EvidenceLedger) -> VerifyReport:
    problems: list[Problem] = []
    known_ids = ledger.all_identifiers()

    for i, claim in enumerate(answer.claims):
        # 1. 근거 참조가 대장에 존재하는가
        for ref in claim.evidence:
            if ledger.get(ref.ledger_id) is None:
                problems.append(Problem(i, "dangling_evidence", ref.ledger_id))

        # 2. 한빛메탈 고유 주장에 근거가 붙었는가
        if claim.kind != ClaimKind.GENERAL and not claim.evidence:
            problems.append(Problem(i, "unsupported_claim"))

        # 3. 본문에 등장한 식별자가 이번에 조회된 것인가
        for kind, pat in ID_PATTERNS.items():
            for ident in pat.findall(claim.text):
                if ident not in known_ids:
                    problems.append(Problem(i, "unknown_identifier", ident))

    return VerifyReport(ok=not problems, problems=problems)
