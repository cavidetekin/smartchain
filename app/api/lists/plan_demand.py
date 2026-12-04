"""Talep karşılama listeleri (K-216; geliştirme 8.4; ekran 33; docs/08 "Talep karşılama listeleri"): seçili senaryonun en son biten planından.

- **Talep özeti** (`plan-demand-material`): malzeme başına; Karşılama haritasının (Gantt) satır listesi. Yalnız plana dahil talepler.
- **Talep karşılama** (`plan-planned-demand`): `PlannedDemand` satırları (Sipariş ve Tahmin sekmeleri, Müşteri ve Proje detayı); plana dahil olmayanlar da.
  Hesaplanan alanlar: Zamanında oranı, Gecikme (dönem), Durum.
- **Müşteri** · **Proje** (`plan-demand-customer`, `plan-demand-project`): plana dahil, müşterisi (projesi) olan taleplerin toplamı.
- **Karşılama detayı** (`plan-demand-fulfillment`): `DemandFulfillment` satırları, talebin alanlarıyla.

Talep sayısı küçüktür (talep satırı başına bir kayıt): önbellek yok, `PlannedDemand` üzerinde anlık sorgu. Dönem alanları dönemin başlangıç
tarihidir (K-214 madde 14 g); Gecikme (dönem) senaryonun plan dönemleri sayılarak bulunur.
"""
import sqlalchemy as sa

from app.periods import periods as period_list
from db.models import metadata

from . import relations
from .definition import ListDefinition, SourceContext
from .period_tables import skeleton
from .plan_material import _key, _lit, _periods_json, _valid
from .plan_tables import PLAN_FUNCTION, _plan

D = sa.Numeric(18, 4)
R = sa.Numeric(18, 6)
FORECAST = "Tahmin"
ORDER_TYPES = ("Kesin sipariş", "Teklif", "Beklemedeki sipariş")
STATUS_OFF, STATUS_UNMET, STATUS_PARTIAL, STATUS_LATE, STATUS_ON_TIME = "Plana dahil değil", "Karşılanmayan", "Kısmen karşılanmayan", "Geciken", "Zamanında"
STATUSES = [STATUS_ON_TIME, STATUS_LATE, STATUS_PARTIAL, STATUS_UNMET, STATUS_OFF]
_d = metadata.tables["planning.PlannedDemand"]
DEMAND_TYPES = list(_d.c.DemandType.info["values"])


def _periods(ctx: SourceContext) -> list:
    return period_list.read(ctx.session, ctx.scenario_id, ctx.today) if ctx.session is not None and ctx.scenario_id is not None else []


def _ratio(part: str, whole: str) -> str:
    """Oran (yüzde gösterilir): pay ve payda toplamları; payda 0 ise boş."""
    return f"CAST(CAST({part} AS decimal(18,4)) / NULLIF({whole}, 0) AS decimal(18,6))"


def _delay(periods_src: str, due: str, until: str) -> str:
    """Vade dönemi ile karşılama dönemi arasındaki plan dönemi sayısı (zamanındaysa 0; karşılama yoksa boş)."""
    return (f"CASE WHEN {until} IS NULL OR {due} IS NULL THEN NULL ELSE (SELECT COUNT(*) FROM {periods_src} pp WHERE pp.[start] > {due} "
            f"AND pp.[start] <= {until}) END")


