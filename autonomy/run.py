"""자율성 관문을 거친 Agent (책 16.1의 아침).

    python -m autonomy.run --at 2026-11-09T06:55:00+09:00
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime

from agent.actions.compile import load_actions
from agent.execution.adapters.mes_mock import MesMock
from agent.proposals.create import create_proposal
from autonomy.gateway.gate import decide
from diagnosis.run import assess
from queries import oracle


@dataclass
class Morning:
    affected: list[dict]
    candidates: list
    decisions: dict = field(default_factory=dict)
    proposals: dict = field(default_factory=dict)
    auto_executed: dict = field(default_factory=dict)


def morning(g, anomaly_id: str, at: str, *, adapter: MesMock | None = None) -> Morning:
    ak = datetime.fromisoformat(at)
    rows = oracle.cq11(g, anomaly_id, at)
    m = Morning(rows, [])
    actions = load_actions()
    # 영향 코일: 출하 보류 (사전조건 → 관문)
    hold = actions["place_shipping_hold"]
    p = create_proposal(g, hold, [r["coil_id"] for r in rows], anomaly_id=anomaly_id, as_known_at=ak,
                        plan_id="PLAN-auto", run_id=f"auto-{anomaly_id}", evidence=["CQ-11"], now=ak)
    tg = [{"id": c, **next(({"boundary": r["boundary"], "state_at": r["state_at"]} for r in rows if r["coil_id"] == c))}
          for c in p.targets]
    m.decisions["place_shipping_hold"] = decide("place_shipping_hold", tg, ak)
    m.proposals["place_shipping_hold"] = p
    down = [r["coil_id"] for r in rows if r["state_at"] == "in_downstream_process"]
    if down:
        q = create_proposal(g, actions["request_downstream_inspection"], down, anomaly_id=anomaly_id, as_known_at=ak,
                            plan_id="PLAN-auto-d", run_id=f"auto-{anomaly_id}-d", evidence=["CQ-11"], now=ak)
        m.proposals["request_downstream_inspection"] = q
        m.decisions["request_downstream_inspection"] = decide("request_downstream_inspection",
                                                              [{"id": c} for c in q.targets], ak)
    # 원인 후보 → 판별 확인 중 정지가 필요한 것 → 점검 작업지시 초안
    try:
        _, results, checks, _ = assess(g, anomaly_id, ak)
        m.candidates = results
    except Exception:                      # 시계열이 없으면 후보 평가는 비어 있다
        checks = []
    stand = next(a for a, _ in g.ancestors(g.out(anomaly_id, "SUBJECT")[0].dst, "CONTAINS", 2)
                 if g.node(a).get("profile"))
    d = decide("draft_inspection_order", [{"id": stand}], ak)
    m.decisions["draft_inspection_order"] = d
    if d.mode == "execute_and_report":
        wid = f"DRAFT-WO-{anomaly_id}"
        g.records.merge_node(wid, "WorkOrderDraft", target=stand, created_at=ak, created_by="system",
                             label="자동 생성됨, 사후 보고", policy=d.policy_id, assertion="observed")
        m.auto_executed["draft_inspection_order"] = [wid]
    m.decisions["change_operating_condition"] = decide("change_operating_condition", [{"id": stand}], ak)
    g.reindex()
    return m


def main() -> None:
    import copy
    from graph.memory import InMemoryGraph
    from pipeline.load import build
    ap = argparse.ArgumentParser()
    ap.add_argument("--anomaly", default="AI-20261109-02")
    ap.add_argument("--at", default="2026-11-09T06:55:00+09:00")
    a = ap.parse_args()
    g = InMemoryGraph(copy.deepcopy(build()[0]))
    m = morning(g, a.anomaly, a.at)
    print(f"영향 코일 {len(m.affected)}개 (경계 {sum(r['boundary'] for r in m.affected)}개)")
    for k, d in m.decisions.items():
        print(f"  {k:<30} 단계 {d.level} {d.mode:<22} 자동 {len(d.auto_targets)} / 승인 대기 {len(d.approval_targets)}")
    for k, v in m.auto_executed.items():
        print(f"  [자동 생성됨, 사후 보고] {k}: {v}")


if __name__ == "__main__":
    main()
