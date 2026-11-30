"""Plan tablolarının listeleri (K-202, K-208): seçili senaryonun en son biten plan hesabından okunur (`app/planning/runs.py`).

Kaynak her istekte kurulur (dönem tablosu gibi, `source_factory`). İlişkili alanlar plan hesabının veri versiyonuyla çözülür (`plan=True`;
liste servisi sorgu kurucuya o versiyonu geçirir). Senaryonun biten planı yoksa liste boştur.

8.1'de dört liste (Gantt'ın kaynak grubu satırındaki kutu kaynakları, K-208; demo 3'ten sonra kutu kaynakları otomatik); öteki plan tabloları kendi
ekranlarının adımında eklenir:
- **Kaynak grubu × dönem (plan):** kapasite (kapasite hesabından), ek mesai, yük, doluluk, ek mesaili doluluk, boş kapasite, aşım (K-204 e).
- **Kapasite yükleri:** tedarik planı kaydı × kaynak grubu × dönem yük satırları, tedarik planı kaydının alanlarıyla.
- **Ek mesai planı:** kaynak grubu × dönem planlanan ek mesai.
- **Plan uyarıları:** uyarı kodu ve adı (uyarı kataloğundan), değer, mesaj, dönem ve bağlı kayıtlar (K-206).
"""
import sqlalchemy as sa

from app.params.catalog import WARNINGS
from app.planning import runs
from db.models import metadata

from . import relations
from .definition import ListDefinition, SourceContext
from .period_tables import PERIOD_FIELDS, PERIOD_LABELS, PERIOD_NOTES, PERIOD_ORDER, PERIOD_TYPES, _resource_group_source, skeleton

PLAN_FUNCTION = 43   # plan ekranlarını okuma yetkisi (menüdeki plan ekranlarıyla aynı fonksiyon; 8.6'da yeniden ele alınır, K-207)
NO_PLAN = -1


def _plan(ctx: SourceContext) -> tuple[int, int | None]:
    return runs.latest(ctx.session, ctx.scenario_id) or (NO_PLAN, None)


def _valid(t: sa.FromClause, version: int | None) -> sa.ColumnElement:
    if version is None:
        return t.c.VersionTo.is_(None)
    return sa.and_(t.c.VersionFrom <= version, sa.or_(t.c.VersionTo.is_(None), t.c.VersionTo >= version))


# --- Kaynak grubu × dönem (plan) --------------------------------------------------------------------------------------------------------
_GP_MASTER = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "LocationCode": sa.Unicode(50), "ResourceGroupCode": sa.Unicode(50),
              "ResourceGroupName": sa.Unicode(200), "CapacityUnit": sa.Unicode(20)}
_GP_VALUES = {"Capacity": sa.Numeric(18, 4), "Overtime": sa.Numeric(18, 4), "Load": sa.Numeric(18, 4), "Utilization": sa.Numeric(18, 6),
              "UtilizationWithOvertime": sa.Numeric(18, 6), "FreeCapacity": sa.Numeric(18, 4), "Overload": sa.Numeric(18, 4), "OvertimeLimit": sa.Numeric(18, 4)}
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
    cap = sa.func.coalesce(pt.c.AvailableCapacity, 0)
    load, extra = sa.func.coalesce(ld.c.q, 0), sa.func.coalesce(ot.c.q, 0)

    def ratio(denominator):
        return sa.cast(sa.case((denominator > 0, sa.cast(load, sa.Float) / sa.cast(denominator, sa.Float)), else_=sa.null()), sa.Numeric(18, 6))

    def positive(expr):
        return sa.cast(sa.case((expr > 0, expr), else_=0), sa.Numeric(18, 4))

    cols = [pt.c[n] for n in (*_GP_MASTER, *PERIOD_FIELDS)] + [
        sa.cast(cap, sa.Numeric(18, 4)).label("Capacity"), sa.cast(extra, sa.Numeric(18, 4)).label("Overtime"), sa.cast(load, sa.Numeric(18, 4)).label("Load"),
        ratio(cap).label("Utilization"), ratio(cap + extra).label("UtilizationWithOvertime"), positive(cap - load).label("FreeCapacity"),
        positive(load - cap - extra).label("Overload"), pt.c.OvertimeLimit]
    joined = (pt.outerjoin(ld, sa.and_(ld.c.g == pt.c.ResourceGroupId, ld.c.s == pt.c.PeriodStart))
              .outerjoin(ot, sa.and_(ot.c.g == pt.c.ResourceGroupId, ot.c.s == pt.c.PeriodStart)))
    return sa.select(*cols).select_from(joined).subquery("gp")


