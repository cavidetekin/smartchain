"""Karşılaştırma kipi (8.4A, K-225; docs/08 "Karşılaştırma kipi"): kolonlar ve sanal alanlar, senaryo karşılaştırması (iş anahtarıyla eşleme), önceki
koşu (göreli), bir tarafta olmayan satırlar, Fark % (A = 0), anahtarsız listede grup düzeyi, toplam ve kartlar, pivot, grafik, kural, hesaplanan
alan, görünüm, plan koşuları ve önbellekli listede B'nin önbelleği.

Sentetik v0 ve plan fikstürü (Smartchain_test; üç plan: Baz güncel, Baz önceki gece, Fazla mesaili). Fikstür planları yoksa yüklenir. Testin
eklediği boş koşular ve görünümler silinir.
"""
import io
import statistics
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.api.main import create_app
from app.api.permissions import ADMIN, KEY_USER
from app.data.synthetic import plan
from app.planning import runs

from auth_helpers import auth, delete_users, ensure_user

pytestmark = pytest.mark.db
TOL = 1e-4


@pytest.fixture(scope="module")
def world(db_engine):
    with Session(db_engine) as s:
        base = s.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar()
        if runs.previous(s, base) is None:
            plan.load_plans(s)
            s.commit()
        fm = s.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE Name = N'Fazla mesaili' AND IsSynthetic = 1")).scalar()
        latest, previous = runs.latest(s, base), runs.previous(s, base)
    with db_engine.begin() as c:
        user = ensure_user(c, "pytest.karsilastirma.key", KEY_USER)
        admin = ensure_user(c, "pytest.karsilastirma.admin", ADMIN)
        c.execute(sa.text("UPDATE adm.AppUser SET ScenarioDefinitionId = NULL WHERE Id IN (:a, :b)"), {"a": user, "b": admin})
    yield {"base": base, "fm": fm, "latest": latest, "previous": previous, "user": user, "admin": admin}
    with db_engine.begin() as c:
        c.execute(sa.text("DELETE FROM adm.TableView WHERE Name LIKE N'pytest karş%'"))
        delete_users(c, [user, admin])


@pytest.fixture(scope="module")
def api(world):
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(world["user"]))
    return client


def post(api, path, status=200, **body):
    r = api.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def query(api, name, limit=5000, **body):
    out, chunk = [], 100
    while len(out) < limit:
        rows = post(api, f"/api/{name}/query", offset=len(out), limit=chunk, **body)["rows"]
        out += rows
        if len(rows) < chunk:
            break
    return out


def close(x, y, tol=TOL) -> bool:
    if x is None or y is None:
        return x is None and y is None
    return abs(float(x) - float(y)) <= tol * max(1.0, abs(float(y)))


def expect(a, b):
    """Satır düzeyinde Fark ve Fark %: boş taraf 0; iki taraf boşsa boş; A boş ya da 0 ise Fark % boş."""
    if a is None and b is None:
        return None, None
    d = (b or 0) - (a or 0)
    return d, (d / a if a else None)


def scenario(world, key="fm"):
    return {"kind": "scenario", "scenario_id": world[key]}


@contextmanager
def empty_run(db_engine, scenario_id: int):
    """Senaryoya çıktısız, en yeni biten koşu ekler (en son plan boş olur); çıkışta siler."""
    at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=30)
    with db_engine.begin() as c:
        model = c.execute(sa.text("SELECT TOP 1 Id, DataVersionId FROM planning.PlanRun WHERE ScenarioDefinitionId = :s AND Status = N'Bitti' ORDER BY Id DESC"),
                          {"s": scenario_id}).first()
        sc = c.execute(sa.text("INSERT INTO planning.Scenario (ScenarioDefinitionId, DataVersionId, CreatedAt, Status) OUTPUT inserted.Id "
                               "VALUES (:s, :v, :at, N'Bitti')"), {"s": scenario_id, "v": model.DataVersionId, "at": at}).scalar_one()
        run = c.execute(sa.text("INSERT INTO planning.PlanRun (ScenarioId, DataVersionId, ScenarioDefinitionId, EngineUsed, Solver, StartedAt, EndedAt, Status) "
                                "OUTPUT inserted.Id SELECT :sc, DataVersionId, ScenarioDefinitionId, EngineUsed, Solver, :at, :at, N'Bitti' "
                                "FROM planning.PlanRun WHERE Id = :r"), {"sc": sc, "at": at, "r": model.Id}).scalar_one()
    try:
        yield run
    finally:
        with db_engine.begin() as c:
            for t in ("cache.MaterialPeriod",):
                c.execute(sa.text(f"DELETE FROM {t} WHERE PlanRunId = :r"), {"r": run})
            c.execute(sa.text("DELETE FROM planning.PlanRun WHERE Id = :r"), {"r": run})
            c.execute(sa.text("DELETE FROM planning.Scenario WHERE Id = :s"), {"s": sc})


