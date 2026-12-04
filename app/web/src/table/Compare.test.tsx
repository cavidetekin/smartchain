// Karşılaştırma kipi (8.4A, K-225; docs/12 "Karşılaştırma kipi ve görselleri"): ⚙ › "Karşılaştır…" penceresi, araç çubuğu çipi, tabloda kolon grupları
// (A · B · Fark · Fark %), iyi yöne göre renk ve ▲ / ▼, anahtarsız listede Taraf kolonu, isteklerde `compare`.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockApi } from "../test/helpers";
import { SummaryCard } from "../ui/SummaryCards";
import { PivotGrid } from "./PivotGrid";
import { emptyPivot, type PivotData } from "./pivotModel";
import { arrowOf, compareParts, diffText, partText, toneOf } from "./compare";
import { compareNames, partLabel, withCompareNames } from "./compareNames";
import { calls, col, compareColumns, COLUMNS, dataRows, lastQuery, openTable, savedView, useTableTestSetup } from "./testBackend";
import type { CompareSpec, ViewDefinition } from "./types";
import { fromDefinition } from "./viewState";

useTableTestSetup();

const SCENARIOS = { "/api/scenarios/options": { body: { scenarios: [{ id: 1, name: "Baz", is_base: true }, { id: 2, name: "Fazla mesaili", is_base: false }] } } };
const RUNS = {
  "/api/plan-runs": (url: string) => ({ body: { runs: url.includes("scenario_id=2")
    ? [{ id: 9, started_at: "2026-12-02T11:00:00+00:00", ended_at: "2026-12-02T11:30:00+00:00", data_version_id: 4 }]
    : [{ id: 8, started_at: "2026-12-02T10:00:00+00:00", ended_at: null, data_version_id: 4 }] } }),
};
const FIELDS: ViewDefinition["columns"] = [{ field: "Code" }, { field: "SafetyStock" }];
const withCompare = (compare: CompareSpec) => ({
  views: { views: [savedView(5, "Karşılaştırma", { columns: FIELDS, compare })], default_view_id: 5 },
});

async function settingsMenu(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
  return screen.getByRole("menu", { name: "Tablo ayarları" });
}
const safetyCells = () => dataRows().map((r) => r.querySelector(".sc-cmp"));

describe("karşılaştırma yardımcıları", () => {
  it("ton: iyi yön seçiliyse iyileşme ya da kötüleşme; seçili değilse ya da fark 0 / boşsa nötr; işaret her zaman", () => {
    expect([toneOf(5, "up"), toneOf(-5, "up"), toneOf(5, "down"), toneOf(-5, "down")]).toEqual(["better", "worse", "worse", "better"]);
    expect([toneOf(5, null), toneOf(0, "up"), toneOf(null, "up")]).toEqual(["neutral", "neutral", "neutral"]);
    expect([arrowOf(3), arrowOf(-3), arrowOf(0), arrowOf(null)]).toEqual(["▲", "▼", "", ""]);
    const col = { percent: false, decimals: 0, type: "number" as const };
    expect(diffText(col, -35, -0.2917)).toBe("▼ −35 (−%29,2)");
    expect(diffText(col, 3, null)).toBe("▲ +3");
    expect([partText("d", "3", 3), partText("p", "%5,0", 0.05), partText("a", "3", 3), partText("d", "-3", -3)]).toEqual(["+3", "+%5,0", "3", "−3"]);
  });

  it("sanal kolonlar ana alana göre dört parçaya eşlenir; Taraf ve eksik parça eşlenmez", () => {
    const parts = compareParts(compareColumns(false));
    expect([...parts.keys()]).toEqual(["SafetyStock", "StockCoverageDays"]);
    expect(Object.values(parts.get("SafetyStock")!).map((c) => c.label)).toEqual(["Güvenlik stoğu (Kendi plan)", "Güvenlik stoğu (Karşılaştırılan)", "Güvenlik stoğu · Fark", "Güvenlik stoğu · Fark %"]);
    expect(compareParts(compareColumns(true).slice(0, 3)).size).toBe(0);
  });

  it("adlar: senaryoda iki senaryonun adı, önceki planla Güncel plan · Önceki plan; aynı adda ya da bilinmiyorsa genel ad", () => {
    const options = [{ id: 1, name: "Baz", is_base: true }, { id: 2, name: "Fazla mesaili", is_base: false }];
    expect(compareNames({ kind: "scenario", scenario_id: 2 }, "Baz", options)).toEqual({ a: "Baz", b: "Fazla mesaili" });
    expect(compareNames({ kind: "previous" }, "Baz", options)).toEqual({ a: "Güncel plan", b: "Önceki plan" });
    expect(compareNames({ kind: "scenario", scenario_id: 1 }, "Baz", options)).toEqual({ a: "Kendi plan", b: "Karşılaştırılan" });
    const names = { a: "Baz", b: "Fazla mesaili" };
    expect((["a", "b", "d", "p"] as const).map((p) => partLabel("Toplam tedarik", p, names)))
      .toEqual(["Toplam tedarik (Baz)", "Toplam tedarik (Fazla mesaili)", "Toplam tedarik · Fark", "Toplam tedarik · Fark %"]);
    const cols = withCompareNames([COLUMNS[5], ...compareColumns(true).slice(0, 4)], names);
    expect(cols.map((c) => c.label)).toEqual([COLUMNS[5].label, `${COLUMNS[5].label} (Baz)`, `${COLUMNS[5].label} (Fazla mesaili)`, `${COLUMNS[5].label} · Fark`, `${COLUMNS[5].label} · Fark %`]);
  });
});

