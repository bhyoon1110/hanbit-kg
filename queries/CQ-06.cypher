// queries/CQ-06.cypher — 같은 자리의 과거 5년 유사 이상과 그때의 조치·결과 (7.6 이력 경로)
MATCH (past:AnomalyInterval)-[:SUBJECT]->(:FunctionalLocation {id: $locationId})
WHERE past.id <> $anomalyId
  AND past.onset_estimated >= datetime($at) - duration('P5Y')
  AND past.recorded_at <= datetime($asKnownAt)
OPTIONAL MATCH (w:WorkExecution)-[:ADDRESSES]->(past)
  WHERE w.recorded_at <= datetime($asKnownAt)
OPTIONAL MATCH (w)-[:RESULTED_IN]->(o:Outcome)
  WHERE o.recorded_at <= datetime($asKnownAt)
RETURN past.id AS anomaly_id, past.onset_estimated AS onset, past.first_observed_value AS first_observed_value,
       collect({work: w.id, type: w.work_type, conclusion: w.conclusion_code, effective: o.effective,
                attribution: o.attribution}) AS actions
ORDER BY onset DESC
LIMIT 20
