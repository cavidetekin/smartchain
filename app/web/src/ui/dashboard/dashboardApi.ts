// Pano API'si, ortak filtrenin ve çapraz süzmenin isteğe çevrilmesi (K-224; docs/08 "Pano"). Saf işlevler ve tipler.
import { getJson, postJson, sendJson } from "../../api/client";
import type { SharedValue } from "../../prefs";
import type { ListColumn, ListFilter, ListValue, ViewDefinition } from "../../table/types";
import type { ViaStep } from "../../tabs/screenTabs";
import type { PartKind } from "./partMode";

/** Ortak filtre alanının parçaya seçilen yolu: alan (katalog alanı ya da yolun başındaki tablonun alanı) ve varsa sözlük yolu. */
export interface Route { field: string; path?: { from: string; steps: ViaStep[] } | null }
/** Parçanın pano bilgisi (K-224 demo düzeltmesi): istemci anahtarı, seçimiyle filtrelediği parçalar, ortak filtre alanlarının seçilen yolları. */
export interface PartBoard { key: string; targets: string[]; paths: Record<string, Route> }

export interface DashboardPart {
  id: number;
  type: PartKind;
  list: string;
  list_title: string | null;
  title: string;
  x: number; y: number; w: number; h: number;
  readable: boolean;
  definition: ViewDefinition | null;
  warnings: string[];
  related_columns: ListColumn[];
  board?: PartBoard;
}

export interface SharedField {
  seq: number;
  table: string;
  field: string;
  /** Değerlerin okunduğu liste. */
  list: string | null;
  /** Veri sözlüğündeki etiket (K-218). */
  label: string;
  column: ListColumn | null;
}

export interface DashboardResponse {
  tab: { id: number; name: string | null; screen: string };
  can_edit: boolean;
  parts: DashboardPart[];
  filters: SharedField[];
}

export type MapStatus = "doğrudan" | "ilişkili" | "uygulanmaz";
export interface Choice extends Route { text: string }
/** Eşleme: doğrudan, ilişkili (seçilebilir yollarıyla; ilki varsayılan) ya da uygulanmaz (nedeniyle). */
export interface MapEntry { status: MapStatus; field?: string; path?: Route["path"]; text?: string; choices?: Choice[]; reason?: string }
/** Çapraz süzmenin seçim alanı (seçimin yapıldığı liste ve alan; `Id`: satırın kendisi). */
export interface SelectKey { list: string; field: string }
export interface FilterMapResponse {
  parts: { key: string; filters: MapEntry[] }[];
  selects?: (SelectKey & { parts: Record<string, MapEntry> })[];
}

export interface PartInput {
  type: PartKind; list: string; title: string; x: number; y: number; w: number; h: number; definition: ViewDefinition; board?: PartBoard;
}
export interface FilterInput { table: string; field: string; list?: string }
export interface ValueCount { value: ListValue | null; count: number }
export interface ValuesPart { list: string; field: string; path?: Route["path"]; filters: ListFilter[] }

export const dashboardApi = {
  get: (tabId: number, signal?: AbortSignal) => getJson<DashboardResponse>(`/api/dashboards/${tabId}`, signal),
  save: (tabId: number, body: { parts: PartInput[]; filters: FilterInput[] }) => sendJson<DashboardResponse>("PUT", `/api/dashboards/${tabId}`, body),
  filterMap: (tabId: number, body: { parts: { key: string; list: string }[]; filters: { table: string; field: string }[]; selects?: SelectKey[] },
              signal?: AbortSignal) =>
    postJson<FilterMapResponse>(`/api/dashboards/${tabId}/filter-map`, body, signal),
  /** Ortak filtre alanının değerleri: alanı taşıyan parçaların değerlerinin birleşimi; boşsa nedeni. */
  values: (tabId: number, body: { search: string; parts: ValuesPart[] }, signal?: AbortSignal) =>
    postJson<{ values: ValueCount[]; reason?: string }>(`/api/dashboards/${tabId}/values`, body, signal),
};

export const fieldKey = (f: { table: string; field: string }) => `${f.table}|${f.field}`;
export const selectKey = (s: SelectKey) => `${s.list}|${s.field}`;

/** Seçimi olan alan: en az bir değer ya da "boş". */
export const chosen = (v: SharedValue | undefined): v is SharedValue => Boolean(v && (v.values.length > 0 || v.empty));

const samePath = (a: Route["path"], b: Route["path"]) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** Eşlemenin geçerli yolu: parçada seçilen yol seçeneklerdeyse o, değilse ilk (varsayılan) yol. */
export function effective(entry: MapEntry | undefined, route: Route | undefined): MapEntry | undefined {
  if (!entry || entry.status !== "ilişkili" || !route || !entry.choices?.length) return entry;
  const hit = entry.choices.find((c) => c.field === route.field && samePath(c.path, route.path));
  return hit ? { ...entry, field: hit.field, path: hit.path ?? undefined, text: hit.text } : entry;
}

/** Eşlemenin isteğe eklenen filtresi (`via`; yol eşlemesinde yol da). */
export function viaFilter(e: MapEntry, values: readonly unknown[], empty?: boolean): ListFilter {
  return { field: e.field!, op: "via", values: values as ListValue[], ...(empty ? { empty: true } : {}),
           ...(e.path ? { path: { from: e.path.from, steps: e.path.steps.map((s) => ({ column: s.column, dir: s.dir, to: s.to })) } } : {}) };
}

