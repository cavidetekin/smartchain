"""İlişkili alanlar (K-182): satırın bağlı olduğu tek kaydın alanları listeye kolon olarak eklenir; veri kopyalanmaz, sorguda birleştirilir.

İlişkilerin tek kaynağı `REFS`: ilişki alanı (`…Id`) → hedef tablo. Liste tanımındaki kod kolonları (`MaterialCode`, `ResourceGroupCode`…) da
buradan üretilir (`master_data._build`). Yalnız tek karşılıklı ilişkiler vardır: hedefin Id'si güncel satırda tekildir (K-63). Zincir en çok
iki seviyedir. Alan adı yol + alandır: `ResourceGroupId/IsCritical`, `WorkOrderId/MaterialId/Name`.

Dışarıda (docs/00 K-182): çok karşılıklı ilişkiler; Lokasyon ikinci seviyede; Birim; Çalışma takvimi (listesi yok).
"""
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cache

import sqlalchemy as sa

from db.models import metadata

from .definition import ListDefinition, columns

SEP = "/"
LABEL_SEP = " · "
MAX_FIELDS = 20   # bir istekte ilişkili alan
MAX_JOINS = 8     # bir istekte birleştirme (ilişki yolu)
MAX_DEPTH = 2
UNIT_PREFIX = "_unit" + SEP  # ilişkili miktar alanının birimi: "_unit/<yol>" (yalnız ondalık için; alan değildir)
RELATED_SOURCE = "rel"


def _code(a: sa.FromClause) -> sa.ColumnElement:
    return a.c.Code


# İlişki alanı → (hedef tablo, koda dönen kolonun adı, hedefte gösterilecek değer, o değerin hedefteki alanı)
REFS: dict[str, tuple[str, str, Callable, str | None]] = {
    "LocationId": ("Location", "LocationCode", _code, "Code"), "MaterialId": ("Material", "MaterialCode", _code, "Code"),
    "ComponentMaterialId": ("Material", "ComponentMaterialCode", _code, "Code"),
    "ReferenceMaterialId": ("Material", "ReferenceMaterialCode", _code, "Code"),
    "ReferenceProductionVersionId": ("ProductionVersion", "ReferenceProductionVersionCode", _code, "Code"),
    "ProductionVersionId": ("ProductionVersion", "ProductionVersionCode", _code, "Code"),
    "ResourceId": ("Resource", "ResourceCode", _code, "Code"), "ResourceGroupId": ("ResourceGroup", "ResourceGroupCode", _code, "Code"),
    "SupplierId": ("Supplier", "SupplierCode", _code, "Code"), "SubcontractorId": ("Supplier", "SubcontractorCode", _code, "Code"),
    "CustomerId": ("Customer", "CustomerCode", _code, "Code"), "ProjectId": ("Project", "ProjectCode", _code, "Code"),
    "LendingProjectId": ("Project", "LendingProjectCode", _code, "Code"), "BorrowingProjectId": ("Project", "BorrowingProjectCode", _code, "Code"),
    "WorkOrderId": ("WorkOrder", "WorkOrderCode", lambda a: a.c.WorkOrderNo, "WorkOrderNo"),
    "ParentWorkOrderId": ("WorkOrder", "ParentWorkOrderCode", lambda a: a.c.WorkOrderNo, "WorkOrderNo"),
    "SalesOrderLineId": ("SalesOrderLine", "SalesOrderLineCode",  # "sipariş no / satır no" (K-169); tek alan değil
                         lambda a: sa.case((a.c.Id.is_(None), None), else_=sa.func.concat(a.c.OrderNo, " / ", sa.cast(a.c.LineNo, sa.Unicode(10)))), None),
}
SECOND_LEVEL_SKIP = frozenset({"LocationId"})  # Lokasyon her tabloda birinci seviyede var


class RelatedLimitError(ValueError):
    """İlişkili alan ya da birleştirme sınırı aşıldı (422)."""


