"""Hazır görünümler (K-213; docs/08 "Hazır görünüm"): ürün varsayılanı kodda, System owner'ın düzenlediği hâli adm.ViewPreset'te.

Kaynak doluluk › Isı haritası kapsamı (`master-resource-group#kaynak-doluluk`): Doluluk · Ek mesaili doluluk. Renk kurallarının eşikleri senaryonun
uyarı eşiklerinden ve satırın Doluluk eşiğinden; satır listesinin Gantt standardı "Isı haritası" hazır görünümünden. Kapasite doluluk (plan dönem
listesinin pivotu: Standart · Detaylı · Darboğazlar), Özet (grup başına liste) ve detayın Grafik (Saat) ve Dönem özeti kapsamları (8.2b, c).
"""
import copy
import json

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.api.export.formats import color
from app.api.lists import presets
from app.api.main import create_app
from app.api.permissions import ADMIN, KEY_USER, SYSTEM_OWNER
from app.api.services import views as view_service
from app.data.synthetic import dataset as d

from auth_helpers import auth, delete_users, ensure_user

pytestmark = pytest.mark.db

ROWS = "/api/master-resource-group"
SCOPE = "?scope=kaynak-doluluk"


@pytest.fixture(scope="module")
def people(db_engine):
    def clean(c):
        c.execute(sa.text("DELETE FROM adm.ViewPreset"))
        c.execute(sa.text("DELETE FROM adm.TableView WHERE ListName = N'master-resource-group#kaynak-doluluk'"))
    with db_engine.begin() as c:
        clean(c)
        users = {role: ensure_user(c, f"pytest.preset.{i}", role) for i, role in enumerate((KEY_USER, ADMIN, SYSTEM_OWNER))}
        c.execute(sa.text("UPDATE adm.AppUser SET ScenarioDefinitionId = NULL WHERE Id IN :ids").bindparams(sa.bindparam("ids", expanding=True)),
                  {"ids": list(users.values())})
    yield users
    with db_engine.begin() as c:
        clean(c)
        delete_users(c, list(users.values()))


def client(people, role):
    c = TestClient(create_app(), raise_server_exceptions=False)
    c.headers.update(auth(people[role]))
    return c


def listed(people, role=KEY_USER):
    r = client(people, role).get(ROWS + "/views" + SCOPE)
    assert r.status_code == 200, r.text
    return r.json()


def rules(definition):
    return [(r["condition"]["op"], r["condition"].get("field_ref") or r["condition"].get("value"), r["color"])
            for r in definition["gantt"]["axes"][0]["color"]["rules"]]


@pytest.mark.slow
def test_presets_head_the_selector_with_product_rules(people):
    """Kapsamın seçicisinde iki hazır görünüm, sırasıyla; Gantt açık; renk kuralları senaryonun eşikleriyle (Baz'da varsayılan kademeler)."""
    out = listed(people)
    assert [p["name"] for p in out["presets"]] == ["doluluk", "ek-mesaili-doluluk"] and out["can_edit_presets"] is False
    assert [p["title"] for p in out["presets"]] == ["Doluluk", "Ek mesaili doluluk"]
    first, second = (p["definition"] for p in out["presets"])
    assert first["gantt"]["open"] is True and first["gantt"]["axes"][0]["info"] == ["Utilization"]
    assert second["gantt"]["axes"][0]["info"] == ["UtilizationWithOvertime"]
    assert rules(first) == [("empty", None, color("lead-50")), ("gt", 1.0, color("status-over")), ("lt", 0.4, color("lead-100")),
                            ("lt", 0.7, color("indigo-100")), ("lt", "UtilizationThreshold", color("indigo-300"))]
    assert {r[0] for r in rules(second)} == {"empty", "gt", "lt"} and all(r["field"] == "UtilizationWithOvertime"
                                                                           for r in second["gantt"]["axes"][0]["color"]["rules"])
    assert first["gantt"]["axes"][0]["color"]["color"] == color("status-risk")
    assert all(p["edited"] is False and p["warnings"] == [] for p in out["presets"])
    assert listed(people, SYSTEM_OWNER)["can_edit_presets"] is True
    assert client(people, KEY_USER).get("/api/materials/views" + SCOPE).status_code == 422     # kapsam yalnız kayıtlı listede
    assert listed(people)["views"] == [] and client(people, KEY_USER).get(ROWS + "/views").json().get("presets") == []   # kapsamsız listede yok


