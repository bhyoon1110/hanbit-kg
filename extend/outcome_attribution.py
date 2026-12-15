"""결과 귀속 방식 (책 15.5). 같은 정지 안에서 같은 이상에 대한 조치가 둘 이상이면 결과는 공동 귀속이다.

기록을 고쳐 쓰는 것이 아니라, 기록이 원래 말하지 않던 것을 더 이상 말하지 않게 한다.
12장 근거 규칙(R-HIST-01, R-OUT-01)은 공동 귀속된 결과를 개별 조치의 효과로 세지 않는다.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta


def apply(g, same_stop_window=timedelta(hours=3)) -> int:
    by_anomaly = defaultdict(list)
    for o in g.nodes("Outcome"):
        w = g.node(g.out(o.id, "OF")[0].dst) if g.out(o.id, "OF") else None
        for a in (g.out(w.id, "ADDRESSES") if w else []):
            by_anomaly[a.dst].append((w, o))
    n = 0
    for _, pairs in by_anomaly.items():
        for w, o in pairs:
            same = [x for x, _ in pairs if x.id != w.id and abs(x.get("started_at") - w.get("started_at")) <= same_stop_window]
            o.props["attribution"] = "joint" if same else "sole"
            n += bool(same)
    return n
