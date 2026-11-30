"""Gantt (K-208): kutu ucu, satırlar, Gantt ayarının doğrulanması ve temizlenmesi, hazır ayarlar.

- **Kutu ucu** `POST /api/<kutu kaynağı>/gantt`: bir kutu kaynağının (liste) satırları, senaryonun plan dönemlerine oturtulmuş kutular olarak. Kutu
  kaynakları ve bağ alanları otomatiktir (`lists/gantt.py`, `links`): istek satır listesini söyler, bağ alanını sunucu bilir. Kaynak listenin sorgu
  kurucusu kullanılır: süzgeç, ilişkili alanlar, satır kapsamı ve (plan listesinde) plan hesabının veri versiyonu liste sorgusuyla aynıdır. Dönem
  atamasını sunucu yapar: Başlangıç'ın düştüğü dönemden Bitiş'in düştüğü döneme kadar (Bitiş boşsa ya da öncesindeyse tek dönem); plan
  başlangıcından önceki tarih ilk döneme oturur, ufuktan sonra başlayan kutu dönmez (sayısı `outside`'da), ufkun dışına taşan kutu ufkun sonuna kadar.
- **Pegging bağları** `POST /api/<satır listesi>/gantt/related`: seçilen kaydın pegging ile doğrudan bağlı olduğu kayıtlar (Pegging tablosundan).
- **PNG izi** `POST /api/<satır listesi>/gantt/export-log`: görsel tarayıcıda çizilir; burada yalnız iz yazılır ve dosya adı verilir.
- **Gantt ayarı** (`view.gantt`, hazır ayar): satır alanları satır listesinden, kutu ekseninin alanları kaynağından (ilişkili alanlar dahil) doğrulanır;
  kayıtlı ayar açılışta bugünkü listelere uydurulur (kalkan alan atılır, uyarı döner).
- **Hazır ayar:** ürün varsayılanı kodda (`lists/gantt.py`), System owner'ın düzenlediği hâli `adm.GanttPreset`'te. Yalnız System owner düzenler ve
  "Ürün varsayılanına dön" ile siler (iz kaydı). Admin şirket standardını seçer (K-162 Standart görünümü), Key user "Farklı kaydet" ile kopyalar.
"""
import json
from datetime import date, datetime, timezone
from functools import cache

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.periods import periods as period_list
from app.planning import runs

from ..errors import DB_UNAVAILABLE, AppError
from ..lists import gantt as links, relations
from ..lists.definition import ListDefinition, field_title
from ..lists.query import Builder, ListQueryError, in_values
from ..lists.request import FilterItem, GanttDefinition, GanttPresetUpdate, RuleSpec, SortItem
from db.models import metadata

from ..permissions import SYSTEM_OWNER, Access, allows
from ..repositories import audit, export as export_repo, gantt as preset_repo, lists as repo
from . import authz, lists
from .auth import CurrentUser

MAX_BOXES = 20_000     # eksen başına (K-208 performans hedefi)
MAX_FIELDS = 40
MAX_ROWS = 5_000
PRESET_OBJECT = "GanttPreset"
PRESET_CHANGED = "Hazır Gantt ayarı değiştirildi"
PRESET_RESET = "Hazır Gantt ayarı ürün hâline döndü"   # AuditLog.Action en çok 40
PRESET_FORBIDDEN = "Hazır Gantt ayarını yalnız System owner değiştirebilir."
DROPPED = "Gantt ayarı artık geçerli değil; görünümden çıkarıldı."


class GanttRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: int | None = None       # dönemler ve plan bu senaryodan; verilmezse kullanıcının seçili senaryosu
    row_list: str                        # satır listesi; kutuyu satıra bağlayan alan kutu kaynağından (otomatik)
    start_field: str                     # Başlangıç: kutunun ilk dönemi (kaynağın tarih alanlarından biri)
    end_field: str | None = None         # Bitiş: kutunun son dönemi; boşsa tek dönem
    fields: list[str] = Field(default_factory=list, max_length=MAX_FIELDS)   # kutu bilgisi, ipucu, renk ve ikon alanları (ilişkili alanlar dahil)
    rows: list[int] | None = Field(default=None, max_length=MAX_ROWS)        # yalnız bu satırların kutuları (verilmezse hepsi)
    filters: list[FilterItem] = Field(default_factory=list)


class GanttRelatedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: int | None = None
    source: str                          # seçilen kutunun kaynağı
    id: int                              # seçilen kaydın kimliği


class GanttRowsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: int | None = None
    fields: list[str] = Field(default_factory=list, max_length=MAX_FIELDS)   # satır başlığının alanları (ad ve alt satır)
    sort: list[SortItem] = Field(default_factory=list)
    filters: list[FilterItem] = Field(default_factory=list)


def has_gantt(row_list: str) -> bool:
    """Liste Gantt'ın satır tablosu olabilir mi."""
    return row_list in links.ROW_LISTS


@cache
def _lists() -> dict[str, ListDefinition]:
    from ..lists import LISTS
    return {d.name: d for d in LISTS}


def _validation_builder(session: Session, defn: ListDefinition, *definitions) -> Builder:
    """Yalnız alan ve koşul doğrulaması için (veri okunmaz): definitions'ta geçen ilişkili alanlar tanınır (görünüm listesindeki gibi sınırsız)."""
    related = list(dict.fromkeys(f for d in definitions for f in relations.scan(d))) if defn.related_table else []
    return Builder(defn, repo.read_labels(session, defn.table_name), version=0, today=date.today(), related=related,
                   labels_of=lists.labels_of(session), related_limit=False)


def rows(session: Session | None, defn: ListDefinition, req: GanttRowsRequest, role: str | None = None, user_id: int | None = None) -> dict:
    """Gantt'ın satırları (`POST /api/<satır listesi>/gantt/rows`): tablonun süzgeci ve sıralamasıyla, tek istekte (en çok MAX_ROWS)."""
    def work():
        b = lists._builder(session, defn, role, user_id, req)
        q = (sa.select(*b.select_columns(req.fields or None)).where(b.base_clause(), *b.where(req.filters))
             .order_by(*b.order_by(req.sort)).limit(MAX_ROWS + 1))
        found = repo.fetch_rows(session, q)
        return {"rows": [{k: lists._json(v) for k, v in r.items()} for r in found[:MAX_ROWS]], "truncated": len(found) > MAX_ROWS}
    return lists._run(session, work)


def link_of(defn: ListDefinition, row_list: str) -> str:
    found = next((link for source, link in links.links(row_list) if source == defn.name), None)
    if found is None:
        raise ListQueryError([{"field": "row_list", "problem": "Bu satır için kutu kaynağı değil."}])
    return found


