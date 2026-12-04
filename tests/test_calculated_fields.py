"""Veri sözlüğü kapsamı ve hesaplanan alan (8.4A, K-221; docs/08 "Hesaplanan alan"): sözlük (cache, sistem alanı, liste satırları, liste kolonunda
etiket), hesaplanan alanın API'si (yetki, denetim, önizleme, döngü, etiket) ve listede tablo, filtre, sıralama, gruplama, toplam, pivot, grafik,
koşullu biçim ve Excel'de çalışması. Sentetik v0 ve yerel SQL Server; testin yazdıkları silinir."""
import io
from collections import defaultdict

import pytest
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.lists import LISTS
from app.api.permissions import ADMIN, END_USER, KEY_USER, SYSTEM_OWNER
from app.api.services import field_definitions, lists as list_service
from db import dictionary
from db.models import metadata

from test_lists_api import all_rows, api  # noqa: F401
from auth_helpers import auth, delete_users, ensure_user

pytestmark = pytest.mark.db

PREFIX = "pytest.hesap."
BASE = "/api/calculated-fields"
BY_NAME = {d.name: d for d in LISTS}


def clean(engine):
    with engine.begin() as c:
        names = [r[0] for r in c.execute(text("SELECT FieldName FROM adm.CalculatedField WHERE Label LIKE N'pytest%'"))]
        for n in names:
            c.execute(text("DELETE FROM adm.FieldDefinition WHERE FieldName = :n"), {"n": n})
        c.execute(text("DELETE FROM adm.CalculatedField WHERE Label LIKE N'pytest%'"))
        c.execute(text("DELETE FROM adm.AuditLog WHERE ObjectType = N'CalculatedField'"))
        c.execute(text("UPDATE adm.FieldDefinition SET Label = NULL WHERE Label LIKE N'pytest%'"))
        delete_users(c, [r[0] for r in c.execute(text("SELECT Id FROM adm.AppUser WHERE UserName LIKE :p"), {"p": PREFIX + "%"})])


@pytest.fixture
def people(db_engine, api):  # noqa: F811
    clean(db_engine)
    with db_engine.begin() as c:
        out = {r: ensure_user(c, PREFIX + r.replace(" ", "-").lower(), r) for r in (SYSTEM_OWNER, ADMIN, KEY_USER, END_USER)}
    yield out
    clean(db_engine)


def create(api, user, status=201, **body):  # noqa: F811
    r = api.post(BASE, headers=auth(user), json={"table": "Material", "result_kind": "Sayı", **body})
    assert r.status_code == status, r.text
    return r.json()


def cols(api, url="/api/materials", user=None):  # noqa: F811
    return {c["field"]: c for c in api.get(f"{url}/columns", headers=auth(user) if user else None).json()["columns"]}


# --- veri sözlüğü (K-221) ---------------------------------------------------------------------------------------------------------------

