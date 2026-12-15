"""명세 → SHACL 형상 (책 3.8). 출력: ontology/generated/hanbit.shacl.ttl

식별자 형식과 사건의 필수 참여자를 검사한다. 시간 구간 배타성(C-01, C-02)은 SHACL Core로
선언할 수 없으므로 SPARQL 기반 제약으로 낸다. Property Graph 쪽에서는 적재 단계와 품질 질의가
같은 일을 한다(표 5-5).
"""
from __future__ import annotations

from pathlib import Path

import yaml

from ontology.spec import OntologySpec, load_spec, ROOT

OUT = ROOT / "generated" / "hanbit.shacl.ttl"


def render(spec: OntologySpec) -> str:
    out = ["# ontology/generated/hanbit.shacl.ttl — 손으로 고치지 않는다",
           f"@prefix hb: <{spec.base_iri}> .",
           "@prefix sh: <http://www.w3.org/ns/shacl#> .",
           "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", ""]
    for cid, pat in spec.id_patterns().items():
        out += [f"hb:{cid}Shape a sh:NodeShape ; sh:targetClass hb:{cid} ;",
                f'    sh:property [ sh:path hb:id ; sh:minCount 1 ; sh:maxCount 1 ; sh:pattern "^{pat}$" ] .']
    for e in spec.events.values():
        props = []
        for p in e.participants:
            if p.get("required"):
                role = "".join(w.capitalize() if i else w for i, w in enumerate(p["role"].split("_")))
                props.append(f"[ sh:path hb:{role} ; sh:minCount 1 ]")
        for t in e.times:
            if isinstance(t, dict) and t.get("required"):
                name = "".join(w.capitalize() if i else w for i, w in enumerate(t["name"].split("_")))
                props.append(f"[ sh:path hb:{name} ; sh:minCount 1 ; sh:datatype xsd:dateTime ]")
        if props:
            out.append(f"hb:{e.id}EventShape a sh:NodeShape ; sh:targetClass hb:{e.id} ;")
            out.append("    sh:property " + " ,\n        ".join(props) + " .")
    cons = yaml.safe_load((ROOT / "constraints.yaml").read_text(encoding="utf-8"))["constraints"]
    for c in cons:
        if c["kind"] != "temporal_exclusivity" or c["target"] != "installedIn":
            continue
        key, other = ("installedInTarget", "installedInSource") if c["key"] == "to" else ("installedInSource", "installedInTarget")
        out += ["", f"hb:{c['id'].replace('-', '')}Shape a sh:NodeShape ; sh:targetClass hb:InstalledIn ;",
                f'    sh:message "{c["id"]}: {c["statement"]}" ;',
                "    sh:sparql [ sh:select \"\"\"",
                "      SELECT $this WHERE {",
                f"        $this hb:{key} ?k ; hb:validFrom ?a1 . OPTIONAL {{ $this hb:validTo ?a2 }}",
                f"        ?o a hb:InstalledIn ; hb:{key} ?k ; hb:validFrom ?b1 . OPTIONAL {{ ?o hb:validTo ?b2 }}",
                "        FILTER($this != ?o && (!BOUND(?b2) || ?a1 < ?b2) && (!BOUND(?a2) || ?b1 < ?a2))",
                "      }\"\"\" ] ."]
    out.append("")
    return "\n".join(out)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(load_spec()), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
