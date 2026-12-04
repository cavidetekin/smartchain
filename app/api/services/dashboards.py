"""Pano (8.4A, K-224, fonksiyon 105; docs/08 "Pano", docs/12 "Pano").

Pano, "Pano" türünde eklenen sekmedir (`adm.ScreenTab`, K-223). Parçaları `adm.DashboardPart`'ta: tür (Özet kartlar, Tablo, Pivot, Gantt, Grafik),
liste, başlık, 12 kolonlu ızgaradaki yeri ve parçanın kendi görünüm içeriği (seçilen görünümden kopyalanır; S-16 A). Ortak filtre alanları
`adm.DashboardFilter`'da; değerleri kullanıcı seçer, tarayıcıda saklanır (Ö-4), burada yoktur. Parçanın pano bilgisi (`board`: istemci anahtarı,
seçimiyle filtrelediği parçalar, ortak filtre alanlarının seçilen yolları; K-224 demo düzeltmesi) görünüm içeriğiyle aynı JSON'da (`Definition`)
"board" anahtarında saklanır; görünüm doğrulaması ve uydurma bu anahtar ayrılarak yapılır.

Okuma: ekranın okuma fonksiyonu ve sekmenin gören rolleri (sekmeler gibi). Düzenleme: fonksiyon 105 yazma (Admin, System owner); bütün düzen
tek seferde yazılır. Sekme silinince parçaları ve filtre alanları servis siler (`screen_tabs._remove_added`; fiziksel FK cascade yok).
"""
import json
from functools import cache

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from db.models import metadata

from ..errors import AppError
from ..lists import LISTS, ListDefinition, relations
from ..lists.query import ListQueryError, like_escape, path_problem, turkish_like
from ..lists.request import FilterItem, ValuesRequest, ViaPath, ViewDefinition
from ..permissions import SYSTEM_OWNER, Access, allows
from ..repositories import audit
from . import authz, gantt as gantt_service, lists as list_service, screen_tabs, views
from .auth import CurrentUser

TAB, PART, FILTER = screen_tabs.TAB, screen_tabs.PART, screen_tabs.DASH_FILTER
FUNCTION = 105
PART_TYPES = ("Özet kartlar", "Tablo", "Pivot", "Gantt", "Grafik")
GANTT = "Gantt"
COLUMNS = 12          # ızgara kolonu
MIN_SIZE = 2          # en küçük parça 2 × 2 (Ö-2)
MAX_HEIGHT = 40
MAX_ROW = 500
MAX_PARTS = 24
MAX_FILTERS = 8
TITLE_MAX = 100
OBJECT = "Dashboard"
CHANGED = "Pano değiştirildi"
DIRECT, RELATED, NONE = "doğrudan", "ilişkili", "uygulanmaz"
INVALID = "Girilen bilgiler geçersiz."


@cache
def _by_name() -> dict[str, ListDefinition]:
    return {d.name: d for d in LISTS}


def _problem(field: str, problem: str) -> dict:
    return {"field": field, "problem": problem}


# --- sekme ve yetki -------------------------------------------------------------------------------------------------------------------------
def _tab(session: Session, tab_id: int, user: CurrentUser) -> dict:
    """Pano sekmesi; kullanıcı ekranı okuyamıyorsa 403, sekme yoksa ya da kullanıcıya görünmüyorsa 404 (sekmeler gibi, docs/08)."""
    row = session.execute(sa.select(TAB).where(TAB.c.Id == tab_id)).mappings().first()
    if row is None or row["Origin"] != screen_tabs.ADDED or row["TabType"] != screen_tabs.BOARD:
        raise AppError("not_found", "Pano bulunamadı.", 404)
    row = dict(row)
    fn = screen_tabs.screen_function(row["ScreenNo"])
    if not allows(user.role, fn, Access.READ):
        raise authz.forbidden(user, fn, Access.READ, {"dashboard_tab": tab_id})
    if user.role != SYSTEM_OWNER:
        roles = screen_tabs._roles(row["Roles"])
        if row["IsHidden"] or (roles and user.role not in roles):
            raise AppError("not_found", "Pano bulunamadı.", 404)
    return row


