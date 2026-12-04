"""Hazır görünümler (K-213; docs/12 "Hazır görünüm"): ürünle gelen, adı olan görünümler.

Ürün varsayılanı burada, kurucu işlevle (istek anında kurulur; seçili senaryonun parametrelerini okuyabilir). System owner'ın düzenlediği hâli
`adm.ViewPreset`'te, bütün görünüm içeriği olarak (kolonlar, filtre, sıralama, Gantt, pivot, grafik). Sürüm güncellemesi ürün varsayılanını
değiştirir, düzenlenmiş hâle dokunmaz.

Hazır görünümü olan kapsamda (`listed`) seçicinin başında hazır görünümler durur, kullanıcının varsayılanı yoksa ilki açılır. Seçicide olmayan
hazır görünümler de vardır: "Isı haritası" Planlama › Gantt'ın Standart'ındaki Gantt'tır; "Kaynak grubu" 8.8'e kalır (K-213 madde 2).

Isı haritasının renkleri Gantt ayarlarının koşullu kurallarıdır (K-213 madde 4): sınırlar senaryonun uyarı eşiklerinden (Aşırı yük, Düşük doluluk;
ilk dolu kademe) ve satırın Doluluk eşiğinden (grubun hedef doluluğu; yoksa %90) okunur; tanımsızsa %100 ve %40.
"""
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Callable

from sqlalchemy.orm import Session

from ..export.formats import color
from . import gantt as g

OVERLOAD_DEFAULT, LOW_DEFAULT, NORMAL_LIMIT, PIVOT_RISK = 1.0, 0.4, 0.7, 0.9
GANTT_SCOPE, UTILIZATION_SCOPE = "gantt", "kaynak-doluluk"
CAPACITY_SCOPE, SUMMARY_SCOPE, CHART_SCOPE, PERIOD_SCOPE = "kapasite-doluluk", "doluluk-ozet", "doluluk-grafik", "doluluk-donem"
ROW_LIST, PERIOD_LIST, SUMMARY_LIST = "master-resource-group", "plan-resource-group-period", "plan-resource-group-summary"


@dataclass(frozen=True)
class PresetContext:
    session: Session | None
    scenario_id: int | None


@dataclass(frozen=True)
class Preset:
    name: str
    title: str
    list: str
    scope: str
    build: Callable[[PresetContext], dict]
    listed: bool = True      # kapsamın seçicisinde görünür

    @property
    def key(self) -> str:
        return f"{self.list}#{self.scope}"


def thresholds(ctx: PresetContext) -> tuple[float, float]:
    """Senaryonun aşırı yük ve düşük doluluk eşikleri (oran): uyarı eşiklerinin ilk dolu kademesi; aktif değilse ya da yoksa sabit kademe."""
    over, low = OVERLOAD_DEFAULT, LOW_DEFAULT
    if ctx.session is None or ctx.scenario_id is None:
        return over, low
    from app.params import service as params
    for w in params.warning_thresholds(ctx.session, ctx.scenario_id):
        first = next((w[t] for t in ("Low", "Medium", "High", "Critical") if w[t] is not None), None)
        if first is None:
            continue
        ratio = float(Decimal(str(first)) / 100)
        if w["Code"] == "CAP_OVERLOAD":
            over = ratio
        elif w["Code"] == "CAP_LOW_LOAD":
            low = ratio
    return over, low


def heat_rules(field: str, over: float, low: float) -> dict:
    """Doluluk kuralları (sırayla ilk tutan): boş · aşırı yük · düşük · normal · eşiğin altı; tutmayan (≥ Doluluk eşiği) risk renginde."""
    return {"type": "rules", "color": color("status-risk"), "rules": [
        g._rule(field, "empty", None, "lead-50"),
        g._rule(field, "gt", over, "status-over"),
        g._rule(field, "lt", low, "lead-100"),
        g._rule(field, "lt", NORMAL_LIMIT, "indigo-100"),
        {"field": field, "condition": {"op": "lt", "field_ref": "UtilizationThreshold"}, "color": color("indigo-300")},
    ]}


