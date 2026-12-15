// queries/CQ-08.cypher — 그 결정을 승인할 권한을 가진 사람 (13.8) — 효력 있는 조항 → 의무 → 역할 → 그때의 사람
MATCH (fl:FunctionalLocation {id: $locationId})
MATCH (anc:FunctionalLocation)-[:CONTAINS*0..3]->(fl)
MATCH (c:Clause {topic: $topic})-[:APPLIES_TO]->(anc)
MATCH (v:DocumentVersion)-[:HAS_CLAUSE]->(c)
WHERE v.recorded_at <= datetime($asKnownAt)
  AND v.effective_from <= datetime($at)
  AND (v.effective_to IS NULL OR v.effective_to > datetime($at))
MATCH (c)-[:IMPOSES]->(:Obligation)-[:BINDS]->(r:Role)<-[h:HOLDS_ROLE]-(p:Person)
WHERE h.recorded_at <= datetime($asKnownAt)
  AND h.valid_from <= datetime($at) AND (h.valid_to IS NULL OR h.valid_to > datetime($at))
RETURN p.id AS person_id, p.display_name AS name, r.name AS role, c.id AS clause_id
ORDER BY person_id
