// Gantt modeli (K-208, docs/12 "Gantt standardı"): satır tablosu + zaman ekseni + bir ya da birden çok kutu ekseni. Saf işlevler: ayarın
// biçimi (`view.gantt`; hazır ayar aynı biçimde, görünüme ait `open` ve `period` olmadan; eski biçim okunurken çevrilir), renk ve ikon koşulları
// (istemcide; işleç adları tablodaki koşullu biçimle aynı, göreli tarih dahil), alana göre kalıcı renk, satırın bölme ve eksen yerleşimi (kutular
// bölmede ortalanır, dört yanda eşit boşluk), çok dönemli kutuların şeritlere dizilmesi, zaman ekseninin sütunları (tek satır başlık), dönem
// filtresi, odak alanları. Terimler: kutu (bir kaydın Başlangıç'ından Bitiş'ine dönemlerdeki görünümü), kutu ekseni (bir kaynağın kutuları),
// kutu bilgisi (kutunun içinde yazan alanlar).
import { fold } from "../../format";
import { tr } from "../../i18n/tr";
import { describeRule } from "../../table/rules";
import type { ListColumn, RuleCondition, RuleIcon } from "../../table/types";
import { suggestText } from "../contrast";
import { DEFAULT_TEXT, tokenColor } from "../palette";

export interface GanttRule { field: string; condition: RuleCondition; color: string }
export type GanttColor =
  | { type: "single"; color: string }
  | { type: "field"; field: string; map?: Record<string, string> }
  | { type: "rules"; color: string; rules: GanttRule[] };
/** İkon koşulu; renk paletten (boşsa ikonun kendi rengi). */
export interface GanttIcon { icon: RuleIcon; field: string; condition: RuleCondition; color?: string | null }
export type GanttWeight = "bold" | "normal" | "light";
export type GanttSeparator = "dot" | "slash";
/** Kutu bilgisi alanları arasındaki ayraç (K-216). */
export const SEPARATORS: Record<GanttSeparator, string> = { dot: " · ", slash: " / " };
/** Yazı kalınlığı: pakete gömülü kalınlıklar 400 · 500 · 600 (Instrument Sans'ın 300'ü yok); "Normal" kutu yazısının olağan kalınlığıdır. */
export const WEIGHTS: Record<GanttWeight, number> = { bold: 600, normal: 500, light: 400 };

export interface GanttAxis {
  /** Kutu kaynağı (liste adı); satır bağı otomatik (sunucu). */
  source: string;
  /** Başlangıç: kutunun ilk dönemi bu tarihin dönemi. */
  start: string;
  /** Bitiş: kutu bu tarihin dönemine kadar uzanır; boşsa tek dönem. */
  end: string | null;
  /** Dolgu: Tam (box) ya da Oransal (fill). */
  look: "box" | "fill";
  /** Oransal dolguda oran alanı ve yönü. */
  fill: { field: string; direction: "horizontal" | "vertical" } | null;
  /** Kutu yüksekliği (standart yazı boyutunda px). */
  height: number;
  /** Aynı döneme düşen kutular alt alta ya da yan yana. */
  stack: "below" | "beside";
  info: string[];
  /** Kutu bilgisindeki alanın yazı kalınlığı (yoksa Normal). */
  weights: Record<string, GanttWeight>;
  /** Kutu bilgisi ayracı: " · " ya da " / " (K-216). */
  separator: GanttSeparator;
  /** hide: kutu bilgisi alanlarının hepsi boş ya da 0 olan kutu çizilmez (K-216). */
  empty: "show" | "hide";
  tip: string[];
  color: GanttColor;
  icons: GanttIcon[];
  drag: boolean;
  pane: number;
  width: number;
}

export type FocusKey = "material" | "pegging" | "customer" | "order" | "allocation";
export const FOCUS_KEYS: readonly FocusKey[] = ["material", "pegging", "customer", "order", "allocation"];

/** Satır başlığının sütunu: alan, isteğe bağlı alt satır alanı, genişlik (rem). */
export interface GanttRowColumn { field: string; sub: string | null; width: number }

export interface GanttConfig {
  row: { columns: GanttRowColumn[] };
  /** Bölmeler alt alta ya da yan yana. */
  panes: "stacked" | "side";
  /** Şeritte görünen odak seçenekleri. */
  focus: FocusKey[];
  axes: GanttAxis[];
}