def _gantt_view(gantt: dict) -> dict:
    """Satır tablosu Kaynak grubu olan görünüm: tabloda kod ve ad, Gantt açık."""
    return {"v": 1, "columns": [{"field": "Code", "width": None}, {"field": "Name", "width": None}], "pinned": 0, "sort": [], "filters": [],
            "group_by": [], "aggregates": {}, "rules": [], "gantt": {**gantt, "open": True, "period": None}}


_TIP = [*g._GP_TIP, "UtilizationThreshold"]


def heat_map(field: str) -> Callable[[PresetContext], dict]:
    def build(ctx: PresetContext) -> dict:
        over, low = thresholds(ctx)
        gantt = {"row": g._row(), "panes": "stacked", "focus": [],
                 "axes": [g._axis(g.GROUP_PERIOD, height=30, info=[field], tip=_TIP, color=heat_rules(field, over, low))]}
        return _gantt_view(gantt)
    return build


def _resource_group(_ctx: PresetContext) -> dict:
    return _gantt_view(g._resource_group())


# --- Kaynak doluluk › Kapasite doluluk ve detay (8.2b, c) ----------------------------------------------------------------------------------
_PERIOD_COLUMNS = ["LocationCode", "ResourceGroupCode", "ResourceGroupName", "Period", "Capacity", "Overtime", "Load", "Utilization",
                   "UtilizationWithOvertime", "FreeCapacity", "Overload"]


def _utilization_rules(over: float) -> list[dict]:
    """Pivot hücresinde doluluk rozeti (K-211, K-213): > aşırı yük eşiği kiremit, > %90 hardal (hücrede satırın eşiği bilinmez, sabit)."""
    return [{"id": "asim", "enabled": True, "condition": {"op": "gt", "value": over}, "format": {"fill": color("status-over"), "paint": "badge"}},
            {"id": "risk", "enabled": True, "condition": {"op": "gt", "value": PIVOT_RISK}, "format": {"fill": color("status-risk"), "paint": "badge"}}]


_PERCENT_DECIMALS = 1   # yüzde değerler listedeki ve ısı haritasındaki gibi tek ondalık (pivotun ağırlıklı ortalaması varsayılan 2)


def _value(i: int, field: str, fn: str = "sum", weight: str | None = None, rules: list | None = None) -> dict:
    percent = field in ("Utilization", "UtilizationWithOvertime", "Efficiency")
    return {"id": f"d{i}", "field": field, "fn": fn, **({"weight": weight} if weight else {}), **({"rules": rules} if rules else {}),
            **({"decimals": _PERCENT_DECIMALS} if percent else {})}


def _list_view(columns: list[str], filters: list | None = None, **parts) -> dict:
    return {"v": 1, "columns": [{"field": f, "width": None} for f in columns], "pinned": 0, "sort": [], "filters": filters or [], "group_by": [],
            "aggregates": {}, "rules": [], **parts}


def _pivot(rows: list[str], columns: list[str], values: list[dict], on: str = "rows", sort: dict | None = None) -> dict:
    return {"v": 1, "open": True, "rows": [{"field": f} for f in rows], "columns": [{"field": f} for f in columns], "values": values, "values_on": on,
            "totals": {"rows": False, "columns": False, "subtotals": False}, "sort": sort or {"by": "name", "dir": "asc"}}


def _capacity_standard(ctx: PresetContext) -> dict:
    over, _low = thresholds(ctx)
    return _list_view(_PERIOD_COLUMNS, pivot=_pivot(["ResourceGroupCode"], ["Period"], [
        _value(1, "Capacity"), _value(2, "Load"), _value(3, "Utilization", "wavg", "Capacity", _utilization_rules(over))]))