DM = "plan-demand-material"
DM_FIELDS = ["MaterialCode", "DemandQuantity", "UnmetQuantity", "OnTimePct", "DemandCount"]
DM_MEASURES = ["DemandQuantity", "UnmetQuantity", "OnTimePct", "DemandCount"]


def by_material(rows):
    return {r["MaterialId"]: r for r in rows}


# --- kolonlar --------------------------------------------------------------------------------------------------------------------------------

def test_columns_capability_and_virtual_columns(api):
    plain = api.get(f"/api/{DM}/columns").json()
    assert plain["compare"] == {"rows": True, "previous": True}
    assert not any("__" in c["field"] for c in plain["columns"])          # kip kapalıyken sanal alan yok
    cols = {c["field"]: c for c in api.get(f"/api/{DM}/columns?compare=1").json()["columns"]}
    unmet = cols["UnmetQuantity"]
    a, d, p = cols["UnmetQuantity__a"], cols["UnmetQuantity__d"], cols["UnmetQuantity__p"]
    # kolon bilgisinde planların adı bilinmez: genel adlar (ekran ve Excel planın adını yazar; K-225 demo düzeltmesi)
    assert a["label"] == f"{unmet['label']} (Kendi plan)" and cols["UnmetQuantity__b"]["label"] == f"{unmet['label']} (Karşılaştırılan)"
    assert d["label"] == f"{unmet['label']} · Fark" and p["label"] == f"{unmet['label']} · Fark %"
    assert a["decimals_from_unit"] and a["compare"] == {"field": "UnmetQuantity", "part": "a"} and not a["pivot"] and not a["default_visible"]
    assert p["percent"] and p["decimals"] == 1 and p["aggregate"] is None and d["aggregate"] == "sum"
    assert cols["OnTimePct__b"]["percent"] and cols["DemandCount__a"]["type"] == "integer"
    assert "MaterialCode__a" not in cols and "CompareRowA" not in cols and "CompareSide" not in cols
    keyless = api.get("/api/plan-capacity-load/columns?compare=1").json()
    assert keyless["compare"] == {"rows": False, "previous": True}
    side = next(c for c in keyless["columns"] if c["field"] == "CompareSide")
    assert side["label"] == "Taraf" and side["compare"] == {"part": "side"} and side["values"] == ["A", "B"]
    assert api.get("/api/period-resource-group/columns").json()["compare"] == {"rows": True, "previous": False}
    assert "compare" not in api.get("/api/materials/columns?compare=1").json()     # karşılaştırılamayan liste


# --- senaryo karşılaştırması, satır eşleme -------------------------------------------------------------------------------------------------

def test_scenario_compare_joins_rows_by_business_key(api, world):
    A = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"]))
    B = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["fm"]))
    C = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"], compare=scenario(world)))
    assert C and set(C) == set(A) | set(B)
    zero_seen = False
    for m, r in C.items():
        a, b = A.get(m), B.get(m)
        for f in DM_MEASURES:
            av, bv = (a or {}).get(f), (b or {}).get(f)
            d, p = expect(av, bv)
            assert close(r[f"{f}__a"], av) and close(r[f"{f}__b"], bv), (m, f)
            assert close(r[f"{f}__d"], d) and close(r[f"{f}__p"], p), (m, f, r[f"{f}__d"], r[f"{f}__p"], d, p)
            assert close(r[f], bv if b else av)                               # ana alan: B (B'de yoksa A)
            zero_seen |= av == 0
        assert r["MaterialCode"] == (b or a)["MaterialCode"]
    assert zero_seen                                                          # A = 0 olan alan var: Fark % boş (yukarıda denetlendi)


