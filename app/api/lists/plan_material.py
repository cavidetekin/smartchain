"""Malzeme planı listeleri (K-214; geliştirme 8.3; docs/08 "Malzeme planı listeleri"): seçili senaryonun en son biten planından okunur.

- **Malzeme × dönem** (`plan-material-period`; K-184 dönem tablosu): değerler plan hesabı başına önbellekten (`cache.MaterialPeriod`,
  `app/planning/material_periods.py`); Temin süresi ve Temin süresi içinde okurken hesaplanır (bugüne bağlı).
- **Özet** (`plan-material-summary`): malzeme başına satır; Stok haritasının (Gantt) satır listesi.
- **Malzeme hareketleri**, **Tedarik planı**, **Pegging**: detay sekmeleri ve Pegging zinciri. Pegging'de ağaç çiftleri (Üst bağa göre · Kök talebe
  göre) ve malzemenin kendi tarafındaki dönemle süzme (`SideKeys`).
"""
from datetime import datetime, timezone

import sqlalchemy as sa

from app.periods import periods as period_list
from app.planning import material_periods as mp
from db.models import metadata

from . import relations
from .definition import ListDefinition, SourceContext
from .period_tables import PERIOD_FIELDS, PERIOD_LABELS, PERIOD_NOTES, PERIOD_ORDER, PERIOD_SELECT, PERIOD_TYPES, skeleton
from .plan_tables import NO_PLAN, PLAN_FUNCTION, _plan

D = sa.Numeric(18, 4)


def _lit(text: str) -> str:
    return "N'" + text.replace("'", "''") + "'"


def _valid(alias: str, version: int | None) -> str:
    v = -1 if version is None else int(version)
    return f"{alias}.VersionFrom <= {v} AND ({alias}.VersionTo IS NULL OR {alias}.VersionTo >= {v})"


def _key(column: str) -> str:
    """Dönem anahtarı: dönem başının ISO tarihi (stil 23); birden çok dönem tek liste filtresinde (K-213 madde 12)."""
    return f"CONVERT(NVARCHAR(10), {column}, 23)"


def _context(ctx: SourceContext) -> dict:
    """İsteğin plan bağlamı: plan hesabı, veri versiyonu, dönemler (önbellek güncel tutulur), senaryo adı ve plan versiyonunun etiketi."""
    run, version = _plan(ctx)
    periods = period_list.read(ctx.session, ctx.scenario_id, ctx.today) if ctx.session is not None and ctx.scenario_id is not None else []
    label, name = "", ""
    if run != NO_PLAN:
        mp.ensure(ctx.session, run, periods)
        row = ctx.session.execute(sa.text("SELECT r.StartedAt, r.EndedAt, d.Name FROM planning.PlanRun r JOIN param.ScenarioDefinition d ON d.Id = r.ScenarioDefinitionId "
                                          "WHERE r.Id = :r"), {"r": run}).one()
        at = row.EndedAt or row.StartedAt
        label = at.replace(tzinfo=timezone.utc).astimezone().strftime("%d.%m.%Y %H:%M") if isinstance(at, datetime) else ""
        name = row.Name or ""
    return {"run": run, "version": version, "periods": periods, "plan_label": label, "scenario_name": name}


def _date(d) -> str:
    return f"CAST('{d.isoformat()}' AS date)"


def _periods_json(periods) -> str:
    """Dönemler sabit satır listesi olarak (`VALUES`): OPENJSON'lı birleşmede SQL Server metni satır başına yeniden açabiliyordu (Detaylı pivotun
    süresi, K-214 madde 14 i). Kendi ürettiğimiz değerler değişmez olarak yazılır; dönem yoksa boş kümedir."""
    if not periods:
        return ("(SELECT CAST(NULL AS int) AS [no], CAST(NULL AS nvarchar(10)) AS [type], CAST(NULL AS nvarchar(20)) AS [label], CAST(NULL AS date) AS [start], "
                "CAST(NULL AS date) AS [end], CAST(NULL AS nvarchar(12)) AS [week], CAST(NULL AS nvarchar(12)) AS [month], CAST(NULL AS nvarchar(12)) AS [quarter], "
                "CAST(NULL AS nvarchar(4)) AS [year], CAST(NULL AS int) AS [days] WHERE 1 = 0)")
    rows = ", ".join(f"({p.no}, {_lit(p.type)}, {_lit(p.label)}, {_date(p.start)}, {_date(p.end)}, {_lit(p.week)}, {_lit(p.month)}, {_lit(p.quarter)}, "
                     f"{_lit(p.year)}, {int(p.days)})" for p in periods)
    return f"(SELECT * FROM (VALUES {rows}) v([no], [type], [label], [start], [end], [week], [month], [quarter], [year], [days]))"


# --- Malzeme × dönem -----------------------------------------------------------------------------------------------------------------------
_MP_MASTER = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "ScenarioName": sa.Unicode(100), "PlanVersion": sa.Unicode(20),
              "LocationCode": sa.Unicode(50), "MaterialCode": sa.Unicode(50), "MaterialName": sa.Unicode(200), "Uom": sa.Unicode(10)}
_MP_VALUES = {**{c: D for c in mp.VALUES if c != "HasShortage"}, "HasShortage": sa.Boolean(), "LeadTimeDays": sa.Numeric(18, 2),
              "WithinLeadTime": sa.Boolean()}
# denklem sırası (K-214 madde 2)
_MP_ORDER = ("OpeningStock", "Stock", "QualityStock", "TotalSupply", "PurchaseOrderSupply", "PurchasePlanSupply", "WorkOrderSupply", "ProductionPlanSupply",
             "SubcontractSupply", "TotalRequirement", "Demand", "FirmOrderDemand", "QuoteDemand", "OnHoldDemand", "ForecastDemand", "ProductionRequirement",
             "WorkOrderRequirement", "ProductionPlanRequirement", "ClosingStock", "SafetyStock", "SafetyStockShortfall", "RemainingRequirement",
             "RemainingDemand", "RemainingFirmOrder", "RemainingQuote", "RemainingOnHold", "RemainingForecast", "RemainingProductionRequirement",
             "RemainingWorkOrder", "RemainingProductionPlan", "LateDemand", "CumulativeLateDemand", "OnTimeFulfilled", "LateFulfilled", "DueDemand",
             "HasShortage", "LeadTimeDays", "WithinLeadTime")
