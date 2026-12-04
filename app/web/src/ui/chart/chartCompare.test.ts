// Karşılaştırma görselleri (8.4A, K-225; docs/12): çubuk ve çizgide A ve B serileri, fark çubuğu, şelale, halter; kip kapalıyken çubuk ve çizgi.
import { describe, expect, it } from "vitest";

import { COLUMNS } from "../../table/testBackend";
import { type ChartConfig, type ChartData, chartRequest, defaultChart, drawnChart, newSeries, normalizeChart } from "./chartModel";
import { buildOption, COMPARE_COLORS, compareTones, compareValues, lightTone, PALETTE } from "./chartOption";

type Opt = Record<string, any>;  // eslint-disable-line @typescript-eslint/no-explicit-any
const base = (patch: Partial<ChartConfig> = {}): ChartConfig => ({
  ...defaultChart(COLUMNS, ["MaterialLevel", "SafetyStock"])!, series: [newSeries("s1", "SafetyStock", "sum")], ...patch });
/** Sunucunun açtığı seriler: A 100, 50, 0 · B 90, 80, 20. */
const compared = (a: (number | null)[] = [100, 50, 0], b: (number | null)[] = [90, 80, 20]): ChartData => ({
  x: { kind: "category", bucket: null, values: ["MONTAJ", "BOYA", "PRES"].map((key) => ({ key, label: key })), other: false }, split: null,
  series: [{ id: "s1__a", data: [a], mixed_units: false, compare: { series: "s1", part: "a" } },
           { id: "s1__b", data: [b], mixed_units: false, compare: { series: "s1", part: "b" } }],
  rows: 60, week_start: "Pazartesi" });
const NAMES = { a: "Baz", b: "Fazla mesaili" };
const build = (config: ChartConfig, d: ChartData = compared()) => buildOption(config, d, COLUMNS, { compareNames: NAMES }).option as Opt;
const tone = compareTones(PALETTE[0]);

