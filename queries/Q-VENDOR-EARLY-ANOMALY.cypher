// queries/Q-VENDOR-EARLY-ANOMALY.cypher — 10.8 탐색 모드에서 승격된 템플릿
MATCH (p:Part {manufacturer: $mfr, part_class: 'bearing'})
      -[r:INSTALLED_IN]->(fl:FunctionalLocation)
WHERE r.valid_from >= datetime($asKnownAt) - duration('P1Y')
  AND r.recorded_at <= datetime($asKnownAt)
MATCH (an:AnomalyInterval)-[:SUBJECT]->(fl)
WHERE an.onset_estimated >= r.valid_from
  AND an.onset_estimated <  r.valid_from + duration('P14D')
  AND an.recorded_at <= datetime($asKnownAt)
RETURN fl.id AS location_id, p.id AS part_id, r.valid_from AS installed_at, r.valid_to AS removed_at,
       an.id AS anomaly_id, an.onset_estimated AS onset, an.ended_at AS ended_at
ORDER BY onset DESC
LIMIT 200
