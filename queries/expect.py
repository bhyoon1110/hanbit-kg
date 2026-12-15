"""기대 결과 검사 — queries/*.yaml의 expect 블록 (책 7.10)."""
from __future__ import annotations

from pathlib import Path

import yaml

QDIR = Path(__file__).resolve().parent


def load_case(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def cases() -> list[Path]:
    return sorted(QDIR.glob("*.yaml"))


def query_text(case: dict) -> str:
    q = case["query"]
    parts = q if isinstance(q, list) else [q]
    return "\n".join((QDIR / p).read_text(encoding="utf-8") for p in parts)


def _match(v, want) -> bool:
    if isinstance(want, dict) and "not" in want:
        return v != want["not"]
    if isinstance(want, list) and isinstance(v, list):
        return sorted(map(str, v)) == sorted(map(str, want))
    return v == want


def _ids(rows: list[dict]) -> set[str]:
    out = set()
    for r in rows:
        for v in r.values():
            if isinstance(v, str):
                out.add(v)
    return out


def check(rows: list[dict], expect: dict) -> list[str]:
    errs = []
    if "row_count" in expect and len(rows) != expect["row_count"]:
        errs.append(f"row_count {len(rows)} != {expect['row_count']}")
    for cw in expect.get("count_where", []):
        cw = dict(cw)
        n = cw.pop("count")
        got = sum(1 for r in rows if all(_match(r.get(k), v) for k, v in cw.items()))
        if got != n:
            errs.append(f"count_where {cw}: {got} != {n}")
    ids = _ids(rows)
    for x in expect.get("must_include", []):
        if x not in ids:
            errs.append(f"missing {x}")
    for x in expect.get("must_exclude", []):
        if x in ids:
            errs.append(f"unexpected {x}")
    for want in expect.get("must_include_rows", []):
        if not any(all(_match(r.get(k), v) for k, v in want.items()) for r in rows):
            errs.append(f"no row matching {want}")
    for col in expect.get("must_contain_columns", []):
        if rows and col not in rows[0]:
            errs.append(f"missing column {col}")
    for col, n in (expect.get("totals") or {}).items():
        got = len({x for r in rows for x in r.get(col) or []})
        if got != n:
            errs.append(f"total distinct {col}: {got} != {n}")
    return errs
