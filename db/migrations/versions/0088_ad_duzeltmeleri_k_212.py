"""0088 · Ad düzeltmeleri: Arz → Tedarik, kısa hareket türleri (K-212)

- Pegging'in tedarik tarafı alanlarının açıklamaları ve etiketleri "Arz" → "Tedarik"; Stok, Üretim siparişi ve Satın alma siparişi satırında
  Alokasyon anahtarının açıklaması; `param.PeggingCriterion` ve `planning.MaterialTransaction` tablo açıklamaları (görünen adlar buradan türer;
  veri sözlüğü eşitlenir). Tablo ve kolon adları değişmez.
- Hareket türleri: "Üretim siparişi ihtiyacı" → "Üretim siparişi", "Üretim planı ihtiyacı" → "Üretim planı" (ana hareket "Üretim ihtiyacı" aynı;
  giriş ile ihtiyaç ana hareketten ve yönden ayrılır). Plan çıktıları ana hareketiyle süzülerek çevrilir.
- Senaryoların kayıtlı pegging sıraları (`param.PeggingCriterion`) çevrilir: liste "Arz" → "Tedarik", ölçüt "Arz tarihi" → "Tedarik tarihi",
  İhtiyaç sırasındaki iki tür. Çevrilmezse eski ad tanımda bulunmadığı için atılır ve kullanıcının sırası sessizce başlangıç sırasına döner.

Veri kaybı yok; ad değişikliği anlamı değiştirmez (yayınlanmış planın içeriği korunur, K-70). Değerler ve açıklamalar geçişte sabittir (K-197).
Denetim izindeki eski kayıtlar eski adla kalır. Geri alış adları ve açıklamaları eski hâline çevirir.

Revision ID: 0088
Revises: 0087
Create Date: 2026-11-30
"""
from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql  # noqa: F401

from dictionary import sync
from models import metadata

revision = '0088'
down_revision = '0087'
branch_labels = None
depends_on = None

SIDE_OLD, SIDE_NEW = 'Arz', 'Tedarik'
DATE_OLD, DATE_NEW = 'Arz tarihi', 'Tedarik tarihi'
NEED_MAIN = 'Üretim ihtiyacı'
TYPES = (('Üretim siparişi ihtiyacı', 'Üretim siparişi'), ('Üretim planı ihtiyacı', 'Üretim planı'))


def _names(forward):
    """Kayıtlı pegging sıraları ve plan çıktılarındaki adlar; tür yalnız ana hareketi "Üretim ihtiyacı" olan satırlarda (İhtiyaç sırasında)."""
    side_a, side_b = (SIDE_OLD, SIDE_NEW) if forward else (SIDE_NEW, SIDE_OLD)
    date_a, date_b = (DATE_OLD, DATE_NEW) if forward else (DATE_NEW, DATE_OLD)
    op.execute(f"UPDATE param.PeggingCriterion SET Side = N'{side_b}' WHERE Side = N'{side_a}'")
    op.execute(f"UPDATE param.PeggingCriterion SET Criterion = N'{date_b}' WHERE Side = N'{side_b}' AND Criterion = N'{date_a}'")
    for old, new in TYPES:
        a, b = (old, new) if forward else (new, old)
        op.execute(f"UPDATE param.PeggingCriterion SET Criterion = N'{b}' WHERE Side = N'İhtiyaç' AND Criterion = N'{a}'")
        op.execute(f"UPDATE planning.MaterialTransaction SET MovementType = N'{b}' WHERE MainMovement = N'{NEED_MAIN}' AND MovementType = N'{a}'")
        op.execute(f"UPDATE planning.Pegging SET DemandMovementType = N'{b}' WHERE DemandMainMovement = N'{NEED_MAIN}' AND DemandMovementType = N'{a}'")
        op.execute(f"UPDATE planning.Pegging SET SupplyMovementType = N'{b}' WHERE SupplyMainMovement = N'{NEED_MAIN}' AND SupplyMovementType = N'{a}'")


def _table_comment(schema, table, text):
    """SQL Server'da var olan tablo açıklaması (MS_Description) create_table_comment ile eklenemez; güncellenir."""
    op.execute(sa.text("EXEC sp_updateextendedproperty @name = N'MS_Description', @value = :v, @level0type = N'SCHEMA', @level0name = :s, "
                       "@level1type = N'TABLE', @level1name = :t").bindparams(v=text, s=schema, t=table))


