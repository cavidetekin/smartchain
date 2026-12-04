"""Talep karşılama (K-216, geliştirme 8.4; ekran 33): malzeme × dönem önbelleğinin karşılama kolonları, talep özeti, Talep karşılama satırları
(Durum, Zamanında oranı, Gecikme), müşteri ve proje toplamları, Karşılama detayı, Pegging'in kök talep filtresi, hazır görünümler, Karşılama
haritasının satır listesi ve talepten Pegging zinciri.

Sentetik v0'da ve plan fikstürüyle (Smartchain_test). Fikstür planları yoksa yükler.
"""
from decimal import Decimal

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.lists import plan_demand as pd
from app.api.main import create_app
from app.api.permissions import KEY_USER
from app.api.services import lists as list_service
from app.data.synthetic import plan
from app.periods import periods as period_list
from app.planning import material_periods as mp, runs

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
        user = ensure_user(c, "pytest.talep.key", KEY_USER)
        c.execute(sa.text("UPDATE adm.AppUser SET ScenarioDefinitionId = NULL WHERE Id = :a"), {"a": user})
    yield {"base": base, "run": run, "version": version, "periods": periods, "user": user}
    with db_engine.begin() as c:
        c.execute(sa.text("DELETE FROM adm.ViewPreset"))
        c.execute(sa.text("DELETE d FROM adm.TableViewDefault d JOIN adm.TableView v ON v.Id = d.ViewId WHERE v.ListName LIKE N'plan-demand%'"))
        c.execute(sa.text("DELETE FROM adm.TableView WHERE ListName LIKE N'plan-demand%'"))
        delete_users(c, [user])


@pytest.fixture(scope="module")
def api(world):
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(world["user"]))
    return client


def post(api, path, status=200, **body):
    r = api.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def query(api, name, filters=(), fields=None, sort=(), limit=5000):
    out, chunk = [], 100
    while len(out) < limit:
        body = {"filters": list(filters), "sort": list(sort), "offset": len(out), "limit": chunk, **({"fields": fields} if fields else {})}
        rows = post(api, f"/api/{name}/query", **body)["rows"]
        out += rows
        if len(rows) < chunk:
            break
    return out


def dec(v) -> Decimal:
    return Decimal("0") if v is None else Decimal(str(v))


def demands(c, run, where="1 = 1") -> list[dict]:
    return [dict(r) for r in c.execute(sa.text(f"SELECT * FROM planning.PlannedDemand WHERE PlanRunId = :r AND {where} ORDER BY Id"), {"r": run}).mappings()]


# --- önbellek ------------------------------------------------------------------------------------------------------------------------------

def test_cache_fulfillment_columns(db_engine, world):
    """Zamanında karşılanan + Geciken karşılanan = Talep (karşılama döneminde); Vadesi gelen talep vade döneminde; ikisi de karşılama satırlarından
    ve talep satırlarından dönem eşlemesiyle yeniden hesaplananla aynı. Karşılanmayan talep için kolon yok: Kalan ihtiyaç · Talep."""
    starts = [p.start for p in world["periods"]]
    ends = [p.end for p in world["periods"]]

    def period_of(day):
        return next((starts[i] for i, e in enumerate(ends) if day <= e), None)

    with db_engine.connect() as c:
        rows = [dict(r) for r in c.execute(sa.text("SELECT * FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": world["run"]}).mappings()]
        due = demands(c, world["run"], "IsIncluded = 1 AND DuePeriodStart IS NOT NULL")
        ful = [dict(r) for r in c.execute(sa.text("SELECT f.PlannedDemandId, f.PeriodStart, f.Quantity FROM planning.DemandFulfillment f WHERE f.PlanRunId = :r"),
                                          {"r": world["run"]}).mappings()]
        cols = {r[0] for r in c.execute(sa.text("SELECT name FROM sys.columns WHERE object_id = OBJECT_ID(N'cache.MaterialPeriod')"))}
    assert {"OnTimeFulfilled", "LateFulfilled", "DueDemand"} <= cols and "UnmetDemand" not in cols
    assert rows and all(r["OnTimeFulfilled"] + r["LateFulfilled"] == r["Demand"] for r in rows)
    by_id = {d["Id"]: d for d in due}
    want_due, want_on, want_late = {}, {}, {}
    for d in due:
        k = (d["MaterialId"], period_of(d["DuePeriodStart"]))
        want_due[k] = want_due.get(k, Z) + d["DemandQuantity"]
    for f in ful:
        d = by_id.get(f["PlannedDemandId"])
        fp = period_of(f["PeriodStart"])
        if d is None or fp is None:
            continue
        k = (d["MaterialId"], fp)
        target = want_on if fp <= period_of(d["DuePeriodStart"]) else want_late
        target[k] = target.get(k, Z) + f["Quantity"]
    got = {(r["MaterialId"], r["PeriodStart"]): r for r in rows}
    for k, q in want_due.items():
        assert got[k]["DueDemand"] == q, k
    for k, q in want_on.items():
        assert got[k]["OnTimeFulfilled"] == q, k
    for k, q in want_late.items():
        assert got[k]["LateFulfilled"] == q, k
    assert sum(r["DueDemand"] for r in rows) == sum(want_due.values())
    assert any(r["LateFulfilled"] > 0 for r in rows) and any(r["RemainingDemand"] > 0 for r in rows)   # fikstürde geciken ve karşılanmayan var


