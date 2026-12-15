"""명세 → OWL/RDF Turtle (책 3.7, 5.6). 출력: ontology/generated/hanbit.ttl

운영 그래프는 Property Graph다(5.5). 이 투영은 협력사·고객사와 의미를 주고받을 때 쓸
내보내기 계층의 어휘다. 구간 관계는 RDF에서 관계를 노드로 승격해 표현한다(3.7).
"""
from __future__ import annotations

from pathlib import Path

from ontology.spec import OntologySpec, load_spec

OUT = Path(__file__).resolve().parents[1] / "ontology" / "generated" / "hanbit.ttl"


def _lit(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip() + '"@ko'


def render(spec: OntologySpec) -> str:
    out = [
        "# ontology/generated/hanbit.ttl — 손으로 고치지 않는다",
        f"@prefix hb:   <{spec.base_iri}> .",
        "@prefix owl:  <http://www.w3.org/2002/07/owl#> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .",
        "",
        f"<{spec.base_iri.rstrip('#')}> a owl:Ontology ; owl:versionInfo \"{spec.version}\" .",
        "",
    ]
    for c in spec.classes.values():
        out.append(f"hb:{c.id} a owl:Class ;")
        if c.extends:
            out.append(f"    rdfs:subClassOf hb:{c.extends} ;")
        if c.definition:
            out.append(f"    rdfs:comment {_lit(c.definition)} ;")
        out.append(f"    rdfs:label {_lit(c.label or c.id)} .")
    out.append("")
    for e in spec.events.values():
        out.append(f"hb:{e.id} a owl:Class ; rdfs:subClassOf hb:Event ; rdfs:label {_lit(e.label)} .")
    out.append("hb:Event a owl:Class .")
    out.append("")
    for r in spec.relations.values():
        if r.temporal == "interval":
            # 구간이 있는 관계는 사건처럼 노드로 승격한 클래스 + 두 속성으로 투영한다
            cls = r.id[0].upper() + r.id[1:]
            out.append(f"hb:{cls} a owl:Class ; rdfs:label {_lit(r.label + ' (구간)')} .")
            out.append(f"hb:{r.id}Source a owl:ObjectProperty ; rdfs:domain hb:{cls} .")
            out.append(f"hb:{r.id}Target a owl:ObjectProperty ; rdfs:domain hb:{cls} .")
        else:
            dom = " ".join(f"hb:{d}" for d in r.domain)
            rng = " ".join(f"hb:{g}" for g in r.range)
            out.append(f"hb:{r.id} a owl:ObjectProperty ; rdfs:label {_lit(r.label)} ;")
            out.append(f"    rdfs:domain [ owl:unionOf ( {dom} ) ] ; rdfs:range [ owl:unionOf ( {rng} ) ] .")
    out += ["", "hb:validFrom a owl:DatatypeProperty ; rdfs:range xsd:dateTime .",
            "hb:validTo a owl:DatatypeProperty ; rdfs:range xsd:dateTime .",
            "hb:recordedAt a owl:DatatypeProperty ; rdfs:range xsd:dateTime .", ""]
    return "\n".join(out)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(load_spec()), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
