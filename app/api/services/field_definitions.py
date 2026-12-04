"""Veri sözlüğü (fonksiyon 96, K-104, K-170): alan okuma, etiket ve Manuel. Öteki alanlar salt okunur (Değer önceliği sabit, Senaryo Aşama 8).

Görünüm ve kurallar alan adını saklar, etiketi değil: etiket değişince yalnız başlık değişir. Ek alanın etiketi silinince
alan listeden kalkar, görünüm açılırken ayıklanır (views._clean); kayıt değişmediği için etiket dönünce görünüm de döner.
"""
import json
import logging

from sqlalchemy.orm import Session

from app.validation import texts
from db import dictionary
from db.dictionary import is_additional
from db.models import metadata

from ..errors import AppError
from ..lists import FIELD_DEFINITIONS, LISTS
from ..repositories import audit, field_definitions as repo
from . import auth, manual_values
from .auth import CurrentUser

LABEL_MAX = 40  # K-88
ACTION = "Alan etiketi değişikliği"
OBJECT = "FieldDefinition"
log = logging.getLogger("smartchain.dictionary")


def list_field_class(defn) -> str | None:
    """Listenin hesapladığı kolonların sözlük sınıfı (K-221): önbellek tablosundan okunan liste Önbellek, plan listesi Plan; öteki listeler sözlüğe
    satır açmaz."""
    if defn.table.startswith("cache."):
        return "Önbellek"
    if defn.plan:
        return "Plan"
    return None


def list_rows() -> list[dict]:
    """Plan ve önbellek listelerinin tabloda olmayan kolonları: liste adıyla sözlük satırı (S-7 B), Tür Sistem; standart etiket listenin etiketinden,
    açıklama notundan."""
    out = []
    for defn in LISTS:
        field_class = list_field_class(defn)
        if field_class is None or defn.name == FIELD_DEFINITIONS.name:
            continue
        table = metadata.tables.get(defn.table)
        source = defn.sa_table
        for name in defn.fields:
            if table is not None and name in table.c:
                continue
            col = source.c.get(name)
            label = defn.labels.get(name) or ((getattr(col, "info", None) or {}).get("label") if col is not None else None) or name
            out.append({"TableName": defn.name, "FieldName": name, "FieldClass": field_class, "FieldKind": dictionary.KIND_SYSTEM,
                        "EditableInWorkspace": False, "ValuePriority": "ERP ezer", "ManualOverrides": False, "IfEmpty": None, "IsRequired": False,
                        "StandardLabel": label[:dictionary.LABEL_LENGTH],
                        "Description": dictionary.description(name, defn.notes.get(name) or label)})
    return out


def sync_dictionary(session: Session) -> dict[str, int]:
    """Sözlüğü tamamlar (K-221): docs'tan gelen tablo satırları (Tür dahil) ve listelerin hesapladığı kolonlar. API başlarken çalışır; tekrar
    çalıştırmak güvenlidir, System owner'ın etiketi ezilmez. Commit eder."""
    result = dictionary.sync(session.connection(), metadata, list_rows())
    session.commit()
    return result


def sync_on_startup() -> None:
    """API başlangıcı: veritabanına ulaşılamazsa uyarı loglanır, uygulama yine açılır."""
    from sqlalchemy.orm import Session as OrmSession

    from ..db import get_engine
    try:
        with OrmSession(get_engine()) as session:
            found = sync_dictionary(session)
        if found["added"] or found["updated"]:
            log.info("Veri sözlüğü tamamlandı: %s eklendi, %s güncellendi", found["added"], found["updated"])
    except Exception as exc:  # noqa: BLE001 - başlangıç sözlük yüzünden durmaz
        log.warning("Veri sözlüğü tamamlanamadı: %s", exc)


def _row(session: Session, table: str, field: str) -> dict:
    row = repo.get_field(session, table, field)
    if row is None:
        raise AppError("field_not_found", "Alan bulunamadı.", 404)
    return row


def _usage(session: Session, table: str, field: str) -> tuple[int, int]:
    """(kullanan görünüm, kullanan kural): yalnız o tabloya bağlı listelerde; liste adıyla satırda o listede (K-221)."""
    names = [d.name for d in LISTS if d.table_name == table or d.name == table]
    views = rules = 0
    for raw in repo.view_definitions(session, names):
        data = json.loads(raw)
        used = (any(c.get("field") == field for c in data.get("columns", []))
                or any(s.get("field") == field for s in data.get("sort", []))
                or any(f.get("field") == field for f in data.get("filters", []))
                or field in data.get("group_by", []) or field in (data.get("aggregates") or {}))
        hits = sum(1 for r in data.get("rules") or []
                   if r.get("field") == field or (r.get("condition") or {}).get("field_ref") == field)
        views += 1 if used or hits else 0
        rules += hits
    return views, rules


def detail(session: Session | None, table: str, field: str) -> dict:
    session = auth._require(session)

    def work():
        row = _row(session, table, field)
        views, rules = _usage(session, table, field)
        return {"table": row["TableName"], "field": row["FieldName"], "label": row["Label"],
                "standard_label": row["StandardLabel"], "description": row["Description"], "is_additional": is_additional(field),
                "field_class": row["FieldClass"], "field_kind": row["FieldKind"],
                "manual_overrides": row["ManualOverrides"], "editable_in_workspace": row["EditableInWorkspace"],
                "is_required": row["IsRequired"], "if_empty": row["IfEmpty"],
                "options": {"field_class": FIELD_DEFINITIONS.values["FieldClass"]},
                "used_in_views": views, "used_in_rules": rules, **manual_values.manual_info(session, table, field)}

    return auth._db(work)


def set_label(session: Session | None, actor: CurrentUser, table: str, field: str, label: str) -> dict:
    """Boş etiket: standart etikete döner; ek alanda alan listelerden kalkar (K-88)."""
    session = auth._require(session)
    value = label.strip() or None

    def work():
        row = _row(session, table, field)
        if value == row["Label"]:
            return None
        if value and repo.label_taken(session, table, field, value):
            raise AppError("label_taken", "Bu tabloda aynı etiketli bir alan var.", 409, [{"field": "label", "problem": "Bu tabloda aynı etiketli bir alan var."}])
        repo.set_label(session, table, field, value)
        texts.refresh(session, table)  # kural metinleri güncel etiketle (K-143)
        audit.write_audit(session, ACTION, actor.id, OBJECT, f"{table}.{field}", {"Label": value}, {"Label": row["Label"]})
        session.commit()
        return None

    auth._db(work)
    return detail(session, table, field)


def set_manual(session: Session | None, actor: CurrentUser, table: str, field: str, on: bool, confirm: bool) -> dict:
    """Manuel aç / kapa (K-170); kapanırken manuel değer varsa onay istenir (409 manual_values), onayla manuel değerler kalkar."""
    session = auth._require(session)

    def work():
        _row(session, table, field)
        manual_values.set_manual(session, actor, table, field, on, confirm)
        session.commit()

    auth._db(work)
    return detail(session, table, field)
