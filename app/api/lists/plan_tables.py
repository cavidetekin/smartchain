"""Plan tablolarının listeleri (K-202, K-208): seçili senaryonun en son biten plan hesabından okunur (`app/planning/runs.py`).

Kaynak her istekte kurulur (dönem tablosu gibi, `source_factory`). İlişkili alanlar plan hesabının veri versiyonuyla çözülür (`plan=True`;
liste servisi sorgu kurucuya o versiyonu geçirir). Senaryonun biten planı yoksa liste boştur.

8.1'de dört liste (Gantt'ın kaynak grubu satırındaki kutu kaynakları, K-208; demo 3'ten sonra kutu kaynakları otomatik); öteki plan tabloları kendi
ekranlarının adımında eklenir:
- **Kaynak grubu × dönem (plan):** kapasite (kapasite hesabından), ek mesai, yük, doluluk, ek mesaili doluluk, boş kapasite, aşım (K-204 e);
  Doluluk eşiği (grubun hedef doluluğu, Model kısıtları; yoksa %90), Darboğaz, Kapasite + ek mesai ve Kapasite yönetiminin dönem alanları (K-213).
- **Kaynak grubu özeti (plan):** grup başına bir satır, planın bütün dönemleri; oranlar toplamlardan; en dolu dönem, aşan ve darboğaz dönem sayısı (K-213).
- **Kapasite yükleri:** tedarik planı kaydı × kaynak grubu × dönem yük satırları, tedarik planı kaydının alanlarıyla.
- **Ek mesai planı:** kaynak grubu × dönem planlanan ek mesai.
- **Plan uyarıları:** uyarı kodu ve adı (uyarı kataloğundan), değer, mesaj, dönem ve bağlı kayıtlar (K-206).
"""
import sqlalchemy as sa

from app.modelconstraints import resolved_sql as constraint_sql
from app.params.catalog import WARNINGS
from app.periods import cache as period_cache
from app.planning import runs
from db.models import metadata

from . import relations
from .definition import ListDefinition, SourceContext
from .period_tables import (PERIOD_FIELDS, PERIOD_LABELS, PERIOD_NOTES, PERIOD_ORDER, PERIOD_TYPES, RESOURCE_GROUP_PERIODS as CAPACITY_PERIODS,
                            _VALUES as CAPACITY_VALUES, _resource_group_source, skeleton)

PLAN_FUNCTION = 43   # plan ekranlarını okuma yetkisi (menüdeki plan ekranlarıyla aynı fonksiyon; 8.6'da yeniden ele alınır, K-207)
NO_PLAN = -1


def _plan(ctx: SourceContext) -> tuple[int, int | None]:
    """Okunacak plan hesabı: bağlamda verilmişse o (karşılaştırmanın B tarafı, K-225), yoksa senaryonun en son biten planı."""
    if ctx.plan_run is not None:
        return ctx.plan_run
    return runs.latest(ctx.session, ctx.scenario_id) or (NO_PLAN, None)


def _valid(t: sa.FromClause, version: int | None) -> sa.ColumnElement:
    if version is None:
        return t.c.VersionTo.is_(None)
    return sa.and_(t.c.VersionFrom <= version, sa.or_(t.c.VersionTo.is_(None), t.c.VersionTo >= version))


# --- Kaynak grubu × dönem (plan) --------------------------------------------------------------------------------------------------------
_GP_MASTER = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "LocationCode": sa.Unicode(50), "ResourceGroupCode": sa.Unicode(50),
              "ResourceGroupName": sa.Unicode(200), "CapacityUnit": sa.Unicode(20)}
_GP_VALUES = {"Capacity": sa.Numeric(18, 4), "Overtime": sa.Numeric(18, 4), "Load": sa.Numeric(18, 4), "Utilization": sa.Numeric(18, 6),
              "UtilizationWithOvertime": sa.Numeric(18, 6), "FreeCapacity": sa.Numeric(18, 4), "Overload": sa.Numeric(18, 4), "OvertimeLimit": sa.Numeric(18, 4),
              "UtilizationThreshold": sa.Numeric(18, 6), "CapacityWithOvertime": sa.Numeric(18, 4), "IsBottleneck": sa.Boolean()}