def _capacity_detailed(ctx: PresetContext) -> dict:
    """Kapasite yönetiminin dönem değerleri ve plan değerleri (pivotta en çok 8 değer)."""
    over, _low = thresholds(ctx)
    return _list_view(_PERIOD_COLUMNS, pivot=_pivot(["ResourceGroupCode"], ["Period"], [
        _value(1, "ResourceCount", "last"), _value(2, "Downtime"), _value(3, "Efficiency", "wavg", "TotalCapacity"), _value(4, "TotalCapacity"),
        _value(5, "Capacity"), _value(6, "Overtime"), _value(7, "Load"), _value(8, "Utilization", "wavg", "Capacity", _utilization_rules(over))]))


def _bottlenecks(ctx: PresetContext) -> dict:
    """Darboğaz olan grup × dönemler (Darboğaz = Evet), doluluğa göre azalan."""
    over, _low = thresholds(ctx)
    return _list_view(_PERIOD_COLUMNS, filters=[{"field": "IsBottleneck", "op": "in", "values": [True]}], pivot=_pivot(
        ["ResourceGroupCode", "Period"], [], [_value(1, "Utilization", "wavg", "Capacity", _utilization_rules(over)), _value(2, "UtilizationWithOvertime", "wavg", "Capacity"),
                                              _value(3, "Capacity"), _value(4, "Overtime"), _value(5, "Load"), _value(6, "Overload")],
        on="columns", sort={"by": "d1", "dir": "desc"}))


def _detail_chart(_ctx: PresetContext) -> dict:
    """Detayın grafiği, yalnız saat (K-213 madde 6): Yük sütun; Kapasite ve Kapasite + ek mesai basamak çizgi; tam ekran (tablo gizli)."""
    return _list_view(_PERIOD_COLUMNS, chart={
        "v": 1, "open": True, "kind": "xy", "layout": "full", "height": 0.45, "x": {"field": "Period", "bucket": None}, "order": "name",
        "series": [{"id": "yuk", "field": "Load", "fn": "sum", "type": "bar"},
                   {"id": "kapasite", "field": "Capacity", "fn": "sum", "type": "step"},
                   {"id": "ekmesai", "field": "CapacityWithOvertime", "fn": "sum", "type": "step", "line": "dashed"}]})


def _detail_periods(ctx: PresetContext) -> dict:
    """Detayın dönem özeti: değerler satırda, dönemler sütunda."""
    over, _low = thresholds(ctx)
    return _list_view(_PERIOD_COLUMNS, pivot=_pivot(["ResourceGroupCode"], ["Period"], [
        _value(1, "Capacity"), _value(2, "Overtime"), _value(3, "Load"), _value(4, "Utilization", "wavg", "Capacity", _utilization_rules(over)),
        _value(5, "UtilizationWithOvertime", "wavg", "Capacity"), _value(6, "FreeCapacity"), _value(7, "Overload")]))


# --- Malzeme planı (8.3, K-214) ------------------------------------------------------------------------------------------------------------
MP_ROW_LIST, MP_PERIOD_LIST, MP_PEGGING_LIST = "plan-material-summary", "plan-material-period", "plan-pegging"
STOCK_SCOPE, MATERIAL_SCOPE, MATERIAL_SUMMARY_SCOPE = "stok-haritasi", "malzeme-durumu", "malzeme-ozet"
MATERIAL_CHART_SCOPE, MATERIAL_PERIOD_SCOPE, MATERIAL_PEGGING_SCOPE = "malzeme-grafik", "malzeme-donem", "malzeme-pegging"
_MP_COLUMNS = ["LocationCode", "MaterialCode", "MaterialName", "Period", "OpeningStock", "TotalSupply", "TotalRequirement", "ClosingStock", "SafetyStock",
               "RemainingRequirement", "HasShortage"]
_STOCK_TIP = ["OpeningStock", "TotalSupply", "TotalRequirement", "ClosingStock", "SafetyStock", "RemainingRequirement"]


