"""Pano (8.4A, K-224, fonksiyon 105; docs/08 "Pano"): parçalar ve ortak filtre alanları (okuma, düzenleme, doğrulama, yetki), parça × ortak filtre
eşlemesi (doğrudan · ilişkili · uygulanmaz), eşlemenin sorguda uygulanması (`via`), sekme silinince parçaların silinmesi. Sentetik v0 ve yerel SQL
Server; testin yazdıkları silinir."""
import pytest
from sqlalchemy import text

from app.api.export import describe
from app.api.permissions import ADMIN, END_USER, KEY_USER, SYSTEM_OWNER

from test_lists_api import api  # noqa: F401
from auth_helpers import auth, delete_users, ensure_user

PREFIX = "pytest.pano."
SCREEN = "03"   # Ana veri: End user da okur


def clean(engine):
    with engine.begin() as c:
        c.execute(text("DELETE FROM adm.DashboardPart"))
        c.execute(text("DELETE FROM adm.DashboardFilter"))
        c.execute(text("DELETE FROM adm.ViewPreset WHERE Name LIKE N'sekme-%'"))
        c.execute(text("DELETE FROM adm.ScreenTab"))
        c.execute(text("DELETE FROM adm.AuditLog WHERE ObjectType IN (N'ScreenTab', N'Dashboard')"))
        delete_users(c, [r[0] for r in c.execute(text("SELECT Id FROM adm.AppUser WHERE UserName LIKE :p"), {"p": PREFIX + "%"})])


@pytest.fixture
def people(db_engine, api):  # noqa: F811
    clean(db_engine)
    with db_engine.begin() as c:
        out = {r: ensure_user(c, PREFIX + r.replace(" ", "-").lower(), r) for r in (SYSTEM_OWNER, ADMIN, KEY_USER, END_USER)}
    yield out
    clean(db_engine)


def _tabs_body(api, owner):  # noqa: F811
    r = api.get(f"/api/screens/{SCREEN}/tabs", headers=auth(owner))
    assert r.status_code == 200, r.text
    return {"screen": [{"key": t["key"], "hidden": False, "removed": False} for t in r.json()["tabs"] if t["origin"] == "Ürün"], "detail": []}


def board(api, owner, roles=(), table=False):  # noqa: F811
    """Ana veri ekranına Pano (ve istenirse Tablo) sekmesi ekler; kimlikleri döner."""
    body = _tabs_body(api, owner)
    body["screen"] += [{"client_key": "p", "type": "Pano", "name": "Özet pano", "roles": list(roles)}]
    if table:
        body["screen"] += [{"client_key": "t", "type": "Tablo", "name": "Siparişler", "list": "transaction-sales-order", "roles": []}]
    r = api.put(f"/api/screens/{SCREEN}/tabs", headers=auth(owner), json=body)
    assert r.status_code == 200, r.text
    return r.json()["created"]


def part(list_name="materials", x=0, y=0, w=6, h=4, kind="Tablo", fields=("Code", "MaterialGroup"), **extra):
    return {"type": kind, "list": list_name, "title": f"{kind} · {list_name}", "x": x, "y": y, "w": w, "h": h,
            "definition": {"columns": [{"field": f} for f in fields], **extra}}


def put(api, user, tab_id, body, status=200):  # noqa: F811
    r = api.put(f"/api/dashboards/{tab_id}", headers=auth(user), json=body)
    assert r.status_code == status, r.text
    return r.json()