@dataclass(frozen=True)
class Relation:
    column: str   # ilişki alanı (satırdaki …Id)
    target: str   # hedef tablo (core)
    label: str    # ilişkinin adı: ilişki alanının etiketi


@dataclass(frozen=True)
class Resolved:
    name: str                  # tam alan adı (yol + alan)
    path: tuple[str, ...]      # ilişki alanları
    field: str                 # hedefteki alan
    column: dict               # kolon bilgisi (columns biçimi)
    unit: bool                 # ondalık hedef kaydın biriminden


Labels = Callable[[str], dict[str, str]]
NO_LABELS: Labels = lambda _table: {}  # noqa: E731


def is_related(name: str) -> bool:
    return isinstance(name, str) and SEP in name and not name.startswith(UNIT_PREFIX)


def scan(value) -> list[str]:
    """Bir istek gövdesindeki ilişkili alan adayları: `/` içeren bütün metinler ve anahtarlar (sırayla, tekrarsız). Geçersizler çözülürken
    elenir; filtre değeri olarak yazılmış bir metin yalnız geçerli bir alan adıysa (pratikte olmaz) fazladan birleştirme ekler."""
    found: dict[str, None] = {}

    def walk(v):
        if isinstance(v, str):
            if is_related(v):
                found.setdefault(v)
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(k)
                walk(x)
        elif isinstance(v, (list, tuple, set, frozenset)):
            for x in v:
                walk(x)
    walk(value)
    return list(found)


def _definition(table: str) -> ListDefinition | None:
    """Hedef tablonun kendi listesi (alanları, etiketleri, ondalıkları oradan)."""
    from .master_data import BY_TABLE  # döngüsel içe aktarma: liste tanımları bu modülü kullanır
    return BY_TABLE.get(table)


def core(table: str) -> sa.Table:
    return metadata.tables[f"core.{table}"]


# Çekirdek tablosu olmayan listelerin ilişkileri (K-184; dönem tablosu): liste adı → ((ilişki alanı, etiket), …). Satır ana kaydın kimliğini taşır.
LINKS: dict[str, tuple[tuple[str, str], ...]] = {}


def register_links(name: str, links: tuple[tuple[str, str], ...]) -> str:
    """Listenin `related_table` değeri olarak kullanılacak ad; ilişkiler `REFS`'teki hedeflere bağlanır."""
    LINKS[name] = links
    return name


def relations_of(table: str, labels: Labels = NO_LABELS, level: int = 1) -> list[Relation]:
    """Tablonun tek karşılıklı ilişkileri (ilişki alanı sırasıyla). Hedefinin listesi olmayan (takvim) ve ikinci seviyede Lokasyon yoktur."""
    if table in LINKS:
        return [Relation(column, REFS[column][0], label) for column, label in LINKS[table] if _definition(REFS[column][0]) is not None]
    if f"core.{table}" not in metadata.tables:
        return []
    own = labels(table)
    out = []
    for c in core(table).c:
        if c.name not in REFS or (level > 1 and c.name in SECOND_LEVEL_SKIP):
            continue
        target = REFS[c.name][0]
        if _definition(target) is None:
            continue
        out.append(Relation(c.name, target, own.get(c.name) or (c.info or {}).get("label") or c.name))
    return out


def _fields(relation: Relation, labels: Labels, level: int, base: ListDefinition | None = None) -> dict[str, dict]:
    """İlişkinin sunduğu alanlar: hedef listenin alanlarından hedef tablonun kendi kolonu olanlar ("Manuel değer", ilişki kodları ve sistem alanları hariç);
    birinci seviyede tabloda zaten kolon olan kod da hariç. base: ilişkinin çıktığı liste; kod kolonu o listede yoksa (ör. kapasite giriş tabloları:
    satır lokasyonun kimliğini taşır, kodunu taşımaz; K-189) kod da sunulur."""
    defn = _definition(relation.target)
    table = core(relation.target)
    has_code = base is None or REFS[relation.column][1] in (*base.fields, *base.key_fields)
    shown = REFS[relation.column][3] if level == 1 and has_code else None
    out = {}
    for c in columns(defn, labels(relation.target)):
        if c["field"] not in table.c or c["field"] == shown:
            continue
        if (table.c[c["field"]].info or {}).get("source") == "Sistem":  # sistem alanı (son değişiklik zamanı) ilişkili alan olmaz (K-182)
            continue
        out[c["field"]] = c
    return out