def stock_rules() -> dict:
    """Stok haritasının renkleri (K-214 madde 5; sırayla ilk tutan): eksi stok ya da kalan ihtiyaç kiremit · güvenlik stoğu açığı hardal · sıfır stok çok açık
    nötr · ötekiler açık indigo."""
    return {"type": "rules", "color": color("indigo-100"), "rules": [
        g._rule("ClosingStock", "lt", 0, "status-over"),
        g._rule("RemainingRequirement", "gt", 0, "status-over"),
        g._rule("SafetyStockShortfall", "gt", 0, "status-risk"),
        g._rule("ClosingStock", "eq", 0, "lead-50"),
    ]}


def _stock_map(_ctx: PresetContext) -> dict:
    """Stok haritası: satır Özet listesi (malzeme), kutu malzeme × dönem; kutuda Dönem sonu stok."""
    gantt = {"row": {"columns": [{"field": "MaterialCode", "sub": "MaterialName", "width": 15.5}]}, "panes": "stacked", "focus": [],
             "axes": [g._axis(MP_PERIOD_LIST, height=30, info=["ClosingStock"], tip=_STOCK_TIP, color=stock_rules())]}
    return {"v": 1, "columns": [{"field": "MaterialCode", "width": None}, {"field": "MaterialName", "width": None}], "pinned": 0, "sort": [], "filters": [],
            "group_by": [], "aggregates": {}, "rules": [], "gantt": {**gantt, "open": True, "period": None}}


def _negative_badge() -> list[dict]:
    return [{"id": "eksi", "enabled": True, "condition": {"op": "lt", "value": 0}, "format": {"fill": color("status-over"), "paint": "badge"}}]


def _mp_values(fields: list[str]) -> list[dict]:
    from .plan_material import MP_AGGREGATES
    return [{"id": f"d{i}", "field": f, "fn": MP_AGGREGATES.get(f, "sum"), **({"rules": _negative_badge()} if f == "ClosingStock" else {})}
            for i, f in enumerate(fields, 1)]


def _detailed_fields() -> list[str]:
    from .plan_material import QUANTITIES
    return list(QUANTITIES)


def _material_standard(_ctx: PresetContext) -> dict:
    return _list_view(_MP_COLUMNS, pivot=_pivot(["MaterialCode"], ["Period"], _mp_values(["TotalSupply", "TotalRequirement", "ClosingStock"])))


def _material_detailed(_ctx: PresetContext) -> dict:
    """Bütün değer alanları, denklem sırasıyla (pivotta en çok 40 değer, K-214)."""
    return _list_view(_MP_COLUMNS, pivot=_pivot(["MaterialCode"], ["Period"], _mp_values(_detailed_fields())))


def _shortages(_ctx: PresetContext) -> dict:
    """Eksik olan malzeme × dönemler (Eksik = Evet), dönem sırasıyla."""
    return _list_view(_MP_COLUMNS, filters=[{"field": "HasShortage", "op": "in", "values": [True]}], pivot=_pivot(
        ["MaterialCode", "Period"], [], _mp_values(["ClosingStock", "RemainingRequirement", "SafetyStockShortfall", "TotalSupply", "TotalRequirement"]),
        on="columns"))


def _material_chart(_ctx: PresetContext) -> dict:
    """Detayın grafiği: Toplam tedarik ve Toplam ihtiyaç sütun; Dönem sonu stok çizgi; Güvenlik stoğu kesikli çizgi."""
    return _list_view(_MP_COLUMNS, chart={
        "v": 1, "open": True, "kind": "xy", "layout": "full", "height": 0.45, "x": {"field": "Period", "bucket": None}, "order": "name",
        "series": [{"id": "tedarik", "field": "TotalSupply", "fn": "sum", "type": "bar"},
                   {"id": "ihtiyac", "field": "TotalRequirement", "fn": "sum", "type": "bar"},
                   {"id": "stok", "field": "ClosingStock", "fn": "sum", "type": "line"},
                   {"id": "guvenlik", "field": "SafetyStock", "fn": "sum", "type": "line", "line": "dashed"}]})