def test_material_period_list_has_fulfillment_values(api):
    cols = {c["field"]: c for c in api.get("/api/plan-material-period/columns").json()["columns"]}
    assert (cols["OnTimeFulfilled"]["label"], cols["LateFulfilled"]["label"], cols["DueDemand"]["label"]) == \
        ("Zamanında karşılanan", "Geciken karşılanan", "Vadesi gelen talep")
    assert cols["RemainingDemand"]["label"] == "Kalan ihtiyaç · Talep"


# --- listeler ------------------------------------------------------------------------------------------------------------------------------

def test_demand_material_summary(api, db_engine, world):
    """Talep özeti: yalnız plana dahil talebi olan malzemeler; toplamlar talep satırlarından; karşılanmayan ve geciken çok olan üstte."""
    rows = query(api, "plan-demand-material", fields=["MaterialId", "MaterialCode", "DemandQuantity", "FulfilledQuantity", "OnTimeQuantity", "LateQuantity",
                                                       "UnmetQuantity", "OnTimePct", "DemandCount", "UnmetCount"])
    with db_engine.connect() as c:
        inc = demands(c, world["run"], "IsIncluded = 1")
    by: dict[int, list[dict]] = {}
    for d in inc:
        by.setdefault(d["MaterialId"], []).append(d)
    assert {r["MaterialId"] for r in rows} == set(by) and all(r["Id"] == r["MaterialId"] for r in rows)
    for r in rows:
        ds = by[r["MaterialId"]]
        assert dec(r["DemandQuantity"]) == sum(d["DemandQuantity"] for d in ds)
        assert dec(r["UnmetQuantity"]) == sum(dec(d["UnmetQuantity"]) for d in ds) and r["DemandCount"] == len(ds)
        assert abs(float(r["OnTimePct"]) - float(sum(dec(d["OnTimeQuantity"]) for d in ds) / sum(d["DemandQuantity"] for d in ds))) < 1e-5
    keys = [(-dec(r["UnmetQuantity"]), -dec(r["LateQuantity"]), r["MaterialCode"]) for r in rows]
    assert keys == sorted(keys)
    cols = {c["field"]: c for c in api.get("/api/plan-demand-material/columns").json()["columns"]}
    assert cols["OnTimePct"]["percent"] and cols["LastFulfillmentPeriod"]["type"] == "date"


def test_planned_demand_rows_status_and_delay(api, db_engine, world):
    """Talep karşılama satırları (plana dahil olmayanlar dahil): Durum, Zamanında oranı, Gecikme (dönem); Sipariş ve Tahmin taban filtreleri."""
    rows = query(api, "plan-planned-demand", fields=["OrderNo", "DemandType", "IsIncluded", "DemandQuantity", "FulfilledQuantity", "LateQuantity",
                                                      "UnmetQuantity", "Status", "DelayPeriods", "DuePeriod", "LastFulfillmentPeriod", "OnTimePct"])
    with db_engine.connect() as c:
        all_rows = demands(c, world["run"])
    assert len(rows) == len(all_rows)
    starts = [p.start.isoformat() for p in world["periods"]]
    for r in rows:
        if not r["IsIncluded"]:
            want = pd.STATUS_OFF
        elif dec(r["FulfilledQuantity"]) <= 0:
            want = pd.STATUS_UNMET
        elif dec(r["UnmetQuantity"]) > 0:
            want = pd.STATUS_PARTIAL
        elif dec(r["LateQuantity"]) > 0:
            want = pd.STATUS_LATE
        else:
            want = pd.STATUS_ON_TIME
        assert r["Status"] == want, r
        if r["LastFulfillmentPeriod"] and r["DuePeriod"]:
            want_delay = 0 if dec(r["LateQuantity"]) <= 0 else sum(1 for s in starts if r["DuePeriod"] < s <= r["LastFulfillmentPeriod"])
            assert r["DelayPeriods"] == want_delay, r
    late = next(r for r in rows if r["OrderNo"] == "SO-1027")          # fikstür durum 1: kısmen geç
    assert late["Status"] == pd.STATUS_LATE and late["DelayPeriods"] == 1
    unmet = next(r for r in rows if r["OrderNo"] == "SO-1040")         # fikstür durum 2: hiç karşılanmayan
    assert unmet["Status"] == pd.STATUS_UNMET and unmet["LastFulfillmentPeriod"] is None
    orders = query(api, "plan-planned-demand", [{"field": "DemandType", "op": "in", "values": list(pd.ORDER_TYPES)}], ["DemandType"])
    forecasts = query(api, "plan-planned-demand", [{"field": "DemandType", "op": "in", "values": [pd.FORECAST]}], ["DemandType"])
    assert orders and forecasts and len(orders) + len(forecasts) == len(rows) and all(r["DemandType"] != pd.FORECAST for r in orders)


