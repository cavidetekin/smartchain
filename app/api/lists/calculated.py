"""Hesaplanan alanın listedeki yeri (K-221; docs/08 "Hesaplanan alan").

Alan bir sözlük tablosuna ya da bir liste adına bağlıdır (`adm.CalculatedField.TableName`); formüldeki bütün alanları taşıyan her listede kolondur.
İstekte geçen hesaplanan alanlar sorgu kurucunun kaynağına satır düzeyinde ifade olarak eklenir (`wrap`): kaynak, ilişkili alanlar birleştirildikten
sonra bir alt sorguyla genişletilir; filtre, sıralama, gruplama, toplam, pivot, grafik, Gantt, koşullu biçim ve Excel öteki kolonlar gibi çalışır.
Başka bir hesaplanan alanı kullanan formülde o alanın ifadesi yerine konur (döngü kaydederken engellenir).
"""
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

import sqlalchemy as sa

from app.calc.formula import BOOL, DATE, NUMBER, TEXT, Compiler, Formula, FormulaError, Ref, analyze, fields, fold, parse

from . import compare as cmp, relations
from .definition import ListDefinition


PREFIX = "Calculated_"   # alan adı Calculated_01, Calculated_02 … (kimlikten, en az iki hane; K-221 demo düzeltmesi)
SOURCE = "calc"
# Ara toplam yöntemi (adm.CalculatedField.DefaultAggregate) → liste sözleşmesinin ara toplamı (request.AGG_FNS)
AGGREGATES = {"Toplam": "sum", "Ortalama": "avg", "Ağırlıklı ortalama": "wavg", "En küçük": "min", "En büyük": "max", "Say": "count", "Yok": "none"}
COLUMN_TYPES = {NUMBER: "number", DATE: "date", TEXT: "text", BOOL: "bool"}
FILTER_TYPES = {NUMBER: "number", DATE: "date", TEXT: "text", BOOL: "list"}
DEFAULT_DECIMALS = 2


@dataclass(frozen=True)
class CalcSpec:
    id: int
    table: str                 # TableName: sözlük tablosu ya da liste adı
    field: str                 # Calculated_<nn>
    label: str                 # görünen etiket: sözlüğün Label'ı, yoksa alanın etiketi
    formula: str               # kanonik (alan adlarıyla)
    kind: str                  # number · date · text · bool
    decimals: int | None = None
    percent: bool = False
    aggregate: str | None = None   # AGG_FNS kodu
    weight: str | None = None
    description: str | None = None


def is_calculated(name) -> bool:
    return isinstance(name, str) and name.startswith(PREFIX)


def kind_of_column(column: Mapping) -> str:
    return {"integer": NUMBER, "number": NUMBER, "date": DATE, "datetime": DATE, "bool": BOOL}.get(column["type"], TEXT)


def column_info(spec: CalcSpec, formula: str | None = None) -> dict:
    """Kolon bilgisi (definition.columns biçimi); formula: güncel etiketlerle gösterim."""
    number = spec.kind == NUMBER
    aggregate = spec.aggregate if number and spec.aggregate not in (None, "none") else None
    return {
        "field": spec.field, "label": spec.label, "type": COLUMN_TYPES[spec.kind], "filter": FILTER_TYPES[spec.kind],
        "values": [True, False] if spec.kind == BOOL else None, "values_from_server": False,
        "decimals": (DEFAULT_DECIMALS if spec.decimals is None else spec.decimals) if number else None,
        "decimals_from_unit": False, "percent": bool(spec.percent) and number,
        "aggregate": aggregate, "aggregate_weight": spec.weight if aggregate == "wavg" else None, "order_by": None,
        "default_visible": False, "note": spec.description or None, "manual": False, "pivot": True,
        "calculated": True, "formula": formula if formula is not None else spec.formula,
    }


def raw_refs(spec: CalcSpec) -> list[str]:
    """Kanonik formüldeki alan adları (yazıldığı sırayla, tekrarsız); formül bozuksa boş."""
    try:
        return list(dict.fromkeys(f.raw for f in fields(parse(spec.formula))))
    except FormulaError:
        return []


def closure(calcs: Mapping[str, CalcSpec], names: Iterable[str]) -> list[str]:
    """Adı geçen hesaplanan alanlar ve kullandıkları öteki hesaplanan alanlar."""
    out: dict[str, None] = {}
    todo = [n for n in names if n in calcs]
    while todo:
        name = todo.pop()
        if name in out:
            continue
        out[name] = None
        todo += [r for r in raw_refs(calcs[name]) if r in calcs and r not in out]
    return list(out)