def test_dictionary_covers_cache_system_fields_and_list_columns(db_engine):
    """Önbellek tablosu (durum tabloları hariç), sistem alanı (teknik kolonlar hariç) ve plan / önbellek listelerinin kolonları (liste adıyla)."""
    rows = {(r["TableName"], r["FieldName"]): r for r in dictionary.fields(metadata)}
    assert rows[("MaterialPeriod", "Demand")]["FieldClass"] == "Önbellek" and rows[("MaterialPeriod", "Demand")]["FieldKind"] == "Sistem"
    assert rows[("MaterialPeriod", "Demand")]["StandardLabel"] == "Talep"
    assert not [k for k in rows if k[0] in ("PeriodCacheState", "PlanCacheState")]
    assert rows[("Material", "UpdatedAt")]["FieldKind"] == "Sistem" and rows[("Material", "Name")]["FieldKind"] == "Veri"
    assert not [k for k in rows if dictionary.is_technical(k[1]) and rows[k]["FieldKind"] == "Sistem"]
    listed = {(r["TableName"], r["FieldName"]): r for r in field_definitions.list_rows()}
    status = listed[("plan-planned-demand", "Status")]
    assert (status["FieldClass"], status["FieldKind"], status["StandardLabel"]) == ("Plan", "Sistem", "Durum")
    assert listed[("plan-material-period", "Period")]["FieldClass"] == "Önbellek"
    assert ("plan-planned-demand", "DemandQuantity") not in listed          # tablonun kolonu: tablo satırında
    assert not [k for k in listed if k[0] in ("materials", "master-bom")]    # yalnız plan ve önbellek listeleri
    with db_engine.connect() as c:
        try:
            dictionary.sync(c, metadata, field_definitions.list_rows())   # test veritabanı API başlangıcını görmez
            c.execute(text("DELETE FROM adm.FieldDefinition WHERE TableName IN (N'MaterialPeriod', N'plan-planned-demand') "
                           "OR (TableName = N'Material' AND FieldName = N'UpdatedAt')"))
            c.execute(text("UPDATE adm.FieldDefinition SET FieldKind = N'Veri' WHERE TableName = N'Location' AND FieldName = N'IsSynthetic'"))
            found = dictionary.sync(c, metadata, field_definitions.list_rows())
            got = {(t, f): (k, cls) for t, f, k, cls in c.execute(text(
                "SELECT TableName, FieldName, FieldKind, FieldClass FROM adm.FieldDefinition WHERE TableName IN (N'MaterialPeriod', N'plan-planned-demand') "
                "OR (TableName IN (N'Material', N'Location') AND FieldName IN (N'UpdatedAt', N'IsSynthetic'))"))}
            assert found["added"] >= 3 and found["updated"] >= 1
            assert got[("MaterialPeriod", "ClosingStock")] == ("Sistem", "Önbellek")
            assert got[("plan-planned-demand", "Status")] == ("Sistem", "Plan")
            assert got[("Material", "UpdatedAt")] == ("Sistem", "Ana veri") and got[("Location", "IsSynthetic")][0] == "Sistem"
            assert dictionary.sync(c, metadata, field_definitions.list_rows()) == {"added": 0, "updated": 0}   # tekrar güvenli
        finally:
            c.rollback()


def test_label_override_applies_to_list_and_cache_columns(db_engine):
    """Liste adıyla satırın etiketi o listede; önbellek tablosunun etiketi dönem tablosunda; liste satırı tablo satırından önce gelir."""
    with db_engine.connect() as conn:
        trans = conn.begin()
        session = Session(bind=conn)
        try:
            dictionary.sync(conn, metadata, field_definitions.list_rows())
            conn.execute(text("UPDATE adm.FieldDefinition SET Label = N'pytest Durum' WHERE TableName = N'plan-planned-demand' AND FieldName = N'Status'"))
            conn.execute(text("UPDATE adm.FieldDefinition SET Label = N'pytest Talep' WHERE TableName = N'MaterialPeriod' AND FieldName = N'Demand'"))
            conn.execute(text("UPDATE adm.FieldDefinition SET Label = N'pytest Ad (tablo)' WHERE TableName = N'Material' AND FieldName = N'MaterialName'"))
            conn.execute(text("UPDATE adm.FieldDefinition SET Label = N'pytest Ad (liste)' WHERE TableName = N'plan-material-summary' AND FieldName = N'MaterialName'"))
            demand = {c["field"]: c for c in list_service.columns(session, BY_NAME["plan-planned-demand"])["columns"]}
            period = {c["field"]: c for c in list_service.columns(session, BY_NAME["plan-material-period"])["columns"]}
            summary = {c["field"]: c for c in list_service.columns(session, BY_NAME["plan-material-summary"])["columns"]}
            fulfillment = {c["field"]: c for c in list_service.columns(session, BY_NAME["plan-demand-fulfillment"])["columns"]}
            assert demand["Status"]["label"] == "pytest Durum" and fulfillment["Status"]["label"] == "Durum"   # yalnız o listede
            assert period["Demand"]["label"] == "pytest Talep"
            assert summary["MaterialName"]["label"] == "pytest Ad (liste)"
            labels = list_service.list_labels(session, BY_NAME["plan-planned-demand"])
            assert labels["Status"] == "pytest Durum"
        finally:
            session.close()
            trans.rollback()


def test_owner_relabels_a_list_column_through_the_api(api, people, db_engine):  # noqa: F811
    with db_engine.begin() as c:
        dictionary.sync(c, metadata, field_definitions.list_rows())
    owner = auth(people[SYSTEM_OWNER])
    r = api.put("/api/field-definitions/plan-planned-demand/Status/label", headers=owner, json={"label": "pytest Sipariş durumu"})
    assert r.status_code == 200, r.text
    assert r.json()["field_kind"] == "Sistem"
    assert cols(api, "/api/plan-planned-demand", people[SYSTEM_OWNER])["Status"]["label"] == "pytest Sipariş durumu"
    kinds = api.post("/api/field-definitions/query", headers=owner, json={"fields": ["TableName", "FieldName", "FieldKind"],
                     "filters": [{"field": "TableName", "op": "in", "values": ["plan-planned-demand"]}]}).json()["rows"]
    assert kinds and {r["FieldKind"] for r in kinds} == {"Sistem"}