# Kapasite yönetiminin dönem alanları (dönem tablosundan; Detaylı pivot, K-213): tanım, etiket ve varsayılan hesaplama Kapasite yönetimindekiyle aynı
_CAP_FIELDS = ("ResourceCount", "WorkingDays", "Downtime", "WorkableDays", "AvgDailyCapacity", "TotalDailyCapacity", "Efficiency", "TotalCapacity",
               "RemainingOvertimeMonth", "RemainingOvertimeYear")
_GP_VALUES.update({f: CAPACITY_VALUES[f] for f in _CAP_FIELDS})
THRESHOLD_DEFAULT = 0.9   # hedef doluluğu tanımsız grubun Doluluk eşiği (K-213)


def _targets(ctx: SourceContext) -> sa.FromClause:
    """Senaryonun Model kısıtlarındaki hedef doluluk, kaynak grubu başına (K-189 çözümlemesi)."""
    sid, base = ctx.scenario_id, None
    if ctx.session is not None and sid is not None:
        found = ctx.session.execute(sa.text("SELECT Id, IsBase, FollowsBase FROM param.ScenarioDefinition WHERE Id = :s"), {"s": sid}).mappings().first()
        base = period_cache.base_of(ctx.session, found) if found else None
    return (sa.text(constraint_sql()).bindparams(sid=sid if sid is not None else -1, base=base)
            .columns(ResourceGroupId=sa.BigInteger(), TargetUtilizationPct=sa.Numeric(6, 2)).subquery("gp_target"))
_GP_TYPES = {**_GP_MASTER, **PERIOD_TYPES, **_GP_VALUES}


def _group_period_source(ctx: SourceContext) -> sa.FromClause:
    """Kaynak grubu × senaryonun dönemleri: kapasite, kapasite hesabının dönem tablosundan (K-184); yük ve ek mesai plan hesabından."""
    pt = _resource_group_source(ctx)
    run, _version = _plan(ctx)
    loads, overtime = metadata.tables["planning.CapacityLoad"], metadata.tables["planning.PlannedOvertime"]
    ld = (sa.select(loads.c.ResourceGroupId.label("g"), loads.c.PeriodStart.label("s"), sa.func.sum(loads.c.CapacityUsage).label("q"))
          .where(loads.c.PlanRunId == run).group_by(loads.c.ResourceGroupId, loads.c.PeriodStart).subquery("gp_load"))
    ot = (sa.select(overtime.c.ResourceGroupId.label("g"), overtime.c.PeriodStart.label("s"), sa.func.sum(overtime.c.Overtime).label("q"))
          .where(overtime.c.PlanRunId == run).group_by(overtime.c.ResourceGroupId, overtime.c.PeriodStart).subquery("gp_overtime"))
    tg = _targets(ctx)
    threshold = sa.cast(sa.func.coalesce(tg.c.TargetUtilizationPct / 100.0, THRESHOLD_DEFAULT), sa.Numeric(18, 6))
    cap = sa.func.coalesce(pt.c.AvailableCapacity, 0)
    load, extra = sa.func.coalesce(ld.c.q, 0), sa.func.coalesce(ot.c.q, 0)

    def ratio(denominator):
        return sa.cast(sa.case((denominator > 0, sa.cast(load, sa.Float) / sa.cast(denominator, sa.Float)), else_=sa.null()), sa.Numeric(18, 6))

    def positive(expr):
        return sa.cast(sa.case((expr > 0, expr), else_=0), sa.Numeric(18, 4))

    cols = [pt.c[n] for n in (*_GP_MASTER, *PERIOD_FIELDS)] + [
        sa.cast(cap, sa.Numeric(18, 4)).label("Capacity"), sa.cast(extra, sa.Numeric(18, 4)).label("Overtime"), sa.cast(load, sa.Numeric(18, 4)).label("Load"),
        ratio(cap).label("Utilization"), ratio(cap + extra).label("UtilizationWithOvertime"), positive(cap - load).label("FreeCapacity"),
        positive(load - cap - extra).label("Overload"), pt.c.OvertimeLimit,
        threshold.label("UtilizationThreshold"), sa.cast(cap + extra, sa.Numeric(18, 4)).label("CapacityWithOvertime"),
        # Darboğaz (K-213): doluluk ≥ Doluluk eşiği ya da ek mesai > 0
        sa.cast(sa.case((sa.or_(extra > 0, sa.and_(cap > 0, sa.cast(load, sa.Float) >= sa.cast(cap, sa.Float) * threshold)), 1), else_=0), sa.Boolean()).label("IsBottleneck"),
        *(pt.c[f] for f in _CAP_FIELDS)]
    joined = (pt.outerjoin(ld, sa.and_(ld.c.g == pt.c.ResourceGroupId, ld.c.s == pt.c.PeriodStart))
              .outerjoin(ot, sa.and_(ot.c.g == pt.c.ResourceGroupId, ot.c.s == pt.c.PeriodStart))
              .outerjoin(tg, tg.c.ResourceGroupId == pt.c.ResourceGroupId))
    return sa.select(*cols).select_from(joined).subquery("gp")


