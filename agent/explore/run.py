# agent/explore/run.py — 탐색 모드 실행 (책 10.8). 읽기 전용 세션, 시간 제한, 기록.
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from agent.explore.validate import validate_generated
from llm.ledger import EvidenceLedger

LOG = Path(__file__).resolve().parents[2] / "out" / "explore_log.jsonl"


def log_explore_query(cypher: str, params: dict, principal, n_rows: int) -> None:
    """승격 후보의 원천. 자주 쓰이고 검증된 탐색 질의는 템플릿으로 승격한다 (Q-VENDOR-EARLY-ANOMALY)."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "cypher": cypher, "params": params,
                            "principal": getattr(principal, "id", None), "n_rows": n_rows}, ensure_ascii=False) + "\n")


def run_explore(cypher: str, params: dict, principal, ledger: EvidenceLedger, driver) -> str:
    v = validate_generated(cypher, params, driver)
    if not v.ok:
        raise PermissionError(f"explore query rejected: {v.reason} {v.detail or ''}")
    from neo4j import unit_of_work

    @unit_of_work(timeout=10.0)
    def _read(tx, q, p):
        return [r.data() for r in tx.run(q, p)]

    with driver.session(default_access_mode="READ") as s:
        rows = s.execute_read(_read, v.cypher, params)
    log_explore_query(v.cypher, params, principal, n_rows=len(rows))
    # 탐색 결과는 assertion을 붙이지 않는다 — 검증된 템플릿이 아니므로 행동의 근거가 될 수 없다 (10.9)
    return ledger.record("explore", "explore", params, {"rows": rows, "cypher": v.cypher}, assertion=None,
                         method="text_to_cypher", principal=getattr(principal, "id", None))
