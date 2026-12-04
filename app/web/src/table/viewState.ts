// Tablo durumu ve kayıtlı görünüm içeriği (K-89, docs/08 "Görünümler"). Saf işlevler: dönüşüm, karşılaştırma, taşıma.
import { type ChartConfig, fitChart, normalizeChart } from "../ui/chart/chartModel";
import { type GanttConfig, ganttKey, type GanttViewConfig, normalizeGantt } from "../ui/gantt/ganttModel";
import { fitPivot, normalizePivot, type PivotConfig } from "./pivotModel";
import { type AbovePane, type AggSpec, clampAbove, type ColumnType, type CompareSpec, type FormatRule, type ListColumn, type ListFilter, type SortItem, type SummaryCard, type ViewDefinition } from "./types";

export interface TableState {
  /** Görünen alanlar, görünen sırada. */
  order: string[];
  /** Kullanıcının verdiği genişlikler (rem); yoksa tipin varsayılanı. */
  widths: Record<string, number>;
  /** Soldan sabit kolon sayısı (U-10). */
  pinned: number;
  sort: SortItem[];
  /** Alan başına en çok bir filtre. */
  filters: ListFilter[];
  groupBy: string[];
  /** Varsayılandan farklı seçilen ara toplam türleri (K-90). */
  aggregates: Record<string, AggSpec>;
  /** Koşullu biçim kuralları, sıralı; üstteki kazanır (U-24, K-95). */
  rules: FormatRule[];
  /** Tablonun grafiği (K-178): ayarları, açık ya da kapalı olması, düzeni ve yüksekliği görünümün parçasıdır; yoksa null. */
  chart: ChartConfig | null;
  /** Pivot görünümü (K-183): ayarları ve açık olması görünümün parçasıdır; yoksa null. */
  pivot: PivotConfig | null;
  /** Tablonun üstündeki bölmenin yüksekliği ve yakınlaştırması (K-188); değiştirilmediyse yok (varsayılan). */
  above?: AbovePane | null;
  /** Gantt görünüm kipi (K-208): ayarı, açık olması ve dönem filtresi görünümün parçasıdır; yoksa null. Alan filtresi tablonunkiyle ortaktır (filters). */
  gantt?: GanttViewConfig | null;
  /** Toplam satırı (K-210): açıksa true; görünümle saklanır. */
  totals?: boolean;
  /** Ağaç kipi (K-214): seçilen alan çiftinin kimliği; yoksa ya da null ise düz tablo. Görünümle saklanır. */
  tree?: string | null;
  /** Özet kartları (K-222): görünümle saklanır; yoksa ya da boşsa kart satırı yok. */
  cards?: SummaryCard[];
  /** Karşılaştırma kipi (K-225): görünümle saklanır; yoksa ya da null ise kapalı. */
  compare?: CompareSpec | null;
}

/** Tipin varsayılan genişliği (rem; 13 px'te 180 / 120 / 140 / 100 px). */
export const DEFAULT_WIDTH_REM: Record<ColumnType, number> = {
  text: 13.8462, number: 9.2308, integer: 9.2308, date: 9.2308, datetime: 10.7692, bool: 7.6923,
};
export const MIN_WIDTH_REM = 4;
export const MAX_WIDTH_REM = 60;
export const MAX_GROUP_FIELDS = 4;

export const clampWidth = (rem: number) => Math.min(MAX_WIDTH_REM, Math.max(MIN_WIDTH_REM, Math.round(rem * 100) / 100));

/** "Standart" görünüm: liste tanımındaki varsayılan alanlar ve sunucunun varsayılan sıralaması (K-89). Dönem tablosunda ürünün Standart'ı
 *  pivottur (K-184): liste tanımındaki pivot açık gelir. Gantt ekranında Standart'ın Gantt'ı hazır ayardır ve açık gelir (K-208). */
export function standardState(columns: ListColumn[], standardPivot?: unknown, standardGantt?: GanttConfig | null): TableState {
  const pivot = standardPivot ? fitPivot(normalizePivot(standardPivot as Parameters<typeof normalizePivot>[0]), columns) : null;
  return { order: columns.filter((c) => c.default_visible).map((c) => c.field), widths: {}, pinned: 0, sort: [],
           filters: [], groupBy: [], aggregates: {}, rules: [], chart: null, pivot,
           ...(standardGantt ? { gantt: normalizeGantt({ ...standardGantt, period: null }, true) } : {}) };
}

