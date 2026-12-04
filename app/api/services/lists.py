"""Liste sorgusu (K-87, docs/08): kolonlar, parça parça satırlar ve sayılar, liste filtresi değerleri."""
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from ..errors import DB_UNAVAILABLE, AppError
from ..lists.definition import ListDefinition, SourceContext, columns as column_list
from ..lists import calculated as calc, compare as cmp, relations
from ..lists.query import DEFAULT_UNIT_DECIMALS, FIELD_DECIMALS, SELECTION_MAX, UNIT, UNIT_DECIMALS, Builder, ListQueryError
from ..lists import chart as chart_query
from ..lists import pivot as pivot_query
from ..lists.groups import build_tree
from ..lists.request import (
    ChartRequest, ChartSelection, GroupsRequest, IdsRequest, PivotRequest, PointsRequest, QueryRequest, TotalsRequest, ValuesRequest,
)
from app.params import scenarios as scenario_service, service as params
from app.params.horizon import week_start_index
from app.planning import runs
from app.manual import manual_fields

from ..repositories import calculated_fields as calc_repo, data_versions, export as export_repo, lists as repo
from . import manual_values


RULES = "_rules"  # satırda tutan kurallar (K-95, docs/08)
TOTALS_UNIT_ROWS = 10_000  # toplam sorgusunda birim başına bir satır; birim sayısı bunun çok altında


def today() -> date:
    """Göreli tarih filtresinin "bugün"ü: API sunucusunun yerel tarihi (docs/08). Testte değiştirilir."""
    return date.today()


def _json(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):  # veritabanında UTC (SYSUTCDATETIME)
        return value.replace(tzinfo=timezone.utc).isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _run(session: Session | None, work):
    if session is None:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503)
    try:
        return work()
    except ListQueryError as exc:
        raise AppError("validation", "Girilen bilgiler geçersiz.", 422, exc.details) from exc
    except DBAPIError as exc:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503) from exc


def labels_of(session: Session) -> relations.Labels:
    """Tablo → alan etiketleri (FieldDefinition); ilişki ve hedef alan adları için, istek boyunca bir kez okunur."""
    cache: dict[str, dict[str, str]] = {}

    def read(table: str) -> dict[str, str]:
        if table not in cache:
            cache[table] = repo.read_labels(session, table)
        return cache[table]
    return read


def scenario_of(session: Session, user_id: int | None, req=None) -> int:
    """İsteğin senaryosu: gövdedeki `scenario_id`; verilmezse kullanıcının seçili senaryosu, o da yoksa Baz (K-184)."""
    try:
        return scenario_service.resolve(session, user_id, getattr(req, "scenario_id", None))["Id"]
    except scenario_service.ScenarioError as exc:
        raise AppError("not_found", "Senaryo bulunamadı.", 404) from exc


def list_labels(session: Session, defn: ListDefinition) -> dict[str, str]:
    """Listenin kolon etiketleri: tablo satırları, üstüne liste adıyla satırlar (K-221)."""
    return repo.list_labels(session, defn.table_name, defn.name)


def calculated_of(session: Session, defn: ListDefinition) -> dict[str, calc.CalcSpec]:
    """Listenin tablosuna ya da adına bağlı aktif hesaplanan alanlar (K-221)."""
    return calc_repo.read_specs(session, tuple(dict.fromkeys((defn.table_name, defn.name))))


def calc_args(session: Session, defn: ListDefinition, value=None, everything: bool = False) -> tuple[dict, list[str]]:
    """Sorgu kurucunun hesaplanan alan argümanları ve formüllerin istediği ilişkili alanlar. value: istek gövdesi ya da görünüm tanımları (içinde
    adı geçenler eklenir); everything: kullanılabilen hepsi (doğrulama kurucuları)."""
    calcs = calculated_of(session, defn)
    if not calcs:
        return {}, []
    wanted = list(calcs) if everything else calc.mentioned(value, calcs)
    if not wanted:
        return {}, []
    related = calc.related_names(calcs, wanted) if defn.related_table else []
    return {"calculated": calcs, "calc_fields": None if everything else wanted}, related


