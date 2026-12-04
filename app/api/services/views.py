"""Kayıtlı görünümler (K-89, docs/08 "Görünümler").

İçerik kaydederken liste tanımına göre doğrulanır; açılırken artık olmayan alanlar atılır ve uyarı döner.
Şirket Standart'ı (K-162): Standart'ı System owner ve Admin kaydeder, kendi varsayılanını seçmemiş herkese açılır; sonradan listeye eklenen alan
ürünün varsayılanına göre gelir (kaydedildiği andaki alan listesi `KnownFields`).
Yalnız sahibi değiştirir ya da siler; paylaşılanı şimdilik herkes görür (rol kuralı 2.2). Kullanıcı A-36 gereği
şimdilik user_id ile gelir.
Kapsam (K-208): Gantt ekranının görünümleri satır tablosunun görünümleridir ama ayrı kapsamdadır (`?scope=gantt`; anahtar `<liste>#gantt`): tablonun
kendi ekranındaki görünümler, Standart ve varsayılan seçimi Gantt ekranını etkilemez. Görünümün Gantt ayarı (`gantt`) kutu kaynaklarının alanlarıyla
doğrulanır ve açılışta temizlenir (`services/gantt.py`).
"""
import json
from datetime import date, timezone

from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from ..errors import DB_UNAVAILABLE, AppError
from ..lists.definition import ListDefinition, field_title
from ..lists import chart as chart_query, compare as cmp, pivot as pivot_query, presets, relations
from ..lists.query import Builder, ListQueryError
from ..lists.request import (AbovePane, 
    PIVOT_VALUE_WIDTH, AggSpec, ChartDefinition, CompareSpec, DefaultViewRequest, FilterItem, FormatRule, PivotDefinition, StandardUpdate, SummaryCard, ViewCreate, ViewDefinition, ViewPresetUpdate, ViewUpdate,
)
from ..repositories import audit, presets as preset_repo, views as repo
from ..permissions import ADMIN, SYSTEM_OWNER, Access, allows
from . import authz, gantt as gantt_service, lists as list_service, screen_tabs
from .auth import CurrentUser

# Paylaşılan görünüm başkasını etkiler, iz bırakır; kişisel görünüm ve varsayılan seçimi bırakmaz (K-108).
SHARED_CREATED = "Paylaşılan görünüm oluşturuldu"
SHARED_CHANGED = "Paylaşılan görünüm değiştirildi"
SHARED_DELETED = "Paylaşılan görünüm silindi"
VIEW_OBJECT = "TableView"
STANDARD_CHANGED = "Standart görünüm değiştirildi"
STANDARD_RESET = "Standart görünüm ürün hâline döndü"
STANDARD_EDITORS = (SYSTEM_OWNER, ADMIN)
STANDARD_FORBIDDEN = "Standart görünümü yalnız System owner ve Admin değiştirebilir."
PRESET_OBJECT = "ViewPreset"
PRESET_CHANGED = "Hazır görünüm değiştirildi"
PRESET_RESET = "Hazır görünüm ürün hâline döndü"       # AuditLog.Action en çok 40
PRESET_FORBIDDEN = "Hazır görünümü yalnız System owner değiştirebilir."
CARD_FUNCTION = 107   # Özet kart yönetimi (K-222)
CARDS_FORBIDDEN = "Özet kartlarını yalnız Admin ve System owner şirket görünümlerinde değiştirebilir."


def _scope_ok(defn: ListDefinition, scope: str, session: Session | None = None) -> bool:
    """`gantt` (Planlama › Gantt) Gantt'ı olan satır listelerinde; eklenen sekmenin kapsamı (`sekme-<id>`, K-223) sekme veritabanında ve listesi bu
    liste olduğunda; öteki kapsamlar kayıtlı listelerinde (K-213, `lists/presets.py`)."""
    if scope == presets.GANTT_SCOPE:
        return gantt_service.has_gantt(defn.name)
    if presets.is_tab_scope(scope):
        return session is not None and screen_tabs.tab_list(session, int(scope.split("-", 1)[1])) == defn.name
    return defn.name in presets.SCOPES.get(scope, ())


def key_of(defn: ListDefinition, scope: str | None, session: Session | None = None) -> str:
    """Görünümlerin saklandığı anahtar: liste adı, kapsamlıysa `<liste>#<kapsam>` (K-208, K-213, K-223)."""
    if scope is None:
        return defn.name
    if not _scope_ok(defn, scope, session):
        raise AppError("validation", "Girilen bilgiler geçersiz.", 422, [{"field": "scope", "problem": "Bu tablo için geçersiz görünüm kapsamı."}])
    return f"{defn.name}#{scope}"



def _related(*definitions) -> list[str]:
    """Görünüm tanımlarında geçen ilişkili alan adları (K-182); tanım JSON metni, sözlük ya da model olabilir."""
    names: dict[str, None] = {}
    for d in definitions:
        if d is None:
            continue
        data = json.loads(d) if isinstance(d, str) else d.model_dump(mode="json", by_alias=True, exclude_none=True) if hasattr(d, "model_dump") else d
        names.update(dict.fromkeys(relations.scan(data)))
    return list(names)


