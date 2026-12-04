"""Sekme yönetimi (8.4A, K-223, fonksiyon 104; docs/08 "Sekme yönetimi", docs/12 "Sekme yönetimi").

Ürün sekmeleri `app/shared/screen-tabs.json`'dadır (ekran no → okuma fonksiyonu, ekran ve detay sekmeleri). System owner'ın değişiklikleri ve eklenen
sekmeler `adm.ScreenTab`'ta: ürün sekmesinin satırı yalnız o bölüm (Ekran ya da Detay) ürün hâlinden farklıyken vardır; "Ürün varsayılanına dön"
(panelde taslakta; Kaydet'le `PUT` bölümü ürün hâlinde gönderir) ürün satırlarını siler, eklenen sekmelere dokunmaz. Kaldırılan eklenen sekme kalıcı
silinir (hazır görünümü ve pano parçalarıyla). Detay sekmesinin bağı yalnız seçilen yoldur (8.4A demo düzeltmesi); eski kayıtların değer eşlemesi
(`match`) okunurken yok sayılır (A-52).
"""
import json
import logging
import re
from functools import cache
from pathlib import Path

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from db.models import metadata

from ..errors import DB_UNAVAILABLE, AppError
from ..lists import LISTS, ListDefinition, relations
from ..lists import gantt as gantt_links
from ..lists.query import Builder, ListQueryError, path_problem
from ..lists.request import FixedCondition, ViaPath, ViaStep
from ..permissions import ROLES, SYSTEM_OWNER, Access, allows
from ..repositories import audit
from . import field_definitions, lists as list_service
from .auth import CurrentUser

log = logging.getLogger("smartchain.screen_tabs")

REGISTRY_FILE = Path(__file__).resolve().parents[2] / "shared" / "screen-tabs.json"
TAB = metadata.tables["adm.ScreenTab"]
PRESET = metadata.tables["adm.ViewPreset"]
PART = metadata.tables["adm.DashboardPart"]
DASH_FILTER = metadata.tables["adm.DashboardFilter"]
SCREEN, DETAIL = "Ekran", "Detay"
PRODUCT, ADDED = "Ürün", "Eklenen"
TABLE, BOARD = "Tablo", "Pano"
AREAS = {SCREEN: "screen", DETAIL: "detail"}
GROUPS = ("Ana veri", "İşlem verisi", "Parametre", "Plan", "Önbellek")
NAME_MAX = 60
TABS_MAX = 30   # bölüm başına
OBJECT = "ScreenTab"
CHANGED = "Sekmeler değiştirildi"
RESET = "Sekmeler ürün hâline döndü"
FORBIDDEN_TABLE = "Bu tablo sekmede kullanılamaz"


# --- ürün sekmeleri ------------------------------------------------------------------------------------------------------------------------
@cache
def registry() -> dict[str, dict]:
    data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def screen_function(no: str) -> int:
    return registry()[no]["function"]


def _screen(no: str) -> dict:
    found = registry().get(no)
    if found is None:
        raise AppError("not_found", "Ekran bulunamadı.", 404)
    return found


def _products(no: str, area: str) -> list[dict]:
    return list(_screen(no).get(AREAS[area], []))


@cache
def _by_name() -> dict[str, ListDefinition]:
    return {d.name: d for d in LISTS}


# --- seçilebilir tablolar (S-10) -----------------------------------------------------------------------------------------------------------
CAPACITY_SCREEN = "30"   # parametre tablolarından yalnız Kapasite yönetimi'nin listeleri seçilir (8.4A demo düzeltmesi)


def list_group(defn: ListDefinition) -> str | None:
    """Listenin sekme seçicisindeki grubu: tablosu veri sözlüğünde olmalı. Plan listesi Plan, önbellek tablosundan okuyan liste Önbellek, öteki
    tablonun sözlük sınıfı; sözlükte olmayan tablo None (seçilemez). Parametre tabloları seçilmez; istisna Kapasite yönetimi'nin listeleri (ekran
    30'un okuma fonksiyonu; senaryoya bağlı kaynakları bağlam çubuğunun senaryosuyla okunur)."""
    table = relations.dictionary_tables().get(defn.table)
    if table is None:
        return None
    group = field_definitions.list_field_class(defn) or table.info["field_class"]
    if group == "Parametre" and defn.function != screen_function(CAPACITY_SCREEN):
        return None
    return group


