# agent/schema_card/build.py — core.yaml에서 생성하는 스키마 설명 (책 10.8)
# 탐색 모드의 모델이 보는 유일한 스키마. 노출 목록(13장 access/exposed.py)에 없는 종류는 싣지 않는다.
from __future__ import annotations

from ontology.spec import OntologySpec


def build_schema_card(spec: OntologySpec, exposed: set[str] | None) -> str:
    lines = ["# 노드 라벨"]
    for cls in spec.classes.values():
        if cls.abstract or (exposed is not None and cls.id not in exposed):
            continue
        props = ", ".join(f"{k}: {v}" for k, v in cls.properties.items())
        lines.append(f"- :{cls.id} {{id, {props}}} — {cls.definition or cls.label}".replace("{id, }", "{id}"))
    for ev in spec.events.values():
        if exposed is not None and ev.id not in exposed:
            continue
        roles = ", ".join(f"{p['role'].upper()}→{'|'.join(p['types'])}" for p in ev.participants)
        lines.append(f"- :{ev.id} (사건) — {ev.label}. 참여자 관계: {roles}")
    lines.append("# 관계")
    for rel in spec.relations.values():
        if rel.derived:
            continue
        if exposed is not None and not (set(rel.domain) & exposed and set(rel.range) & exposed):
            continue
        t = " [valid_from, valid_to]" if rel.temporal == "interval" else ""
        t += " [recorded_at 필수 조건]" if rel.bitemporal else ""
        lines.append(f"- (:{'|'.join(rel.domain)})-[:{rel.name}]->(:{'|'.join(rel.range)}){t} — {rel.label}")
    lines.append("# 시간 규칙")
    lines += [f"- {r}" for r in spec.temporal_conventions]
    return "\n".join(lines)


if __name__ == "__main__":
    from ontology.spec import load_spec
    print(build_schema_card(load_spec(), None))
