"""질의 오라클 — queries/*.cypher와 같은 의미를 순수 Python으로 다시 구현한다.

Neo4j 없이 회귀 테스트가 돌게 하려는 것이 첫째 목적이고, 둘째는 **두 번째 구현**이다.
같은 질문을 서로 다른 두 언어로 쓰고 같은 숫자가 나오는지를 본다. 둘이 어긋나면 둘 중 하나가
명세를 잘못 읽은 것이다. CI는 Neo4j 서비스를 띄워 두 결과를 비교한다(tests/test_neo4j_parity.py).

함수 이름은 템플릿 id, 인자는 Cypher의 파라미터 이름 그대로다.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from graph.memory import InMemoryGraph


def _t(s) -> datetime:
    return s if isinstance(s, datetime) else datetime.fromisoformat(s)


def _valid(e, at: datetime, frm="valid_from", to="valid_to") -> bool:
    vf, vt = e.get(frm), e.get(to)
    return (vf is None or vf <= at) and (vt is None or vt > at)


def _known(x, as_known_at: datetime) -> bool:
    r = x.get("recorded_at")
    return r is None or r <= as_known_at


# ---------------------------------------------------------------------------
def cq01(g: InMemoryGraph, standId, at, asKnownAt) -> list[dict]:
    at, ak = _t(at), _t(asKnownAt)
    rows = []
    for loc, _ in g.descendants(standId, "CONTAINS", 2):
        for e in g.inn(loc, "INSTALLED_IN"):
            if _valid(e, at) and _known(e, ak):
                p = g.node(e.src)
                w = g.node(e.get("created_by")) if e.get("created_by") else None
                rows.append({"location_id": loc, "part_id": p.id, "part_class": p.get("part_class"),
                             "valid_from": e.get("valid_from"),
                             "hours_in_service": int((at - e.get("valid_from")).total_seconds() // 3600),
                             "installed_by": w.id if w else None, "assertion": e.get("assertion")})
    return sorted(rows, key=lambda r: (r["location_id"], r["part_id"]))


def _traversals(g, unitId, ak):
    for e in g.inn(unitId, "OCCURRED_AT"):
        t = g.node(e.src)
        if not _known(t, ak):
            continue
        coil = g.out(t.id, "SUBJECT")[0].dst
        yield t, coil


def cq02(g, unitId, **p) -> list[dict]:
    frm, to, ak = _t(p["windowFrom"]), _t(p["windowTo"]), _t(p["asKnownAt"])
    rows = []
    for t, c in _traversals(g, unitId, ak):
        if t.get("started_at") < to and (t.get("ended_at") or ak) > frm:
            rows.append({"coil_id": c, "started_at": t.get("started_at"), "ended_at": t.get("ended_at"),
                         "time_uncertainty_sec": t.get("time_uncertainty_sec")})
    return sorted(rows, key=lambda r: r["started_at"])


def _assignment_at(g, coil, ak):
    for e in g.out(coil, "ASSIGNED_TO"):
        if _known(e, ak) and _valid(e, ak):
            return g.node(e.dst)
    return None


def cq03(g, unitId, **p) -> list[dict]:
    ak = _t(p["asKnownAt"])
    rows = []
    for r in cq02(g, unitId, **p):
        for e in g.inn(r["coil_id"], "SUBJECT"):
            v = g.node(e.src)
            if v.label == "QualityVerdict" and v.get("defect") == "thickness_deviation" and _known(v, ak):
                o = _assignment_at(g, r["coil_id"], ak)
                rows.append({"coil_id": r["coil_id"], "verdict_id": v.id, "judged_at": v.get("judged_at"),
                             "order_id": o.id if o else None, "due_date": o.get("due_date") if o else None})
    return sorted(rows, key=lambda r: r["coil_id"])


def cq04(g, scopeId, before, windowHours, asKnownAt) -> list[dict]:
    before, ak = _t(before), _t(asKnownAt)
    lo = before - timedelta(hours=windowHours)
    evs = {}
    for loc, _ in g.descendants(scopeId, "CONTAINS", 3):
        targets = [loc] + [e.dst for e in g.out(loc, "SUPPLIED_BY")]
        for tg in targets:
            for e in g.inn(tg, "SUBJECT"):
                n = g.node(e.src)
                if n.label in ("WorkExecution", "ConfigChange"):
                    evs[n.id] = n
    rows = [{"kind": n.label, "id": n.id, "work_type": n.get("work_type"), "started_at": n.get("started_at"),
             "chock_torque": n.get("chock_torque")}
            for n in evs.values()
            if lo <= n.get("started_at") < before and _known(n, ak)]
    return sorted(rows, key=lambda r: r["started_at"], reverse=True)


def _effective(v, at, ak, statuses=("approved", "effective", "superseded")) -> bool:
    return (_known(v, ak) and v.get("status") in statuses and v.get("effective_from") <= at
            and (v.get("effective_to") is None or v.get("effective_to") > at))


def _clauses_for(g, locationId, at, ak, topic=None, statuses=("approved", "effective", "superseded")):
    for anc, _ in g.ancestors(locationId, "CONTAINS", 3):
        for e in g.inn(anc, "APPLIES_TO"):
            c = g.node(e.src)
            if topic and c.get("topic") != topic:
                continue
            for hv in g.inn(c.id, "HAS_CLAUSE"):
                v = g.node(hv.src)
                if _effective(v, at, ak, statuses):
                    yield v, c


def _roles(g, clause_id):
    out = []
    for e in g.out(clause_id, "IMPOSES"):
        for b in g.out(e.dst, "BINDS"):
            out.append(g.node(b.dst).get("name"))
    return out


def cq05(g, locationId, at, asKnownAt) -> list[dict]:
    at, ak = _t(at), _t(asKnownAt)
    rows = [{"doc_id": v.get("doc_id"), "version_id": v.id, "clause_id": c.id, "number": c.get("number"),
             "title": c.get("title"), "bound_roles": sorted(set(_roles(g, c.id)))}
            for v, c in _clauses_for(g, locationId, at, ak)]
    return sorted(rows, key=lambda r: (r["doc_id"], r["number"]))


def cq06(g, locationId, anomalyId, at, asKnownAt) -> list[dict]:
    at, ak = _t(at), _t(asKnownAt)
    rows = []
    for e in g.inn(locationId, "SUBJECT"):
        past = g.node(e.src)
        if past.label != "AnomalyInterval" or past.id == anomalyId:
            continue
        if not (past.get("onset_estimated") >= at.replace(year=at.year - 5) and _known(past, ak)):
            continue
        acts = []
        for a in g.inn(past.id, "ADDRESSES"):
            w = g.node(a.src)
            if not _known(w, ak):
                continue
            o = next((g.node(x.dst) for x in g.out(w.id, "RESULTED_IN") if _known(g.node(x.dst), ak)), None)
            acts.append({"work": w.id, "type": w.get("work_type"), "conclusion": w.get("conclusion_code"),
                         "effective": o.get("effective") if o else None,
                         "attribution": o.get("attribution") if o else None})
        rows.append({"anomaly_id": past.id, "onset": past.get("onset_estimated"),
                     "first_observed_value": past.get("first_observed_value"), "actions": acts})
    return sorted(rows, key=lambda r: r["onset"], reverse=True)[:20]


def cq07(g, channelId, at) -> list[dict]:
    at = _t(at)
    rows = []
    for w in g.inn(channelId, "WRITES_TO"):
        if not _valid(w, at):
            continue
        s = w.src
        for o in g.out(s, "OBSERVES"):
            if not _valid(o, at):
                continue
            cals = sorted((g.node(x.src) for x in g.inn(s, "SUBJECT") if g.node(x.src).label == "Calibration"
                           and g.node(x.src).get("started_at") <= at), key=lambda c: c.get("started_at"), reverse=True)
            rows.append({"channel_id": channelId, "sensor_id": s, "target_id": o.dst,
                         "observed_property": o.get("observed_property"), "assertion": o.get("assertion"),
                         "last_calibration": {"at": cals[0].get("started_at"), "result": cals[0].get("result")}
                         if cals else None})
    return rows


def cq08(g, locationId, topic, at, asKnownAt) -> list[dict]:
    at, ak = _t(at), _t(asKnownAt)
    rows = []
    for v, c in _clauses_for(g, locationId, at, ak, topic=topic,
                             statuses=("approved", "effective", "superseded", "retired", "draft")):
        for ob in g.out(c.id, "IMPOSES"):
            for b in g.out(ob.dst, "BINDS"):
                for h in g.inn(b.dst, "HOLDS_ROLE"):
                    if _known(h, ak) and _valid(h, at):
                        p = g.node(h.src)
                        rows.append({"person_id": p.id, "name": p.get("display_name"),
                                     "role": g.node(b.dst).get("name"), "clause_id": c.id})
    return sorted(rows, key=lambda r: r["person_id"])


def cq10(g, standId, at, asKnownAt) -> list[dict]:
    at, ak = _t(at), _t(asKnownAt)
    rows = []
    for loc, _ in g.descendants(standId, "CONTAINS", 2):
        for e in g.inn(loc, "INSTALLED_IN"):
            if _valid(e, at) and _known(e, ak):
                w = g.node(e.get("created_by")) if e.get("created_by") else None
                rows.append({"part_id": e.src, "location_id": loc, "source": e.get("source"),
                             "record_id": e.get("record_id"), "method": e.get("method"),
                             "assertion": e.get("assertion"), "recorded_at": e.get("recorded_at"),
                             "created_by": w.id if w else None, "created_by_source": w.get("source") if w else None,
                             "created_by_recorded_at": w.get("recorded_at") if w else None})
    return sorted(rows, key=lambda r: r["part_id"])


# ---------------------------------------------------------------------------
# CQ-11 (7.5절 네 단계)
def coil_state_at(g, coil: str, as_known_at) -> dict:
    """queries/fragments/coil_state_at.cypher 와 같은 계산."""
    ak = _t(as_known_at)
    held = any(g.node(e.src).label == "QualityHold" and _known(g.node(e.src), ak)
               and g.node(e.src).get("started_at") <= ak
               and (g.node(e.src).get("ended_at") is None or g.node(e.src).get("ended_at") > ak)
               for e in g.inn(coil, "SUBJECT"))
    o = _assignment_at(g, coil, ak)
    downstream = False
    for e in g.inn(coil, "SUBJECT"):
        n = g.node(e.src)
        if n.label != "Traversal" or not _known(n, ak) or n.get("started_at") > ak:
            continue
        pu = g.node(g.out(n.id, "OCCURRED_AT")[0].dst)
        if pu.get("line") != "HSM":
            downstream = True
    state = ("in_downstream_process" if downstream else "held" if held else "allocated" if o else "in_yard")
    return {"held": held, "order_id": o.id if o else None, "due_date": o.get("due_date") if o else None,
            "state_at": state}


def cq11(g, anomalyId, asKnownAt) -> list[dict]:
    ak = _t(asKnownAt)
    an = g.node(anomalyId)
    if an is None or not _known(an, ak):
        return []
    onset = an.get("onset_estimated")
    win_end = an.get("ended_at") or ak
    # 1단계
    units = set()
    for e in g.out(anomalyId, "SUBJECT"):
        for stand, _ in g.ancestors(e.dst, "CONTAINS", 2):
            for l in g.inn(stand, "LOCATED_AT"):
                if _valid(l, onset):
                    units.add(l.src)
    # 2단계
    hits: dict[str, bool] = {}
    for pu in units:
        for t, c0 in _traversals(g, pu, ak):
            unc = timedelta(seconds=t.get("time_uncertainty_sec") or 0)
            start, end = t.get("started_at"), t.get("ended_at") or ak
            if start < win_end + unc and end > onset - unc:
                boundary = not (start < win_end and end > onset)
                hits[c0] = hits.get(c0, True) and boundary
    # 3단계: 분할된 코일까지 (깊이 3)
    rows = {}
    for c0, boundary in hits.items():
        frontier, depth = [c0], 0
        rows.setdefault(c0, boundary)
        while frontier and depth < 3:
            nxt = []
            for f in frontier:
                for d in g.inn(f, "DERIVED_FROM"):
                    if _known(d, ak):
                        rows.setdefault(d.src, boundary); nxt.append(d.src)
            frontier, depth = nxt, depth + 1
    # 4단계
    out = []
    for c, boundary in rows.items():
        s = coil_state_at(g, c, ak)
        out.append({"coil_id": c, "boundary": boundary, "order_id": s["order_id"], "due_date": s["due_date"],
                    "state_at": s["state_at"]})
    return sorted(out, key=lambda r: r["coil_id"])


def q_vendor_early_anomaly(g, mfr, asKnownAt) -> list[dict]:
    ak = _t(asKnownAt)
    rows = []
    for p in g.nodes("Part"):
        if p.get("manufacturer") != mfr or p.get("part_class") != "bearing":
            continue
        for r in g.out(p.id, "INSTALLED_IN"):
            vf = r.get("valid_from")
            if not (vf >= ak - timedelta(days=365) and _known(r, ak)):
                continue
            for e in g.inn(r.dst, "SUBJECT"):
                an = g.node(e.src)
                if an.label == "AnomalyInterval" and vf <= an.get("onset_estimated") < vf + timedelta(days=14) \
                        and _known(an, ak):
                    rows.append({"location_id": r.dst, "part_id": p.id, "installed_at": vf,
                                 "removed_at": r.get("valid_to"), "anomaly_id": an.id,
                                 "onset": an.get("onset_estimated"), "ended_at": an.get("ended_at")})
    return sorted(rows, key=lambda r: r["onset"], reverse=True)[:200]


def policy_impact(g, docId, newVersion, at) -> list[dict]:
    at = _t(at)
    rows = []
    for hc in g.out(newVersion, "HAS_CLAUSE"):
        c = g.node(hc.dst)
        for rv in g.out(c.id, "REVISES"):
            if rv.get("change") not in ("added", "modified", "removed"):
                continue
            systems = [e.dst for e in g.out(c.id, "APPLIES_TO") if g.has_label(e.dst, "InformationSystem")]
            roles = _roles(g, c.id)
            procs, contracts = set(), set()
            own = {e.dst for e in g.out(newVersion, "HAS_CLAUSE")}
            for s in systems:
                for e in g.inn(s, "APPLIES_TO"):
                    pc = e.src
                    if pc == c.id or pc in own:
                        continue
                    ok = False
                    for hv in g.inn(pc, "HAS_CLAUSE"):
                        v = g.node(hv.src)
                        if v.get("doc_id") != docId and v.get("effective_from") <= at and \
                                (v.get("effective_to") is None or v.get("effective_to") > at):
                            ok = True
                    if not ok:
                        continue
                    procs.add(pc)
                    for ci in g.inn(pc, "CITES"):
                        for hv in g.inn(ci.src, "HAS_CLAUSE"):
                            for d in g.inn(hv.src, "HAS_VERSION"):
                                if g.node(d.src).get("doc_type") == "contract":
                                    contracts.add(d.src)
            rows.append({"changed_clause": c.get("number"), "change": rv.get("change"), "systems": sorted(set(systems)),
                         "bound_roles": sorted(set(roles)), "affected_procedure_clauses": sorted(procs),
                         "affected_contracts": sorted(contracts)})
    return sorted(rows, key=lambda r: r["changed_clause"])


def work_with_ancestors(g, locationId, ancestorHops, asKnownAt, **p) -> list[dict]:
    ak, frm, to = _t(asKnownAt), _t(p["windowFrom"]), _t(p["windowTo"])
    rows = []
    for anc, hops in g.ancestors(locationId, "CONTAINS", 2):
        if hops > ancestorHops:
            continue
        for e in g.inn(anc, "SUBJECT"):
            w = g.node(e.src)
            if w.label == "WorkExecution" and _known(w, ak) and frm <= w.get("started_at") < to:
                rows.append({"work_id": w.id, "work_type": w.get("work_type"), "started_at": w.get("started_at"),
                             "registered_at": anc, "via_ancestor": hops > 0})
    return sorted(rows, key=lambda r: r["started_at"], reverse=True)


TEMPLATES: dict[str, Callable] = {
    "CQ-01": cq01, "CQ-02": cq02, "CQ-03": cq03, "CQ-04": cq04, "CQ-05": cq05, "CQ-06": cq06, "CQ-07": cq07,
    "CQ-08": cq08, "CQ-10": cq10, "CQ-11": cq11, "Q-VENDOR-EARLY-ANOMALY": q_vendor_early_anomaly,
    "Q-POLICY-IMPACT": policy_impact, "F-WORK-WITH-ANCESTORS": work_with_ancestors,
}


def run(g: InMemoryGraph, cq_id: str, params: dict) -> list[dict]:
    return TEMPLATES[cq_id](g, **params)