def boxes(session: Session | None, defn: ListDefinition, req: GanttRequest, role: str | None = None, user_id: int | None = None) -> dict:
    def work():
        b = lists._builder(session, defn, role, user_id, req)
        problems: list[dict] = []
        name = link_of(defn, req.row_list)
        link, when = b.table.c[name], b._col(req.start_field, "start_field", problems)
        until = b._col(req.end_field, "end_field", problems) if req.end_field else None
        for where, f in (("start_field", req.start_field), ("end_field", req.end_field)):
            if f and f in b.columns and b.columns[f]["type"] not in links.DATE_TYPES:
                problems.append({"field": where, "problem": "Başlangıç ve Bitiş tarih alanı olmalı."})
        if problems:
            raise ListQueryError(problems)
        names = list(dict.fromkeys(f for f in req.fields if f not in (name,)))
        cols = b.select_columns(names) if names else [b.table.c.Id]
        extra = [until.label("_until")] if until is not None else []
        q = sa.select(*cols, link.label("_row"), when.label("_date"), *extra).where(b.base_clause(), *b.where(req.filters), when.is_not(None), link.is_not(None))
        if req.rows is not None:
            q = q.where(in_values(link, req.rows))
        q = q.add_columns(*b.related_unit_columns(names)).limit(MAX_BOXES + 1)
        found = repo.fetch_rows(session, q)
        lists._related_decimals(session, b, found)
        today = lists.today()
        scenario = lists.scenario_of(session, user_id, req)
        plan = period_list.read(session, scenario, today)
        out, outside = [], 0
        day_of = lambda v: v.date() if isinstance(v, datetime) else v  # noqa: E731
        for r in found[:MAX_BOXES]:
            day, until_day = day_of(r.pop("_date")), day_of(r.pop("_until", None))
            first = next((i for i, p in enumerate(plan) if day <= p.end), None)
            if first is None:
                outside += 1
                continue
            last = first
            if until_day is not None and until_day > plan[first].end:   # ufkun dışına taşan kutu ufkun sonuna kadar
                last = next((i for i, p in enumerate(plan) if until_day <= p.end), len(plan) - 1)
            row = r.pop("_row")
            out.append({"id": r.pop("Id"), "row": row, "period": plan[first].start.isoformat(), "end": plan[last].start.isoformat(),
                        "dates": {"start": day.isoformat(), "end": until_day.isoformat() if until_day else None},
                        "values": {k: lists._json(v) for k, v in r.items()}})
        return {"boxes": out, "outside": outside, "truncated": len(found) > MAX_BOXES, "today": today.isoformat(),
                "no_plan": defn.plan and runs.latest(session, scenario) is None,
                # istenen ilişkili alanların kolon bilgisi (kutu bilgisi, ipucu ve ayrıntıda biçim için)
                "related_columns": [c for f, c in b.columns.items() if c.get("related") and f in names],
                "periods": [{"no": p.no, "type": p.type, "label": p.label, "start": p.start.isoformat(), "end": p.end.isoformat(), "month": p.month,
                             "days": p.days} for p in plan]}
    return lists._run(session, work)


# --- Gantt ayarının doğrulanması ve temizlenmesi ----------------------------------------------------------------------------------------
def _axis_fields(axis: dict) -> list[tuple[str, str]]:
    """Eksenin alanları (yer, alan): Başlangıç ve Bitiş ayrıca denetlenir."""
    out = [(f"info.{i}", f) for i, f in enumerate(axis.get("info") or [])] + [(f"tip.{i}", f) for i, f in enumerate(axis.get("tip") or [])]
    if axis.get("fill"):
        out.append(("fill.field", axis["fill"]["field"]))
    color = axis.get("color") or {}
    if color.get("type") == "field":
        out.append(("color.field", color["field"]))
    return out


def definition_problems(session: Session, row_b: Builder, g: GanttDefinition, prefix: str = "") -> list[dict]:
    """Gantt ayarının sorunları: satır alanları satır listesinde, eksenin kaynağı kayıtlı çiftlerde, alanları ve koşulları kaynakta."""
    problems: list[dict] = []
    pairs = dict(links.links(row_b.defn.name))
    if not pairs:
        return [{"field": prefix.rstrip("."), "problem": "Bu tablo Gantt'ta açılmaz."}]
    for i, c in enumerate(g.row.columns):
        for where, f in (("field", c.field), ("sub", c.sub)):
            if f is not None and f not in row_b.columns:
                problems.append({"field": f"{prefix}row.columns.{i}.{where}", "problem": f"Bilinmeyen alan: {f}"})
    for i, axis in enumerate(g.axes):
        at = f"{prefix}axes.{i}."
        if axis.source not in pairs:
            problems.append({"field": f"{at}source", "problem": "Bu satır için kutu kaynağı değil."})
            continue
        data = axis.model_dump(mode="json", by_alias=True)
        b = _validation_builder(session, _lists()[axis.source], data)
        for where, f in (("start", axis.start), ("end", axis.end)):
            col = b.columns.get(f) if f else None
            if f and (col is None or col["type"] not in links.DATE_TYPES):
                problems.append({"field": f"{at}{where}", "problem": "Başlangıç ve Bitiş kaynağın tarih alanı olmalı."})
        if axis.look == "fill" and axis.fill is None:
            problems.append({"field": f"{at}fill", "problem": "Dolgu değeri seçilmeli."})
        for where, f in _axis_fields(data):
            if f not in b.columns:
                problems.append({"field": f"{at}{where}", "problem": f"Bilinmeyen alan: {f}"})
            elif where == "fill.field" and b.columns[f]["type"] not in ("number", "integer"):
                problems.append({"field": f"{at}{where}", "problem": "Dolgu değeri sayı alanı olmalı."})
        for kind, items in (("color.rules", axis.color.rules if axis.color.type == "rules" else []), ("icons", axis.icons)):
            for j, r in enumerate(items):
                try:
                    b.rule_columns([RuleSpec(field=r.field, condition=r.condition)], f"{at}{kind}.{j}")
                except ListQueryError as exc:
                    problems += exc.details
    p = g.period
    if p is not None and p.from_ is not None and p.to is not None and p.from_ > p.to:
        problems.append({"field": f"{prefix}period", "problem": "Başlangıç dönemi bitiş döneminden sonra olamaz."})
    return problems