_SUMMARY = ("DemandQuantity", "FulfilledQuantity", "OnTimeQuantity", "LateQuantity", "UnmetQuantity")
_LABELS = {
    "LocationCode": "Lokasyon", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı", "Uom": "Birim", "DemandType": "Tür", "OrderNo": "Sipariş no",
    "LineNo": "Satır", "LineItemNo": "Alt satır", "CustomerCode": "Müşteri", "CustomerName": "Müşteri adı", "ProjectCode": "Proje",
    "ProjectName": "Proje adı", "DemandQuantity": "Talep miktarı", "DueDate": "Vade tarihi", "DuePeriod": "Vade dönemi", "PriorityGroup": "Öncelik grubu",
    "IsIncluded": "Plana dahil", "FulfilledQuantity": "Karşılanan", "OnTimeQuantity": "Zamanında", "LateQuantity": "Geciken", "UnmetQuantity": "Karşılanmayan",
    "FulfillmentPct": "Karşılama oranı (%)", "OnTimePct": "Zamanında oranı (%)", "LastFulfillmentPeriod": "Son karşılama dönemi",
    "DelayPeriods": "Gecikme (dönem)", "Status": "Durum", "DemandCount": "Talep sayısı", "LateCount": "Geciken talep sayısı",
    "UnmetCount": "Karşılanmayan talep sayısı", "FirstDueDate": "İlk vade tarihi", "OrderQuantity": "Sipariş miktarı", "ForecastQuantity": "Tahmin miktarı",
    "MaterialId": "Malzeme (kayıt)", "CustomerId": "Müşteri (kayıt)", "ProjectId": "Proje (kayıt)", "PlannedDemandId": "Talep (kayıt)",
    "Period": "Karşılama dönemi", "PeriodStart": "Başlangıç", "PeriodEnd": "Bitiş", "Quantity": "Miktar", "PeriodKey": "Dönem anahtarı",
}
_NOTES = {
    "DemandQuantity": "Siparişte açık miktar, tahminde tahmin miktarı", "FulfilledQuantity": "Planda karşılanan miktar (karşılama satırlarının toplamı)",
    "OnTimeQuantity": "Vade döneminde ya da önce karşılanan", "LateQuantity": "Vade döneminden sonra karşılanan",
    "UnmetQuantity": "Talep miktarı − karşılanan: planda karşılanmayan",
    "OnTimePct": "Zamanında ÷ talep miktarı", "FulfillmentPct": "Karşılanan ÷ talep miktarı",
    "DuePeriod": "Vade tarihinin düştüğü plan döneminin başlangıç tarihi", "LastFulfillmentPeriod": "Son karşılamanın döneminin başlangıç tarihi",
    "DelayPeriods": "Vade dönemi ile son karşılama dönemi arasındaki plan dönemi sayısı; zamanındaysa 0",
    "Status": "Plana dahil değil · Karşılanmayan (hiç karşılanmayan) · Kısmen karşılanmayan · Geciken · Zamanında",
    "LateCount": "Geciken miktarı olan talep sayısı", "UnmetCount": "Karşılanmayan miktarı olan talep sayısı",
    "OrderQuantity": "Kesin sipariş, teklif ve beklemedeki siparişlerin talep miktarı", "ForecastQuantity": "Tahminlerin talep miktarı",
}
_AGG = {**{c: "sum" for c in _SUMMARY}, "DemandCount": "sum", "LateCount": "sum", "UnmetCount": "sum", "OrderQuantity": "sum", "ForecastQuantity": "sum"}
_PCT = frozenset({"OnTimePct", "FulfillmentPct"})


def _sums(alias: str = "d") -> str:
    """Toplam satırlarının ortak parçası: miktarlar, oranlar ve sayılar."""
    a = alias
    return (f"SUM({a}.DemandQuantity) AS DemandQuantity, SUM(ISNULL({a}.FulfilledQuantity, 0)) AS FulfilledQuantity, "
            f"SUM(ISNULL({a}.OnTimeQuantity, 0)) AS OnTimeQuantity, SUM(ISNULL({a}.LateQuantity, 0)) AS LateQuantity, "
            f"SUM(ISNULL({a}.UnmetQuantity, 0)) AS UnmetQuantity, "
            f"{_ratio(f'SUM(ISNULL({a}.OnTimeQuantity, 0))', f'SUM({a}.DemandQuantity)')} AS OnTimePct, "
            f"{_ratio(f'SUM(ISNULL({a}.FulfilledQuantity, 0))', f'SUM({a}.DemandQuantity)')} AS FulfillmentPct, "
            f"COUNT(*) AS DemandCount, SUM(CASE WHEN {a}.LateQuantity > 0 THEN 1 ELSE 0 END) AS LateCount, "
            f"SUM(CASE WHEN {a}.UnmetQuantity > 0 THEN 1 ELSE 0 END) AS UnmetCount")


