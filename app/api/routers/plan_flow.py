"""Pegging zinciri (K-214; ekran 15, fonksiyon 43): kayıttan açılan zincir çizimi. Yalnız görüntüleme."""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..db import get_session
from ..deps import require
from ..lists.plan_tables import PLAN_FUNCTION
from ..permissions import Access
from ..services import plan_flow as service
from ..services.auth import CurrentUser

router = APIRouter(tags=["Pegging zinciri"])
read = require(PLAN_FUNCTION, Access.READ)


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["transaction", "supply", "pegging", "demand"]   # demand: Talep karşılama satırı (K-216)
    id: int


class FlowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: int | None = None
    start: Start
    depth: int = Field(default=1, ge=1, le=6)   # açılışta her yönde 1 seviye, derini + ile (K-215)


class ExpandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: int | None = None
    ref: str = Field(min_length=3, max_length=4000)
    side: Literal["left", "right"]


class ExportLogRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    no: str = Field(default="", max_length=60)


@router.post("/plan-flow", summary="Kaydın pegging zinciri: başlangıç belgesi ve iki yönde açılmış dallar (K-214)")
def build(body: FlowRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
    return service.build(session, user.id, body.scenario_id, body.start.kind, body.start.id, body.depth)


@router.post("/plan-flow/expand", summary="Zincirde bir düğümün o yöndeki çocukları (bir seviye)")
def expand(body: ExpandRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
    return service.expand(session, user.id, body.scenario_id, body.ref, body.side)


@router.post("/plan-flow/export-log", summary="Zincirin PNG olarak indirilmesinin izi ve dosya adı (görsel tarayıcıda üretilir)")
def export_log(body: ExportLogRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
    return service.export_log(session, user.id, body.no)