def test_compare_validation(api, world):
    assert post(api, "/api/materials/query", 422, compare=scenario(world))["error"]["details"][0]["field"] == "compare"
    found = post(api, "/api/period-resource-group/query", 422, compare={"kind": "previous"})
    assert found["error"]["details"][0]["problem"] == "Önceki plan yalnız plan listelerinde; bu liste plana bağlı değil"
    post(api, f"/api/{DM}/query", 422, compare={"kind": "scenario"})               # senaryo seçilmeli
    post(api, f"/api/{DM}/query", 404, compare={"kind": "scenario", "scenario_id": 987654321})


# --- önceki koşu (göreli) ve bir tarafta olmayan satırlar -----------------------------------------------------------------------------------

def _demand_sums(db_engine, run):
    with db_engine.connect() as c:
        return {r.MaterialId: r for r in c.execute(sa.text(
            "SELECT MaterialId, SUM(DemandQuantity) AS DemandQuantity, SUM(ISNULL(UnmetQuantity, 0)) AS UnmetQuantity FROM planning.PlannedDemand "
            "WHERE PlanRunId = :r AND IsIncluded = 1 GROUP BY MaterialId"), {"r": run})}


def test_previous_run_is_relative(api, world, db_engine):
    A = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"]))
    prev = _demand_sums(db_engine, world["previous"][0])
    C = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"], compare={"kind": "previous"}))
    assert set(C) == set(A) | set(prev)
    for m, r in C.items():
        assert close(r["UnmetQuantity__a"], (A.get(m) or {}).get("UnmetQuantity"))
        assert close(r["UnmetQuantity__b"], prev[m].UnmetQuantity if m in prev else None)
    # yeni (boş) koşu biter: A boş plan, B bir önceki koşu (önceden A olan); görünümdeki ayar değişmeden kayar
    with empty_run(db_engine, world["base"]):
        moved = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"], compare={"kind": "previous"}))
        assert set(moved) == set(A)
        for m, r in moved.items():                                            # yalnız B'de olan satırlar
            b = A[m]["UnmetQuantity"]
            assert r["UnmetQuantity__a"] is None and close(r["UnmetQuantity__b"], b) and close(r["UnmetQuantity__d"], b) and r["UnmetQuantity__p"] is None
            assert r["MaterialCode"] == A[m]["MaterialCode"]


def test_rows_only_on_the_a_side(api, world, db_engine):
    A = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"]))
    with empty_run(db_engine, world["fm"]):                                   # B'nin en son planı boş
        C = by_material(query(api, DM, fields=DM_FIELDS, scenario_id=world["base"], compare=scenario(world)))
    assert set(C) == set(A)
    for m, r in C.items():
        for f in DM_MEASURES:
            a = A[m][f]
            d, p = expect(a, None)
            assert close(r[f], a) and r[f"{f}__b"] is None and close(r[f"{f}__d"], d) and close(r[f"{f}__p"], p), (m, f)


# --- anahtarsız liste: grup düzeyi ------------------------------------------------------------------------------------------------------------

CL = "plan-capacity-load"