assert set(_MP_ORDER) == set(_MP_VALUES)
_MP_TYPES = {**_MP_MASTER, **PERIOD_TYPES, **{c: _MP_VALUES[c] for c in _MP_ORDER}, "PeriodKey": sa.Unicode(10)}
MP_LABELS = {
    "ScenarioName": "Senaryo", "PlanVersion": "Plan versiyonu", "LocationCode": "Lokasyon", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı",
    "Uom": "Birim", "OpeningStock": "Dönem başı stok", "Stock": "Stok", "QualityStock": "Kalitedeki stok", "TotalSupply": "Toplam tedarik",
    "PurchaseOrderSupply": "Satın alma siparişi", "PurchasePlanSupply": "Satın alma planı", "WorkOrderSupply": "Üretim siparişi",
    "ProductionPlanSupply": "Üretim planı", "SubcontractSupply": "Fason üretim", "TotalRequirement": "Toplam ihtiyaç", "Demand": "Talep",
    "FirmOrderDemand": "Talep · Kesin sipariş", "QuoteDemand": "Talep · Teklif", "OnHoldDemand": "Talep · Beklemedeki sipariş",
    "ForecastDemand": "Talep · Tahmin", "ProductionRequirement": "Üretim ihtiyacı", "WorkOrderRequirement": "Üretim ihtiyacı · Üretim siparişi",
    "ProductionPlanRequirement": "Üretim ihtiyacı · Üretim planı", "ClosingStock": "Dönem sonu stok", "SafetyStock": "Güvenlik stoğu",
    "SafetyStockShortfall": "Güvenlik stoğu açığı", "RemainingRequirement": "Kalan ihtiyaç", "RemainingDemand": "Kalan ihtiyaç · Talep",
    "RemainingFirmOrder": "Kalan ihtiyaç · Kesin sipariş", "RemainingQuote": "Kalan ihtiyaç · Teklif",
    "RemainingOnHold": "Kalan ihtiyaç · Beklemedeki sipariş", "RemainingForecast": "Kalan ihtiyaç · Tahmin",
    "RemainingProductionRequirement": "Kalan ihtiyaç · Üretim ihtiyacı", "RemainingWorkOrder": "Kalan ihtiyaç · Üretim siparişi",
    "RemainingProductionPlan": "Kalan ihtiyaç · Üretim planı", "LateDemand": "Geciken talep", "CumulativeLateDemand": "Birikimli geciken talep",
    "OnTimeFulfilled": "Zamanında karşılanan", "LateFulfilled": "Geciken karşılanan", "DueDemand": "Vadesi gelen talep",
    "HasShortage": "Eksik", "LeadTimeDays": "Temin süresi (gün)", "WithinLeadTime": "Temin süresi içinde", "PeriodKey": "Dönem anahtarı",
    "MaterialId": "Malzeme (kayıt)"}
MP_NOTES = {
    "OpeningStock": "İlk dönemde Stok + Kalitedeki stok; sonraki dönemlerde önceki dönemin sonu",
    "Stock": "Eldeki stok (yalnız ilk dönemde)", "QualityStock": "Kalitedeki stok (yalnız ilk dönemde)",
    "TotalSupply": "Satın alma siparişi + Satın alma planı + Üretim siparişi + Üretim planı (stok tedarik değildir)",
    "PurchaseOrderSupply": "Açık satın alma siparişinin plandaki hâli (malzeme hareketlerinden)",
    "PurchasePlanSupply": "Tedarik planı, satın alma (yuvarlanmış miktar)", "WorkOrderSupply": "Tedarik planı, üretim, Kaynak = Sipariş",
    "ProductionPlanSupply": "Tedarik planı, üretim, Kaynak = Plan", "SubcontractSupply": "Üretimin fason kısmı (tedarik planının Fason alanı); Toplam tedarik'e ayrıca eklenmez",
    "TotalRequirement": "Talep + Üretim ihtiyacı (malzeme hareketlerinden; alokasyon transferi yok)",
    "Demand": "Karşılanan talep, karşılama döneminde (stoktan çıkan miktar)",
    "ProductionRequirement": "Bileşen ihtiyacı (üretim siparişi ve üretim planı)",
    "ClosingStock": "Dönem başı stok + Toplam tedarik − Toplam ihtiyaç",
    "SafetyStock": "Malzeme kartından (plan hesabının veri versiyonu)",
    "SafetyStockShortfall": "Güvenlik stoğu − Dönem sonu stok; sıfırın altına inmez",
    "RemainingRequirement": "Pegging'de boşta kalan ihtiyaç: Talep + Üretim ihtiyacı",
    "RemainingDemand": "Talep satırının miktarı − peg edilen, vade döneminde (karşılanmayan talep dahil; Toplam ihtiyaç'a girmez)",
    "RemainingProductionRequirement": "Üretim ihtiyacı hareketinin miktarı − peg edilen, hareketin döneminde",
    "LateDemand": "Vadesi bu dönemde olup sonra karşılanan miktar",
    "CumulativeLateDemand": "Vadesi bu dönemde ya da önce olan, dönem sonuna kadar karşılanmamış miktar (karşılanmayan dahil)",
    "OnTimeFulfilled": "Bu dönemde karşılanan, vadesi bu dönem ya da sonra olan talep (vadesinde ya da erken; K-216)",
    "LateFulfilled": "Bu dönemde karşılanan, vadesi daha önceki bir dönemde olan talep (K-216)",
    "DueDemand": "Vadesi bu dönemde olan plana dahil talebin miktarı (K-216)",
    "HasShortage": "Dönem sonu stok < 0 ya da Kalan ihtiyaç > 0",
    "LeadTimeDays": "Satın alınan malzemede seçilen tedarikçinin sabit tedarik süresi + mal kabul süresi; üretilen malzemede boş",
    "WithinLeadTime": "Dönem başı ≤ bugün + temin süresi; süre boşsa boş"}
