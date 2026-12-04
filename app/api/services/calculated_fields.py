"""Hesaplanan alan (K-221, fonksiyon 106; docs/08 "Hesaplanan alan"): tanım, denetim (ayrıştırma, tür, döngü), kayıt ve sözlük satırı.

Formül pencerede etiketlerle yazılır; kanonik hâliyle (alan adlarıyla) saklanır, okurken güncel etiketlerle gösterilir. Alan bir sözlük tablosuna ya da
bir plan / önbellek listesinin adına bağlanır; doğrulama o yerin listesinde yapılır (pencere listeyi verirse o liste).
"""
from functools import cache

from sqlalchemy.orm import Session

from app.calc.formula import KIND_OF_RESULT, NUMBER, RESULT_KINDS, Formula, FormulaError, analyze

from ..errors import AppError
from ..lists import LISTS, ListDefinition, calculated as calc, compare as cmp
from ..lists.definition import columns as column_list
from ..repositories import audit, calculated_fields as repo
from . import auth, field_definitions, lists
from .auth import CurrentUser

LABEL_MAX = 40  # K-88
NEW_FIELD = f"{calc.PREFIX}new"   # kaydedilmemiş alanın döngü denetimindeki adı
OBJECT = "CalculatedField"
ACTIONS = {"create": "Hesaplanan alan ekleme", "update": "Hesaplanan alan değişikliği", "delete": "Hesaplanan alan silme"}
DECIMALS_MAX = 6


@cache
def _by_name() -> dict[str, ListDefinition]:
    return {d.name: d for d in LISTS}


@cache
def _targets() -> dict[str, dict]:
    """Bağlanabilecek yerler: listesi olan sözlük tabloları (varsayılan liste: ana veri / işlem verisi listesi, yoksa ilk liste) ve plan / önbellek
    listeleri (liste adıyla)."""
    from db.models import metadata

    from ..lists.master_data import BY_TABLE
    out: dict[str, dict] = {}
    for t in metadata.tables.values():
        if not t.info.get("field_class"):
            continue
        own = [d for d in LISTS if d.table == f"{t.schema}.{t.name}"]
        if not own:
            continue
        main = _by_name().get(BY_TABLE[t.name].name) if t.name in BY_TABLE else None
        main = main if main in own else own[0]
        out[t.name] = {"name": t.name, "title": main.title or main.name, "kind": "table", "list": main.name,
                       "field_class": t.info["field_class"]}
    for d in LISTS:
        field_class = field_definitions.list_field_class(d)
        if field_class and d.name not in out:
            out[d.name] = {"name": d.name, "title": d.title or d.name, "kind": "list", "list": d.name, "field_class": field_class}
    return out


def target_of(defn: ListDefinition) -> dict | None:
    """Bu listeden açılan "+ Hesaplanan alan"ın yeri (Alanlar paneli): plan ve önbellek listesinde liste adı, öteki listede tablosu; yoksa None."""
    found = _targets()
    if field_definitions.list_field_class(defn) and defn.name in found:
        return {"table": defn.name, "list": defn.name}
    t = found.get(defn.table_name)
    if t is not None and t["kind"] == "table" and _by_name().get(t["list"]) is not None and _by_name()[t["list"]].table == defn.table:
        return {"table": defn.table_name, "list": defn.name}
    return None


def targets() -> list[dict]:
    return [{k: v for k, v in t.items() if k != "field_class"} for t in sorted(_targets().values(), key=lambda t: (t["kind"] != "table", t["title"]))]


def _defn(table: str, list_name: str | None) -> ListDefinition:
    target = _targets().get(table)
    if target is None:
        raise AppError("validation", "Girilen bilgiler geçersiz.", 422, [{"field": "table", "problem": f"Bilinmeyen tablo: {table}"}])
    name = list_name or target["list"]
    defn = _by_name().get(name)
    if defn is None or (defn.table_name != table and defn.name != table):
        raise AppError("validation", "Girilen bilgiler geçersiz.", 422, [{"field": "list", "problem": f"Liste bu tabloya bağlı değil: {name}"}])
    return defn


def _context(session: Session, defn: ListDefinition, exclude: str | None = None):
    """(kolonlar, hesaplanan alanlar, çözücü): pencerenin yazdığı adlar etiketle de çözülür. exclude: düzenlenen alan (kendisine bakamaz)."""
    labels = lists.list_labels(session, defn)
    # karşılaştırılabilen listede formül sanal alanlara da bakabilir (K-225: "Geciken · Fark"); alan yalnız karşılaştırma kipinde kullanılır
    shown = cmp.static_definition(defn, labels) if cmp.comparable(defn) else defn
    own = {c["field"]: c for c in column_list(shown, labels)}
    calcs = {k: v for k, v in lists.calculated_of(session, defn).items() if k != exclude}
    return own, calcs, calc.label_lookup(defn, own, calcs, lists.labels_of(session))