def clean_definition(session: Session, row_b: Builder, raw, warnings: list[str]) -> dict | None:
    """Kayıtlı Gantt ayarı bugünkü listelere uydurulur: kaynağı ya da tarihi kalkan eksen, alanı kalkan kutu bilgisi, ipucu, kural ve ikon atılır;
    dolgu alanı kalkarsa düz kutu, renk alanı kalkarsa tek renk olur. Satır başlığı ya da bütün eksenler giderse ayar atılır (uyarıyla)."""
    try:
        g = GanttDefinition.model_validate(raw)
    except ValidationError:
        warnings.append(DROPPED)
        return None
    data = g.model_dump(mode="json", by_alias=True)
    pairs = dict(links.links(row_b.defn.name))
    data["row"]["columns"] = [c for c in data["row"]["columns"] if c["field"] in row_b.columns]
    if not pairs or not data["row"]["columns"]:
        warnings.append(DROPPED)
        return None
    for c in data["row"]["columns"]:
        if c["sub"] is not None and c["sub"] not in row_b.columns:
            c["sub"] = None

    def gone(defn: ListDefinition, field: str):
        msg = f"'{field_title(defn, field)}' artık '{defn.title}' listesinde yok; Gantt ayarından çıkarıldı."
        if msg not in warnings:
            warnings.append(msg)

    axes = []
    for axis in data["axes"]:
        if axis["source"] not in pairs:
            warnings.append("Bir kutu ekseninin kaynağı artık yok; Gantt ayarından çıkarıldı.")
            continue
        defn = _lists()[axis["source"]]
        b = _validation_builder(session, defn, axis)
        if axis["start"] not in b.columns:
            gone(defn, axis["start"])
            continue
        if axis["end"] is not None and axis["end"] not in b.columns:
            gone(defn, axis["end"])
            axis["end"] = None

        def keep(f: str | None) -> bool:
            if f is None or f in b.columns:
                return True
            gone(defn, f)
            return False

        axis["info"] = [f for f in axis["info"] if keep(f)]
        axis["weights"] = {f: w for f, w in axis["weights"].items() if f in axis["info"] and w != "normal"}
        axis["tip"] = [f for f in axis["tip"] if keep(f)]
        if axis["fill"] is not None and not keep(axis["fill"]["field"]):
            axis["fill"], axis["look"] = None, "box"
        color = axis["color"]
        if color["type"] == "field" and not keep(color["field"]):
            axis["color"] = {"type": "single", "color": links.color("indigo-500")}
        if color["type"] == "rules":
            color["rules"] = [r for r in color["rules"] if keep(r["field"]) and keep(r["condition"].get("field_ref"))]
        axis["icons"] = [r for r in axis["icons"] if keep(r["field"]) and keep(r["condition"].get("field_ref"))]
        axes.append(axis)
    if not axes:
        warnings.append(DROPPED)
        return None
    data["axes"] = axes
    try:
        cleaned = GanttDefinition.model_validate(data)
    except ValidationError:
        warnings.append(DROPPED)
        return None
    if definition_problems(session, row_b, cleaned):
        warnings.append(DROPPED)
        return None
    return cleaned.model_dump(mode="json", by_alias=True, exclude_none=False)


# --- hazır ayarlar ---------------------------------------------------------------------------------------------------------------------
def _preset_config(definition: dict) -> dict:
    """Hazır ayar yalnız ayardır: görünüme ait `open`, `period` ve sürüm saklanmaz."""
    return {k: v for k, v in definition.items() if k not in ("v", "open", "period")}