# --- ortak filtre alanının kaynak listesi -----------------------------------------------------------------------------------------------------
def _candidates(table: str) -> list[ListDefinition]:
    """Tablonun seçilebilir listeleri; tablonun kendi (ana veri) listesi önce."""
    from ..lists.master_data import BY_TABLE
    own = BY_TABLE.get(table.split(".", 1)[1]) if "." in table else None
    found = [d for d in LISTS if d.table == table and screen_tabs.list_group(d)]
    return sorted(found, key=lambda d: d is not own)


class Fields:
    """İstek boyunca listelerin alanları: kendi kolonları ve hesaplanan alanlar (liste başına bir kez), ilişkili alanlar katalogdan (K-182)."""
    def __init__(self, session: Session):
        self.session = session
        self.labels = list_service.labels_of(session)
        self._columns: dict[str, dict] = {}

    def column(self, defn: ListDefinition, field: str) -> dict | None:
        if relations.is_related(field):
            found = relations.resolve(defn, field, self.labels) if defn.related_table else None
            return found.column if found else None
        if defn.name not in self._columns:
            self._columns[defn.name] = views._builder(self.session, defn).columns
        return self._columns[defn.name].get(field)


def source_list(fields: Fields, table: str, field: str) -> tuple[ListDefinition, dict] | None:
    """Ortak filtre alanının değerlerinin okunduğu liste ve alanın kolon bilgisi (etiket sözlükten)."""
    for d in _candidates(table):
        col = fields.column(d, field)
        if col is not None:
            return d, col
    return None


def _terminal(source: ListDefinition, field: str, labels) -> tuple[str, str]:
    """Alanın asıl tablosu ve kolonu: ilişkili alanda yolun vardığı tablo ("Malzeme · Malzeme grubu" → core.Material, MaterialGroup); ilişki alanının
    kodunda (listedeki "CustomerCode", satırda CustomerId) ilişkinin tablosunun kodu (core.Customer, Code)."""
    found = relations.resolve(source, field, labels) if relations.is_related(field) and source.related_table else None
    if found is None:
        own = metadata.tables.get(source.table)
        for ref, (target, code, _fn, target_field) in relations.REFS.items():
            if target_field and code == field and own is not None and ref in own.c and field not in own.c and f"core.{target}" in metadata.tables:
                return f"core.{target}", target_field
        return source.table, field
    rels = relations._walk(source, found.path, labels)
    return f"core.{rels[-1].target}", found.field


# --- parça × ortak filtre: doğrudan · ilişkili · uygulanmaz -------------------------------------------------------------------------------
MAX_CHOICES = 20      # bir alanın bir parçaya en çok kaç yolu listelenir (K-224 demo düzeltmesi: yol düzenleme kipinde seçilir)
ID = "Id"             # çapraz süzmede satır seçimi (tablo satırı, Gantt kutusu): kaydın kendisi


@cache
def _paths(origin: str, target: str) -> tuple:
    return tuple(relations.find_paths(origin, target))


def _title(table: str) -> str:
    return screen_tabs._table_title(table)


def _route_text(tables: list[str], notes: dict[int, str]) -> str:
    """Okunur yol: "Tedarik planı → Pegging → Müşteri"; bir adım iki tablo arasında birden çok alanla kurulabiliyorsa alanı taşıyan tablonun
    yanında alan parantezde ("Ürün ağacı (Bileşen)")."""
    return " → ".join(f"{_title(t)} ({notes[i]})" if i in notes else _title(t) for i, t in enumerate(tables))


def _path_text(part_table: str, steps: tuple) -> str:
    """Sözlük yolu (filtrenin tablosundan parçanın tablosuna) parçadan başlayarak yazılır."""
    tables = [steps[0].origin, *(s.to for s in steps)] if steps else [part_table]
    notes: dict[int, str] = {}
    for i, s in enumerate(steps):
        if sum(1 for x in relations.steps_from(s.origin) if x.to == s.to) > 1:
            holder = i + 1 if s.dir == "child" else i
            notes[holder] = screen_tabs._column_label(s.to if s.dir == "child" else s.origin, s.column)
    n = len(tables) - 1
    return _route_text(tables[::-1], {n - k: v for k, v in notes.items()})