_GP_CAPACITY = ("Capacity", "Overtime", "Load", "FreeCapacity", "Overload", "OvertimeLimit")   # grubun kapasite biriminde
PLAN_RESOURCE_GROUP_PERIODS = ListDefinition(
    name="plan-resource-group-period",
    table="planning.CapacityLoad",
    fields=("LocationCode", "ResourceGroupCode", "ResourceGroupName", "CapacityUnit", *PERIOD_FIELDS, *_GP_VALUES),
    default_visible=("LocationCode", "ResourceGroupCode", "ResourceGroupName", "Period", "Capacity", "Overtime", "Load", "Utilization",
                     "UtilizationWithOvertime", "FreeCapacity", "Overload"),
    default_sort=(("ResourceGroupCode", "asc"), ("PeriodStart", "asc")),
    server_values=frozenset({"LocationCode", "ResourceGroupCode", "CapacityUnit", "PeriodType", "Period", "Week", "Month", "Quarter", "Year"}),
    title="Kaynak grubu × dönem (plan)", file_slug="kaynak-grubu-donem-plan", function=PLAN_FUNCTION,
    decimals={"Utilization": 1, "UtilizationWithOvertime": 1},
    unit_field="CapacityUnit", unit_decimals=frozenset(_GP_CAPACITY),
    percent=frozenset({"Utilization", "UtilizationWithOvertime"}),
    aggregates={"Capacity": "sum", "Overtime": "sum", "Load": "sum", "Utilization": "wavg", "UtilizationWithOvertime": "wavg", "FreeCapacity": "sum",
                "Overload": "sum", "OvertimeLimit": "sum"},
    aggregate_weights={"Utilization": "Capacity", "UtilizationWithOvertime": "Capacity"},
    versioned=False, plan=True,
    source=skeleton(_GP_TYPES, "gp"), source_factory=_group_period_source,
    labels={"LocationCode": "Lokasyon", "ResourceGroupCode": "Kaynak grubu", "ResourceGroupName": "Kaynak grubu adı", "CapacityUnit": "Kapasite birimi",
            **PERIOD_LABELS, "Capacity": "Kapasite", "Overtime": "Ek mesai", "Load": "Yük", "Utilization": "Doluluk",
            "UtilizationWithOvertime": "Ek mesaili doluluk", "FreeCapacity": "Boş kapasite", "Overload": "Aşım", "OvertimeLimit": "Ek mesai limiti"},
    notes={**PERIOD_NOTES,
           "Capacity": "Kullanılabilir kapasite (duruş düşülmüş); kapasite hesabından",
           "Overtime": "Planlanan ek mesai (Ek mesai planı)",
           "Load": "Kapasite yüklerinin dönem toplamı",
           "Utilization": "Yük ÷ kapasite",
           "UtilizationWithOvertime": "Yük ÷ (kapasite + ek mesai)",
           "FreeCapacity": "Kapasite − yük; eksiye düşmez",
           "Overload": "Yük − kapasite − ek mesai; eksiye düşmez",
           "OvertimeLimit": "Çalışılabilir gün × günlük ek mesai limiti"},
    key_fields=("ResourceGroupId", "PeriodStart", "PeriodEnd"),
    related_table=relations.register_links("plan:resource-group-period", (("ResourceGroupId", "Kaynak grubu"),)),
    order_by=PERIOD_ORDER, period=("ResourceGroupId", "PeriodStart"),
    chart_value="Utilization",
)


