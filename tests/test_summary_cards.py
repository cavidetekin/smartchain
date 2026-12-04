"""Özet kartları (8.4A, K-222; docs/08 "Toplam satırı", "Görünümler"): `POST /<liste>/totals` `measures` (her yöntem, ağırlık, filtre, grafik
seçimi, hesaplanan alan, birim kuralı, doğrulama), görünümde `cards` (doğrulama, temizleme) ve kartların yalnız şirket görünümünde değişmesi
(S-8 A). Sentetik v0 ve yerel SQL Server; testin yazdıkları silinir."""
import io
import json

import pytest
from openpyxl import load_workbook
from sqlalchemy import text

from app.api.permissions import ADMIN, END_USER, KEY_USER, SYSTEM_OWNER

from test_lists_api import api  # noqa: F401  (fikstür)
from auth_helpers import auth, delete_users, ensure_user

pytestmark = pytest.mark.db

PREFIX = "pytest.kart."
LEVEL = [{"field": "MaterialLevel", "op": "in", "values": ["Yarı mamul"]}]
WHERE = "VersionTo IS NULL AND MaterialLevel = N'Yarı mamul'"


def totals(api, user=None, status=200, **body):  # noqa: F811
    r = api.post("/api/materials/totals", headers=auth(user) if user else None, json={"fields": [], "aggregates": {}, **body})
    assert r.status_code == status, r.text
    return r.json()


def card(id="c1", field="SafetyStock", fn="sum", **extra):
    return {"id": id, "title": extra.pop("title", "pytest kart"), "field": field, "fn": fn, **extra}


def definition(cards, **extra):
    return {"columns": [{"field": "Code"}, {"field": "SafetyStock"}], "cards": cards, **extra}


def clean(engine):
    with engine.begin() as c:
        c.execute(text("DELETE d FROM adm.TableViewDefault d JOIN adm.TableView v ON v.Id = d.ViewId WHERE v.Name LIKE N'pytest kart%'"))
        c.execute(text("DELETE FROM adm.TableView WHERE Name LIKE N'pytest kart%'"))
        c.execute(text("DELETE FROM adm.TableViewStandard WHERE ListName = N'materials'"))
        names = [r[0] for r in c.execute(text("SELECT FieldName FROM adm.CalculatedField WHERE Label LIKE N'pytest kart%'"))]
        for n in names:
            c.execute(text("DELETE FROM adm.FieldDefinition WHERE FieldName = :n"), {"n": n})
        c.execute(text("DELETE FROM adm.CalculatedField WHERE Label LIKE N'pytest kart%'"))
        delete_users(c, [r[0] for r in c.execute(text("SELECT Id FROM adm.AppUser WHERE UserName LIKE :p"), {"p": PREFIX + "%"})])


@pytest.fixture
def people(db_engine, api):  # noqa: F811
    clean(db_engine)
    with db_engine.begin() as c:
        out = {r: ensure_user(c, PREFIX + r.replace(" ", "-").lower(), r) for r in (SYSTEM_OWNER, ADMIN, KEY_USER, END_USER)}
    yield out
    clean(db_engine)


def create_view(api, user, name, cards, shared=False, status=201):  # noqa: F811
    r = api.post("/api/materials/views", headers=auth(user), json={"name": name, "is_shared": shared, "definition": definition(cards)})
    assert r.status_code == status, r.text
    return r.json()


# --- değerler: POST /totals measures ------------------------------------------------------------------------------------------------------