def _walk(defn: ListDefinition, path: tuple[str, ...], labels: Labels) -> list[Relation] | None:
    """Yolun ilişkileri; yol tanımsızsa None."""
    if not defn.related_table or not 1 <= len(path) <= MAX_DEPTH:
        return None
    table, out = defn.related_table, []
    for level, column in enumerate(path, 1):
        rel = next((r for r in relations_of(table, labels, level) if r.column == column), None)
        if rel is None:
            return None
        out.append(rel)
        table = rel.target
    return out


def _column(rels: list[Relation], name: str, base: dict) -> dict:
    """label: tam yol (panel, Excel, ipucu). short_label: iki seviyede yalnız son ilişki ve alan (tablo başlığı; K-182 demo kararı)."""
    out = {**base, "field": name, "label": LABEL_SEP.join([*(r.label for r in rels), base["label"]]), "default_visible": False,
           "manual": False, "related": True}
    if len(rels) > 1:
        out["short_label"] = LABEL_SEP.join([rels[-1].label, base["label"]])
    return out


def resolve(defn: ListDefinition, name: str, labels: Labels = NO_LABELS) -> Resolved | None:
    """Alan adını çözer; tanımsız yol ya da alan None."""
    if not is_related(name):
        return None
    *path, field = name.split(SEP)
    rels = _walk(defn, tuple(path), labels)
    if rels is None:
        return None
    base = _fields(rels[-1], labels, len(rels), defn).get(field)
    if base is None:
        return None
    return Resolved(name, tuple(path), field, _column(rels, name, base), bool(base["decimals_from_unit"]))


def headings(defn: ListDefinition, labels: Labels = NO_LABELS) -> list[dict]:
    """Birinci seviye başlıklar (kolonlar cevabındaki `relations`)."""
    if not defn.related_table:
        return []
    return [{"path": r.column, "label": r.label} for r in relations_of(defn.related_table, labels)]


def catalog(defn: ListDefinition, path: str, labels: Labels = NO_LABELS) -> dict | None:
    """Bir ilişkinin alanları ve alt ilişkileri; yol tanımsızsa None."""
    parts = tuple(path.split(SEP)) if path else ()
    rels = _walk(defn, parts, labels)
    if rels is None:
        return None
    fields = [_column(rels, SEP.join([*parts, f]), c) for f, c in _fields(rels[-1], labels, len(rels), defn).items()]
    below = [] if len(rels) >= MAX_DEPTH else [
        {"path": SEP.join([*parts, r.column]), "label": LABEL_SEP.join([*(x.label for x in rels), r.label])}
        for r in relations_of(rels[-1].target, labels, len(rels) + 1)]
    return {"path": path, "label": LABEL_SEP.join(r.label for r in rels), "fields": fields, "relations": below}


def _valid(t: sa.FromClause, version: int | None) -> sa.ColumnElement:
    """Hedef satır listenin okuduğu veri versiyonunda geçerli (versiyonsuz hedefte koşul yok)."""
    if "VersionTo" not in t.c:
        return sa.true()
    if version is None:
        return t.c.VersionTo.is_(None)
    return sa.and_(t.c.VersionFrom <= version, sa.or_(t.c.VersionTo.is_(None), t.c.VersionTo >= version))


valid_row = _valid   # dışarıdan kullanım (ortak filtrenin başlangıç tablosu, K-224)