# --- yetki ---------------------------------------------------------------------------------------------------------------------------

def test_key_and_end_users_read_but_cannot_write(api, people):  # noqa: F811
    for role in (KEY_USER, END_USER):
        assert api.get(BASE, headers=auth(people[role])).status_code == 200
        assert api.get(BASE + "/targets", headers=auth(people[role])).status_code == 200
        body = {"table": "Material", "label": "pytest x", "formula": "[SafetyStock] * 2", "result_kind": "Sayı"}
        assert api.post(BASE, headers=auth(people[role]), json=body).status_code == 403
        assert api.post(BASE + "/check", headers=auth(people[role]), json={"table": "Material", "formula": "1"}).status_code == 403
    made = create(api, people[ADMIN], label="pytest Admin alanı", formula="[SafetyStock] * 2")
    assert api.put(f"{BASE}/{made['id']}", headers=auth(people[KEY_USER]), json={"table": "Material", "label": "pytest y", "formula": "1"}).status_code == 403
    assert api.delete(f"{BASE}/{made['id']}", headers=auth(people[END_USER])).status_code == 403
    assert api.delete(f"{BASE}/{made['id']}", headers=auth(people[SYSTEM_OWNER])).status_code == 204


# --- denetim, kayıt, döngü ---------------------------------------------------------------------------------------------------------------

def test_field_name_has_at_least_two_digits():
    """K-221 demo düzeltmesi: kod adı Calculated_01, Calculated_02 … (99'dan sonra Calculated_100); kimlikten verilir."""
    from app.api.lists import calculated as calc
    from app.api.repositories.calculated_fields import field_name
    assert [field_name(i) for i in (1, 2, 9, 10, 99, 100, 1234)] == [
        "Calculated_01", "Calculated_02", "Calculated_09", "Calculated_10", "Calculated_99", "Calculated_100", "Calculated_1234"]
    assert calc.is_calculated("Calculated_01") and not calc.is_calculated("Calc_1") and not calc.is_calculated("SafetyStock")


def test_check_reports_kind_references_and_errors_without_preview(api, people):  # noqa: F811
    """Denetim ayrıştırma, tür ve döngüyü bildirir; önizleme satırı yok (K-221 demo düzeltmesi: penceredeki önizleme tablosu kalktı)."""
    admin = auth(people[ADMIN])
    r = api.post(BASE + "/check", headers=admin, json={"table": "Material", "formula": "Eğer([güvenlik stoğu] > 0; [Güvenlik stoğu] * 2; boş)"})
    body = r.json()
    assert r.status_code == 200 and body["ok"], body
    assert body["result_kind"] == "Sayı" and body["formula"] == "Eğer([Güvenlik stoğu] > 0; [Güvenlik stoğu] * 2; boş)"
    assert body["references"] == [{"field": "SafetyStock", "label": "Güvenlik stoğu"}] and "preview" not in body
    bad = api.post(BASE + "/check", headers=admin, json={"table": "Material", "formula": "[Güvenlik stoğu] * [Yok]"}).json()
    assert not bad["ok"] and bad["error"] == {"message": "Bilinmeyen alan [Yok]", "position": 20} and "preview" not in bad
    assert api.post(BASE + "/check", headers=admin, json={"table": "Yok", "formula": "1"}).status_code == 422