_GP_CAPACITY = ("Capacity", "Overtime", "Load", "FreeCapacity", "Overload", "OvertimeLimit", "CapacityWithOvertime", "AvgDailyCapacity", "TotalDailyCapacity",
                "TotalCapacity")   # grubun kapasite biriminde
PLAN_RESOURCE_GROUP_PERIODS = ListDefinition(
    name="plan-resource-group-period",
    table="planning.CapacityLoad",
    fields=("LocationCode", "ResourceGroupCode", "ResourceGroupName", "CapacityUnit", *PERIOD_FIELDS, *_GP_VALUES),
    default_visible=("LocationCode", "ResourceGroupCode", "ResourceGroupName", "Period", "Capacity", "Overtime", "Load", "Utilization",
                     "UtilizationWithOvertime", "FreeCapacity", "Overload"),
    default_sort=(("ResourceGroupCode", "asc"), ("PeriodStart", "asc")),
    server_values=frozenset({"LocationCode", "ResourceGroupCode", "CapacityUnit", "PeriodType", "Period", "Week", "Month", "Quarter", "Year"}),
    title="Kaynak grubu × dönem (plan)", file_slug="kaynak-grubu-donem-plan", function=PLAN_FUNCTION,
    decimals={"Utilization": 1, "UtilizationWithOvertime": 1, "UtilizationThreshold": 1, **{f: d for f, d in CAPACITY_PERIODS.decimals.items() if f in _CAP_FIELDS}},
    unit_field="CapacityUnit", unit_decimals=frozenset(_GP_CAPACITY),
    percent=frozenset({"Utilization", "UtilizationWithOvertime", "UtilizationThreshold", "Efficiency"}),
    aggregates={"Capacity": "sum", "Overtime": "sum", "Load": "sum", "Utilization": "wavg", "UtilizationWithOvertime": "wavg", "FreeCapacity": "sum",
                "Overload": "sum", "OvertimeLimit": "sum", "UtilizationThreshold": "avg", "CapacityWithOvertime": "sum",
                **{f: fn for f, fn in CAPACITY_PERIODS.aggregates.items() if f in _CAP_FIELDS}},
    aggregate_weights={"Utilization": "Capacity", "UtilizationWithOvertime": "Capacity", "Efficiency": "TotalCapacity"},
    versioned=False, plan=True,
    source=skeleton(_GP_TYPES, "gp"), source_factory=_group_period_source,
    labels={"LocationCode": "Lokasyon", "ResourceGroupCode": "Kaynak grubu", "ResourceGroupName": "Kaynak grubu adı", "CapacityUnit": "Kapasite birimi",
            **PERIOD_LABELS, "Capacity": "Kapasite", "Overtime": "Ek mesai", "Load": "Yük", "Utilization": "Doluluk",
            "UtilizationWithOvertime": "Ek mesaili doluluk", "FreeCapacity": "Boş kapasite", "Overload": "Aşım", "OvertimeLimit": "Ek mesai limiti",
            "UtilizationThreshold": "Doluluk eşiği", "CapacityWithOvertime": "Kapasite + ek mesai", "IsBottleneck": "Darboğaz",
            **{f: CAPACITY_PERIODS.labels[f] for f in _CAP_FIELDS}},
    notes={**PERIOD_NOTES, **{f: CAPACITY_PERIODS.notes[f] for f in _CAP_FIELDS},
           "CapacityWithOvertime": "Kapasite + planlanan ek mesai",
           "IsBottleneck": "Doluluk ≥ Doluluk eşiği ya da ek mesai > 0 (K-213)",
           "Capacity": "Kullanılabilir kapasite (duruş düşülmüş); kapasite hesabından",
           "Overtime": "Planlanan ek mesai (Ek mesai planı)",
           "Load": "Kapasite yüklerinin dönem toplamı",
           "Utilization": "Yük ÷ kapasite",
           "UtilizationWithOvertime": "Yük ÷ (kapasite + ek mesai)",
           "FreeCapacity": "Kapasite − yük; eksiye düşmez",
           "Overload": "Yük − kapasite − ek mesai; eksiye düşmez",
           "OvertimeLimit": "Çalışılabilir gün × günlük ek mesai limiti",
           "UtilizationThreshold": "Grubun hedef doluluğu (Model kısıtları); tanımsızsa %90. Isı haritasının risk rengi ve Darboğaz bu eşikle (K-213)"},
    key_fields=("ResourceGroupId", "PeriodStart", "PeriodEnd"),
    related_table=relations.register_links("plan:resource-group-period", (("ResourceGroupId", "Kaynak grubu"),)),
    order_by=PERIOD_ORDER, period=("ResourceGroupId", "PeriodStart"),
    chart_value="Utilization",
    compare_key=("ResourceGroupId", "PeriodStart"),
)