def upgrade():
    _names(True)
    op.alter_column('Stock', 'AllocationKey',
               existing_type=sa.Unicode(length=60),
               comment="Tedarikin ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz tedarikte yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_comment="Arzın ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz arzda yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_nullable=True,
               schema='core')
    op.alter_column('WorkOrder', 'AllocationKey',
               existing_type=sa.Unicode(length=60),
               comment="Tedarikin ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz tedarikte yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_comment="Arzın ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz arzda yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_nullable=True,
               schema='core')
    op.alter_column('PurchaseOrderLine', 'AllocationKey',
               existing_type=sa.Unicode(length=60),
               comment="Tedarikin ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz tedarikte yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_comment="Arzın ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz arzda yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_nullable=True,
               schema='core')
    _table_comment('param', 'PeggingCriterion', 'Pegging sıralama ölçütleri (K-201): senaryonun İhtiyaç sırası ve Tedarik sırası listeleri; her satır bir ölçüttür, sırasıyla. Ölçütler yukarıdan aşağı uygulanır. Senaryoda satır yoksa başlangıç sırası geçerlidir (`app/params/pegging.py`); ilk kayıtta listenin tamamı yazılır. Bir listede her ölçüt bir kez bulunur. Yön yalnız yönlü ölçütte doludur ("İhtiyaca en yakın" yalnız Tedarik sırasının Dönem ölçütünde).')
    op.alter_column('PeggingCriterion', 'Side',
               existing_type=sa.Unicode(length=10),
               comment='İhtiyaç | Tedarik',
               existing_comment='İhtiyaç | Arz',
               existing_nullable=False,
               schema='param')
    op.alter_column('PeggingCriterion', 'Criterion',
               existing_type=sa.Unicode(length=40),
               comment='Ölçütün adı (Dönem, Kesin sipariş, Stok, Tedarik tarihi…)',
               existing_comment='Ölçütün adı (Dönem, Kesin sipariş, Stok, Arz tarihi…)',
               existing_nullable=False,
               schema='param')
    _table_comment('planning', 'MaterialTransaction', "Malzeme hareketleri (K-202): planın bütün + ve − hareketleri tek tabloda; karar tablolarından ve ERP'den gelen arzdan türetilir, elle değişmez. Türetme `app/planning/derive.py`'dedir (K-205; motor ve fikstür ortak, yazıcı karar satırlarından sonra çağırır). Ana hareket → Hareket türü: Stok (Stok · Kalitedeki stok) · Satın alma (Satın alma siparişi · Satın alma planı) · Üretim (Üretim siparişi · Üretim planı) · Talep (Kesin sipariş · Teklif · Beklemedeki sipariş · Tahmin) · Üretim ihtiyacı (Üretim siparişi · Üretim planı) · Transfer (Alokasyon transferi; iki satır: genelden −, özele +). Tek tanım `app/planning/movements.py`. Tür adı tek başına tekil değildir: Üretim siparişi ve Üretim planı hem Üretim (+) hem Üretim ihtiyacı (−) altındadır; giriş ile ihtiyaç Ana hareketten ve Yön'den ayrılır (K-212). No (ana harekete göre, K-212): Üretim ve Satın alma: planda tedarik planı no, siparişte sipariş no · Talep: satış sipariş no (Tahmin boş) · Üretim ihtiyacı: ihtiyacı doğuran üretimin no'su (planda tedarik planı no, siparişte sipariş no) · Stok ve Transfer: boş.")
    op.alter_column('MaterialTransaction', 'MovementType',
               existing_type=sa.Unicode(length=30),
               comment='Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Alokasyon transferi',
               existing_comment='Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Üretim siparişi ihtiyacı | Üretim planı ihtiyacı | Alokasyon transferi',
               existing_nullable=False,
               schema='planning')
    op.alter_column('Pegging', 'SupplyTransactionId',
               existing_type=sa.BigInteger(),
               comment='Tedarik hareketi (+)',
               existing_comment='Arz hareketi (+)',
               existing_nullable=False,
               schema='planning')
    op.alter_column('Pegging', 'SupplyMainMovement',
               existing_type=sa.Unicode(length=20),
               comment='Tedarik hareketinin ana hareketi: Stok | Satın alma | Üretim | Talep | Üretim ihtiyacı | Transfer',
               existing_comment='Arz hareketinin ana hareketi: Stok | Satın alma | Üretim | Talep | Üretim ihtiyacı | Transfer',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyMovementType',
               existing_type=sa.Unicode(length=30),
               comment='Tedarik hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Alokasyon transferi',
               existing_comment='Arz hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Üretim siparişi ihtiyacı | Üretim planı ihtiyacı | Alokasyon transferi',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyDocumentNo',
               existing_type=sa.Unicode(length=30),
               comment="Tedarik hareketinin no'su",
               existing_comment="Arz hareketinin no'su",
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyPeriodStart',
               existing_type=mssql.DATE(),
               comment='Tedarik hareketinin döneminin ilk günü',
               existing_comment='Arz hareketinin döneminin ilk günü',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyPeriodEnd',
               existing_type=mssql.DATE(),
               comment='Tedarik hareketinin döneminin son günü',
               existing_comment='Arz hareketinin döneminin son günü',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyMovementDate',
               existing_type=mssql.DATE(),
               comment='Tedarik hareketinin tarihi',
               existing_comment='Arz hareketinin tarihi',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyAllocationLevel',
               existing_type=sa.Unicode(length=10),
               comment='Tedarik hareketinin alokasyon seviyesi: Sipariş | Proje | Müşteri',
               existing_comment='Arz hareketinin alokasyon seviyesi: Sipariş | Proje | Müşteri',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyAllocationKey',
               existing_type=sa.Unicode(length=60),
               comment='Tedarik hareketinin alokasyon anahtarı',
               existing_comment='Arz hareketinin alokasyon anahtarı',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'DemandMovementType',
               existing_type=sa.Unicode(length=30),
               comment='İhtiyaç hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Alokasyon transferi',
               existing_comment='İhtiyaç hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Üretim siparişi ihtiyacı | Üretim planı ihtiyacı | Alokasyon transferi',
               existing_nullable=True,
               schema='planning')
    if not context.is_offline_mode():  # bağlantısız SQL betiğinde satırlar yazılmaz; ilk bağlantılı geçişte kurulur
        sync(op.get_bind(), metadata)