def _material_periods(_ctx: PresetContext) -> dict:
    """Detayın dönem özeti: bütün değerler satırda, dönemler sütunda."""
    return _list_view(_MP_COLUMNS, pivot=_pivot(["MaterialCode"], ["Period"], _mp_values(_detailed_fields())))


_PEG_COLUMNS = ["SupplyMovementType", "SupplyDocumentNo", "SupplyPeriod", "DemandMovementType", "DemandDocumentNo", "DemandPeriod", "Quantity", "Uom",
                "ConsumingMaterialCode", "RootOrderNo", "IsFromGeneral"]


def _single_level(_ctx: PresetContext) -> dict:
    return _list_view(_PEG_COLUMNS)


def _tree(_ctx: PresetContext) -> dict:
    """Ağaç (K-214): Üst bağa göre; malzeme ve seviye başta."""
    return _list_view(["MaterialCode", "Level", *_PEG_COLUMNS], tree="ust-bag")


# --- Talep karşılama (8.4, K-216) ------------------------------------------------------------------------------------------------------------
DM_ROW_LIST, DEMAND_LIST, FULFILLMENT_LIST = "plan-demand-material", "plan-planned-demand", "plan-demand-fulfillment"
CUSTOMER_LIST, PROJECT_LIST = "plan-demand-customer", "plan-demand-project"
FULFILLMENT_MAP_SCOPE, ORDER_SCOPE, FORECAST_SCOPE = "karsilama-haritasi", "talep-siparis", "talep-tahmin"
CUSTOMER_SCOPE, PROJECT_SCOPE, FULFILLMENT_SCOPE, DEMAND_PEGGING_SCOPE = "talep-musteri", "talep-proje", "karsilama-detayi", "talep-pegging"
_FULFILL_TIP = ["OnTimeFulfilled", "LateFulfilled", "DueDemand", "RemainingDemand", "LateDemand", "Demand"]


def fulfillment_rules() -> dict:
    """Karşılama haritasının renkleri (K-216; sırayla ilk tutan): karşılanmayan talep kiremit · geciken karşılama ya da sonra karşılanacak talep hardal ·
    talep ya da erken karşılama yeşil. Talep ve karşılama yoksa kutu çizilmez (eksende "Boş kutuyu çizme")."""
    return {"type": "rules", "color": color("lead-100"), "rules": [
        g._rule("RemainingDemand", "gt", 0, "status-over"),
        g._rule("LateFulfilled", "gt", 0, "status-risk"),
        g._rule("LateDemand", "gt", 0, "status-risk"),
        g._rule("DueDemand", "gt", 0, "status-ok"),
        g._rule("OnTimeFulfilled", "gt", 0, "status-ok"),
    ]}


def _fulfillment_map(_ctx: PresetContext) -> dict:
    """Karşılama haritası: satır talep özeti (malzeme), kutu malzeme × dönem; kutuda Zamanında / Geciken / Talep."""
    gantt = {"row": {"columns": [{"field": "MaterialCode", "sub": "MaterialName", "width": 15.5}]}, "panes": "stacked", "focus": [],
             "axes": [g._axis(MP_PERIOD_LIST, height=30, info=["OnTimeFulfilled", "LateFulfilled", "DueDemand"], separator="slash", empty="hide",
                              tip=_FULFILL_TIP, color=fulfillment_rules())]}
    return {"v": 1, "columns": [{"field": "MaterialCode", "width": None}, {"field": "MaterialName", "width": None}], "pinned": 0, "sort": [], "filters": [],
            "group_by": [], "aggregates": {}, "rules": [], "gantt": {**gantt, "open": True, "period": None}}