# --- Kaynak grubu özeti (plan; K-213) ------------------------------------------------------------------------------------------------------
_GS_TYPES = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "LocationCode": sa.Unicode(50), "ResourceGroupCode": sa.Unicode(50),
             "ResourceGroupName": sa.Unicode(200), "CapacityUnit": sa.Unicode(20), "Capacity": sa.Numeric(18, 4), "Overtime": sa.Numeric(18, 4),
             "Load": sa.Numeric(18, 4), "Utilization": sa.Numeric(18, 6), "UtilizationWithOvertime": sa.Numeric(18, 6), "FreeCapacity": sa.Numeric(18, 4),
             "Overload": sa.Numeric(18, 4), "PeakPeriod": sa.Unicode(40), "PeakUtilization": sa.Numeric(18, 6), "OverPeriods": sa.Integer(),
             "BottleneckPeriods": sa.Integer()}


def _group_summary_source(ctx: SourceContext) -> sa.FromClause:
    """Kaynak grubu başına planın bütün dönemleri: toplamlar, oranlar toplamlardan, en dolu dönem (eşitlikte erken olan), aşan ve darboğaz dönem sayısı."""
    gp = _group_period_source(ctx)
    rank = sa.func.row_number().over(partition_by=gp.c.ResourceGroupId,
                                     order_by=(sa.case((gp.c.Utilization.is_(None), 1), else_=0), gp.c.Utilization.desc(), gp.c.PeriodStart))
    ranked = sa.select(gp, rank.label("rn")).subquery("gs_r")
    cap, extra, load = sa.func.sum(ranked.c.Capacity), sa.func.sum(ranked.c.Overtime), sa.func.sum(ranked.c.Load)

    def ratio(denominator):
        return sa.cast(sa.case((denominator > 0, sa.cast(load, sa.Float) / sa.cast(denominator, sa.Float)), else_=sa.null()), sa.Numeric(18, 6))

    peak = sa.case((ranked.c.rn == 1, ranked.c.Utilization))
    cols = [ranked.c.ResourceGroupId.label("Id"), ranked.c.ResourceGroupId, sa.func.min(ranked.c.LocationCode).label("LocationCode"),
            sa.func.min(ranked.c.ResourceGroupCode).label("ResourceGroupCode"), sa.func.min(ranked.c.ResourceGroupName).label("ResourceGroupName"),
            sa.func.min(ranked.c.CapacityUnit).label("CapacityUnit"),
            sa.cast(cap, sa.Numeric(18, 4)).label("Capacity"), sa.cast(extra, sa.Numeric(18, 4)).label("Overtime"), sa.cast(load, sa.Numeric(18, 4)).label("Load"),
            ratio(cap).label("Utilization"), ratio(cap + extra).label("UtilizationWithOvertime"),
            sa.cast(sa.func.sum(ranked.c.FreeCapacity), sa.Numeric(18, 4)).label("FreeCapacity"), sa.cast(sa.func.sum(ranked.c.Overload), sa.Numeric(18, 4)).label("Overload"),
            sa.func.max(sa.case((sa.and_(ranked.c.rn == 1, ranked.c.Utilization.is_not(None)), ranked.c.Period))).label("PeakPeriod"),
            sa.cast(sa.func.max(peak), sa.Numeric(18, 6)).label("PeakUtilization"),
            sa.func.sum(sa.case((ranked.c.Utilization > 1, 1), else_=0)).label("OverPeriods"),
            sa.func.sum(sa.case((ranked.c.IsBottleneck == sa.true(), 1), else_=0)).label("BottleneckPeriods")]
    return sa.select(*cols).group_by(ranked.c.ResourceGroupId).subquery("gs")


