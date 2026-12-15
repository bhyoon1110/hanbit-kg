// queries/CQ-03.cypher — 그중 두께 편차 판정을 받은 것, 그리고 출하 예정(주문 배정)인 것
MATCH (:ProcessUnit {id: $unitId})<-[:OCCURRED_AT]-(t:Traversal)-[:SUBJECT]->(c:Coil)
WHERE t.recorded_at <= datetime($asKnownAt)
  AND t.started_at < datetime($windowTo)
  AND coalesce(t.ended_at, datetime($asKnownAt)) > datetime($windowFrom)
MATCH (v:QualityVerdict {defect: 'thickness_deviation'})-[:SUBJECT]->(c)
WHERE v.recorded_at <= datetime($asKnownAt)
OPTIONAL MATCH (c)-[a:ASSIGNED_TO]->(o:Order)
  WHERE a.recorded_at <= datetime($asKnownAt)
    AND a.valid_from  <= datetime($asKnownAt)
    AND (a.valid_to IS NULL OR a.valid_to > datetime($asKnownAt))
RETURN c.id AS coil_id, v.id AS verdict_id, v.judged_at AS judged_at, o.id AS order_id, o.due_date AS due_date
ORDER BY coil_id