def _builder(session: Session, defn: ListDefinition, role: str | None = None, user_id: int | None = None, req=None) -> Builder:
    """Liste kurucusu (`_make_builder`); detay yolunun ara plan tablolarının planı isteğin senaryosunun en son biten planı (K-223, istenince)."""
    b = _make_builder(session, defn, role, user_id, req)
    b.via_run = lambda: (runs.latest(session, scenario_of(session, user_id, req)) or (None,))[0]
    return b


def _make_builder(session: Session, defn: ListDefinition, role: str | None = None, user_id: int | None = None, req=None) -> Builder:
    """role, user_id: oturumdaki kullanıcı (row_scope); verilmezse en dar kapsam. req: isteğin gövdesi; içinde geçen ilişkili alanların
    ilişkileri kaynağa birleştirilir (K-182), hesaplanan alanlar kaynağa eklenir (K-221)."""
    scenario = scenario_of(session, user_id, req) if defn.source_factory is not None or defn.plan else None
    spec = getattr(req, "compare", None)
    if spec is not None:  # karşılaştırma kipi (K-225): A ve B kaynakları birleşik kaynakta
        defn = compare_definition(session, defn, scenario, spec, user_id)
    elif defn.source_factory is not None:  # dönem tablosu (K-184): kaynak, isteğin senaryosuna göre kurulur
        defn = replace(defn, source=defn.source_factory(SourceContext(session, scenario, today())))
    data = req.model_dump(mode="json") if req is not None else None
    calc_extra, calc_related = calc_args(session, defn, data)
    related = list(dict.fromkeys([*relations.scan(data), *calc_related])) if data is not None and defn.related_table else calc_related
    extra = {"related": related, "labels_of": labels_of(session)} if related else {}
    extra |= calc_extra
    labels = list_labels(session, defn)
    if defn.plan:  # plan listesi (K-208): ilişkili alanlar plan hesabının veri versiyonundan (K-202); biten plan yoksa güncel kayıtlar
        found = runs.latest(session, scenario)
        return Builder(defn, labels, found[1] if found else None, today(), role, user_id, **extra)
    if not defn.versioned:
        return Builder(defn, labels, None, today(), role, user_id, **extra)
    current = data_versions.read_current(session)
    if current is None:
        raise AppError("no_data_version", "Henüz veri yüklenmedi.", 404)
    return Builder(defn, labels, current["Id"], today(), role, user_id, **extra)


def compare_definition(session: Session, defn: ListDefinition, scenario: int | None, spec, user_id: int | None) -> ListDefinition:
    """Karşılaştırma kipinin liste tanımı (K-225): A isteğin senaryosunun en son biten planı; B başka senaryonun en son biten planı ya da A'nın
    senaryosunun önceki biten koşusu (her istekte yeniden çözülür: göreli). B'nin biten planı yoksa B boştur."""
    from ..lists.plan_tables import NO_PLAN  # döngüsel içe aktarma yok; yalnız sabit
    found = cmp.problem(defn, spec)
    if found:
        raise ListQueryError([{"field": "compare", "problem": found}])
    if spec.kind == "previous":
        other, run_b = scenario, runs.previous(session, scenario) or (NO_PLAN, None)
    else:
        other = scenario_of(session, user_id, SimpleNamespace(scenario_id=spec.scenario_id))
        run_b = (runs.latest(session, other) or (NO_PLAN, None)) if defn.plan else None
    run_a = (runs.latest(session, scenario) or (NO_PLAN, None)) if defn.plan else None
    a = defn.source_factory(SourceContext(session, scenario, today(), run_a))
    b = defn.source_factory(SourceContext(session, other, today(), run_b))
    return cmp.definition(defn, list_labels(session, defn), cmp.source(defn, a, b), compare_names(session, scenario, spec))


