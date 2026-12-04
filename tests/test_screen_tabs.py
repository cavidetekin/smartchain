"""Sekme yönetimi (8.4A, K-223, fonksiyon 104; docs/08 "Sekme yönetimi"): ürün sekmeleri kaydı, sekme API'si (rol süzme, sıra, ad, gizle, kaldır,
ekle, sil, ürün varsayılanına dön, yetki), sabit filtre (koşul grupları), detay yolları (≤ 3 adım) ve `via` bağı. Sentetik v0 ve yerel SQL Server;
testin yazdıkları silinir."""
import json
from pathlib import Path

import pytest
from sqlalchemy import text

from app.api.lists import LISTS, relations
from app.api.lists.master_data import MASTER_TABS, TRANSACTION_TABS
from app.api.lists.request import VIA_MAX_VALUES
from app.api.permissions import ADMIN, END_USER, KEY_USER, SYSTEM_OWNER, Access, allows
from app.api.services import screen_tabs

from test_lists_api import api  # noqa: F401
from auth_helpers import auth, delete_users, ensure_user

PREFIX = "pytest.sekme."
SCREEN = "15"
SCREENS = {"03", "29", "10", "15", "33", "30", "31", "32", "05"}   # K-223, S-9 A
DETAIL_SCREENS = {"10", "15", "33", "30", "31"}                    # S-14 A
BY_NAME = {d.name: d for d in LISTS}
ROOT = Path(__file__).resolve().parents[1]


# --- ürün sekmeleri kaydı (veritabanısız) --------------------------------------------------------------------------------------------------
def test_registry_covers_the_tabbed_screens():
    reg = screen_tabs.registry()
    assert set(reg) == SCREENS
    assert {no for no, s in reg.items() if s.get("detail")} == DETAIL_SCREENS
    for no, s in reg.items():
        for area in ("screen", "detail"):
            keys = [t["key"] for t in s.get(area, [])]
            assert len(keys) == len(set(keys)) and all(t["label"] for t in s.get(area, [])), (no, area)
            assert all(len(k) <= 60 for k in keys)   # ScreenTab.ProductKey
        assert allows(SYSTEM_OWNER, s["function"], Access.READ)
        if s.get("detail"):   # detayın varsayılan üst kaydı: listesi o tabloda
            assert BY_NAME[s["master"]["list"]].table == s["master"]["table"], no
        else:
            assert "master" not in s, no
    # Ana veri ve İşlem verisi sunucudaki sekme sırasıyla aynı (master_data)
    assert [t["key"] for t in reg["03"]["screen"]] == [k for k, _ in MASTER_TABS]
    assert [t["key"] for t in reg["29"]["screen"]] == [k for k, _ in TRANSACTION_TABS]
    catalog = (ROOT / "app/web/src/screens/catalog.ts").read_text(encoding="utf-8")
    for no, s in reg.items():   # ekranın okuma fonksiyonu menüdekiyle aynı (planlama ekranları W: fn 43)
        line = next(x for x in catalog.splitlines() if f'no: "{no}"' in x)
        assert (f"fn: {s['function']}," in line) or ("...W" in line and s["function"] == 43), no


def test_selectable_tables_are_dictionary_tables_with_lists():
    groups = screen_tabs.tables()
    assert [g["group"] for g in groups] == ["Ana veri", "İşlem verisi", "Parametre", "Plan", "Önbellek"]
    names = {x["name"]: g["group"] for g in groups for x in g["lists"]}
    assert names["materials"] == "Ana veri" and names["transaction-sales-order"] == "İşlem verisi"
    assert names["plan-planned-supply"] == "Plan" and names["plan-material-period"] == "Önbellek" and names["capacity-downtime"] == "Parametre"
    assert "users" not in names and "audit-log" not in names   # sözlükte olmayan tablolar seçilemez
    # parametre tablolarından yalnız Kapasite yönetimi'ninkiler (8.4A demo düzeltmesi)
    assert {n for n, g in names.items() if g == "Parametre"} == {d.name for d in LISTS if d.table.startswith("param.") and d.function == 24}
    assert "material-holds" not in names and "supplier-limits" not in names and "scenarios" not in names
    assert {"capacity-work-patterns", "capacity-efficiency", "capacity-overtime-limits", "capacity-factory-calendar"} <= set(names)