_FIRST, _LAST = ("OpeningStock", "Stock", "QualityStock"), ("ClosingStock", "SafetyStock", "SafetyStockShortfall", "CumulativeLateDemand")
MP_AGGREGATES = {**{c: "sum" for c in _MP_ORDER if c not in ("HasShortage", "WithinLeadTime")}, **{c: "first" for c in _FIRST},
                 **{c: "last" for c in _LAST}, "LeadTimeDays": "max"}
QUANTITIES = tuple(c for c in _MP_ORDER if c not in ("HasShortage", "WithinLeadTime", "LeadTimeDays"))


def material_period_sql(ctx: SourceContext) -> tuple[str, dict]:
    """Malzeme × dönem satırlarının SELECT metni (Özet de bundan toplar) ve bağlam."""
    c = _context(ctx)
    lead = mp.lead_times(ctx.session, ctx.scenario_id, c["version"], ctx.today) if c["run"] != NO_PLAN else {}
    lead_src = ("(SELECT * FROM (VALUES " + ", ".join(f"({int(m)}, CAST({float(d)!r} AS decimal(18,2)), {_date(e)})" for m, (d, e) in lead.items()) + ") v(m, d, e))"
                if lead else "(SELECT CAST(NULL AS bigint) AS m, CAST(NULL AS decimal(18,2)) AS d, CAST(NULL AS date) AS e WHERE 1 = 0)")
    values = ", ".join(f"c.{v}" for v in mp.VALUES)
    sql = f"""
SELECT CAST(c.MaterialId AS bigint) * 1000 + p.[no] AS Id, c.MaterialId, {_lit(c['scenario_name'])} AS ScenarioName, {_lit(c['plan_label'])} AS PlanVersion,
       loc.Code AS LocationCode, m.Code AS MaterialCode, m.Name AS MaterialName, c.Uom, {PERIOD_SELECT}, {values},
       lt.d AS LeadTimeDays, CAST(CASE WHEN lt.e IS NULL THEN NULL WHEN c.PeriodStart <= lt.e THEN 1 ELSE 0 END AS bit) AS WithinLeadTime,
       {_key('c.PeriodStart')} AS PeriodKey, p.[no] AS PeriodNo, lt.e AS LeadDate
FROM cache.MaterialPeriod c
JOIN {_periods_json(c['periods'])} p ON p.[start] = c.PeriodStart
LEFT JOIN core.Material m ON m.Id = c.MaterialId AND {_valid('m', c['version'])}
LEFT JOIN core.Location loc ON loc.Id = c.LocationId
LEFT JOIN {lead_src} lt ON lt.m = c.MaterialId
WHERE c.PlanRunId = {int(c['run'])}"""
    return sql, c


def _material_period_source(ctx: SourceContext) -> sa.FromClause:
    sql, _c = material_period_sql(ctx)
    cols = [sa.column(n, t) for n, t in _MP_TYPES.items()] + [sa.column("PeriodNo", sa.Integer()), sa.column("LeadDate", sa.Date())]
    return sa.text(sql).columns(*cols).subquery("mpd")


PLAN_MATERIAL_PERIODS = ListDefinition(
    name="plan-material-period",
    table="cache.MaterialPeriod",
    fields=("ScenarioName", "PlanVersion", "LocationCode", "MaterialCode", "MaterialName", "Uom", *PERIOD_FIELDS, *_MP_ORDER),
    default_visible=("LocationCode", "MaterialCode", "MaterialName", "Period", "OpeningStock", "TotalSupply", "TotalRequirement", "ClosingStock",
                     "SafetyStock", "RemainingRequirement", "HasShortage"),
    default_sort=(("MaterialCode", "asc"), ("PeriodStart", "asc")),
    server_values=frozenset({"ScenarioName", "PlanVersion", "LocationCode", "MaterialCode", "Uom", "PeriodType", "Period", "Week", "Month", "Quarter",
                             "Year", "PeriodKey"}),
    title="Malzeme × dönem (plan)", file_slug="malzeme-donem-plan", function=PLAN_FUNCTION,
    decimals={"LeadTimeDays": 1},
    unit_field="Uom", unit_decimals=frozenset(QUANTITIES),
    aggregates=MP_AGGREGATES,
    versioned=False, plan=True,
    source=skeleton(_MP_TYPES, "mpd"), source_factory=_material_period_source,
    labels={**PERIOD_LABELS, **MP_LABELS}, notes={**PERIOD_NOTES, **MP_NOTES},
    key_fields=("MaterialId", "PeriodStart", "PeriodEnd"),
    filter_only=("MaterialId", "PeriodKey"),
    related_table=relations.register_links("plan:material-period", (("MaterialId", "Malzeme"),)),
    order_by=PERIOD_ORDER, period=("MaterialId", "PeriodStart"),
    chart_value="ClosingStock",
    compare_key=("MaterialId", "PeriodStart"),
)


# --- Özet ----------------------------------------------------------------------------------------------------------------------------------
_MS_TYPES = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "LocationCode": sa.Unicode(50), "MaterialCode": sa.Unicode(50),
             "MaterialName": sa.Unicode(200), "MaterialLevel": sa.Unicode(15), "Uom": sa.Unicode(10), "SafetyStock": D, "OnHandStock": D,
             "MinClosingStock": D, "FirstShortagePeriod": sa.Date(), "FirstShortagePeriodStart": sa.Date(), "ShortagePeriods": sa.Integer(),
             "HasShortage": sa.Boolean(), "TotalSupply": D, "TotalRequirement": D, "RemainingRequirement": D, "LateDemand": D,
             "PlannedSupplyCount": sa.Integer(), "LeadTimeDays": sa.Numeric(18, 2), "ShortageWithinLeadTime": sa.Boolean()}