def _preset_out(session: Session, name: str, row_b: Builder) -> dict:
    """Hazır ayarın geçerli hâli: System owner'ın düzenlediği (bugünkü listelere uydurulmuş) ya da ürün varsayılanı."""
    preset = links.PRESETS[name]
    row = preset_repo.get_preset(session, name)
    warnings: list[str] = []
    config = None
    if row is not None:
        cleaned = clean_definition(session, row_b, json.loads(row["Definition"]), warnings)
        config = _preset_config(cleaned) if cleaned is not None else None
        if config is None:
            warnings.append("Düzenlenmiş hazır ayar artık geçerli değil; ürün varsayılanı gösteriliyor.")
    return {"name": name, "title": preset.title, "config": config or links.product(name), "edited": config is not None,
            "updated_by_name": row["UpdatedByName"] if row and config else None,
            "updated_at": row["UpdatedAt"].replace(tzinfo=timezone.utc).isoformat(timespec="seconds") if row and config else None,
            "warnings": warnings}


def _run(session: Session | None, work):
    if session is None:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503)
    try:
        return work()
    except DBAPIError as exc:
        session.rollback()
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503) from exc


def describe(session: Session | None, row_list: str, role: str | None = None) -> dict:
    """Satır listesinin Gantt bilgisi (`GET /api/<satır listesi>/gantt`): kutu kaynakları (kullanıcının okuyabildikleri; bağ alanı, Başlangıç ve Bitiş
    olabilen tarih alanları, odak alanları), Standart'ın hazır ayarı (geçerli hâliyle) ve düzenleme hakkı."""
    def work():
        by = _lists()
        labels = lists.labels_of(session)
        standard = links.STANDARD.get(row_list)
        preset = _preset_out(session, standard, _validation_builder(session, by[row_list])) if standard else None
        sources = []
        for s, link in links.links(row_list):
            d = by[s]
            if role is not None and not allows(role, d.function, Access.READ):
                continue
            fields = set(d.fields)
            focus = {k: next((f for f in cands if f in fields), None) for k, cands in links.FOCUS_FIELDS.items() if k != "pegging"}
            sources.append({"list": s, "title": d.title, "link": link, "dates": links.dates(d, labels),
                            "focus": {k: f for k, f in focus.items() if f}, "pegging": s in links.PEGGING_KEYS,
                            "pegging_label": links.PEGGING_LABELS.get(s, links.PEGGING_DEFAULT_LABEL) if s in links.PEGGING_KEYS else None,
                            "fixed": "IsFixed" if "IsFixed" in fields else None})
        return {"sources": sources, "standard": preset["config"] if preset else None, "preset": preset, "can_edit_preset": role == SYSTEM_OWNER}
    return _run(session, work)


def related(session: Session | None, row_list: str, req: GanttRelatedRequest, user_id: int | None = None) -> dict:
    """Seçilen kaydın pegging ile doğrudan bağlı olduğu kayıtlar (Gantt'ın İlişkili odağı ve okları): kaydın tedarik planı kaydının karşıladığı
    ihtiyacın sahibi (üst; "up") ve onun ihtiyacını karşılayan tedarik planı kayıtları (alt; "down"). Seçili senaryonun en son biten planından;
    yalnız pegging bağı kurulabilen kaynaklarda (`PEGGING_KEYS`)."""
    def work():
        key = links.PEGGING_KEYS.get(req.source)
        if key is None or req.source not in dict(links.links(row_list)):
            return {"related": []}
        found = runs.latest(session, lists.scenario_of(session, user_id, req))
        if found is None:
            return {"related": []}
        run = found[0]
        loads, peg, tx = (metadata.tables[t] for t in ("planning.CapacityLoad", "planning.Pegging", "planning.MaterialTransaction"))
        supply = session.execute(sa.select(loads.c.PlannedSupplyId).where(loads.c.Id == req.id, loads.c.PlanRunId == run)).scalar()
        if supply is None:
            return {"related": []}
        s_tx, d_tx = tx.alias("s_tx"), tx.alias("d_tx")
        base = (sa.select(s_tx.c.PlannedSupplyId.label("s"), d_tx.c.PlannedSupplyId.label("d"))
                .select_from(peg.join(s_tx, s_tx.c.Id == peg.c.SupplyTransactionId).join(d_tx, d_tx.c.Id == peg.c.DemandTransactionId))
                .where(peg.c.PlanRunId == run))
        up = {r.d for r in session.execute(base.where(s_tx.c.PlannedSupplyId == supply)) if r.d is not None and r.d != supply}
        down = {r.s for r in session.execute(base.where(d_tx.c.PlannedSupplyId == supply)) if r.s is not None and r.s != supply}
        out = []
        for direction, ids in (("up", up), ("down", down)):
            if ids:
                q = sa.select(loads.c.Id).where(loads.c.PlanRunId == run, in_values(loads.c.PlannedSupplyId, sorted(ids)))
                out += [{"source": req.source, "id": i, "direction": direction} for i in session.execute(q).scalars()]
        return {"related": out}
    return _run(session, work)


