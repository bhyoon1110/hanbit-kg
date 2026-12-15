# diagnosis/evaluate.py — 근거 평가기 (책 12.11)
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from diagnosis import tools
from diagnosis.candidates import Candidate, Context, run_template
from diagnosis.compile import Rule, RuleSet


class Strength(StrEnum):
    STRONG = "strong"; MEDIUM = "medium"; WEAK = "weak"


class Direction(StrEnum):
    SUPPORT = "support"; CONTRADICT = "contradict"; UNKNOWN = "unknown"


@dataclass(frozen=True)
class Assessment:
    rule_id: str
    category: str
    direction: Direction
    strength: Strength | None
    excludes: bool
    ledger_ids: tuple[str, ...]          # 근거 대장 항목 (8.10절)
    basis_assertions: frozenset[str]     # 인용한 사실들의 확신 유형
    check: str | None = None
    rationale: str = ""


@dataclass
class CandidateResult:
    cand: Candidate
    assessments: list[Assessment]
    status: str
    dropped: list[dict] = field(default_factory=list)


def status_of(assessments: list[Assessment]) -> str:
    strong_for = any(a.direction == "support" and a.strength == "strong"
                     for a in assessments)
    strong_against = [a for a in assessments
                      if a.direction == "contradict" and a.strength == "strong"]
    if any(a.excludes for a in strong_against):
        return "excluded"
    if strong_against and not strong_for:
        return "weakened"
    if strong_for and not strong_against:
        return "likely"
    # (저장소) 지지 근거 없이 반대 근거만 있으면 약화 — 표 12-6의 '상류 소재 조건'
    if not any(a.direction == "support" for a in assessments) and \
            any(a.direction == "contradict" for a in assessments):
        return "weakened"
    return "possible"


def days_between(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 86400


def run_rule_query(rule: Rule, ctx: Context) -> tuple[str, dict]:
    q = rule.query
    if "template" in q:
        t = q["template"]
        if t == "diag.upstream_mix":
            res = tools.upstream_mix(ctx.g, ctx)
            lid = ctx.ledger.record("graph", t, {"unit": ctx.unit_id}, {"result": res}, assertion="inferred",
                                    method="statistic", as_known_at=ctx.as_known_at)
            return lid, {"result": res}
        lid, rows = run_template(ctx, t)
        return lid, {"rows": rows}
    if q.get("tool") == "ts.summarize":
        a = q["args"]
        s = tools.ts_summary(a["channel_role"], a["window"], ctx)
        lid = ctx.ledger.record("timeseries", "ts.summarize", dict(a), {"summary": s}, assertion="observed",
                                method="summary", as_known_at=ctx.as_known_at)
        return lid, {"summary": s}
    if q.get("tool") == "outcome.current":
        rows = tools.outcome_current(ctx.g, ctx)
        lid = ctx.ledger.record("graph", "outcome.current", {"anomaly": ctx.anomaly.id}, {"rows": rows},
                                assertion="asserted", method="report_conclusion", as_known_at=ctx.as_known_at)
        return lid, {"rows": rows}
    raise KeyError(q)


def _count_resolved(rows, category) -> int:
    codes = set(category.get("from_history_conclusions", []))
    n = 0
    for r in rows:
        acts = r.get("actions", [r])
        # 15.5: 공동 귀속된 결과는 개별 조치의 효과로 세지 않는다 ("다른 조치와 함께 수행되어 개별 효과 미상")
        n += sum(1 for a in acts if a.get("conclusion") in codes and a.get("effective")
                 and a.get("attribution") != "joint")
    return n


def apply_rule(rule: Rule, lid: str, data: dict, cand: Candidate, ctx: Context, catalog: dict) -> Assessment | None:
    category = catalog["categories"][cand.category]
    names = {"rows": data.get("rows", []), "summary": data.get("summary", {}), "result": data.get("result", {}),
             "anomaly": {"onset": ctx.anomaly.get("onset_estimated"), "id": ctx.anomaly.id},
             "profile": ctx.profile, "category": category, "days_between": days_between,
             "count": lambda xs: len(list(xs)), "count_resolved": _count_resolved, "any": any, "all": all}
    if not eval(rule.when, {"__builtins__": {}, **names}):        # 규칙은 사람이 쓰고 소유한다 (owner)
        return None
    entry = ctx.ledger.get(lid)
    basis = {entry.assertion} if entry and entry.assertion else set()
    for r in data.get("rows", []):
        if isinstance(r, dict) and r.get("assertion"):
            basis.add(r["assertion"])
    return Assessment(rule.id, cand.category, Direction(rule.direction),
                      Strength(rule.strength) if rule.strength else None, rule.excludes, (lid,),
                      frozenset(basis), rule.check, rule.rationale)


def evaluate(candidates: list[Candidate], rules: RuleSet, ctx: Context) -> list[CandidateResult]:
    results = []
    for cand in candidates:
        seen_facts: set = set()
        assessments, dropped = [], []
        for rule in rules.for_category(cand.category, profile=ctx.profile):
            try:
                lid, data = run_rule_query(rule, ctx)              # 결과는 대장에 기록된다
            except ValueError as e:                                # 시계열이 없는 구간 등
                dropped.append({"rule": rule.id, "reason": "no_data", "detail": str(e)})
                continue
            a = apply_rule(rule, lid, data, cand, ctx, rules.catalog)
            if a is None:
                continue
            if not a.basis_assertions <= set(rule.accept_assertions):
                dropped.append({"rule": rule.id, "reason": "assertion_threshold",
                                "basis": sorted(a.basis_assertions)})
                continue                                           # 근거 등급 문턱
            key = (a.direction, frozenset(a.ledger_ids), a.rule_id.split("-")[1])
            if key in seen_facts:
                continue                                           # 이중 계산 방지
            seen_facts.add(key)
            assessments.append(a)
        results.append(CandidateResult(cand, assessments, status_of(assessments), dropped))
    return results
