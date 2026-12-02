"""0090 · Malzeme planı önbelleği (K-214)

İki önbellek tablosu: `cache.MaterialPeriod` (plan hesabı × lokasyon × malzeme × dönem; Malzeme planının dönem tablosu ve özeti bundan okunur) ve
`cache.PlanCacheState` (plan hesabına bağlı önbelleklerin durumu). Önbellek veri değildir: plan çıktılarından hesaplanır, silinirse yeniden üretilir
(`app/planning/material_periods.py`). Geçiş yalnız yapıyı kurar, satır yazmaz (önbellek plan yazılınca ya da ilk kullanımda kurulur). Geri alış iki
tabloyu kaldırır; kaybolan bir veri olmaz.

Revision ID: 0090
Revises: 0089
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

revision = '0090'
down_revision = '0089'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('PlanCacheState',
    sa.Column('CacheName', sa.Unicode(length=60), autoincrement=False, nullable=False, comment='Önbelleğin adı (ör. material-period)'),
    sa.Column('PlanRunId', sa.BigInteger(), autoincrement=False, nullable=False, comment='Plan hesabı'),
    sa.Column('CodeVersion', sa.Integer(), nullable=False, comment='Hesap kodunun sürümü'),
    sa.Column('DateFrom', sa.DATE(), nullable=False, comment='İlk dönemin başı'),
    sa.Column('DateTo', sa.DATE(), nullable=False, comment='Son dönemin sonu'),
    sa.Column('BuiltAt', mssql.DATETIME2(), nullable=False, comment='Kurulum zamanı (UTC)'),
    sa.PrimaryKeyConstraint('CacheName', 'PlanRunId', name=op.f('PK_PlanCacheState')),
    schema='cache',
    comment='Plan hesabına bağlı önbelleklerin durumu (K-214): önbellek ve plan hesabı başına tek satır. Satır yoksa önbellek kurulmamıştır; hesap kodunun sürümü ya da dönem aralığı farklıysa o plan hesabının satırları düşürülüp yeniden kurulur.'
    )
    op.create_table('MaterialPeriod',
    sa.Column('PlanRunId', sa.BigInteger(), autoincrement=False, nullable=False, comment='Plan hesabı'),
    sa.Column('LocationId', sa.Integer(), autoincrement=False, nullable=False, comment='Lokasyon'),
    sa.Column('MaterialId', sa.BigInteger(), autoincrement=False, nullable=False, comment='Malzeme'),
    sa.Column('PeriodStart', sa.DATE(), autoincrement=False, nullable=False, comment='Dönemin ilk günü (senaryonun plan dönemi)'),
    sa.Column('PeriodEnd', sa.DATE(), nullable=False, comment='Dönemin son günü'),
    sa.Column('Uom', sa.Unicode(length=10), nullable=False, comment='Malzemenin temel birimi'),
    sa.Column('OpeningStock', sa.Numeric(precision=18, scale=4), nullable=False, comment='Dönem başı stok: ilk dönemde Stok + Kalitedeki stok, sonra önceki dönemin sonu'),
    sa.Column('Stock', sa.Numeric(precision=18, scale=4), nullable=False, comment='Stok (yalnız ilk dönemde)'),
    sa.Column('QualityStock', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalitedeki stok (yalnız ilk dönemde)'),
    sa.Column('PurchaseOrderSupply', sa.Numeric(precision=18, scale=4), nullable=False, comment='Satın alma siparişi (malzeme hareketlerinden)'),
    sa.Column('PurchasePlanSupply', sa.Numeric(precision=18, scale=4), nullable=False, comment='Satın alma planı (tedarik planından, yuvarlanmış miktar)'),
    sa.Column('WorkOrderSupply', sa.Numeric(precision=18, scale=4), nullable=False, comment='Üretim siparişi (tedarik planı, Kaynak = Sipariş)'),
    sa.Column('ProductionPlanSupply', sa.Numeric(precision=18, scale=4), nullable=False, comment='Üretim planı (tedarik planı, Kaynak = Plan)'),
    sa.Column('SubcontractSupply', sa.Numeric(precision=18, scale=4), nullable=False, comment="Fason üretim: üretimin fason kısmı, Toplam tedarik'e ayrıca eklenmez"),
    sa.Column('TotalSupply', sa.Numeric(precision=18, scale=4), nullable=False, comment='Toplam tedarik: satın alma siparişi + satın alma planı + üretim siparişi + üretim planı'),
    sa.Column('FirmOrderDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Talep · Kesin sipariş (karşılama dönemi)'),
    sa.Column('QuoteDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Talep · Teklif'),
    sa.Column('OnHoldDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Talep · Beklemedeki sipariş'),
    sa.Column('ForecastDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Talep · Tahmin'),
    sa.Column('Demand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Talep (dört türün toplamı)'),
    sa.Column('WorkOrderRequirement', sa.Numeric(precision=18, scale=4), nullable=False, comment='Üretim ihtiyacı · Üretim siparişi'),
    sa.Column('ProductionPlanRequirement', sa.Numeric(precision=18, scale=4), nullable=False, comment='Üretim ihtiyacı · Üretim planı'),
    sa.Column('ProductionRequirement', sa.Numeric(precision=18, scale=4), nullable=False, comment='Üretim ihtiyacı (iki türün toplamı)'),
    sa.Column('TotalRequirement', sa.Numeric(precision=18, scale=4), nullable=False, comment='Toplam ihtiyaç: talep + üretim ihtiyacı'),
    sa.Column('ClosingStock', sa.Numeric(precision=18, scale=4), nullable=False, comment='Dönem sonu stok: dönem başı + toplam tedarik − toplam ihtiyaç'),
    sa.Column('SafetyStock', sa.Numeric(precision=18, scale=4), nullable=False, comment='Güvenlik stoğu (plan hesabının veri versiyonundaki malzeme kartından)'),
    sa.Column('SafetyStockShortfall', sa.Numeric(precision=18, scale=4), nullable=False, comment='Güvenlik stoğu açığı: güvenlik stoğu − dönem sonu stok, sıfırın altına inmez'),
    sa.Column('RemainingFirmOrder', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Kesin sipariş (talep satırının boşta kalanı, vade döneminde)'),
    sa.Column('RemainingQuote', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Teklif'),
    sa.Column('RemainingOnHold', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Beklemedeki sipariş'),
    sa.Column('RemainingForecast', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Tahmin'),
    sa.Column('RemainingDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Talep (dört türün toplamı)'),
    sa.Column('RemainingWorkOrder', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Üretim siparişi (üretim ihtiyacı hareketinin boşta kalanı)'),
    sa.Column('RemainingProductionPlan', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Üretim planı'),
    sa.Column('RemainingProductionRequirement', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç · Üretim ihtiyacı (iki türün toplamı)'),
    sa.Column('RemainingRequirement', sa.Numeric(precision=18, scale=4), nullable=False, comment='Kalan ihtiyaç (talep + üretim ihtiyacı)'),
    sa.Column('LateDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Geciken talep: vadesi bu dönemde olup sonra karşılanan'),
    sa.Column('CumulativeLateDemand', sa.Numeric(precision=18, scale=4), nullable=False, comment='Birikimli geciken talep: vadesi bu dönemde ya da önce olan, dönem sonuna kadar karşılanmamış miktar'),
    sa.Column('HasShortage', sa.Boolean(), nullable=False, comment='Eksik: dönem sonu stok < 0 ya da kalan ihtiyaç > 0'),
    sa.PrimaryKeyConstraint('PlanRunId', 'LocationId', 'MaterialId', 'PeriodStart', name=op.f('PK_MaterialPeriod')),
    schema='cache',
    comment='Malzeme × dönem ara sonucu (K-214): dönem tablosu "Malzeme × dönem" (`plan-material-period`) ve Malzeme planı özeti bundan okunur. Plan hesabı × lokasyon × malzeme × senaryonun plan dönemi; satırlar planda hareketi olan, Talep karşılamada plana dahil talebi olan ve güvenlik stoğu tanımlı malzemeler. Plan yazılınca ya da ilk kullanımda kurulur, elle değişiklikte o plan hesabının satırları yenilenir (`app/planning/material_periods.py`). Temin süresi ve Temin süresi içinde burada tutulmaz (bugüne bağlı, okurken hesaplanır).'
    )


def downgrade():
    op.drop_table('MaterialPeriod', schema='cache')
    op.drop_table('PlanCacheState', schema='cache')
