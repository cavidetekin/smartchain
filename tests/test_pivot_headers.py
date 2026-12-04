"""Pivot başlıkları, 8.4A (K-220): "Başlık biçimi" (satır, sütun, değer kalın; görünümle) ve satır başlığı kuralları (satırın bir değerine toplam
sütununda ya da satır alanının anahtarına bakar; boyanan satır alanları `targets`, demo düzeltmesi; sunucuda değerlendirilir; Excel'e taşınır).
Sentetik v0'da; kendi yazdığını geri alır."""
import io
import json
from collections import defaultdict

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.api.main import create_app
from app.api.permissions import KEY_USER

from auth_helpers import auth, ensure_user

pytestmark = pytest.mark.db

ORDERS = "/api/transaction-sales-order"
QTY = {"id": "q", "field": "OpenQuantity", "fn": "sum"}
FILL = "#f7dcd5"


@pytest.fixture(scope="module")
def person(db_engine):
    with db_engine.begin() as c:
        return ensure_user(c, "pytest.ph.key", KEY_USER)


@pytest.fixture(scope="module")
def api(db_engine, person):
    client = TestClient(create_app(), raise_server_exceptions=False)
    client.headers.update(auth(person))
    yield client
    with db_engine.begin() as c:
        c.execute(sa.text("DELETE FROM adm.TableView WHERE Name LIKE N'pytest başlık%'"))
        c.execute(sa.text("DELETE FROM adm.AuditLog WHERE UserId = :u"), {"u": person})


def pivot(api, **body):
    """Bütün görüntü satırları (parça parça okunur)."""
    out, offset = None, 0
    while True:
        r = api.post(ORDERS + "/pivot", json={"limit": 100, **body, "offset": offset})
        assert r.status_code == 200, r.text
        page = r.json()
        out = page if out is None else {**out, "rows": out["rows"] + page["rows"]}
        offset += 100
        if offset >= page["row_count"]:
            return out


def totals_by_customer(api) -> dict[str, float]:
    out, offset = defaultdict(float), 0
    while True:
        r = api.post(ORDERS + "/query", json={"fields": ["CustomerCode", "OpenQuantity"], "offset": offset, "limit": 100}).json()
        for row in r["rows"]:
            out[row["CustomerCode"]] += row["OpenQuantity"] or 0
        offset += 100
        if offset >= r["filtered"]:
            return dict(out)


def value_rule(rid="h1", op="gt", **condition):
    return {"id": rid, "on": "value", "value": "q", "condition": {"op": op, **condition}, "format": {"fill": FILL, "bold": True}}


def field_rule(field, rid="h2", **condition):
    return {"id": rid, "on": "field", "field": field, "condition": condition, "format": {"color": "#1e2257"}}


