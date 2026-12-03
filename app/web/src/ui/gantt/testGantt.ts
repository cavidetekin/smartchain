// Gantt testlerinin ortak verisi: iki kutu kaynağının kolonları, ürünün iki hazır görünümü (sunucudaki `app/api/lists/gantt.py` ile aynı
// biçim), dönemler ve elle kurulmuş kutular (ısı haritasının renk kademeleri bu örnekle denenir; fikstürde dengeleme yok, K-206).
import type { ListColumn } from "../../table/types";
import { tokenColor } from "../palette";
import type { Columns, GanttAxis, GanttBox, GanttConfig, GanttPeriod, GanttSource } from "./ganttModel";

const col = (field: string, label: string, type: ListColumn["type"], extra: Partial<ListColumn> = {}): ListColumn => ({
  field, label, type, filter: type === "number" ? "number" : type === "date" ? "date" : type === "bool" ? "list" : "text", values: type === "bool" ? [true, false] : null,
  values_from_server: false, decimals: type === "number" ? 2 : null, decimals_from_unit: false, percent: false, aggregate: null, default_visible: true, ...extra,
});
const toMap = (cols: ListColumn[]): Columns => new Map(cols.map((c) => [c.field, c]));

export const GP = "plan-resource-group-period";
export const CL = "plan-capacity-load";
export const GP_COLUMNS = [
  col("Capacity", "Kapasite", "number"), col("Overtime", "Ek mesai", "number"), col("Load", "Yük", "number"),
  col("Utilization", "Doluluk", "number", { percent: true, decimals: 1 }), col("UtilizationWithOvertime", "Ek mesaili doluluk", "number", { percent: true, decimals: 1 }),
  col("FreeCapacity", "Boş kapasite", "number"), col("Overload", "Aşım", "number"),
];
export const CL_COLUMNS = [
  col("SupplyNo", "No", "text"), col("Source", "Kaynak", "text", { filter: "list", values: ["Plan", "Sipariş"] }), col("MaterialCode", "Malzeme", "text"),
  col("MaterialName", "Malzeme adı", "text"), col("ProductionQuantity", "Üretim adedi", "number"), col("CapacityUsage", "Kapasite kullanımı", "number"),
  col("PeriodStart", "Başlangıç", "date"), col("PeriodEnd", "Bitiş", "date"), col("IsFixed", "Sabitlendi", "bool"), col("IsManual", "Elle değiştirildi", "bool"),
  col("AllocationKey", "Alokasyon anahtarı", "text"),
];
export const COLUMNS: Record<string, Columns> = { [GP]: toMap(GP_COLUMNS), [CL]: toMap(CL_COLUMNS) };

const rule = (op: "gt" | "lt" | "empty", value: number | undefined, tone: string) =>
  ({ field: "Utilization", condition: { op, ...(value === undefined ? {} : { value }) }, color: tokenColor(tone) });
const axis = (source: string, over: Partial<GanttAxis>): GanttAxis => ({
  source, start: "PeriodStart", end: null, look: "box", fill: null, height: 20, stack: "below", info: [], weights: {}, separator: "dot", empty: "show", tip: [],
  color: { type: "single", color: tokenColor("indigo-500") }, icons: [], drag: false, pane: 1, width: 2, ...over,
});
const GP_TIP = ["Capacity", "Overtime", "Load", "Utilization", "UtilizationWithOvertime", "FreeCapacity", "Overload"];

export const HEAT: GanttConfig = {
  row: { columns: [{ field: "Code", sub: "Name", width: 15.5 }] }, panes: "stacked", focus: [],
  axes: [axis(GP, { height: 30, info: ["Utilization"], tip: GP_TIP, color: { type: "rules", color: tokenColor("occ-risk-bg"), rules: [
    rule("empty", undefined, "occ-low-bg"), rule("gt", 1, "occ-over-bg"), rule("lt", 0.4, "occ-low-bg"), rule("lt", 0.7, "occ-normal-bg"), rule("lt", 0.9, "occ-high-bg")] } })],
};
export const GROUP: GanttConfig = {
  row: { columns: [{ field: "Code", sub: "Name", width: 15.5 }] }, panes: "side", focus: ["material", "pegging", "allocation"],
  axes: [
    axis(GP, { look: "fill", fill: { field: "Utilization", direction: "vertical" }, pane: 1, width: 1, info: ["Utilization"], tip: GP_TIP,
               color: { type: "rules", color: tokenColor("status-risk"), rules: [rule("gt", 1, "status-over"), rule("lt", 0.9, "indigo-300")] } }),
    axis(CL, { pane: 2, width: 4, info: ["SupplyNo", "MaterialCode"], tip: ["SupplyNo", "Source", "MaterialCode", "MaterialName", "ProductionQuantity", "CapacityUsage", "PeriodStart"],
               color: { type: "field", field: "Source", map: { Plan: tokenColor("chart-1"), "Sipariş": tokenColor("chart-4") } },
               icons: [{ icon: "dot", field: "IsFixed", condition: { op: "in", values: [true] } }, { icon: "flag", field: "IsManual", condition: { op: "in", values: [true] } }],
               drag: true }),
  ],
};

