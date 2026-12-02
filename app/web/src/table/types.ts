// Liste sorgu sözleşmesi (K-87, docs/08 "Liste sorgusu"): sunucuyla birebir.
import { ensureOk, fileNameFrom, getJson, postJson, sendJson } from "../api/client";
import type { ChartConfig, ChartData, ChartKind, ChartRequest, ChartSelection, PointsData, PointsRequest } from "../ui/chart/chartModel";
import type { GanttViewConfig } from "../ui/gantt/ganttModel";
import type { PivotConfig, PivotData, PivotRequest } from "./pivotModel";

export type ColumnType = "text" | "integer" | "number" | "bool" | "date" | "datetime";
export type FilterType = "text" | "list" | "number" | "date";
export type ListValue = string | boolean;

/** Ara toplam türü (K-90, docs/08). */
export type AggFn = "sum" | "avg" | "avg_nonzero" | "wavg" | "min" | "max" | "count" | "none";
export interface AggSpec {
  fn: AggFn;
  /** Yalnız wavg: ağırlık alanı (sayı). */
  weight?: string;
}

export interface ListColumn {
  field: string;
  label: string;
  /** Başlığın ipucu (K-129). */
  note?: string | null;
  type: ColumnType;
  filter: FilterType;
  values: ListValue[] | null;
  values_from_server: boolean;
  decimals: number | null;
  /** Miktar kolonu: ondalık her satırda birimden (satırdaki _unit_decimals; K-88). */
  decimals_from_unit: boolean;
  /** Yüzde gösterim (K-113): veride oran (0,05), ekranda %5,00; filtre ve kural değeri yüzde girilir, oran saklanır. */
  percent: boolean;
  /** Gruplamada varsayılan ara toplam (K-90); pivota eklenen değerin de varsayılan hesaplaması (K-183). Dönem tablosunda "first" · "last"
   *  (İlk · Son dönem değeri, K-184) yalnız pivotta geçerlidir; gruplamada ara toplam yok sayılır. */
  aggregate: AggFn | "first" | "last" | null;
  /** Sıralamanın yapıldığı alan (K-184; dönem alanlarında Dönem başı): sıralamayı sunucu yapar, istemci metin sıralaması yapmaz. */
  order_by?: string | null;
  /** Varsayılan hesaplama ağırlıklı ortalamaysa ağırlık alanı. */
  aggregate_weight?: string | null;
  default_visible: boolean;
  /** Manuel değer girilebilir (veri sözlüğünde Manuel, K-170); yetki ekranda fonksiyon 12'den. */
  manual?: boolean;
  /** İlişkili alan (K-182): satırın bağlı olduğu kaydın alanı; salt okunur. Alan adı yol + alan ("ResourceGroupId/IsCritical"). */
  related?: boolean;
  /** Pivot seçicilerinde sunulur mu (K-183): "Manuel değer" kolonu ve sistem alanları (son değişiklik zamanı) için false. */
  pivot?: boolean;
  /** İki seviyeli ilişkili alanın kısa başlığı: son ilişki ve alan ("Üretilen malzeme · Malzeme adı"); label tam yoldur. */
  short_label?: string;
}

/** İlişkili alanların başlığı (K-182): satırın bağlı olduğu kayıt (yol: ilişki alanları, "/" ile). */
export interface RelationHeading {
  path: string;
  label: string;
}

/** Bir ilişkinin alanları ve alt ilişkileri (başlık açılınca yüklenir). */
export interface RelatedCatalog extends RelationHeading {
  fields: ListColumn[];
  relations: RelationHeading[];
}

/** Dışa aktarım bilgisi (K-91): listenin adı, dosya adındaki kısa ad, anlık eşik ve üst sınır. */
export interface ExportInfo {
  title: string;
  file_slug: string;
  sync_max_rows: number;
  max_rows: number;
  /** Arka planda hazırlanan dosyanın indirilebileceği süre (saat). */
  file_hours: number;
}

