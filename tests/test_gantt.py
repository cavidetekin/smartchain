"""Gantt altyapısı (K-208, geliştirme 8.1). Parça a: satır bağları ve hazır ayarlar, satır ucu, kutu ucu (dönem ataması, satır filtresi,
sınırlar), plan listeleri (seçili senaryonun en son biten planı; ilişkili alanlar plan hesabının veri versiyonundan), yetki. Parça b: görünümle
saklanan Gantt ayarı (ayrı kapsam, doğrulama, açılışta temizlik), hazır ayarı yalnız System owner'ın düzenlemesi ve "Ürün varsayılanına dön".

Sentetik v0'da ve plan fikstürüyle (Smartchain_test). Fikstür planları yoksa yükler (sentetik "temiz hâl" planları da içerir, K-205).
"""
import copy
import json
from datetime import timedelta

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.export.formats import color
from app.api.lists import LISTS, gantt as links, presets
from app.api.main import create_app
from app.api.permissions import ADMIN, END_USER, KEY_USER, SYSTEM_OWNER
from app.api.repositories.views import VIEW
from app.api.services import gantt as service, lists as list_service
from app.data.synthetic import dataset as d, plan
from app.periods import periods as period_list
from app.planning import runs

from auth_helpers import auth, delete_users, ensure_user

ROWS = "/api/master-resource-group"
GP = "/api/plan-resource-group-period"
CL = "/api/plan-capacity-load"
BY_NAME = {x.name: x for x in LISTS}
NO_CTX = presets.PresetContext(None, None)


def product_gantt(name: str) -> dict:
    """Hazır görünümün ürün varsayılanındaki Gantt ayarı (görünüme ait `open` ve `period` olmadan; K-213)."""
    return {k: v for k, v in presets.product(name, NO_CTX)["gantt"].items() if k not in ("open", "period")}


@pytest.fixture(scope="module")
def world(db_engine):
    with Session(db_engine) as s:
        base = s.execute(sa.text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar()
        if runs.latest(s, base) is None:
            plan.load_plans(s)
            s.commit()
        run, version = runs.latest(s, base)
        empty = s.execute(sa.text("SELECT TOP 1 d.Id FROM param.ScenarioDefinition d WHERE d.IsActive = 1 AND NOT EXISTS "
                                  "(SELECT 1 FROM planning.PlanRun r WHERE r.ScenarioDefinitionId = d.Id AND r.Status = N'Bitti') ORDER BY d.Id")).scalar()
        periods = period_list.read(s, base, list_service.today())
    with db_engine.begin() as c:
        users = {KEY_USER: ensure_user(c, "pytest.gantt.key", KEY_USER), END_USER: ensure_user(c, "pytest.gantt.end", END_USER),
                 ADMIN: ensure_user(c, "pytest.gantt.admin", ADMIN), SYSTEM_OWNER: ensure_user(c, "pytest.gantt.owner", SYSTEM_OWNER)}
        c.execute(sa.text("UPDATE adm.AppUser SET ScenarioDefinitionId = NULL WHERE Id IN (:a, :b)"), {"a": users[KEY_USER], "b": users[END_USER]})
        group = c.execute(sa.text("SELECT Id FROM core.ResourceGroup WHERE Code = :c AND VersionTo IS NULL"), {"c": d.BOTTLENECK_GROUP}).scalar()
    yield {"base": base, "run": run, "version": version, "empty": empty, "periods": periods, "users": users, "group": group}
    with db_engine.begin() as c:
        ids = list(users.values())
        c.execute(sa.text("DELETE FROM adm.ViewPreset"))
        for table in ("adm.TableViewDefault", "adm.TableViewStandard"):
            c.execute(sa.text(f"DELETE FROM {table} WHERE ListName LIKE N'%#gantt'"))
        c.execute(sa.text("DELETE FROM adm.TableView WHERE ListName LIKE N'%#gantt'"))
        delete_users(c, ids)


@pytest.fixture(scope="module")
def api(world):
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(world["users"][KEY_USER]))
    return client


def post(api, path, status=200, **body):
    r = api.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def client_as(world, role):
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(world["users"][role]))
    return client


# --- satır bağları ve hazır ayarlar --------------------------------------------------------------------------------------------------------

