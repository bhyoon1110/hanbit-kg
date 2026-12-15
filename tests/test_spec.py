"""명세와 투영 (3~5장)."""
from ontology.spec import load_spec
from projections import to_neo4j, to_owl, to_shacl
from tools.check_cq_paths import check, load_cqs


def test_every_covered_cq_has_a_path_on_the_spec():
    spec = load_spec()
    for cq in load_cqs():
        findings = check(cq, spec)
        if cq.status == "blocked":
            assert findings, f"{cq.id} is blocked but passes — update its status"
        else:
            assert not findings, f"{cq.id}: {findings}"


def test_point_in_time_check_catches_non_temporal_relation():
    """5.10 셋째 검사: 경로 위에 구간 없는 관계가 섞이면 잡는다."""
    from tools.check_cq_paths import CompetencyQuestion
    spec = load_spec()
    cq = CompetencyQuestion("X", ["Order", "Organization", "assignedCustomer"], ["point_in_time"],
                            ["Order"], "Organization", "covered")
    kinds = {f.kind for f in check(cq, spec)}
    assert "non_temporal_on_path" in kinds


def test_missing_relation_is_reported():
    """5.7절 LOCATED_AT 누락을 재현: 관계를 빼면 CQ-11이 경로 없음으로 걸린다."""
    from tools.check_cq_paths import CompetencyQuestion
    spec = load_spec()
    involves = ["AnomalyInterval", "FunctionalLocation", "ProcessUnit", "Traversal", "Coil"]   # locatedAt 없음
    cq = CompetencyQuestion("CQ-11x", involves, [], ["AnomalyInterval"], "Coil", "covered")
    assert any(f.kind == "no_path" for f in check(cq, spec))


def test_generated_projections_are_up_to_date():
    """생성 파일을 손으로 고치지 않았는지 — 명세에서 다시 만든 것과 같아야 한다."""
    spec = load_spec()
    for mod in (to_neo4j, to_owl, to_shacl):
        assert mod.OUT.read_text(encoding="utf-8") == mod.render(spec), f"regenerate {mod.OUT.name}"


def test_modules_extend_but_do_not_redefine_core():
    spec = load_spec()
    assert spec.classes["Coil"].extends == "MaterialUnit"
    assert "Coil" in spec.subtypes("MaterialUnit")
