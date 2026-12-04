"""Gantt'ın kutu kaynakları ve hazır Gantt ayarlarının parçaları (K-208; docs/12 "Gantt standardı").

- **Kutu kaynakları otomatiktir (demo 3):** satır tablosuna doğrudan bağı (hedefi satır tablosu olan ilişki alanı, `relations.REFS`) ve en az bir tarih
  alanı olan her liste kutu kaynağıdır. Tarih alanları listenin kendi tarih alanları ve birinci seviye ilişkili kayıtların tarih alanlarıdır; sistem
  tarihleri (son değişiklik zamanı gibi) girmez. Aynı tablonun ikinci listesi (ör. "· Geçerlilik") tekrar çıkmaz. Elle kayıtlı çiftler
  (`SPECIAL_LINKS`) yalnız doğrudan bağı olmayan özel ilişkiler içindir (ör. 8.4'te pegging üzerinden sipariş satırı – tedarik planı).
- **Hazır görünümler** (K-213) `lists/presets.py`'dedir; buradaki parçaları (satır, eksen, kural, "Kaynak grubu" ayarı) kullanır. Renkler stil
  sisteminden (design-tokens.json) okunur.
"""
from functools import cache

from ..export.formats import color
from . import relations
from .definition import ListDefinition, columns

GROUP_PERIOD = "plan-resource-group-period"
CAPACITY_LOAD = "plan-capacity-load"
ROW_LISTS = ("master-resource-group", "plan-material-summary", "plan-demand-material")   # Gantt'ın satır tablosu olabilen listeler
# satır listesi → kutu kaynakları yalnız bunlar (otomatik bağların filtresi; Stok haritası yalnız malzemenin plan listeleri, K-214)
ONLY_SOURCES: dict[str, tuple[str, ...]] = {"plan-material-summary": ("plan-material-period", "plan-material-transaction", "plan-planned-supply"),
                                            "plan-demand-material": ("plan-material-period", "plan-demand-fulfillment")}   # Karşılama haritası (K-216)
# satır listesi → ((kutu kaynağı, bağ alanı), …): doğrudan bağı olmayan özel ilişkiler (8.4'te eklenir)
SPECIAL_LINKS: dict[str, tuple[tuple[str, str], ...]] = {}
DATE_TYPES = ("date", "datetime")
SYSTEM_DATES = frozenset({"UpdatedAt", "CreatedAt"})   # sistem tarihleri kutu tarihi olmaz
# odak seçenekleri → kutu kaynağında aranan alanlar (ilk bulunan); "pegging" alan değil, sunucudaki bağlardır
FOCUS_FIELDS: dict[str, tuple[str, ...]] = {
    "material": ("MaterialCode", "MaterialId"), "customer": ("CustomerCode", "CustomerId", "RootCustomerId"),
    "order": ("SalesOrderNo", "OrderNo", "RootOrderNo"), "allocation": ("AllocationKey",), "pegging": (),
}
# pegging bağı kurulabilen kaynaklar → tedarik planı kaydının alanı (Pegging tablosundaki hareketin PlannedSupplyId'si)
PEGGING_KEYS = {CAPACITY_LOAD: "PlannedSupplyId"}
# İlişkili odağının adı kaynağa göre: üretim kayıtlarında "İlişkili üretimler"; satın almayı da içeren kaynaklarda (ör. tedarik planı) "İlişkili tedarikler"
PEGGING_LABELS = {CAPACITY_LOAD: "İlişkili üretimler"}
PEGGING_DEFAULT_LABEL = "İlişkili tedarikler"


def _lists() -> dict[str, ListDefinition]:
    from . import LISTS
    return {d.name: d for d in LISTS}


def _system(defn: ListDefinition, field: str) -> bool:
    col = defn.sa_table.c.get(field)
    return field in SYSTEM_DATES or (col is not None and (getattr(col, "info", None) or {}).get("source") == "Sistem")