def _compared(*definitions) -> bool:
    """Görünüm tanımlarından biri karşılaştırma kipinde mi (K-225): o zaman sanal alanlar (A · B · Fark · Fark %) da tanınır."""
    for d in definitions:
        data = json.loads(d) if isinstance(d, str) else d.model_dump(mode="json", exclude_none=True) if hasattr(d, "model_dump") else d
        if isinstance(data, dict) and data.get("compare"):
            return True
    return False


def _builder(session: Session, defn: ListDefinition, *definitions) -> Builder:
    """Yalnız alan ve filtre doğrulaması için (veri okunmaz; versiyon ve tarih önemsiz). definitions: ilişkili alanları tanınacak görünüm
    tanımları; sınır burada denetlenmez (görünüm listesi birleşimdir), kaydederken `_problems` denetler."""
    if cmp.comparable(defn) and _compared(*definitions):  # karşılaştırma kipinin sanal alanları (K-225), iskelet kaynakla
        defn = cmp.static_definition(defn, list_service.list_labels(session, defn))
    calc_extra, calc_related = list_service.calc_args(session, defn, everything=True)  # hesaplanan alanlar tanınır (K-221)
    related = list(dict.fromkeys([*_related(*definitions), *calc_related])) if defn.related_table else []
    return Builder(defn, list_service.list_labels(session, defn), version=0, today=date.today(), related=related,
                   labels_of=list_service.labels_of(session), related_limit=False, **calc_extra)


def _problems(b: Builder, d: ViewDefinition) -> list[dict]:
    problems: list[dict] = []
    seen = set()
    for i, c in enumerate(d.columns):
        if c.field not in b.columns:
            problems.append({"field": f"definition.columns.{i}.field", "problem": f"Bilinmeyen alan: {c.field}"})
        elif c.field in seen:
            problems.append({"field": f"definition.columns.{i}.field", "problem": f"Alan iki kez: {c.field}"})
        seen.add(c.field)
    if d.pinned > len(d.columns):
        problems.append({"field": "definition.pinned", "problem": "Sabit kolon sayısı kolon sayısını aşamaz"})
    for name, check in (("sort", lambda: b.order_by(d.sort)), ("filters", lambda: b.where(d.filters))):
        try:
            if getattr(d, name):
                check()
        except ListQueryError as exc:
            problems += [{**p, "field": f"definition.{p['field']}"} for p in exc.details]
    for i, f in enumerate(d.group_by):
        if f not in b.columns or d.group_by.index(f) != i:
            problems.append({"field": f"definition.group_by.{i}", "problem": f"Geçersiz gruplama alanı: {f}"})
    try:
        b.aggregate_specs(None, d.aggregates, "definition.aggregates")
    except ListQueryError as exc:
        problems += exc.details
    try:
        b.rule_columns(d.rules, "definition.rules")  # koşullu biçim (K-95)
    except ListQueryError as exc:
        problems += exc.details
    if len({r.id for r in d.rules}) != len(d.rules):
        problems.append({"field": "definition.rules", "problem": "Kural kimlikleri tekil olmalı"})
    if d.chart is not None:  # tablonun grafiği (K-178)
        problems += chart_query.problems(b, d.chart.x, d.chart.split, d.chart.series, "definition.chart.", d.chart.facet)
        if d.chart.kind in ("pie", "donut") and d.chart.x.bucket is not None:  # pasta ve halka yalnız kategori ekseninde (K-179)
            problems.append({"field": "definition.chart.kind", "problem": "Pasta ve halka yalnız kategori ekseninde çizilir"})
        if d.chart.kind == "scatter" and d.chart.scatter is None:
            problems.append({"field": "definition.chart.scatter", "problem": "Dağılımın alanları seçilmeli"})
        if d.chart.scatter is not None:
            problems += chart_query.scatter_problems(b, d.chart.scatter, "definition.chart.scatter.")
        ids = {s.id for s in d.chart.series}
        for i, line in enumerate(d.chart.ref_lines):
            if line.kind == "value" and line.value is None:
                problems.append({"field": f"definition.chart.ref_lines.{i}.value", "problem": "Değer girilmeli"})
            elif line.kind != "value" and line.series not in ids:
                problems.append({"field": f"definition.chart.ref_lines.{i}.series", "problem": "Seri seçilmeli"})
    if d.pivot is not None:  # pivot (K-183): pivot ucuyla aynı doğrulama
        problems += pivot_query.problems(b, d.pivot.rows, d.pivot.columns, d.pivot.values, d.pivot.sort.by, "definition.pivot.",
                                         d.pivot.header_rules)
    try:
        b.measure_specs(d.cards, "definition.cards")  # özet kartları (K-222): toplam ucunun `measures` kuralları
    except ListQueryError as exc:
        problems += exc.details
    problems += _second_problems(b, d.cards, "definition.cards")
    if d.compare is not None:  # karşılaştırma kipi (K-225)
        found = cmp.problem(b.defn, d.compare)
        if found:
            problems.append({"field": "definition.compare", "problem": found})
        for f in d.compare.good:
            if f not in b.columns:
                problems.append({"field": f"definition.compare.good.{f}", "problem": f"Bilinmeyen alan: {f}"})
    return problems


