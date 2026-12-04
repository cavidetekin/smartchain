"""Liste tanımı ve kolon bilgisi (K-87, K-88; docs/08 "Liste sorgusu").

Kolonun etiketi ve değer listesi docs'tan üretilen modelde (`info`), tipi veritabanı tipinden gelir.
"""
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date

import sqlalchemy as sa

from db.dictionary import description, standard_label
from db.models import metadata

ADDITIONAL = re.compile(r"Additional(Text|Number)\d+$")


@dataclass(frozen=True)
class SourceContext:
    """Kaynağı istek başına kurulan listede (dönem tablosu, K-184) kaynağın bağlamı. plan_run: okunacak plan hesabı (plan hesabı, veri versiyonu);
    verilmezse senaryonun en son biten planı (K-208). Karşılaştırma kipi (K-225) B tarafının koşusunu böyle verir."""
    session: object
    scenario_id: int
    today: date
    plan_run: tuple[int, int | None] | None = None


@dataclass(frozen=True)
class ListDefinition:
    name: str                                  # adres adı: /api/<name>/…
    table: str                                 # şema.tablo
    fields: tuple[str, ...]                    # paneldeki sıra
    default_visible: tuple[str, ...]
    default_sort: tuple[tuple[str, str], ...]
    server_values: frozenset[str] = field(default_factory=frozenset)  # liste filtresi, değerler sunucudan
    title: str = ""                            # Excel Bilgi sayfası ve bildirimdeki ad (ör. "Malzeme listesi")
    file_slug: str = ""                        # dosya adındaki kısa ad: smartchain_<file_slug>_… (K-91)
    # Listeyi okuma yetkisinin bağlı olduğu fonksiyon (K-100; ör. malzeme 10 Ana veri görüntüleme). Görünüm, koşullu
    # biçim ve Excel'e aktarım da bu fonksiyonun okuma yetkisiyle olur (K-99).
    function: int = 10
    # Gösterilecek ondalık (K-88, docs/12): veritabanı ölçeğinden değil, alanın anlamından. Her number alanı ya burada
    # ya da unit_decimals'ta ("ondalık birimden": satırın birimi unit_field'dan, ondalığı UnitOfMeasure.Decimals'tan).
    decimals: Mapping[str, int] = field(default_factory=dict)
    unit_field: str | None = None
    unit_decimals: frozenset[str] = field(default_factory=frozenset)
    # Yüzde gösterim (K-113): veride oran (0,05), ekranda ve Excel'de %5,00; ondalık yüzde değerinin, decimals'ta yazılır.
    percent: frozenset[str] = field(default_factory=frozenset)
    # Gruplamada varsayılan ara toplam (K-90): request.AGG_FNS'ten biri; yazılmayan kolonun varsayılanı yok.
    aggregates: Mapping[str, str] = field(default_factory=dict)
    # Varsayılan hesaplama ağırlıklı ortalamaysa (wavg) ağırlık alanı (K-183): gruplamanın ara toplamı ve pivota eklenen değer buradan
    aggregate_weights: Mapping[str, str] = field(default_factory=dict)
    # Sürümsüz liste (2.3; ör. kullanıcılar): sürüm koşulu yok, veri versiyonu aranmaz, Excel adında versiyon yok.
    versioned: bool = True
    # Tablo yerine alt sorgu (hesaplı kolon için). Alt sorgu kolonlarında docs'tan gelen info olmadığı için etiket ve
    # değer listesi labels ve values'tan okunur.
    source: sa.FromClause | None = None
    labels: Mapping[str, str] = field(default_factory=dict)
    values: Mapping[str, list[str]] = field(default_factory=dict)
    # Kolon başlığının ipucu (ör. Son yükleme zamanı neyi anlatır, K-129).
    notes: Mapping[str, str] = field(default_factory=dict)
    # Kullanıcının görebildiği satırlar (K-101, K-108): (rol, kullanıcı) → koşul ya da None (hepsi). Bilinmiyorsa None gelir.
    row_scope: Callable[[str | None, int | None], sa.ColumnElement | None] | None = None
    # Satır işlemi için her satırda dönen alanlar (ör. bileşik anahtar; K-104), görünmeseler de.
    key_fields: tuple[str, ...] = ()
    # Yalnız süzmede kullanılan teknik alanlar (ör. çekmecenin üç seçeneği, K-143): kolon listesinde ve Alanlar panelinde yoktur.
    filter_only: tuple[str, ...] = ()
    # Hücrenin okunur biçimi (K-108): liste cevabı ve Excel aynı işlevden; süzme ve sıralama saklanan değerde.
    value_format: Mapping[str, Callable] = field(default_factory=dict)
    # Manuel değer alınan core tablosu (K-170; ana veri ve işlem verisi): kolon bilgisinde manual, satırlarda hücre kaynağı (_sources)
    # İlişkili alanların çıktığı çekirdek tablo (K-182): doluysa satırın `…Id` ilişkileri Alanlar panelinde sunulur (lists/relations.py)
    related_table: str | None = None
    manual_table: str | None = None
    # Satırın okunur biçimi başka alana bağlıysa (ör. geçmişte değerin biçimi alanın tipinden, K-173): satırlar üzerinde yerinde; liste cevabı
    # ve Excel aynı işlevden. Gereken alanlar key_fields'ta.
    row_format: Callable[[list[dict]], None] | None = None
    # Kaynağı istek başına kuran işlev (K-184; dönem tablosu): SourceContext → FromClause. O zaman `source` yalnız kolon bilgisi için
    # durağan iskelettir (aynı kolonlar, satırsız); sorgular istekte kurulan kaynağı okur.
    source_factory: Callable[[SourceContext], sa.FromClause] | None = None
    # Plan listesi (K-208): seçili senaryonun en son biten plan hesabından okunur; ilişkili alanlar o plan hesabının veri versiyonuyla
    # çözülür (K-202). `versioned=False` ile birlikte: satırların sürüm koşulu yok, yalnız ilişkiler versiyonludur.
    plan: bool = False
    # Sıralamanın yapıldığı alan (K-184): alan → sıra alanı (ör. Dönem → Dönem başı). Tablo sıralaması, grupların sırası, filtre
    # değerleri, pivot başlıkları ve grafik ekseni bu alana göre sıralar; istemci metin sıralaması yapmaz.
    order_by: Mapping[str, str] = field(default_factory=dict)
    # Dönem tablosu (K-184): (ana kayıt kolonu, dönem başı alanı). Doluysa pivotta "İlk dönem değeri" ve "Son dönem değeri" sunulur.
    period: tuple[str, str] | None = None
    # Ürünün Standart görünümündeki pivot (görünüm içeriğindeki `pivot` biçiminde) ve hazır hesaplanan değerler (K-184)
    standard_pivot: Mapping | None = None
    # Grafik ilk açıldığında serinin alanı (K-186); boşsa görünür ilk sayı alanı
    chart_value: str | None = None
    calculated: tuple[Mapping, ...] = ()
    # Ağaç kipinin alan çiftleri (K-214; docs/12 "Ağaç kipi"): {"id", "label", "key", "parent"}; key ve parent listenin alanları
    trees: tuple[Mapping, ...] = ()
    # Karşılaştırma kipinde satırları eşleyen iş anahtarı (K-225; docs/08 "Karşılaştırma kipi"): kaynağın kolonları, boş olamaz. Plan tablolarının Id'si
    # her koşuda değiştiği için Id olmaz. Boşsa liste yalnız grup düzeyinde karşılaştırılır (iki taraf alt alta).
    compare_key: tuple[str, ...] = ()
    # Karşılaştırma kipinin birleşik tanımında iki planın adı (kendi plan, karşılaştırılan; K-225 demo düzeltmesi): sanal alanların etiketi
    # "Toplam tedarik (Baz)"; compare.definition yazar, boşsa liste karşılaştırma kipinde değildir.
    compare_names: tuple[str, ...] = ()

    @property
    def sa_table(self) -> sa.FromClause:
        return self.source if self.source is not None else metadata.tables[self.table]

    @property
    def table_name(self) -> str:
        return self.table.split(".", 1)[1]