def export_log(session: Session | None, row_list: str, user_id: int) -> dict:
    """Gantt'ın PNG olarak indirilmesi: görsel tarayıcıda çizilir; burada yalnız iz yazılır ve dosya adı verilir (Üretim akışı gibi). İz yazılamazsa
    ad dönmez, dosya inmez (K-108)."""
    def work():
        defn = _lists()[row_list]
        file_name = f"gantt-{defn.file_slug}-{lists.today().isoformat()}.png"
        export_repo.write_audit(session, user_id, row_list, file_name, {"list": row_list, "title": f"Gantt · {defn.title}", "format": "png",
                                                                          "background": False, "job_id": None})
        session.commit()
        return {"file_name": file_name}
    return _run(session, work)


def _preset_of(defn: ListDefinition, name: str, user: CurrentUser) -> None:
    if user.role != SYSTEM_OWNER:
        authz.record_denial(user, defn.function, Access.WRITE, {"list": defn.name, "reason": "Hazır Gantt ayarı",
                                                                 "preset": links.PRESETS[name].title if name in links.PRESETS else name})
        raise AppError("gantt_preset_forbidden", PRESET_FORBIDDEN, 403)
    preset = links.PRESETS.get(name)
    if preset is None or preset.row_list != defn.name:
        raise AppError("gantt_preset_not_found", "Hazır ayar bulunamadı.", 404)


def save_preset(session: Session | None, defn: ListDefinition, name: str, body: GanttPresetUpdate, user: CurrentUser) -> dict:
    """Hazır ayarı düzenler (yalnız System owner); iz aynı işlemde. Dönüş: geçerli hâli."""
    def work():
        _preset_of(defn, name, user)
        data = body.definition.model_dump(mode="json", by_alias=True)
        row_b = _validation_builder(session, defn)
        problems = definition_problems(session, row_b, body.definition, "definition.")
        if problems:
            raise AppError("validation", "Girilen bilgiler geçersiz.", 422, problems)
        had = preset_repo.get_preset(session, name) is not None
        preset_repo.save_preset(session, name, json.dumps(_preset_config(data), ensure_ascii=False), user.id,
                                session.execute(sa.text("SELECT SYSUTCDATETIME()")).scalar_one())
        audit.write_audit(session, PRESET_CHANGED, user.id, PRESET_OBJECT, name,
                          {"preset": links.PRESETS[name].title, "list": defn.name, "Definition": "değişti" if had else "ilk kez düzenlendi"})
        session.commit()
        return _preset_out(session, name, row_b)
    return _run(session, work)


def reset_preset(session: Session | None, defn: ListDefinition, name: str, user: CurrentUser) -> dict:
    """Ürün varsayılanına dön: düzenlenmiş hâl silinir (yalnız System owner)."""
    def work():
        _preset_of(defn, name, user)
        if preset_repo.delete_preset(session, name):
            audit.write_audit(session, PRESET_RESET, user.id, PRESET_OBJECT, name, {"preset": links.PRESETS[name].title, "list": defn.name})
        session.commit()
        return _preset_out(session, name, _validation_builder(session, defn))
    return _run(session, work)
