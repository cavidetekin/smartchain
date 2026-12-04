"""Karşılaştırma kipi (8.4A, K-225; docs/08 "Karşılaştırma kipi"): iki planın aynı liste tanımından okunması.

A ve B kaynakları liste tanımının kaynak kurucusuyla ayrı kurulur (`SourceContext`; B'nin plan hesabı verilir) ve tek kaynakta birleşir:
- **Anahtarlı liste** (`compare_key`): anahtarda FULL OUTER JOIN; anahtar ve sayısal olmayan alanlar B'den (B'de satır yoksa A'dan).
- **Anahtarsız liste:** UNION ALL; her satır kendi tarafında (`CompareSide`), öteki tarafta karşılığı yokmuş gibi.

Her karşılaştırma alanı F için sanal alanlar: F__a, F__b, F__d (B − A; boş taraf 0), F__p ((B − A) ÷ A; oran, A boş ya da 0 ise boş). Birleşik kaynak
liste tanımının kaynağı olur; sorgu kurucu (`Builder`), filtre, sıralama, koşullu biçim, hesaplanan alan ve Excel onu öteki kaynaklar gibi okur.
Grup düzeyinde (gruplama, toplam, kart, pivot, grafik) her taraf kendi alt alanıyla toplanır; Fark ve Fark % toplamlardan bulunur.
"""
import re
from dataclasses import replace

import sqlalchemy as sa
from sqlalchemy.sql import visitors

from .definition import ListDefinition, column_type, columns
from .request import AggSpec, ChartRequest, CompareSpec, PivotRequest

PARTS = ("a", "b", "d", "p")
PART_LABELS = {"a": "A", "b": "B", "d": "Fark", "p": "Fark %"}   # iç ad; kullanıcıya görünen etiket `part_label` (planların adıyla)
OWN_PLAN, OTHER_PLAN = "Kendi plan", "Karşılaştırılan"          # ad bilinmezken (kolon bilgisi, görünüm doğrulaması) genel adlar
CURRENT_PLAN, PREVIOUS_PLAN = "Güncel plan", "Önceki plan"
GENERIC_NAMES = (OWN_PLAN, OTHER_PLAN)
SIDE = "CompareSide"            # anahtarsız listede satırın tarafı ("A" · "B")
ROW_A, ROW_B, ROW_D = "CompareRowA", "CompareRowB", "CompareRowD"   # tarafta satır var mı (1 / boş); D: B − A (satır sayısı farkı)
SIDE_LABEL = "Taraf"
NOT_COMPARABLE = "Bu liste karşılaştırılamaz"
PREVIOUS_PLAN_ONLY = "Önceki plan yalnız plan listelerinde; bu liste plana bağlı değil"
B_BINDS = "_cmpb"               # B kaynağındaki adlı parametrelerin eki (iki kaynak aynı adı taşır)


def part(field: str, p: str) -> str:
    return f"{field}__{p}"


def split(name: str) -> tuple[str, str] | None:
    """Sanal alanın (alan, parça)sı; sanal değilse None."""
    m = re.fullmatch(r"(.+)__([abdp])", name or "")
    return (m.group(1), m.group(2)) if m else None


def part_label(base: str, p: str, names: tuple[str, ...] = GENERIC_NAMES) -> str:
    """Sanal alanın etiketi (K-225 demo düzeltmesi; ön yüzde aynı kural `table/compareNames.ts`): A ve B planın adıyla "Toplam tedarik (Baz)",
    "Toplam tedarik (Fazla mesaili)"; Fark ve Fark % "Toplam tedarik · Fark", "Toplam tedarik · Fark %"."""
    names = names or GENERIC_NAMES
    if p == "a":
        return f"{base} ({names[0]})"
    if p == "b":
        return f"{base} ({names[1]})"
    return f"{base} · {PART_LABELS[p]}"


def side_names(own: str | None, other: str | None, previous: bool) -> tuple[str, str]:
    """İki planın adı: önceki planla "Güncel plan" · "Önceki plan"; senaryoda iki senaryonun adı (aynı adda ya da bilinmiyorsa genel ad)."""
    if previous:
        return CURRENT_PLAN, PREVIOUS_PLAN
    if not own or not other or own == other:
        return GENERIC_NAMES
    return own, other


