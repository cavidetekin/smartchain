"""Veri sözlüğünün kurulumu (K-104, K-221): core, param, plan çıktı (K-202) ve önbellek tablolarının alanları adm.FieldDefinition'a, docs/02'den
üretilen modelden.

Geçiş çalıştırır (0013), bu yüzden uygulamayı import etmez; model parametre gelir. Var olan satırda yalnız docs'tan gelen
StandardLabel, Description, IfEmpty ve FieldKind güncellenir: System owner'ın değerleri ezilmez. Yeni satır "Manuel: Hayır" ile yazılır (K-203).
Kaynağı "Sistem" olan kolonlar Tür "Sistem" ile girer (K-221); teknik kolonlar (kimlik, sürüm, parti, iş anahtarı, ilişki kimlikleri) girmez.
Listelerin hesapladığı kolonlar (liste adıyla satır) uygulamadan `extra` ile gelir (app/api/services/field_definitions.sync_dictionary).
"""
import re

import sqlalchemy as sa

SYSTEM_SOURCE = "Sistem"
SCHEMAS = ("core", "param", "planning", "cache")  # planning'de yalnız plan çıktı tabloları, cache'te durum tabloları dışındakiler sınıf taşır (db/generate.py)
# Sözlüğe girmeyen teknik kolonlar (K-221): listelerde gösterilmezler ya da yerlerine kod gösterilir. "…Id" ile biten bütün kolonlar da.
TECHNICAL = frozenset({"Id", "VersionFrom", "VersionTo", "ImportBatchId", "BusinessKey", "BaseRowId", "OverriddenFields"})
KIND_DATA, KIND_SYSTEM, KIND_CALCULATED = "Veri", "Sistem", "Hesaplanan"
ADDITIONAL = re.compile(r"Additional(Text|Number)(\d+)$")
ADDITIONAL_TITLE = {"Text": "Ek metin alanı", "Number": "Ek sayı alanı"}
DOCS_COLUMNS = ("StandardLabel", "Description", "IfEmpty", "FieldKind")
LABEL_LENGTH = 100
DESCRIPTION_LENGTH = 200
DECISION_NUMBER = re.compile(r"\s*\(K-\d+\)")


def is_additional(field: str) -> bool:
    return ADDITIONAL.match(field) is not None


def standard_label(column_name: str, label: str | None) -> str:
    """docs'tan gelen etiket; ek alanda "Ek metin alanı 1", etiketi olmayan alanda alanın adı."""
    found = ADDITIONAL.match(column_name)
    if found:
        return f"{ADDITIONAL_TITLE[found.group(1)]} {found.group(2)}"
    return (label or column_name)[:LABEL_LENGTH]


def description(column_name: str, comment: str | None) -> str | None:
    """docs/02 AÇIKLAMA: karar numarası ekranda görünmez; ek alanda ';' sonrası teknik not alınmaz."""
    text = DECISION_NUMBER.sub("", comment or "")
    if is_additional(column_name):
        text = text.split(";", 1)[0]
    return text.strip()[:DESCRIPTION_LENGTH] or None


def is_technical(column_name: str) -> bool:
    """Sözlüğe girmeyen teknik kolon (K-221): kimlik, sürüm, parti, iş anahtarı, taban satır, ezilen alanlar ve "…Id" ilişki ve anahtar kolonları."""
    return column_name in TECHNICAL or column_name.endswith("Id")


def fields(metadata: sa.MetaData) -> list[dict]:
    """Sözlüğe girecek alanlar, docs'taki BOŞSA anlamlarıyla (K-138). Kaynağı "Sistem" olan kolon Tür Sistem ile (K-221)."""
    out = []
    for table in metadata.tables.values():
        field_class = table.info.get("field_class")
        if table.schema not in SCHEMAS or not field_class:
            continue
        for col in table.columns:
            system = col.info.get("source", SYSTEM_SOURCE) == SYSTEM_SOURCE
            if system and is_technical(col.name):
                continue
            out.append({
                "TableName": table.name, "FieldName": col.name, "FieldClass": field_class,
                "EditableInWorkspace": bool(col.info.get("workspace")), "ValuePriority": "ERP ezer",
                "ManualOverrides": False,  # yeni alan her zaman kapalı gelir, System owner açar (K-170, K-203)
                "IfEmpty": col.info.get("if_empty") or None, "IsRequired": not col.nullable,
                "StandardLabel": standard_label(col.name, col.info.get("label")),
                "Description": description(col.name, col.comment),
                "FieldKind": KIND_SYSTEM if system else KIND_DATA,
            })
    return out


def sync(conn: sa.Connection, metadata: sa.MetaData, extra: list[dict] = ()) -> dict[str, int]:
    """Eksik alanları ekler, var olanların docs'tan gelen kolonlarını günceller. Tekrar çalıştırmak güvenlidir.
    extra: modelde olmayan satırlar (listelerin hesapladığı kolonlar, K-221); aynı biçimde.

    Geçişler modelin son hâliyle çalışır: temiz kurulumda eski geçiş sırasında kolonu henüz açılmamış alan atlanır.
    """
    fd = metadata.tables["adm.FieldDefinition"]
    present = {c["name"] for c in sa.inspect(conn).get_columns(fd.name, schema=fd.schema)}
    tracked = [name for name in DOCS_COLUMNS if name in present]
    known = {(r.TableName, r.FieldName): r for r in conn.execute(sa.select(fd.c.TableName, fd.c.FieldName, *[fd.c[n] for n in tracked]))}
    added = updated = 0
    for row in [*fields(metadata), *extra]:
        key = (row["TableName"], row["FieldName"])
        if key not in known:
            conn.execute(sa.insert(fd).values({k: v for k, v in row.items() if k in present}))
            added += 1
        elif any(getattr(known[key], n) != row[n] for n in tracked):
            conn.execute(sa.update(fd).where(fd.c.TableName == key[0], fd.c.FieldName == key[1])
                         .values({n: row[n] for n in tracked}))
            updated += 1
    return {"added": added, "updated": updated}