def _cycle(field: str, formula: Formula, calcs: dict[str, calc.CalcSpec]) -> list[str] | None:
    """Kaydedilecek alandan kendisine dönen yol (etiketlerle) ya da None (Ö-3)."""
    graph = {n: [r for r in calc.raw_refs(s) if r in calcs or r == field] for n, s in calcs.items()}
    graph[field] = [r.name for r in formula.refs if r.calc]

    def walk(node: str, path: list[str]) -> list[str] | None:
        for nxt in graph.get(node, []):
            if nxt == field:
                return [*path, nxt]
            if nxt not in path:
                found = walk(nxt, [*path, nxt])
                if found:
                    return found
        return None
    return walk(field, [field])


def _cycle_text(path: list[str], calcs: dict[str, calc.CalcSpec], label: str, field: str) -> str:
    names = [label if n == field else calcs[n].label for n in path]
    return "Döngü: " + " → ".join(names)


def _analyze(session: Session, table: str, formula: str, list_name: str | None, field: str | None, label: str = ""):
    """(liste, formül, hesaplanan alanlar); hatalı formül FormulaError, döngü ValueError (metniyle)."""
    defn = _defn(table, list_name)
    own, calcs, lookup = _context(session, defn, field)
    found = analyze(formula, lookup)
    me = field or NEW_FIELD
    path = _cycle(me, found, calcs)
    if path:
        raise ValueError(_cycle_text(path, calcs, label or "Bu alan", me))
    return defn, found, calcs


def check(session: Session | None, actor: CurrentUser, table: str, formula: str, list_name: str | None = None, field_id: int | None = None) -> dict:
    session = auth._require(session)

    def work():
        field, label = None, ""
        if field_id is not None:
            row = repo.get(session, field_id)
            field, label = (row["FieldName"], row["Label"]) if row else (None, "")   # döngü metninde alanın kendi adı
        try:
            _, found, _ = _analyze(session, table, formula, list_name, field, label)
        except FormulaError as exc:
            return {"ok": False, "result_kind": None, "formula": formula, "references": [],
                    "error": {"message": exc.message, "position": exc.position}}
        except ValueError as exc:
            if isinstance(exc, AppError):
                raise
            return {"ok": False, "result_kind": None, "formula": formula, "references": [], "error": {"message": str(exc), "position": None}}
        return {"ok": True, "result_kind": found.result_kind, "formula": found.display(),
                "references": [{"field": r.name, "label": r.label} for r in found.refs], "error": None}
    return auth._db(work)


def _display(session: Session, row: dict, cache_: dict) -> str:
    """Kayıtlı formül güncel etiketlerle; çözülemezse kanonik hâli."""
    key = row["TableName"]
    try:
        if key not in cache_:
            cache_[key] = _context(session, _defn(key, None))[2]
        return analyze(row["Formula"], cache_[key]).display()
    except (FormulaError, AppError):
        return row["Formula"]


def _item(session: Session, row: dict, cache_: dict | None = None) -> dict:
    return {"id": row["Id"], "table": row["TableName"], "field": row["FieldName"], "label": row["DisplayLabel"], "description": row["Description"],
            "formula": _display(session, row, {} if cache_ is None else cache_), "result_kind": row["ResultKind"], "decimals": row["Decimals"],
            "is_percent": bool(row["IsPercent"]), "default_aggregate": row["DefaultAggregate"], "weight_field": row["WeightField"],
            "is_active": bool(row["IsActive"]), "updated_at": lists._json(row["UpdatedAt"])}


def read_all(session: Session | None, table: str | None = None) -> list[dict]:
    session = auth._require(session)

    def work():
        cache_: dict = {}
        return [_item(session, r, cache_) for r in repo.list_all(session, table)]
    return auth._db(work)


def _bad(field: str, problem: str, code: str = "validation", message: str = "Girilen bilgiler geçersiz.", status: int = 422) -> AppError:
    return AppError(code, message, status, [{"field": field, "problem": problem}])