def test_paths_are_at_most_three_steps_and_can_be_many():
    found = relations.find_paths("core.SalesOrderLine", "core.Material")
    assert found and all(1 <= len(p) <= 3 for p in found) and len(found) > 1
    assert found[0] == (relations.PathStep("core.SalesOrderLine", "MaterialId", "ref", "core.Material"),)
    assert relations.find_paths("core.Material", "core.Material")[0] == ()   # kaydın kendisi
    supply = relations.find_paths("core.Material", "planning.PlannedSupply")
    for p in supply:
        assert all(s.to.startswith(("core.", "planning.")) for s in p[:-1])   # ara adımlar core ya da planning (8.4A demo düzeltmesi)
        assert not any(s.column == "LocationId" for s in p)
    # Malzeme → Pegging → Malzeme hareketi (tedarik) → Tedarik planı
    assert (relations.PathStep("core.Material", "MaterialId", "child", "planning.Pegging"),
            relations.PathStep("planning.Pegging", "SupplyTransactionId", "ref", "planning.MaterialTransaction"),
            relations.PathStep("planning.MaterialTransaction", "PlannedSupplyId", "ref", "planning.PlannedSupply")) in supply
    assert not any(s.to.startswith(("cache.", "param.")) for p in relations.find_paths("core.Material", "core.Customer") for s in p[:-1])
    assert all(relations.valid_step(s) for p in found for s in p)
    assert ("core.SalesOrderLine", "MaterialId") in relations.children_of("core.Material")   # ters dizin