def _catalog_routes(part: ListDefinition, table: str, field: str, labels) -> list[tuple[str, tuple, str]]:
    """İlişkili alan kataloğunda (K-182, en çok iki seviye) hedef tabloya giden bütün yollar: (alan adı, ilişki adımları, okunur yol)."""
    if not part.related_table or not table.startswith("core."):
        return []
    bare = table.split(".", 1)[1]
    first = relations.relations_of(part.related_table, labels, 1)
    candidates: list[tuple] = [(r,) for r in first if r.target == bare]
    for r in first:
        second = relations.relations_of(r.target, labels, 2)
        candidates += [(r, r2) for r2 in second if r2.target == bare]
    out = []
    for rels in candidates:
        name = relations.SEP.join([*(r.column for r in rels), field])
        if relations.resolve(part, name, labels) is None:
            continue
        tables = [part.table, *(f"core.{r.target}" for r in rels)]
        notes = {}
        for i, r in enumerate(rels):
            level = first if i == 0 else relations.relations_of(rels[i - 1].target, labels, 2)
            if sum(1 for x in level if x.target == r.target) > 1:
                notes[i] = r.label
        out.append((name, tuple((r.column, r.target) for r in rels), _route_text(tables, notes)))
    return out


def _same_route(catalog: tuple, steps: tuple) -> bool:
    """Sözlük yolu (filtrenin tablosundan parçaya, hep alt kayıt adımları) katalog yoluyla (parçadan ilişki alanlarıyla) aynı mı."""
    if len(catalog) != len(steps) or any(s.dir != "child" for s in steps):
        return False
    back = [(s.column, s.origin.split(".", 1)[1]) for s in reversed(steps)]
    return back == list(catalog)


def _none(reason: str) -> dict:
    return {"status": NONE, "reason": reason}


def map_filter(fields: Fields, part: ListDefinition, table: str, field: str, source: ListDefinition | None = None) -> dict:
    """Ortak filtre alanı (ya da çapraz süzmenin seçim alanı) parçaya nasıl uygulanır: doğrudan (alan parçanın listesinde), ilişkili (ilişkili alan
    kataloğundan ya da sözlük ilişkileriyle en çok 3 adımlı yoldan; `via`) ya da uygulanmaz (nedeniyle). İlişkili eşlemede bütün yollar `choices`'ta
    (okunur yazımıyla); ilki varsayılan. `Id`: kaydın kendisi (çapraz süzmede satır seçimi). source: alanın okunduğu liste (verilmezse tablonun ilk
    seçilebilir listesi)."""
    if field == ID:
        return _map_id(part, table)
    if source is not None:
        col = fields.column(source, field)
        found = (source, col) if col is not None else None
    else:
        found = source_list(fields, table, field)
    if found is None:
        return _none("Alan artık tabloda yok.")
    source, col = found
    label = col.get("label", field)
    if part.table == table and fields.column(part, field) is not None:
        return {"status": DIRECT, "field": field, "text": DIRECT}
    end_table, end_field = _terminal(source, field, fields.labels)
    if (end_table, end_field) != (table, field) and part.table == end_table and fields.column(part, end_field) is not None:
        return {"status": DIRECT, "field": end_field, "text": DIRECT}
    choices: list[dict] = []
    catalog = _catalog_routes(part, end_table, end_field, fields.labels)
    choices += [{"field": name, "text": text} for name, _, text in catalog]
    origin = metadata.tables.get(end_table)
    if origin is not None and end_field in origin.c and "Id" in origin.c:
        for steps in _paths(end_table, part.table):
            if not steps or any(_same_route(c, steps) for _, c, _ in catalog):
                continue
            path = ViaPath.model_validate({"from": end_table, "steps": [{"column": s.column, "dir": s.dir, "to": s.to} for s in steps]})
            if path_problem(part, path):
                continue
            choices.append({"field": end_field, "path": path.model_dump(by_alias=True), "text": _path_text(part.table, steps)})
            if len(choices) >= MAX_CHOICES:
                break
    if not choices:
        return _none(f"{label} bu parçanın tablosunda ({_title(part.table)}) yok; en çok 3 adımlı ilişki yolu da bulunamadı.")
    return {"status": RELATED, **choices[0], "choices": choices}