def _summary_source(ctx: SourceContext) -> sa.FromClause:
    """Malzeme başına: ilk dönemin dönem başı, en düşük dönem sonu, ilk eksik dönem (dönemin başlangıç tarihi; K-214 madde 14 g), eksik dönem sayısı,
    toplamlar, tedarik planı sayısı, temin süresi ve ilk eksik dönemin temin süresi içinde olup olmadığı."""
    sql, c = material_period_sql(ctx)
    text = f"""
SELECT s.MaterialId AS Id, s.MaterialId, s.LocationCode, s.MaterialCode, s.MaterialName, m.MaterialLevel, s.Uom, s.SafetyStock, s.OnHandStock,
       s.MinClosingStock, s.FirstShortagePeriodStart AS FirstShortagePeriod, s.FirstShortagePeriodStart, s.ShortagePeriods,
       CAST(CASE WHEN s.ShortagePeriods > 0 THEN 1 ELSE 0 END AS bit) AS HasShortage, s.TotalSupply, s.TotalRequirement, s.RemainingRequirement,
       s.LateDemand, ISNULL(ps.n, 0) AS PlannedSupplyCount, s.LeadTimeDays,
       CAST(CASE WHEN s.LeadDate IS NULL THEN NULL WHEN s.FirstShortagePeriodStart IS NOT NULL AND s.FirstShortagePeriodStart <= s.LeadDate THEN 1
                 ELSE 0 END AS bit) AS ShortageWithinLeadTime
FROM (SELECT x.MaterialId, MIN(x.LocationCode) AS LocationCode, MIN(x.MaterialCode) AS MaterialCode, MIN(x.MaterialName) AS MaterialName,
             MIN(x.Uom) AS Uom, MAX(x.SafetyStock) AS SafetyStock, SUM(CASE WHEN x.PeriodNo = 1 THEN x.OpeningStock ELSE 0 END) AS OnHandStock,
             MIN(x.ClosingStock) AS MinClosingStock, MIN(CASE WHEN x.HasShortage = 1 THEN x.PeriodStart END) AS FirstShortagePeriodStart,
             SUM(CASE WHEN x.HasShortage = 1 THEN 1 ELSE 0 END) AS ShortagePeriods, SUM(x.TotalSupply) AS TotalSupply,
             SUM(x.TotalRequirement) AS TotalRequirement, SUM(x.RemainingRequirement) AS RemainingRequirement, SUM(x.LateDemand) AS LateDemand,
             MAX(x.LeadTimeDays) AS LeadTimeDays, MAX(x.LeadDate) AS LeadDate
      FROM ({sql}) x GROUP BY x.MaterialId) s
LEFT JOIN core.Material m ON m.Id = s.MaterialId AND {_valid('m', c['version'])}
LEFT JOIN (SELECT MaterialId, COUNT(*) AS n FROM planning.PlannedSupply WHERE PlanRunId = {int(c['run'])} AND Source = N'Plan' GROUP BY MaterialId) ps
       ON ps.MaterialId = s.MaterialId"""
    return sa.text(text).columns(*[sa.column(n, t) for n, t in _MS_TYPES.items()]).subquery("mps")


_MS_QUANTITIES = ("SafetyStock", "OnHandStock", "MinClosingStock", "TotalSupply", "TotalRequirement", "RemainingRequirement", "LateDemand")
PLAN_MATERIAL_SUMMARY = ListDefinition(
    name="plan-material-summary",
    table="core.Material",   # Gantt'ın satır tablosu (kutular MaterialId ile bağlanır); etiketler tanımdan
    fields=("LocationCode", "MaterialCode", "MaterialName", "MaterialLevel", "Uom", "SafetyStock", "OnHandStock", "MinClosingStock", "FirstShortagePeriod",
            "ShortagePeriods", "HasShortage", "TotalSupply", "TotalRequirement", "RemainingRequirement", "LateDemand", "PlannedSupplyCount", "LeadTimeDays",
            "ShortageWithinLeadTime"),
    default_visible=("MaterialCode", "MaterialName", "MaterialLevel", "SafetyStock", "OnHandStock", "MinClosingStock", "FirstShortagePeriod",
                     "ShortagePeriods", "TotalSupply", "TotalRequirement", "RemainingRequirement", "LateDemand", "PlannedSupplyCount", "LeadTimeDays",
                     "ShortageWithinLeadTime", "Uom"),
    # eksiği olan üstte (K-214 madde 4): Eksik var, ilk eksik dönem, kod
    default_sort=(("HasShortage", "desc"), ("FirstShortagePeriod", "asc"), ("MaterialCode", "asc")),
    server_values=frozenset({"LocationCode", "MaterialCode", "MaterialLevel", "Uom"}),
    title="Malzeme planı özeti", file_slug="malzeme-plani-ozeti", function=PLAN_FUNCTION,
    decimals={"LeadTimeDays": 1},
    unit_field="Uom", unit_decimals=frozenset(_MS_QUANTITIES),
    aggregates={**{c: "sum" for c in ("TotalSupply", "TotalRequirement", "RemainingRequirement", "LateDemand", "ShortagePeriods", "PlannedSupplyCount")},
                "MinClosingStock": "min", "LeadTimeDays": "max"},
    versioned=False, plan=True,
    source=skeleton(_MS_TYPES, "mps"), source_factory=_summary_source,
    labels={"LocationCode": "Lokasyon", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı", "MaterialLevel": "Malzeme seviyesi", "Uom": "Birim",
            "SafetyStock": "Güvenlik stoğu", "OnHandStock": "Eldeki stok", "MinClosingStock": "En düşük stok", "FirstShortagePeriod": "İlk eksik dönem",
            "ShortagePeriods": "Eksik dönem sayısı", "HasShortage": "Eksik var",
            "TotalSupply": "Toplam tedarik", "TotalRequirement": "Toplam ihtiyaç", "RemainingRequirement": "Kalan ihtiyaç", "LateDemand": "Geciken talep",
            "PlannedSupplyCount": "Tedarik planı sayısı", "LeadTimeDays": "Temin süresi (gün)", "ShortageWithinLeadTime": "Temin süresi içinde eksik",
            "MaterialId": "Malzeme (kayıt)"},
    notes={"OnHandStock": "İlk dönemin dönem başı stoğu (Stok + Kalitedeki stok)", "MinClosingStock": "Dönem sonu stokların en küçüğü",
           "FirstShortagePeriod": "Eksik olan ilk dönemin başlangıç tarihi (dönem sonu stok < 0 ya da kalan ihtiyaç > 0)", "ShortagePeriods": "Eksik olan dönem sayısı",
           "PlannedSupplyCount": "Tedarik planı kayıt sayısı (Kaynak = Plan)", "LeadTimeDays": MP_NOTES["LeadTimeDays"],
           "ShortageWithinLeadTime": "İlk eksik dönem bugün + temin süresi içinde: yeni sipariş yetişmez"},
    key_fields=("MaterialId",),
    filter_only=("MaterialId",),
    related_table=relations.register_links("plan:material-summary", (("MaterialId", "Malzeme"),)),
    chart_value="RemainingRequirement",
    compare_key=("MaterialId",),
)