describe("karşılaştırmalı kart (aynı SummaryCard)", () => {
  const card = { id: "c1", title: "Güvenlik", field: "SafetyStock", fn: "sum" as const };
  it("iki plan yan yana (adlarıyla); altında fark (karşılaştırılan − kendi plan) ve Fark %; hedef yöne göre renk", () => {
    const names = { a: "Baz", b: "Fazla mesaili" };
    const { rerender } = render(<SummaryCard card={card} column={{ ...COLUMNS[8], field: "SafetyStock" }} value={85} names={names}
                                             compare={{ a: 120, b: 85, d: -35, p: -0.2917 }} good="down" />);
    expect(screen.getByTestId("card-pair").textContent).toBe("Baz120Fazla mesaili85");
    const line = screen.getByTestId("card-compare");
    expect(line.textContent).toBe("▼ 35 (−%29,2)");
    expect(line.querySelector(".sc-summary-delta")!.className).toContain("is-better");   // karşılaştırma penceresinin hedef yönü: Azalış
    rerender(<SummaryCard card={{ ...card, good: "up" }} column={{ ...COLUMNS[8], field: "SafetyStock" }} value={85} names={names}
                          compare={{ a: 0, b: 85, d: 85, p: null }} good="down" />);
    expect(screen.getByTestId("card-compare").textContent).toBe("▲ 85");   // kendi plan 0: yüzde yok
    expect(screen.getByTestId("card-compare").querySelector(".sc-summary-delta")!.className).toContain("is-better");   // kartın kendi hedef yönü önce
  });
});