def test_each_method_matches_database(api, db_engine):  # noqa: F811
    """Her yöntem doğrudan SQL'le karşılaştırılır; aynı alan birden çok yöntemle; toplam satırının değerleri aynı istekte değişmez."""
    try:
        with db_engine.begin() as conn:
            conn.execute(text(f"UPDATE core.Material SET MaxStock = Id % 5 + 1 WHERE {WHERE} AND Id % 2 = 0"))
            row = conn.execute(text(f"""SELECT SUM(StockCoverageDays), AVG(StockCoverageDays), MIN(StockCoverageDays), MAX(StockCoverageDays),
                COUNT(StockCoverageDays), SUM(StockCoverageDays * MaxStock) / SUM(CASE WHEN StockCoverageDays IS NOT NULL THEN MaxStock END),
                COUNT(Name), COUNT(*) FROM core.Material WHERE {WHERE}""")).one()
        measures = [{"id": fn, "field": "StockCoverageDays", "fn": fn} for fn in ("sum", "avg", "min", "max", "count")]
        measures += [{"id": "wavg", "field": "StockCoverageDays", "fn": "wavg", "weight": "MaxStock"}]
        t = totals(api, filters=LEVEL, measures=measures, fields=["Code", "StockCoverageDays"], aggregates={"StockCoverageDays": {"fn": "max"}})
        expected = dict(zip(["sum", "avg", "min", "max", "count", "wavg"], row[:6]))
        assert t["measures"] == pytest.approx({k: float(v) for k, v in expected.items()})
        assert totals(api, filters=LEVEL, measures=[{"id": "names", "field": "Name", "fn": "count"}])["measures"]["names"] == row[6]   # metinde Sayı
        assert t["count"] == row[7] and t["measure_mixed"] == []
        assert t["aggregates"] == pytest.approx({"StockCoverageDays": float(row[3])})   # toplam satırı ayrı anahtarlarda
        assert set(t) >= {"measures", "measure_mixed", "measure_decimals"}
    finally:
        with db_engine.begin() as conn:
            conn.execute(text(f"UPDATE core.Material SET MaxStock = NULL WHERE {WHERE}"))


def test_without_measures_the_answer_is_unchanged(api):  # noqa: F811
    t = totals(api, fields=["Code", "SafetyStock"], aggregates={"SafetyStock": {"fn": "sum"}})
    assert "measures" not in t and "measure_mixed" not in t


def test_filters_and_chart_selection_change_values(api):  # noqa: F811
    m = [card(fn="count", field="Code")]
    every = totals(api, measures=m)
    level = totals(api, measures=m, filters=LEVEL)
    picked = totals(api, measures=m, chart_selection={"x": {"field": "MaterialLevel"}, "items": [{"x": "Yarı mamul"}]})
    assert every["measures"]["c1"] == every["count"] == 202
    assert level["measures"]["c1"] == picked["measures"]["c1"] == level["count"] < 202
    none = totals(api, measures=[card()], filters=[{"field": "Code", "op": "equals", "value": "YOK-BÖYLE-BİR-KOD"}])
    assert none["count"] == 0 and none["measures"] == {"c1": None}


def test_mixed_units_have_no_value(api, db_engine):  # noqa: F811
    try:
        with db_engine.begin() as conn:  # bir KG malzemeye geçici güvenlik stoğu: ADET + KG
            conn.execute(text("UPDATE core.Material SET SafetyStock = 1.5 WHERE Code = 'HAM-001' AND VersionTo IS NULL"))
        t = totals(api, measures=[card(), card("n", fn="count")])
        assert t["measures"]["c1"] is None and t["measure_mixed"] == ["c1"] and t["measures"]["n"] > 0   # sayı birim kuralına girmez
        one = totals(api, measures=[card()], filters=[{"field": "Code", "op": "not_contains", "value": "HAM-001"}])
        assert one["measure_decimals"] == {"c1": 0}   # tek birim (ADET)
    finally:
        with db_engine.begin() as conn:
            conn.execute(text("UPDATE core.Material SET SafetyStock = NULL WHERE Code = 'HAM-001' AND VersionTo IS NULL"))