_SUM_TYPES = {**{c: D for c in _SUMMARY}, "OnTimePct": R, "FulfillmentPct": R, "DemandCount": sa.Integer(), "LateCount": sa.Integer(), "UnmetCount": sa.Integer()}


# --- Talep özeti (malzeme başına) ----------------------------------------------------------------------------------------------------------
_DM_TYPES = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "LocationCode": sa.Unicode(50), "MaterialCode": sa.Unicode(50),
             "MaterialName": sa.Unicode(200), "Uom": sa.Unicode(10), **_SUM_TYPES, "FirstDueDate": sa.Date(), "LastFulfillmentPeriod": sa.Date()}


def _material_source(ctx: SourceContext) -> sa.FromClause:
    run, version = _plan(ctx)
    text = f"""
SELECT d.MaterialId AS Id, d.MaterialId, MIN(loc.Code) AS LocationCode, MIN(m.Code) AS MaterialCode, MIN(m.Name) AS MaterialName,
       MIN(COALESCE(d.Uom, m.BaseUom)) AS Uom, {_sums()}, MIN(d.DueDate) AS FirstDueDate, MAX(d.LastFulfillmentPeriodStart) AS LastFulfillmentPeriod
FROM planning.PlannedDemand d
LEFT JOIN core.Material m ON m.Id = d.MaterialId AND {_valid('m', version)}
LEFT JOIN core.Location loc ON loc.Id = d.LocationId
WHERE d.PlanRunId = {int(run)} AND d.IsIncluded = 1
GROUP BY d.MaterialId"""
    return sa.text(text).columns(*[sa.column(n, t) for n, t in _DM_TYPES.items()]).subquery("pdm")


PLAN_DEMAND_MATERIAL = ListDefinition(
    name="plan-demand-material",
    table="core.Material",   # Gantt'ın satır tablosu (kutular MaterialId ile bağlanır); etiketler tanımdan
    fields=("LocationCode", "MaterialCode", "MaterialName", "Uom", *_SUMMARY, "OnTimePct", "FulfillmentPct", "DemandCount", "LateCount", "UnmetCount",
            "FirstDueDate", "LastFulfillmentPeriod"),
    default_visible=("MaterialCode", "MaterialName", "DemandQuantity", "FulfilledQuantity", "OnTimeQuantity", "LateQuantity", "UnmetQuantity", "OnTimePct",
                     "DemandCount", "FirstDueDate", "LastFulfillmentPeriod", "Uom"),
    # karşılanmayanı ve geciken çok olan üstte (K-216)
    default_sort=(("UnmetQuantity", "desc"), ("LateQuantity", "desc"), ("MaterialCode", "asc")),
    server_values=frozenset({"LocationCode", "MaterialCode", "Uom"}),
    title="Talep özeti", file_slug="talep-ozeti", function=PLAN_FUNCTION,
    decimals={"OnTimePct": 1, "FulfillmentPct": 1}, percent=_PCT,
    unit_field="Uom", unit_decimals=frozenset(_SUMMARY),
    aggregates=_AGG,
    versioned=False, plan=True,
    source=skeleton(_DM_TYPES, "pdm"), source_factory=_material_source,
    labels={**_LABELS, "LastFulfillmentPeriod": "Son karşılama dönemi"}, notes=_NOTES,
    key_fields=("MaterialId",),
    filter_only=("MaterialId",),
    related_table=relations.register_links("plan:demand-material", (("MaterialId", "Malzeme"),)),
    chart_value="UnmetQuantity",
    compare_key=("MaterialId",),
)


