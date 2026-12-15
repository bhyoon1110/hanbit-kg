# pipeline/resolution/similarity/report_matcher.py (책 6.7) — 엔터티 해석 3단계: 유사도
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

ACCEPT = 0.62          # 이 점수 이상이면 자동 확정(inferred), 그 아래는 사람 검토 큐
_SYN = {"압연기": "스탠드", "베어링부": "", "베어링": "", "f": "", "번": ""}


def normalize(s: str) -> str:
    s = s.lower()
    for a, b in _SYN.items():
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z가-힣 ]", " ", s)).strip()


def token_jaccard(a: str, b: str) -> float:
    ta, tb = set(a.split()), set(b.split())
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def time_proximity(t: datetime | None, events: list[datetime]) -> float:
    if t is None or not events:
        return 0.0
    hours = min(abs((t - e).total_seconds()) / 3600 for e in events)
    return max(0.0, 1.0 - hours / 72)


@dataclass
class MentionContext:
    work_execution_subject: str | None = None
    reported_at: datetime | None = None


@dataclass
class Candidate:
    id: str
    label: str
    recent_event_times: list[datetime] = field(default_factory=list)


@dataclass
class Score:
    total: float
    parts: dict


def score(mention: str, ctx: MentionContext, cand: Candidate) -> Score:
    s_text   = token_jaccard(normalize(mention), normalize(cand.label))
    s_struct = 1.0 if ctx.work_execution_subject == cand.id else 0.0
    s_time   = time_proximity(ctx.reported_at, cand.recent_event_times)
    total = 0.5 * s_text + 0.35 * s_struct + 0.15 * s_time
    return Score(total=total,
                 parts={"text": s_text, "struct": s_struct, "time": s_time})


def best(mention: str, ctx: MentionContext, cands: list[Candidate]) -> tuple[Candidate, Score] | None:
    scored = sorted(((c, score(mention, ctx, c)) for c in cands), key=lambda x: -x[1].total)
    return scored[0] if scored else None