def tables() -> list[dict]:
    out = {g: [] for g in GROUPS}
    for d in LISTS:
        group = list_group(d)
        if group in out:
            out[group].append({"name": d.name, "title": d.title or d.name, "table": d.table, "gantt": d.name in gantt_links.ROW_LISTS})
    return [{"group": g, "lists": sorted(items, key=lambda x: x["title"])} for g, items in out.items() if items]


def _list_ok(name: str | None) -> ListDefinition | None:
    defn = _by_name().get(name or "")
    return defn if defn is not None and list_group(defn) else None


# --- okuma ------------------------------------------------------------------------------------------------------------------------------
def _roles(raw: str | None) -> list[str]:
    return [r for r in (raw or "").split(",") if r in ROLES and r != SYSTEM_OWNER]


def _json(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except ValueError:
        return default


def _rows(session: Session, no: str) -> list[dict]:
    return [dict(r) for r in session.execute(sa.select(TAB).where(TAB.c.ScreenNo == no)).mappings()]


def _merged(no: str, rows: list[dict]) -> list[dict]:
    """Ürün sekmeleri (satırı varsa onunla) ve eklenen sekmeler, bölüm içinde sırayla."""
    out = []
    for area in AREAS:
        products = _products(no, area)
        own = {r["ProductKey"]: r for r in rows if r["Area"] == area and r["Origin"] == PRODUCT}
        unknown = set(own) - {p["key"] for p in products}
        if unknown:   # ürün sekmesi koddan kalktıysa satırı yok sayılır (docs/12)
            log.warning("Ekran %s: bilinmeyen ürün sekmesi satırı yok sayıldı: %s", no, sorted(unknown))
        items = []
        for i, p in enumerate(products):
            r = own.get(p["key"])
            items.append(((r["SortOrder"] if r else i), 0, i, {
                "id": r["Id"] if r else None, "key": p["key"], "area": area, "origin": PRODUCT, "product_key": p["key"], "product_name": p["label"],
                "type": TABLE, "name": (r["Name"] if r and r["Name"] else p["label"]), "list": None, "list_title": None, "table": None,
                "hidden": bool(r and r["IsHidden"]), "removed": bool(r and r["IsRemoved"]), "roles": [], "fixed_filter": [], "detail_path": None}))
        for r in rows:
            if r["Area"] != area or r["Origin"] != ADDED:
                continue
            defn = _by_name().get(r["ListName"] or "")
            items.append((r["SortOrder"], 1, r["Id"], {
                "id": r["Id"], "key": f"sekme-{r['Id']}", "area": area, "origin": ADDED, "product_key": None, "product_name": None,
                "type": r["TabType"], "name": r["Name"] or (defn.title if defn else ""), "list": r["ListName"],
                "list_title": (defn.title or defn.name) if defn else None, "table": defn.table if defn else None,
                "hidden": bool(r["IsHidden"]), "removed": False, "roles": _roles(r["Roles"]),
                "fixed_filter": _json(r["FixedFilter"], []), "detail_path": _detail_path(r["DetailPath"])}))
        out += [x[3] for x in sorted(items, key=lambda x: x[:3])]
    return out


def _linked(tab: dict) -> bool:
    """Detay Tablo sekmesinin yolu var mı (eski kayıtta yalnız değer eşlemesi olabilir: yol seçilene kadar görünmez)."""
    return tab["area"] != DETAIL or tab["type"] != TABLE or bool(tab["detail_path"]) and tab["detail_path"].get("steps") is not None


def _detail_path(raw: str | None) -> dict | None:
    """Saklı bağ ve okunur cümlesi (`label`, panelin alt satırı); eski kayıtların değer eşlemesi (`match`) bırakılır (A-52)."""
    found = _json(raw, None)
    if not isinstance(found, dict):
        return None
    origin, steps = found.get("from"), found.get("steps")
    out = {"from": origin, "steps": steps, "label": None}
    try:
        if steps is not None:
            origins = [origin, *(x["to"] for x in steps[:-1])]
            out["label"] = path_label(origin, [relations.PathStep(o, x["column"], x["dir"], x["to"]) for o, x in zip(origins, steps)])
    except (KeyError, TypeError):   # bozuk kayıt: cümlesiz
        log.warning("Okunamayan detay yolu: %s", raw)
    return out


def _visible(tab: dict, user: CurrentUser) -> bool:
    if tab["hidden"] or tab["removed"]:
        return False
    if tab["origin"] == ADDED:
        if not _linked(tab):
            return False
        if tab["roles"] and user.role not in tab["roles"]:
            return False
        defn = _by_name().get(tab["list"] or "")
        if tab["type"] == TABLE and (defn is None or not allows(user.role, defn.function, Access.READ)):
            return False
    return True


def _run(session: Session | None, work):
    if session is None:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503)
    try:
        return work()
    except DBAPIError as exc:
        session.rollback()
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503) from exc


