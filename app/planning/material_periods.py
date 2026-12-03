"""Malzeme × dönem önbelleği (K-214; docs/02 `cache.MaterialPeriod`): Malzeme planının dönem tablosu ve özeti bundan okunur.

Plan hesabı başına kurulur (plan yazılınca, yazıcıda türetmeden sonra; ya da ilk kullanımda). Veri değildir: plan çıktılarından hesaplanır, silinirse
yeniden üretilir. Durum `cache.PlanCacheState`'te (kod sürümü, dönem aralığı): biri değişince o plan hesabının satırları düşürülüp yeniden kurulur.
Elle değişiklik (8.7 ve sonrası) o planın önbelleğini aynı işlemde yeniler (`invalidate`).

Tanımlar (K-214 madde 2):
- Satırlar: planda hareketi olan, Talep karşılamada plana dahil talebi olan ve güvenlik stoğu tanımlı malzemeler × senaryonun plan dönemleri.
- Dönem eşlemesi: kaydın dönem başı ilk dönemden önceyse ilk döneme yazılır; son dönemden sonra kalan yazılmaz.
- Toplam tedarik: Üretim planı, Üretim siparişi ve Satın alma planı tedarik planından (plana dahil; satın almada yuvarlanmış miktar, türetmeyle aynı),
  Satın alma siparişi malzeme hareketlerinden; Fason üretim tedarik planının Fason alanından (üretimin fason kısmı, ayrıca eklenmez).
- Toplam ihtiyaç malzeme hareketlerinden (talep karşılama döneminde; transfer yok).
- Kalan ihtiyaç pegging'de boşta kalan: talepte Talep karşılama satırı (talep miktarı − karşılama hareketlerine peg edilen; vade dönemine), üretim
  ihtiyacında hareketin kendisi (miktar − peg edilen; hareketin dönemine).
- Geciken talep (t): vadesi t'de, t'den sonra karşılanan. Birikimli geciken talep (t): vadesi t ya da önce, t sonuna kadar karşılanmamış.
- Temin süresi ve Temin süresi içinde burada tutulmaz: bugüne bağlıdır, okurken hesaplanır (`lead_times`).
- Talep karşılama (K-216): Zamanında karşılanan (t) karşılama dönemi t, vade dönemi t ya da sonra; Geciken karşılanan (t) karşılama dönemi t, vade dönemi
  önce; Vadesi gelen talep (t) vade dönemi t. Karşılanmayan talep ayrı kolon değildir: Kalan ihtiyaç · Talep.
"""
import json
import logging
import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.params import catalog as cat
from app.periods import periods as period_list

from . import movements as mv

log = logging.getLogger("smartchain.planning")
CACHE_NAME = "material-period"
CODE_VERSION = 2      # hesap değişince artırılır: önbellek düşürülüp yeniden kurulur (2: talep karşılama kolonları, K-216)
DEMAND_TYPES = tuple(cat.DEMAND_TYPES)   # Kesin sipariş · Teklif · Beklemedeki sipariş · Tahmin

# cache.MaterialPeriod'un değer kolonları (docs/02 sırası)
VALUES = ("OpeningStock", "Stock", "QualityStock", "PurchaseOrderSupply", "PurchasePlanSupply", "WorkOrderSupply", "ProductionPlanSupply",
          "SubcontractSupply", "TotalSupply", "FirmOrderDemand", "QuoteDemand", "OnHoldDemand", "ForecastDemand", "Demand", "WorkOrderRequirement",
          "ProductionPlanRequirement", "ProductionRequirement", "TotalRequirement", "ClosingStock", "SafetyStock", "SafetyStockShortfall",
          "RemainingFirmOrder", "RemainingQuote", "RemainingOnHold", "RemainingForecast", "RemainingDemand", "RemainingWorkOrder",
          "RemainingProductionPlan", "RemainingProductionRequirement", "RemainingRequirement", "LateDemand", "CumulativeLateDemand", "HasShortage",
          "OnTimeFulfilled", "LateFulfilled", "DueDemand")
_DEMAND_COLS = ("FirmOrderDemand", "QuoteDemand", "OnHoldDemand", "ForecastDemand")
_REMAINING_COLS = ("RemainingFirmOrder", "RemainingQuote", "RemainingOnHold", "RemainingForecast")


