# agent/actions/compile.py — 행동 정의 컴파일러 (책 10.9)
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ontology.spec import OntologySpec, load_spec

ACTIONS = Path(__file__).resolve().parent / "actions.yaml"
FLAGS = {"active_quality_hold": "held", "approved_work_order_for_target": "approved_work_order"}
STATES = {"in_yard", "allocated", "held", "in_downstream_process", "shipped"}


@dataclass(frozen=True)
class StateAt:
    op: str
    value: tuple


@dataclass(frozen=True)
class Exists:
    name: str


@dataclass(frozen=True)
class NotExists:
    name: str


Precondition = StateAt | Exists | NotExists


@dataclass
class ActionSpec:
    id: str
    label_ko: str
    target: str
    preconditions: list
    templates: list[str]
    accept_assertions: list[str]
    approver_role: str
    executor: str
    compensation: str | None = None
    governed_by_clause: str | None = None

    @property
    def executable(self) -> bool:
        return self.executor != "none"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args: dict
    kind: str


def _pc(d: dict) -> Precondition:
    if "state_at" in d:
        v = d["value"] if isinstance(d["value"], list) else [d["value"]]
        return StateAt(d["state_at"], tuple(v))
    if "exists" in d:
        return Exists(d["exists"])
    return NotExists(d["not_exists"])


def check_reference(pc: Precondition, spec: OntologySpec) -> None:
    """명세에 없는 상태·관계면 실패한다."""
    if isinstance(pc, StateAt):
        bad = set(pc.value) - set(spec.classes["Coil"].properties.get("computed_states", []) or STATES)
        if bad - STATES:
            raise KeyError(f"unknown state {bad}")
    elif pc.name not in FLAGS:
        raise KeyError(f"unknown fragment flag {pc.name}")


def fragment_flag(name: str) -> str:
    return FLAGS[name]


def compile_precondition(pc: Precondition, spec: OntologySpec) -> str:
    check_reference(pc, spec)                 # 명세에 없는 상태·관계면 실패
    match pc:                                 # 조각은 queries/fragments/에서 이름으로 찾는다
        case StateAt(op="in"):     return "state_at IN $state_allowed"
        case StateAt(op="eq"):     return "state_at = $state_value"
        case Exists(name=n):       return f"{fragment_flag(n)}"        # 예: held
        case NotExists(name=n):    return f"NOT {fragment_flag(n)}"


def compile_tool(action: ActionSpec) -> ToolSpec:
    return ToolSpec(
        name=f"propose_{action.id}",          # 이름부터 '제안'이다
        description=f"{action.label_ko}을(를) 제안한다. 실행하지 않는다.",
        args={"target_refs": "list[ledger_ref]", "evidence": "list[ledger_ref]"},
        kind="action_proposal",
    )


def load_actions(spec: OntologySpec | None = None) -> dict[str, ActionSpec]:
    spec = spec or load_spec()
    raw = yaml.safe_load(ACTIONS.read_text(encoding="utf-8"))["actions"]
    out = {}
    for aid, a in raw.items():
        pcs = [_pc(d) for d in a.get("preconditions", [])]
        for pc in pcs:
            compile_precondition(pc, spec)
        ev = a.get("requires_evidence", {})
        out[aid] = ActionSpec(aid, a["label_ko"], a["target"], pcs, ev.get("templates", []),
                              ev.get("accept_assertions", []), a["approver_role"], a["executor"],
                              a.get("compensation"), a.get("governed_by_clause"))
    return out
