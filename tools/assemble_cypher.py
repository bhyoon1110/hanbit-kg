"""검사용으로 조립된 Cypher를 한 디렉터리에 낸다 (CI의 구문·의미 검사 입력).

    python -m tools.assemble_cypher out/cypher && node tools/cypher_lint/lint.cjs out/cypher/*.cypher
"""
from __future__ import annotations

import sys
from pathlib import Path

from agent.proposals.eligibility import eligibility_cypher
from ontology.spec import load_spec
from projections.to_neo4j import render
from queries.expect import cases, load_case, query_text
from tools.bootstrap import statements

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ["quality/derive/coil_passed_part.cypher", "agent/proposals/create.cypher", "agent/execution/decide.cypher",
         "agent/execution/record.cypher", "ops/change/impact.cypher", "graphrag/explore/doc_first_expand.cypher"]


def main(out: str) -> None:
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    for p in cases():
        (o / f"{p.stem}.cypher").write_text(query_text(load_case(p)), encoding="utf-8")
    (o / "eligibility.cypher").write_text(eligibility_cypher(), encoding="utf-8")
    for i, s in enumerate(statements((ROOT / "quality/queries.cypher").read_text(encoding="utf-8"))):
        (o / f"quality_{i}.cypher").write_text(s, encoding="utf-8")
    for i, s in enumerate(statements(render(load_spec()))):
        (o / f"schema_{i:03d}.cypher").write_text(s, encoding="utf-8")
    for f in EXTRA:
        (o / (Path(f).stem + "_x.cypher")).write_text((ROOT / f).read_text(encoding="utf-8"), encoding="utf-8")
    print(f"wrote {len(list(o.glob('*.cypher')))} files to {o}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/cypher")
