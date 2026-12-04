// Pano ızgarası (K-224, docs/12 "Pano"): taşıma ve boyutlandırma 12 kolona oturur, en küçük 2 × 2 (Ö-2); bırakınca çakışan aşağı kayar, sonra
// hepsi yukarı toplanır; yeni parça en alta. Ortak filtrenin isteğe çevrilmesi ve uygulanmayan alanlar.
import { describe, expect, it } from "vitest";

import { appliedCount, crossFilters, crossText, effective, linkOf, notApplied, selectionText, selectKeys, sharedFilters } from "./dashboardApi";
import { commandOf } from "./partCommands";
import type { ViewDefinition } from "../../table/types";
import { bottom, compact, type Item, moved, overlaps, placeNew, resized, settle } from "./grid";
import { forceKind } from "./partMode";
import type { TableState } from "../../table/viewState";

const it6 = (key: string, x: number, y: number, w = 6, h = 4): Item => ({ key, x, y, w, h });

describe("ızgara", () => {
  it("taşıma ızgaranın içinde kalır; satır 0'ın üstüne çıkmaz", () => {
    expect(moved({ x: 4, y: 2, w: 6, h: 4 }, 5, -9)).toEqual({ x: 6, y: 0, w: 6, h: 4 });
    expect(moved({ x: 4, y: 2, w: 6, h: 4 }, -9, 3)).toEqual({ x: 0, y: 5, w: 6, h: 4 });
  });

  it("boyutlandırma: en küçük 2 × 2, sağ kenarı aşmaz", () => {
    expect(resized({ x: 8, y: 0, w: 4, h: 4 }, -9, -9)).toEqual({ x: 8, y: 0, w: 2, h: 2 });
    expect(resized({ x: 8, y: 0, w: 2, h: 2 }, 9, 1)).toEqual({ x: 8, y: 0, w: 4, h: 3 });
  });

  it("çakışan parça aşağı kayar, sonra boşluk kalmayacak şekilde yukarı toplanır", () => {
    const items = [it6("a", 0, 0), it6("b", 6, 0), it6("c", 0, 4, 6, 2)];
    // a, b'nin yerine taşınır: b a'nın altına kayar; c a'nın boşalttığı yere (en üste) toplanır
    const out = settle(items, "a", { x: 6, y: 0, w: 6, h: 4 });
    const at = Object.fromEntries(out.map((i) => [i.key, i]));
    expect(at.a).toMatchObject({ x: 6, y: 0 });
    expect(at.b).toMatchObject({ x: 6, y: 4 });
    expect(at.c).toMatchObject({ x: 0, y: 0 });
    for (const p of out) for (const q of out) if (p !== q) expect(overlaps(p, q)).toBe(false);
    expect(out.map((i) => i.key)).toEqual(["a", "b", "c"]);   // sıra korunur
  });

  it("aşağıya bırakılan parça yukarı toplanır; boşluk kalmaz", () => {
    const out = compact([it6("a", 0, 7), it6("b", 6, 3)]);
    expect(out).toEqual([it6("a", 0, 0), it6("b", 6, 0)]);
  });

  it("yeni parça en altta: kartlar 12 × 2, öteki türler 6 × 4", () => {
    const items = [it6("a", 0, 0), it6("b", 6, 0, 6, 6)];
    expect(bottom(items)).toBe(6);
    expect(placeNew(items, true)).toEqual({ x: 0, y: 6, w: 12, h: 2 });
    expect(placeNew([], false)).toEqual({ x: 0, y: 0, w: 6, h: 4 });
  });
});