/** Dönem filtresi (yalnız Gantt'a): plan dönemlerinin sıra numaraları (1 = ilk dönem); ufuk bugünle kaydığı için tarih değil sıra saklanır. */
export interface GanttRange { from: number | null; to: number | null }

/** Görünümle saklanan Gantt (`view.gantt`): ayar + açık mı + dönem filtresi. */
export interface GanttViewConfig extends GanttConfig { v: 1; open: boolean; period: GanttRange | null }

export const MAX_AXES = 4;
export const MAX_AXIS_FIELDS = 12;
export const MAX_COLOR_RULES = 12;
export const MAX_ICONS = 6;
export const MAX_ROW_COLUMNS = 4;
export const ROW_COLUMN_MIN = 4;
export const ROW_COLUMN_MAX = 40;

const axisDefaults = (a: Partial<GanttAxis> & { date?: string; weight?: GanttWeight }): GanttAxis => {
  const { date, weight, ...rest } = a;
  const info = rest.info ?? [];
  const weights = rest.weights ?? (weight && weight !== "normal" ? Object.fromEntries(info.map((f) => [f, weight])) : {});
  return {
    source: "", look: "box", fill: null, height: 20, stack: "below", separator: "dot", empty: "show", tip: [],
    color: { type: "single", color: tokenColor("indigo-500") }, icons: [], drag: false, pane: 1, width: 2,
    ...rest, start: rest.start || date || "", end: rest.end ?? null, info, weights: { ...weights },
  };
};

type RawRow = { columns?: GanttRowColumn[]; title?: string; sub?: string | null };
type RawGantt = Omit<Partial<GanttViewConfig>, "row" | "axes"> & { row: RawRow; axes: (Partial<GanttAxis> & { date?: string; weight?: GanttWeight })[] };

/** Saklanan ya da sunucudan gelen ayarı tam biçime getirir (eski biçim: tek satır başlığı, `date`, eksen düzeyinde `weight`). */
export function normalizeGantt(raw: RawGantt, open = raw.open ?? true): GanttViewConfig {
  const range = raw.period && (raw.period.from || raw.period.to) ? { from: raw.period.from ?? null, to: raw.period.to ?? null } : null;
  const row = raw.row.columns ?? [{ field: raw.row.title ?? "", sub: raw.row.sub ?? null, width: 15.5 }];
  return { v: 1, open, row: { columns: row.map((c) => ({ field: c.field, sub: c.sub ?? null, width: c.width ?? 12 })) }, panes: raw.panes ?? "stacked",
           focus: [...(raw.focus ?? [])], axes: raw.axes.map(axisDefaults), period: range };
}

/** Hazır ayar yalnız ayardır: görünüme ait anahtarlar çıkar. */
export function presetOf(g: GanttViewConfig): GanttConfig {
  const { v: _v, open: _open, period: _period, ...config } = g;
  return config;
}

/** Karşılaştırma (görünüm "değişti" işareti): kararlı JSON. */
export const ganttKey = (g: GanttConfig | GanttViewConfig | null | undefined) => (g ? JSON.stringify(normalizeGantt(g as unknown as RawGantt)) : "null");

export interface GanttDateField { field: string; label: string }

/** "Boş kutuyu çizme" (K-216): kutu bilgisi alanlarının hepsi boş ya da 0. Kutu bilgisi yoksa boş sayılmaz. */
export function emptyBox(axis: GanttAxis, values: Record<string, unknown>): boolean {
  return axis.info.length > 0 && axis.info.every((f) => { const v = values[f]; return v === null || v === undefined || v === "" || Number(v) === 0; });
}

/** Yeni kutu ekseni: kaynağın ilk tarihi Başlangıç, ikincisi Bitiş; ilk metin alanı kutu bilgisi ve ipucu; bir sonraki bölmede. */
export function newAxis(source: string, columns: readonly ListColumn[], dates: readonly GanttDateField[], pane: number): GanttAxis {
  const first = columns.find((c) => c.type === "text") ?? columns[0];
  return axisDefaults({ source, start: dates[0]?.field ?? "", end: dates[1]?.field ?? null, pane, info: first ? [first.field] : [], tip: first ? [first.field] : [] });
}