describe("Karşılaştır penceresi ve çip", () => {
  it("menü öğesi yalnız karşılaştırılabilen listede", async () => {
    const user = userEvent.setup();
    await openTable();
    expect(within(await settingsMenu(user)).queryByRole("menuitem", { name: "Karşılaştır…" })).toBeNull();
  });

  it("Senaryo seçilip uygulanınca çip, sanal kolonlar ve isteklerde compare; ✕ kipi kapatır", async () => {
    const user = userEvent.setup();
    await openTable({ compare: { rows: true, previous: true }, routes: { ...SCENARIOS, ...RUNS } });
    await user.click(within(await settingsMenu(user)).getByRole("menuitem", { name: "Karşılaştır…" }));
    const dialog = screen.getByRole("dialog", { name: "Karşılaştır" });
    await user.click(within(dialog).getByRole("radio", { name: "Senaryo" }));
    await user.selectOptions(within(dialog).getByLabelText("Senaryo"), "2");
    expect(await within(dialog).findByText(/^Plan: 02\.12\.2026/)).toBeTruthy();   // seçilen senaryonun en son biten planı
    // hedef yön listesi (form grubu): görünen sayısal alanlar
    expect(within(dialog).getByRole("group", { name: "Hedef yön" })).toBeTruthy();
    expect(within(dialog).getByRole("radiogroup", { name: "Güvenlik stoğu" })).toBeTruthy();
    await user.click(within(within(dialog).getByRole("radiogroup", { name: "Güvenlik stoğu" })).getByRole("radio", { name: "Azalış" }));
    await user.click(within(dialog).getByRole("button", { name: "Uygula" }));

    const chip = await screen.findByTestId("compare-chip");
    expect(chip.textContent).toContain("Karşılaştır: Baz ↔ Fazla mesaili");
    // gövdede görünümün ayarı (iyi yön dahil; sunucu iyi yönü kullanmaz)
    await waitFor(() => expect((lastQuery() as unknown as { compare?: CompareSpec }).compare).toEqual({ kind: "scenario", scenario_id: 2, good: { SafetyStock: "down" } }));
    await waitFor(() => expect(safetyCells()[0]).not.toBeNull());
    const header = screen.getByRole("columnheader", { name: /^Güvenlik stoğu/ });
    expect(within(header).getAllByRole("button").map((b) => b.textContent)).toEqual(expect.arrayContaining(["Baz", "Fazla mesaili", "Fark", "Fark %"]));
    expect(within(header).getByRole("button", { name: "Güvenlik stoğu (Fazla mesaili)" })).toBeTruthy();   // ipucunda ve erişilebilir adda tam ad

    await user.click(within(chip).getByRole("button", { name: "Karşılaştırmayı kapat" }));
    await waitFor(() => expect(screen.queryByTestId("compare-chip")).toBeNull());
    await waitFor(() => expect((lastQuery() as unknown as { compare?: CompareSpec }).compare).toBeUndefined());
  });

  it("Önceki plan: plan listesinde seçilir, çipte \"Önceki plan\", alt başlıklarda Güncel plan · Önceki plan; önceki plan yoksa ipucu", async () => {
    const user = userEvent.setup();
    await openTable({ compare: { rows: true, previous: true }, routes: { ...SCENARIOS, ...RUNS } });
    await user.click(within(await settingsMenu(user)).getByRole("menuitem", { name: "Karşılaştır…" }));
    const dialog = screen.getByRole("dialog", { name: "Karşılaştır" });
    await user.click(within(dialog).getByRole("radio", { name: "Önceki plan" }));
    expect(await within(dialog).findByText("Önceki biten plan yok")).toBeTruthy();
    await user.click(within(dialog).getByRole("button", { name: "Uygula" }));
    expect((await screen.findByTestId("compare-chip")).textContent).toContain("Baz ↔ Önceki plan");
    const header = await screen.findByRole("columnheader", { name: /^Güvenlik stoğu/ });
    await waitFor(() => expect(within(header).getAllByRole("button").map((b) => b.textContent)).toEqual(expect.arrayContaining(["Güncel plan", "Önceki plan"])));
    await waitFor(() => expect((lastQuery() as unknown as { compare?: CompareSpec }).compare).toEqual({ kind: "previous" }));
  });

  it("plana bağlı olmayan listede (previous yok) Önceki plan soluk, nedeni ipucunda", async () => {
    const user = userEvent.setup();
    await openTable({ compare: { rows: true, previous: false }, routes: { ...SCENARIOS, ...RUNS } });
    await user.click(within(await settingsMenu(user)).getByRole("menuitem", { name: "Karşılaştır…" }));
    const dialog = screen.getByRole("dialog", { name: "Karşılaştır" });
    const prev = within(dialog).getByRole("radio", { name: "Önceki plan" }) as HTMLButtonElement;
    expect(prev.disabled).toBe(true);
    expect(prev.querySelector("[title]")?.getAttribute("title")).toBe("Önceki plan yalnız plan listelerinde; bu liste plana bağlı değil");
  });
});