def test_links_standard_and_configs(api):
    """Kutu kaynakları otomatik: satır tablosuna bağı ve tarih alanı olan her liste (sistem tarihleri yok; "· Geçerlilik" ikinci kez çıkmaz; ilişkili
    kaydın tarihi de sayılır). Standart ayar ısı haritası hazır ayarıdır; ürünle gelen iki hazır ayardaki (8.2'nin sekmeleri) her alan kaynağının
    kolonudur; renkler stil sisteminden."""
    r = api.get(ROWS + "/gantt")
    assert r.status_code == 200, r.text
    info = r.json()
    by = {s["list"]: s for s in info["sources"]}
    assert {"plan-resource-group-period", "plan-capacity-load", "plan-overtime", "plan-warning", "capacity-downtime", "capacity-work-patterns",
            "capacity-overtime-limits", "period-resource-group", "transaction-work-order-operation"} <= set(by)
    assert not any(n.endswith("-validity") for n in by) and "master-routing" not in by and "master-resource-group" not in by
    assert all(s["link"] == "ResourceGroupId" for s in info["sources"])
    assert all("UpdatedAt" not in [d["field"] for d in s["dates"]] for s in info["sources"])
    assert [d["field"] for d in by["plan-capacity-load"]["dates"]] == ["PeriodStart", "PeriodEnd"]
    assert [d["field"] for d in by["capacity-downtime"]["dates"]] == ["StartDate", "EndDate"]
    assert "WorkOrderId/StartDate" in [d["field"] for d in by["transaction-work-order-operation"]["dates"]]
    assert by["plan-capacity-load"]["focus"] == {"material": "MaterialCode", "allocation": "AllocationKey"} and by["plan-capacity-load"]["pegging"] is True
    assert by["plan-capacity-load"]["pegging_label"] == "İlişkili üretimler" and by["plan-resource-group-period"]["pegging_label"] is None
    assert by["plan-resource-group-period"]["focus"] == {} and by["plan-resource-group-period"]["pegging"] is False
    assert set(info) == {"sources", "standard"}                                                  # hazır görünümler görünüm listesinde (K-213)
    assert info["standard"] == product_gantt("isi-haritasi")                                   # senaryonun eşikleri varsayılan kademelerde
    assert list(presets.PRESETS)[:9] == ["isi-haritasi", "kaynak-grubu", "doluluk", "ek-mesaili-doluluk", "standart", "detayli", "darbogazlar", "saat", "donem-ozeti"]
    assert list(presets.PRESETS)[9:18] == ["stok-gantt", "stok", "malzeme-standart", "malzeme-detayli", "eksikler", "stok-grafigi", "malzeme-donem-ozeti",
                                           "tek-seviye", "agac"]                             # Malzeme planı (K-214; test_material_plan)
    assert list(presets.PRESETS)[18:] == ["karsilama-gantt", "karsilama", "talep-siparis-standart", "talep-tahmin-standart", "talep-musteri-standart",
                                          "talep-proje-standart", "karsilama-detayi", "talep-agac", "talep-tek-seviye"]   # Talep karşılama (K-216)
    row_fields = set(BY_NAME["master-resource-group"].fields)
    for name, preset in presets.PRESETS.items():
        if preset.list != "master-resource-group":
            continue                                                                               # plan dönem listesinin pivot ve grafik hazır görünümleri test_view_presets'te
        g = presets.product(name, NO_CTX)["gantt"]
        service.GanttDefinition.model_validate(g)                                                 # görünüm şemasına uyar
        assert {f for c in g["row"]["columns"] for f in (c["field"], c["sub"])} <= row_fields and g["panes"] in ("stacked", "side")
        for axis in g["axes"]:
            defn = BY_NAME[axis["source"]]
            assert axis["source"] in links.all_sources()
            used = [*axis["info"], *axis["tip"], axis["start"], axis["end"], *(i["field"] for i in axis["icons"]), *(r["field"] for r in axis["color"].get("rules", [])),
                    *([axis["color"]["field"]] if axis["color"]["type"] == "field" else []), *([axis["fill"]["field"]] if axis["fill"] else [])]
            assert set(used) <= set(defn.fields), (name, set(used) - set(defn.fields))
            assert not axis["fill"] or axis["fill"]["field"] in defn.percent           # dolgu değeri yüzde alanıdır
    heat, group = (presets.product(n, NO_CTX)["gantt"] for n in ("isi-haritasi", "kaynak-grubu"))
    # ısı haritası Gantt kurallarıdır (K-213): boş · > aşırı yük · < düşük · < %70 · < Doluluk eşiği; tutmayan (≥ eşik) risk. Bağlamsız sabit kademeler
    scale = heat["axes"][0]["color"]
    assert [(r["condition"]["op"], r["condition"].get("field_ref") or r["condition"].get("value"), r["color"]) for r in scale["rules"]] == [
        ("empty", None, color("lead-50")), ("gt", 1.0, color("status-over")), ("lt", 0.4, color("lead-100")), ("lt", 0.7, color("indigo-100")),
        ("lt", "UtilizationThreshold", color("indigo-300"))]
    assert scale["color"] == color("status-risk") and heat["axes"][0]["info"] == ["Utilization"]
    # Kaynak grubu: iki bölme yan yana; solda dikey dolan doluluk, sağda yükler (Kaynak'a göre renk, sabit ve elle ikonları)
    fill, loads = group["axes"]
    assert group["panes"] == "side" and (fill["pane"], loads["pane"]) == (1, 2)
    assert fill["look"] == "fill" and fill["fill"] == {"field": "Utilization", "direction": "vertical"}
    assert loads["color"] == {"type": "field", "field": "Source", "map": {"Plan": color("chart-1"), "Sipariş": color("chart-4")}}
    assert [(i["icon"], i["field"]) for i in loads["icons"]] == [("dot", "IsFixed"), ("flag", "IsManual")]
    # kayıtlı olmayan listede uçlar yok
    assert api.get("/api/materials/gantt").status_code in (404, 405)
    assert api.post("/api/materials/gantt", json={"row_list": "materials", "start_field": "UpdatedAt"}).status_code in (404, 405)


