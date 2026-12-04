"""Pano uç noktaları (K-224, fonksiyon 105; docs/08 "Pano"). Okuma ve filtre eşlemesi bütün rollerde 105 okuma, ayrıca ekranın okuma fonksiyonu ve
sekmenin gören rolleri (servis denetler); düzenleme 105 yazma (Admin ve System owner)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_session
from ..deps import require
from ..permissions import Access
from ..services import dashboards as service
from ..services.auth import CurrentUser

router = APIRouter(tags=["Pano"])
read = require(service.FUNCTION, Access.READ)
edit = require(service.FUNCTION, Access.WRITE)


@router.get("/dashboards/{tab_id}", summary="Pano: parçalar ve ortak filtre alanları")
def get_dashboard(tab_id: int, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
    return service.read(session, tab_id, user)


@router.put("/dashboards/{tab_id}", summary="Pano: bütün düzen (parçalar, yerleri, görünümleri ve ortak filtre alanları); Admin ve System owner")
def save_dashboard(tab_id: int, body: service.DashboardBody, user: CurrentUser = Depends(edit), session: Session = Depends(get_session)) -> dict:
    return service.save(session, tab_id, user, body)


@router.post("/dashboards/{tab_id}/filter-map", summary="Pano: her parça × ortak filtre alanı ve çapraz süzme seçim alanı doğrudan, ilişkili (yollarıyla) ya da uygulanmaz")
def filter_map(tab_id: int, body: service.FilterMapBody, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
    return service.filter_map(session, tab_id, user, body)


@router.post("/dashboards/{tab_id}/values", summary="Pano: ortak filtre alanının değerleri (alanı taşıyan parçaların değerlerinin birleşimi)")
def filter_values(tab_id: int, body: service.ValuesBody, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
    return service.values(session, tab_id, user, body)