describe("ortak filtre", () => {
  const fields = [{ table: "core.Material", field: "MaterialGroup", label: "Malzeme grubu" }, { table: "core.Customer", field: "CustomerGroup", label: "Müşteri grubu" }];
  const path = { from: "core.Material", steps: [{ column: "MaterialId", dir: "child" as const, to: "core.SalesOrderLine", label: "x" }] };

  it("doğrudan ve ilişkili eşleme `via` filtresi olur; uygulanmayan ve seçimsiz alan eklenmez", () => {
    const sel = { "core.Material|MaterialGroup": { values: ["Mamul"] }, "core.Customer|CustomerGroup": { values: ["A"], empty: true } };
    expect(sharedFilters([{ status: "ilişkili", field: "MaterialId/MaterialGroup" }, { status: "uygulanmaz" }], fields, sel))
      .toEqual([{ field: "MaterialId/MaterialGroup", op: "via", values: ["Mamul"] }]);
    expect(sharedFilters([{ status: "ilişkili", field: "MaterialGroup", path }, { status: "doğrudan", field: "CustomerGroup" }], fields, sel)).toEqual([
      { field: "MaterialGroup", op: "via", values: ["Mamul"], path: { from: "core.Material", steps: [{ column: "MaterialId", dir: "child", to: "core.SalesOrderLine" }] } },
      { field: "CustomerGroup", op: "via", values: ["A"], empty: true },
    ]);
    expect(sharedFilters([{ status: "doğrudan", field: "MaterialGroup" }], fields, {})).toEqual([]);
    expect(sharedFilters(undefined, fields, sel)).toEqual([]);
  });

  it("uygulanmayan alanların etiketleri ve uygulandığı parça sayısı", () => {
    const map = { p1: [{ status: "doğrudan" as const, field: "MaterialGroup" }, { status: "uygulanmaz" as const }],
                  p2: [{ status: "uygulanmaz" as const }, { status: "uygulanmaz" as const }] };
    expect(notApplied(map.p1, fields, {})).toEqual([]);   // ⊘ yalnız değer seçiliyken
    expect(notApplied(map.p1, fields, { [`${fields[1].table}|${fields[1].field}`]: { values: ["A"] } })).toEqual(["Müşteri grubu"]);
    expect(appliedCount(map, ["p1", "p2"], 0)).toBe(1);
    expect(appliedCount(map, ["p1", "p2"], 1)).toBe(0);
  });

  it("düğmenin yazısı: Tümü, tek değer, n değer, Boş", () => {
    const L = { all: "Tümü", blank: "Boş", values: (n: number) => `${n} değer` };
    expect(selectionText(undefined, L)).toBe("Tümü");
    expect(selectionText({ values: ["Mamul"] }, L)).toBe("Mamul");
    expect(selectionText({ values: ["Mamul"], empty: true }, L)).toBe("2 değer");
    expect(selectionText({ values: [], empty: true }, L)).toBe("Boş");
  });
});

describe("parça türü", () => {
  const base: TableState = { order: ["Code"], widths: {}, pinned: 0, sort: [], filters: [], groupBy: [], aggregates: {}, rules: [], chart: null, pivot: null };
  it("tür açık görünüşü belirler; uyan durum aynı nesnedir", () => {
    expect(forceKind(base, "Tablo")).toBe(base);
    const withPivot = { ...base, pivot: { open: false } as TableState["pivot"] };
    expect(forceKind(withPivot, "Pivot").pivot?.open).toBe(true);
    expect(forceKind({ ...withPivot, pivot: { open: true } as TableState["pivot"] }, "Tablo").pivot?.open).toBe(false);
    const chart = forceKind({ ...base, chart: { open: false, layout: "split" } as TableState["chart"] }, "Grafik").chart;
    expect(chart).toMatchObject({ open: true, layout: "full" });
  });
});