def test_customer_and_project_totals(api, db_engine, world):
    """Müşteri ve Proje: plana dahil, sahibi olan taleplerin toplamı; sahibi olmayan talep görünmez; sipariş + tahmin = toplam talep."""
    with db_engine.connect() as c:
        inc = demands(c, world["run"], "IsIncluded = 1")
    for lst, key in (("plan-demand-customer", "CustomerId"), ("plan-demand-project", "ProjectId")):
        rows = query(api, lst, fields=[key, "OrderQuantity", "ForecastQuantity", "DemandQuantity", "UnmetQuantity", "LateQuantity", "DemandCount"])
        owners = {d[key] for d in inc if d[key] is not None}
        assert {r[key] for r in rows} == owners and None not in {r["Id"] for r in rows}
        for r in rows:
            ds = [d for d in inc if d[key] == r[key]]
            assert dec(r["DemandQuantity"]) == sum(d["DemandQuantity"] for d in ds) == dec(r["OrderQuantity"]) + dec(r["ForecastQuantity"])
            assert r["DemandCount"] == len(ds) and dec(r["UnmetQuantity"]) == sum(dec(d["UnmetQuantity"]) for d in ds)
    assert any(d["CustomerId"] is None for d in inc)      # fikstürde müşterisiz tahmin var: sekmede görünmez


def test_fulfillment_detail_and_pegging_root_filter(api, db_engine, world):
    """Karşılama detayı: DemandFulfillment satırları; Durum Gecikmeli'den; malzeme ve dönem anahtarıyla ya da talebe süzülür. Pegging kök talebe süzülür."""
    with db_engine.connect() as c:
        n = c.execute(sa.text("SELECT COUNT(*) FROM planning.DemandFulfillment WHERE PlanRunId = :r"), {"r": world["run"]}).scalar()
        did, mid, period = c.execute(sa.text("SELECT TOP 1 f.PlannedDemandId, f.MaterialId, f.PeriodStart FROM planning.DemandFulfillment f "
                                             "WHERE f.PlanRunId = :r AND f.IsTardy = 1 ORDER BY f.Id"), {"r": world["run"]}).one()
        same = c.execute(sa.text("SELECT COUNT(*) FROM planning.DemandFulfillment WHERE PlanRunId = :r AND MaterialId = :m AND PeriodStart = :p"),
                         {"r": world["run"], "m": mid, "p": period}).scalar()
        roots = {r[0] for r in c.execute(sa.text("SELECT Id FROM planning.Pegging WHERE PlanRunId = :r AND PlannedDemandId = :d"), {"r": world["run"], "d": did})}
    rows = query(api, "plan-demand-fulfillment", fields=["Status", "DelayPeriods", "Period", "DuePeriod"])
    assert len(rows) == n and all((r["Status"] == pd.STATUS_LATE) == (r["DelayPeriods"] > 0) for r in rows)
    cell = query(api, "plan-demand-fulfillment", [{"field": "MaterialId", "op": "eq", "value": mid}, {"field": "PeriodKey", "op": "in", "values": [period.isoformat()]}],
                 ["PlannedDemandId", "Period"])
    assert len(cell) == same and all(r["Period"] == period.isoformat() for r in cell)
    one = query(api, "plan-demand-fulfillment", [{"field": "PlannedDemandId", "op": "eq", "value": did}], ["Status"])
    assert one and any(r["Status"] == pd.STATUS_LATE for r in one)
    peg = query(api, "plan-pegging", [{"field": "PlannedDemandId", "op": "in", "values": [str(did)]}], ["PeggingId"])
    assert roots and {r["PeggingId"] for r in peg} == roots


