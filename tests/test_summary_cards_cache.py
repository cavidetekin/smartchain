"""Özet kartları önbellek listelerinde (8.4A demo bulgusu 12; K-222, K-210; docs/08 "Toplam satırı"): Malzeme × dönem (plan), Malzeme planı
özeti ve Kaynak grubu × dönem listelerinin bütün sayı alanları bütün yöntemlerle (Toplam, Ortalama, Ağırlıklı ortalama, En küçük, En büyük, Sayı)
`POST …/totals` `measures` ile; beklenen değer aynı filtrenin satırlarından (`POST …/query`) hesaplanır. Kartlar bütün görünüm türlerinde (tablo,
pivot, grafik, Gantt) aynı istekle sorulur (istemci `useMeasures`); grafik seçimi aynı yoldan. Birimleri karışık miktarda değer yoktur ve nedeni
`measure_mixed`'tedir; tek birimde değer ve birim (`measure_units`) gelir. İkinci değer (kartın alt bilgisi) aynı istekte ayrı kimlikle.

Sentetik v0'da ve plan fikstürüyle (Smartchain_test).
"""
import pytest

from app.api.permissions import KEY_USER

from test_material_plan import world  # noqa: F401  (fikstür: plan, önbellek, kullanıcılar)
from test_material_plan import api  # noqa: F401

pytestmark = pytest.mark.db
FNS = ("sum", "avg", "wavg", "min", "max", "count")


def rows_of(api, name, fields, filters):  # noqa: F811
    out, offset = [], 0
    while True:
        r = api.post(f"/api/{name}/query", json={"fields": fields, "filters": filters, "offset": offset, "limit": 100})
        assert r.status_code == 200, r.text
        page = r.json()
        out += page["rows"]
        offset += len(page["rows"])
        if not page["rows"] or offset >= page["filtered"]:
            return out


def expected(rows, field, fn, weight, unit_field, unit_bound):
    """Toplam satırının kuralı (K-210): boş değer katkı vermez; miktarda (ya da miktar ağırlığında) birden çok birim → değer yok (mixed)."""
    vals = [(r[field], r.get(weight) if weight else None, r.get(unit_field) if unit_field else None) for r in rows if r.get(field) is not None]
    if fn == "count":
        return len(vals), False
    if unit_bound and len({u for _, _, u in vals}) > 1:
        return None, True
    nums = [float(v) for v, _, _ in vals]
    if not nums:
        return None, False
    if fn == "sum":
        return sum(nums), False
    if fn == "avg":
        return sum(nums) / len(nums), False
    if fn == "min":
        return min(nums), False
    if fn == "max":
        return max(nums), False
    pairs = [(float(v), float(w)) for v, w, _ in vals if w is not None]
    den = sum(w for _, w in pairs)
    return (sum(v * w for v, w in pairs) / den if den else None), False


def numeric_columns(api, name):  # noqa: F811
    cols = api.get(f"/api/{name}/columns").json()["columns"]
    return [c for c in cols if c["type"] in ("number", "integer") and not c.get("related") and not c.get("calculated")], cols


LISTS = ("plan-material-period", "plan-material-summary", "period-resource-group")
UNITS = {"plan-material-period": "Uom", "plan-material-summary": "Uom", "period-resource-group": "CapacityUnit"}
KEYS = {"plan-material-period": "MaterialCode", "plan-material-summary": "MaterialCode", "period-resource-group": "ResourceGroupCode"}


def rows_page(api, name, fields, filters):  # noqa: F811
    r = api.post(f"/api/{name}/query", json={"fields": fields, "filters": filters, "limit": 100})
    assert r.status_code == 200, r.text
    return r.json()["rows"]


