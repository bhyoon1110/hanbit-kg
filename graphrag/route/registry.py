# graphrag/route/registry.py — 템플릿 레지스트리 (책 9.9)
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from queries.expect import QDIR, load_case

ROOT = Path(__file__).resolve().parents[2]

# 각 템플릿이 받는 매개변수와, 진입점 종류에서 매개변수를 채우는 규칙
PARAM_FROM_ENTRY = {
    "CQ-01": {"standId": ["FunctionalLocation"]},
    "CQ-02": {"unitId": ["ProcessUnit"]},
    "CQ-03": {"unitId": ["ProcessUnit"]},
    "CQ-04": {"scopeId": ["FunctionalLocation"]},
    "CQ-05": {"locationId": ["FunctionalLocation"]},
    "CQ-06": {"locationId": ["FunctionalLocation"]},
    "CQ-07": {"channelId": ["Channel"]},
    "CQ-08": {"locationId": ["FunctionalLocation"]},
    "CQ-10": {"standId": ["FunctionalLocation"]},
    "CQ-11": {"anomalyId": ["AnomalyInterval"]},
    "Q-VENDOR-EARLY-ANOMALY": {},
    "Q-POLICY-IMPACT": {"docId": ["Document"]},
}


@dataclass(frozen=True)
class Template:
    cq_id: str               # cq.yaml의 ID (CQ-01 ...)
    question: str            # 사람이 읽는 질문 문장 (cq.yaml)
    answer_shape: str        # id_list / count / path / table ...
    params: dict             # 이름 → 진입점에서 채울 수 있는 객체 라벨
    defaults: dict           # 검증된 기대 결과 파일의 매개변수 (재현용 기본값)
    query_path: tuple        # queries/의 Cypher 파일
    tool: str = "graph"


def shape_of(answer_shape: str) -> str:
    s = answer_shape.split("<")[0]
    return {"list": "id_list", "entity": "entity", "count": "count", "boolean_with_list": "id_list"}.get(s, "table")


def load_registry() -> dict[str, Template]:
    cqs = yaml.safe_load((ROOT / "cq/cq.yaml").read_text(encoding="utf-8"))   # 4.7절: 최상위가 목록
    queries = {}
    for p in sorted(QDIR.glob("*.yaml")):
        c = load_case(p)
        queries.setdefault(c["cq_id"], c)          # 첫 기대 결과 파일이 그 템플릿의 기본형
    out = {}
    for c in cqs:
        cid = "Q-POLICY-IMPACT" if c["id"] == "Q-POLICY-IMPACT" else c["id"]
        if c.get("status") == "covered" and cid in queries:
            q = queries[cid]
            out[cid] = Template(cid, c["question"], shape_of(c["answer_shape"]), PARAM_FROM_ENTRY.get(cid, {}),
                                dict(q["params"]), tuple(q["query"] if isinstance(q["query"], list) else [q["query"]]))
    # 정책 영향 템플릿은 cq.yaml이 아니라 13장에서 등록된다
    if "Q-POLICY-IMPACT" in queries and "Q-POLICY-IMPACT" not in out:
        q = queries["Q-POLICY-IMPACT"]
        out["Q-POLICY-IMPACT"] = Template("Q-POLICY-IMPACT", "정책 개정이 영향을 주는 시스템·절차·계약·역할",
                                          "table", PARAM_FROM_ENTRY["Q-POLICY-IMPACT"], dict(q["params"]),
                                          (q["query"],))
    return out


def render_menu(registry: dict[str, Template]) -> str:
    return "\n".join(f"- {t.cq_id}: {t.question} (답: {t.answer_shape}; 매개변수: {', '.join(t.defaults)})"
                     for t in registry.values())