def comparable(defn: ListDefinition) -> bool:
    """Plan listeleri ve anahtarlı, kaynağı senaryoya göre kurulan listeler (dönem tablosu)."""
    return defn.source_factory is not None and (defn.plan or bool(defn.compare_key))


def capability(defn: ListDefinition) -> dict | None:
    """Kolonlar cevabındaki `compare`: satır düzeyinde eşleme ve "Önceki plan" (yalnız plan listesi: kaynağı plan koşusundan okunan liste;
    Kapasite yönetiminin dönem tablosu plana bağlı değildir, iki koşuda aynı değeri verir)."""
    return {"rows": bool(defn.compare_key), "previous": defn.plan} if comparable(defn) else None


def measure_fields(defn: ListDefinition) -> tuple[str, ...]:
    """Karşılaştırma alanları: ondalıklı sayı alanları ve varsayılan hesaplaması olan tam sayı alanları (sayılar; dönem takvim günü, öncelik grubu
    gibi nitelikler değil); anahtar alanları hariç."""
    table = defn.sa_table
    out = []
    for f in defn.fields:
        col = table.c.get(f)
        if col is None or f in defn.compare_key or f == SIDE or split(f):
            continue
        kind = column_type(col)
        if kind == "number" or (kind == "integer" and f in defn.aggregates):
            out.append(f)
    return tuple(out)


def problem(defn: ListDefinition, spec: CompareSpec) -> str | None:
    if not comparable(defn):
        return NOT_COMPARABLE
    if spec.kind == "previous" and not defn.plan:
        return PREVIOUS_PLAN_ONLY
    return None


# --- birleşik kaynak --------------------------------------------------------------------------------------------------------------------------
def suffix_binds(source: sa.FromClause, suffix: str) -> sa.FromClause:
    """Kaynağın metin parçalarındaki adlı parametrelere ek: aynı kurucudan çıkan iki kaynak aynı sorguda farklı değerle durabilsin."""
    def visit_textclause(el):
        keys = list(el._bindparams)
        if not keys:
            return
        pattern = re.compile(r"(?<![:\w]):(" + "|".join(map(re.escape, keys)) + r")\b")
        el.text = pattern.sub(lambda m: ":" + m.group(1) + suffix, el.text)
        el._bindparams = {k + suffix: sa.bindparam(k + suffix, bp.value, type_=bp.type) for k, bp in el._bindparams.items()}
    return visitors.cloned_traverse(source, {}, {"textclause": visit_textclause})


def diff_expr(a: sa.ColumnElement, b: sa.ColumnElement, t) -> sa.ColumnElement:
    """Fark (B − A; boş taraf 0, iki taraf boşsa boş)."""
    both_empty = sa.and_(a.is_(None), b.is_(None))
    return sa.cast(sa.case((both_empty, sa.null()), else_=sa.func.coalesce(b, 0) - sa.func.coalesce(a, 0)), t)


def ratio_expr(a: sa.ColumnElement, b: sa.ColumnElement) -> sa.ColumnElement:
    """Fark % ((B − A) ÷ A; A boş ya da 0 ise boş)."""
    d = sa.cast(sa.func.coalesce(b, 0) - a, sa.Float)
    return sa.cast(sa.case((sa.or_(a.is_(None), a == 0), sa.null()), else_=d / sa.cast(a, sa.Float)), sa.Numeric(18, 6))


