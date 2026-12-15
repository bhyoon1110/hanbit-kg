"""한빛메탈 여섯 시스템의 합성 원천 생성기 (책 6장, 부록 C-3).

    python -m data.generate            # data/sources/ 아래에 다시 만든다

생성기가 만드는 것은 그래프가 아니라 **원천**이다. 각 시스템은 자기 식별자와 자기 어휘로 기록한다.
그래프는 pipeline/이 이 원천을 읽어 만든다. 그래서 생성기에는 FL-01HQZ3 같은 대리 식별자가
거의 나오지 않는다(예외는 pipeline/ids/ 의 대리 식별자 대장 시드 하나).

모든 값은 고정 시드에서 결정적으로 나온다. 같은 명령은 언제나 같은 파일을 만든다.
여기의 수치 하나하나가 회귀 테스트의 기대값이다(data/truth.yaml).
"""
from __future__ import annotations

import csv
import json
import math
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "sources"
KST = timezone(timedelta(hours=9))
RNG = random.Random(20260309)


def T(s: str) -> datetime:
    """'2026-03-09 06:41' 또는 '2026-03-09 06:41:30' → KST aware datetime"""
    fmt = "%Y-%m-%d %H:%M:%S" if s.count(":") == 2 else "%Y-%m-%d %H:%M"
    return datetime.strptime(s, fmt).replace(tzinfo=KST)


def iso(d: datetime | date | None) -> str:
    if d is None:
        return ""
    if isinstance(d, datetime):
        return d.isoformat(timespec="seconds") if d.microsecond == 0 else d.isoformat()
    return d.isoformat()


def write_csv(rel: str, rows: list[dict], fields: list[str] | None = None) -> None:
    p = SRC / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or (list(rows[0].keys()) if rows else [])
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: iso(v) if isinstance(v, (datetime, date)) else ("" if v is None else v)
                        for k, v in r.items()})


def write_jsonl(rel: str, rows: list[dict]) -> None:
    p = SRC / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=iso) + "\n")


def write_text(rel: str, text: str) -> None:
    p = SRC / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.strip() + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 설비 구조 (CMMS)
# ---------------------------------------------------------------------------
# 사상 스탠드 F1~F7, 조압연기 R1·R2. 각 스탠드에 구동측(DS)·조작측(OS) 하위 자리, R1에는 에저(ED).
FINISHING = {n: f"EQ-FT-20{n}" for n in range(1, 8)}
ROUGHING = {n: f"EQ-RT-10{n}" for n in range(1, 3)}
# 대리 식별자 대장 시드: 한 번 부여한 식별자는 바뀌지 않는다 (6.5). 새 기능위치는 파이프라인이 부여한다.
FL_IDS = {
    "EQ-HSM-000": "FL-00HSM1", "EQ-FM-000": "FL-00FMG1", "EQ-RM-000": "FL-00RMG1",
    "EQ-FT-201": "FL-01HQW8", "EQ-FT-202": "FL-01HQX2", "EQ-FT-203": "FL-01HQX9",
    "EQ-FT-204": "FL-01HQY4", "EQ-FT-205": "FL-01HQYB", "EQ-FT-206": "FL-01HQZ3",
    "EQ-FT-207": "FL-01HQZC", "EQ-RT-101": "FL-02RM01", "EQ-RT-102": "FL-02RM02",
}


def build_cmms():
    floc, registry, reorg = [], [], []
    since = date(2019, 4, 1)

    def add(code, parent, desc, profile=""):
        floc.append({"FLOC_ID": code, "PARENT_FLOC_ID": parent, "FLOC_DESC_KO": desc, "FLOC_STATUS": "A",
                     "VALID_FROM": since, "VALID_TO": "", "PROFILE": profile, "LAST_CHG_DT": T("2025-12-01 02:00")})

    add("EQ-HSM-000", "", "열연공장 압연 라인")
    add("EQ-FM-000", "EQ-HSM-000", "사상 압연기 군")
    add("EQ-RM-000", "EQ-HSM-000", "조압연기 군")
    for n, code in FINISHING.items():
        add(code, "EQ-FM-000", f"{n}번 사상 스탠드", "finishing_stand")
        add(f"{code}-DS", code, f"{n}번 스탠드 구동측 베어링부")
        add(f"{code}-OS", code, f"{n}번 스탠드 조작측 베어링부")
        reorg.append({"OLD_FLOC": f"FT-0{n}-B", "OLD_VALID_FROM": date(2011, 6, 1),
                      "OLD_VALID_TO": date(2019, 3, 31), "NEW_FLOC": code, "MAPPED_BY": "reorg-2019-mapping"})
    for n, code in ROUGHING.items():
        add(code, "EQ-RM-000", f"{n}번 조압연기", "roughing_mill")
        add(f"{code}-DS", code, f"{n}번 조압연기 구동측 베어링부")
        add(f"{code}-OS", code, f"{n}번 조압연기 조작측 베어링부")
    add("EQ-RT-101-ED", "EQ-RT-101", "1번 조압연기 에저")
    for code, fl in FL_IDS.items():
        registry.append({"FLOC_ID": code, "VALID_FROM": since, "FL_ID": fl})
        if code in FINISHING.values() or code in ROUGHING.values():
            for side in ("DS", "OS"):
                registry.append({"FLOC_ID": f"{code}-{side}", "VALID_FROM": since, "FL_ID": f"{fl}-{side}"})
    registry.append({"FLOC_ID": "EQ-RT-101-ED", "VALID_FROM": since, "FL_ID": "FL-02RM01-ED"})
    utility = [{"UTILITY_ID": "LUB-SYS-02", "DESC_KO": "사상 압연기 윤활계통 2호", "FLOC_ID": FINISHING[n],
                "VALID_FROM": since} for n in range(4, 8)]
    utility += [{"UTILITY_ID": "LUB-SYS-01", "DESC_KO": "사상 압연기 윤활계통 1호", "FLOC_ID": FINISHING[n],
                 "VALID_FROM": since} for n in range(1, 4)]
    utility += [{"UTILITY_ID": "LUB-SYS-03", "DESC_KO": "조압연 윤활계통", "FLOC_ID": ROUGHING[n],
                 "VALID_FROM": since} for n in range(1, 3)]
    write_csv("cmms/floc_master.csv", floc)
    write_csv("cmms/reorg_2019_mapping.csv", reorg)
    write_csv("cmms/utility_supply.csv", utility)
    p = ROOT.parent / "pipeline" / "ids" / "fl_registry.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["FLOC_ID", "VALID_FROM", "FL_ID"], lineterminator="\n")
        w.writeheader()
        for r in registry:
            w.writerow({k: iso(v) if isinstance(v, date) else v for k, v in r.items()})


# ---------------------------------------------------------------------------
# 부품 설치 이력과 작업지시 (CMMS)
# ---------------------------------------------------------------------------
installs: list[dict] = []
work_orders: list[dict] = []
_wo_seq: dict[str, int] = {}


def wo_id(day: datetime) -> str:
    k = day.strftime("%Y%m%d")
    _wo_seq[k] = _wo_seq.get(k, 100) + 1
    return f"WE-{k}-{_wo_seq[k]:04d}"


def add_wo(floc, work_type, start, end=None, *, recorded=None, part_in=None, part_out=None, utility=None,
           proc_doc="", conclusion="", chock_torque="", addresses="", performer="정비2반", approver="",
           wid=None, observation=""):
    wid = wid or wo_id(start)
    work_orders.append({
        "WO_ID": wid, "FLOC_ID": floc or "", "UTILITY_ID": utility or "", "WORK_TYPE": work_type,
        "STARTED_AT": start, "ENDED_AT": end or "", "RECORDED_AT": recorded or (end or start) + timedelta(minutes=15),
        "PERFORMER": performer, "APPROVER": approver, "PROC_DOC": proc_doc, "CONCLUSION": conclusion,
        "CHOCK_TORQUE": chock_torque, "PART_IN": part_in or "", "PART_OUT": part_out or "",
        "ADDRESSES": addresses, "OBSERVATION": observation})
    return wid


def install(serial, mfr, part_class, floc, start, end, wid, recorded=None):
    installs.append({"EQUNR": serial, "MANUFACTURER": mfr, "PART_CLASS": part_class, "FLOC_ID": floc,
                     "INSTALLED_AT": start, "REMOVED_AT": end or "", "WO_ID": wid,
                     "RECORDED_AT": recorded or start + timedelta(minutes=30)})


