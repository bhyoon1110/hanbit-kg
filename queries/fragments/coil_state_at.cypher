// queries/fragments/coil_state_at.cypher — CQ-11 4단계와 10장 사전조건이 함께 쓴다
// 입력: c (Coil), boundary. 상태는 저장하지 않는다. 기준 시각을 받아 그때그때 계산한다 (7.5).
WITH c, boundary
OPTIONAL MATCH (h:QualityHold)-[:SUBJECT]->(c)
  WHERE h.recorded_at <= datetime($asKnownAt)
    AND h.started_at  <= datetime($asKnownAt)
    AND (h.ended_at IS NULL OR h.ended_at > datetime($asKnownAt))
OPTIONAL MATCH (c)-[a:ASSIGNED_TO]->(o:Order)
  WHERE a.recorded_at <= datetime($asKnownAt)
    AND a.valid_from  <= datetime($asKnownAt)
    AND (a.valid_to IS NULL OR a.valid_to > datetime($asKnownAt))
OPTIONAL MATCH (n:Traversal)-[:SUBJECT]->(c), (n)-[:OCCURRED_AT]->(next:ProcessUnit)
  WHERE next.line <> 'HSM'
    AND n.recorded_at <= datetime($asKnownAt)
    AND n.started_at  <= datetime($asKnownAt)
WITH c, boundary, count(h) > 0 AS held, head(collect(o)) AS o, count(n) > 0 AS downstream
RETURN c.id AS coil_id, boundary, o.id AS order_id, o.due_date AS due_date,
       CASE WHEN downstream       THEN 'in_downstream_process'
            WHEN held             THEN 'held'
            WHEN o IS NOT NULL    THEN 'allocated'
            ELSE 'in_yard' END AS state_at