# --- Talep karşılama satırları ---------------------------------------------------------------------------------------------------------------
_PD_TYPES = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "CustomerId": sa.BigInteger(), "ProjectId": sa.BigInteger(),
             "DemandType": sa.Unicode(20), "OrderNo": sa.Unicode(30), "LineNo": sa.Integer(), "LineItemNo": sa.Integer(), "CustomerCode": sa.Unicode(50),
             "CustomerName": sa.Unicode(200), "ProjectCode": sa.Unicode(50), "ProjectName": sa.Unicode(200), "LocationCode": sa.Unicode(50),
             "MaterialCode": sa.Unicode(50), "MaterialName": sa.Unicode(200), "Uom": sa.Unicode(10), "DemandQuantity": D, "DueDate": sa.Date(),
             "DuePeriod": sa.Date(), "PriorityGroup": sa.Integer(), "IsIncluded": sa.Boolean(), "FulfilledQuantity": D, "OnTimeQuantity": D,
             "LateQuantity": D, "UnmetQuantity": D, "FulfillmentPct": R, "OnTimePct": R, "LastFulfillmentPeriod": sa.Date(), "DelayPeriods": sa.Integer(),
             "Status": sa.Unicode(30), "DemandKey": sa.Unicode(80)}


# Talebin iş anahtarı (karşılaştırma kipinde satır eşleme, K-225): sipariş satırının ya da tahminin kaydı (çekirdek kaydın Id'si versiyonlar boyunca
# aynıdır, K-63); ikisi de yoksa tür, sipariş no, satır, alt satır. Plan hesabının kendi Id'si her koşuda değişir.
_DEMAND_KEY = ("COALESCE(N'S' + CAST(d.SalesOrderLineId AS nvarchar(20)), N'F' + CAST(d.ForecastId AS nvarchar(20)), "
               "N'N' + CONCAT(d.DemandType, N'|', d.OrderNo, N'|', d.[LineNo], N'|', d.LineItemNo))")


def _status(alias: str = "d") -> str:
    a = alias
    return (f"CASE WHEN {a}.IsIncluded = 0 THEN {_lit(STATUS_OFF)} WHEN ISNULL({a}.FulfilledQuantity, 0) <= 0 THEN {_lit(STATUS_UNMET)} "
            f"WHEN {a}.UnmetQuantity > 0 THEN {_lit(STATUS_PARTIAL)} WHEN {a}.LateQuantity > 0 THEN {_lit(STATUS_LATE)} ELSE {_lit(STATUS_ON_TIME)} END")


def _demand_source(ctx: SourceContext) -> sa.FromClause:
    run, version = _plan(ctx)
    ps = _periods_json(_periods(ctx))
    text = f"""
SELECT d.Id, d.MaterialId, d.CustomerId, d.ProjectId, d.DemandType, d.OrderNo, d.[LineNo], d.LineItemNo, cu.Code AS CustomerCode, cu.Name AS CustomerName,
       pr.Code AS ProjectCode, pr.Name AS ProjectName, loc.Code AS LocationCode, m.Code AS MaterialCode, m.Name AS MaterialName,
       COALESCE(d.Uom, m.BaseUom) AS Uom, d.DemandQuantity, d.DueDate, d.DuePeriodStart AS DuePeriod, d.PriorityGroup, d.IsIncluded,
       d.FulfilledQuantity, d.OnTimeQuantity, d.LateQuantity, d.UnmetQuantity, CAST(d.FulfillmentPct / 100.0 AS decimal(18,6)) AS FulfillmentPct,
       CASE WHEN d.IsIncluded = 1 THEN {_ratio('ISNULL(d.OnTimeQuantity, 0)', 'd.DemandQuantity')} END AS OnTimePct,
       d.LastFulfillmentPeriodStart AS LastFulfillmentPeriod,
       CASE WHEN ISNULL(d.LateQuantity, 0) <= 0 AND d.LastFulfillmentPeriodStart IS NOT NULL THEN 0
            ELSE {_delay(ps, 'd.DuePeriodStart', 'd.LastFulfillmentPeriodStart')} END AS DelayPeriods,
       {_status()} AS Status, {_DEMAND_KEY} AS DemandKey
FROM planning.PlannedDemand d
LEFT JOIN core.Material m ON m.Id = d.MaterialId AND {_valid('m', version)}
LEFT JOIN core.Customer cu ON cu.Id = d.CustomerId AND {_valid('cu', version)}
LEFT JOIN core.Project pr ON pr.Id = d.ProjectId AND {_valid('pr', version)}
LEFT JOIN core.Location loc ON loc.Id = d.LocationId
WHERE d.PlanRunId = {int(run)}"""
    return sa.text(text).columns(*[sa.column(n, t) for n, t in _PD_TYPES.items()]).subquery("ppd")


