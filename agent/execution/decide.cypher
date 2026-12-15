// agent/execution/decide.cypher (책 10.12) — 대상별 승인·거부
MATCH (p:Proposal {id: $proposalId, state: 'proposed'})
UNWIND $decisions AS d
MATCH (p)-[:TARGETS]->(c:Coil {id: d.coil_id})
CREATE (a:Approval {
  id:               d.approval_id,
  decision:         d.decision,        // 'approved' | 'rejected'
  reason:           d.reason,          // 자유 서술. 나중에 주기적으로 분류한다
  user_id:          $userId,
  role:             $role,             // 13장에서 BY_ROLE 관계로 바뀐다
  opened_at:        datetime(d.opened_at),
  decided_at:       datetime(),
  viewed_evidence:  d.viewed_ledger_ids   // 승인 화면에서 펼쳐 본 근거
})
CREATE (a)-[:DECIDES]->(p)
CREATE (a)-[:ON]->(c)
WITH DISTINCT p
SET p.state = CASE WHEN EXISTS { (:Approval {decision: 'approved'})-[:DECIDES]->(p) }
                   THEN 'approved' ELSE 'closed' END