def _unit(target: str, alias: sa.FromClause, version: int | None) -> sa.ColumnElement:
    """Hedef kaydın birimi (hedef listenin "ondalık birimden" kuralıyla aynı kaynak): kendi kolonu, ilişkisindeki birim ya da alt sorgu."""
    from .master_data import SPEC_BY_TABLE
    spec = SPEC_BY_TABLE.get(target)
    if spec is None:  # Malzeme: temel birim
        return alias.c[_definition(target).unit_field]
    if spec.unit_query:
        return spec.unit_query(alias)
    own = alias.c[spec.unit] if spec.unit else None
    if not spec.unit_ref:
        return own
    ref, unit_col = spec.unit_ref
    other = core(REFS[ref][0]).alias(f"u_{alias.name}")
    related = sa.select(other.c[unit_col]).where(other.c.Id == alias.c[ref], _valid(other, version)).correlate(alias).scalar_subquery()
    return related if own is None else sa.func.coalesce(own, related)


def _paths(found: list[Resolved]) -> list[tuple[str, ...]]:
    return sorted({r.path[:i] for r in found for i in range(1, len(r.path) + 1)}, key=lambda p: (len(p), p))


def _limit_problem(found: list[Resolved], paths: list[tuple[str, ...]]) -> str | None:
    if len(found) > MAX_FIELDS:
        return f"En çok {MAX_FIELDS} ilişkili alan seçilebilir"
    if len(paths) > MAX_JOINS:
        return f"En çok {MAX_JOINS} ilişki birleştirilebilir"
    return None


def limit_problem(defn: ListDefinition, names: Iterable[str], labels: Labels = NO_LABELS) -> str | None:
    """Bir görünümün ilişkili alanları sınırı aşıyor mu (kaydederken doğrulama)."""
    found = [r for r in (resolve(defn, n, labels) for n in dict.fromkeys(names)) if r is not None]
    return _limit_problem(found, _paths(found))


def wrap(defn: ListDefinition, table: sa.FromClause, version: int | None, names: Iterable[str],
         labels: Labels = NO_LABELS, limit: bool = True) -> tuple[sa.FromClause, dict[str, dict], dict[str, str]]:
    """Listenin kaynağını istenen ilişkili alanlarla genişletir: (kaynak, ilişkili kolon bilgileri, alan → birim kolonu).

    Yalnız adı geçen ilişkiler birleştirilir (LEFT JOIN; hedefin Id'si geçerli satırda tekil olduğundan satır sayısı değişmez). Tanımsız adlar
    atlanır (sorgu kurucu "Bilinmeyen alan" der). Sınır aşılırsa RelatedLimitError."""
    found = [r for r in (resolve(defn, n, labels) for n in dict.fromkeys(names)) if r is not None]
    if not found:
        return table, {}, {}
    paths = _paths(found)
    if limit:
        problem = _limit_problem(found, paths)
        if problem:
            raise RelatedLimitError(problem)
    aliases: dict[tuple[str, ...], sa.FromClause] = {}
    targets: dict[tuple[str, ...], str] = {}
    joined = table
    for i, path in enumerate(paths):
        parent = aliases[path[:-1]] if len(path) > 1 else table
        target = REFS[path[-1]][0]
        a = core(target).alias(f"rf{i}")
        aliases[path], targets[path] = a, target
        joined = joined.outerjoin(a, sa.and_(a.c.Id == parent.c[path[-1]], _valid(a, version)))
    cols, info, units = list(table.c), {}, {}
    for r in found:
        cols.append(aliases[r.path].c[r.field].label(r.name))
        info[r.name] = r.column
        if r.unit:
            units[r.name] = UNIT_PREFIX + SEP.join(r.path)
    for path in sorted({r.path for r in found if r.unit}):
        cols.append(_unit(targets[path], aliases[path], version).label(UNIT_PREFIX + SEP.join(path)))
    return sa.select(*cols).select_from(joined).subquery(RELATED_SOURCE), info, units


