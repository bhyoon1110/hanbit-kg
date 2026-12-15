import os
from datetime import datetime, timedelta, timezone

import pytest

KST = timezone(timedelta(hours=9))


def kst(s: str) -> datetime:
    return datetime.fromisoformat(s if "+" in s else s + "+09:00")


@pytest.fixture(scope="session")
def built():
    from pipeline.load import build
    return build()


@pytest.fixture(scope="session")
def graph(built):
    from graph.memory import InMemoryGraph
    return InMemoryGraph(built[0])


@pytest.fixture(scope="session")
def neo4j_driver(built):
    if not os.environ.get("NEO4J_URI"):
        pytest.skip("NEO4J_URI not set — Neo4j parity tests run in CI")
    from graph import neo4j_backend as nb
    from tools.bootstrap import statements
    from projections.to_neo4j import render
    from ontology.spec import load_spec
    drv = nb.connect()
    nb.clear(drv)
    with drv.session() as s:
        for st in statements(render(load_spec())):
            s.run(st).consume()
    nb.load(built[0], drv)
    yield drv
    drv.close()
