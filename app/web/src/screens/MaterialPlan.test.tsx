// Malzeme planı (ekran 15; K-214, 8.3): sekme şeridi (Stok haritası · Malzeme durumu · Özet), görünümler sekmenin kapsamında (`stok-haritasi`,
// `malzeme-durumu`, `malzeme-ozet`); Stok haritası Özet satırında Gantt. Detay: kutunun ve Özet satırının sağ tık menüsündeki "Detayı göster"; sekmeler
// Grafik · Dönem özeti · Hareketler · Tedarik planı (seçilen dönemler `PeriodKey`) · Pegging (`malzeme-pegging` kapsamı; malzemenin kendi tarafındaki
// dönem, `SideKeys`); detayda seçilen görünüm içerik değişince korunur. Hareketler, Tedarik planı ve Pegging satırında "Pegging zincirini göster":
// zincir tam pencerede (✕ ya da Esc kapatır, detay kalır); kutunun ipucu tablosu; çift tık zinciri o kayıttan yeniden kurar; transferde menü yok.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { col, useTableTestSetup } from "../table/testBackend";
import type { ViewDefinition, ViewPreset } from "../table/types";
import type { ScreenTab } from "../tabs/screenTabs";
import { DATA_VERSION, meAs, mockApi, renderApp, type Reply, type Routes } from "../test/helpers";
import type { GanttBox, GanttConfig, GanttSource } from "../ui/gantt/ganttModel";
import { HEAT, PERIODS } from "../ui/gantt/testGantt";

useTableTestSetup();

const PATH = "/planlama/malzeme-plani";
const EXPORT = { title: "Liste", file_slug: "liste", sync_max_rows: 10000, max_rows: 500000, file_hours: 24 };
const SUMMARY = "plan-material-summary";
const MP = "plan-material-period";
const TX = "plan-material-transaction";
const PS = "plan-planned-supply";
const PG = "plan-pegging";
type Sent = { url: string; method: string; body: Record<string, unknown> };

const MATERIALS = [{ Id: 5, MaterialId: 5, MaterialCode: "MAM-001", MaterialName: "Pompa gövdesi", HasShortage: true },
  { Id: 6, MaterialId: 6, MaterialCode: "HAM-008", MaterialName: "Döküm gövde", HasShortage: false }];
const STOCK: GanttConfig = { ...HEAT, row: { columns: [{ field: "MaterialCode", sub: "MaterialName", width: 15.5 }] },
                             axes: [{ ...HEAT.axes[0], source: MP, info: ["ClosingStock"], tip: [], color: { type: "single", color: "#C7CBF6" } }] };
const SOURCES: GanttSource[] = [{ list: MP, title: "Malzeme × dönem (plan)", link: "MaterialId", dates: [{ field: "PeriodStart", label: "Dönem başı" }],
                                  focus: {}, pegging: false, fixed: null }];
const BOXES: GanttBox[] = PERIODS.map((p, i) => ({ id: 5000 + i, row: 5, period: p.start, values: { MaterialId: 5, PeriodStart: p.start, ClosingStock: 10 * i - 5 } }));
const stockView: ViewDefinition = { v: 1, columns: [{ field: "MaterialCode", width: null }, { field: "MaterialName", width: null }], pinned: 0, sort: [], filters: [],
                                    group_by: [], aggregates: {}, rules: [], gantt: { v: 1, ...STOCK, open: true, period: null } };
const listView = (columns: string[], tree?: string): ViewDefinition => (
  { v: 1, columns: columns.map((field) => ({ field, width: null })), pinned: 0, sort: [], filters: [], group_by: [], aggregates: {}, rules: [], ...(tree ? { tree } : {}) } as ViewDefinition);
const preset = (name: string, title: string, definition: ViewDefinition): ViewPreset => (
  { name, title, definition, edited: false, updated_by_name: null, updated_at: null, warnings: [] });