def test_thresholds_come_from_the_scenario(people, db_engine):
    """Aşırı yük ve düşük doluluk sınırı senaryonun uyarı eşiklerinin ilk dolu kademesi; uyarı kapalıysa sabit kademe."""
    with db_engine.connect() as c:
        base = c.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar()
    listed(people)   # eşik satırları kurulmuş olsun
    with db_engine.begin() as c:
        old = c.execute(sa.text("SELECT WarningCode, ThresholdLow, ThresholdMedium, IsActive FROM param.WarningThreshold "
                                "WHERE ScenarioDefinitionId = :s AND WarningCode IN (N'CAP_OVERLOAD', N'CAP_LOW_LOAD')"), {"s": base}).all()
        c.execute(sa.text("UPDATE param.WarningThreshold SET ThresholdLow = 105 WHERE ScenarioDefinitionId = :s AND WarningCode = N'CAP_OVERLOAD'"), {"s": base})
        c.execute(sa.text("UPDATE param.WarningThreshold SET IsActive = 0 WHERE ScenarioDefinitionId = :s AND WarningCode = N'CAP_LOW_LOAD'"), {"s": base})
    try:
        got = rules(listed(people)["presets"][0]["definition"])
        assert got[1][:2] == ("gt", 1.05) and got[2][:2] == ("lt", 0.4)
    finally:
        with db_engine.begin() as c:
            for code, low, medium, active in old:
                c.execute(sa.text("UPDATE param.WarningThreshold SET ThresholdLow = :l, ThresholdMedium = :m, IsActive = :a "
                                  "WHERE ScenarioDefinitionId = :s AND WarningCode = :c"), {"l": low, "m": medium, "a": active, "s": base, "c": code})


def test_utilization_threshold_is_the_group_target(people):
    """Doluluk eşiği: grubun hedef doluluğu (Model kısıtları), tanımsızsa %90."""
    r = client(people, KEY_USER).post("/api/plan-resource-group-period/query", json={"fields": ["ResourceGroupCode", "UtilizationThreshold"], "limit": 100,
                                                                                   "filters": [{"field": "ResourceGroupCode", "op": "in", "values": ["TORNA", "ISL3", "MONTAJ", "ISL5"]}]})
    assert r.status_code == 200, r.text
    by = {row["ResourceGroupCode"]: float(row["UtilizationThreshold"]) for row in r.json()["rows"]}
    targets = {code: target for code, _f, target in d.MODEL_CONSTRAINTS}
    assert by and all(v == pytest.approx((targets.get(code) or 90.0) / 100) for code, v in by.items())
    assert by.get("TORNA") == pytest.approx(0.85) and by.get("ISL5") == pytest.approx(0.9) and len(by) == 4