def test_keyless_list_compares_at_group_level(api, world):
    body = {"fields": ["CapacityUsage", "ProductionQuantity"]}
    ta = post(api, f"/api/{CL}/totals", scenario_id=world["base"], **body)
    tb = post(api, f"/api/{CL}/totals", scenario_id=world["fm"], **body)
    tc = post(api, f"/api/{CL}/totals", scenario_id=world["base"], compare=scenario(world), **body)
    assert tc["count"] == ta["count"] + tb["count"]                           # iki tarafın satırları
    for f in body["fields"]:
        a, b = ta["aggregates"][f], tb["aggregates"][f]
        d, p = expect(a, b)
        aggs = tc["aggregates"]
        assert close(aggs[f"{f}__a"], a) and close(aggs[f"{f}__b"], b) and close(aggs[f"{f}__d"], d) and close(aggs[f"{f}__p"], p) and close(aggs[f], b)
    groups = {"group_by": ["ResourceGroupCode"], **body}
    ga = {tuple(g["key"]): g for g in post(api, f"/api/{CL}/groups", scenario_id=world["base"], **groups)["groups"]}
    gb = {tuple(g["key"]): g for g in post(api, f"/api/{CL}/groups", scenario_id=world["fm"], **groups)["groups"]}
    gc = {tuple(g["key"]): g for g in post(api, f"/api/{CL}/groups", scenario_id=world["base"], compare=scenario(world), **groups)["groups"]}
    assert set(gc) == set(ga) | set(gb)
    for k, g in gc.items():
        a, b = (ga.get(k) or {"aggregates": {}})["aggregates"].get("CapacityUsage"), (gb.get(k) or {"aggregates": {}})["aggregates"].get("CapacityUsage")
        d, p = expect(a, b)
        assert close(g["aggregates"]["CapacityUsage__a"], a) and close(g["aggregates"]["CapacityUsage__b"], b)
        assert close(g["aggregates"]["CapacityUsage__d"], d) and close(g["aggregates"]["CapacityUsage__p"], p), k
        assert g["count"] == (ga.get(k) or {"count": 0})["count"] + (gb.get(k) or {"count": 0})["count"]
    rows = post(api, f"/api/{CL}/query", scenario_id=world["base"], compare=scenario(world), fields=["CompareSide", "ResourceGroupCode", "CapacityUsage"],
                limit=100)
    assert rows["total"] == ta["count"] + tb["count"]
    for r in rows["rows"]:
        own = r["CapacityUsage"]
        if r["CompareSide"] == "A":
            assert close(r["CapacityUsage__a"], own) and r["CapacityUsage__b"] is None and close(r["CapacityUsage__d"], -own) and r["Id"] < 0
        else:
            assert r["CapacityUsage__a"] is None and close(r["CapacityUsage__b"], own) and close(r["CapacityUsage__d"], own) and r["CapacityUsage__p"] is None


# --- toplam ve özet kartlar --------------------------------------------------------------------------------------------------------------------

def test_totals_and_measures_compare(api, world):
    measures = [{"id": "c1", "field": "UnmetQuantity", "fn": "sum"}, {"id": "c2", "field": "OnTimePct", "fn": "wavg", "weight": "DemandQuantity"},
                {"id": "c3", "field": "MaterialCode", "fn": "count"}, {"id": "c4", "field": "DemandCount", "fn": "max"}]
    body = {"fields": ["UnmetQuantity", "OnTimePct"], "measures": measures,
            "aggregates": {"UnmetQuantity": {"fn": "sum"}, "OnTimePct": {"fn": "wavg", "weight": "DemandQuantity"}}}
    ta = post(api, f"/api/{DM}/totals", scenario_id=world["base"], **body)
    tb = post(api, f"/api/{DM}/totals", scenario_id=world["fm"], **body)
    tc = post(api, f"/api/{DM}/totals", scenario_id=world["base"], compare=scenario(world), **body)
    assert "compare_measures" not in ta
    for m in measures:
        a, b = ta["measures"][m["id"]], tb["measures"][m["id"]]
        d, p = expect(a, b)
        got = tc["compare_measures"][m["id"]]
        assert close(got["a"], a) and close(got["b"], b) and close(got["d"], d) and close(got["p"], p), m
        assert close(tc["measures"][m["id"]], b)                                # kartın değeri B
    wa, wb = ta["aggregates"]["OnTimePct"], tb["aggregates"]["OnTimePct"]     # ağırlıklı ortalama: her taraf kendi ağırlığıyla
    assert close(tc["aggregates"]["OnTimePct__a"], wa) and close(tc["aggregates"]["OnTimePct__b"], wb)
    assert close(tc["aggregates"]["OnTimePct__d"], wb - wa)


# --- pivot ve grafik ------------------------------------------------------------------------------------------------------------------------------

GP = "plan-resource-group-period"


def _num(cell):
    return cell["v"] if isinstance(cell, dict) and "v" in cell else cell


