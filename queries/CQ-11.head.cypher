// queries/CQ-11.head.cypher — 7.5절 1~3단계. 4단계는 fragments/coil_state_at.cypher (CQ-11.cypher가 이어 붙인다)
// 1단계: 이상 구간 → 관측된 자리 → 그 자리를 품은 스탠드 → 그때 그 스탠드에서 수행되던 공정 단위
MATCH (an:AnomalyInterval {id: $anomalyId})-[:SUBJECT]->(target:FunctionalLocation)
WHERE an.recorded_at <= datetime($asKnownAt)
MATCH (stand:FunctionalLocation)-[:CONTAINS*0..2]->(target)
MATCH (pu:ProcessUnit)-[l:LOCATED_AT]->(stand)
WHERE l.valid_from <= an.onset_estimated
  AND (l.valid_to IS NULL OR l.valid_to > an.onset_estimated)
WITH an, pu, coalesce(an.ended_at, datetime($asKnownAt)) AS win_end
// 2단계: 창 양쪽을 통과 사건마다의 시간 불확실성만큼 넓힌다. 넓혀서 들어온 것은 boundary.
//        (Neo4j의 duration은 소수 초를 밀리초로 받는 편이 안전하다)
MATCH (pu)<-[:OCCURRED_AT]-(t:Traversal)-[:SUBJECT]->(c0:Coil)
WITH an, win_end, t, c0, duration({milliseconds: toInteger(t.time_uncertainty_sec * 1000)}) AS unc
WHERE t.recorded_at <= datetime($asKnownAt)
  AND t.started_at < win_end + unc
  AND coalesce(t.ended_at, datetime($asKnownAt)) > an.onset_estimated - unc
WITH an, t, c0,
     NOT (t.started_at < win_end
          AND coalesce(t.ended_at, datetime($asKnownAt)) > an.onset_estimated) AS boundary
// 3단계: 분할된 코일까지 (기준 시각까지 기록된 분할만)
MATCH (c:Coil)-[d:DERIVED_FROM*0..3]->(c0)
WHERE all(x IN d WHERE x.recorded_at <= datetime($asKnownAt))
WITH DISTINCT c, boundary