def mentioned(value, calcs: Mapping[str, CalcSpec]) -> list[str]:
    """İstek gövdesinde adı geçen hesaplanan alanlar (anahtarlar ve metinler; relations.scan gibi)."""
    found: dict[str, None] = {}

    def walk(v):
        if isinstance(v, str):
            if v in calcs:
                found.setdefault(v)
            elif (side := cmp.split(v)) and side[0] in calcs:   # karşılaştırma kipinin sanal alanı (Calculated_03__b; K-225)
                found.setdefault(side[0])
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(k)
                walk(x)
        elif isinstance(v, (list, tuple, set, frozenset)):
            for x in v:
                walk(x)
    walk(value)
    return list(found)


def related_names(calcs: Mapping[str, CalcSpec], names: Iterable[str]) -> list[str]:
    """Bu hesaplanan alanların (ve kullandıklarının) formüllerindeki ilişkili alanlar: kaynağa birleştirilmeleri gerekir."""
    return list(dict.fromkeys(r for n in closure(calcs, names) for r in raw_refs(calcs[n]) if relations.is_related(r)))


def canonical_lookup(columns: Mapping[str, Mapping], calcs: Mapping[str, CalcSpec],
                     related: Callable[[str], Mapping | None] | None = None) -> Callable[[str], Ref | None]:
    """Kanonik adla çözüm (kayıtlı formül): listenin kolonu, ilişkili alan (yol) ya da hesaplanan alan."""
    def lookup(raw: str) -> Ref | None:
        if raw in calcs:
            s = calcs[raw]
            return Ref(raw, s.kind, s.label, calc=True)
        col = columns.get(raw)
        if col is None and related is not None and relations.is_related(raw):
            col = related(raw)
        if col is None:
            return None
        return Ref(raw, kind_of_column(col), col.get("label") or raw)
    return lookup


def available(calcs: Mapping[str, CalcSpec], columns: Mapping[str, Mapping],
              related: Callable[[str], Mapping | None] | None = None) -> dict[str, Formula]:
    """Bu listede kullanılabilen hesaplanan alanlar ve çözülmüş formülleri: formüldeki bütün alanlar listede (ya da ilişkide) var,
    kullandığı hesaplanan alanlar da kullanılabilir. Döngülü ya da bozuk formül dışarıda kalır."""
    done: dict[str, Formula | None] = {}

    def visit(name: str, stack: frozenset) -> Formula | None:
        if name in done:
            return done[name]
        if name in stack:
            return None
        base = canonical_lookup(columns, {}, related)

        def lookup(raw: str) -> Ref | None:
            if raw in calcs:
                return Ref(raw, calcs[raw].kind, calcs[raw].label, calc=True) if visit(raw, stack | {name}) is not None else None
            return base(raw)
        try:
            found = analyze(calcs[name].formula, lookup)
        except FormulaError:
            found = None
        done[name] = found
        return found
    for n in calcs:
        visit(n, frozenset())
    return {n: f for n, f in done.items() if f is not None}


def compare_infos(info: dict, measures: set[str], names: tuple[str, ...] = cmp.GENERIC_NAMES) -> dict[str, dict]:
    """Karşılaştırma kipinde sayı hesaplanan alanın sanal kolonları (K-225; compare.definition kuralı): "Etiket (Baz)", "Etiket · Fark" …; Fark % yüzde, 1 ondalık;
    ara toplam A ve B'de alanınki (ağırlık karşılaştırma alanıysa kendi tarafının), Fark'ta yalnız toplam."""
    out = {}
    fn, weight = info["aggregate"], info["aggregate_weight"]
    for p in cmp.PARTS:
        name = cmp.part(info["field"], p)
        c = {**info, "field": name, "label": cmp.part_label(info['label'], p, names), "default_visible": False, "pivot": False,
             "compare": {"field": info["field"], "part": p}}
        if p == "p":
            c |= {"decimals": 1, "percent": True, "aggregate": None, "aggregate_weight": None}
        elif fn is None or (p == "d" and fn != "sum"):
            c |= {"aggregate": None, "aggregate_weight": None}
        else:
            c["aggregate_weight"] = (cmp.part(weight, p) if weight in measures else weight) if fn == "wavg" and weight else None
        out[name] = c
    return out