export interface ColumnsResponse {
  /** Parça büyüklüğü: SystemSetting ListChunkSize; tablo bir istekte bundan fazlasını istemez. */
  chunk_size: number;
  columns: ListColumn[];
  export: ExportInfo;
  /** İlişkili alanların birinci seviye başlıkları (K-182); ilişkisi olmayan listede boş. */
  relations?: RelationHeading[];
  /** Dönem tablosu (K-184): dönemler seçili senaryonun ufkundan; pivotta İlk · Son dönem değeri sunulur. */
  period_table?: boolean;
  /** Ürünün Standart görünümündeki pivot (görünüm içeriğindeki `pivot` biçiminde). */
  standard_pivot?: unknown;
  /** Kaynağı senaryoya göre kurulan liste (K-185; ör. kapasite girişleri): istekler seçili senaryoyu taşır. */
  scenario_list?: boolean;
  /** Grafik ilk açıldığında serinin alanı (K-186). */
  chart_value?: string;
  /** Hazır hesaplanan değerler: pivot panelinde seçilince işlenenleriyle birlikte eklenir. */
  calculated_values?: CalculatedValue[];
  /** Ağaç kipinin alan çiftleri (K-214): kayıt (`key`) ve üst kayıt (`parent`) alanı; çifti olmayan listede yok. */
  trees?: TreePair[];
}

/** Ağaç kipinin alan çifti (K-214, docs/08 "Ağaç çiftleri"). */
export interface TreePair {
  id: string;
  label: string;
  key: string;
  parent: string;
}

export interface CalculatedValue {
  name: string;
  a: { field: string; fn: string };
  op: "div" | "mul" | "add" | "sub";
  b: { field: string; fn: string };
  percent: boolean;
  decimals: number;
}

// Dönem tablosunda (K-184) her istek seçili senaryoyu taşır: liste adı → senaryo. Tablo bileşeni kolonlar gelince yazar.
const LIST_SCENARIO = new Map<string, number>();
export function setListScenario(list: string, scenarioId: number | undefined): void {
  if (scenarioId === undefined) LIST_SCENARIO.delete(list);
  else LIST_SCENARIO.set(list, scenarioId);
}

/** Excel'e aktarım kapsamı (K-91, docs/08 "Dışa aktarım"). */
export interface ExportScope {
  rows: "filtered" | "all";
  columns: "visible" | "all";
}

export interface ExportRequest {
  fields: string[];
  widths: Record<string, number>;
  sort: SortItem[];
  filters: ListFilter[];
  group_by: string[];
  aggregates: Record<string, AggSpec>;
  /** Aktif ve görünen kolonların kuralları; Excel hücresine uygulanır (K-95). */
  rules: FormatRule[];
  scope: ExportScope;
  /** Grafik seçimi (K-179): "ekrandaki filtrelerle" kapsamında uygulanır. */
  chart_selection?: ChartSelection;
  /** "Grafiği ekle" (K-179): grafiğin görseli (PNG, base64); dosyaya "Grafik" sayfası eklenir. */
  chart_image?: string;
  /** Toplam satırı (K-210): son veri satırından sonra kalın "Toplam". */
  totals?: boolean;
}

/** Anlık: dosya gövdede (200). Arka plan: iş (202), bitince bildirim. */
export type ExportResult =
  | { kind: "file"; blob: Blob; fileName: string }
  | { kind: "job"; job_id: number; file_name: string; rows: number };

export type TextOp = "contains" | "not_contains" | "equals" | "starts_with";
export type NumberOp = "between" | "eq" | "gt" | "lt";
export type RelativeDate = "this_week" | "next_4_weeks";

export interface ListFilter {
  field: string;
  op: TextOp | NumberOp | "in" | "relative" | "empty";
  value?: string | number;
  values?: ListValue[];
  min?: number;
  max?: number;
  from?: string;
  to?: string;
  /** Liste filtresinde: değerler ya da boş (U-13). */
  empty?: boolean;
}

export interface SortItem {
  field: string;
  dir: "asc" | "desc";
}

/** Koşullu biçim kuralı (U-24, K-95, docs/08 "Koşullu biçim kuralları"). */
export type RuleOp = "gt" | "lt" | "between" | "eq" | "empty" | "relative" | "equals" | "contains" | "starts_with" | "in"
  | "always";  // "Her zaman": koşulsuz kolon biçimi