def downgrade():
    _names(False)
    op.alter_column('Pegging', 'DemandMovementType',
               existing_type=sa.Unicode(length=30),
               comment='İhtiyaç hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Üretim siparişi ihtiyacı | Üretim planı ihtiyacı | Alokasyon transferi',
               existing_comment='İhtiyaç hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Alokasyon transferi',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyAllocationKey',
               existing_type=sa.Unicode(length=60),
               comment='Arz hareketinin alokasyon anahtarı',
               existing_comment='Tedarik hareketinin alokasyon anahtarı',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyAllocationLevel',
               existing_type=sa.Unicode(length=10),
               comment='Arz hareketinin alokasyon seviyesi: Sipariş | Proje | Müşteri',
               existing_comment='Tedarik hareketinin alokasyon seviyesi: Sipariş | Proje | Müşteri',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyMovementDate',
               existing_type=mssql.DATE(),
               comment='Arz hareketinin tarihi',
               existing_comment='Tedarik hareketinin tarihi',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyPeriodEnd',
               existing_type=mssql.DATE(),
               comment='Arz hareketinin döneminin son günü',
               existing_comment='Tedarik hareketinin döneminin son günü',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyPeriodStart',
               existing_type=mssql.DATE(),
               comment='Arz hareketinin döneminin ilk günü',
               existing_comment='Tedarik hareketinin döneminin ilk günü',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyDocumentNo',
               existing_type=sa.Unicode(length=30),
               comment="Arz hareketinin no'su",
               existing_comment="Tedarik hareketinin no'su",
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyMovementType',
               existing_type=sa.Unicode(length=30),
               comment='Arz hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Üretim siparişi ihtiyacı | Üretim planı ihtiyacı | Alokasyon transferi',
               existing_comment='Tedarik hareketinin türü: Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Alokasyon transferi',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyMainMovement',
               existing_type=sa.Unicode(length=20),
               comment='Arz hareketinin ana hareketi: Stok | Satın alma | Üretim | Talep | Üretim ihtiyacı | Transfer',
               existing_comment='Tedarik hareketinin ana hareketi: Stok | Satın alma | Üretim | Talep | Üretim ihtiyacı | Transfer',
               existing_nullable=True,
               schema='planning')
    op.alter_column('Pegging', 'SupplyTransactionId',
               existing_type=sa.BigInteger(),
               comment='Arz hareketi (+)',
               existing_comment='Tedarik hareketi (+)',
               existing_nullable=False,
               schema='planning')
    op.alter_column('MaterialTransaction', 'MovementType',
               existing_type=sa.Unicode(length=30),
               comment='Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Üretim siparişi ihtiyacı | Üretim planı ihtiyacı | Alokasyon transferi',
               existing_comment='Stok | Kalitedeki stok | Satın alma siparişi | Satın alma planı | Üretim siparişi | Üretim planı | Kesin sipariş | Teklif | Beklemedeki sipariş | Tahmin | Alokasyon transferi',
               existing_nullable=False,
               schema='planning')
    _table_comment('planning', 'MaterialTransaction', "Malzeme hareketleri (K-202): planın bütün + ve − hareketleri tek tabloda; karar tablolarından ve ERP'den gelen arzdan türetilir, elle değişmez. Türetme `app/planning/derive.py`'dedir (K-205; motor ve fikstür ortak, yazıcı karar satırlarından sonra çağırır). Ana hareket → Hareket türü: Stok (Stok · Kalitedeki stok) · Satın alma (Satın alma siparişi · Satın alma planı) · Üretim (Üretim siparişi · Üretim planı) · Talep (Kesin sipariş · Teklif · Beklemedeki sipariş · Tahmin) · Üretim ihtiyacı (Üretim siparişi ihtiyacı · Üretim planı ihtiyacı) · Transfer (Alokasyon transferi; iki satır: genelden −, özele +). Tek tanım `app/planning/movements.py`. No: Üretim planı ve Satın alma planı: tedarik planı no · Üretim siparişi ve Satın alma siparişi: sipariş no · Kesin sipariş, Teklif, Beklemedeki sipariş: satış sipariş no · Üretim ihtiyacı: ihtiyacı doğuran üretimin no'su · Stok, Tahmin, Alokasyon transferi: boş.")
    op.alter_column('PeggingCriterion', 'Criterion',
               existing_type=sa.Unicode(length=40),
               comment='Ölçütün adı (Dönem, Kesin sipariş, Stok, Arz tarihi…)',
               existing_comment='Ölçütün adı (Dönem, Kesin sipariş, Stok, Tedarik tarihi…)',
               existing_nullable=False,
               schema='param')
    op.alter_column('PeggingCriterion', 'Side',
               existing_type=sa.Unicode(length=10),
               comment='İhtiyaç | Arz',
               existing_comment='İhtiyaç | Tedarik',
               existing_nullable=False,
               schema='param')
    _table_comment('param', 'PeggingCriterion', 'Pegging sıralama ölçütleri (K-201): senaryonun İhtiyaç sırası ve Arz sırası listeleri; her satır bir ölçüttür, sırasıyla. Ölçütler yukarıdan aşağı uygulanır. Senaryoda satır yoksa başlangıç sırası geçerlidir (`app/params/pegging.py`); ilk kayıtta listenin tamamı yazılır. Bir listede her ölçüt bir kez bulunur. Yön yalnız yönlü ölçütte doludur ("İhtiyaca en yakın" yalnız arzın Dönem ölçütünde).')
    op.alter_column('PurchaseOrderLine', 'AllocationKey',
               existing_type=sa.Unicode(length=60),
               comment="Arzın ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz arzda yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_comment="Tedarikin ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz tedarikte yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_nullable=True,
               schema='core')
    op.alter_column('WorkOrder', 'AllocationKey',
               existing_type=sa.Unicode(length=60),
               comment="Arzın ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz arzda yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_comment="Tedarikin ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz tedarikte yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_nullable=True,
               schema='core')
    op.alter_column('Stock', 'AllocationKey',
               existing_type=sa.Unicode(length=60),
               comment="Arzın ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz arzda yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_comment="Tedarikin ayrıldığı sahibin anahtarı; satırda ERP'nin yazdığı en detaylı sahipten: sipariş (sipariş no, satır ve alt satır dik çizgiyle; kalemsiz tedarikte yalnız sipariş no), proje kodu ya da müşteri kodu. Sahip sistemde bulunmasa da kapansa da anahtar kalır; lokasyon anahtara girmez; malzeme özel alokasyonlu değilse boştur (K-198)",
               existing_nullable=True,
               schema='core')
    if not context.is_offline_mode():
        sync(op.get_bind(), metadata)