PLAN_PLANNED_DEMAND = ListDefinition(
    name="plan-planned-demand",
    table="planning.PlannedDemand",
    fields=("OrderNo", "LineNo", "LineItemNo", "DemandType", "CustomerCode", "CustomerName", "ProjectCode", "ProjectName", "LocationCode", "MaterialCode",
            "MaterialName", "Uom", "DemandQuantity", "DueDate", "DuePeriod", "PriorityGroup", "IsIncluded", "FulfilledQuantity", "OnTimeQuantity",
            "LateQuantity", "UnmetQuantity", "FulfillmentPct", "OnTimePct", "LastFulfillmentPeriod", "DelayPeriods", "Status"),
    default_visible=("OrderNo", "LineNo", "MaterialCode", "CustomerCode", "DueDate", "Status", "DemandQuantity", "FulfilledQuantity", "OnTimeQuantity",
                     "LateQuantity", "UnmetQuantity", "OnTimePct", "DelayPeriods", "LastFulfillmentPeriod", "DuePeriod", "DemandType", "ProjectCode",
                     "MaterialName", "Uom"),
    default_sort=(("DueDate", "asc"), ("OrderNo", "asc"), ("LineNo", "asc")),
    server_values=frozenset({"DemandType", "CustomerCode", "ProjectCode", "LocationCode", "MaterialCode", "Uom", "Status"}),
    title="Talep karşılama", file_slug="talep-karsilama", function=PLAN_FUNCTION,
    decimals={"OnTimePct": 1, "FulfillmentPct": 1}, percent=_PCT,
    unit_field="Uom", unit_decimals=frozenset(_SUMMARY),
    aggregates={c: "sum" for c in _SUMMARY},
    versioned=False, plan=True,
    source=skeleton(_PD_TYPES, "ppd"), source_factory=_demand_source,
    labels=_LABELS, notes=_NOTES,
    values={"DemandType": DEMAND_TYPES, "Status": STATUSES},
    key_fields=("Id", "MaterialId", "FulfilledQuantity"),
    filter_only=("MaterialId", "CustomerId", "ProjectId"),
    related_table=relations.register_links("plan:planned-demand", (("MaterialId", "Malzeme"), ("CustomerId", "Müşteri"), ("ProjectId", "Proje"))),
    compare_key=("DemandKey",),
)