_GS_CAPACITY = ("Capacity", "Overtime", "Load", "FreeCapacity", "Overload")
PLAN_RESOURCE_GROUP_SUMMARY = ListDefinition(
    name="plan-resource-group-summary",
    table="planning.CapacityLoad",
    fields=("LocationCode", "ResourceGroupCode", "ResourceGroupName", "CapacityUnit", "Capacity", "Overtime", "Load", "Utilization", "UtilizationWithOvertime",
            "FreeCapacity", "Overload", "PeakPeriod", "PeakUtilization", "OverPeriods", "BottleneckPeriods"),
    default_visible=("ResourceGroupCode", "ResourceGroupName", "Capacity", "Overtime", "Load", "Utilization", "UtilizationWithOvertime", "FreeCapacity",
                     "Overload", "PeakPeriod", "PeakUtilization", "OverPeriods", "BottleneckPeriods"),
    default_sort=(("ResourceGroupCode", "asc"),),
    server_values=frozenset({"LocationCode", "ResourceGroupCode", "CapacityUnit", "PeakPeriod"}),
    title="Kaynak grubu özeti (plan)", file_slug="kaynak-grubu-ozeti-plan", function=PLAN_FUNCTION,
    decimals={"Utilization": 1, "UtilizationWithOvertime": 1, "PeakUtilization": 1},
    unit_field="CapacityUnit", unit_decimals=frozenset(_GS_CAPACITY),
    percent=frozenset({"Utilization", "UtilizationWithOvertime", "PeakUtilization"}),
    aggregates={"Capacity": "sum", "Overtime": "sum", "Load": "sum", "Utilization": "wavg", "UtilizationWithOvertime": "wavg", "FreeCapacity": "sum",
                "Overload": "sum", "PeakUtilization": "max", "OverPeriods": "sum", "BottleneckPeriods": "sum"},
    aggregate_weights={"Utilization": "Capacity", "UtilizationWithOvertime": "Capacity"},
    versioned=False, plan=True,
    source=skeleton(_GS_TYPES, "gs"), source_factory=_group_summary_source,
    labels={"LocationCode": "Lokasyon", "ResourceGroupCode": "Kaynak grubu", "ResourceGroupName": "Kaynak grubu adı", "CapacityUnit": "Kapasite birimi",
            "Capacity": "Kapasite", "Overtime": "Ek mesai", "Load": "Yük", "Utilization": "Doluluk", "UtilizationWithOvertime": "Ek mesaili doluluk",
            "FreeCapacity": "Boş kapasite", "Overload": "Aşım", "PeakPeriod": "En dolu dönem", "PeakUtilization": "En yüksek doluluk",
            "OverPeriods": "Aşan dönem sayısı", "BottleneckPeriods": "Darboğaz dönem sayısı"},
    notes={"Capacity": "Planın bütün dönemlerinin kapasitesi", "Utilization": "Toplam yük ÷ toplam kapasite",
           "UtilizationWithOvertime": "Toplam yük ÷ (toplam kapasite + toplam ek mesai)", "FreeCapacity": "Dönemlerin boş kapasitesinin toplamı",
           "Overload": "Dönemlerin aşımının toplamı", "PeakPeriod": "Doluluğu en yüksek dönem (eşitlikte erken olan)",
           "OverPeriods": "Doluluğu %100'ü aşan dönem sayısı", "BottleneckPeriods": "Darboğaz olan dönem sayısı (doluluk ≥ Doluluk eşiği ya da ek mesai > 0)"},
    key_fields=("ResourceGroupId",),
    related_table=relations.register_links("plan:resource-group-summary", (("ResourceGroupId", "Kaynak grubu"),)),
    chart_value="Utilization",
    compare_key=("ResourceGroupId",),
)