const period = (no: number, type: string, label: string, start: string, end: string, month: string, days: number): GanttPeriod => ({ no, type, label, start, end, month, days });
/** İki hafta (Kasım, Aralık) ve bir ay: iki katlı eksen ve farklı sütun genişlikleri. */
export const PERIODS: GanttPeriod[] = [
  period(1, "Hafta", "H48 2026", "2026-11-27", "2026-11-29", "Kas 2026", 3), period(2, "Hafta", "H49 2026", "2026-11-30", "2026-12-06", "Kas 2026", 7),
  period(3, "Hafta", "H50 2026", "2026-12-07", "2026-12-13", "Ara 2026", 7), period(4, "Ay", "Oca 2027", "2027-01-01", "2027-01-31", "Oca 2027", 31),
];
export const ROWS = [{ id: 1, cells: [{ title: "ISL5", sub: "Isıl işlem" }] }, { id: 2, cells: [{ title: "CG-MON", sub: "Montaj" }] }];

const gp = (row: number, p: number, utilization: number | null): GanttBox => ({
  id: row * 100 + p, row, period: PERIODS[p].start,
  values: { ResourceGroupId: row, PeriodStart: PERIODS[p].start, PeriodEnd: PERIODS[p].end, Capacity: 100, Overtime: 0, Load: utilization === null ? 0 : utilization * 100,
            Utilization: utilization, UtilizationWithOvertime: utilization, FreeCapacity: 0, Overload: 0 },
});
/** Elle kurulmuş kademeler: ISL5'te aşım, risk, yüksek, normal; CG-MON'da düşük, boş, tam %90 sınırı, %100. */
export const GP_BOXES: GanttBox[] = [gp(1, 0, 1.304), gp(1, 1, 0.95), gp(1, 2, 0.75), gp(1, 3, 0.45), gp(2, 0, 0.2), gp(2, 1, null), gp(2, 2, 0.8996), gp(2, 3, 1.0004)];

const load = (id: number, row: number, p: number, no: string, source: string, extra: Record<string, unknown> = {}): GanttBox => ({
  id, row, period: PERIODS[p].start,
  values: { ResourceGroupId: row, PeriodStart: PERIODS[p].start, SupplyNo: no, Source: source, MaterialCode: "YM-001", MaterialName: "Gövde", ProductionQuantity: 40,
            CapacityUsage: 12.5, IsFixed: false, IsManual: false, ...extra },
});
export const CL_BOXES: GanttBox[] = [
  load(1, 1, 0, "ÜP-0001", "Plan", { IsFixed: true }), load(2, 1, 0, "WO-5012", "Sipariş"), load(3, 1, 0, "ÜP-0002", "Plan", { IsManual: true }),
  load(4, 1, 2, "ÜP-0003", "Plan", { MaterialCode: "YM-002", AllocationKey: "PRJ-01" }), load(5, 2, 1, "ÜP-0004", "Plan"),
];
/** Çok dönemli kutu: ikinci dönemden aylık döneme uzanır (gerçek bitiş ufkun dışında). */
export const SPAN_BOX: GanttBox = { ...load(6, 2, 1, "ÜP-0009", "Plan"), end: PERIODS[3].start, dates: { start: "2026-12-01", end: "2027-03-15" } };

/** Sunucunun kutu kaynakları (describe): tarih alanları, odak alanları, pegging, sabitleme. */
export const SOURCES: GanttSource[] = [
  { list: GP, title: "Kaynak grubu × dönem (plan)", link: "ResourceGroupId", dates: [{ field: "PeriodStart", label: "Dönem başı" }, { field: "PeriodEnd", label: "Dönem sonu" }],
    focus: {}, pegging: false, fixed: null },
  { list: CL, title: "Kapasite yükleri", link: "ResourceGroupId", dates: [{ field: "PeriodStart", label: "Başlangıç" }, { field: "PeriodEnd", label: "Bitiş" }],
    focus: { material: "MaterialCode", allocation: "AllocationKey" }, pegging: true, pegging_label: "İlişkili üretimler", fixed: "IsFixed" },
];