def _out(session: Session, no: str, user: CurrentUser) -> dict:
    owner = allows(user.role, 104, Access.WRITE)
    tabs = _merged(no, _rows(session, no))
    return {"screen": no, "can_manage": owner, "tabs": tabs if owner else [t for t in tabs if _visible(t, user)]}


def read(session: Session | None, no: str, user: CurrentUser) -> dict:
    _screen(no)
    return _run(session, lambda: _out(session, no, user))


def tab_list(session: Session, tab_id: int) -> str | None:
    """Eklenen Tablo sekmesinin listesi (görünüm kapsamı `sekme-<id>`, K-223); sekme yoksa None."""
    return session.execute(sa.select(TAB.c.ListName).where(TAB.c.Id == tab_id, TAB.c.Origin == ADDED, TAB.c.TabType == TABLE)).scalar()


# --- yazma ------------------------------------------------------------------------------------------------------------------------------
class DetailPath(BaseModel):
    """Detay sekmesinin bağı: yol (ViaPath ile aynı biçim). `match` (eski değer eşlemesi) kabul edilir ama saklanmaz (A-52)."""
    model_config = ConfigDict(populate_by_name=True, extra="forbid")
    from_: str = Field(alias="from", min_length=3, max_length=80)
    steps: list[ViaStep] | None = Field(default=None, max_length=3)   # None: yol seçilmedi
    match: list[dict] = Field(default=[], max_length=5, exclude=True)
    label: str | None = Field(default=None, max_length=500, exclude=True)   # okunur cümle (GET'te sunucu verir; girdide yok sayılır)


class TabInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str | None = Field(default=None, max_length=60)          # ürün sekmesi
    id: int | None = None                                          # eklenen sekme (yeni sekmede yok)
    client_key: str | None = Field(default=None, max_length=40)    # yeni sekmenin istemcideki anahtarı; cevapta geri döner
    type: str = TABLE
    name: str | None = Field(default=None, max_length=NAME_MAX)
    hidden: bool = False
    removed: bool = False
    roles: list[str] = []
    fixed_filter: list[list[FixedCondition]] = Field(default=[], max_length=10)
    detail_path: DetailPath | None = None
    list: str | None = Field(default=None, max_length=60)   # en sonda: adı yerleşik `list`i gölgeler


class TabsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    screen: list[TabInput] = Field(default=[], max_length=TABS_MAX)
    detail: list[TabInput] = Field(default=[], max_length=TABS_MAX)


def _problem(field: str, problem: str) -> dict:
    return {"field": field, "problem": problem}


