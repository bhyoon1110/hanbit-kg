# access/exposed.py — 스키마 카드 노출 목록 (책 13.9, 10.8)
from __future__ import annotations

from access.scope import POLICY
from ontology.spec import OntologySpec


def exposed_labels(spec: OntologySpec, principal) -> set[str]:
    out = set()
    for name in spec.node_types():
        rule = POLICY["labels"].get(name, POLICY["default"])
        if isinstance(rule, dict) and rule.get("hidden"):
            continue
        if principal.kind == "vendor" and name not in ("FunctionalLocation", "Part", "DocumentVersion", "Document",
                                                       "Clause", "Chunk", "WorkExecution"):
            continue
        out.add(name)
    return out
