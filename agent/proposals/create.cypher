// agent/proposals/create.cypher (책 10.11)
MATCH (an:AnomalyInterval {id: $anomalyId})
CREATE (p:Proposal {
  id:            $proposalId,
  action_id:     $actionId,          // 16장에서 ActionType 객체로 승격
  state:         'proposed',
  proposed_at:   datetime(),
  proposed_by:   'agent',
  plan_id:       $planId,
  ledger_run_id: $runId,             // 근거 대장 전체를 다시 펼칠 수 있게
  as_known_at:   datetime($asKnownAt),
  graph_version: $graphVersion
})
CREATE (p)-[:BASED_ON]->(an)
WITH p
UNWIND $eligible AS cid
MATCH (c:Coil {id: cid})
CREATE (p)-[:TARGETS]->(c)
RETURN p.id
