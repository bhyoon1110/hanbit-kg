// queries/CQ-02.cypher — 주어진 구간에 공정 단위를 통과한 소재 (4.7, 7.4 구간 겹침)
// 두 구간 [a1,a2)와 [b1,b2)가 겹칠 조건: a1 < b2 AND b1 < a2
MATCH (:ProcessUnit {id: $unitId})<-[:OCCURRED_AT]-(t:Traversal)-[:SUBJECT]->(c:Coil)
WHERE t.recorded_at <= datetime($asKnownAt)
  AND t.started_at < datetime($windowTo)
  AND coalesce(t.ended_at, datetime($asKnownAt)) > datetime($windowFrom)
RETURN c.id AS coil_id, t.started_at AS started_at, t.ended_at AS ended_at,
       t.time_uncertainty_sec AS time_uncertainty_sec
ORDER BY started_at