def _validate_added(session: Session, area: str, t: TabInput, at: str, problems: list[dict], old: dict | None = None) -> ListDefinition | None:
    """old: kayıtlı sekmenin satırı. Yolu hiç seçilmemiş eski detay sekmesi (yalnız değer eşlemesiyle kaydedilmiş, A-52) tablosu değişmedikçe yolsuz
    kalabilir (görünmez); öteki bölüm kaydedilirken engel olmaz."""
    if t.type not in (TABLE, BOARD):
        problems.append(_problem(f"{at}.type", "Sekme türü Tablo ya da Pano olmalı"))
        return None
    bad_roles = [r for r in t.roles if r not in ROLES]
    if bad_roles:
        problems.append(_problem(f"{at}.roles", f"Bilinmeyen rol: {', '.join(bad_roles)}"))
    if t.type == BOARD:
        if t.list or t.fixed_filter or t.detail_path:
            problems.append(_problem(f"{at}.list", "Pano sekmesinde tablo, sabit filtre ve bağ olmaz"))
        if not (t.name or "").strip():
            problems.append(_problem(f"{at}.name", "Pano sekmesinin adı girilmeli"))
        return None
    defn = _list_ok(t.list)
    if defn is None:
        problems.append(_problem(f"{at}.list", FORBIDDEN_TABLE if t.list else "Tablo seçilmeli"))
        return None
    data = {"filters": [[c.model_dump() for c in g] for g in t.fixed_filter]}
    calc_extra, calc_related = list_service.calc_args(session, defn, data)
    related = list(dict.fromkeys([*relations.scan(data), *calc_related])) if defn.related_table else calc_related
    b = Builder(defn, {}, None, list_service.today(), related=related, labels_of=list_service.labels_of(session), **calc_extra)
    sub: list[dict] = []
    try:
        b.fixed_groups(t.fixed_filter, f"{at}.fixed_filter", sub)
    except ListQueryError as exc:
        sub += exc.details
    problems += sub
    if area == SCREEN and t.detail_path is not None:
        problems.append(_problem(f"{at}.detail_path", "Bağ yalnız detay sekmesinde"))
    legacy = old is not None and old["ListName"] == t.list and (_detail_path(old["DetailPath"]) or {}).get("steps") is None
    if area == DETAIL:
        if t.detail_path is None or t.detail_path.steps is None:
            if not legacy:
                problems.append(_problem(f"{at}.detail_path", "Detay sekmesinin bağı seçilmeli"))
        else:
            p = path_problem(defn, ViaPath.model_validate({"from": t.detail_path.from_, "steps": [s.model_dump() for s in t.detail_path.steps]}))
            if p:
                problems.append(_problem(f"{at}.detail_path.steps", p))
    return defn


def _filter_json(t: TabInput) -> str | None:
    return json.dumps([[c.model_dump(exclude_none=True) for c in g] for g in t.fixed_filter if g], ensure_ascii=False) if any(t.fixed_filter) else None


def _path_json(t: TabInput) -> str | None:
    return t.detail_path.model_dump_json(by_alias=True, exclude_none=True) if t.detail_path else None


def _remove_added(session: Session, row: dict) -> None:
    """Eklenen sekme kalıcı silinir: hazır görünümü (`sekme-<id>`), pano parçaları ve ortak filtre alanlarıyla."""
    session.execute(sa.delete(PRESET).where(PRESET.c.Name == f"sekme-{row['Id']}"))
    session.execute(sa.delete(PART).where(PART.c.TabId == row["Id"]))
    session.execute(sa.delete(DASH_FILTER).where(DASH_FILTER.c.TabId == row["Id"]))
    session.execute(sa.delete(TAB).where(TAB.c.Id == row["Id"]))


