// Pano parçası (K-224, docs/12 "Pano"): ortak tablonun parça kipi. Parça kendi görünüm içeriğini taşır (S-16 A); türü hangi görünüşün açık olduğunu
// belirler (Tablo, Pivot, Gantt, Grafik; Özet kartlar: tablo gizli, S-17 A). Saf işlevler.
import type { ListColumn, Row, ViewDefinition } from "../../table/types";
import type { TableState } from "../../table/viewState";
import type { ChartConfig, ChartPick } from "../chart/chartModel";

export const PART_KINDS = ["Özet kartlar", "Tablo", "Pivot", "Gantt", "Grafik"] as const;
export type PartKind = (typeof PART_KINDS)[number];

/** Parçadaki seçim (çapraz süzme, K-224 demo düzeltmesi): tablo satırları ya da grafik seçimi; pivot ve Gantt kendi seçim olaylarıyla döner. */
export type PartPick = { kind: "rows"; rows: Row[] } | { kind: "chart"; chart: ChartConfig; pick: ChartPick };
/** "Yeni görünüm"le eklenen parçada açılışta açılan ayar paneli (türün ayarı). */
export type PartPanel = "fields" | "pivot" | "chart" | "cards" | "gantt";
export const PANEL_OF: Record<PartKind, PartPanel> = { Tablo: "fields", Pivot: "pivot", Grafik: "chart", "Özet kartlar": "cards", Gantt: "gantt" };

export interface PartMode {
  kind: PartKind;
  /** Parçanın görünüm içeriği (ilk açılışta uygulanır; sonraki değişiklikler `onChange` ile döner). */
  definition: ViewDefinition;
  /** İçeriğin ilişkili alanlarının kolon bilgisi (sunucudan). */
  related: ListColumn[];
  /** Düzenleme kipi: kartlar ve ayarlar değiştirilebilir, değişiklik `onChange`'e gider. */
  editing: boolean;
  /** Parça ⚙ açık: parçanın içinde standart tablo şeridi ve filtre çipleri. */
  settings: boolean;
  onChange?(definition: ViewDefinition): void;
  /** Seçim değişti (tek tık seçer, Ctrl + tık ekler ya da çıkarır; boş seçim: seçim kalktı). */
  onPick?(pick: PartPick): void;
  /** Açılışta açılan ayar paneli (yalnız ilk kurulumda). */
  open?: PartPanel;
}

/** Türün açık görünüşü: Pivot, Gantt ve Grafik kendi ayarıyla açık, öteki görünüşler kapalı; Grafik tam boy. Aynı nesne türe uyuyorsa döner. */
export function forceKind(s: TableState, kind: PartKind): TableState {
  const pivotOpen = kind === "Pivot";
  const chartOpen = kind === "Grafik";
  const ganttOpen = kind === "Gantt";
  const pivotOk = !s.pivot || s.pivot.open === pivotOpen;
  const chartOk = !s.chart || (s.chart.open === chartOpen && (!chartOpen || s.chart.layout === "full"));
  const ganttOk = !s.gantt || s.gantt.open === ganttOpen;
  if (pivotOk && chartOk && ganttOk && !(kind !== "Tablo" && s.tree)) return s;
  return {
    ...s,
    pivot: s.pivot && !pivotOk ? { ...s.pivot, open: pivotOpen } : s.pivot,
    chart: s.chart && !chartOk ? { ...s.chart, open: chartOpen, ...(chartOpen ? { layout: "full" as const } : {}) } : s.chart,
    gantt: s.gantt && !ganttOk ? { ...s.gantt, open: ganttOpen } : s.gantt,
    ...(kind !== "Tablo" && s.tree ? { tree: null } : {}),
  };
}
