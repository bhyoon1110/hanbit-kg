"""교체 사건별 특징 표 (책 15.6 학습). 각 특징은 교체 시점에 알 수 있던 정보만으로 계산한다."""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "data/sources/extend/roll_changes_3y.csv"


def feature_table(as_known_at: datetime | None = None) -> list[dict]:
    rows = []
    with SRC.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ts = datetime.fromisoformat(r["TS"])
            if as_known_at and ts > as_known_at:
                continue            # 기준 시각 이후의 사실은 특징에 섞지 않는다
            rows.append({"id": r["CHANGE_ID"], "ts": ts, "stop_min": int(r["STOP_MIN"]),
                         "long_stop": int(r["STOP_MIN"]) >= 40, "warmup_coils": int(r["WARMUP_COILS"]),
                         "y": int(r["VIB_RISE_2H"])})
    return rows
