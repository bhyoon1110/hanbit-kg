# graphrag/entry/resolve.py — ② 진입점 확정 (책 9.8)
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from graphrag.entry.mentions import Mention
from pipeline.alias import AliasResolver, AmbiguousAlias

TYPE_HINT = {"equipment": None, "product": "Coil",
             "event": None, "order": "Order", "document": None, "unknown": None}
# 책의 표는 equipment → FunctionalLocation이다. 저장소는 None으로 두고 모호하면 되묻는다:
# "FM_UNIT_6"(공정 단위)과 "L2_R6_DS_VIB"(채널)도 설비 이름처럼 쓰이기 때문이다.

KIND_KO = {"FunctionalLocation": "기능위치(설비 자리)", "ControlUnit": "제어 대상", "ProcessUnit": "공정 단위",
           "Channel": "데이터 채널", "Coil": "코일", "Order": "주문"}


@dataclass
class EntryResult:
    status: str                         # ok / ask / unknown
    surface: str
    target_id: str | None = None
    target_type: str | None = None
    assertion: str | None = None
    evidence: str | None = None
    question: str | None = None
    options: list[str] = field(default_factory=list)

    @classmethod
    def ok(cls, surface, target_id, target_type, assertion=None, evidence=None):
        return cls("ok", surface, target_id, target_type, assertion, evidence)

    @classmethod
    def ask(cls, surface, question, options):
        return cls("ask", surface, question=question, options=options)

    @classmethod
    def unknown(cls, surface):
        return cls("unknown", surface)


def clarify_text(surface: str, candidates) -> str:
    """되묻기 문장은 모델이 아니라 코드가 만든다 — 후보가 무엇인지 지어낼 여지가 없다."""
    opts = " / ".join(f"{KIND_KO.get(c.target_type, c.target_type)} {c.target_id}" for c in candidates)
    return f"'{surface}'은(는) 여러 대상을 가리킬 수 있습니다: {opts}. 어느 것을 말씀하시나요?"


def resolve_entry(resolver: AliasResolver, m: Mention, at: datetime) -> EntryResult:
    if m.type_hint == "product" and m.surface.startswith("HR-"):
        return EntryResult.ok(m.surface, m.surface, "Coil", "observed", "id_pattern")
    try:
        a = resolver.resolve(m.surface, at=at,
                             expect_type=TYPE_HINT[m.type_hint])
    except AmbiguousAlias as e:
        return EntryResult.ask(
            m.surface,
            question=clarify_text(m.surface, e.candidates),  # 코드가 만든 되묻기 문장
            options=[c.target_id for c in e.candidates],
        )
    except KeyError:
        return EntryResult.unknown(m.surface)
    return EntryResult.ok(m.surface, a.target_id, a.target_type,
                          assertion=a.assertion, evidence=a.evidence)
