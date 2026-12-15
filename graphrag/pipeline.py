# graphrag/pipeline.py — ①~⑧ 조율 (책 9.3)
#
#  질문
#   ├─ ① 대상 이름 추출 ............ 언어 모델 (구조화 출력)
#   ├─ ② 진입점 확정 ............... 별칭 해석기 (모호하면 되묻기로 종료)
#   ├─ ③ 질의 라우팅 ............... 언어 모델 (템플릿 선택) + 코드 (매개변수 검증)
#   ├─ ④ 근거 수집 ................. 그래프 / 문서 / 시계열 도구
#   │        └─ 근거 대장에 기록
#   ├─ ⑤ 컨텍스트 조립 ............. 코드 (집계·요약·절단)
#   ├─ ⑥ 답변 서술 ................. 언어 모델 (답변 계약)
#   ├─ ⑦ 근거 검증 ................. 코드 (8.10 + 숫자 검증)
#   └─ ⑧ 렌더링 .................... 코드 (표는 근거 대장에서 직접)
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from graph.memory import InMemoryGraph
from graphrag.assemble.context import assemble
from graphrag.assemble.numbers import verify_numbers
from graphrag.entry.mentions import extract_mentions
from graphrag.entry.resolve import EntryResult, resolve_entry
from graphrag.route.registry import load_registry
from graphrag.route.router import route
from graphrag.timeseries.summary import summarize
from llm.contract import Claim, ClaimKind, EvidenceRef, GroundedAnswer
from llm.gateway import Gateway, GatewayUnavailable, load_prompt
from llm.ledger import EvidenceLedger
from llm.verify import Problem, verify
from queries import oracle


DOC_WORDS = ("사양", "조항", "절차", "기준서", "규정")


def access_filter(rows: list[dict], principal) -> list[dict]:
    """9.6: 지금은 항등 함수. 13장 access/filter.py가 이 자리를 교체한다."""
    if principal is None or not hasattr(principal, "filter_rows"):
        return rows
    return principal.filter_rows(rows)


@dataclass
class AnswerResult:
    status: str                        # answered / partial / withheld / ask / degraded
    question: str
    answer: GroundedAnswer | None = None
    entries: list[EntryResult] = field(default_factory=list)
    cq_id: str | None = None
    params: dict = field(default_factory=dict)
    ledger: EvidenceLedger = field(default_factory=EvidenceLedger)
    table: list[dict] = field(default_factory=list)       # ⑧ 표는 대장에서 직접
    problems: list[Problem] = field(default_factory=list)
    follow_up: str | None = None
    timings_ms: dict = field(default_factory=dict)

    def text(self) -> str:
        if self.status == "ask":
            return self.follow_up or ""
        if not self.answer:
            return ""
        return "\n".join(f"- {c.text} [{', '.join(r.ledger_id for r in c.evidence)}]" for c in self.answer.claims)


def _anomaly_for(g: InMemoryGraph, fl: str, ak: datetime) -> str | None:
    cands = []
    for loc, _ in g.descendants(fl, "CONTAINS", 2):
        for e in g.inn(loc, "SUBJECT"):
            n = g.node(e.src)
            if n.label == "AnomalyInterval" and n.get("recorded_at") <= ak and n.get("onset_estimated") <= ak:
                cands.append(n)
    cands.sort(key=lambda n: n.get("onset_estimated"), reverse=True)
    return cands[0].id if cands else None


def _unit_for(g: InMemoryGraph, fl: str, at: datetime) -> str | None:
    for anc, _ in g.ancestors(fl, "CONTAINS", 2):
        for l in g.inn(anc, "LOCATED_AT"):
            if l.get("valid_from") <= at and (l.get("valid_to") is None or l.get("valid_to") > at):
                return l.src
    return None