def compare_names(session: Session, scenario: int | None, spec) -> tuple[str, str]:
    """İki planın adı (sanal alan etiketleri ve Excel; K-225 demo düzeltmesi): önceki planla "Güncel plan" · "Önceki plan", senaryoda adları."""
    if spec.kind == "previous":
        return cmp.side_names(None, None, True)
    from app.params import scenarios  # döngüsel içe aktarma yok; yalnız okuma
    name = lambda sid: (scenarios.get(session, sid) or {}).get("Name") if sid is not None else None  # noqa: E731
    return cmp.side_names(name(scenario), name(spec.scenario_id), False)


def compare_measures(b: Builder) -> set[str]:
    """Karşılaştırma alanları: listenin sayı alanları ve kaynağa eklenen sayı hesaplanan alanlar (K-221, K-225)."""
    return set(cmp.measure_fields(b.defn)) | b.compare_calcs


def calc_target(defn: ListDefinition) -> dict | None:
    from . import calculated_fields  # döngüsel içe aktarma: o servis bu modülü kullanır
    return calculated_fields.target_of(defn)


def calculated_columns(session: Session, defn: ListDefinition, own: list[dict], compare: bool = False) -> list[dict]:
    """Listede kullanılabilen hesaplanan alanların kolon bilgisi (K-221): formüldeki alanlar listede ya da ilişkide var. compare: karşılaştırma
    kipinde sayı hesaplanan alanın sanal kolonları da (K-225)."""
    calcs = calculated_of(session, defn)
    if not calcs:
        return []
    labels = labels_of(session)
    related = (lambda name: (r.column if (r := relations.resolve(defn, name, labels)) else None)) if defn.related_table else None
    found = calc.available(calcs, {c["field"]: c for c in own}, related)
    measures = set(cmp.measure_fields(defn)) if compare else set()
    out = []
    for n, f in found.items():
        info = calc.column_info(calcs[n], f.display())
        out.append(info)
        if compare and calcs[n].kind == calc.NUMBER:
            out += list(calc.compare_infos(info, measures).values())
    return out


def _related_decimals(session: Session, b: Builder, rows: list[dict]) -> None:
    """İlişkili miktar alanlarının ondalığı satırda (K-182): hedef kaydın biriminden; birim bilinmiyorsa 2."""
    wanted = {f: u for f, u in b.related_units.items() if rows and u in rows[0]}
    if not wanted:
        return
    units = repo.read_unit_decimals(session)
    for r in rows:
        r[FIELD_DECIMALS] = {f: DEFAULT_UNIT_DECIMALS if units.get(r[u]) is None else int(units[r[u]]) for f, u in wanted.items()}
    for u in set(wanted.values()):
        for r in rows:
            r.pop(u, None)


