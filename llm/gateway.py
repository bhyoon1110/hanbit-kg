# llm/gateway.py — 모델 호출 단일 진입점 (책 8.8)
#
# 모든 호출은 여기를 지난다. 호출마다 목적(purpose)과 프롬프트 해시, 지연, 토큰, 성공 여부를 남긴다.
# 모델은 바꿔 끼운다: llm.clients.offline(기본, 키 없이 결정적으로 동작), llm.clients.anthropic_client.
from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)
PROMPTS = Path(__file__).resolve().parent / "prompts"


@dataclass
class Completion(Generic[T]):
    parsed: T | None
    text: str
    model_id: str
    tokens_in: int = 0
    tokens_out: int = 0


class ModelClient(Protocol):
    model_id: str

    def complete(self, system: str, messages: list[dict],
                 schema: type[T] | None = None,
                 timeout_s: float = 30.0, purpose: str = "") -> "Completion[T]": ...


@dataclass(frozen=True)
class CallRecord:
    call_id: str
    purpose: str          # "route", "extract_mentions", "compose_answer" ...
    model_id: str
    prompt_sha: str       # 프롬프트 원문 대신 해시를 남긴다
    latency_ms: int
    tokens_in: int
    tokens_out: int
    ok: bool


@dataclass
class CallRecorder:
    path: Path | None = None
    records: list[CallRecord] = field(default_factory=list)

    def write(self, rec: CallRecord) -> None:
        self.records.append(rec)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")


def load_prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


class GatewayUnavailable(RuntimeError):
    """공급자 장애. 호출자는 템플릿 결과만으로 답하는 축소 모드로 내려간다 (14.4)."""


class Gateway:
    def __init__(self, client: ModelClient, recorder: CallRecorder | None = None):
        self._client, self._rec = client, recorder or CallRecorder()

    @property
    def model_id(self) -> str:
        return self._client.model_id

    @property
    def calls(self) -> list[CallRecord]:
        return self._rec.records

    def _record(self, purpose, system, messages, out, started, ok) -> CallRecord:
        sha = hashlib.sha256((system + json.dumps(messages, ensure_ascii=False)).encode()).hexdigest()[:16]
        return CallRecord(uuid.uuid4().hex[:12], purpose, self._client.model_id, sha,
                          int((time.monotonic() - started) * 1000),
                          getattr(out, "tokens_in", 0) if out else 0, getattr(out, "tokens_out", 0) if out else 0, ok)

    def structured(self, purpose: str, system: str,
                   messages: list[dict], schema: type[T]) -> T:
        started = time.monotonic()
        try:
            out = self._client.complete(system, messages, schema=schema, purpose=purpose)
            if out.parsed is None:
                raise ValidationError.from_exception_data(schema.__name__, [])
            self._rec.write(self._record(purpose, system, messages, out, started, ok=True))
            return out.parsed
        except (ValidationError, GatewayUnavailable):
            self._rec.write(self._record(purpose, system, messages, None, started, ok=False))
            raise

    def text(self, purpose: str, system: str, messages: list[dict]) -> str:
        started = time.monotonic()
        out = self._client.complete(system, messages, schema=None, purpose=purpose)
        self._rec.write(self._record(purpose, system, messages, out, started, ok=True))
        return out.text

    def extract(self, text: str, schema: type[T], purpose: str) -> T:
        return self.structured(purpose, load_prompt("extract_report"), [{"role": "user", "content": text}], schema)


def default_gateway(recorder: CallRecorder | None = None) -> Gateway:
    """HANBIT_LLM=anthropic 이면 Anthropic 클라이언트, 아니면 오프라인 규칙 클라이언트."""
    kind = os.environ.get("HANBIT_LLM", "offline")
    if kind == "anthropic":
        from llm.clients.anthropic_client import AnthropicClient
        return Gateway(AnthropicClient(), recorder)
    from llm.clients.offline import OfflineClient
    return Gateway(OfflineClient(), recorder)
