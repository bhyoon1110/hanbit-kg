// queries/CQ-07.cypher — 경보 채널이 관측하는 대상과 센서의 교정 이력 (4.3)
MATCH (ch:Channel {id: $channelId})<-[w:WRITES_TO]-(s:Sensor)
WHERE w.valid_from <= datetime($at) AND (w.valid_to IS NULL OR w.valid_to > datetime($at))
MATCH (s)-[o:OBSERVES]->(target)
WHERE o.valid_from <= datetime($at) AND (o.valid_to IS NULL OR o.valid_to > datetime($at))
OPTIONAL MATCH (cal:Calibration)-[:SUBJECT]->(s)
  WHERE cal.started_at <= datetime($at)
WITH ch, s, target, o, cal ORDER BY cal.started_at DESC
RETURN ch.id AS channel_id, s.id AS sensor_id, target.id AS target_id, o.observed_property AS observed_property,
       o.assertion AS assertion, collect({at: cal.started_at, result: cal.result})[0] AS last_calibration
