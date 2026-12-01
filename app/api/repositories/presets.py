"""Hazır görünümün System owner'ın düzenlediği hâli (adm.ViewPreset; K-213, K-208'in hazır Gantt ayarı genelleşti)."""
import sqlalchemy as sa
from sqlalchemy.orm import Session

from db.models import metadata

PRESET = metadata.tables["adm.ViewPreset"]
USER = metadata.tables["adm.AppUser"]


def get_preset(session: Session, name: str) -> dict | None:
    by = sa.func.coalesce(USER.c.FullName, USER.c.UserName).label("UpdatedByName")
    row = session.execute(sa.select(PRESET, by).select_from(PRESET.join(USER, USER.c.Id == PRESET.c.UpdatedBy))
                          .where(PRESET.c.Name == name)).mappings().first()
    return dict(row) if row else None


def save_preset(session: Session, name: str, scope: str, definition: str, user_id: int, at) -> None:
    values = {"Scope": scope, "Definition": definition, "UpdatedAt": at, "UpdatedBy": user_id}
    if session.execute(sa.update(PRESET).where(PRESET.c.Name == name).values(**values)).rowcount == 0:
        session.execute(sa.insert(PRESET).values(Name=name, **values))


def delete_preset(session: Session, name: str) -> bool:
    return session.execute(sa.delete(PRESET).where(PRESET.c.Name == name)).rowcount > 0
