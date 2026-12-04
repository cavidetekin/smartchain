// Talep karşılama (ekran 33; K-216, 8.4): sekme şeridi (Karşılama haritası · Sipariş · Tahmin · Müşteri · Proje), görünümler sekmenin kapsamında;
// harita talep özeti satırında Gantt (kutuda Zamanında / Geciken / Talep, ayraç "/", boş kutu çizilmez). Detay sağ tık › "Detayı göster": haritadan,
// Sipariş ve Tahmin'den Karşılama detayı · Pegging (kök talep), Müşteri ve Proje'den Siparişler · Tahminler. Talep satırında karşılama varsa "Pegging
// zincirini göster" (`demand` başlangıcı).
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { col, useTableTestSetup } from "../table/testBackend";
import type { ViewDefinition, ViewPreset } from "../table/types";
import { DATA_VERSION, meAs, mockApi, renderApp, type Reply } from "../test/helpers";
import type { GanttBox, GanttConfig, GanttSource } from "../ui/gantt/ganttModel";
import { HEAT, PERIODS } from "../ui/gantt/testGantt";

useTableTestSetup();

const PATH = "/planlama/talep-karsilama";
const EXPORT = { title: "Liste", file_slug: "liste", sync_max_rows: 10000, max_rows: 500000, file_hours: 24 };
const DM = "plan-demand-material";
const MP = "plan-material-period";
const PD = "plan-planned-demand";
const DF = "plan-demand-fulfillment";
const CU = "plan-demand-customer";
const PR = "plan-demand-project";
const PG = "plan-pegging";
type Sent = { url: string; method: string; body: Record<string, unknown> };

const MATERIALS = [{ Id: 5, MaterialId: 5, MaterialCode: "MAM-001", MaterialName: "Pompa gövdesi" }];
const MAP: GanttConfig = { ...HEAT, row: { columns: [{ field: "MaterialCode", sub: "MaterialName", width: 15.5 }] },
                           axes: [{ ...HEAT.axes[0], source: MP, info: ["OnTimeFulfilled", "LateFulfilled", "DueDemand"], separator: "slash", empty: "hide", tip: [],
                                    color: { type: "single", color: "#C7CBF6" } }] };
const SOURCES: GanttSource[] = [{ list: MP, title: "Malzeme × dönem (plan)", link: "MaterialId", dates: [{ field: "PeriodStart", label: "Dönem başı" }],
                                  focus: {}, pegging: false, fixed: null }];
// ilk iki dönemde talep ve karşılama var; üçüncüsü boş (çizilmez)
const BOXES: GanttBox[] = PERIODS.slice(0, 3).map((p, i) => ({ id: 5000 + i, row: 5, period: p.start,
  values: i < 2 ? { MaterialId: 5, PeriodStart: p.start, OnTimeFulfilled: 12, LateFulfilled: i, DueDemand: 50 } : { MaterialId: 5, PeriodStart: p.start, OnTimeFulfilled: 0, LateFulfilled: 0, DueDemand: 0 } }));
const listView = (columns: string[], tree?: string): ViewDefinition => (
  { v: 1, columns: columns.map((field) => ({ field, width: null })), pinned: 0, sort: [], filters: [], group_by: [], aggregates: {}, rules: [], ...(tree ? { tree } : {}) } as ViewDefinition);
const mapView: ViewDefinition = { ...listView(["MaterialCode", "MaterialName"]), gantt: { v: 1, ...MAP, open: true, period: null } };
const preset = (name: string, title: string, definition: ViewDefinition): ViewPreset => (
  { name, title, definition, edited: false, updated_by_name: null, updated_at: null, warnings: [] });
