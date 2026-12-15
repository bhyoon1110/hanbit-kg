"""4부: 게이트웨이·계약·검증기, Graph-RAG 파이프라인 (8·9장)."""
import pytest

from llm.contract import Claim, ClaimKind, EvidenceRef, GroundedAnswer
from llm.ledger import EvidenceLedger
from llm.verify import verify


def _ledger():
    led = EvidenceLedger()
    lid = led.record("graph", "CQ-03", {}, {"rows": [{"coil_id": "HR-26-0309-0333", "n": 12}]}, assertion="observed")
    return led, lid


def test_verifier_rejects_fabricated_identifier():
    led, lid = _ledger()
    ans = GroundedAnswer(status="answered", claims=[
        Claim(text="보류 대상은 HR-26-0309-0999 입니다", kind=ClaimKind.OBSERVED, evidence=[EvidenceRef(ledger_id=lid)])])
    kinds = [p.kind for p in verify(ans, led).problems]
    assert kinds == ["unknown_identifier"]


def test_verifier_requires_evidence_and_existing_refs():
    led, _ = _ledger()
    ans = GroundedAnswer(status="answered", claims=[
        Claim(text="베어링은 열화되면 진동이 오른다", kind=ClaimKind.GENERAL),
        Claim(text="두께 편차는 12개다", kind=ClaimKind.OBSERVED),
        Claim(text="두께 편차는 12개다", kind=ClaimKind.OBSERVED, evidence=[EvidenceRef(ledger_id="E-99")])])
    kinds = sorted(p.kind for p in verify(ans, led).problems)
    assert kinds == ["dangling_evidence", "unsupported_claim"]


def test_number_check_catches_wrong_count():
    from graphrag.assemble.numbers import verify_numbers
    led, lid = _ledger()
    ans = GroundedAnswer(status="answered", claims=[
        Claim(text="두께 편차는 13개다", kind=ClaimKind.OBSERVED, evidence=[EvidenceRef(ledger_id=lid)])])
    assert [p.kind for p in verify_numbers(ans, led)] == ["unsupported_number"]


def test_verify_patterns_match_spec_id_patterns():
    import re
    from llm.verify import ID_PATTERNS
    from ontology.spec import load_spec
    pats = load_spec().id_patterns()
    for cls, example in [("FunctionalLocation", "FL-01HQZ3-DS"), ("Part", "PT-SKF-4417"),
                         ("Channel", "CH-HIST-L2_R6_DS_VIB"), ("Coil", "HR-26-0309-0341-1"), ("Order", "SO-20260301")]:
        assert re.fullmatch(pats[cls], example)
        assert any(p.fullmatch(example) for p in ID_PATTERNS.values()), example


@pytest.fixture(scope="module")
def rag(graph):
    from graphrag.pipeline import GraphRAG
    from llm.gateway import default_gateway
    from pipeline.load import build_resolver
    return GraphRAG(graph, default_gateway(), build_resolver())


def test_eval_cases_pass_with_offline_client(rag):
    from eval.run import evaluate, load_cases
    for case in load_cases():
        for v in case["variants"]:
            r = evaluate(rag, case, v)
            for k in ("entry_ok", "route_ok", "answer_ok", "status_ok", "verified"):
                assert r.get(k, True), (v, k, r)
            assert r.get("fabricated_ids", 0) == 0


def test_answer_counts_come_from_code(rag):
    r = rag.answer("6번 스탠드 진동 때 지나간 코일 중에 보류 범위는 어디까지야?", "2026-03-09T09:00:00+09:00")
    assert r.cq_id == "CQ-11" and len(r.table) == 51
    text = r.text()
    for n in ("51개", "4개", "12개", "9개", "27개", "3개"):
        assert n in text
    assert any(e.source == "derived" for e in r.ledger.entries())     # 집계도 대장 항목


def test_ambiguous_vernacular_asks_back(rag):
    r = rag.answer("6번 압연기 진동 건 두께 편차 제품", "2026-03-09T09:00:00+09:00")
    assert r.status == "ask" and "CU-PLC3-06" in r.follow_up and "FL-01HQZ3" in r.follow_up


def test_degraded_mode_when_provider_down(graph):
    """14.4: 공급자 장애 — 지어내지 않고 축소 모드로."""
    from graphrag.pipeline import GraphRAG
    from llm.clients.offline import OfflineClient
    from llm.gateway import Gateway
    from pipeline.load import build_resolver
    rag = GraphRAG(graph, Gateway(OfflineClient(fail=True)), build_resolver())
    r = rag.answer("6번 스탠드 진동 영향 코일", "2026-03-09T09:00:00+09:00")
    assert r.status == "degraded" and r.answer is None


def test_timeseries_summary_matches_scene():
    from datetime import datetime
    from graphrag.timeseries.summary import summarize
    s = summarize("CH-HIST-L2_R6_DS_VIB", datetime.fromisoformat("2026-03-09T06:41:00+09:00"),
                  datetime.fromisoformat("2026-03-09T08:10:00+09:00"))
    assert s.peak > s.baseline_p95 and s.rise_at.strftime("%H:%M") >= "06:41"