describe("tabloda kolon grupları", () => {
  it("A · B · Fark · Fark %; ▲ / ▼ her zaman; iyi yön yoksa renk yok; A = 0 ise Fark % boş", async () => {
    await openTable({ compare: { rows: true, previous: true }, routes: SCENARIOS, ...withCompare({ kind: "scenario", scenario_id: 2 }) });
    await waitFor(() => expect(safetyCells()[1]).toBeTruthy());
    const parts = (i: number) => [...safetyCells()[i]!.querySelectorAll(".sc-cmp-part")];
    // ikinci satır: B = 12,25 (birim ondalığı 3), A = 2,25 → Fark +10, Fark % +%444,4
    expect(parts(1).map((p) => p.textContent)).toEqual(["2,250", "12,250", "▲+10,000", "▲+%444,4"]);
    expect(parts(1)[2].className).not.toMatch(/is-(better|worse)/);
    // ilk satır: A = 0 → Fark % boş, işaret yalnız Fark'ta
    expect(parts(0).map((p) => p.textContent)).toEqual(["0", "1.234", "▲+1.234", ""]);
    expect((lastQuery() as unknown as { compare?: CompareSpec }).compare).toEqual({ kind: "scenario", scenario_id: 2 });
    expect(calls.queries.length).toBeGreaterThan(0);
  });

  it("iyi yön seçiliyse Fark ve Fark % iyileşme ya da kötüleşme renginde", async () => {
    await openTable({ compare: { rows: true, previous: true }, routes: SCENARIOS, ...withCompare({ kind: "scenario", scenario_id: 2, good: { SafetyStock: "down" } }) });
    await waitFor(() => expect(safetyCells()[1]).toBeTruthy());
    const parts = [...safetyCells()[1]!.querySelectorAll<HTMLElement>(".sc-cmp-part")];
    expect(parts[2].className).toContain("is-worse");   // artış, iyi yön azalış
    expect(parts[3].className).toContain("is-worse");
    expect(parts[2].style.color).toBe("var(--compare-worse-text)");
    expect(parts[0].className).not.toMatch(/is-(better|worse)/);   // A ve B nötr
  });

  it("toplam satırı dört parçayı gösterir (ara toplamlar sunucudan); kolon menüsünde İyi yön", async () => {
    const user = userEvent.setup();
    await openTable({
      compare: { rows: true, previous: true }, routes: SCENARIOS,
      views: { views: [savedView(5, "Karşılaştırma", { columns: FIELDS, compare: { kind: "scenario", scenario_id: 2 }, totals: true })], default_view_id: 5 },
      totals: { aggregates: { SafetyStock: 85, SafetyStock__a: 120, SafetyStock__b: 85, SafetyStock__d: -35, SafetyStock__p: -0.2917 },
                unit_decimals: { SafetyStock__a: 0, SafetyStock__b: 0, SafetyStock__d: 0 } },
    });
    const total = await screen.findByRole("row", { name: "Toplam satırı" });
    await waitFor(() => expect(total.querySelectorAll(".sc-cmp-part").length).toBe(4));
    expect([...total.querySelectorAll(".sc-cmp-part")].map((p) => p.textContent)).toEqual(["120", "85", "▼−35", "▼−%29,2"]);
    // kolon menüsü: Hedef yön ▸ Azalış → Fark iyileşme renginde
    const header = screen.getByRole("columnheader", { name: /^Güvenlik stoğu/ });
    await user.click(within(header).getByRole("button", { name: "Güvenlik stoğu kolon işlemleri" }));
    await user.click(screen.getByRole("menuitem", { name: /Hedef yön/ }));
    await user.click(screen.getByRole("menuitemradio", { name: "Azalış" }));
    await waitFor(() => expect(total.querySelectorAll(".sc-cmp-part")[2].className).toContain("is-better"));
  });

  it("anahtarsız listede Taraf kolonu başta ve istenir", async () => {
    await openTable({ compare: { rows: false, previous: true }, routes: SCENARIOS, ...withCompare({ kind: "previous" }) });
    await waitFor(() => expect(screen.getByRole("columnheader", { name: /^Taraf/ })).toBeTruthy());
    const headers = screen.getAllByRole("columnheader");
    expect(headers[0].textContent).toContain("Taraf");
    await waitFor(() => expect(lastQuery().fields[0]).toBe("CompareSide"));
  });
});