# --- Malzeme hareketleri ---------------------------------------------------------------------------------------------------------------------
_t = metadata.tables["planning.MaterialTransaction"]
_MT_TYPES = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "CustomerId": sa.BigInteger(), "ProjectId": sa.BigInteger(),
             "PlannedSupplyId": sa.BigInteger(), "DemandFulfillmentId": sa.BigInteger(), "LocationCode": sa.Unicode(50), "MaterialCode": sa.Unicode(50),
             "MaterialName": sa.Unicode(200), "Period": sa.Date(), "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(), "Direction": sa.Unicode(1),
             "MainMovement": sa.Unicode(20), "MovementType": sa.Unicode(30), "DocumentNo": sa.Unicode(30), "Quantity": D, "PeggedQuantity": D,
             "UnpeggedQuantity": D, "Uom": sa.Unicode(10), "MovementDate": sa.Date(), "IsCustomAllocated": sa.Boolean(), "AllocationLevel": sa.Unicode(10),
             "AllocationKey": sa.Unicode(60), "PriorityGroup": sa.Integer(), "OrderNo": sa.Unicode(30), "LineNo": sa.Integer(), "PeriodKey": sa.Unicode(10)}


def _transaction_source(ctx: SourceContext) -> sa.FromClause:
    """Plan hesabının malzeme hareketleri; eşleşen miktar hareketin tarafındaki pegging satırlarından (tedarikte tedarik, ihtiyaçta ihtiyaç).
    Dönem dönemin başlangıç tarihidir (K-214 madde 14 g)."""
    run, version = _plan(ctx)
    text = f"""
SELECT t.Id, t.MaterialId, t.CustomerId, t.ProjectId, t.PlannedSupplyId, t.DemandFulfillmentId, loc.Code AS LocationCode, m.Code AS MaterialCode,
       m.Name AS MaterialName, t.PeriodStart AS Period, t.PeriodStart, t.PeriodEnd, t.Direction, t.MainMovement, t.MovementType, t.DocumentNo, t.Quantity,
       ISNULL(g.q, 0) AS PeggedQuantity, CASE WHEN t.MainMovement = N'Transfer' THEN NULL WHEN t.Quantity > ISNULL(g.q, 0) THEN t.Quantity - ISNULL(g.q, 0) ELSE 0 END AS UnpeggedQuantity,
       t.Uom, t.MovementDate, t.IsCustomAllocated, t.AllocationLevel, t.AllocationKey, t.PriorityGroup, t.OrderNo, t.[LineNo], {_key('t.PeriodStart')} AS PeriodKey
FROM planning.MaterialTransaction t
LEFT JOIN core.Material m ON m.Id = t.MaterialId AND {_valid('m', version)}
LEFT JOIN core.Location loc ON loc.Id = t.LocationId
LEFT JOIN (SELECT x.id, SUM(x.q) AS q FROM (SELECT SupplyTransactionId AS id, Quantity AS q FROM planning.Pegging WHERE PlanRunId = {int(run)}
                                           UNION ALL SELECT DemandTransactionId, Quantity FROM planning.Pegging WHERE PlanRunId = {int(run)}) x GROUP BY x.id) g
       ON g.id = t.Id
WHERE t.PlanRunId = {int(run)}"""
    return sa.text(text).columns(*[sa.column(n, ty) for n, ty in _MT_TYPES.items()]).subquery("pmt")