def _map_id(part: ListDefinition, table: str) -> dict:
    """Kaydın kendisi: aynı tablo doğrudan, öteki tablo sözlük yollarıyla (detay sekmesi gibi)."""
    if part.table == table and "Id" in part.sa_table.c:
        return {"status": DIRECT, "field": ID, "text": DIRECT}
    choices = []
    if table in relations.dictionary_tables():
        for steps in _paths(table, part.table):
            if not steps:
                continue
            path = ViaPath.model_validate({"from": table, "steps": [{"column": s.column, "dir": s.dir, "to": s.to} for s in steps]})
            if path_problem(part, path):
                continue
            choices.append({"field": ID, "path": path.model_dump(by_alias=True), "text": _path_text(part.table, steps)})
            if len(choices) >= MAX_CHOICES:
                break
    if not choices:
        return _none(f"{_title(table)} ile {_title(part.table)} arasında en çok 3 adımlı ilişki yolu bulunamadı.")
    return {"status": RELATED, **choices[0], "choices": choices}


# --- okuma ------------------------------------------------------------------------------------------------------------------------------
def _split(raw: str) -> tuple[str, dict]:
    """Saklanan JSON: görünüm içeriği ve parçanın pano bilgisi (`board`)."""
    data = json.loads(raw)
    board = data.pop("board", None) if isinstance(data, dict) else None
    return json.dumps(data, ensure_ascii=False), board if isinstance(board, dict) else {}


def _part_out(session: Session, row: dict, user: CurrentUser) -> dict:
    defn = _by_name().get(row["ListName"])
    raw, board = _split(row["Definition"])
    row = {**row, "Definition": raw}
    out = {"id": row["Id"], "type": row["PartType"], "list": row["ListName"], "list_title": (defn.title or defn.name) if defn else None,
           "title": row["Title"], "x": row["X"], "y": row["Y"], "w": row["W"], "h": row["H"], "readable": False,
           "definition": None, "warnings": [], "related_columns": [],
           "board": {"key": board.get("key") or f"p{row['Id']}", "targets": board.get("targets") or [], "paths": board.get("paths") or {}}}
    if defn is None or not screen_tabs.list_group(defn):
        out["warnings"] = ["Parçanın tablosu artık seçilemez."]
        return out
    if not allows(user.role, defn.function, Access.READ):
        return out
    b = views._builder(session, defn, row["Definition"])
    definition, warnings = views._clean(b, row["Definition"], session)
    out.update(readable=True, definition=definition, warnings=warnings, related_columns=[c for c in b.columns.values() if c.get("related")])
    return out


def _filters_out(session: Session, rows: list[dict]) -> list[dict]:
    fields = Fields(session)
    out = []
    for r in rows:
        found = source_list(fields, r["TableName"], r["FieldName"])
        out.append({"seq": r["Seq"], "table": r["TableName"], "field": r["FieldName"], "list": found[0].name if found else None,
                    "label": found[1].get("label", r["FieldName"]) if found else r["FieldName"], "column": found[1] if found else None})
    return out


def _out(session: Session, tab: dict, user: CurrentUser) -> dict:
    parts = session.execute(sa.select(PART).where(PART.c.TabId == tab["Id"]).order_by(PART.c.Y, PART.c.X, PART.c.Id)).mappings().all()
    filters = session.execute(sa.select(FILTER).where(FILTER.c.TabId == tab["Id"]).order_by(FILTER.c.Seq, FILTER.c.Id)).mappings().all()
    return {"tab": {"id": tab["Id"], "name": tab["Name"], "screen": tab["ScreenNo"]}, "can_edit": allows(user.role, FUNCTION, Access.WRITE),
            "parts": [_part_out(session, dict(p), user) for p in parts], "filters": _filters_out(session, [dict(f) for f in filters])}


def read(session: Session | None, tab_id: int, user: CurrentUser) -> dict:
    return screen_tabs._run(session, lambda: _out(session, _tab(session, tab_id, user), user))


