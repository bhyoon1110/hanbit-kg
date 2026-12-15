"""Neo4j 5 백엔드. 적재 기록을 UNWIND로 병합하고, queries/*.cypher를 실행한다.

환경 변수: NEO4J_URI (예: bolt://localhost:7687), NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
"""
from __future__ import annotations

import os
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from graph.model import GraphRecords

QUERIES = Path(__file__).resolve().parents[1] / "queries"


def connect():
    from neo4j import GraphDatabase
    uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    auth = (os.environ.get("NEO4J_USER", "neo4j"), os.environ.get("NEO4J_PASSWORD", "hanbit-kg"))
    return GraphDatabase.driver(uri, auth=auth)


def _database() -> str | None:
    return os.environ.get("NEO4J_DATABASE")


def _native(v: Any) -> Any:
    """neo4j.time.* → datetime/date. 리스트·사전 안쪽까지."""
    if hasattr(v, "to_native"):
        return v.to_native()
    if isinstance(v, list):
        return [_native(x) for x in v]
    if isinstance(v, dict):
        return {k: _native(x) for k, x in v.items()}
    return v


def clear(driver) -> None:
    with driver.session(database=_database()) as s:
        s.run("MATCH (n) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS").consume()


def load(records: GraphRecords, driver, batch: int = 2000) -> None:
    by_labels: dict[tuple, list[dict]] = defaultdict(list)
    for n in records.nodes.values():
        by_labels[n.labels].append({"id": n.id, "props": n.props})
    by_type: dict[str, list[dict]] = defaultdict(list)
    for e in records.edges:
        by_type[e.type].append({"src": e.src, "dst": e.dst, "props": e.props})
    with driver.session(database=_database()) as s:
        for labels, rows in by_labels.items():
            lab = ":".join(f"`{l}`" for l in labels)
            for i in range(0, len(rows), batch):
                s.run(f"UNWIND $rows AS r MERGE (n:Entity {{id: r.id}}) SET n:{lab} SET n += r.props",
                      rows=rows[i:i + batch]).consume()
        for t, rows in by_type.items():
            for i in range(0, len(rows), batch):
                # 노드 id는 레이블을 가로질러 유일하다. 모든 노드에 보조 레이블 :Entity를 붙이고
                # 그 위의 유일성 제약(인덱스)으로 시작·끝 노드를 찾는다.
                s.run(f"UNWIND $rows AS r MATCH (a:Entity {{id: r.src}}) MATCH (b:Entity {{id: r.dst}}) "
                      f"CREATE (a)-[x:`{t}`]->(b) SET x = r.props", rows=rows[i:i + batch]).consume()


def run_file(driver, name: str, params: dict) -> list[dict]:
    text = (QUERIES / name).read_text(encoding="utf-8")
    return run(driver, text, params)


def run(driver, cypher: str, params: dict) -> list[dict]:
    with driver.session(database=_database()) as s:
        res = s.run(cypher, **{k: (v.isoformat() if isinstance(v, (datetime, date)) else v)
                               for k, v in params.items()})
        return [{k: _native(v) for k, v in r.items()} for r in res]