def _clean_compare(b: Builder, raw, warnings: list[str], session: Session | None) -> dict | None:
    """Kayıtlı karşılaştırma ayarı (K-225): liste artık karşılaştırılamıyorsa ya da senaryo yoksa kip kapanır; iyi yönde kalkan alan atılır."""
    try:
        spec = CompareSpec.model_validate(raw)
    except ValidationError:
        spec = None
    if spec is None or cmp.problem(b.defn, spec):
        warnings.append("Karşılaştırma ayarı artık geçerli değil; karşılaştırma kapatıldı.")
        return None
    if spec.kind == "scenario" and session is not None:
        from app.params import scenarios
        try:
            scenarios.get(session, spec.scenario_id)
        except scenarios.ScenarioError:
            warnings.append("Karşılaştırılan senaryo artık yok; karşılaştırma kapatıldı.")
            return None
    out: dict = {"kind": spec.kind, **({"scenario_id": spec.scenario_id} if spec.kind == "scenario" else {})}
    good = {f: g for f, g in spec.good.items() if f in b.columns}
    if good:
        out["good"] = good
    return out


def _clean_cards(b: Builder, raw, gone, warnings: list[str]) -> list[dict]:
    """Kayıtlı özet kartları bugünkü listeye uydurulur (K-222): alanı ya da ağırlığı kalkan kart atılır (uyarı); geçersiz kart atılır."""
    kept: list[dict] = []
    for item in raw if isinstance(raw, list) else []:
        try:
            card = SummaryCard.model_validate(item)
        except ValidationError:
            warnings.append("Bir özet kart artık geçerli değil; görünümden çıkarıldı.")
            continue
        lost = [f for f in (card.field, card.weight) if f and f not in b.columns]
        if lost:
            name = card.title or (b.columns.get(card.field) or {}).get("label") or card.field
            msg = f"'{name}' özet kartının alanı artık listede yok; görünümden çıkarıldı."
            if msg not in warnings:
                warnings.append(msg)
            continue
        try:
            b.measure_specs([*(SummaryCard.model_validate(k) for k in kept), card])
            if _second_problems(b, [card], "cards"):
                raise ListQueryError([])
        except ListQueryError:
            warnings.append(f"'{card.title or b.columns[card.field]['label']}' özet kartı artık geçerli değil; görünümden çıkarıldı.")
            continue
        kept.append(_card_data(card))
    return kept


def _second_problems(b: Builder, cards, where: str) -> list[dict]:
    """Kartın ikinci değeri (alt bilgi; demo düzeltmesi K-222): değerle aynı kurallar (alan, yöntem, ağırlık)."""
    problems: list[dict] = []
    for i, card in enumerate(cards):
        second = card.second()
        if second is None:
            continue
        try:
            b.measure_specs([second], f"{where}.{i}.footer")
        except ListQueryError as exc:
            problems += [{**p, "field": p["field"].replace(f"{where}.{i}.footer.0.", f"{where}.{i}.footer.")} for p in exc.details]
    return problems


def _card_data(card: SummaryCard) -> dict:
    """Saklanan biçim: boş anahtarlar ve boş kural listesi yazılmaz."""
    data = card.model_dump(mode="json", exclude_none=True)
    if not data.get("rules"):
        data.pop("rules", None)
    return data


