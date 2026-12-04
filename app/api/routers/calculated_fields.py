"""Hesaplanan alan uç noktaları (K-221, fonksiyon 106; docs/08 "Hesaplanan alan"). Okuma oturumu olan herkes, yazma Admin ve System owner."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.calc.formula import MAX_LENGTH

from ..db import get_session
from ..deps import require
from ..permissions import Access
from ..services import calculated_fields as service
from ..services.auth import CurrentUser

router = APIRouter(prefix="/calculated-fields", tags=["Hesaplanan alan"])
read = require(106, Access.READ)
write = require(106, Access.WRITE)


class FormulaCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    table: str = Field(min_length=1, max_length=60)
    formula: str = Field(max_length=MAX_LENGTH)
    list: str | None = Field(default=None, max_length=60)
    id: int | None = None


class CalculatedFieldBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    table: str = Field(min_length=1, max_length=60)
    label: str = Field(max_length=100)
    formula: str = Field(max_length=MAX_LENGTH)
    result_kind: str | None = None
    decimals: int | None = None
    is_percent: bool = False
    default_aggregate: str | None = None
    weight_field: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=400)
    list: str | None = Field(default=None, max_length=60)


@router.get("", summary="Hesaplanan alanlar; ?table= ile süzülür")
def calculated_fields(table: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> list[dict]:
    return service.read_all(session, table)


@router.get("/targets", summary="Hesaplanan alanın bağlanabileceği tablolar ve listeler")
def targets(user: CurrentUser = Depends(read)) -> list[dict]:
    return service.targets()


@router.post("/check", summary="Formül denetimi: ayrıştırma, tür ve döngü")
def check(body: FormulaCheck, user: CurrentUser = Depends(write), session: Session = Depends(get_session)) -> dict:
    return service.check(session, user, body.table, body.formula, body.list, body.id)


@router.post("", status_code=201, summary="Hesaplanan alan ekleme (Admin, System owner)")
def create(body: CalculatedFieldBody, user: CurrentUser = Depends(write), session: Session = Depends(get_session)) -> dict:
    return service.create(session, user, body)


@router.put("/{field_id}", summary="Hesaplanan alan değişikliği; tablo değişmez")
def update(field_id: int, body: CalculatedFieldBody, user: CurrentUser = Depends(write), session: Session = Depends(get_session)) -> dict:
    return service.update(session, user, field_id, body)


@router.delete("/{field_id}", status_code=204, summary="Hesaplanan alan silme; sözlük satırı da silinir")
def delete(field_id: int, user: CurrentUser = Depends(write), session: Session = Depends(get_session)) -> Response:
    service.delete(session, user, field_id)
    return Response(status_code=204)