# --- yazma ------------------------------------------------------------------------------------------------------------------------------
class RouteInput(BaseModel):
    """Ortak filtre alanının parçaya seçilen yolu (filter-map'in `choices`'ından biri)."""
    model_config = ConfigDict(extra="forbid")
    field: str = Field(min_length=1, max_length=200)
    path: ViaPath | None = None


class PartBoard(BaseModel):
    """Parçanın pano bilgisi: istemci anahtarı (pano içinde tekil), seçimiyle filtrelediği parçaların anahtarları, ortak filtre alanlarının seçilen
    yolları ("<tablo>|<alan>" → yol)."""
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1, max_length=40)
    targets: list[str] = Field(default=[], max_length=MAX_PARTS)
    paths: dict[str, RouteInput] = Field(default={}, max_length=MAX_FILTERS)


class PartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    board: PartBoard | None = None
    type: str
    title: str = Field(min_length=1, max_length=TITLE_MAX)
    x: int
    y: int
    w: int
    h: int
    definition: dict
    list: str = Field(min_length=1, max_length=60)   # en sonda: adı yerleşik `list`i gölgeler


class FilterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str = Field(min_length=1, max_length=200)
    table: str | None = Field(default=None, max_length=60)   # verilmezse listenin tablosu
    list: str | None = Field(default=None, max_length=60)    # alanın seçildiği liste (tablosu saklanır)


class DashboardBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parts: list[PartInput] = Field(default=[], max_length=MAX_PARTS)
    filters: list[FilterInput] = Field(default=[], max_length=MAX_FILTERS)


def _overlap(a: PartInput, b: PartInput) -> bool:
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def _validate_part(session: Session, p: PartInput, at: str, problems: list[dict]) -> str | None:
    """Parçanın türü, tablosu, yeri ve görünüm içeriği (görünümlerle aynı doğrulama); saklanacak JSON ya da None."""
    if p.type not in PART_TYPES:
        problems.append(_problem(f"{at}.type", "Tür Özet kartlar, Tablo, Pivot, Gantt ya da Grafik olmalı"))
    defn = screen_tabs._list_ok(p.list)
    if defn is None:
        problems.append(_problem(f"{at}.list", screen_tabs.FORBIDDEN_TABLE))
    elif p.type == GANTT and not gantt_service.has_gantt(defn.name):
        problems.append(_problem(f"{at}.type", "Bu tabloda Gantt yok"))
    if not (0 <= p.x and MIN_SIZE <= p.w and p.x + p.w <= COLUMNS):
        problems.append(_problem(f"{at}.x", f"Parça 12 kolona sığmalı; genişlik en az {MIN_SIZE}"))
    if not (0 <= p.y <= MAX_ROW and MIN_SIZE <= p.h <= MAX_HEIGHT):
        problems.append(_problem(f"{at}.h", f"Yükseklik {MIN_SIZE}–{MAX_HEIGHT} satır olmalı"))
    if not p.title.strip():
        problems.append(_problem(f"{at}.title", "Başlık girilmeli"))
    if defn is None:
        return None
    try:
        d = ViewDefinition.model_validate(p.definition)
    except ValidationError as exc:
        problems += [_problem(f"{at}.definition.{'.'.join(str(x) for x in e['loc'])}", e["msg"]) for e in exc.errors()]
        return None
    b = views._builder(session, defn, d)
    try:
        views._validated(b, d, session)
    except AppError as exc:
        problems += [{**x, "field": f"{at}.{x['field']}"} for x in exc.details or []]
        return None
    data = json.loads(views._dump(d))
    if p.board is not None:
        for key, route in p.board.paths.items():
            if route.path is not None and path_problem(defn, route.path):
                problems.append(_problem(f"{at}.board.paths.{key}", path_problem(defn, route.path)))
        data["board"] = p.board.model_dump(mode="json", by_alias=True, exclude_none=True)
    return json.dumps(data, ensure_ascii=False)