def _badge(rid: str, field: str, values: list[str], tone: str) -> dict:
    return {"id": rid, "field": field, "enabled": True, "condition": {"op": "in", "values": values}, "format": {"fill": color(tone), "paint": "badge"}}


def _positive(rid: str, field: str, tone: str) -> dict:
    return {"id": rid, "field": field, "enabled": True, "condition": {"op": "gt", "value": 0},
            "format": {"fill": color(f"{tone}-bg"), "color": color(f"{tone}-text")}}


def demand_rules() -> list[dict]:
    """Talep satırlarının durum renkleri (K-216): Durum rozeti; Geciken > 0 hardal, Karşılanmayan > 0 kiremit hücre."""
    return [_badge("karsilanmayan", "Status", ["Karşılanmayan", "Kısmen karşılanmayan"], "status-over"),
            _badge("geciken", "Status", ["Geciken"], "status-risk"),
            _badge("zamaninda", "Status", ["Zamanında"], "status-ok"),
            _badge("dahil-degil", "Status", ["Plana dahil değil"], "lead-100"),
            _positive("geciken-miktar", "LateQuantity", "status-risk"),
            _positive("karsilanmayan-miktar", "UnmetQuantity", "status-over")]


# Durum ve miktarlar başta: tablo ekrana sığmadığında da görünür (görsel kontrol)
_ORDER_COLUMNS = ["OrderNo", "LineNo", "MaterialCode", "CustomerCode", "DueDate", "Status", "DemandQuantity", "FulfilledQuantity", "OnTimeQuantity", "LateQuantity",
                  "UnmetQuantity", "OnTimePct", "DelayPeriods", "LastFulfillmentPeriod", "DuePeriod", "DemandType", "ProjectCode", "MaterialName", "Uom"]
_FORECAST_COLUMNS = [c for c in _ORDER_COLUMNS if c not in ("OrderNo", "LineNo")]


def _orders(_ctx: PresetContext) -> dict:
    return _list_view(_ORDER_COLUMNS, rules=demand_rules())


def _forecasts(_ctx: PresetContext) -> dict:
    return _list_view(_FORECAST_COLUMNS, rules=demand_rules())


def _owner_view(code: str, name: str) -> Callable[[PresetContext], dict]:
    def build(_ctx: PresetContext) -> dict:
        return _list_view([code, name, "OrderQuantity", "ForecastQuantity", "DemandQuantity", "FulfilledQuantity", "OnTimeQuantity", "LateQuantity",
                           "UnmetQuantity", "OnTimePct", "DemandCount", "Uom"],
                          rules=[_positive("geciken-miktar", "LateQuantity", "status-risk"), _positive("karsilanmayan-miktar", "UnmetQuantity", "status-over")])
    return build


def _fulfillments(_ctx: PresetContext) -> dict:
    return _list_view(["OrderNo", "LineNo", "DemandType", "CustomerCode", "ProjectCode", "MaterialCode", "Period", "DuePeriod", "Quantity", "Uom", "Status",
                       "DelayPeriods"], rules=[_badge("geciken", "Status", ["Geciken"], "status-risk"), _badge("zamaninda", "Status", ["Zamanında"], "status-ok")])


