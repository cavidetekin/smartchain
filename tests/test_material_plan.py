"""Malzeme planı (K-214, geliştirme 8.3): malzeme × dönem önbelleği (stok denklemi, tedarik ve ihtiyaç kaynakları, kalan ihtiyaç, gecikme, Eksik),
temin süresi, Malzeme planı listeleri (dönem tablosu, özet, hareketler, tedarik planı, pegging; ağaç çiftleri, `SideKeys`), hazır görünümler,
Stok haritasının satır listesi ve Pegging zinciri.

Sentetik v0'da ve plan fikstürüyle (Smartchain_test). Fikstür planları yoksa yükler.
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.main import create_app
from app.api.permissions import END_USER, KEY_USER
from app.api.services import lists as list_service
from app.data.synthetic import plan
from app.periods import periods as period_list
from app.planning import material_periods as mp, movements as mv, runs

from auth_helpers import auth, delete_users, ensure_user

pytestmark = pytest.mark.db
Z = Decimal("0")


@pytest.fixture(scope="module")
def world(db_engine):
    with Session(db_engine) as s:
        base = s.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar()
        if runs.latest(s, base) is None:
            plan.load_plans(s)
            s.commit()
        run, version = runs.latest(s, base)
        periods = period_list.read(s, base, list_service.today())
        mp.ensure(s, run, periods)
    with db_engine.begin() as c:
        users = {KEY_USER: ensure_user(c, "pytest.mplan.key", KEY_USER), END_USER: ensure_user(c, "pytest.mplan.end", END_USER)}
        c.execute(sa.text("UPDATE adm.AppUser SET ScenarioDefinitionId = NULL WHERE Id IN (:a, :b)"), {"a": users[KEY_USER], "b": users[END_USER]})
    yield {"base": base, "run": run, "version": version, "periods": periods, "users": users}
    with db_engine.begin() as c:
        c.execute(sa.text("DELETE FROM adm.ViewPreset"))
        c.execute(sa.text("DELETE d FROM adm.TableViewDefault d JOIN adm.TableView v ON v.Id = d.ViewId WHERE v.ListName LIKE N'plan-material%' OR v.ListName LIKE N'plan-pegging%'"))
        c.execute(sa.text("DELETE FROM adm.TableView WHERE ListName LIKE N'plan-material%' OR ListName LIKE N'plan-pegging%'"))
        delete_users(c, list(users.values()))


@pytest.fixture(scope="module")
def api(world):
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(world["users"][KEY_USER]))
    return client


def post(api, path, status=200, **body):
    r = api.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def cached(c, run) -> list[dict]:
    return [dict(r) for r in c.execute(sa.text("SELECT * FROM cache.MaterialPeriod WHERE PlanRunId = :r ORDER BY LocationId, MaterialId, PeriodStart"),
                                       {"r": run}).mappings()]


# --- önbellek ------------------------------------------------------------------------------------------------------------------------------

def test_cache_rows_and_stock_equation(db_engine, world):
    """Her malzemede planın bütün dönemleri; denklem: dönem sonu = dönem başı + toplam tedarik − toplam ihtiyaç; dönem başı önceki dönemin sonu;
    ilk dönemin dönem başı = Stok + Kalitedeki stok; stok yalnız ilk dönemde; toplamlar kalemlerinin toplamı; Fason üretimin içinden."""
    with db_engine.connect() as c:
        rows = cached(c, world["run"])
        state = c.execute(sa.text("SELECT CodeVersion, DateFrom, DateTo FROM cache.PlanCacheState WHERE CacheName = :n AND PlanRunId = :r"),
                          {"n": mp.CACHE_NAME, "r": world["run"]}).one()
    assert rows and state.CodeVersion == mp.CODE_VERSION and state.DateFrom == world["periods"][0].start and state.DateTo == world["periods"][-1].end
    starts = [p.start for p in world["periods"]]
    by: dict[tuple, list[dict]] = {}
    for r in rows:
        by.setdefault((r["LocationId"], r["MaterialId"]), []).append(r)
    for key, series in by.items():
        assert [r["PeriodStart"] for r in series] == starts, key
        prev = None
        for i, r in enumerate(series):
            assert r["ClosingStock"] == r["OpeningStock"] + r["TotalSupply"] - r["TotalRequirement"], key
            assert r["TotalSupply"] == r["PurchaseOrderSupply"] + r["PurchasePlanSupply"] + r["WorkOrderSupply"] + r["ProductionPlanSupply"]
            assert r["SubcontractSupply"] <= r["WorkOrderSupply"] + r["ProductionPlanSupply"]
            assert r["Demand"] == r["FirmOrderDemand"] + r["QuoteDemand"] + r["OnHoldDemand"] + r["ForecastDemand"]
            assert r["TotalRequirement"] == r["Demand"] + r["ProductionRequirement"]
            assert r["RemainingRequirement"] == r["RemainingDemand"] + r["RemainingProductionRequirement"]
            assert r["SafetyStockShortfall"] == max(Z, r["SafetyStock"] - r["ClosingStock"])
            assert r["HasShortage"] == (r["ClosingStock"] < 0 or r["RemainingRequirement"] > 0)
            if i == 0:
                assert r["OpeningStock"] == r["Stock"] + r["QualityStock"]
            else:
                assert r["Stock"] == r["QualityStock"] == Z and r["OpeningStock"] == prev["ClosingStock"]
            prev = r


def test_cache_sources_match_plan_outputs(db_engine, world):
    """Tedarik tedarik planından (satın alma siparişi hareketlerden), ihtiyaç hareketlerden; satırlar hareketi, talebi ya da güvenlik stoğu olan malzemeler."""
    run, ver = world["run"], world["version"]
    with db_engine.connect() as c:
        totals = c.execute(sa.text("SELECT SUM(TotalSupply), SUM(TotalRequirement), SUM(PurchaseOrderSupply), SUM(ProductionPlanSupply + WorkOrderSupply), "
                                   "SUM(PurchasePlanSupply), SUM(Demand) FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": run}).one()
        first = world["periods"][0].start
        last = world["periods"][-1].end
        tx = c.execute(sa.text("SELECT "
                               "SUM(CASE WHEN Direction = '+' AND MainMovement IN (N'Satın alma', N'Üretim') THEN Quantity ELSE 0 END), "
                               "SUM(CASE WHEN Direction = '-' AND MainMovement IN (N'Talep', N'Üretim ihtiyacı') THEN Quantity ELSE 0 END), "
                               "SUM(CASE WHEN MovementType = N'Satın alma siparişi' THEN Quantity ELSE 0 END), "
                               "SUM(CASE WHEN Direction = '-' AND MainMovement = N'Talep' THEN Quantity ELSE 0 END) "
                               "FROM planning.MaterialTransaction WHERE PlanRunId = :r AND PeriodStart <= :last"), {"r": run, "last": last}).one()
        sp = c.execute(sa.text("SELECT SUM(CASE WHEN SupplyType = N'Üretim' THEN Quantity ELSE 0 END), "
                               "SUM(CASE WHEN SupplyType = N'Satın alma' THEN COALESCE(RoundedQuantity, Quantity) ELSE 0 END) "
                               "FROM planning.PlannedSupply WHERE PlanRunId = :r AND IsIncluded = 1 AND Quantity > 0 AND PeriodStart <= :last"),
                       {"r": run, "last": last}).one()
        keys = {(r[0], r[1]) for r in c.execute(sa.text("SELECT DISTINCT LocationId, MaterialId FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": run})}
        moved = {(r[0], r[1]) for r in c.execute(sa.text("SELECT DISTINCT LocationId, MaterialId FROM planning.MaterialTransaction WHERE PlanRunId = :r"), {"r": run})}
        safety = {(r[0], r[1]) for r in c.execute(sa.text(
            "SELECT LocationId, Id FROM core.Material WHERE VersionFrom <= :v AND (VersionTo IS NULL OR VersionTo >= :v) AND SafetyStock > 0 "
            "AND ISNULL(IsActive, 1) = 1"), {"v": ver})}
    assert totals[0] == tx[0] and totals[1] == tx[1] and totals[2] == tx[2] and totals[5] == tx[3]
    assert totals[3] == sp[0] and totals[4] == sp[1]
    assert moved <= keys and safety <= keys
    assert first <= world["periods"][-1].start


def test_remaining_requirement_and_late_demand(db_engine, world):
    """Kalan ihtiyaç pegging'de boşta kalan: talepte talep satırı (vade döneminde), üretim ihtiyacında hareket; karşılanmayan talep Toplam ihtiyaç'a girmez.
    Geciken talep vade dönemine; birikimli geciken talep son dönemde hiç karşılanmayan miktara iner."""
    run = world["run"]
    with db_engine.connect() as c:
        got = c.execute(sa.text("SELECT SUM(RemainingDemand), SUM(RemainingProductionRequirement), SUM(LateDemand) FROM cache.MaterialPeriod WHERE PlanRunId = :r"),
                        {"r": run}).one()
        demand_rem = c.execute(sa.text(
            "SELECT SUM(CASE WHEN d.DemandQuantity > ISNULL(p.q, 0) THEN d.DemandQuantity - ISNULL(p.q, 0) ELSE 0 END) FROM planning.PlannedDemand d "
            "JOIN core.Material m ON m.Id = d.MaterialId AND m.VersionTo IS NULL "
            "LEFT JOIN (SELECT f.PlannedDemandId AS id, SUM(g.Quantity) AS q FROM planning.Pegging g JOIN planning.MaterialTransaction t ON t.Id = g.DemandTransactionId "
            "           JOIN planning.DemandFulfillment f ON f.Id = t.DemandFulfillmentId WHERE g.PlanRunId = :r GROUP BY f.PlannedDemandId) p ON p.id = d.Id "
            "WHERE d.PlanRunId = :r AND d.IsIncluded = 1 AND d.DuePeriodStart IS NOT NULL AND (d.Uom IS NULL OR d.Uom = m.BaseUom)"), {"r": run}).scalar()
        need_rem = c.execute(sa.text(
            "SELECT SUM(CASE WHEN t.Quantity > ISNULL(g.q, 0) THEN t.Quantity - ISNULL(g.q, 0) ELSE 0 END) FROM planning.MaterialTransaction t "
            "LEFT JOIN (SELECT DemandTransactionId AS id, SUM(Quantity) AS q FROM planning.Pegging WHERE PlanRunId = :r GROUP BY DemandTransactionId) g ON g.id = t.Id "
            "WHERE t.PlanRunId = :r AND t.MainMovement = N'Üretim ihtiyacı'"), {"r": run}).scalar()
        late = c.execute(sa.text("SELECT SUM(f.Quantity) FROM planning.DemandFulfillment f JOIN planning.PlannedDemand d ON d.Id = f.PlannedDemandId "
                                 "WHERE f.PlanRunId = :r AND d.IsIncluded = 1 AND d.DuePeriodStart IS NOT NULL AND f.PeriodStart > d.DuePeriodStart"), {"r": run}).scalar()
        unmet = c.execute(sa.text("SELECT ISNULL(SUM(DemandQuantity - ISNULL(FulfilledQuantity, 0)), 0) FROM planning.PlannedDemand "
                                  "WHERE PlanRunId = :r AND IsIncluded = 1 AND DuePeriodStart IS NOT NULL"), {"r": run}).scalar()
        cum_last = c.execute(sa.text("SELECT SUM(CumulativeLateDemand) FROM cache.MaterialPeriod WHERE PlanRunId = :r AND PeriodStart = :p"),
                             {"r": run, "p": world["periods"][-1].start}).scalar()
    assert got[0] == (demand_rem or Z) and got[1] == (need_rem or Z) and got[2] == (late or Z)
    assert cum_last == unmet


def test_cache_rebuilds_when_stale_and_cleans_orphans(db_engine, world):
    """Kod sürümü ya da dönem aralığı farklıysa yeniden kurulur; silinen önbellek ilk kullanımda yeniden üretilir."""
    with Session(db_engine) as s:
        s.execute(sa.text("UPDATE cache.PlanCacheState SET CodeVersion = 0 WHERE CacheName = :n AND PlanRunId = :r"), {"n": mp.CACHE_NAME, "r": world["run"]})
        s.commit()
        assert mp.ensure(s, world["run"], world["periods"]) == "built"
        assert mp.ensure(s, world["run"], world["periods"]) == "ready"
        mp.drop(s, world["run"])
        s.commit()
        assert mp.ensure(s, world["run"], world["periods"]) == "built"
        n = s.execute(sa.text("SELECT COUNT(*) FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": world["run"]}).scalar()
    assert n == len({(r["LocationId"], r["MaterialId"]) for r in cached(db_engine.connect(), world["run"])}) * len(world["periods"])


def test_lead_time_working_days():
    """İş günü: Pazartesi–Cuma, fabrika takviminde kapalı olmayan; takvim günü düz eklenir; kesirli gün yukarı yuvarlanır."""
    friday = date(2026, 12, 4)
    assert mp.add_days(friday, 3, False, set()) == date(2026, 12, 7)
    assert mp.add_days(friday, 1, True, set()) == date(2026, 12, 7)                  # hafta sonu atlanır
    assert mp.add_days(friday, 2, True, {date(2026, 12, 7)}) == date(2026, 12, 9)    # kapalı gün atlanır
    assert mp.add_days(friday, Decimal("1.5"), True, set()) == date(2026, 12, 8)
    assert mp.add_days(friday, 0, True, set()) == friday


# --- listeler ------------------------------------------------------------------------------------------------------------------------------

def query(api, name, filters=(), fields=None, sort=(), limit=5000):
    """Sorgu, parça parça (parça büyüklüğü ListChunkSize)."""
    out, chunk = [], 100
    while len(out) < limit:
        body = {"filters": list(filters), "sort": list(sort), "offset": len(out), "limit": chunk, **({"fields": fields} if fields else {})}
        rows = post(api, f"/api/{name}/query", **body)["rows"]
        out += rows
        if len(rows) < chunk:
            break
    return out[:limit]


def a_material(db_engine, world, where="1 = 1"):
    with db_engine.connect() as c:
        return c.execute(sa.text(f"SELECT TOP 1 MaterialId FROM cache.MaterialPeriod WHERE PlanRunId = :r AND {where} GROUP BY MaterialId ORDER BY MaterialId"),
                         {"r": world["run"]}).scalar()


def dec(v) -> Decimal:
    return Decimal(str(v))


def test_material_period_list(api, db_engine, world):
    """Malzeme × dönem: malzemenin bütün dönemleri, önbellekteki değerlerle; dönem anahtarıyla süzülür."""
    mid = a_material(db_engine, world, "TotalSupply > 0")
    rows = query(api, "plan-material-period", [{"field": "MaterialId", "op": "eq", "value": mid}],
                 ["MaterialCode", "Period", "PeriodStart", "OpeningStock", "TotalSupply", "TotalRequirement", "ClosingStock", "HasShortage", "WithinLeadTime",
                  "ScenarioName", "PlanVersion"], [{"field": "PeriodStart", "dir": "asc"}])
    assert [r["PeriodStart"] for r in rows] == [p.start.isoformat() for p in world["periods"]]
    assert [r["Period"] for r in rows] == [p.label for p in world["periods"]]
    assert all(dec(r["ClosingStock"]) == dec(r["OpeningStock"]) + dec(r["TotalSupply"]) - dec(r["TotalRequirement"]) for r in rows)
    assert rows[0]["ScenarioName"] and rows[0]["PlanVersion"]
    two = [p.start.isoformat() for p in world["periods"][:2]]
    picked = query(api, "plan-material-period", [{"field": "MaterialId", "op": "eq", "value": mid}, {"field": "PeriodKey", "op": "in", "values": two}],
                   ["PeriodStart"])
    assert sorted(r["PeriodStart"] for r in picked) == two
    cols = api.get("/api/plan-material-period/columns").json()
    assert cols["period_table"] and [c["field"] for c in cols["columns"]][:6] == ["ScenarioName", "PlanVersion", "LocationCode", "MaterialCode", "MaterialName", "Uom"]


def test_lead_time_for_purchased_materials(api, db_engine, world):
    """Satın alınan malzemede temin süresi (sabit + mal kabul); Temin süresi içinde: dönem başı ≤ bugün + süre. Tedarikçisi olmayanda boş."""
    with Session(db_engine) as s:
        found = mp.lead_times(s, world["base"], world["version"], list_service.today())
    assert found
    planned = [m for m in found if a_material(db_engine, world, f"MaterialId = {int(m)}")]
    assert planned
    mid = planned[0]
    days, end = found[mid]
    rows = query(api, "plan-material-period", [{"field": "MaterialId", "op": "eq", "value": mid}], ["PeriodStart", "LeadTimeDays", "WithinLeadTime"])
    assert rows and all(dec(r["LeadTimeDays"]) == dec(days) for r in rows)
    assert all(r["WithinLeadTime"] == (date.fromisoformat(r["PeriodStart"]) <= end) for r in rows)
    produced = a_material(db_engine, world, "ProductionPlanSupply > 0")
    if produced not in found:
        rows = query(api, "plan-material-period", [{"field": "MaterialId", "op": "eq", "value": produced}], ["LeadTimeDays", "WithinLeadTime"])
        assert all(r["LeadTimeDays"] is None and r["WithinLeadTime"] is None for r in rows)


def test_summary_list(api, db_engine, world):
    """Özet: malzeme başına satır; eksiği olan üstte; değerler dönem satırlarından."""
    rows = query(api, "plan-material-summary", fields=["MaterialCode", "HasShortage", "FirstShortagePeriod", "TotalSupply", "TotalRequirement", "OnHandStock",
                                                     "MinClosingStock", "ShortagePeriods"])
    with db_engine.connect() as c:
        n = c.execute(sa.text("SELECT COUNT(DISTINCT MaterialId) FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": world["run"]}).scalar()
        agg = {r[0]: tuple(r[1:]) for r in c.execute(sa.text(
            "SELECT m.Code, SUM(c.TotalSupply), SUM(c.TotalRequirement), MIN(c.ClosingStock), SUM(CASE WHEN c.HasShortage = 1 THEN 1 ELSE 0 END) "
            "FROM cache.MaterialPeriod c JOIN core.Material m ON m.Id = c.MaterialId AND m.VersionTo IS NULL WHERE c.PlanRunId = :r GROUP BY m.Code"),
            {"r": world["run"]})}
    assert len(rows) == n
    flags = [r["HasShortage"] for r in rows]
    assert flags == sorted(flags, reverse=True)                       # eksiği olan üstte
    for r in rows[:20]:
        s, req, low, short = agg[r["MaterialCode"]]
        assert (dec(r["TotalSupply"]), dec(r["TotalRequirement"]), dec(r["MinClosingStock"]), r["ShortagePeriods"]) == (s, req, low, short)
        assert (r["FirstShortagePeriod"] is not None) == r["HasShortage"]
    # dönem alanı dönemin başlangıç tarihidir (K-214 madde 14 g): eksiği olan ilk satırın ilk eksik dönemi, önbellekteki ilk eksik dönem başı
    first = next(r for r in rows if r["HasShortage"])
    with db_engine.connect() as c:
        start = c.execute(sa.text("SELECT MIN(c.PeriodStart) FROM cache.MaterialPeriod c JOIN core.Material m ON m.Id = c.MaterialId AND m.VersionTo IS NULL "
                                  "WHERE c.PlanRunId = :r AND m.Code = :m AND c.HasShortage = 1"), {"r": world["run"], "m": first["MaterialCode"]}).scalar()
    assert first["FirstShortagePeriod"] == start.isoformat()
    kinds = {c["field"]: c for c in api.get("/api/plan-material-summary/columns").json()["columns"]}
    assert kinds["FirstShortagePeriod"]["type"] == "date" and "FirstShortagePeriodStart" not in kinds


def test_transactions_supply_and_pegging_lists(api, db_engine, world):
    """Hareketler ve tedarik planı malzeme ve dönem anahtarıyla; Pegging malzemenin kendi tarafındaki dönemle (`SideKeys`): tedarik tarafında tedarik
    dönemi, ihtiyaç tarafında (kullanan malzeme) ihtiyaç dönemi. Ağaç çiftleri kolon cevabında; kök bağ zincirin en üstü."""
    run = world["run"]
    with db_engine.connect() as c:
        mid, period = c.execute(sa.text("SELECT TOP 1 ConsumingMaterialId, DemandPeriodStart FROM planning.Pegging WHERE PlanRunId = :r "
                                        "AND ConsumingMaterialId IS NOT NULL ORDER BY Id"), {"r": run}).one()
        key = period.isoformat()
        expected = {r[0] for r in c.execute(sa.text(
            "SELECT Id FROM planning.Pegging WHERE PlanRunId = :r AND ((MaterialId = :m AND SupplyPeriodStart = :p) OR (ConsumingMaterialId = :m AND DemandPeriodStart = :p))"),
            {"r": run, "m": mid, "p": period})}
        all_side = {r[0] for r in c.execute(sa.text("SELECT Id FROM planning.Pegging WHERE PlanRunId = :r AND (MaterialId = :m OR ConsumingMaterialId = :m)"),
                                            {"r": run, "m": mid})}
        tx = c.execute(sa.text("SELECT COUNT(*) FROM planning.MaterialTransaction WHERE PlanRunId = :r AND MaterialId = :m AND PeriodStart = :p"),
                       {"r": run, "m": mid, "p": period}).scalar()
        sp = c.execute(sa.text("SELECT COUNT(*) FROM planning.PlannedSupply WHERE PlanRunId = :r AND MaterialId = :m"), {"r": run, "m": mid}).scalar()
    got = query(api, "plan-pegging", [{"field": "SideKeys", "op": "contains", "values": [f"|{mid}@{key}|"]}], ["PeggingId"])
    assert expected and {r["PeggingId"] for r in got} == expected
    got = query(api, "plan-pegging", [{"field": "SideKeys", "op": "contains", "values": [f"|{mid}@"]}], ["PeggingId"])
    assert {r["PeggingId"] for r in got} == all_side
    rows = query(api, "plan-material-transaction", [{"field": "MaterialId", "op": "eq", "value": mid}, {"field": "PeriodKey", "op": "in", "values": [key]}],
                 ["MainMovement", "Quantity", "PeggedQuantity", "UnpeggedQuantity", "Period"])
    assert len(rows) == tx and all(r["Period"] == key for r in rows)        # dönem: başlangıç tarihi (K-214 madde 14 g)
    cols = {c["field"]: c for c in api.get("/api/plan-material-transaction/columns").json()["columns"]}
    assert (cols["PeggedQuantity"]["label"], cols["UnpeggedQuantity"]["label"]) == ("Eşleşen miktar", "Kalan miktar")
    assert "ihtiyaçlara giden" in cols["PeggedQuantity"]["note"] and "kalan ihtiyaç" in cols["UnpeggedQuantity"]["note"]
    assert cols["Period"]["type"] == "date"
    peg = query(api, "plan-pegging", [{"field": "SideKeys", "op": "contains", "values": [f"|{mid}@{key}|"]}], ["SupplyPeriod", "SupplyPeriodStart", "DemandPeriod"])
    assert all(r["SupplyPeriod"] == r["SupplyPeriodStart"] for r in peg)
    assert len(query(api, "plan-planned-supply", [{"field": "MaterialId", "op": "eq", "value": mid}], ["SupplyNo"])) == sp
    cols = api.get("/api/plan-pegging/columns").json()
    assert [t["id"] for t in cols["trees"]] == ["ust-bag", "kok-talep"] and "trees" not in api.get("/api/plan-material-period/columns").json()
    tree = query(api, "plan-pegging", fields=["PeggingId", "ParentPeggingId", "RootPeggingId", "Level"])
    by = {r["PeggingId"]: r for r in tree}
    for r in tree:
        if r["ParentPeggingId"] in by:
            assert r["RootPeggingId"] == by[r["ParentPeggingId"]]["RootPeggingId"]
        if r["ParentPeggingId"] is None:
            assert r["RootPeggingId"] == r["PeggingId"]
    # ağaç kipi ataları kayıt alanının liste filtresiyle okur (sayı ya da sayı metni); sayı olmayan değer reddedilir
    some = [tree[0]["PeggingId"], tree[-1]["PeggingId"]]
    got = query(api, "plan-pegging", [{"field": "PeggingId", "op": "in", "values": [str(some[0]), some[1]]}], ["PeggingId"])
    assert {r["PeggingId"] for r in got} == set(some)
    bad = api.post("/api/plan-pegging/query", json={"filters": [{"field": "PeggingId", "op": "in", "values": ["x"]}], "offset": 0, "limit": 10})
    assert bad.status_code == 422, bad.text


def test_presets_and_stock_map(api, db_engine, world):
    """Hazır görünümler kapsamlarında; Stok haritası Özet satırında, kutular malzeme × dönemden; Pegging'de Ağaç görünümü çiftle saklanır."""
    def listed(lst, scope):
        r = api.get(f"/api/{lst}/views?scope={scope}")
        assert r.status_code == 200, r.text
        return r.json()
    assert [p["title"] for p in listed("plan-material-summary", "stok-haritasi")["presets"]] == ["Stok"]
    durum = listed("plan-material-period", "malzeme-durumu")["presets"]
    assert [p["title"] for p in durum] == ["Standart", "Detaylı", "Eksikler"]
    peg = listed("plan-pegging", "malzeme-pegging")["presets"]
    assert [p["title"] for p in peg] == ["Tek seviye", "Ağaç"] and peg[1]["definition"]["tree"] == "ust-bag" and "tree" not in peg[0]["definition"]
    detailed = durum[1]["definition"]["pivot"]["values"]
    assert 8 < len(detailed) <= 40 and detailed[0]["field"] == "OpeningStock" and detailed[0]["fn"] == "first"
    info = api.get("/api/plan-material-summary/gantt").json()
    assert [s["list"] for s in info["sources"]] == ["plan-material-period", "plan-material-transaction", "plan-planned-supply"]
    mid = a_material(db_engine, world)
    boxes = post(api, "/api/plan-material-period/gantt", row_list="plan-material-summary", start_field="PeriodStart", end_field="PeriodEnd",
                 rows=[mid], fields=["ClosingStock"], filters=[])
    assert boxes["boxes"] and all(b["row"] == mid for b in boxes["boxes"])


