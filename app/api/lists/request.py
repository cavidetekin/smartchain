"""Liste sorgusu istek gövdeleri (docs/08, K-87). Yapı burada, anlam (alan, operatör, tip) query.py'de doğrulanır."""
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_LIMIT = 500             # ListChunkSize'ın üst sınırı (docs/02)
DEFAULT_CHUNK_SIZE = 100
DEFAULT_MAX_GROUPS = 1000  # ListMaxGroups (K-90)


class SortItem(BaseModel):
    field: str
    dir: Literal["asc", "desc"] = "asc"


class FilterItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    field: str
    op: str
    value: Any = None
    values: list[Any] | None = None
    min: float | None = None
    max: float | None = None
    from_: date | None = Field(default=None, alias="from")
    to: date | None = None
    empty: bool = False      # liste filtresinde: değerler ya da boş (U-13)


# --- Koşullu biçim kuralları (U-24, K-95, K-96; docs/08 "Koşullu biçim kuralları") -------------------------------

MAX_RULES = 20
ICONS = ("arrow_up", "arrow_down", "dot", "warning", "check", "cross", "flag", "star")
HEX_COLOR = r"^#[0-9a-fA-F]{6}$"


class RuleCondition(BaseModel):
    """Kuralın koşulu: filtreyle aynı değer alanları; sayı ve tarihte gt/lt/eq için sabit değer yerine field_ref."""
    model_config = ConfigDict(populate_by_name=True)

    op: str
    value: Any = None
    values: list[Any] | None = None
    min: float | None = None
    max: float | None = None
    from_: date | None = Field(default=None, alias="from")
    to: date | None = None
    field_ref: str | None = None
    empty_as_zero: bool | None = None  # sayı alanı karşılaştırmasında boşları 0 say (boşsa varsayılan: evet)


class RuleFormat(BaseModel):
    fill: str | None = Field(default=None, pattern=HEX_COLOR)
    color: str | None = Field(default=None, pattern=HEX_COLOR)
    bold: bool = False
    icon: Literal["arrow_up", "arrow_down", "dot", "warning", "check", "cross", "flag", "star"] | None = None
    icon_color: str | None = Field(default=None, pattern=HEX_COLOR)  # ekranda ikonun rengi; Excel'de yazı rengi
    paint: Literal["badge"] | None = None  # boyama (K-211): rozet, yalnız zeminle; boş = hücre; Excel'de hücre

    @field_validator("fill", "color", "icon_color")
    @classmethod
    def _lower(cls, v: str | None) -> str | None:
        return v.lower() if v else v

    @model_validator(mode="after")
    def _some(self):
        if not (self.fill or self.color or self.bold or self.icon):
            raise ValueError("En az bir biçim seçilmeli (zemin, yazı rengi, kalın ya da ikon)")
        if self.paint and not self.fill:  # rozet zeminsiz olmaz (K-211): hücreye döner
            self.paint = None
        return self


class RuleSpec(BaseModel):
    """Sorguda kural: yalnız alan ve koşul (biçim istemcide)."""
    field: str
    condition: RuleCondition


class FormatRule(RuleSpec):
    """Görünümde ve Excel'e aktarımda kural: sıra listedeki sıradır (üstteki kazanır)."""
    id: str = Field(min_length=1, max_length=40)
    enabled: bool = True
    format: RuleFormat


class GroupKeyItem(BaseModel):
    """Grubun satırları (K-90): alan = değer; değer null ise boş grup."""
    field: str
    value: Any = None


class QueryRequest(BaseModel):
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    fields: list[str] | None = None
    sort: list[SortItem] = []
    filters: list[FilterItem] = []
    offset: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1, le=MAX_LIMIT)  # boşsa ListChunkSize
    group_key: list[GroupKeyItem] = []
    rules: list[RuleSpec] = Field(default=[], max_length=MAX_RULES)  # satır başına _rules (K-95)
    chart_selection: "ChartSelection | None" = None  # grafik seçimi (K-179)