@pytest.mark.slow
def test_only_system_owner_edits_and_resets(people, db_engine):
    product = listed(people)["presets"][0]["definition"]
    edited = copy.deepcopy(product)
    edited["gantt"]["axes"][0]["color"]["rules"][3]["condition"]["value"] = 0.6
    edited["columns"] = [{"field": "Code", "width": 9}]
    for role in (KEY_USER, ADMIN):
        r = client(people, role).put(ROWS + "/views/presets/doluluk" + SCOPE, json={"definition": edited})
        assert r.status_code == 403 and r.json()["error"]["code"] == "view_preset_forbidden", r.text
    owner = client(people, SYSTEM_OWNER)
    assert owner.put(ROWS + "/views/presets/yok" + SCOPE, json={"definition": edited}).status_code == 404
    assert owner.put(ROWS + "/views/presets/isi-haritasi" + SCOPE, json={"definition": edited}).status_code == 404   # seçicide olmayan / başka kapsam
    bad = copy.deepcopy(edited)
    bad["columns"] = [{"field": "Yok"}]
    assert owner.put(ROWS + "/views/presets/doluluk" + SCOPE, json={"definition": bad}).status_code == 422
    r = owner.put(ROWS + "/views/presets/doluluk" + SCOPE, json={"definition": edited})
    assert r.status_code == 200, r.text
    assert r.json()["edited"] is True and r.json()["updated_by_name"]
    seen = listed(people)["presets"][0]
    assert seen["edited"] is True and seen["definition"]["columns"] == [{"field": "Code", "width": 9}]
    assert rules(seen["definition"])[3][1] == 0.6                                                # herkes düzenlenmiş hâli görür
    with db_engine.connect() as c:
        assert c.execute(sa.text("SELECT Scope FROM adm.ViewPreset WHERE Name = N'doluluk'")).scalar() == "master-resource-group#kaynak-doluluk"
    r = owner.delete(ROWS + "/views/presets/doluluk" + SCOPE)
    assert r.status_code == 200 and r.json()["edited"] is False and r.json()["definition"] == product
    assert client(people, ADMIN).delete(ROWS + "/views/presets/doluluk" + SCOPE).status_code == 403
    with db_engine.connect() as c:
        actions = [x[0] for x in c.execute(sa.text("SELECT Action FROM adm.AuditLog WHERE ObjectType = N'ViewPreset' AND UserId = :u ORDER BY Id"),
                                           {"u": people[SYSTEM_OWNER]})]
    assert actions[-2:] == [view_service.PRESET_CHANGED, view_service.PRESET_RESET]


def test_edited_preset_survives_a_product_update(people, monkeypatch):
    """Sürüm güncellemesi ürün varsayılanını değiştirir, System owner'ın düzenlediğine dokunmaz; ürün hâline dönünce yeni varsayılan gelir."""
    owner = client(people, SYSTEM_OWNER)
    edited = copy.deepcopy(listed(people)["presets"][1]["definition"])
    edited["gantt"]["panes"] = "side"
    assert owner.put(ROWS + "/views/presets/ek-mesaili-doluluk" + SCOPE, json={"definition": edited}).status_code == 200
    original = presets.PRESETS["ek-mesaili-doluluk"]

    def newer(ctx):
        out = original.build(ctx)
        out["gantt"]["axes"][0]["height"] = 40
        return out
    monkeypatch.setitem(presets.PRESETS, "ek-mesaili-doluluk", presets.Preset(original.name, original.title, original.list, original.scope, newer))
    seen = listed(people)["presets"][1]["definition"]["gantt"]
    assert seen["panes"] == "side" and seen["axes"][0]["height"] == 30
    back = owner.delete(ROWS + "/views/presets/ek-mesaili-doluluk" + SCOPE).json()["definition"]["gantt"]
    assert back["panes"] == "stacked" and back["axes"][0]["height"] == 40


@pytest.mark.slow
def test_legacy_gantt_only_row_and_gantt_standard(people, db_engine):
    """0087'den kalan satır yalnız Gantt ayarıdır: ürün varsayılanının Gantt'ının yerine geçer. Satır listesinin Gantt standardı "Isı haritası"
    hazır görünümünden gelir (seçicide hazır görünüm yok)."""
    product = presets.product("isi-haritasi", presets.PresetContext(None, None))["gantt"]
    legacy = {k: v for k, v in product.items() if k not in ("open", "period")} | {"panes": "side"}
    with db_engine.begin() as c:
        c.execute(sa.text("INSERT INTO adm.ViewPreset (Name, Scope, Definition, UpdatedAt, UpdatedBy) VALUES (N'isi-haritasi', N'master-resource-group#gantt', "
                          ":d, SYSUTCDATETIME(), :u)"), {"d": json.dumps(legacy, ensure_ascii=False), "u": people[SYSTEM_OWNER]})
    try:
        info = client(people, KEY_USER).get(ROWS + "/gantt").json()
        assert info["standard"]["panes"] == "side" and "open" not in info["standard"]
        assert client(people, KEY_USER).get(ROWS + "/views?scope=gantt").json()["presets"] == []
    finally:
        with db_engine.begin() as c:
            c.execute(sa.text("DELETE FROM adm.ViewPreset WHERE Name = N'isi-haritasi'"))
    assert client(people, KEY_USER).get(ROWS + "/gantt").json()["standard"]["panes"] == "stacked"