# --- Kapasite yükleri ----------------------------------------------------------------------------------------------------------------------
_CL_TYPES = {"Id": sa.BigInteger(), "ResourceGroupId": sa.BigInteger(), "ResourceGroupCode": sa.Unicode(50), "PlannedSupplyId": sa.BigInteger(),
             "SupplyNo": sa.Unicode(30), "SupplyType": sa.Unicode(15), "Source": sa.Unicode(10), "MaterialId": sa.BigInteger(), "MaterialCode": sa.Unicode(50),
             "MaterialName": sa.Unicode(200), "ProductionQuantity": sa.Numeric(18, 4), "Uom": sa.Unicode(10), "UnitUsage": sa.Numeric(18, 6),
             "CapacityUsage": sa.Numeric(18, 4), "CapacityUnit": sa.Unicode(10), "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(),
             "IsSubcontract": sa.Boolean(), "IsFixed": sa.Boolean(), "IsManual": sa.Boolean(), "IsCustomAllocated": sa.Boolean(),
             "AllocationLevel": sa.Unicode(10), "AllocationKey": sa.Unicode(60)}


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
            supply.c.IsFixed, supply.c.IsManual, supply.c.IsCustomAllocated, supply.c.AllocationLevel, supply.c.AllocationKey]
    return sa.select(*cols).select_from(joined).where(loads.c.PlanRunId == run).subquery("cl")


_supply = metadata.tables["planning.PlannedSupply"].c
PLAN_CAPACITY_LOADS = ListDefinition(
    name="plan-capacity-load",
    table="planning.CapacityLoad",
    fields=("ResourceGroupCode", "SupplyNo", "SupplyType", "Source", "MaterialCode", "MaterialName", "ProductionQuantity", "Uom", "UnitUsage", "CapacityUsage",
            "CapacityUnit", "PeriodStart", "PeriodEnd", "IsSubcontract", "IsFixed", "IsManual", "IsCustomAllocated", "AllocationLevel", "AllocationKey"),
    default_visible=("ResourceGroupCode", "SupplyNo", "Source", "MaterialCode", "MaterialName", "ProductionQuantity", "UnitUsage", "CapacityUsage", "PeriodStart"),
    default_sort=(("PeriodStart", "asc"), ("ResourceGroupCode", "asc"), ("SupplyNo", "asc")),
    server_values=frozenset({"ResourceGroupCode", "SupplyType", "Source", "MaterialCode", "CapacityUnit", "AllocationLevel"}),
    title="Kapasite yükleri", file_slug="kapasite-yukleri", function=PLAN_FUNCTION,
    decimals={"ProductionQuantity": 2, "UnitUsage": 4, "CapacityUsage": 2},
    aggregates={"ProductionQuantity": "sum", "CapacityUsage": "sum"},
    versioned=False, plan=True,
    source=skeleton(_CL_TYPES, "cl"), source_factory=_capacity_load_source,
    labels={"ResourceGroupId": "Kaynak grubu (kayıt)", "ResourceGroupCode": "Kaynak grubu", "SupplyNo": "No", "SupplyType": "Tür", "Source": "Kaynak", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı",
            "ProductionQuantity": "Üretim adedi", "Uom": "Birim", "UnitUsage": "Birim kullanım", "CapacityUsage": "Kapasite kullanımı",
            "CapacityUnit": "Kapasite birimi", "PeriodStart": "Başlangıç", "PeriodEnd": "Bitiş", "IsSubcontract": "Fason", "IsFixed": "Sabitlendi",
            "IsManual": "Elle değiştirildi", "IsCustomAllocated": "Özel alokasyon", "AllocationLevel": "Alokasyon seviyesi", "AllocationKey": "Alokasyon anahtarı"},
    values={"SupplyType": list(_supply.SupplyType.info["values"]), "Source": list(_supply.Source.info["values"]),
            "AllocationLevel": list(_supply.AllocationLevel.info["values"])},
    key_fields=("ResourceGroupId", "PlannedSupplyId", "MaterialId", "PeriodStart"),
    filter_only=("ResourceGroupId",),   # Gantt'ta kaynak grubu × dönem kutusunun ayrıntısı bu grubun yüklerini süzer (K-208)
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

PLAN_TABLES = (PLAN_RESOURCE_GROUP_PERIODS, PLAN_CAPACITY_LOADS, PLAN_OVERTIME, PLAN_WARNINGS)