describe("karşılaştırma görselleri", () => {
  it("çubuk ve çizgi: her ölçü kendi renginde; kendi plan koyu, karşılaştırılan açık ton; adlar planın adıyla; ayrı yığın", () => {
    const o = build(base());
    expect(o.series.map((s: Opt) => [s.name, s.color])).toEqual([["Güvenlik stoğu · Toplam (Baz)", tone.a], ["Güvenlik stoğu · Toplam (Fazla mesaili)", tone.b]]);
    expect(tone.a).toBe(PALETTE[0]);
    expect(lightTone("#4f5bd5")).toBe("#a7adea");
    expect(o.series[0].data.map((p: Opt) => p.value)).toEqual([100, 50, 0]);
    const colored = build(base({ series: [{ ...newSeries("s1", "SafetyStock", "sum"), color: "#2e7d7a" }], bars: { mode: "stack", horizontal: false, totals: false, width: "medium" } }));
    expect(colored.series.map((s: Opt) => s.color)).toEqual(["#2e7d7a", lightTone("#2e7d7a")]);
    expect(colored.series.map((s: Opt) => s.stack)).toEqual(["primary:a", "primary:b"]);
    // iki ölçü: her biri kendi paletteki rengiyle
    const two: ChartData = { ...compared(), series: [...compared().series,
      { id: "s2__a", data: [[1, 2, 3]], mixed_units: false, compare: { series: "s2", part: "a" } },
      { id: "s2__b", data: [[2, 3, 4]], mixed_units: false, compare: { series: "s2", part: "b" } }] };
    const both = build(base({ series: [newSeries("s1", "SafetyStock", "sum"), newSeries("s2", "SafetyStock", "max")] }), two);
    expect(both.series.map((s: Opt) => s.color)).toEqual([PALETTE[0], lightTone(PALETTE[0]), PALETTE[1], lightTone(PALETTE[1])]);
  });

  it("sunucunun açmadığı seri (Benzersiz say gibi) tek seri olarak çizilir", () => {
    const d: ChartData = { ...compared(), series: [...compared().series, { id: "s2", data: [[3, 2, 1]], mixed_units: false }] };
    const o = build(base({ series: [newSeries("s1", "SafetyStock", "sum"), newSeries("s2", "MaterialGroup", "distinct")] }), d);
    expect(o.series.map((s: Opt) => s.name)).toEqual(["Güvenlik stoğu · Toplam (Baz)", "Güvenlik stoğu · Toplam (Fazla mesaili)", expect.stringContaining("Benzersiz")]);
    expect(o.series[2].data.map((p: Opt) => p.value)).toEqual([3, 2, 1]);
  });

  it("çizgide karşılaştırılan kesikli", () => {
    const o = build(base({ series: [{ ...newSeries("s1", "SafetyStock", "sum"), type: "line" }] }));
    expect(o.series.map((s: Opt) => s.lineStyle.type)).toEqual(["solid", "dashed"]);
  });

  it("değerler: Fark boş tarafı 0 sayar; Fark % A boş ya da 0 ise yok", () => {
    const v = compareValues(base(), compared([100, null, 0], [90, 80, null]))!;
    expect(v.d).toEqual([-10, 80, 0]);
    expect(v.p).toEqual([-0.1, null, null]);
  });

  it("fark çubuğu: kategori başına B − A, sıfırın iki yanı; iyi yön seçiliyse renk, değilse nötr; etiket işaretli", () => {
    const neutral = build(base({ kind: "diff" }));
    const bars = neutral.series[0];
    expect(bars.data.map((p: Opt) => p.value)).toEqual([-10, 30, 20]);
    expect(new Set(bars.data.map((p: Opt) => p.itemStyle.color))).toEqual(new Set([COMPARE_COLORS.neutral]));
    expect(bars.data[0].label.position).toBe("left");
    expect(bars.label.formatter({ value: -10 })).toBe("−10,00");
    expect(neutral.yAxis.data).toEqual(["MONTAJ", "BOYA", "PRES"]);
    const good = build(base({ kind: "diff", good: "down" })).series[0];
    expect(good.data.map((p: Opt) => p.itemStyle.color)).toEqual([COMPARE_COLORS.better, COMPARE_COLORS.worse, COMPARE_COLORS.worse]);
    expect(neutral.tooltip.transitionDuration).toBe(0);   // ipucu anlık
    expect(neutral.tooltip.formatter({ dataIndex: 0 })).toContain("Baz: 100,00 · Fazla mesaili: 90,00 · Fark: ▼ −10,00 (−%10,0)");
  });

  it("şelale: kendi planın toplamı → kategori katkıları → karşılaştırılanın toplamı", () => {
    const o = build(base({ kind: "waterfall", good: "up" }));
    expect(o.xAxis.data).toEqual(["Baz toplamı", "MONTAJ", "BOYA", "PRES", "Fazla mesaili toplamı"]);
    const [floor, bars] = o.series;
    expect(floor.data).toEqual([0, 140, 140, 170, 0]);
    expect(bars.data.map((p: Opt) => p.value)).toEqual([150, 10, 30, 20, 190]);
    expect(bars.data.map((p: Opt) => p.itemStyle.color)).toEqual([tone.a, COMPARE_COLORS.worse, COMPARE_COLORS.better, COMPARE_COLORS.better, tone.b]);
    expect(bars.label.formatter({ dataIndex: 1 })).toBe("−10,00");
  });

  it("halter: kategori başına iki planın noktası (koyu ve açık ton), aralarında yön rengindeki çizgi", () => {
    const o = build(base({ kind: "dumbbell", good: "up" }));
    const lines = o.series.filter((s: Opt) => s.type === "line");
    expect(lines.map((l: Opt) => l.lineStyle.color)).toEqual([COMPARE_COLORS.worse, COMPARE_COLORS.better, COMPARE_COLORS.better]);
    expect(lines[0].data).toEqual([[100, "MONTAJ"], [90, "MONTAJ"]]);
    const points = o.series.filter((s: Opt) => s.type === "scatter");
    expect(points.map((p: Opt) => p.itemStyle.color)).toEqual([tone.a, tone.b]);
    expect(o.legend.data).toEqual(["Güvenlik stoğu · Toplam (Baz)", "Güvenlik stoğu · Toplam (Fazla mesaili)"]);
  });

  it("kip kapalıyken karşılaştırma görseli çubuk ve çizgi; istek ilk seri, kırılım ve küçük grafik yok; ayar saklanır", () => {
    const diff = base({ kind: "diff", split: "MaterialGroup", facet: "IsSellable", series: [newSeries("s1", "SafetyStock", "sum"), newSeries("s2", null, "count")] });
    expect(drawnChart(diff, false).kind).toBe("xy");
    expect(drawnChart(diff, true).kind).toBe("diff");
    const req = chartRequest(diff, []);
    expect([req.series.map((s) => s.id), req.split, req.facet]).toEqual([["s1"], null, undefined]);
    const n = normalizeChart({ ...diff, good: "down" });
    expect([n.kind, n.good]).toEqual(["diff", "down"]);
    expect(normalizeChart({ ...base(), good: undefined }).good).toBeUndefined();
  });
});
