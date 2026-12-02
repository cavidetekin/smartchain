"""Liste sorgusu kurucu (K-87): alan ve operatör beyaz listeden, değerler parametreyle.

Metin karşılaştırma ve sıralama Türkçe, büyük/küçük harf duyarsız (Turkish_100_CI_AS). Metin araması
(LIKE) Türkçe büyük harfe çevrilmiş değerlerin ikili karşılaştırmasıdır: anlam aynı, 50.000 satırda ~3 kat hızlı.
"""
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone

import sqlalchemy as sa

from . import relations
from .definition import ListDefinition, column_type, columns, filter_type
from .request import PERIOD_FNS, AggSpec, FilterItem, GroupKeyItem, QueryRequest, RuleSpec, SortItem

# Çok değerli liste filtresi (K-171, çoklu seçim): bu sayıdan fazla değer parametre yerine metin olarak gömülür (SQL Server'ın 2.100 parametre
# sınırı). Değerler yine SQLAlchemy'nin kaçışıyla yazılır.
LITERAL_IN_AT = 200
# Çoklu seçimde en çok satır (K-171): Ctrl + A ve başlıktaki kutu, çoklu kayıt kartı.
SELECTION_MAX = 10_000


def in_values(col: sa.ColumnElement, values: list) -> sa.ColumnElement:
    if len(values) <= LITERAL_IN_AT:
        return col.in_(values)
    return col.in_(sa.bindparam("in_values", list(values), expanding=True, literal_execute=True, unique=True))

TURKISH = "Turkish_100_CI_AS"
BINARY = "Latin1_General_100_BIN2"
RELATIVE = ("this_week", "next_4_weeks")
# Gruplamada SQL Server maliyet tahmini seri plan seçiyor; paralel plan 50.000 satırda ~4 kat hızlı (K-90, docs/08).
PARALLEL_HINT = "OPTION (USE HINT('ENABLE_PARALLEL_PLAN_PREFERENCE'))"
UNIT_DECIMALS = "_unit_decimals"
FIELD_DECIMALS = "_field_decimals"  # ilişkili miktar alanlarının ondalığı: alan → ondalık (hedef kaydın biriminden, K-182)
UNIT = "_unit"
DEFAULT_UNIT_DECIMALS = 2  # birim bilinmiyorsa (docs/02 UnitOfMeasure.Decimals)
OPS = {  # her tipte "empty": değeri boş olanlar (U-13)
    "text": ("contains", "not_contains", "equals", "starts_with", "empty"),
    "list": ("in", "empty"),
    "number": ("between", "eq", "gt", "lt", "empty"),
    "date": ("between", "relative", "empty"),
}
# Koşullu biçim kuralı operatörleri (U-24, K-95): kolonun tipine göre; liste filtreli metin alanı da metindir.
# "always" (Her zaman): koşulsuz kolon biçimi, bütün hücrelerde (boşlar dahil) tutar.
RULE_OPS = {
    "number": ("gt", "lt", "between", "eq", "empty", "always"),
    "date": ("gt", "lt", "between", "eq", "relative", "empty", "always"),
    "text": ("equals", "contains", "starts_with", "in", "empty", "always"),
    "bool": ("in", "empty", "always"),
}
FIELD_REF_OPS = ("gt", "lt", "eq")  # sayı ve tarihte sabit değer yerine başka alan


def rule_kind(col: sa.Column) -> str:
    kind = column_type(col)
    return {"integer": "number", "number": "number", "date": "date", "datetime": "date"}.get(kind, kind)


class ListQueryError(ValueError):
    """Geçersiz alan, operatör ya da değer. details: [{field, problem}] (422)."""

    def __init__(self, details: list[dict]):
        super().__init__("; ".join(f"{d['field']}: {d['problem']}" for d in details))
        self.details = details


def like_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("[", "\\[")


def turkish(col: sa.ColumnElement) -> sa.ColumnElement:
    return col.collate(TURKISH)


def turkish_upper(expr: sa.ColumnElement) -> sa.ColumnElement:
    return sa.func.upper(expr.collate(TURKISH)).collate(BINARY)


