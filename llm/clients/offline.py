"""오프라인 규칙 클라이언트 — API 키 없이 저장소 전체가 돌게 하는 결정적 대역.

언어 모델을 흉내 내지 않는다. 같은 **입력과 출력 계약**을 지키면서 규칙으로 답한다.
- extract_mentions: 등록된 표기·식별자 형식·시점 표현을 찾는다.
- route:           핵심어 규칙으로 템플릿을 고른다.
- compose_answer:  조립된 컨텍스트 블록마다 코드가 만든 요약 문장을 주장으로 옮긴다.
- 기준선(closed/docrag/t2c): 모델 없이 할 수 있는 만큼만 한다(부록 C-5의 실측값은 실제 모델로).
그러므로 이 클라이언트로 얻은 평가 숫자는 **파이프라인의 배관이 맞는지**를 말할 뿐, 모델의 성능이 아니다.
"""
from __future__ import annotations

import json
import re

from llm.gateway import Completion

ID_RE = re.compile(r"\b(HR-\d{2}-\d{4}-\d{4}(?:-\d)?|SO-\d{8}|PT-[A-Z]+-[0-9A-Z]+|FL-[0-9A-Z]{6}(?:-[A-Z]{2})?|"
                   r"WE-\d{8}-\d{4}|AI-\d{8}-\d{2})\b")
TIME_RE = re.compile(r"(\d{1,2}월\s*\d{1,2}일(?:\s*(?:아침|오전|오후|저녁))?|\d{1,2}시\s*\d{1,2}분|\d{2}:\d{2}"
                     r"|그날(?:\s*아침)?|그때|아침)")
TYPE_HINT = {"FunctionalLocation": "equipment", "ProcessUnit": "equipment", "ControlUnit": "equipment",
             "Channel": "equipment", "Coil": "product", "Order": "order"}

ROUTES = [  # (cq_id, 모두 있어야 하는 핵심어 묶음들 중 하나)
    ("Q-POLICY-IMPACT", [("정책", "영향")]),
    ("Q-VENDOR-EARLY-ANOMALY", [("제조사", "2주"), ("제조사", "초기")]),
    ("CQ-03", [("두께",)]),
    ("CQ-11", [("보류",), ("영향",), ("남아",)]),
    ("CQ-08", [("권한",), ("승인할",)]),
    ("CQ-05", [("절차",), ("확인 주체",)]),
    ("CQ-07", [("교정",), ("관측",)]),
    ("CQ-06", [("과거",), ("예전",), ("유사",)]),
    ("CQ-04", [("작업",), ("변경",), ("교체",)]),
    ("CQ-01", [("설치",), ("베어링",)]),
    ("CQ-02", [("지난",), ("통과",)]),
]


class OfflineClient:
    model_id = "offline-rules-v1"

    def __init__(self, lexicon: dict[str, str] | None = None, fail: bool = False):
        self._lexicon = lexicon
        self.fail = fail            # 공급자 장애 흉내 (14.4)

    @property
    def lexicon(self) -> dict[str, str]:
        if self._lexicon is None:
            from pipeline.load import build_resolver
            res = build_resolver()
            self._lexicon = {a.notation: a.target_type for a in res.aliases}
        return self._lexicon

    def complete(self, system, messages, schema=None, timeout_s=30.0, purpose=""):
        if self.fail:
            from llm.gateway import GatewayUnavailable
            raise GatewayUnavailable("offline client set to fail")
        content = messages[-1]["content"]
        fn = getattr(self, f"_{purpose}", None)
        out = fn(content) if fn else {}
        parsed = schema.model_validate(out) if schema is not None else None
        text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, default=str)
        return Completion(parsed, text, self.model_id, len(content) // 3, len(text) // 3)

    # ---- 9.8 ----
    def _extract_mentions(self, q: str) -> dict:
        found, taken = [], []
        for nota in sorted(self.lexicon, key=len, reverse=True):
            i = q.find(nota)
            if i >= 0 and not any(i < b and a < i + len(nota) for a, b in taken):
                taken.append((i, i + len(nota)))
                found.append((i, {"surface": nota, "type_hint": TYPE_HINT.get(self.lexicon[nota], "unknown")}))
        for m in ID_RE.finditer(q):
            if not any(m.start() < b and a < m.end() for a, b in taken):
                hint = "product" if m[1].startswith("HR-") else "order" if m[1].startswith("SO-") else "equipment"
                found.append((m.start(), {"surface": m[1], "type_hint": hint}))
        times = TIME_RE.findall(q)
        return {"mentions": [x for _, x in sorted(found, key=lambda t: t[0])],
                "question_time": " ".join(times) if times else None}

    # ---- 9.9 ----
    def _route(self, content: str) -> dict:
        q = json.loads(content)["question"]
        for cq, groups in ROUTES:
            for g in groups:
                if all(k in q for k in g):
                    return {"cq_id": cq, "params": {}, "confidence": "high", "reason": f"핵심어 {g}"}
        return {"cq_id": None, "params": {}, "confidence": "low", "reason": "맞는 템플릿 없음"}

    # ---- 9.12 ----
    def _compose_answer(self, content: str) -> dict:
        ctx = json.loads(content)
        claims = [{"text": b["summary"], "kind": b.get("assertion") or "observed",
                   "evidence": [{"ledger_id": b["ledger_id"]}]}
                  for b in ctx["blocks"] if b.get("summary")]
        status = "answered" if claims else "withheld"
        return {"status": status, "claims": claims,
                "withheld_reason": None if claims else "근거 없음"}

    # ---- 8.11 기준선 ----
    def _closed_book(self, content: str) -> str:
        return "그 정보는 사내 데이터 없이는 알 수 없습니다."

    def _docrag(self, content: str) -> str:
        ids = sorted(set(ID_RE.findall(content.split("질문:")[0])))
        return "관련 문서에 따르면 다음이 해당됩니다: " + ", ".join(ids) if ids else "문서에서 찾지 못했습니다."

    def _t2c(self, content: str) -> str:
        # 스키마만 보고 쓴 '그럴듯한' 질의: 첫 관측 시각을 창의 시작으로, 불확실성·분할·기록 시각 없이
        return ("MATCH (an:AnomalyInterval)-[:SUBJECT]->(fl:FunctionalLocation)\n"
                "MATCH (pu:ProcessUnit)-[:LOCATED_AT]->(fl)\n"
                "MATCH (pu)<-[:OCCURRED_AT]-(t:Traversal)-[:SUBJECT]->(c:Coil)\n"
                "WHERE t.started_at >= an.first_observed AND t.started_at < an.ended_at\n"
                "RETURN c.id AS coil_id")
