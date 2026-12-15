# agent/explore/validate.py — 생성된 Cypher의 검증 (책 10.8)
from __future__ import annotations

import re
from dataclasses import dataclass, field

WRITE = re.compile(r"\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|LOAD\s+CSV|CALL\s+apoc\.)",
                   re.IGNORECASE)
VARLEN = re.compile(r"\*\s*(\d*)\s*(\.\.\s*(\d*))?\s*\]")  # *, *3, *1.., *..4, *1..4
MAX_HOPS = 4
MAX_ROWS = 200


@dataclass
class Validation:
    ok: bool
    cypher: str | None = None
    reason: str | None = None
    detail: object = None

    @classmethod
    def reject(cls, reason, detail=None):
        return cls(False, None, reason, detail)

    @classmethod
    def accept(cls, cypher):
        return cls(True, cypher)


def validate_generated(cypher: str, params: dict, driver=None) -> Validation:
    # 1. 쓰기 절 차단 (1차 방어선)
    if WRITE.search(cypher):
        return Validation.reject("write_clause")

    # 2. 가변 길이 경로의 상한 확인
    for m in VARLEN.finditer(cypher):
        low, has_range, high = m.group(1), m.group(2), m.group(3)
        upper = (high if has_range else low) or None   # "*", "*1..", "*.." 은 상한 없음
        if upper is None or int(upper) > MAX_HOPS:
            return Validation.reject("unbounded_path", detail=m.group(0))

    # 3. 구문과 스키마: 데이터베이스에게 직접 묻는다 (드라이버가 있을 때)
    if driver is not None:
        with driver.session(default_access_mode="READ") as s:
            summary = s.run("EXPLAIN " + cypher, params).consume()
        unknown = [n for n in (summary.notifications or [])
                   if n["code"].endswith(("UnknownLabelWarning",
                                          "UnknownRelationshipTypeWarning",
                                          "UnknownPropertyKeyWarning"))]
        if unknown:
            return Validation.reject("unknown_schema", detail=unknown)

    # 4. 결과 크기 상한
    if not re.search(r"\bLIMIT\s+\d+\s*$", cypher.strip(), re.IGNORECASE):
        cypher = cypher.rstrip() + f"\nLIMIT {MAX_ROWS}"

    return Validation.accept(cypher)
