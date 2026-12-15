// queries/policy_impact.cypher — Q-POLICY-IMPACT (13.10)
MATCH (d:Document {id: $docId})-[:HAS_VERSION]->(new:DocumentVersion {id: $newVersion})
MATCH (new)-[:HAS_CLAUSE]->(c:Clause)-[r:REVISES]->(:Clause)
WHERE r.change IN ['added', 'modified', 'removed']
OPTIONAL MATCH (c)-[:APPLIES_TO]->(sys:InformationSystem)
OPTIONAL MATCH (c)-[:IMPOSES]->(:Obligation)-[:BINDS]->(role:Role)
OPTIONAL MATCH (proc:Clause)-[:APPLIES_TO]->(sys)
WHERE proc <> c
  AND NOT (new)-[:HAS_CLAUSE]->(proc)
  AND EXISTS { MATCH (pv:DocumentVersion)-[:HAS_CLAUSE]->(proc)
               WHERE pv.doc_id <> $docId
                 AND pv.effective_from <= datetime($at)
                 AND (pv.effective_to IS NULL OR pv.effective_to > datetime($at)) }
OPTIONAL MATCH (contract:Document {doc_type: 'contract'})
               -[:HAS_VERSION]->()-[:HAS_CLAUSE]->(:Clause)-[:CITES]->(proc)
RETURN c.number AS changed_clause, r.change AS change,
       collect(DISTINCT sys.id) AS systems,
       collect(DISTINCT role.name) AS bound_roles,
       collect(DISTINCT proc.id) AS affected_procedure_clauses,
       collect(DISTINCT contract.id) AS affected_contracts
ORDER BY changed_clause