def test_owner_and_admin_edit_others_read(api, people, db_engine):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]
    start = api.get(f"/api/dashboards/{tab_id}", headers=auth(owner)).json()
    assert start["tab"] == {"id": tab_id, "name": "Özet pano", "screen": SCREEN} and start["can_edit"] and start["parts"] == [] and start["filters"] == []
    body = {"parts": [part(), part("transaction-sales-order", x=6, fields=("OrderNo", "CustomerCode")),
                      part(kind="Özet kartlar", y=4, w=12, h=2, cards=[{"id": "c1", "title": "Malzeme", "field": "Code", "fn": "count"}])],
            "filters": [{"list": "materials", "field": "MaterialGroup"}]}
    out = put(api, people[ADMIN], tab_id, body)
    assert [(p["type"], p["list"], p["x"], p["y"], p["w"], p["h"]) for p in out["parts"]] == [
        ("Tablo", "materials", 0, 0, 6, 4), ("Tablo", "transaction-sales-order", 6, 0, 6, 4), ("Özet kartlar", "materials", 0, 4, 12, 2)]
    assert out["parts"][0]["readable"] and [c["field"] for c in out["parts"][0]["definition"]["columns"]] == ["Code", "MaterialGroup"]
    assert out["parts"][2]["definition"]["cards"][0]["title"] == "Malzeme"
    f = out["filters"][0]
    assert (f["table"], f["field"], f["list"]) == ("core.Material", "MaterialGroup", "materials") and f["label"] == f["column"]["label"]
    with db_engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM adm.AuditLog WHERE ObjectType = N'Dashboard' AND Action = N'Pano değiştirildi'")).scalar() == 1
    for role in (KEY_USER, END_USER):
        r = api.get(f"/api/dashboards/{tab_id}", headers=auth(people[role]))
        assert r.status_code == 200 and not r.json()["can_edit"] and len(r.json()["parts"]) == 3, r.text
        assert api.put(f"/api/dashboards/{tab_id}", headers=auth(people[role]), json=body).status_code == 403   # fonksiyon 105 yazma
    # End user satış siparişini okuyamaz (fonksiyon 102 yok): parça görünür ama içeriksiz
    end = {p["list"]: p for p in api.get(f"/api/dashboards/{tab_id}", headers=auth(people[END_USER])).json()["parts"]}
    assert end["materials"]["readable"]
    assert api.get("/api/screen-tabs/tables", headers=auth(people[ADMIN])).status_code == 200   # "Pano ekle" Admin'de de
    assert api.get("/api/screen-tabs/tables", headers=auth(people[KEY_USER])).status_code == 403
    tables = {x["name"]: x for g in api.get("/api/screen-tabs/tables", headers=auth(owner)).json() for x in g["lists"]}
    assert tables["master-resource-group"]["gantt"] and not tables["materials"]["gantt"]
    # boş düzen: parçalar ve alanlar silinir
    assert put(api, owner, tab_id, {"parts": [], "filters": []})["parts"] == []


def test_visibility_and_not_found(api, people):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    ids = board(api, owner, roles=[ADMIN], table=True)
    assert api.get(f"/api/dashboards/{ids['p']}", headers=auth(people[ADMIN])).status_code == 200
    assert api.get(f"/api/dashboards/{ids['p']}", headers=auth(people[KEY_USER])).status_code == 404   # rolüne kapalı
    assert api.get(f"/api/dashboards/{ids['t']}", headers=auth(owner)).status_code == 404               # Tablo sekmesi
    assert api.get("/api/dashboards/999999", headers=auth(owner)).status_code == 404
    assert api.post(f"/api/dashboards/{ids['p']}/filter-map", headers=auth(people[KEY_USER]), json={}).status_code == 404


def test_validation(api, people):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]

    def problems(body) -> list[str]:
        return [p["field"] for p in put(api, owner, tab_id, body, 422)["error"]["details"]]

    assert "parts.1.y" in problems({"parts": [part(), part(x=3, y=2)]})                      # üst üste
    assert "parts.0.x" in problems({"parts": [part(w=1)]})                                   # en küçük 2 kolon
    assert "parts.0.x" in problems({"parts": [part(x=8, w=6)]})                              # 12 kolona sığmalı
    assert "parts.0.h" in problems({"parts": [part(h=1)]})                                   # en küçük 2 satır
    assert "parts.0.list" in problems({"parts": [part("users")]})                            # sözlükte olmayan tablo
    assert "parts.0.type" in problems({"parts": [part(kind="Gantt")]})                       # Gantt yalnız satır tablosunda
    assert "parts.0.type" in problems({"parts": [part(kind="Kart")]})
    assert any(f.startswith("parts.0.definition") for f in problems({"parts": [part(fields=("Yok",))]}))
    assert "filters.0.field" in problems({"filters": [{"list": "materials", "field": "Yok"}]})
    assert "filters.1.field" in problems({"filters": [{"list": "materials", "field": "MaterialGroup"}, {"table": "core.Material", "field": "MaterialGroup"}]})
    assert "filters.0.table" in problems({"filters": [{"table": "adm.AppUser", "field": "Role"}]})
    ok = put(api, owner, tab_id, {"parts": [part("master-resource-group", kind="Gantt", fields=("Code",))]})
    assert ok["parts"][0]["type"] == "Gantt"


