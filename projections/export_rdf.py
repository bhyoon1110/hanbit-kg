"""적재 기록 → RDF 인스턴스 (부록 C-2). 협력사·고객사와 주고받을 때의 내보내기 계층.

매핑 규칙
- 노드: hbi:{id} a hb:{레이블}. 속성은 hb:{camelCase} 리터럴.
- 유효 구간이 있는 관계(valid_from을 가진 관계): 관계를 자원으로 승격한다(3.7).
  hbi:{관계}-{해시} a hb:{관계 클래스} ; hb:{관계}Source 시작 ; hb:{관계}Target 끝 ; hb:validFrom … .
- 그 밖의 관계: hbi:시작 hb:{camelCase 관계} hbi:끝 .

    python -m projections.export_rdf out/hanbit-instances.ttl
"""
from __future__ import annotations

import hashlib
import sys
from datetime import date, datetime

from rdflib import RDF, XSD, Graph, Literal, Namespace, URIRef

from graph.model import GraphRecords
from ontology.spec import load_spec

HB = Namespace(load_spec().base_iri)
HBI = Namespace("https://data.hanbit-metal.example/id/")


def camel(s: str) -> str:
    parts = s.lower().split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def _lit(v):
    if isinstance(v, datetime):
        return Literal(v.isoformat(), datatype=XSD.dateTime)
    if isinstance(v, date):
        return Literal(v.isoformat(), datatype=XSD.date)
    if isinstance(v, bool):
        return Literal(v, datatype=XSD.boolean)
    if isinstance(v, (int, float)):
        return Literal(v)
    return Literal(str(v))


def to_rdf(records: GraphRecords) -> Graph:
    g = Graph()
    g.bind("hb", HB)
    g.bind("hbi", HBI)
    node = lambda i: URIRef(HBI[i.replace(" ", "_")])
    for n in records.nodes.values():
        s = node(n.id)
        for l in n.labels:
            g.add((s, RDF.type, HB[l]))
        g.add((s, HB.id, Literal(n.id)))
        for k, v in n.props.items():
            if v is None or isinstance(v, (list, dict)):
                continue
            g.add((s, HB[camel(k)], _lit(v)))
    for e in records.edges:
        if "valid_from" in e.props:
            cls = "".join(p.capitalize() for p in e.type.lower().split("_"))
            rel = camel(e.type)
            r = URIRef(HBI[f"{cls}-{hashlib.sha1(f'{e.src}|{e.dst}|{e.get('valid_from')}'.encode()).hexdigest()[:10]}"])
            g.add((r, RDF.type, HB[cls]))
            g.add((r, HB[f"{rel}Source"], node(e.src)))
            g.add((r, HB[f"{rel}Target"], node(e.dst)))
            for k, v in e.props.items():
                if v is not None and not isinstance(v, (list, dict)):
                    g.add((r, HB[camel(k)], _lit(v)))
        else:
            g.add((node(e.src), HB[camel(e.type)], node(e.dst)))
    return g


if __name__ == "__main__":
    from pipeline.load import build
    out = sys.argv[1] if len(sys.argv) > 1 else "out/hanbit-instances.ttl"
    import pathlib
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    to_rdf(build()[0]).serialize(out, format="turtle")
    print(f"wrote {out}")
