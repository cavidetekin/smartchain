"""Toplam satırı (K-210): `POST /<liste>/totals` süzgeçten geçen bütün satırların ara toplamları; gruplamayla aynı türler ve birim kuralı.
Sentetik v0 ile veritabanı testleri; geçici değişiklikler testin sonunda geri alınır."""
import pytest
from sqlalchemy import text

from test_lists_api import api, query  # noqa: F401  (fikstür ve yardımcılar)

pytestmark = pytest.mark.db

LEVEL = [{"field": "MaterialLevel", "op": "in", "values": ["Yarı mamul"]}]


def totals(api, path="/api/materials", **body):
    r = api.post(f"{path}/totals", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_each_aggregate_function_matches_database(api, db_engine):
    """Her tür için toplam doğrudan SQL'le karşılaştırılır; süzgeçten geçen bütün satırlar."""
    where = "VersionTo IS NULL AND MaterialLevel = N'Yarı mamul'"
    try:
        with db_engine.begin() as conn:
            conn.execute(text("UPDATE core.Material SET StockCoverageDays = 0 WHERE Code = 'ALT-001' AND VersionTo IS NULL"))
            conn.execute(text(f"UPDATE core.Material SET MaxStock = Id % 5 + 1 WHERE {where} AND Id % 2 = 0"))
            row = conn.execute(text(f"""SELECT SUM(StockCoverageDays), AVG(StockCoverageDays),
                SUM(StockCoverageDays) / NULLIF(SUM(CASE WHEN StockCoverageDays <> 0 THEN 1 END), 0),
                MIN(StockCoverageDays), MAX(StockCoverageDays), COUNT(StockCoverageDays),
                SUM(StockCoverageDays * MaxStock) / SUM(CASE WHEN StockCoverageDays IS NOT NULL THEN MaxStock END), COUNT(*)
                FROM core.Material WHERE {where}""")).one()
        expected = dict(zip(["sum", "avg", "avg_nonzero", "min", "max", "count", "wavg"], row[:7]))
        for fn, want in expected.items():
            spec = {"fn": fn, "weight": "MaxStock"} if fn == "wavg" else {"fn": fn}
            t = totals(api, filters=LEVEL, aggregates={"StockCoverageDays": spec})
            assert t["aggregates"]["StockCoverageDays"] == pytest.approx(float(want)), fn
            assert t["count"] == row[7]
    finally:
        with db_engine.begin() as conn:
            conn.execute(text("UPDATE core.Material SET StockCoverageDays = 2 WHERE Code = 'ALT-001' AND VersionTo IS NULL"))
            conn.execute(text(f"UPDATE core.Material SET MaxStock = NULL WHERE {where}"))


def test_count_and_values_equal_grouped_root_and_query(api):
    body = {"fields": ["Code", "SafetyStock", "StockCoverageDays"], "filters": [{"field": "MaterialLevel", "op": "in", "values": ["Hammadde", "Yarı mamul"]}]}
    t = totals(api, **body)
    g = api.post("/api/materials/groups", json={**body, "group_by": ["MaterialGroup"]}).json()
    assert t["count"] == g["filtered"] == query(api, fields=["Code"], filters=body["filters"])["filtered"]
    assert t["aggregates"] == pytest.approx(g["aggregates"])
    assert t["aggregate_specs"] == {"SafetyStock": {"fn": "sum"}, "StockCoverageDays": {"fn": "avg"}}   # varsayılanlar görünen kolonlarda
    assert t["unit_decimals"] == g["unit_decimals"] and t["mixed_units"] == g["mixed_units"] == []


def test_all_rows_without_filter_and_none_type(api):
    t = totals(api, fields=["Code", "SafetyStock"], aggregates={"SafetyStock": {"fn": "none"}})
    assert t["count"] == 202 and t["aggregates"] == {} and t["aggregate_specs"] == {}


def test_no_rows_gives_zero_count_and_empty_values(api):
    t = totals(api, fields=["Code", "SafetyStock"], filters=[{"field": "Code", "op": "equals", "value": "YOK-BÖYLE-BİR-KOD"}])
    assert t["count"] == 0 and t["aggregates"] == {"SafetyStock": None}


def test_mixed_units_have_no_quantity_total(api, db_engine):
    try:
        with db_engine.begin() as conn:  # bir KG malzemeye geçici güvenlik stoğu: ADET + KG
            conn.execute(text("UPDATE core.Material SET SafetyStock = 1.5 WHERE Code = 'HAM-001' AND VersionTo IS NULL"))
        t = totals(api, fields=["Code", "SafetyStock"], aggregates={"SafetyStock": {"fn": "sum"}})
        assert t["aggregates"]["SafetyStock"] is None and t["mixed_units"] == ["SafetyStock"]
        assert totals(api, aggregates={"SafetyStock": {"fn": "count"}})["aggregates"]["SafetyStock"] > 0   # sayı birim kuralına girmez
    finally:
        with db_engine.begin() as conn:
            conn.execute(text("UPDATE core.Material SET SafetyStock = NULL WHERE Code = 'HAM-001' AND VersionTo IS NULL"))


def test_validation_is_the_same_as_grouping(api):
    r = api.post("/api/materials/totals", json={"aggregates": {"Name": {"fn": "sum"}}})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "aggregates.Name"
    r = api.post("/api/materials/totals", json={"filters": [{"field": "Yok", "op": "eq", "value": 1}]})
    assert r.status_code == 422


def test_plan_list_totals(api, db_engine):
    """Plan listesi (K-208): en son biten planın satırları; toplam satır sorgusuyla aynı kapsam."""
    path = "/api/plan-capacity-load"
    t = totals(api, path, fields=["SupplyNo", "CapacityUsage"], aggregates={"CapacityUsage": {"fn": "sum"}})
    rows = api.post(f"{path}/query", json={"fields": ["SupplyNo", "CapacityUsage"], "limit": 1}).json()
    assert t["count"] == rows["filtered"] and t["count"] > 0
    assert t["aggregates"]["CapacityUsage"] > 0
