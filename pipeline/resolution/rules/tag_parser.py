# pipeline/resolution/rules/tag_parser.py (책 6.7) — 엔터티 해석 2단계: 명명 규칙
from __future__ import annotations

import re
from dataclasses import dataclass, field

TAG_PATTERN = re.compile(
    r"^(?P<level>L2)_"
    r"(?P<unit>[RF])(?P<no>\d{1,2})_"
    r"(?P<side>DS|OS)_"
    r"(?P<measure>VIB|TMP|LOAD|SPD)$"
)
RULE_ID = "tag_parser.v2"
MEASURE = {"VIB": "vibration_velocity", "TMP": "temperature", "LOAD": "rolling_force", "SPD": "speed"}


@dataclass
class Proposal:
    relation: str
    to_id: str
    qualifiers: dict = field(default_factory=dict)
    method: str = "rule"
    rule_id: str = RULE_ID
    assertion: str = "inferred"


class FlocIndex:
    """CMMS 계층에서 만든 색인: 사상 스탠드 번호 → 기능위치, (스탠드, 측) → 하위 자리"""

    def __init__(self, stands: dict[int, str], children: dict[tuple[str, str], str]):
        self._stands, self._children = stands, children

    def stand(self, no: int) -> str | None:
        return self._stands.get(no)

    def child(self, stand: str | None, side: str):
        if stand is None:
            return None
        cid = self._children.get((stand, side))
        return type("FL", (), {"id": cid})() if cid else None


def propose_observes(tag: str, fl_index: FlocIndex) -> Proposal | None:
    m = TAG_PATTERN.match(tag)
    if not m:
        return None
    stand = fl_index.stand(int(m["no"]))            # CMMS 계층에서 만든 색인
    target = fl_index.child(stand, side=m["side"])  # 구동측 / 조작측 하위 자리
    if target is None:
        return None                                  # 없는 자리는 만들지 않는다
    return Proposal(relation="OBSERVES", to_id=target.id,
                    qualifiers={"observed_property": MEASURE[m["measure"]]},
                    method="rule", rule_id=RULE_ID, assertion="inferred")
