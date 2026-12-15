"""상태 스냅숏 질의 (책 15.6 시뮬레이션). 기준 시각·기능위치 → 설치 자산, 직전 사건, 이후 편성 코일."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from queries import oracle


def snapshot(g, stand_id: str, at: datetime, horizon_min: int = 30) -> dict:
    parts = oracle.cq01(g, stand_id, at.isoformat(), at.isoformat())
    events = oracle.cq04(g, stand_id, at.isoformat(), 12, at.isoformat())
    pu = next((l.src for l in g.inn(stand_id, "LOCATED_AT")), None)
    coils = oracle.cq02(g, pu, **{"windowFrom": at.isoformat(), "windowTo": (at + timedelta(minutes=horizon_min)).isoformat(),
                                  "asKnownAt": (at + timedelta(minutes=horizon_min)).isoformat()})
    snap = {"stand": stand_id, "at": at.isoformat(), "parts": parts, "events": events,
            "next_coils": [{"coil_id": c["coil_id"], "grade": g.node(c["coil_id"]).get("grade"),
                            "thickness_mm": g.node(c["coil_id"]).get("thickness_mm")} for c in coils]}
    snap["sha"] = hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return snap
