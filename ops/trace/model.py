# ops/trace/model.py — 추적 기록 (책 14.8)
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal


@dataclass
class StageRecord:
    name: str                         # "extract_mentions", "resolve_entry", "route", ...
    started_at: datetime
    latency_ms: int
    outcome: str                      # "ok", "ambiguous", "no_template", "empty", ...
    detail: dict


@dataclass
class Trace:
    trace_id: str                     # 질문 하나에 하나
    asked_at: datetime
    principal_id: str
    principal_scopes_hash: str        # 범위 원문 대신 해시 (13.9)
    as_known_at: datetime
    versions: dict[str, str]          # graph, ontology, access_policy, rule_set, actions, prompts
    question_sha: str
    stages: list[StageRecord]         # ①~⑧ (9.6절), 계획 단계 (10.10절), 평가 (12.11절)
    ledger_run_id: str                # 근거 대장 (8.10절)
    model_calls: list[str]            # CallRecord.call_id (8.8절)
    verify: object | None
    status: Literal["answered", "partial", "withheld", "clarify", "error", "degraded"]
    proposals: list[str]              # Proposal.id (10.11절)
    freshness: dict[str, datetime]    # 원천별 최종 적재 시각 (14.9)
    feedback: object | None = None    # 사용자 신고, 채택 신호
    standards_cited: list[str] = field(default_factory=list)   # 14.1 — 판정에 쓴 관리 기준과 판본


def versions() -> dict[str, str]:
    import yaml
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    core = yaml.safe_load((root / "ontology/core.yaml").read_text(encoding="utf-8"))
    pol = yaml.safe_load((root / "access/policies.yaml").read_text(encoding="utf-8"))
    act = yaml.safe_load((root / "agent/actions/actions.yaml").read_text(encoding="utf-8"))
    cat = yaml.safe_load((root / "diagnosis/categories.yaml").read_text(encoding="utf-8"))
    prompts = hashlib.sha1(b"".join(p.read_bytes() for p in sorted((root / "llm/prompts").glob("*.md")))).hexdigest()[:8]
    return {"ontology": str(core["version"]), "access_policy": str(pol["version"]), "actions": str(act["version"]),
            "rule_set": str(cat["version"]), "prompts": prompts, "graph": "memory"}


def from_answer(res, *, asked_at: datetime, principal=None, calls=(), freshness=None) -> Trace:
    st = [StageRecord(k, asked_at, v, "ok", {}) for k, v in res.timings_ms.items()]
    status = {"ask": "clarify"}.get(res.status, res.status)
    scopes = ",".join(sorted(getattr(principal, "scopes", []) or []))
    return Trace(uuid.uuid4().hex[:12], asked_at, getattr(principal, "id", "system"),
                 hashlib.sha256(scopes.encode()).hexdigest()[:12],
                 datetime.fromisoformat(res.params["asKnownAt"]) if res.params.get("asKnownAt") else asked_at,
                 versions(), hashlib.sha256(res.question.encode()).hexdigest()[:16], st, res.ledger.run_id,
                 [c.call_id for c in calls], res.problems, status, [], freshness or {})