def source(defn: ListDefinition, a: sa.FromClause, b: sa.FromClause) -> sa.FromClause:
    """A ve B kaynaklarından birleşik kaynak (anahtarlı: FULL OUTER JOIN, anahtarsız: UNION ALL)."""
    a = a.alias("cmp_a")
    b = suffix_binds(b, B_BINDS).alias("cmp_b")
    measures = set(measure_fields(defn))
    names = list(a.c.keys())
    one = sa.literal_column("1", sa.Integer())
    if defn.compare_key:
        has_a, has_b = a.c[defn.compare_key[0]].is_not(None), b.c[defn.compare_key[0]].is_not(None)
        cols = []
        for n in names:
            av, bv = a.c[n], b.c[n]
            if n == "Id":
                cols.append(sa.case((has_b, bv), else_=-av).label("Id"))
            elif n in measures:
                t = av.type
                cols += [sa.case((has_b, bv), else_=av).label(n), av.label(part(n, "a")), bv.label(part(n, "b")),
                         diff_expr(av, bv, t).label(part(n, "d")), ratio_expr(av, bv).label(part(n, "p"))]
            else:
                cols.append(sa.case((has_b, bv), else_=av).label(n))
        cols += [sa.case((has_a, one)).label(ROW_A), sa.case((has_b, one)).label(ROW_B),
                 (sa.case((has_b, one), else_=0) - sa.case((has_a, one), else_=0)).label(ROW_D)]
        on = sa.and_(*[a.c[k] == b.c[k] for k in defn.compare_key])
        return sa.select(*cols).select_from(a.join(b, on, full=True)).subquery("cmp")

    def side(t: sa.FromClause, me: str) -> sa.Select:
        cols = []
        for n in names:
            c = t.c[n]
            if n == "Id":
                cols.append((-c if me == "a" else c).label("Id"))
            elif n in measures:
                empty = sa.cast(sa.null(), c.type)
                cols += [c.label(n), (c if me == "a" else empty).label(part(n, "a")), (empty if me == "a" else c).label(part(n, "b")),
                         sa.cast(-c if me == "a" else c, c.type).label(part(n, "d")),   # karşılığı yok: öteki taraf 0
                         sa.cast(sa.case((sa.or_(c.is_(None), c == 0), sa.null()), else_=-1) if me == "a" else sa.null(), sa.Numeric(18, 6)).label(part(n, "p"))]
            else:
                cols.append(c.label(n))
        cols += [sa.cast(sa.literal("A" if me == "a" else "B"), sa.Unicode(1)).label(SIDE),
                 sa.cast(one if me == "a" else sa.null(), sa.Integer()).label(ROW_A), sa.cast(sa.null() if me == "a" else one, sa.Integer()).label(ROW_B),
                 sa.cast(sa.literal_column("-1") if me == "a" else one, sa.Integer()).label(ROW_D)]
        return sa.select(*cols)
    return sa.union_all(side(a, "a"), side(b, "b")).subquery("cmp")


def definition(defn: ListDefinition, labels: dict[str, str], src: sa.FromClause, names: tuple[str, ...] = GENERIC_NAMES) -> ListDefinition:
    """Birleşik kaynağı okuyan liste tanımı: sanal alanlar kolon olur (etiket `part_label`: "Etiket (Baz)", "Etiket · Fark"; tip, ondalık, birim ve yüzde alanınki; Fark % yüzde,
    1 ondalık); varsayılan hesaplama alanınki (Fark yalnız toplamda; ağırlık kendi tarafının)."""
    base = {c["field"]: c for c in columns(defn, labels)}
    measures = [f for f in measure_fields(defn) if f in base]
    msets = set(measures)
    virtual: list[str] = []
    vlabels: dict[str, str] = {}
    decimals = dict(defn.decimals)
    percent, unit = set(defn.percent), set(defn.unit_decimals)
    aggregates, weights = dict(defn.aggregates), dict(defn.aggregate_weights)
    for f in measures:
        c = base[f]
        for p in PARTS:
            name = part(f, p)
            virtual.append(name)
            vlabels[name] = part_label(c['label'], p, names)
            if p == "p":
                decimals[name] = 1
                percent.add(name)
                continue
            if f in defn.unit_decimals:
                unit.add(name)
            elif f in defn.decimals:
                decimals[name] = defn.decimals[f]
            if f in defn.percent:
                percent.add(name)
            fn = defn.aggregates.get(f)
            if fn is None or (p == "d" and fn != "sum"):
                continue
            aggregates[name] = fn
            w = defn.aggregate_weights.get(f)
            if fn == "wavg" and w:
                weights[name] = part(w, p) if w in msets else w
    side = () if defn.compare_key else (SIDE,)
    return replace(
        defn, source=src,
        fields=(*side, *defn.fields, *virtual),
        labels={**defn.labels, **vlabels, SIDE: SIDE_LABEL, ROW_A: part_label("Satır", "a", names), ROW_B: part_label("Satır", "b", names),
                ROW_D: "Satır · Fark"},
        compare_names=tuple(names or GENERIC_NAMES),
        values={**defn.values, SIDE: ["A", "B"]},   # sözleşme değeri; ön yüz planın adıyla gösterir
        decimals=decimals, percent=frozenset(percent), unit_decimals=frozenset(unit), aggregates=aggregates, aggregate_weights=weights,
        filter_only=(*defn.filter_only, ROW_A, ROW_B, ROW_D),
    )