PLAN_MATERIAL_TRANSACTIONS = ListDefinition(
    name="plan-material-transaction",
    table="planning.MaterialTransaction",
    fields=("LocationCode", "MaterialCode", "MaterialName", "Period", "PeriodStart", "PeriodEnd", "Direction", "MainMovement", "MovementType", "DocumentNo",
            "Quantity", "PeggedQuantity", "UnpeggedQuantity", "Uom", "MovementDate", "IsCustomAllocated", "AllocationLevel", "AllocationKey", "PriorityGroup",
            "OrderNo", "LineNo"),
    default_visible=("Period", "Direction", "MainMovement", "MovementType", "DocumentNo", "Quantity", "PeggedQuantity", "UnpeggedQuantity", "Uom",
                     "AllocationKey"),
    default_sort=(("PeriodStart", "asc"), ("Direction", "asc"), ("MainMovement", "asc"), ("DocumentNo", "asc")),
    server_values=frozenset({"LocationCode", "MaterialCode", "MainMovement", "MovementType", "Uom", "AllocationLevel", "PeriodKey"}),
    title="Malzeme hareketleri (plan)", file_slug="malzeme-hareketleri-plan", function=PLAN_FUNCTION,
    unit_field="Uom", unit_decimals=frozenset({"Quantity", "PeggedQuantity", "UnpeggedQuantity"}),
    aggregates={"Quantity": "sum", "PeggedQuantity": "sum", "UnpeggedQuantity": "sum"},
    versioned=False, plan=True,
    source=skeleton(_MT_TYPES, "pmt"), source_factory=_transaction_source,
    labels={"LocationCode": "Lokasyon", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı", "Period": "Dönem", "PeriodStart": "Dönem başı",
            "PeriodEnd": "Dönem sonu", "Direction": "Yön", "MainMovement": "Ana hareket", "MovementType": "Hareket türü", "DocumentNo": "No",
            "Quantity": "Miktar", "PeggedQuantity": "Eşleşen miktar", "UnpeggedQuantity": "Kalan miktar", "Uom": "Birim", "MovementDate": "Hareket tarihi",
            "IsCustomAllocated": "Özel alokasyon", "AllocationLevel": "Alokasyon seviyesi", "AllocationKey": "Alokasyon anahtarı",
            "PriorityGroup": "Öncelik grubu", "OrderNo": "Sipariş no", "LineNo": "Satır no", "PeriodKey": "Dönem anahtarı", "MaterialId": "Malzeme (kayıt)"},
    notes={"Period": "Dönemin başlangıç tarihi",
           "PeggedQuantity": "Tedarik satırında ihtiyaçlara giden miktar; ihtiyaç satırında karşılanan miktar (hareketin tarafındaki pegging satırlarının toplamı)",
           "UnpeggedQuantity": "Tedarik satırında hiçbir ihtiyaca gitmeyen miktar; ihtiyaç satırında kalan ihtiyaç (Miktar − Eşleşen miktar; transferde boş)"},
    values={"Direction": list(_t.c.Direction.info["values"]), "MainMovement": list(_t.c.MainMovement.info["values"]),
            "MovementType": list(_t.c.MovementType.info["values"]), "AllocationLevel": list(_t.c.AllocationLevel.info["values"])},
    key_fields=("Id", "MaterialId", "PeriodStart"),
    filter_only=("MaterialId", "PeriodKey"),
    related_table=relations.register_links("plan:material-transaction", (("MaterialId", "Malzeme"), ("CustomerId", "Müşteri"), ("ProjectId", "Proje"))),
)


# --- Tedarik planı -------------------------------------------------------------------------------------------------------------------------------
_s = metadata.tables["planning.PlannedSupply"]
_PS_TYPES = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "SupplierId": sa.BigInteger(), "SupplyNo": sa.Unicode(30), "SupplyType": sa.Unicode(15),
             "Source": sa.Unicode(10), "LocationCode": sa.Unicode(50), "MaterialCode": sa.Unicode(50), "MaterialName": sa.Unicode(200),
             "Period": sa.Date(), "PeriodStart": sa.Date(), "PeriodEnd": sa.Date(), "OrderDate": sa.Date(), "Quantity": D, "RoundedQuantity": D,
             "ProposedQuantity": D, "ProposedPeriodStart": sa.Date(), "Uom": sa.Unicode(10), "BOMCode": sa.Unicode(50), "RouteCode": sa.Unicode(50),
             "IsSubcontract": sa.Boolean(), "IsCustomAllocated": sa.Boolean(), "AllocationLevel": sa.Unicode(10), "AllocationKey": sa.Unicode(60),
             "IsManual": sa.Boolean(), "IsFixed": sa.Boolean(), "IsIncluded": sa.Boolean(), "PeriodKey": sa.Unicode(10)}


def _supply_source(ctx: SourceContext) -> sa.FromClause:
    """Plan hesabının tedarik planı; Dönem dönemin başlangıç tarihidir (K-214 madde 14 g)."""
    run, version = _plan(ctx)
    text = f"""
SELECT s.Id, s.MaterialId, s.SupplierId, s.SupplyNo, s.SupplyType, s.Source, loc.Code AS LocationCode, m.Code AS MaterialCode, m.Name AS MaterialName,
       s.PeriodStart AS Period, s.PeriodStart, s.PeriodEnd, s.OrderDate, s.Quantity, s.RoundedQuantity, s.ProposedQuantity, s.ProposedPeriodStart, s.Uom,
       s.BOMCode, s.RouteCode, s.IsSubcontract, s.IsCustomAllocated, s.AllocationLevel, s.AllocationKey, s.IsManual, s.IsFixed, s.IsIncluded,
       {_key('s.PeriodStart')} AS PeriodKey
FROM planning.PlannedSupply s
LEFT JOIN core.Material m ON m.Id = s.MaterialId AND {_valid('m', version)}
LEFT JOIN core.Location loc ON loc.Id = s.LocationId
WHERE s.PlanRunId = {int(run)}"""
    return sa.text(text).columns(*[sa.column(n, ty) for n, ty in _PS_TYPES.items()]).subquery("pps")