def test_rows_follow_the_table_filter_and_sort(api, db_engine):
    with db_engine.connect() as c:
        codes = [r[0] for r in c.execute(sa.text("SELECT Code FROM core.ResourceGroup WHERE VersionTo IS NULL ORDER BY Code COLLATE Turkish_100_CI_AS"))]
    out = post(api, ROWS + "/gantt/rows", fields=["Code", "Name"], sort=[{"field": "Code", "dir": "desc"}])
    assert [r["Code"] for r in out["rows"]] == codes[::-1] and out["truncated"] is False
    assert all(set(r) >= {"Id", "Code", "Name"} for r in out["rows"])
    only = post(api, ROWS + "/gantt/rows", fields=["Code"], filters=[{"field": "Code", "op": "equals", "value": d.BOTTLENECK_GROUP}])
    assert [r["Code"] for r in only["rows"]] == [d.BOTTLENECK_GROUP]
    post(api, ROWS + "/gantt/rows", status=422, fields=["Yok"])


# --- kutu ucu ------------------------------------------------------------------------------------------------------------------------------

def test_group_period_boxes_sit_on_plan_periods(api, world, db_engine):
    """Kaynak grubu × dönem: her grup × dönem bir kutu; dönemler senaryonun plan dönemleri; yük ve doluluk plan hesabından."""
    out = post(api, GP + "/gantt", row_list="master-resource-group", start_field="PeriodStart", fields=["Capacity", "Load", "Overtime", "Utilization", "Overload"])
    periods = world["periods"]
    assert [(p["no"], p["type"], p["label"], p["start"], p["end"], p["month"], p["days"]) for p in out["periods"]] == [
        (p.no, p.type, p.label, p.start.isoformat(), p.end.isoformat(), p.month, p.days) for p in periods]
    assert out["today"] == list_service.today().isoformat() and out["no_plan"] is False and out["truncated"] is False and out["outside"] == 0
    with db_engine.connect() as c:
        groups = c.execute(sa.text("SELECT COUNT(*) FROM core.ResourceGroup WHERE VersionTo IS NULL")).scalar()
        loads = {(r[0], r[1].isoformat()): float(r[2]) for r in c.execute(sa.text(
            "SELECT ResourceGroupId, PeriodStart, SUM(CapacityUsage) FROM planning.CapacityLoad WHERE PlanRunId = :r GROUP BY ResourceGroupId, PeriodStart"), {"r": world["run"]})}
    assert len(out["boxes"]) == groups * len(periods)
    assert {b["period"] for b in out["boxes"]} == {p.start.isoformat() for p in periods}
    for b in out["boxes"]:
        v = b["values"]
        assert v["Load"] == pytest.approx(loads.get((b["row"], b["period"]), 0.0), abs=1e-3)
        if v["Capacity"]:
            assert v["Utilization"] == pytest.approx(v["Load"] / v["Capacity"], abs=1e-5)
        else:
            assert v["Utilization"] is None
    hot = [b for b in out["boxes"] if b["row"] == world["group"] and b["values"]["Overload"] > 0]
    assert any(b["values"]["Capacity"] for b in hot)                           # darboğaz grubunda aşım (fikstür durumu 3)
    # kapasitesi olan dönemde aşım doluluğu %100'ün üstüne çıkarır; kapasitesiz dönemde (ör. hafta sonuna düşen kısa ilk dönem) doluluk boştur
    assert all(b["values"]["Utilization"] > 1 if b["values"]["Capacity"] else b["values"]["Utilization"] is None for b in hot)
    # satır filtresi: yalnız istenen satırların kutuları; boş liste hiç kutu döndürmez ama dönemler gelir
    one = post(api, GP + "/gantt", row_list="master-resource-group", start_field="PeriodStart", fields=["Load"], rows=[world["group"]])
    assert {b["row"] for b in one["boxes"]} == {world["group"]} and len(one["boxes"]) == len(periods)
    none = post(api, GP + "/gantt", row_list="master-resource-group", start_field="PeriodStart", fields=[], rows=[])
    assert none["boxes"] == [] and len(none["periods"]) == len(periods)