def _clean_pivot(b: Builder, raw, gone, warnings: list[str]) -> dict | None:
    """Kayıtlı pivot bugünkü listeye uydurulur (K-183): alanı kalkan satır, sütun ve değer atılır; satır alanı ya da değer kalmazsa pivot atılır."""
    try:
        pivot = PivotDefinition.model_validate(raw)
    except ValidationError:
        warnings.append("Pivot artık geçerli değil; görünümden çıkarıldı.")
        return None
    data = pivot.model_dump(mode="json", exclude_none=True)
    dropped = False

    def keep(field: str | None) -> bool:
        nonlocal dropped
        if field is None or field in b.columns:
            return True
        gone(field)
        dropped = True
        return False

    data["rows"] = [a for a in data["rows"] if keep(a["field"])]
    data["columns"] = [a for a in data["columns"] if keep(a["field"])]
    data["values"] = [v for v in data["values"] if keep(v.get("field")) and keep(v.get("weight"))]
    ids = {v["id"] for v in data["values"] if v.get("kind", "field") == "field"}
    data["values"] = [v for v in data["values"] if v.get("kind", "field") == "field" or (v.get("a") in ids and v.get("b") in ids)]  # işleneni giden hesaplanan değer
    for v in data["values"]:  # varsayılan anahtarlar saklanmış içerikte taşınmaz
        for key, default in (("kind", "field"), ("percent", False), ("rules", []), ("rules_on_totals", False)):
            if v.get(key) == default:
                v.pop(key, None)
        if v.get("kind") == "calc":
            v.pop("fn", None)  # hesaplanan değerin hesaplaması yoktur
        for rule in v.get("rules", []):
            rule["format"] = {k: x for k, x in rule["format"].items() if x not in (None, False)}
        if "format" in v:  # satır biçimi (K-186): boş biçim saklanmaz; ikon satır biçiminde yoktur
            v["format"] = {k: x for k, x in v["format"].items() if x not in (None, False) and k in ("fill", "color", "bold")}
            if not v["format"]:
                v.pop("format")
    # başlıklar kalın ve satır başlığı kuralları (K-220): varsayılan saklanmaz; değeri ya da satır alanı pivottan çıkan kural atılır
    if not any(data.get("bold", {}).values()):
        data.pop("bold", None)
    value_ids, row_fields = {v["id"] for v in data["values"]}, {a["field"] for a in data["rows"]}
    data["header_rules"] = [r for r in data.get("header_rules", [])
                            if (r["value"] in value_ids if r["on"] == "value" else r.get("field") in row_fields)]
    for rule in data["header_rules"]:
        rule["format"] = {k: x for k, x in rule["format"].items() if x not in (None, False)}
        rule.pop("field" if rule["on"] == "value" else "value", None)   # yalnız bakılan anahtar
        rule["targets"] = [f for f in rule.get("targets", []) if f in row_fields]   # boyanan satır alanları: pivottan çıkan düşer
        if not rule["targets"]:
            rule.pop("targets")   # varsayılan (değer kuralında en içteki, satır alanı kuralında alanın kendisi)
        if "from_" in rule["condition"]:   # tarih aralığının anahtarı istekteki adıyla ("from")
            rule["condition"]["from"] = rule["condition"].pop("from_")
    if not data["header_rules"]:
        data.pop("header_rules")
    known = {a["field"] for a in data["rows"]} | {PIVOT_VALUE_WIDTH}
    data["widths"] = {k: w for k, w in data.get("widths", {}).items() if k in known}  # alanı kalkan kolonun genişliği atılır
    if not data["widths"]:
        data.pop("widths")
    if data["sort"]["by"] != "name" and data["sort"]["by"] not in {v["id"] for v in data["values"]}:
        data["sort"] = {"by": "name", "dir": "asc"}
    if dropped and (not data["rows"] or not data["values"]):
        warnings.append("Pivot görünümünün alanları artık listede yok; pivot görünümden çıkarıldı.")
        return None
    cleaned = PivotDefinition.model_validate(data)
    if pivot_query.problems(b, cleaned.rows, cleaned.columns, cleaned.values, cleaned.sort.by, header_rules=cleaned.header_rules):
        warnings.append("Pivot artık geçerli değil; görünümden çıkarıldı.")
        return None
    return data


def _clean_chart(b: Builder, raw, gone, warnings: list[str]) -> dict | None:
    """Kayıtlı grafik bugünkü listeye uydurulur (K-178): alanı kalkan seri ve kırılım atılır; yatay eksen ya da bütün seriler gittiyse grafik atılır."""
    try:
        chart = ChartDefinition.model_validate(raw)
    except ValidationError:
        warnings.append("Grafik artık geçerli değil; görünümden çıkarıldı.")
        return None
    data = chart.model_dump(mode="json")
    series = []
    for s in data["series"]:
        if s["fn"] == "count" or s["field"] in b.columns:
            series.append(s)
        else:
            gone(s["field"])
    if data["split"] is not None and data["split"] not in b.columns:
        gone(data["split"])
        data["split"] = None
    if data["x"]["field"] not in b.columns:
        gone(data["x"]["field"])
        series = []
    if data["facet"] is not None and data["facet"] not in b.columns:
        gone(data["facet"])
        data["facet"] = None
    sc = data["scatter"]
    if sc is not None:
        if sc["color"] is not None and sc["color"] not in b.columns:
            gone(sc["color"])
            sc["color"] = None
        lost = [f for f in (sc["x"], sc["y"]) if f not in b.columns]
        if lost:  # dağılımın ekseni gitti: grafik çubuk ve çizgiye döner
            for f in lost:
                gone(f)
            data["scatter"] = None
            if data["kind"] == "scatter":
                data["kind"] = "xy"
    if not series:
        warnings.append("Grafiğin alanları artık listede yok; grafik görünümden çıkarıldı.")
        return None
    kept = {s["id"] for s in series}
    data["series"] = series
    data["ref_lines"] = [r for r in data["ref_lines"] if r["kind"] == "value" or r["series"] in kept]
    try:
        check = ChartDefinition.model_validate(data)
        if chart_query.problems(b, check.x, check.split, check.series, facet=check.facet):
            raise ValueError
    except (ValidationError, ValueError):
        warnings.append("Grafik artık geçerli değil; görünümden çıkarıldı.")
        return None
    return data


