"""0092 · Ortak bileşenler ve altyapı (8.4A; K-221, K-223, K-224, K-226)

Yeni tablolar: `adm.CalculatedField` (hesaplanan alan, K-221), `adm.ScreenTab` (ekran ve detay sekmeleri, K-223), `adm.DashboardPart` ve
`adm.DashboardFilter` (pano parçası ve ortak filtre alanı, K-224). `adm.FieldDefinition`'a `FieldKind` (Veri · Sistem · Hesaplanan; var olan satırlar
Veri) ve FieldClass açıklamasına "Önbellek". `adm.ViewPreset` tablo açıklamasında "süzgeç" yerine "filtre" (K-226; var olan açıklama
sp_updateextendedproperty ile güncellenir, 0088 kalıbı). Veri sözlüğü docs'tan eşitlenir: önbellek tabloları ve sistem alanları Tür "Sistem" ile girer
(listelerin hesapladığı kolonlar API başlarken eklenir, app/api/services/field_definitions.sync_dictionary). Geri alış hepsini kaldırır; yeni tablolardaki
tanımlar (sekme, pano, hesaplanan alan) ve sözlüğün Veri dışındaki satırları silinir.

Revision ID: 0092
Revises: 0091
Create Date: 2026-12-03
"""
from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from dictionary import sync
from models import metadata

revision = '0092'
down_revision = '0091'
branch_labels = None
depends_on = None

OLD_PRESET_COMMENT = 'Hazır görünümün System owner\'ın düzenlediği hâli (K-213; K-208\'in hazır Gantt ayarı genelleşti, geçiş 0089): ürünle gelen hazır görünüm başına tek satır; bütün görünüm içeriği (kolonlar, süzgeç, sıralama, Gantt, pivot, grafik). Satır yoksa ürünün varsayılanı geçerlidir; "Ürün varsayılanına dön" satırı siler. Sürüm güncellemesi ürünün varsayılanını değiştirir, bu satıra dokunmaz. 0087\'den kalan satırın içeriği yalnız Gantt ayarıdır; okunurken ürün varsayılanının Gantt\'ının yerine geçer.'
NEW_PRESET_COMMENT = 'Hazır görünümün System owner\'ın düzenlediği hâli (K-213; K-208\'in hazır Gantt ayarı genelleşti, geçiş 0089): ürünle gelen hazır görünüm başına tek satır; bütün görünüm içeriği (kolonlar, filtre, sıralama, Gantt, pivot, grafik). Eklenen sekmenin varsayılan görünümü de burada (K-223; ad `sekme-<sekme kimliği>`, kapsam `<liste>#sekme-<sekme kimliği>`); onun ürün varsayılanı listenin Standart\'ıdır. Satır yoksa ürünün varsayılanı geçerlidir; "Ürün varsayılanına dön" satırı siler. Sürüm güncellemesi ürünün varsayılanını değiştirir, bu satıra dokunmaz. 0087\'den kalan satırın içeriği yalnız Gantt ayarıdır; okunurken ürün varsayılanının Gantt\'ının yerine geçer.'


def _preset_comment(text):
    """Var olan tablo açıklaması (MS_Description) create_table_comment ile eklenemez; güncellenir (0088 kalıbı)."""
    op.execute(sa.text("EXEC sp_updateextendedproperty @name = N'MS_Description', @value = :v, @level0type = N'SCHEMA', @level0name = N'adm', "
                       "@level1type = N'TABLE', @level1name = N'ViewPreset'").bindparams(v=text))