def wrap(table: sa.FromClause, calcs: Mapping[str, CalcSpec], wanted: Iterable[str] | None, columns: Mapping[str, Mapping],
         measures: set[str] | None = None,
         plan_names: tuple[str, ...] = cmp.GENERIC_NAMES) -> tuple[sa.FromClause, dict[str, dict]]:
    """Kaynağı istenen hesaplanan alanlarla genişletir: (kaynak, kolon bilgileri). wanted None: kullanılabilen hepsi (doğrulama kurucuları).
    Bu listede çözülemeyen alan eklenmez (sorgu kurucu "Bilinmeyen alan" der).
    measures: karşılaştırma kipinin birleşik kaynağındaki karşılaştırma alanları (K-225). Verilirse sayı hesaplanan alan C için C__a ve C__b de
    eklenir: formül her tarafta o tarafın alt alanlarıyla (F__a, F__b; öteki alanlar birleşik değer) hesaplanır; C__d = B − A, C__p = Fark ÷ A."""
    formulas = available(calcs, columns)
    names = [n for n in (formulas if wanted is None else dict.fromkeys(wanted)) if n in formulas]
    if not names:
        return table, {}
    exprs: dict[tuple[str, str | None], sa.ColumnElement] = {}

    def compiler(side: str | None) -> Compiler:
        def column(ref: Ref) -> sa.ColumnElement:
            if not ref.calc:
                return table.c[cmp.part(ref.name, side)] if side and ref.name in (measures or ()) else table.c[ref.name]
            if ref.name not in formulas:
                raise FormulaError(f"Hesaplanan alan bu listede kullanılamaz [{ref.label}]", 1)
            own = side if calcs[ref.name].kind == NUMBER else None   # sayı olmayan alanın tarafı yok: birleşik değer
            if (ref.name, own) not in exprs:
                exprs[(ref.name, own)] = compiler(own).expression(formulas[ref.name])
            return exprs[(ref.name, own)]
        return Compiler(column)
    extra = {}
    cols = list(table.c)
    for n in names:
        cols.append(_calc_column(compiler(None), n, calcs).label(n))
        extra[n] = column_info(calcs[n], formulas[n].display())
        if measures is not None and calcs[n].kind == NUMBER:
            a, b = _calc_column(compiler("a"), n, calcs), _calc_column(compiler("b"), n, calcs)
            cols += [a.label(cmp.part(n, "a")), b.label(cmp.part(n, "b")), cmp.diff_expr(a, b, sa.Float()).label(cmp.part(n, "d")),
                     cmp.ratio_expr(a, b).label(cmp.part(n, "p"))]
            extra |= compare_infos(extra[n], measures, plan_names)
    return sa.select(*cols).subquery(SOURCE), extra


def _calc_column(c: Compiler, name: str, calcs: Mapping[str, CalcSpec]) -> sa.ColumnElement:
    """Hesaplanan alanın ifadesi (derleyicinin tarafıyla): kendisine başvuran tek alanlık formül gibi çözülür."""
    return c.column(Ref(name, calcs[name].kind, calcs[name].label, calc=True))


def label_lookup(defn: ListDefinition, columns: Mapping[str, Mapping], calcs: Mapping[str, CalcSpec],
                 labels_of: relations.Labels) -> Callable[[str], Ref | None]:
    """Yazılan adla çözüm (pencere): önce kanonik ad, sonra etiket (büyük/küçük harf ve Türkçe harf duyarsız): listenin kolonları, hesaplanan
    alanlar, ilişkili alanlar (iki seviye; ilişkili alan etiketi "İlişki · Alan")."""
    related = (lambda name: (r.column if (r := relations.resolve(defn, name, labels_of)) else None)) if defn.related_table else None
    canonical = canonical_lookup(columns, calcs, related)
    by_label: dict[str, Ref] = {}
    for name, c in columns.items():
        by_label.setdefault(fold(c["label"]), Ref(name, kind_of_column(c), c["label"]))
    for name, s in calcs.items():
        by_label.setdefault(fold(s.label), Ref(name, s.kind, s.label, calc=True))
    related_labels: dict[str, Ref] | None = None

    def related_index() -> dict[str, Ref]:
        out: dict[str, Ref] = {}
        if not defn.related_table:
            return out
        todo = [h["path"] for h in relations.headings(defn, labels_of)]
        while todo:
            path = todo.pop(0)
            cat = relations.catalog(defn, path, labels_of)
            if cat is None:
                continue
            for f in cat["fields"]:
                out.setdefault(fold(f["label"]), Ref(f["field"], kind_of_column(f), f["label"]))
            todo += [r["path"] for r in cat["relations"]]
        return out

    def lookup(raw: str) -> Ref | None:
        nonlocal related_labels
        found = canonical(raw)
        if found is not None:
            return found
        key = fold(raw)
        if key in by_label:
            return by_label[key]
        if related_labels is None:
            related_labels = related_index()
        return related_labels.get(key)
    return lookup