export function fromDefinition(def: ViewDefinition, columns: ListColumn[]): TableState {
  const known = new Set(columns.map((c) => c.field));
  if (def.compare) {  // karşılaştırma kipi (K-225): sıralama, filtre ve kurallar sanal alanlara (A · B · Fark · Fark %) bakabilir; sunucu doğruladı
    for (const c of columns) if (c.type === "number" || c.type === "integer") for (const p of ["a", "b", "d", "p"]) known.add(`${c.field}__${p}`);
    known.add("CompareSide");
  }
  const cols = def.columns.filter((c) => known.has(c.field));
  if (!cols.length) return standardState(columns);
  return {
    order: cols.map((c) => c.field),
    widths: Object.fromEntries(cols.filter((c) => typeof c.width === "number").map((c) => [c.field, c.width as number])),
    pinned: Math.min(def.pinned, cols.length),
    sort: def.sort.filter((s) => known.has(s.field)),
    filters: def.filters.filter((f) => known.has(f.field)),
    groupBy: def.group_by.filter((g) => known.has(g)),
    aggregates: Object.fromEntries(Object.entries(def.aggregates ?? {}).filter(([f]) => known.has(f))),
    rules: (def.rules ?? []).filter((r) => known.has(r.field) && (!r.condition_field || known.has(r.condition_field))
      && (!r.condition.field_ref || known.has(r.condition.field_ref))),
    chart: def.chart ? fitChart(normalizeChart(def.chart), columns) : null,
    pivot: fitPivot(normalizePivot(def.pivot), columns),
    above: def.above ? clampAbove(def.above) : null,
    gantt: def.gantt ? normalizeGantt(def.gantt) : null,
    ...(def.totals ? { totals: true } : {}),
    ...(def.tree ? { tree: def.tree } : {}),
    ...(def.cards?.length ? { cards: def.cards.filter((c) => known.has(c.field) && (!c.weight || known.has(c.weight))) } : {}),
    ...(def.compare ? { compare: fitCompare(def.compare, known) } : {}),
  };
}

/** Karşılaştırma ayarı (K-225): iyi yönde artık olmayan alan atılır. */
function fitCompare(c: CompareSpec, known: Set<string>): CompareSpec {
  const good = Object.fromEntries(Object.entries(c.good ?? {}).filter(([f, v]) => known.has(f) && (v === "up" || v === "down")));
  return { kind: c.kind, ...(c.kind === "scenario" ? { scenario_id: c.scenario_id ?? null } : {}), ...(Object.keys(good).length ? { good } : {}) };
}

export function toDefinition(s: TableState): ViewDefinition {
  return {
    v: 1,
    columns: s.order.map((field) => ({ field, width: s.widths[field] ?? null })),
    pinned: Math.min(s.pinned, s.order.length),
    sort: s.sort,
    filters: s.filters,
    group_by: s.groupBy,
    aggregates: s.aggregates,
    rules: s.rules,
    ...(s.chart ? { chart: s.chart } : {}),
    ...(s.pivot ? { pivot: s.pivot } : {}),
    ...(s.above ? { above: s.above } : {}),
    ...(s.gantt ? { gantt: s.gantt } : {}),
    ...(s.totals ? { totals: true } : {}),
    ...(s.tree ? { tree: s.tree } : {}),
    ...(s.cards?.length ? { cards: s.cards } : {}),
    ...(s.compare ? { compare: s.compare } : {}),
  };
}

/** Nesnenin kararlı biçimi: boş (undefined, null, "") anahtarlar atılır, anahtarlar sıralanır. */
const stable = (o: object) => Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== "").sort(([a], [b]) => a.localeCompare(b));

/** Karşılaştırma için kararlı biçim: boş anahtarlar atılır, filtreler alana göre sıralanır. */
function normalize(def: ViewDefinition): string {
  const clean = (f: ListFilter) => Object.fromEntries(
    Object.entries(f).filter(([, v]) => v !== undefined && v !== null && v !== false).sort(([a], [b]) => a.localeCompare(b)));
  return JSON.stringify({
    columns: def.columns.map((c) => [c.field, c.width ?? null]),
    pinned: def.pinned,
    sort: def.sort.map((s) => [s.field, s.dir]),
    filters: [...def.filters].sort((a, b) => a.field.localeCompare(b.field)).map(clean),
    group_by: def.group_by,
    aggregates: Object.entries(def.aggregates ?? {}).sort(([a], [b]) => a.localeCompare(b))
      .map(([f, a]) => [f, a.fn, a.weight ?? null]),
    rules: (def.rules ?? []).map((r) => [r.id, r.field, r.enabled, clean(r.condition as ListFilter), clean(r.format as ListFilter),
                                        r.condition_field ?? null, r.target === "row" ? "row" : "cell"]),   // koşul alanı ve boyanan (K-219)
    chart: def.chart ? normalizeChart(def.chart) : null,
    pivot: normalizePivot(def.pivot),
    above: def.above ? [def.above.height, def.above.zoom] : null,
    gantt: def.gantt ? ganttKey(def.gantt) : null,
    totals: Boolean(def.totals),
    tree: def.tree ?? null,
    // kartın bütün ayarları (K-222 demo düzeltmesi): hedef yön, koşulsuz renk, alt bilgi ve kuralların zemin · yazı rengi de değişiklik sayılır
    cards: (def.cards ?? []).map((c) => [c.id, c.title, c.field, c.fn, c.weight ?? null, c.target ?? null, c.good ?? null, c.fill ?? null, c.text ?? null,
                                         c.footer && c.footer.kind !== "none" ? stable(c.footer) : null,
                                         (c.rules ?? []).map((r) => [r.op, r.against, r.against === "value" ? r.value ?? null : null,
                                                                     r.fill ?? null, r.text ?? null, r.color ?? null])]),
    compare: def.compare ? [def.compare.kind, def.compare.kind === "scenario" ? def.compare.scenario_id ?? null : null,
                            Object.entries(def.compare.good ?? {}).sort(([a], [b]) => a.localeCompare(b))] : null,
  });
}

