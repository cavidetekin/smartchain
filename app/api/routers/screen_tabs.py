"""Sekme yönetimi uç noktaları (K-223, fonksiyon 104; docs/08 "Sekme yönetimi"). Okuma ekranın okuma fonksiyonuyla (ekran başına yol), düzenleme
yalnız System owner."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_session
from ..deps import require
from ..permissions import Access
from ..services import screen_tabs as service
from ..services.auth import CurrentUser

router = APIRouter(tags=["Sekme yönetimi"])
manage = require(104, Access.WRITE)


def _reader(no: str):
    read = require(service.screen_function(no), Access.READ)

    @router.get(f"/screens/{no}/tabs", summary=f"Ekran {no}: sekmeler (kullanıcının görebildikleri; System owner hepsini)")
    def tabs(user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.read(session, no, user)


for _no in service.registry():
    _reader(_no)


@router.put("/screens/{no}/tabs", summary="Sekmeler: sıra, ad, gizle, kaldır, ekle, düzenle, sil (yalnız System owner)")
def save(no: str, body: service.TabsBody, user: CurrentUser = Depends(manage), session: Session = Depends(get_session)) -> dict:
    return service.save(session, no, user, body)


@router.post("/screens/{no}/tabs/reset", summary="Ürün sekmeleri ilk hâline döner; eklenen sekmeler kalır (yalnız System owner)")
def reset(no: str, user: CurrentUser = Depends(manage), session: Session = Depends(get_session)) -> dict:
    return service.reset(session, no, user)


@router.get("/screen-tabs/tables", summary="Sekmede ve panoda seçilebilen tablolar: veri sözlüğünde tablosu olan listeler, gruplu (S-10)")
def tables(user: CurrentUser = Depends(require(105, Access.WRITE))) -> list[dict]:   # Sekme yönetimi (104, System owner) ve Pano düzenleme (105)
    return service.tables()