def columns(session: Session | None, defn: ListDefinition, compare: bool = False) -> dict:
    """compare: karşılaştırma kipinin sanal kolonları da (K-225; `?compare=1`); karşılaştırılamayan listede yok sayılır."""
    def work():
        nonlocal defn
        limits = export_repo.read_settings(session)
        ability = cmp.capability(defn)
        if compare and ability:
            defn = cmp.static_definition(defn, list_labels(session, defn))
        own = column_list(defn, list_labels(session, defn),
                          manual=frozenset(manual_fields(session, defn.manual_table)) if defn.manual_table else frozenset())
        if compare and ability:
            cmp.column_infos(own)
        return {"chunk_size": repo.read_chunk_size(session),
                "columns": own + calculated_columns(session, defn, own, bool(compare and ability)),  # hesaplanan alanlar en sonda (K-221)
                "relations": relations.headings(defn, labels_of(session)),  # İlişkili alanların başlıkları (K-182)
                # Dönem tablosu (K-184): İlk · Son dönem değeri sunulur; ürünün Standart'ı pivot; hazır hesaplanan değerler
                **({"period_table": True} if defn.period else {}),
                # Kaynağı senaryoya göre kurulan liste (K-185): arayüz isteklere seçili senaryoyu ekler
                **({"scenario_list": True} if defn.source_factory else {}),
                **({"standard_pivot": dict(defn.standard_pivot)} if defn.standard_pivot else {}),
                **({"chart_value": defn.chart_value} if defn.chart_value else {}),
                **({"calculated_values": [dict(c) for c in defn.calculated]} if defn.calculated else {}),
                **({"trees": [dict(t) for t in defn.trees]} if defn.trees else {}),   # ağaç kipinin çiftleri (K-214)
                **({"calc_target": target} if (target := calc_target(defn)) else {}),  # Alanlar panelinin "+ Hesaplanan alan"ı (K-221)
                **({"compare": ability} if ability else {}),  # karşılaştırma kipi (K-225): satır eşleme ve "Önceki plan"
                "export": {"title": defn.title or defn.name, "file_slug": defn.file_slug or defn.name,
                           "sync_max_rows": limits["ExportSyncMaxRows"], "max_rows": limits["ExportMaxRows"],
                           "file_hours": limits["ExportFileHours"]}}
    return _run(session, work)


def related(session: Session | None, defn: ListDefinition, path: str) -> dict:
    """Bir ilişkinin alanları ve alt ilişkileri (Alanlar paneli, K-182)."""
    def work():
        found = relations.catalog(defn, path, labels_of(session))
        if found is None:
            raise AppError("not_found", "İlişki bulunamadı.", 404)
        return found
    return _run(session, work)


def query(session: Session | None, defn: ListDefinition, req: QueryRequest, role: str | None = None,
          user_id: int | None = None) -> dict:
    def work():
        b = _builder(session, defn, role, user_id, req)
        apply_selection(session, b, req.chart_selection, user_id)
        rq = req
        if req.compare is not None:  # karşılaştırma alanının dört sanal alanı da satırda (K-225)
            wanted = req.fields or [f for f, c in b.columns.items() if c["default_visible"]]
            rq = req.model_copy(update={"fields": cmp.expand_fields(compare_measures(b), wanted)})
        rows_q = b.rows_query(rq, repo.read_chunk_size(session))
        rules_valid = b.rule_columns(req.rules)  # doğrulama (422) satırlar okunmadan
        rows = [{k: _json(v) for k, v in r.items()} for r in repo.fetch_rows(session, rows_q)]
        for field_name, fn in defn.value_format.items():
            for r in rows:
                if field_name in r:
                    r[field_name] = fn(r[field_name])
        if defn.row_format:  # satıra bağlı okunur biçim (K-173)
            defn.row_format(rows)
        if req.rules:  # tutan kuralların istekteki sırası (K-95); dönen satırlarda ayrı sorguyla
            hit = {}
            if rows and rules_valid:
                for r in repo.fetch_rows(session, b.rules_by_id_query([r["Id"] for r in rows], req.rules)):
                    hit[r["Id"]] = [i for i in range(len(req.rules)) if r[f"_r{i}"]]
            for r in rows:
                r[RULES] = hit.get(r["Id"], [])
        if defn.manual_table:  # hücre kaynağı: manuel değer ve kural (K-170)
            manual_values.annotate(session, defn.manual_table, rows)
        if defn.unit_field:  # her satırda temel birimin ondalığı (K-88); birim bilinmiyorsa 2
            units = repo.read_unit_decimals(session)
            for r in rows:
                d = units.get(r.pop(UNIT))
                r[UNIT_DECIMALS] = DEFAULT_UNIT_DECIMALS if d is None else int(d)
        _related_decimals(session, b, rows)
        total = repo.fetch_count(session, b.total_query())
        narrowed = req.filters or req.group_key or req.chart_selection
        filtered = repo.fetch_count(session, b.filtered_query(req.filters, req.group_key)) if narrowed else total
        return {"rows": rows, "offset": req.offset, "filtered": filtered, "total": total}
    return _run(session, work)


