"""Plan koşuları (8.4A, K-225): karşılaştırma penceresinde karşılaştırılan planı ve önceki planı göstermek için senaryonun biten koşuları. Yalnız okuma."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.params import scenarios as scenario_service
from app.planning import runs
from ..db import get_session
from ..deps import require
from ..errors import DB_UNAVAILABLE, AppError
from ..lists.plan_tables import PLAN_FUNCTION
from ..permissions import Access

router = APIRouter(tags=["Plan koşuları"])
read = require(PLAN_FUNCTION, Access.READ)


def _at(value) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat(timespec="seconds") if isinstance(value, datetime) else None


@router.get("/plan-runs", summary="Senaryonun biten plan koşuları, yeniden eskiye (en çok 20; K-225)")
def plan_runs(scenario_id: int, _user=Depends(read), session: Session = Depends(get_session)) -> dict:
    if session is None:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503)
    try:
        try:
            scenario_service.get(session, scenario_id)
        except scenario_service.ScenarioError as exc:
            raise AppError("not_found", "Senaryo bulunamadı.", 404) from exc
        found = runs.finished(session, scenario_id)
    except DBAPIError as exc:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503) from exc
    return {"runs": [{"id": int(r["Id"]), "started_at": _at(r["StartedAt"]), "ended_at": _at(r["EndedAt"]), "data_version_id": int(r["DataVersionId"])}
                     for r in found]}