def test_pivot_values_expand_to_four(api, world):
    body = {"rows": [{"field": "ResourceGroupCode"}], "values": [{"id": "v1", "field": "Load", "fn": "sum"},
            {"id": "v2", "field": "Utilization", "fn": "wavg", "weight": "Capacity"}, {"id": "v3", "fn": "count"}],
            "totals": {"rows": True}, "sort": {"by": "v1", "dir": "desc"}, "limit": 100}
    pa = post(api, f"/api/{GP}/pivot", scenario_id=world["base"], **body)
    pb = post(api, f"/api/{GP}/pivot", scenario_id=world["fm"], **body)
    pc = post(api, f"/api/{GP}/pivot", scenario_id=world["base"], compare=scenario(world), **body)
    ids = [v["id"] for v in pc["values"]]
    assert ids == [f"v{i}__{p}" for i in (1, 2, 3) for p in "abdp"]
    assert pc["values"][0]["compare"] == {"value": "v1", "part": "a"} and pc["values"][3]["percent"] and pc["values"][0]["from_unit"]
    A = {tuple(r["key"]): r for r in pa["rows"]}
    B = {tuple(r["key"]): r for r in pb["rows"]}
    for r in pc["rows"]:
        k = tuple(r["key"])
        for i, fn in ((0, "sum"), (1, "wavg"), (2, "count")):
            a = _num(A[k]["cells"][i][0]) if k in A else None
            b = _num(B[k]["cells"][i][0]) if k in B else None
            cells = [_num(r["cells"][4 * i + j][0]) for j in range(4)]
            assert close(cells[0], a) and close(cells[1], b), (k, fn)
            d = (b - a) if (a is not None and b is not None) else expect(a, b)[0] if fn != "wavg" else None
            assert close(cells[2], d), (k, fn, cells, a, b)
            assert close(cells[3], (d / a) if (d is not None and a) else None), (k, fn)
    # değere göre sıralama B'ye bakar
    leaf = [v for v in (_num(r["cells"][1][0]) for r in pc["rows"] if not r["total"]) if v is not None]
    assert leaf == sorted(leaf, reverse=True)


def test_chart_series_expand_to_a_and_b(api, world):
    body = {"x": {"field": "ResourceGroupCode"}, "series": [{"id": "s1", "field": "Load", "fn": "sum"}, {"id": "s2", "fn": "count"}], "limit": 30}
    ca = post(api, f"/api/{GP}/chart", scenario_id=world["base"], **body)
    cb = post(api, f"/api/{GP}/chart", scenario_id=world["fm"], **body)
    cc = post(api, f"/api/{GP}/chart", scenario_id=world["base"], compare=scenario(world), **body)
    series = {s["id"]: s for s in cc["series"]}
    assert set(series) == {"s1__a", "s1__b", "s2__a", "s2__b"} and series["s1__a"]["compare"] == {"series": "s1", "part": "a"}

    def values(chart, sid):
        s = next(x for x in chart["series"] if x["id"] == sid)
        return {v["key"]: s["data"][0][j] for j, v in enumerate(chart["x"]["values"]) if v["key"] != "__other__"}
    for sid in ("s1", "s2"):
        a, b = values(ca, sid), values(cb, sid)
        ga, gb = values(cc, f"{sid}__a"), values(cc, f"{sid}__b")
        for k in set(ga) & set(a):
            assert close(ga[k], a[k]), (sid, k)
        for k in set(gb) & set(b):
            assert close(gb[k], b[k]), (sid, k)


