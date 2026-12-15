// graphrag/explore/doc_first_expand.cypher (책 9.10) — Neo4j 벡터 인덱스가 있을 때
CALL db.index.vector.queryNodes('chunk_embedding', $k, $qvec)
YIELD node AS ch, score
MATCH (v:DocumentVersion)-[:HAS_CHUNK]->(ch)
WHERE ($requireEffective = false)
   OR (v.status = 'effective'
       AND v.effective_from <= datetime($at)
       AND (v.effective_to IS NULL OR v.effective_to > datetime($at)))
MATCH (ch)-[m:MENTIONS]->(e)
WHERE m.confidence >= $minMention
  AND m.recorded_at <= datetime($asKnownAt)
  AND any(l IN labels(e) WHERE l IN $entryLabels)
WITH e, collect({chunk: ch.id, score: score, version: v.id})[..3] AS via
CALL {
  WITH e
  MATCH (e)-[r]-(n)
  WHERE type(r) IN $relWhitelist
    AND NOT n:Traversal              // 연결이 아주 많은 노드는 이 경로에서 펼치지 않는다
  RETURN n, type(r) AS rel
  LIMIT $fanout
}
RETURN e, via, collect({node: n, rel: rel}) AS neighbors