# --- Detay sekmesinin yolları (K-223; docs/08 "Sekme yönetimi") --------------------------------------------------------------------------
# Üst kayıttan hedef tabloya en çok 3 adım: `ref` satırın ilişki alanının hedefi, `child` hedef tablonun ilişki alanı bu tabloyu gösterir (ters
# dizin). Düğümler veri sözlüğü tablolarıdır ("şema.Tablo"). İlişkiler `REFS` (ana tablolara) ve plan tablolarında `PLAN_REFS` (plan tablolarının
# birbirine ve ana tablolara bağları; 8.4A demo düzeltmesi). Ara adımlar `core` ve `planning` tablolarından geçer; plan tablosu ara adımda
# isteğin senaryosunun en son biten planıyla süzülür (`via_clause`'un `plan_run`'ı). Önbellek ve parametre tabloları yalnız başta ya da sonda
# olur. Lokasyon ilişkisi kullanılmaz (tek lokasyon, her tabloda var).
PATH_MAX_STEPS = 3
PATH_MAX_RESULTS = 50
PATH_SKIP = frozenset({"Location"})
PATH_THROUGH = ("core.", "planning.")   # ara adım olabilen şemalar
# Plan tablolarındaki ilişki alanları (REFS'te olmayanlar): alan → hedef tablo. Yalnız `planning` şemasındaki tablolarda geçerlidir.
PLAN_REFS: dict[str, str] = {
    "PlannedSupplyId": "planning.PlannedSupply", "PlannedDemandId": "planning.PlannedDemand", "DemandFulfillmentId": "planning.DemandFulfillment",
    "SupplyTransactionId": "planning.MaterialTransaction", "DemandTransactionId": "planning.MaterialTransaction",
    "ConsumingMaterialId": "core.Material", "RootCustomerId": "core.Customer", "RootProjectId": "core.Project",
    "ForecastId": "core.Forecast", "StockId": "core.Stock", "PurchaseOrderLineId": "core.PurchaseOrderLine",
}


@dataclass(frozen=True)
class PathStep:
    origin: str   # adımın başladığı tablo ("şema.Tablo")
    column: str   # ilişki alanı: ref'te başlangıç tablosunda, child'da hedef tabloda
    dir: str      # "ref" | "child"
    to: str       # adımın vardığı tablo


@cache
def dictionary_tables() -> dict[str, sa.Table]:
    """Veri sözlüğü tabloları (sözlük sınıfı olanlar): ad → tablo."""
    return {f"{t.schema}.{t.name}": t for t in metadata.tables.values() if (t.info or {}).get("field_class")}


def ref_target(table: str, column: str) -> str | None:
    """İlişki alanının hedef tablosu ("şema.Tablo") yol için; Lokasyon, sözlükte olmayan hedef ve ilişki olmayan alan None."""
    if column in REFS:
        target = None if REFS[column][0] in PATH_SKIP else f"core.{REFS[column][0]}"
    elif table.startswith("planning.") and column in PLAN_REFS:
        target = PLAN_REFS[column]
    else:
        return None
    return target if target in dictionary_tables() else None


_CHILDREN: dict[str, list[tuple[str, str]]] | None = None


def children_of(table: str) -> list[tuple[str, str]]:
    """Ters ilişki dizini: tabloya ilişki alanıyla bağlı sözlük tabloları → [(tablo, ilişki alanı)]."""
    global _CHILDREN
    if _CHILDREN is None:
        index: dict[str, list[tuple[str, str]]] = {}
        for name, t in sorted(dictionary_tables().items()):
            for c in t.c:
                target = ref_target(name, c.name)
                if target is not None:
                    index.setdefault(target, []).append((name, c.name))
        _CHILDREN = index
    return _CHILDREN.get(table, [])


