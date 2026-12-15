// queries/CQ-05.cypher — 그 시점에 이 설비에 적용되던 승인 문서의 조항과 확인 주체 (13.7 효력 구간)
MATCH (fl:FunctionalLocation {id: $locationId})
MATCH (anc:FunctionalLocation)-[:CONTAINS*0..3]->(fl)
MATCH (c:Clause)-[:APPLIES_TO]->(anc)
MATCH (v:DocumentVersion)-[:HAS_CLAUSE]->(c)
WHERE v.recorded_at <= datetime($asKnownAt)
  AND v.status IN ['approved', 'effective', 'superseded']
  AND v.effective_from <= datetime($at)
  AND (v.effective_to IS NULL OR v.effective_to > datetime($at))
OPTIONAL MATCH (c)-[:IMPOSES]->(:Obligation)-[:BINDS]->(r:Role)
RETURN v.doc_id AS doc_id, v.id AS version_id, c.id AS clause_id, c.number AS number, c.title AS title,
       collect(DISTINCT r.name) AS bound_roles
ORDER BY doc_id, number