const PEG_COLUMNS = ["SupplyMovementType", "SupplyDocumentNo", "DemandMovementType", "Quantity"];
const PRESETS: Record<string, ViewPreset[]> = {
  "stok-haritasi": [preset("stok", "Stok", stockView)],
  "malzeme-pegging": [preset("tek-seviye", "Tek seviye", listView(PEG_COLUMNS)), preset("agac", "Ağaç", listView(PEG_COLUMNS))],
};
const text = (field: string, label: string) => col(field, label, "text", "text");
const COLUMNS: Record<string, ReturnType<typeof col>[]> = {
  [SUMMARY]: [text("MaterialCode", "Malzeme"), text("MaterialName", "Malzeme adı"), col("HasShortage", "Eksik var", "bool", "list")],
  [MP]: [text("MaterialCode", "Malzeme"), col("Period", "Dönem", "text", "list"), col("PeriodStart", "Dönem başı", "date", "date"), col("ClosingStock", "Dönem sonu stok", "number", "number")],
  [TX]: [text("MainMovement", "Ana hareket"), text("MovementType", "Hareket türü"), text("DocumentNo", "No"), col("Quantity", "Miktar", "number", "number")],
  [PS]: [text("SupplyNo", "No"), text("SupplyType", "Tür"), col("Quantity", "Miktar", "number", "number")],
  [PG]: PEG_COLUMNS.map((f) => (f === "Quantity" ? col(f, "Miktar", "number", "number") : text(f, f))),
};
const ROWS: Record<string, Record<string, unknown>[]> = {
  [SUMMARY]: MATERIALS,
  [MP]: [{ Id: 5002, MaterialId: 5, MaterialCode: "MAM-001", Period: "H49 2026", PeriodStart: "2026-11-30", ClosingStock: 5 }],
  [TX]: [{ Id: 31, MaterialId: 5, MainMovement: "Üretim", MovementType: "Üretim planı", DocumentNo: "ÜP-000071", Quantity: 40 },
         { Id: 32, MaterialId: 5, MainMovement: "Transfer", MovementType: "Alokasyon transferi", DocumentNo: null, Quantity: 3 }],
  [PS]: [{ Id: 41, MaterialId: 5, SupplyNo: "ÜP-000071", SupplyType: "Üretim", Quantity: 40 }],
  [PG]: [{ Id: 77, MaterialId: 5, SupplyMovementType: "Üretim planı", SupplyDocumentNo: "ÜP-000071", DemandMovementType: "Kesin sipariş", Quantity: 30 }],
};
const chainRoot = (no: string) => ({
  ref: "s:31", role: "supply", main: "Üretim", type: "Üretim planı", no, material: { id: 5, code: "MAM-001", name: "Pompa gövdesi", level: "Nihai ürün" },
  quantity: 40, uom: "AD", periods: ["H49 2026"], has_left: true, has_right: true,
  left: [{ ref: "d:90,91", role: "demand", main: "Talep", type: "Kesin sipariş", no: "SO-1001", material: { id: 5, code: "MAM-001", name: "Pompa gövdesi", level: "Nihai ürün" },
           quantity: 30, uom: "AD", periods: ["H50 2026"], edge: { quantity: 30, uom: "AD" }, has_left: false,
           details: [{ key: "order", label: "Sipariş no / satır", value: "SO-1001 / 1", type: "text" }, { key: "due", label: "Vade tarihi", value: ["2026-12-11"], type: "date" },
                     { key: "ordered", label: "Sipariş miktarı", value: 30, type: "number", uom: "AD" }, { key: "fixed", label: "Zamanında", value: 12.5, type: "number", uom: "AD" }] }],
  right: [{ ref: "s:12", role: "supply", main: "Satın alma", type: "Satın alma siparişi", no: "PO-2050", material: { id: 9, code: "HAM-012", name: "Sac", level: "Hammadde" },
            quantity: 60, uom: "KG", periods: ["H48 2026"], edge: { quantity: 20, uom: "KG" }, has_right: false }],
});

function backend(extra: Routes = {}) {
  const sent: Sent[] = [];
  const keep = (reply: (body: Record<string, unknown>, method: string, url: string) => unknown) => (url: string, init?: RequestInit): Reply => {
    const body = init?.body ? JSON.parse(String(init.body)) as Record<string, unknown> : {};
    const method = init?.method ?? "GET";
    sent.push({ url, method, body });
    return { body: reply(body, method, url) };
  };
  const scopeOf = (url: string) => new URLSearchParams(url.split("?")[1] ?? "").get("scope") ?? "";
  mockApi({
    "/api/data-versions/current": { body: DATA_VERSION },
    [`/api/${SUMMARY}/gantt/rows`]: keep(() => ({ rows: MATERIALS, truncated: false })),
    [`/api/${SUMMARY}/gantt`]: { body: { sources: SOURCES, standard: STOCK } },
    [`/api/${MP}/gantt`]: keep(() => ({ boxes: BOXES, periods: PERIODS, today: "2026-11-28", outside: 0, truncated: false, no_plan: false })),
    ...Object.fromEntries([SUMMARY, MP, TX, PS, PG].flatMap((name) => [
      [`/api/${name}/columns`, { body: { chunk_size: 100, columns: COLUMNS[name], export: EXPORT, relations: [], scenario_list: true } }],
      [`/api/${name}/views`, keep((_b, _m, url) => ({ views: [], default_view_id: null, presets: PRESETS[scopeOf(url)] ?? [], can_edit_presets: false }))],
      [`/api/${name}/values`, { body: [] }],
      [`/api/${name}/query`, keep(() => ({ rows: ROWS[name], offset: 0, filtered: ROWS[name].length, total: ROWS[name].length }))]])),
    "/api/plan-flow": keep((body) => {
      const kind = (body.start as { kind: string }).kind;
      return { root: chainRoot(kind === "supply" ? "ÜP-000072" : kind === "transaction" ? "ÜP-000090" : "ÜP-000071") };
    }),
    ...extra,
  });
  return sent;
}

