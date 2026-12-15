"""역량 질문마다 명세 위의 경로를 검사한다 (책 5.10). 데이터가 한 건도 없어도 돌아간다.

세 검사는 2부 4.11절 "실패의 세 가지 형태" — 대상 없음·관계 없음·시간 없음 — 와 하나씩 대응한다.

    python -m tools.check_cq_paths
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

from ontology.spec import OntologySpec, load_spec

CQ_FILE = Path(__file__).resolve().parents[1] / "cq" / "cq.yaml"


@dataclass
class CompetencyQuestion:
    id: str
    involves: list[str]
    requires: list[str]
    start: list[str]
    answer: str
    status: str

    def start_types(self) -> list[str]:
        return self.start

    def answer_type(self) -> str:
        return self.answer


@dataclass(frozen=True)
class Finding:
    cq_id: str
    kind: str
    detail: str


def load_cqs(path: Path = CQ_FILE) -> list[CompetencyQuestion]:
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [CompetencyQuestion(r["id"], r.get("involves", []), r.get("requires", []),
                               r["start"], r["answer"], r.get("status", "covered")) for r in rows]


def _is_temporal(spec: OntologySpec, via: str) -> bool:
    if "." in via:          # 사건의 참여자 역할: 사건 자체가 시각을 가진다
        return True
    return spec.relation(via).temporal == "interval"


def check(cq: CompetencyQuestion, spec: OntologySpec) -> list[Finding]:
    findings = []
    # 1. 대상 없음: involves의 모든 종류가 명세에 있는가
    for name in cq.involves:
        if not spec.has_type_or_relation(name):
            findings.append(Finding(cq.id, "missing_type", name))
    # 2. 관계 없음: 출발 종류에서 답의 종류까지 명세 그래프로 도달하는가
    path = spec.schema_graph().shortest_path(cq.start_types(), cq.answer_type(), allowed=cq.involves)
    if path is None:
        findings.append(Finding(cq.id, "no_path", f"{cq.start_types()} → {cq.answer_type()}"))
    # 3. 시간 없음: 시점 복원이 필요한 질문의 경로에 구간 없는 관계가 섞였는가
    if "point_in_time" in cq.requires and path:
        for rel in path.relations:
            if not _is_temporal(spec, rel):
                findings.append(Finding(cq.id, "non_temporal_on_path", rel))
    return findings


def main() -> int:
    spec = load_spec()
    bad = 0
    for cq in load_cqs():
        f = check(cq, spec)
        mark = "blocked" if cq.status == "blocked" else ("OK" if not f else "FAIL")
        print(f"{cq.id:<24} {mark:<8} " + "; ".join(f"{x.kind}:{x.detail}" for x in f))
        if f and cq.status != "blocked":
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