def _validate_filter(fields: Fields, f: FilterInput, at: str, problems: list[dict]) -> tuple[str, str] | None:
    table = f.table
    if f.list is not None:
        defn = screen_tabs._list_ok(f.list)
        if defn is None:
            problems.append(_problem(f"{at}.list", screen_tabs.FORBIDDEN_TABLE))
            return None
        table = table or defn.table
        if table != defn.table:
            problems.append(_problem(f"{at}.table", "Tablo listenin tablosu olmalı"))
            return None
    if table is None or table not in relations.dictionary_tables():
        problems.append(_problem(f"{at}.table", f"Bilinmeyen tablo: {table}"))
        return None
    if source_list(fields, table, f.field) is None:
        problems.append(_problem(f"{at}.field", f"Bilinmeyen alan: {f.field}"))
        return None
    return table, f.field


def save(session: Session | None, tab_id: int, user: CurrentUser, body: DashboardBody) -> dict:
    def work():
        tab = _tab(session, tab_id, user)
        problems: list[dict] = []
        stored = [_validate_part(session, p, f"parts.{i}", problems) for i, p in enumerate(body.parts)]
        for i, p in enumerate(body.parts):
            if any(_overlap(p, q) for q in body.parts[:i]):
                problems.append(_problem(f"parts.{i}.y", "Parçalar üst üste binemez"))
        keys = [p.board.key for p in body.parts if p.board is not None]
        for i, p in enumerate(body.parts):
            if p.board is None:
                continue
            if keys.count(p.board.key) > 1:
                problems.append(_problem(f"parts.{i}.board.key", "Parça anahtarı iki kez kullanılmış"))
            if any(t not in keys or t == p.board.key for t in p.board.targets):
                problems.append(_problem(f"parts.{i}.board.targets", "Filtrelenen parça panoda yok"))
        known = Fields(session)
        fields = [_validate_filter(known, f, f"filters.{i}", problems) for i, f in enumerate(body.filters)]
        seen = set()
        for i, key in enumerate(fields):
            if key is not None and key in seen:
                problems.append(_problem(f"filters.{i}.field", "Alan iki kez seçilmiş"))
            seen.add(key)
        if problems:
            raise AppError("validation", INVALID, 422, problems)
        before = session.execute(sa.select(sa.func.count()).select_from(PART).where(PART.c.TabId == tab_id)).scalar()
        session.execute(sa.delete(PART).where(PART.c.TabId == tab_id))
        session.execute(sa.delete(FILTER).where(FILTER.c.TabId == tab_id))
        now = sa.func.sysutcdatetime()
        for p, definition in zip(body.parts, stored):
            session.execute(sa.insert(PART).values(TabId=tab_id, PartType=p.type, ListName=p.list, Title=p.title.strip(), X=p.x, Y=p.y, W=p.w,
                                                   H=p.h, Definition=definition, UpdatedBy=user.id, UpdatedAt=now))
        for seq, (table, field) in enumerate(fields):
            session.execute(sa.insert(FILTER).values(TabId=tab_id, Seq=seq, TableName=table, FieldName=field))
        audit.write_audit(session, CHANGED, user.id, OBJECT, tab["Name"] or f"Pano {tab_id}",
                          {"screen": tab["ScreenNo"], "dashboard_tab": tab_id, "parts_before": before,
                           "dashboard_parts": [f"{p.type} · {p.title.strip()}" for p in body.parts], "dashboard_filters": [f"{t}.{f}" for t, f in fields]})
        session.commit()
        return _out(session, tab, user)
    return screen_tabs._run(session, work)


# --- filtre eşlemesi ------------------------------------------------------------------------------------------------------------------------
class MapPart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1, max_length=40)
    list: str = Field(min_length=1, max_length=60)


class MapFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    table: str = Field(min_length=3, max_length=60)
    field: str = Field(min_length=1, max_length=200)


class MapSelect(BaseModel):
    """Çapraz süzmenin seçim alanı: seçimin yapıldığı liste ve alan (`Id`: satırın kendisi)."""
    model_config = ConfigDict(extra="forbid")
    field: str = Field(min_length=1, max_length=200)
    list: str = Field(min_length=1, max_length=60)


