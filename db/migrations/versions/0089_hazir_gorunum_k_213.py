"""0089 · Hazır görünüm (K-213): adm.GanttPreset → adm.ViewPreset

8.1'in hazır Gantt ayarı bütün görünüm türlerine (kolonlar, süzgeç, Gantt, pivot, grafik) genelleşti. Tablo ve kısıtlar yeniden adlanır, görünüm
anahtarı (`Scope`, ör. master-resource-group#kaynak-doluluk) eklenir; var olan satırlar Planlama › Gantt'ın kapsamına (`master-resource-group#gantt`)
yazılır. Satırların içeriği değişmez: 0087'den kalan içerik yalnız Gantt ayarıdır, okunurken ürün varsayılanının Gantt'ının yerine geçer.
Veri kaybı yok. Geri alış `Scope`'u düşürür, adları ve açıklamaları eski hâline çevirir.

Revision ID: 0089
Revises: 0088
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa

revision = '0089'
down_revision = '0088'
branch_labels = None
depends_on = None

OLD_TABLE = ("Hazır Gantt ayarının System owner'ın düzenlediği hâli (K-208): ürünle gelen yapılandırma (8.2'de Kaynak doluluk ekranının sekme içerikleri) "
             "başına tek satır. Satır yoksa ürünün varsayılanı geçerlidir; \"Ürün varsayılanına dön\" satırı siler. Sürüm güncellemesi ürünün varsayılanını "
             "değiştirir, bu satıra dokunmaz.")
NEW_TABLE = 'Hazır görünümün System owner\'ın düzenlediği hâli (K-213; K-208\'in hazır Gantt ayarı genelleşti, geçiş 0089): ürünle gelen hazır görünüm başına tek satır; bütün görünüm içeriği (kolonlar, süzgeç, sıralama, Gantt, pivot, grafik). Satır yoksa ürünün varsayılanı geçerlidir; "Ürün varsayılanına dön" satırı siler. Sürüm güncellemesi ürünün varsayılanını değiştirir, bu satıra dokunmaz. 0087\'den kalan satırın içeriği yalnız Gantt ayarıdır; okunurken ürün varsayılanının Gantt\'ının yerine geçer.'


def _table_comment(name, text):
    op.execute(sa.text("EXEC sp_updateextendedproperty @name = N'MS_Description', @value = :v, @level0type = N'SCHEMA', @level0name = N'adm', "
                       "@level1type = N'TABLE', @level1name = :t").bindparams(v=text, t=name))


def _rename_constraints(a, b):
    op.execute(f"EXEC sp_rename N'adm.PK_{a}', N'PK_{b}', N'OBJECT'")
    op.execute(f"EXEC sp_rename N'adm.FK_{a}_UpdatedBy', N'FK_{b}_UpdatedBy', N'OBJECT'")


def upgrade():
    op.rename_table('GanttPreset', 'ViewPreset', schema='adm')
    _rename_constraints('GanttPreset', 'ViewPreset')
    op.add_column('ViewPreset', sa.Column('Scope', sa.Unicode(length=150), nullable=True,
                                          comment='Görünüm anahtarı: liste ve kapsam (ör. master-resource-group#kaynak-doluluk)'), schema='adm')
    op.execute("UPDATE adm.ViewPreset SET Scope = N'master-resource-group#gantt'")
    op.alter_column('ViewPreset', 'Scope', existing_type=sa.Unicode(length=150), nullable=False,
                    existing_comment='Görünüm anahtarı: liste ve kapsam (ör. master-resource-group#kaynak-doluluk)', schema='adm')
    op.alter_column('ViewPreset', 'Name', existing_type=sa.Unicode(length=60), comment='Hazır görünümün adı (ör. doluluk)',
                    existing_comment='Hazır ayarın adı (ör. isi-haritasi)', existing_nullable=False, schema='adm')
    op.alter_column('ViewPreset', 'Definition', existing_type=sa.NVARCHAR(), comment='Görünüm içeriği; JSON, sürümlü (docs/08 görünüm içeriği)',
                    existing_comment='Gantt ayarı; JSON, sürümlü (docs/08 `view.gantt`)', existing_nullable=False, schema='adm')
    _table_comment('ViewPreset', NEW_TABLE)


def downgrade():
    _table_comment('ViewPreset', OLD_TABLE)
    op.alter_column('ViewPreset', 'Definition', existing_type=sa.NVARCHAR(), comment='Gantt ayarı; JSON, sürümlü (docs/08 `view.gantt`)',
                    existing_comment='Görünüm içeriği; JSON, sürümlü (docs/08 görünüm içeriği)', existing_nullable=False, schema='adm')
    op.alter_column('ViewPreset', 'Name', existing_type=sa.Unicode(length=60), comment='Hazır ayarın adı (ör. isi-haritasi)',
                    existing_comment='Hazır görünümün adı (ör. doluluk)', existing_nullable=False, schema='adm')
    op.drop_column('ViewPreset', 'Scope', schema='adm')
    _rename_constraints('ViewPreset', 'GanttPreset')
    op.rename_table('ViewPreset', 'GanttPreset', schema='adm')