def ids(session: Session | None, defn: ListDefinition, req: IdsRequest, role: str | None = None, user_id: int | None = None) -> dict:
    """Filtredeki satırların kimlikleri (çoklu seçim, K-171), en çok SELECTION_MAX."""
    def work():
        b = _builder(session, defn, role, user_id, req)
        apply_selection(session, b, req.chart_selection, user_id)
        found = [r["Id"] for r in repo.fetch_rows(session, b.ids_query(req.filters, SELECTION_MAX))]
        return {"ids": [str(i) for i in found[:SELECTION_MAX]], "truncated": len(found) > SELECTION_MAX}
    return _run(session, work)


def values(session: Session | None, defn: ListDefinition, req: ValuesRequest, role: str | None = None,
           user_id: int | None = None) -> list[dict]:
    def work():
        b = _builder(session, defn, role, user_id, req)
        rows = repo.fetch_rows(session, b.values_query(req.field, req.search, req.filters))
        return [{"value": _json(r["value"]), "count": int(r["count"])} for r in rows]
    return _run(session, work)


def groups(session: Session | None, defn: ListDefinition, req: GroupsRequest, role: str | None = None,
           user_id: int | None = None) -> dict:
    """Grup ağacı, satır sayıları ve ara toplamlar (K-90)."""
    def work():
        b = _builder(session, defn, role, user_id, req)
        apply_selection(session, b, req.chart_selection, user_id)
        max_groups = repo.read_max_groups(session)
        specs = b.aggregate_specs(req.fields, req.aggregates)
        qspecs, derived = cmp.expand_specs(specs, compare_measures(b)) if req.compare is not None else (specs, [])
        # birim gizli düzey olabilir: satır sayısı yaprak grup sayısından fazla olabilir; üst sınır geniş tutulur
        q, fields = b.groups_query(req.group_by, req.filters, req.sort, qspecs, (max_groups + 1) * 20)
        leaves = repo.fetch_rows(session, q)
        units = repo.read_unit_decimals(session) if defn.unit_field or b.related_units else {}
        unit_relevant = {f for f, spec in qspecs.items() if b.unit_relevant(f, spec)}
        tree = build_tree(leaves, len(fields), {f: s.fn for f, s in qspecs.items()}, unit_relevant, _json, units)
        if derived:  # karşılaştırma (K-225): Fark ve Fark % toplamlardan
            cmp.derive({"aggregates": tree["aggregates"], "mixed_units": tree["mixed_units"], "unit_decimals": tree["unit_decimals"],
                        "children": tree["groups"]}, derived)
        tree["aggregate_specs"] = {f: s.model_dump(exclude_none=True) for f, s in specs.items()}
        if tree["leaf_groups"] > max_groups:
            raise AppError("too_many_groups", f"En çok {max_groups} grup gösterilebilir.", 422)
        tree["total"] = repo.fetch_count(session, b.total_query())  # "120 / 840" sayacı (U-12)
        tree["filtered"] = sum(g["count"] for g in tree["groups"])
        return tree
    return _run(session, work)


def totals(session: Session | None, defn: ListDefinition, req: TotalsRequest, role: str | None = None,
           user_id: int | None = None) -> dict:
    """Toplam satırı (K-210): filtreden geçen bütün satırların ara toplamları; gruplamanın sorgusu, gruplama alanı olmadan
    (birim karışıklığı birim gizli düzey yapılarak bulunur; satır sayısı birim sayısı kadardır)."""
    def work():
        b = _builder(session, defn, role, user_id, req)
        apply_selection(session, b, req.chart_selection, user_id)
        specs = b.aggregate_specs(req.fields, req.aggregates)
        cards = b.measure_specs(req.measures)
        if req.compare is None:
            out = measure_values(session, b, req.filters, specs, cards)
        else:
            out = compare_values(session, b, req.filters, specs, cards)
        return {"count": out["count"], "aggregates": out["aggregates"], "mixed_units": out["mixed_units"], "unit_decimals": out["unit_decimals"],
                "aggregate_specs": {f: s.model_dump(exclude_none=True) for f, s in specs.items()},
                **({k: out[k] for k in ("measures", "measure_mixed", "measure_decimals", "measure_units")} if req.measures else {}),
                **({"compare_measures": out["compare_measures"]} if req.measures and req.compare is not None else {})}
    return _run(session, work)