def _clean(b: Builder, raw: str, session: Session | None = None) -> tuple[dict, list[str]]:
    """Kayıtlı içerik bugünkü liste tanımına uydurulur; atılan her parça için uyarı (K-89)."""
    data = json.loads(raw)
    warnings: list[str] = []

    def title(field: str) -> str:
        return b.columns[field]["label"] if field in b.columns else field_title(b.defn, field)

    def gone(field: str):
        msg = f"'{title(field)}' artık listede yok; görünümden çıkarıldı."
        if msg not in warnings:
            warnings.append(msg)

    def known(items: list, field_of) -> list:
        kept = []
        for item in items:
            if field_of(item) in b.columns:
                kept.append(item)
            else:
                gone(field_of(item))
        return kept

    columns = known(data.get("columns", []), lambda c: c.get("field"))
    if not columns:
        columns = [{"field": f, "width": None} for f, c in b.columns.items() if c["default_visible"]]
    sort = known(data.get("sort", []), lambda s: s.get("field"))
    filters = []
    for f in data.get("filters", []):
        try:
            b.where([FilterItem.model_validate(f)])
            filters.append(f)
        except (ListQueryError, ValidationError):
            if f.get("field") in b.columns:
                warnings.append(f"'{title(f.get('field'))}' filtresi artık geçerli değil; görünümden çıkarıldı.")
            else:
                gone(f.get("field"))
    group_by = known(data.get("group_by", []), lambda g: g)
    aggregates = {}
    for f, spec in (data.get("aggregates") or {}).items():
        try:
            b.aggregate_specs(None, {f: AggSpec.model_validate(spec)})
            aggregates[f] = spec
        except (ListQueryError, ValidationError):
            if f in b.columns:
                warnings.append(f"'{title(f)}' ara toplamı artık geçerli değil; görünümden çıkarıldı.")
            else:
                gone(f)
    rules = []
    for r in data.get("rules") or []:
        try:
            b.rule_columns([FormatRule.model_validate(r)])
            rules.append(r)
        except (ListQueryError, ValidationError):
            missing = [f for f in (r.get("field"), r.get("condition_field"), (r.get("condition") or {}).get("field_ref")) if f and f not in b.columns]
            for f in missing:
                gone(f)
            if not missing:
                warnings.append(f"'{title(r.get('field'))}' biçim kuralı artık geçerli değil; görünümden çıkarıldı.")
    definition = {"v": 1, "columns": columns, "pinned": min(int(data.get("pinned", 0)), len(columns)),
                  "sort": sort, "filters": filters, "group_by": group_by, "aggregates": aggregates, "rules": rules}
    if data.get("chart"):  # anahtar yoksa grafik kapalı (eski görünümler değişmeden okunur)
        chart = _clean_chart(b, data["chart"], gone, warnings)
        if chart is not None:
            definition["chart"] = chart
    if data.get("pivot"):  # anahtar yoksa pivot kurulmamış (eski görünümler değişmeden okunur)
        pivot = _clean_pivot(b, data["pivot"], gone, warnings)
        if pivot is not None:
            definition["pivot"] = pivot
    if data.get("gantt") and session is not None:  # Gantt görünüm kipi (K-208); anahtar yoksa Gantt kurulmamış
        gantt = gantt_service.clean_definition(session, b, data["gantt"], warnings)
        if gantt is not None:
            definition["gantt"] = gantt
    if data.get("totals") is True:  # toplam satırı (K-210); kapalıyken anahtar yok
        definition["totals"] = True
    if data.get("tree"):  # ağaç kipi (K-214): listede tanımlı çift değilse atılır
        if any(t["id"] == data["tree"] for t in b.defn.trees):
            definition["tree"] = data["tree"]
        else:
            warnings.append("Ağaç görünümünün alan çifti artık yok; düz tabloya dönüldü.")
    if data.get("compare"):  # karşılaştırma kipi (K-225); kapalıyken anahtar yok
        found = _clean_compare(b, data["compare"], warnings, session)
        if found is not None:   # kip kapalıyken karşılaştırma görseli saklı kalır, çubuk ve çizgi çizilir (docs/12)
            definition["compare"] = found
    if data.get("cards"):  # özet kartları (K-222); kartsızken anahtar yok
        cards = _clean_cards(b, data["cards"], gone, warnings)
        if cards:
            definition["cards"] = cards
    if data.get("above"):  # tablonun üstündeki bölme (K-188); bozuksa atılır
        try:
            definition["above"] = AbovePane.model_validate(data["above"]).model_dump(mode="json")
        except ValidationError:
            pass
    return definition, warnings


def _dump(d: ViewDefinition) -> str:
    data = d.model_dump(mode="json", by_alias=True, exclude_none=True)
    if not data.get("totals"):  # toplam satırı yalnız açıksa saklanır (K-210)
        data.pop("totals", None)
    if data.get("cards"):  # özet kartları (K-222): kartsızken saklanmaz
        data["cards"] = [_card_data(c) for c in d.cards]
    else:
        data.pop("cards", None)
    return json.dumps(data, ensure_ascii=False)


# --- özet kartları ve şirket görünümleri (K-222, S-8 A) ------------------------------------------------------------------------------------
def _card_key(cards) -> str:
    """Karşılaştırma için kararlı biçim (model ya da saklı sözlük)."""
    return json.dumps([_card_data(c if isinstance(c, SummaryCard) else SummaryCard.model_validate(c)) for c in cards],
                      ensure_ascii=False, sort_keys=True)


def _card_editor(user: CurrentUser) -> bool:
    return allows(user.role, CARD_FUNCTION, Access.WRITE)


def _visible_cards(session: Session, defn: ListDefinition, key: str, user: CurrentUser) -> set[str]:
    """Kullanıcının görebildiği görünümlerin kartları (açılıştaki temizlenmiş hâliyle): Standart, hazır görünümler, kendi ve paylaşılan görünümler."""
    rows = repo.list_views(session, key, user.id)
    standard = repo.get_standard(session, key)
    preset_data = [_preset_data(session, p, user.id)[0] for p in presets.listed(key)]
    raws = [r["Definition"] for r in rows] + ([standard["Definition"]] if standard else []) + [json.dumps(p, ensure_ascii=False) for p in preset_data]
    b = _builder(session, defn, *raws)
    found = set()
    for raw in raws:
        cards = _clean(b, raw, session)[0].get("cards")
        if cards:
            found.add(_card_key(cards))
    return found