def test_calculated_field_and_default_weight(api, people, db_engine):  # noqa: F811
    """Hesaplanan alan kartta öteki kolonlar gibi; ağırlıklı ortalamada ağırlık verilmezse alanın tanımındaki ağırlık."""
    admin = auth(people[ADMIN])
    label = next(c["label"] for c in api.get("/api/materials/columns").json()["columns"] if c["field"] == "StockCoverageDays")
    r = api.post("/api/calculated-fields", headers=admin, json={
        "table": "Material", "result_kind": "Sayı", "label": "pytest kart iki kat", "formula": f"[{label}] * 2",
        "default_aggregate": "Ağırlıklı ortalama", "weight_field": "MaxStock"})
    assert r.status_code == 201, r.text
    f = r.json()["field"]
    try:
        with db_engine.begin() as conn:
            conn.execute(text(f"UPDATE core.Material SET MaxStock = Id % 5 + 1 WHERE {WHERE} AND Id % 2 = 0"))
            want = conn.execute(text(f"""SELECT SUM(StockCoverageDays * 2 * MaxStock) / SUM(CASE WHEN StockCoverageDays IS NOT NULL THEN MaxStock END),
                SUM(StockCoverageDays * 2) FROM core.Material WHERE {WHERE}""")).one()
        t = totals(api, filters=LEVEL, measures=[{"id": "w", "field": f, "fn": "wavg"}, {"id": "s", "field": f, "fn": "sum"}])
        assert t["measures"] == pytest.approx({"w": float(want[0]), "s": float(want[1])})
    finally:
        with db_engine.begin() as conn:
            conn.execute(text(f"UPDATE core.Material SET MaxStock = NULL WHERE {WHERE}"))


def test_validation(api):  # noqa: F811
    def problem(measures):
        r = api.post("/api/materials/totals", json={"fields": [], "aggregates": {}, "measures": measures})
        assert r.status_code == 422, r.text
        return r.json()["error"]["details"][0]["field"]
    assert problem([card(field="Yok")]) == "measures.0.field"
    assert problem([card(field="Name", fn="sum")]) == "measures.0.fn"                     # metinde yalnız Sayı
    assert problem([card(fn="wavg")]) == "measures.0.weight"                              # ağırlık yok, tanımda da yok
    assert problem([card(fn="wavg", weight="SafetyStock")]) == "measures.0.weight"        # alanın kendisi
    assert problem([card(), card()]) == "measures.1.id"
    r = api.post("/api/materials/totals", json={"measures": [card(f"c{i}") for i in range(13)]})
    assert r.status_code == 422                                                            # en çok 12 (6 kart × değer ve ikinci değer)


def test_excel_info_sheet_lists_cards(api):  # noqa: F811
    cards = [card(title="Güvenlik stoğu toplamı", target=600), card("n", field="Code", fn="count", title="")]
    stocked = [{"field": "SafetyStock", "op": "gt", "value": 0}]
    r = api.post("/api/materials/export", json={"fields": ["Code", "SafetyStock"], "filters": stocked, "cards": cards})
    assert r.status_code == 200, r.text[:300]
    info = dict(load_workbook(io.BytesIO(r.content))["Bilgi"].iter_rows(values_only=True))
    t = totals(api, filters=stocked, measures=cards)
    assert t["measures"]["c1"] is not None
    assert info["Özet kartı · Güvenlik stoğu toplamı"].startswith("Toplam · ") and info["Özet kartı · Güvenlik stoğu toplamı"].endswith(" · Hedef 600")
    assert info["Özet kartı · Malzeme kodu"] == f"Sayı · {t['measures']['n']:.0f}"


def test_second_value_and_units(api):  # noqa: F811
    """İkinci değer (alt bilgi) "<kimlik>~2" ile aynı istekte; tek birimli miktarın birimi measure_units'te; en çok 12 ölçü."""
    one = [{"field": "Code", "op": "not_contains", "value": "HAM-001"}]
    t = totals(api, filters=one, measures=[card(), card("c1~2", field="Code", fn="count")])
    assert t["measures"]["c1~2"] == t["count"] and set(t["measure_units"]) <= {"c1"}
    r = api.post("/api/materials/totals", json={"measures": [card(f"c{i}") for i in range(12)]})
    assert r.status_code == 200, r.text
    r = api.post("/api/materials/totals", json={"measures": [card(f"c{i}") for i in range(13)]})
    assert r.status_code == 422


# --- görünümde cards ------------------------------------------------------------------------------------------------------------------------