class FilterMapBody(BaseModel):
    """Düzenleme kipinde kaydedilmemiş düzen de sorulur: parçalar (istemci anahtarı ve liste), ortak filtre alanları ve çapraz süzmenin seçim
    alanları."""
    model_config = ConfigDict(extra="forbid")
    parts: list[MapPart] = Field(default=[], max_length=MAX_PARTS + 1)
    filters: list[MapFilter] = Field(default=[], max_length=MAX_FILTERS)
    selects: list[MapSelect] = Field(default=[], max_length=MAX_PARTS * 8)


def filter_map(session: Session | None, tab_id: int, user: CurrentUser, body: FilterMapBody) -> dict:
    def work():
        _tab(session, tab_id, user)
        fields = Fields(session)
        defs = {p.key: screen_tabs._list_ok(p.list) for p in body.parts}
        gone = _none("Parçanın tablosu artık seçilemez.")
        out = []
        for p in body.parts:
            defn = defs[p.key]
            out.append({"key": p.key, "filters": [map_filter(fields, defn, f.table, f.field) if defn else gone for f in body.filters]})
        selects = []
        for sel in body.selects:
            source = screen_tabs._list_ok(sel.list)
            entry = {"list": sel.list, "field": sel.field, "parts": {}}
            for p in body.parts:
                defn = defs[p.key]
                if source is None or defn is None:
                    entry["parts"][p.key] = gone
                    continue
                entry["parts"][p.key] = map_filter(fields, defn, source.table, sel.field, source if sel.field != ID else None)
            selects.append(entry)
        return {"parts": out, "selects": selects}
    return screen_tabs._run(session, work)


# --- ortak filtrenin değer listesi --------------------------------------------------------------------------------------------------------
VALUES_LIMIT = 100


class ValuesPart(BaseModel):
    """Alanı taşıyan parça: listesi, kendi filtreleri (görünüm içeriğinden) ve alanın parçaya eşlemesi (filter-map'in seçilen yolu)."""
    model_config = ConfigDict(extra="forbid")
    filters: list[FilterItem] = []
    field: str = Field(min_length=1, max_length=200)
    path: ViaPath | None = None
    list: str = Field(min_length=1, max_length=60)   # en sonda: adı yerleşik `list`i gölgeler


class ValuesBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search: str = Field(default="", max_length=100)
    parts: list[ValuesPart] = Field(default=[], max_length=MAX_PARTS)


def _reverse(path: ViaPath) -> tuple[str, list]:
    """Yolu tersine çevirir (parçanın tablosundan filtrenin tablosuna): ilişki adımı alt kayıt adımı olur, alt kayıt adımı ilişki adımı."""
    origins = [path.from_, *(s.to for s in path.steps[:-1])]
    steps = []
    for origin, s in reversed(list(zip(origins, path.steps))):
        steps.append(relations.PathStep(s.to, s.column, "child" if s.dir == "ref" else "ref", origin))
    return path.steps[-1].to, steps


def _part_values(session: Session, user: CurrentUser, part: ValuesPart, search: str) -> list[tuple]:
    """Parçanın satırlarında alanın değerleri (sayılarıyla). Doğrudan ve katalog eşlemesinde parçanın listesinin alanı; yol eşlemesinde yolun
    başındaki tablonun alanı, parçanın satırlarına bağlı kayıtlarda. Parçanın kendi filtreleri uygulanır; senaryo ve plan kullanıcının seçimi."""
    defn = screen_tabs._list_ok(part.list)
    if defn is None or not allows(user.role, defn.function, Access.READ):
        return []
    req = ValuesRequest(field=part.field if part.path is None else "Id", search="", filters=part.filters)
    b = list_service._builder(session, defn, user.role, user.id, req)
    where = b.where(part.filters)
    if part.path is None:
        problems: list[dict] = []
        col = b._col(part.field, "field", problems)
        if problems:
            raise ListQueryError(problems)
        g = b.group_expr(col)
        clauses = [b.base_clause(), *where]
    else:
        problem = path_problem(defn, part.path)
        origin_name = part.path.from_
        if problem or origin_name not in metadata.tables or part.field not in metadata.tables[origin_name].c:
            raise ListQueryError([{"field": "path", "problem": problem or f"Bilinmeyen alan: {part.field}"}])
        start, steps = _reverse(part.path)
        origin = metadata.tables[origin_name].alias("vv")
        ids = sa.select(b.table.c.Id).where(b.base_clause(), *where)
        col = origin.c[part.field]
        g = col
        clauses = [relations.via_clause(start, steps, ids, origin, b.version), relations.valid_row(origin, b.version)]
    if search.strip():
        clauses.append(turkish_like(g, "%" + like_escape(search.strip()) + "%"))
    from_ = b.table if part.path is None else origin
    query = sa.select(g.label("value"), sa.func.count().label("count")).select_from(from_).where(*clauses).group_by(g)
    return [(r["value"], int(r["count"])) for r in session.execute(query).mappings()]