describe("pivotta iki plan · Fark · Fark %", () => {
  it("sunucunun açtığı değerler planın adıyla; karşılaştırılan açık indigo, Fark başlıkları soluk; Fark hücreleri ▲ / ▼ ve hedef yöne göre renkli", async () => {
    const info = (id: string, part: "a" | "b" | "d" | "p") => ({ id: `${id}__${part}`, fn: (part === "a" || part === "b" ? "sum" : "calc") as "sum" | "calc",
      field: part === "a" || part === "b" ? `Qty__${part}` : null, weight: null, decimals: part === "p" ? 1 : 0, percent: part === "p", from_unit: false,
      compare: { value: id, part } });
    const body: PivotData = {
      row_fields: [{ field: "Grp", type: "text", bucket: null }], column_fields: [], columns: [{ key: [], level: 0, total: false }],
      values: (["a", "b", "d", "p"] as const).map((k) => info("v1", k)),
      rows: [{ key: ["Mamul"], level: 1, total: false, cells: [[54], [36], [-18], [-0.3333]] },
             { key: ["Hammadde"], level: 1, total: false, cells: [[12], [18], [6], [0.5]] }],
      offset: 0, row_count: 2, week_start: "Pazartesi",
    };
    const requests: unknown[] = [];
    mockApi({ "/api/plan-x/pivot": (_u: string, init?: RequestInit) => { requests.push(JSON.parse(String(init?.body))); return { body }; } });
    const columns = [col("Grp", "Malzeme grubu", "text", "list"), col("Qty", "Geciken", "number", "number", { decimals: 0 }),
                     col("Qty__a", "Geciken (Kendi plan)", "number", "number", { decimals: 0, compare: { field: "Qty", part: "a" } }),
                     col("Qty__b", "Geciken (Karşılaştırılan)", "number", "number", { decimals: 0, compare: { field: "Qty", part: "b" } })];
    const pivot = { ...emptyPivot(), rows: [{ field: "Grp", bucket: null }], values: [{ id: "v1", kind: "field" as const, field: "Qty", fn: "sum" as const }] };
    render(<PivotGrid list="plan-x" columns={columns} pivot={pivot} filters={[]} chunkSize={100} onFilter={() => {}} isFiltered={() => false}
                      compare={{ kind: "scenario", scenario_id: 2, good: { Qty: "down" } }} compareNames={{ a: "Baz", b: "Fazla mesaili" }} />);
    const grid = await screen.findByRole("table", { name: /Pivot/ });
    const heads = within(grid).getAllByRole("columnheader").filter((h) => h.className.includes("sc-pivot-value"));
    expect(heads.map((h) => h.querySelector(".sc-pivot-calc")?.textContent)).toEqual(["Baz", "Fazla mesaili", "Fark", "Fark %"]);
    expect(heads.map((h) => h.getAttribute("aria-label"))).toEqual(["Geciken · Toplam (Baz)", "Geciken · Toplam (Fazla mesaili)", "Geciken · Toplam · Fark", "Geciken · Toplam · Fark %"]);
    expect(heads.map((h) => [h.classList.contains("is-cmp-b"), h.classList.contains("is-cmp-diff")])).toEqual([[false, false], [true, false], [false, true], [false, true]]);
    const first = within(grid).getAllByRole("row").find((r) => r.textContent?.includes("Mamul"))!;
    const cells = [...first.querySelectorAll<HTMLElement>("td")];
    expect(cells.map((c) => c.textContent)).toEqual(["54", "36", "▼−18", "▼−%33,3"]);
    expect(cells[2].style.color).toBe("var(--compare-better-text)");   // azalış iyi
    expect(cells[0].style.color).toBe("");
    expect(cells.map((c) => c.classList.contains("is-cmp-b"))).toEqual([false, true, false, false]);
    const second = within(grid).getAllByRole("row").find((r) => r.textContent?.includes("Hammadde"))!;
    expect([...second.querySelectorAll<HTMLElement>("td")][3].style.color).toBe("var(--compare-worse-text)");
    expect((requests[0] as { values: unknown[] }).values).toHaveLength(1);   // istemci açılmamış değeri gönderir
  });
});

describe("görünüm açılırken sanal alanlar", () => {
  it("kipteki görünümün sıralama, filtre ve kuralı sanal alana bakabilir; kip kapalıysa atılır", () => {
    const columns = [col("Code", "Malzeme kodu", "text", "text"), col("SafetyStock", "Güvenlik stoğu", "number", "number")];
    const def: ViewDefinition = {
      v: 1, columns: FIELDS, pinned: 0, sort: [{ field: "SafetyStock__d", dir: "desc" }], filters: [], group_by: [], aggregates: {},
      rules: [{ id: "r1", enabled: true, field: "SafetyStock", condition_field: "SafetyStock__p", condition: { op: "gt", value: 0 }, format: { fill: "#fbede8" } }],
      compare: { kind: "previous" },
    } as ViewDefinition;
    const on = fromDefinition(def, columns);
    expect(on.sort).toEqual([{ field: "SafetyStock__d", dir: "desc" }]);
    expect(on.rules.map((r) => r.id)).toEqual(["r1"]);
    const off = fromDefinition({ ...def, compare: null }, columns);
    expect(off.sort).toEqual([]);
    expect(off.rules).toEqual([]);
  });
});