def test_paths_endpoint_offers_steps_with_labels(api):  # noqa: F811
    r = api.get("/api/materials/paths", params={"to": "transaction-sales-order"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["from"] == "core.Material" and body["to"] == "core.SalesOrderLine"
    first = body["paths"][0]
    assert body["from_title"] == "Malzeme"
    assert first == {"steps": [{"column": "MaterialId", "dir": "child", "to": "core.SalesOrderLine", "label": "Satış siparişi"}], "label": "Malzeme → Satış siparişi"}
    assert all(len(p["steps"]) <= 3 for p in body["paths"])
    assert api.get("/api/materials/paths", params={"to": "materials"}).json()["paths"][0] == {"steps": [], "label": "Kaydın kendisi"}
    # okunur cümle: bir adım aynı iki tabloyu birden çok alanla bağlayabiliyorsa alan parantezde
    bom = [p["label"] for p in api.get("/api/materials/paths", params={"to": "master-bom"}).json()["paths"]]
    assert "Malzeme → Ürün ağacı (Bileşen)" in bom and "Malzeme → Ürün ağacı (Üretilen malzeme)" in bom
    supply = [p["label"] for p in api.get("/api/materials/paths", params={"to": "plan-planned-supply"}).json()["paths"]]
    assert supply[0] == "Malzeme → Tedarik planı"
    assert "Malzeme → Pegging (Malzeme) → Malzeme hareketleri (Tedarik) → Tedarik planı" in supply   # ara adımlar plan tablolarından
    assert api.get("/api/materials/paths", params={"to": "users"}).status_code == 422


# --- veritabanı -----------------------------------------------------------------------------------------------------------------------------
def clean(engine):
    with engine.begin() as c:
        c.execute(text("DELETE FROM adm.ViewPreset WHERE Name LIKE N'sekme-%'"))
        c.execute(text("DELETE FROM adm.DashboardPart"))     # pano sekmesinin parçaları ve ortak filtresi sekmeye bağlı (FK)
        c.execute(text("DELETE FROM adm.DashboardFilter"))
        c.execute(text("DELETE FROM adm.ScreenTab"))
        c.execute(text("DELETE FROM adm.AuditLog WHERE ObjectType = N'ScreenTab'"))
        delete_users(c, [r[0] for r in c.execute(text("SELECT Id FROM adm.AppUser WHERE UserName LIKE :p"), {"p": PREFIX + "%"})])


@pytest.fixture
def people(db_engine, api):  # noqa: F811
    clean(db_engine)
    with db_engine.begin() as c:
        out = {r: ensure_user(c, PREFIX + r.replace(" ", "-").lower(), r) for r in (SYSTEM_OWNER, ADMIN, KEY_USER, END_USER)}
    yield out
    clean(db_engine)


def tabs(api, user, no=SCREEN):  # noqa: F811
    r = api.get(f"/api/screens/{no}/tabs", headers=auth(user))
    assert r.status_code == 200, r.text
    return r.json()


def entry(t: dict) -> dict:
    """GET cevabındaki sekmeden PUT girdisi."""
    if t["origin"] == "Ürün":
        return {"key": t["key"], "name": t["name"], "hidden": t["hidden"], "removed": t["removed"]}
    return {"id": t["id"], "type": t["type"], "name": t["name"], "list": t["list"], "hidden": t["hidden"], "roles": t["roles"],
            "fixed_filter": t["fixed_filter"], **({"detail_path": t["detail_path"]} if t["detail_path"] else {})}


def areas(body: dict) -> dict:
    return {"screen": [entry(t) for t in body["tabs"] if t["area"] == "Ekran"], "detail": [entry(t) for t in body["tabs"] if t["area"] == "Detay"]}


def put(api, user, body, no=SCREEN, status=200):  # noqa: F811
    r = api.put(f"/api/screens/{no}/tabs", headers=auth(user), json=body)
    assert r.status_code == status, r.text
    return r.json()


LATE = [[{"field": "Status", "operator": "=", "value": "Açık"}]]


def test_owner_edits_tabs_and_roles_filter_what_others_see(api, people, db_engine):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    start = tabs(api, owner)
    assert start["can_manage"] and [t["key"] for t in start["tabs"] if t["area"] == "Ekran"] == ["stock", "status", "summary"]
    assert [t["key"] for t in start["tabs"] if t["area"] == "Detay"] == ["chart", "periods", "movements", "supply", "pegging"]
    body = areas(start)
    stock, status, summary = body["screen"]
    status["name"] = "Durum"            # ürün sekmesinin adı (S-11 B)
    summary["hidden"] = True
    body["screen"] = [status, stock, summary,
                      {"client_key": "n1", "type": "Tablo", "name": "Açık siparişler", "list": "transaction-sales-order", "roles": [KEY_USER],
                       "fixed_filter": LATE},
                      {"client_key": "n2", "type": "Pano", "name": "Özet pano", "roles": []}]
    body["detail"][4]["removed"] = True   # Pegging kaldırıldı
    out = put(api, owner, body)
    added = out["created"]["n1"]
    screen = [t for t in out["tabs"] if t["area"] == "Ekran"]
    assert [t["name"] for t in screen] == ["Durum", "Stok haritası", "Özet", "Açık siparişler", "Özet pano"]
    assert screen[0]["product_name"] == "Malzeme durumu" and screen[2]["hidden"] and screen[3]["key"] == f"sekme-{added}"
    assert screen[3]["fixed_filter"] == LATE and screen[3]["roles"] == [KEY_USER] and screen[4]["type"] == "Pano" and screen[4]["list"] is None
    assert [t["removed"] for t in out["tabs"] if t["area"] == "Detay"] == [False, False, False, False, True]
    with db_engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM adm.AuditLog WHERE ObjectType = N'ScreenTab' AND Action = N'Sekmeler değiştirildi'")).scalar() == 1

    key = tabs(api, people[KEY_USER])
    assert not key["can_manage"]
    assert [t["name"] for t in key["tabs"] if t["area"] == "Ekran"] == ["Durum", "Stok haritası", "Açık siparişler", "Özet pano"]
    assert [t["key"] for t in key["tabs"] if t["area"] == "Detay"] == ["chart", "periods", "movements", "supply"]
    # End user plan ekranını okur (43 okuma, K-216; 8.4A demo düzeltmesi): rolü seçilmeyen eklenen sekmeyi görmez, yönetemez
    end = tabs(api, people[END_USER])
    assert not end["can_manage"]
    assert [t["name"] for t in end["tabs"] if t["area"] == "Ekran"] == ["Durum", "Stok haritası", "Özet pano"]
    assert api.put(f"/api/screens/{SCREEN}/tabs", headers=auth(people[END_USER]), json=areas(out)).status_code == 403
    # Ana veri (End user okur): rolü seçilmeyen Tablo sekmesi görünmez, rolsüz Pano herkese
    data = areas(tabs(api, owner, "03"))
    data["screen"] += [{"client_key": "k", "type": "Tablo", "name": "Siparişler", "list": "transaction-sales-order", "roles": [KEY_USER]},
                       {"client_key": "p", "type": "Pano", "name": "Pano", "roles": []}]
    put(api, owner, data, "03")
    assert [t["name"] for t in tabs(api, people[END_USER], "03")["tabs"]][-1:] == ["Pano"]
    assert [t["name"] for t in tabs(api, people[KEY_USER], "03")["tabs"]][-2:] == ["Siparişler", "Pano"]

    # bölüm ürün hâline dönünce ürün satırları silinir; eklenen sekme silinince hazır görünümü de
    body = areas(out)
    body["screen"] = [{"key": k, "hidden": False, "removed": False} for k in ("stock", "status", "summary")]
    with db_engine.begin() as c:
        c.execute(text("INSERT INTO adm.ViewPreset (Name, Scope, Definition, UpdatedAt, UpdatedBy) VALUES (:n, :s, N'{}', SYSUTCDATETIME(), :u)"),
                  {"n": f"sekme-{added}", "s": f"transaction-sales-order#sekme-{added}", "u": owner})
    out = put(api, owner, body)
    assert [t["name"] for t in out["tabs"] if t["area"] == "Ekran"] == ["Stok haritası", "Malzeme durumu", "Özet"]
    with db_engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM adm.ScreenTab WHERE ScreenNo = '15' AND Area = N'Ekran'")).scalar() == 0
        assert c.execute(text("SELECT COUNT(*) FROM adm.ViewPreset WHERE Name LIKE N'sekme-%'")).scalar() == 0
        assert c.execute(text("SELECT COUNT(*) FROM adm.ScreenTab WHERE ScreenNo = '15' AND Area = N'Detay'")).scalar() == 5   # Detay değişik kaldı


def test_reset_restores_product_tabs_and_keeps_added(api, people):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    body = areas(tabs(api, owner, "03"))
    body["screen"][0]["name"] = "Malzemeler"
    body["screen"][1]["removed"] = True
    body["screen"].reverse()
    body["screen"].append({"client_key": "x", "type": "Tablo", "name": "Stok", "list": "transaction-stock", "roles": []})
    put(api, owner, body, "03")
    r = api.post("/api/screens/03/tabs/reset", headers=auth(owner))
    assert r.status_code == 200, r.text
    out = r.json()["tabs"]
    assert [t["name"] for t in out] == ["Malzeme", "Ürün ağacı ve rota", "Kaynak", "Tedarikçi ve müşteri", "Lokasyon ve birim", "Stok"]
    assert not any(t["removed"] or t["hidden"] for t in out) and out[-1]["origin"] == "Eklenen"


def _product_default(body: dict, area: str, no: str) -> dict:
    """Panelin "Ürün varsayılanına dön"ü (taslak): bölümün ürün sekmeleri ürün sırasıyla, eklenenlerin yerinde; ad ve gizleme sıfır."""
    order = [t["key"] for t in screen_tabs.registry()[no][area]]
    items = body[area]
    slots = [i for i, t in enumerate(items) if "key" in t]
    by_key = {t["key"]: t for t in items if "key" in t}
    for i, key in zip(slots, order):
        items[i] = {"key": key, "name": None, "hidden": False, "removed": False}
    del by_key
    return body


def _changed(body: dict, area: str) -> dict:
    """Bölümde ürün sekmelerini değiştirir (ad, sıra, gizle, kaldır) ve bir eklenen sekmeyi ortaya koyar."""
    items = body[area]
    items[0]["name"] = "Yeni ad"
    items[1]["hidden"] = True
    items[2]["removed"] = True
    items.reverse()
    return body


@pytest.mark.parametrize("area", ["screen", "detail"])
def test_product_default_restores_area_and_keeps_added(api, people, db_engine, area):  # noqa: F811
    """24 (8.4A demo): "Ürün varsayılanına dön" panelin bölümünde ürün sekmelerini ilk hâline getirir (ad, sıra, gizleme; kaldırılan geri gelir);
    eklenenler yerinde kalır; öteki bölüm değişmez. Panel bunu Kaydet'te tek PUT'la yazar."""
    owner = people[SYSTEM_OWNER]
    other = "detail" if area == "screen" else "screen"
    body = areas(tabs(api, owner))
    _changed(body, area)
    _changed(body, other)
    added = {"client_key": "a", "type": "Tablo", "name": "Eklenen sekme", "list": "transaction-sales-order", "roles": []}
    if area == "detail":
        added["detail_path"] = {"from": "core.Material", "steps": [{"column": "MaterialId", "dir": "child", "to": "core.SalesOrderLine"}]}
    body[area].insert(1, added)
    out = put(api, owner, body)
    before_other = [(t["key"], t["name"], t["hidden"], t["removed"]) for t in out["tabs"] if t["area"] == ("Ekran" if other == "screen" else "Detay")]
    restored = put(api, owner, _product_default(areas(out), area, SCREEN))
    mine = [t for t in restored["tabs"] if t["area"] == ("Ekran" if area == "screen" else "Detay")]
    products = screen_tabs.registry()[SCREEN][area]
    assert [t["name"] for t in mine if t["origin"] == "Ürün"] == [p["label"] for p in products]
    assert not any(t["hidden"] or t["removed"] for t in mine)
    assert [t["origin"] for t in mine][1] == "Eklenen" and mine[1]["name"] == "Eklenen sekme"   # eklenen yerinde
    assert [(t["key"], t["name"], t["hidden"], t["removed"]) for t in restored["tabs"]
            if t["area"] == ("Ekran" if other == "screen" else "Detay")] == before_other   # öteki bölüm değişmedi
    # eklenen sekme yoksa bölümün ürün satırları silinir
    plain = areas(restored)
    plain[area] = [t for t in plain[area] if "key" in t]
    put(api, owner, plain)
    with db_engine.connect() as c:
        db_area = "Ekran" if area == "screen" else "Detay"
        assert c.execute(text("SELECT COUNT(*) FROM adm.ScreenTab WHERE ScreenNo = :n AND Area = :a"), {"n": SCREEN, "a": db_area}).scalar() == 0
        assert c.execute(text("SELECT COUNT(*) FROM adm.ScreenTab WHERE ScreenNo = :n AND Area <> :a"), {"n": SCREEN, "a": db_area}).scalar() > 0


def test_legacy_detail_path_with_value_match_is_read(api, people, db_engine):  # noqa: F811
    """Değer eşlemeli eski DetailPath (A-52): okunurken bozulmaz; `match` düşer. Yolu olmayan eski sekme yalnız System owner'da görünür ve öteki
    bölüm kaydedilirken engel olmaz."""
    owner = people[SYSTEM_OWNER]
    steps = [{"column": "MaterialId", "dir": "child", "to": "core.SalesOrderLine"}]
    with db_engine.begin() as c:
        for name, path in (("Eski yollu", {"from": "core.Material", "steps": steps, "match": [{"field": "CustomerCode", "parent": "Code"}]}),
                           ("Eski yolsuz", {"from": "core.Material", "steps": None, "match": [{"field": "CustomerCode", "parent": "Code"}]})):
            c.execute(text("INSERT INTO adm.ScreenTab (ScreenNo, Area, Origin, TabType, Name, ListName, SortOrder, IsHidden, IsRemoved, DetailPath, "
                           "CreatedBy, CreatedAt, UpdatedBy, UpdatedAt) VALUES ('15', N'Detay', N'Eklenen', N'Tablo', :n, N'transaction-sales-order', 9, 0, 0, "
                           ":p, :u, SYSUTCDATETIME(), :u, SYSUTCDATETIME())"), {"n": name, "p": json.dumps(path), "u": owner})
    out = tabs(api, owner)
    added = {t["name"]: t["detail_path"] for t in out["tabs"] if t["origin"] == "Eklenen"}
    assert added == {"Eski yollu": {"from": "core.Material", "steps": steps, "label": "Malzeme → Satış siparişi"},
                     "Eski yolsuz": {"from": "core.Material", "steps": None, "label": None}}
    key_user = [t["name"] for t in tabs(api, people[KEY_USER])["tabs"] if t["origin"] == "Eklenen"]
    assert key_user == ["Eski yollu"]   # yolsuz sekme görünmez
    body = areas(out)
    body["screen"][0]["hidden"] = True   # ekran bölümü kaydedilirken eski yolsuz detay sekmesi engel olmaz
    put(api, owner, body)


def test_via_path_through_plan_tables_reads_latest_plan(api, db_engine):  # noqa: F811
    """Ara adımı plan tablosu olan yol (8.4A demo düzeltmesi): ara plan tablosu isteğin senaryosunun en son biten planıyla süzülür."""
    from app.planning import runs
    with db_engine.connect() as c:
        base = c.execute(text("SELECT Id FROM param.ScenarioDefinition WHERE IsBase = 1")).scalar()
    from sqlalchemy.orm import Session
    with Session(db_engine) as s:
        found = runs.latest(s, base)
    if found is None:
        pytest.skip("biten plan yok")
    run = found[0]
    with db_engine.connect() as c:
        mat = c.execute(text("SELECT TOP 1 p.MaterialId FROM planning.Pegging p JOIN planning.MaterialTransaction t ON t.Id = p.SupplyTransactionId "
                             "WHERE p.PlanRunId = :r AND t.PlannedSupplyId IS NOT NULL GROUP BY p.MaterialId ORDER BY COUNT(*) DESC"), {"r": run}).scalar()
        expected = c.execute(text("SELECT COUNT(DISTINCT t.PlannedSupplyId) FROM planning.Pegging p JOIN planning.MaterialTransaction t ON t.Id = p.SupplyTransactionId "
                                  "WHERE p.PlanRunId = :r AND p.MaterialId = :m AND t.PlannedSupplyId IS NOT NULL"), {"r": run, "m": mat}).scalar()
    path = {"from": "core.Material", "steps": [{"column": "MaterialId", "dir": "child", "to": "planning.Pegging"},
                                              {"column": "SupplyTransactionId", "dir": "ref", "to": "planning.MaterialTransaction"},
                                              {"column": "PlannedSupplyId", "dir": "ref", "to": "planning.PlannedSupply"}]}
    r = api.post("/api/plan-planned-supply/query", json={"fields": ["SupplyNo"], "limit": 1, "scenario_id": base,
                                                        "filters": [{"field": "Id", "op": "via", "path": path, "values": [mat]}]})
    assert r.status_code == 200, r.text
    assert r.json()["filtered"] == expected > 0
    # ara plan tablosundan geçip ana tabloya varan yol da planla süzülür: malzemenin pegging'inin kök müşterileri
    to_customer = {"from": "core.Material", "steps": [{"column": "MaterialId", "dir": "child", "to": "planning.Pegging"},
                                                     {"column": "RootCustomerId", "dir": "ref", "to": "core.Customer"}]}
    with db_engine.connect() as c:
        customers = c.execute(text("SELECT COUNT(DISTINCT RootCustomerId) FROM planning.Pegging WHERE PlanRunId = :r AND MaterialId = :m"),
                              {"r": run, "m": mat}).scalar()
    r = api.post("/api/master-customer/query", json={"fields": ["Code"], "limit": 1, "scenario_id": base,
                                                    "filters": [{"field": "Id", "op": "via", "path": to_customer, "values": [mat]}]})
    assert r.status_code == 200 and r.json()["filtered"] == customers, r.text


def test_only_system_owner_manages(api, people):  # noqa: F811
    body = areas(tabs(api, people[SYSTEM_OWNER]))
    for role in (ADMIN, KEY_USER, END_USER):
        user = people[role]
        assert api.put(f"/api/screens/{SCREEN}/tabs", headers=auth(user), json=body).status_code == 403
        assert api.post(f"/api/screens/{SCREEN}/tabs/reset", headers=auth(user)).status_code == 403
        # seçilebilir tablolar Pano düzenlemesinde de gerekir (fonksiyon 105 yazma: Admin ve System owner; K-224)
        assert api.get("/api/screen-tabs/tables", headers=auth(user)).status_code == (200 if role == ADMIN else 403)
    assert api.get("/api/screen-tabs/tables", headers=auth(people[SYSTEM_OWNER])).status_code == 200
    assert api.put("/api/screens/99/tabs", headers=auth(people[SYSTEM_OWNER]), json={}).status_code == 404   # bilinmeyen ekran


def test_validation(api, people):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    base = areas(tabs(api, owner))

    def bad(extra: dict, area: str = "screen") -> list:
        body = json.loads(json.dumps(base))
        body[area].append({"client_key": "b", "roles": [], **extra})
        return [d["field"] for d in put(api, owner, body, status=422)["error"]["details"]]

    assert bad({"type": "Tablo", "list": "users"}) == ["screen.3.list"]                       # sözlükte olmayan tablo (S-10)
    assert bad({"type": "Tablo"}) == ["screen.3.list"]
    assert bad({"type": "Pano", "name": "P", "list": "materials"}) == ["screen.3.list"]
    assert bad({"type": "Tablo", "list": "materials", "fixed_filter": [[{"field": "Yok", "operator": "=", "value": "1"}]]})[0].startswith("screen.3.fixed_filter")
    assert bad({"type": "Tablo", "list": "materials", "fixed_filter": [[{"field": "Code", "operator": "?", "value": "1"}]]})[0].startswith("screen.3.fixed_filter")
    assert bad({"type": "Tablo", "list": "materials", "roles": ["Misafir"]}) == ["screen.3.roles"]
    assert bad({"type": "Tablo", "list": "transaction-sales-order"}, "detail") == ["detail.5.detail_path"]
    path = {"from": "core.Material", "steps": [{"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}
    assert bad({"type": "Tablo", "list": "transaction-sales-order", "detail_path": path}, "detail") == ["detail.5.detail_path.steps"]
    body = json.loads(json.dumps(base))
    body["screen"].pop(0)   # ürün sekmesi eksik
    assert [d["field"] for d in put(api, owner, body, status=422)["error"]["details"]] == ["screen"]
    # yalnız değer eşlemesi (yolsuz) bağ kalktı (A-52); eski istemcinin `match`'i kabul edilir ama saklanmaz
    only_match = {"from": "core.Material", "match": [{"field": "CustomerCode", "parent": "Code"}]}
    assert bad({"type": "Tablo", "list": "transaction-sales-order", "detail_path": only_match}, "detail") == ["detail.5.detail_path"]
    steps = [{"column": "MaterialId", "dir": "child", "to": "core.SalesOrderLine"}]
    body = json.loads(json.dumps(base))
    body["detail"].append({"client_key": "d", "type": "Tablo", "list": "transaction-sales-order", "roles": [],
                           "detail_path": {"from": "core.Material", "steps": steps, "match": [{"field": "CustomerCode", "parent": "Code"}]}})
    out = put(api, owner, body)
    assert [t["detail_path"] for t in out["tabs"] if t["origin"] == "Eklenen"] == [{"from": "core.Material", "steps": steps, "label": "Malzeme → Satış siparişi"}]


def _count(api, list_name, filters, user=None):  # noqa: F811
    r = api.post(f"/api/{list_name}/query", json={"fields": ["OrderNo"], "filters": filters, "limit": 1}, headers=auth(user) if user else None)
    assert r.status_code == 200, r.text
    return r.json()["filtered"]


def test_fixed_filter_groups_and_or(api, db_engine):  # noqa: F811
    with db_engine.connect() as c:
        rows = c.execute(text("SELECT TOP 2 m.Code, COUNT(*) FROM core.SalesOrderLine s JOIN core.Material m ON m.Id = s.MaterialId AND m.VersionTo IS NULL "
                              "WHERE s.VersionTo IS NULL GROUP BY m.Code ORDER BY COUNT(*) DESC")).all()
    (a, na), (b, nb) = rows
    one = lambda code: {"field": "MaterialCode", "operator": "=", "value": code}  # noqa: E731
    groups = lambda g: [{"field": "*", "op": "groups", "groups": g}]  # noqa: E731
    assert _count(api, "transaction-sales-order", groups([[one(a)], [one(b)]])) == na + nb             # gruplar arası VEYA
    assert _count(api, "transaction-sales-order", groups([[one(a), one(b)]])) == 0                     # grup içi VE
    assert _count(api, "transaction-sales-order", groups([[{**one(a.lower()), "operator": "İçerir"}]])) == na   # Türkçe, harf duyarsız
    assert _count(api, "transaction-sales-order", groups([[{"field": "MaterialCode", "operator": "Listede", "value": f"{a}, {b}"}]])) == na + nb
    total = _count(api, "transaction-sales-order", [])
    assert _count(api, "transaction-sales-order", groups([[{**one(a), "operator": "≠"}]])) == total - na
    # kullanıcının filtresi VE ile eklenir
    assert _count(api, "transaction-sales-order", [*groups([[one(a)], [one(b)]]), {"field": "MaterialCode", "op": "in", "values": [a]}]) == na
    bad = api.post("/api/transaction-sales-order/query", json={"filters": groups([[{"field": "Yok", "operator": "=", "value": "x"}]])})
    assert bad.status_code == 422


def test_via_path_values_and_cap(api, db_engine):  # noqa: F811
    with db_engine.connect() as c:
        mats = c.execute(text("SELECT TOP 2 s.MaterialId, COUNT(*) FROM core.SalesOrderLine s WHERE s.VersionTo IS NULL "
                              "GROUP BY s.MaterialId ORDER BY COUNT(*) DESC")).all()
        customer = c.execute(text("SELECT TOP 1 s.CustomerId, COUNT(*), cu.Code FROM core.SalesOrderLine s JOIN core.Customer cu ON cu.Id = s.CustomerId "
                                  "AND cu.VersionTo IS NULL WHERE s.VersionTo IS NULL GROUP BY s.CustomerId, cu.Code ORDER BY COUNT(*) DESC")).one()
        order_ids = [r[0] for r in c.execute(text("SELECT TOP 3 Id FROM core.SalesOrderLine WHERE VersionTo IS NULL AND CustomerId = :c ORDER BY Id"),
                                             {"c": customer[0]})]
    path = {"from": "core.Material", "steps": [{"column": "MaterialId", "dir": "child", "to": "core.SalesOrderLine"}]}
    via = lambda ids, p=path: [{"field": "Id", "op": "via", "path": p, "values": ids}]  # noqa: E731
    assert _count(api, "transaction-sales-order", via([mats[0][0]])) == mats[0][1]
    assert _count(api, "transaction-sales-order", via([mats[0][0], mats[1][0]])) == mats[0][1] + mats[1][1]   # çok kayıt: içinde
    # iki adım: sipariş → müşteri → müşterinin siparişleri; ref son adım: siparişlerin müşterisi
    two = {"from": "core.SalesOrderLine", "steps": [{"column": "CustomerId", "dir": "ref", "to": "core.Customer"},
                                                   {"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}
    assert _count(api, "transaction-sales-order", via(order_ids[:1], two)) == customer[1]
    ref = {"from": "core.SalesOrderLine", "steps": [{"column": "CustomerId", "dir": "ref", "to": "core.Customer"}]}
    r = api.post("/api/master-customer/query", json={"fields": ["Code"], "filters": via(order_ids, ref), "limit": 10})
    assert r.status_code == 200 and [x["Code"] for x in r.json()["rows"]] == [customer[2]], r.text
    # üst kayıttan değer: alanın değeri değerlerden biri (tipten bağımsız içinde)
    assert _count(api, "transaction-sales-order", [{"field": "CustomerCode", "op": "via", "values": [customer[2]]}]) == customer[1]
    # üst kaydın kendisi (kimlik kolon olmasa da)
    assert _count(api, "transaction-sales-order", [{"field": "Id", "op": "via", "values": order_ids}]) == len(order_ids)
    # geçersiz yol ve 500 sınırı
    wrong = {"from": "core.Material", "steps": [{"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}
    assert api.post("/api/transaction-sales-order/query", json={"filters": via([1], wrong)}).status_code == 422
    many = list(range(1, VIA_MAX_VALUES + 2))
    assert api.post("/api/transaction-sales-order/query", json={"filters": via(many)}).status_code == 422
    assert _count(api, "transaction-sales-order", via(many[:VIA_MAX_VALUES])) >= 0


def test_added_tab_has_its_own_view_scope_and_preset(api, people):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    body = areas(tabs(api, owner))
    body["screen"].append({"client_key": "v", "type": "Tablo", "name": "Siparişler", "list": "transaction-sales-order", "roles": []})
    tab_id = put(api, owner, body)["created"]["v"]
    scope = f"sekme-{tab_id}"
    r = api.get(f"/api/transaction-sales-order/views?scope={scope}", headers=auth(owner))
    assert r.status_code == 200, r.text
    presets = r.json()["presets"]
    assert [(p["name"], p["title"], p["edited"]) for p in presets] == [(scope, "Standart", False)]
    assert presets[0]["definition"]["columns"]
    assert api.get(f"/api/materials/views?scope={scope}", headers=auth(owner)).status_code == 422   # başka liste
    assert api.get("/api/transaction-sales-order/views?scope=sekme-999999", headers=auth(owner)).status_code == 422
    saved = api.put(f"/api/transaction-sales-order/views/presets/{scope}?scope={scope}", headers=auth(owner),
                    json={"definition": {**presets[0]["definition"], "columns": [{"field": "OrderNo", "width": None}]}})
    assert saved.status_code == 200 and saved.json()["edited"], saved.text
    assert api.put(f"/api/transaction-sales-order/views/presets/{scope}?scope={scope}", headers=auth(people[ADMIN]),
                   json={"definition": presets[0]["definition"]}).status_code == 403
    body["screen"] = [x for x in body["screen"] if x.get("client_key") != "v"]
    put(api, owner, body)
    assert api.get(f"/api/transaction-sales-order/views?scope={scope}", headers=auth(owner)).status_code == 422