export type RuleIcon = "arrow_up" | "arrow_down" | "dot" | "warning" | "check" | "cross" | "flag" | "star";
export const RULE_ICONS: RuleIcon[] = ["arrow_up", "arrow_down", "dot", "warning", "check", "cross", "flag", "star"];
export const MAX_RULES = 20;

export interface RuleCondition {
  op: RuleOp;
  value?: string | number;
  values?: ListValue[];
  min?: number;
  max?: number;
  from?: string;
  to?: string;
  /** Sayı ve tarihte gt/lt/eq için sabit değer yerine başka alan (aynı tipte). */
  field_ref?: string;
  /** Sayı alanı karşılaştırmasında boşları 0 say (yoksa: evet). */
  empty_as_zero?: boolean;
}

export interface RuleFormat {
  fill?: string;
  color?: string;
  bold?: boolean;
  icon?: RuleIcon;
  /** İkonun rengi (yoksa ikonun varsayılan rengi; Excel'de ikon hücrenin yazı rengiyle). */
  icon_color?: string;
  /** Boyama (K-211): "badge" yalnız değer, yuvarlak köşeli etiket; yoksa hücre. Yalnız zeminle; Excel'de hücre. */
  paint?: "badge";
}

export interface RuleSpec {
  field: string;
  condition: RuleCondition;
}

export interface FormatRule extends RuleSpec {
  id: string;
  enabled: boolean;
  format: RuleFormat;
}

export interface GroupKey {
  field: string;
  value: ListValue | null;
}

export interface QueryRequest {
  fields: string[];
  sort: SortItem[];
  filters: ListFilter[];
  offset: number;
  limit: number;
  group_key?: GroupKey[];
  /** Grafik seçimi (K-179). */
  chart_selection?: ChartSelection;
  /** Koşullu biçim (K-95): satırlar _rules ile döner (tutan kuralların bu listedeki sırası). */
  rules?: RuleSpec[];
}

/** Grup ağacı düğümü (K-90): key kökten bu gruba kadar değerler; null boş grup. */
export interface GroupNode {
  key: (ListValue | null)[];
  count: number;
  aggregates: Record<string, number | null>;
  mixed_units: string[];
  unit_decimals: Record<string, number>;
  children?: GroupNode[];
}

/** Toplam satırı (K-210): süzgeçten geçen bütün satırların ara toplamları. */
export interface TotalsResponse {
  count: number;
  aggregates: Record<string, number | null>;
  mixed_units: string[];
  unit_decimals: Record<string, number>;
}

export interface GroupsResponse {
  groups: GroupNode[];
  aggregates: Record<string, number | null>;
  mixed_units?: string[];
  unit_decimals?: Record<string, number>;
  leaf_groups: number;
  filtered: number;
  total: number;
}

/** Kayıtlı görünüm içeriği, sürüm 1 (K-89, docs/08). Genişlik rem. */
export interface AbovePane { height: number; zoom: number }
export const ABOVE_DEFAULT: AbovePane = { height: 0.4, zoom: 1 };
export const ABOVE_MAX_ZOOM = 12;
export const clampAbove = (p: Partial<AbovePane> | null | undefined): AbovePane => ({
  height: Math.min(0.85, Math.max(0.15, Math.round((Number(p?.height) || ABOVE_DEFAULT.height) * 1000) / 1000)),
  zoom: Math.min(ABOVE_MAX_ZOOM, Math.max(1, Number(p?.zoom) || 1)),
});

export interface ViewDefinition {
  v: 1;
  columns: { field: string; width?: number | null }[];
  pinned: number;
  sort: SortItem[];
  filters: ListFilter[];
  group_by: string[];
  /** Varsayılandan farklı seçilen ara toplam türleri (K-90). */
  aggregates?: Record<string, AggSpec>;
  /** Koşullu biçim kuralları, sıralı: üstteki kazanır (K-95). */
  rules?: FormatRule[];
  /** Tablonun grafiği (K-178); yoksa grafik kapalı. */
  chart?: ChartConfig | null;
  /** Pivot görünümü (K-183); yoksa pivot kurulmamış. */
  pivot?: PivotConfig | null;
  /** Tablonun üstündeki bölme (ör. Geçerlilik zaman çubuğu, K-188): yükseklik oranı ve yakınlaştırma; yoksa varsayılan. */
  above?: AbovePane | null;
  /** Gantt görünüm kipi (K-208): ayar, açık mı, dönem süzgeci; yoksa Gantt kurulmamış. */
  gantt?: GanttViewConfig | null;
  /** Toplam satırı (K-210): açıksa true; kapalıyken anahtar yok. */
  totals?: boolean;
  /** Ağaç kipi (K-214): seçilen alan çiftinin kimliği; yoksa düz tablo. */
  tree?: string | null;
}