const PRESETS: Record<string, ViewPreset[]> = {
  "karsilama-haritasi": [preset("karsilama", "Karşılama", mapView)],
  "talep-pegging": [preset("talep-agac", "Ağaç", listView(["SupplyDocumentNo"], "ust-bag")), preset("talep-tek-seviye", "Tek seviye", listView(["SupplyDocumentNo"]))],
};
const text = (field: string, label: string) => col(field, label, "text", "text");
const num = (field: string, label: string) => col(field, label, "number", "number");
const COLUMNS: Record<string, ReturnType<typeof col>[]> = {
  [DM]: [text("MaterialCode", "Malzeme"), text("MaterialName", "Malzeme adı")],
  [MP]: [text("MaterialCode", "Malzeme"), col("PeriodStart", "Dönem başı", "date", "date"), num("OnTimeFulfilled", "Zamanında karşılanan"),
         num("LateFulfilled", "Geciken karşılanan"), num("DueDemand", "Vadesi gelen talep")],
  [PD]: [text("OrderNo", "Sipariş no"), text("DemandType", "Tür"), text("MaterialCode", "Malzeme"), num("FulfilledQuantity", "Karşılanan"), text("Status", "Durum")],
  [DF]: [text("OrderNo", "Sipariş no"), text("MaterialCode", "Malzeme"), num("Quantity", "Miktar"), text("Status", "Durum")],
  [CU]: [text("CustomerCode", "Müşteri"), text("CustomerName", "Müşteri adı"), num("DemandQuantity", "Toplam talep")],
  [PR]: [text("ProjectCode", "Proje"), text("ProjectName", "Proje adı"), num("DemandQuantity", "Toplam talep")],
  [PG]: [text("SupplyDocumentNo", "Tedarik no")],
};
const ROWS: Record<string, Record<string, unknown>[]> = {
  [DM]: MATERIALS,
  [MP]: [],
  [PD]: [{ Id: 71, MaterialId: 5, OrderNo: "SO-1027", LineNo: 1, DemandType: "Kesin sipariş", MaterialCode: "MAM-001", FulfilledQuantity: 8, Status: "Geciken" },
         { Id: 72, MaterialId: 5, OrderNo: "SO-1040", LineNo: 1, DemandType: "Kesin sipariş", MaterialCode: "MAM-001", FulfilledQuantity: 0, Status: "Karşılanmayan" }],
  [DF]: [{ Id: 901, PlannedDemandId: 71, MaterialId: 5, OrderNo: "SO-1027", LineNo: 1, MaterialCode: "MAM-001", Quantity: 4.8, Status: "Zamanında" },
         { Id: 902, PlannedDemandId: 73, MaterialId: 5, OrderNo: "SO-1030", LineNo: 1, MaterialCode: "MAM-001", Quantity: 3, Status: "Zamanında" }],
  [CU]: [{ Id: 3, CustomerId: 3, CustomerCode: "MUS-A", CustomerName: "Anka", DemandQuantity: 90 }],
  [PR]: [{ Id: 4, ProjectId: 4, ProjectCode: "PRJ-07", ProjectName: "Hisar", DemandQuantity: 20 }],
  [PG]: [{ Id: 77, SupplyDocumentNo: "ÜP-000071" }],
};
const chainRoot = {
  ref: "d:90", role: "demand", main: "Talep", type: "Kesin sipariş", no: "SO-1027", material: { id: 5, code: "MAM-001", name: "Pompa gövdesi", level: "Nihai ürün" },
  quantity: 8, uom: "AD", periods: ["H49 2026"], has_left: false, has_right: false,
};

function backend() {
  const sent: Sent[] = [];
  const keep = (reply: (body: Record<string, unknown>, method: string, url: string) => unknown) => (url: string, init?: RequestInit): Reply => {
    const body = init?.body ? JSON.parse(String(init.body)) as Record<string, unknown> : {};
    sent.push({ url, method: init?.method ?? "GET", body });
    return { body: reply(body, init?.method ?? "GET", url) };
  };
  const scopeOf = (url: string) => new URLSearchParams(url.split("?")[1] ?? "").get("scope") ?? "";
  mockApi({
    "/api/data-versions/current": { body: DATA_VERSION },
    [`/api/${DM}/gantt/rows`]: keep(() => ({ rows: MATERIALS, truncated: false })),
    [`/api/${DM}/gantt`]: { body: { sources: SOURCES, standard: MAP } },
    [`/api/${MP}/gantt`]: keep(() => ({ boxes: BOXES, periods: PERIODS, today: "2026-11-28", outside: 0, truncated: false, no_plan: false })),
    ...Object.fromEntries([DM, MP, PD, DF, CU, PR, PG].flatMap((name) => [
      [`/api/${name}/columns`, { body: { chunk_size: 100, columns: COLUMNS[name], export: EXPORT, relations: [], scenario_list: true } }],
      [`/api/${name}/views`, keep((_b, _m, url) => ({ views: [], default_view_id: null, presets: PRESETS[scopeOf(url)] ?? [], can_edit_presets: false }))],
      [`/api/${name}/values`, { body: [] }],
      [`/api/${name}/query`, keep(() => ({ rows: ROWS[name], offset: 0, filtered: ROWS[name].length, total: ROWS[name].length }))]])),
    "/api/plan-flow": keep(() => ({ root: chainRoot })),
  });
  return sent;
}