/** Kaydedilmemiş değişiklik var mı (U-9): o anki durum görünümün içeriğinden farklıysa. */
export function isDirty(state: TableState, baseline: ViewDefinition): boolean {
  return normalize(toDefinition(state)) !== normalize(baseline);
}

/** Alanı sola (-1) ya da sağa (+1) taşır; sınırda değişmez. */
export function moveField(order: string[], field: string, delta: number): string[] {
  const i = order.indexOf(field);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= order.length) return order;
  const next = [...order];
  [next[i], next[j]] = [next[j], next[i]];
  return next;
}

/** Sürükle-bırak: alanı hedefin önüne ya da arkasına koyar. */
export function dropField(order: string[], field: string, target: string, side: "before" | "after"): string[] {
  if (field === target) return order;
  const rest = order.filter((f) => f !== field);
  const at = rest.indexOf(target) + (side === "after" ? 1 : 0);
  return [...rest.slice(0, at), field, ...rest.slice(at)];
}

const isNumber = (c: ListColumn) => c.type === "number" || c.type === "integer";

/** Gruplamanın varsayılan ara toplamı: İlk · Son dönem değeri yalnız pivottadır (K-184); gruplamada ara toplam yok sayılır. */
const tableAggregate = (col: ListColumn): AggSpec["fn"] => (col.aggregate && col.aggregate !== "first" && col.aggregate !== "last" ? col.aggregate : "none");

/** Liste tanımının varsayılan ara toplamı: ağırlıklı ortalamada ağırlık alanıyla birlikte (K-183; ağırlık tanımlı değilse ara toplam yok). */
function defaultAggregate(col: ListColumn): AggSpec {
  const fn = tableAggregate(col);
  if (fn !== "wavg") return { fn };
  return col.aggregate_weight ? { fn, weight: col.aggregate_weight } : { fn: "none" };
}

/** Kolonun geçerli ara toplamı: kullanıcının seçimi, yoksa liste tanımının varsayılanı (K-90). */
export function aggregateOf(col: ListColumn, s: TableState): AggSpec {
  if (!isNumber(col)) return { fn: "none" };
  return s.aggregates[col.field] ?? defaultAggregate(col);
}

/** Seçimi yazar; varsayılanla aynıysa kaydı siler (görünüm temiz kalsın). */
export function withAggregate(s: TableState, col: ListColumn, spec: AggSpec): TableState {
  const aggregates = { ...s.aggregates };
  const usual = defaultAggregate(col);
  if (spec.fn === usual.fn && (spec.fn !== "wavg" || spec.weight === usual.weight)) delete aggregates[col.field];
  else aggregates[col.field] = spec.fn === "wavg" ? { fn: "wavg", weight: spec.weight } : { fn: spec.fn };
  return { ...s, aggregates };
}

/** Gruplama isteğinin ara toplamları: görünen sayı kolonlarında "yok" olmayanlar. */
export function requestAggregates(columns: ListColumn[], s: TableState): Record<string, AggSpec> {
  return Object.fromEntries(columns.filter((c) => s.order.includes(c.field)).map((c) => [c.field, aggregateOf(c, s)])
    .filter(([, a]) => (a as AggSpec).fn !== "none"));
}

export function withFilter(filters: ListFilter[], field: string, f: ListFilter | null): ListFilter[] {
  const rest = filters.filter((x) => x.field !== field);
  return f ? [...rest, f] : rest;
}

/** Alan gizlenince sabitleme sayısı görünen kolonları aşmaz. */
export function withOrder(s: TableState, order: string[]): TableState {
  return { ...s, order, pinned: Math.min(s.pinned, order.length) };
}
