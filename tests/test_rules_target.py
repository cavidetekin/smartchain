"""Koşullu biçim, 8.4A (K-219): koşul alanı (boyanan kolondan ayrı; ilişkili alan dahil) ve "Boyanan: Hücre · Tüm satır"; hücre kuralı
satır kuralına üstündür (ekranda ve Excel'de aynı öncelik). Sentetik v0 ve yerel SQL Server; kendi yazdığını geri alır."""
import io

import pytest
from openpyxl import load_workbook
from sqlalchemy import text

from app.api.lists import MATERIALS
from app.api.lists.request import ExportRequest
from app.api.services import export as export_service

from test_lists_api import all_rows, api  # noqa: F401
from test_rules_api import txn  # noqa: F401  (işlem içinde, geri alınır)
from test_views_api import create, listed, users  # noqa: F401
from auth_helpers import auth

pytestmark = pytest.mark.db

MEMBER = "/api/master-resource-group-member"
CRITICAL = "ResourceGroupId/IsCritical"


def rule(field: str, on: str | None = None, **condition) -> dict:
    return {"field": field, "condition": condition, **({"condition_field": on} if on else {})}


def hits(rows: list[dict], i: int = 0) -> list[str]:
    return sorted(r["Code"] for r in rows if i in r["_rules"])


# --- koşul alanı ------------------------------------------------------------------------------------------

def test_condition_field_is_evaluated_on_that_field(api):
    """Kural Code kolonunda, koşulu Güvenlik stoğunda: tutan satırlar aynı koşulun filtresiyle aynı; koşul alanı kolon olarak istenmez."""
    rows = all_rows(api, fields=["Code", "Name"], rules=[rule("Code", "SafetyStock", op="gt", value=10),
                                                         rule("Name", "IsSellable", op="in", values=[True])])
    expected = sorted(r["Code"] for r in all_rows(api, fields=["Code"], filters=[{"field": "SafetyStock", "op": "gt", "value": 10}]))
    sellable = sorted(r["Code"] for r in all_rows(api, fields=["Code"], filters=[{"field": "IsSellable", "op": "in", "values": [True]}]))
    assert expected and hits(rows, 0) == expected
    assert sellable and hits(rows, 1) == sellable


def test_condition_operators_follow_the_condition_field(api):
    """İşlem koşul alanının tipine göre: metin kolonunda sayı koşulu geçerli, metin koşulu sayı alanında 422; bilinmeyen koşul alanı 422."""
    ok = api.post("/api/materials/query", json={"fields": ["Code"], "rules": [rule("Name", "SafetyStock", op="between", min=1, max=50)]})
    assert ok.status_code == 200, ok.text
    for bad, part in ((rule("Name", "SafetyStock", op="contains", value="a"), "rules.0.condition.op"),
                      (rule("Name", "Nope", op="empty"), "rules.0.condition_field"),
                      (rule("Nope", "SafetyStock", op="empty"), "rules.0.field")):
        r = api.post("/api/materials/query", json={"fields": ["Code"], "rules": [bad]})
        assert r.status_code == 422, r.text
        assert any(d["field"].endswith(part) for d in r.json()["error"]["details"]), r.json()


def test_related_condition_field_is_joined(api, db_engine):
    """İlişkili koşul alanı (K-182): kural kaynak grubu kodunda, koşulu kaynak grubunun Kritik alanında; alan istenen kolonlarda yok."""
    with db_engine.connect() as c:
        critical = {code for (code,) in c.execute(text("SELECT Code FROM core.ResourceGroup WHERE VersionTo IS NULL AND IsCritical = 1"))}
    r = api.post(MEMBER + "/query", json={"fields": ["ResourceGroupCode"], "limit": 100,
                                          "rules": [rule("ResourceGroupCode", CRITICAL, op="in", values=[True])]})
    assert r.status_code == 200, r.text
    rows = r.json()["rows"]
    assert rows and CRITICAL not in rows[0]
    assert all((row["_rules"] == [0]) == (row["ResourceGroupCode"] in critical) for row in rows)
    assert any(row["_rules"] for row in rows) and any(not row["_rules"] for row in rows)


# --- görünümde ---------------------------------------------------------------------------------------------

VIEW = {"columns": [{"field": "Code"}, {"field": "Name"}, {"field": "SafetyStock"}], "pinned": 0, "sort": [], "filters": [], "group_by": []}


def view_rule(rid: str, field: str, fmt: dict, on: str | None = None, target: str | None = None, **condition) -> dict:
    return {"id": rid, "field": field, "enabled": True, "condition": condition, "format": fmt,
            **({"condition_field": on} if on else {}), **({"target": target} if target else {})}