def test_capacity_load_boxes(api, world, db_engine):
    """Kapasite yükleri: her yük satırı kendi döneminde bir kutu; istenen alanlar ve satır anahtarı; ilişkili alan plan hesabının veri versiyonundan."""
    fields = ["SupplyNo", "Source", "MaterialCode", "CapacityUsage", "IsFixed", "IsManual", "MaterialId/Name"]
    out = post(api, CL + "/gantt", row_list="master-resource-group", start_field="PeriodStart", fields=fields)
    starts = {p.start for p in world["periods"]}
    with db_engine.connect() as c:
        rows = c.execute(sa.text("SELECT l.Id, l.ResourceGroupId, l.PeriodStart, l.CapacityUsage, m.Name FROM planning.CapacityLoad l "
                                 "JOIN core.Material m ON m.Id = l.MaterialId AND m.VersionFrom <= :v AND (m.VersionTo IS NULL OR m.VersionTo >= :v) "
                                 "WHERE l.PlanRunId = :r"), {"r": world["run"], "v": world["version"]}).all()
    inside = [r for r in rows if r.PeriodStart <= max(starts)]
    assert len(out["boxes"]) == len(inside) and out["outside"] == len(rows) - len(inside)
    by_id = {b["id"]: b for b in out["boxes"]}
    for r in inside[:200]:
        b = by_id[r.Id]
        assert (b["row"], b["period"]) == (r.ResourceGroupId, r.PeriodStart.isoformat())
        assert b["values"]["CapacityUsage"] == pytest.approx(float(r.CapacityUsage)) and b["values"]["MaterialId/Name"] == r.Name
        assert set(fields) <= set(b["values"])
    assert {b["values"]["Source"] for b in out["boxes"]} == {"Plan", "Sipariş"}                 # fikstür durumu 7: bölünmüş üretim siparişi
    assert any(b["values"]["IsFixed"] for b in out["boxes"]) and any(b["values"]["IsManual"] for b in out["boxes"])   # durum 8


def test_box_request_is_validated(api):
    post(api, GP + "/gantt", status=422, row_list="materials", start_field="PeriodStart")                       # kayıtlı çift değil
    post(api, GP + "/gantt", status=422, row_list="master-resource-group", start_field="Load")                   # tarih alanı değil
    post(api, GP + "/gantt", status=422, row_list="master-resource-group", start_field="PeriodStart", fields=["Yok"])
    post(api, GP + "/gantt", status=422, row_list="master-resource-group", start_field="PeriodStart", link="ResourceGroupId")   # bilinmeyen anahtar