def save(session: Session | None, no: str, user: CurrentUser, body: TabsBody) -> dict:
    _screen(no)

    def work():
        rows = _rows(session, no)
        problems: list[dict] = []
        now = sa.func.sysutcdatetime()
        added_names, deleted_names, changed_names, created = [], [], [], {}
        for area, items in ((SCREEN, body.screen), (DETAIL, body.detail)):
            part = AREAS[area]
            products = _products(no, area)
            labels = {p["key"]: p["label"] for p in products}
            if not products and not items:
                continue
            if area == DETAIL and not products and items:
                problems.append(_problem(part, "Bu ekranda detay sekmesi yok"))
                continue
            keys = [t.key for t in items if t.key is not None]
            if sorted(keys) != sorted(labels):
                problems.append(_problem(part, "Ürün sekmelerinin hepsi bir kez yer almalı"))
                continue
            existing = {r["Id"]: r for r in rows if r["Area"] == area and r["Origin"] == ADDED}
            for i, t in enumerate(items):
                at = f"{part}.{i}"
                if t.key is None:
                    if t.id is not None and t.id not in existing:
                        problems.append(_problem(f"{at}.id", "Sekme bulunamadı"))
                    _validate_added(session, area, t, at, problems, existing.get(t.id) if t.id is not None else None)
            if problems:
                continue
            # ürün sekmeleri: bölüm ürün hâlindeyse satır yok; değilse her ürün sekmesi sırasıyla yazılır
            default = keys == [p["key"] for p in products] and len(keys) == len(items) and all(
                not t.hidden and not t.removed and (not t.name or t.name.strip() == labels[t.key]) for t in items)
            own = {r["ProductKey"]: r for r in rows if r["Area"] == area and r["Origin"] == PRODUCT}
            if default:
                if own:
                    session.execute(sa.delete(TAB).where(TAB.c.ScreenNo == no, TAB.c.Area == area, TAB.c.Origin == PRODUCT))
            for i, t in enumerate(items):
                name = (t.name or "").strip()
                if t.key is not None:
                    if default:
                        continue
                    values = {"SortOrder": i, "IsHidden": t.hidden, "IsRemoved": t.removed, "TabType": TABLE,
                              "Name": name if name and name != labels[t.key] else None, "UpdatedBy": user.id, "UpdatedAt": now}
                    old = own.get(t.key)
                    if old is None:
                        session.execute(sa.insert(TAB).values(ScreenNo=no, Area=area, Origin=PRODUCT, ProductKey=t.key, CreatedBy=user.id, CreatedAt=now, **values))
                    else:
                        if (old["Name"] or None, bool(old["IsHidden"]), bool(old["IsRemoved"])) != (values["Name"], t.hidden, t.removed):
                            changed_names.append(name or labels[t.key])
                        session.execute(sa.update(TAB).where(TAB.c.Id == old["Id"]).values(**values))
                    continue
                values = {"TabType": t.type, "Name": name or None, "ListName": t.list if t.type == TABLE else None, "SortOrder": i,
                          "IsHidden": t.hidden, "IsRemoved": False, "Roles": ",".join(r for r in dict.fromkeys(t.roles) if r != SYSTEM_OWNER) or None,
                          "FixedFilter": _filter_json(t) if t.type == TABLE else None,
                          "DetailPath": _path_json(t) if area == DETAIL and t.type == TABLE else None, "UpdatedBy": user.id, "UpdatedAt": now}
                if t.id is None:
                    new_id = session.execute(sa.insert(TAB).values(ScreenNo=no, Area=area, Origin=ADDED, CreatedBy=user.id, CreatedAt=now, **values)
                                             .returning(TAB.c.Id)).scalar_one()
                    added_names.append(name or t.list or "")
                    if t.client_key:
                        created[t.client_key] = new_id
                else:
                    old = existing.pop(t.id)
                    if any(old[k] != v for k, v in values.items() if k not in ("UpdatedBy", "UpdatedAt", "SortOrder")):
                        changed_names.append(name or old["Name"] or "")
                    session.execute(sa.update(TAB).where(TAB.c.Id == t.id).values(**values))
            for gone in existing.values():
                deleted_names.append(gone["Name"] or gone["ListName"] or "")
                _remove_added(session, gone)
        if problems:
            session.rollback()
            raise AppError("validation", "Girilen bilgiler geçersiz.", 422, problems)
        audit.write_audit(session, CHANGED, user.id, OBJECT, f"Ekran {no}",
                          {"screen": no, "tabs_added": added_names, "tabs_deleted": deleted_names, "tabs_changed": changed_names})
        session.commit()
        out = _out(session, no, user)
        out["created"] = created
        return out
    return _run(session, work)


