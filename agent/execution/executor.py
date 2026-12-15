# agent/execution/executor.py — 실행기 (책 10.12). 승인된 대상만, 멱등 키로, 결과를 관측으로 기록한다.
from __future__ import annotations

from datetime import datetime

from agent.actions.compile import load_actions
from agent.execution.adapters.mes_mock import MesMock
from agent.execution.decide import approved_targets

ADAPTERS: dict = {}        # 실제 어댑터는 운영 환경에서 등록한다 (mes.hold → MES REST 클라이언트)


def adapters_mock(executor: str) -> MesMock:
    return ADAPTERS.setdefault(f"mock:{executor}", MesMock())


def execution_exists(g, key: str) -> bool:
    return any(n.get("idempotency_key") == key for n in g.nodes("Execution"))


def execute(g, proposal_id: str, *, replay: bool, now: datetime) -> int:
    p = g.node(proposal_id)
    if p is None or p.get("state") != "approved":
        raise PermissionError(f"{proposal_id} is not approved")      # 승인 전에는 실행이 없다
    action = load_actions()[p.get("action_id")]
    if not action.executable:
        raise PermissionError(f"{action.id} has no executor (proposal only)")
    if not replay and action.executor not in ADAPTERS:
        raise RuntimeError(f"no real adapter registered for {action.executor}")
    adapter = adapters_mock(action.executor) if replay else ADAPTERS[action.executor]
    n = 0
    for coil_id in approved_targets(g, proposal_id):
        key = f"{proposal_id}:{coil_id}"                # 멱등 키
        if execution_exists(g, key):
            continue
        resp = adapter.call(coil_id, reason=f"{action.label_ko} — 제안 {proposal_id}", idempotency_key=key)
        xid = f"EX-{proposal_id[3:]}-{n + 1:03d}"
        g.records.merge_node(xid, "Execution", idempotency_key=key, executed_at=now, mode="approve_then_execute",
                             result=resp["result"], external_ref=resp["external_ref"], replay=replay,
                             source="agent", assertion="observed")
        g.records.merge_edge("EXECUTES", xid, proposal_id)
        g.records.merge_edge("AFFECTED", xid, coil_id)
        n += 1
    p.props["state"] = "executed"
    g.reindex()
    return n
