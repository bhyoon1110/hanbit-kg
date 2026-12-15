// ontology/generated/neo4j_schema.cypher — 손으로 고치지 않는다
// 생성 원천: ontology/core.yaml v2.0.0, events.yaml, constraints.yaml, modules/*
// 재생성: python -m projections.to_neo4j

// 식별자 유일 (표 5-5 첫 줄)
// :Entity는 적재기가 모든 노드에 붙이는 보조 레이블이다. 레이블을 가로질러 id가 유일하다.
CREATE CONSTRAINT entity_id IF NOT EXISTS
  FOR (n:Entity) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT fl_id IF NOT EXISTS
  FOR (n:FunctionalLocation) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT part_id IF NOT EXISTS
  FOR (n:Part) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT channel_id IF NOT EXISTS
  FOR (n:Channel) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT sensor_id IF NOT EXISTS
  FOR (n:Sensor) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT control_unit_id IF NOT EXISTS
  FOR (n:ControlUnit) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT process_unit_id IF NOT EXISTS
  FOR (n:ProcessUnit) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT utility_system_id IF NOT EXISTS
  FOR (n:UtilitySystem) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT order_id IF NOT EXISTS
  FOR (n:Order) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT outcome_id IF NOT EXISTS
  FOR (n:Outcome) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT document_id IF NOT EXISTS
  FOR (n:Document) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT document_version_id IF NOT EXISTS
  FOR (n:DocumentVersion) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT chunk_id IF NOT EXISTS
  FOR (n:Chunk) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT clause_id IF NOT EXISTS
  FOR (n:Clause) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT obligation_id IF NOT EXISTS
  FOR (n:Obligation) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT information_system_id IF NOT EXISTS
  FOR (n:InformationSystem) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT person_id IF NOT EXISTS
  FOR (n:Person) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT role_id IF NOT EXISTS
  FOR (n:Role) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT org_unit_id IF NOT EXISTS
  FOR (n:OrgUnit) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT organization_id IF NOT EXISTS
  FOR (n:Organization) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT decision_id IF NOT EXISTS
  FOR (n:Decision) REQUIRE n.id IS UNIQUE;
CREATE INDEX alias_key IF NOT EXISTS
  FOR (n:Alias) ON (n.notation, n.source_system);
CREATE CONSTRAINT batch_id IF NOT EXISTS
  FOR (n:Batch) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT coil_id IF NOT EXISTS
  FOR (n:Coil) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT slab_id IF NOT EXISTS
  FOR (n:Slab) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT heat_id IF NOT EXISTS
  FOR (n:Heat) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT traversal_id IF NOT EXISTS
  FOR (n:Traversal) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT anomaly_id IF NOT EXISTS
  FOR (n:AnomalyInterval) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT work_execution_id IF NOT EXISTS
  FOR (n:WorkExecution) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT config_change_id IF NOT EXISTS
  FOR (n:ConfigChange) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT quality_verdict_id IF NOT EXISTS
  FOR (n:QualityVerdict) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT quality_hold_id IF NOT EXISTS
  FOR (n:QualityHold) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT observation_id IF NOT EXISTS
  FOR (n:Observation) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT calibration_id IF NOT EXISTS
  FOR (n:Calibration) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT part_replacement_id IF NOT EXISTS
  FOR (n:PartReplacement) REQUIRE n.id IS UNIQUE;

// 사건 시각 인덱스
CREATE INDEX traversal_started IF NOT EXISTS
  FOR (n:Traversal) ON (n.started_at);
CREATE INDEX anomaly_onset IF NOT EXISTS
  FOR (n:AnomalyInterval) ON (n.onset_estimated);
CREATE INDEX work_execution_started IF NOT EXISTS
  FOR (n:WorkExecution) ON (n.started_at);
CREATE INDEX config_change_started IF NOT EXISTS
  FOR (n:ConfigChange) ON (n.started_at);
CREATE INDEX quality_verdict_judged IF NOT EXISTS
  FOR (n:QualityVerdict) ON (n.judged_at);
CREATE INDEX quality_hold_started IF NOT EXISTS
  FOR (n:QualityHold) ON (n.started_at);
CREATE INDEX observation_observed IF NOT EXISTS
  FOR (n:Observation) ON (n.observed_at);
CREATE INDEX calibration_started IF NOT EXISTS
  FOR (n:Calibration) ON (n.started_at);
CREATE INDEX part_replacement_started IF NOT EXISTS
  FOR (n:PartReplacement) ON (n.started_at);

// 구간 관계 인덱스 — 시점 질의(7.4)의 첫 걸음
CREATE INDEX installed_in_validity IF NOT EXISTS
  FOR ()-[r:INSTALLED_IN]-() ON (r.valid_from, r.valid_to);
CREATE INDEX observes_validity IF NOT EXISTS
  FOR ()-[r:OBSERVES]-() ON (r.valid_from, r.valid_to);
CREATE INDEX writes_to_validity IF NOT EXISTS
  FOR ()-[r:WRITES_TO]-() ON (r.valid_from, r.valid_to);
CREATE INDEX mounted_at_validity IF NOT EXISTS
  FOR ()-[r:MOUNTED_AT]-() ON (r.valid_from, r.valid_to);
CREATE INDEX supplied_by_validity IF NOT EXISTS
  FOR ()-[r:SUPPLIED_BY]-() ON (r.valid_from, r.valid_to);
CREATE INDEX located_at_validity IF NOT EXISTS
  FOR ()-[r:LOCATED_AT]-() ON (r.valid_from, r.valid_to);
CREATE INDEX controls_validity IF NOT EXISTS
  FOR ()-[r:CONTROLS]-() ON (r.valid_from, r.valid_to);
CREATE INDEX assigned_to_validity IF NOT EXISTS
  FOR ()-[r:ASSIGNED_TO]-() ON (r.valid_from, r.valid_to, r.recorded_at);
CREATE INDEX holds_role_validity IF NOT EXISTS
  FOR ()-[r:HOLDS_ROLE]-() ON (r.valid_from, r.valid_to, r.recorded_at);
CREATE INDEX in_unit_validity IF NOT EXISTS
  FOR ()-[r:IN_UNIT]-() ON (r.valid_from, r.valid_to);

// 별칭 해석(6.8)
CREATE INDEX alias_notation IF NOT EXISTS
  FOR (n:Alias) ON (n.notation);

// 문서 청크 전문 검색(9.4)
CREATE FULLTEXT INDEX chunk_text IF NOT EXISTS FOR (n:Chunk) ON EACH [n.text];
