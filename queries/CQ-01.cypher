// queries/CQ-01.cypher — 그 시각 그 스탠드(와 하위 자리)에 설치되어 있던 부품 (7.6 구조 경로)
MATCH (stand:FunctionalLocation {id: $standId})-[:CONTAINS*0..2]->(loc:FunctionalLocation)
MATCH (p:Part)-[r:INSTALLED_IN]->(loc)
WHERE r.valid_from <= datetime($at)
  AND (r.valid_to IS NULL OR r.valid_to > datetime($at))
  AND r.recorded_at <= datetime($asKnownAt)
OPTIONAL MATCH (w:WorkExecution {id: r.created_by})
RETURN loc.id AS location_id, p.id AS part_id, p.part_class AS part_class, r.valid_from AS valid_from,
       duration.inSeconds(r.valid_from, datetime($at)).hours AS hours_in_service,
       w.id AS installed_by, r.assertion AS assertion
ORDER BY location_id, part_id