@cache
def steps_from(table: str) -> tuple[PathStep, ...]:
    """Bir tablodan çıkan adımlar: önce bağlı olduğu tablolar (ilişki alanı sırasıyla), sonra alt kayıtlar."""
    t = dictionary_tables().get(table)
    if t is None:
        return ()
    out = [PathStep(table, c.name, "ref", target) for c in t.c if (target := ref_target(table, c.name)) is not None]
    out += [PathStep(table, column, "child", child) for child, column in children_of(table)]
    return tuple(out)


def can_pass(table: str) -> bool:
    """Tablo yolda ara adım olabilir mi (ana veri, işlem verisi ve plan tabloları)."""
    return table.startswith(PATH_THROUGH)


def find_paths(origin: str, target: str, max_steps: int = PATH_MAX_STEPS) -> list[tuple[PathStep, ...]]:
    """Başlangıçtan hedefe basit yollar (bir tablo bir kez), kısa yol önce; boş yol: kaydın kendisi (aynı tablo)."""
    found: list[tuple[PathStep, ...]] = [()] if origin == target else []

    def walk(at: str, path: tuple[PathStep, ...], seen: frozenset[str]):
        if len(path) >= max_steps:
            return
        for step in steps_from(at):
            if step.to in seen:
                continue
            nxt = (*path, step)
            if step.to == target:
                found.append(nxt)
            elif can_pass(step.to) and len(nxt) < max_steps:
                walk(step.to, nxt, seen | {step.to})
    walk(origin, (), frozenset({origin}))
    found.sort(key=len)
    return found


def valid_step(step: PathStep) -> bool:
    """Adım sözlük ilişkilerinden biri mi."""
    return step in steps_from(step.origin)


def via_clause(origin: str, steps: list[PathStep], ids: "list | sa.Select", target: sa.FromClause, version: int | None,
               plan_run: "Callable[[], int | None] | None" = None) -> sa.ColumnElement:
    """Hedef listenin satırı seçili üst kayıtlardan birine yolla bağlı mı: adımlar iç içe IN alt sorgusu. Ara tablolar listenin veri versiyonunda
    geçerli satırla; ara plan tablosu `plan_run`'ın verdiği plan hesabının satırlarıyla (biten plan yoksa satır yok). Son adım hedefin kendi
    kolonunda (child: ilişki alanı, ref: Id); hedef plan tablosunu listenin kaynağı plana göre süzer."""
    from .query import in_values
    current: object = ids if isinstance(ids, sa.Select) else list(ids)   # bir önceki tablonun kimlikleri: değer listesi ya da alt sorgu
    run: list[int | None] = []

    def within(col: sa.ColumnElement, ids_or_query) -> sa.ColumnElement:
        return in_values(col, ids_or_query) if isinstance(ids_or_query, list) else col.in_(ids_or_query)

    def of_plan(t: sa.FromClause) -> sa.ColumnElement:
        """Plan tablosunda isteğin planının satırları (plan hesabı bir kez sorulur)."""
        if "PlanRunId" not in t.c:
            return sa.true()
        if not run:
            run.append(plan_run() if plan_run is not None else None)
        return t.c.PlanRunId == run[0] if run[0] is not None else sa.false()

    at = origin
    if not steps:
        return within(target.c.Id, current)
    for i, step in enumerate(steps):
        last = i == len(steps) - 1
        if step.dir == "ref":
            src = metadata.tables[at].alias(f"vp{i}")
            query = sa.select(src.c[step.column]).where(within(src.c.Id, current), _valid(src, version), src.c[step.column].is_not(None),
                                                        of_plan(src) if i > 0 else sa.true())
            if last:
                return target.c.Id.in_(query)
            current = query
        else:
            if last:
                return within(target.c[step.column], current)
            child = metadata.tables[step.to].alias(f"vp{i}")
            current = sa.select(child.c.Id).where(within(child.c[step.column], current), _valid(child, version), of_plan(child))
        at = step.to
    raise AssertionError("unreachable")