def build_parts_and_work():
    # --- 베어링: 각 스탠드 DS/OS. 기본은 2024년 설치본이 현재까지.
    mfrs = ["SKF", "NSK", "TIM"]
    serial = 4000
    for n, code in list(FINISHING.items()) + [(10 + k, c) for k, c in ROUGHING.items()]:
        for side in ("DS", "OS"):
            floc = f"{code}-{side}"
            if floc in ("EQ-FT-206-DS", "EQ-FT-203-OS", "EQ-RT-101-DS"):
                continue  # 아래에서 사건과 맞춘 이력을 따로 만든다
            serial += 7
            mfr = mfrs[(n + (side == "OS")) % 3]
            t0 = T(f"2024-0{1 + (n % 8)}-1{n % 9} 10:00")
            wid = add_wo(floc, "bearing_replacement", t0, t0 + timedelta(hours=6), part_in=f"PT-{mfr}-{serial}",
                         proc_doc="MP-HSM-021 r3", conclusion="bearing_replaced")
            install(f"{serial}", mfr, "bearing", floc, t0 + timedelta(hours=5), None, wid)

    # --- 6번 스탠드 구동측: 사건의 주인공 PT-SKF-4417 (2026-02-24 13:20, WE-20260224-0117)
    t_old = T("2023-11-07 09:00")
    w_old = add_wo("EQ-FT-206-DS", "bearing_replacement", t_old, t_old + timedelta(hours=7),
                   part_in="PT-SKF-3982", proc_doc="MP-HSM-021 r3", conclusion="bearing_replaced")
    install("3982", "SKF", "bearing", "EQ-FT-206-DS", T("2023-11-07 15:10"), T("2026-02-24 13:20"), w_old)
    add_wo("EQ-FT-206-DS", "bearing_replacement", T("2026-02-24 07:30"), T("2026-02-24 14:05"),
           part_in="PT-SKF-4417", part_out="PT-SKF-3982", proc_doc="MP-HSM-021 r4", conclusion="bearing_replaced",
           wid="WE-20260224-0117", approver="이서윤", recorded=T("2026-02-24 14:40"),
           observation="정기 교체. 하우징 내면 이상 없음.")
    install("4417", "SKF", "bearing", "EQ-FT-206-DS", T("2026-02-24 13:20"), None, "WE-20260224-0117",
            recorded=T("2026-02-24 14:40"))

    # --- 같은 제조사 베어링이 설치 2주 안에 이상 난 다른 두 자리 (10.8 Q-VENDOR-EARLY-ANOMALY)
    #     두 곳 모두 교체 전까지 이상이 지속됐다 (12장 반대 근거)
    for floc, mfr_prev, s_prev, s_new, t_inst, t_repl in [
        ("EQ-FT-203-OS", "NSK", "4106", "4288", T("2025-08-11 14:00"), T("2025-08-27 10:00")),
        ("EQ-RT-101-DS", "TIM", "4122", "4351", T("2025-11-03 11:00"), T("2025-11-21 09:00")),
    ]:
        w0 = add_wo(floc, "bearing_replacement", T("2023-03-02 08:00"), T("2023-03-02 15:00"),
                    part_in=f"PT-{mfr_prev}-{s_prev}", proc_doc="MP-HSM-021 r3", conclusion="bearing_replaced")
        install(s_prev, mfr_prev, "bearing", floc, T("2023-03-02 14:00"), t_inst, w0)
        w1 = add_wo(floc, "bearing_replacement", t_inst - timedelta(hours=5), t_inst + timedelta(hours=1),
                    part_in=f"PT-SKF-{s_new}", part_out=f"PT-{mfr_prev}-{s_prev}", proc_doc="MP-HSM-021 r4",
                    conclusion="bearing_replaced")
        install(s_new, "SKF", "bearing", floc, t_inst, t_repl, w1)
        s_rep = str(int(s_new) + 400)
        w2 = add_wo(floc, "bearing_replacement", t_repl - timedelta(hours=6), t_repl + timedelta(hours=1),
                    part_in=f"PT-NSK-{s_rep}", part_out=f"PT-SKF-{s_new}", proc_doc="MP-HSM-021 r4",
                    conclusion="bearing_replaced", observation="초기 불량 의심. 제조사 회수.")
        install(s_rep, "NSK", "bearing", floc, t_repl, None, w2)

    # --- 작업롤: 스탠드 단위로 설치. 3월 9일 04:55 교체 (점검표 체결 토크 칸 비어 있음)
    add_wo("EQ-FT-206", "roll_change", T("2026-03-08 22:10"), T("2026-03-08 22:52"), part_in="PT-HMR-WR6118",
           part_out="PT-HMR-WR6097", proc_doc="MP-HSM-014 r5", chock_torque="412", wid="WE-20260308-0203")
    install("WR6118", "HMR", "work_roll", "EQ-FT-206", T("2026-03-08 22:52"), T("2026-03-09 04:55"),
            "WE-20260308-0203")
    add_wo("EQ-FT-206", "roll_change", T("2026-03-09 04:20"), T("2026-03-09 04:55"), part_in="PT-HMR-WR6131",
           part_out="PT-HMR-WR6118", proc_doc="MP-HSM-014 r5", chock_torque="", wid="WE-20260309-0102",
           recorded=T("2026-03-09 05:08"), performer="정비2반",
           observation="주말 정비 후 교체. 체결 토크 기록란 공란.")
    install("WR6131", "HMR", "work_roll", "EQ-FT-206", T("2026-03-09 04:55"), T("2026-03-09 13:20"),
            "WE-20260309-0102", recorded=T("2026-03-09 05:08"))
    # 전날 윤활계통 필터 점검 (UtilitySystem이 주체 — CQ-04는 SUPPLIED_BY로 도달)
    add_wo("", "lube_filter_service", T("2026-03-08 10:00"), T("2026-03-08 11:30"), utility="LUB-SYS-02",
           proc_doc="MP-LUB-003 r2", conclusion="filter_cleaned", wid="WE-20260308-0141",
           recorded=T("2026-03-08 12:05"))
    # 72시간 창 밖의 작업 (경계 확인용): 3월 5일 6번 스탠드 그리스 보충
    add_wo("EQ-FT-206-OS", "grease_refill", T("2026-03-05 15:00"), T("2026-03-05 15:40"))

    # --- 11월 9일: 재기동 후 첫 교체 05:10 (16장 두 번째 사건)
    add_wo("EQ-FT-206", "roll_change", T("2026-11-09 04:50"), T("2026-11-09 05:10"), part_in="PT-HMR-WR7022",
           part_out="PT-HMR-WR7009", proc_doc="MP-HSM-014 r5", chock_torque="", wid="WE-20261109-0101",
           recorded=T("2026-11-09 05:18"))

    # --- 오후 정지 때의 정비 두 건 (12.13): 초크 체결 상태 재점검, 윤활 공급 압력 재조정
    add_wo("EQ-FT-206", "assembly_inspection", T("2026-03-09 13:05"), T("2026-03-09 14:10"),
           proc_doc="MP-HSM-014 r5", conclusion="assembly_adjusted", chock_torque="405", wid="WE-20260309-0131",
           addresses="AI-20260309-07", approver="이서윤", recorded=T("2026-03-09 14:30"),
           observation="구동측 초크 체결 토크 편차 확인 후 재체결.")
    add_wo("", "lube_pressure_adjust", T("2026-03-09 13:10"), T("2026-03-09 13:45"), utility="LUB-SYS-02",
           proc_doc="MP-LUB-003 r2", conclusion="lube_adjusted", wid="WE-20260309-0132",
           addresses="AI-20260309-07", approver="이서윤", recorded=T("2026-03-09 14:20"),
           observation="공급 압력 2.6 → 3.1 bar 재조정.")
    add_wo("EQ-FT-206", "roll_change", T("2026-03-09 13:00"), T("2026-03-09 13:20"), part_in="PT-HMR-WR6140",
           part_out="PT-HMR-WR6131", proc_doc="MP-HSM-014 r5", chock_torque="405", wid="WE-20260309-0130",
           recorded=T("2026-03-09 13:40"))
    install("WR6140", "HMR", "work_roll", "EQ-FT-206", T("2026-03-09 13:20"), None, "WE-20260309-0130",
            recorded=T("2026-03-09 13:40"))

    # --- 같은 자리 과거 유사 이상 2건 (5년 안) — 조립 점검으로 해소. 2017년 건은 5년 밖(옛 코드 보고서).
    for aid, t0, wid in [("AI-20220614-03", T("2022-06-14 06:12"), "WE-20220614-0151"),
                         ("AI-20241002-05", T("2024-10-02 05:47"), "WE-20241002-0144"),
                         ("AI-20171120-02", T("2017-11-20 07:30"), "WE-20171120-0122")]:
        # 2019년 개편 전 작업지시는 옛 코드로 남아 있다
        floc = "FT-06-B" if t0.year < 2019 else "EQ-FT-206"
        add_wo(floc, "assembly_inspection", t0 + timedelta(hours=7), t0 + timedelta(hours=8),
               conclusion="assembly_adjusted", addresses=aid, wid=wid, proc_doc="MP-HSM-014 r4",
               observation="초크 재체결 후 진동 정상화.")

    # --- 7월 17일: 3번 스탠드 구동측 베어링 작업지시가 상위 기능위치 '3번 스탠드'에 등록 (14장 장면 B)
    add_wo("EQ-FT-203", "bearing_replacement", T("2026-07-17 08:00"), T("2026-07-17 15:30"),
           part_in="PT-SKF-4502", part_out="PT-NSK-4688", proc_doc="MP-HSM-021 r4", conclusion="bearing_replaced",
           wid="WE-20260717-0121", observation="3번 스탠드 구동측 베어링 교체.")
    # 설치 이력도 상위 자리에 붙은 채로 들어왔다 — 자리 이력 조회만 비게 된다
    install("4502", "SKF", "bearing", "EQ-FT-203", T("2026-07-17 15:00"), None, "WE-20260717-0121")

    # --- 다른 스탠드 과거 이상과 결론 코드 (일부는 의도적으로 틀리게 — 14장 데이터 품질)
    past = [("EQ-FT-204-DS", "AI-20250412-02", T("2025-04-12 03:20"), "assembly_adjusted", "bearing_replaced"),
            ("EQ-FT-205-OS", "AI-20250901-04", T("2025-09-01 11:05"), "lube_adjusted", "lube_adjusted"),
            ("EQ-FT-207-DS", "AI-20251118-01", T("2025-11-18 22:40"), "assembly_adjusted", "assembly_adjusted"),
            ("EQ-FT-202-DS", "AI-20260115-03", T("2026-01-15 14:10"), "lube_adjusted", "assembly_adjusted")]
    wrong = []
    for floc, aid, t0, recorded_code, true_code in past:
        add_wo(floc.rsplit("-", 1)[0], "assembly_inspection" if "assembly" in recorded_code else "lube_pressure_adjust",
               t0 + timedelta(hours=3), t0 + timedelta(hours=4), conclusion=recorded_code, addresses=aid)
        if recorded_code != true_code:
            wrong.append({"anomaly": aid, "recorded": recorded_code, "true": true_code})

    write_csv("cmms/equipment_install.csv", installs)
    write_csv("cmms/work_orders.csv", work_orders)
    return past, wrong