export interface GanttPeriod { no: number; type: string; label: string; start: string; end: string; month: string; days: number }
/** Kutu: `period` Başlangıç'ın dönemi, `end` Bitiş'in dönemi (dönem başları); `dates` gerçek tarihler (ipucunda). */
export interface GanttBox { id: number; row: number; period: string; end?: string; dates?: { start: string; end: string | null }; values: Record<string, unknown> }
export interface GanttRow { id: number; cells: { title: string; sub: string }[] }
/** Kutu kaynağı (sunucu): bağ alanı, Başlangıç ve Bitiş olabilen tarih alanları, odak alanları, pegging bağı ve odağın adı, sabitleme alanı. */
export interface GanttSource {
  list: string; title: string; link: string; dates: GanttDateField[]; focus: Partial<Record<FocusKey, string>>; pegging: boolean;
  pegging_label?: string | null; fixed?: string | null;
}

// --- koşullar -----------------------------------------------------------------------------------------------------------------------------
/** Sayıda koşul, ekranda yazan yuvarlanmış değere uygulanır (docs/12 doluluk skalasının kuralı): yüzde alanında yüzde değeri, alanın ondalığıyla. */
function shown(col: ListColumn | undefined, v: number): number {
  const decimals = col?.decimals ?? 4;
  return Number((col?.percent ? v * 100 : v).toFixed(decimals));
}

const isEmpty = (v: unknown) => v === null || v === undefined || v === "";
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** Göreli tarih aralığı [başlangıç, bitiş): tablodaki koşullu biçimle aynı (ISO hafta, Pazartesi başlar). */
export function relativeRange(value: string, today: Date = new Date()): [string, string] {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - ((today.getDay() + 6) % 7));
  const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + 7 * (value === "this_week" ? 1 : 4));
  return [iso(start), iso(end)];
}

export function matches(c: RuleCondition, value: unknown, col: ListColumn | undefined, values?: Record<string, unknown>, today?: Date): boolean {
  if (c.op === "always") return true;
  if (c.op === "empty") return isEmpty(value);
  if (c.op === "in") return (c.values ?? []).some((x) => x === value);
  if (isEmpty(value)) return false;
  if (c.op === "relative") {
    const [from, to] = relativeRange(String(c.value ?? "this_week"), today);
    const d = String(value).slice(0, 10);
    return d >= from && d < to;
  }
  if (c.op === "gt" || c.op === "lt" || c.op === "eq") {
    const other = c.field_ref ? values?.[c.field_ref] : c.value;
    if (isEmpty(other)) return false;
    if (typeof value === "string") {   // tarih: ISO metin sırası
      const a = value.slice(0, 10), b = String(other).slice(0, 10);
      return c.op === "gt" ? a > b : c.op === "lt" ? a < b : a === b;
    }
    const a = shown(col, Number(value)), b = shown(col, Number(other));
    return c.op === "gt" ? a > b : c.op === "lt" ? a < b : a === b;
  }
  if (c.op === "between") {
    if (typeof value === "string") return (!c.from || value.slice(0, 10) >= c.from) && (!c.to || value.slice(0, 10) <= c.to);
    const a = shown(col, Number(value));
    return (c.min === undefined || a >= shown(col, c.min)) && (c.max === undefined || a <= shown(col, c.max));
  }
  const text = fold(String(value)), wanted = fold(String(c.value ?? ""));
  if (c.op === "equals") return text === wanted;
  if (c.op === "contains") return text.includes(wanted);
  if (c.op === "starts_with") return text.startsWith(wanted);
  return false;
}

// --- renk ---------------------------------------------------------------------------------------------------------------------------------
/** Alana göre renkte değerlerin renkleri grafik serilerinin renkleridir (U-5). */
export const CYCLE: string[] = Array.from({ length: 12 }, (_, i) => tokenColor(`chart-${i + 1}`));

export type Columns = Map<string, ListColumn>;

