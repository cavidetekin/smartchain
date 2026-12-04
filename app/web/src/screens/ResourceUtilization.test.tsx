// Kaynak doluluk (ekran 10; K-213, 8.2a, b, c): sekme şeridi (Isı haritası · Kapasite doluluk · Özet), görünümler sekmenin kapsamında
// (`?scope=kaynak-doluluk`, `kapasite-doluluk`, `doluluk-ozet`), hazır görünümler seçicinin başında (Standart yok), ilki açılır; Gantt kipinde;
// bileşen geçişi açık. Hazır görünümü yalnız System owner kaydeder ve ürün varsayılanına döndürür; öteki rollerde Kaydet, Varsayılan yap ve Sil pasif.
// Detay (c): pivotta satır başlığının ve hücrenin, Özet'te satırın sağ tık menüsündeki "Detayı göster" alttaki paneli açar; sekmeler Grafik · Dönem
// özeti (vurgu ve grafik seçimi çipi yok, K-213 madde 12) · Planlı işler (o dönem, `PeriodKey`) · Duruşlar · Çalışma düzeni (grubun girişleri);
// açıkken Özet'te tek tık içeriği değiştirir; aynı grupta yalnız Planlı işler yenilenir.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { col, useTableTestSetup } from "../table/testBackend";
import type { ViewDefinition, ViewPreset } from "../table/types";
import { DATA_VERSION, meAs, mockApi, renderApp, type Reply } from "../test/helpers";
import type { PivotData, PivotRequest } from "../table/pivotModel";
import { CL, CL_COLUMNS, GP, GP_BOXES, GP_COLUMNS, HEAT, PERIODS, SOURCES } from "../ui/gantt/testGantt";

useTableTestSetup();

const PATH = "/planlama/kaynak-doluluk";
const EXPORT = { title: "Liste", file_slug: "liste", sync_max_rows: 10000, max_rows: 500000, file_hours: 24 };
const GROUP_COLUMNS = [col("Code", "Kaynak grubu kodu", "text", "text"), col("Name", "Kaynak grubu adı", "text", "text")];
const GROUPS = [{ Id: 1, Code: "ISL5", Name: "Isıl işlem" }, { Id: 2, Code: "CG-MON", Name: "Montaj" }];
type Sent = { url: string; method: string; body: Record<string, unknown> };

const view = (info: string): ViewDefinition => ({
  v: 1, columns: [{ field: "Code", width: null }, { field: "Name", width: null }], pinned: 0, sort: [], filters: [], group_by: [], aggregates: {}, rules: [],
  gantt: { v: 1, ...HEAT, axes: [{ ...HEAT.axes[0], info: [info] }], open: true, period: null },
});
const preset = (name: string, title: string, info: string, edited = false): ViewPreset => (
  { name, title, definition: view(info), edited, updated_by_name: edited ? "Ad Owner" : null, updated_at: null, warnings: [] });

// b ve c: plan dönem listesinin (pivot) ve özet listesinin kolonları, hazır görünümleri ve satırları
const SUMMARY = "plan-resource-group-summary";
const PERIOD_COLUMNS = [...GP_COLUMNS, col("ResourceGroupCode", "Kaynak grubu kodu", "text", "list"), col("Period", "Dönem", "text", "list"),
  col("PeriodStart", "Dönem başı", "date", "date"), col("PeriodEnd", "Dönem sonu", "date", "date")];
const SUMMARY_COLUMNS = [col("ResourceGroupCode", "Kaynak grubu kodu", "text", "list"), col("ResourceGroupName", "Kaynak grubu adı", "text", "text"),
  col("Utilization", "Doluluk", "number", "number", { percent: true, decimals: 1 })];
const SUMMARY_ROWS = [{ Id: 1, ResourceGroupId: 1, ResourceGroupCode: "ISL5", ResourceGroupName: "Isıl işlem", Utilization: 1.1 },
  { Id: 2, ResourceGroupId: 2, ResourceGroupCode: "CG-MON", ResourceGroupName: "Montaj", Utilization: 0.6 }];