def test_chart_kinds_and_good_direction_saved_with_view(api, world):
    chart = {"kind": "waterfall", "x": {"field": "MaterialCode"}, "series": [{"id": "s1", "field": "UnmetQuantity", "fn": "sum"}], "good": "down"}
    definition = {"columns": [{"field": "MaterialCode"}, {"field": "UnmetQuantity"}], "chart": chart,
                  "compare": {"kind": "previous", "good": {"UnmetQuantity": "down"}},
                  "rules": [{"id": "r1", "field": "UnmetQuantity", "condition_field": "UnmetQuantity__d", "condition": {"op": "gt", "value": 0},
                             "format": {"fill": "#fbede8"}}]}
    r = api.post(f"/api/{DM}/views", json={"name": "pytest karş 1", "definition": definition})
    assert r.status_code == 201, r.text
    saved = next(v for v in api.get(f"/api/{DM}/views").json()["views"] if v["name"] == "pytest karş 1")
    d = saved["definition"]
    assert d["compare"] == {"kind": "previous", "good": {"UnmetQuantity": "down"}} and saved["warnings"] == []
    assert d["chart"]["kind"] == "waterfall" and d["chart"]["good"] == "down" and d["rules"][0]["condition_field"] == "UnmetQuantity__d"
    bad = api.post("/api/materials/views", json={"name": "pytest karş 2", "definition": {"columns": [{"field": "Code"}], "compare": {"kind": "previous"}}})
    assert bad.status_code == 422 and bad.json()["error"]["details"][0]["field"] == "definition.compare"
    virtual = api.post(f"/api/{DM}/views", json={"name": "pytest karş 3", "definition": {**definition, "compare": None}})
    assert virtual.status_code == 422                                          # sanal alan yalnız kipte


# --- kural ve hesaplanan alan ----------------------------------------------------------------------------------------------------------------------

def test_rules_and_calculated_formula_use_virtual_fields(api, world):
    rule = {"field": "UnmetQuantity", "condition_field": "UnmetQuantity__d", "condition": {"op": "gt", "value": 0}}
    rows = post(api, f"/api/{DM}/query", scenario_id=world["base"], compare={"kind": "previous"}, fields=DM_FIELDS, rules=[rule], limit=100)["rows"]
    assert rows
    for r in rows:
        assert r["_rules"] == ([0] if (r["UnmetQuantity__d"] or 0) > 0 else [])
    target = api.get(f"/api/{DM}/columns").json()["calc_target"]
    label = next(c["label"] for c in api.get(f"/api/{DM}/columns?compare=1").json()["columns"] if c["field"] == "UnmetQuantity__d")
    r = api.post("/api/calculated-fields/check", headers=auth(world["admin"]),
                 json={"table": target["table"], "list": target.get("list"), "formula": f"[{label}] * 2"})
    assert r.status_code == 200, r.text
    found = r.json()
    assert found["ok"], found
    assert found["references"] == [{"field": "UnmetQuantity__d", "label": label}]


def test_calculated_field_splits_into_sides(api, world, db_engine):
    """Sayı hesaplanan alan karşılaştırmada her tarafta o tarafın alanlarıyla hesaplanır (A ≠ B): satır, kolon, toplam ve kart."""
    target = api.get(f"/api/{DM}/columns").json()["calc_target"]
    r = api.post("/api/calculated-fields", headers=auth(world["admin"]),
                 json={"table": target["table"], "list": target.get("list"), "label": "pytest karş Zamanında puanı", "result_kind": "Sayı",
                       "formula": "[OnTimePct] * 100 + [UnmetQuantity]", "default_aggregate": "Toplam"})
    assert r.status_code == 201, r.text
    f = r.json()["field"]
    try:
        cols = {c["field"]: c for c in api.get(f"/api/{DM}/columns?compare=1").json()["columns"]}
        assert cols[f"{f}__d"]["compare"] == {"field": f, "part": "d"} and cols[f"{f}__p"]["percent"]
        rows = query(api, DM, fields=[*DM_FIELDS, f], scenario_id=world["base"], compare=scenario(world))
        assert rows and f"{f}__a" in rows[0]

        def calc(row, p):  # SQL gibi: alanlardan biri boşsa sonuç boş
            on_time, unmet = row[f"OnTimePct__{p}"], row[f"UnmetQuantity__{p}"]
            return None if on_time is None or unmet is None else on_time * 100 + unmet
        differs = False
        for row in rows:
            a, b = calc(row, "a"), calc(row, "b")
            assert close(row[f"{f}__a"], a) and close(row[f"{f}__b"], b), row
            d, p = expect(a, b)
            assert close(row[f"{f}__d"], d) and close(row[f"{f}__p"], p)
            differs |= not close(a, b)
        assert differs
        measures = [{"id": "k", "field": f, "fn": "sum"}]
        ta = post(api, f"/api/{DM}/totals", scenario_id=world["base"], fields=[f], measures=measures)
        tb = post(api, f"/api/{DM}/totals", scenario_id=world["fm"], fields=[f], measures=measures)
        tc = post(api, f"/api/{DM}/totals", scenario_id=world["base"], compare=scenario(world), fields=[f], measures=measures,
                  aggregates={f: {"fn": "sum"}})
        a, b = ta["measures"]["k"], tb["measures"]["k"]
        assert not close(a, b)
        got = tc["compare_measures"]["k"]
        assert close(got["a"], a) and close(got["b"], b) and close(got["d"], b - a)
        assert close(tc["aggregates"][f"{f}__a"], a) and close(tc["aggregates"][f"{f}__b"], b)
    finally:
        with db_engine.begin() as c:
            c.execute(sa.text("DELETE FROM adm.FieldDefinition WHERE FieldName = :f"), {"f": f})
            c.execute(sa.text("DELETE FROM adm.CalculatedField WHERE FieldName = :f"), {"f": f})