# --- hazır görünümler ve harita -------------------------------------------------------------------------------------------------------------

def test_presets_and_fulfillment_map(api, db_engine, world):
    """Hazır görünümler kapsamlarında; harita talep özeti satırında, kutu malzeme × dönemden, ayraç "/", boş kutu çizilmez; renk kuralları sırasıyla."""
    def presets(lst, scope):
        r = api.get(f"/api/{lst}/views?scope={scope}")
        assert r.status_code == 200, r.text
        return r.json()["presets"]
    harita = presets("plan-demand-material", "karsilama-haritasi")
    assert [p["title"] for p in harita] == ["Karşılama"]
    axis = harita[0]["definition"]["gantt"]["axes"][0]
    assert (axis["source"], axis["info"], axis["separator"], axis["empty"]) == ("plan-material-period", ["OnTimeFulfilled", "LateFulfilled", "DueDemand"], "slash", "hide")
    assert [(r["field"], r["condition"]["op"]) for r in axis["color"]["rules"]] == [
        ("RemainingDemand", "gt"), ("LateFulfilled", "gt"), ("LateDemand", "gt"), ("DueDemand", "gt"), ("OnTimeFulfilled", "gt")]
    siparis = presets("plan-planned-demand", "talep-siparis")
    assert [p["title"] for p in siparis] == ["Standart"]
    rules = siparis[0]["definition"]["rules"]
    assert [r["field"] for r in rules][:4] == ["Status"] * 4 and all(r["format"].get("paint") == "badge" for r in rules[:4])
    assert "OrderNo" not in [c["field"] for c in presets("plan-planned-demand", "talep-tahmin")[0]["definition"]["columns"]]
    for lst, scope in (("plan-demand-customer", "talep-musteri"), ("plan-demand-project", "talep-proje"), ("plan-demand-fulfillment", "karsilama-detayi")):
        assert [p["title"] for p in presets(lst, scope)] == ["Standart"]
    peg = presets("plan-pegging", "talep-pegging")
    assert [p["title"] for p in peg] == ["Ağaç", "Tek seviye"] and peg[0]["definition"]["tree"] == "ust-bag"
    info = api.get("/api/plan-demand-material/gantt").json()
    assert [s["list"] for s in info["sources"]] == ["plan-material-period", "plan-demand-fulfillment"]
    with db_engine.connect() as c:
        mid = c.execute(sa.text("SELECT TOP 1 MaterialId FROM planning.PlannedDemand WHERE PlanRunId = :r AND IsIncluded = 1 ORDER BY Id"), {"r": world["run"]}).scalar()
    boxes = post(api, "/api/plan-material-period/gantt", row_list="plan-demand-material", start_field="PeriodStart", end_field="PeriodEnd", rows=[mid],
                 fields=["OnTimeFulfilled", "LateFulfilled", "DueDemand", "RemainingDemand", "LateDemand"], filters=[])
    assert boxes["boxes"] and all(b["row"] == mid for b in boxes["boxes"])
    # ayarın iki yeni alanı kaydedilir ve doğrulanır (K-216)
    bad = {**harita[0]["definition"], "gantt": {**harita[0]["definition"]["gantt"], "axes": [{**axis, "separator": "pipe"}]}}
    r = api.post("/api/plan-demand-material/views?scope=karsilama-haritasi", json={"name": "pytest talep ayraç", "is_shared": False, "definition": bad})
    assert r.status_code == 422, r.text


# --- Pegging zinciri talepten ---------------------------------------------------------------------------------------------------------------

def test_chain_starts_from_a_demand(api, db_engine, world):
    """`demand` başlangıcı: talep düğümü ortada (karşılama hareketlerinin belgesi), sağda tedarikler; karşılaması olmayan talep 404."""
    with db_engine.connect() as c:
        late = c.execute(sa.text("SELECT Id FROM planning.PlannedDemand WHERE PlanRunId = :r AND OrderNo = N'SO-1027'"), {"r": world["run"]}).scalar()
        unmet = c.execute(sa.text("SELECT Id FROM planning.PlannedDemand WHERE PlanRunId = :r AND OrderNo = N'SO-1040'"), {"r": world["run"]}).scalar()
    root = post(api, "/api/plan-flow", start={"kind": "demand", "id": late})["root"]
    assert (root["main"], root["no"], root["role"]) == ("Talep", "SO-1027", "demand") and root.get("right")
    post(api, "/api/plan-flow", 404, start={"kind": "demand", "id": unmet})