# --- Pegging zinciri -----------------------------------------------------------------------------------------------------------------------

def walk(node, side):
    yield node
    for c in node.get(side, []):
        yield from walk(c, side)


def test_pegging_chain(api, db_engine, world):
    """Üretim kaydından: solda peg edildiği ihtiyaçların sahipleri (talep ya da üst üretim), sağda bileşenlerinin tedarikleri; derinlik sınırında yalnız
    açılacak bir şey olup olmadığı; + ile bir seviye daha; transfer başlangıç olamaz; PNG izi."""
    run = world["run"]
    with db_engine.connect() as c:
        supply = c.execute(sa.text(
            "SELECT TOP 1 s.Id FROM planning.PlannedSupply s WHERE s.PlanRunId = :r AND s.SupplyType = N'Üretim' "
            "AND EXISTS (SELECT 1 FROM planning.MaterialTransaction t JOIN planning.Pegging g ON g.SupplyTransactionId = t.Id WHERE t.PlannedSupplyId = s.Id AND t.Direction = '+') "
            "AND EXISTS (SELECT 1 FROM planning.MaterialTransaction t JOIN planning.Pegging g ON g.DemandTransactionId = t.Id WHERE t.PlannedSupplyId = s.Id AND t.Direction = '-') "
            "ORDER BY s.Id"), {"r": run}).scalar()
        transfer = c.execute(sa.text("SELECT TOP 1 Id FROM planning.MaterialTransaction WHERE PlanRunId = :r AND MainMovement = N'Transfer'"), {"r": run}).scalar()
        pegging = c.execute(sa.text("SELECT TOP 1 Id FROM planning.Pegging WHERE PlanRunId = :r ORDER BY Id"), {"r": run}).scalar()
    root = post(api, "/api/plan-flow", start={"kind": "supply", "id": supply}, depth=3)["root"]
    assert root["role"] == "supply" and root["main"] == "Üretim" and root["material"]["code"] and root["has_left"] and root["has_right"]
    assert root["left"] and root["right"]
    assert all(n["role"] == "supply" for n in walk(root, "right") if n is not root)
    assert all(n["edge"]["quantity"] > 0 for n in root["left"] + root["right"])
    tops = [n for n in walk(root, "left") if not n.get("left")]
    assert any(n["main"] == "Talep" for n in tops) or any(n.get("has_left") for n in tops)
    deep = [n for n in walk(root, "right") if n.get("has_right") and "right" not in n]
    if deep:
        more = post(api, "/api/plan-flow/expand", ref=deep[0]["ref"], side="right")["children"]
        assert more and all("has_right" in n for n in more)
    # ipucu satırları kaydın türüne göre (K-214 madde 14 c); başlangıçta "Bu bağın miktarı" yok, bağlı kutularda var
    keys = lambda n: [d["key"] for d in n["details"]]  # noqa: E731
    assert keys(root)[:3] == ["no", "material", "quantity"] and "start" in keys(root) and "fixed" in keys(root) and "edge" not in keys(root)
    by_main = {}
    for n in [*walk(root, "left"), *walk(root, "right")]:
        by_main.setdefault(n["main"], n)
    if "Talep" in by_main:
        t = keys(by_main["Talep"])
        assert t[0] == "order" and {"ordered", "fulfilled", "on_time", "late", "unmet", "last"} <= set(t) and "edge" not in t
    if "Satın alma" in by_main:
        assert {"supplier", "delivery", "edge"} <= set(keys(by_main["Satın alma"]))
    if "Stok" in by_main:
        assert {"warehouse", "quality", "edge"} <= set(keys(by_main["Stok"]))
    assert all(d["value"] not in (None, "", []) for n in [*walk(root, "left"), *walk(root, "right")] for d in n["details"])
    # çift tık: kutunun belgesinin bir hareketinden sıfırdan kurulur (K-214 madde 14 d)
    child = root["left"][0]
    again = post(api, "/api/plan-flow", start={"kind": "transaction", "id": int(child["ref"].split(":")[1].split(",")[0])}, depth=3)["root"]
    assert (again["main"], again["type"], again["no"], again["material"]["id"]) == (child["main"], child["type"], child["no"], child["material"]["id"])
    one = post(api, "/api/plan-flow", start={"kind": "supply", "id": supply})["root"]   # varsayılan: her yönde 1 seviye (K-215)
    assert one["left"] and all("left" not in n for n in one["left"]) and all("right" not in n for n in one.get("right", []))
    assert post(api, "/api/plan-flow", start={"kind": "pegging", "id": pegging})["root"]["role"] == "supply"
    if transfer:
        post(api, "/api/plan-flow", 404, start={"kind": "transaction", "id": transfer})
    post(api, "/api/plan-flow/expand", 404, ref="x:1", side="left")
    assert post(api, "/api/plan-flow/export-log", no="ÜP-000071")["file_name"] == "pegging-zinciri-ÜP-000071.png"