def test_date_before_plan_start_sits_on_first_period_and_beyond_horizon_is_counted(world, db_engine, monkeypatch):
    """Plan başlangıcından önceki tarih ilk döneme oturur; ufuktan sonraki kutu dönmez, sayılır. Dönemi belirleyen tarih seçilebilir (Bitiş)."""
    defn = BY_NAME["plan-capacity-load"]
    with Session(db_engine) as s:
        try:
            first, last = world["periods"][0], world["periods"][-1]
            ids = [r[0] for r in s.execute(sa.text("SELECT TOP 2 Id FROM planning.CapacityLoad WHERE PlanRunId = :r ORDER BY Id"), {"r": world["run"]})]
            s.execute(sa.text("UPDATE planning.CapacityLoad SET PeriodEnd = DATEADD(day, -30, :a) WHERE Id = :i"), {"a": first.start, "i": ids[0]})
            s.execute(sa.text("UPDATE planning.CapacityLoad SET PeriodEnd = DATEADD(day, 30, :b) WHERE Id = :i"), {"b": last.end, "i": ids[1]})
            req = service.GanttRequest(scenario_id=world["base"], row_list="master-resource-group", start_field="PeriodEnd", fields=["SupplyNo"])
            out = service.boxes(s, defn, req, KEY_USER, world["users"][KEY_USER])
            by_id = {b["id"]: b for b in out["boxes"]}
            assert by_id[ids[0]]["period"] == first.start.isoformat() and ids[1] not in by_id and out["outside"] >= 1
            # Başlangıç–Bitiş: kutu Başlangıç'ın döneminden Bitiş'in dönemine uzanır; ufkun dışına taşan kutu ufkun sonuna kadar; gerçek tarihler döner
            span = service.GanttRequest(scenario_id=world["base"], row_list="master-resource-group", start_field="PeriodStart", end_field="PeriodEnd",
                                        fields=["SupplyNo"])
            spans = {b["id"]: b for b in service.boxes(s, defn, span, KEY_USER, world["users"][KEY_USER])["boxes"]}
            long = spans[ids[1]]
            assert long["end"] == last.start.isoformat() and long["dates"]["end"] == (last.end + timedelta(days=30)).isoformat()
            normal = next(b for i, b in spans.items() if i not in ids)
            assert normal["end"] == normal["period"]                                                  # aynı dönemde biten kutu tek dönem
            monkeypatch.setattr(service, "MAX_BOXES", 5)                                           # sınır: fazlası kesilir ve bildirilir
            cut = service.boxes(s, defn, req, KEY_USER, world["users"][KEY_USER])
            assert cut["truncated"] is True and len(cut["boxes"]) + cut["outside"] == 5
        finally:
            s.rollback()


# --- plan listeleri ------------------------------------------------------------------------------------------------------------------------

def test_plan_lists_read_the_latest_finished_plan(api, world, db_engine):
    """Liste uçları: kolonlar, sorgu, kutunun ayrıntısındaki filtre (grup ve dönem); `ResourceGroupId` yalnız süzmede."""
    cols = api.get(CL + "/columns").json()["columns"]
    names = [c["field"] for c in cols]
    assert "ResourceGroupId" not in names and {"SupplyNo", "Source", "MaterialCode", "CapacityUsage", "PeriodStart", "IsFixed"} <= set(names)
    gp_cols = {c["field"]: c for c in api.get(GP + "/columns").json()["columns"]}
    assert gp_cols["Utilization"]["percent"] and gp_cols["Utilization"]["decimals"] == 1 and gp_cols["Load"]["decimals_from_unit"]
    with db_engine.connect() as c:
        period, n = c.execute(sa.text("SELECT TOP 1 PeriodStart, COUNT(*) FROM planning.CapacityLoad WHERE PlanRunId = :r AND ResourceGroupId = :g "
                                      "GROUP BY PeriodStart ORDER BY COUNT(*) DESC"), {"r": world["run"], "g": world["group"]}).one()
        total = c.execute(sa.text("SELECT COUNT(*) FROM planning.CapacityLoad WHERE PlanRunId = :r"), {"r": world["run"]}).scalar()
    out = post(api, CL + "/query", fields=["SupplyNo", "CapacityUsage"], filters=[
        {"field": "ResourceGroupId", "op": "eq", "value": world["group"]}, {"field": "PeriodStart", "op": "between", "from": period.isoformat(), "to": period.isoformat()}])
    assert (out["filtered"], out["total"]) == (n, total) and len(out["rows"]) == min(n, 100)
    # eski plan hesabının satırları görünmez: yalnız en son biten plan
    with db_engine.connect() as c:
        older = c.execute(sa.text("SELECT COUNT(*) FROM planning.PlanRun WHERE ScenarioDefinitionId = :s AND Status = N'Bitti'"), {"s": world["base"]}).scalar()
    assert older >= 2                                                                              # Baz · güncel ve Baz · önceki gece


def test_scenario_without_a_finished_plan_is_empty(api, world):
    if world["empty"] is None:
        pytest.skip("biten planı olmayan etkin senaryo yok")
    gp = post(api, GP + "/gantt", scenario_id=world["empty"], row_list="master-resource-group", start_field="PeriodStart", fields=["Load", "Capacity"])
    assert gp["no_plan"] is True and gp["boxes"] and all(b["values"]["Load"] == 0 for b in gp["boxes"])   # kapasite var, yük yok
    cl = post(api, CL + "/gantt", scenario_id=world["empty"], row_list="master-resource-group", start_field="PeriodStart", fields=["SupplyNo"])
    assert cl["no_plan"] is True and cl["boxes"] == []