@pytest.mark.parametrize("name", [pytest.param(n, marks=pytest.mark.slow) if n == "plan-material-period" else n for n in LISTS])   # dönem × malzeme: ~1 dk
def test_every_number_field_every_method(api, name):  # noqa: F811
    nums, cols = numeric_columns(api, name)
    assert nums, name
    unit_field = UNITS[name]
    by = {c["field"]: c for c in cols}
    fields = [c["field"] for c in nums] + ([unit_field] if unit_field else [])
    # altkümeler (satır sayısı küçük kalsın): tek birimli birkaç kayıt (değerler gelir) ve iki birimden kayıtlar (miktarda birim karışık)
    key = KEYS[name]
    if unit_field:
        r = api.post(f"/api/{name}/values", json={"field": unit_field})
        assert r.status_code == 200, r.text
        units = [v["value"] for v in r.json() if v["value"]][:2]
        codes = {u: sorted({x[key] for x in rows_page(api, name, [key], [{"field": unit_field, "op": "in", "values": [u]}])})[:3] for u in units}
        subsets = [[{"field": unit_field, "op": "in", "values": [units[0]]}, {"field": key, "op": "in", "values": codes[units[0]]}],
                   [{"field": key, "op": "in", "values": [c for u in units for c in codes[u]]}]]
    else:
        r = api.post(f"/api/{name}/values", json={"field": key})
        subsets = [[{"field": key, "op": "in", "values": [v["value"] for v in r.json() if v["value"]][:3]}]]
    for filters in subsets:
        rows = rows_of(api, name, fields, filters)
        assert rows, (name, filters)
        specs = []   # (kimlik, alan, yöntem, ağırlık); bir istekte en çok 12 ölçü (6 kart × değer ve ikinci değer)
        for c in nums:
            f = c["field"]
            weight = c.get("aggregate_weight") or next(x["field"] for x in nums if x["field"] != f)
            specs += [(f"{f[:18]}{i}", f, fn, weight if fn == "wavg" else None) for i, fn in enumerate(FNS)]
        for at in range(0, len(specs), 12):
            batch = specs[at:at + 12]
            measures = [{"id": mid, "field": f, "fn": fn, **({"weight": w} if w else {})} for mid, f, fn, w in batch]
            r = api.post(f"/api/{name}/totals", json={"fields": [], "aggregates": {}, "filters": filters, "measures": measures})
            assert r.status_code == 200, (name, r.text)
            t = r.json()
            for mid, f, fn, w in batch:
                bound = bool(by[f].get("decimals_from_unit")) or bool(w and by[w].get("decimals_from_unit"))
                want, mixed = expected(rows, f, fn, w, unit_field, bound)
                got = t["measures"][mid]
                assert (mid in t["measure_mixed"]) == mixed, (name, f, fn, filters)
                if want is None:
                    assert got is None, (name, f, fn, filters, got)
                else:
                    assert got == pytest.approx(want, rel=1e-6, abs=1e-6), (name, f, fn, filters)
                if bound and fn != "count" and not mixed and want is not None:
                    assert t["measure_units"][mid] == rows[0][unit_field], (name, f, fn)   # tek birim: birimi de gelir


def test_material_status_total_supply_with_and_without_compare(api, world):  # noqa: F811
    """Demo bulgusu: Malzeme durumu "Toplam tedarik · Toplam" karşılaştırma kapalıyken "—" idi. Birimleri karışık miktarın değeri yoktur
    (measure_mixed: neden kartın ipucunda); karşılaştırma kipinde de aynı kural (değer uydurulmaz)."""
    m = [{"id": "c1", "field": "TotalSupply", "fn": "sum"}]
    off = api.post("/api/plan-material-period/totals", json={"fields": [], "aggregates": {}, "filters": [], "measures": m}).json()
    on = api.post("/api/plan-material-period/totals", json={"fields": [], "aggregates": {}, "filters": [], "measures": m,
                                                            "compare": {"kind": "previous"}}).json()
    assert off["measures"]["c1"] is None and off["measure_mixed"] == ["c1"]   # ADET, KG… birlikte: toplam yok, neden measure_mixed
    assert on["measures"]["c1"] is None and on["measure_mixed"] == ["c1"]
    assert on["compare_measures"]["c1"]["d"] is None
    one = [{"field": "Uom", "op": "in", "values": [off_unit(api)]}]
    single = api.post("/api/plan-material-period/totals", json={"fields": [], "aggregates": {}, "filters": one, "measures": m}).json()
    assert single["measures"]["c1"] is not None and single["measure_units"]["c1"] == one[0]["values"][0]


def off_unit(api):  # noqa: F811
    return next(v["value"] for v in api.post("/api/plan-material-period/values", json={"field": "Uom"}).json() if v["value"])


def test_chart_selection_and_second_value(api):  # noqa: F811
    """Grafik seçimi kart değerini süzer (grafik ve pano parçası aynı yoldan); ikinci değer kendi kimliğiyle aynı istekte."""
    name = "plan-material-summary"
    rows = rows_of(api, name, ["MaterialLevel", "TotalRequirement", "Uom"], [])
    level = next(r["MaterialLevel"] for r in rows if r["MaterialLevel"])
    m = [{"id": "c1", "field": "MaterialCode", "fn": "count"}, {"id": "c1~2", "field": "ShortagePeriods", "fn": "sum"}]
    t = api.post(f"/api/{name}/totals", json={"fields": [], "aggregates": {}, "filters": [], "measures": m,
                                             "chart_selection": {"x": {"field": "MaterialLevel"}, "items": [{"x": level}]}}).json()
    assert t["measures"]["c1"] == sum(1 for r in rows if r["MaterialLevel"] == level)
    assert "c1~2" in t["measures"]
    twelve = [{"id": f"c{i}", "field": "MaterialCode", "fn": "count"} for i in range(6)] + [{"id": f"c{i}~2", "field": "MaterialCode", "fn": "count"} for i in range(6)]
    r = api.post(f"/api/{name}/totals", json={"fields": [], "aggregates": {}, "filters": [], "measures": twelve})
    assert r.status_code == 200, r.text   # 6 kart × (değer + ikinci değer)