def test_create_update_labels_cycle_and_delete(api, people, db_engine):  # noqa: F811
    admin = auth(people[ADMIN])
    a = create(api, people[ADMIN], label="pytest İki kat", formula="[Güvenlik stoğu] × 2", default_aggregate="Toplam", decimals=1)
    assert a["field"] == f"Calculated_{a['id']:02d}" and a["formula"] == "[Güvenlik stoğu] × 2"
    with db_engine.connect() as c:
        stored = c.execute(text("SELECT Formula FROM adm.CalculatedField WHERE Id = :i"), {"i": a["id"]}).scalar()
        fd = c.execute(text("SELECT FieldKind, FieldClass, StandardLabel FROM adm.FieldDefinition WHERE TableName = N'Material' AND FieldName = :f"),
                       {"f": a["field"]}).one()
        actions = [r[0] for r in c.execute(text("SELECT Action FROM adm.AuditLog WHERE ObjectType = N'CalculatedField'"))]
    assert stored == "[SafetyStock] × 2" and tuple(fd) == ("Hesaplanan", "Ana veri", "pytest İki kat") and actions == ["Hesaplanan alan ekleme"]
    b = create(api, people[ADMIN], label="pytest Dört kat", formula="[pytest İki kat] * 2")
    assert b["formula"] == "[pytest İki kat] * 2"
    # döngü: A, B'yi kullanırsa A → B → A
    r = api.put(f"{BASE}/{a['id']}", headers=admin, json={"table": "Material", "label": "pytest İki kat", "formula": "[pytest Dört kat] / 2",
                                                         "result_kind": "Sayı"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "formula_cycle"
    assert r.json()["error"]["message"] == "Döngü: pytest İki kat → pytest Dört kat → pytest İki kat"
    looped = api.post(BASE + "/check", headers=admin, json={"table": "Material", "formula": "[pytest Dört kat] / 2", "id": a["id"]}).json()
    assert not looped["ok"] and looped["error"] == {"message": "Döngü: pytest İki kat → pytest Dört kat → pytest İki kat", "position": None}
    # etiket tekil, sonuç türü uyuşmalı, hatalı formül konumlu
    assert create(api, people[ADMIN], 409, label="Güvenlik stoğu", formula="1")["error"]["code"] == "label_taken"
    wrong = create(api, people[ADMIN], 422, label="pytest Metin", formula="\"a\"", result_kind="Sayı")
    assert wrong["error"]["details"][0]["field"] == "result_kind"
    invalid = create(api, people[ADMIN], 422, label="pytest Bozuk", formula="[Güvenlik stoğu] +")
    assert invalid["error"]["code"] == "formula_invalid" and invalid["error"]["details"][0]["position"] == 19
    wavg = create(api, people[ADMIN], 422, label="pytest Ağırlıklı", formula="[Güvenlik stoğu]", default_aggregate="Ağırlıklı ortalama")
    assert wavg["error"]["details"][0]["field"] == "weight_field"
    # silme: kullanılan alan silinmez
    assert api.delete(f"{BASE}/{a['id']}", headers=admin).status_code == 409
    assert api.delete(f"{BASE}/{b['id']}", headers=admin).status_code == 204
    assert api.delete(f"{BASE}/{a['id']}", headers=admin).status_code == 204
    with db_engine.connect() as c:
        assert not c.execute(text("SELECT COUNT(*) FROM adm.FieldDefinition WHERE FieldName IN (:a, :b)"), {"a": a["field"], "b": b["field"]}).scalar()


# --- listede: tablo, filtre, sıralama, gruplama, toplam, pivot, grafik, koşullu biçim, Excel ------------------------------------------------

def test_calculated_field_everywhere_in_the_list(api, people):  # noqa: F811
    user = people[KEY_USER]
    h = auth(user)
    calc = create(api, people[ADMIN], label="pytest Stok ×2", formula="[Güvenlik stoğu] * 2", default_aggregate="Toplam", decimals=1,
                  description="pytest açıklama")
    f = calc["field"]
    col = cols(api, user=user)[f]
    assert (col["label"], col["type"], col["decimals"], col["aggregate"], col["calculated"], col["note"], col["default_visible"]) == \
        ("pytest Stok ×2", "number", 1, "sum", True, "pytest açıklama", False)
    assert col["formula"] == "[Güvenlik stoğu] * 2"
    rows = all_rows(api, fields=["Code", "SafetyStock", "MaterialLevel", f])
    assert rows and all(r[f] == (pytest.approx(r["SafetyStock"] * 2) if r["SafetyStock"] is not None else None) for r in rows)
    # filtre ve sıralama
    hit = all_rows(api, fields=["Code", f], filters=[{"field": f, "op": "gt", "value": 40}])
    assert sorted(r["Code"] for r in hit) == sorted(r["Code"] for r in rows if r["SafetyStock"] is not None and r["SafetyStock"] * 2 > 40)
    top = api.post("/api/materials/query", json={"fields": ["Code", f], "sort": [{"field": f, "dir": "desc"}], "limit": 5}).json()["rows"]
    best = max(r[f] for r in rows if r[f] is not None)
    assert top[0][f] == pytest.approx(best)
    # gruplama ve toplam (varsayılan ara toplam alanın tanımından)
    values = defaultdict(list)
    for r in rows:
        values[r["MaterialLevel"]] += [r[f]] if r[f] is not None else []
    by_level = {k: (sum(v) if v else None) for k, v in values.items()}
    for r in rows:
        by_level.setdefault(r["MaterialLevel"], None)
    t = api.post("/api/materials/groups", json={"group_by": ["MaterialLevel"], "fields": ["Code", f]}).json()
    assert {g["key"][0]: g["aggregates"][f] for g in t["groups"]} == pytest.approx(dict(by_level))
    total = api.post("/api/materials/totals", json={"fields": ["Code", f]}).json()
    assert total["aggregates"][f] == pytest.approx(sum(v for v in by_level.values() if v is not None)) and total["aggregate_specs"][f]["fn"] == "sum"
    # pivot
    p = api.post("/api/materials/pivot", json={"limit": 100, "rows": [{"field": "MaterialLevel"}], "values": [{"id": "v", "field": f, "fn": "sum"}],
                                               "totals": {"rows": True, "columns": True, "subtotals": True}})
    assert p.status_code == 200, p.text
    cells = {tuple(r["key"]): r["cells"][0][0] for r in p.json()["rows"] if r["level"] == 1}
    assert {k[0]: (v["v"] if isinstance(v, dict) else v) for k, v in cells.items()} == pytest.approx(dict(by_level))
    # grafik
    ch = api.post("/api/materials/chart", json={"x": {"field": "MaterialLevel"}, "series": [{"id": "s", "field": f, "fn": "sum"}]})
    assert ch.status_code == 200, ch.text
    keys = [v["key"] for v in ch.json()["x"]["values"]]
    assert dict(zip(keys, ch.json()["series"][0]["data"][0])) == pytest.approx({k: v or 0 for k, v in by_level.items()})  # grafikte boş grup 0
    # koşullu biçim: koşul hesaplanan alanda
    ruled = all_rows(api, fields=["Code", f], rules=[{"field": "Code", "condition_field": f, "condition": {"op": "gt", "value": 40}}])
    assert sorted(r["Code"] for r in ruled if 0 in r["_rules"]) == sorted(r["Code"] for r in hit)
    # Excel
    x = api.post("/api/materials/export", headers=h, json={"fields": ["Code", f], "sort": [{"field": "Code", "dir": "asc"}]})
    assert x.status_code == 200, x.text[:300]
    sheet = [list(r) for r in load_workbook(io.BytesIO(x.content))["Veri"].iter_rows(values_only=True)]
    assert sheet[0] == ["Malzeme kodu", "pytest Stok ×2"]
    by_code = {r["Code"]: r[f] for r in rows}
    assert all((v is None and by_code[c] is None) or v == pytest.approx(by_code[c]) for c, v in sheet[1:])
    # görünüm kaydı hesaplanan alanı tanır
    v = api.post("/api/materials/views", headers=h, json={"name": "pytest hesap", "definition": {"columns": [{"field": "Code"}, {"field": f}]}})
    assert v.status_code in (200, 201), v.text
    api.delete(f"/api/materials/views/{v.json()['id']}", headers=h)


def test_related_field_and_list_bound_field(api, people):  # noqa: F811
    """İlişkili alan formülde (kaynağa birleştirilir); liste adına bağlı alan yalnız o listede görünür."""
    member = "/api/master-resource-group-member"
    rel = create(api, people[ADMIN], table="ResourceGroupMember", label="pytest Kritik grup", formula="Eğer([ResourceGroupId/IsCritical]; 1; 0)")
    r = api.post(f"{member}/query", json={"fields": ["ResourceCode", "ResourceGroupId/IsCritical", rel["field"]], "limit": 100})
    assert r.status_code == 200, r.text
    got = r.json()["rows"]
    assert got and all(r[rel["field"]] == (1.0 if r["ResourceGroupId/IsCritical"] else 0.0) for r in got)
    listed = create(api, people[ADMIN], table="plan-planned-demand", label="pytest Liste alanı", formula="[Status] = \"Geciken\"", result_kind="Evet/Hayır")
    assert listed["field"] in cols(api, "/api/plan-planned-demand", people[ADMIN])
    assert listed["field"] not in cols(api, "/api/plan-demand-fulfillment", people[ADMIN])
    assert rel["field"] not in cols(api, "/api/materials", people[ADMIN])