PRESETS: dict[str, Preset] = {p.name: p for p in (
    # Satır listesinin Gantt standardı: Standart'tan Gantt kipine geçince (seçicide hazır görünüm yok; Planlama › Gantt ekranı K-213 ile kalktı)
    Preset("isi-haritasi", "Isı haritası", ROW_LIST, GANTT_SCOPE, heat_map("Utilization"), listed=False),
    Preset("kaynak-grubu", "Kaynak grubu", ROW_LIST, GANTT_SCOPE, _resource_group, listed=False),   # 8.8 Kaynak bazlı planlama için
    # Kaynak doluluk › Isı haritası (8.2a)
    Preset("doluluk", "Doluluk", ROW_LIST, UTILIZATION_SCOPE, heat_map("Utilization")),
    Preset("ek-mesaili-doluluk", "Ek mesaili doluluk", ROW_LIST, UTILIZATION_SCOPE, heat_map("UtilizationWithOvertime")),
    # Kaynak doluluk › Kapasite doluluk (8.2b)
    Preset("standart", "Standart", PERIOD_LIST, CAPACITY_SCOPE, _capacity_standard),
    Preset("detayli", "Detaylı", PERIOD_LIST, CAPACITY_SCOPE, _capacity_detailed),
    Preset("darbogazlar", "Darboğazlar", PERIOD_LIST, CAPACITY_SCOPE, _bottlenecks),
    # Kaynak doluluk › detay (8.2c)
    Preset("saat", "Saat", PERIOD_LIST, CHART_SCOPE, _detail_chart),
    Preset("donem-ozeti", "Dönem özeti", PERIOD_LIST, PERIOD_SCOPE, _detail_periods),
    # Malzeme planı (8.3, K-214)
    Preset("stok-gantt", "Stok", MP_ROW_LIST, GANTT_SCOPE, _stock_map, listed=False),
    Preset("stok", "Stok", MP_ROW_LIST, STOCK_SCOPE, _stock_map),
    Preset("malzeme-standart", "Standart", MP_PERIOD_LIST, MATERIAL_SCOPE, _material_standard),
    Preset("malzeme-detayli", "Detaylı", MP_PERIOD_LIST, MATERIAL_SCOPE, _material_detailed),
    Preset("eksikler", "Eksikler", MP_PERIOD_LIST, MATERIAL_SCOPE, _shortages),
    Preset("stok-grafigi", "Stok", MP_PERIOD_LIST, MATERIAL_CHART_SCOPE, _material_chart),
    Preset("malzeme-donem-ozeti", "Dönem özeti", MP_PERIOD_LIST, MATERIAL_PERIOD_SCOPE, _material_periods),
    Preset("tek-seviye", "Tek seviye", MP_PEGGING_LIST, MATERIAL_PEGGING_SCOPE, _single_level),
    Preset("agac", "Ağaç", MP_PEGGING_LIST, MATERIAL_PEGGING_SCOPE, _tree),
    # Talep karşılama (8.4, K-216)
    Preset("karsilama-gantt", "Karşılama", DM_ROW_LIST, GANTT_SCOPE, _fulfillment_map, listed=False),
    Preset("karsilama", "Karşılama", DM_ROW_LIST, FULFILLMENT_MAP_SCOPE, _fulfillment_map),
    Preset("talep-siparis-standart", "Standart", DEMAND_LIST, ORDER_SCOPE, _orders),
    Preset("talep-tahmin-standart", "Standart", DEMAND_LIST, FORECAST_SCOPE, _forecasts),
    Preset("talep-musteri-standart", "Standart", CUSTOMER_LIST, CUSTOMER_SCOPE, _owner_view("CustomerCode", "CustomerName")),
    Preset("talep-proje-standart", "Standart", PROJECT_LIST, PROJECT_SCOPE, _owner_view("ProjectCode", "ProjectName")),
    Preset("karsilama-detayi", "Standart", FULFILLMENT_LIST, FULFILLMENT_SCOPE, _fulfillments),
    Preset("talep-agac", "Ağaç", MP_PEGGING_LIST, DEMAND_PEGGING_SCOPE, _tree),
    Preset("talep-tek-seviye", "Tek seviye", MP_PEGGING_LIST, DEMAND_PEGGING_SCOPE, _single_level),
)}
# satır listesi → Gantt standardının hazır görünümü
GANTT_STANDARD = {ROW_LIST: "isi-haritasi", MP_ROW_LIST: "stok-gantt", DM_ROW_LIST: "karsilama-gantt"}
# kapsam → o kapsamı kullanabilen listeler (Gantt standardının `gantt` kapsamı Gantt'ı olan her satır listesindedir)
SCOPES: dict[str, frozenset[str]] = {UTILIZATION_SCOPE: frozenset({ROW_LIST}), CAPACITY_SCOPE: frozenset({PERIOD_LIST}), SUMMARY_SCOPE: frozenset({SUMMARY_LIST}),
                                     CHART_SCOPE: frozenset({PERIOD_LIST}), PERIOD_SCOPE: frozenset({PERIOD_LIST}),
                                     STOCK_SCOPE: frozenset({MP_ROW_LIST}), MATERIAL_SCOPE: frozenset({MP_PERIOD_LIST}),
                                     MATERIAL_SUMMARY_SCOPE: frozenset({MP_ROW_LIST}), MATERIAL_CHART_SCOPE: frozenset({MP_PERIOD_LIST}),
                                     MATERIAL_PERIOD_SCOPE: frozenset({MP_PERIOD_LIST}), MATERIAL_PEGGING_SCOPE: frozenset({MP_PEGGING_LIST}),
                                     FULFILLMENT_MAP_SCOPE: frozenset({DM_ROW_LIST}), ORDER_SCOPE: frozenset({DEMAND_LIST}),
                                     FORECAST_SCOPE: frozenset({DEMAND_LIST}), CUSTOMER_SCOPE: frozenset({CUSTOMER_LIST}),
                                     PROJECT_SCOPE: frozenset({PROJECT_LIST}), FULFILLMENT_SCOPE: frozenset({FULFILLMENT_LIST}),
                                     DEMAND_PEGGING_SCOPE: frozenset({MP_PEGGING_LIST})}