def dates(defn: ListDefinition, labels: relations.Labels = relations.NO_LABELS) -> list[dict]:
    """Kutunun Başlangıç ve Bitiş'i olabilen alanlar: listenin kendi tarih alanları ve birinci seviye ilişkili kayıtların tarih alanları (sistem
    tarihleri hariç)."""
    out = [{"field": c["field"], "label": c["label"]} for c in columns(defn, labels(defn.table_name) if defn.source is None else {})
           if c["type"] in DATE_TYPES and not _system(defn, c["field"])]
    for h in relations.headings(defn, labels):
        found = relations.catalog(defn, h["path"], labels)
        out += [{"field": f["field"], "label": f["label"]} for f in (found or {}).get("fields", []) if f["type"] in DATE_TYPES]
    return out


@cache
def links(row_list: str) -> tuple[tuple[str, str], ...]:
    """Satır listesinin kutu kaynakları ve bağ alanları (otomatik + özel çiftler)."""
    by = _lists()
    row = by.get(row_list)
    if row is None or row_list not in ROW_LISTS:
        return ()
    target, out, seen = row.table_name, [], set()
    for d in by.values():
        if d.name == row_list:
            continue
        link = next((c.name for c in d.sa_table.c if c.name in relations.REFS and relations.REFS[c.name][0] == target), None)
        if link is None:
            continue
        key = None if d.plan else d.table      # aynı tablonun ikinci listesi (ör. "· Geçerlilik") tekrar çıkmaz; plan listeleri ayrı hesaplardır
        if key is not None and key in seen:
            continue
        if not dates(d):
            continue
        if key is not None:
            seen.add(key)
        out.append((d.name, link))
    out += SPECIAL_LINKS.get(row_list, ())
    only = ONLY_SOURCES.get(row_list)
    return tuple(p for p in out if only is None or p[0] in only)


@cache
def all_sources() -> frozenset[str]:
    return frozenset(source for row in ROW_LISTS for source, _ in links(row))


_GP_TIP = ["Capacity", "Overtime", "Load", "Utilization", "UtilizationWithOvertime", "FreeCapacity", "Overload"]
_CL_TIP = ["SupplyNo", "Source", "MaterialCode", "MaterialName", "ProductionQuantity", "CapacityUsage", "PeriodStart"]
def _row() -> dict:
    return {"columns": [{"field": "Code", "sub": "Name", "width": 15.5}]}


def _rule(field: str, op: str, value, tone: str) -> dict:
    return {"field": field, "condition": {"op": op, **({} if value is None else {"value": value})}, "color": color(tone)}


def _axis(source: str, **over) -> dict:
    base = {"source": source, "start": "PeriodStart", "end": "PeriodEnd", "look": "box", "fill": None, "height": 20, "stack": "below", "info": [],
            "weights": {}, "separator": "dot", "empty": "show", "tip": [], "color": {"type": "single", "color": color("indigo-500")}, "icons": [], "drag": False, "pane": 1, "width": 2}
    return {**base, **over}


def _resource_group() -> dict:
    fill = {"type": "rules", "color": color("status-risk"), "rules": [
        _rule("Utilization", "gt", 1.0, "status-over"), _rule("Utilization", "lt", 0.9, "indigo-300")]}
    by_source = {"type": "field", "field": "Source", "map": {"Plan": color("chart-1"), "Sipariş": color("chart-4")}}
    icons = [{"icon": "dot", "field": "IsFixed", "condition": {"op": "in", "values": [True]}},
             {"icon": "flag", "field": "IsManual", "condition": {"op": "in", "values": [True]}}]
    return {"row": _row(), "panes": "side", "focus": ["material", "pegging", "allocation"],
            "axes": [_axis(GROUP_PERIOD, look="fill", fill={"field": "Utilization", "direction": "vertical"}, pane=1, width=2, info=["Utilization"],
                           tip=_GP_TIP, color=fill),
                     _axis(CAPACITY_LOAD, pane=2, width=3, info=["SupplyNo", "MaterialCode"], weights={"SupplyNo": "bold"}, tip=_CL_TIP,
                           color=by_source, icons=icons, drag=True)]}
