"""여섯 시스템의 원천 → 그래프 적재 기록 (책 6장).

    원천 → 수집 → 정규화 → 엔터티 해석 → 매핑 적용 → 관계·사건 생성 → 적재 → 검증
                             │                                           ▲
                             └──────────── 사람 검토 큐 ──────────────────┘

    python -m pipeline.load              # 메모리 그래프로 적재하고 통계를 보인다
    python -m pipeline.load --neo4j      # NEO4J_URI의 그래프 DB에 적재한다

모든 노드와 관계에 출처 다섯 칸(source, record_id, method, assertion, recorded_at)을 붙인다(4.9).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from graph.model import GraphRecords
from pipeline.alias import Alias, AliasResolver, AmbiguousAlias, read_alias_csv, _parse_when
from pipeline.extract.maintenance_report import rule_extract
from pipeline.ids import SurrogateRegistry
from pipeline.mapping.apply import apply_master_mapping
from pipeline.resolution.rules.tag_parser import FlocIndex, propose_observes
from pipeline.resolution.similarity import report_matcher as rm
from pipeline.validate import enforce_on_load

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "sources"
KST = timezone(timedelta(hours=9))
MASTER_LOADED_AT = datetime(2026, 1, 5, 2, 0, tzinfo=KST)   # 마스터 초기 적재 시각


def _rows(rel: str) -> list[dict]:
    with (SRC / rel).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _dt(s: str | None) -> datetime | None:
    s = (s or "").strip()
    if not s:
        return None
    if "T" not in s:
        return datetime.combine(date.fromisoformat(s), time(0), KST)
    return datetime.fromisoformat(s)


def _f(s: str | None) -> float | None:
    s = (s or "").strip()
    return float(s) if s else None


def _hid(*parts) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:10]


@dataclass
class LoadReport:
    """표 6-3, 6-5의 원재료: 해석 단계별 건수와 검토 큐."""
    resolution: Counter = field(default_factory=Counter)
    review_queue: list[dict] = field(default_factory=list)
    extraction: list[dict] = field(default_factory=list)
    violations: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)


class Loader:
    def __init__(self):
        self.r = GraphRecords()
        self.report = LoadReport()
        self.registry = SurrogateRegistry()
        self.aliases: list[Alias] = []
        self.resolver: AliasResolver | None = None
        self._pending_governed: list = []
        self._pending_addresses: list = []
        self._pending_cites: list = []

    # ---- 공통 ----
    def _rebuild_resolver(self):
        # 같은 별칭이 명세 시드와 시스템 마스터에 겹치면 하나만 남긴다 (먼저 온 쪽 — 시드 — 의 근거 유지)
        uniq: dict = {}
        for a in self.aliases:
            uniq.setdefault((a.notation.strip().lower(), a.source_system, a.valid_from, a.target_id), a)
        self.aliases = list(uniq.values())
        self.resolver = AliasResolver(self.aliases)

    def prov(self, source, record_id, recorded_at, method="direct_load", assertion="observed", **kw):
        return dict(source=source, record_id=record_id, method=method, assertion=assertion,
                    recorded_at=recorded_at, **kw)

    def resolve(self, notation, at, *, source_system=None, expect_type=None, stage="alias") -> str | None:
        try:
            a = self.resolver.resolve(notation, at=at, source_system=source_system, expect_type=expect_type)
            self.report.resolution[stage] += 1
            return a.target_id
        except AmbiguousAlias as e:
            self.report.resolution["ambiguous"] += 1
            self.report.review_queue.append({"kind": "alias", "notation": notation, "at": at,
                                             "reason": "ambiguous", "candidates": [c.target_id for c in e.candidates]})
        except KeyError:
            self.report.resolution["unresolved"] += 1
            self.report.review_queue.append({"kind": "alias", "notation": notation, "at": at, "reason": "unresolved"})
        return None

    # ---- 1. 설비 구조 (CMMS 마스터) ----
    def load_cmms_master(self):
        self.aliases += apply_master_mapping(ROOT / "pipeline/mapping/cmms_functional_location.yaml",
                                             self.r, self.registry, MASTER_LOADED_AT)
        # 2019 개편 대조표: 옛 코드는 같은 대리 식별자를 가리킨다 (asserted)
        self.aliases += read_alias_csv(ROOT / "ontology/aliases.seed.csv")
        self.aliases += read_alias_csv(ROOT / "ontology/modules/steel_hot_rolling/aliases.seed.csv")
        self.aliases += read_alias_csv(ROOT / "pipeline/aliases/registry.csv")
        for r in _rows("cmms/reorg_2019_mapping.csv"):
            new = self.registry.lookup(r["NEW_FLOC"])
            self.aliases.append(Alias(r["OLD_FLOC"], "CMMS", new, "FunctionalLocation",
                                      _parse_when(r["OLD_VALID_FROM"]), _parse_when(r["OLD_VALID_TO"], end=True),
                                      r["MAPPED_BY"], "asserted"))
        self._rebuild_resolver()
        for a in self.aliases:
            aid = "AL-" + _hid(a.notation, a.source_system, a.valid_from, a.target_id)
            self.r.merge_node(aid, "Alias", notation=a.notation, source_system=a.source_system,
                              valid_from=a.valid_from, valid_to=a.valid_to, evidence=a.evidence,
                              assertion=a.assertion, alias_type="Vernacular" if a.source_system == "VERNACULAR"
                              else "SystemCode", target_id=a.target_id, recorded_at=MASTER_LOADED_AT)
            self.r.merge_edge("REFERS_TO", aid, a.target_id, recorded_at=MASTER_LOADED_AT)

        # 공급 계통
        for r in _rows("cmms/utility_supply.csv"):
            us = "US-LUB-" + r["UTILITY_ID"].rsplit("-", 1)[-1]
            self.r.merge_node(us, "UtilitySystem", label=r["DESC_KO"],
                              **self.prov("CMMS", r["UTILITY_ID"], MASTER_LOADED_AT))
            self.aliases.append(Alias(r["UTILITY_ID"], "CMMS", us, "UtilitySystem", None, None, "cmms-master", "observed"))
            fl = self.resolve(r["FLOC_ID"], _dt(r["VALID_FROM"]), source_system="CMMS")
            self.r.merge_edge("SUPPLIED_BY", fl, us, valid_from=_dt(r["VALID_FROM"]), valid_to=None,
                              **self.prov("CMMS", r["UTILITY_ID"], MASTER_LOADED_AT))
        self._rebuild_resolver()

    # ---- 2. 부품 설치와 작업 (CMMS 이력) ----
    def load_cmms_history(self):
        installs = _rows("cmms/equipment_install.csv")
        for r in installs:
            pid = f"PT-{r['MANUFACTURER']}-{r['EQUNR']}"
            rec = _dt(r["RECORDED_AT"])
            self.r.merge_node(pid, "Part", manufacturer=r["MANUFACTURER"], serial_no=r["EQUNR"],
                              part_class=r["PART_CLASS"], **self.prov("CMMS", r["EQUNR"], rec))
            at = _dt(r["INSTALLED_AT"])
            fl = self.resolve(r["FLOC_ID"], at, source_system="CMMS", expect_type="FunctionalLocation")
            if fl is None:
                continue
            self.r.merge_edge("INSTALLED_IN", pid, fl, key=(at,), valid_from=at, valid_to=_dt(r["REMOVED_AT"]),
                              created_by=r["WO_ID"], **self.prov("CMMS", f"{r['EQUNR']}@{r['INSTALLED_AT']}", rec))
        for r in _rows("cmms/work_orders.csv"):
            start, rec = _dt(r["STARTED_AT"]), _dt(r["RECORDED_AT"])
            wid = r["WO_ID"]
            self.r.merge_node(wid, "WorkExecution", work_type=r["WORK_TYPE"], started_at=start,
                              ended_at=_dt(r["ENDED_AT"]), conclusion_code=r["CONCLUSION"] or None,
                              chock_torque=_f(r["CHOCK_TORQUE"]), performer_team=r["PERFORMER"] or None,
                              observation=r["OBSERVATION"] or None, **self.prov("CMMS", wid, rec))
            if r["FLOC_ID"]:
                subj = self.resolve(r["FLOC_ID"], start, source_system="CMMS")
            else:
                subj = self.resolve(r["UTILITY_ID"], start, source_system="CMMS", expect_type="UtilitySystem")
            if subj:
                self.r.merge_edge("SUBJECT", wid, subj, **self.prov("CMMS", wid, rec))
            for role, col in (("PART_IN", "PART_IN"), ("PART_OUT", "PART_OUT")):
                if r[col]:
                    if r[col] not in self.r.nodes:
                        mfr, serial = r[col].split("-")[1], r[col].split("-")[2]
                        self.r.merge_node(r[col], "Part", manufacturer=mfr, serial_no=serial,
                                          **self.prov("CMMS", r[col], rec))
                    self.r.merge_edge(role, wid, r[col], **self.prov("CMMS", wid, rec))
            if r["PROC_DOC"]:
                self._pending_governed.append((wid, r["PROC_DOC"], rec))
            if r["ADDRESSES"]:
                self._pending_addresses.append((wid, r["ADDRESSES"], rec))

    # ---- 3. 제어시스템 ----
    def load_plc(self):
        cu_ctrl = {}
        for r in _rows("plc/control_units.csv"):
            cu = f"CU-{r['PLC']}-{r['UNIT']}"
            vf = _dt(r["VALID_FROM"])
            self.r.merge_node(cu, "ControlUnit", code=r["CU_CODE"], **self.prov("PLC", r["CU_CODE"], MASTER_LOADED_AT))
            self.aliases.append(Alias(r["CU_CODE"], "PLC", cu, "ControlUnit", vf, None, "plc-export-2019", "observed"))
            fl = self.resolve(r["CONTROLS_FLOC"], vf, source_system="CMMS")
            self.r.merge_edge("CONTROLS", cu, fl, valid_from=vf, valid_to=None,
                              **self.prov("PLC", r["CU_CODE"], MASTER_LOADED_AT, method="rule",
                                          rule_id="plc_controls_map.v1", assertion="inferred"))
            cu_ctrl[cu] = fl
        self._rebuild_resolver()
        for r in _rows("plc/events.csv"):
            ts, rec = _dt(r["TS"]), _dt(r["LOGGED_AT"])
            cu = self.resolve(r["CU_CODE"], ts, source_system="PLC", expect_type="ControlUnit")
            eid = "CC-" + r["EVENT_ID"].removeprefix("PLC-")
            self.r.merge_node(eid, "ConfigChange", work_type=r["EVENT_TYPE"], started_at=ts, note=r["NOTE"] or None,
                              **self.prov("PLC", r["EVENT_ID"], rec))
            # 제어 단위의 사건을 그 단위가 제어하는 자리의 사건으로 건다 (규칙)
            self.r.merge_edge("SUBJECT", eid, cu_ctrl[cu], **self.prov("PLC", r["EVENT_ID"], rec, method="rule",
                                                                       rule_id="plc_event_subject.v1",
                                                                       assertion="inferred"))
            self.r.merge_edge("SUBJECT_UNIT", eid, cu, **self.prov("PLC", r["EVENT_ID"], rec))

    # ---- 4. 시계열 시스템 ----
    def load_historian(self):
        stands, children = {}, {}
        for n in self.r.nodes.values():
            if n.label == "FunctionalLocation" and n.get("profile") == "finishing_stand":
                no = int(n.get("label")[0])
                stands[no] = n.id
        for e in self.r.edges:
            if e.type == "CONTAINS" and e.src in stands.values():
                side = "DS" if e.dst.endswith("-DS") else "OS" if e.dst.endswith("-OS") else None
                if side:
                    children[(e.src, side)] = e.dst
        idx = FlocIndex(stands, children)
        decisions = {r["item_key"]: r for r in csv.DictReader((ROOT / "pipeline/review/decisions.csv").open(encoding="utf-8"))}
        self.tag_channel = {}
        for r in _rows("historian/tags.csv"):
            ch = f"CH-HIST-{r['TAG']}"
            sn = f"SN-{r['SENSOR_KIND']}-{r['SENSOR_SERIAL']}"
            vf = _dt(r["INSTALLED_AT"])
            self.tag_channel[r["TAG"]] = ch
            self.r.merge_node(ch, "Channel", store="historian", tag=r["TAG"], unit=r["UNIT"],
                              description=r["DESCRIPTION"], **self.prov("HISTORIAN", r["TAG"], MASTER_LOADED_AT))
            self.aliases.append(Alias(r["TAG"], "HISTORIAN", ch, "Channel", vf, None, "tag-map", "observed"))
            self.r.merge_node(sn, "Sensor", kind=r["SENSOR_KIND"], serial_no=r["SENSOR_SERIAL"],
                              **self.prov("HISTORIAN", r["SENSOR_SERIAL"], MASTER_LOADED_AT))
            self.r.merge_edge("WRITES_TO", sn, ch, valid_from=vf, valid_to=None,
                              **self.prov("HISTORIAN", r["TAG"], MASTER_LOADED_AT))
            if r["MOUNTED_FLOC"]:
                fl = self.resolve(r["MOUNTED_FLOC"], max(vf, _dt("2019-04-01")), source_system="CMMS")
                if fl:
                    self.r.merge_edge("MOUNTED_AT", sn, fl, valid_from=vf, valid_to=None,
                                      **self.prov("HISTORIAN", r["TAG"], MASTER_LOADED_AT))
            p = propose_observes(r["TAG"], idx)
            if p:
                self.report.resolution["rule"] += 1
                self.r.merge_edge("OBSERVES", sn, p.to_id, valid_from=vf, valid_to=None, **p.qualifiers,
                                  **self.prov("HISTORIAN", r["TAG"], MASTER_LOADED_AT, method=p.method,
                                              rule_id=p.rule_id, assertion=p.assertion))
            elif r["TAG"] in decisions:
                d = decisions[r["TAG"]]
                self.report.resolution["review"] += 1
                self.r.merge_edge("OBSERVES", sn, d["target_id"], valid_from=vf, valid_to=None,
                                  observed_property="vibration_velocity",
                                  **self.prov("HISTORIAN", r["TAG"], _dt(d["decided_at"]), method="review",
                                              assertion="asserted", decided_by=d["decided_by"]))
            elif r["MOUNTED_FLOC"]:
                self.report.resolution["unresolved"] += 1
                self.report.review_queue.append({"kind": "observes", "notation": r["TAG"], "reason": "no_rule"})
        for r in _rows("historian/calibration.csv"):
            sn = next((n.id for n in self.r.nodes.values() if n.label == "Sensor"
                       and n.get("serial_no") == r["SENSOR_SERIAL"]), None)
            if not sn:
                continue
            cid = f"CAL-{r['SENSOR_SERIAL']}-{r['CAL_DATE']}"
            self.r.merge_node(cid, "Calibration", started_at=_dt(r["CAL_DATE"]), result=r["RESULT"],
                              next_due=r["NEXT_DUE"], **self.prov("HISTORIAN", cid, _dt(r["CAL_DATE"])))
            self.r.merge_edge("SUBJECT", cid, sn, **self.prov("HISTORIAN", cid, _dt(r["CAL_DATE"])))
        self._rebuild_resolver()
        # 이상 구간: 채널 → 센서 → 관측 대상 (그 시각에 유효한 OBSERVES)
        sensor_of = {e.dst: e.src for e in self.r.edges if e.type == "WRITES_TO"}
        observes = defaultdict(list)
        for e in self.r.edges:
            if e.type == "OBSERVES":
                observes[e.src].append(e)
        for r in _rows("historian/anomalies.csv"):
            ch = self.tag_channel[r["TAG"]]
            onset, rec = _dt(r["ONSET_EST"]), _dt(r["RECORDED_AT"])
            subj = [e.dst for e in observes[sensor_of[ch]]
                    if e.get("valid_from") <= onset and (e.get("valid_to") is None or e.get("valid_to") > onset)]
            aid = r["ANOMALY_ID"]
            self.r.merge_node(aid, "AnomalyInterval", onset_estimated=onset, onset_method=r["ONSET_METHOD"],
                              first_observed=_dt(r["FIRST_OBS"]), first_observed_value=_f(r["FIRST_OBS_VALUE"]),
                              ended_at=_dt(r["ENDED_AT"]), similarity_key=r["SIMILARITY_KEY"],
                              **self.prov("HISTORIAN", aid, rec, method="model", assertion="estimated"))
            self.r.merge_edge("DETECTED_ON", aid, ch, **self.prov("HISTORIAN", aid, rec))
            for s in subj:
                self.r.merge_edge("SUBJECT", aid, s, **self.prov("HISTORIAN", aid, rec, method="rule",
                                                                 rule_id="anomaly_subject_via_observes.v1",
                                                                 assertion="inferred"))
            if not subj:
                self.report.warnings.append({"anomaly": aid, "reason": "no_observed_target"})

    # ---- 5. 생산관리·품질 ----
    def load_mes_qms(self):
        for r in _rows("mes/unit_master.csv"):
            pu = {"FM": "PU-FM-0", "RM": "PU-RM-0", "HF": "PU-HFL-0"}[r["UNIT_CD"][:2]] + r["UNIT_CD"][-1]
            self.r.merge_node(pu, "ProcessUnit", line=r["LINE"], code=r["UNIT_CD"],
                              **self.prov("MES", r["UNIT_CD"], MASTER_LOADED_AT))
            self.aliases.append(Alias(r["UNIT_CD"], "MES", pu, "ProcessUnit", None, None, "mes-master", "observed"))
            if r["FLOC_ID"]:
                vf = _dt(r["VALID_FROM"])
                fl = self.resolve(r["FLOC_ID"], vf, source_system="CMMS")
                self.r.merge_edge("LOCATED_AT", pu, fl, key=(vf,), valid_from=vf, valid_to=_dt(r["VALID_TO"]),
                                  **self.prov("MES", r["UNIT_CD"], MASTER_LOADED_AT))
        self._rebuild_resolver()
        for r in _rows("mes/coils.csv"):
            produced = _dt(r["PRODUCED_AT"])
            self.r.merge_node(r["COIL_NO"], ("Coil", "MaterialUnit"), grade=r["GRADE"], thickness_mm=_f(r["THK_MM"]),
                              width_mm=_f(r["WIDTH_MM"]), produced_at=produced,
                              **self.prov("MES", r["COIL_NO"], produced))
        unit_cache = {}
        for r in _rows("mes/tracking.csv"):
            u = r["UNIT_CD"]
            if u not in unit_cache:
                unit_cache[u] = self.resolve(u, _dt(r["ENTRY_TS"]), source_system="MES", expect_type="ProcessUnit")
            pu = unit_cache[u]
            tid = f"TRV-{pu}-{r['COIL_NO']}"
            rec = _dt(r["RECORDED_AT"])
            self.r.merge_node(tid, "Traversal", started_at=_dt(r["ENTRY_TS"]), ended_at=_dt(r["EXIT_TS"]),
                              time_source=r["TRACK_SRC"], time_uncertainty_sec=_f(r["UNCERT_SEC"]),
                              passes=int(r["PASSES"]),
                              **self.prov("L2" if r["TRACK_KEY"].startswith("L2") else "MES", r["TRACK_KEY"], rec,
                                          method="rule", rule_id="traversal_from_tracking.v1", assertion="inferred"))
            self.r.merge_edge("OCCURRED_AT", tid, pu, recorded_at=rec)
            self.r.merge_edge("SUBJECT", tid, r["COIL_NO"], recorded_at=rec)
        for r in _rows("mes/splits.csv"):
            rec = _dt(r["RECORDED_AT"])
            self.r.merge_edge("DERIVED_FROM", r["CHILD_COIL_NO"], r["PARENT_COIL_NO"], kind=r["KIND"],
                              at=_dt(r["SPLIT_AT"]), **self.prov("MES", r["CHILD_COIL_NO"], rec))
        for r in _rows("mes/orders.csv"):
            self.r.merge_node(r["ORDER_NO"], "Order", customer=r["CUSTOMER"], due_date=date.fromisoformat(r["DUE_DATE"]),
                              **self.prov("MES", r["ORDER_NO"], MASTER_LOADED_AT))
            self.r.merge_edge("ASSIGNED_CUSTOMER", r["ORDER_NO"], r["CUSTOMER"], recorded_at=MASTER_LOADED_AT)
        for r in _rows("mes/assignments.csv"):
            vf, rec = _dt(r["VALID_FROM"]), _dt(r["RECORDED_AT"])
            self.r.merge_edge("ASSIGNED_TO", r["COIL_NO"], r["ORDER_NO"], key=(vf,), valid_from=vf,
                              valid_to=_dt(r["VALID_TO"]), entered_by=r["ENTERED_BY"],
                              **self.prov("MES", f"{r['COIL_NO']}>{r['ORDER_NO']}", rec))
        for r in _rows("mes/holds.csv"):
            rec = _dt(r["RECORDED_AT"])
            self.r.merge_node(r["HOLD_ID"], "QualityHold", started_at=_dt(r["STARTED_AT"]), ended_at=_dt(r["ENDED_AT"]),
                              reason=r["REASON"], held_by=r["HELD_BY"], **self.prov("MES", r["HOLD_ID"], rec))
            self.r.merge_edge("SUBJECT", r["HOLD_ID"], r["COIL_NO"], recorded_at=rec)
        for r in _rows("qms/verdicts.csv"):
            rec = _dt(r["RECORDED_AT"])
            self.r.merge_node(r["VERDICT_ID"], "QualityVerdict", defect=r["DEFECT"], judged_at=_dt(r["JUDGED_AT"]),
                              **self.prov("QMS", r["VERDICT_ID"], rec))
            self.r.merge_edge("SUBJECT", r["VERDICT_ID"], r["COIL_NO"], recorded_at=rec)

    # ---- 6. 조직 ----
    def load_org(self):
        for r in _rows("org/systems.csv"):
            self.r.merge_node(r["SYSTEM_ID"], "InformationSystem", name=r["NAME"], recorded_at=MASTER_LOADED_AT)
        for r in _rows("org/organizations.csv"):
            self.r.merge_node(r["ORG_ID"], "Organization", name=r["NAME"], org_kind=r["KIND"], recorded_at=MASTER_LOADED_AT)
        for r in _rows("org/role_assignments.csv"):
            self.r.merge_node(r["PERSON_ID"], "Person", display_name=r["NAME"], kind=r["KIND"],
                              unit_scope=r["UNIT_SCOPE"], assigned_customer=r["ASSIGNED_CUSTOMER"] or None,
                              contract=r["CONTRACT"] or None, recorded_at=MASTER_LOADED_AT)
            role = f"ROLE-{r['ROLE']}"
            self.r.merge_node(role, "Role", name=r["ROLE"], recorded_at=MASTER_LOADED_AT)
            ou = "OU-" + _hid(r["ORG_UNIT"])
            self.r.merge_node(ou, "OrgUnit", name=r["ORG_UNIT"], recorded_at=MASTER_LOADED_AT)
            vf = _dt(r["VALID_FROM"])
            self.r.merge_edge("HOLDS_ROLE", r["PERSON_ID"], role, key=(vf,), valid_from=vf, valid_to=_dt(r["VALID_TO"]),
                              recorded_at=_dt(r["RECORDED_AT"]), source="HR")
            self.r.merge_edge("IN_UNIT", role, ou, recorded_at=MASTER_LOADED_AT)

    # ---- 7. 문서 ----
    def load_docs(self):
        rows = [json.loads(l) for l in (SRC / "dms/documents.jsonl").read_text(encoding="utf-8").splitlines()]
        clause_ids = {}
        for d in rows:
            self.r.merge_node(d["id"], "Document", doc_type=d["doc_type"], title=d["title"],
                              authority_level=d["authority_level"], owner_role=d["owner_role"],
                              counterparty=d.get("counterparty"), recorded_at=MASTER_LOADED_AT)
            if d.get("counterparty"):
                self.r.merge_edge("WITH", d["id"], d["counterparty"], recorded_at=MASTER_LOADED_AT)
            prev = None
            for v in d["versions"]:
                vid = v["id"]
                rec = _dt(v["recorded_at"])
                self.r.merge_node(vid, "DocumentVersion", status=v["status"], approved_at=_dt(v["approved_at"]),
                                  effective_from=_dt(v["effective_from"]), effective_to=_dt(v["effective_to"]),
                                  grace_until=_dt(v["grace_until"]), doc_type=d["doc_type"], doc_id=d["id"],
                                  counterparty=d.get("counterparty"), title=d["title"],
                                  **self.prov("DMS", vid, rec))
                self.r.merge_edge("HAS_VERSION", d["id"], vid, recorded_at=rec)
                seq = 0
                for c in v["clauses"]:
                    seq += 1
                    cid = f"{vid}-{c['number'].replace(' ', '')}"
                    clause_ids[f"{vid}/{c['number']}"] = cid
                    self.r.merge_node(cid, "Clause", number=c["number"], title=c["title"], text=c["text"],
                                      clause_kind=c["clause_kind"], topic=c.get("topic"), doc_id=d["id"],
                                      version_id=vid, recorded_at=rec)
                    self.r.merge_edge("HAS_CLAUSE", vid, cid, seq=seq, recorded_at=rec)
                    ch = f"CK-{cid}"
                    self.r.merge_node(ch, "Chunk", text=f"{d['title']} {c['number']} {c['title']}: {c['text']}",
                                      section=c["number"], doc_id=d["id"], version_id=vid, recorded_at=rec)
                    self.r.merge_edge("HAS_CHUNK", vid, ch, seq=seq, recorded_at=rec)
                    self.r.merge_edge("PART_OF_CLAUSE", ch, cid, recorded_at=rec)
                    for tgt in c["applies_to"]:
                        if tgt.startswith("SYS-"):
                            tid = tgt
                        else:
                            tid = self.resolve(tgt, _dt(v["effective_from"]), source_system="CMMS")
                        if tid:
                            self.r.merge_edge("APPLIES_TO", cid, tid, method="direct_load", assertion="observed",
                                              recorded_at=rec)
                    if c["binds"]:
                        ob = f"OB-{cid}"
                        self.r.merge_node(ob, "Obligation", modality=c["modality"], recorded_at=rec)
                        self.r.merge_edge("IMPOSES", cid, ob, recorded_at=rec)
                        for role in c["binds"]:
                            self.r.merge_node(f"ROLE-{role}", "Role", name=role, recorded_at=MASTER_LOADED_AT)
                            self.r.merge_edge("BINDS", ob, f"ROLE-{role}", recorded_at=rec)
                    for cite in c["cites"]:
                        self._pending_cites.append((cid, cite, rec))
                    # 조항 짝 맞추기 (13.7): 이전 판본의 같은 번호 조항
                    if prev is not None:
                        old = next((x for x in prev["clauses"] if x["number"] == c["number"]), None)
                        if old is None:
                            tomb = f"{prev['id']}-{c['number'].replace(' ', '')}"
                            self.r.merge_node(tomb, "Clause", number=c["number"], placeholder=True,
                                              version_id=prev["id"], recorded_at=rec)
                            self.r.merge_edge("REVISES", cid, tomb, change="added", recorded_at=rec)
                        else:
                            change = "unchanged" if (old["text"] == c["text"] and old["applies_to"] == c["applies_to"]) \
                                else "modified"
                            self.r.merge_edge("REVISES", cid, f"{prev['id']}-{old['number'].replace(' ', '')}",
                                              change=change, recorded_at=rec)
                if prev is not None:
                    for old in prev["clauses"]:
                        if not any(x["number"] == old["number"] for x in v["clauses"]):
                            tomb = f"{vid}-{old['number'].replace(' ', '')}"
                            self.r.merge_node(tomb, "Clause", number=old["number"], placeholder=True,
                                              version_id=vid, recorded_at=rec)
                            self.r.merge_edge("HAS_CLAUSE", vid, tomb, seq=999, recorded_at=rec)
                            self.r.merge_edge("REVISES", tomb, f"{prev['id']}-{old['number'].replace(' ', '')}",
                                              change="removed", recorded_at=rec)
                for i, text in enumerate(v["chunks"]):
                    ch = f"CK-{vid}-{i + 1:02d}"
                    self.r.merge_node(ch, "Chunk", text=text, section=str(i + 1), doc_id=d["id"], version_id=vid,
                                      recorded_at=rec)
                    self.r.merge_edge("HAS_CHUNK", vid, ch, seq=i + 1, recorded_at=rec)
                prev = v
        for cid, cite, rec in self._pending_cites:
            tgt = clause_ids.get(cite)
            if tgt:
                self.r.merge_edge("CITES", cid, tgt, recorded_at=rec)
        # 작업 → 판본 (MP-HSM-014 r5 → MP-HSM-014-r5)
        for wid, doc, rec in self._pending_governed:
            vid = doc.replace(" ", "-")
            if vid in self.r.nodes:
                self.r.merge_edge("GOVERNED_BY", wid, vid, recorded_at=rec)
            else:
                self.report.warnings.append({"work": wid, "reason": "unknown_document_version", "value": doc})

    # ---- 8. 정비보고서 (자유 텍스트) ----
    def load_reports(self):
        # 후보마다 최근 사건 시각 (유사도의 시간 성분): 그 자리를 주체로 한 이상·작업
        times = defaultdict(list)
        for e in self.r.edges:
            if e.type == "SUBJECT" and e.src in self.r.nodes:
                n = self.r.nodes[e.src]
                if n.label in ("AnomalyInterval", "WorkExecution"):
                    times[e.dst].append(n.get("onset_estimated") or n.get("started_at"))
        fl_cands = [rm.Candidate(n.id, n.get("label") or "", times.get(n.id, [])) for n in self.r.nodes.values()
                    if n.label == "FunctionalLocation"]
        for p in sorted((SRC / "dms/reports").glob("*.txt")):
            text = p.read_text(encoding="utf-8")
            x = rule_extract(text)
            rid, rec = x.report_id.value, x.recorded_at.value
            vid = f"{rid}-v1"
            self.r.merge_node(rid, "Document", doc_type="report", title=f"정비보고서 {rid}", authority_level=4,
                              owner_role="reliability_engineer", recorded_at=rec)
            self.r.merge_node(vid, "DocumentVersion", status="effective", approved_at=rec, effective_from=rec,
                              effective_to=None, doc_type="report", doc_id=rid, title=f"정비보고서 {rid}",
                              **self.prov("DMS", rid, rec))
            self.r.merge_edge("HAS_VERSION", rid, vid, recorded_at=rec)
            ch = f"CK-{vid}-01"
            self.r.merge_node(ch, "Chunk", text=text, section="1", doc_id=rid, version_id=vid, recorded_at=rec)
            self.r.merge_edge("HAS_CHUNK", vid, ch, seq=1, recorded_at=rec)
            wid = x.work_order_id.value
            report_at = datetime.combine(rec.date(), time(0), KST)
            # 대상 표기: 1) 별칭표 2) 유사도(작업지시 주체 + 표기)
            mention = x.subject_mention.value
            target, method, conf = None, None, None
            try:
                a = self.resolver.resolve(mention, at=report_at, expect_type="FunctionalLocation")
                target, method, conf = a.target_id, "alias", 1.0
                self.report.resolution["alias"] += 1
                assertion = a.assertion
            except (KeyError, AmbiguousAlias):
                subj = next((e.dst for e in self.r.edges if e.type == "SUBJECT" and e.src == wid), None)
                best = rm.best(mention, rm.MentionContext(subj, rec),
                               [rm.Candidate(c.id, c.label, [t for t in c.recent_event_times if t and t <= rec])
                                for c in fl_cands])
                if best and best[1].total >= rm.ACCEPT:
                    target, method, conf = best[0].id, "similarity", round(best[1].total, 3)
                    self.report.resolution["similarity"] += 1
                    assertion = "inferred"
                else:
                    self.report.resolution["unresolved"] += 1
                    self.report.review_queue.append({"kind": "report_subject", "notation": mention, "report": rid})
            if target:
                self.r.merge_edge("MENTIONS", ch, target, method=method, rule_id="report_subject.v1",
                                  confidence=conf, assertion=assertion, recorded_at=rec,
                                  evidence_span=list(x.subject_mention.evidence_span or ()))
            if wid in self.r.nodes:
                self.r.merge_edge("MENTIONS", ch, wid, method="alias", assertion="observed", recorded_at=rec)
                self.r.merge_edge("DOCUMENTED_IN", wid, vid, recorded_at=rec)
            for ev in x.part_in_serials + x.part_out_serials:
                if ev.value in self.r.nodes:
                    self.r.merge_edge("MENTIONS", ch, ev.value, method="alias", assertion="observed", recorded_at=rec)
            # 결과 기록 (12.13): 보고서 결론이 '해소/유효'면 그 보고서가 다룬 작업마다 Outcome
            works = [wid] + [w for w in (self.r.nodes.keys()) if w.startswith("WE-") and w in text and w != wid]
            if x.outcome_effective.value:
                for w in works:
                    if w not in self.r.nodes:
                        continue
                    oid = f"OC-{w}"
                    self.r.merge_node(oid, "Outcome", result="effective", effective=True,
                                      conclusion_code=self.r.nodes[w].get("conclusion_code"),
                                      observed_from=self.r.nodes[w].get("ended_at"), observed_to=rec,
                                      **self.prov("DMS", rid, rec, method="report_conclusion", assertion="asserted"))
                    self.r.merge_edge("RESULTED_IN", w, oid, recorded_at=rec)
                    self.r.merge_edge("OF", oid, w, recorded_at=rec)
            self.report.extraction.append({
                "report": rid, "subject": mention, "resolved_to": target, "method": method,
                "work_order": wid, "codes": [c.value for c in x.conclusion_codes],
                "fields_with_span": sum(1 for f in (x.report_id, x.recorded_at, x.work_order_id, x.subject_mention,
                                                    x.governed_by_doc, x.observation) if f.evidence_span)})

    def link_addresses(self):
        for wid, aid, rec in self._pending_addresses:
            if aid in self.r.nodes:
                self.r.merge_edge("ADDRESSES", wid, aid, recorded_at=rec)

    def run(self) -> GraphRecords:
        self.load_cmms_master()
        self.load_cmms_history()
        self.load_plc()
        self.load_historian()
        self.load_mes_qms()
        self.load_org()
        self.load_docs()
        self.load_reports()
        self.link_addresses()
        v, w = enforce_on_load(self.r)
        self.report.violations += v
        self.report.warnings += w
        return self.r


_CACHE: tuple | None = None


def build(cache: bool = True) -> tuple[GraphRecords, LoadReport]:
    """원천 전체를 적재 기록으로. 테스트는 같은 결과를 여러 번 쓰므로 한 번만 만든다."""
    global _CACHE
    if cache and _CACHE is not None:
        return _CACHE
    ld = Loader()
    recs = ld.run()
    # 문서 청크의 언급 관계 (9.4): 6.7의 해석을 청크 단위로 다시 돈다
    from graphrag.mentions import build_mentions
    build_mentions(recs, ld.resolver, ld.report)
    # 접근 범위 (13.9): 적재 시 계산해 노드에 붙인다
    from access.scope import apply_scopes
    apply_scopes(recs)
    global _RESOLVER
    _RESOLVER = ld.resolver
    _CACHE = (recs, ld.report)
    return _CACHE


def build_resolver() -> AliasResolver:
    """적재 후의 별칭 해석기 (진입점 확정과 오프라인 클라이언트가 쓴다)."""
    build()
    return _RESOLVER


_RESOLVER: AliasResolver | None = None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neo4j", action="store_true", help="NEO4J_URI의 그래프 DB에 적재")
    ap.add_argument("--clear", action="store_true", help="적재 전에 그래프를 비운다")
    a = ap.parse_args()
    recs, rep = build(cache=False)
    for k, v in recs.stats().items():
        print(f"{k:<28}{v:>7}")
    print("resolution:", dict(rep.resolution))
    print("review queue:", len(rep.review_queue), " violations:", len(rep.violations))
    if a.neo4j:
        from graph import neo4j_backend as nb
        drv = nb.connect()
        if a.clear:
            nb.clear(drv)
        nb.load(recs, drv)
        print("loaded into neo4j")


if __name__ == "__main__":
    main()
