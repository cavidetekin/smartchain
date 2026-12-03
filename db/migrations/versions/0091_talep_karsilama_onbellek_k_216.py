"""0091 · Talep karşılama: malzeme × dönem önbelleğine üç kolon (K-216)

`cache.MaterialPeriod`'a Zamanında karşılanan (`OnTimeFulfilled`), Geciken karşılanan (`LateFulfilled`) ve Vadesi gelen talep (`DueDemand`).
Tablo açıklamasına talep karşılama notu eklenir. Önbellek veri değildir (plan çıktılarından hesaplanır, K-214): kolonlar eklenmeden önce satırları ve durumu silinir; ilk kullanımda yeni kodla
(hesap kodu sürümü 2) yeniden kurulur. Geri alış kolonları kaldırır ve önbelleği yine boşaltır; kaybolan bir veri olmaz.

Revision ID: 0091
Revises: 0090
Create Date: 2026-12-02
"""
from alembic import op
import sqlalchemy as sa

revision = '0091'
down_revision = '0090'
branch_labels = None
depends_on = None

COLUMNS = (
    ("OnTimeFulfilled", "Zamanında karşılanan: bu dönemde karşılanan, vadesi bu dönem ya da sonra olan talep (K-216)"),
    ("LateFulfilled", "Geciken karşılanan: bu dönemde karşılanan, vadesi daha önceki bir dönemde olan talep (K-216)"),
    ("DueDemand", "Vadesi gelen talep: vadesi bu dönemde olan plana dahil talebin miktarı (K-216)"),
)


OLD_COMMENT = 'Malzeme × dönem ara sonucu (K-214): dönem tablosu "Malzeme × dönem" (`plan-material-period`) ve Malzeme planı özeti bundan okunur. Plan hesabı × lokasyon × malzeme × senaryonun plan dönemi; satırlar planda hareketi olan, Talep karşılamada plana dahil talebi olan ve güvenlik stoğu tanımlı malzemeler. Plan yazılınca ya da ilk kullanımda kurulur, elle değişiklikte o plan hesabının satırları yenilenir (`app/planning/material_periods.py`). Temin süresi ve Temin süresi içinde burada tutulmaz (bugüne bağlı, okurken hesaplanır).'
NEW_COMMENT = OLD_COMMENT + ' Talep karşılama (K-216): Zamanında karşılanan + Geciken karşılanan = Talep (karşılama döneminde); Vadesi gelen talep vade döneminde. Karşılanmayan talep ayrı kolon değildir: Kalan ihtiyaç · Talep (vadesi bu dönemde olup peg edilmemiş talep).'


def _table_comment(text):
    """SQL Server'da var olan tablo açıklaması (MS_Description) create_table_comment ile eklenemez; güncellenir (0088 kalıbı)."""
    op.execute(sa.text("EXEC sp_updateextendedproperty @name = N'MS_Description', @value = :v, @level0type = N'SCHEMA', @level0name = N'cache', "
                       "@level1type = N'TABLE', @level1name = N'MaterialPeriod'").bindparams(v=text))


def _empty():
    op.execute("DELETE FROM cache.MaterialPeriod")
    op.execute("DELETE FROM cache.PlanCacheState WHERE CacheName = N'material-period'")


def upgrade():
    _empty()
    for name, comment in COLUMNS:
        op.add_column('MaterialPeriod', sa.Column(name, sa.Numeric(precision=18, scale=4), nullable=False, comment=comment), schema='cache')
    _table_comment(NEW_COMMENT)


def downgrade():
    _empty()
    for name, _comment in reversed(COLUMNS):
        op.drop_column('MaterialPeriod', name, schema='cache')
    _table_comment(OLD_COMMENT)