const LOAD_ROWS = [{ Id: 1, SupplyNo: "ÜP-0001", Source: "Plan", MaterialCode: "YM-001", PeriodStart: "2026-11-30" }];
const pivotView = (values: string[]): ViewDefinition => ({
  v: 1, columns: [{ field: "ResourceGroupCode", width: null }], pinned: 0, sort: [], filters: [], group_by: [], aggregates: {}, rules: [],
  pivot: { v: 1, open: true, rows: [{ field: "ResourceGroupCode" }], columns: [{ field: "Period" }], values: values.map((field, i) => ({ id: `d${i + 1}`, field, fn: "sum" })),
           values_on: "rows", totals: { rows: false, columns: false, subtotals: false }, sort: { by: "name", dir: "asc" } },
} as ViewDefinition);
const pivotPreset = (name: string, title: string, values: string[]): ViewPreset => (
  { name, title, definition: pivotView(values), edited: false, updated_by_name: null, updated_at: null, warnings: [] });
const PERIOD_PRESETS: Record<string, ViewPreset[]> = {
  "kapasite-doluluk": [pivotPreset("standart", "Standart", ["Capacity", "Load", "Utilization"]), pivotPreset("detayli", "Detaylı", ["Capacity", "Overtime", "Load", "Utilization"]),
                       pivotPreset("darbogazlar", "Darboğazlar", ["Utilization"])],
  "doluluk-donem": [pivotPreset("donem-ozeti", "Dönem özeti", ["Capacity", "Load"])],
};
/** İki grup × iki dönem; değerler satırlarda. */
const pivotData = (req: PivotRequest): PivotData => ({
  row_fields: [{ field: "ResourceGroupCode", type: "text", bucket: null }], column_fields: [{ field: "Period", type: "text", bucket: null }],
  columns: [{ key: ["H48 2026"], level: 1, total: false }, { key: ["H49 2026"], level: 1, total: false }],
  values: req.values.map((v) => ({ id: v.id, fn: "sum", field: v.field ?? null, weight: null, decimals: 2, percent: false, from_unit: false })),
  rows: [{ key: ["ISL5"], level: 1, total: false, cells: req.values.map(() => [100, 95]) }, { key: ["CG-MON"], level: 1, total: false, cells: req.values.map(() => [40, 45]) }],
  offset: 0, row_count: 2, week_start: "Pazartesi",
} as PivotData);