def test_permissions(world):
    """Plan listeleri ve kutu ucu plan ekranlarının okuma yetkisiyle (43 okuma, K-216): End user da okur (8.4A demo düzeltmesi; docs/06 istisnası);
    görünüm ayarı serbest, Standart'ı kaydedemez (K-99, K-162)."""
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(world["users"][END_USER]))
    body = {"scenario_id": world["base"], "row_list": "master-resource-group", "start_field": "PeriodStart"}
    assert client.post(GP + "/gantt", json=body).status_code == 200
    assert client.post(CL + "/query", json={"scenario_id": world["base"], "limit": 5}).status_code == 200
    assert client.get(CL + "/views").status_code == 200
    assert client.put(CL + "/views/standard", json={"definition": {"columns": [{"field": "SupplyNo"}]}}).status_code == 403
    assert client.get(ROWS + "/gantt").status_code == 200                                         # satır listesi (Ana veri) End user'a açık
    anonymous = TestClient(create_app(), raise_server_exceptions=False)
    assert anonymous.post(GP + "/gantt", json={"row_list": "master-resource-group", "start_field": "PeriodStart"}).status_code == 401


# --- parça b: görünümle saklanan Gantt ayarı -----------------------------------------------------------------------------------------------

def heat_view(**gantt) -> dict:
    g = {**product_gantt("isi-haritasi"), "open": True, "period": {"from": 2, "to": 5}, **gantt}
    return {"columns": [{"field": "Code"}, {"field": "Name"}], "filters": [{"field": "Code", "op": "equals", "value": d.BOTTLENECK_GROUP}], "gantt": g}


def test_gantt_view_lives_in_its_own_scope(api, world):
    """Gantt ekranının görünümleri satır tablosunun görünümleridir ama ayrı kapsamdadır: tablonun ekranında görünmez; Gantt ayarı, dönem filtresi ve
    tablonun filtresi (huni) görünümle saklanır. Kapsam yalnız Gantt'ı olan listede geçerlidir."""
    r = api.post(ROWS + "/views?scope=gantt", json={"name": "pytest Gantt", "definition": heat_view()})
    assert r.status_code == 201, r.text
    saved = r.json()
    assert saved["warnings"] == [] and saved["definition"]["gantt"]["period"] == {"from": 2, "to": 5}
    assert saved["definition"]["gantt"]["axes"][0]["weights"] == {} and saved["definition"]["filters"][0]["field"] == "Code"
    scoped = api.get(ROWS + "/views?scope=gantt").json()
    assert [v["name"] for v in scoped["views"]] == ["pytest Gantt"]
    assert "pytest Gantt" not in [v["name"] for v in api.get(ROWS + "/views").json()["views"]]
    # varsayılan ve güncelleme kapsamın içinde
    assert api.put(ROWS + "/views/default?scope=gantt", json={"view_id": saved["id"]}).status_code == 200
    assert api.get(ROWS + "/views?scope=gantt").json()["default_view_id"] == saved["id"]
    assert api.get(ROWS + "/views").json()["default_view_id"] != saved["id"]
    bold = heat_view()
    bold["gantt"]["axes"][0]["weights"] = {"Utilization": "bold"}
    up = api.put(ROWS + f"/views/{saved['id']}?scope=gantt", json={"definition": bold})
    assert up.status_code == 200 and up.json()["definition"]["gantt"]["axes"][0]["weights"] == {"Utilization": "bold"}
    assert api.put(ROWS + f"/views/{saved['id']}", json={"definition": bold}).status_code == 404       # kapsamsız anahtarda yok
    assert api.get("/api/materials/views?scope=gantt").status_code == 422
    assert api.get(ROWS + "/views?scope=pivot").status_code == 422
    assert api.delete(ROWS + f"/views/{saved['id']}?scope=gantt").status_code == 204


@pytest.mark.parametrize("change, field", [
    (lambda g: g["axes"][0].update(source="materials"), "definition.gantt.axes.0.source"),
    (lambda g: g["axes"][0].update(start="Load"), "definition.gantt.axes.0.start"),
    (lambda g: g["axes"][0].update(end="Capacity"), "definition.gantt.axes.0.end"),
    (lambda g: g["axes"][0].update(info=["Yok"]), "definition.gantt.axes.0.info.0"),
    (lambda g: g["axes"][0].update(look="fill", fill={"field": "PeriodEnd", "direction": "vertical"}), "definition.gantt.axes.0.fill.field"),
    (lambda g: g["axes"][0]["color"]["rules"][1]["condition"].update(op="contains"), "definition.gantt.axes.0.color.rules.1"),
    (lambda g: g["row"]["columns"][0].update(field="Yok"), "definition.gantt.row.columns.0.field"),
    (lambda g: g.update(period={"from": 5, "to": 2}), "definition.gantt.period"),
])
def test_gantt_view_is_validated(api, change, field):
    view = heat_view()
    change(view["gantt"])
    r = api.post(ROWS + "/views?scope=gantt", json={"name": "pytest bozuk", "definition": view})
    assert r.status_code == 422, r.text
    assert any(p["field"].startswith(field) for p in r.json()["error"]["details"]), r.json()


