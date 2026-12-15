"""Anthropic Messages API 클라이언트. 구조화 출력은 도구 하나를 강제해서 받는다.

    pip install anthropic
    export ANTHROPIC_API_KEY=...  HANBIT_LLM=anthropic  HANBIT_MODEL=claude-sonnet-5-5
"""
from __future__ import annotations

import json
import os

from llm.gateway import Completion, GatewayUnavailable


class AnthropicClient:
    def __init__(self, model_id: str | None = None):
        import anthropic
        self.model_id = model_id or os.environ.get("HANBIT_MODEL", "claude-sonnet-5-5")
        self._c = anthropic.Anthropic()

    def complete(self, system, messages, schema=None, timeout_s=30.0, purpose=""):
        import anthropic
        kw = dict(model=self.model_id, max_tokens=4096, system=system, messages=messages, timeout=timeout_s)
        if schema is not None:
            kw["tools"] = [{"name": "output", "description": f"{purpose} 결과", "input_schema": schema.model_json_schema()}]
            kw["tool_choice"] = {"type": "tool", "name": "output"}
        try:
            r = self._c.messages.create(**kw)
        except (anthropic.APIConnectionError, anthropic.InternalServerError, anthropic.RateLimitError) as e:
            raise GatewayUnavailable(str(e)) from e
        parsed, text = None, ""
        for b in r.content:
            if b.type == "tool_use" and schema is not None:
                parsed = schema.model_validate(b.input)
            elif b.type == "text":
                text += b.text
        return Completion(parsed, text or (json.dumps(parsed.model_dump(), ensure_ascii=False) if parsed else ""),
                          self.model_id, r.usage.input_tokens, r.usage.output_tokens)
