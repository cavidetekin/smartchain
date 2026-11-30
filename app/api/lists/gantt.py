"""Gantt'ın kutu kaynakları, hazır ayarları ve Standart'ı (K-208; docs/12 "Gantt standardı").

- **Kutu kaynakları otomatiktir (demo 3):** satır tablosuna doğrudan bağı (hedefi satır tablosu olan ilişki alanı, `relations.REFS`) ve en az bir tarih
  alanı olan her liste kutu kaynağıdır. Tarih alanları listenin kendi tarih alanları ve birinci seviye ilişkili kayıtların tarih alanlarıdır; sistem
  tarihleri (son değişiklik zamanı gibi) girmez. Aynı tablonun ikinci listesi (ör. "· Geçerlilik") tekrar çıkmaz. Elle kayıtlı çiftler
  (`SPECIAL_LINKS`) yalnız doğrudan bağı olmayan özel ilişkiler içindir (ör. 8.4'te pegging üzerinden sipariş satırı – tedarik planı).
- **Hazır ayar:** ürünle gelen Gantt ayarı (`view.gantt` biçiminde). Renkler stil sisteminden (design-tokens.json) okunur; ısı haritası
  docs/12 doluluk skalasının renkleri ve eşikleridir (eşik ekranda yazan yuvarlanmış değere uygulanır). System owner düzenler (`adm.GanttPreset`);
  "Ürün varsayılanına dön" düzenlenmiş hâli siler; sürüm güncellemesi düzenlenmiş hâle dokunmaz. Düzenleme 8.2'de Kaynak doluluk sekmelerinde
  kullanılır; Planlama › Gantt'ta görünmez (demo 3: orada Standart'ı Admin şirket standardı olarak belirler).
- **Standart:** satır listesinin Gantt'ı açılınca kullanılan hazır ayar (Planlama › Gantt'ta ısı haritası).
"""
from dataclasses import dataclass
from functools import cache
from typing import Callable

from ..export.formats import color
from . import relations
from .definition import ListDefinition, columns

GROUP_PERIOD = "plan-resource-group-period"
CAPACITY_LOAD = "plan-capacity-load"
ROW_LISTS = ("master-resource-group",)        # Gantt'ın satır tablosu olabilen listeler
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
    return tuple(out) + SPECIAL_LINKS.get(row_list, ())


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
            "weights": {}, "tip": [], "color": {"type": "single", "color": color("indigo-500")}, "icons": [], "drag": False, "pane": 1, "width": 2}
    return {**base, **over}


def _heat_map() -> dict:
    # docs/12 doluluk skalası: < %40 · %40–69 · %70–89 · risk %90–100 · aşırı yük > %100 (kurallar sırayla; tutmayan risk rengindedir)
    scale = {"type": "rules", "color": color("occ-risk-bg"), "rules": [
        _rule("Utilization", "empty", None, "occ-low-bg"), _rule("Utilization", "gt", 1.0, "occ-over-bg"), _rule("Utilization", "lt", 0.4, "occ-low-bg"),
        _rule("Utilization", "lt", 0.7, "occ-normal-bg"), _rule("Utilization", "lt", 0.9, "occ-high-bg")]}
    return {"row": _row(), "panes": "stacked", "focus": [],
            "axes": [_axis(GROUP_PERIOD, height=30, info=["Utilization"], tip=_GP_TIP, color=scale)]}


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


@dataclass(frozen=True)
class Preset:
    title: str
    row_list: str
    build: Callable[[], dict]


# ürünle gelen hazır ayarlar (8.2'de Kaynak doluluk ekranının sekme içerikleri)
PRESETS: dict[str, Preset] = {
    "isi-haritasi": Preset("Isı haritası", "master-resource-group", _heat_map),
    "kaynak-grubu": Preset("Kaynak grubu", "master-resource-group", _resource_group),
}
# satır listesi → Standart'ın hazır ayarı (Gantt ilk açıldığında)
STANDARD = {"master-resource-group": "isi-haritasi"}


def product(name: str) -> dict:
    """Hazır ayarın ürün varsayılanı."""
    return PRESETS[name].build()