# --- Müşteri · Proje ------------------------------------------------------------------------------------------------------------------------------
def _owner_list(name: str, owner: str, table: str, title: str, slug: str, label: str) -> ListDefinition:
    """Müşteri (proje) başına toplam: plana dahil, sahibi olan talepler; birim talepler tek birimdeyse."""
    key, code, oname = f"{owner}Id", f"{owner}Code", f"{owner}Name"
    types = {"Id": sa.BigInteger(), key: sa.BigInteger(), code: sa.Unicode(50), oname: sa.Unicode(200), "Uom": sa.Unicode(10),
             "OrderQuantity": D, "ForecastQuantity": D, **_SUM_TYPES}
    alias = f"pd{owner[0].lower()}"

    def source(ctx: SourceContext) -> sa.FromClause:
        run, version = _plan(ctx)
        text = f"""
SELECT d.{key} AS Id, d.{key}, MIN(o.Code) AS {code}, MIN(o.Name) AS {oname},
       CASE WHEN MIN(COALESCE(d.Uom, m.BaseUom)) = MAX(COALESCE(d.Uom, m.BaseUom)) THEN MIN(COALESCE(d.Uom, m.BaseUom)) END AS Uom,
       SUM(CASE WHEN d.DemandType <> {_lit(FORECAST)} THEN d.DemandQuantity ELSE 0 END) AS OrderQuantity,
       SUM(CASE WHEN d.DemandType = {_lit(FORECAST)} THEN d.DemandQuantity ELSE 0 END) AS ForecastQuantity, {_sums()}
FROM planning.PlannedDemand d
LEFT JOIN core.Material m ON m.Id = d.MaterialId AND {_valid('m', version)}
LEFT JOIN {table} o ON o.Id = d.{key} AND {_valid('o', version)}
WHERE d.PlanRunId = {int(run)} AND d.IsIncluded = 1 AND d.{key} IS NOT NULL
GROUP BY d.{key}"""
        return sa.text(text).columns(*[sa.column(n, t) for n, t in types.items()]).subquery(alias)

    return ListDefinition(
        name=name,
        table=table,
        fields=(code, oname, "Uom", "OrderQuantity", "ForecastQuantity", *_SUMMARY, "OnTimePct", "FulfillmentPct", "DemandCount", "LateCount", "UnmetCount"),
        default_visible=(code, oname, "OrderQuantity", "ForecastQuantity", "DemandQuantity", "FulfilledQuantity", "OnTimeQuantity", "LateQuantity",
                         "UnmetQuantity", "OnTimePct", "DemandCount", "Uom"),
        default_sort=(("UnmetQuantity", "desc"), ("LateQuantity", "desc"), (code, "asc")),
        server_values=frozenset({code, "Uom"}),
        title=title, file_slug=slug, function=PLAN_FUNCTION,
        decimals={"OnTimePct": 1, "FulfillmentPct": 1}, percent=_PCT,
        unit_field="Uom", unit_decimals=frozenset({*_SUMMARY, "OrderQuantity", "ForecastQuantity"}),
        aggregates=_AGG,
        versioned=False, plan=True,
        source=skeleton(types, alias), source_factory=source,
        labels={**_LABELS, "DemandQuantity": "Toplam talep", code: label, oname: f"{label} adı", key: f"{label} (kayıt)",
                "Uom": "Birim"},
        notes={**_NOTES, "Uom": "Taleplerin birimi; birimler farklıysa boş"},
        key_fields=(key,),
        filter_only=(key,),
        related_table=relations.register_links(f"plan:demand-{owner.lower()}", ((key, label),)),
        chart_value="UnmetQuantity",
        compare_key=(key,),
    )


PLAN_DEMAND_CUSTOMER = _owner_list("plan-demand-customer", "Customer", "core.Customer", "Talep karşılama · müşteri", "talep-musteri", "Müşteri")
PLAN_DEMAND_PROJECT = _owner_list("plan-demand-project", "Project", "core.Project", "Talep karşılama · proje", "talep-proje", "Proje")


# --- Karşılama detayı -------------------------------------------------------------------------------------------------------------------------------
_DF_TYPES = {"Id": sa.BigInteger(), "PlannedDemandId": sa.BigInteger(), "MaterialId": sa.BigInteger(), "CustomerId": sa.BigInteger(),
             "ProjectId": sa.BigInteger(), "DemandType": sa.Unicode(20), "OrderNo": sa.Unicode(30), "LineNo": sa.Integer(), "LineItemNo": sa.Integer(),
             "CustomerCode": sa.Unicode(50), "ProjectCode": sa.Unicode(50), "LocationCode": sa.Unicode(50), "MaterialCode": sa.Unicode(50),
             "MaterialName": sa.Unicode(200), "Period": sa.Date(), "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(), "DuePeriod": sa.Date(),
             "DueDate": sa.Date(), "Quantity": D, "Uom": sa.Unicode(10), "Status": sa.Unicode(30), "DelayPeriods": sa.Integer(), "PeriodKey": sa.Unicode(10)}