def fill_params(g: InMemoryGraph, cq_id: str, defaults: dict, entries: list[EntryResult], ak: datetime) -> dict:
    """매개변수는 코드가 채운다: 진입점 → 템플릿이 요구하는 객체, 시점 → 이상 구간에서."""
    p = {k: v for k, v in defaults.items()}
    if "asKnownAt" in p:
        p["asKnownAt"] = ak.isoformat()
    ok = [e for e in entries if e.status == "ok"]
    fl = next((e.target_id for e in ok if e.target_type == "FunctionalLocation"), None)
    pu = next((e.target_id for e in ok if e.target_type == "ProcessUnit"), None)
    if fl is None and pu is not None:
        fl = next((l.dst for l in g.out(pu, "LOCATED_AT")), None)
    an_id = _anomaly_for(g, fl, ak) if fl else None
    an = g.node(an_id) if an_id else None
    if an is not None:
        onset, end = an.get("onset_estimated"), an.get("ended_at") or ak
        for k in ("at", "before"):
            if k in p:
                p[k] = onset.isoformat()
        if "windowFrom" in p:
            p["windowFrom"], p["windowTo"] = onset.isoformat(), end.isoformat()
    if cq_id == "CQ-11" and an_id:
        p["anomalyId"] = an_id
    if cq_id in ("CQ-02", "CQ-03"):
        p["unitId"] = pu or (_unit_for(g, fl, an.get("onset_estimated") if an else ak) if fl else p["unitId"])
    for key in ("standId", "scopeId"):
        if key in p and fl:
            p[key] = fl if cq_id != "CQ-10" else p[key]
    if "locationId" in p and fl:
        subj = [e.dst for e in g.out(an_id, "SUBJECT")] if (an_id and cq_id == "CQ-06") else []
        p["locationId"] = subj[0] if subj else fl
    if cq_id == "CQ-06" and an_id:
        p["anomalyId"] = an_id
    return p