async function openScreen() {
  const user = userEvent.setup();
  const sent = backend();
  renderApp(PATH, meAs("Key user"));
  await waitFor(() => expect(document.querySelectorAll(".sc-gantt-box").length).toBeGreaterThan(0), { timeout: 5000 });
  return { user, sent };
}
const queries = (sent: Sent[], list: string) => sent.filter((s) => s.url.startsWith(`/api/${list}/query`));
const lastQuery = (sent: Sent[], list: string) => queries(sent, list).at(-1);
const detail = () => document.querySelector<HTMLElement>(".sc-md-detail");
const detailTab = (name: string) => within(detail()!).getByRole("radio", { name });
const tab = (name: string) => within(screen.getByRole("radiogroup", { name: "Talep karşılama sekmeleri" })).getByRole("radio", { name });
const boxes = () => [...document.querySelectorAll<HTMLElement>(".sc-gantt-box")];

describe("Talep karşılama", () => {
  it("Karşılama haritası: kutuda Zamanında / Geciken / Talep (ayraç \"/\"), boş kutu çizilmez; görünümler karsilama-haritasi kapsamında", async () => {
    const { sent } = await openScreen();
    expect(screen.getByRole("heading", { name: "Talep karşılama" })).toBeInTheDocument();
    expect(within(screen.getByRole("radiogroup", { name: "Talep karşılama sekmeleri" })).getAllByRole("radio").map((r) => r.textContent))
      .toEqual(["Karşılama haritası", "Sipariş", "Tahmin", "Müşteri", "Proje"]);
    expect(boxes()).toHaveLength(2);
    expect(boxes()[1].textContent).toBe("12 / 1 / 50");
    expect(sent.some((s) => s.url.startsWith(`/api/${DM}/views`) && s.url.includes("scope=karsilama-haritasi"))).toBe(true);
  });

  it("haritadan Detayı göster: Karşılama detayı malzeme ve karşılama dönemiyle; Ctrl + tık dönem ekler; Pegging kök talebe süzülür, Ağaç varsayılan", async () => {
    const { user, sent } = await openScreen();
    fireEvent.contextMenu(boxes()[0]);
    await user.click(within(await screen.findByRole("menu", { name: "Kutu işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toBeTruthy());
    expect(within(detail()!).getAllByRole("radio").map((r) => r.textContent)).toEqual(["Karşılama detayı", "Pegging"]);
    await waitFor(() => expect(lastQuery(sent, DF)!.body.filters).toEqual([
      { field: "MaterialId", op: "eq", value: 5 }, { field: "PeriodKey", op: "in", values: [PERIODS[0].start] }]));
    await user.keyboard("{Control>}");
    await user.click(boxes()[1]);
    await user.keyboard("{/Control}");
    await waitFor(() => expect(detail()).toHaveAccessibleName("MAM-001 · Pompa gövdesi · 2 dönem"));
    await user.click(detailTab("Pegging"));
    await waitFor(() => expect(lastQuery(sent, PG)?.body.filters).toEqual([{ field: "PlannedDemandId", op: "in", values: ["71", "73"] }]));
    expect(sent.some((s) => s.url.startsWith(`/api/${PG}/views`) && s.url.includes("scope=talep-pegging"))).toBe(true);
    // kök talepler karşılama satırlarından, parça büyüklüğünde (ListChunkSize) okunur
    expect(queries(sent, DF).filter((s) => JSON.stringify(s.body.fields) === '["PlannedDemandId"]').every((s) => s.body.limit === 100)).toBe(true);
    // pegging satırında, hangi ekranda olursa olsun, "Pegging zincirini göster" (K-216 madde 11 c)
    fireEvent.contextMenu(await within(detail()!).findByText("ÜP-000071"));
    await user.click(within(await screen.findByRole("menu", { name: "ÜP-000071 işlemleri" })).getByRole("menuitem", { name: "Pegging zincirini göster" }));
    await screen.findByRole("dialog", { name: "Pegging zinciri" });
    expect([...sent].reverse().find((s) => s.url.startsWith("/api/plan-flow"))!.body).toMatchObject({ start: { kind: "pegging", id: 77 }, depth: 1 });
  });

  it("Sipariş: taban filtresi sipariş türleri; Detayı göster talebin karşılamaları; Pegging zinciri yalnız karşılaması olan talepte, demand başlangıcıyla", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Sipariş"));
    const row = await screen.findByText("SO-1027");
    await waitFor(() => expect(lastQuery(sent, PD)!.body.filters).toEqual([{ field: "DemandType", op: "in", values: ["Kesin sipariş", "Teklif", "Beklemedeki sipariş"] }]));
    expect(sent.some((s) => s.url.startsWith(`/api/${PD}/views`) && s.url.includes("scope=talep-siparis"))).toBe(true);
    fireEvent.contextMenu(screen.getByText("SO-1040"));
    let menu = await screen.findByRole("menu", { name: "SO-1040 / 1 işlemleri" });
    expect(within(menu).queryByRole("menuitem", { name: "Pegging zincirini göster" })).toBeNull();
    await user.keyboard("{Escape}");
    fireEvent.contextMenu(row);
    menu = await screen.findByRole("menu", { name: "SO-1027 / 1 işlemleri" });
    await user.click(within(menu).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("SO-1027 / 1"));
    await waitFor(() => expect(lastQuery(sent, DF)!.body.filters).toEqual([{ field: "PlannedDemandId", op: "eq", value: 71 }]));
    fireEvent.contextMenu(row);
    await user.click(within(await screen.findByRole("menu", { name: "SO-1027 / 1 işlemleri" })).getByRole("menuitem", { name: "Pegging zincirini göster" }));
    await screen.findByRole("dialog", { name: "Pegging zinciri" });
    expect([...sent].reverse().find((s) => s.url.startsWith("/api/plan-flow"))!.body).toMatchObject({ start: { kind: "demand", id: 71 }, depth: 1 });
  });

  it("Tahmin: taban filtresi Tahmin, kendi kapsamında; Müşteri'den Detayı göster: Siparişler · Tahminler müşteri filtresiyle", async () => {
    const { user, sent } = await openScreen();
    await user.click(tab("Tahmin"));
    await waitFor(() => expect(lastQuery(sent, PD)!.body.filters).toEqual([{ field: "DemandType", op: "in", values: ["Tahmin"] }]));
    expect(sent.some((s) => s.url.startsWith(`/api/${PD}/views`) && s.url.includes("scope=talep-tahmin"))).toBe(true);
    await user.click(tab("Müşteri"));
    fireEvent.contextMenu(await screen.findByText("MUS-A"));
    await user.click(within(await screen.findByRole("menu", { name: "MUS-A işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("MUS-A · Anka"));
    expect(within(detail()!).getAllByRole("radio").map((r) => r.textContent)).toEqual(["Siparişler", "Tahminler"]);
    await waitFor(() => expect(lastQuery(sent, PD)!.body.filters).toEqual([
      { field: "CustomerId", op: "eq", value: 3 }, { field: "DemandType", op: "in", values: ["Kesin sipariş", "Teklif", "Beklemedeki sipariş"] }]));
    await user.click(detailTab("Tahminler"));
    await waitFor(() => expect(lastQuery(sent, PD)!.body.filters).toEqual([{ field: "CustomerId", op: "eq", value: 3 }, { field: "DemandType", op: "in", values: ["Tahmin"] }]));
    await user.click(tab("Proje"));
    expect(await screen.findByText("PRJ-07")).toBeInTheDocument();
  });
});