# --- Excel ------------------------------------------------------------------------------------------------------------------------------------

def test_excel_export_expands_comparison_fields(api, world):
    r = api.post(f"/api/{DM}/export", json={"scenario_id": world["base"], "fields": ["MaterialCode", "UnmetQuantity"], "compare": scenario(world),
                                            "totals": True, "cards": [{"id": "c1", "field": "UnmetQuantity", "fn": "sum"}]})
    assert r.status_code == 200, r.text[:300]
    book = load_workbook(io.BytesIO(r.content))
    sheet = book[book.sheetnames[0]]
    header = [c.value for c in next(sheet.iter_rows(min_row=1, max_row=1))]
    unmet = next(c["label"] for c in api.get(f"/api/{DM}/columns").json()["columns"] if c["field"] == "UnmetQuantity")
    assert header[:5] == [header[0], f"{unmet} (Baz)", f"{unmet} (Fazla mesaili)", f"{unmet} · Fark", f"{unmet} · Fark %"]
    info = dict(book["Bilgi"].iter_rows(values_only=True))
    assert info["Karşılaştırma"] == "Baz ↔ Fazla mesaili"
    # önceki planla: "(Güncel plan)" · "(Önceki plan)"; Bilgi sayfasında önceki planın zamanı
    r = api.post(f"/api/{DM}/export", json={"scenario_id": world["base"], "fields": ["MaterialCode", "UnmetQuantity"], "compare": {"kind": "previous"}})
    assert r.status_code == 200, r.text[:300]
    book = load_workbook(io.BytesIO(r.content))
    header = [c.value for c in next(book[book.sheetnames[0]].iter_rows(min_row=1, max_row=1))]
    assert header[1:3] == [f"{unmet} (Güncel plan)", f"{unmet} (Önceki plan)"]
    assert dict(book["Bilgi"].iter_rows(values_only=True))["Karşılaştırma"].startswith("Baz ↔ Önceki plan (")


def test_excel_pivot_and_chart_names(api, world):
    """Pivot ve grafik Excel'inde de planın adı: "Alan · Yöntem (Baz)", "… · Fark"."""
    body = {"scenario_id": world["base"], "compare": scenario(world), "rows": [{"field": "MaterialCode"}],
            "values": [{"id": "v1", "field": "UnmetQuantity", "fn": "sum"}], "names": {"v1": "Karşılanmayan · Toplam"}}
    r = api.post(f"/api/{DM}/pivot/export", json=body)
    assert r.status_code == 200, r.text[:300]
    sheet = load_workbook(io.BytesIO(r.content)).worksheets[0]
    texts = {c.value for row in sheet.iter_rows(max_row=6) for c in row if isinstance(c.value, str)}
    assert {"Karşılanmayan · Toplam (Baz)", "Karşılanmayan · Toplam (Fazla mesaili)", "Karşılanmayan · Toplam · Fark",
            "Karşılanmayan · Toplam · Fark %"} <= texts, texts


# --- dönem listelerinde önceki plan (19) --------------------------------------------------------------------------------------------------------