def test_filter_map_direct_related_and_none(api, people):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]
    lists = ["materials", "transaction-sales-order", "master-customer", "master-location", "plan-planned-supply"]
    r = api.post(f"/api/dashboards/{tab_id}/filter-map", headers=auth(people[END_USER]),
                 json={"parts": [{"key": n, "list": n} for n in lists],
                       "filters": [{"table": "core.Material", "field": "MaterialGroup"}, {"table": "core.SalesOrderLine", "field": "MaterialId/MaterialGroup"}]})
    assert r.status_code == 200, r.text
    got = {p["key"]: p["filters"] for p in r.json()["parts"]}

    def sub(entry, **want):
        return all(entry.get(k) == v for k, v in want.items())
    assert sub(got["materials"][0], status="doğrudan", field="MaterialGroup", text="doğrudan")
    assert sub(got["materials"][1], status="doğrudan", field="MaterialGroup")   # ilişkili alanın vardığı tablo parçanın tablosu
    assert sub(got["transaction-sales-order"][0], status="ilişkili", field="MaterialId/MaterialGroup", text="Satış siparişi → Malzeme")
    assert sub(got["transaction-sales-order"][1], status="doğrudan", field="MaterialId/MaterialGroup")
    assert sub(got["plan-planned-supply"][0], status="ilişkili", field="MaterialId/MaterialGroup")
    customer = got["master-customer"][0]
    assert customer["status"] == "ilişkili" and customer["field"] == "MaterialGroup" and customer["path"]["from"] == "core.Material"
    assert customer["path"]["steps"][-1]["to"] == "core.Customer" and len(customer["path"]["steps"]) <= 3
    # birden çok yol: hepsi okunur yazımıyla seçeneklerde, ilki varsayılan (K-224 demo düzeltmesi)
    assert len(customer["choices"]) > 1 and customer["choices"][0]["path"] == customer["path"]
    assert all(c["text"].startswith("Müşteri → ") and c["text"].endswith("→ Malzeme") for c in customer["choices"])
    assert [e["status"] for e in got["master-location"]] == ["uygulanmaz", "uygulanmaz"] and all(e["reason"] for e in got["master-location"])


