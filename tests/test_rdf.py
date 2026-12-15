"""부록 C-2: RDF 투영과 SPARQL. rdflib가 있을 때만."""
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
SP = Path(__file__).parents[1] / "projections/sparql"


@pytest.fixture(scope="module")
def rdf(built):
    from projections.export_rdf import to_rdf
    return to_rdf(built[0])


def q(rdf, name):
    return list(rdf.query((SP / name).read_text(encoding="utf-8")))


def test_all_sparql_parse():
    from rdflib.plugins.sparql import prepareQuery
    for p in sorted(SP.glob("*.rq")):
        prepareQuery(p.read_text(encoding="utf-8"))


def test_s01_s02_s03_s10(rdf):
    parts = {str(r.part) for r in q(rdf, "S-01.rq")}
    assert "PT-SKF-4417" in parts
    assert len(q(rdf, "S-02.rq")) == 47
    assert int(q(rdf, "S-03.rq")[0].n) == 12
    assert q(rdf, "S-10.rq") == []