# ---------------------------------------------------------------------------
# 제어시스템 (PLC)
# ---------------------------------------------------------------------------
def build_plc():
    units = [{"CU_CODE": f"STAND_0{n}", "PLC": "PLC3", "UNIT": f"0{n}", "CONTROLS_FLOC": code,
              "VALID_FROM": date(2019, 4, 1)} for n, code in FINISHING.items()]
    units += [{"CU_CODE": f"RM_0{n}", "PLC": "PLC1", "UNIT": f"0{n}", "CONTROLS_FLOC": code,
               "VALID_FROM": date(2019, 4, 1)} for n, code in ROUGHING.items()]
    events = [
        {"EVENT_ID": "PLC-20260309-0007", "CU_CODE": "STAND_06", "EVENT_TYPE": "line_restart",
         "TS": T("2026-03-09 05:20"), "LOGGED_AT": T("2026-03-09 05:20:04"), "NOTE": "주말 정비 후 재기동"},
        {"EVENT_ID": "PLC-20260309-0031", "CU_CODE": "STAND_06", "EVENT_TYPE": "speed_reduce",
         "TS": T("2026-03-09 07:12"), "LOGGED_AT": T("2026-03-09 07:12:02"), "NOTE": "운전반장 판단 감속 5%"},
        {"EVENT_ID": "PLC-20260305-0012", "CU_CODE": "STAND_06", "EVENT_TYPE": "line_restart",
         "TS": T("2026-03-05 16:20"), "LOGGED_AT": T("2026-03-05 16:20:03"), "NOTE": ""},
        # 11월 9일 두 번째 사건
        {"EVENT_ID": "PLC-20261109-0004", "CU_CODE": "STAND_06", "EVENT_TYPE": "line_restart",
         "TS": T("2026-11-09 04:40"), "LOGGED_AT": T("2026-11-09 04:40:03"), "NOTE": "정기 수리 후 재기동"},
    ]
    write_csv("plc/control_units.csv", units)
    write_csv("plc/events.csv", events)