class GraphRAG:
    def __init__(self, g: InMemoryGraph, gw: Gateway, resolver, registry=None):
        self.g, self.gw, self.resolver = g, gw, resolver
        self.registry = registry or load_registry()

    def answer(self, question: str, as_known_at: str | datetime, principal=None) -> AnswerResult:
        ak = as_known_at if isinstance(as_known_at, datetime) else datetime.fromisoformat(as_known_at)
        res = AnswerResult("withheld", question)
        from ops.deploy.switches import is_on
        if is_on("system_off"):
            res.status, res.follow_up = "degraded", "시스템이 운영 스위치로 꺼져 있습니다."
            return res
        if is_on("model_calls_off"):
            from llm.clients.offline import OfflineClient
            self.gw._client = OfflineClient(fail=True)   # 템플릿 결과만 보여 주는 최소 모드 (해석·서술 없음)
        tick = time.monotonic

        # ① 대상 이름 추출
        t0 = tick()
        try:
            ms = extract_mentions(self.gw, question)
        except GatewayUnavailable:
            res.status = "degraded"
            res.follow_up = "언어 모델 공급자가 응답하지 않습니다. 검증된 질의 템플릿 화면에서 직접 조회해 주세요."
            return res
        res.timings_ms["extract"] = int((tick() - t0) * 1000)

        # ② 진입점 확정
        t0 = tick()
        res.entries = [resolve_entry(self.resolver, m, ak) for m in ms.mentions]
        res.timings_ms["entry"] = int((tick() - t0) * 1000)
        asks = [e for e in res.entries if e.status == "ask"]
        if asks:
            res.status, res.follow_up = "ask", asks[0].question
            return res

        # ③ 라우팅
        t0 = tick()
        choice = route(self.gw, question, res.entries, self.registry)
        res.timings_ms["route"] = int((tick() - t0) * 1000)
        if choice.cq_id is None:
            res.status = "withheld"
            res.answer = GroundedAnswer(status="withheld", claims=[], withheld_reason="맞는 검증된 질의 템플릿이 없다")
            return res
        t = self.registry[choice.cq_id]
        res.cq_id = t.cq_id
        res.params = fill_params(self.g, t.cq_id, t.defaults, res.entries, ak)

        # ④ 근거 수집
        t0 = tick()
        rows = access_filter(oracle.run(self.g, t.cq_id, res.params), principal)
        lid = res.ledger.record("graph", t.cq_id, res.params, {"rows": rows}, assertion="observed",
                                method="template", as_known_at=ak,
                                principal=getattr(principal, "id", None))
        res.table = rows
        if t.cq_id == "CQ-11" and res.params.get("anomalyId"):
            an = self.g.node(res.params["anomalyId"])
            ch = next((e.dst for e in self.g.out(an.id, "DETECTED_ON")), None)
            try:
                s = summarize(ch, an.get("onset_estimated"), an.get("ended_at") or ak)
                res.ledger.record("timeseries", "ts.summarize", {"channel": ch}, {"summary": s.model_dump()},
                                  assertion="observed", method="summary", as_known_at=ak)
            except (ValueError, TypeError):
                pass
        # 문서 근거 (9.7): 질문이 문서·조항을 묻는 경우에만. 효력 있는 판본만, 권한 안에서만.
        if any(w in question for w in DOC_WORDS):
            from graphrag.docs.search import search
            hits = search(self.g, question, k=8, at=ak, require_effective=True)
            if principal is not None:
                from access.filter import filter_chunks
                hits = filter_chunks(hits, principal, self.g)
            for ch, score in hits:
                res.ledger.record("document", "doc.search", {"q": question}, {"chunk_id": ch.id, "text": ch.get("text"),
                                  "version_id": ch.get("version_id"), "score": score}, assertion="document",
                                  method="search", as_known_at=ak, principal=getattr(principal, "id", None))
        res.timings_ms["collect"] = int((tick() - t0) * 1000)

        # ⑤ 조립 → ⑥ 서술
        t0 = tick()
        ctx = assemble(res.ledger, t.answer_shape)
        res.timings_ms["assemble"] = int((tick() - t0) * 1000)
        t0 = tick()
        try:
            ans = self.gw.structured("compose_answer", load_prompt("compose_answer"),
                                     [{"role": "user", "content": ctx.to_message(question)}], GroundedAnswer)
        except GatewayUnavailable:
            # 축소 모드 (14.4): 서술 없이 템플릿 결과와 코드가 센 숫자만 보여 준다
            ans = GroundedAnswer(status="partial", withheld_reason="모델 서술 없음 — 템플릿 결과만",
                                 claims=[Claim(text=b.summary, kind=ClaimKind.INFERRED,
                                               evidence=[EvidenceRef(ledger_id=b.ledger_id)])
                                         for b in ctx.blocks if b.summary])
            res.status = "degraded"
        res.timings_ms["compose"] = int((tick() - t0) * 1000)

        # ⑦ 검증
        t0 = tick()
        rep = verify(ans, res.ledger)
        res.problems = rep.problems + verify_numbers(ans, res.ledger)
        res.timings_ms["verify"] = int((tick() - t0) * 1000)
        if res.problems:
            bad = {p.claim_index for p in res.problems}
            ans = GroundedAnswer(status="partial" if len(bad) < len(ans.claims) else "withheld",
                                 claims=[c for i, c in enumerate(ans.claims) if i not in bad],
                                 withheld_reason=f"근거 검증 실패 {len(bad)}건 제거")
        if principal is not None and any(r.get("_masked") for r in rows):
            ans.claims.append(Claim(text="권한 범위 밖의 항목은 가리고 셌다.", kind=ClaimKind.GENERAL))
        elif principal is not None:
            ans.claims.append(Claim(text="이 답은 질문한 사람의 접근 범위 안에서 계산했다.", kind=ClaimKind.GENERAL))
        res.answer = ans
        if res.status != "degraded":
            res.status = ans.status
        return res