def test_cross_filter_selects(api, people):  # noqa: F811
    """Çapraz süzme (K-224 demo düzeltmesi): seçim alanı (liste ve alan; `Id` satırın kendisi) × parça eşlemesi. Listedeki ilişki kodu (CustomerCode)
    ilişkinin tablosunun koduna (core.Customer Code) bağlanır."""
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]
    lists = ["master-customer", "transaction-sales-order", "master-location"]
    r = api.post(f"/api/dashboards/{tab_id}/filter-map", headers=auth(owner),
                 json={"parts": [{"key": n, "list": n} for n in lists], "filters": [],
                       "selects": [{"list": "master-customer", "field": "Id"}, {"list": "transaction-sales-order", "field": "CustomerCode"}]})
    assert r.status_code == 200, r.text
    rows, codes = r.json()["selects"]
    assert rows["parts"]["master-customer"]["status"] == "doğrudan" and rows["parts"]["master-customer"]["field"] == "Id"
    to_orders = rows["parts"]["transaction-sales-order"]
    assert to_orders["status"] == "ilişkili" and to_orders["field"] == "Id"
    assert to_orders["path"] == {"from": "core.Customer", "steps": [{"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}
    assert rows["parts"]["master-location"]["status"] == "uygulanmaz" and rows["parts"]["master-location"]["reason"]
    assert codes["parts"]["transaction-sales-order"]["status"] == "doğrudan"
    assert codes["parts"]["master-customer"] == {"status": "doğrudan", "field": "Code", "text": "doğrudan"}


def test_part_board_is_saved_with_definition(api, people, db_engine):  # noqa: F811
    """Parçanın pano bilgisi (anahtar, filtrelediği parçalar, ortak filtrenin seçilen yolu) görünüm içeriğiyle aynı JSON'da saklanır."""
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]
    path = {"from": "core.Customer", "steps": [{"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}
    body = {"parts": [{**part("master-customer", fields=("Code", "Name")), "board": {"key": "a", "targets": ["b"], "paths": {}}},
                      {**part("transaction-sales-order", x=6, fields=("OrderNo", "CustomerCode")),
                       "board": {"key": "b", "targets": [], "paths": {"core.Customer|Code": {"field": "Code", "path": path}}}}],
            "filters": [{"table": "core.Customer", "field": "Code"}]}
    out = put(api, owner, tab_id, body)
    assert [p["board"] for p in out["parts"]] == [{"key": "a", "targets": ["b"], "paths": {}},
                                                  {"key": "b", "targets": [], "paths": {"core.Customer|Code": {"field": "Code", "path": path}}}]
    assert "board" not in out["parts"][0]["definition"]
    with db_engine.connect() as c:
        raw = c.execute(text("SELECT Definition FROM adm.DashboardPart WHERE TabId = :t ORDER BY X"), {"t": tab_id}).scalars().all()
    assert '"board"' in raw[0] and '"targets": ["b"]' in raw[0]
    # eski parça (pano bilgisi yok): anahtar kimlikten
    put(api, owner, tab_id, {"parts": [part()], "filters": []})
    legacy = api.get(f"/api/dashboards/{tab_id}", headers=auth(owner)).json()["parts"][0]
    assert legacy["board"] == {"key": f"p{legacy['id']}", "targets": [], "paths": {}}

    def problems(b) -> list[str]:
        return [p["field"] for p in put(api, owner, tab_id, b, 422)["error"]["details"]]
    bad = {"parts": [{**part(), "board": {"key": "a", "targets": ["yok"], "paths": {}}}]}
    assert "parts.0.board.targets" in problems(bad)
    dup = {"parts": [{**part(), "board": {"key": "a"}}, {**part(x=6), "board": {"key": "a"}}]}
    assert "parts.1.board.key" in problems(dup)
    wrong = {"parts": [{**part("master-customer", fields=("Code",)), "board": {"key": "a", "paths": {"core.Customer|Code": {"field": "Code", "path": path}}}}]}
    assert "parts.0.board.paths.core.Customer|Code" in problems(wrong)   # yolun son tablosu parçanın tablosu değil


def test_shared_filter_values(api, people, db_engine):  # noqa: F811
    """Ortak filtrenin değer listesi (K-224 demo düzeltmesi; eskiden metin alanında liste filtresi olmadığı için boş geliyordu): alanı taşıyan
    parçaların değerleri (doğrudan ve yol eşlemesi), parçanın kendi filtresiyle; boşsa nedeni."""
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]
    with db_engine.connect() as c:
        customers = c.execute(text("SELECT Code FROM core.Customer WHERE VersionTo IS NULL")).scalars().all()
        ordering = c.execute(text("SELECT DISTINCT cu.Code FROM core.SalesOrderLine s JOIN core.Customer cu ON cu.Id = s.CustomerId AND cu.VersionTo IS NULL "
                                  "WHERE s.VersionTo IS NULL")).scalars().all()
    assert api.post("/api/master-customer/values", headers=auth(owner), json={"field": "Code", "search": "", "filters": []}).status_code == 422   # eski yol

    def values(parts, user=owner, search=""):
        r = api.post(f"/api/dashboards/{tab_id}/values", headers=auth(user), json={"search": search, "parts": parts})
        assert r.status_code == 200, r.text
        return r.json()
    direct = values([{"list": "master-customer", "field": "Code"}])
    assert sorted(v["value"] for v in direct["values"]) == sorted(customers) and "reason" not in direct
    path = {"from": "core.Customer", "steps": [{"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}
    via = values([{"list": "transaction-sales-order", "field": "Code", "path": path}])
    assert sorted(v["value"] for v in via["values"]) == sorted(ordering)
    assert sum(v["count"] for v in via["values"]) > 0
    one = sorted(customers)[0]
    assert [v["value"] for v in values([{"list": "master-customer", "field": "Code"}], search=one)["values"]] == [one]
    # birleşim: sayılar toplanır
    both = values([{"list": "master-customer", "field": "Code"}, {"list": "master-customer", "field": "Code"}])
    assert all(v["count"] == 2 for v in both["values"])
    # boş: neden
    none = values([{"list": "master-customer", "field": "Code", "filters": [{"field": "Code", "op": "equals", "value": "YOK-YOK"}]}])
    assert none["values"] == [] and "satır yok" in none["reason"]
    assert values([])["reason"] == "Alan hiçbir parçaya uygulanmıyor."
    assert values([{"list": "users", "field": "Code"}])["reason"]   # parçanın tablosu seçilemez: değer yok, nedeni yazar


def test_shared_value_filters_every_part_kind(api, db_engine):  # noqa: F811
    """Seçilen değer bütün parça türlerini süzer (K-224 demo düzeltmesi): tablo (query), kart (totals measures), pivot, grafik ve Gantt (satırlar)."""
    with db_engine.connect() as c:
        code, cid = c.execute(text("SELECT TOP 1 cu.Code, cu.Id FROM core.SalesOrderLine s JOIN core.Customer cu ON cu.Id = s.CustomerId AND cu.VersionTo IS NULL "
                                   "WHERE s.VersionTo IS NULL GROUP BY cu.Code, cu.Id ORDER BY COUNT(*) DESC")).one()
        lines = c.execute(text("SELECT COUNT(*) FROM core.SalesOrderLine WHERE VersionTo IS NULL AND CustomerId = :c"), {"c": cid}).scalar_one()
        group = c.execute(text("SELECT TOP 1 Id FROM core.ResourceGroup WHERE VersionTo IS NULL ORDER BY Code")).scalar_one()
    via = [{"field": "Code", "op": "via", "values": [code],
            "path": {"from": "core.Customer", "steps": [{"column": "CustomerId", "dir": "child", "to": "core.SalesOrderLine"}]}}]
    base = "/api/transaction-sales-order"
    q = api.post(f"{base}/query", json={"fields": ["OrderNo"], "filters": via, "limit": 1})
    assert q.status_code == 200 and q.json()["filtered"] == lines, q.text
    t = api.post(f"{base}/totals", json={"fields": ["OrderNo"], "filters": via, "measures": [{"id": "c1", "field": "OrderNo", "fn": "count"}]})
    assert t.status_code == 200 and t.json()["measures"]["c1"] == lines, t.text
    pv = api.post(f"{base}/pivot", json={"limit": 100, "rows": [{"field": "CustomerCode"}], "values": [{"id": "v", "field": "OpenQuantity", "fn": "sum"}],
                                         "filters": via})
    assert pv.status_code == 200, pv.text
    assert {tuple(r["key"])[0] for r in pv.json()["rows"] if r.get("level", 1) == 1} == {code}
    ch = api.post(f"{base}/chart", json={"x": {"field": "CustomerCode"}, "series": [{"id": "s", "field": None, "fn": "count"}], "filters": via})
    assert ch.status_code == 200 and [v["key"] for v in ch.json()["x"]["values"]] == [code], ch.text
    g = api.post("/api/master-resource-group/gantt/rows", json={"fields": ["Code"], "filters": [{"field": "Id", "op": "via", "values": [group]}]})
    assert g.status_code == 200 and [r["Id"] for r in g.json()["rows"]] == [group], g.text


def test_mapped_filters_apply_in_queries(api, db_engine):  # noqa: F811
    with db_engine.connect() as c:
        group = c.execute(text("SELECT TOP 1 m.MaterialGroup FROM core.SalesOrderLine s JOIN core.Material m ON m.Id = s.MaterialId AND m.VersionTo IS NULL "
                               "WHERE s.VersionTo IS NULL AND m.MaterialGroup IS NOT NULL GROUP BY m.MaterialGroup ORDER BY COUNT(*) DESC")).scalar_one()
        orders = c.execute(text("SELECT COUNT(*) FROM core.SalesOrderLine s JOIN core.Material m ON m.Id = s.MaterialId AND m.VersionTo IS NULL "
                                "WHERE s.VersionTo IS NULL AND m.MaterialGroup = :g"), {"g": group}).scalar_one()
        customers = c.execute(text("SELECT COUNT(DISTINCT s.CustomerId) FROM core.SalesOrderLine s JOIN core.Material m ON m.Id = s.MaterialId "
                                   "AND m.VersionTo IS NULL WHERE s.VersionTo IS NULL AND m.MaterialGroup = :g"), {"g": group}).scalar_one()

    def count(list_name, filters):
        r = api.post(f"/api/{list_name}/query", json={"fields": ["Code"] if list_name != "transaction-sales-order" else ["OrderNo"],
                                                       "filters": filters, "limit": 1})
        assert r.status_code == 200, r.text
        return r.json()["filtered"]

    assert count("transaction-sales-order", [{"field": "MaterialId/MaterialGroup", "op": "via", "values": [group]}]) == orders
    path = {"from": "core.Material", "steps": [{"column": "MaterialId", "dir": "child", "to": "core.SalesOrderLine"},
                                               {"column": "CustomerId", "dir": "ref", "to": "core.Customer"}]}
    assert count("master-customer", [{"field": "MaterialGroup", "op": "via", "path": path, "values": [group]}]) == customers
    # başlangıç alanı yolun başındaki tabloda olmalı; değer sınırı ve tipi
    bad = api.post("/api/master-customer/query", json={"filters": [{"field": "Yok", "op": "via", "path": path, "values": [group]}]})
    assert bad.status_code == 422
    nested = api.post("/api/master-customer/query", json={"filters": [{"field": "MaterialGroup", "op": "via", "path": path, "values": [[group]]}]})
    assert nested.status_code == 422


def test_removed_board_tab_deletes_its_parts(api, people, db_engine):  # noqa: F811
    owner = people[SYSTEM_OWNER]
    tab_id = board(api, owner)["p"]
    put(api, owner, tab_id, {"parts": [part()], "filters": [{"list": "materials", "field": "MaterialGroup"}]})
    with db_engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM adm.DashboardPart WHERE TabId = :t"), {"t": tab_id}).scalar() == 1
    r = api.put(f"/api/screens/{SCREEN}/tabs", headers=auth(owner), json=_tabs_body(api, owner))   # Pano sekmesi listede yok: silinir
    assert r.status_code == 200, r.text
    with db_engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM adm.DashboardPart WHERE TabId = :t"), {"t": tab_id}).scalar() == 0
        assert c.execute(text("SELECT COUNT(*) FROM adm.DashboardFilter WHERE TabId = :t"), {"t": tab_id}).scalar() == 0
    assert api.get(f"/api/dashboards/{tab_id}", headers=auth(owner)).status_code == 404


def test_fixed_filter_sentence_uses_dictionary_labels():
    f = {"op": "groups", "groups": [[{"field": "Status", "operator": "=", "value": "Açık"}, {"field": "Qty", "operator": ">", "compare_field": "Min"}],
                                    [{"field": "Note", "operator": "Boş"}]]}
    text_ = describe.describe_filter(f, "", labels={"Status": "Durum", "Qty": "Miktar", "Min": "En az", "Note": "Not"})
    assert text_ == "Sekmenin sabit filtresi: Durum = Açık ve Miktar > En az veya Not Boş"
    assert describe.describe_filter(f, "").startswith("Sekmenin sabit filtresi: Status = Açık")   # etiket yoksa alan adı