# ---------------------------------------------------------------------------
# 시계열 시스템 (HISTORIAN)
# ---------------------------------------------------------------------------
def build_historian():
    tags, cal = [], []
    sn = 11860
    for n, code in FINISHING.items():
        for side in ("DS", "OS"):
            for meas, kind, unit in (("VIB", "ACC", "mm/s"), ("TMP", "RTD", "degC"), ("LOAD", "LDC", "kN")):
                sn += 1
                serial = 11872 if (n == 6 and side == "DS" and meas == "VIB") else sn
                tags.append({"TAG": f"L2_R{n}_{side}_{meas}", "UNIT": unit, "DESCRIPTION": f"F{n} {side} {meas}",
                             "SENSOR_SERIAL": serial, "SENSOR_KIND": kind, "MOUNTED_FLOC": f"{code}-{side}",
                             "INSTALLED_AT": date(2011, 6, 1)})
    for n, code in ROUGHING.items():
        for side in ("DS", "OS"):
            sn += 1
            # 조압연 태그는 사상 규칙과 형식이 달라 규칙 해석에 걸리지 않는다 → 검토 큐 (6.7)
            tags.append({"TAG": f"L2RM_R{n}_{side}_VIB", "UNIT": "mm/s", "DESCRIPTION": f"R{n} {side} VIB",
                         "SENSOR_SERIAL": sn, "SENSOR_KIND": "ACC", "MOUNTED_FLOC": f"{code}-{side}",
                         "INSTALLED_AT": date(2019, 4, 1)})
    tags.append({"TAG": "LUB_SYS02_PRES", "UNIT": "bar", "DESCRIPTION": "윤활계통 2호 공급 압력",
                 "SENSOR_SERIAL": 20410, "SENSOR_KIND": "PRS", "MOUNTED_FLOC": "", "INSTALLED_AT": date(2019, 4, 1)})
    for t in tags:
        cal.append({"SENSOR_SERIAL": t["SENSOR_SERIAL"], "CAL_DATE": date(2025, 9, 3), "RESULT": "pass",
                    "NEXT_DUE": date(2026, 9, 3)})
    cal.append({"SENSOR_SERIAL": 11872, "CAL_DATE": date(2026, 1, 20), "RESULT": "pass", "NEXT_DUE": date(2027, 1, 20)})
    write_csv("historian/tags.csv", tags)
    write_csv("historian/calibration.csv", cal)

    # 3월 9일 04:00~12:00, 10초 간격. 진동 06:41 상승 시작 → 06:48 6.2 mm/s → 08:10부터 감소.
    rows = []
    t = T("2026-03-09 04:00")
    onset, peak, end = T("2026-03-09 06:41"), T("2026-03-09 06:48"), T("2026-03-09 08:10")
    rng = random.Random(7)
    while t < T("2026-03-09 12:00"):
        running = t >= T("2026-03-09 05:20")
        base = 2.1 if running else 0.2
        if onset <= t < peak:
            vib = base + (6.2 - base) * (t - onset).total_seconds() / (peak - onset).total_seconds()
        elif peak <= t < end:
            vib = 6.2 + 0.5 * math.sin((t - peak).total_seconds() / 900)
        elif end <= t < end + timedelta(minutes=6):
            vib = 6.2 - (6.2 - base) * (t - end).total_seconds() / 360
        else:
            vib = base
        vib += rng.gauss(0, 0.08) if running else 0
        # 베어링 온도: 진동 3분 뒤 상승 (R-LUB-03)
        tmp_on = onset + timedelta(minutes=3)
        tmp = 48.0 if running else 31.0
        if t >= tmp_on and t < end + timedelta(minutes=20):
            tmp += min(9.0, (t - tmp_on).total_seconds() / 120)
        # 하중 좌우 편차: 이상 구간에서 증가 (R-ASM-02)
        load_ds = 11800 + rng.gauss(0, 40) if running else 0
        dev = 120 + rng.gauss(0, 25)
        if onset <= t < end:
            dev = 420 + rng.gauss(0, 40)
        load_os = load_ds - dev if running else 0
        # 윤활 공급 압력: 기준 범위(2.5~4.0) 안이되 하한 근처 (R-LUB-02)
        pres = (2.62 + rng.gauss(0, 0.03)) if running else 0.0
        rows.append({"TS": t, "L2_R6_DS_VIB": round(max(vib, 0), 2), "L2_R6_OS_VIB": round(base + rng.gauss(0, 0.08), 2) if running else 0.2,
                     "L2_R6_DS_TMP": round(tmp + rng.gauss(0, 0.2), 1), "L2_R6_DS_LOAD": round(load_ds),
                     "L2_R6_OS_LOAD": round(load_os), "LUB_SYS02_PRES": round(pres, 2)})
        t += timedelta(seconds=10)
    write_csv("historian/series_20260309.csv", rows)

    # 기준 분포 (90일, 같은 운전조건) — 9.11 시계열 요약과 12장 규칙의 기준
    write_csv("historian/baseline_90d.csv", [
        {"TAG": "L2_R6_DS_VIB", "CONDITION": "grade_group=SPHC;exit_thickness_band=2.0-3.0", "P05": 1.7, "P50": 2.1, "P95": 2.9, "WARN": 4.5, "UNIT": "mm/s"},
        {"TAG": "L2_R6_DS_TMP", "CONDITION": "grade_group=SPHC;exit_thickness_band=2.0-3.0", "P05": 45.0, "P50": 48.0, "P95": 51.5, "WARN": 70.0, "UNIT": "degC"},
        {"TAG": "LOAD_DEV_R6", "CONDITION": "grade_group=SPHC;exit_thickness_band=2.0-3.0", "P05": 60, "P50": 120, "P95": 210, "WARN": "", "UNIT": "kN"},
        {"TAG": "LUB_SYS02_PRES", "CONDITION": "running", "P05": 2.6, "P50": 3.1, "P95": 3.6, "WARN": "", "UNIT": "bar",
         "RANGE_LOW": 2.5, "RANGE_HIGH": 4.0},
    ], ["TAG", "CONDITION", "P05", "P50", "P95", "WARN", "UNIT", "RANGE_LOW", "RANGE_HIGH"])

    # 분석 모듈이 낸 이상 구간 기록
    anomalies = [
        {"ANOMALY_ID": "AI-20260309-07", "TAG": "L2_R6_DS_VIB", "ONSET_EST": T("2026-03-09 06:41"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2026-03-09 06:48"), "FIRST_OBS_VALUE": 6.2,
         "ENDED_AT": T("2026-03-09 08:10"), "RECORDED_AT": T("2026-03-09 08:11:40"), "SIMILARITY_KEY": "vib_rise_ds"},
        {"ANOMALY_ID": "AI-20220614-03", "TAG": "L2_R6_DS_VIB", "ONSET_EST": T("2022-06-14 06:12"),
         "ONSET_METHOD": "cusum-backtrack.v1", "FIRST_OBS": T("2022-06-14 06:20"), "FIRST_OBS_VALUE": 5.4,
         "ENDED_AT": T("2022-06-14 07:40"), "RECORDED_AT": T("2022-06-14 07:42"), "SIMILARITY_KEY": "vib_rise_ds"},
        {"ANOMALY_ID": "AI-20241002-05", "TAG": "L2_R6_DS_VIB", "ONSET_EST": T("2024-10-02 05:47"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2024-10-02 05:55"), "FIRST_OBS_VALUE": 5.8,
         "ENDED_AT": T("2024-10-02 07:05"), "RECORDED_AT": T("2024-10-02 07:06"), "SIMILARITY_KEY": "vib_rise_ds"},
        {"ANOMALY_ID": "AI-20171120-02", "TAG": "L2_R6_DS_VIB", "ONSET_EST": T("2017-11-20 07:30"),
         "ONSET_METHOD": "manual", "FIRST_OBS": T("2017-11-20 07:41"), "FIRST_OBS_VALUE": 5.1,
         "ENDED_AT": T("2017-11-20 09:10"), "RECORDED_AT": T("2017-11-21 10:00"), "SIMILARITY_KEY": "vib_rise_ds"},
        # 같은 제조사 베어링 초기 이상 (교체 전까지 지속)
        {"ANOMALY_ID": "AI-20250819-02", "TAG": "L2_R3_OS_VIB", "ONSET_EST": T("2025-08-19 10:20"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2025-08-19 10:31"), "FIRST_OBS_VALUE": 5.6,
         "ENDED_AT": T("2025-08-27 04:00"), "RECORDED_AT": T("2025-08-19 10:33"), "SIMILARITY_KEY": "vib_rise_os"},
        {"ANOMALY_ID": "AI-20251112-01", "TAG": "L2RM_R1_DS_VIB", "ONSET_EST": T("2025-11-12 02:50"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2025-11-12 03:02"), "FIRST_OBS_VALUE": 7.1,
         "ENDED_AT": T("2025-11-21 03:00"), "RECORDED_AT": T("2025-11-12 03:04"), "SIMILARITY_KEY": "vib_rise_ds"},
        # 다른 스탠드 과거 사례
        {"ANOMALY_ID": "AI-20250412-02", "TAG": "L2_R4_DS_VIB", "ONSET_EST": T("2025-04-12 03:20"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2025-04-12 03:27"), "FIRST_OBS_VALUE": 5.0,
         "ENDED_AT": T("2025-04-12 05:00"), "RECORDED_AT": T("2025-04-12 05:01"), "SIMILARITY_KEY": "vib_rise_ds"},
        {"ANOMALY_ID": "AI-20250901-04", "TAG": "L2_R5_OS_VIB", "ONSET_EST": T("2025-09-01 11:05"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2025-09-01 11:12"), "FIRST_OBS_VALUE": 4.9,
         "ENDED_AT": T("2025-09-01 13:00"), "RECORDED_AT": T("2025-09-01 13:01"), "SIMILARITY_KEY": "vib_rise_os"},
        {"ANOMALY_ID": "AI-20251118-01", "TAG": "L2_R7_DS_VIB", "ONSET_EST": T("2025-11-18 22:40"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2025-11-18 22:46"), "FIRST_OBS_VALUE": 5.3,
         "ENDED_AT": T("2025-11-19 00:20"), "RECORDED_AT": T("2025-11-19 00:21"), "SIMILARITY_KEY": "vib_rise_ds"},
        {"ANOMALY_ID": "AI-20260115-03", "TAG": "L2_R2_DS_VIB", "ONSET_EST": T("2026-01-15 14:10"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2026-01-15 14:18"), "FIRST_OBS_VALUE": 4.8,
         "ENDED_AT": T("2026-01-15 16:00"), "RECORDED_AT": T("2026-01-15 16:01"), "SIMILARITY_KEY": "vib_rise_ds"},
        # 11월 9일 두 번째 사건 (16장)
        {"ANOMALY_ID": "AI-20261109-02", "TAG": "L2_R6_DS_VIB", "ONSET_EST": T("2026-11-09 06:33"),
         "ONSET_METHOD": "cusum-backtrack.v2", "FIRST_OBS": T("2026-11-09 06:39"), "FIRST_OBS_VALUE": 5.9,
         "ENDED_AT": T("2026-11-09 06:52"), "RECORDED_AT": T("2026-11-09 06:53:10"), "SIMILARITY_KEY": "vib_rise_ds"},
    ]
    # 3월 9일 새벽 다른 자리의 짧은 이상 01~06 (번호가 07인 이유)
    for i in range(1, 7):
        n = (i % 7) + 1
        if n == 6:
            n = 5
        t0 = T("2026-03-09 00:10") + timedelta(minutes=37 * i)
        anomalies.append({"ANOMALY_ID": f"AI-20260309-0{i}", "TAG": f"L2_R{n}_OS_TMP", "ONSET_EST": t0,
                          "ONSET_METHOD": "threshold", "FIRST_OBS": t0 + timedelta(minutes=1),
                          "FIRST_OBS_VALUE": 61.0, "ENDED_AT": t0 + timedelta(minutes=4),
                          "RECORDED_AT": t0 + timedelta(minutes=5), "SIMILARITY_KEY": "tmp_spike"})
    write_csv("historian/anomalies.csv", anomalies)
    # L2 경보 설정 — 7월 8일 기준 3판 시행 후에도 옛 값 4.5 (14장 장면 A)
    write_csv("historian/alarm_settings.csv", [
        {"TAG": f"L2_R{n}_{s}_VIB", "WARN": 4.5, "SET_AT": T("2023-01-10 09:00"), "SET_BY": "제어 담당"}
        for n in FINISHING for s in ("DS", "OS")])


# ---------------------------------------------------------------------------
# 생산관리시스템 (MES)와 품질시스템 (QMS)
# ---------------------------------------------------------------------------
def coil_schedule() -> list[dict]:
    """3월 9일 F6 통과 일정. 숫자는 표 7-3을 그대로 재현하도록 고정했다.

    06:35~06:42와 08:11~08:14에 L2 추적 기록이 끊겨 그동안의 통과 시각은 권취기 기록에서
    보간되었다(불확실성 150초). 경계 코일 넷 중 셋이 이 보간에서 나온다.
    """
    out = []

    def add(no, start, dur=37.0, src="derived_from_L2_tracking", unc=1.5):
        out.append({"no": no, "start": start, "end": start + timedelta(seconds=dur), "src": src, "unc": unc})

    # 0301~0323: 05:32:00부터 약 172.7초 간격 (재기동 05:20)
    for i in range(23):
        add(301 + i, T("2026-03-09 05:32") + timedelta(seconds=round(i * 172.7, 1)))
    add(324, T("2026-03-09 06:38:10"), src="interpolated_from_coiler", unc=150.0)   # 경계 (이전)
    add(325, T("2026-03-09 06:40:21"), dur=38.0, src="interpolated_from_coiler", unc=150.0)  # 경계 (이전)
    add(326, T("2026-03-09 06:41:30"), src="interpolated_from_coiler", unc=150.0)   # 창 안
    for i in range(1, 5):   # 0327~0330
        add(326 + i, T("2026-03-09 06:41:30") + timedelta(seconds=round(i * 128.8, 1)))
    for i in range(42):     # 0331~0372, 0331은 06:52:14
        add(331 + i, T("2026-03-09 06:52:14") + timedelta(seconds=round(i * 111.85, 2)))
    add(373, T("2026-03-09 08:10:00") + timedelta(milliseconds=800))                                          # 경계 (이후)
    add(374, T("2026-03-09 08:11:52"), src="interpolated_from_coiler", unc=150.0)   # 경계 (이후)
    add(375, T("2026-03-09 08:13:45"), src="interpolated_from_coiler", unc=150.0)   # 창 밖
    t = T("2026-03-09 08:16:00")
    no = 376
    while t < T("2026-03-09 12:58"):
        add(no, t)
        t += timedelta(seconds=115)
        no += 1
    # 14:40 재가동 이후
    t = T("2026-03-09 14:40")
    while t < T("2026-03-09 18:00"):
        add(no, t)
        t += timedelta(seconds=118)
        no += 1
    return out


HELD = [333, 336, 338, 341, 344, 347, 350, 353, 356, 359, 362, 365]
ALLOCATED = [334, 337, 340, 345, 349, 352, 358, 363, 368]
DOWNSTREAM = [326, 327, 328]
BOUNDARY = [324, 325, 373, 374]
RETRO = 370          # 오후에 오전 시각으로 소급 배정 (이중 시간의 함정)
HELD_AND_ASSIGNED = [333, 344]


def coil_no(n: int, day: str = "0309") -> str:
    return f"HR-26-{day}-{n:04d}"


def build_mes_qms():
    sched = coil_schedule()
    coils, tracking, holds, assigns, orders, verdicts, splits = [], [], [], [], [], [], []
    rng = random.Random(11)
    grades = [("SPHC", 0.46), ("SPHD", 0.22), ("SAPH440", 0.18), ("S355", 0.14)]

    def pick_grade():
        x, acc = rng.random(), 0
        for g, p in grades:
            acc += p
            if x <= acc:
                return g
        return grades[-1][0]

    units_fm = [f"FM_UNIT_{n}" for n in range(1, 8)]
    for s in sched:
        cid = coil_no(s["no"])
        coils.append({"COIL_NO": cid, "SLAB_NO": f"SL-20260308-{s['no'] - 100:03d}", "GRADE": pick_grade(),
                      "THK_MM": round(rng.choice([2.0, 2.3, 2.6, 2.9, 3.2, 3.6, 4.0]), 1),
                      "WIDTH_MM": rng.choice([1000, 1219, 1250, 1500]),
                      "PRODUCED_AT": s["end"] + timedelta(seconds=60)})
        # 조압연 2대 (왕복 패스) — F6 진입 약 2분 전
        for k in (1, 2):
            st = s["start"] - timedelta(seconds=190 - 50 * k)
            tracking.append({"TRACK_KEY": f"L2-RM{k}-{cid}", "COIL_NO": cid, "UNIT_CD": f"RM_UNIT_{k}",
                             "ENTRY_TS": st, "EXIT_TS": st + timedelta(seconds=44), "TRACK_SRC": "derived_from_L2_tracking",
                             "UNCERT_SEC": 4.5, "PASSES": 5 if k == 1 else 3, "RECORDED_AT": st + timedelta(seconds=50)})
        for n, u in enumerate(units_fm, start=1):
            off = timedelta(seconds=(n - 6) * 6)
            tracking.append({"TRACK_KEY": f"L2-F{n}-{cid}", "COIL_NO": cid, "UNIT_CD": u,
                             "ENTRY_TS": s["start"] + off, "EXIT_TS": s["end"] + off, "TRACK_SRC": s["src"],
                             "UNCERT_SEC": s["unc"], "PASSES": 1,
                             "RECORDED_AT": s["end"] + off + timedelta(seconds=(240 if s["unc"] > 10 else 4))})
    # 다음 공정(열연 정정 라인) 투입 — 09:00 이전 3개
    for i, n in enumerate(DOWNSTREAM):
        st = T("2026-03-09 08:40") + timedelta(minutes=7 * i)
        tracking.append({"TRACK_KEY": f"HFL-{coil_no(n)}", "COIL_NO": coil_no(n), "UNIT_CD": "HFL_UNIT_1",
                         "ENTRY_TS": st, "EXIT_TS": st + timedelta(minutes=5), "TRACK_SRC": "hfl_tracking",
                         "UNCERT_SEC": 5.0, "PASSES": 1, "RECORDED_AT": st + timedelta(minutes=5, seconds=3)})
    # 09:00 이후 다음 공정 투입 (저녁 기준이면 달라지는 숫자)
    for i, n in enumerate([329, 330, 331]):
        st = T("2026-03-09 10:10") + timedelta(minutes=8 * i)
        tracking.append({"TRACK_KEY": f"HFL-{coil_no(n)}", "COIL_NO": coil_no(n), "UNIT_CD": "HFL_UNIT_1",
                         "ENTRY_TS": st, "EXIT_TS": st + timedelta(minutes=5), "TRACK_SRC": "hfl_tracking",
                         "UNCERT_SEC": 5.0, "PASSES": 1, "RECORDED_AT": st + timedelta(minutes=5, seconds=3)})

    # 품질 판정: 두께 편차 12개(모두 창 안), 창 밖 두께 편차 1개, 창 안 표면 결함 1개
    by_no = {s["no"]: s for s in sched}
    for i, n in enumerate(HELD):
        j = by_no[n]["end"] + timedelta(minutes=2)
        verdicts.append({"VERDICT_ID": f"QV-20260309-{i + 1:03d}", "COIL_NO": coil_no(n), "DEFECT": "thickness_deviation",
                         "JUDGED_AT": j, "RECORDED_AT": j + timedelta(seconds=20)})
    j = by_no[310]["end"] + timedelta(minutes=2)
    verdicts.append({"VERDICT_ID": "QV-20260309-013", "COIL_NO": coil_no(310), "DEFECT": "thickness_deviation",
                     "JUDGED_AT": j, "RECORDED_AT": j + timedelta(seconds=20)})
    j = by_no[371]["end"] + timedelta(minutes=2)
    verdicts.append({"VERDICT_ID": "QV-20260309-014", "COIL_NO": coil_no(371), "DEFECT": "surface_scale",
                     "JUDGED_AT": j, "RECORDED_AT": j + timedelta(seconds=20)})
    # 보류: 회의 직후 08:25 김민재
    for i, n in enumerate(HELD):
        holds.append({"HOLD_ID": f"QH-20260309-{i + 1:03d}", "COIL_NO": coil_no(n), "STARTED_AT": T("2026-03-09 08:25"),
                      "ENDED_AT": "", "REASON": "두께 편차", "HELD_BY": "김민재",
                      "RECORDED_AT": T("2026-03-09 08:26") + timedelta(seconds=5 * i)})

    # 주문
    custs = ["CUST-A", "CUST-B", "CUST-C"]
    for k in range(12):
        orders.append({"ORDER_NO": f"SO-2026{k + 301:04d}", "CUSTOMER": custs[k % 3],
                       "DUE_DATE": date(2026, 3, 12 + k % 6), "PRODUCT": "HR coil"})
    oi = 0
    for n in ALLOCATED + HELD_AND_ASSIGNED:
        o = orders[oi % len(orders)]
        oi += 1
        vf = by_no[n]["end"] + timedelta(minutes=9)
        assigns.append({"COIL_NO": coil_no(n), "ORDER_NO": o["ORDER_NO"], "VALID_FROM": vf, "VALID_TO": "",
                        "RECORDED_AT": vf + timedelta(seconds=30), "ENTERED_BY": "영업 배정 배치"})
    # 소급 배정: 오전 08:30부터 유효하지만 14:05에 기록 — 09:00에는 아무도 몰랐다
    assigns.append({"COIL_NO": coil_no(RETRO), "ORDER_NO": orders[5]["ORDER_NO"], "VALID_FROM": T("2026-03-09 08:30"),
                    "VALID_TO": "", "RECORDED_AT": T("2026-03-09 14:05"), "ENTERED_BY": "영업팀 수기"})
    # 창 밖 코일 배정 (평범한 배경)
    for n in (305, 312, 318, 380, 391, 402):
        vf = by_no[n]["end"] + timedelta(minutes=11)
        assigns.append({"COIL_NO": coil_no(n), "ORDER_NO": orders[(n % 12)]["ORDER_NO"], "VALID_FROM": vf,
                        "VALID_TO": "", "RECORDED_AT": vf + timedelta(seconds=30), "ENTERED_BY": "영업 배정 배치"})
    # 저녁 분할: 보류 코일 하나를 둘로 (16:30) — 저녁 기준 CQ-11은 행이 늘어난다
    for k in (1, 2):
        child = f"{coil_no(341)}-{k}"
        coils.append({"COIL_NO": child, "SLAB_NO": "", "GRADE": "SPHC", "THK_MM": 2.6, "WIDTH_MM": 1219,
                      "PRODUCED_AT": T("2026-03-09 16:30")})
        splits.append({"CHILD_COIL_NO": child, "PARENT_COIL_NO": coil_no(341), "KIND": "split",
                       "SPLIT_AT": T("2026-03-09 16:30"), "RECORDED_AT": T("2026-03-09 16:31")})

    # 11월 9일 두 번째 사건: 첫 교체 05:10, 진동 06:33~06:52, 영향 9 + 경계 1
    s2 = []
    t, no = T("2026-11-09 05:20"), 101
    while t < T("2026-11-09 06:31:30"):
        s2.append((no, t)); t += timedelta(seconds=126); no += 1
    for k in range(9):                                   # 영향 9
        s2.append((no, T("2026-11-09 06:33:10") + timedelta(seconds=126 * k))); no += 1
    s2.append((no, T("2026-11-09 06:52:01"))); no += 1   # 경계 1
    t = T("2026-11-09 06:54:10")
    while t < T("2026-11-09 08:00"):
        s2.append((no, t)); t += timedelta(seconds=126); no += 1
    for no, st in s2:
        cid = coil_no(no, "1109")
        coils.append({"COIL_NO": cid, "SLAB_NO": "", "GRADE": "SPHC", "THK_MM": 2.6, "WIDTH_MM": 1219,
                      "PRODUCED_AT": st + timedelta(seconds=97)})
        unc = 1.5
        src = "derived_from_L2_tracking"
        tracking.append({"TRACK_KEY": f"L2-F6-{cid}", "COIL_NO": cid, "UNIT_CD": "FM_UNIT_6", "ENTRY_TS": st,
                         "EXIT_TS": st + timedelta(seconds=37), "TRACK_SRC": src, "UNCERT_SEC": unc, "PASSES": 1,
                         "RECORDED_AT": st + timedelta(seconds=41)})

    # 11월 9일 영향 코일의 상태: 미배정 7(경계 포함) / 배정 2 / 다음 공정 1 (16.1)
    win = [no for no, st in s2 if T("2026-11-09 06:33") <= st < T("2026-11-09 06:52:30")]
    ds = coil_no(win[0], "1109")
    tracking.append({"TRACK_KEY": f"HFL-{ds}", "COIL_NO": ds, "UNIT_CD": "HFL_UNIT_1",
                     "ENTRY_TS": T("2026-11-09 06:50"), "EXIT_TS": T("2026-11-09 06:54"), "TRACK_SRC": "hfl_tracking",
                     "UNCERT_SEC": 5.0, "PASSES": 1, "RECORDED_AT": T("2026-11-09 06:54:03")})
    for k, no in enumerate(win[1:3]):
        vf = T("2026-11-09 06:45") + timedelta(minutes=k)
        assigns.append({"COIL_NO": coil_no(no, "1109"), "ORDER_NO": orders[k]["ORDER_NO"], "VALID_FROM": vf,
                        "VALID_TO": "", "RECORDED_AT": vf + timedelta(seconds=30), "ENTERED_BY": "영업 배정 배치"})
    write_csv("mes/coils.csv", coils)
    write_csv("mes/tracking.csv", tracking)
    write_csv("mes/holds.csv", holds)
    write_csv("mes/orders.csv", orders)
    write_csv("mes/assignments.csv", assigns)
    write_csv("mes/splits.csv", splits)
    write_csv("mes/unit_master.csv", [
        *[{"UNIT_CD": f"FM_UNIT_{n}", "LINE": "HSM", "FLOC_ID": code, "VALID_FROM": T("2019-04-01 00:00"),
           "VALID_TO": "" if n != 6 else T("2021-08-01 06:00")} for n, code in FINISHING.items()],
        # 6번 스탠드 설비 개조 (2021-08-01 ~ 08-15): 그동안 공정 단위가 자리에 붙어 있지 않다
        {"UNIT_CD": "FM_UNIT_6", "LINE": "HSM", "FLOC_ID": "EQ-FT-206", "VALID_FROM": T("2021-08-15 06:00"), "VALID_TO": ""},
        *[{"UNIT_CD": f"RM_UNIT_{n}", "LINE": "HSM", "FLOC_ID": code, "VALID_FROM": T("2019-04-01 00:00"),
           "VALID_TO": ""} for n, code in ROUGHING.items()],
        {"UNIT_CD": "HFL_UNIT_1", "LINE": "HFL", "FLOC_ID": "", "VALID_FROM": T("2019-04-01 00:00"), "VALID_TO": ""},
    ])
    write_csv("qms/verdicts.csv", verdicts)

    # 90일 기준 소재 구성 (diag.upstream_mix) — 창 안 코일과 같은 분포에서 뽑았다
    mix = []
    for g, p in grades:
        for band, q in (("2.0-3.0", 0.62), ("3.0-4.0", 0.38)):
            mix.append({"GRADE": g, "THK_BAND": band, "COILS_90D": round(31000 * p * q)})
    write_csv("mes/coil_mix_90d.csv", mix)
    return sched, s2


# ---------------------------------------------------------------------------
# 문서 시스템 (DMS) — 문서, 판본, 조항, 청크, 정비보고서
# ---------------------------------------------------------------------------
def build_docs():
    docs = []

    def doc(id_, doc_type, title, level, owner, versions, **extra):
        docs.append({"id": id_, "doc_type": doc_type, "title": title, "authority_level": level,
                     "owner_role": owner, "versions": versions, **extra})

    def v(id_, status, approved, eff_from, eff_to=None, grace=None, recorded=None, clauses=None, chunks=None):
        return {"id": id_, "status": status, "approved_at": approved, "effective_from": eff_from,
                "effective_to": eff_to, "grace_until": grace, "recorded_at": recorded or approved,
                "clauses": clauses or [], "chunks": chunks or []}

    def cl(number, title, text, applies=(), binds=(), kind="rule", cites=(), modality="must", topic=None):
        return {"number": number, "title": title, "text": text, "applies_to": list(applies),
                "binds": list(binds), "clause_kind": kind, "cites": list(cites), "modality": modality,
                "topic": topic}

    # 설비 진동 관리 기준 (2판 → 3판, 7월 8일 시행. 사상 스탠드 베어링 경고값 4.5 → 4.0)
    doc("STD-VIB", "standard", "설비 진동 관리 기준", 2, "reliability_engineer", [
        v("STD-VIB-v2", "superseded", T("2022-12-20 10:00"), T("2023-01-10 00:00"), T("2026-07-08 00:00"), clauses=[
            cl("3.1", "사상 스탠드 베어링 경고값", "사상 스탠드 베어링 진동 경고값은 4.5 mm/s로 한다.", ["EQ-FM-000"]),
            cl("3.2", "조압연기 베어링 경고값", "조압연기 베어링 진동 경고값은 5.5 mm/s로 한다.", ["EQ-RM-000"])]),
        v("STD-VIB-v3", "effective", T("2026-07-01 15:00"), T("2026-07-08 00:00"), clauses=[
            cl("3.1", "사상 스탠드 베어링 경고값", "사상 스탠드 베어링 진동 경고값은 4.0 mm/s로 한다.", ["EQ-FM-000"],
               binds=["control_engineer"]),
            cl("3.2", "조압연기 베어링 경고값", "조압연기 베어링 진동 경고값은 5.5 mm/s로 한다.", ["EQ-RM-000"])]),
    ])
    # 작업롤 교체 절차서
    doc("MP-HSM-014", "procedure", "사상 스탠드 작업롤 교체 절차서", 3, "reliability_engineer", [
        v("MP-HSM-014-r4", "superseded", T("2021-02-01 09:00"), T("2021-02-15 00:00"), T("2025-05-01 00:00")),
        v("MP-HSM-014-r5", "effective", T("2025-04-20 09:00"), T("2025-05-01 00:00"), clauses=[
            cl("4.3", "초크 체결", "초크 체결 후 체결 토크를 점검표에 기록한다. 기준 400~420 N·m.", ["EQ-FM-000"],
               binds=["shift_supervisor"]),
            cl("4.6", "재기동 전 확인", "교체 후 첫 코일 투입 전 진동·하중 편차를 확인한다.", ["EQ-FM-000"],
               binds=["shift_supervisor"])]),
    ])
    doc("MP-HSM-021", "procedure", "압연기 베어링 교체 절차서", 3, "reliability_engineer", [
        v("MP-HSM-021-r3", "superseded", T("2020-03-01 09:00"), T("2020-03-15 00:00"), T("2025-10-01 00:00")),
        v("MP-HSM-021-r4", "effective", T("2025-09-20 09:00"), T("2025-10-01 00:00")),
    ])
    doc("MP-LUB-003", "procedure", "윤활계통 점검 절차서", 3, "reliability_engineer", [
        v("MP-LUB-003-r2", "effective", T("2024-01-10 09:00"), T("2024-02-01 00:00"))])
    # 이상 대응 절차서 — CQ-05, CQ-08
    doc("OP-HSM-007", "procedure", "압연기 진동 이상 대응 절차서", 3, "shift_supervisor", [
        v("OP-HSM-007-r3", "effective", T("2025-01-05 09:00"), T("2025-01-15 00:00"), clauses=[
            cl("2.1", "감속 운전 결정", "진동 경고값 초과 시 감속 운전 여부는 교대 운전반장이 결정한다.", ["EQ-HSM-000"],
               binds=["shift_supervisor"], kind="authority", topic="speed_reduce"),
            cl("2.4", "정상 복귀 확인", "정상 속도 복귀 전 설비 신뢰성 엔지니어가 베어링 상태를 확인한다.", ["EQ-HSM-000"],
               binds=["reliability_engineer"], kind="authority", topic="return_to_normal"),
            cl("3.2", "영향 제품 보류", "이상 구간 통과 제품은 품질기술 엔지니어가 보류 여부를 판정한다.", ["EQ-HSM-000"],
               binds=["quality_engineer"], kind="authority", topic="product_hold")])])
    # 품질 보류 절차
    doc("QP-021", "procedure", "열연 코일 품질 보류 절차", 3, "quality_engineer", [
        v("QP-021-r2", "effective", T("2024-06-01 09:00"), T("2024-06-10 00:00"), clauses=[
            cl("1.2", "보류 등록", "보류는 MES에 사유와 함께 등록하며 해제는 판정자가 한다.", ["EQ-HSM-000"],
               binds=["quality_engineer"])])])

    # 원격접속 보안정책 2판·3판 (13장) — 바뀐 조항 넷, 6월 26일 승인, 7월 1일 효력, 30일 유예
    v2c = [cl("4.2", "협력사 원격 접속", "협력사 원격 접속은 담당 부서 승인 후 허용한다.", ["SYS-RMS"],
              binds=["reliability_engineer"]),
           cl("4.5", "협력사 문서 열람", "협력사 계정은 공유 폴더를 열람할 수 있다.", ["SYS-DMS"],
              binds=["document_manager"]),
           cl("5.1", "생산 시스템 원격 접속", "생산 시스템 원격 접속은 사내 VPN으로 한다.", ["SYS-MES", "SYS-RMS"],
              binds=["information_security"]),
           cl("6.1", "접속 기록 보존", "원격 접속 기록은 1년간 보존한다.", ["SYS-RMS"], binds=["information_security"])]
    v3c = [cl("4.2", "협력사 원격 접속", "협력사 원격 접속은 승인된 작업지시에 연결된 세션만 허용하며, 세션당 4시간, "
              "녹화를 필수로 한다.", ["SYS-RMS"], binds=["reliability_engineer", "information_security", "vendor_engineer"]),
           cl("4.5", "협력사 문서 열람", "협력사 계정은 계약 범위에 해당하는 문서만 열람한다.", ["SYS-DMS"],
              binds=["document_manager"]),
           cl("5.1", "생산 시스템 원격 접속", "생산 시스템 원격 접속은 사내 VPN과 2단계 인증으로 하며 협력사 계정은 "
              "금지한다.", ["SYS-MES", "SYS-RMS"], binds=["information_security"]),
           cl("6.1", "접속 기록 보존", "원격 접속 기록은 1년간 보존한다.", ["SYS-RMS"], binds=["information_security"]),
           cl("부칙 2", "경과 조치", "이 정책 시행 전 개설된 세션은 30일간 유예한다.", [], kind="transition")]
    doc("POL-RA", "policy", "원격접속 보안정책", 1, "information_security", [
        v("POL-RA-v2", "superseded", T("2024-03-02 10:00"), T("2024-03-15 00:00"), T("2026-07-01 00:00"), clauses=v2c),
        v("POL-RA-v3", "effective", T("2026-06-26 16:00"), T("2026-07-01 00:00"), grace=T("2026-07-31 00:00"),
          clauses=v3c)])
    # 관련 절차서 (효력 있는 절차서 조항 다섯)
    doc("PR-VND-RD", "procedure", "베어링 제조사 원격 진단 절차", 3, "reliability_engineer", [
        v("PR-VND-RD-r2", "effective", T("2025-06-01 09:00"), T("2025-06-10 00:00"), clauses=[
            cl("3.4", "원격 진단 세션 개설", "제조사 엔지니어의 원격 진단 세션은 설비 신뢰성 엔지니어가 신청한다.",
               ["SYS-RMS"], binds=["reliability_engineer"]),
            cl("3.5", "진단 자료 제공", "진단에 필요한 시계열 자료는 원격정비시스템을 통해 제공한다.", ["SYS-RMS"],
               binds=["reliability_engineer"])])])
    doc("PR-VND-DOC", "procedure", "협력사 문서 제공 지침", 4, "document_manager", [
        v("PR-VND-DOC-r1", "effective", T("2024-09-01 09:00"), T("2024-09-10 00:00"), clauses=[
            cl("2.1", "제공 범위", "협력사에 제공하는 문서는 문서관리시스템의 협력사 폴더로 제공한다.", ["SYS-DMS"],
               binds=["document_manager"])])])
    doc("PR-RA-REQ", "procedure", "원격 세션 신청 절차", 3, "information_security", [
        v("PR-RA-REQ-r4", "effective", T("2025-11-01 09:00"), T("2025-11-10 00:00"), clauses=[
            cl("1.3", "생산 시스템 접속 신청", "생산관리시스템 원격 접속은 정보보안 담당 승인 후 개설한다.", ["SYS-MES"],
               binds=["information_security"]),
            cl("2.2", "원격정비시스템 접속 신청", "원격정비시스템 세션은 접속 목적과 기간을 적어 신청한다.", ["SYS-RMS"],
               binds=["information_security"])])])
    # 효력이 끝난 옛 절차 (영향 분석에 섞이면 안 된다)
    doc("PR-RA-OLD", "procedure", "외부 접속 신청 절차(폐지)", 3, "information_security", [
        v("PR-RA-OLD-r1", "retired", T("2019-01-01 09:00"), T("2019-01-10 00:00"), T("2024-03-15 00:00"), clauses=[
            cl("1.1", "외부 접속", "외부 접속은 전산팀에 신청한다.", ["SYS-RMS"], binds=["information_security"])])])
    # 계약 둘
    doc("CT-VND-SKF", "contract", "베어링 제조사 유지보수 계약", 2, "reliability_engineer", [
        v("CT-VND-SKF-2025", "effective", T("2025-05-20 10:00"), T("2025-06-01 00:00"), T("2027-05-31 00:00"), clauses=[
            cl("7.1", "원격 진단", "원격 진단은 「베어링 제조사 원격 진단 절차」 3.4항에 따른다.", [], cites=["PR-VND-RD-r2/3.4"]),
            cl("9.2", "자료 제공", "제공 자료는 「협력사 문서 제공 지침」 2.1항에 따른다.", [], cites=["PR-VND-DOC-r1/2.1"])])],
        counterparty="VND-BRG", cited_procedures=["PR-VND-RD", "PR-VND-DOC"])
    doc("CT-VND-ROLL", "contract", "롤 연마 협력사 계약", 2, "reliability_engineer", [
        v("CT-VND-ROLL-2024", "effective", T("2024-12-10 10:00"), T("2025-01-01 00:00"), T("2026-12-31 00:00"), clauses=[
            cl("5.3", "도면 제공", "롤 도면은 「협력사 문서 제공 지침」 2.1항에 따라 제공한다.", [], cites=["PR-VND-DOC-r1/2.1"])])],
        counterparty="VND-ROLL", cited_procedures=["PR-VND-DOC"])
    # 고객사 사양서 둘 — 비슷한 표면 등급 문장 (13장 누출 테스트)
    doc("SPEC-CUST-A", "customer_spec", "A사 열연 코일 구매 사양서", 2, "quality_engineer", [
        v("SPEC-CUST-A-v4", "effective", T("2025-08-01 10:00"), T("2025-08-15 00:00"), clauses=[
            cl("2.3", "표면 등급", "표면 등급 FB 이상, 스케일 결함은 코일당 2개소 이하로 한다.", [])])],
        counterparty="CUST-A")
    doc("SPEC-CUST-B", "customer_spec", "B사 열연 코일 구매 사양서", 2, "quality_engineer", [
        v("SPEC-CUST-B-v2", "effective", T("2025-10-01 10:00"), T("2025-10-10 00:00"), clauses=[
            cl("2.3", "표면 등급", "표면 등급 FB 이상, 스케일 결함은 코일당 3개소 이하로 한다.", [])])],
        counterparty="CUST-B")
    # 제조사 매뉴얼 (2장 RAG가 잘 찾은 것)
    doc("MAN-SKF-RB", "manual", "압연기용 롤 베어링 정비 매뉴얼", 4, "reliability_engineer", [
        v("MAN-SKF-RB-2020", "effective", T("2020-05-01 09:00"), T("2020-05-01 00:00"), chunks=[
            "진동 상승의 일반 원인은 윤활 불량, 조립 불량, 초기 결함, 열화이다.",
            "설치 직후 진동 상승은 조립 불량 또는 초기 결함을 먼저 의심한다.",
            "열화에 의한 진동 상승은 통상 수개월 이상 사용 후에 나타난다.",
            "윤활 공급 압력이 하한 근처이면 온도 상승이 진동 상승에 뒤따를 수 있다."])])
    write_jsonl("dms/documents.jsonl", docs)

    # 정비보고서 (자유 텍스트) — 6장 추출기와 9장 청크의 입력
    reports = {
        "RPT-20171120-01.txt": """보고서 번호: RPT-20171120-01
작성일: 2017-11-21
기록시각: 2017-11-21 10:00
작업지시: WE-20171120-0122
대상: FT-06-B
내용: 07:30경 FT-06-B 구동측 진동 상승. 초크 체결 상태 불량 확인 후 재체결. 재체결 후 진동 정상화.
적용 절차: MP-HSM-014 r3
결론: 조립 조정 후 해소 (assembly_adjusted)""",
        "RPT-20220614-01.txt": """보고서 번호: RPT-20220614-01
작성일: 2022-06-14
기록시각: 2022-06-14 16:00
작업지시: WE-20220614-0151
대상: 6번 스탠드 구동측
내용: 06:12경부터 진동 상승. 작업롤 교체 직후. 초크 재체결 후 진동 정상화.
적용 절차: MP-HSM-014 r4
결론: 조립 조정 후 해소 (assembly_adjusted)""",
        "RPT-20241002-01.txt": """보고서 번호: RPT-20241002-01
작성일: 2024-10-02
기록시각: 2024-10-02 15:30
작업지시: WE-20241002-0144
대상: F6 구동측 베어링부
내용: 05:47경 진동 상승, 재기동 후 첫 교체 직후. 초크 재체결로 해소.
적용 절차: MP-HSM-014 r4
결론: 조립 조정 후 해소 (assembly_adjusted)""",
        "RPT-20260224-01.txt": """보고서 번호: RPT-20260224-01
작성일: 2026-02-24
기록시각: 2026-02-24 15:00
작업지시: WE-20260224-0117
대상: 6번 스탠드 구동측
내용: 정기 교체. 탈거 PT-SKF-3982, 장착 PT-SKF-4417. 하우징 내면 이상 없음.
적용 절차: MP-HSM-021 r4
결론: bearing_replaced""",
        "RPT-20260309-01.txt": """보고서 번호: RPT-20260309-01
작성일: 2026-03-09
기록시각: 2026-03-09 17:40
작업지시: WE-20260309-0131
대상: 6번 압연기 구동측
내용: 오전 06:41~08:10 진동 이상 대응. 오후 정지 중 구동측 초크 체결 토크 편차 확인 후 재체결.
윤활 공급 압력 2.6 → 3.1 bar 재조정(WE-20260309-0132). 재가동 후 진동 재발 없음.
적용 절차: MP-HSM-014 r5
결론: 조치 후 진동 재발 없음, 조치 유효 (assembly_adjusted, lube_adjusted)""",
    }
    for name, text in reports.items():
        write_text(f"dms/reports/{name}", text)


# ---------------------------------------------------------------------------
# 조직 — 사람·역할·배속
# ---------------------------------------------------------------------------
def build_org():
    people = [
        ("P-0101", "박준호", "employee", "shift_supervisor", "열연공장 운전반", "hot_strip_mill"),
        ("P-0102", "이서윤", "employee", "reliability_engineer", "설비기술팀", "hot_strip_mill"),
        ("P-0103", "김민재", "employee", "quality_engineer", "품질기술팀", "hot_strip_mill"),
        ("P-0104", "정하린", "employee", "data_ai_architect", "데이터·AI팀", "hot_strip_mill"),
        ("P-0105", "보안담당 A", "employee", "information_security", "정보보안팀", "corporate"),
        ("P-0106", "제어담당 A", "employee", "control_engineer", "제어기술팀", "hot_strip_mill"),
        ("P-0107", "데이터 스튜어드 A", "employee", "data_steward", "데이터·AI팀", "hot_strip_mill"),
        ("P-0108", "공장장", "employee", "plant_manager", "열연공장", "hot_strip_mill"),
        ("P-0109", "영업 엔지니어 B", "employee", "sales_engineer", "영업팀", "corporate"),
        ("P-0110", "문서관리 담당 A", "employee", "document_manager", "기술문서팀", "corporate"),
        ("P-0111", "품질기술 엔지니어 B", "employee", "quality_engineer", "품질기술팀", "hot_strip_mill"),
        ("V-0201", "제조사 엔지니어", "vendor", "vendor_engineer", "베어링 제조사", "vendor"),
    ]
    rows = [{"PERSON_ID": p, "NAME": n, "KIND": k, "ROLE": r, "ORG_UNIT": u, "UNIT_SCOPE": s,
             "VALID_FROM": T("2024-01-01 00:00"), "VALID_TO": "", "RECORDED_AT": T("2024-01-01 00:00"),
             "ASSIGNED_CUSTOMER": "CUST-B" if p == "P-0111" else ("CUST-A" if p == "P-0109" else ""),
             "CONTRACT": "CT-VND-SKF" if p == "V-0201" else ""}
            for p, n, k, r, u, s in people]
    # 3월 9일 야간조 운전반장 교대 기록 (CQ-08의 시점 복원)
    rows.append({"PERSON_ID": "P-0112", "NAME": "야간 운전반장", "KIND": "employee", "ROLE": "shift_supervisor",
                 "ORG_UNIT": "열연공장 운전반", "UNIT_SCOPE": "hot_strip_mill", "VALID_FROM": T("2024-01-01 00:00"),
                 "VALID_TO": T("2025-12-31 00:00"), "RECORDED_AT": T("2024-01-01 00:00"), "ASSIGNED_CUSTOMER": "",
                 "CONTRACT": ""})
    write_csv("org/role_assignments.csv", rows)
    write_csv("org/systems.csv", [
        {"SYSTEM_ID": "SYS-MES", "NAME": "생산관리시스템"}, {"SYSTEM_ID": "SYS-CMMS", "NAME": "설비관리시스템"},
        {"SYSTEM_ID": "SYS-DMS", "NAME": "문서관리시스템"}, {"SYSTEM_ID": "SYS-RMS", "NAME": "원격정비시스템"},
        {"SYSTEM_ID": "SYS-HIST", "NAME": "시계열 시스템"}, {"SYSTEM_ID": "SYS-PLC", "NAME": "제어시스템"}])
    write_csv("org/organizations.csv", [
        {"ORG_ID": "CUST-A", "NAME": "A사", "KIND": "customer"}, {"ORG_ID": "CUST-B", "NAME": "B사", "KIND": "customer"},
        {"ORG_ID": "CUST-C", "NAME": "C사", "KIND": "customer"},
        {"ORG_ID": "VND-BRG", "NAME": "베어링 제조사", "KIND": "vendor"},
        {"ORG_ID": "VND-ROLL", "NAME": "롤 연마 협력사", "KIND": "vendor"}])


# ---------------------------------------------------------------------------
# 운영 (14장) — 시범 운영 질의 로그, 공급자 장애, 현장 표현
# ---------------------------------------------------------------------------
def build_ops():
    rng = random.Random(14)
    rows = []
    d = T("2026-07-01 08:00")
    kinds = [("CQ-11", 0.22), ("CQ-04", 0.18), ("CQ-01", 0.15), ("CQ-06", 0.10), ("CQ-03", 0.10),
             ("Q-POLICY-IMPACT", 0.05), ("explore", 0.12), ("doc_search", 0.08)]
    qid = 0
    outage_day = date(2026, 8, 6)
    while d < T("2026-09-01 00:00"):
        for _ in range(rng.randint(4, 11)):
            qid += 1
            x, acc, kind = rng.random(), 0, kinds[-1][0]
            for k, p in kinds:
                acc += p
                if x <= acc:
                    kind = k
                    break
            ts = d + timedelta(minutes=rng.randint(0, 600))
            status = "ok"
            if ts.date() == outage_day and ts.hour >= 9 and ts.hour < 16:
                status = "provider_unavailable"
            elif rng.random() < 0.03:
                status = "refused_insufficient_evidence"
            vernacular_miss = (kind == "explore" and rng.random() < 0.25)
            rows.append({"QUERY_ID": f"Q-{qid:05d}", "TS": ts, "TEMPLATE": kind, "STATUS": status,
                         "LATENCY_MS": int(rng.lognormvariate(7.6, 0.5)),
                         "USER_ROLE": rng.choice(["shift_supervisor", "reliability_engineer", "quality_engineer"]),
                         "ALIAS_MISS": "조압 1번" if vernacular_miss else "",
                         "FEEDBACK": rng.choice(["", "", "", "up", "down"])})
        d += timedelta(days=1)
    write_csv("ops/pilot_query_log.csv", rows)
    write_csv("ops/provider_incidents.csv", [
        {"DATE": outage_day, "PROVIDER": "external-llm", "FROM": T("2026-08-06 09:00"), "TO": T("2026-08-06 16:00"),
         "NOTE": "외부 모델 공급자 장애"}])


# ---------------------------------------------------------------------------
# 15장 — 3년 치 작업롤 교체와 진동 상승
# ---------------------------------------------------------------------------
def build_extend():
    rng = random.Random(15)
    n_short, n_long = 2364, 1846
    rise_short, rise_long = 33, 85
    rows = []
    idx = list(range(n_short + n_long))
    rng.shuffle(idx)
    start = T("2023-03-01 00:00")
    span = (T("2026-03-01 00:00") - start).total_seconds()
    short_rise = set(rng.sample(range(n_short), rise_short))
    long_rise = set(rng.sample(range(n_long), rise_long))
    for k, i in enumerate(sorted(idx)):
        is_long = i >= n_short
        j = i - n_short if is_long else i
        rows.append({"CHANGE_ID": f"RC-{k + 1:05d}", "TS": start + timedelta(seconds=span * (k + 0.5) / len(idx)),
                     "STAND": "F6", "STOP_MIN": rng.randint(40, 300) if is_long else rng.randint(12, 39),
                     "VIB_RISE_2H": int((j in long_rise) if is_long else (j in short_rise)),
                     "WARMUP_COILS": int(is_long and rng.random() < 0.7)})
    write_csv("extend/roll_changes_3y.csv", rows)
    # 교체와 무관한 임의의 2시간 창 10,000개 중 90개에 진동 상승 (0.9%)
    write_csv("extend/random_windows.csv", [{"WINDOWS": 10000, "VIB_RISE_2H": 90}])


# ---------------------------------------------------------------------------
def build_truth(sched, past, wrong):
    import yaml
    truth = {
        "event": {"anomaly_id": "AI-20260309-07", "onset": "2026-03-09T06:41:00+09:00",
                  "first_observed": "2026-03-09T06:48:00+09:00", "first_observed_value": 6.2,
                  "ended_at": "2026-03-09T08:10:00+09:00", "recorded_at": "2026-03-09T08:11:40+09:00"},
        "cq11_at_0900": {"rows": 51, "in_window": 47, "boundary": 4, "held": 12, "allocated": 9, "in_yard": 27,
                         "in_downstream_process": 3,
                         "boundary_coils": [coil_no(n) for n in BOUNDARY],
                         "boundary_before_rise": [coil_no(n) for n in BOUNDARY[:2]]},
        "cq03": {"count": 12, "coils": [coil_no(n) for n in HELD],
                 "assigned": [coil_no(n) for n in HELD_AND_ASSIGNED]},
        "hold_proposal": {"candidates": 36, "approved": 34, "rejected": [coil_no(n) for n in BOUNDARY[:2]]},
        "wrong_conclusion_codes": wrong,
        "roll_change_stats": {"total": 4210, "rises": 118, "short_stop": [2364, 33], "long_stop": [1846, 85]},
    }
    (ROOT / "truth.yaml").write_text("# 생성기가 만든 원천의 정답 — 회귀 테스트의 기대값과 같아야 한다\n"
                                     + yaml.safe_dump(truth, allow_unicode=True, sort_keys=False), encoding="utf-8")


def main() -> None:
    build_cmms()
    past, wrong = build_parts_and_work()
    build_plc()
    build_historian()
    sched, _ = build_mes_qms()
    build_docs()
    build_org()
    build_ops()
    build_extend()
    build_truth(sched, past, wrong)
    print(f"sources written to {SRC}")


if __name__ == "__main__":
    main()
