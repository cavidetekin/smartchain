"""Liste uç noktaları (K-87): her liste tanımı için /<ad>/columns, /<ad>/query, /<ad>/values. Oturum ister (K-97)."""
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..db import get_session
from ..deps import require
from ..permissions import Access
from ..lists import LISTS, ListDefinition
from ..lists import gantt as gantt_links
from ..lists.request import (
    ChartExportLogRequest, ChartExportRequest, ChartRequest, DefaultViewRequest, GanttExportLogRequest, PivotExportRequest, PivotRequest, ExportRequest, PointsRequest, GroupsRequest, IdsRequest, QueryRequest, StandardUpdate, TotalsRequest, ViewPresetUpdate, ValuesRequest, ViewCreate, ViewUpdate,
)
from ..services import export, gantt, lists as service, screen_tabs, views
from ..services.auth import CurrentUser


def list_router(defn: ListDefinition) -> APIRouter:
    # Listeyi okumak, görünüm kaydetmek ve koşullu biçim listenin fonksiyonunun okuma yetkisiyle (K-99, K-100).
    read = require(defn.function, Access.READ)
    router = APIRouter(prefix=f"/{defn.name}", tags=["Listeler"], dependencies=[Depends(read)])
    export_access = require(86, Access.WRITE)  # Excel'e aktarma (End user dahil, K-99)

    @router.get("/columns", summary=f"{defn.table}: kolonlar (etiket, tip, filtre tipi) ve parça büyüklüğü")
    def columns(compare: bool = False, session: Session = Depends(get_session)) -> dict:
        return service.columns(session, defn, compare)   # compare: karşılaştırma kipinin sanal kolonları (K-225)

    @router.get("/related", summary=f"{defn.table}: bir ilişkinin alanları ve alt ilişkileri (İlişkili alanlar, K-182)")
    def related(path: str, session: Session = Depends(get_session)) -> dict:
        return service.related(session, defn, path)

    @router.get("/paths", summary=f"{defn.table}: detay sekmesinin bu listenin kaydından hedef listeye yolları (en çok 3 adım; K-223)")
    def paths(to: str, session: Session = Depends(get_session)) -> dict:
        return screen_tabs.paths(defn, to, session)

    @router.post("/query", summary=f"{defn.table}: alanlar, sıralama, filtre, parça ve sayılar")
    def query(body: QueryRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.query(session, defn, body, user.role, user.id)

    @router.post("/groups", summary=f"{defn.table}: gruplar, satır sayıları ve ara toplamlar (K-90)")
    def groups(body: GroupsRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.groups(session, defn, body, user.role, user.id)

    @router.post("/totals", summary=f"{defn.table}: toplam satırı, filtreden geçen bütün satırların ara toplamları (K-210)")
    def totals(body: TotalsRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.totals(session, defn, body, user.role, user.id)

    @router.post("/chart", summary=f"{defn.table}: tablonun grafiği için toplama (K-178)")
    def chart(body: ChartRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.chart(session, defn, body, user.role, user.id)

    if defn.name in gantt_links.all_sources():
        @router.post("/gantt", summary=f"{defn.name}: Gantt'ın kutuları, senaryonun plan dönemlerine oturtulmuş (K-208)")
        def gantt_boxes(body: gantt.GanttRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
            return gantt.boxes(session, defn, body, user.role, user.id)

    if defn.name in gantt_links.ROW_LISTS:
        @router.get("/gantt", summary=f"{defn.name}: Gantt'ın kutu kaynakları ve Standart'ın Gantt'ı (K-208, K-213)")
        def gantt_info(user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
            return gantt.describe(session, defn.name, user.role, user.id)

        @router.post("/gantt/related", summary=f"{defn.name}: seçilen kaydın pegging ile bağlı olduğu kayıtlar (Gantt'ın İlişkili odağı; K-208)")
        def gantt_related(body: gantt.GanttRelatedRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
            return gantt.related(session, defn.name, body, user.id)

        @router.post("/gantt/export-log", summary=f"{defn.name}: Gantt görseli (PNG) indirmesinin izi ve dosya adı (K-208)")
        def gantt_export_log(body: GanttExportLogRequest | None = None, user: CurrentUser = Depends(export_access),
                             session: Session = Depends(get_session)) -> dict:
            return gantt.export_log(session, defn.name, user.id, bool(body and body.partial))

        @router.post("/gantt/rows", summary=f"{defn.name}: Gantt'ın satırları, tablonun filtresi ve sıralamasıyla (K-208)")
        def gantt_rows(body: gantt.GanttRowsRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
            return gantt.rows(session, defn, body, user.role, user.id)

    @router.post("/pivot", summary=f"{defn.table}: pivot (satır × sütun × değer; satırlar parça parça; K-183)")
    def pivot(body: PivotRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.pivot(session, defn, body, user.role, user.id)

    @router.post("/chart/points", summary=f"{defn.table}: dağılım grafiğinin noktaları (K-179)")
    def chart_points(body: PointsRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.points(session, defn, body, user.role, user.id)

    @router.post("/chart/export", response_model=None, summary=f"{defn.name}: grafiğin verisi Excel'e (Veri, Bilgi, Grafik sayfaları; K-179)")
    def chart_export(body: ChartExportRequest, user: CurrentUser = Depends(export_access),
                     session: Session = Depends(get_session, scope="function")) -> Response:
        out = export.start_chart(session, defn, user.id, body)
        return Response(out["file"], media_type=export.XLSX, headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(out['file_name'])}"})

    @router.post("/pivot/export", response_model=None, summary=f"{defn.name}: pivot Excel'e, ekrandaki şekille (Pivot ve Bilgi sayfaları; K-183)")
    def pivot_export(body: PivotExportRequest, user: CurrentUser = Depends(export_access),
                     session: Session = Depends(get_session, scope="function")) -> Response:
        out = export.start_pivot(session, defn, user.id, body)
        return Response(out["file"], media_type=export.XLSX, headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(out['file_name'])}"})

    @router.post("/chart/export-log", summary=f"{defn.name}: grafik görseli (PNG) indirmesinin izi ve dosya adı (K-179)")
    def chart_export_log(body: ChartExportLogRequest, user: CurrentUser = Depends(export_access), session: Session = Depends(get_session)) -> dict:
        return export.log_chart_image(session, defn, user.id, body)

    @router.post("/ids", summary=f"{defn.table}: filtredeki satırların kimlikleri (çoklu seçim, K-171)")
    def ids(body: IdsRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return service.ids(session, defn, body, user.role, user.id)

    @router.post("/values", summary=f"{defn.table}: liste filtresinin değerleri ve sayıları")
    def values(body: ValuesRequest, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> list[dict]:
        return service.values(session, defn, body, user.role, user.id)

    @router.post("/export", response_model=None,
                 summary=f"{defn.name}: Excel'e aktarım; anlık dosya (200) ya da arka plan işi (202) (K-91)")
    def export_list(body: ExportRequest, user: CurrentUser = Depends(export_access),
                    session: Session = Depends(get_session, scope="function")) -> Response:
        # scope="function": dosya gönderilmeden oturum kapanır, bağlantı havuza döner (docs/08 "Veritabanı oturumu").
        out = export.start(session, defn, user.id, body)
        if "job_id" in out:
            return JSONResponse(out, status_code=202)
        return Response(out["file"], media_type=export.XLSX, headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(out['file_name'])}"})

    # Kayıtlı görünümler (K-89).
    @router.get("/views", summary=f"{defn.name}: görünümler ve kullanıcının varsayılanı")
    def list_views(scope: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return views.list_views(session, defn, user.id, user.role, scope)

    @router.post("/views", status_code=201, summary=f"{defn.name}: yeni görünüm")
    def create_view(body: ViewCreate, scope: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return views.create(session, defn, user, body, scope)

    @router.put("/views/default", summary=f"{defn.name}: varsayılan görünümü seç (boşsa Standart)")
    def default_view(body: DefaultViewRequest, scope: str | None = None, user: CurrentUser = Depends(read),
                     session: Session = Depends(get_session)) -> dict:
        return views.set_default(session, defn, user.id, body, scope)

    @router.put("/views/standard", summary=f"{defn.name}: şirket Standart'ını kaydet (System owner, Admin; K-162)")
    def save_standard(body: StandardUpdate, scope: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return views.save_standard(session, defn, user, body, scope)

    @router.delete("/views/standard", status_code=204, summary=f"{defn.name}: ürün Standart'ına döndür (System owner, Admin; K-162)")
    def reset_standard(scope: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> Response:
        views.reset_standard(session, defn, user, scope)
        return Response(status_code=204)

    @router.put("/views/presets/{name}", summary=f"{defn.name}: hazır görünümü düzenle (yalnız System owner; K-213)")
    def save_preset(name: str, body: ViewPresetUpdate, scope: str | None = None, user: CurrentUser = Depends(read),
                    session: Session = Depends(get_session)) -> dict:
        return views.save_preset(session, defn, user, name, body, scope)

    @router.delete("/views/presets/{name}", summary=f"{defn.name}: hazır görünümü ürün varsayılanına döndür (yalnız System owner; K-213)")
    def reset_preset(name: str, scope: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> dict:
        return views.reset_preset(session, defn, user, name, scope)

    @router.put("/views/{view_id}", summary=f"{defn.name}: görünümü değiştir (yalnız sahibi)")
    def update_view(view_id: int, body: ViewUpdate, scope: str | None = None, user: CurrentUser = Depends(read),
                    session: Session = Depends(get_session)) -> dict:
        return views.update(session, defn, user, view_id, body, scope)

    @router.delete("/views/{view_id}", status_code=204, summary=f"{defn.name}: görünümü sil (yalnız sahibi)")
    def delete_view(view_id: int, scope: str | None = None, user: CurrentUser = Depends(read), session: Session = Depends(get_session)) -> Response:
        views.delete(session, defn, user, view_id, scope)
        return Response(status_code=204)

    return router


routers = [list_router(d) for d in LISTS]