def test_saved_gantt_is_cleaned_on_open(api, world, db_engine):
    """Açılışta kalkmış alanlar temizlenir: kutu bilgisinden ve ipucundan atılır, kural ve ikon düşer, renk alanı giderse tek renk, kaynağı kalkan
    eksen düşer; uyarı döner. Satır başlığı giderse Gantt ayarı atılır."""
    g = copy.deepcopy(product_gantt("kaynak-grubu"))
    g["axes"][1]["info"] += ["YokAlan"]
    g["axes"][1]["icons"].append({"icon": "star", "field": "YokIkon", "condition": {"op": "in", "values": [True]}})
    g["axes"][1]["color"] = {"type": "field", "field": "YokRenk", "map": {}}
    g["axes"].append({**g["axes"][1], "source": "materials"})
    broken = {"v": 1, "columns": [{"field": "Code", "width": None}], "pinned": 0, "sort": [], "filters": [], "group_by": [], "gantt": {**g, "open": True}}
    gone = {**broken, "gantt": {**g, "open": True, "row": {"title": "YokBaslik", "sub": None}}}
    with db_engine.begin() as c:
        for name, definition in (("pytest temizlik", broken), ("pytest başlıksız", gone)):
            c.execute(sa.insert(VIEW).values(ListName="master-resource-group#gantt", OwnerUserId=world["users"][KEY_USER], Name=name, IsShared=False,
                                             Definition=json.dumps(definition, ensure_ascii=False), CreatedAt=sa.func.sysutcdatetime(),
                                             UpdatedAt=sa.func.sysutcdatetime()))
    views = {v["name"]: v for v in api.get(ROWS + "/views?scope=gantt").json()["views"]}
    clean, warnings = views["pytest temizlik"]["definition"]["gantt"], views["pytest temizlik"]["warnings"]
    assert len(clean["axes"]) == 2 and clean["axes"][1]["info"] == ["SupplyNo", "MaterialCode"]
    assert [i["field"] for i in clean["axes"][1]["icons"]] == ["IsFixed", "IsManual"] and clean["axes"][1]["color"]["type"] == "single"
    assert any("YokAlan" in w for w in warnings) and any("kaynağı artık yok" in w for w in warnings)
    assert "gantt" not in views["pytest başlıksız"]["definition"] and "Gantt ayarı artık geçerli değil; görünümden çıkarıldı." in views["pytest başlıksız"]["warnings"]
    with db_engine.begin() as c:
        c.execute(sa.text("DELETE FROM adm.TableView WHERE ListName = N'master-resource-group#gantt' AND Name LIKE N'pytest%'"))


def test_capacity_load_boxes_bring_related_column_info(api):
    out = post(api, CL + "/gantt", row_list="master-resource-group", start_field="PeriodStart", fields=["SupplyNo", "MaterialId/Name"], rows=[])
    assert [c["field"] for c in out["related_columns"]] == ["MaterialId/Name"] and out["related_columns"][0]["related"]


# --- parça c: pegging bağları, PNG izi, yeni plan listeleri ---------------------------------------------------------------------------------

