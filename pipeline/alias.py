# pipeline/alias.py — 별칭 해석기 (책 4.10). 6장 엔터티 해석의 규칙 기반 1단계.
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))


class AmbiguousAlias(Exception):
    def __init__(self, notation: str, candidates: list["Alias"]):
        self.notation, self.candidates = notation, candidates
        super().__init__(
            f"{notation!r} maps to {len(candidates)} targets: "
            + ", ".join(f"{c.target_type}:{c.target_id}" for c in candidates)
        )


@dataclass(frozen=True)
class Alias:
    notation: str
    source_system: str
    target_id: str
    target_type: str
    valid_from: datetime | None
    valid_to: datetime | None
    evidence: str
    assertion: str

    def active_at(self, t: datetime) -> bool:
        if self.valid_from and t < self.valid_from:
            return False
        if self.valid_to and t >= self.valid_to:
            return False
        return True


class AliasResolver:
    def __init__(self, aliases: list[Alias]):
        self.aliases = list(aliases)
        self._by_notation: dict[str, list[Alias]] = {}
        for a in aliases:
            self._by_notation.setdefault(a.notation.strip().lower(), []).append(a)

    def resolve(
        self,
        notation: str,
        *,
        at: datetime | None = None,
        source_system: str | None = None,
        expect_type: str | None = None,
    ) -> Alias:
        t = at or datetime.now(timezone.utc)
        cands = [a for a in self._by_notation.get(notation.strip().lower(), [])
                 if a.active_at(t)]
        if source_system:
            cands = [a for a in cands if a.source_system == source_system]
        if expect_type:
            cands = [a for a in cands if a.target_type == expect_type]

        # (저장소 추가) 같은 대상을 가리키는 중복 행은 하나로 본다. 모호함은 대상이 둘 이상일 때다.
        cands = list({(a.target_type, a.target_id): a for a in reversed(cands)}.values())[::-1]

        if not cands:
            raise KeyError(f"unresolved notation: {notation!r} at {t.isoformat()}")
        if len(cands) > 1:
            raise AmbiguousAlias(notation, cands)
        return cands[0]

    # ---- 저장소에서 더한 편의 함수 ----
    def try_resolve(self, notation: str, **kw) -> Alias | None:
        try:
            return self.resolve(notation, **kw)
        except (KeyError, AmbiguousAlias):
            return None

    def notations(self) -> list[str]:
        return sorted({a.notation for a in self.aliases}, key=len, reverse=True)


def _parse_when(s: str, *, end: bool = False) -> datetime | None:
    s = (s or "").strip()
    if not s:
        return None
    if "T" in s:
        return datetime.fromisoformat(s)
    d = date.fromisoformat(s)
    # 날짜만 적힌 유효 종료일은 그날 하루를 포함한다 (2019-03-31 → 2019-04-01 00:00 제외)
    if end:
        d = d + timedelta(days=1)
    return datetime.combine(d, time(0), KST)


def read_alias_csv(path: Path) -> list[Alias]:
    out = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            vt = (r.get("valid_to") or "").strip()
            # 명세의 시드는 2019-03-31(마지막 유효일)처럼 포함 종료일로 적는다
            out.append(Alias(r["notation"], r["source_system"], r["target_id"], r["target_type"],
                             _parse_when(r.get("valid_from", "")), _parse_when(vt, end=bool(vt) and "T" not in vt),
                             r.get("evidence", ""), r.get("assertion", "asserted")))
    return out
