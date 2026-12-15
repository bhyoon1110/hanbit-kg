"""선언적 매핑의 적용기 (6.5). 지금은 마스터 테이블 매핑 하나를 이 형식으로 둔다.

나머지 원천은 pipeline/load.py에 함수로 있다. 매핑이 늘어나면 같은 형식으로 옮긴다.
"""
from __future__ import annotations

import csv
from pathlib import Path

import yaml

from graph.model import GraphRecords
from pipeline.alias import Alias, _parse_when
from pipeline.ids import SurrogateRegistry

ROOT = Path(__file__).resolve().parents[2]


def apply_master_mapping(spec_path: Path, records: GraphRecords, registry: SurrogateRegistry,
                         recorded_at) -> list[Alias]:
    m = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    rows = list(csv.DictReader((ROOT / m["source"]["file"]).open(encoding="utf-8")))
    target = m["target"]
    aliases: list[Alias] = []
    key_cols = target["identity"]["natural_key"]
    ids = {}
    for r in rows:
        sid = registry.get_or_assign(*(r[c] for c in key_cols))
        ids[r[m["provenance"]["record_id"]]] = sid
        props = {}
        for p, rule in target["properties"].items():
            v = r.get(rule["from"], "")
            if "map" in rule:
                v = rule["map"].get(v, v)
            props[p] = v or None
        records.merge_node(sid, target["type"], **props, source=m["source"]["system"],
                           record_id=r[m["provenance"]["record_id"]], method=m["provenance"]["method"],
                           assertion="observed", recorded_at=recorded_at)
        for a in target.get("aliases", []):
            aliases.append(Alias(r[a["notation"]["from"]], a["source_system"], sid, target["type"],
                                 _parse_when(r[a["valid_from"]["from"]]),
                                 _parse_when(r[a["valid_to"]["from"]], end=True), "cmms-master", a["assertion"]))
    for r in rows:
        for rel in target.get("relationships", []):
            parent = r.get(rel["target_key"]["from"])
            if not parent:
                continue
            child, par = ids[r["FLOC_ID"]], ids[parent]
            src, dst = (par, child) if rel["direction"] == "in" else (child, par)
            records.merge_edge(rel["type"], src, dst, source="CMMS", method="direct_load",
                               assertion="observed", recorded_at=recorded_at)
    return aliases
