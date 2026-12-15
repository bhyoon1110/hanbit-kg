"""문서 청크 → 언급 대상 (책 9.4). 6장 6.7절의 해석을 청크 단위로 다시 돈다.

1단 별칭표: 청크 안에 나타난 등록 표기를, 그 판본의 효력 시작 시각으로 해석한다.
           `FT-06-B`는 2019년 이전 보고서에서만 6번 스탠드로 풀린다.
2단 식별자 형식: PT-…, WE-…, HR-…처럼 그래프 식별자 형식인 문자열은 그대로 잇는다.
모호한 현장 명칭(6번 압연기)은 잇지 않고 검토 큐로 보낸다.
"""
from __future__ import annotations

import re
from datetime import datetime

from graph.model import GraphRecords
from pipeline.alias import AliasResolver, AmbiguousAlias

ID_RE = re.compile(r"\b(PT-[A-Z]+-[0-9A-Z]+|WE-\d{8}-\d{4}|HR-\d{2}-\d{4}-\d{4}|AI-\d{8}-\d{2})\b")
RULE_ID = "mentions.alias.v1"


def build_mentions(records: GraphRecords, resolver: AliasResolver, report=None) -> int:
    notations = [n for n in resolver.notations() if len(n) >= 2]
    made = 0
    for ch in [n for n in records.nodes.values() if n.label == "Chunk"]:
        text = ch.get("text") or ""
        ver = records.nodes.get(ch.get("version_id"))
        at: datetime | None = ver.get("effective_from") if ver else None
        if at is None:
            continue
        taken: list[tuple[int, int]] = []
        for nota in notations:
            for m in re.finditer(re.escape(nota), text):
                s, e = m.span()
                if any(s < b and a < e for a, b in taken):
                    continue    # 더 긴 표기가 이미 차지한 자리
                try:
                    a = resolver.resolve(nota, at=at)
                except AmbiguousAlias as ex:
                    if report is not None:
                        report.review_queue.append({"kind": "chunk_mention", "notation": nota, "chunk": ch.id,
                                                    "candidates": [c.target_id for c in ex.candidates]})
                    taken.append((s, e))
                    continue
                except KeyError:
                    continue
                taken.append((s, e))
                if a.target_id in records.nodes:
                    records.merge_edge("MENTIONS", ch.id, a.target_id, method="alias", rule_id=RULE_ID,
                                       confidence=1.0, parts=f"notation={nota}", assertion=a.assertion,
                                       alias_evidence=a.evidence, recorded_at=ch.get("recorded_at"))
                    made += 1
        for m in ID_RE.finditer(text):
            if m[1] in records.nodes:
                records.merge_edge("MENTIONS", ch.id, m[1], method="id_pattern", rule_id="mentions.id.v1",
                                   confidence=1.0, assertion="observed", recorded_at=ch.get("recorded_at"))
                made += 1
    return made