def _lit(text: str) -> str:
    return "N'" + text.replace("'", "''") + "'"


def _period_of(alias: str, column: str) -> str:
    """Kaydın dönemi: bitişi kaydın dönem başından sonra olan ilk dönem (önceyse ilk dönem; son dönemden sonraysa satır yok)."""
    return f"CROSS APPLY (SELECT TOP 1 x.[start] FROM #MpPeriod x WHERE x.[end] >= {alias}.{column} ORDER BY x.[start]) {alias}_p"


def _valid(alias: str) -> str:
    return f"{alias}.VersionFrom <= :ver AND ({alias}.VersionTo IS NULL OR {alias}.VersionTo >= :ver)"


def _build_sql() -> str:
    demand_sum = ", ".join(f"SUM(CASE WHEN t.MainMovement = {_lit(mv.MAIN_DEMAND)} AND t.MovementType = {_lit(k)} THEN t.Quantity ELSE 0 END) AS {c}"
                           for k, c in zip(DEMAND_TYPES, _DEMAND_COLS))
    remaining_sum = ", ".join(f"SUM(CASE WHEN d.DemandType = {_lit(k)} THEN d.q ELSE 0 END) AS {c}" for k, c in zip(DEMAND_TYPES, _REMAINING_COLS))
    plus, minus = _lit(mv.PLUS), _lit(mv.MINUS)
    need = _lit(mv.MAIN_PRODUCTION_NEED)
    return f"""
SELECT t.Id, t.LocationId, t.MaterialId, t.Direction, t.MainMovement, t.MovementType, t.Quantity, t_p.[start] AS ps
INTO #MpTx FROM planning.MaterialTransaction t {_period_of('t', 'PeriodStart')} WHERE t.PlanRunId = :run;

SELECT d.Id, d.LocationId, d.MaterialId, d.DemandType, d.DemandQuantity, d_p.[start] AS due
INTO #MpDemand FROM planning.PlannedDemand d
JOIN core.Material m ON m.Id = d.MaterialId AND {_valid('m')}
{_period_of('d', 'DuePeriodStart')}
WHERE d.PlanRunId = :run AND d.IsIncluded = 1 AND d.DuePeriodStart IS NOT NULL AND (d.Uom IS NULL OR d.Uom = m.BaseUom);

-- satırlar: hareketi olan, plana dahil talebi olan, güvenlik stoğu tanımlı (aktif) malzemeler
SELECT DISTINCT LocationId, MaterialId INTO #MpKey FROM (
    SELECT LocationId, MaterialId FROM #MpTx
    UNION SELECT d.LocationId, d.MaterialId FROM planning.PlannedDemand d WHERE d.PlanRunId = :run AND d.IsIncluded = 1
    UNION SELECT m.LocationId, m.Id FROM core.Material m WHERE {_valid('m')} AND m.SafetyStock > 0 AND ISNULL(m.IsActive, 1) = 1) k;

WITH grid AS (
    SELECT k.LocationId, k.MaterialId, p.[start], p.[end], m.BaseUom, CAST(ISNULL(m.SafetyStock, 0) AS decimal(18,4)) AS ss
    FROM #MpKey k CROSS JOIN #MpPeriod p
    LEFT JOIN core.Material m ON m.Id = k.MaterialId AND {_valid('m')}),
tx AS (
    SELECT t.LocationId, t.MaterialId, t.ps,
           SUM(CASE WHEN t.MainMovement = {_lit(mv.MAIN_STOCK)} AND t.MovementType = {_lit(mv.STOCK)} THEN t.Quantity ELSE 0 END) AS Stock,
           SUM(CASE WHEN t.MainMovement = {_lit(mv.MAIN_STOCK)} AND t.MovementType = {_lit(mv.QUALITY_STOCK)} THEN t.Quantity ELSE 0 END) AS QualityStock,
           SUM(CASE WHEN t.Direction = {plus} AND t.MainMovement = {_lit(mv.MAIN_PURCHASE)} AND t.MovementType = {_lit(mv.PURCHASE_ORDER)} THEN t.Quantity ELSE 0 END) AS PurchaseOrderSupply,
           {demand_sum},
           SUM(CASE WHEN t.MainMovement = {need} AND t.MovementType = {_lit(mv.PRODUCTION_ORDER_NEED)} THEN t.Quantity ELSE 0 END) AS WorkOrderRequirement,
           SUM(CASE WHEN t.MainMovement = {need} AND t.MovementType = {_lit(mv.PRODUCTION_PLAN_NEED)} THEN t.Quantity ELSE 0 END) AS ProductionPlanRequirement,
           SUM(CASE WHEN t.MainMovement = {need} AND t.MovementType = {_lit(mv.PRODUCTION_ORDER_NEED)}
                    THEN CASE WHEN t.Quantity > ISNULL(g.q, 0) THEN t.Quantity - ISNULL(g.q, 0) ELSE 0 END ELSE 0 END) AS RemainingWorkOrder,
           SUM(CASE WHEN t.MainMovement = {need} AND t.MovementType = {_lit(mv.PRODUCTION_PLAN_NEED)}
                    THEN CASE WHEN t.Quantity > ISNULL(g.q, 0) THEN t.Quantity - ISNULL(g.q, 0) ELSE 0 END ELSE 0 END) AS RemainingProductionPlan
    FROM #MpTx t
    LEFT JOIN (SELECT DemandTransactionId AS id, SUM(Quantity) AS q FROM planning.Pegging WHERE PlanRunId = :run GROUP BY DemandTransactionId) g ON g.id = t.Id
    GROUP BY t.LocationId, t.MaterialId, t.ps),
sp AS (
    SELECT s.LocationId, s.MaterialId, s_p.[start] AS ps,
           SUM(CASE WHEN s.SupplyType = {_lit(mv.SUPPLY_PURCHASE)} THEN COALESCE(s.RoundedQuantity, s.Quantity) ELSE 0 END) AS PurchasePlanSupply,
           SUM(CASE WHEN s.SupplyType <> {_lit(mv.SUPPLY_PURCHASE)} AND s.Source = {_lit(mv.SOURCE_ORDER)} THEN s.Quantity ELSE 0 END) AS WorkOrderSupply,
           SUM(CASE WHEN s.SupplyType <> {_lit(mv.SUPPLY_PURCHASE)} AND s.Source <> {_lit(mv.SOURCE_ORDER)} THEN s.Quantity ELSE 0 END) AS ProductionPlanSupply,
           SUM(CASE WHEN s.SupplyType <> {_lit(mv.SUPPLY_PURCHASE)} AND ISNULL(s.IsSubcontract, 0) = 1 THEN s.Quantity ELSE 0 END) AS SubcontractSupply
    FROM planning.PlannedSupply s {_period_of('s', 'PeriodStart')}
    WHERE s.PlanRunId = :run AND s.IsIncluded = 1 AND s.Quantity > 0
    GROUP BY s.LocationId, s.MaterialId, s_p.[start]),
dpeg AS (
    SELECT f.PlannedDemandId AS id, SUM(g.Quantity) AS q
    FROM planning.Pegging g
    JOIN planning.MaterialTransaction t ON t.Id = g.DemandTransactionId
    JOIN planning.DemandFulfillment f ON f.Id = t.DemandFulfillmentId
    WHERE g.PlanRunId = :run GROUP BY f.PlannedDemandId),
rem AS (
    SELECT d.LocationId, d.MaterialId, d.due AS ps, {remaining_sum}
    FROM (SELECT x.LocationId, x.MaterialId, x.due, x.DemandType,
                 CASE WHEN x.DemandQuantity > ISNULL(p.q, 0) THEN x.DemandQuantity - ISNULL(p.q, 0) ELSE 0 END AS q
          FROM #MpDemand x LEFT JOIN dpeg p ON p.id = x.Id) d
    GROUP BY d.LocationId, d.MaterialId, d.due),
ful AS (   -- karşılamalar, talebin vade dönemiyle
    SELECT d.LocationId, d.MaterialId, d.due, f_p.[start] AS fp, f.Quantity
    FROM planning.DemandFulfillment f JOIN #MpDemand d ON d.Id = f.PlannedDemandId
    {_period_of('f', 'PeriodStart')}
    WHERE f.PlanRunId = :run),
late AS (
    SELECT LocationId, MaterialId, due AS ps, SUM(CASE WHEN fp > due THEN Quantity ELSE 0 END) AS LateDemand FROM ful GROUP BY LocationId, MaterialId, due),
dueq AS (SELECT LocationId, MaterialId, due AS ps, SUM(DemandQuantity) AS q FROM #MpDemand GROUP BY LocationId, MaterialId, due),
-- karşılama döneminde: vadesinde ya da erken (karşılama dönemi ≤ vade dönemi) ve geciken (K-216)
fq AS (SELECT LocationId, MaterialId, fp AS ps, SUM(CASE WHEN fp <= due THEN Quantity ELSE 0 END) AS OnTimeFulfilled,
              SUM(CASE WHEN fp > due THEN Quantity ELSE 0 END) AS LateFulfilled FROM ful GROUP BY LocationId, MaterialId, fp),
-- karşılanmış sayılan dönem: vade ve karşılama döneminin geç olanı (birikimli gecikme t'de, vadesi ≤ t ve karşılaması ≤ t olanı düşer)
fulq AS (SELECT LocationId, MaterialId, CASE WHEN fp > due THEN fp ELSE due END AS ps, SUM(Quantity) AS q FROM ful
         GROUP BY LocationId, MaterialId, CASE WHEN fp > due THEN fp ELSE due END),
flat AS (
    SELECT g.LocationId, g.MaterialId, g.[start] AS PeriodStart, g.[end] AS PeriodEnd, g.BaseUom AS Uom, g.ss AS SafetyStock,
           ISNULL(tx.Stock, 0) AS Stock, ISNULL(tx.QualityStock, 0) AS QualityStock,
           ISNULL(tx.PurchaseOrderSupply, 0) AS PurchaseOrderSupply, ISNULL(sp.PurchasePlanSupply, 0) AS PurchasePlanSupply,
           ISNULL(sp.WorkOrderSupply, 0) AS WorkOrderSupply, ISNULL(sp.ProductionPlanSupply, 0) AS ProductionPlanSupply,
           ISNULL(sp.SubcontractSupply, 0) AS SubcontractSupply,
           {", ".join(f"ISNULL(tx.{c}, 0) AS {c}" for c in _DEMAND_COLS)},
           ISNULL(tx.WorkOrderRequirement, 0) AS WorkOrderRequirement, ISNULL(tx.ProductionPlanRequirement, 0) AS ProductionPlanRequirement,
           {", ".join(f"ISNULL(rem.{c}, 0) AS {c}" for c in _REMAINING_COLS)},
           ISNULL(tx.RemainingWorkOrder, 0) AS RemainingWorkOrder, ISNULL(tx.RemainingProductionPlan, 0) AS RemainingProductionPlan,
           ISNULL(late.LateDemand, 0) AS LateDemand, ISNULL(dueq.q, 0) AS DueQ, ISNULL(fulq.q, 0) AS FulQ,
           ISNULL(fq.OnTimeFulfilled, 0) AS OnTimeFulfilled, ISNULL(fq.LateFulfilled, 0) AS LateFulfilled
    FROM grid g
    LEFT JOIN tx ON tx.LocationId = g.LocationId AND tx.MaterialId = g.MaterialId AND tx.ps = g.[start]
    LEFT JOIN sp ON sp.LocationId = g.LocationId AND sp.MaterialId = g.MaterialId AND sp.ps = g.[start]
    LEFT JOIN rem ON rem.LocationId = g.LocationId AND rem.MaterialId = g.MaterialId AND rem.ps = g.[start]
    LEFT JOIN late ON late.LocationId = g.LocationId AND late.MaterialId = g.MaterialId AND late.ps = g.[start]
    LEFT JOIN dueq ON dueq.LocationId = g.LocationId AND dueq.MaterialId = g.MaterialId AND dueq.ps = g.[start]
    LEFT JOIN fulq ON fulq.LocationId = g.LocationId AND fulq.MaterialId = g.MaterialId AND fulq.ps = g.[start]
    LEFT JOIN fq ON fq.LocationId = g.LocationId AND fq.MaterialId = g.MaterialId AND fq.ps = g.[start]),
sums AS (
    SELECT f.*,
           f.PurchaseOrderSupply + f.PurchasePlanSupply + f.WorkOrderSupply + f.ProductionPlanSupply AS TotalSupply,
           {" + ".join(f"f.{c}" for c in _DEMAND_COLS)} AS Demand,
           f.WorkOrderRequirement + f.ProductionPlanRequirement AS ProductionRequirement,
           {" + ".join(f"f.{c}" for c in _REMAINING_COLS)} AS RemainingDemand,
           f.RemainingWorkOrder + f.RemainingProductionPlan AS RemainingProductionRequirement
    FROM flat f),
bal AS (
    SELECT s.*, s.Demand + s.ProductionRequirement AS TotalRequirement, s.RemainingDemand + s.RemainingProductionRequirement AS RemainingRequirement,
           SUM(s.Stock + s.QualityStock + s.TotalSupply - s.Demand - s.ProductionRequirement)
               OVER (PARTITION BY s.LocationId, s.MaterialId ORDER BY s.PeriodStart ROWS UNBOUNDED PRECEDING) AS ClosingStock,
           SUM(s.DueQ - s.FulQ) OVER (PARTITION BY s.LocationId, s.MaterialId ORDER BY s.PeriodStart ROWS UNBOUNDED PRECEDING) AS CumLate
    FROM sums s)
INSERT INTO cache.MaterialPeriod (PlanRunId, LocationId, MaterialId, PeriodStart, PeriodEnd, Uom, {", ".join(VALUES)})
SELECT :run, r.LocationId, r.MaterialId, r.PeriodStart, r.PeriodEnd, COALESCE(r.Uom, N''),
       r.ClosingStock - r.TotalSupply + r.TotalRequirement, r.Stock, r.QualityStock, r.PurchaseOrderSupply, r.PurchasePlanSupply, r.WorkOrderSupply,
       r.ProductionPlanSupply, r.SubcontractSupply, r.TotalSupply, {", ".join(f"r.{c}" for c in _DEMAND_COLS)}, r.Demand,
       r.WorkOrderRequirement, r.ProductionPlanRequirement, r.ProductionRequirement, r.TotalRequirement, r.ClosingStock, r.SafetyStock,
       CASE WHEN r.SafetyStock > r.ClosingStock THEN r.SafetyStock - r.ClosingStock ELSE 0 END,
       {", ".join(f"r.{c}" for c in _REMAINING_COLS)}, r.RemainingDemand, r.RemainingWorkOrder, r.RemainingProductionPlan,
       r.RemainingProductionRequirement, r.RemainingRequirement, r.LateDemand, CASE WHEN r.CumLate > 0 THEN r.CumLate ELSE 0 END,
       CASE WHEN r.ClosingStock < 0 OR r.RemainingRequirement > 0 THEN 1 ELSE 0 END,
       r.OnTimeFulfilled, r.LateFulfilled, r.DueQ
FROM bal r;
"""


