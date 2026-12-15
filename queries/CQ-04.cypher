// queries/CQ-04.cypher — 이상 직전 N시간 안에 범위와 하위 자리, 공급 계통에 일어난 작업·변경 (7.6 시간 경로)
MATCH (root:FunctionalLocation {id: $scopeId})
CALL {
  WITH root
  MATCH (root)-[:CONTAINS*0..3]->(:FunctionalLocation)<-[:SUBJECT]-(e)
  WHERE e:WorkExecution OR e:ConfigChange
  RETURN e
  UNION
  WITH root
  MATCH (root)-[:CONTAINS*0..3]->(:FunctionalLocation)
        -[:SUPPLIED_BY]->(:UtilitySystem)<-[:SUBJECT]-(e)
  WHERE e:WorkExecution OR e:ConfigChange
  RETURN e
}
WITH DISTINCT e
WHERE e.started_at >= datetime($before) - duration({hours: $windowHours})
  AND e.started_at <  datetime($before)
  AND e.recorded_at <= datetime($asKnownAt)
RETURN [l IN labels(e) WHERE l IN ['WorkExecution', 'ConfigChange']][0] AS kind, e.id AS id, e.work_type AS work_type, e.started_at AS started_at,
       e.chock_torque AS chock_torque
ORDER BY started_at DESC