GP = "/api/plan-resource-group-period"
GS = "/api/plan-resource-group-summary"


def query(people, path, fields, filters=()):
    """Bütün satırlar, parça parça (ListChunkSize)."""
    api, rows = client(people, KEY_USER), []
    while True:
        r = api.post(path + "/query", json={"fields": list(fields), "filters": list(filters), "offset": len(rows), "limit": 100})
        assert r.status_code == 200, r.text
        rows += r.json()["rows"]
        if len(rows) >= r.json()["filtered"] or not r.json()["rows"]:
            return rows


def test_capacity_and_detail_presets(people):
    """Kapasite doluluk: Standart · Detaylı (8 değer, pivot sınırı) · Darboğazlar (IsBottleneck filtresi); Özet'in hazır görünümü yok (Standart);
    detayda Grafik › Saat (çubuk yük, basamak kapasite) ve Dönem özeti. Hepsi uyarısız; pivotu sunucu kabul eder."""
    api = client(people, KEY_USER)
    got = {scope: api.get(f"{path}/views?scope={scope}").json() for path, scope in
           ((GP, "kapasite-doluluk"), (GP, "doluluk-grafik"), (GP, "doluluk-donem"), (GS, "doluluk-ozet"))}
    assert [p["name"] for p in got["kapasite-doluluk"]["presets"]] == ["standart", "detayli", "darbogazlar"]
    assert [p["title"] for p in got["kapasite-doluluk"]["presets"]] == ["Standart", "Detaylı", "Darboğazlar"]
    assert [p["name"] for p in got["doluluk-grafik"]["presets"]] == ["saat"] and [p["name"] for p in got["doluluk-donem"]["presets"]] == ["donem-ozeti"]
    assert got["doluluk-ozet"]["presets"] == []
    every = [p for out in got.values() for p in out["presets"]]
    assert all(p["warnings"] == [] and p["edited"] is False for p in every)
    standard, detailed, bottlenecks = (p["definition"] for p in got["kapasite-doluluk"]["presets"])
    assert [v["field"] for v in standard["pivot"]["values"]] == ["Capacity", "Load", "Utilization"]
    util = standard["pivot"]["values"][2]
    assert util["fn"] == "wavg" and util["weight"] == "Capacity" and util["decimals"] == 1 and [r["condition"]["op"] for r in util["rules"]] == ["gt", "gt"]
    assert len(detailed["pivot"]["values"]) == 8 and detailed["pivot"]["values"][-1]["field"] == "Utilization"
    assert bottlenecks["filters"] == [{"field": "IsBottleneck", "op": "in", "values": [True]}]
    chart = got["doluluk-grafik"]["presets"][0]["definition"]["chart"]
    assert chart["x"]["field"] == "Period" and [(s["field"], s["type"]) for s in chart["series"]][:2] == [("Load", "bar"), ("Capacity", "step")]
    for definition in (standard, detailed, bottlenecks, got["doluluk-donem"]["presets"][0]["definition"]):
        pivot = definition["pivot"]
        r = api.post(GP + "/pivot", json={"rows": pivot["rows"], "columns": pivot["columns"], "values": pivot["values"], "filters": definition["filters"],
                                          "totals": pivot["totals"], "sort": pivot["sort"], "offset": 0, "limit": 50})
        assert r.status_code == 200, r.text