def upgrade():
    op.create_table('CalculatedField',
    sa.Column('Id', sa.Integer(), autoincrement=True, nullable=False, comment='Hesaplanan alan kimliği'),
    sa.Column('TableName', sa.Unicode(length=60), nullable=False, comment='Bağlı olduğu tablo ya da liste (veri sözlüğündeki adı)'),
    sa.Column('FieldName', sa.Unicode(length=60), nullable=False, comment='Alanın adı (Calc_1, Calc_2 …); sistem verir'),
    sa.Column('Label', sa.Unicode(length=100), nullable=False, comment='Etiket; en çok 40 karakter girilir'),
    sa.Column('Description', sa.Unicode(length=400), nullable=True, comment='Açıklama'),
    sa.Column('Formula', sa.Unicode(length=4000), nullable=False, comment='Formül metni (ör. [Geciken] / [Talep] * 100)'),
    sa.Column('ResultKind', sa.Unicode(length=20), server_default=sa.text("N'Sayı'"), nullable=False, comment='Sonucun türü: Sayı | Tarih | Metin | Evet/Hayır'),
    sa.Column('Decimals', sa.Integer(), nullable=True, comment='Ondalık basamak (sayıda)'),
    sa.Column('IsPercent', sa.Boolean(), server_default=sa.text('0'), nullable=False, comment='Yüzde olarak gösterilir'),
    sa.Column('DefaultAggregate', sa.Unicode(length=20), nullable=True, comment='Ara toplam yöntemi: Toplam | Ortalama | Ağırlıklı ortalama | En küçük | En büyük | Say | Yok'),
    sa.Column('WeightField', sa.Unicode(length=200), nullable=True, comment='Ağırlıklı ortalamanın ağırlık alanı'),
    sa.Column('IsActive', sa.Boolean(), server_default=sa.text('1'), nullable=False, comment='Aktif'),
    sa.Column('CreatedBy', sa.Integer(), nullable=True, comment='Oluşturan'),
    sa.Column('CreatedAt', mssql.DATETIME2(), nullable=False, comment='Oluşturma zamanı'),
    sa.Column('UpdatedBy', sa.Integer(), nullable=True, comment='Son değiştiren'),
    sa.Column('UpdatedAt', mssql.DATETIME2(), nullable=False, comment='Son değişiklik zamanı'),
    sa.ForeignKeyConstraint(['CreatedBy'], ['adm.AppUser.Id'], name=op.f('FK_CalculatedField_CreatedBy')),
    sa.ForeignKeyConstraint(['UpdatedBy'], ['adm.AppUser.Id'], name=op.f('FK_CalculatedField_UpdatedBy')),
    sa.PrimaryKeyConstraint('Id', name=op.f('PK_CalculatedField')),
    schema='adm',
    comment="Hesaplanan alan (K-221, fonksiyon 106): Admin ve System owner'ın tanımladığı, şirket genelindeki alan. Formül tablonun alanları ve ilişkili alanlarla yazılır, sunucuda satır düzeyinde hesaplanır; her alanın veri sözlüğünde satırı vardır (FieldKind Hesaplanan), etiketi oradan gelir."
    )
    op.create_index('UX_CalculatedField_TableName_FieldName', 'CalculatedField', ['TableName', 'FieldName'], unique=True, schema='adm')
    op.create_table('ScreenTab',
    sa.Column('Id', sa.Integer(), autoincrement=True, nullable=False, comment='Sekme kimliği'),
    sa.Column('ScreenNo', sa.Unicode(length=10), nullable=False, comment='Ekran numarası (ör. 15)'),
    sa.Column('Area', sa.Unicode(length=10), nullable=False, comment='Yer: Ekran | Detay'),
    sa.Column('Origin', sa.Unicode(length=10), nullable=False, comment='Köken: Ürün | Eklenen'),
    sa.Column('ProductKey', sa.Unicode(length=60), nullable=True, comment='Ürün sekmesinin kodu (app/shared/screen-tabs.json); eklenen sekmede boş'),
    sa.Column('TabType', sa.Unicode(length=10), server_default=sa.text("N'Tablo'"), nullable=False, comment='Sekme türü: Tablo | Pano'),
    sa.Column('Name', sa.Unicode(length=60), nullable=True, comment='Sekme adı; ürün sekmesinde boşsa ürünün adı'),
    sa.Column('ListName', sa.Unicode(length=60), nullable=True, comment='Tablo sekmesinin listesi (veri sözlüğündeki tablonun listesi)'),
    sa.Column('SortOrder', sa.Integer(), server_default=sa.text('0'), nullable=False, comment='Sıra'),
    sa.Column('IsHidden', sa.Boolean(), server_default=sa.text('0'), nullable=False, comment='Gizli'),
    sa.Column('IsRemoved', sa.Boolean(), server_default=sa.text('0'), nullable=False, comment='Kaldırılmış (yalnız ürün sekmesi; eklenen sekme kaldırılınca silinir)'),
    sa.Column('Roles', sa.Unicode(length=200), nullable=True, comment='Gören roller, virgülle; System owner her zaman görür; boşsa herkes'),
    sa.Column('FixedFilter', sa.NVARCHAR(), nullable=True, comment='Sabit filtre; JSON, koşul grupları (grup içi VE, gruplar arası VEYA)'),
    sa.Column('DetailPath', sa.NVARCHAR(), nullable=True, comment='Detay sekmesinin üst kayda yolu (en çok 3 adım) ve üst kayıttan değer eşlemeleri; JSON'),
    sa.Column('CreatedBy', sa.Integer(), nullable=True, comment='Ekleyen'),
    sa.Column('CreatedAt', mssql.DATETIME2(), nullable=False, comment='Ekleme zamanı'),
    sa.Column('UpdatedBy', sa.Integer(), nullable=True, comment='Son değiştiren'),
    sa.Column('UpdatedAt', mssql.DATETIME2(), nullable=False, comment='Son değişiklik zamanı'),
    sa.ForeignKeyConstraint(['CreatedBy'], ['adm.AppUser.Id'], name=op.f('FK_ScreenTab_CreatedBy')),
    sa.ForeignKeyConstraint(['UpdatedBy'], ['adm.AppUser.Id'], name=op.f('FK_ScreenTab_UpdatedBy')),
    sa.PrimaryKeyConstraint('Id', name=op.f('PK_ScreenTab')),
    schema='adm',
    comment='Ekran ve detay sekmesi (K-223, fonksiyon 104): ürünle gelen sekmenin System owner\'ın değiştirdiği hâli (sıra, ad, gizli, kaldırılmış) ya da eklenen sekme (Tablo ya da Pano). Ürün sekmesinin satırı yoksa ürünün varsayılanı geçerlidir; "Ürün varsayılanına dön" ürün satırlarını siler, eklenen sekmelere dokunmaz. Ürün güncellemesinde korunur.'
    )
    op.create_index(op.f('IX_ScreenTab_ScreenNo'), 'ScreenTab', ['ScreenNo'], unique=False, schema='adm')
    op.create_table('DashboardFilter',
    sa.Column('Id', sa.Integer(), autoincrement=True, nullable=False, comment='Kayıt kimliği'),
    sa.Column('TabId', sa.Integer(), nullable=False, comment='Pano sekmesi'),
    sa.Column('Seq', sa.Integer(), nullable=False, comment='Sıra'),
    sa.Column('TableName', sa.Unicode(length=60), nullable=False, comment='Alanın tablosu (veri sözlüğü)'),
    sa.Column('FieldName', sa.Unicode(length=200), nullable=False, comment='Alan; ilişkili alan yolu olabilir'),
    sa.ForeignKeyConstraint(['TabId'], ['adm.ScreenTab.Id'], name=op.f('FK_DashboardFilter_TabId')),
    sa.PrimaryKeyConstraint('Id', name=op.f('PK_DashboardFilter')),
    schema='adm',
    comment='Panonun ortak filtre alanı (K-224): Admin ve System owner düzenleme kipinde seçer; değeri herkes seçer (kullanıcı başına tarayıcıda hatırlanır).'
    )
    op.create_table('DashboardPart',
    sa.Column('Id', sa.Integer(), autoincrement=True, nullable=False, comment='Parça kimliği'),
    sa.Column('TabId', sa.Integer(), nullable=False, comment='Pano sekmesi'),
    sa.Column('PartType', sa.Unicode(length=20), nullable=False, comment='Tür: Özet kartlar | Tablo | Pivot | Gantt | Grafik'),
    sa.Column('ListName', sa.Unicode(length=60), nullable=False, comment='Liste'),
    sa.Column('Title', sa.Unicode(length=100), nullable=False, comment='Başlık'),
    sa.Column('X', sa.Integer(), server_default=sa.text('0'), nullable=False, comment='Kolon (0–11)'),
    sa.Column('Y', sa.Integer(), server_default=sa.text('0'), nullable=False, comment='Satır'),
    sa.Column('W', sa.Integer(), server_default=sa.text('6'), nullable=False, comment='Genişlik (kolon; en az 2)'),
    sa.Column('H', sa.Integer(), server_default=sa.text('4'), nullable=False, comment='Yükseklik (satır; en az 2)'),
    sa.Column('Definition', sa.NVARCHAR(), nullable=False, comment='Parçanın görünüm içeriği; JSON (docs/08 görünüm içeriği)'),
    sa.Column('UpdatedBy', sa.Integer(), nullable=True, comment='Son değiştiren'),
    sa.Column('UpdatedAt', mssql.DATETIME2(), nullable=False, comment='Son değişiklik zamanı'),
    sa.ForeignKeyConstraint(['TabId'], ['adm.ScreenTab.Id'], name=op.f('FK_DashboardPart_TabId')),
    sa.ForeignKeyConstraint(['UpdatedBy'], ['adm.AppUser.Id'], name=op.f('FK_DashboardPart_UpdatedBy')),
    sa.PrimaryKeyConstraint('Id', name=op.f('PK_DashboardPart')),
    schema='adm',
    comment='Pano parçası (K-224, fonksiyon 105): Pano sekmesindeki standart bileşen (Özet kartlar, Tablo, Pivot, Gantt, Grafik) ve 12 kolonlu ızgaradaki yeri. Parça kendi görünüm tanımını taşır.'
    )
    op.add_column('FieldDefinition', sa.Column('FieldKind', sa.Unicode(length=20), server_default=sa.text("N'Veri'"), nullable=False, comment="Alanın türü: Veri (K-221) | Sistem (sistemin hesapladığı alan; listenin hesapladığı kolonlar liste adına ayrı satırda) | Hesaplanan (Admin ve System owner'ın tanımladığı alan, CalculatedField)"), schema='adm')
    op.alter_column('FieldDefinition', 'FieldClass',
               existing_type=sa.NVARCHAR(length=15, collation='Latin1_General_100_CI_AS_SC'),
               comment='Ana veri | Parametre | İşlem verisi | Plan | Önbellek (K-221)',
               existing_comment='Ana veri | Parametre | İşlem verisi | Plan',
               existing_nullable=False,
               schema='adm')
    _preset_comment(NEW_PRESET_COMMENT)
    if not context.is_offline_mode():  # bağlantısız SQL betiğinde satırlar yazılmaz; ilk bağlantılı geçişte ya da API başlarken kurulur
        sync(op.get_bind(), metadata)


def downgrade():
    _preset_comment(OLD_PRESET_COMMENT)
    op.execute("DELETE FROM adm.FieldDefinition WHERE FieldKind <> N'Veri'")  # sistem, liste ve hesaplanan alan satırları (K-221)
    op.alter_column('FieldDefinition', 'FieldClass',
               existing_type=sa.NVARCHAR(length=15, collation='Latin1_General_100_CI_AS_SC'),
               comment='Ana veri | Parametre | İşlem verisi | Plan',
               existing_comment='Ana veri | Parametre | İşlem verisi | Plan | Önbellek (K-221)',
               existing_nullable=False,
               schema='adm')
    op.drop_column('FieldDefinition', 'FieldKind', schema='adm', mssql_drop_default=True)
    op.drop_table('DashboardPart', schema='adm')
    op.drop_table('DashboardFilter', schema='adm')
    op.drop_index(op.f('IX_ScreenTab_ScreenNo'), table_name='ScreenTab', schema='adm')
    op.drop_table('ScreenTab', schema='adm')
    op.drop_index('UX_CalculatedField_TableName_FieldName', table_name='CalculatedField', schema='adm')
    op.drop_table('CalculatedField', schema='adm')