# Ara toplam türleri (K-90, docs/08): toplam, ortalama (boşlar / sıfırlar hariç), ağırlıklı ortalama, en küçük,
# en büyük, dolu satır sayısı, yok.
AGG_FNS = ("sum", "avg", "avg_nonzero", "wavg", "min", "max", "count", "none")
AggFn = Literal["sum", "avg", "avg_nonzero", "wavg", "min", "max", "count", "none"]


class AggSpec(BaseModel):
    fn: AggFn
    weight: str | None = None  # yalnız wavg: ağırlık alanı (sayı)


class GroupsRequest(BaseModel):
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    group_by: list[str] = Field(min_length=1, max_length=4)
    fields: list[str] | None = None  # görünen kolonlar: varsayılan ara toplamlar yalnız bunlar için
    aggregates: dict[str, AggSpec] | None = None  # verilirse tam bu türler (görünen kolonlar için istemci gönderir)
    filters: list[FilterItem] = []
    sort: list[SortItem] = []
    chart_selection: "ChartSelection | None" = None  # grafik seçimi (K-179)


class TotalsRequest(BaseModel):
    """Toplam satırı (K-210): süzgeçten geçen bütün satırların ara toplamları; gruplamanın isteği, gruplama alanı ve sıralama olmadan."""
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    fields: list[str] | None = None  # görünen kolonlar: varsayılan ara toplamlar yalnız bunlar için
    aggregates: dict[str, AggSpec] | None = None  # verilirse tam bu türler (görünen kolonlar için istemci gönderir)
    filters: list[FilterItem] = []
    chart_selection: "ChartSelection | None" = None  # grafik seçimi (K-179)


class IdsRequest(BaseModel):
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    filters: list[FilterItem] = []
    chart_selection: "ChartSelection | None" = None  # Ctrl + A grafik seçimindeki kayıtları seçer (K-179)


class ValuesRequest(BaseModel):
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    field: str
    search: str = ""
    filters: list[FilterItem] = []


# --- Grafik (K-178, docs/08 "Grafik") ------------------------------------------------------------------------------

ChartBucket = Literal["day", "week", "month", "quarter", "year"]  # saat kırılımı yok
ChartFn = Literal["sum", "avg", "min", "max", "count", "distinct"]  # count: "Say" (satır sayısı); distinct: "Benzersiz say" (K-179)
CHART_MAX_DISTINCT = 3      # her "Benzersiz say" serisi ek sorgudur
CHART_MAX_SELECTION = 200   # grafik seçiminde en çok öğe
CHART_MAX_SERIES = 8
CHART_MAX_REF_LINES = 6
CHART_MAX_CATEGORIES = 30  # kategori ekseninde gösterilecek değer sayısının üst sınırı ve varsayılanı
CHART_MAX_POINTS = 2000    # dağılımda en çok nokta; aşımda eşit aralıklı örnekleme (K-179)
CHART_IMAGE_MAX_CHARS = 2_000_000  # grafik görseli (PNG, base64): en çok 1,5 MB
ChartKind = Literal["xy", "pie", "donut", "scatter"]  # grafik türü (K-179): çubuk ve çizgi, pasta, halka, dağılım
COLOR = r"^#[0-9A-Fa-f]{6}$"


class ChartAxis(BaseModel):
    field: str
    bucket: ChartBucket | None = None  # tarih alanında zorunlu, kategori alanında yok