_TEMPS = ("#MpPeriod", "#MpTx", "#MpDemand", "#MpKey")


def _run_row(session: Session, plan_run_id: int) -> dict | None:
    row = session.execute(sa.text("SELECT Id, ScenarioDefinitionId, DataVersionId, Status FROM planning.PlanRun WHERE Id = :r"),
                          {"r": plan_run_id}).mappings().first()
    return dict(row) if row else None


def _state(session: Session, plan_run_id: int) -> dict | None:
    row = session.execute(sa.text("SELECT CodeVersion, DateFrom, DateTo FROM cache.PlanCacheState WHERE CacheName = :n AND PlanRunId = :r"),
                          {"n": CACHE_NAME, "r": plan_run_id}).mappings().first()
    return dict(row) if row else None


def _lock(session: Session, plan_run_id: int) -> None:
    session.execute(sa.text("EXEC sp_getapplock @Resource = :r, @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 60000"),
                    {"r": f"smartchain-plan-cache:{CACHE_NAME}:{plan_run_id}"})


def build(session: Session, plan_run_id: int, periods: list[period_list.Period]) -> int:
    """O plan hesabının satırlarını düşürüp plan çıktılarından yeniden yazar (commit yok; çağıranın işlemi). Var olmayan plan hesaplarının satırları da
    temizlenir. Dönen: yazılan satır sayısı."""
    run = _run_row(session, plan_run_id)
    if run is None:
        return 0
    _lock(session, plan_run_id)
    session.execute(sa.text("DELETE FROM cache.MaterialPeriod WHERE PlanRunId = :r OR PlanRunId NOT IN (SELECT Id FROM planning.PlanRun)"), {"r": plan_run_id})
    session.execute(sa.text("DELETE FROM cache.PlanCacheState WHERE CacheName = :n AND (PlanRunId = :r OR PlanRunId NOT IN (SELECT Id FROM planning.PlanRun))"),
                    {"n": CACHE_NAME, "r": plan_run_id})
    if not periods:
        return 0
    for name in _TEMPS:
        session.execute(sa.text(f"IF OBJECT_ID('tempdb..{name}') IS NOT NULL DROP TABLE {name}"))
    # uzun JSON parametresi sürücüde ntext olur ve _SC harmanlamasında dönüşmez: kendi ürettiğimiz metin, değişmez olarak yazılır
    session.execute(sa.text(f"SELECT [no], [start], [end] INTO #MpPeriod FROM OPENJSON({_lit(period_list.to_json(periods))}) "
                            f"WITH ({period_list.PERIOD_JSON_SCHEMA})"))
    rows = 0
    # parametreli deyimde açılan geçici tablo o deyimin kapsamında kalır: plan hesabı ve veri versiyonu (tam sayı) metne yazılır
    sql = _build_sql().replace(":run", str(int(plan_run_id))).replace(":ver", str(int(run["DataVersionId"])))
    for statement in (s for s in sql.split(";\n") if s.strip()):
        result = session.execute(sa.text(statement))
        if statement.lstrip().startswith("WITH") or "INSERT INTO cache.MaterialPeriod" in statement:
            rows = result.rowcount
    for name in _TEMPS:
        session.execute(sa.text(f"DROP TABLE {name}"))
    session.execute(sa.text("INSERT INTO cache.PlanCacheState (CacheName, PlanRunId, CodeVersion, DateFrom, DateTo, BuiltAt) VALUES (:n, :r, :v, :f, :t, :b)"),
                    {"n": CACHE_NAME, "r": plan_run_id, "v": CODE_VERSION, "f": periods[0].start, "t": periods[-1].end,
                     "b": datetime.now(timezone.utc).replace(tzinfo=None)})
    log.info("Malzeme × dönem önbelleği kuruldu: plan hesabı %s, %s satır", plan_run_id, rows)
    return rows