def turkish_like(col: sa.ColumnElement, pattern: str) -> sa.ColumnElement:
    """Türkçe, büyük/küçük harf duyarsız LIKE ("İ/i", "I/ı" doğru); kaçış karakteri ters bölü."""
    return turkish_upper(col).like(turkish_upper(sa.literal(pattern, sa.Unicode)), escape="\\")


def utc_midnight(day: date) -> datetime:
    """Yerel gece yarısının UTC karşılığı (veritabanındaki zaman alanları UTC, saat dilimsiz)."""
    return datetime.combine(day, time()).astimezone(timezone.utc).replace(tzinfo=None)


def week_start(today: date) -> date:
    return today - timedelta(days=today.weekday())


def relative_range(value: str, today: date) -> tuple[date, date]:
    """[başlangıç, bitiş) — ISO hafta, Pazartesi başlar."""
    start = week_start(today)
    return start, start + timedelta(weeks=1 if value == "this_week" else 4)


class Builder:
    """Bir liste tanımı ve görünür kolonlarıyla sorgu parçaları kurar."""

    def __init__(self, defn: ListDefinition, labels: dict[str, str], version: int | None, today: date,
                 role: str | None = None, user_id: int | None = None, related: Iterable[str] = (),
                 labels_of: relations.Labels = relations.NO_LABELS, related_limit: bool = True):
        """related: istekte geçen ilişkili alan adları (K-182); kaynak yalnız bunların ilişkileriyle birleştirilir. labels_of: tablo → alan
        etiketleri (ilişki ve hedef alan adları için). related_limit: sınır denetimi (görünüm listesinde kapalı)."""
        self.defn = defn
        self.table = defn.sa_table
        self.base_table = self.table  # ilişkisiz kaynak: toplam satır sayısı birleştirmesiz sayılır
        self.columns = {c["field"]: c for c in columns(defn, labels, with_filter_only=True)}
        self.related_units: dict[str, str] = {}  # ilişkili miktar alanı → birim kolonu
        if defn.related_table and related:
            try:
                self.table, extra, self.related_units = relations.wrap(defn, self.table, version, related, labels_of, related_limit)
            except relations.RelatedLimitError as exc:
                raise ListQueryError([{"field": "fields", "problem": str(exc)}]) from exc
            self.columns.update(extra)
        self.version = version
        self.today = today
        self.scope = defn.row_scope(role, user_id) if defn.row_scope else None
        # Grafik seçimi (K-179): servis kurar; satır, grup, kimlik ve dışa aktarım sorgularına eklenir. Filtre menüsünün değer listesine eklenmez.
        self.selection: sa.ColumnElement | None = None

    # --- doğrulama -----------------------------------------------------------------------------------------
    def _col(self, name: str, where: str, problems: list[dict]) -> sa.Column | None:
        if name not in self.columns:
            problems.append({"field": where, "problem": f"Bilinmeyen alan: {name}"})
            return None
        return self.table.c[name]

    def base_clause(self, table: sa.FromClause | None = None) -> sa.ColumnElement:
        """Her sorgunun koşulu: sürüm (sürümlü listede) ve rolün görebildiği satırlar (row_scope)."""
        parts = [] if self.scope is None else [self.scope]
        if self.defn.versioned:
            t, v = self.table if table is None else table, self.version
            parts.append(sa.and_(t.c.VersionFrom <= v, sa.or_(t.c.VersionTo.is_(None), t.c.VersionTo >= v)))
        return sa.and_(*parts) if parts else sa.true()

    def related_unit_columns(self, fields: Iterable[str]) -> list[sa.Column]:
        """İstenen ilişkili miktar alanlarının birim kolonları ("_unit/<yol>"; aynı ilişkinin alanları tek kolonu paylaşır)."""
        return [self.table.c[u] for u in sorted({self.related_units[f] for f in fields if f in self.related_units})]

    def select_columns(self, fields: list[str] | None) -> list[sa.Column]:
        problems: list[dict] = []
        names = fields if fields else [f for f, c in self.columns.items() if c["default_visible"]]
        cols = [self._col(n, "fields", problems) for n in names]
        if problems:
            raise ListQueryError(problems)
        keys = [self.table.c[k] for k in self.defn.key_fields if k not in names]
        return [self.table.c.Id] + keys + [c for c in cols if c is not None and c.name != "Id"]

    def order_by(self, sort: list[SortItem]) -> list[sa.ColumnElement]:
        problems: list[dict] = []
        items = sort or [SortItem(field=f, dir=d) for f, d in self.defn.default_sort]
        out, used = [], set()
        for i, s in enumerate(items):
            col = self._col(s.field, f"sort.{i}.field", problems)
            if col is None:
                continue
            col = self.order_col(col)  # sıra alanı (K-184): Dönem, Dönem başı'na göre sıralanır
            if col.name in used:  # iki alan aynı sıra alanına bağlıysa (Ay ve Dönem) ilki geçerlidir; SQL Server aynı kolonu iki kez kabul etmez
                continue
            used.add(col.name)
            expr = turkish(col) if column_type(col) == "text" else col
            out.append(expr.desc() if s.dir == "desc" else expr.asc())
        if problems:
            raise ListQueryError(problems)
        if "Id" not in used:
            out.append(self.table.c.Id.asc())  # kararlı parçalar
        return out

    def order_col(self, col: sa.ColumnElement) -> sa.ColumnElement:
        """Alanın sıralandığı kolon: liste tanımında sıra alanı varsa o (K-184), yoksa kendisi."""
        other = self.defn.order_by.get(col.name)
        return self.table.c[other] if other and other in self.table.c else col

    def ordered(self, field_name: str) -> bool:
        return bool(self.defn.order_by.get(field_name)) and self.defn.order_by[field_name] in self.table.c

    def where(self, filters: list[FilterItem], skip_field: str | None = None) -> list[sa.ColumnElement]:
        problems: list[dict] = []
        out = []
        for i, f in enumerate(filters):
            if f.field == skip_field:
                continue
            where = f"filters.{i}"
            col = self._col(f.field, f"{where}.field", problems)
            if col is None:
                continue
            clause = self._filter(col, f, where, problems)
            if clause is not None:
                out.append(clause)
        if problems:
            raise ListQueryError(problems)
        if self.selection is not None and skip_field is None:
            out.append(self.selection)
        return out

    def _filter(self, col: sa.Column, f: FilterItem, where: str, problems: list[dict]):
        kind = filter_type(self.defn, col)
        if f.op not in OPS[kind]:
            problems.append({"field": f"{where}.op", "problem": f"{f.field} alanında '{f.op}' kullanılamaz "
                                                                 f"({', '.join(OPS[kind])})"})
            return None

        def bad(problem: str, part: str = "value"):
            problems.append({"field": f"{where}.{part}", "problem": problem})

        if f.op == "empty":
            return self.is_empty(col)

        if kind == "text":
            if f.op == "contains" and f.values:   # herhangi biri (K-187): değerlerden birini içeren satırlar
                if f.value is not None or any(not isinstance(v, str) or not v.strip() for v in f.values):
                    return bad("Metin değerleri girilmeli; value ile values birlikte verilmez", "values")
                return sa.or_(*[turkish_like(col, "%" + like_escape(v.strip()) + "%") for v in f.values])
            if not isinstance(f.value, str) or not f.value.strip():
                return bad("Metin girilmeli")
            v = f.value.strip()
            c = turkish(col)
            if f.op == "equals":
                return c == v
            if f.op == "starts_with":
                return turkish_like(col, like_escape(v) + "%")
            pattern = "%" + like_escape(v) + "%"
            if f.op == "contains":
                return turkish_like(col, pattern)
            return sa.or_(col.is_(None), sa.not_(turkish_like(col, pattern)))

        if kind == "list":
            values = f.values or []
            if not values and not f.empty:
                return bad("En az bir değer ya da boş seçilmeli", "values")
            if column_type(col) == "bool":
                if any(not isinstance(v, bool) for v in values):
                    return bad("Evet/Hayır değeri true ya da false olmalı", "values")
            elif column_type(col) == "integer":  # liste süzgeçli kimlik alanı (ör. ağaç kipinin kayıt alanı, K-214): sayı ya da sayı metni
                try:
                    if any(isinstance(v, bool) for v in values):
                        raise ValueError
                    values = [int(v) for v in values]
                except (TypeError, ValueError):
                    return bad("Değerler tam sayı olmalı", "values")
            elif any(not isinstance(v, str) for v in values):
                return bad("Değerler metin olmalı", "values")
            parts = ([in_values(col, values)] if values else []) + ([self.is_empty(col)] if f.empty else [])
            return sa.or_(*parts)

        if kind == "number":
            if f.op == "between":
                if f.min is None and f.max is None:
                    return bad("En az ve en çok değerden biri girilmeli", "min")
                parts = ([col >= f.min] if f.min is not None else []) + ([col <= f.max] if f.max is not None else [])
                return sa.and_(*parts)
            if isinstance(f.value, bool) or not isinstance(f.value, (int, float)):
                return bad("Sayı girilmeli")
            return {"eq": col == f.value, "gt": col > f.value, "lt": col < f.value}[f.op]

        # tarih: [başlangıç, bitiş) aralığına çevrilir; zamanlı alanda gün sonuna kadar
        if f.op == "relative":
            if f.value not in RELATIVE:
                return bad(f"Göreli seçim {', '.join(RELATIVE)} olmalı")
            start, end = relative_range(f.value, self.today)
        else:
            if f.from_ is None and f.to is None:
                return bad("Başlangıç ya da bitiş tarihi girilmeli", "from")
            start, end = f.from_, (f.to + timedelta(days=1) if f.to else None)
        if column_type(col) == "datetime":  # zaman alanları UTC; gün sınırı API sunucusunun yerel gece yarısı
            start, end = (utc_midnight(d) if d else None for d in (start, end))
        lo, hi = start, end
        parts = ([col >= lo] if lo is not None else []) + ([col < hi] if hi is not None else [])
        return sa.and_(*parts)

    def is_empty(self, col: sa.Column) -> sa.ColumnElement:
        """Boş: NULL; metinde boş metin de (U-13)."""
        return sa.or_(col.is_(None), col == "") if column_type(col) == "text" else col.is_(None)

    def group_expr(self, col: sa.Column) -> sa.ColumnElement:
        """Grup değeri: metinde boş metin de boş gruba (NULL) düşer."""
        # boş metin sabit yazılır: parametre olursa SELECT ile GROUP BY'daki ifade SQL Server'da farklı sayılır
        return sa.func.nullif(col, sa.literal_column("N''")) if column_type(col) == "text" else col

    def group_key_clauses(self, keys: list[GroupKeyItem]) -> list[sa.ColumnElement]:
        problems: list[dict] = []
        out = []
        for i, k in enumerate(keys):
            col = self._col(k.field, f"group_key.{i}.field", problems)
            if col is not None:
                out.append(self.is_empty(col) if k.value is None else col == k.value)
        if problems:
            raise ListQueryError(problems)
        return out

    # --- koşullu biçim (U-24, K-95) -------------------------------------------------------------------------
    def _local_day(self, col: sa.Column) -> sa.ColumnElement:
        """Tarih alanı olduğu gibi; zamanlı alan (UTC) API sunucusunun yerel gününe çevrilir (filtredeki gün sınırı)."""
        if column_type(col) != "datetime":
            return col
        offset = int(datetime.now().astimezone().utcoffset().total_seconds() // 60)
        return sa.cast(sa.func.dateadd(sa.literal_column("minute"), offset, col), sa.Date)

    def condition(self, field: str, cond, where: str, problems: list[dict]) -> sa.ColumnElement | None:
        """Kuralın koşulu SQL olarak. Filtreyle aynı kurucu: Türkçe harf duyarsızlığı, boş, göreli tarih aynı (K-95)."""
        col = self._col(field, f"{where}.field", problems)
        if col is None:
            return None
        kind = rule_kind(col)
        at = f"{where}.condition"
        if cond.op not in RULE_OPS[kind]:
            problems.append({"field": f"{at}.op", "problem": f"{field} alanında '{cond.op}' kullanılamaz "
                                                              f"({', '.join(RULE_OPS[kind])})"})
            return None

        def bad(problem: str, part: str = "value"):
            problems.append({"field": f"{at}.{part}", "problem": problem})

        if cond.empty_as_zero is not None and (cond.field_ref is None or kind != "number"):
            return bad("Boşları 0 say yalnız sayı alanı karşılaştırmasında", "empty_as_zero")
        if cond.op == "always":  # koşulsuz kolon biçimi
            return sa.literal_column("1") == sa.literal_column("1")
        if cond.field_ref is not None:
            if cond.op not in FIELD_REF_OPS or kind not in ("number", "date"):
                return bad("Alanla karşılaştırma yalnız sayı ve tarihte büyük, küçük, eşit için", "field_ref")
            if cond.value is not None:
                return bad("Değer ve alan birlikte verilemez", "field_ref")
            if cond.field_ref == field:
                return bad("Alan kendisiyle karşılaştırılamaz", "field_ref")
            ref = self._col(cond.field_ref, f"{at}.field_ref", problems)
            if ref is None:
                return None
            if rule_kind(ref) != kind:
                return bad(f"{cond.field_ref} alanının tipi uymuyor ({'sayı' if kind == 'number' else 'tarih'} olmalı)",
                           "field_ref")
            if kind == "number" and cond.empty_as_zero is not False:  # "Boşları 0 say" (varsayılan açık)
                a, b = sa.func.coalesce(col, 0), sa.func.coalesce(ref, 0)
                return {"gt": a > b, "lt": a < b, "eq": a == b}[cond.op]
            a, b = (self._local_day(col), self._local_day(ref)) if kind == "date" else (col, ref)
            cmp = {"gt": a > b, "lt": a < b, "eq": a == b}[cond.op]
            return sa.and_(col.isnot(None), ref.isnot(None), cmp)  # biri boşsa tutmaz (tarih; sayıda seçenek kapalıysa)

        if cond.op == "empty":
            return self.is_empty(col)
        if kind == "bool":
            values = cond.values or []
            if not values or any(not isinstance(v, bool) for v in values):
                return bad("Evet/Hayır değeri true ya da false olmalı", "values")
            return col.in_(values)
        if kind == "text":
            if cond.op == "in":
                values = [v.strip() for v in cond.values or [] if isinstance(v, str) and v.strip()]
                if not values or len(values) != len(cond.values or []):
                    return bad("En az bir metin değer girilmeli", "values")
                return sa.or_(*[turkish(col) == v for v in values])
            if not isinstance(cond.value, str) or not cond.value.strip():
                return bad("Metin girilmeli")
            v = cond.value.strip()
            if cond.op == "equals":
                return turkish(col) == v
            if cond.op == "starts_with":
                return turkish_like(col, like_escape(v) + "%")
            return turkish_like(col, "%" + like_escape(v) + "%")
        item = {"field": field, "op": cond.op, "value": cond.value, "values": cond.values, "min": cond.min,
                "max": cond.max, "from": cond.from_, "to": cond.to}
        if kind == "date" and cond.op in ("gt", "lt", "eq"):  # gün olarak: aralığa çevrilir, filtredeki gibi
            try:
                day = date.fromisoformat(str(cond.value))
            except ValueError:
                return bad("Tarih girilmeli (yyyy-aa-gg)")
            span = {"gt": (day + timedelta(days=1), None), "lt": (None, day - timedelta(days=1)), "eq": (day, day)}
            item.update(op="between", value=None, **dict(zip(("from", "to"), span[cond.op])))
        sub: list[dict] = []
        clause = self._filter(col, FilterItem.model_validate(item), at, sub)
        problems += sub
        return clause

    def rule_columns(self, rules: list[RuleSpec], where: str = "rules") -> list[sa.ColumnElement]:
        """Her kural için _r{i}: koşul tutuyorsa 1 (K-95)."""
        problems: list[dict] = []
        out = []
        for i, r in enumerate(rules):
            clause = self.condition(r.field, r.condition, f"{where}.{i}", problems)
            if clause is not None:
                out.append(sa.case((clause, 1), else_=0).label(f"_r{i}"))
        if problems:
            raise ListQueryError(problems)
        return out

    # --- sorgular ------------------------------------------------------------------------------------------
    def rows_query(self, req: QueryRequest, chunk_size: int) -> sa.Select:
        """Parça satırları; limit boşsa parça büyüklüğü, büyükse hata (ListChunkSize, docs/08)."""
        limit = req.limit or chunk_size
        problems = ([{"field": "body.limit", "problem": f"En çok {chunk_size} satır istenebilir (ListChunkSize)"}]
                    if limit > chunk_size else [])
        cols = self.select_columns(req.fields)
        where = self.where(req.filters) + self.group_key_clauses(req.group_key)
        order = self.order_by(req.sort)
        if problems:
            raise ListQueryError(problems)
        q = sa.select(*cols)
        if self.defn.unit_field:  # satırın birimi (K-88): ondalığı serviste UnitOfMeasure'dan eklenir
            q = q.add_columns(self.table.c[self.defn.unit_field].label(UNIT))
        q = q.add_columns(*self.related_unit_columns(req.fields or ()))
        return q.where(self.base_clause(), *where).order_by(*order).offset(req.offset).limit(limit)

    def rules_by_id_query(self, ids: list[int], rules: list[RuleSpec]) -> sa.Select:
        """Parçanın satırlarında kurallar (K-95): satır sorgusu kurallı da kuralsız da aynı kalır (aynı plan);
        kurallar dönen Id'lerde ayrı küçük sorguyla hesaplanır. Tek sorguda SQL Server CASE'leri sıralamadan önce
        bütün satırlarda hesaplıyordu (50.000 satırda ~2–3 kat)."""
        return sa.select(self.table.c.Id, *self.rule_columns(rules)).where(self.base_clause(),
                                                                            self.table.c.Id.in_(ids))

    def export_query(self, fields: list[str], sort: list[SortItem], filters: list[FilterItem],
                     group_by: list[str], rules: list[RuleSpec] = ()) -> sa.Select:
        """Dışa aktarım (K-91): bütün satırlar tek sorguda, parçasız (akıtılarak okunur). Gruplu ise önce grup sırası
        (groups_query ile aynı: grup alanı sıralamadaysa onun yönü, Türkçe, boş grup sonda), sonra ekran sıralaması.
        Grup değerleri _g0…, birim _unit, kural sonuçları _r0… kolonlarında (K-95)."""
        problems: list[dict] = []
        cols = [self._col(f, "fields", problems) for f in fields]
        gcols = [self._col(f, f"group_by.{i}", problems) for i, f in enumerate(group_by)]
        if problems:
            raise ListQueryError(problems)
        where = self.where(filters)
        dirs = {s.field: s.dir for s in sort}
        order = []
        sel = [self.table.c.Id] + [c for c in cols if c.name != "Id"]
        if self.defn.row_format:  # satır biçiminin okuduğu alanlar (K-173)
            sel += [self.table.c[k] for k in self.defn.key_fields if k not in fields]
        for i, c in enumerate(gcols):
            g = self.group_expr(c)
            sel.append(g.label(f"_g{i}"))
            order.append(sa.case((g.is_(None), 1), else_=0))
            expr = turkish(g) if column_type(c) == "text" else g
            order.append(expr.desc() if dirs.get(group_by[i]) == "desc" else expr.asc())
        if self.defn.unit_field:
            sel.append(self.table.c[self.defn.unit_field].label(UNIT))
        sel += self.related_unit_columns(fields)
        sel += self.rule_columns(list(rules))
        order += self.order_by(sort)
        return (sa.select(*sel).where(self.base_clause(), *where).order_by(*order)
                .with_statement_hint(PARALLEL_HINT, "mssql"))

    def total_query(self) -> sa.Select:
        """Filtresiz sayı (güncel versiyondaki bütün kayıtlar)."""
        if self.scope is not None:  # satır kapsamı listenin kendi kolonlarından; ilişkili kaynakla da aynı
            return sa.select(sa.func.count()).select_from(self.table).where(self.base_clause())
        return sa.select(sa.func.count()).select_from(self.base_table).where(self.base_clause(self.base_table))

    def ids_query(self, filters: list[FilterItem], limit: int) -> sa.Select:
        """Filtredeki satırların kimlikleri (çoklu seçim, K-171): varsayılan sırayla, en çok limit (+1: fazlası var mı)."""
        return sa.select(self.table.c.Id).where(self.base_clause(), *self.where(filters)).order_by(*self.order_by([])).limit(limit + 1)

    def filtered_query(self, filters: list[FilterItem], group_key: list[GroupKeyItem] = ()) -> sa.Select:
        """Filtreli sayı (grubun satırlarında grup içi); filtre yoksa sorulmaz (toplamla aynı)."""
        where = self.where(filters) + self.group_key_clauses(list(group_key))
        return sa.select(sa.func.count()).select_from(self.table).where(self.base_clause(), *where)

    def values_query(self, field_name: str, search: str, filters: list[FilterItem], limit: int = 100) -> sa.Select:
        problems: list[dict] = []
        col = self._col(field_name, "field", problems)
        if col is not None and self.columns[field_name]["filter"] != "list":
            problems.append({"field": "field", "problem": f"{field_name} liste filtresi değil"})
        if problems:
            raise ListQueryError(problems)
        where = self.where(filters, skip_field=field_name)  # kendi filtresi seçenekleri daraltmaz
        if search.strip():
            where.append(turkish_like(col, "%" + like_escape(search.strip()) + "%"))
        g = self.group_expr(col)
        by_other = self.ordered(field_name)  # sıra alanı (K-184): değerler o alanın en küçüğüne göre (dönemler tarih sırasıyla)
        extra = [sa.func.min(self.order_col(col)).label("o")] if by_other else []
        inner = (sa.select(g.label("value"), sa.func.count().label("count"), *extra)
                 .where(self.base_clause(), *where).group_by(g).subquery())
        v = inner.c.value
        order = [sa.case((v.is_(None), 0), else_=1), inner.c.o if by_other else turkish(v) if column_type(col) == "text" else v]
        return sa.select(inner.c.value, inner.c.count).order_by(*order).limit(limit + 1)  # boş (U-13) başta, sonra ilk 100 değer

    def groups_query(self, group_by: list[str], filters: list[FilterItem], sort: list[SortItem],
                     specs: dict[str, AggSpec], limit: int) -> tuple[sa.Select, list[str]]:
        """Yaprak gruplar (K-90): grup değerleri, satır sayısı ve her ara toplam için yaprak ölçüleri:
        k_ katkı veren satır sayısı (birim karışıklığı ve "sayı" için), s_ pay, d_ payda (ortalamalar), v_ en küçük /
        en büyük. Birimden ondalıklı kolon (ya da ağırlık) varsa birim gizli son düzeydir ("u"); karışıklık Python'da
        bulunur. Sıra: grup alanı sıralamadaysa onun yönü, değilse artan, Türkçe; boş grup en sonda."""
        problems: list[dict] = []
        cols = [self._col(f, f"group_by.{i}", problems) for i, f in enumerate(group_by)]
        if len(set(group_by)) != len(group_by):
            problems.append({"field": "group_by", "problem": "Aynı alan iki kez seçilemez"})
        if problems:
            raise ListQueryError(problems)
        where = self.where(filters)
        keys = [self.group_expr(c).label(f"g{i}") for i, c in enumerate(cols)]
        measures = [sa.func.count().label("n")]
        for i, c in enumerate(cols):  # sıra alanı (K-184): grubun sıra değeri, o alanın gruptaki en küçüğü
            if self.ordered(c.name):
                measures.append(sa.func.min(self.order_col(c)).label(f"o{i}"))
        for f, spec in specs.items():
            measures += self._measures(f, spec)
        grouping = [self.group_expr(c) for c in cols]
        if self.defn.unit_field and any(self.unit_relevant(f, spec) and f not in self.related_units for f, spec in specs.items()):
            unit = self.table.c[self.defn.unit_field]
            keys.append(unit.label("u"))
            grouping.append(unit)
        inner = (sa.select(*keys, *measures).where(self.base_clause(), *where).group_by(*grouping).subquery())
        dirs = {s.field: s.dir for s in sort}
        order = []
        for i, c in enumerate(cols):
            g = inner.c[f"g{i}"]
            order.append(sa.case((g.is_(None), 1), else_=0))
            if self.ordered(c.name):  # üst düzeyin sırası alt grupların hepsinde aynı olsun: düzeyin anahtarlarına göre pencere
                expr = sa.func.min(inner.c[f"o{i}"]).over(partition_by=[inner.c[f"g{j}"] for j in range(i + 1)])
            else:
                expr = turkish(g) if column_type(c) == "text" else g
            order.append(expr.desc() if dirs.get(group_by[i]) == "desc" else expr.asc())
        q = sa.select(inner).order_by(*order).limit(limit).with_statement_hint(PARALLEL_HINT, "mssql")
        return q, [c.name for c in cols]

    def _measures(self, f: str, spec: AggSpec) -> list[sa.ColumnElement]:
        return self._own_measures(f, spec) + self._unit_measures(f, spec)

    def _unit_measures(self, f: str, spec: AggSpec) -> list[sa.ColumnElement]:
        """İlişkili miktar alanında birim alanın kendisine aittir (K-182): gruptaki en küçük ve en büyük birim (ua_, ub_); farklıysa birim
        karışıktır. Listenin kendi miktar alanlarında birim gizli son düzeydir ("u")."""
        if f not in self.related_units or spec.fn == "count":
            return []
        c, unit = self.table.c[f], self.table.c[self.related_units[f]]
        with_value = sa.case((c.is_not(None), unit))
        return [sa.func.min(with_value).label(f"ua_{f}"), sa.func.max(with_value).label(f"ub_{f}")]

    def _own_measures(self, f: str, spec: AggSpec) -> list[sa.ColumnElement]:
        c = self.table.c[f]
        if spec.fn == "wavg":
            w = self.table.c[spec.weight]
            both = sa.and_(c.is_not(None), w.is_not(None))
            return [sa.func.count(sa.case((both, 1))).label(f"k_{f}"),
                    sa.func.sum(sa.case((both, c * w))).label(f"s_{f}"),
                    sa.func.sum(sa.case((both, w))).label(f"d_{f}")]
        out = [sa.func.count(c).label(f"k_{f}")]
        if spec.fn in ("sum", "avg"):
            out += [sa.func.sum(c).label(f"s_{f}"), sa.func.count(c).label(f"d_{f}")]
        elif spec.fn == "avg_nonzero":
            out += [sa.func.sum(c).label(f"s_{f}"), sa.func.count(sa.case((c != 0, 1))).label(f"d_{f}")]
        elif spec.fn in ("min", "max"):
            out.append(getattr(sa.func, spec.fn)(c).label(f"v_{f}"))
        return out

    def unit_relevant(self, f: str, spec: AggSpec) -> bool:
        """Birim karışıklığı bu ara toplamı geçersiz kılar mı (K-88, K-90): miktar alanı ya da miktar ağırlığı; sayı hariç."""
        units = self.defn.unit_decimals
        return spec.fn != "count" and (f in units or f in self.related_units or (spec.fn == "wavg" and spec.weight in units))

    def aggregate_specs(self, fields: list[str] | None, specs: dict[str, AggSpec] | None,
                        where: str = "aggregates") -> dict[str, AggSpec]:
        """Ara toplam türleri: verilmezse görünen kolonlarda liste tanımının varsayılanı. "none" atılır.
        Yalnız sayı alanları; ağırlıklı ortalamada ağırlık başka bir sayı alanı olmalı (422)."""
        if specs is None:
            # İlk · Son dönem değeri yalnız pivotta (K-184): gruplamanın varsayılan ara toplamı olmaz
            return {f: AggSpec(fn=fn, weight=self.defn.aggregate_weights.get(f) if fn == "wavg" else None) for f, fn in self.defn.aggregates.items()
                    if f in self.columns and (fields is None or f in fields) and fn not in PERIOD_FNS}
        problems: list[dict] = []
        numeric = {f for f, c in self.columns.items() if c["type"] in ("number", "integer")}
        out = {}
        for f, spec in specs.items():
            if spec.fn == "wavg" and spec.weight is None and self.defn.aggregate_weights.get(f):
                spec = AggSpec(fn="wavg", weight=self.defn.aggregate_weights[f])  # ağırlık verilmediyse liste tanımının ağırlık alanı (K-183)
            if f not in numeric:
                problems.append({"field": f"{where}.{f}", "problem": f"Ara toplam yalnız sayı alanında: {f}"})
            elif spec.fn == "wavg" and (spec.weight not in numeric or spec.weight == f):
                problems.append({"field": f"{where}.{f}.weight", "problem": "Ağırlıklı ortalama için başka bir sayı alanı seçilmeli"})
            elif spec.fn != "none":
                out[f] = spec if spec.fn == "wavg" else AggSpec(fn=spec.fn)
        if problems:
            raise ListQueryError(problems)
        return out