def _info(col: sa.ColumnElement) -> dict:
    """Alt sorgudaki hesaplı kolonda info yoktur (etiket ve değerler liste tanımından gelir)."""
    return getattr(col, "info", None) or {}


def field_title(defn: ListDefinition, field: str) -> str:
    """Listede artık olmayan alanın okunur adı: ek alanda "Ek metin alanı 1", tablo kolonuysa etiketi, yoksa adı."""
    col = defn.sa_table.c.get(field)
    return standard_label(field, _info(col).get("label") if col is not None else None)


def column_type(col: sa.Column) -> str:
    t = col.type
    if isinstance(t, sa.Boolean):
        return "bool"
    if isinstance(t, sa.DateTime):
        return "datetime"
    if isinstance(t, sa.Date):
        return "date"
    if isinstance(t, sa.Integer):
        return "integer"
    if isinstance(t, sa.Numeric):
        return "number"
    return "text"


def col_values(defn: ListDefinition, col: sa.Column) -> list[str] | None:
    return defn.values.get(col.name) or _info(col).get("values")


def filter_type(defn: ListDefinition, col: sa.Column) -> str:
    kind = column_type(col)
    if kind == "bool" or col_values(defn, col) or col.name in defn.server_values:
        return "list"
    return {"integer": "number", "number": "number", "date": "date", "datetime": "date"}.get(kind, "text")


