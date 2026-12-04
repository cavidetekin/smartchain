// Kaydedilmemiş değişiklik (U-9): görünüm açılınca değişiklik sayılmaz; kartın, karşılaştırmanın ve pivot başlık kurallarının bütün ayarları sayılır.
import { describe, expect, it } from "vitest";

import { COLUMNS } from "./testBackend";
import type { SummaryCard, ViewDefinition } from "./types";
import { fromDefinition, isDirty, toDefinition } from "./viewState";

const card: SummaryCard = {
  id: "c1", title: "Toplam stok", field: "SafetyStock", fn: "sum", target: 100, good: "down", fill: "#eef0fb", text: "#1f2a6b",
  footer: { kind: "second", field: "SafetyStock", fn: "avg" },
  rules: [{ op: "gt", against: "target", fill: "#f4cfc4", text: "#7a1f10" }, { op: "lt", against: "value", value: 5, fill: "#dff0e3" }],
};
const RICH: ViewDefinition = {
  v: 1, columns: [{ field: "Code" }, { field: "Name" }, { field: "SafetyStock", width: 9 }], pinned: 1, sort: [{ field: "Code", dir: "asc" }],
  filters: [{ field: "Name", op: "contains", value: "A" }], group_by: [], aggregates: {},
  rules: [{ id: "k1", field: "SafetyStock", enabled: true, condition: { op: "gt", value: 10 }, format: { fill: "#ffe699" }, target: "row" }],
  cards: [card],
  compare: { kind: "scenario", scenario_id: 3, good: { SafetyStock: "up" } },
  pivot: { v: 1, open: false, rows: [{ field: "Code" }, { field: "Name" }], columns: [], values: [{ id: "v1", field: "SafetyStock", fn: "sum" }],
           values_on: "columns", totals: { rows: false, columns: false, subtotals: false }, sort: { by: "name", dir: "asc" },
           header_rules: [{ id: "h1", enabled: true, on: "value", value: "v1", targets: ["Code", "Name"], condition: { op: "gt", value: 1 }, format: { fill: "#c8452f" } }] },
} as ViewDefinition;

/** Görünümün açılışı (useViews): durum tanımdan kurulur, temel çizgi o durumun tanımıdır. */
const open = (def: ViewDefinition) => {
  const state = fromDefinition(def, COLUMNS);
  return { state, baseline: toDefinition(state) };
};

describe("kaydedilmemiş değişiklik (U-9)", () => {
  it("kart, karşılaştırma, satır kuralı ve çok alanlı pivot başlık kuralı olan görünüm açılınca değişiklik yok", () => {
    const { state, baseline } = open(RICH);
    expect(state.cards).toHaveLength(1);
    expect(state.compare?.kind).toBe("scenario");
    expect(isDirty(state, baseline)).toBe(false);
    expect(isDirty(fromDefinition(baseline, COLUMNS), baseline)).toBe(false);   // kaydedilen tanım yeniden açılınca da
    expect(isDirty(state, RICH)).toBe(false);                                     // sunucudaki tanıma göre de
  });

  it.each([
    ["koşulsuz zemin", { fill: "#fde9e4" }],
    ["koşulsuz yazı rengi", { text: "#000000" }],
    ["hedef yön", { good: "up" as const }],
    ["alt bilgi", { footer: { kind: "text" as const, text: "Depo" } }],
    ["kuralın zemini", { rules: [{ ...card.rules![0], fill: "#ffffff" }, card.rules![1]] }],
    ["kuralın yazı rengi", { rules: [card.rules![0], { ...card.rules![1], text: "#123456" }] }],
  ])("kartta %s değişince değişiklik var", (_name, change) => {
    const { state, baseline } = open(RICH);
    expect(isDirty({ ...state, cards: [{ ...card, ...change }] }, baseline)).toBe(true);
  });

  it("alt bilgi Yok ile alt bilgisiz kart aynı sayılır", () => {
    const plain = { ...RICH, cards: [{ ...card, footer: null }] };
    const { state, baseline } = open(plain);
    expect(isDirty({ ...state, cards: [{ ...card, footer: { kind: "none" } }] }, baseline)).toBe(false);
  });
});
