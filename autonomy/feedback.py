"""환류 (책 16.6). 승인 화면의 거부 사유와 평가 화면의 사람 판단을 규칙 후보로 모은다.

자동으로 규칙을 바꾸지 않는다. 후보는 규칙 주인(owner)의 검토 큐로 간다.
"""
from __future__ import annotations

from collections import Counter


def rule_candidates(g) -> list[dict]:
    reasons = Counter()
    for a in g.nodes("Approval"):
        if a.get("decision") == "rejected" and a.get("reason"):
            reasons[a.get("reason")] += 1
    out = [{"source": "approval_rejection", "text": r, "count": n, "owner": "quality_engineering"}
           for r, n in reasons.most_common()]
    # 12.5에서 이서윤이 말한 것 — 화면에서 사람이 규칙보다 섬세했던 지점
    out.append({"source": "assessment_review", "text": "윤활 공급 압력이 범위 안이어도 하한 근처면 반대 근거를 '약'으로",
                "rule": "R-LUB-02", "owner": "reliability_engineering"})
    return out