def test_end_user_reads_plan_screens(db_engine, world):
    """End user plan ekranlarını okur (43 okuma, K-216; docs/06 istisnası; 8.4A demo düzeltmesi): plan listeleri, sekmeler, plan koşuları, pegging zinciri
    ve Excel; kişisel görünüm serbest (K-99). Şirket Standart'ı ve sekme yönetimi kapalı."""
    from app.api.lists import LISTS
    from app.api.lists.plan_tables import PLAN_FUNCTION

    end = TestClient(create_app(), raise_server_exceptions=False)
    end.headers.update(auth(world["users"][END_USER]))
    plan_lists = [d.name for d in LISTS if d.function == PLAN_FUNCTION]
    assert {"plan-material-period", "plan-pegging", "plan-demand-fulfillment", "plan-resource-group-period"} <= set(plan_lists)
    for name in plan_lists:
        r = end.post(f"/api/{name}/query", json={"scenario_id": world["base"], "limit": 1})
        assert r.status_code == 200, (name, r.text)
    for no in ("10", "15", "33"):
        got = end.get(f"/api/screens/{no}/tabs")
        assert got.status_code == 200 and got.json()["can_manage"] is False, (no, got.text)
    assert end.get(f"/api/plan-runs?scenario_id={world['base']}").status_code == 200
    with db_engine.connect() as c:
        pegging = c.execute(sa.text("SELECT TOP 1 Id FROM planning.Pegging WHERE PlanRunId = :r ORDER BY Id"), {"r": world["run"]}).scalar()
    assert end.post("/api/plan-flow", json={"start": {"kind": "pegging", "id": pegging}}).status_code == 200
    assert end.post("/api/plan-material-summary/export", json={"scenario_id": world["base"], "fields": ["MaterialCode", "MaterialName"]}).status_code in (200, 202)  # Excel (86)
    made = end.post("/api/plan-material-summary/views", json={"name": "pytest End user", "definition": {"columns": [{"field": "MaterialCode"}]}})
    assert made.status_code == 201, made.text
    assert end.delete(f"/api/plan-material-summary/views/{made.json()['id']}").status_code == 204
    assert end.put("/api/plan-material-summary/views/standard", json={"definition": {"columns": [{"field": "MaterialCode"}]}}).status_code == 403
    assert end.put("/api/screens/15/tabs", json={"screen": [], "detail": []}).status_code == 403
