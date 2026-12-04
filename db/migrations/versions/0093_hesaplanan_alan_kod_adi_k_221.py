"""0093 · Hesaplanan alanın kod adı (8.4A demo düzeltmesi; K-221)

Kod adı `Calc_<n>` yerine `Calculated_<nn>` (en az iki hane: Calculated_01 … Calculated_99, Calculated_100). Eski adlar yeni ada taşınır:
`adm.CalculatedField` (FieldName; Formula ve WeightField içindeki başvurular, ör. `[Calc_1]`), `adm.FieldDefinition.FieldName` (sözlük satırı) ve
adı JSON içinde taşıyan tanımlar: görünümler (`adm.TableView`, `adm.TableViewStandard` Definition ve KnownFields, `adm.ViewPreset`), sekmelerin
sabit filtresi ve detay yolu (`adm.ScreenTab`), pano parçası ve ortak filtre alanı (`adm.DashboardPart.Definition`, `adm.DashboardFilter.FieldName`).
Eşleşme tam addır: `Calc_1`, `Calc_10`'u bozmaz; karşılaştırma ekleri (`Calc_1__a`) ve ilişkili yollar (`MaterialId/Calc_1`) da taşınır. Değiştirilen
yazı yalnız harf, rakam ve alt çizgidir; JSON yapısı bozulmaz. İz kaydı (`adm.AuditLog`) geçmiştir, değişmez. `adm.CalculatedField.FieldName`
kolon açıklaması (MS_Description) docs/02'den güncellenir. Geri alış adları geri çevirir.

Revision ID: 0093
Revises: 0092
Create Date: 2026-12-04
"""
import re

from alembic import op
import sqlalchemy as sa

revision = '0093'
down_revision = '0092'
branch_labels = None
depends_on = None

OLD_COMMENT = 'Alanın adı (Calc_1, Calc_2 …); sistem verir'
NEW_COMMENT = 'Alanın adı (Calculated_01, Calculated_02 … Calculated_99, Calculated_100 …); sistem kimlikten verir'

# (tablo, anahtar kolonları, ad taşıyan kolonlar); geçiş güncel modelden okumaz (K-197)
TARGETS = (
    ("adm.CalculatedField", ("Id",), ("FieldName", "Formula", "WeightField")),
    ("adm.FieldDefinition", ("TableName", "FieldName"), ("FieldName",)),
    ("adm.TableView", ("Id",), ("Definition",)),
    ("adm.TableViewStandard", ("ListName",), ("Definition", "KnownFields")),
    ("adm.ViewPreset", ("Name",), ("Definition",)),
    ("adm.ScreenTab", ("Id",), ("FixedFilter", "DetailPath")),
    ("adm.DashboardPart", ("Id",), ("Definition",)),
    ("adm.DashboardFilter", ("Id",), ("FieldName",)),
)

# tam ad: önünde harf/rakam/alt çizgi yok, arkasında rakam yok (Calc_1__a eşleşir, Calc_10 Calc_1 sayılmaz)
OLD_NAME = re.compile(r"(?<![A-Za-z0-9_])Calc_(\d+)(?!\d)")
NEW_NAME = re.compile(r"(?<![A-Za-z0-9_])Calculated_(\d+)(?!\d)")


def forward(text: str) -> str:
    return OLD_NAME.sub(lambda m: f"Calculated_{int(m.group(1)):02d}", text)


def backward(text: str) -> str:
    return NEW_NAME.sub(lambda m: f"Calc_{int(m.group(1))}", text)


def _columns(bind, table: str) -> set[str]:
    schema, name = table.split(".")
    return {r[0] for r in bind.execute(sa.text("SELECT c.name FROM sys.columns c JOIN sys.tables t ON t.object_id = c.object_id "
                                               "WHERE t.schema_id = SCHEMA_ID(:s) AND t.name = :n"), {"s": schema, "n": name})}


def _rename(convert, marker: str) -> None:
    bind = op.get_bind()
    for table, keys, fields in TARGETS:
        missing = set((*keys, *fields)) - _columns(bind, table)
        assert not missing, (table, missing)   # 0092'deki şema; eksikse geçiş durur, sessizce atlamaz
        where = " OR ".join(f"[{f}] LIKE N'%{marker}%'" for f in fields)
        cols = ", ".join(f"[{c}]" for c in (*keys, *fields))
        rows = bind.execute(sa.text(f"SELECT {cols} FROM {table} WHERE {where}")).mappings().all()
        for row in rows:
            changed = {f: convert(row[f]) for f in fields if isinstance(row[f], str) and convert(row[f]) != row[f]}
            if not changed:
                continue
            sets = ", ".join(f"[{f}] = :v_{f}" for f in changed)
            match = " AND ".join(f"[{k}] = :k_{k}" for k in keys)
            bind.execute(sa.text(f"UPDATE {table} SET {sets} WHERE {match}"),
                         {**{f"v_{f}": v for f, v in changed.items()}, **{f"k_{k}": row[k] for k in keys}})


def upgrade():
    _rename(forward, "Calc[_]")
    op.alter_column('CalculatedField', 'FieldName',
               existing_type=sa.Unicode(length=60),
               comment=NEW_COMMENT,
               existing_comment=OLD_COMMENT,
               existing_nullable=False,
               schema='adm')


def downgrade():
    op.alter_column('CalculatedField', 'FieldName',
               existing_type=sa.Unicode(length=60),
               comment=OLD_COMMENT,
               existing_comment=NEW_COMMENT,
               existing_nullable=False,
               schema='adm')
    _rename(backward, "Calculated[_]")