MEASURE_KEY = "_m{}"   # özet kart ölçülerinin sorgudaki anahtarı (alan adları "_" ile başlamaz): aynı alan birden çok yöntemle


def measure_values(session: Session, b: Builder, filters, specs: dict, cards: dict[str, tuple]) -> dict:
    """Toplam satırının sorgusu (K-210) ve özet kart ölçüleri (K-222) tek sorguda: filtreden geçen bütün satırlar, gruplama alanı olmadan
    (birim karışıklığı birim gizli düzey yapılarak bulunur). cards: kimlik → (alan, tür) (`Builder.measure_specs`)."""
    keys = {MEASURE_KEY.format(i): mid for i, mid in enumerate(cards)}
    every = {**specs, **{k: cards[mid][1] for k, mid in keys.items()}}
    fields_of = {k: cards[mid][0] for k, mid in keys.items()}
    q, _ = b.groups_query([], filters, [], every, TOTALS_UNIT_ROWS, fields_of)
    leaves = repo.fetch_rows(session, q)
    units = repo.read_unit_decimals(session) if b.defn.unit_field or b.related_units else {}
    unit_relevant = {k for k, spec in every.items() if b.unit_relevant(fields_of.get(k, k), spec)}
    tree = build_tree(leaves, 0, {k: s.fn for k, s in every.items()}, unit_relevant, _json, units)
    aggs, mixed, decimals = tree["aggregates"], tree["mixed_units"], tree["unit_decimals"]
    return {"count": sum(int(r["n"]) for r in leaves),
            "aggregates": {k: v for k, v in aggs.items() if k not in keys}, "mixed_units": [k for k in mixed if k not in keys],
            "unit_decimals": {k: v for k, v in decimals.items() if k not in keys},
            "measures": {mid: aggs.get(k) for k, mid in keys.items()}, "measure_mixed": [keys[k] for k in mixed if k in keys],
            "measure_decimals": {keys[k]: v for k, v in decimals.items() if k in keys},
            "measure_units": _measure_units(leaves, keys, unit_relevant, mixed)}


def _measure_units(leaves, keys: dict[str, str], unit_relevant: set[str], mixed) -> dict[str, str]:
    """Tek birimli miktar ölçüsünün birimi (kartta değerin yanında; demo düzeltmesi K-222): katkı veren satırların tek birimi."""
    out: dict[str, str] = {}
    for k, mid in keys.items():
        if k not in unit_relevant or k in mixed:
            continue
        units = set()
        for r in leaves:
            if int(r.get(f"k_{k}") or 0):
                units.update((r[f"ua_{k}"], r[f"ub_{k}"]) if f"ua_{k}" in r else (r.get("u"),))
        units.discard(None)
        if len(units) == 1:
            out[mid] = str(next(iter(units)))
    return out