def static_definition(defn: ListDefinition, labels: dict[str, str]) -> ListDefinition:
    """Kolon bilgisi ve görünüm doğrulaması için: iskelet kaynaklarla (veri okunmaz)."""
    return definition(defn, labels, source(defn, defn.source, defn.source))


def column_infos(cols: list[dict]) -> list[dict]:
    """Kolon listesinde sanal kolonların işareti: `compare: {field, part}`; pivot seçicilerinde sunulmaz."""
    for c in cols:
        found = split(c["field"])
        if found:
            c["compare"] = {"field": found[0], "part": found[1]}
            c["pivot"] = False
        elif c["field"] == SIDE:
            c["compare"] = {"part": "side"}
            c["pivot"] = False
    return cols


# --- grup düzeyi --------------------------------------------------------------------------------------------------------------------------------
def expand_fields(measures: set[str], fields: list[str]) -> list[str]:
    """Satır sorgusu: her karşılaştırma alanının (hesaplanan alanlar dahil) dört sanal alanı da (sırasıyla, alanın hemen arkasında)."""
    out: list[str] = []
    for f in fields:
        out.append(f)
        if f in measures:
            out += [part(f, p) for p in PARTS]
    return list(dict.fromkeys(out))


def side_spec(spec: AggSpec, p: str, measures: set[str]) -> AggSpec:
    if spec.fn == "wavg" and spec.weight in measures:
        return AggSpec(fn="wavg", weight=part(spec.weight, p))
    return spec


def expand_specs(specs: dict[str, AggSpec], measures: set[str]) -> tuple[dict[str, AggSpec], list[str]]:
    """Ara toplam türleri: karşılaştırma alanı F için F__a ve F__b (kendi tarafının ağırlığıyla); dönüşte Fark ve Fark % bulunacak alanlar."""
    out: dict[str, AggSpec] = {}
    derived: list[str] = []
    for f, spec in specs.items():
        if f in measures:
            out[part(f, "a")] = side_spec(spec, "a", measures)
            out[part(f, "b")] = side_spec(spec, "b", measures)
            derived.append(f)
        elif not split(f):
            out[f] = spec
    return out, derived


def diff(a, b) -> tuple[float | None, float | None]:
    """Toplamlardan Fark ve Fark %: boş taraf 0; iki taraf boşsa boş; A boş ya da 0 ise Fark % boş."""
    if a is None and b is None:
        return None, None
    d = (b or 0) - (a or 0)
    return d, (d / a if a else None)


def derive(node: dict, derived: list[str]) -> None:
    """Gruplama ya da toplam düğümü (ve altları): F = F__b; F__d, F__p toplamlardan; birimi karışık taraf Farkı da boşaltır."""
    aggs, mixed, decimals = node["aggregates"], node.get("mixed_units", []), node.get("unit_decimals", {})
    for f in derived:
        a, b = aggs.get(part(f, "a")), aggs.get(part(f, "b"))
        bad = part(f, "a") in mixed or part(f, "b") in mixed
        d, p = (None, None) if bad else diff(a, b)
        aggs[f], aggs[part(f, "d")], aggs[part(f, "p")] = b, d, p
        if bad:
            mixed += [x for x in (f, part(f, "d")) if x not in mixed]
        dec = decimals.get(part(f, "b"), decimals.get(part(f, "a")))
        if dec is not None:
            decimals[f] = decimals[part(f, "d")] = dec
    for child in node.get("children", []):
        derive(child, derived)


def measure_sides(cards: dict[str, tuple[str, AggSpec]], measures: set[str]) -> dict[str, tuple[str, AggSpec]]:
    """Özet kart ölçüleri: kimlik__a ve kimlik__b; karşılaştırma alanı kendi tarafının alt alanıyla, başka alanda Say tarafın satır sayısıyla."""
    out: dict[str, tuple[str, AggSpec]] = {}
    for mid, (f, spec) in cards.items():
        for p, row in (("a", ROW_A), ("b", ROW_B)):
            if f in measures:
                out[part(mid, p)] = (part(f, p), side_spec(spec, p, measures))
            elif spec.fn == "count":
                out[part(mid, p)] = (row, AggSpec(fn="count"))
            else:
                out[part(mid, p)] = (f, spec)
    return out