async function openScreen(extra: Routes = {}) {
  const user = userEvent.setup();
  const sent = backend(extra);
  renderApp(PATH, meAs("Key user"));
  await waitFor(() => expect(document.querySelectorAll(".sc-gantt-box").length).toBeGreaterThan(0), { timeout: 5000 });
  return { user, sent };
}
const last = (sent: Sent[], path: string) => [...sent].reverse().find((s) => s.url.startsWith(path));
const detail = () => document.querySelector<HTMLElement>(".sc-md-detail");
const detailTab = (name: string) => within(detail()!).getByRole("radio", { name });
const boxAt = (i: number) => [...document.querySelectorAll<HTMLElement>(".sc-gantt-box")][i];

describe("Malzeme planı", () => {
  it("Stok haritası: Özet satırında Gantt, görünümler stok-haritasi kapsamında; kutudan Detayı göster; Hareketler ve Tedarik planı seçilen dönemle, Pegging kendi tarafındaki dönemle", async () => {
    const { user, sent } = await openScreen();
    expect(screen.getByRole("radiogroup", { name: "Malzeme planı sekmeleri" })).toBeInTheDocument();
    expect(sent.some((s) => s.url.startsWith(`/api/${SUMMARY}/views`) && s.url.includes("scope=stok-haritasi"))).toBe(true);
    fireEvent.contextMenu(boxAt(1));
    await user.click(within(await screen.findByRole("menu", { name: "Kutu işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("MAM-001 · Pompa gövdesi · H49 2026"));
    expect(within(detail()!).getAllByRole("radio").map((r) => r.textContent)).toEqual(["Grafik", "Dönem özeti", "Hareketler", "Tedarik planı", "Pegging"]);
    await waitFor(() => expect(last(sent, `/api/${MP}/views`)!.url).toContain("scope=malzeme-grafik"));
    await user.click(detailTab("Hareketler"));
    await waitFor(() => expect(last(sent, `/api/${TX}/query`)!.body.filters).toEqual([
      { field: "MaterialId", op: "eq", value: 5 }, { field: "PeriodKey", op: "in", values: ["2026-11-30"] }]));
    await user.click(detailTab("Tedarik planı"));
    await waitFor(() => expect(last(sent, `/api/${PS}/query`)!.body.filters).toEqual([
      { field: "MaterialId", op: "eq", value: 5 }, { field: "PeriodKey", op: "in", values: ["2026-11-30"] }]));
    await user.click(detailTab("Pegging"));
    await waitFor(() => expect(last(sent, `/api/${PG}/query`)!.body.filters).toEqual([{ field: "SideKeys", op: "contains", values: ["|5@2026-11-30|"] }]));
    expect(last(sent, `/api/${PG}/views`)!.url).toContain("scope=malzeme-pegging");
    // aynı malzemede satır başlığı: bütün dönemler, Pegging malzemenin bütün satırları
    await user.click(screen.getByRole("button", { name: "MAM-001 satırını seç" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("MAM-001 · Pompa gövdesi"));
    await waitFor(() => expect(last(sent, `/api/${PG}/query`)!.body.filters).toEqual([{ field: "SideKeys", op: "contains", values: ["|5@"] }]));
  });

  it("Pegging zinciri: tam pencere (detay sekmesi değil); ipucu tablosu; çift tık zinciri o kayıttan kurar; Esc ve Kapat kapatır, detay kalır; transferde menü yok", async () => {
    const { user, sent } = await openScreen();
    fireEvent.contextMenu(boxAt(1));
    await user.click(within(await screen.findByRole("menu", { name: "Kutu işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).not.toBeNull());
    await user.click(detailTab("Pegging"));
    const pegRow = await within(detail()!).findByText("Kesin sipariş");
    fireEvent.contextMenu(pegRow);
    await user.click(within(await screen.findByRole("menu", { name: "ÜP-000071 işlemleri" })).getByRole("menuitem", { name: "Pegging zincirini göster" }));
    const dialog = await screen.findByRole("dialog", { name: "Pegging zinciri" });
    expect(within(detail()!).queryByRole("radio", { name: "Pegging zinciri" })).toBeNull();     // detayda sekme yok
    expect(last(sent, "/api/plan-flow")!.body).toMatchObject({ start: { kind: "pegging", id: 77 }, depth: 1 });
    await waitFor(() => expect(dialog).toHaveTextContent("Üretim planı · MAM-001 · ÜP-000071 · 40 AD"));
    expect(dialog.querySelector('[data-node="r"]')?.getAttribute("aria-label")).toContain("Üretim planı · MAM-001");
    expect(dialog.querySelector('[data-node="r/r0"]')?.getAttribute("aria-label")).toContain("Satın alma siparişi · HAM-012");
    expect(within(dialog).getByText("20 KG")).toBeInTheDocument();                              // okta pegging miktarı ve birimi
    // ipucu tablosu (~0,6 sn sonra): alan adı ve biçimlenmiş değer; tarayıcı ipucu yok
    const need = dialog.querySelector<SVGGElement>('[data-node="r/l0"]')!;
    expect(need.querySelector("title")).toBeNull();
    fireEvent.mouseEnter(need);
    const tip = await screen.findByRole("tooltip", {}, { timeout: 2000 });
    expect([...tip.querySelectorAll("th")].map((th) => th.textContent)).toEqual(["Sipariş no / satır", "Vade tarihi", "Sipariş miktarı", "Zamanında"]);
    expect([...tip.querySelectorAll("td")].map((td) => td.textContent)).toEqual(["SO-1001 / 1", "11.12.2026", "30 AD", "12,5 AD"]);
    fireEvent.mouseLeave(need);
    // çift tık: zincir o kaydın belgesinden (bir hareketi) sıfırdan kurulur
    await user.dblClick(need);
    await waitFor(() => expect(last(sent, "/api/plan-flow")!.body).toMatchObject({ start: { kind: "transaction", id: 90 }, depth: 1 }));
    await waitFor(() => expect(dialog).toHaveTextContent("ÜP-000090"));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Pegging zinciri" })).toBeNull());
    expect(detail()).not.toBeNull();                                                              // alttaki ekran olduğu gibi kalır
    await user.click(detailTab("Tedarik planı"));
    fireEvent.contextMenu(await within(detail()!).findByText("Üretim"));
    await user.click(within(await screen.findByRole("menu", { name: "ÜP-000071 işlemleri" })).getByRole("menuitem", { name: "Pegging zincirini göster" }));
    await waitFor(() => expect(last(sent, "/api/plan-flow")!.body).toMatchObject({ start: { kind: "supply", id: 41 } }));
    const again = await screen.findByRole("dialog", { name: "Pegging zinciri" });
    await waitFor(() => expect(again).toHaveTextContent("ÜP-000072"));
    await user.click(within(again).getByRole("button", { name: "Kapat" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Pegging zinciri" })).toBeNull());
    await user.click(detailTab("Hareketler"));
    fireEvent.contextMenu(await within(detail()!).findByText("Alokasyon transferi"));
    await waitFor(() => expect(screen.queryByRole("menuitem", { name: "Pegging zincirini göster" })).toBeNull());
  });

  it("Detayda seçilen görünüm korunur: Pegging'de Ağaç seçilip başka kutuya geçilince Ağaç kalır", async () => {
    const { user, sent } = await openScreen();
    fireEvent.contextMenu(boxAt(1));
    await user.click(within(await screen.findByRole("menu", { name: "Kutu işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).not.toBeNull());
    await user.click(detailTab("Pegging"));
    const picker = () => within(detail()!).getByRole<HTMLSelectElement>("combobox", { name: "Görünüm" });
    await waitFor(() => expect(picker().selectedOptions[0].textContent).toContain("Tek seviye"));
    await user.selectOptions(picker(), "p:agac");
    await waitFor(() => expect(picker().selectedOptions[0].textContent).toContain("Ağaç"));
    const before = sent.filter((s) => s.url.startsWith(`/api/${PG}/query`)).length;
    await user.click(boxAt(2));                                                                    // detay açıkken tek tık içeriği değiştirir
    await waitFor(() => expect(sent.filter((s) => s.url.startsWith(`/api/${PG}/query`)).length).toBeGreaterThan(before));
    await waitFor(() => expect(picker().selectedOptions[0].textContent).toContain("Ağaç"));
  });

  it("Özet: kendi kapsamında; satırın sağ tık menüsü › Detayı göster (dönemsiz); Malzeme durumu malzeme-durumu kapsamında", async () => {
    const { user, sent } = await openScreen();
    await user.click(within(screen.getByRole("radiogroup", { name: "Malzeme planı sekmeleri" })).getByRole("radio", { name: "Özet" }));
    await waitFor(() => expect(last(sent, `/api/${SUMMARY}/views`)!.url).toContain("scope=malzeme-ozet"));
    fireEvent.contextMenu(await screen.findByText("HAM-008"));
    await user.click(within(await screen.findByRole("menu", { name: "HAM-008 işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("HAM-008 · Döküm gövde"));
    await waitFor(() => expect(last(sent, `/api/${MP}/query`) ?? last(sent, `/api/${MP}/views`)).toBeTruthy());
    await user.click(within(screen.getByRole("radiogroup", { name: "Malzeme planı sekmeleri" })).getByRole("radio", { name: "Malzeme durumu" }));
    await waitFor(() => expect(sent.some((s) => s.url.startsWith(`/api/${MP}/views`) && s.url.includes("scope=malzeme-durumu"))).toBe(true));
  });

  it("sekme yönetimi (K-223): sunucunun sırası ve adı; eklenen Tablo sekmesi kilitli sabit filtreyle ve kendi görünüm kapsamında; detayda eklenen sekme üst kayda bağlı (via)", async () => {
    const t = (key: string, name: string, area: "Ekran" | "Detay", extra: Partial<ScreenTab> = {}): ScreenTab => ({
      id: null, key, area, origin: "Ürün", product_key: key, product_name: name, type: "Tablo", name, list: null, list_title: null, table: null,
      hidden: false, removed: false, roles: [], fixed_filter: [], detail_path: null, ...extra });
    const fixed = [[{ field: "SupplyType", operator: "=", value: "Üretim", compare_field: null }]];
    const step = { column: "MaterialId", dir: "child" as const, to: "planning.PlannedSupply" };
    const tabs = [t("stock", "Stok haritası", "Ekran"), t("status", "Durum", "Ekran"), t("summary", "Özet", "Ekran"),
      t("sekme-7", "Üretim tedarikleri", "Ekran", { id: 7, origin: "Eklenen", product_key: null, list: PS, fixed_filter: fixed }),
      t("chart", "Grafik", "Detay"), t("periods", "Dönem özeti", "Detay"), t("movements", "Hareketler", "Detay", { hidden: true }), t("supply", "Tedarik planı", "Detay"),
      t("pegging", "Pegging", "Detay"),
      t("sekme-8", "Tedarikler", "Detay", { id: 8, origin: "Eklenen", product_key: null, list: PS, detail_path: { from: "core.Material", steps: [step] } })];
    const { user, sent } = await openScreen({ "/api/screens/15/tabs": { body: { screen: "15", can_manage: false, tabs } } });
    const strip = () => screen.getByRole("radiogroup", { name: "Malzeme planı sekmeleri" });
    await waitFor(() => expect(within(strip()).getAllByRole("radio").map((r) => r.textContent)).toEqual(["Stok haritası", "Durum", "Özet", "Üretim tedarikleri"]));
    await user.click(within(strip()).getByRole("radio", { name: "Üretim tedarikleri" }));
    await waitFor(() => expect(last(sent, `/api/${PS}/views`)!.url).toContain("scope=sekme-7"));
    expect(await screen.findByTestId("locked-chip")).toHaveTextContent("Tür = Üretim");
    await waitFor(() => expect(last(sent, `/api/${PS}/query`)!.body.filters).toEqual([{ field: "*", op: "groups", groups: fixed }]));
    expect(screen.queryByRole("menuitem", { name: "Sekme yönetimi" })).toBeNull();   // Key user: menüde yok
    await user.click(within(strip()).getByRole("radio", { name: "Özet" }));
    fireEvent.contextMenu(await screen.findByText("HAM-008"));
    await user.click(within(await screen.findByRole("menu", { name: "HAM-008 işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("HAM-008 · Döküm gövde"));
    const detailStrip = within(detail()!).getByRole("radiogroup", { name: "Detay sekmeleri" });
    expect(within(detailStrip).getAllByRole("radio").map((r) => r.textContent)).toEqual(["Grafik", "Dönem özeti", "Tedarik planı", "Pegging", "Tedarikler"]);
    await user.click(detailTab("Tedarikler"));
    await waitFor(() => expect(last(sent, `/api/${PS}/query`)!.body.filters).toEqual(
      [{ field: "Id", op: "via", path: { from: "core.Material", steps: [step] }, values: [6] }]));
  });
});
