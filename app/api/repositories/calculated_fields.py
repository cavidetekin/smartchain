"""Hesaplanan alan sorguları (adm.CalculatedField ve sözlük satırı; K-221). Commit çağırana bırakılır."""
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.calc.formula import KIND_OF_RESULT
from db.models import metadata

from ..lists.calculated import AGGREGATES, PREFIX, CalcSpec

CF = metadata.tables["adm.CalculatedField"]
FD = metadata.tables["adm.FieldDefinition"]
FIELDS = (CF.c.Id, CF.c.TableName, CF.c.FieldName, CF.c.Label, CF.c.Description, CF.c.Formula, CF.c.ResultKind, CF.c.Decimals,
          CF.c.IsPercent, CF.c.DefaultAggregate, CF.c.WeightField, CF.c.IsActive, CF.c.CreatedBy, CF.c.CreatedAt, CF.c.UpdatedBy, CF.c.UpdatedAt)


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _select():
    """Alan ve sözlükteki etiketi (System owner'ın değiştirdiği; boşsa alanın etiketi)."""
    return (sa.select(*FIELDS, sa.func.coalesce(sa.func.nullif(FD.c.Label, ""), CF.c.Label).label("DisplayLabel"))
            .select_from(CF.outerjoin(FD, sa.and_(FD.c.TableName == CF.c.TableName, FD.c.FieldName == CF.c.FieldName))))


def spec(row) -> CalcSpec:
    return CalcSpec(id=row["Id"], table=row["TableName"], field=row["FieldName"], label=row["DisplayLabel"], formula=row["Formula"],
                    kind=KIND_OF_RESULT.get(row["ResultKind"], "number"), decimals=row["Decimals"], percent=bool(row["IsPercent"]),
                    aggregate=AGGREGATES.get(row["DefaultAggregate"] or ""), weight=row["WeightField"], description=row["Description"])


def read_specs(session: Session, tables: tuple[str, ...]) -> dict[str, CalcSpec]:
    """Bu tablolara ya da liste adlarına bağlı aktif hesaplanan alanlar: alan adı → tanım."""
    rows = session.execute(_select().where(CF.c.TableName.in_(tables), CF.c.IsActive == sa.true()).order_by(CF.c.Id)).mappings()
    return {r["FieldName"]: spec(r) for r in rows}


def list_all(session: Session, table: str | None = None) -> list[dict]:
    q = _select().order_by(CF.c.TableName, CF.c.Id)
    if table:
        q = q.where(CF.c.TableName == table)
    return [dict(r) for r in session.execute(q).mappings()]


def get(session: Session, field_id: int) -> dict | None:
    row = session.execute(_select().where(CF.c.Id == field_id)).mappings().first()
    return dict(row) if row else None


def field_name(field_id: int) -> str:
    return f"{PREFIX}{field_id:02d}"


def insert(session: Session, values: dict, user_id: int | None) -> int:
    """Alan adı kimlikten: Calculated_<Id>, en az iki hane (Calculated_01 … Calculated_99, Calculated_100; sistem verir, tekil; silinen alanın
    adı yeniden verilmez, eski görünümdeki adı yeni alana bağlanmaz)."""
    now = _now()
    placeholder = f"{PREFIX}new_{now:%H%M%S%f}"
    new_id = session.execute(sa.insert(CF).values(**values, FieldName=placeholder, CreatedBy=user_id, CreatedAt=now, UpdatedBy=user_id, UpdatedAt=now)
                             .returning(CF.c.Id)).scalar_one()
    session.execute(sa.update(CF).where(CF.c.Id == new_id).values(FieldName=field_name(new_id)))
    return int(new_id)


def update(session: Session, field_id: int, values: dict, user_id: int | None) -> None:
    session.execute(sa.update(CF).where(CF.c.Id == field_id).values(**values, UpdatedBy=user_id, UpdatedAt=_now()))


def delete(session: Session, field_id: int) -> None:
    session.execute(sa.delete(CF).where(CF.c.Id == field_id))


def label_taken(session: Session, table: str, label: str, field: str | None = None) -> bool:
    """Aynı tabloda (ya da listede) başka bir alan bu etiketle görünüyor mu (sözlük ve hesaplanan alanlar)."""
    shown = sa.func.coalesce(sa.func.nullif(FD.c.Label, ""), FD.c.StandardLabel)
    q = sa.select(FD.c.FieldName).where(FD.c.TableName == table, shown == label)
    if field:
        q = q.where(FD.c.FieldName != field)
    return session.execute(q).first() is not None


def write_dictionary_row(session: Session, table: str, field: str, label: str, description: str | None, field_class: str) -> None:
    """Sözlük satırı (FieldKind Hesaplanan): standart etiket alanın etiketidir; System owner'ın Label'ı korunur."""
    exists = session.execute(sa.select(FD.c.FieldName).where(FD.c.TableName == table, FD.c.FieldName == field)).first()
    values = {"StandardLabel": label[:100], "Description": (description or None) and description[:200], "FieldClass": field_class}
    if exists:
        session.execute(sa.update(FD).where(FD.c.TableName == table, FD.c.FieldName == field).values(**values))
    else:
        session.execute(sa.insert(FD).values(TableName=table, FieldName=field, FieldKind="Hesaplanan", EditableInWorkspace=False,
                                             ManualOverrides=False, IsRequired=False, ValuePriority="ERP ezer", **values))


def delete_dictionary_row(session: Session, table: str, field: str) -> None:
    session.execute(sa.delete(FD).where(FD.c.TableName == table, FD.c.FieldName == field))
