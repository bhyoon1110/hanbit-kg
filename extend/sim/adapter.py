"""압연 모델 어댑터와 대역 모델 (책 15.6). 독자가 자기 모델로 바꿀 때 바꿀 것은 어댑터 하나뿐이다.

대역 모델: 두께 편차 ≈ a·(롤 온도 부족) + b·속도 — 장시간 정지 후 첫 코일들에서 롤이 덜 데워졌다고 본다.
결과를 되돌릴 때는 스탠드 번호를 그 시각의 기능위치로 다시 푼다(별칭 해석기, 모호하면 실패).
"""
from __future__ import annotations

from datetime import datetime

HIGH_STRENGTH = {"SAPH440", "S355"}


def standin_model(coils: list[dict], stop_min: int, speed_factor: float) -> list[dict]:
    out = []
    for i, c in enumerate(coils):
        cold = max(0.0, (stop_min - 40) / 120) * max(0.0, 1 - i / 4)      # 처음 몇 개 코일만 영향
        dev = 0.010 + 0.030 * cold * speed_factor
        exception = c["grade"] in HIGH_STRENGTH and speed_factor < 1.0      # 고강도는 감속 시 형상 문제 — 예외
        out.append({"coil_id": c["coil_id"], "thickness_dev_mm": round(dev, 4), "exception": exception})
    return out


def run_scenario(g, resolver, snap: dict, *, stop_min: int, speed_factor: float, stand_no: int, now: datetime) -> str:
    target = resolver.resolve(f"STAND_0{stand_no}", at=datetime.fromisoformat(snap["at"]), expect_type="ControlUnit")
    fl = next(e.dst for e in g.out(target.target_id, "CONTROLS"))
    base = standin_model(snap["next_coils"], stop_min, 1.0)
    alt = standin_model(snap["next_coils"], stop_min, speed_factor)
    sid = f"SCN-{snap['sha'][:8]}-{int(speed_factor * 100)}"
    better = sum(1 for a, b in zip(alt, base) if a["thickness_dev_mm"] < b["thickness_dev_mm"])
    exc = [a["coil_id"] for a in alt if a["exception"]]
    g.records.merge_node(sid, "Scenario", snapshot_at=datetime.fromisoformat(snap["at"]), snapshot_sha=snap["sha"],
                         changed={"speed_factor": speed_factor}, model_version="standin-v1", assertion="simulated",
                         result_summary=f"계산상 {better}개 코일의 두께 편차 감소, 예외 {len(exc)}개", exceptions=exc,
                         recorded_at=now)
    g.records.merge_edge("BASED_ON_STATE", sid, fl)
    g.reindex()
    return sid