PLAN_PLANNED_SUPPLY = ListDefinition(
    name="plan-planned-supply",
    table="planning.PlannedSupply",
    fields=("SupplyNo", "SupplyType", "Source", "LocationCode", "MaterialCode", "MaterialName", "Period", "PeriodStart", "PeriodEnd", "OrderDate", "Quantity",
            "RoundedQuantity", "ProposedQuantity", "ProposedPeriodStart", "Uom", "BOMCode", "RouteCode", "IsSubcontract", "IsCustomAllocated",
            "AllocationLevel", "AllocationKey", "IsManual", "IsFixed", "IsIncluded"),
    default_visible=("SupplyNo", "SupplyType", "Source", "Period", "OrderDate", "Quantity", "RoundedQuantity", "Uom", "IsSubcontract", "IsFixed", "IsManual"),
    default_sort=(("PeriodStart", "asc"), ("SupplyNo", "asc")),
    server_values=frozenset({"SupplyType", "Source", "LocationCode", "MaterialCode", "Uom", "AllocationLevel", "PeriodKey"}),
    title="Tedarik planı", file_slug="tedarik-plani", function=PLAN_FUNCTION,
    unit_field="Uom", unit_decimals=frozenset({"Quantity", "RoundedQuantity", "ProposedQuantity"}),
    aggregates={"Quantity": "sum", "RoundedQuantity": "sum", "ProposedQuantity": "sum"},
    versioned=False, plan=True,
    source=skeleton(_PS_TYPES, "pps"), source_factory=_supply_source,
    labels={"SupplyNo": "No", "SupplyType": "Tür", "Source": "Kaynak", "LocationCode": "Lokasyon", "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı",
            "Period": "Dönem", "PeriodStart": "Başlangıç", "PeriodEnd": "Bitiş", "OrderDate": "Sipariş tarihi", "Quantity": "Miktar",
            "RoundedQuantity": "Yuvarlanmış miktar", "ProposedQuantity": "Öneri miktarı", "ProposedPeriodStart": "Öneri dönemi", "Uom": "Birim",
            "BOMCode": "Ürün ağacı kodu", "RouteCode": "Rota kodu", "IsSubcontract": "Fason", "IsCustomAllocated": "Özel alokasyon",
            "AllocationLevel": "Alokasyon seviyesi", "AllocationKey": "Alokasyon anahtarı", "IsManual": "Elle değiştirildi", "IsFixed": "Sabitlendi",
            "IsIncluded": "Plana dahil", "PeriodKey": "Dönem anahtarı", "MaterialId": "Malzeme (kayıt)"},
    values={"SupplyType": list(_s.c.SupplyType.info["values"]), "Source": list(_s.c.Source.info["values"]),
            "AllocationLevel": list(_s.c.AllocationLevel.info["values"])},
    notes={"Period": "Dönemin başlangıç tarihi"},
    key_fields=("Id", "MaterialId", "PeriodStart"),
    filter_only=("MaterialId", "PeriodKey"),
    related_table=relations.register_links("plan:planned-supply", (("MaterialId", "Malzeme"), ("SupplierId", "Tedarikçi"))),
)


# --- Pegging --------------------------------------------------------------------------------------------------------------------------------------
_g = metadata.tables["planning.Pegging"]
_PG_TYPES = {"Id": sa.BigInteger(), "MaterialId": sa.BigInteger(), "ConsumingMaterialId": sa.BigInteger(),
             "SupplyTransactionId": sa.BigInteger(), "DemandTransactionId": sa.BigInteger(), "PeggingId": sa.BigInteger(),
             "ParentPeggingId": sa.BigInteger(), "RootPeggingId": sa.BigInteger(), "Level": sa.Integer(), "LocationCode": sa.Unicode(50),
             "MaterialCode": sa.Unicode(50), "MaterialName": sa.Unicode(200), "SupplyMainMovement": sa.Unicode(20), "SupplyMovementType": sa.Unicode(30),
             "SupplyDocumentNo": sa.Unicode(30), "SupplyPeriod": sa.Date(), "SupplyPeriodStart": sa.Date(), "DemandMainMovement": sa.Unicode(20),
             "DemandMovementType": sa.Unicode(30), "DemandDocumentNo": sa.Unicode(30), "DemandPeriod": sa.Date(), "DemandPeriodStart": sa.Date(),
             "Quantity": D, "Uom": sa.Unicode(10), "ConsumingMaterialCode": sa.Unicode(50), "RootDemandType": sa.Unicode(20), "RootOrderNo": sa.Unicode(30),
             "RootLineNo": sa.Integer(), "IsFromGeneral": sa.Boolean(), "SupplyAllocationKey": sa.Unicode(60), "DemandAllocationKey": sa.Unicode(60),
             "SideKeys": sa.Unicode(80), "PlannedDemandId": sa.BigInteger()}
TREE_DEPTH = 12   # kök bağ en çok bu kadar üst seviyeden aranır (pegging seviyeleri ürün ağacının derinliği kadardır)


def _pegging_source(ctx: SourceContext) -> sa.FromClause:
    """Pegging satırları, iki tarafın alanlarıyla. Kök bağ: zincirin en üstündeki bağ (üst bağlar boyunca). `SideKeys`: tedarik tarafı (malzeme + tedarik
    dönemi) ve ihtiyaç tarafı (kullanan malzeme + ihtiyaç dönemi), `|<kimlik>@<dönem>|` biçiminde. Tedarik ve ihtiyaç dönemi dönemin başlangıç tarihidir
    (K-214 madde 14 g)."""
    run, version = _plan(ctx)
    ups = "\n".join(f"LEFT JOIN planning.Pegging u{i} ON u{i}.Id = u{i - 1}.ParentPeggingId" if i > 1 else
                    "LEFT JOIN planning.Pegging u1 ON u1.Id = g.ParentPeggingId" for i in range(1, TREE_DEPTH + 1))
    root = "COALESCE(" + ", ".join(f"u{i}.Id" for i in range(TREE_DEPTH, 0, -1)) + ", g.Id)"
    text = f"""
SELECT g.Id, g.MaterialId, g.ConsumingMaterialId, g.SupplyTransactionId, g.DemandTransactionId, g.Id AS PeggingId, g.ParentPeggingId,
       {root} AS RootPeggingId, g.[Level], loc.Code AS LocationCode, m.Code AS MaterialCode, m.Name AS MaterialName,
       g.SupplyMainMovement, g.SupplyMovementType, g.SupplyDocumentNo, g.SupplyPeriodStart AS SupplyPeriod, g.SupplyPeriodStart,
       g.DemandMainMovement, g.DemandMovementType, g.DemandDocumentNo, g.DemandPeriodStart AS DemandPeriod, g.DemandPeriodStart, g.Quantity, g.Uom,
       cm.Code AS ConsumingMaterialCode, g.RootDemandType, g.RootOrderNo, g.RootLineNo, g.IsFromGeneral, g.SupplyAllocationKey, g.DemandAllocationKey,
       N'|' + CAST(g.MaterialId AS nvarchar(20)) + N'@' + ISNULL({_key('g.SupplyPeriodStart')}, N'') + N'|'
           + CASE WHEN g.ConsumingMaterialId IS NULL THEN N'' ELSE CAST(g.ConsumingMaterialId AS nvarchar(20)) + N'@' + ISNULL({_key('g.DemandPeriodStart')}, N'') + N'|' END
           AS SideKeys, g.PlannedDemandId
FROM planning.Pegging g
{ups}
LEFT JOIN core.Material m ON m.Id = g.MaterialId AND {_valid('m', version)}
LEFT JOIN core.Material cm ON cm.Id = g.ConsumingMaterialId AND {_valid('cm', version)}
LEFT JOIN core.Location loc ON loc.Id = g.LocationId
WHERE g.PlanRunId = {int(run)}"""
    return sa.text(text).columns(*[sa.column(n, ty) for n, ty in _PG_TYPES.items()]).subquery("ppg")