export interface SavedView {
  id: number;
  name: string;
  owner_user_id: number;
  owner_name: string;
  is_shared: boolean;
  is_owner: boolean;
  updated_at: string;
  definition: ViewDefinition;
  warnings: string[];
}

/** Şirket Standart'ı (K-162): System owner ya da Admin'in kaydettiği Standart. */
export interface StandardView {
  definition: ViewDefinition;
  warnings: string[];
  updated_by_name: string;
  updated_at: string;
}

/** Hazır görünüm (K-213): ürünle gelen, adı olan görünüm; System owner düzenler, "Ürün varsayılanına dön". */
export interface ViewPreset {
  name: string;
  title: string;
  definition: ViewDefinition;
  edited: boolean;
  updated_by_name: string | null;
  updated_at: string | null;
  warnings: string[];
}

export interface ViewsResponse {
  views: SavedView[];
  default_view_id: number | null;
  standard?: StandardView | null;
  can_edit_standard?: boolean;
  /** Kapsamın hazır görünümleri, sırasıyla (K-213); seçicinin başında, kullanıcının varsayılanı yoksa ilki açılır. */
  presets?: ViewPreset[];
  can_edit_presets?: boolean;
  /** Görünümlerin kullandığı ilişkili alanların kolon bilgisi (K-182). */
  related_columns?: ListColumn[];
}

export type Row = { Id: number } & Record<string, unknown>;

export interface QueryResponse {
  rows: Row[];
  offset: number;
  filtered: number;
  total: number;
}

export interface ValueCount {
  /** null: boş değerlerin sayısı (U-13). */
  value: ListValue | null;
  count: number;
}

