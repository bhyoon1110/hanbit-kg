"""청크 검색 (9.7). 벡터 인덱스 대신 결정적인 토큰 점수(BM25 근사)를 쓴다.

Neo4j에 벡터 인덱스를 두면 graphrag/explore/doc_first_expand.cypher가 같은 자리를 맡는다.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from graph.memory import InMemoryGraph

TOK = re.compile(r"[0-9A-Za-z_\-]+|[가-힣]+")


def tokens(s: str) -> list[str]:
    out = []
    for t in TOK.findall(s.lower()):
        out.append(t)
        if re.fullmatch(r"[가-힣]+", t) and len(t) > 2:
            out += [t[i:i + 2] for i in range(len(t) - 1)]       # 한국어 2-gram
    return out


def search(g: InMemoryGraph, query: str, k: int = 8, at=None, require_effective: bool = False) -> list[tuple]:
    chunks = []
    for ch in g.nodes("Chunk"):
        v = g.node(ch.get("version_id"))
        if require_effective and v is not None and at is not None:
            if not (v.get("effective_from") <= at and (v.get("effective_to") is None or v.get("effective_to") > at)):
                continue
        chunks.append(ch)
    docs = [Counter(tokens(c.get("text") or "")) for c in chunks]
    n = len(docs) or 1
    df = Counter(t for d in docs for t in d)
    avg = sum(sum(d.values()) for d in docs) / n
    q = tokens(query)
    scored = []
    for c, d in zip(chunks, docs):
        L = sum(d.values()) or 1
        s = 0.0
        for t in q:
            if t in d:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * L / avg))
        if s > 0:
            scored.append((s, c))
    scored.sort(key=lambda x: -x[0])
    return [(c, round(s, 3)) for s, c in scored[:k]]