def test_view_cards_validated_stored_and_returned(api, people):  # noqa: F811
    admin = people[ADMIN]
    rules = [{"op": "lt", "against": "target", "color": "red"}, {"op": "ge", "against": "value", "value": 10, "color": "green"}]
    v = create_view(api, admin, "pytest kart A", [card(target=600, rules=rules), card("c2", field="Code", fn="count", title="")], shared=True)
    got = v["definition"]["cards"]
    assert got[0] == {"id": "c1", "title": "pytest kart", "field": "SafetyStock", "fn": "sum", "target": 600.0,
                      "rules": [{"op": "lt", "against": "target", "color": "red"}, {"op": "ge", "against": "value", "value": 10.0, "color": "green"}]}
    assert got[1] == {"id": "c2", "title": "", "field": "Code", "fn": "count"}               # boş kural listesi saklanmaz
    plain = create_view(api, admin, "pytest kart boş", [])
    assert "cards" not in plain["definition"]
    # demo düzeltmesi: koşulsuz renk, hedef yön, alt bilgi, kuralda zemin ve yazı rengi; eski kural rengi okunur ve kalır
    rich = card("c3", title="Zengin", target=10, good="down", fill="#EEEEEE", text="#111111",
                footer={"kind": "second", "field": "Code", "fn": "count", "text": "atılır"},
                rules=[{"op": "gt", "value": 1, "fill": "#C8452F"}, {"op": "lt", "value": 0, "color": "orange"},
                       {"op": "lt", "value": -5, "color": "red", "text": "#000000"}])
    got = create_view(api, admin, "pytest kart zengin", [rich], shared=True)["definition"]["cards"][0]
    assert got == {"id": "c3", "title": "Zengin", "field": "SafetyStock", "fn": "sum", "target": 10.0, "good": "down", "fill": "#eeeeee",
                   "text": "#111111", "footer": {"kind": "second", "field": "Code", "fn": "count"},
                   "rules": [{"op": "gt", "against": "value", "value": 1.0, "fill": "#c8452f"},
                             {"op": "lt", "against": "value", "value": 0.0, "color": "orange"},
                             {"op": "lt", "against": "value", "value": -5.0, "text": "#000000"}]}
    text_footer = create_view(api, admin, "pytest kart metin", [card(footer={"kind": "text", "text": "Son hafta", "field": "Code"})], shared=True)
    assert text_footer["definition"]["cards"][0]["footer"] == {"kind": "text", "text": "Son hafta"}

    def problem(cards):
        r = api.post("/api/materials/views", headers=auth(admin), json={"name": "pytest kart X", "definition": definition(cards)})
        assert r.status_code == 422, r.text
        return r.json()["error"]["details"][0]["field"]
    assert problem([card(field="Yok")]) == "definition.cards.0.field"
    assert problem([card(field="Name", fn="avg")]) == "definition.cards.0.fn"
    assert problem([card(fn="wavg")]) == "definition.cards.0.weight"
    assert problem([card(), card()]) == "definition.cards.1.id"
    assert "cards" in problem([card(f"c{i}") for i in range(7)])                              # en çok 6
    assert "rules" in problem([card(rules=[{"op": "gt", "against": "value", "color": "red"}])])   # sayıya karşı değer zorunlu
    assert "rules" in problem([card(rules=[{"op": "gt", "value": 1, "color": "red"}] * 6)])        # kart başına en çok 5
    assert problem([card(footer={"kind": "second", "field": "Yok", "fn": "sum"})]) == "definition.cards.0.footer.field"
    assert problem([card(footer={"kind": "second", "field": "Name", "fn": "sum"})]) == "definition.cards.0.footer.fn"
    assert problem([card(footer={"kind": "second", "field": "SafetyStock", "fn": "wavg"})]) == "definition.cards.0.footer.weight"
    assert "footer" in problem([card(footer={"kind": "second"})])                                # alan ve yöntem zorunlu
    assert "fill" in problem([card(fill="kırmızı")])


def test_card_with_vanished_field_is_dropped_with_warning(api, people, db_engine):  # noqa: F811
    me = people[ADMIN]
    v = create_view(api, me, "pytest kart temiz", [card(), card("c2", field="Code", fn="count", title="Kodlar")], shared=True)
    stored = {**definition([card(), card("c2", field="Code", fn="count", title="Kodlar"), card("c3", field="Yok", title="Eski kart")])}
    with db_engine.begin() as conn:
        conn.execute(text("UPDATE adm.TableView SET Definition = :d WHERE Id = :i"), {"d": json.dumps(stored), "i": v["id"]})
    seen = next(x for x in api.get("/api/materials/views", headers=auth(me)).json()["views"] if x["id"] == v["id"])
    assert [c["id"] for c in seen["definition"]["cards"]] == ["c1", "c2"]
    assert "'Eski kart' özet kartının alanı artık listede yok; görünümden çıkarıldı." in seen["warnings"]