function backend(opts: { canEdit?: boolean; edited?: boolean } = {}) {
  const sent: Sent[] = [];
  let presets = [preset("doluluk", "Doluluk", "Utilization", opts.edited), preset("ek-mesaili-doluluk", "Ek mesaili doluluk", "UtilizationWithOvertime")];
  const keep = (reply: (body: Record<string, unknown>, method: string, url: string) => unknown) => (url: string, init?: RequestInit): Reply => {
    const body = init?.body ? JSON.parse(String(init.body)) as Record<string, unknown> : {};
    const method = init?.method ?? "GET";
    sent.push({ url, method, body });
    return { body: reply(body, method, url) };
  };
  mockApi({
    "/api/data-versions/current": { body: DATA_VERSION },
    "/api/master-resource-group/columns": { body: { chunk_size: 100, columns: GROUP_COLUMNS, export: EXPORT } },
    "/api/master-resource-group/query": { body: { rows: GROUPS, filtered: 2, total: 2 } },
    "/api/master-resource-group/views": keep((body, method, url) => {
      if (url.includes("/views/presets/")) {
        const name = url.split("/views/presets/")[1].split("?")[0];
        const next = method === "DELETE" ? preset(name, "Doluluk", "Utilization") : { ...presets.find((p) => p.name === name)!, definition: body.definition as ViewDefinition, edited: true };
        presets = presets.map((p) => (p.name === name ? next : p));
        return next;
      }
      return { views: [], default_view_id: null, presets, can_edit_presets: Boolean(opts.canEdit) };
    }),
    "/api/master-resource-group/gantt/rows": keep(() => ({ rows: GROUPS, truncated: false })),
    "/api/master-resource-group/gantt": { body: { sources: SOURCES, standard: HEAT } },
    [`/api/${GP}/gantt`]: keep(() => ({ boxes: GP_BOXES, periods: PERIODS, today: "2026-11-28", outside: 0, truncated: false, no_plan: false })),
    [`/api/${GP}/columns`]: { body: { chunk_size: 100, columns: PERIOD_COLUMNS, export: EXPORT } },
    [`/api/${GP}/views`]: keep((_b, _m, url) => {
      const scope = new URLSearchParams(url.split("?")[1] ?? "").get("scope") ?? "";
      return { views: [], default_view_id: null, presets: PERIOD_PRESETS[scope] ?? [], can_edit_presets: false };
    }),
    [`/api/${GP}/values`]: { body: [] },
    [`/api/${GP}/pivot`]: keep((body) => pivotData(body as unknown as PivotRequest)),
    [`/api/${GP}/query`]: keep(() => ({ rows: [{ Id: 2, ResourceGroupId: 1, Period: "H49 2026", PeriodStart: "2026-11-30", PeriodEnd: "2026-12-06" }], filtered: 1, total: 1 })),
    [`/api/${SUMMARY}/columns`]: { body: { chunk_size: 100, columns: SUMMARY_COLUMNS, export: EXPORT } },
    [`/api/${SUMMARY}/views`]: keep(() => ({ views: [], default_view_id: null, presets: [], can_edit_presets: false })),
    [`/api/${SUMMARY}/query`]: keep(() => ({ rows: SUMMARY_ROWS, filtered: 2, total: 2 })),
    [`/api/${CL}/columns`]: { body: { chunk_size: 100, columns: CL_COLUMNS, export: EXPORT, relations: [] } },
    [`/api/${CL}/views`]: { body: { views: [], default_view_id: null } },
    [`/api/${CL}/query`]: keep(() => ({ rows: LOAD_ROWS, filtered: 1, total: 1 })),
    ...Object.fromEntries(["capacity-downtime", "capacity-work-patterns"].flatMap((name) => [
      [`/api/${name}/columns`, { body: { chunk_size: 100, columns: [col("Code", "Kod", "text", "list")], relations: [], scenario_list: true, export: EXPORT } }],
      [`/api/${name}/views`, { body: { views: [], default_view_id: null } }],
      [`/api/${name}/query`, keep(() => ({ rows: [], offset: 0, filtered: 0, total: 0 }))]])),
  });
  return sent;
}

async function openScreen(role = "Key user", opts: { canEdit?: boolean; edited?: boolean } = {}) {
  const user = userEvent.setup();
  const sent = backend(opts);
  renderApp(PATH, meAs(role));
  await screen.findByText("%130,4", {}, { timeout: 5000 });
  return { user, sent };
}
const last = (sent: Sent[], path: string, method?: string) => [...sent].reverse().find((s) => s.url.startsWith(path) && (!method || s.method === method));
const selector = () => screen.getByRole("combobox", { name: "Görünüm" }) as HTMLSelectElement;
const detail = () => document.querySelector<HTMLElement>(".sc-md-detail");
const tab = (name: string) => within(screen.getByRole("radiogroup", { name: "Kaynak doluluk sekmeleri" })).getByRole("radio", { name });
const detailTab = (name: string) => within(detail()!).getByRole("radio", { name });
const grid = () => screen.getByRole("table", { name: "Pivot" });
async function showDetail(user: ReturnType<typeof userEvent.setup>, target: HTMLElement, menuName = "ISL5 işlemleri") {
  fireEvent.contextMenu(target);
  await user.click(within(await screen.findByRole("menu", { name: menuName })).getByRole("menuitem", { name: "Detayı göster" }));
  await waitFor(() => expect(detail()).toBeTruthy());
}
async function settings(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
  return screen.getByRole("menu", { name: "Tablo ayarları" });
}