def _empty_reason(session: Session, user: CurrentUser, parts: list[ValuesPart]) -> str:
    """Değer listesi boşsa neden: parçalarda satır yok ya da seçilen yoldan bağlı kayıt yok."""
    linked = []
    for part in parts:
        defn = screen_tabs._list_ok(part.list)
        if defn is None or not allows(user.role, defn.function, Access.READ):
            continue
        try:
            b = list_service._builder(session, defn, user.role, user.id, ValuesRequest(field="Id", search="", filters=part.filters))
            rows = session.execute(sa.select(sa.func.count()).select_from(b.table).where(b.base_clause(), *b.where(part.filters))).scalar()
        except (ListQueryError, AppError):
            continue
        if rows and part.path is not None:
            linked.append(_title(defn.table))
    if linked:
        return (f"Parçaların satırları var ama seçilen yoldan bağlı kayıt yok ({', '.join(dict.fromkeys(linked))}); düzenleme kipinde parçada "
                "başka bir yol seçilebilir.")
    return "Alanı taşıyan parçalarda (kendi filtreleri, seçili senaryo ve plan) satır yok."


def values(session: Session | None, tab_id: int, user: CurrentUser, body: ValuesBody) -> dict:
    """Ortak filtre alanının değerleri: alanı taşıyan parçaların değerlerinin birleşimi (sayılar toplanır); boş (U-13) başta, sonra metinde
    Türkçe sırayla ilk 100 değer. Liste boşsa nedeni (`reason`)."""
    def work():
        _tab(session, tab_id, user)
        if not body.parts:
            return {"values": [], "reason": "Alan hiçbir parçaya uygulanmıyor."}
        merged: dict = {}
        readable = failed = 0
        for part in body.parts:
            defn = screen_tabs._list_ok(part.list)
            if defn is None or not allows(user.role, defn.function, Access.READ):
                continue
            readable += 1
            try:
                found = _part_values(session, user, part, body.search)
            except (ListQueryError, AppError):   # parçanın içeriği bugünkü listeye uymuyor: o parça atlanır
                failed += 1
                continue
            for value, count in found:
                merged[value] = merged.get(value, 0) + count
        if not readable:
            return {"values": [], "reason": "Alanı taşıyan parçaları görme yetkiniz yok ya da parçaların tablosu artık kullanılamıyor."}
        if failed == readable:
            return {"values": [], "reason": "Alanı taşıyan parçaların değerleri okunamadı (parçanın filtresi ya da yolu artık geçerli değil)."}
        items = sorted(merged.items(), key=lambda kv: (kv[0] is not None, _sort_key(kv[0])))
        out = [{"value": list_service._json(v), "count": c} for v, c in items[:VALUES_LIMIT + 1]]
        reason = None
        if not out:
            reason = "Aramaya uyan değer yok." if body.search.strip() else _empty_reason(session, user, body.parts)
        return {"values": out, **({"reason": reason} if reason else {})}
    return screen_tabs._run(session, work)


def _sort_key(v):
    """Değer listesinin sırası: metin Türkçe harf sırasıyla (büyük-küçük harf duyarsız), öteki tipler kendi sırasıyla."""
    if v is None:
        return (0, "")
    if isinstance(v, str):
        return (1, v.translate(_TR).casefold())
    return (2, v)


_TR = str.maketrans({"ç": "c~", "Ç": "c~", "ğ": "g~", "Ğ": "g~", "ı": "h~", "I": "h~", "İ": "i", "ö": "o~", "Ö": "o~", "ş": "s~", "Ş": "s~",
                     "ü": "u~", "Ü": "u~"})