# --- Kapasite yükleri ----------------------------------------------------------------------------------------------------------------------
_CL_TYPES = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "ResourceGroupCode": sa.Unicode(50), "PlannedSupplyId": sa.BigInteger(),
             "SupplyNo": sa.Unicode(30), "SupplyType": sa.Unicode(15), "Source": sa.Unicode(10), "MaterialId": sa.BigInteger(), "MaterialCode": sa.Unicode(50),
             "MaterialName": sa.Unicode(200), "ProductionQuantity": sa.Numeric(18, 4), "Uom": sa.Unicode(10), "UnitUsage": sa.Numeric(18, 6),
             "CapacityUsage": sa.Numeric(18, 4), "CapacityUnit": sa.Unicode(10), "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(),
             "IsSubcontract": sa.Boolean(), "IsFixed": sa.Boolean(), "IsManual": sa.Boolean(), "IsCustomAllocated": sa.Boolean(),
             "AllocationLevel": sa.Unicode(10), "AllocationKey": sa.Unicode(60), "PeriodKey": sa.Unicode(10)}


def _capacity_load_source(ctx: SourceContext) -> sa.FromClause:
    """Plan hesabının yük satırları, tedarik planı kaydının alanlarıyla; kaynak grubu ve malzeme plan hesabının veri versiyonundan."""
    run, version = _plan(ctx)
    loads, supply = metadata.tables["planning.CapacityLoad"], metadata.tables["planning.PlannedSupply"]
    group, material = metadata.tables["core.ResourceGroup"].alias("cl_g"), metadata.tables["core.Material"].alias("cl_m")
    joined = (loads.join(supply, supply.c.Id == loads.c.PlannedSupplyId)
              .outerjoin(group, sa.and_(group.c.Id == loads.c.ResourceGroupId, _valid(group, version)))
              .outerjoin(material, sa.and_(material.c.Id == loads.c.MaterialId, _valid(material, version))))
    cols = [loads.c.Id, loads.c.ResourceGroupId, group.c.Code.label("ResourceGroupCode"), loads.c.PlannedSupplyId, supply.c.SupplyNo, supply.c.SupplyType,
            supply.c.Source, loads.c.MaterialId, material.c.Code.label("MaterialCode"), material.c.Name.label("MaterialName"), loads.c.ProductionQuantity,
            supply.c.Uom, loads.c.UnitUsage, loads.c.CapacityUsage, loads.c.CapacityUnit, loads.c.PeriodStart, loads.c.PeriodEnd, supply.c.IsSubcontract,
            supply.c.IsFixed, supply.c.IsManual, supply.c.IsCustomAllocated, supply.c.AllocationLevel, supply.c.AllocationKey,
            # Dönem anahtarı: dönem başının ISO tarihi (yyyy-mm-dd; stil 23); birden çok dönem tek liste filtresinde (K-213 madde 12)
            sa.func.convert(sa.literal_column("NVARCHAR(10)"), loads.c.PeriodStart, 23).label("PeriodKey")]
    return sa.select(*cols).select_from(joined).where(loads.c.PlanRunId == run).subquery("cl")


