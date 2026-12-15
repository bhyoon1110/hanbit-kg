// quality/queries.cypher — 품질 질의 (책 7.8). 막지 못한 것을 찾는다.

// :name completeness_coils_without_traversal — 최근 30일 생산 코일 중 통과 사건이 없는 것
MATCH (c:Coil)
WHERE c.produced_at > datetime($now) - duration({days: 30})
  AND NOT EXISTS { (:Traversal)-[:SUBJECT]->(c) }
RETURN count(c) AS coils_without_traversal;

// :name alias_consistency — 같은 표기·같은 시스템·겹치는 유효 구간이 서로 다른 대상을 가리키는 별칭
MATCH (a1:Alias)-[:REFERS_TO]->(t1), (a2:Alias)-[:REFERS_TO]->(t2)
WHERE a1.notation = a2.notation AND a1.source_system = a2.source_system
  AND a1.source_system <> 'VERNACULAR'        // 현장 명칭의 모호성은 정상이다
  AND elementId(a1) < elementId(a2) AND t1 <> t2
  AND coalesce(a1.valid_from, datetime('0001-01-01T00:00:00Z')) < coalesce(a2.valid_to, datetime('9999-12-31T00:00:00Z'))
  AND coalesce(a2.valid_from, datetime('0001-01-01T00:00:00Z')) < coalesce(a1.valid_to, datetime('9999-12-31T00:00:00Z'))
RETURN a1.notation AS notation, a1.source_system AS source_system, t1.id AS target1, t2.id AS target2;

// :name c01_overlapping_installs — C-01 탐지 (5.10, 3.8)
MATCH (p1:Part)-[r1:INSTALLED_IN]->(loc:FunctionalLocation)<-[r2:INSTALLED_IN]-(p2:Part)
WHERE elementId(r1) < elementId(r2)
  AND r1.valid_from < coalesce(r2.valid_to, datetime('9999-12-31T00:00:00Z'))
  AND r2.valid_from < coalesce(r1.valid_to, datetime('9999-12-31T00:00:00Z'))
RETURN loc.id AS location_id, p1.id AS part1, p2.id AS part2;

// :name parts_at_non_leaf — 하위 자리가 있는 자리에 직접 붙은 베어링 (14.9 장면 B 탐지)
MATCH (p:Part {part_class: 'bearing'})-[r:INSTALLED_IN]->(fl:FunctionalLocation)
WHERE (fl)-[:CONTAINS]->(:FunctionalLocation)
RETURN fl.id AS location_id, p.id AS part_id, r.valid_from AS since;
