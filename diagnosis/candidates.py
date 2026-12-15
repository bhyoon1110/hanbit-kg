"""원인 후보 생성 (책 7.6 — 구조·시간·이력 경로). 순위를 매기지 않는다. 무게는 evaluate.py가 붙인다."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

from diagnosis import tools
from llm.ledger import EvidenceLedger
from queries import oracle

PROFILES = yaml.safe_load((Path(__file__).resolve().parents[1] / "ontology/modules/steel_hot_rolling/profiles.yaml")
                          .read_text(encoding="utf-8"))["profiles"]


@dataclass
class Context:
    g: object
    anomaly: object
    as_known_at: datetime
    location_id: str
    stand_id: str
    unit_id: str | None
    channel_id: str
    profile_name: str
    bearing_mfr: str | None
    ledger: EvidenceLedger = field(default_factory=EvidenceLedger)

    @property
    def profile(self) -> dict:
        return PROFILES[self.profile_name]


@dataclass
class Candidate:
    id: str
    category: str
    path: str                     # structure | time | history | document | template
    subject: str | None
    summary: str
    evidence: list[str] = field(default_factory=list)


def make_context(g, anomaly_id: str, as_known_at) -> Context:
    ak = as_known_at if isinstance(as_known_at, datetime) else datetime.fromisoformat(as_known_at)
    an = g.node(anomaly_id)
    loc = g.out(an.id, "SUBJECT")[0].dst
    stand = next((a for a, d in g.ancestors(loc, "CONTAINS", 2) if g.node(a).get("profile")), loc)
    unit = next((l.src for l in g.inn(stand, "LOCATED_AT")
                 if l.get("valid_from") <= an.get("onset_estimated")
                 and (l.get("valid_to") is None or l.get("valid_to") > an.get("onset_estimated"))), None)
    ch = g.out(an.id, "DETECTED_ON")[0].dst
    bearing = next((g.node(e.src) for e in g.inn(loc, "INSTALLED_IN")
                    if e.get("valid_from") <= an.get("onset_estimated") and e.get("valid_to") is None), None)
    return Context(g, an, ak, loc, stand, unit, ch, g.node(stand).get("profile") or "finishing_stand",
                   bearing.get("manufacturer") if bearing else None)


def run_template(ctx: Context, cq: str) -> tuple[str, list[dict]]:
    """같은 템플릿은 한 번만 실행하고 대장 항목을 재사용한다."""
    params = tools.template_params(ctx.g, cq, ctx)
    for e in ctx.ledger.entries():
        if e.tool == cq and e.params == params:
            return e.ledger_id, e.rows
    rows = oracle.run(ctx.g, cq, params)
    assertion = "inferred" if cq == "Q-VENDOR-EARLY-ANOMALY" else "observed"
    lid = ctx.ledger.record("graph", cq, params, {"rows": rows}, assertion=assertion, method="template",
                            as_known_at=ctx.as_known_at)
    return lid, rows


def _cid(cat, subject):
    return "CAND-" + hashlib.sha1(f"{cat}|{subject}".encode()).hexdigest()[:8]


def generate(ctx: Context, catalog: dict) -> tuple[list[Candidate], list[dict]]:
    cats = catalog["categories"]
    by_event = {ev: c for c, d in cats.items() for ev in d.get("from_events", [])}
    by_concl = {cc: c for c, d in cats.items() for cc in d.get("from_history_conclusions", [])}
    out: dict[str, Candidate] = {}
    unmapped = []
    # 시간 경로 (CQ-04)
    lid, rows = run_template(ctx, "CQ-04")
    for r in rows:
        c = by_event.get(r["work_type"])
        if c is None:
            unmapped.append({"id": r["id"], "work_type": r["work_type"], "started_at": r["started_at"]})
            continue
        cand = out.setdefault(c, Candidate(_cid(c, ctx.location_id), c, "time", r["id"],
                                           f"{r['started_at']:%H:%M} {r['work_type']}"))
        cand.evidence.append(lid)
    # 구조 경로 (CQ-01)
    lid, rows = run_template(ctx, "CQ-01")
    for r in rows:
        if r["part_class"] != "bearing" or r["location_id"] != ctx.location_id:
            continue
        days = (ctx.anomaly.get("onset_estimated") - r["valid_from"]).days
        for c in ("bearing_early", "bearing_wear"):
            req = cats[c].get("requires", {}).get("installed_within_days")
            if req is not None and days > req:
                continue
            out.setdefault(c, Candidate(_cid(c, r["part_id"]), c, "structure", r["part_id"],
                                        f"{r['part_id']} (설치 {days}일)")).evidence.append(lid)
    # 이력 경로 (CQ-06)
    lid, rows = run_template(ctx, "CQ-06")
    for r in rows:
        for a in r["actions"]:
            c = by_concl.get(a.get("conclusion"))
            if c:
                out.setdefault(c, Candidate(_cid(c, ctx.location_id), c, "history", r["anomaly_id"],
                                            f"과거 {r['anomaly_id']}")).evidence.append(lid)
    # 템플릿 경로 (소재)
    for c, d in cats.items():
        if "diag.upstream_mix" in d.get("from_templates", []) and c not in out:
            out[c] = Candidate(_cid(c, ctx.unit_id), c, "template", ctx.unit_id, "이상 구간 통과 소재")
    order = list(cats)
    return sorted(out.values(), key=lambda x: order.index(x.category)), unmapped
