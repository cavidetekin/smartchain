"""Pegging zinciri (K-214 madde 10; docs/08 "Pegging zinciri"): seçili senaryonun en son biten planında bir kaydın zinciri. Yalnız görüntüleme."""
import re

from sqlalchemy.orm import Session

from app.periods import periods as period_list
from app.planning import chain as pc, runs

from ..errors import AppError
from ..repositories import export as export_repo
from . import lists

LIST, TITLE = "plan-flow", "Pegging zinciri"   # denetim izindeki nesne ve ad


def _chain(session: Session, user_id: int, scenario_id: int | None) -> pc.Chain:
    sid = lists.scenario_of(session, user_id, type("R", (), {"scenario_id": scenario_id})())
    found = runs.latest(session, sid)
    if found is None:
        raise AppError("no_plan", "Bu senaryonun biten bir planı yok.", 404)
    run, version = found
    return pc.Chain(session, run, version, period_list.read(session, sid, lists.today()))


def build(session: Session, user_id: int, scenario_id: int | None, kind: str, record_id: int, depth: int) -> dict:
    chain = _chain(session, user_id, scenario_id)
    try:
        return {"root": pc.build(chain, kind, record_id, depth)}
    except pc.ChainNotFound as exc:
        raise AppError("not_found", str(exc), 404) from exc


def expand(session: Session, user_id: int, scenario_id: int | None, ref: str, side: str) -> dict:
    chain = _chain(session, user_id, scenario_id)
    try:
        return {"children": pc.expand(chain, ref, side)}
    except pc.ChainNotFound as exc:
        raise AppError("not_found", str(exc), 404) from exc


def export_log(session: Session, user_id: int, no: str) -> dict:
    """Çizimin PNG olarak indirilmesi: görsel tarayıcıda üretilir; burada iz yazılır ve dosya adı verilir. İz yazılamazsa ad dönmez (K-108)."""
    safe = re.sub(r"[^0-9A-Za-zÇĞİÖŞÜçğıöşü._-]+", "-", no or "").strip("-") or "kayit"
    file_name = f"pegging-zinciri-{safe}.png"
    export_repo.write_audit(session, user_id, LIST, file_name, {"list": LIST, "title": TITLE, "record": no, "format": "png", "background": False,
                                                                "job_id": None})
    session.commit()
    return {"file_name": file_name}
