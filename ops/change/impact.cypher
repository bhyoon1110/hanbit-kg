// ops/change/impact.cypher (메타 데이터베이스에서 실행) — 책 14.11
UNWIND $targets AS t
MATCH (e:SpecElement {ref: t.ref})
MATCH path = (dep)-[:DEPENDS_ON*1..4]->(e)
WITH DISTINCT dep, min(length(path)) AS distance
OPTIONAL MATCH (dep)-[:OWNED_BY]->(o:Owner)
RETURN labels(dep)[0] AS kind, dep.ref AS ref, distance,
       collect(DISTINCT o.role) AS owners
ORDER BY distance, kind
