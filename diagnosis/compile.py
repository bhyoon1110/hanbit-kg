"""규칙 적재와 검사 (책 12.10). rationale과 author는 필수, excludes는 strong 반대 근거에만."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REQUIRED = ("category", "query", "when", "direction", "accept_assertions", "rationale", "author", "owner")


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    query: dict
    when: str
    direction: str
    strength: str | None
    excludes: bool
    accept_assertions: tuple
    rationale: str
    author: str
    owner: str
    check: str | None = None
    valid_from: date | None = None


@dataclass
class RuleSet:
    rules: list[Rule]
    catalog: dict

    def for_category(self, category: str, profile=None) -> list[Rule]:
        return [r for r in self.rules if r.category in (category, "*")]


def load_rules() -> RuleSet:
    catalog = yaml.safe_load((HERE / "categories.yaml").read_text(encoding="utf-8"))
    rules = []
    for p in sorted((HERE / "rules").glob("*.yaml")):
        for rid, r in yaml.safe_load(p.read_text(encoding="utf-8"))["rules"].items():
            missing = [k for k in REQUIRED if k not in r]
            if missing:
                raise ValueError(f"{rid}: missing {missing}")
            if r.get("excludes") and not (r["direction"] == "contradict" and r.get("strength") == "strong"):
                raise ValueError(f"{rid}: excludes requires a strong contradicting rule")
            if r["category"] != "*" and r["category"] not in catalog["categories"]:
                raise ValueError(f"{rid}: unknown category {r['category']}")
            if r.get("check") and r["check"] not in catalog["checks"]:
                raise ValueError(f"{rid}: unknown check {r['check']}")
            compile(r["when"], rid, "eval")       # 구문 검사
            rules.append(Rule(rid, r["category"], r["query"], r["when"], r["direction"], r.get("strength"),
                              bool(r.get("excludes")), tuple(r["accept_assertions"]), r["rationale"], r["author"],
                              r["owner"], r.get("check"), r.get("valid_from")))
    return RuleSet(rules, catalog)