def _note(defn: ListDefinition, name: str, col: sa.ColumnElement, label: str) -> str | None:
    """Başlığın ipucu: liste tanımının notu, yoksa alanın açıklaması (veri sözlüğüyle aynı metin); etiketle aynıysa yok."""
    text = defn.notes.get(name) or description(name, getattr(col, "comment", None))
    return text if text and text != label else None


def columns(defn: ListDefinition, labels: dict[str, str], with_filter_only: bool = False, manual: frozenset[str] = frozenset()) -> list[dict]:
    """Kolonlar; labels: FieldDefinition.Label (alan → etiket). Etiketsiz ek alan listelenmez (K-88).
    with_filter_only: sorgu kurucusu için yalnız süzmede kullanılan alanlar da (kolon listesinde yoklar)."""
    table = defn.sa_table
    out = []
    for name in (*defn.fields, *(defn.filter_only if with_filter_only else ())):
        col = table.c[name]
        label = labels.get(name) or defn.labels.get(name) or _info(col).get("label")
        if not label or (ADDITIONAL.match(name) and name not in labels):
            continue
        kind = column_type(col)
        values = [True, False] if kind == "bool" else col_values(defn, col)
        out.append({
            "field": name, "label": label, "type": kind, "filter": filter_type(defn, col),
            "values": values, "values_from_server": name in defn.server_values,
            "decimals": (None if name in defn.unit_decimals else defn.decimals[name]) if kind == "number"
                        else 0 if kind == "integer" else None,
            "decimals_from_unit": name in defn.unit_decimals,
            "percent": name in defn.percent,
            "aggregate": defn.aggregates.get(name),
            "aggregate_weight": defn.aggregate_weights.get(name),
            "order_by": defn.order_by.get(name),
            "default_visible": name in defn.default_visible,
            "note": _note(defn, name, col, label),
            "manual": name in manual,  # manuel değer girilebilir (K-170); yetki ön yüzde fonksiyon 12'den
            "pivot": pivot_field(defn, name),  # pivot seçicilerinde sunulur mu (K-183)
        })
    return out


MANUAL_STATE = "ManualState"  # "Manuel değer" kolonu (app.manual.MANUAL_COLUMN)


def is_system_field(defn: ListDefinition, name: str) -> bool:
    """Sistem alanı: çekirdek tablonun, kaynağı "Sistem" olan kolonu (son değişiklik zamanı). İlişkili alan olarak ve pivot seçicilerinde
    sunulmaz (K-182, K-183); tablonun kendi Alanlar panelinde durur."""
    if not defn.table.startswith("core."):
        return False
    col = metadata.tables[defn.table].c.get(name) if defn.table in metadata.tables else None
    return col is not None and (col.info or {}).get("source") == "Sistem"


def pivot_field(defn: ListDefinition, name: str) -> bool:
    """Pivotun satır, sütun ve değer seçicilerinin tek kuralı: "Manuel değer" kolonu ve sistem alanları sunulmaz."""
    return name != MANUAL_STATE and not is_system_field(defn, name)