describe("çapraz süzme ve yol seçimi (K-224 demo düzeltmesi)", () => {
  const def = (extra: Partial<ViewDefinition>) => ({ v: 1, columns: [{ field: "Code" }], pinned: 0, sort: [], filters: [], group_by: [], ...extra }) as ViewDefinition;

  it("seçim alanları türden: tablo ve Gantt kaydın kendisi, grafik dönemsiz eksen ve kırılım, pivot dönemsiz alanlar, kart yok", () => {
    expect(selectKeys("Tablo", "materials", def({}))).toEqual([{ list: "materials", field: "Id" }]);
    expect(selectKeys("Özet kartlar", "materials", def({}))).toEqual([]);
    const chart = { x: { field: "MaterialGroup", bucket: null }, split: "MaterialLevel" } as unknown as ViewDefinition["chart"];
    expect(selectKeys("Grafik", "m", def({ chart }))).toEqual([{ list: "m", field: "MaterialGroup" }, { list: "m", field: "MaterialLevel" }]);
    const dated = { x: { field: "DueDate", bucket: "month" }, split: null } as unknown as ViewDefinition["chart"];
    expect(selectKeys("Grafik", "m", def({ chart: dated }))).toEqual([]);
    const pivot = { rows: [{ field: "A" }, { field: "D", bucket: "week" }], columns: [{ field: "B" }] } as unknown as ViewDefinition["pivot"];
    expect(selectKeys("Pivot", "m", def({ pivot })).map((k) => k.field)).toEqual(["A", "B"]);
    const gantt = { axes: [{ source: "plan-planned-supply" }] } as unknown as ViewDefinition["gantt"];
    expect(selectKeys("Gantt", "rg", def({ gantt }))).toEqual([{ list: "rg", field: "Id" }, { list: "plan-planned-supply", field: "Id" }]);
  });

  it("bağ ve çapraz süzme filtresi: yalnız hedef seçilmişse ve uygulanıyorsa; değer ve yol `via`'ya", () => {
    const path = { from: "core.Customer", steps: [{ column: "CustomerId", dir: "child" as const, to: "core.SalesOrderLine" }] };
    const selects = [{ list: "c", field: "Id", parts: { b: { status: "ilişkili" as const, field: "Id", path }, x: { status: "uygulanmaz" as const, reason: "Yol yok" } } }];
    expect(linkOf([{ list: "c", field: "Id" }], selects, "b")).toEqual({ ok: true });
    expect(linkOf([{ list: "c", field: "Id" }], selects, "x")).toEqual({ ok: false, reason: "Yol yok" });
    expect(linkOf([], selects, "b")).toEqual({ ok: false, reason: "noSelect" });
    const picks = { a: [{ list: "c", field: "Id", values: [7], label: "Müşteri", text: "MUS-C" }] };
    expect(crossFilters("b", [{ key: "a", targets: ["b"] }], picks, selects)).toEqual([{ field: "Id", op: "via", values: [7], path }]);
    expect(crossFilters("b", [{ key: "a", targets: [] }], picks, selects)).toEqual([]);   // hedef seçilmemiş
    expect(crossFilters("x", [{ key: "a", targets: ["x"] }], picks, selects)).toEqual([]);   // uygulanmaz
    expect(crossText(picks.a)).toBe("Müşteri: MUS-C");
  });

  it("seçilen yol seçeneklerdeyse geçerli, değilse ilk yol", () => {
    const a = { field: "F", text: "A → B", path: { from: "core.A", steps: [] } };
    const b = { field: "F", text: "A → C → B", path: { from: "core.A", steps: [{ column: "X", dir: "ref" as const, to: "core.C" }] } };
    const entry = { status: "ilişkili" as const, ...a, choices: [a, b] };
    expect(effective(entry, { field: "F", path: b.path })?.text).toBe("A → C → B");
    expect(effective(entry, undefined)?.text).toBe("A → B");
    expect(effective(entry, { field: "F", path: { from: "core.Z", steps: [] } })?.text).toBe("A → B");
  });

  it("parçanın sağ tık komutları: yalnız kendi penceresinde açılanlar", () => {
    expect(commandOf("plan-planned-supply", { Id: 3 })).toEqual({ chain: { kind: "supply", id: 3 } });
    expect(commandOf("plan-material-transaction", { Id: 3, MainMovement: "Transfer" })).toBeNull();
    expect(commandOf("plan-planned-demand", { Id: 4, FulfilledQuantity: 0 })).toBeNull();
    expect(commandOf("materials", { Id: 5 })).toEqual({ flow: 5 });
    expect(commandOf("master-customer", { Id: 5 })).toBeNull();
  });
});