# Eklenen sekmenin kapsamı (K-223): `sekme-<ScreenTab.Id>`; tek hazır görünümü aynı adla ("Standart"), ürün varsayılanı listenin ürün Standart'ı.
TAB_SCOPE = re.compile(r"^sekme-[1-9][0-9]{0,9}$")
TAB_PRESET_TITLE = "Standart"


def is_tab_scope(scope: str | None) -> bool:
    return bool(scope) and bool(TAB_SCOPE.match(scope))


def _tab_standard(list_name: str) -> Callable[[PresetContext], dict]:
    def build(ctx: PresetContext) -> dict:
        from ..repositories.lists import list_labels
        from . import LISTS
        from .definition import ADDITIONAL
        defn = next(d for d in LISTS if d.name == list_name)
        fields = list(defn.default_visible) or list(defn.fields[:1])
        if any(ADDITIONAL.match(f) for f in fields):   # etiketsiz ek alan listede yok (K-88): görünüm açılırken uyarıyla atılmasın
            labeled = list_labels(ctx.session, defn.table_name, defn.name) if ctx.session is not None else {}
            fields = [f for f in fields if not ADDITIONAL.match(f) or f in labeled] or list(defn.fields[:1])
        return _list_view(fields, **({"pivot": dict(defn.standard_pivot)} if defn.standard_pivot else {}))
    return build


def tab_preset(list_name: str, name: str) -> Preset | None:
    """Eklenen sekmenin hazır görünümü (ad = kapsam = `sekme-<id>`); sekmenin varlığını görünüm servisi doğrular."""
    return Preset(name, TAB_PRESET_TITLE, list_name, name, _tab_standard(list_name)) if is_tab_scope(name) else None


def listed(key: str) -> list[Preset]:
    """Kapsamın seçicideki hazır görünümleri, sırasıyla."""
    list_name, _, scope = key.partition("#")
    tab = tab_preset(list_name, scope)
    if tab is not None:
        return [tab]
    return [p for p in PRESETS.values() if p.listed and p.key == key]


def product(name: str, ctx: PresetContext) -> dict:
    """Hazır görünümün ürün varsayılanı (bütün görünüm içeriği)."""
    return PRESETS[name].build(ctx)