def ensure(session: Session, plan_run_id: int, periods: list[period_list.Period]) -> str:
    """Okumadan önce: önbellek kurulu ve güncel değilse (kurulmamış, kod sürümü ya da dönem aralığı farklı) kurulur ve işlenir (commit). Dönen:
    "ready" ya da "built"."""
    if not periods:
        return "ready"

    def fresh() -> bool:
        s = _state(session, plan_run_id)
        return s is not None and s["CodeVersion"] == CODE_VERSION and s["DateFrom"] == periods[0].start and s["DateTo"] == periods[-1].end

    if fresh():
        return "ready"
    _lock(session, plan_run_id)
    if fresh():   # kilidi beklerken başka istek kurmuş olabilir
        session.commit()
        return "ready"
    build(session, plan_run_id, periods)
    session.commit()
    return "built"


def invalidate(session: Session, plan_run_id: int, periods: list[period_list.Period]) -> int:
    """Plan çıktısı elle değişti (8.7 ve sonrası): o planın önbelleği aynı işlemde yeniden kurulur (commit çağıranın)."""
    return build(session, plan_run_id, periods)


def drop(session: Session, plan_run_id: int | None = None) -> int:
    """Önbelleği boşaltır (plan hesabı verilmezse hepsi); ilk kullanımda yeniden kurulur."""
    where, p = ("", {}) if plan_run_id is None else (" WHERE PlanRunId = :r", {"r": plan_run_id})
    session.execute(sa.text(f"DELETE FROM cache.PlanCacheState{where}{' AND' if where else ' WHERE'} CacheName = :n"), {**p, "n": CACHE_NAME})
    return session.execute(sa.text(f"DELETE FROM cache.MaterialPeriod{where}"), p).rowcount