def _values(session: Session, body, field: str | None, table: str) -> tuple[dict, ListDefinition]:
    label = (body.label or "").strip()
    if not label:
        raise _bad("label", "Etiket girilmeli")
    if len(label) > LABEL_MAX:
        raise _bad("label", f"Etiket en çok {LABEL_MAX} karakter olabilir")
    try:
        defn, found, _ = _analyze(session, table, body.formula, body.list, field, label)
    except FormulaError as exc:
        raise AppError("formula_invalid", f"Formül geçersiz: {exc.message}", 422,
                       [{"field": "formula", "problem": exc.message, "position": exc.position}]) from exc
    except ValueError as exc:
        if isinstance(exc, AppError):
            raise
        raise AppError("formula_cycle", str(exc), 422, [{"field": "formula", "problem": str(exc)}]) from exc
    kind = KIND_OF_RESULT.get(body.result_kind or found.result_kind)
    if kind is None:
        raise _bad("result_kind", f"Sonuç türü {', '.join(RESULT_KINDS.values())} olmalı")
    if kind != found.kind:
        raise _bad("result_kind", f"Formülün sonucu {found.result_kind}; Sonuç türü {RESULT_KINDS[kind]} seçili")
    number = kind == NUMBER
    aggregate = body.default_aggregate if number else None
    if aggregate is not None and aggregate not in calc.AGGREGATES:
        raise _bad("default_aggregate", f"Ara toplam yöntemi {', '.join(calc.AGGREGATES)} olmalı")
    weight = body.weight_field if aggregate == "Ağırlıklı ortalama" else None
    if aggregate == "Ağırlıklı ortalama":
        own = {c["field"]: c for c in column_list(defn, lists.list_labels(session, defn))}
        if not weight or own.get(weight, {}).get("type") not in ("number", "integer"):
            raise _bad("weight_field", "Ağırlıklı ortalama için bir sayı alanı seçilmeli")
    decimals = body.decimals if number else None
    if decimals is not None and not 0 <= decimals <= DECIMALS_MAX:
        raise _bad("decimals", f"Ondalık 0–{DECIMALS_MAX} arası olmalı")
    if repo.label_taken(session, table, label, field):
        raise _bad("label", "Bu tabloda aynı etiketli bir alan var.", "label_taken", "Bu tabloda aynı etiketli bir alan var.", 409)
    description = (body.description or "").strip() or None
    return {"Label": label, "Description": description, "Formula": found.canonical(), "ResultKind": RESULT_KINDS[kind], "Decimals": decimals,
            "IsPercent": bool(body.is_percent) and number, "DefaultAggregate": aggregate, "WeightField": weight}, defn


def _audit_values(values: dict) -> dict:
    return {k: v for k, v in values.items() if v is not None}


def create(session: Session | None, actor: CurrentUser, body) -> dict:
    session = auth._require(session)

    def work():
        values, _ = _values(session, body, None, body.table)
        new_id = repo.insert(session, {"TableName": body.table, **values, "IsActive": True}, actor.id)
        row = repo.get(session, new_id)
        repo.write_dictionary_row(session, body.table, row["FieldName"], values["Label"], values["Description"], _targets()[body.table]["field_class"])
        audit.write_audit(session, ACTIONS["create"], actor.id, OBJECT, f"{body.table}.{row['FieldName']}",
                          _audit_values({"TableName": body.table, **values}))
        session.commit()
        return _item(session, repo.get(session, new_id))
    return auth._db(work)


def _found(session: Session, field_id: int) -> dict:
    row = repo.get(session, field_id)
    if row is None:
        raise AppError("not_found", "Hesaplanan alan bulunamadı.", 404)
    return row


def update(session: Session | None, actor: CurrentUser, field_id: int, body) -> dict:
    session = auth._require(session)

    def work():
        row = _found(session, field_id)
        if body.table and body.table != row["TableName"]:
            raise _bad("table", "Tablo değiştirilemez")
        values, _ = _values(session, body, row["FieldName"], row["TableName"])
        old = {k: row[k] for k in values}
        repo.update(session, field_id, values, actor.id)
        repo.write_dictionary_row(session, row["TableName"], row["FieldName"], values["Label"], values["Description"],
                                  _targets()[row["TableName"]]["field_class"])
        changed = {k: v for k, v in values.items() if old.get(k) != v}
        if changed:
            audit.write_audit(session, ACTIONS["update"], actor.id, OBJECT, f"{row['TableName']}.{row['FieldName']}",
                              _audit_values(changed), _audit_values({k: old[k] for k in changed}))
        session.commit()
        return _item(session, repo.get(session, field_id))
    return auth._db(work)


def delete(session: Session | None, actor: CurrentUser, field_id: int) -> None:
    session = auth._require(session)

    def work():
        row = _found(session, field_id)
        users = [n for n, s in lists.calculated_of(session, _defn(row["TableName"], None)).items()
                 if s.id != field_id and row["FieldName"] in calc.raw_refs(s)]
        if users:
            raise _bad("id", "Bu alanı başka bir hesaplanan alan kullanıyor", "in_use", "Bu alanı başka bir hesaplanan alan kullanıyor.", 409)
        repo.delete(session, field_id)
        repo.delete_dictionary_row(session, row["TableName"], row["FieldName"])
        audit.write_audit(session, ACTIONS["delete"], actor.id, OBJECT, f"{row['TableName']}.{row['FieldName']}", None,
                          _audit_values({"TableName": row["TableName"], "Label": row["Label"], "Formula": row["Formula"]}))
        session.commit()
    auth._db(work)
