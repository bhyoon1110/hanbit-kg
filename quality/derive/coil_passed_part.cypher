// quality/derive/coil_passed_part.cypher (야간 배치, 책 7.7)
// 원천에서 적재하지 않는 도출 관계. 근거가 된 통과 사건을 관계 속성에 남긴다.
MATCH (t:Traversal)-[:SUBJECT]->(c:Coil)
MATCH (t)-[:OCCURRED_AT]->(:ProcessUnit)-[:LOCATED_AT]->(stand:FunctionalLocation)
MATCH (stand)-[:CONTAINS*0..2]->(loc:FunctionalLocation)<-[r:INSTALLED_IN]-(p:Part)
WHERE r.valid_from <= t.started_at
  AND (r.valid_to IS NULL OR r.valid_to > t.ended_at)
MERGE (c)-[d:PASSED_PART {basis_traversal_id: t.id}]->(p)
SET d.location_id = loc.id,
    d.method      = 'rule',
    d.rule_id     = 'coil_passed_part.v1',
    d.assertion   = 'inferred',
    d.recorded_at = datetime()