def _guard_new_cards(session: Session, defn: ListDefinition, key: str, user: CurrentUser, d: ViewDefinition, shared: bool) -> None:
    """Yeni görünüm (K-222): kişisel görünüm ve 107 yazma yetkisi olmayan kullanıcı yalnız görebildiği bir görünümün kartlarını aynen taşır (kopya,
    canlı bağ yok); başka kartlar 403. Admin de kişisel görünüme kart koyamaz (demo düzeltmesi); paylaşılan yeni görünümde 107 yazma yetkisi yeter."""
    if not d.cards or (shared and _card_editor(user)):
        return
    if _card_key(d.cards) not in _visible_cards(session, defn, key, user):
        authz.record_denial(user, CARD_FUNCTION, Access.WRITE, {"list": defn.name, "reason": "Özet kartları"})
        raise AppError("view_cards_forbidden", CARDS_FORBIDDEN, 403)


def _kept_cards(b: Builder, row: dict, user: CurrentUser, d: ViewDefinition, shared: bool, session: Session) -> ViewDefinition:
    """Kayıtlı görünümü değiştirme (K-222): kartları yalnız 107 yazma yetkisi olan sahip, görünüm paylaşılanken değiştirir; öteki durumda saklı
    kartlar (açılıştaki temizlenmiş hâliyle) kalır, gövdedeki kartlar yok sayılır."""
    if shared and _card_editor(user):
        return d
    stored = _clean(b, row["Definition"], session)[0].get("cards") or []
    return d.model_copy(update={"cards": [SummaryCard.model_validate(c) for c in stored]})


def _out(b: Builder, row: dict, user_id: int, session: Session | None = None) -> dict:
    definition, warnings = _clean(b, row["Definition"], session)
    return {
        "id": row["Id"], "name": row["Name"], "owner_user_id": row["OwnerUserId"], "owner_name": row["OwnerName"],
        "is_shared": bool(row["IsShared"]), "is_owner": row["OwnerUserId"] == user_id,
        "updated_at": row["UpdatedAt"].replace(tzinfo=timezone.utc).isoformat(timespec="seconds"),
        "definition": definition, "warnings": warnings,
    }


def _standard_out(b: Builder, row: dict | None, session: Session | None = None) -> dict | None:
    """Şirket Standart'ı bugünkü listeye uyarlanır: kalkan alan atılır (uyarı), sonradan eklenen alan ürünün varsayılanına göre sona eklenir."""
    if row is None:
        return None
    definition, warnings = _clean(b, row["Definition"], session)
    known = set(json.loads(row["KnownFields"] or "[]"))
    present = {c["field"] for c in definition["columns"]}
    definition["columns"] += [{"field": f, "width": None} for f, c in b.columns.items() if c["default_visible"] and f not in known and f not in present]
    return {"definition": definition, "warnings": warnings, "updated_by_name": row["UpdatedByName"],
            "updated_at": row["UpdatedAt"].replace(tzinfo=timezone.utc).isoformat(timespec="seconds")}


def _ensure_editor(user: CurrentUser, defn: ListDefinition) -> None:
    if user.role not in STANDARD_EDITORS:
        authz.record_denial(user, defn.function, Access.WRITE, {"list": defn.name, "reason": "Standart görünüm"})
        raise AppError("view_standard_forbidden", STANDARD_FORBIDDEN, 403)


def _run(session: Session | None, user_id: int, work):
    if session is None:
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503)
    try:
        if not repo.user_exists(session, user_id):
            raise AppError("user_not_found", "Kullanıcı bulunamadı.", 404)
        return work()
    except IntegrityError as exc:
        session.rollback()
        raise AppError("view_name_taken", "Bu adda bir görünümünüz zaten var.", 409) from exc
    except DBAPIError as exc:
        session.rollback()
        raise AppError("database_unavailable", DB_UNAVAILABLE, 503) from exc


def _validated(b: Builder, d: ViewDefinition, session: Session | None = None) -> ViewDefinition:
    problems = _problems(b, d)
    if d.gantt is not None and session is not None:  # Gantt ayarı (K-208): satır alanları ve kutu kaynaklarının alanları
        problems += gantt_service.definition_problems(session, b, d.gantt, "definition.gantt.")
    if b.defn.related_table:  # ilişkili alan ve birleştirme sınırı (K-182)
        limit = relations.limit_problem(b.defn, _related(d))
        if limit:
            problems.append({"field": "definition.columns", "problem": limit})
    if problems:
        raise AppError("validation", "Girilen bilgiler geçersiz.", 422, problems)
    return d


