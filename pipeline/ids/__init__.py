"""대리 식별자 대장 (6.5). 원천 키 → 대리 식별자. 한 번 부여하면 바뀌지 않는다.

책은 sqlite 파일(pipeline/ids/fl.sqlite)을 쓰지만 저장소는 검토하기 쉽게 CSV로 둔다.
새 원천 키가 오면 결정적인 새 식별자를 만들어 대장에 추가한다.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

REGISTRY = Path(__file__).resolve().parent / "fl_registry.csv"
_ALPH = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"   # Crockford base32 (ULID의 글자)


class SurrogateRegistry:
    def __init__(self, path: Path = REGISTRY):
        self.path = path
        self.map: dict[tuple[str, str], str] = {}
        self.added: list[tuple[str, str, str]] = []
        if path.exists():
            with path.open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    self.map[(r["FLOC_ID"], r["VALID_FROM"])] = r["FL_ID"]

    def get_or_assign(self, floc_id: str, valid_from: str) -> str:
        k = (floc_id, valid_from)
        if k not in self.map:
            h = int(hashlib.sha1(f"{floc_id}|{valid_from}".encode()).hexdigest(), 16)
            sid = "FL-" + "".join(_ALPH[(h >> (5 * i)) & 31] for i in range(6))
            self.map[k] = sid
            self.added.append((floc_id, valid_from, sid))
        return self.map[k]

    def lookup(self, floc_id: str) -> str | None:
        for (code, _), sid in self.map.items():
            if code == floc_id:
                return sid
        return None