def test_condition_field_and_row_target_saved_with_view(api, users):
    rules = [view_rule("k1", "Name", {"fill": "#f4cfc4"}, on="MaxStock", op="gt", value=0),
             view_rule("k2", "Code", {"fill": "#dce0f7", "paint": "badge"}, target="row", op="always")]
    v = create(api, users[0], "pytest K219", {**VIEW, "rules": rules})
    got = next(x for x in listed(api, users[0])["views"] if x["id"] == v["id"])["definition"]["rules"]
    assert got[0]["condition_field"] == "MaxStock" and got[0].get("target", "cell") == "cell"
    assert got[1]["target"] == "row" and got[1]["format"].get("paint") is None   # satır kuralında rozet yok


@pytest.mark.parametrize("rules, field", [
    ([view_rule("k1", "Name", {"icon": "flag"}, target="row", op="always")], "body.definition.rules.0"),           # satır kuralında ikon yok
    ([view_rule("k1", "Name", {"bold": True}, on="Nope", op="empty")], "definition.rules.0.condition_field"),
    ([view_rule("k1", "Name", {"bold": True}, on="SafetyStock", op="contains", value="a")], "definition.rules.0.condition.op"),
])
def test_invalid_k219_rules_in_view_are_422(api, users, rules, field):
    r = api.post("/api/materials/views", headers=auth(users[0]), json={"name": "pytest K219 hatalı", "definition": {**VIEW, "rules": rules}})
    assert r.status_code == 422, r.text
    assert any(d["field"].startswith(field) for d in r.json()["error"]["details"]), r.json()


def test_rule_with_removed_condition_field_is_dropped(api, users, db_engine):
    v = create(api, users[0], "pytest K219 eski", VIEW)
    raw = ('{"v": 1, "columns": [{"field": "Code"}], "rules": ['
           '{"id": "a", "field": "Code", "condition_field": "OldField", "condition": {"op": "empty"}, "format": {"bold": true}},'
           '{"id": "b", "field": "Code", "condition_field": "SafetyStock", "condition": {"op": "empty"}, "format": {"bold": true}}]}')
    with db_engine.begin() as conn:
        conn.execute(text("UPDATE adm.TableView SET Definition = :d WHERE Id = :i"), {"d": raw, "i": v["id"]})
    got = next(x for x in listed(api, users[0])["views"] if x["id"] == v["id"])
    assert [r["id"] for r in got["definition"]["rules"]] == ["b"]
    assert got["warnings"] == ["'OldField' artık listede yok; görünümden çıkarıldı."]


# --- Excel: aynı öncelik -------------------------------------------------------------------------------------

def test_excel_row_rule_paints_every_cell_and_cell_rule_wins(txn, test_users):
    """Satır kuralı (koşul alanı Maksimum stok > 0) satırın bütün hücrelerine zemin ve kalın; hücre kuralı (Güvenlik stoğu > 0) kendi hücresinde
    zemini örter, kalın satır kuralından gelir (özellik başına öncelik). Satır kuralı tutmayan satırda yalnız hücre kuralı."""
    conn, session = txn
    ids = conn.execute(text("SELECT TOP 4 Id FROM core.Material WHERE VersionTo IS NULL ORDER BY Code")).scalars().all()
    for i, (safety, top) in zip(ids, [(20, 10), (None, 10), (20, None), (None, None)]):
        conn.execute(text("UPDATE core.Material SET SafetyStock = :s, MaxStock = :m WHERE Id = :i"), {"s": safety, "m": top, "i": i})
    rules = [view_rule("r", "Code", {"fill": "#dce0f7", "bold": True}, on="MaxStock", target="row", op="gt", value=0),
             view_rule("c", "SafetyStock", {"fill": "#f4cfc4"}, op="gt", value=0)]
    req = ExportRequest(fields=["Code", "Name", "SafetyStock"], sort=[{"field": "Code", "dir": "asc"}], rules=rules)
    out = export_service.start(session, MATERIALS, test_users[0], req)
    wb = load_workbook(io.BytesIO(out["file"]))
    row_fill, cell_fill, blank = "FFDCE0F7", "FFF4CFC4", ("00000000", None)
    rows = list(wb["Veri"].iter_rows(min_row=2, max_row=5, max_col=3))
    fills = [[c.fill.fgColor.rgb for c in r] for r in rows]
    assert fills[0] == [row_fill, row_fill, cell_fill]                      # ikisi de: hücre kuralının zemini kazanır
    assert fills[1] == [row_fill] * 3                                        # yalnız satır kuralı
    assert fills[2][:2] == [fills[2][0]] * 2 and fills[2][0] in blank and fills[2][2] == cell_fill   # yalnız hücre kuralı
    assert all(f in blank for f in fills[3])
    assert all(c.font.b for c in rows[0]) and all(c.font.b for c in rows[1]) and not any(c.font.b for c in rows[2])   # kalın satır kuralından
    info = dict(wb["Bilgi"].iter_rows(values_only=True))
    assert info["Koşullu biçim"].startswith("Malzeme kodu: Maksimum stok > 0 → zemin #dce0f7, kalın, tüm satır;"), info["Koşullu biçim"]
