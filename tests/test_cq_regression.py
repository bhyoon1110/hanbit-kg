"""역량 질문 회귀 테스트 — 메모리 그래프 + 오라클 (7.10, 부록 C-4)."""
import pytest

from queries import oracle
from queries.expect import cases, check, load_case


@pytest.mark.parametrize("path", cases(), ids=lambda p: p.stem)
def test_case(graph, path):
    case = load_case(path)
    rows = oracle.run(graph, case["cq_id"], case["params"])
    assert check(rows, case["expect"]) == []


def test_twelve_is_the_answer_to_a_different_question(graph):
    """7.5: 열두 개는 틀린 숫자가 아니라 CQ-03의 답이고, 표 7-3의 held 행과 같다."""
    held = {r["coil_id"] for r in oracle.cq11(graph, "AI-20260309-07", "2026-03-09T09:00:00+09:00")
            if r["state_at"] == "held"}
    cq03 = {r["coil_id"] for r in oracle.cq03(graph, "PU-FM-06", **{
        "windowFrom": "2026-03-09T06:41:00+09:00", "windowTo": "2026-03-09T08:10:00+09:00",
        "asKnownAt": "2026-03-09T09:00:00+09:00"})}
    assert held == cq03 and len(held) == 12


def test_truth_file_agrees(graph):
    import yaml
    from pathlib import Path
    truth = yaml.safe_load((Path(__file__).parents[1] / "data/truth.yaml").read_text(encoding="utf-8"))
    rows = oracle.cq11(graph, "AI-20260309-07", "2026-03-09T09:00:00+09:00")
    t = truth["cq11_at_0900"]
    assert len(rows) == t["rows"]
    assert sorted(r["coil_id"] for r in rows if r["boundary"]) == sorted(t["boundary_coils"])