def compare_values(session: Session, b: Builder, filters, specs: dict, cards: dict[str, tuple]) -> dict:
    """Karşılaştırmada toplam satırı ve kartlar (K-225): her taraf kendi alt alanıyla; Fark ve Fark % toplamlardan. Kart değeri B'ninkidir,
    `compare_measures` kimlik → {a, b, d, p}."""
    measures = compare_measures(b)
    qspecs, derived = cmp.expand_specs(specs, measures)
    out = measure_values(session, b, filters, qspecs, cmp.measure_sides(cards, measures))
    cmp.derive(out, derived)
    found, mixed, decimals = out["measures"], set(out["measure_mixed"]), out["measure_decimals"]
    both = {}
    for mid in cards:
        a, bv = found.get(cmp.part(mid, "a")), found.get(cmp.part(mid, "b"))
        bad = cmp.part(mid, "a") in mixed or cmp.part(mid, "b") in mixed
        d, p = (None, None) if bad else cmp.diff(a, bv)
        both[mid] = {"a": a, "b": bv, "d": d, "p": p}
    out["measures"] = {mid: both[mid]["b"] for mid in cards}
    out["measure_mixed"] = [mid for mid in cards if cmp.part(mid, "b") in mixed]
    out["measure_decimals"] = {mid: decimals[cmp.part(mid, "b")] for mid in cards if cmp.part(mid, "b") in decimals}
    units = out["measure_units"]
    out["measure_units"] = {mid: units.get(cmp.part(mid, "b")) or units.get(cmp.part(mid, "a")) for mid in cards
                            if units.get(cmp.part(mid, "b")) or units.get(cmp.part(mid, "a"))}
    out["compare_measures"] = both
    return out


def week_start(session: Session, user_id: int | None, scenario_id: int | None) -> str:
    """Hafta başlangıcı: isteğin senaryosunun (verilmezse kullanıcının seçili senaryosunun) Planlama ufku ayarı; senaryo yoksa Pazartesi (K-178)."""
    try:
        scenario = scenario_service.resolve(session, user_id, scenario_id)
    except scenario_service.ScenarioError:
        return "Pazartesi"
    return params.read_settings(session, scenario["Id"]).get("WeekStart") or "Pazartesi"


def apply_selection(session: Session, b: Builder, sel: ChartSelection | None, user_id: int | None) -> None:
    """Grafik seçimini (K-179) sorgu kurucusuna koşul olarak koyar: satır, grup, kimlik ve dışa aktarım sorguları bu koşulla çalışır."""
    if sel is None:
        return
    weekly = sel.x.bucket == "week" or any(w.bucket == "week" for w in sel.within)
    start = week_start(session, user_id, sel.scenario_id) if weekly else "Pazartesi"
    b.selection = chart_query.selection_clause(b, sel, week_start_index(start))


def chart(session: Session | None, defn: ListDefinition, req: ChartRequest, role: str | None = None, user_id: int | None = None) -> dict:
    """Tablonun grafiği için toplama (K-178): listeyle aynı filtre, versiyon ve satır kapsamı."""
    def work(original=req):
        b = _builder(session, defn, role, user_id, original)
        req = original
        meta = {}
        if req.compare is not None:  # karşılaştırma (K-225): her seri A ve B
            problems = chart_query.problems(b, req.x, req.split, req.series, facet=req.facet)
            if problems:
                raise ListQueryError(problems)
            req, meta = cmp.chart_request(req, compare_measures(b))
        weekly = req.x.bucket == "week" or any(w.bucket == "week" for w in req.within)
        start = week_start(session, user_id, req.scenario_id) if weekly else "Pazartesi"
        ws = week_start_index(start)
        leaves = repo.fetch_rows(session, chart_query.query(b, req, ws))
        # Benzersiz say (K-179): seri başına ek sorgu
        distinct = {s.id: repo.fetch_rows(session, chart_query.distinct_query(b, req, s, ws)) for s in req.series if s.fn == "distinct"}
        try:
            out = chart_query.assemble(b, req, leaves, start, distinct)
        except chart_query.TooManyPeriods as exc:
            raise AppError("too_many_periods", chart_query.TOO_MANY_PERIODS, 422) from exc
        if meta:
            out["series"] = [{**s, "compare": meta[s["id"]]} if s["id"] in meta else s for s in out["series"]]
        return {**out, "x": {**out["x"], "values": [{**v, "key": _json(v["key"])} for v in out["x"]["values"]]}}
    return _run(session, work)