def _owned(session: Session, defn: ListDefinition, view_id: int, user: CurrentUser, key: str) -> dict:
    """Nesne bağlamı (K-100): görünümü yalnız sahibi değiştirir ve siler; diğerleri salt okunur görür."""
    row = repo.get_view(session, key, view_id)
    if row is None:
        raise AppError("view_not_found", "Görünüm bulunamadı.", 404)
    authz.ensure_owner(user, row["OwnerUserId"], defn.function, "view_not_owner", "Bu görünümü",
                       {"list": defn.name, "view_id": view_id})
    return row


def list_views(session: Session | None, defn: ListDefinition, user_id: int, role: str | None = None, scope: str | None = None) -> dict:
    key = key_of(defn, scope, session)

    def work():
        rows = repo.list_views(session, key, user_id)
        standard = repo.get_standard(session, key)
        b = _builder(session, defn, *(r["Definition"] for r in rows), standard["Definition"] if standard else None)
        views = [_out(b, r, user_id, session) for r in rows]
        default = repo.read_default(session, user_id, key)
        return {"views": views, "default_view_id": default if any(v["id"] == default for v in views) else None,
                "standard": _standard_out(b, standard, session), "can_edit_standard": role in STANDARD_EDITORS,
                # hazır görünümler (K-213): kapsamın seçicisinin başında, sırasıyla; kullanıcının varsayılanı yoksa ilki açılır
                "presets": [_preset_out(session, defn, p, user_id) for p in presets.listed(key)], "can_edit_presets": role == SYSTEM_OWNER,
                # Görünümlerin kullandığı ilişkili alanların kolon bilgisi (K-182): tablo açılırken ek istek gerekmez
                "related_columns": [c for c in b.columns.values() if c.get("related")]}
    return _run(session, user_id, work)


def create(session: Session | None, defn: ListDefinition, user: CurrentUser, body: ViewCreate, scope: str | None = None) -> dict:
    key = key_of(defn, scope, session)
    user_id = user.id

    def work():
        b = _builder(session, defn, body.definition)
        d = _validated(b, body.definition, session)
        _guard_new_cards(session, defn, key, user, d, body.is_shared)  # özet kartları yalnız şirket görünümünde tanımlanır (K-222)
        now = repo.now(session)
        view_id = repo.insert_view(session, {
            "ListName": key, "OwnerUserId": user_id, "Name": body.name.strip(), "IsShared": body.is_shared,
            "Definition": _dump(d), "CreatedAt": now, "UpdatedAt": now})
        if body.is_shared:
            audit.write_audit(session, SHARED_CREATED, user_id, VIEW_OBJECT, f"{key} #{view_id}",
                              {"Name": body.name.strip(), "IsShared": True})
        session.commit()
        return _out(b, repo.get_view(session, key, view_id), user_id, session)
    return _run(session, user_id, work)


def update(session: Session | None, defn: ListDefinition, user: CurrentUser, view_id: int, body: ViewUpdate, scope: str | None = None) -> dict:
    user_id = user.id
    key = key_of(defn, scope, session)

    def work():
        row = _owned(session, defn, view_id, user, key)
        b = _builder(session, defn, row["Definition"], body.definition)
        values = {"UpdatedAt": repo.now(session)}
        if body.name is not None:
            values["Name"] = body.name.strip()
        if body.is_shared is not None:
            values["IsShared"] = body.is_shared
        if body.definition is not None:
            shared = bool(values.get("IsShared", row["IsShared"]))
            values["Definition"] = _dump(_kept_cards(b, row, user, _validated(b, body.definition, session), shared, session))
        repo.update_view(session, view_id, values)
        if row["IsShared"] or values.get("IsShared"):
            new = {k: v for k, v in values.items() if k in ("Name", "IsShared") and v != row[k]}
            if "Definition" in values and values["Definition"] != row["Definition"]:
                new["Definition"] = "değişti"
            if new:
                audit.write_audit(session, SHARED_CHANGED, user_id, VIEW_OBJECT, f"{key} #{view_id}", new,
                                  {k: row[k] for k in new if k != "Definition"})
        session.commit()
        return _out(b, repo.get_view(session, key, view_id), user_id, session)
    return _run(session, user_id, work)


def delete(session: Session | None, defn: ListDefinition, user: CurrentUser, view_id: int, scope: str | None = None) -> None:
    user_id = user.id
    key = key_of(defn, scope, session)

    def work():
        row = _owned(session, defn, view_id, user, key)
        repo.delete_view(session, view_id)
        if row["IsShared"]:
            audit.write_audit(session, SHARED_DELETED, user_id, VIEW_OBJECT, f"{key} #{view_id}", None,
                              {"Name": row["Name"], "IsShared": True})
        session.commit()
    _run(session, user_id, work)


def save_standard(session: Session | None, defn: ListDefinition, user: CurrentUser, body: StandardUpdate, scope: str | None = None) -> dict:
    """Şirket Standart'ını yazar (K-162); yalnız System owner ve Admin. İz aynı işlemde."""
    key = key_of(defn, scope, session)

    def work():
        _ensure_editor(user, defn)
        b = _builder(session, defn, body.definition)
        d = _validated(b, body.definition, session)
        had = repo.get_standard(session, key) is not None
        repo.save_standard(session, key, _dump(d), json.dumps(list(b.columns), ensure_ascii=False), user.id, repo.now(session))
        audit.write_audit(session, STANDARD_CHANGED, user.id, VIEW_OBJECT, f"{key} · Standart",
                          {"list": defn.name, **({"scope": scope} if scope else {}), "Definition": "değişti" if had else "ilk kez kaydedildi"})
        session.commit()
        return _standard_out(b, repo.get_standard(session, key), session)
    return _run(session, user.id, work)