# --- pivot ----------------------------------------------------------------------------------------------------------------------------------
def pivot_request(req: PivotRequest, measures: set[str]) -> tuple[PivotRequest, dict[str, dict]]:
    """Her değer v dört değere açılır: v__a, v__b (kendi tarafı; Say tarafın satırları), v__d (toplamda Fark alanının toplamı, öteki yöntemlerde
    B − A), v__p (Fark ÷ A, yüzde). Sıralama, satır başlığı kuralı ve değerin kuralları B'ye bakar. Dönüş: açılmış istek ve kimlik → {value, part}."""
    out, meta, expanded = [], {}, set()
    by_id = {v.id: v for v in req.values}

    def add(v, p, original):
        out.append(v)
        meta[v.id] = {"value": original, "part": p}

    for v in req.values:
        if v.kind == "field" and v.fn == "distinct":
            out.append(v)
            continue
        if v.kind == "calc":
            if not all(x in expanded for x in (v.a, v.b)):
                out.append(v)
                continue
            sides = {p: v.model_copy(update={"id": part(v.id, p), "a": part(v.a, p), "b": part(v.b, p), "rules": [], "rules_on_totals": False})
                     for p in ("a", "b")}
            d = v.model_copy(update={"id": part(v.id, "d"), "op": "sub", "a": part(v.id, "b"), "b": part(v.id, "a"), "rules": []})
        else:
            if v.fn == "count":
                sides = {p: v.model_copy(update={"id": part(v.id, p), "fn": "sum", "field": row, "rules": [], "rules_on_totals": False})
                         for p, row in (("a", ROW_A), ("b", ROW_B))}
                d = v.model_copy(update={"id": part(v.id, "d"), "fn": "sum", "field": ROW_D, "rules": []})
            elif v.field in measures:
                sides = {p: v.model_copy(update={"id": part(v.id, p), "field": part(v.field, p), "weight": part(v.weight, p) if v.weight in measures else v.weight,
                                                 "rules": [], "rules_on_totals": False}) for p in ("a", "b")}
                d = (v.model_copy(update={"id": part(v.id, "d"), "field": part(v.field, "d"), "rules": []}) if v.fn == "sum"
                     else v.model_copy(update={"id": part(v.id, "d"), "kind": "calc", "field": None, "op": "sub", "a": part(v.id, "b"), "b": part(v.id, "a"),
                                               "percent": False, "rules": []}))
            else:
                out.append(v)
                continue
        sides["b"] = sides["b"].model_copy(update={"rules": v.rules, "rules_on_totals": v.rules_on_totals})
        add(sides["a"], "a", v.id)
        add(sides["b"], "b", v.id)
        add(d, "d", v.id)
        add(v.model_copy(update={"id": part(v.id, "p"), "kind": "calc", "field": None, "op": "div", "a": part(v.id, "d"), "b": part(v.id, "a"),
                                 "percent": True, "rules": []}), "p", v.id)
        expanded.add(v.id)
    moved = lambda vid: part(vid, "b") if vid in expanded else vid  # noqa: E731
    sort = req.sort.model_copy(update={"by": moved(req.sort.by)}) if req.sort.by in by_id else req.sort
    rules = [r.model_copy(update={"value": moved(r.value)}) if r.on == "value" else r for r in getattr(req, "header_rules", [])]
    return req.model_copy(update={"values": out, "sort": sort, "header_rules": rules}), meta


# --- grafik ---------------------------------------------------------------------------------------------------------------------------------
def chart_request(req: ChartRequest, measures: set[str]) -> tuple[ChartRequest, dict[str, dict]]:
    """Her seri s iki seriye açılır: s__b, s__a (B önce: kategori sırası ve "en büyük N" B'ye göre). Say tarafın satır sayısı; Benzersiz say açılmaz."""
    out, meta = [], {}
    for s in req.series:
        if s.fn == "distinct" or (s.fn != "count" and s.field not in measures):
            out.append(s)
            continue
        for p, row in (("b", ROW_B), ("a", ROW_A)):
            field, fn = (row, "sum") if s.fn == "count" else (part(s.field, p), s.fn)
            out.append(s.model_copy(update={"id": part(s.id, p), "field": field, "fn": fn}))
            meta[part(s.id, p)] = {"series": s.id, "part": p}
    return req.model_copy(update={"series": out}), meta
