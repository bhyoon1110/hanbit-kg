// queries/fragments/work_with_ancestors.cypher — 14.9 장면 B 이후
// 자리의 작업 이력을 볼 때 그 자리를 품은 상위 자리(프로파일의 work_history.ancestor_hops까지)에 걸린 작업도 본다.
// 상위에 걸린 작업은 registered_at_ancestor = true로 표시해 돌려준다. 하위 자리를 추측해 붙이지 않는다.
MATCH (loc:FunctionalLocation {id: $locationId})
MATCH path = (anc:FunctionalLocation)-[:CONTAINS*0..2]->(loc)
WITH loc, anc, length(path) AS hops
WHERE hops <= $ancestorHops
MATCH (w:WorkExecution)-[:SUBJECT]->(anc)
WHERE w.recorded_at <= datetime($asKnownAt)
  AND w.started_at >= datetime($from) AND w.started_at < datetime($to)
RETURN w.id AS work_id, w.work_type AS work_type, w.started_at AS started_at, anc.id AS registered_at,
       hops > 0 AS registered_at_ancestor
ORDER BY started_at DESC
