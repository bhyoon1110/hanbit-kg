// queries/CQ-10.cypher — CQ-01 답의 각 사실의 출처와 기록 시각 (4.9 출처 다섯 칸)
MATCH (stand:FunctionalLocation {id: $standId})-[:CONTAINS*0..2]->(loc:FunctionalLocation)
MATCH (p:Part)-[r:INSTALLED_IN]->(loc)
WHERE r.valid_from <= datetime($at)
  AND (r.valid_to IS NULL OR r.valid_to > datetime($at))
  AND r.recorded_at <= datetime($asKnownAt)
OPTIONAL MATCH (w:WorkExecution {id: r.created_by})
RETURN p.id AS part_id, loc.id AS location_id, r.source AS source, r.record_id AS record_id,
       r.method AS method, r.assertion AS assertion, r.recorded_at AS recorded_at,
       w.id AS created_by, w.source AS created_by_source, w.recorded_at AS created_by_recorded_at
ORDER BY part_id