def pivot(session: Session | None, defn: ListDefinition, req: PivotRequest, role: str | None = None, user_id: int | None = None,
          unlimited: bool = False) -> dict:
    """Pivot (K-183): listeyle aynı filtre, versiyon ve satır kapsamı. Satırlar parça parça; toplamlar kayıtlardan, veritabanında.
    unlimited: dışa aktarım büyük parçalarla okur (ListChunkSize sınırı ekranın isteği içindir)."""
    def work(req=req):
        b = _builder(session, defn, role, user_id, req)
        problems = pivot_query.problems(b, req.rows, req.columns, req.values, req.sort.by, header_rules=req.header_rules)
        if problems:
            raise ListQueryError(problems)
        apply_selection(session, b, req.chart_selection, user_id)
        weekly = any(a.bucket == "week" for a in (*req.rows, *req.columns))
        start = week_start(session, user_id, req.scenario_id) if weekly else "Pazartesi"
        chunk = repo.read_chunk_size(session)
        if (req.limit or chunk) > chunk and not unlimited:
            raise ListQueryError([{"field": "body.limit", "problem": f"En çok {chunk} satır istenebilir (ListChunkSize)"}])
        meta = {}
        if req.compare is not None:  # karşılaştırma (K-225): her değer A · B · Fark · Fark %
            req, meta = cmp.pivot_request(req, compare_measures(b))
        p = pivot_query.Pivot(b, req.model_copy(update={"limit": req.limit or chunk}), week_start_index(start))
        try:
            leaf_columns = repo.fetch_rows(session, p.columns_query()) if req.columns else []
            columns = p.columns(p.leaf_columns(leaf_columns))
        except pivot_query.PivotTooLarge as exc:
            raise AppError("pivot_too_large", str(exc), 422) from exc
        except chart_query.TooManyPeriods as exc:
            raise AppError("too_many_periods", chart_query.TOO_MANY_PERIODS, 422) from exc
        rows = repo.fetch_rows(session, p.rows_query())
        cells = repo.fetch_rows(session, p.cells_query()) if rows else []
        row_count = int(rows[0]["cnt"]) if rows else repo.fetch_count(session, p.count_query())
        units = repo.read_unit_decimals(session) if p.unit_of else {}
        return {"row_fields": pivot_query.axis_info(b, req.rows), "column_fields": pivot_query.axis_info(b, req.columns),
                "columns": [{**c, "key": [_json(k) for k in c["key"]]} for c in columns],
                "values": [{**v, "compare": meta[v["id"]]} if v["id"] in meta else v for v in p.value_info()],
                "rows": p.assemble(columns, rows, cells, units, _json), "offset": req.offset, "row_count": row_count, "week_start": start}
    return _run(session, work)


def points(session: Session | None, defn: ListDefinition, req: PointsRequest, role: str | None = None, user_id: int | None = None) -> dict:
    """Dağılım grafiğinin noktaları (K-179): listeyle aynı filtre, versiyon ve satır kapsamı; en çok `limit` nokta, aşımda eşit aralıklı örnekleme.
    Bir eksendeki alanın birimi karışıksa nokta dönmez."""
    def work():
        b = _builder(session, defn, role, user_id, req)
        info = chart_query.points_summary(b, req, repo.fetch_rows(session, chart_query.points_summary_query(b, req)))
        found = [] if any(info["mixed_units"].values()) or not info["rows"] else repo.fetch_rows(session, chart_query.points_query(b, req, info["rows"]))
        out = chart_query.assemble_points(req, info, found)
        if out["colors"]:
            out["colors"]["values"] = [{**v, "key": _json(v["key"])} for v in out["colors"]["values"]]
        return {**out, "label_field": chart_query.label_field(b)}
    return _run(session, work)