def status(session: Session) -> list[dict]:
    rows = session.execute(sa.text(
        "SELECT s.PlanRunId, s.CodeVersion, s.DateFrom, s.DateTo, s.BuiltAt, (SELECT COUNT(*) FROM cache.MaterialPeriod c WHERE c.PlanRunId = s.PlanRunId) AS [Rows] "
        "FROM cache.PlanCacheState s WHERE s.CacheName = :n ORDER BY s.PlanRunId"), {"n": CACHE_NAME}).mappings()
    return [dict(r) for r in rows]


# --- Temin süresi (K-214 madde 2; okurken) ------------------------------------------------------------------------------------------------------
SHORTEST, PRIORITY = "En kısa tedarik süresi", "Öncelik"
WORK_DAY = "İş günü"


def _closed_days(session: Session, scenario_id: int, date_from: date, date_to: date) -> dict[int, set[date]]:
    """Lokasyon → fabrika takviminde çalışılmıyor (0) günler (senaryonun geçerli satırları)."""
    from app.params import resolve
    from app.periods import cache as period_cache
    base = period_cache.base_of(session, period_cache.scenario_row(session, scenario_id))
    rows = session.execute(sa.text(f"SELECT LocationId, StartDate, EndDate FROM ({resolve.sql('FactoryCalendar', sid=':fc_sid', base=':fc_base')}) x "
                                   "WHERE x.DayValue = 0 AND x.EndDate >= :a AND x.StartDate <= :b"),
                           {"fc_sid": scenario_id, "fc_base": base, "a": date_from, "b": date_to}).all()
    out: dict[int, set[date]] = {}
    for loc, start, end in rows:
        day = max(start, date_from)
        while day <= min(end, date_to):
            out.setdefault(int(loc), set()).add(day)
            day += timedelta(days=1)
    return out