def reset(session: Session | None, no: str, user: CurrentUser) -> dict:
    _screen(no)

    def work():
        n = session.execute(sa.delete(TAB).where(TAB.c.ScreenNo == no, TAB.c.Origin == PRODUCT)).rowcount
        if n:
            audit.write_audit(session, RESET, user.id, OBJECT, f"Ekran {no}", {"screen": no})
        session.commit()
        return _out(session, no, user)
    return _run(session, work)


# --- detay yolları ------------------------------------------------------------------------------------------------------------------------
def _table_title(table: str) -> str:
    """Tablonun adı: ana veri adı; plan, önbellek ve parametre tablosunda veri modelindeki adı (açıklamanın başı); yoksa kendi listesinin adı."""
    from ..lists.master_data import NAMES
    name = table.split(".", 1)[1]
    if name in NAMES and table.startswith("core."):
        return NAMES[name]
    comment = metadata.tables[table].comment or ""
    head = re.split(r" \(|:|\.", comment, maxsplit=1)[0].strip()
    if head and not table.startswith("core."):
        return head
    own = [d for d in LISTS if d.table == table and not d.plan and not d.source_factory]
    return (own[0].title if own else None) or head or next((d.title for d in LISTS if d.table == table and d.title), name)


def _column_label(table: str, column: str, labels: relations.Labels = relations.NO_LABELS) -> str:
    """Alanın etiketi: veri sözlüğünden (K-218), yoksa modelin etiketi ya da açıklaması."""
    col = metadata.tables[table].c[column]
    return labels(table.split(".", 1)[1]).get(column) or (col.info or {}).get("label") or col.comment or column


def step_label(step: relations.PathStep, labels: relations.Labels = relations.NO_LABELS) -> str:
    """Adımın okunur adı: vardığı tablo; aynı iki tablo birden çok alanla bağlanabiliyorsa alan parantezde ("Ürün ağacı (Bileşen)")."""
    title = _table_title(step.to)
    if sum(1 for s in relations.steps_from(step.origin) if s.to == step.to) < 2:
        return title
    holder = step.origin if step.dir == "ref" else step.to
    return f"{title} ({_column_label(holder, step.column, labels)})"


def path_label(origin: str, steps, labels: relations.Labels = relations.NO_LABELS) -> str:
    """Yolun okunur cümlesi: "Malzeme → Ürün ağacı (Bileşen) → Tedarik planı"; boş yol "Kaydın kendisi"."""
    if not steps:
        return SELF
    return ARROW.join([_table_title(origin), *(step_label(s, labels) for s in steps)])


SELF = "Kaydın kendisi"
ARROW = " → "


def paths(master: ListDefinition, target_name: str, session: Session | None = None) -> dict:
    target = _list_ok(target_name)
    if target is None:
        raise AppError("validation", "Girilen bilgiler geçersiz.", 422, [_problem("to", FORBIDDEN_TABLE)])
    labels = list_service.labels_of(session) if session is not None else relations.NO_LABELS
    origin = master.table
    out = []
    for found in relations.find_paths(origin, target.table):
        path = ViaPath.model_validate({"from": origin, "steps": [{"column": s.column, "dir": s.dir, "to": s.to} for s in found]})
        if path_problem(target, path):
            continue
        steps = [{"column": s.column, "dir": s.dir, "to": s.to, "label": step_label(s, labels)} for s in found]
        out.append({"steps": steps, "label": path_label(origin, found, labels)})
        if len(out) >= relations.PATH_MAX_RESULTS:
            break
    return {"from": origin, "to": target.table, "from_title": _table_title(origin), "paths": out}
