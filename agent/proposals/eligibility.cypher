// agent/proposals/eligibility.cypher (place_shipping_hold에서 생성됨)
// 컴파일러가 queries/fragments/coil_state_at.cypher를 CALL 안에 펼친다 — agent/proposals/eligibility.py가 조립
UNWIND $coilIds AS cid
MATCH (target:Coil {id: cid})
CALL {
  WITH target
  WITH target AS c, false AS boundary
  /*FRAGMENT coil_state_at*/
}
RETURN target.id AS coil_id,
       CASE WHEN state_at = 'held' THEN 'active_quality_hold'
            WHEN NOT state_at IN $state_allowed THEN 'state_not_allowed'
       END AS excluded_reason,
       state_at