@pytest.mark.parametrize("columns", [[], [{"field": "RequestedDate", "bucket": "month"}]], ids=["no-columns", "month-columns"])
def test_value_rule_looks_at_the_row_total_even_without_total_column(api, columns):
    """Değere bakan kural satırın toplam sütunundaki sonucuna bakar; sütun toplamı istenmese de hesaplanır ve sütun olarak dönmez."""
    sums = totals_by_customer(api)
    limit = sorted(sums.values())[len(sums) // 2]
    data = pivot(api, rows=[{"field": "CustomerCode"}], columns=columns, values=[QTY], header_rules=[value_rule(value=limit)])
    assert not any(c["total"] for c in data["columns"])                               # toplam sütunu gösterilmez
    rows = [r for r in data["rows"] if not r["total"]]
    assert rows and len(rows) == len(sums)
    for r in rows:
        assert (r.get("header") == [0]) == (sums[r["key"][0]] > limit), r
    assert any("header" in r for r in rows) and any("header" not in r for r in rows)


def test_field_rule_paints_its_own_field_and_totals_are_skipped(api):
    """Satır alanına bakan kural o alanın hücresine (harf duyarsız metin koşulu); değer kuralı en içteki alana; toplam satırlarında başlık yok."""
    first = pivot(api, rows=[{"field": "CustomerCode"}], values=[QTY])["rows"][0]["key"][0]
    rules = [field_rule("CustomerCode", op="equals", value=first.lower()), value_rule(op="always")]
    data = pivot(api, rows=[{"field": "CustomerCode"}, {"field": "MaterialCode"}], values=[QTY], header_rules=rules,
                 totals={"rows": True, "columns": False, "subtotals": True})
    for r in data["rows"]:
        if r["total"]:
            assert "header" not in r
        else:
            assert r["header"] == [0 if r["key"][0] == first else None, 1]
    # sayı koşulu tam sayı satır alanında, tarih koşulu dönemde (dönemin ilk günü)
    data = pivot(api, rows=[{"field": "RequestedDate", "bucket": "month"}], values=[QTY],
                 header_rules=[{**field_rule("RequestedDate", op="gt", value="2026-01-15")}])
    assert all((r.get("header") == [0]) == (r["key"][0][:10] > "2026-01-15") for r in data["rows"])


def test_targets_paint_chosen_row_fields(api):
    """Boyanan satır alanları (demo düzeltmesi): kural tutunca seçilen her alanın hücresi; boşsa varsayılan (değer: en içteki, alan: kendisi)."""
    rows = [{"field": "CustomerCode"}, {"field": "MaterialCode"}]
    both = pivot(api, rows=rows, values=[QTY], header_rules=[value_rule(op="always") | {"targets": ["CustomerCode", "MaterialCode"]}])
    leaves = [r for r in both["rows"] if not r["total"]]
    assert leaves and all(r["header"] == [0, 0] for r in leaves)
    outer = pivot(api, rows=rows, values=[QTY], header_rules=[value_rule(op="always") | {"targets": ["CustomerCode"]}])
    assert all(r["header"] == [0, None] for r in outer["rows"] if not r["total"])
    # satır alanı kuralı başka alanı boyar; üstteki kural bir alanı tuttuysa alttaki kural öteki alanı yine boyar
    first = leaves[0]["key"][1]
    rules = [field_rule("MaterialCode", op="equals", value=first) | {"targets": ["CustomerCode"]}, value_rule("h3", op="always") | {"targets": ["CustomerCode", "MaterialCode"]}]
    data = pivot(api, rows=rows, values=[QTY], header_rules=rules)
    for r in data["rows"]:
        assert r["header"] == ([0, 1] if r["key"][1] == first else [1, 1]), r


@pytest.mark.parametrize("rule, part", [
    (value_rule() | {"value": "nope"}, "header_rules.0.value"),
    (value_rule(op="always") | {"targets": ["MaterialCode"]}, "header_rules.0.targets"),                    # satır alanı değil
    (value_rule(op="always") | {"targets": ["CustomerCode", "CustomerCode"]}, "header_rules.0.targets"),    # iki kez
    (value_rule(op="contains", value="a"), "header_rules.0.condition.op"),
    (field_rule("MaterialCode", op="equals", value="x"), "header_rules.0.field"),     # satır alanı değil
    (field_rule("CustomerCode", op="gt", value=1), "header_rules.0.condition.op"),     # metin alanında sayı koşulu
    (value_rule(op="gt", value=1) | {"format": {"icon": "flag"}}, "body.header_rules.0"),   # ikon tek başına biçim sayılmaz
])
def test_header_rule_validation(api, rule, part):
    r = api.post(ORDERS + "/pivot", json={"limit": 10, "rows": [{"field": "CustomerCode"}], "values": [QTY], "header_rules": [rule]})
    assert r.status_code == 422, r.text
    assert any(d["field"].startswith(part) for d in r.json()["error"]["details"]), r.json()


def test_bold_and_header_rules_saved_with_view_and_adapted(api, db_engine):
    base = {"v": 1, "columns": [{"field": "OrderNo"}], "pinned": 0, "sort": [], "filters": [], "group_by": []}
    definition = {"v": 1, "open": True, "rows": [{"field": "CustomerCode"}, {"field": "MaterialCode"}], "columns": [], "values": [QTY],
                  "values_on": "columns", "totals": {"rows": False, "columns": False, "subtotals": False}, "sort": {"by": "name", "dir": "asc"},
                  "bold": {"rows": True, "columns": False, "values": True},
                  "header_rules": [value_rule(value=10), field_rule("MaterialCode", op="starts_with", value="m")]}
    plain = api.post(ORDERS + "/views", json={"name": "pytest başlık yok", "is_shared": False,
                                              "definition": {**base, "pivot": {**definition, "bold": {"rows": False}, "header_rules": []}}})
    saved = api.post(ORDERS + "/views", json={"name": "pytest başlık", "is_shared": False, "definition": {**base, "pivot": definition}})
    assert plain.status_code == 201 and saved.status_code == 201, saved.text
    by_name = {v["name"]: v for v in api.get(ORDERS + "/views").json()["views"]}
    assert "bold" not in by_name["pytest başlık yok"]["definition"]["pivot"] and "header_rules" not in by_name["pytest başlık yok"]["definition"]["pivot"]
    got = by_name["pytest başlık"]["definition"]["pivot"]
    assert got["bold"] == {"rows": True, "columns": False, "values": True}
    assert [r["id"] for r in got["header_rules"]] == ["h1", "h2"] and "field" not in got["header_rules"][0] and "value" not in got["header_rules"][1]
    assert got["header_rules"][0]["format"] == {"fill": FILL, "bold": True}
    bad = api.post(ORDERS + "/views", json={"name": "pytest başlık bozuk", "is_shared": False,
                                            "definition": {**base, "pivot": {**definition, "header_rules": [field_rule("OrderNo", op="empty")]}}})
    assert bad.status_code == 422 and "definition.pivot.header_rules.0.field" in bad.text
    with db_engine.begin() as c:   # satır alanı sonradan pivottan çıkmış: ona bakan kural da çıkar, pivot kalır
        c.execute(sa.text("UPDATE adm.TableView SET Definition = :d WHERE Id = :i"),
                  {"d": json.dumps({**base, "pivot": {**definition, "rows": [{"field": "CustomerCode"}]}}), "i": saved.json()["id"]})
    again = {v["name"]: v for v in api.get(ORDERS + "/views").json()["views"]}["pytest başlık"]["definition"]["pivot"]
    assert [r["id"] for r in again["header_rules"]] == ["h1"]
    # boyanan satır alanları görünümle saklanır; pivottan çıkan alan seçimden düşer, hiçbiri kalmazsa anahtar saklanmaz (varsayılan)
    targeted = {**definition, "header_rules": [value_rule(value=10) | {"targets": ["CustomerCode", "MaterialCode"]},
                                               value_rule("h4", value=10) | {"targets": ["MaterialCode"]}]}
    with db_engine.begin() as c:
        c.execute(sa.text("UPDATE adm.TableView SET Definition = :d WHERE Id = :i"), {"d": json.dumps({**base, "pivot": targeted}), "i": saved.json()["id"]})
    kept = {v["name"]: v for v in api.get(ORDERS + "/views").json()["views"]}["pytest başlık"]["definition"]["pivot"]
    assert [r.get("targets") for r in kept["header_rules"]] == [["CustomerCode", "MaterialCode"], ["MaterialCode"]]
    with db_engine.begin() as c:
        c.execute(sa.text("UPDATE adm.TableView SET Definition = :d WHERE Id = :i"),
                  {"d": json.dumps({**base, "pivot": {**targeted, "rows": [{"field": "CustomerCode"}]}}), "i": saved.json()["id"]})
    cut = {v["name"]: v for v in api.get(ORDERS + "/views").json()["views"]}["pytest başlık"]["definition"]["pivot"]
    assert [r.get("targets") for r in cut["header_rules"]] == [["CustomerCode"], None]


def test_excel_carries_bold_headers_and_header_rules(api):
    sums = totals_by_customer(api)
    limit = sorted(sums.values())[len(sums) // 2]
    body = {"rows": [{"field": "CustomerCode"}], "columns": [], "values": [QTY], "values_on": "columns",
            "bold": {"rows": False, "columns": False, "values": False}, "header_rules": [value_rule(value=limit)]}
    r = api.post(ORDERS + "/pivot/export", json=body)
    assert r.status_code == 200, r.text
    ws = load_workbook(io.BytesIO(r.content))["Pivot"]
    labels = [row[0] for row in ws.iter_rows(min_row=2) if row[0].value in sums]
    assert len(labels) == len(sums)
    for cell in labels:
        on = sums[cell.value] > limit
        assert (cell.fill.fgColor.rgb == "FF" + FILL[1:].upper()) == on and bool(cell.font.b) == on
    r = api.post(ORDERS + "/pivot/export", json={**body, "bold": {"rows": True, "columns": False, "values": True}, "header_rules": [], "values_on": "rows"})
    ws = load_workbook(io.BytesIO(r.content))["Pivot"]
    data = [row for row in ws.iter_rows(min_row=2) if row[0].value in sums]
    assert data and all(row[0].font.b and row[1].font.b for row in data)     # satır başlığı ve değer adı ("Değer" kolonu) kalın


def test_excel_merged_outer_header_painted_when_any_row_hits(api):
    """Dış düzeyin birleşik hücresi grubundaki satırlardan birinde kural tutuyorsa boyanır (ekrandaki gibi)."""
    rows = [{"field": "CustomerCode"}, {"field": "MaterialCode"}]
    data = pivot(api, rows=rows, values=[QTY])
    first = next(r["key"] for r in data["rows"] if not r["total"])
    group = [r["key"][1] for r in data["rows"] if not r["total"] and r["key"][0] == first[0]]
    assert len(group) > 1, "ilk müşterinin birden çok malzemesi olmalı"
    target = group[-1]   # grubun son satırı: birleşik hücre ilk satırda başlar
    rule = field_rule("MaterialCode", op="equals", value=target) | {"targets": ["CustomerCode"], "format": {"fill": FILL}}
    body = {"rows": rows, "columns": [], "values": [QTY], "values_on": "columns", "bold": {"rows": False, "columns": False, "values": False},
            "header_rules": [rule]}
    r = api.post(ORDERS + "/pivot/export", json=body)
    assert r.status_code == 200, r.text
    ws = load_workbook(io.BytesIO(r.content))["Pivot"]
    painted = {row[0].value for row in ws.iter_rows(min_row=2) if row[0].value and row[0].fill.fgColor.rgb == "FF" + FILL[1:].upper()}
    expected = {r["key"][0] for r in data["rows"] if not r["total"] and r["key"][1] == target}
    assert first[0] in expected and painted == expected