def test_bottleneck_and_capacity_with_overtime(people):
    """Darboğaz: ek mesai > 0 ya da yük ≥ kapasite × Doluluk eşiği; Kapasite + ek mesai = kapasite + planlanan ek mesai."""
    rows = query(people, GP, ["ResourceGroupCode", "Capacity", "Overtime", "Load", "UtilizationThreshold", "CapacityWithOvertime", "IsBottleneck"])
    assert rows
    for r in rows:
        cap, extra, load, limit = (float(r[f] or 0) for f in ("Capacity", "Overtime", "Load", "UtilizationThreshold"))
        assert float(r["CapacityWithOvertime"]) == pytest.approx(cap + extra)
        assert r["IsBottleneck"] is (extra > 0 or (cap > 0 and load >= cap * limit - 1e-6)), r
    assert any(r["IsBottleneck"] for r in rows) and not all(r["IsBottleneck"] for r in rows)


def test_group_summary_matches_the_period_list(people):
    """Özet: grup başına dönemlerin toplamı; doluluk toplamlardan; en dolu dönem (eşitlikte erken); aşan ve darboğaz dönem sayısı."""
    periods = query(people, GP, ["ResourceGroupCode", "Period", "PeriodStart", "Capacity", "Overtime", "Load", "Utilization", "IsBottleneck"])
    summary = {r["ResourceGroupCode"]: r for r in query(people, GS, ["ResourceGroupCode", "Capacity", "Overtime", "Load", "Utilization",
                                                                     "UtilizationWithOvertime", "PeakPeriod", "PeakUtilization", "OverPeriods", "BottleneckPeriods"])}
    by: dict = {}
    for r in periods:
        by.setdefault(r["ResourceGroupCode"], []).append(r)
    assert set(by) == set(summary)
    for gid, rows in by.items():
        s = summary[gid]
        cap, extra, load = (sum(float(r[f] or 0) for r in rows) for f in ("Capacity", "Overtime", "Load"))
        assert float(s["Capacity"]) == pytest.approx(cap, abs=1e-3) and float(s["Load"]) == pytest.approx(load, abs=1e-3)
        assert (s["Utilization"] is None) if cap == 0 else float(s["Utilization"]) == pytest.approx(load / cap, rel=1e-4)
        if cap + extra > 0:
            assert float(s["UtilizationWithOvertime"]) == pytest.approx(load / (cap + extra), rel=1e-4)
        filled = [r for r in rows if r["Utilization"] is not None]
        if filled:
            top = max(float(r["Utilization"]) for r in filled)
            first = min((r for r in filled if float(r["Utilization"]) == pytest.approx(top)), key=lambda r: r["PeriodStart"])
            assert s["PeakPeriod"] == first["Period"] and float(s["PeakUtilization"]) == pytest.approx(top, rel=1e-4)
        assert s["OverPeriods"] == sum(1 for r in filled if float(r["Utilization"]) > 1)
        assert s["BottleneckPeriods"] == sum(1 for r in rows if r["IsBottleneck"])


CL = "/api/plan-capacity-load"


@pytest.mark.slow
def test_capacity_loads_filter_by_period_keys(people):
    """Kaynak doluluk detayı (K-213 madde 12): Planlı işler seçilen dönemlerin hepsine `PeriodKey` (dönem başının ISO tarihi; yalnız süzmede,
    kolonlarda yok) filtresiyle süzülür; aradaki dönem gelmez."""
    api = client(people, KEY_USER)
    first = api.post(CL + "/query", json={"fields": ["ResourceGroupCode"], "filters": [], "offset": 0, "limit": 1}).json()["rows"][0]
    group = [{"field": "ResourceGroupCode", "op": "in", "values": [first["ResourceGroupCode"]]}]
    every = query(people, CL, ["ResourceGroupCode", "PeriodStart"], group)
    starts = sorted({r["PeriodStart"] for r in every})
    assert len(starts) >= 3
    picked = [starts[0], starts[2]]
    got = query(people, CL, ["ResourceGroupCode", "PeriodStart"], [*group, {"field": "PeriodKey", "op": "in", "values": picked}])
    assert sorted({r["PeriodStart"] for r in got}) == picked
    assert len(got) == sum(1 for r in every if r["PeriodStart"] in picked)
    assert "PeriodKey" not in [c["field"] for c in api.get(CL + "/columns").json()["columns"]]