def test_previous_plan_in_period_lists_reads_previous_run(api, world, db_engine):
    """Planın dönem listesi (Malzeme × dönem; önbellekten) "Önceki plan"da gerçekten önceki biten koşunun önbelleğini okur: A en son planın,
    B önceki koşunun `cache.MaterialPeriod` satırları. Kapasite yönetiminin dönem tablosu plana bağlı değildir: "Önceki plan" 422."""
    name, fields = "plan-material-period", ["MaterialCode", "PeriodStart", "ClosingStock", "TotalSupply"]
    rows = query(api, name, limit=3000, scenario_id=world["base"], fields=fields, compare={"kind": "previous"})
    assert rows

    def cache_of(run):
        with db_engine.connect() as c:
            return {(r.MaterialId, r.PeriodStart.isoformat()): r for r in c.execute(sa.text(
                "SELECT MaterialId, PeriodStart, ClosingStock, TotalSupply FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": run})}
    A, B = cache_of(world["latest"][0]), cache_of(world["previous"][0])
    assert A and B
    differs = 0
    for r in rows:
        k = (abs(r["Id"]) // 1000, str(r["PeriodStart"])[:10])   # Id = malzeme × 1000 + dönem no (yalnız A'da olan satırda eksi)
        for f in ("ClosingStock", "TotalSupply"):
            assert close(r[f"{f}__a"], getattr(A[k], f) if k in A else None), (k, f)
            assert close(r[f"{f}__b"], getattr(B[k], f) if k in B else None), (k, f)
        differs += not close(r["TotalSupply__a"], r["TotalSupply__b"])
    assert differs, "önceki koşu ile güncel plan aynı: B gerçekten önceki koşudan mı?"
    assert api.get(f"/api/{name}/columns").json()["compare"]["previous"] is True
    assert api.get("/api/period-resource-group/columns").json()["compare"]["previous"] is False
    post(api, "/api/period-resource-group/query", 422, compare={"kind": "previous"})


# --- plan koşuları ------------------------------------------------------------------------------------------------------------------------------

def test_plan_runs(api, world):
    got = api.get(f"/api/plan-runs?scenario_id={world['base']}").json()["runs"]
    assert [r["id"] for r in got[:2]] == [world["latest"][0], world["previous"][0]] and got[0]["data_version_id"] == world["latest"][1]
    assert api.get("/api/plan-runs?scenario_id=987654321").status_code == 404


# --- önbellekli liste: B'nin önbelleği ve süre ---------------------------------------------------------------------------------------------------

def test_cached_list_builds_b_cache_and_timing(api, world, db_engine):
    """Malzeme × dönem (cache.MaterialPeriod): önceki koşunun önbelleği ilk kullanımda kurulur. Süre (ortanca, 5 ölçüm, ısınmış): rapora yazılır."""
    name, fields = "plan-material-period", ["MaterialCode", "Period", "ClosingStock", "RemainingRequirement"]
    body = {"scenario_id": world["base"], "fields": fields, "offset": 0, "limit": 100}
    post(api, f"/api/{name}/query", **body)
    t0 = time.perf_counter()
    first = post(api, f"/api/{name}/query", compare={"kind": "previous"}, **body)
    first_ms = (time.perf_counter() - t0) * 1000
    with db_engine.connect() as c:
        assert c.execute(sa.text("SELECT COUNT(*) FROM cache.MaterialPeriod WHERE PlanRunId = :r"), {"r": world["previous"][0]}).scalar() > 0
    r0 = first["rows"][0]
    assert {"ClosingStock__a", "ClosingStock__b", "ClosingStock__d", "ClosingStock__p"} <= set(r0)

    def median(**extra) -> float:
        out = []
        for _ in range(5):
            t = time.perf_counter()
            post(api, f"/api/{name}/query", **body, **extra)
            out.append((time.perf_counter() - t) * 1000)
        return statistics.median(out)
    plain, compared = median(), median(compare={"kind": "previous"})
    print(f"\n[K-225 süre] {name} ilk 100 satır: kip kapalı {plain:.0f} ms · karşılaştırma {compared:.0f} ms · ilk karşılaştırma {first_ms:.0f} ms")
    assert compared < plain * 4 + 1500                                          # kaba sınır (perf takımı değil)