PEGGING_TREES = ({"id": "ust-bag", "label": "Üst bağa göre", "key": "PeggingId", "parent": "ParentPeggingId"},
                 {"id": "kok-talep", "label": "Kök talebe göre", "key": "PeggingId", "parent": "RootPeggingId"})
PLAN_PEGGING = ListDefinition(
    name="plan-pegging",
    table="planning.Pegging",
    fields=("PeggingId", "ParentPeggingId", "RootPeggingId", "Level", "LocationCode", "MaterialCode", "MaterialName", "SupplyMainMovement", "SupplyMovementType",
            "SupplyDocumentNo", "SupplyPeriod", "SupplyPeriodStart", "DemandMainMovement", "DemandMovementType", "DemandDocumentNo", "DemandPeriod",
            "DemandPeriodStart", "Quantity", "Uom", "ConsumingMaterialCode", "RootDemandType", "RootOrderNo", "RootLineNo", "IsFromGeneral",
            "SupplyAllocationKey", "DemandAllocationKey"),
    default_visible=("SupplyMovementType", "SupplyDocumentNo", "SupplyPeriod", "DemandMovementType", "DemandDocumentNo", "DemandPeriod", "Quantity", "Uom",
                     "ConsumingMaterialCode", "RootOrderNo", "IsFromGeneral"),
    default_sort=(("SupplyPeriodStart", "asc"), ("SupplyDocumentNo", "asc"), ("DemandPeriodStart", "asc"), ("PeggingId", "asc")),
    # PeggingId liste filtresi: ağaç kipi filtreye uymayan ataları `in` ile okur (K-214, docs/08 "Ağaç çiftleri")
    server_values=frozenset({"PeggingId", "PlannedDemandId", "LocationCode", "MaterialCode", "SupplyMainMovement", "SupplyMovementType", "DemandMainMovement",
                             "DemandMovementType", "Uom", "ConsumingMaterialCode", "RootDemandType"}),
    title="Pegging", file_slug="pegging", function=PLAN_FUNCTION,
    unit_field="Uom", unit_decimals=frozenset({"Quantity"}),
    aggregates={"Quantity": "sum"},
    versioned=False, plan=True,
    source=skeleton(_PG_TYPES, "ppg"), source_factory=_pegging_source,
    labels={"PeggingId": "Bağ", "ParentPeggingId": "Üst bağ", "RootPeggingId": "Kök bağ", "Level": "Seviye", "LocationCode": "Lokasyon",
            "MaterialCode": "Malzeme", "MaterialName": "Malzeme adı", "SupplyMainMovement": "Tedarik ana hareketi", "SupplyMovementType": "Tedarik türü",
            "SupplyDocumentNo": "Tedarik no", "SupplyPeriod": "Tedarik dönemi", "SupplyPeriodStart": "Tedarik başlangıcı",
            "DemandMainMovement": "İhtiyaç ana hareketi", "DemandMovementType": "İhtiyaç türü", "DemandDocumentNo": "İhtiyaç no",
            "DemandPeriod": "İhtiyaç dönemi", "DemandPeriodStart": "İhtiyaç başlangıcı", "Quantity": "Miktar", "Uom": "Birim",
            "ConsumingMaterialCode": "Kullanan malzeme", "RootDemandType": "Kök talep türü", "RootOrderNo": "Kök talep", "RootLineNo": "Kök sipariş satırı",
            "IsFromGeneral": "Genelden", "SupplyAllocationKey": "Tedarik alokasyon anahtarı", "DemandAllocationKey": "İhtiyaç alokasyon anahtarı",
            "SideKeys": "Taraf anahtarı", "MaterialId": "Malzeme (kayıt)", "ConsumingMaterialId": "Kullanan malzeme (kayıt)",
            "SupplyTransactionId": "Tedarik hareketi", "DemandTransactionId": "İhtiyaç hareketi", "PlannedDemandId": "Kök talep (kayıt)"},
    notes={"PeggingId": "Bağın kimliği", "ParentPeggingId": "Bir üst seviyedeki bağ", "RootPeggingId": "Zincirin en üstündeki, kök talebe bağlanan bağ",
           "Level": "0 = nihai ürünün talebi", "SupplyPeriod": "Tedarik döneminin başlangıç tarihi", "DemandPeriod": "İhtiyaç döneminin başlangıç tarihi", "ConsumingMaterialCode": "İhtiyacı doğuran (bu malzemeyi kullanan) malzeme; nihai talepte boş"},
    values={"SupplyMainMovement": list(_g.c.SupplyMainMovement.info["values"]), "SupplyMovementType": list(_g.c.SupplyMovementType.info["values"]),
            "DemandMainMovement": list(_g.c.DemandMainMovement.info["values"]), "DemandMovementType": list(_g.c.DemandMovementType.info["values"]),
            "RootDemandType": list(_g.c.RootDemandType.info["values"])},
    key_fields=("Id", "MaterialId"),
    filter_only=("MaterialId", "ConsumingMaterialId", "SideKeys", "SupplyTransactionId", "DemandTransactionId", "PlannedDemandId"),   # kök talep: K-216
    related_table=relations.register_links("plan:pegging", (("MaterialId", "Malzeme"),)),
    trees=PEGGING_TREES,
)

PLAN_MATERIAL_LISTS = (PLAN_MATERIAL_PERIODS, PLAN_MATERIAL_SUMMARY, PLAN_MATERIAL_TRANSACTIONS, PLAN_PLANNED_SUPPLY, PLAN_PEGGING)