# --- yalnız şirket görünümünde (S-8 A) -----------------------------------------------------------------------------------------------------

def test_admin_changes_cards_only_on_shared_view(api, people):  # noqa: F811
    admin = people[ADMIN]
    shared = create_view(api, admin, "pytest kart paylaşılan", [card()], shared=True)
    r = api.put(f"/api/materials/views/{shared['id']}", headers=auth(admin), json={"definition": definition([card(title="yeni")])})
    assert r.status_code == 200 and r.json()["definition"]["cards"][0]["title"] == "yeni"
    r = api.post("/api/materials/views", headers=auth(admin), json={"name": "pytest kart kişisel uydurma", "definition": definition([card(title="kaynak")])})
    assert r.status_code == 403 and r.json()["error"]["code"] == "view_cards_forbidden"   # Admin de kişisel görünüme kart koyamaz (demo düzeltmesi)
    personal = create_view(api, admin, "pytest kart kişisel", [card(title="yeni")])       # Farklı kaydet: türediği görünümün kartları (kopya)
    assert personal["definition"]["cards"][0]["title"] == "yeni"
    r = api.put(f"/api/materials/views/{personal['id']}", headers=auth(admin), json={"definition": definition([card(title="değişti"), card("c2")])})
    assert r.status_code == 200 and [c["title"] for c in r.json()["definition"]["cards"]] == ["yeni"]   # kişisel görünümde kartlar değişmez
    r = api.put(f"/api/materials/views/{shared['id']}", headers=auth(admin), json={"definition": definition([card(title="kaynak değişti")])})
    seen = next(x for x in api.get("/api/materials/views", headers=auth(admin)).json()["views"] if x["id"] == personal["id"])
    assert seen["definition"]["cards"][0]["title"] == "yeni"                                 # canlı bağ yok: kopya kalır
    r = api.put(f"/api/materials/views/{personal['id']}", headers=auth(admin), json={"is_shared": True, "definition": definition([card(title="paylaşınca")])})
    assert r.json()["definition"]["cards"][0]["title"] == "paylaşınca"                       # paylaşılan olunca değişir


def test_key_user_carries_only_visible_cards(api, people):  # noqa: F811
    admin, key = people[ADMIN], people[KEY_USER]
    create_view(api, admin, "pytest kart şirket", [card(target=10)], shared=True)
    copy = create_view(api, key, "pytest kart kopya", [card(target=10)])                     # paylaşılan görünümün kartları aynen
    assert copy["definition"]["cards"][0]["target"] == 10
    r = api.post("/api/materials/views", headers=auth(key), json={"name": "pytest kart uydurma", "definition": definition([card(target=11)])})
    assert r.status_code == 403 and r.json()["error"]["code"] == "view_cards_forbidden"
    assert create_view(api, key, "pytest kart kartsız", [])["definition"].get("cards") is None
    own_shared = create_view(api, key, "pytest kart key paylaşılan", [card(target=10)], shared=True)
    r = api.put(f"/api/materials/views/{own_shared['id']}", headers=auth(key), json={"definition": definition([])})
    assert r.status_code == 200 and r.json()["definition"]["cards"][0]["target"] == 10       # 107 yazma yetkisi yok: kartlar kalır


def test_standard_cards_by_admin_and_key_user_copy(api, people):  # noqa: F811
    admin, key, end = people[ADMIN], people[KEY_USER], people[END_USER]
    r = api.put("/api/materials/views/standard", headers=auth(admin), json={"definition": definition([card(title="Standart kartı")])})
    assert r.status_code == 200 and r.json()["definition"]["cards"][0]["title"] == "Standart kartı"
    listed = api.get("/api/materials/views", headers=auth(end)).json()
    assert listed["standard"]["definition"]["cards"][0]["title"] == "Standart kartı"
    assert create_view(api, end, "pytest kart end", [card(title="Standart kartı")])["definition"]["cards"][0]["title"] == "Standart kartı"
    r = api.put("/api/materials/views/standard", headers=auth(key), json={"definition": definition([card()])})
    assert r.status_code == 403
