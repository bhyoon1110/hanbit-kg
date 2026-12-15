"""적재 파이프라인 (6장)."""
from datetime import datetime, timedelta, timezone

import pytest

from graph.model import GraphRecords
from pipeline.alias import AmbiguousAlias
from pipeline.validate import enforce_on_load
from tests.conftest import kst


@pytest.fixture(scope="module")
def resolver():
    from pipeline.load import Loader
    ld = Loader()
    ld.run()
    return ld.resolver


def test_old_code_resolves_only_before_reorg(resolver):
    assert resolver.resolve("FT-06-B", at=kst("2017-11-20T07:30")).target_id == "FL-01HQZ3"
    with pytest.raises(KeyError):
        resolver.resolve("FT-06-B", at=kst("2026-03-09T06:41"))


def test_vernacular_is_ambiguous_until_typed(resolver):
    with pytest.raises(AmbiguousAlias):
        resolver.resolve("6번 압연기", at=kst("2026-03-09T06:41"))
    assert resolver.resolve("6번 압연기", at=kst("2026-03-09T06:41"), expect_type="ControlUnit").target_id == "CU-PLC3-06"


def test_six_names_point_to_six_kinds(resolver):
    """1장의 여섯 이름은 서로 다른 종류의 대상을 가리킨다 (4장 판정표)."""
    at = kst("2026-03-09T06:48")
    kinds = {
        "L2_R6_DS_VIB": "Channel", "STAND_06": "ControlUnit", "FM_UNIT_6": "ProcessUnit",
        "EQ-FT-206": "FunctionalLocation", "6번 스탠드 구동측": "FunctionalLocation",
    }
    for notation, kind in kinds.items():
        assert resolver.resolve(notation, at=at).target_type == kind


def test_tag_rule_and_review_queue(built):
    recs, rep = built
    assert rep.resolution["rule"] == 42           # 사상 스탠드 태그 7 × 2측 × 3측정
    assert rep.resolution["review"] == 4          # 조압연 태그는 규칙 밖 — 사람 판정
    obs = [e for e in recs.edges if e.type == "OBSERVES" and e.src == "SN-ACC-11872"]
    assert obs and obs[0].dst == "FL-01HQZ3-DS" and obs[0].get("rule_id") == "tag_parser.v2"


def test_every_fact_carries_provenance(built):
    recs, _ = built
    for e in recs.edges:
        if e.type in ("INSTALLED_IN", "ASSIGNED_TO", "OBSERVES"):
            for k in ("source", "method", "assertion", "recorded_at"):
                assert e.get(k) is not None, (e.type, e.src, k)


def test_c01_blocks_overlapping_install():
    KST = timezone(timedelta(hours=9))
    r = GraphRecords()
    t = lambda d: datetime(2026, 1, d, tzinfo=KST)
    r.merge_edge("INSTALLED_IN", "PT-A", "FL-X", key=(1,), valid_from=t(1), valid_to=None, recorded_at=t(1))
    r.merge_edge("INSTALLED_IN", "PT-B", "FL-X", key=(2,), valid_from=t(5), valid_to=None, recorded_at=t(5))
    violations, _ = enforce_on_load(r)
    assert [v["constraint"] for v in violations] == ["C-01"]
    assert len([e for e in r.edges if e.type == "INSTALLED_IN"]) == 1


def test_report_extraction_keeps_evidence_spans(built):
    _, rep = built
    assert all(x["fields_with_span"] == 6 for x in rep.extraction)
    old = next(x for x in rep.extraction if x["report"] == "RPT-20171120-01")
    assert old["resolved_to"] == "FL-01HQZ3" and old["method"] == "alias"      # 9.1의 옛 보고서