/** Parçanın ortak filtreleri (K-224): uygulanan ve değeri seçilmiş her alan bir `via` filtresi; parçanın kendi filtrelerine VE ile eklenir. */
export function sharedFilters(entries: readonly MapEntry[] | undefined, fields: readonly { table: string; field: string }[],
                              selection: Readonly<Record<string, SharedValue>>, routes: Readonly<Record<string, Route>> = {}): ListFilter[] {
  if (!entries) return [];
  const out: ListFilter[] = [];
  fields.forEach((f, i) => {
    const e = effective(entries[i], routes[fieldKey(f)]);
    const v = selection[fieldKey(f)];
    if (!e || e.status === "uygulanmaz" || !e.field || !chosen(v)) return;
    out.push(viaFilter(e, v.values, v.empty));
  });
  return out;
}

/** Parçaya uygulanmayan ve değeri seçili ortak filtre alanlarının etiketleri (başlıktaki ⊘ simgesinin ipucu; değer seçili değilken simge yok). */
export function notApplied(entries: readonly MapEntry[] | undefined, fields: readonly { table: string; field: string; label: string }[],
                           selection: Readonly<Record<string, SharedValue>>): string[] {
  if (!entries) return [];
  return fields.filter((f, i) => entries[i]?.status === "uygulanmaz" && chosen(selection[fieldKey(f)])).map((f) => f.label);
}

/** Alanın uygulandığı parça sayısı (düzenleme kipindeki çip). */
export function appliedCount(map: Readonly<Record<string, readonly MapEntry[]>>, keys: readonly string[], index: number): number {
  return keys.filter((k) => map[k]?.[index] && map[k][index].status !== "uygulanmaz").length;
}

/** Düğmenin yazısı: "Tümü", tek değerde değer, çok değerde "n değer". */
export function selectionText(v: SharedValue | undefined, labels: { all: string; blank: string; values(n: number): string }): string {
  if (!chosen(v)) return labels.all;
  const n = v.values.length + (v.empty ? 1 : 0);
  if (n > 1) return labels.values(n);
  return v.values.length ? String(v.values[0] === true ? "Evet" : v.values[0] === false ? "Hayır" : v.values[0]) : labels.blank;
}

// --- çapraz süzme (K-224 demo düzeltmesi) ---------------------------------------------------------------------------------------------------
/** Parçadaki seçimin bir koşulu: seçimin yapıldığı liste ve alan, değerler (içinde) ve çipteki yazısı. */
export interface CrossCond extends SelectKey { values: (ListValue | number)[]; empty?: boolean; label: string; text: string }

/** Parçanın seçim alanları (türünden ve görünümünden): tablo satırı ve Gantt kutusu kaydın kendisi (`Id`), grafik yatay ekseni ve kırılımı
 *  (dönemli eksen hariç), pivot satır ve sütun alanları (dönemli alan hariç). Özet kartlar seçim yapmaz. */
export function selectKeys(kind: PartKind, list: string, d: ViewDefinition | null): SelectKey[] {
  if (!d) return [];
  const out: SelectKey[] = [];
  const add = (field: string | null | undefined) => { if (field && !out.some((k) => k.field === field && k.list === list)) out.push({ list, field }); };
  if (kind === "Tablo") add("Id");
  else if (kind === "Gantt") {
    add("Id");
    for (const a of d.gantt?.axes ?? []) if (!out.some((k) => k.list === a.source)) out.push({ list: a.source, field: "Id" });
  } else if (kind === "Grafik" && d.chart) {
    if (!d.chart.x.bucket) add(d.chart.x.field);
    add(d.chart.split);
  } else if (kind === "Pivot" && d.pivot) {
    for (const a of [...d.pivot.rows, ...d.pivot.columns]) if (!a.bucket) add(a.field);
  }
  return out;
}

/** Kaynak parçanın seçimi hedef parçayı süzebilir mi: seçim alanlarından biri hedefe uygulanıyor. Değilse nedeni. */
export function linkOf(keys: readonly SelectKey[], selects: FilterMapResponse["selects"], target: string): { ok: boolean; reason?: string } {
  if (!keys.length) return { ok: false, reason: "noSelect" };
  const entries = keys.map((k) => selects?.find((s) => s.list === k.list && s.field === k.field)?.parts[target]);
  if (entries.some((e) => e && e.status !== "uygulanmaz")) return { ok: true };
  return { ok: false, reason: entries.find((e) => e?.reason)?.reason };
}

/** Hedef parçanın çapraz süzme filtreleri: hedefi seçen her kaynak parçanın seçimi; uygulanan her koşul bir `via` filtresi. */
export function crossFilters(target: string, sources: readonly { key: string; targets: readonly string[] }[],
                             picks: Readonly<Record<string, readonly CrossCond[]>>, selects: FilterMapResponse["selects"]): ListFilter[] {
  const out: ListFilter[] = [];
  for (const s of sources) {
    const conds = picks[s.key];
    if (!conds?.length || s.key === target || !s.targets.includes(target)) continue;
    for (const c of conds) {
      const e = selects?.find((x) => x.list === c.list && x.field === c.field)?.parts[target];
      if (e && e.status !== "uygulanmaz" && e.field) out.push(viaFilter(e, c.values, c.empty));
    }
  }
  return out;
}

/** Çipin yazısı: "Müşteri: MUS-C" (koşullar " · " ile). */
export const crossText = (conds: readonly CrossCond[]) => conds.map((c) => `${c.label}: ${c.text}`).join(" · ");
