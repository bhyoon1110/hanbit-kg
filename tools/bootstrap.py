"""빈 그래프 DB에 명세에서 생성한 제약과 인덱스를 적용한다 (책 5.10).

    NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=hanbit-kg python -m tools.bootstrap
"""
from __future__ import annotations

from projections.to_neo4j import OUT, main as regenerate
from graph.neo4j_backend import connect


def statements(text: str) -> list[str]:
    body = "\n".join(l for l in text.splitlines() if not l.strip().startswith("//"))
    return [s.strip() for s in body.split(";") if s.strip()]


def main() -> None:
    regenerate()
    driver = connect()
    with driver.session() as s:
        for stmt in statements(OUT.read_text(encoding="utf-8")):
            s.run(stmt)
    print("schema applied")


if __name__ == "__main__":
    main()