/** viewScope: görünümlerin kapsamı (K-208; ör. "gantt": Gantt ekranının görünümleri tablonun kendi ekranındakilerden ayrı). */
export function listApi(list: string, viewScope?: string) {
  const base = `/api/${list}`;
  const vq = viewScope ? `?scope=${encodeURIComponent(viewScope)}` : "";
  /** Dönem tablosunda isteğe senaryo eklenir; gövdede zaten varsa (haftalık dönem) o kalır. */
  const sc = <T extends object>(body: T): T => {
    const id = LIST_SCENARIO.get(list);
    return id === undefined ? body : { scenario_id: id, ...body };
  };
  return {
    columns: (signal?: AbortSignal) => getJson<ColumnsResponse>(`${base}/columns`, signal),
    /** Bir ilişkinin alanları ve alt ilişkileri (İlişkili alanlar, K-182). */
    related: (path: string, signal?: AbortSignal) => getJson<RelatedCatalog>(`${base}/related?path=${encodeURIComponent(path)}`, signal),
    query: (body: QueryRequest, signal?: AbortSignal) => postJson<QueryResponse>(`${base}/query`, sc(body), signal),
    /** Filtredeki satırların kimlikleri (çoklu seçim, K-171): en çok 10.000; truncated: fazlası var. */
    ids: (filters: ListFilter[], signal?: AbortSignal, selection?: ChartSelection) =>
      postJson<{ ids: string[]; truncated: boolean }>(`${base}/ids`, sc({ filters, ...(selection ? { chart_selection: selection } : {}) }), signal),
    values: (body: { field: string; search: string; filters: ListFilter[] }, signal?: AbortSignal) =>
      postJson<ValueCount[]>(`${base}/values`, sc(body), signal),
    groups: (body: { group_by: string[]; fields: string[]; aggregates: Record<string, AggSpec>; filters: ListFilter[];
                     sort: SortItem[]; chart_selection?: ChartSelection }, signal?: AbortSignal) =>
      postJson<GroupsResponse>(`${base}/groups`, sc(body), signal),
    /** Toplam satırı (K-210): gruplamanın isteği, gruplama alanı ve sıralama olmadan. */
    totals: (body: { fields: string[]; aggregates: Record<string, AggSpec>; filters: ListFilter[]; chart_selection?: ChartSelection }, signal?: AbortSignal) =>
      postJson<TotalsResponse>(`${base}/totals`, sc(body), signal),
    /** Tablonun grafiği için toplama (K-178): listeyle aynı filtre ve yetki. */
    chart: (body: ChartRequest, signal?: AbortSignal) => postJson<ChartData>(`${base}/chart`, sc(body), signal),
    /** Pivot Excel'e, ekrandaki şekille (K-183). */
    pivotExport: async (body: unknown) => {
      const r = await ensureOk(await fetch(`${base}/pivot/export`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sc(body as object)) }));
      return { blob: await r.blob(), fileName: fileNameFrom(r.headers.get("Content-Disposition"), "smartchain_pivot.xlsx") };
    },
    /** Pivot (K-183): satır × sütun × değer; satırlar parça parça (offset, limit). */
    pivot: (body: PivotRequest, signal?: AbortSignal) => postJson<PivotData>(`${base}/pivot`, sc(body), signal),
    /** Dağılım grafiğinin noktaları (K-179): en çok 2.000; aşımda eşit aralıklı örnekleme. */
    points: (body: PointsRequest, signal?: AbortSignal) => postJson<PointsData>(`${base}/chart/points`, sc(body), signal),
    /** Grafiğin verisi Excel'e (K-179): Veri, Bilgi ve Grafik sayfaları. */
    chartExport: async (body: { kind: ChartKind; chart?: ChartRequest; points?: PointsRequest; image?: string; title: string }) => {
      const sent = { ...body, ...(body.chart ? { chart: sc(body.chart) } : {}), ...(body.points ? { points: sc(body.points) } : {}) };
      const r = await ensureOk(await fetch(`${base}/chart/export`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sent) }));
      return { blob: await r.blob(), fileName: fileNameFrom(r.headers.get("Content-Disposition"), "smartchain_grafik.xlsx") };
    },
    /** Görsel (PNG) indirmesinin izi ve dosya adı (K-179): görsel tarayıcıda üretilir. */
    chartExportLog: (body: { kind: ChartKind }) => postJson<{ file_name: string }>(`${base}/chart/export-log`, body),
    // Kullanıcı oturumdan gelir (K-97).
    views: (signal?: AbortSignal) => getJson<ViewsResponse>(`${base}/views${vq}`, signal),
    createView: (body: { name: string; is_shared: boolean; definition: ViewDefinition }) =>
      sendJson<SavedView>("POST", `${base}/views${vq}`, body),
    updateView: (id: number, body: { name?: string; is_shared?: boolean; definition?: ViewDefinition }) =>
      sendJson<SavedView>("PUT", `${base}/views/${id}${vq}`, body),
    deleteView: (id: number) => sendJson<void>("DELETE", `${base}/views/${id}${vq}`),
    saveStandard: (definition: ViewDefinition) => sendJson<StandardView>("PUT", `${base}/views/standard${vq}`, { definition }),
    resetStandard: () => sendJson<void>("DELETE", `${base}/views/standard${vq}`),
    /** Hazır görünüm (K-213): yalnız System owner düzenler ve ürün varsayılanına döndürür. */
    savePreset: (name: string, definition: ViewDefinition) => sendJson<ViewPreset>("PUT", `${base}/views/presets/${encodeURIComponent(name)}${vq}`, { definition }),
    resetPreset: (name: string) => sendJson<ViewPreset>("DELETE", `${base}/views/presets/${encodeURIComponent(name)}${vq}`),
    export: async (body: ExportRequest): Promise<ExportResult> => {
      const r = await ensureOk(await fetch(`${base}/export`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sc(body)),
      }));
      if (r.status === 202) return { kind: "job", ...(await r.json() as { job_id: number; file_name: string; rows: number }) };
      return { kind: "file", blob: await r.blob(), fileName: fileNameFrom(r.headers.get("Content-Disposition"), "smartchain.xlsx") };
    },
    setDefaultView: (viewId: number | null) =>
      sendJson<{ default_view_id: number | null }>("PUT", `${base}/views/default${vq}`, { view_id: viewId }),
  };
}
