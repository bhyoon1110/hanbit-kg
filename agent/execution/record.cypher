// agent/execution/record.cypher (책 10.12)
MATCH (p:Proposal {id: $proposalId})
MATCH (c:Coil {id: $coilId})
CREATE (x:Execution {
  id:              $executionId,
  idempotency_key: $key,
  executed_at:     datetime(),
  mode:            'approve_then_execute',
  result:          $result,          // 'accepted' | 'rejected_by_system' | 'error'
  external_ref:    $externalRef,     // MES 보류 번호
  replay:          $replay,
  source:          'agent',
  assertion:       'observed'        // "요청했고 이렇게 응답받았다"는 관측
})
CREATE (x)-[:EXECUTES]->(p)
CREATE (x)-[:AFFECTED]->(c)
