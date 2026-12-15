"""진동 상승 위험 예측 — 가장 단순한 모델 (책 15.6). 목적은 모델이 아니라 그래프와의 경계다.

평가는 시간 순서로 나눈다: 앞의 기간으로 학습하고 뒤의 기간으로 평가한다.
결과는 ModelVersion과 Prediction 객체로 기록한다. 기존 관계를 긋지 않는다.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from extend.learn.features import feature_table


def _fit_logistic(xs, ys, epochs=400, lr=0.5):
    w = [0.0] * (len(xs[0]) + 1)
    for _ in range(epochs):
        g = [0.0] * len(w)
        for x, y in zip(xs, ys):
            z = w[0] + sum(wi * xi for wi, xi in zip(w[1:], x))
            p = 1 / (1 + math.exp(-z))
            g[0] += p - y
            for i, xi in enumerate(x):
                g[i + 1] += (p - y) * xi
        w = [wi - lr * gi / len(xs) for wi, gi in zip(w, g)]
    return w


def _x(r):
    return [1.0 if r["long_stop"] else 0.0, r["stop_min"] / 300, float(r["warmup_coils"])]


def predict_proba(w, r) -> float:
    z = w[0] + sum(wi * xi for wi, xi in zip(w[1:], _x(r)))
    return 1 / (1 + math.exp(-z))


def train(split_at: datetime) -> dict:
    rows = feature_table()
    tr = [r for r in rows if r["ts"] < split_at]
    te = [r for r in rows if r["ts"] >= split_at]
    w = _fit_logistic([_x(r) for r in tr], [r["y"] for r in tr])
    base = sum(r["y"] for r in tr) / len(tr)
    # 평가: 상위 위험 10% 안에 실제 상승이 몇 개 들어오는가 (드문 사건 — 평범한 기준과 비교한다)
    te_sorted = sorted(te, key=lambda r: -predict_proba(w, r))
    top = te_sorted[: max(1, len(te) // 10)]
    lift = (sum(r["y"] for r in top) / len(top)) / (sum(r["y"] for r in te) / len(te) or 1)
    return {"weights": w, "n_train": len(tr), "n_test": len(te), "base_rate": round(base, 4),
            "top10_lift": round(lift, 2), "train_to": split_at}


def record(g, result: dict, change_id: str, change_ts: datetime, now: datetime) -> str:
    mv = f"MV-vibrise-{result['train_to']:%Y%m%d}"
    r = g.records
    r.merge_node(mv, "ModelVersion", name="vib_rise_after_roll_change", version=f"{result['train_to']:%Y%m%d}",
                 train_to=result["train_to"], trained_at=now,
                 metrics={"top10_lift": result["top10_lift"], "base_rate": result["base_rate"]})
    row = next(x for x in feature_table() if x["id"] == change_id)
    p = predict_proba(result["weights"], row)
    pid = f"PRED-{change_id}"
    r.merge_node(pid, "Prediction", kind="vib_rise_2h", value=round(p, 4), confidence=None, created_at=now,
                 expires_at=change_ts + timedelta(hours=2), review_state="unreviewed", assertion="predicted",
                 recorded_at=now)
    r.merge_edge("PRODUCED_BY", pid, mv)
    g.reindex()
    return pid