/** Değerin kalıcı sırası: alanın seçenek listesi varsa oradaki yeri, yoksa metninden türetilen sayı (aynı değer her açılışta aynı rengi alır). */
function stableIndex(value: string, col: ListColumn | undefined): number {
  const at = col?.values?.findIndex((v) => String(v) === value) ?? -1;
  if (at >= 0) return at;
  let h = 0;
  for (const ch of fold(value)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return h;
}

/** Alana göre renk: değer → renk (ayardaki harita, yoksa paletten kalıcı atanan renk). */
export function valueColors(color: GanttColor, boxes: readonly GanttBox[], columns?: Columns): Map<string, string> {
  const out = new Map<string, string>();
  if (color.type !== "field") return out;
  const col = columns?.get(color.field);
  const seen = [...new Set(boxes.map((b) => String(b.values[color.field] ?? "")))].sort((a, b) => a.localeCompare(b, "tr"));
  for (const v of seen) out.set(v, color.map?.[v] ?? CYCLE[stableIndex(v, col) % CYCLE.length]);
  return out;
}

export function colorOf(axis: GanttAxis, box: GanttBox, columns: Columns, byValue: Map<string, string>): string {
  const c = axis.color;
  if (c.type === "single") return c.color;
  if (c.type === "field") return byValue.get(String(box.values[c.field] ?? "")) ?? CYCLE[0];
  for (const r of c.rules) if (matches(r.condition, box.values[r.field], columns.get(r.field), box.values)) return r.color;
  return c.color;
}

/** Kutu ucundan istenen alanlar: kutu bilgisi, ipucu, dolgu, renk ve ikon alanları (kurala giren alan kutuda görünmese de) ve ekler (odak,
 *  sabitleme). Başlangıç ve Bitiş ayrı gönderilir. */
export function axisFields(axis: GanttAxis, extra: readonly string[] = []): string[] {
  const c = axis.color;
  const rules = c.type === "rules" ? c.rules : [];
  return [...new Set([
    ...axis.info, ...axis.tip, ...(axis.fill ? [axis.fill.field] : []), ...(c.type === "field" ? [c.field] : []),
    ...[...rules, ...axis.icons].flatMap((r) => [r.field, ...(r.condition.field_ref ? [r.condition.field_ref] : [])]), ...extra,
  ])];
}

export const textOn = (fill: string) => suggestText(fill, DEFAULT_TEXT);

export function iconsOf(axis: GanttAxis, box: GanttBox, columns: Columns): { icon: RuleIcon; color: string | null }[] {
  return axis.icons.filter((i) => matches(i.condition, box.values[i.field], columns.get(i.field), box.values)).map((i) => ({ icon: i.icon, color: i.color ?? null }));
}

/** Dolgu oranı (0–1): oran alanı yüzde alanıdır (oran saklanır); %100'ün üstü tam dolu çizilir. */
export function fillRatio(axis: GanttAxis, box: GanttBox): number {
  const v = axis.fill ? Number(box.values[axis.fill.field]) : NaN;
  return Number.isFinite(v) ? Math.min(1, Math.max(0, v)) : 0;
}

export interface LegendItem { key: string; color?: string; icon?: RuleIcon; iconColor?: string | null; label: string }

/** Açıklama şeridi: renk kuralları (sırayla, sonda "Diğerleri"), alana göre renkte değerler (en çok 8), ikon koşulları. */
export function legendOf(config: GanttConfig, columns: (source: string) => Columns, valueMaps: readonly Map<string, string>[]): LegendItem[] {
  const out: LegendItem[] = [];
  const add = (item: Omit<LegendItem, "key">) => {
    const key = `${item.color ?? item.icon} ${item.label}`;
    if (!out.some((x) => x.key === key)) out.push({ key, ...item });
  };
  config.axes.forEach((axis, i) => {
    const cols = columns(axis.source);
    const c = axis.color;
    if (c.type === "rules") {
      c.rules.forEach((r) => { if (cols.has(r.field)) add({ color: r.color, label: describeRule(r, cols) }); });
      add({ color: c.color, label: tr.gantt.others });
    }
    if (c.type === "field") [...(valueMaps[i] ?? [])].slice(0, 8).forEach(([v, color]) => add({ color, label: v || tr.gantt.emptyValue }));
    axis.icons.forEach((ic) => { if (cols.has(ic.field)) add({ icon: ic.icon, iconColor: ic.color ?? null, label: describeRule(ic, cols) }); });
  });
  return out;
}

/** Odak seçeneğinin adı; İlişkili odağının adı kaynağın tanımından (Kapasite yüklerinde "İlişkili üretimler"): Gantt'taki ilk pegging kaynağınınki,
 *  yoksa genel ad. */
export function focusName(key: FocusKey, axes: readonly { source: string }[], sources: readonly GanttSource[]): string {
  if (key !== "pegging") return tr.gantt.focusNames[key];
  return axes.map((a) => sources.find((s) => s.list === a.source)?.pegging_label).find(Boolean) ?? tr.gantt.focusNames.pegging;
}

/** Odak alanı: kutunun kaynağında odak seçeneğinin alanı (yoksa kutu odaktan etkilenmez). */
export const focusField = (source: GanttSource | undefined, key: FocusKey | null): string | null =>
  (key && key !== "pegging" ? source?.focus[key] ?? null : null);

// --- zaman ekseni (tek satır başlık; tam tarih aralığı ipucunda) ------------------------------------------------------------------------
/** Sütun genişliği (rem, %100'de) dönem tipine göre; yakınlaştırma yalnız bu genişliği ölçekler, eksen dönem dönem kalır. */
const TYPE_REM: Record<string, number> = { "Gün": 5, "Hafta": 10, "Ay": 16, "Çeyrek": 18, "Yıl": 20 };

export interface GanttColumn { period: GanttPeriod; x: number; width: number; today: boolean }
export interface TimeAxis { columns: GanttColumn[]; width: number; todayX: number | null; index: Map<string, number> }

const ddmm = (s: string) => `${s.slice(8, 10)}.${s.slice(5, 7)}`;

/** Dönemin başlığı: haftalık "H7 · 08.02" (hafta + başlangıç günü), günlük "08.02", aylık ve daha uzun dönemin adı ("Haz 2027"). */
export function periodHeader(p: GanttPeriod): string {
  if (p.type === "Hafta") {
    const week = /^H(\d+)/.exec(p.label)?.[1];
    return week ? `H${week} · ${ddmm(p.start)}` : `${p.label} · ${ddmm(p.start)}`;
  }
  if (p.type === "Gün") return ddmm(p.start);
  return p.label;
}

/** Dönem filtresinin içindeki dönemler (sıra numarasıyla; uçlar dahil). */
export function inRange(periods: readonly GanttPeriod[], range: GanttRange | null): GanttPeriod[] {
  if (!range || (range.from === null && range.to === null)) return [...periods];
  return periods.filter((p) => (range.from === null || p.no >= range.from) && (range.to === null || p.no <= range.to));
}

const dayNo = (s: string) => Math.round(Date.UTC(Number(s.slice(0, 4)), Number(s.slice(5, 7)) - 1, Number(s.slice(8, 10))) / 86_400_000);

export function timeAxis(periods: readonly GanttPeriod[], zoom: number, today: string | null): TimeAxis {
  const columns: GanttColumn[] = [];
  let x = 0, todayX: number | null = null;
  for (const period of periods) {
    const width = (TYPE_REM[period.type] ?? 10) * zoom;
    const isToday = today !== null && period.start <= today && today <= period.end;
    if (isToday) todayX = x + ((dayNo(today!) - dayNo(period.start)) / Math.max(1, period.days)) * width;
    columns.push({ period, x, width, today: isToday });
    x += width;
  }
  return { columns, width: x, todayX, index: new Map(columns.map((c, i) => [c.period.start, i])) };
}

/** "Sığdır": bütün dönemler görünen genişliğe (rem) sığacak yakınlaştırma. */
export function fitZoom(periods: readonly GanttPeriod[], availableRem: number): number {
  const natural = periods.reduce((sum, p) => sum + (TYPE_REM[p.type] ?? 10), 0);
  return natural > 0 && availableRem > 0 ? availableRem / natural : 1;
}

/** Satır başlığının genişliği (rem): sütunların toplamı. */
export const headerRem = (config: GanttConfig) => config.row.columns.reduce((sum, c) => sum + c.width, 0);

// --- satır yerleşimi (ölçüler standart yazı boyutunda px; çizimde rem'e çevrilir) -----------------------------------------------------
const GAP = 3;          // kutular arası
const PAD = 4;          // satırın içerikle arasındaki en az boşluk
const BETWEEN = 7;      // eksenler ve bölmeler arası
const MIN_ROW = 44;
const MIN_STRETCH = 30;
const MAX_INSET = 8;    // kutunun yan boşluğu en çok
export const PX = 13;   // standart yazı boyutu: px → rem

export interface AxisPlace { axis: number; fx: number; fw: number; top: number; height: number; boxHeight: number; stretch: boolean }
export interface RowPlace {
  height: number;
  /** Kutunun dönem kenarından yan boşluğu (px): dikey boşlukla eşit (dört yanda eşit), en az PAD, en çok MAX_INSET. */
  inset: number;
  axes: AxisPlace[];
  /** Yatay ayraçlar (eksenler ve bölmeler arasında): dönemin içindeki pay (fx, fw). */
  bands: { y: number; fx: number; fw: number }[];
  /** Dikey ayraçlar (bir dönemin içinde yan yana duran eksenler arasında). */
  seps: { fx: number; top: number | null; height: number | null }[];
}

const stretches = (a: GanttAxis) => a.look === "fill" && a.fill?.direction === "vertical";

/**
 * Bir satırın bölme ve eksen yerleşimi. most[i]: i. eksende üst üste gelen en çok kutu (şerit) sayısı (alt alta dizilimde yüksekliği belirler).
 * Bölmeler yan yanaysa her dönem bölmelere genişlik payıyla bölünür ve bölmenin eksenleri alt alta durur; alt altaysa bölmeler satırda alt
 * alta, bölmenin eksenleri dönemin içinde yan yana durur. İçerik satırda dikey ortalanır.
 */
export function placeRow(config: GanttConfig, most: readonly number[]): RowPlace {
  const info = config.axes.map((a, i) => {
    const stretch = stretches(a);
    const lines = a.stack === "beside" ? Math.max(1, most[i] ?? 0) : Math.max(1, most[i] ?? 0);
    return { a, i, stretch, natural: stretch ? Math.max(a.height, MIN_STRETCH) : lines * (a.height + GAP) - GAP, fx: 0, fw: 1, top: 0, height: 0 };
  });
  const panes = [...new Set(config.axes.map((a) => a.pane))].sort((x, y) => x - y);
  const bands: RowPlace["bands"] = [], seps: RowPlace["seps"] = [];
  let content = 0;
  if (config.panes === "side") {
    const paneWidth = (p: number) => Math.max(...info.filter((x) => x.a.pane === p).map((x) => x.a.width));
    const total = panes.reduce((sum, p) => sum + paneWidth(p), 0);
    const heights = new Map<number, number>();
    let fx = 0;
    panes.forEach((p, pi) => {
      const inPane = info.filter((x) => x.a.pane === p), fw = paneWidth(p) / total;
      let y = 0;
      inPane.forEach((x, k) => { x.fx = fx; x.fw = fw; x.top = y; x.height = x.natural; y += x.natural + (k < inPane.length - 1 ? BETWEEN : 0); });
      heights.set(p, y);
      content = Math.max(content, y);
      if (pi > 0) seps.push({ fx, top: null, height: null });
      fx += fw;
    });
    panes.forEach((p) => {
      const inPane = info.filter((x) => x.a.pane === p);
      if (inPane.every((x) => x.stretch)) {   // yalnız dikey dolan eksenler: satırın içerik yüksekliğini paylaşır
        const each = (content - BETWEEN * (inPane.length - 1)) / inPane.length;
        let y = 0;
        inPane.forEach((x) => { x.top = y; x.height = Math.max(20, each); y += x.height + BETWEEN; });
      } else {
        const shift = (content - (heights.get(p) ?? 0)) / 2;   // bölmenin içeriği dikey ortada
        inPane.forEach((x) => { x.top += shift; });
      }
    });
  } else {
    let y = 0;
    panes.forEach((p, pi) => {
      const inPane = info.filter((x) => x.a.pane === p);
      const total = inPane.reduce((sum, x) => sum + x.a.width, 0), paneHeight = Math.max(...inPane.map((x) => x.natural));
      let fx = 0;
      inPane.forEach((x, k) => {
        x.fx = fx; x.fw = x.a.width / total; x.height = x.stretch ? paneHeight : x.natural; x.top = y + (paneHeight - x.height) / 2;
        if (k > 0) seps.push({ fx, top: y - GAP, height: paneHeight + 2 * GAP });
        fx += x.fw;
      });
      y += paneHeight + (pi < panes.length - 1 ? BETWEEN : 0);
      if (pi < panes.length - 1) bands.push({ y: y - BETWEEN / 2, fx: 0, fw: 1 });
    });
    content = y;
  }
  const height = Math.max(MIN_ROW, content + 2 * PAD);
  const vpad = (height - content) / 2;
  info.forEach((x) => { x.top += vpad; });
  const out: RowPlace = { height, inset: Math.min(MAX_INSET, Math.max(PAD, vpad)), bands: bands.map((b) => ({ ...b, y: b.y + vpad })),
                          seps: seps.map((s) => (s.top === null ? s : { ...s, top: s.top + vpad })),
                          axes: info.map((x) => ({ axis: x.i, fx: x.fx, fw: x.fw, top: x.top, height: x.height, boxHeight: x.stretch ? x.height : x.a.height, stretch: x.stretch })) };
  if (config.panes === "side") {   // yan yana bölmelerde eksenler arası ayraç (bir bölmede birden çok eksen)
    panes.forEach((p) => {
      const inPane = out.axes.filter((x) => config.axes[x.axis].pane === p);
      inPane.slice(0, -1).forEach((x) => out.bands.push({ y: x.top + x.height + BETWEEN / 2, fx: x.fx, fw: x.fw }));
    });
  }
  return out;
}

// --- kutuların satıra, döneme ve şeride dağıtılması --------------------------------------------------------------------------------------
/** Yerleşmiş kutu: from–to dönem sırası (bütün dönemler listesinde, uçlar dahil); alt alta dizilimde şerit, yan yanada k / n. */
export interface PlacedBox { box: GanttBox; from: number; to: number; lane: number; lanes: number; beside: boolean }
export interface AxisLayout { byRow: Map<number, PlacedBox[]>; most: Map<number, number> }

/**
 * Kutuları satırlara ve şeritlere dağıtır. Alt alta: kutular Başlangıç sırasıyla, çakışmayan ilk şeride (çok dönemli kutu birden çok dönem kaplar).
 * Yan yana: aynı dönemde başlayan tek dönemlik kutular dönemin genişliğini paylaşır; çok dönemli kutular onların altında şeritle dizilir.
 * index: dönem başı → bütün dönemler listesindeki sıra.
 */
export function layoutBoxes(boxes: readonly GanttBox[], index: Map<string, number>, stack: GanttAxis["stack"]): AxisLayout {
  const byRow = new Map<number, PlacedBox[]>(), most = new Map<number, number>();
  const rows = new Map<number, { box: GanttBox; from: number; to: number; order: number }[]>();
  boxes.forEach((box, order) => {
    const from = index.get(box.period);
    if (from === undefined) return;
    const to = Math.max(from, index.get(box.end ?? box.period) ?? from);
    let list = rows.get(box.row);
    if (!list) rows.set(box.row, (list = []));
    list.push({ box, from, to, order });
  });
  const lanesOf = (list: { from: number; to: number }[]) => {
    const ends: number[] = [];
    const lanes = list.map((x) => {
      let lane = ends.findIndex((e) => e < x.from);
      if (lane < 0) { lane = ends.length; ends.push(x.to); } else ends[lane] = x.to;
      return lane;
    });
    return { lanes, count: ends.length };
  };
  rows.forEach((list, row) => {
    list.sort((a, b) => a.from - b.from || a.order - b.order);
    const placed: PlacedBox[] = [];
    if (stack === "beside") {
      const single = list.filter((x) => x.from === x.to), spans = list.filter((x) => x.from !== x.to);
      const groups = new Map<number, typeof single>();
      single.forEach((x) => { const g = groups.get(x.from) ?? []; g.push(x); groups.set(x.from, g); });
      groups.forEach((g) => g.forEach((x, k) => placed.push({ box: x.box, from: x.from, to: x.to, lane: k, lanes: g.length, beside: true })));
      const below = single.length ? 1 : 0;
      const { lanes, count } = lanesOf(spans);
      spans.forEach((x, k) => placed.push({ box: x.box, from: x.from, to: x.to, lane: lanes[k] + below, lanes: 1, beside: false }));
      most.set(row, below + count);
    } else {
      const { lanes, count } = lanesOf(list);
      list.forEach((x, k) => placed.push({ box: x.box, from: x.from, to: x.to, lane: lanes[k], lanes: 1, beside: false }));
      most.set(row, count);
    }
    byRow.set(row, placed);
  });
  return { byRow, most };
}

/** Kutunun satırdaki yeri (px, satırın üstünden) ve dönem genişliğindeki payı. */
export function placeBox(place: AxisPlace, p: PlacedBox, boxHeight: number): { fx: number; fw: number; top: number } {
  if (p.beside) return { fx: place.fx + (place.fw * p.lane) / p.lanes, fw: place.fw / p.lanes, top: place.top };
  return { fx: place.fx, fw: place.fw, top: place.top + p.lane * (boxHeight + GAP) };
}

/** Kutu anahtarı: eksen, satır, kayıt (seçim, odak, oklar, sürükleme). */
export const boxKey = (axis: number, box: GanttBox) => `${axis}:${box.row}:${box.id}`;