describe("Kaynak doluluk", () => {
  it("sekme şeridinde Isı haritası; görünümler kendi kapsamında; seçicinin başında hazır görünümler (Standart yok), ilki açık ve Gantt kipinde", async () => {
    const { user, sent } = await openScreen();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Kaynak doluluk");
    expect(within(screen.getByRole("radiogroup", { name: "Kaynak doluluk sekmeleri" })).getByRole("radio", { name: "Isı haritası" }))
      .toHaveAttribute("aria-checked", "true");
    expect(last(sent, "/api/master-resource-group/views")!.url).toContain("scope=kaynak-doluluk");
    expect([...selector().options].map((o) => o.textContent)).toEqual(["Doluluk *", "Ek mesaili doluluk"]);
    expect(selector().selectedOptions[0].textContent).toBe("Doluluk *");
    expect((last(sent, `/api/${GP}/gantt`)!.body.fields as string[])[0]).toBe("Utilization");
    const menu = await settings(user);
    expect(within(menu).getByRole("menuitemcheckbox", { name: "Gantt görünümü" })).toHaveAttribute("aria-checked", "true");
    expect(within(menu).getByRole("menuitemcheckbox", { name: "Pivot görünümü" })).toBeInTheDocument();   // bileşen geçişi açık
  });

  it("Ek mesaili doluluk hazır görünümü kutuyu ek mesaili dolulukla ister", async () => {
    const { user, sent } = await openScreen();
    await user.selectOptions(selector(), "p:ek-mesaili-doluluk");
    await waitFor(() => expect((last(sent, `/api/${GP}/gantt`)!.body.fields as string[])[0]).toBe("UtilizationWithOvertime"));
    expect(selector().selectedOptions[0].textContent).toBe("Ek mesaili doluluk");
  });

  it("Key user: hazır görünümde Kaydet, Varsayılan yap ve Sil pasif (nedeni ipucunda); Farklı kaydet açık; Ürün varsayılanına dön yok", async () => {
    const { user } = await openScreen();
    await user.click(within(await settings(user)).getByRole("menuitemcheckbox", { name: "Gantt görünümü" }));   // değişiklik: tabloya dön
    const menu = await settings(user);
    expect(within(menu).getByRole("menuitem", { name: "Kaydet" })).toBeDisabled();
    expect(within(menu).getByRole("menuitem", { name: "Kaydet" })).toHaveAttribute("title", "Hazır görünümü yalnız System owner değiştirebilir");
    expect(within(menu).getByRole("menuitem", { name: "Varsayılan yap" })).toBeDisabled();
    expect(within(menu).getByRole("menuitem", { name: "Görünümü sil" })).toHaveAttribute("title", "Hazır görünüm silinmez");
    expect(within(menu).getByRole("menuitem", { name: "Farklı kaydet" })).toBeEnabled();
    expect(within(menu).queryByRole("menuitem", { name: "Ürün varsayılanına dön" })).toBeNull();
  });

  it("System owner: Kaydet hazır görünüme yazar; düzenlenmiş hazır görünüm onayla ürün varsayılanına döner", async () => {
    const { user, sent } = await openScreen("System owner", { canEdit: true });
    let menu = await settings(user);
    expect(within(menu).getByRole("menuitem", { name: "Ürün varsayılanına dön" })).toBeDisabled();       // düzenlenmemiş
    await user.click(within(menu).getByRole("menuitemcheckbox", { name: "Gantt görünümü" }));
    menu = await settings(user);
    await user.click(within(menu).getByRole("menuitem", { name: "Kaydet" }));
    await waitFor(() => expect(last(sent, "/api/master-resource-group/views/presets/doluluk", "PUT")).toBeTruthy());
    const put = last(sent, "/api/master-resource-group/views/presets/doluluk", "PUT")!;
    expect(put.url).toContain("scope=kaynak-doluluk");
    expect((put.body.definition as ViewDefinition).gantt?.open).toBe(false);
    menu = await settings(user);
    await user.click(within(menu).getByRole("menuitem", { name: "Ürün varsayılanına dön" }));
    const dialog = screen.getByRole("dialog", { name: "Ürün varsayılanına dön" });
    await user.click(within(dialog).getByRole("button", { name: "Ürün varsayılanına dön" }));
    await waitFor(() => expect(last(sent, "/api/master-resource-group/views/presets/doluluk", "DELETE")).toBeTruthy());
    await screen.findByText("%130,4");                                                            // ürün hâli yeniden Gantt kipinde
  });

  it("Kapasite doluluk: plan dönem listesinin pivotu kendi kapsamında; hazır görünümler Standart · Detaylı · Darboğazlar, ilki açık", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Kapasite doluluk"));
    await screen.findByRole("table", { name: "Pivot" });
    expect(last(sent, `/api/${GP}/views`)!.url).toContain("scope=kapasite-doluluk");
    expect([...selector().options].map((o) => o.textContent)).toEqual(["Standart *", "Detaylı", "Darboğazlar"]);
    expect((last(sent, `/api/${GP}/pivot`)!.body.values as { field: string }[]).map((v) => v.field)).toEqual(["Capacity", "Load", "Utilization"]);
    await user.selectOptions(selector(), "p:detayli");
    await waitFor(() => expect((last(sent, `/api/${GP}/pivot`)!.body.values as unknown[]).length).toBe(4));
  });

  it("pivot: satır başlığında ve hücrede sağ tık › Detayı göster; hücre dönemi taşır (tarihleri listeden), satır başlığı yalnız grubu", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Kapasite doluluk"));
    await screen.findByRole("table", { name: "Pivot" });
    const isl = within(grid()).getAllByRole("row").find((r) => r.textContent?.startsWith("ISL5"))!;
    await showDetail(user, within(isl).getAllByRole("cell")[1]);
    expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · H49 2026");
    expect(within(detail()!).getAllByRole("radio").map((t) => t.textContent)).toEqual(["Grafik", "Dönem özeti", "Planlı işler", "Duruşlar", "Çalışma düzeni"]);
    await waitFor(() => expect(sent.some((s) => s.url.startsWith(`/api/${GP}/query`) && JSON.stringify(s.body.filters).includes('"values":["H49 2026"]'))).toBe(true));
    await user.click(detailTab("Planlı işler"));
    expect(await within(detail()!).findByText("ÜP-0001")).toBeInTheDocument();
    expect(last(sent, `/api/${CL}/query`)!.body.filters).toEqual([
      { field: "ResourceGroupId", op: "eq", value: 1 }, { field: "PeriodKey", op: "in", values: ["2026-11-30"] }]);
    await user.click(within(detail()!).getByRole("button", { name: "Kapat" }));
    await waitFor(() => expect(detail()).toBeNull());
    await showDetail(user, within(isl).getAllByRole("rowheader")[0]);
    expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem");
  });

  it("pivot hücre seçimi (K-215): tek tık seçer, detay kapalıyken açılmaz; Ctrl + tık dönem ekler ya da çıkarır; başka satır detayı geçirir; satır başlığı filtresiz", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Kapasite doluluk"));
    await screen.findByRole("table", { name: "Pivot" });
    const rowOf = (code: string) => within(grid()).getAllByRole("row").find((r) => r.textContent?.startsWith(code))!;
    const picked = () => grid().querySelectorAll("td.is-picked").length;
    const [h48, h49] = within(rowOf("ISL5")).getAllByRole("cell");
    await user.click(h48);
    expect(picked()).toBe(3);                            // değerler satırda: hücrenin üç değer satırı
    expect(detail()).toBeNull();                         // detay kapalıyken tek tık açmaz
    fireEvent.click(h49, { ctrlKey: true });
    expect(picked()).toBe(6);
    await showDetail(user, h49);                         // seçili hücreye sağ tık seçimi korur
    expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · 2 dönem");
    await waitFor(() => expect(sent.some((s) => s.url.startsWith(`/api/${GP}/query`) && JSON.stringify(s.body.filters).includes('"values":["H48 2026","H49 2026"]'))).toBe(true));
    fireEvent.click(h48, { ctrlKey: true });             // çıkarır
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · H49 2026"));
    fireEvent.click(within(rowOf("CG-MON")).getAllByRole("cell")[0], { ctrlKey: true });   // başka satır: seçim ve detay oraya geçer
    expect(picked()).toBe(3);
    await waitFor(() => expect(detail()).toHaveAccessibleName("CG-MON · Montaj · H48 2026"));
    const head = within(rowOf("CG-MON")).getAllByRole("rowheader")[0];
    await user.click(head);                              // satırın tamamı: dönemsiz
    await waitFor(() => expect(detail()).toHaveAccessibleName("CG-MON · Montaj"));
    expect(head).toHaveClass("is-picked");
    expect(picked()).toBe(6);
    await user.click(detailTab("Planlı işler"));
    await waitFor(() => expect(last(sent, `/api/${CL}/query`)!.body.filters).toEqual([{ field: "ResourceGroupId", op: "eq", value: 2 }]));
  });

  it("Dönem özeti: grubun pivotu hazır görünümle; seçilen dönem vurgulanmaz; Grafik'te grafik seçimi çipi yok", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Kapasite doluluk"));
    await screen.findByRole("table", { name: "Pivot" });
    const isl = within(grid()).getAllByRole("row").find((r) => r.textContent?.startsWith("ISL5"))!;
    await showDetail(user, within(isl).getAllByRole("cell")[1]);
    await user.click(detailTab("Dönem özeti"));
    await waitFor(() => expect(last(sent, `/api/${GP}/views`)!.url).toContain("scope=doluluk-donem"));
    const inner = await within(detail()!).findByRole("table", { name: "Pivot" });
    await waitFor(() => expect(inner.querySelectorAll("td.sc-num").length).toBeGreaterThan(0));
    expect(inner.querySelectorAll("td.is-highlight")).toHaveLength(0);
    expect((last(sent, `/api/${GP}/pivot`)!.body.filters as unknown[])).toEqual(expect.arrayContaining([{ field: "ResourceGroupCode", op: "in", values: ["ISL5"] }]));
    await user.click(detailTab("Grafik"));
    await waitFor(() => expect(last(sent, `/api/${GP}/views`)!.url).toContain("scope=doluluk-grafik"));
    expect(within(detail()!).queryByText(/Grafik seçimi/)).toBeNull();
  });

  it("Özet: grup başına tablo kendi kapsamında; satırın sağ tık menüsü › Detayı göster; açıkken tek tık içeriği değiştirir; Duruşlar ve Çalışma düzeni grubun girişleri", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Özet"));
    const cell = await screen.findByText("Isıl işlem");
    expect(last(sent, `/api/${SUMMARY}/views`)!.url).toContain("scope=doluluk-ozet");
    await user.click(cell);
    expect(detail()).toBeNull();                                                     // detay kapalıyken tek tık açmaz
    await showDetail(user, cell.closest("td")!);
    expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem");
    await user.click(screen.getByText("Montaj"));
    await waitFor(() => expect(detail()).toHaveAccessibleName("CG-MON · Montaj"));
    await user.click(detailTab("Duruşlar"));
    await waitFor(() => expect(last(sent, "/api/capacity-downtime/query")?.body.filters).toEqual(expect.arrayContaining([{ field: "OwnerKeys", op: "contains", values: [",g2,"] }])));
    await user.click(detailTab("Çalışma düzeni"));
    await waitFor(() => expect(last(sent, "/api/capacity-work-patterns/query")?.body.filters).toEqual(expect.arrayContaining([{ field: "OwnerKeys", op: "contains", values: [",g2,"] }])));
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(detail()).toBeNull());
  });
});
