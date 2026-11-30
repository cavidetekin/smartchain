"""0087 · Hazır Gantt ayarı (K-208): adm.GanttPreset, ürünle gelen Gantt yapılandırmasının System owner'ın düzenlediği hâli

Hazır ayar başına tek satır; satır yoksa ürünün varsayılanı (kodda) geçerlidir. "Ürün varsayılanına dön" satırı siler. Yeni tablo; veri kaybı yok.

Revision ID: 0087
Revises: 0086
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql


revision = '0087'
down_revision = '0086'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('GanttPreset',
    sa.Column('Name', sa.Unicode(length=60), autoincrement=False, nullable=False, comment='Hazır ayarın adı (ör. isi-haritasi)'),
    sa.Column('Definition', sa.NVARCHAR(), nullable=False, comment='Gantt ayarı; JSON, sürümlü (docs/08 `view.gantt`)'),
    sa.Column('UpdatedAt', mssql.DATETIME2(), nullable=False, comment='Son değişiklik zamanı'),
    sa.Column('UpdatedBy', sa.Integer(), nullable=False, comment='Kaydeden (System owner)'),
    sa.ForeignKeyConstraint(['UpdatedBy'], ['adm.AppUser.Id'], name=op.f('FK_GanttPreset_UpdatedBy')),
    sa.PrimaryKeyConstraint('Name', name=op.f('PK_GanttPreset')),
    schema='adm',
    comment="Hazır Gantt ayarının System owner'ın düzenlediği hâli (K-208): ürünle gelen yapılandırma (8.2'de Kaynak doluluk ekranının sekme içerikleri) başına tek satır. Satır yoksa ürünün varsayılanı geçerlidir; \"Ürün varsayılanına dön\" satırı siler. Sürüm güncellemesi ürünün varsayılanını değiştirir, bu satıra dokunmaz."
    )


def downgrade():
    op.drop_table('GanttPreset', schema='adm')