_supply = metadata.tables["planning.PlannedSupply"].c
PLAN_CAPACITY_LOADS = ListDefinition(
    name="plan-capacity-load",
    table="planning.CapacityLoad",
    fields=("ResourceGroupCode", "SupplyNo", "SupplyType", "Source", "MaterialCode", "MaterialName", "ProductionQuantity", "Uom", "UnitUsage", "CapacityUsage",
            "CapacityUnit", "PeriodStart", "PeriodEnd", "IsSubcontract", "IsFixed", "IsManual", "IsCustomAllocated", "AllocationLevel", "AllocationKey"),
    default_visible=("ResourceGroupCode", "SupplyNo", "Source", "MaterialCode", "MaterialName", "ProductionQuantity", "UnitUsage", "CapacityUsage", "PeriodStart"),
    default_sort=(("PeriodStart", "asc"), ("ResourceGroupCode", "asc"), ("SupplyNo", "asc")),
    server_values=frozenset({"ResourceGroupCode", "SupplyType", "Source", "MaterialCode", "CapacityUnit", "AllocationLevel", "PeriodKey"}),
    title="Kapasite yükleri", file_slug="kapasite-yukleri", function=PLAN_FUNCTION,
    decimals={"ProductionQuantity": 2, "UnitUsage": 4, "CapacityUsage": 2},
    aggregates={"ProductionQuantity": "sum", "CapacityUsage": "sum"},
    versioned=False, plan=True,
    source=skeleton(_CL_TYPES, "cl"), source_factory=_capacity_load_source,
    labels={"ResourceGroupId": "Kaynak grubu (kayıt)", "PeriodKey": "Dönem anahtarı", "ResourceGroupCode": "Kaynak grubu", "SupplyNo": "No", "SupplyType": "Tür", "Source": "Kaynak", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı",
            "ProductionQuantity": "Üretim adedi", "Uom": "Birim", "UnitUsage": "Birim kullanım", "CapacityUsage": "Kapasite kullanımı",
            "CapacityUnit": "Kapasite birimi", "PeriodStart": "Başlangıç", "PeriodEnd": "Bitiş", "IsSubcontract": "Fason", "IsFixed": "Sabitlendi",
            "IsManual": "Elle değiştirildi", "IsCustomAllocated": "Özel alokasyon", "AllocationLevel": "Alokasyon seviyesi", "AllocationKey": "Alokasyon anahtarı"},
    values={"SupplyType": list(_supply.SupplyType.info["values"]), "Source": list(_supply.Source.info["values"]),
            "AllocationLevel": list(_supply.AllocationLevel.info["values"])},
    key_fields=("ResourceGroupId", "PlannedSupplyId", "MaterialId", "PeriodStart"),
    filter_only=("ResourceGroupId", "PeriodKey"),   # Kaynak doluluk detayı: grubun yükleri, seçilen dönemler (K-208, K-213 madde 12)
    related_table=relations.register_links("plan:capacity-load", (("ResourceGroupId", "Kaynak grubu"), ("MaterialId", "Malzeme"))),
)

# --- Ek mesai planı ------------------------------------------------------------------------------------------------------------------------
_OT_TYPES = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "ResourceGroupCode": sa.Unicode(50), "ResourceGroupName": sa.Unicode(200),
             "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(), "Overtime": sa.Numeric(18, 4), "CapacityUnit": sa.Unicode(10)}


def _overtime_source(ctx: SourceContext) -> sa.FromClause:
    run, version = _plan(ctx)
    ot, group = metadata.tables["planning.PlannedOvertime"], metadata.tables["core.ResourceGroup"].alias("ot_g")
    joined = ot.outerjoin(group, sa.and_(group.c.Id == ot.c.ResourceGroupId, _valid(group, version)))
    cols = [ot.c.Id, ot.c.ResourceGroupId, group.c.Code.label("ResourceGroupCode"), group.c.Name.label("ResourceGroupName"), ot.c.PeriodStart,
            ot.c.PeriodEnd, ot.c.Overtime, ot.c.CapacityUnit]
    return sa.select(*cols).select_from(joined).where(ot.c.PlanRunId == run).subquery("ot")


PLAN_OVERTIME = ListDefinition(
    name="plan-overtime",
    table="planning.PlannedOvertime",
    fields=("ResourceGroupCode", "ResourceGroupName", "PeriodStart", "PeriodEnd", "Overtime", "CapacityUnit"),
    default_visible=("ResourceGroupCode", "ResourceGroupName", "PeriodStart", "PeriodEnd", "Overtime", "CapacityUnit"),
    default_sort=(("PeriodStart", "asc"), ("ResourceGroupCode", "asc")),
    server_values=frozenset({"ResourceGroupCode", "CapacityUnit"}),
    title="Ek mesai planı", file_slug="ek-mesai-plani", function=PLAN_FUNCTION,
    decimals={"Overtime": 2}, aggregates={"Overtime": "sum"},
    versioned=False, plan=True,
    source=skeleton(_OT_TYPES, "ot"), source_factory=_overtime_source,
    labels={"ResourceGroupId": "Kaynak grubu (kayıt)", "ResourceGroupCode": "Kaynak grubu", "ResourceGroupName": "Kaynak grubu adı",
            "PeriodStart": "Dönem başı", "PeriodEnd": "Dönem sonu", "Overtime": "Ek mesai", "CapacityUnit": "Kapasite birimi"},
    key_fields=("ResourceGroupId", "PeriodStart"),
    filter_only=("ResourceGroupId",),
    related_table=relations.register_links("plan:overtime", (("ResourceGroupId", "Kaynak grubu"),)),
    compare_key=("ResourceGroupId", "PeriodStart"),
)


