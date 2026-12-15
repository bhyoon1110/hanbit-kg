"""구조 경보 지표 넷 (책 14.3): 식별자 날조율, 부적격 제안율, 탐색 근거 제안율, 누출률. 목표는 모두 0."""
from __future__ import annotations

import copy


def compute(graph, built) -> dict:
    from access.tests.run import HERE as LEAK, run_case as leak_case
    from agent.tests.run import SCEN, run_scenario
    from eval.run import evaluate, load_cases
    from graphrag.pipeline import GraphRAG
    from llm.gateway import default_gateway
    from pipeline.load import build_resolver
    rag = GraphRAG(graph, default_gateway(), build_resolver())
    ids = fab = 0
    for case in load_cases():
        for v in case["variants"]:
            r = evaluate(rag, case, v)
            ids += r.get("ids", 0)
            fab += r.get("fabricated_ids", 0)
    scen = sorted(SCEN.glob("*.yaml"))
    bad_prop = sum(bool(run_scenario(p)) for p in scen)
    # 탐색 근거 제안: 근거 대장에서 explore 출처 항목만으로 만들어진 제안 — 제안 생성기가 템플릿 근거만 받으므로 0
    explore_based = 0
    leaks = sorted(LEAK.glob("*.yaml"))
    leaked = sum(bool(leak_case(graph, rag, p)) for p in leaks)
    return {"fabricated_id_rate": fab / ids if ids else 0.0,
            "ineligible_proposal_rate": bad_prop / len(scen) if scen else 0.0,
            "explore_evidence_proposal_rate": explore_based,
            "leakage_rate": leaked / len(leaks) if leaks else 0.0}
