// Sekme yönetimi (8.4A, K-223; docs/12 "Sekme yönetimi"): ürün sekmeleri kaydı (`app/shared/screen-tabs.json`, sunucuyla tek kaynak), sekme
// tipleri, API ve sabit filtrenin okunur cümlesi.
import registry from "../../../shared/screen-tabs.json";
import { getJson, postJson, sendJson } from "../api/client";
import type { ConditionField, ConditionRow } from "../table/ConditionEditor";
import type { ListColumn } from "../table/types";
import { tr } from "../i18n/tr";

const T = tr.screenTabs;

export type Area = "Ekran" | "Detay";
export type TabType = "Tablo" | "Pano";
export interface ProductTab { key: string; label: string }
export interface RegistryScreen { title: string; function: number; screen: ProductTab[]; detail?: ProductTab[]; master?: { table: string; list: string } }

/** Ekran no → ürün sekmeleri (sunucunun da okuduğu dosya). */
export const SCREEN_TABS: Record<string, RegistryScreen> = Object.fromEntries(
  Object.entries(registry as Record<string, unknown>).filter(([k]) => !k.startsWith("_"))) as Record<string, RegistryScreen>;

export interface ViaStep { column: string; dir: "ref" | "child"; to: string; label?: string }
/** Detay sekmesinin bağı: yalnız seçilen yol (8.4A demo düzeltmesi; değer eşlemesi kalktı, A-52). `label` okunur cümle (sunucudan). */
export interface DetailPath { from: string; steps: ViaStep[] | null; label?: string | null }

export interface ScreenTab {
  id: number | null;
  key: string;
  area: Area;
  origin: "Ürün" | "Eklenen";
  product_key: string | null;
  product_name: string | null;
  type: TabType;
  name: string;
  list: string | null;
  list_title: string | null;
  table: string | null;
  hidden: boolean;
  removed: boolean;
  roles: string[];
  fixed_filter: ConditionRow[][];
  detail_path: DetailPath | null;
}

export interface ScreenTabsResponse { screen: string; can_manage: boolean; tabs: ScreenTab[]; created?: Record<string, number> }
export interface TableChoice { name: string; title: string; table: string; gantt?: boolean }
export interface TableGroup { group: string; lists: TableChoice[] }
export interface PathOption { steps: ViaStep[]; label: string }

/** Detay sekmesinin üst kaydı: tablosu (yolun başı), satırlarının okunduğu liste ve seçili kayıtlar. */
export interface DetailMaster { table: string; list: string; ids: (number | string)[] }

/** PUT girdisi (docs/08 "Sekme yönetimi"). */
export interface TabInput {
  key?: string; id?: number; client_key?: string; type?: TabType; name?: string | null; list?: string | null; hidden: boolean; removed?: boolean;
  roles?: string[]; fixed_filter?: ConditionRow[][]; detail_path?: DetailPath | null;
}

export const screenTabsApi = {
  get: (no: string, signal?: AbortSignal) => getJson<ScreenTabsResponse>(`/api/screens/${no}/tabs`, signal),
  save: (no: string, body: { screen: TabInput[]; detail: TabInput[] }) => sendJson<ScreenTabsResponse>("PUT", `/api/screens/${no}/tabs`, body),
  reset: (no: string) => postJson<ScreenTabsResponse>(`/api/screens/${no}/tabs/reset`, {}),
  tables: (signal?: AbortSignal) => getJson<TableGroup[]>("/api/screen-tabs/tables", signal),
  paths: (list: string, to: string, signal?: AbortSignal) =>
    getJson<{ from: string; from_title?: string; to: string; paths: PathOption[] }>(`/api/${list}/paths?to=${encodeURIComponent(to)}`, signal),
};

export const ADDED_PREFIX = "sekme-";
export const MAX_MASTER_IDS = 500;   // detay sekmesinde üst kayıt sınırı (K-223, Ek 1)

/** Koşul editörünün alanları: tablonun kolonları (tip ve değer önerileriyle). */
export function conditionFields(columns: readonly ListColumn[]): ConditionField[] {
  return columns.filter((c) => !c.compare).map((c) => ({
    name: c.field, label: c.label,
    kind: c.type === "datetime" ? "date" : c.type === "bool" ? "bool" : c.type === "integer" ? "integer" : c.type === "number" ? "number" : c.type === "date" ? "date" : "text",
    values: (c.values ?? []).filter((v): v is string => typeof v === "string"),
    list: c.filter === "list",
  }));
}

/** Sabit filtrenin okunur cümlesi (kilitli çip ve paneldeki alt satır): "Durum = Geciken veya Durum = Karşılanmayan". */
export function conditionSentence(groups: readonly ConditionRow[][], labelOf: (field: string) => string): string {
  const one = (c: ConditionRow) => {
    const name = labelOf(c.field);
    if (c.operator === "Boş") return `${name} ${T.blank}`;
    if (c.operator === "Boş değil") return `${name} ${T.notBlank}`;
    const right = c.compare_field ? labelOf(c.compare_field) : c.value === "1" ? T.yes : c.value === "0" ? T.no : String(c.value ?? "").trim();
    if (c.operator === "İçerir" || c.operator === "İle başlar") return `${name} ${right} ${c.operator.toLocaleLowerCase("tr")}`;
    return `${name} ${c.operator === "Listede" ? "içinde" : c.operator} ${right}`;
  };
  return groups.filter((g) => g.length).map((g) => g.map(one).join(` ${T.and} `)).join(` ${T.or} `);
}

/** Sekme sorgusunun sabit filtresi (`groups`, docs/08 "Sorgu"). */
export const groupsFilter = (groups: readonly ConditionRow[][]) => ({ field: "*", op: "groups" as const, groups: groups.filter((g) => g.length) });
