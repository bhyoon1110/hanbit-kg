# agent/execution/adapters/mes_mock.py — MES 보류 API의 대역 (재현·시나리오 테스트용)
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MesMock:
    calls: list[dict] = field(default_factory=list)
    real: bool = False
    _seen: dict = field(default_factory=dict)

    def call(self, coil_id: str, *, reason: str, idempotency_key: str) -> dict:
        if idempotency_key in self._seen:          # 같은 키로 두 번 오면 처음 응답을 돌려준다
            return self._seen[idempotency_key]
        self.calls.append({"coil_id": coil_id, "reason": reason, "key": idempotency_key})
        resp = {"result": "accepted", "external_ref": f"MES-HOLD-{len(self.calls):05d}"}
        self._seen[idempotency_key] = resp
        return resp
