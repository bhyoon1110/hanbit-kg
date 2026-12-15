"""메타 그래프와 영향 분석 (책 14.11, 표 14-8).

명세·질의·규칙·행동·평가·정책·프로파일·관리 기준을 노드로, 참조를 DEPENDS_ON으로 잇는다.
변경 요청의 대상에서 거꾸로 따라가 영향받는 것과 그 주인을 찾고, 다시 돌릴 평가만 고른다.

    python -m ops.change.meta ops/change/requests/CR-2026-031.yaml
"""
from __future__ import annotations

import re
import sys
from collections import deque
from pathlib import Path

import yaml

from graph.memory import InMemoryGraph
from graph.model import GraphRecords
from ontology.spec import load_spec

ROOT = Path(__file__).resolve().parents[2]
OWNERS = {"core": "data_ai_architecture", "queries": "data_ai_architecture", "rules": "reliability_engineering",
          "actions": "quality_engineering", "access": "information_security", "eval": "data_ai_architecture",
          "profiles": "reliability_engineering", "standards": "reliability_engineering"}


def build_meta() -> InMemoryGraph:
    spec = load_spec()
    r = GraphRecords()

    def el(ref, label, owner):
        r.merge_node(ref, label, ref=ref)
        r.merge_node(f"OWNER-{owner}", "Owner", role=owner)
        r.merge_edge("OWNED_BY", ref, f"OWNER-{owner}")

    def dep(a, b):
        if a in r.nodes and b in r.nodes:
            r.merge_edge("DEPENDS_ON", a, b)

    for rel in spec.relations.values():
        el(f"core.{rel.name}", "SpecElement", OWNERS["core"])
    for c in spec.classes:
        el(f"core.{c}", "SpecElement", OWNERS["core"])
    for e in spec.events:
        el(f"core.{e}", "SpecElement", OWNERS["core"])
    # 역량 질문 → 명세
    for cq in yaml.safe_load((ROOT / "cq/cq.yaml").read_text(encoding="utf-8")):
        el(cq["id"], "CompetencyQuestion", OWNERS["queries"])
        for name in cq.get("involves", []):
            rel = spec.relations.get(name)
            dep(cq["id"], f"core.{rel.name}" if rel else f"core.{name}")
    # 질의 템플릿 → 명세 (Cypher 본문에 나오는 레이블·관계 이름)
    from queries.expect import QDIR, load_case, query_text
    for p in sorted(QDIR.glob("*.yaml")):
        case = load_case(p)
        ref = f"query:{p.stem}"
        el(ref, "QueryTemplate", OWNERS["queries"])
        dep(ref, case["cq_id"])
        text = query_text(case)
        for name in set(re.findall(r"\[:?\w*:(\w+)", text)) | set(re.findall(r"\(\w*:(\w+)", text)):
            dep(ref, f"core.{name}")
        if case["cq_id"] in r.nodes:
            r.merge_edge("DEPENDS_ON", case["cq_id"], ref)    # 역량 질문의 답은 그 템플릿에 기댄다
    # 근거 규칙 → 템플릿
    from diagnosis.compile import load_rules
    for rule in load_rules().rules:
        el(rule.id, "EvidenceRule", OWNERS["rules"])
        t = rule.query.get("template")
        if t:
            dep(rule.id, t)
    # 행동 → 템플릿
    from agent.actions.compile import load_actions
    for a in load_actions().values():
        el(f"action:{a.id}", "ActionDef", OWNERS["actions"])
        for t in a.templates:
            dep(f"action:{a.id}", t)
    # 평가 사례 → 템플릿
    for p in sorted((ROOT / "eval/cases").glob("*.yaml")):
        c = yaml.safe_load(p.read_text(encoding="utf-8"))
        el(f"eval:{p.stem}", "EvalCase", OWNERS["eval"])
        if c.get("cq_id"):
            dep(f"eval:{p.stem}", c["cq_id"])
    # 관리 기준과 그래프 밖 사용처
    for p in sorted((ROOT / "ontology/standards").glob("*.yaml")):
        s = yaml.safe_load(p.read_text(encoding="utf-8"))
        el(s["id"], "ManagedStandard", OWNERS["standards"])
    for u in yaml.safe_load((ROOT / "ops/change/usages.yaml").read_text(encoding="utf-8"))["usages"]:
        el(u["id"], "ExternalUsage", u["owner"])
        dep(u["id"], u["standard"])
    for rule in load_rules().rules:
        if "ts.summarize" == rule.query.get("tool") and rule.query["args"]["channel_role"] == "vibration":
            dep(rule.id, "STD-VIB-WARN-FM")
    return InMemoryGraph(r)


def impact(meta: InMemoryGraph, targets: list[str], max_depth: int = 4) -> list[dict]:
    """impact.cypher와 같은 계산: 대상에 DEPENDS_ON*1..4로 기대는 것들, 최소 거리와 주인."""
    dist: dict[str, int] = {}
    for t in targets:
        q = deque([(t, 0)])
        while q:
            n, d = q.popleft()
            if d >= max_depth:
                continue
            for e in meta.inn(n, "DEPENDS_ON"):
                if e.src not in dist or dist[e.src] > d + 1:
                    dist[e.src] = d + 1
                    q.append((e.src, d + 1))
    out = []
    for ref, d in dist.items():
        n = meta.node(ref)
        owners = sorted({meta.node(e.dst).get("role") for e in meta.out(ref, "OWNED_BY")})
        out.append({"kind": n.label, "ref": ref, "distance": d, "owners": owners})
    return sorted(out, key=lambda x: (x["distance"], x["kind"], x["ref"]))


def selected_evaluations(rows: list[dict]) -> list[str]:
    """영향받는 것만 골라 돌린다 (14.10)."""
    return sorted(r["ref"] for r in rows if r["kind"] in ("QueryTemplate", "EvalCase", "EvidenceRule", "ActionDef"))


def main() -> None:
    cr = yaml.safe_load(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "ops/change/requests/CR-2026-031.yaml")
                        .read_text(encoding="utf-8"))
    meta = build_meta()
    rows = impact(meta, [t["ref"] for t in cr["targets"]])
    print(f"{cr['id']} {cr['title']}")
    for r in rows:
        print(f"  {r['distance']}  {r['kind']:<18} {r['ref']:<36} {', '.join(r['owners'])}")
    print("다시 돌릴 평가:", ", ".join(selected_evaluations(rows)) or "없음")


if __name__ == "__main__":
    main()