def reset_standard(session: Session | None, defn: ListDefinition, user: CurrentUser, scope: str | None = None) -> None:
    """Ürün Standart'ına döndür (K-162): şirket Standart'ı silinir."""
    key = key_of(defn, scope, session)

    def work():
        _ensure_editor(user, defn)
        if repo.delete_standard(session, key):
            audit.write_audit(session, STANDARD_RESET, user.id, VIEW_OBJECT, f"{key} · Standart", {"list": defn.name, **({"scope": scope} if scope else {})})
        session.commit()
    _run(session, user.id, work)


# --- hazır görünümler (K-213) -------------------------------------------------------------------------------------------------------------
def _preset_data(session: Session, preset: presets.Preset, user_id: int | None) -> tuple[dict, dict | None]:
    """Hazır görünümün içeriği: System owner'ın düzenlediği ya da ürün varsayılanı. 0087'den kalan satır yalnız Gantt ayarıdır: ürün varsayılanının
    Gantt'ının yerine geçer."""
    product = preset.build(presets.PresetContext(session, gantt_service.scenario_or_none(session, user_id)))
    row = preset_repo.get_preset(session, preset.name)
    if row is None:
        return product, None
    data = json.loads(row["Definition"])
    if "columns" not in data:
        stored = gantt_service.stored_gantt(data)
        data = {**product, "gantt": {**stored, "open": True, "period": None}} if stored else product
    return data, row


def _preset_out(session: Session, defn: ListDefinition, preset: presets.Preset, user_id: int | None) -> dict:
    data, row = _preset_data(session, preset, user_id)
    b = _builder(session, defn, data)
    definition, warnings = _clean(b, json.dumps(data, ensure_ascii=False), session)
    return {"name": preset.name, "title": preset.title, "definition": definition, "edited": row is not None,
            "updated_by_name": row["UpdatedByName"] if row else None,
            "updated_at": row["UpdatedAt"].replace(tzinfo=timezone.utc).isoformat(timespec="seconds") if row else None, "warnings": warnings}


def _preset_of(defn: ListDefinition, user: CurrentUser, name: str, key: str) -> presets.Preset:
    preset = presets.PRESETS.get(name) or presets.tab_preset(defn.name, name)
    if user.role != SYSTEM_OWNER:
        authz.record_denial(user, defn.function, Access.WRITE, {"list": defn.name, "reason": "Hazır görünüm", "preset": preset.title if preset else name})
        raise AppError("view_preset_forbidden", PRESET_FORBIDDEN, 403)
    if preset is None or not preset.listed or preset.key != key:
        raise AppError("view_preset_not_found", "Hazır görünüm bulunamadı.", 404)
    return preset


def save_preset(session: Session | None, defn: ListDefinition, user: CurrentUser, name: str, body: ViewPresetUpdate, scope: str | None = None) -> dict:
    """Hazır görünümü düzenler (yalnız System owner); iz aynı işlemde. Dönüş: hazır görünümün geçerli hâli."""
    key = key_of(defn, scope, session)

    def work():
        preset = _preset_of(defn, user, name, key)
        b = _builder(session, defn, body.definition)
        d = _validated(b, body.definition, session)
        had = preset_repo.get_preset(session, name) is not None
        preset_repo.save_preset(session, name, key, _dump(d), user.id, repo.now(session))
        audit.write_audit(session, PRESET_CHANGED, user.id, PRESET_OBJECT, name,
                          {"preset": preset.title, "list": defn.name, "scope": scope, "Definition": "değişti" if had else "ilk kez düzenlendi"})
        session.commit()
        return _preset_out(session, defn, preset, user.id)
    return _run(session, user.id, work)


def reset_preset(session: Session | None, defn: ListDefinition, user: CurrentUser, name: str, scope: str | None = None) -> dict:
    """Ürün varsayılanına dön: düzenlenmiş hâl silinir (yalnız System owner). Dönüş: ürün varsayılanı."""
    key = key_of(defn, scope, session)

    def work():
        preset = _preset_of(defn, user, name, key)
        if preset_repo.delete_preset(session, name):
            audit.write_audit(session, PRESET_RESET, user.id, PRESET_OBJECT, name, {"preset": preset.title, "list": defn.name, "scope": scope})
        session.commit()
        return _preset_out(session, defn, preset, user.id)
    return _run(session, user.id, work)


def set_default(session: Session | None, defn: ListDefinition, user_id: int, body: DefaultViewRequest, scope: str | None = None) -> dict:
    key = key_of(defn, scope, session)

    def work():
        if body.view_id is not None:
            row = repo.get_view(session, key, body.view_id)
            if row is None or not (row["IsShared"] or row["OwnerUserId"] == user_id):
                raise AppError("view_not_found", "Görünüm bulunamadı.", 404)
        repo.set_default(session, user_id, key, body.view_id)
        session.commit()
        return {"default_view_id": body.view_id}
    return _run(session, user_id, work)