# --- Plan uyarıları ------------------------------------------------------------------------------------------------------------------------
_PW_TYPES = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "MaterialId": sa.BigInteger(), "WarningCode": sa.Unicode(30),
             "WarningName": sa.Unicode(60), "Category": sa.Unicode(20), "ObjectType": sa.Unicode(20), "ResourceGroupCode": sa.Unicode(50),
             "MaterialCode": sa.Unicode(50), "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(), "Value": sa.Numeric(18, 4), "Message": sa.Unicode(400)}


def _warning_source(ctx: SourceContext) -> sa.FromClause:
    run, version = _plan(ctx)
    w = metadata.tables["planning.PlanWarning"]
    group, material = metadata.tables["core.ResourceGroup"].alias("pw_g"), metadata.tables["core.Material"].alias("pw_m")
    joined = (w.outerjoin(group, sa.and_(group.c.Id == w.c.ResourceGroupId, _valid(group, version)))
              .outerjoin(material, sa.and_(material.c.Id == w.c.MaterialId, _valid(material, version))))
    name = sa.case({x.code: x.label for x in WARNINGS}, value=w.c.WarningCode, else_=w.c.WarningCode)
    category = sa.case({x.code: x.category for x in WARNINGS}, value=w.c.WarningCode, else_=sa.null())
    cols = [w.c.Id, w.c.ResourceGroupId, w.c.MaterialId, w.c.WarningCode, name.label("WarningName"), category.label("Category"), w.c.ObjectType,
            group.c.Code.label("ResourceGroupCode"), material.c.Code.label("MaterialCode"), w.c.PeriodStart, w.c.PeriodEnd, w.c.Value, w.c.Message]
    return sa.select(*cols).select_from(joined).where(w.c.PlanRunId == run).subquery("pw")


PLAN_WARNINGS = ListDefinition(
    name="plan-warning",
    table="planning.PlanWarning",
    fields=("WarningCode", "WarningName", "Category", "ObjectType", "ResourceGroupCode", "MaterialCode", "PeriodStart", "PeriodEnd", "Value", "Message"),
    default_visible=("WarningName", "Category", "ResourceGroupCode", "MaterialCode", "PeriodStart", "Value", "Message"),
    default_sort=(("PeriodStart", "asc"), ("WarningCode", "asc")),
    server_values=frozenset({"WarningCode", "WarningName", "Category", "ObjectType", "ResourceGroupCode", "MaterialCode"}),
    title="Plan uyarıları", file_slug="plan-uyarilari", function=PLAN_FUNCTION,
    decimals={"Value": 2},
    versioned=False, plan=True,
    source=skeleton(_PW_TYPES, "pw"), source_factory=_warning_source,
    labels={"ResourceGroupId": "Kaynak grubu (kayıt)", "MaterialId": "Malzeme (kayıt)", "WarningCode": "Uyarı kodu", "WarningName": "Uyarı",
            "Category": "Grup", "ObjectType": "Nesne", "ResourceGroupCode": "Kaynak grubu", "MaterialCode": "Malzeme", "PeriodStart": "Dönem başı",
            "PeriodEnd": "Dönem sonu", "Value": "Değer", "Message": "Mesaj"},
    key_fields=("Id",),
    filter_only=("ResourceGroupId",),
    related_table=relations.register_links("plan:warning", (("ResourceGroupId", "Kaynak grubu"), ("MaterialId", "Malzeme"))),
)

PLAN_TABLES = (PLAN_RESOURCE_GROUP_PERIODS, PLAN_RESOURCE_GROUP_SUMMARY, PLAN_CAPACITY_LOADS, PLAN_OVERTIME, PLAN_WARNINGS)
