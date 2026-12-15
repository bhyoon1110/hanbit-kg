"""명세 → Neo4j 스키마 (책 5.10). 출력: ontology/generated/neo4j_schema.cypher

생성된 파일은 손으로 고치지 않는다. 고칠 것이 있으면 명세를 고치고 다시 생성한다.
"""
from __future__ import annotations

import re
from pathlib import Path

from ontology.spec import OntologySpec, load_spec

OUT = Path(__file__).resolve().parents[1] / "ontology" / "generated" / "neo4j_schema.cypher"


def _short(label: str) -> str:
    special = {"FunctionalLocation": "fl", "AnomalyInterval": "anomaly", "Part": "part"}
    return special.get(label, re.sub(r"(?<!^)(?=[A-Z])", "_", label).lower())


def render(spec: OntologySpec) -> str:
    lines = [
        "// ontology/generated/neo4j_schema.cypher — 손으로 고치지 않는다",
        f"// 생성 원천: ontology/core.yaml v{spec.version}, events.yaml, constraints.yaml, modules/*",
        "// 재생성: python -m projections.to_neo4j",
        "",
        "// 식별자 유일 (표 5-5 첫 줄)",
        "// :Entity는 적재기가 모든 노드에 붙이는 보조 레이블이다. 레이블을 가로질러 id가 유일하다.",
        "CREATE CONSTRAINT entity_id IF NOT EXISTS",
        "  FOR (n:Entity) REQUIRE n.id IS UNIQUE;",
    ]
    labels = [c.id for c in spec.classes.values() if not c.abstract] + list(spec.events)
    labels.append("Alias")
    seen = set()
    for label in labels:
        if label in seen:
            continue
        seen.add(label)
        if label == "Alias":
            # 별칭 노드의 id는 (표기, 출처 시스템, 유효 시작, 대상)에서 유도한다 — 같은 표기가 여러 번 나온다(6.8)
            lines += ["CREATE INDEX alias_key IF NOT EXISTS",
                      "  FOR (n:Alias) ON (n.notation, n.source_system);"]
            continue
        lines += [f"CREATE CONSTRAINT {_short(label)}_id IF NOT EXISTS",
                  f"  FOR (n:{label}) REQUIRE n.id IS UNIQUE;"]
    lines += ["", "// 사건 시각 인덱스"]
    for e in spec.events.values():
        for t in e.times:
            name = t["name"] if isinstance(t, dict) else t
            if name in ("started_at", "onset_estimated", "judged_at", "observed_at"):
                lines += [f"CREATE INDEX {_short(e.id)}_{name.split('_')[0]} IF NOT EXISTS",
                          f"  FOR (n:{e.id}) ON (n.{name});"]
    lines += ["", "// 구간 관계 인덱스 — 시점 질의(7.4)의 첫 걸음"]
    for r in spec.relations.values():
        if r.temporal == "interval":
            cols = "r.valid_from, r.valid_to" + (", r.recorded_at" if r.bitemporal else "")
            lines += [f"CREATE INDEX {r.name.lower()}_validity IF NOT EXISTS",
                      f"  FOR ()-[r:{r.name}]-() ON ({cols});"]
    lines += ["", "// 별칭 해석(6.8)", "CREATE INDEX alias_notation IF NOT EXISTS", "  FOR (n:Alias) ON (n.notation);",
              "", "// 문서 청크 전문 검색(9.4)",
              "CREATE FULLTEXT INDEX chunk_text IF NOT EXISTS FOR (n:Chunk) ON EACH [n.text];", ""]
    return "\n".join(lines)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(load_spec()), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