def test_related_records_follow_pegging(api, world, db_engine):
    """İlişkili (pegging) odağı: seçilen yükün tedarik planı kaydının karşıladığı ihtiyacın sahibi (üst) ve onun ihtiyacını karşılayanlar (alt)."""
    sql = ("SELECT TOP 1 l.Id, l.PlannedSupplyId FROM planning.Pegging p JOIN planning.MaterialTransaction d ON d.Id = p.DemandTransactionId "
           "JOIN planning.CapacityLoad l ON l.PlannedSupplyId = d.PlannedSupplyId AND l.PlanRunId = p.PlanRunId "
           "JOIN planning.MaterialTransaction s ON s.Id = p.SupplyTransactionId "
           "WHERE p.PlanRunId = :r AND s.PlannedSupplyId IS NOT NULL AND EXISTS (SELECT 1 FROM planning.CapacityLoad c WHERE c.PlanRunId = :r AND c.PlannedSupplyId = s.PlannedSupplyId) "
           "ORDER BY l.Id")
    with db_engine.connect() as c:
        found = c.execute(sa.text(sql), {"r": world["run"]}).first()
    if found is None:
        pytest.skip("fikstürde bağlı iki üretim kaydı yok")
    out = post(api, ROWS + "/gantt/related", source="plan-capacity-load", id=found.Id)
    down = [x for x in out["related"] if x["direction"] == "down"]
    assert down and all(x["source"] == "plan-capacity-load" for x in out["related"])
    child = post(api, ROWS + "/gantt/related", source="plan-capacity-load", id=down[0]["id"])
    with db_engine.connect() as c:
        mine = {r[0] for r in c.execute(sa.text("SELECT Id FROM planning.CapacityLoad WHERE PlanRunId = :r AND PlannedSupplyId = :s"),
                                        {"r": world["run"], "s": found.PlannedSupplyId})}
    assert mine & {x["id"] for x in child["related"] if x["direction"] == "up"}                   # alttakinin üstü seçilen kayıt
    assert post(api, ROWS + "/gantt/related", source="plan-resource-group-period", id=1)["related"] == []   # pegging bağı olmayan kaynak


def test_png_download_is_audited(api, world, db_engine):
    out = post(api, ROWS + "/gantt/export-log")
    assert out["file_name"].startswith("gantt-") and out["file_name"].endswith(".png") and "kismi" not in out["file_name"]
    with db_engine.connect() as c:
        row = c.execute(sa.text("SELECT TOP 1 ObjectType, ObjectKey FROM adm.AuditLog WHERE UserId = :u ORDER BY Id DESC"), {"u": world["users"][KEY_USER]}).first()
    assert tuple(row) == ("master-resource-group", out["file_name"])
    # görsel sınırına sığmadı: yalnız sığan kısım iner, dosya adında "kismi" ve izde partial (K-213)
    part = post(api, ROWS + "/gantt/export-log", partial=True)
    assert part["file_name"].endswith("_kismi.png")
    with db_engine.connect() as c:
        value = c.execute(sa.text("SELECT TOP 1 NewValue FROM adm.AuditLog WHERE UserId = :u ORDER BY Id DESC"), {"u": world["users"][KEY_USER]}).scalar()
    assert json.loads(value)["partial"] is True


def test_overtime_plan_and_warning_lists(api, world, db_engine):
    with db_engine.connect() as c:
        n_ot = c.execute(sa.text("SELECT COUNT(*) FROM planning.PlannedOvertime WHERE PlanRunId = :r"), {"r": world["run"]}).scalar()
        n_w = c.execute(sa.text("SELECT COUNT(*) FROM planning.PlanWarning WHERE PlanRunId = :r"), {"r": world["run"]}).scalar()
    ot = post(api, "/api/plan-overtime/query", fields=["ResourceGroupCode", "PeriodStart", "Overtime"])
    assert ot["filtered"] == n_ot
    w = post(api, "/api/plan-warning/query", fields=["WarningCode", "WarningName", "Category", "Message"])
    assert w["filtered"] == n_w and all(r["WarningName"] and r["WarningName"] != r["WarningCode"] for r in w["rows"])
    boxes = post(api, "/api/plan-warning/gantt", row_list="master-resource-group", start_field="PeriodStart", end_field="PeriodEnd", fields=["WarningName"])
    assert all(b["values"]["WarningName"] for b in boxes["boxes"])


def test_legacy_gantt_definition_is_read(api):
    """8.1b biçimi (tek satır başlığı, `date`, eksen düzeyinde `weight`) okunur ve yeni biçime çevrilir."""
    g = product_gantt("isi-haritasi")
    old = {**g, "open": True, "row": {"title": "Code", "sub": "Name"}, "axes": [{**{k: v for k, v in g["axes"][0].items() if k not in ("start", "end", "weights")},
                                                                                 "date": "PeriodStart", "weight": "light"}]}
    view = {"columns": [{"field": "Code"}], "gantt": old}
    r = api.post(ROWS + "/views?scope=gantt", json={"name": "pytest eski", "definition": view})
    assert r.status_code == 201, r.text
    got = r.json()["definition"]["gantt"]
    assert got["row"]["columns"] == [{"field": "Code", "sub": "Name", "width": 15.5}]
    assert got["axes"][0]["start"] == "PeriodStart" and got["axes"][0]["end"] is None and got["axes"][0]["weights"] == {"Utilization": "light"}
    assert api.delete(ROWS + f"/views/{r.json()['id']}?scope=gantt").status_code == 204