class ChartSeriesSpec(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    field: str | None = None  # "count" (satır sayısı) alan istemez
    fn: ChartFn


class ChartWithin(BaseModel):
    """İnilen dönem (K-179): grafik ve tablo yalnız bu dönemin satırlarını görür."""
    bucket: ChartBucket
    keys: list[date] = Field(min_length=1, max_length=CHART_MAX_SELECTION)  # dönem(ler)in ilk günü; birden fazla dönem seçiliyken de inilir


class ChartSelectionItem(BaseModel):
    x: Any = None  # dönemin ilk günü (ISO) ya da kategori değeri; null boş değer
    p: Any = None  # kırılım değeri (kırılım yoksa verilmez)
    f: Any = None  # küçük grafiğin değeri ("Küçük grafiklere böl" yoksa verilmez)


class ChartSelection(BaseModel):
    """Grafikte seçilen çubukların ve inilen dönemin kayıtları (K-179); tablo sorgularına eklenir. Koşul toplama sorgusuyla aynı ifadelerle kurulur."""
    x: ChartAxis
    split: str | None = None
    facet: str | None = None  # küçük grafiklere bölen alan (K-179)
    items: list[ChartSelectionItem] = Field(default=[], max_length=CHART_MAX_SELECTION)
    within: list[ChartWithin] = Field(default=[], max_length=4)
    scenario_id: int | None = None


class ChartRequest(BaseModel):
    filters: list[FilterItem] = []
    x: ChartAxis
    split: str | None = None
    order: Literal["value", "name"] = "value"  # kategori ekseninde; tarih ekseni eskiden yeniye
    series: list[ChartSeriesSpec] = Field(min_length=1, max_length=CHART_MAX_SERIES)
    limit: int = Field(default=CHART_MAX_CATEGORIES, ge=1, le=CHART_MAX_CATEGORIES)  # kategori ekseninde en büyük kaç değer; kalanı "Diğer"
    within: list[ChartWithin] = Field(default=[], max_length=4)  # iniş (K-179): yalnız bu dönemin satırları
    facet: str | None = None  # küçük grafiklere böl (K-179): kategori alanı; en büyük 12 değer + "Diğer"
    scenario_id: int | None = None  # hafta başlangıcı bu senaryonun parametresinden (verilmezse kullanıcının seçili senaryosu)


class ChartLabels(BaseModel):
    show: bool = False
    decimals: int = Field(default=0, ge=0, le=4)
    zero: bool = False  # "Sıfır değerleri göster": kapalıyken 0 değerinin etiketi çıkmaz


class ChartThreshold(BaseModel):
    value: float
    color: str = Field(pattern=COLOR)
    line: bool = False  # "Eşik çizgisini göster": kapalıyken yalnız eşik üstü renk uygulanır


class ChartSeries(ChartSeriesSpec):
    """Görünümdeki seri: toplama ve görünüş ayarları."""
    type: Literal["bar", "line", "smooth", "step", "area"] = "bar"  # smooth: eğimli (monoton) çizgi
    line: Literal["solid", "dashed"] = "solid"  # çizgi biçimi (K-179): çizgi ve alan tiplerinde
    axis: Literal["primary", "secondary"] = "primary"
    color: str | None = Field(default=None, pattern=COLOR)  # boşsa paletten sırayla
    labels: ChartLabels = ChartLabels()
    threshold: ChartThreshold | None = None


class ChartBars(BaseModel):
    mode: Literal["group", "stack", "percent"] = "group"
    horizontal: bool = False
    totals: bool = False  # yığılmışta çubuğun üstünde toplam
    width: Literal["thin", "medium", "thick"] = "medium"  # çubuk genişliği: bütün çubuk serileri için ortak


class ChartValueAxis(BaseModel):
    title: str = Field(default="", max_length=60)
    min: float | None = None
    max: float | None = None
    unit: str = Field(default="", max_length=20)
    grid: bool = True


class ChartCategoryAxis(BaseModel):
    title: str = Field(default="", max_length=60)
    zoom: bool = False  # yakınlaştırma kaydırıcısı (K-179): yalnız zaman ekseninde; konumu saklanmaz


class ChartAxes(BaseModel):
    x: ChartCategoryAxis = ChartCategoryAxis()
    primary: ChartValueAxis = ChartValueAxis()
    secondary: ChartValueAxis = ChartValueAxis(grid=False)


class ChartRefLine(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    kind: Literal["value", "avg", "min", "max"]
    value: float | None = None   # kind "value"
    series: str | None = None    # öteki türlerde serinin kimliği
    name: str = Field(default="", max_length=40)
    color: str | None = Field(default=None, pattern=COLOR)
    show_name: bool = True
    show_value: bool = True


class ChartLegend(BaseModel):
    show: bool = True
    position: Literal["top", "bottom", "right"] = "top"


class ChartPie(BaseModel):
    label: Literal["value", "percent", "none"] = "percent"  # dilim etiketi


class ChartScatter(BaseModel):
    """Dağılım (K-179): iki sayısal alan, satır başına nokta; isteğe bağlı renk kırılımı."""
    x: str
    y: str
    color: str | None = None
    point_color: str | None = Field(default=None, pattern=COLOR)  # renk kırılımı yokken noktaların rengi; boşsa paletten


class PointsRequest(BaseModel):
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    filters: list[FilterItem] = []
    x: str
    y: str
    color: str | None = None
    limit: int = Field(default=CHART_MAX_POINTS, ge=1, le=CHART_MAX_POINTS)


class ChartExportRequest(BaseModel):
    """Grafiğin verisi Excel'e (K-179): toplanmış veri (ya da dağılımın noktaları), Bilgi sayfası ve görsel."""
    kind: ChartKind = "xy"
    chart: ChartRequest | None = None      # çubuk ve çizgi, pasta, halka
    points: PointsRequest | None = None    # dağılım
    image: str | None = Field(default=None, max_length=CHART_IMAGE_MAX_CHARS)  # PNG, base64; "Grafik" sayfası
    title: str = Field(default="", max_length=80)


class ChartExportLogRequest(BaseModel):
    """Görsel (PNG) tarayıcıda üretilir; sunucuya yalnız iz kaydı gider (K-179)."""
    kind: ChartKind = "xy"


class ChartDefinition(BaseModel):
    """Tablonun grafiği, görünümün parçası (K-178). Anahtar yoksa grafik kapalıdır."""
    v: Literal[1] = 1
    open: bool = True
    kind: ChartKind = "xy"  # grafik türü (K-179); anahtar yoksa çubuk ve çizgi
    layout: Literal["split", "full"] = "split"
    height: float = Field(default=0.45, ge=0.15, le=0.85)  # bölünmüş görünümde grafiğin payı
    x: ChartAxis
    split: str | None = None
    order: Literal["value", "name"] = "value"
    limit: int = Field(default=CHART_MAX_CATEGORIES, ge=1, le=CHART_MAX_CATEGORIES)
    series: list[ChartSeries] = Field(min_length=1, max_length=CHART_MAX_SERIES)
    bars: ChartBars = ChartBars()
    axes: ChartAxes = ChartAxes()
    ref_lines: list[ChartRefLine] = Field(default=[], max_length=CHART_MAX_REF_LINES)
    legend: ChartLegend = ChartLegend()
    title: str = Field(default="", max_length=80)
    title_align: Literal["left", "center", "right"] = "left"
    title_size: Literal["small", "medium", "large"] = "medium"
    facet: str | None = None  # küçük grafiklere böl (K-179)
    facet_scale: Literal["shared", "own"] = "shared"
    pie: ChartPie = ChartPie()
    scatter: ChartScatter | None = None


# --- Kayıtlı görünüm (K-89, docs/08 "Görünümler") ---------------------------------------------------------------

MIN_WIDTH_REM, MAX_WIDTH_REM = 4.0, 60.0


# --- pivot (K-183) -------------------------------------------------------------------------------------------
PIVOT_MAX_AXIS = 3
PIVOT_MAX_VALUES = 40   # K-214 (K-183'te 8)
PivotFn = Literal["sum", "avg", "min", "max", "count", "distinct", "wavg", "first", "last"]  # first · last: İlk · Son dönem değeri, yalnız dönem tablosunda (K-184)
PERIOD_FNS = ("first", "last")


class PivotAxis(BaseModel):
    """Satır ya da sütun alanı; tarih alanında dönem tipi."""
    field: str
    bucket: ChartBucket | None = None


PIVOT_MAX_RULES = 5
PIVOT_RULE_OPS = ("gt", "lt", "between", "eq", "empty", "always")  # hesaplanmış değerde yalnız sayı koşulları


class PivotRule(BaseModel):
    """Değerin koşullu biçim kuralı (K-183): pivot hücresindeki hesaplanmış değere bakar; biçim tablodaki kuralınkiyle aynı."""
    id: str = Field(min_length=1, max_length=40)
    enabled: bool = True
    condition: RuleCondition
    format: RuleFormat


class PivotValueSpec(BaseModel):
    """Bir değer. Alan değeri: alan ve hesaplama ("Say" alansız; ağırlıklı ortalamada ağırlık alanı). Hesaplanan değer (kind "calc"): başka iki
    değerin o hücredeki sonuçlarından (toplamlardan) a op b."""
    id: str = Field(min_length=1, max_length=20)
    kind: Literal["field", "calc"] = "field"
    field: str | None = None
    fn: PivotFn = "sum"
    weight: str | None = None
    a: str | None = None
    op: Literal["div", "mul", "add", "sub"] | None = None
    b: str | None = None
    percent: bool = False            # hesaplanan değerde yüzde gösterim
    rules: list[PivotRule] = Field(default=[], max_length=PIVOT_MAX_RULES)
    rules_on_totals: bool = False    # kurallar toplam satır ve sütunlarına da uygulanır


class PivotTotals(BaseModel):
    rows: bool = False        # genel toplam satırı
    columns: bool = False     # "Toplam" sütun grubu
    subtotals: bool = False   # satır ve sütun ara toplamları


class PivotSort(BaseModel):
    by: str = "name"          # "name" ya da bir değerin kimliği
    dir: Literal["asc", "desc"] = "asc"


class PivotRequest(BaseModel):
    filters: list[FilterItem] = []
    chart_selection: ChartSelection | None = None
    rows: list[PivotAxis] = Field(min_length=1, max_length=PIVOT_MAX_AXIS)
    columns: list[PivotAxis] = Field(default=[], max_length=PIVOT_MAX_AXIS)
    values: list[PivotValueSpec] = Field(min_length=1, max_length=PIVOT_MAX_VALUES)
    totals: PivotTotals = PivotTotals()
    sort: PivotSort = PivotSort()
    values_on: Literal["columns", "rows"] = "columns"   # değerlerin yeri: satırdaysa sütun sınırı yalnız sütunları sayar (K-214)
    scenario_id: int | None = None
    offset: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1, le=MAX_LIMIT)


class PivotValue(PivotValueSpec):
    """Görünümde saklanan değer: gösterim ayarıyla."""
    decimals: int | None = Field(default=None, ge=0, le=6)
    name: str | None = Field(default=None, max_length=60)  # kullanıcının verdiği ad; boşsa "Alan · Hesaplama"
    # Değerin satır biçimi (K-186): zemin, yazı rengi, kalın; değerler satırlardayken satırına, sütunlardayken sütunlarına uygulanır (ikon yok)
    format: RuleFormat | None = None


PIVOT_VALUE_WIDTH = "__value"   # "Değer" kolonunun genişlik anahtarı (değerler satırlardayken)
PivotWidths = dict[str, Annotated[float, Field(ge=4, le=60)]]   # satır başlığı kolonu → genişlik (rem; K-186)


class PivotExportRequest(BaseModel):
    """Pivotun Excel'e aktarımı (K-183): pivot isteği (parçasız) ve ekrandaki gösterim (değerlerin yeri, değer adları, ondalıklar)."""
    filters: list[FilterItem] = []
    chart_selection: ChartSelection | None = None
    rows: list[PivotAxis] = Field(min_length=1, max_length=PIVOT_MAX_AXIS)
    columns: list[PivotAxis] = Field(default=[], max_length=PIVOT_MAX_AXIS)
    values: list[PivotValue] = Field(min_length=1, max_length=PIVOT_MAX_VALUES)
    totals: PivotTotals = PivotTotals()
    sort: PivotSort = PivotSort()
    scenario_id: int | None = None
    values_on: Literal["columns", "rows"] = "columns"
    names: dict[str, str] = {}       # değer id → ekrandaki ad (kısa ad ya da özel ad)
    widths: PivotWidths = {}         # satır başlığı kolonlarının ekrandaki genişliği (K-186)
    title: str | None = Field(default=None, max_length=80)


class PivotDefinition(BaseModel):
    """Görünümle saklanan pivot ayarları (K-183)."""
    v: Literal[1] = 1
    open: bool = True
    rows: list[PivotAxis] = Field(default=[], max_length=PIVOT_MAX_AXIS)
    columns: list[PivotAxis] = Field(default=[], max_length=PIVOT_MAX_AXIS)
    values: list[PivotValue] = Field(default=[], max_length=PIVOT_MAX_VALUES)
    values_on: Literal["columns", "rows"] = "columns"
    totals: PivotTotals = PivotTotals()
    sort: PivotSort = PivotSort()
    widths: PivotWidths = {}         # satır başlığı kolonlarının genişliği (K-186); yalnız gösterim


# --- Gantt (K-208) -------------------------------------------------------------------------------------------
GANTT_MAX_AXES = 4
GANTT_MAX_FIELDS = 12     # kutu bilgisi ya da ipucunda
GANTT_MAX_RULES = 12
GANTT_MAX_ICONS = 6
GANTT_MAX_PANES = 4


class GanttRule(RuleSpec):
    """Koşullu renk: alan + koşul (işleçler tablodaki koşullu biçimle aynı) + renk; sırayla, ilk tutan kazanır."""
    color: str = Field(pattern=HEX_COLOR)


class GanttIcon(RuleSpec):
    icon: Literal["arrow_up", "arrow_down", "dot", "warning", "check", "cross", "flag", "star"]
    color: str | None = Field(default=None, pattern=HEX_COLOR)   # paletten; boşsa ikonun kendi rengi


class GanttColorSingle(BaseModel):
    type: Literal["single"] = "single"
    color: str = Field(pattern=HEX_COLOR)


class GanttColorField(BaseModel):
    """Alana göre: değer başına renk (haritada olmayan değer grafik serilerinin renklerini sırayla alır)."""
    type: Literal["field"] = "field"
    field: str
    map: dict[str, Annotated[str, Field(pattern=HEX_COLOR)]] = {}


class GanttColorRules(BaseModel):
    """Koşullu: kurallar sırayla; hiçbiri tutmazsa "Diğerleri" rengi."""
    type: Literal["rules"] = "rules"
    color: str = Field(pattern=HEX_COLOR)
    rules: list[GanttRule] = Field(default=[], max_length=GANTT_MAX_RULES)


class GanttFill(BaseModel):
    field: str
    direction: Literal["horizontal", "vertical"] = "horizontal"


GanttWeight = Literal["bold", "normal", "light"]


class GanttAxis(BaseModel):
    """Kutu ekseni: bir kaynağın kutuları. Kaynak, satır listesinin kutu kaynaklarından biridir (otomatik; `lists/gantt.py`)."""
    source: str
    start: str                                          # Başlangıç: kutunun ilk dönemi bu tarihin dönemi
    end: str | None = None                              # Bitiş: kutu bu tarihin dönemine kadar uzanır; boşsa tek dönem
    look: Literal["box", "fill"] = "box"                # dolgu: Tam (box) · Oransal (fill)
    fill: GanttFill | None = None                       # oransal dolguda oran alanı ve yönü
    height: int = Field(default=20, ge=12, le=80)       # standart yazı boyutunda px
    stack: Literal["below", "beside"] = "below"         # aynı döneme düşen kutular
    info: list[str] = Field(default=[], max_length=GANTT_MAX_FIELDS)   # kutu bilgisi
    weights: dict[str, GanttWeight] = {}                # kutu bilgisindeki alanın yazı kalınlığı (yoksa Normal)
    separator: Literal["dot", "slash"] = "dot"          # kutu bilgisi ayracı: " · " ya da " / " (K-216)
    empty: Literal["show", "hide"] = "show"             # hide: kutu bilgisi alanlarının hepsi boş ya da 0 olan kutu çizilmez (K-216)
    tip: list[str] = Field(default=[], max_length=GANTT_MAX_FIELDS)
    color: Annotated[GanttColorSingle | GanttColorField | GanttColorRules, Field(discriminator="type")]
    icons: list[GanttIcon] = Field(default=[], max_length=GANTT_MAX_ICONS)
    drag: bool = False                                  # sürükle-bırak izni (olay 8.1 parça c'de, plana uygulanması 8.7 ve 8.8'de; K-213 madde 13)
    pane: int = Field(default=1, ge=1, le=GANTT_MAX_PANES)
    width: int = Field(default=2, ge=1, le=6)           # bölmenin genişlik payı

    @model_validator(mode="before")
    @classmethod
    def _legacy(cls, data):
        """Eski biçim (8.1b): `date` → `start`; eksen düzeyindeki `weight` kutu bilgisinin bütün alanlarına."""
        if isinstance(data, dict):
            data = dict(data)
            if "start" not in data and "date" in data:
                data["start"] = data["date"]
            data.pop("date", None)
            weight = data.pop("weight", None)
            if weight and weight != "normal" and not data.get("weights"):
                data["weights"] = {f: weight for f in data.get("info") or []}
        return data


GANTT_MAX_COLUMNS = 4


class GanttRowColumn(BaseModel):
    """Satır başlığının bir sütunu: alan, isteğe bağlı alt satır alanı, genişlik (rem)."""
    field: str
    sub: str | None = None
    width: float = Field(default=12, ge=4, le=40)


class GanttRowTitle(BaseModel):
    columns: list[GanttRowColumn] = Field(min_length=1, max_length=GANTT_MAX_COLUMNS)

    @model_validator(mode="before")
    @classmethod
    def _legacy(cls, data):
        """Eski biçim (8.1b): `{"title", "sub"}` → tek sütun."""
        if isinstance(data, dict) and "columns" not in data and "title" in data:
            return {"columns": [{"field": data["title"], "sub": data.get("sub"), "width": 15.5}]}
        return data


class GanttPeriodRange(BaseModel):
    """Dönem süzgeci (yalnız Gantt'a): plan dönemlerinin sıra numaraları (1 = ilk dönem); ufuk bugünle kaydığı için tarih değil sıra saklanır."""
    from_: int | None = Field(default=None, alias="from", ge=1)
    to: int | None = Field(default=None, ge=1)
    model_config = ConfigDict(populate_by_name=True)


class GanttDefinition(BaseModel):
    """Görünümle saklanan Gantt ayarı (`view.gantt`, K-208); hazır ayar da bu biçimdedir (orada `open` ve `period` yok sayılır)."""
    v: Literal[1] = 1
    open: bool = True
    row: GanttRowTitle
    panes: Literal["stacked", "side"] = "stacked"
    focus: list[Literal["material", "pegging", "customer", "order", "allocation"]] = []   # şeritte görünen odak seçenekleri
    axes: list[GanttAxis] = Field(min_length=1, max_length=GANTT_MAX_AXES)
    period: GanttPeriodRange | None = None


class ViewColumn(BaseModel):
    field: str
    width: float | None = Field(default=None, ge=MIN_WIDTH_REM, le=MAX_WIDTH_REM)  # rem; boşsa tipin varsayılanı


class AbovePane(BaseModel):
    """Tablonun üstündeki bölmenin (ör. Geçerlilik zaman çubuğu, K-188) görünümle saklanan ayarı: yükseklik oranı ve yakınlaştırma."""
    height: float = Field(default=0.4, ge=0.15, le=0.85)
    zoom: float = Field(default=1, ge=1, le=12)


class ViewDefinition(BaseModel):
    """Görünüm içeriği, sürüm 1. Göreli tarih filtresi göreli saklanır (op relative), tarih değil."""
    v: Literal[1] = 1
    columns: list[ViewColumn] = Field(min_length=1)
    pinned: int = Field(default=0, ge=0)
    sort: list[SortItem] = []
    filters: list[FilterItem] = []
    group_by: list[str] = Field(default=[], max_length=4)
    aggregates: dict[str, AggSpec] = {}  # varsayılandan farklı seçilen ara toplam türleri (K-90)
    rules: list[FormatRule] = Field(default=[], max_length=MAX_RULES)  # koşullu biçim, sıralı (K-95)
    chart: ChartDefinition | None = None  # tablonun grafiği (K-178); yoksa grafik kapalı
    pivot: PivotDefinition | None = None  # pivot görünümü (K-183); yoksa pivot kurulmamış
    above: AbovePane | None = None  # tablonun üstündeki bölme (K-188); yoksa varsayılan
    gantt: "GanttDefinition | None" = None  # Gantt görünüm kipi (K-208); yoksa Gantt kurulmamış
    totals: bool | None = None  # toplam satırı açık mı (K-210); kapalıyken saklanmaz
    tree: str | None = Field(default=None, max_length=40)  # ağaç kipinin alan çifti (K-214); yoksa düz tablo


class ViewPresetUpdate(BaseModel):
    """Hazır görünümün yeni içeriği (K-213; yalnız System owner)."""
    definition: ViewDefinition


class GanttExportLogRequest(BaseModel):
    partial: bool = False   # görsel sınırına sığmadı, yalnız sığan kısım iniyor (K-213)


class ViewCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    is_shared: bool = False
    definition: ViewDefinition


class ViewUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    is_shared: bool | None = None
    definition: ViewDefinition | None = None


class StandardUpdate(BaseModel):
    """Şirket Standart'ı (K-162)."""
    definition: ViewDefinition


class DefaultViewRequest(BaseModel):
    view_id: int | None = None


# --- Dışa aktarım (K-91, docs/08 "Dışa aktarım") ------------------------------------------------------------------

class ExportScope(BaseModel):
    rows: Literal["filtered", "all"] = "filtered"      # ekrandaki filtrelerle ya da filtresiz
    columns: Literal["visible", "all"] = "visible"     # görünen alanlar ya da listenin bütün alanları
    # Gruplama, ara toplamlar ve Bilgi sayfası her zaman (K-91); seçenek değil.


class ExportRequest(BaseModel):
    """Ekrandaki görünüm durumu ve kapsam."""
    scenario_id: int | None = None  # dönem tablosunda dönemler bu senaryonun ufkundan (K-184); verilmezse kullanıcının seçili senaryosu
    fields: list[str] = Field(min_length=1)
    widths: dict[str, float] = {}                      # rem
    sort: list[SortItem] = []
    filters: list[FilterItem] = []
    group_by: list[str] = Field(default=[], max_length=4)
    aggregates: dict[str, AggSpec] | None = None
    rules: list[FormatRule] = Field(default=[], max_length=MAX_RULES)  # aktif ve görünen kolonların kuralları
    scope: ExportScope = ExportScope()
    chart_selection: ChartSelection | None = None      # "ekrandaki filtrelerle" kapsamında grafik seçimi de uygulanır (K-179)
    chart_image: str | None = Field(default=None, max_length=CHART_IMAGE_MAX_CHARS)  # "Grafiği ekle": PNG (base64), "Grafik" sayfası
    totals: bool = False                               # toplam satırı (K-210): son veri satırından sonra kalın "Toplam"


for _model in (QueryRequest, GroupsRequest, TotalsRequest, IdsRequest):  # ChartSelection dosyada sonra tanımlı
    _model.model_rebuild()
