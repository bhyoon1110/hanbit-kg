"""후보 평가 실험 (책 12.14, 표 12-11).

    python -m diagnosis.eval.run
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

from diagnosis.run import assess


def run_case(g, c) -> list[str]:
    ctx, results, checks, unmapped = assess(g, c["anomaly"], c["as_known_at"])
    got = {r.cand.category: r.status for r in results}
    errs = [f"{k}: {got.get(k)} != {v}" for k, v in c["expect"].items() if got.get(k) != v]
    if c.get("expect_checks_first") and (not checks or checks[0].check_id != c["expect_checks_first"]):
        errs.append(f"first check {checks[0].check_id if checks else None}")
    for ch in c.get("expect_no_record", []):
        if not any(x.check_id == ch and x.state == "no_record" for x in checks):
            errs.append(f"{ch} not no_record")
    for wt in c.get("expect_unmapped", []):
        if not any(u["work_type"] == wt for u in unmapped):
            errs.append(f"{wt} not shown as unmapped")
    for cat, rule in (c.get("expect_rule_added") or {}).items():
        r = next(x for x in results if x.cand.category == cat)
        if rule not in {a.rule_id for a in r.assessments}:
            errs.append(f"{cat}: {rule} missing")
    return errs


def main() -> int:
    from graph.memory import InMemoryGraph
    from pipeline.load import build
    g = InMemoryGraph(build()[0])
    cases = yaml.safe_load((Path(__file__).parent / "cases.yaml").read_text(encoding="utf-8"))
    agree = total = 0
    bad = 0
    for c in cases:
        errs = run_case(g, c)
        n = len(c["expect"])
        agree += n - sum(1 for e in errs if ":" in e and "!=" in e)
        total += n
        print(f"{c['anomaly']} @ {c['as_known_at']}: {'OK' if not errs else '; '.join(errs)}")
        bad += bool(errs)
    print(f"표 12-11. 후보 상태 일치 {agree}/{total} (전문가 판단 대비)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