def add_days(start: date, days: float, work: bool, closed: set[date]) -> date:
    """Takvim ya da iş günü ekler (iş günü: Pazartesi–Cuma, fabrika takviminde kapalı olmayan; kesirli gün yukarı yuvarlanır)."""
    n = math.ceil(Decimal(str(days))) if days else 0
    if not work:
        return start + timedelta(days=n)
    day = start
    while n > 0:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in closed:
            n -= 1
    return day


def lead_times(session: Session, scenario_id: int, data_version: int, today: date) -> dict[int, tuple[float, date]]:
    """Malzeme → (temin süresi gün, bugün + temin süresi): satın alınan malzemede tedarikçi seçim kuralının seçtiği aktif, geçerli tedarikçinin sabit
    tedarik süresi + mal kabul süresi. Tedarikçisi olmayan malzeme sözlükte yoktur (süre boş)."""
    from app.params import service as params
    rule = params.read_settings(session, scenario_id).get("SupplierSelectionRule") or PRIORITY
    order = ("ms.FixedLeadTimeDays, ISNULL(ms.Priority, 2147483647)" if rule == SHORTEST else "ISNULL(ms.Priority, 2147483647), ms.FixedLeadTimeDays")
    rows = session.execute(sa.text(f"""
        SELECT x.MaterialId, x.LocationId, x.FixedLeadTimeDays, x.LeadTimeBasis, x.GoodsReceiptDays FROM (
            SELECT ms.MaterialId, m.LocationId, ms.FixedLeadTimeDays, ms.LeadTimeBasis, m.GoodsReceiptDays,
                   ROW_NUMBER() OVER (PARTITION BY ms.MaterialId ORDER BY {order}, ms.Id) AS rn
            FROM core.MaterialSupplier ms JOIN core.Material m ON m.Id = ms.MaterialId AND {_valid('m')}
            WHERE {_valid('ms')} AND ISNULL(ms.IsActive, 1) = 1 AND ms.FixedLeadTimeDays IS NOT NULL
              AND (ms.ValidFrom IS NULL OR ms.ValidFrom <= :today) AND (ms.ValidTo IS NULL OR ms.ValidTo >= :today)) x
        WHERE x.rn = 1"""), {"ver": data_version, "today": today}).all()
    if not rows:
        return {}
    closed = _closed_days(session, scenario_id, today, today + timedelta(days=800))
    out: dict[int, tuple[float, date]] = {}
    for material, location, fixed, basis, receipt in rows:
        holidays = closed.get(int(location), set())
        end = add_days(today, float(fixed), basis == WORK_DAY, holidays)
        end = add_days(end, float(receipt or 0), True, holidays)
        out[int(material)] = (float(fixed) + float(receipt or 0), end)
    return out


def lead_json(found: dict[int, tuple[float, date]]) -> str:
    return json.dumps([{"m": m, "d": d, "e": e.isoformat()} for m, (d, e) in found.items()])


LEAD_JSON_SCHEMA = "[m] bigint, [d] decimal(18,2), [e] date"
