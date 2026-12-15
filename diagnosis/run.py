"""원인 후보 평가 실행 (책 12장).

    python -m diagnosis.run --anomaly AI-20260309-07 --at 2026-03-09T09:00:00+09:00
"""
from __future__ import annotations

import argparse

from diagnosis.candidates import generate, make_context
from diagnosis.compile import load_rules
from diagnosis.discriminate import discriminating_checks
from diagnosis.evaluate import evaluate

STATUS_KO = {"likely": "유력", "possible": "가능", "weakened": "약화", "excluded": "배제"}
STRENGTH_KO = {"strong": "강", "medium": "중", "weak": "약", None: "확인 불가"}


def assess(g, anomaly_id: str, as_known_at):
    rules = load_rules()
    ctx = make_context(g, anomaly_id, as_known_at)
    cands, unmapped = generate(ctx, rules.catalog)
    results = evaluate(cands, rules, ctx)
    checks = discriminating_checks(results, rules.catalog)
    return ctx, results, checks, unmapped


def main() -> None:
    from graph.memory import InMemoryGraph
    from pipeline.load import build
    ap = argparse.ArgumentParser()
    ap.add_argument("--anomaly", default="AI-20260309-07")
    ap.add_argument("--at", default="2026-03-09T09:00:00+09:00")
    a = ap.parse_args()
    g = InMemoryGraph(build()[0])
    ctx, results, checks, unmapped = assess(g, a.anomaly, a.at)
    cats = load_rules().catalog["categories"]
    print(f"표 12-6. {a.at} 기준 후보 평가")
    for r in results:
        sup = [f"{STRENGTH_KO[x.strength]}:{x.rule_id}" for x in r.assessments if x.direction == "support"]
        con = [f"{STRENGTH_KO[x.strength]}:{x.rule_id}" for x in r.assessments if x.direction == "contradict"]
        unk = [x.rule_id for x in r.assessments if x.direction == "unknown"]
        print(f"  {cats[r.cand.category]['label_ko']:<14} {STATUS_KO[r.status]:<4} 지지 {sup or '없음'} / 반대 {con or '없음'}"
              + (f" / 확인 불가 {unk}" if unk else ""))
    print("표 12-7. 판별 확인")
    for c in checks:
        print(f"  {c.label_ko:<28} {c.cost:<7} {'정지 필요' if c.needs_stop else '정지 불필요':<8} {c.state}")
    for u in unmapped:
        print(f"  [매핑된 원인 범주 없음] {u['started_at']:%H:%M} {u['work_type']} ({u['id']})")


if __name__ == "__main__":
    main()