def _fulfillment_source(ctx: SourceContext) -> sa.FromClause:
    run, version = _plan(ctx)
    ps = _periods_json(_periods(ctx))
    text = f"""
SELECT f.Id, f.PlannedDemandId, f.MaterialId, d.CustomerId, d.ProjectId, f.DemandType, f.OrderNo, f.[LineNo], f.LineItemNo, cu.Code AS CustomerCode,
       pr.Code AS ProjectCode, loc.Code AS LocationCode, m.Code AS MaterialCode, m.Name AS MaterialName, f.PeriodStart AS Period, f.PeriodStart, f.PeriodEnd,
       d.DuePeriodStart AS DuePeriod, d.DueDate, f.Quantity, COALESCE(f.Uom, d.Uom, m.BaseUom) AS Uom,
       CASE WHEN f.IsTardy = 1 THEN {_lit(STATUS_LATE)} ELSE {_lit(STATUS_ON_TIME)} END AS Status,
       CASE WHEN f.IsTardy = 1 THEN {_delay(ps, 'd.DuePeriodStart', 'f.PeriodStart')} ELSE 0 END AS DelayPeriods,
       {_key('f.PeriodStart')} AS PeriodKey
FROM planning.DemandFulfillment f
JOIN planning.PlannedDemand d ON d.Id = f.PlannedDemandId
LEFT JOIN core.Material m ON m.Id = f.MaterialId AND {_valid('m', version)}
LEFT JOIN core.Customer cu ON cu.Id = d.CustomerId AND {_valid('cu', version)}
LEFT JOIN core.Project pr ON pr.Id = d.ProjectId AND {_valid('pr', version)}
LEFT JOIN core.Location loc ON loc.Id = f.LocationId
WHERE f.PlanRunId = {int(run)}"""
    return sa.text(text).columns(*[sa.column(n, t) for n, t in _DF_TYPES.items()]).subquery("pdf")


PLAN_DEMAND_FULFILLMENT = ListDefinition(
    name="plan-demand-fulfillment",
    table="planning.DemandFulfillment",
    fields=("OrderNo", "LineNo", "LineItemNo", "DemandType", "CustomerCode", "ProjectCode", "LocationCode", "MaterialCode", "MaterialName", "Period",
            "PeriodStart", "PeriodEnd", "DuePeriod", "DueDate", "Quantity", "Uom", "Status", "DelayPeriods"),
    default_visible=("OrderNo", "LineNo", "DemandType", "CustomerCode", "ProjectCode", "MaterialCode", "MaterialName", "Period", "DuePeriod", "DueDate",
                     "Quantity", "Uom", "Status", "DelayPeriods"),
    default_sort=(("PeriodStart", "asc"), ("OrderNo", "asc"), ("LineNo", "asc")),
    server_values=frozenset({"DemandType", "CustomerCode", "ProjectCode", "LocationCode", "MaterialCode", "Uom", "Status", "PeriodKey"}),
    title="Karşılama detayı", file_slug="karsilama-detayi", function=PLAN_FUNCTION,
    unit_field="Uom", unit_decimals=frozenset({"Quantity"}),
    aggregates={"Quantity": "sum"},
    versioned=False, plan=True,
    source=skeleton(_DF_TYPES, "pdf"), source_factory=_fulfillment_source,
    labels=_LABELS,
    notes={"Period": "Karşılamanın döneminin başlangıç tarihi", "DuePeriod": _NOTES["DuePeriod"], "Quantity": "Bu dönemde karşılanan miktar",
           "Status": "Zamanında (vade döneminde ya da önce) · Geciken (vade döneminden sonra)",
           "DelayPeriods": "Vade dönemi ile karşılama dönemi arasındaki plan dönemi sayısı; zamanındaysa 0"},
    values={"DemandType": DEMAND_TYPES, "Status": [STATUS_ON_TIME, STATUS_LATE]},
    key_fields=("Id", "PlannedDemandId", "MaterialId", "PeriodStart"),
    filter_only=("MaterialId", "PlannedDemandId", "PeriodKey"),
    related_table=relations.register_links("plan:demand-fulfillment", (("MaterialId", "Malzeme"), ("CustomerId", "Müşteri"), ("ProjectId", "Proje"))),
)

PLAN_DEMAND_LISTS = (PLAN_DEMAND_MATERIAL, PLAN_PLANNED_DEMAND, PLAN_DEMAND_CUSTOMER, PLAN_DEMAND_PROJECT, PLAN_DEMAND_FULFILLMENT)
