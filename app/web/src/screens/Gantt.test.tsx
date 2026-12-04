// Gantt çalışma alanı (K-208, K-213; GanttWorkspace): Planlama › Gantt ekranı K-213 ile kalktı; bileşen Kaynak doluluk › Isı haritası üzerinden
// denenir (görünümler `?scope=kaynak-doluluk`; hazır görünüm gelmezse Standart Gantt). Kilitsiz açılış (K-207), Gantt geçişi ⚙ menüsünde; şeridin
// sağında yakınlaştırma, odak ve huni, tablo düğmelerinde Açıklama ve PNG; tıklama davranışı (tek tık seçer, sağ tıkta "Detayı göster" ekranın
// detayını açar, açıkken tek tık içeriği değiştirir, çift tık bir şey yapmaz, ✕ ve Esc kapatır, seçim kalır); çoklu seçim (Ctrl + tık, satır başlığı;
// seçim tek satırda; K-213 madde 12) ve detayın yalnız değişen sekmeyi yenilemesi; huni (dönem filtresi; alan filtresinde
// alan adı ve "‹"); ayar paneli (bölümler kapalı, satır sütunları, Başlangıç ve Bitiş, alan başına yazı kalınlığı, görünüm "değişti" ve Farklı
// kaydet); odak (aynı malzeme, İlişkili ve oklar); sürükle-bırak kapalı; PNG (iz ve dosya); notlar, eski adreslerin yönlenmesi, End user okur.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { col, useTableTestSetup } from "../table/testBackend";
import { DATA_VERSION, meAs, mockApi, renderApp, type Reply } from "../test/helpers";
import type { GanttConfig } from "../ui/gantt/ganttModel";
import { CL, CL_BOXES, CL_COLUMNS, GP, GP_BOXES, GP_COLUMNS, GROUP, HEAT, PERIODS, SOURCES } from "../ui/gantt/testGantt";

// "Tümünü indir" (1,5 kat) sınırı aşmış gibi döner: 2 satırdan 1'i sığdı
vi.mock("../ui/gantt/ganttImage", () => ({
  ganttPng: vi.fn(async (_shot: unknown, title: string, scale?: number) => ({ blob: new Blob([title], { type: "image/png" }), shown: scale === 1.5 ? 1 : 2, total: 2 })),
}));

useTableTestSetup();

const PATH = "/planlama/kaynak-doluluk";
const EXPORT = { title: "Liste", file_slug: "liste", sync_max_rows: 10000, max_rows: 500000, file_hours: 24 };
const GROUP_COLUMNS = [col("Code", "Kaynak grubu kodu", "text", "text"), col("Name", "Kaynak grubu adı", "text", "text")];
const GROUPS = [{ Id: 1, Code: "ISL5", Name: "Isıl işlem" }, { Id: 2, Code: "CG-MON", Name: "Montaj" }];
const PERIOD_ROWS = [{ Id: 1, ResourceGroupId: 1, ResourceGroupCode: "ISL5", Period: "H48 2026", PeriodStart: "2026-11-27", PeriodEnd: "2026-11-29", Capacity: 100, Load: 130.4 }];
const LOAD_ROWS = [{ Id: 1, SupplyNo: "ÜP-0001", Source: "Plan", MaterialCode: "YM-001", MaterialName: "Gövde", ProductionQuantity: 40, CapacityUsage: 12.5, PeriodStart: "2026-11-27", IsFixed: true, IsManual: false }];
type Sent = { url: string; method: string; body: Record<string, unknown> };

function backend(extra: Record<string, unknown> = {}, standard: GanttConfig = HEAT) {
  const sent: Sent[] = [];
  const keep = (reply: (body: Record<string, unknown>, method: string) => unknown) => (url: string, init?: RequestInit): Reply => {
    const body = init?.body ? JSON.parse(String(init.body)) as Record<string, unknown> : {};
    const method = init?.method ?? "GET";
    sent.push({ url, method, body });
    return { body: reply(body, method) };
  };
  const boxes = (list: typeof GP_BOXES) => keep((body) => ({
    boxes: body.rows ? list.filter((b) => (body.rows as number[]).includes(b.row)) : list, periods: PERIODS, today: "2026-11-28", outside: 0, truncated: false, no_plan: false, ...extra }));
  mockApi({
    "/api/data-versions/current": { body: DATA_VERSION },
    "/api/master-resource-group/columns": { body: { chunk_size: 100, columns: GROUP_COLUMNS, export: EXPORT } },
    "/api/master-resource-group/query": { body: { rows: GROUPS, filtered: 2, total: 2 } },
    "/api/master-resource-group/values": { body: [{ value: "ISL5", count: 1 }, { value: "CG-MON", count: 1 }] },
    "/api/master-resource-group/views": keep((body, method) => (method === "POST"
      ? { id: 7, name: body.name, owner_user_id: 1, owner_name: "Ad", is_shared: false, is_owner: true, updated_at: "2026-11-28T10:00:00+00:00", definition: body.definition, warnings: [] }
      : { views: [], default_view_id: null })),
    "/api/master-resource-group/gantt/rows": keep((body) => ({
      rows: (body.filters as unknown[]).length ? GROUPS.slice(0, 1) : (body.sort as { dir: string }[])[0]?.dir === "desc" ? [...GROUPS].reverse() : GROUPS, truncated: false })),
    "/api/master-resource-group/gantt/related": keep((body) => ({ related: body.id === 1 ? [{ source: CL, id: 4, direction: "up" }, { source: CL, id: 5, direction: "down" }] : [] })),
    "/api/master-resource-group/gantt/export-log": keep(() => ({ file_name: "gantt-kaynak-grubu-2026-11-28.png" })),
    "/api/master-resource-group/gantt": { body: { sources: SOURCES, standard } },
    [`/api/${GP}/columns`]: { body: { chunk_size: 100, columns: GP_COLUMNS, export: EXPORT } },
    [`/api/${GP}/gantt`]: boxes(GP_BOXES),
    [`/api/${CL}/columns`]: { body: { chunk_size: 100, columns: CL_COLUMNS, export: EXPORT, relations: [] } },
    [`/api/${CL}/gantt`]: boxes(CL_BOXES),
    [`/api/${CL}/query`]: keep(() => ({ rows: LOAD_ROWS, filtered: 1, total: 5 })),
    [`/api/${CL}/views`]: { body: { views: [], default_view_id: null } },
    [`/api/${GP}/views`]: keep(() => ({ views: [], default_view_id: null })),
    [`/api/${GP}/query`]: keep(() => ({ rows: PERIOD_ROWS, filtered: 1, total: 1 })),
    ...Object.fromEntries(["capacity-downtime", "capacity-work-patterns"].flatMap((name) => [
      [`/api/${name}/columns`, { body: { chunk_size: 100, columns: [col("Code", "Kod", "text", "list")], relations: [], scenario_list: true, export: EXPORT } }],
      [`/api/${name}/views`, { body: { views: [], default_view_id: null } }],
      [`/api/${name}/query`, keep(() => ({ rows: [], offset: 0, filtered: 0, total: 0 }))]])),
  });
  return sent;
}

async function openScreen(opts: { role?: string; extra?: Record<string, unknown>; standard?: GanttConfig; path?: string; wait?: string } = {}) {
  const user = userEvent.setup();
  const sent = backend(opts.extra, opts.standard);
  const view = renderApp(opts.path ?? PATH, meAs(opts.role ?? "Key user"));
  if (opts.wait) await screen.findByRole("button", { name: new RegExp(`No: ${opts.wait}`) }, { timeout: 5000 });
  else await screen.findByText("%130,4", {}, { timeout: 5000 });
  return { user, sent, view };
}
const last = (sent: Sent[], path: string, method?: string) => [...sent].reverse().find((s) => s.url.startsWith(path) && (!method || s.method === method))!;
const rowTitles = () => [...document.querySelectorAll(".sc-gantt-rh-title")].map((e) => e.textContent);
const detail = () => document.querySelector<HTMLElement>(".sc-md-detail");
const box = (text: RegExp) => screen.getByRole("button", { name: text });
const load = (no: string) => screen.getByRole("button", { name: new RegExp(`No: ${no}`) });
const dirty = () => screen.queryByRole("img", { name: "Kaydedilmemiş değişiklik" });
async function settings(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
  return screen.getByRole("menu", { name: "Tablo ayarları" });
}
async function openPanel(user: ReturnType<typeof userEvent.setup>) {
  await user.click(within(await settings(user)).getByRole("menuitem", { name: "Gantt ayarları" }));
  return screen.getByRole("complementary", { name: "Gantt ayarları" });
}

describe("Gantt çalışma alanı (Kaynak doluluk › Isı haritası)", () => {
  it("kilitsiz açılır; Standart Gantt kipindedir; görünümler ayrı kapsamda; kutu isteği satır listesini, Başlangıç ve Bitiş'i ve ayarın alanlarını taşır", async () => {
    const { sent, user } = await openScreen();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Kaynak doluluk");
    expect(rowTitles()).toEqual(["ISL5", "CG-MON"]);
    expect(last(sent, "/api/master-resource-group/views").url).toContain("scope=kaynak-doluluk");
    expect(last(sent, "/api/master-resource-group/gantt/rows").body).toMatchObject({ scenario_id: 1, fields: ["Code", "Name"], filters: [] });
    const req = last(sent, `/api/${GP}/gantt`).body;
    expect(req).toMatchObject({ scenario_id: 1, row_list: "master-resource-group", start_field: "PeriodStart", end_field: null });
    expect(req.fields).toEqual(["Utilization", "Capacity", "Overtime", "Load", "UtilizationWithOvertime", "FreeCapacity", "Overload"]);
    expect(req.rows).toBeUndefined();                              // filtre yok: bütün satırların kutuları
    expect(dirty()).toBeNull();
    const menu = await settings(user);
    expect(within(menu).getByRole("menuitemcheckbox", { name: "Gantt görünümü" })).toHaveAttribute("aria-checked", "true");
    expect(screen.queryByRole("button", { name: "Gantt" })).toBeNull();          // ayrı geçiş düğmesi yok
    expect(screen.queryByRole("combobox", { name: "Odak" })).toBeNull();        // ayarda odak seçeneği yoksa odak seçimi yok
    expect(document.body.textContent).not.toMatch(/K-\d+/);
  });

  it("şerit: yakınlaştırma, odak ve huni görünüm seçiminin solunda; Açıklama ve PNG tablo düğmelerinde Grafik'ten sonra, ⚙ en sonda; Grupla, Alanlar ve Detay yok", async () => {
    await openScreen({ standard: GROUP, wait: "WO-5012" });
    const tools = document.querySelector<HTMLElement>(".sc-table-tools")!;
    const order = [...tools.querySelectorAll<HTMLElement>(".sc-gantt-tools, .sc-viewbar-select, button[aria-label], select[aria-label='Odak']")]
      .map((e) => (e.classList.contains("sc-gantt-tools") ? "yakınlaştırma" : e.getAttribute("aria-label")))
      .filter((n) => ["yakınlaştırma", "Odak", "Filtre", "Görünüm", "Grafik", "Açıklama", "Görsel (PNG) indir", "Tablo ayarları"].includes(n ?? ""));
    expect(order).toEqual(["yakınlaştırma", "Odak", "Filtre", "Görünüm", "Grafik", "Açıklama", "Görsel (PNG) indir", "Tablo ayarları"]);
    // İlişkili odağının adı kaynaktan (Kapasite yükleri: İlişkili üretimler)
    expect(within(screen.getByRole("combobox", { name: "Odak" })).getAllByRole("option").map((o) => o.textContent))
      .toEqual(["Odak yok", "Aynı malzeme", "İlişkili üretimler", "Aynı alokasyon anahtarı"]);
    for (const name of [/^Grupla/, /^Alanlar/, /^Detay/]) expect(within(tools).queryByRole("button", { name })).toBeNull();
  });

  it("⚙ › Gantt görünümü tabloya döner ve geri gelir; kapatmak görünümü değiştirir", async () => {
    const { user } = await openScreen();
    await user.click(within(await settings(user)).getByRole("menuitemcheckbox", { name: "Gantt görünümü" }));
    expect(document.querySelector(".sc-gantt")).toBeNull();
    for (const name of ["Uzaklaştır", "Filtre", "Açıklama", "Görsel (PNG) indir"]) expect(screen.queryByRole("button", { name })).toBeNull();
    for (const name of [/^Grupla/, /^Alanlar/]) expect(screen.getByRole("button", { name })).toBeInTheDocument();   // tabloda kalır
    expect(await screen.findByText("Isıl işlem")).toBeInTheDocument();
    expect(dirty()).toBeInTheDocument();
    await user.click(within(await settings(user)).getByRole("menuitemcheckbox", { name: "Gantt görünümü" }));
    expect(await screen.findByText("%130,4")).toBeInTheDocument();
    expect(dirty()).toBeNull();
  });

  it("tek tık seçer, alt bölmeyi açmaz; sağ tık › Detayı göster ekranın detayını açar; açıkken tek tık içeriği değiştirir; ✕ kapatır, seçim kalır; Esc de kapatır", async () => {
    const { user, sent } = await openScreen();
    const showDetail = async (text: RegExp) => {
      fireEvent.contextMenu(box(text));
      await user.click(within(await screen.findByRole("menu", { name: "Kutu işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    };
    await user.click(box(/Doluluk: %130,4/));
    expect(box(/Doluluk: %130,4/)).toHaveClass("is-picked");
    expect(detail()).toBeNull();
    await showDetail(/Doluluk: %130,4/);
    await waitFor(() => expect(detail()).toBeTruthy());
    expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · H48 2026");
    const tabs = within(detail()!).getAllByRole("radio");
    expect(tabs.map((t) => t.textContent)).toEqual(["Grafik", "Dönem özeti", "Planlı işler", "Duruşlar", "Çalışma düzeni"]);
    await waitFor(() => expect(last(sent, `/api/${GP}/views`).url).toContain("scope=doluluk-grafik"));
    await waitFor(() => expect(last(sent, `/api/${GP}/query`).body.filters).toEqual(expect.arrayContaining([{ field: "ResourceGroupCode", op: "in", values: ["ISL5"] }])));
    // aynı grupta seçim değişince Grafik yeniden okunmaz (detay yalnız içeriği değişen sekmeyi yeniler, K-213 madde 12)
    const chartReads = sent.filter((s) => s.url.startsWith(`/api/${GP}/`)).length;
    await user.click(box(/Doluluk: %95,0/));
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · H49 2026"));
    expect(sent.filter((s) => s.url.startsWith(`/api/${GP}/`)).length).toBe(chartReads);
    await user.click(within(detail()!).getByRole("radio", { name: "Planlı işler" }));
    expect(await within(detail()!).findByText("ÜP-0001")).toBeInTheDocument();
    expect(last(sent, `/api/${CL}/query`).body.filters).toEqual([
      { field: "ResourceGroupId", op: "eq", value: 1 }, { field: "PeriodKey", op: "in", values: ["2026-11-30"] }]);
    await user.click(within(detail()!).getByRole("button", { name: "Kapat" }));
    await waitFor(() => expect(detail()).toBeNull());
    expect(box(/Doluluk: %95,0/)).toHaveClass("is-picked");
    await showDetail(/Doluluk: %95,0/);
    await waitFor(() => expect(detail()).toBeTruthy());
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(detail()).toBeNull());
  });

  it("çoklu seçim: Ctrl + tık dönem ekler ve çıkarır; satır başlığı grubun bütün dönemleri (Planlı işler filtresiz); başka satır seçimi o gruba taşır", async () => {
    const { user, sent } = await openScreen();
    const head = (code: string) => screen.getByRole("button", { name: `${code} satırını seç` });
    const picked = () => [...document.querySelectorAll<HTMLElement>(".sc-gantt-box.is-picked")].map((b) => b.getAttribute("aria-label")!.match(/%[\d,]+/)?.[0]);
    await user.click(box(/Doluluk: %130,4/));
    fireEvent.click(box(/Doluluk: %75,0/), { ctrlKey: true });
    expect(picked()).toEqual(["%130,4", "%75,0"]);
    fireEvent.contextMenu(box(/Doluluk: %75,0/));                                  // seçili kutuya sağ tık seçimi korur
    await user.click(within(await screen.findByRole("menu", { name: "Kutu işlemleri" })).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · 2 dönem"));
    await user.click(within(detail()!).getByRole("radio", { name: "Planlı işler" }));
    await waitFor(() => expect(last(sent, `/api/${CL}/query`).body.filters).toEqual([
      { field: "ResourceGroupId", op: "eq", value: 1 }, { field: "PeriodKey", op: "in", values: ["2026-11-27", "2026-12-07"] }]));
    fireEvent.click(box(/Doluluk: %95,0/), { ctrlKey: true });                     // ekler: üç dönem
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · 3 dönem"));
    fireEvent.click(box(/Doluluk: %130,4/), { ctrlKey: true });                    // çıkarır
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · 2 dönem"));
    expect(picked()).toEqual(["%95,0", "%75,0"]);
    await waitFor(() => expect(last(sent, `/api/${CL}/query`).body.filters).toEqual([
      { field: "ResourceGroupId", op: "eq", value: 1 }, { field: "PeriodKey", op: "in", values: ["2026-11-30", "2026-12-07"] }]));
    await user.click(head("ISL5"));                                                 // satırın tamamı: filtresiz
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem"));
    expect(head("ISL5")).toHaveAttribute("aria-pressed", "true");
    expect(picked()).toHaveLength(4);
    await waitFor(() => expect(last(sent, `/api/${CL}/query`).body.filters).toEqual([{ field: "ResourceGroupId", op: "eq", value: 1 }]));
    fireEvent.click(box(/Doluluk: %100,0/), { ctrlKey: true });                    // başka satır: seçim o gruba geçer, detay yeni grupla
    await waitFor(() => expect(detail()).toHaveAccessibleName("CG-MON · Montaj · Oca 2027"));
    expect(picked()).toEqual(["%100,0"]);
    expect(head("ISL5")).toHaveAttribute("aria-pressed", "false");
    await waitFor(() => expect(last(sent, `/api/${CL}/query`).body.filters).toEqual([
      { field: "ResourceGroupId", op: "eq", value: 2 }, { field: "PeriodKey", op: "in", values: ["2027-01-01"] }]));
    fireEvent.contextMenu(head("CG-MON"));                                          // satır başlığının sağ tık menüsü
    const menu = await screen.findByRole("menu", { name: "Satır işlemleri" });
    expect(within(menu).getAllByRole("menuitem").map((m) => m.textContent)).toEqual(["Detayı göster"]);
    expect(head("CG-MON")).toHaveAttribute("aria-pressed", "true");
  });

  it("sağ tık menüsünde tek öğe \"Detayı göster\"; çift tık bir şey yapmaz", async () => {
    const { user } = await openScreen();
    await user.dblClick(box(/Doluluk: %75,0/));
    expect(detail()).toBeNull();
    fireEvent.contextMenu(box(/Doluluk: %45,0/));
    const menu = await screen.findByRole("menu", { name: "Kutu işlemleri" });
    expect(within(menu).getAllByRole("menuitem").map((m) => m.textContent)).toEqual(["Detayı göster"]);
    await user.click(within(menu).getByRole("menuitem", { name: "Detayı göster" }));
    await waitFor(() => expect(detail()).toHaveAccessibleName("ISL5 · Isıl işlem · Oca 2027"));
  });

  it("huni: açıklama satırı yok; dönem filtresi yalnız Gantt'a (çip, değişti); alan filtresinde pencerenin başında alan adı ve listeye dönüş", async () => {
    const { user, sent } = await openScreen();
    await user.click(screen.getByRole("button", { name: "Filtre" }));
    const pop = screen.getByRole("dialog", { name: "Gantt filtresi" });
    expect(pop.querySelectorAll("p.sc-muted")).toHaveLength(0);
    await user.selectOptions(within(pop).getByLabelText("Başlangıç dönemi"), "2");
    await user.selectOptions(within(pop).getByLabelText("Bitiş dönemi"), "3");
    expect([...document.querySelectorAll(".sc-gantt-th")].map((e) => e.textContent)).toEqual(["H49 · 30.11", "H50 · 07.12"]);
    expect(screen.getByTestId("gantt-period-chip")).toHaveTextContent("Dönem: H49 · 30.11 – H50 · 07.12");
    expect(dirty()).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dönem filtresini kaldır" }));
    expect(document.querySelectorAll(".sc-gantt-th")).toHaveLength(4);
    await user.click(screen.getByRole("button", { name: "Filtre" }));
    await user.click(within(screen.getByRole("dialog", { name: "Gantt filtresi" })).getByRole("button", { name: "Alan filtresi ekle" }));
    await user.click(within(screen.getByRole("dialog", { name: "Alan filtresi ekle" })).getByRole("button", { name: /Kaynak grubu kodu/ }));
    const field = screen.getByRole("dialog", { name: "Gantt filtresi" });
    expect(within(field).getByRole("heading", { name: "Kaynak grubu kodu" })).toBeInTheDocument();
    await user.click(within(field).getByRole("button", { name: "Alan listesine dön" }));
    expect(within(screen.getByRole("dialog", { name: "Gantt filtresi" })).getByLabelText("Başlangıç dönemi")).toBeInTheDocument();
    expect(sent.filter((s) => s.url.includes("/gantt/rows")).length).toBeGreaterThan(0);
  });

  it("ayar paneli: bölümler kapalı açılır; hazır ayar bölümü yok; satır sütunu eklenir; alan başına yazı kalınlığı anında; Farklı kaydet kapsamlı görünüme yazar", async () => {
    const { user, sent } = await openScreen({ role: "System owner" });
    const panel = await openPanel(user);
    const heads = within(panel).getAllByRole("button", { expanded: false }).map((b) => b.textContent);
    expect(heads).toEqual(expect.arrayContaining(["Satır1", "Bölmeler", "Odak", "Kutu eksenleri1"]));
    expect(within(panel).queryByRole("button", { expanded: true })).toBeNull();
    expect(within(panel).queryByText("Hazır ayar")).toBeNull();
    expect(panel.querySelectorAll("p.sc-muted")).toHaveLength(0);                       // panelde açıklama metni yok
    await user.click(within(panel).getByRole("button", { name: /Satır/ }));
    await user.click(within(panel).getByRole("button", { name: "Sütun ekle" }));
    await waitFor(() => expect([...document.querySelectorAll(".sc-gantt-corner .sc-gantt-rh-cell")].map((e) => e.textContent))
      .toEqual(["Kaynak grubu kodu", "Kaynak grubu adı"]));
    await user.click(within(panel).getByRole("button", { name: /Kutu eksenleri/ }));
    await user.click(within(panel).getByRole("button", { name: "1. Kaynak grubu × dönem (plan)" }));
    expect(within(panel).getByLabelText("Başlangıç")).toHaveValue("PeriodStart");
    expect(within(panel).getByLabelText("Bitiş")).toHaveValue("");
    expect(within(panel).queryByLabelText("Bölme")).toBeNull();                         // tek eksende bölme ve genişlik yok
    const before = sent.filter((s) => s.url.startsWith(`/api/${GP}/gantt`)).length;
    await user.click(within(within(panel).getByRole("radiogroup", { name: "Doluluk: yazı kalınlığı" })).getByRole("radio", { name: "Kalın" }));
    await waitFor(() => expect(document.querySelector<HTMLElement>(".sc-gantt-box-text > span")!.style.fontWeight).toBe("600"));
    expect(sent.filter((s) => s.url.startsWith(`/api/${GP}/gantt`)).length).toBe(before);   // görünüş ayarı yeniden istek atmaz
    expect(dirty()).toBeInTheDocument();
    await user.click(within(await settings(user)).getByRole("menuitem", { name: "Farklı kaydet" }));
    const dialog = screen.getByRole("dialog", { name: "Farklı kaydet" });
    await user.type(within(dialog).getByLabelText(/Görünüm adı/), "Benim Gantt'ım");
    await user.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(last(sent, "/api/master-resource-group/views", "POST")).toBeTruthy());
    const post = last(sent, "/api/master-resource-group/views", "POST");
    expect(post.url).toContain("scope=kaynak-doluluk");
    const gantt = (post.body.definition as { gantt: GanttConfig & { open: boolean } }).gantt;
    expect(gantt.open).toBe(true);
    expect(gantt.axes[0].weights).toEqual({ Utilization: "bold" });
    expect(gantt.row.columns.map((c) => c.field)).toEqual(["Code", "Name"]);
  });

  it("odak Aynı malzeme: tek tık seçer ve odağı uygular (aynı malzeme belirgin, öteki soluk; odak alanı olmayan kutu etkilenmez)", async () => {
    const { user } = await openScreen({ standard: GROUP, wait: "WO-5012" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Odak" }), "material");
    await user.click(load("WO-5012"));
    const loads = [...document.querySelectorAll<HTMLElement>(".sc-gantt-row[data-row='1'] .sc-gantt-box:not(.is-fill)")];
    await waitFor(() => expect(loads.map((b) => b.classList.contains("is-dim"))).toEqual([false, false, false, true]));
    expect(document.querySelectorAll(".sc-gantt-box.is-fill.is-dim")).toHaveLength(0);
    expect(detail()).toBeNull();
  });

  it("odak İlişkili (pegging): bağlı kayıtlar sunucudan; oklar çizilir, bağlı olmayan soluk", async () => {
    const { user, sent } = await openScreen({ standard: GROUP, wait: "WO-5012" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Odak" }), "pegging");
    await user.click(load("ÜP-0001"));
    await waitFor(() => expect(last(sent, "/api/master-resource-group/gantt/related")?.body).toEqual({ scenario_id: 1, source: CL, id: 1 }));
    await waitFor(() => expect(screen.getByTestId("gantt-arrows").querySelectorAll("path[marker-end]")).toHaveLength(2));
    const dimmed = [...document.querySelectorAll<HTMLElement>(".sc-gantt-box.is-dim")].map((b) => b.textContent);
    expect(dimmed).toEqual(["WO-5012 · YM-001", "ÜP-0002 · YM-001"]);
  });

  it("sürükle-bırak kapalı: olayı karşılayan ekran yok (8.7 ve 8.8'de açılır); izinli eksende de kutu tutulmaz, imleç değişmez, şerit çıkmaz", async () => {
    const { sent } = await openScreen({ standard: GROUP, wait: "WO-5012" });
    const grid = screen.getByTestId("gantt-grid");
    grid.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1000, bottom: 600, width: 1000, height: 600, x: 0, y: 0, toJSON: () => ({}) });
    expect(document.querySelectorAll(".sc-gantt-box.is-draggable, .sc-gantt-box.is-locked")).toHaveLength(0);
    const before = sent.length;
    fireEvent.mouseDown(load("WO-5012"), { button: 0, clientX: 13 * 16 });
    fireEvent.mouseMove(document, { clientX: 13 * 36 });
    expect(document.querySelector(".sc-gantt-drop")).toBeNull();
    fireEvent.mouseUp(document);
    expect(screen.queryByText(/taşındı/)).toBeNull();
    expect(sent.slice(before)).toEqual([]);
  });

  it("PNG menüsü: Ekranda görüneni (2 kat) ve Tümünü (1,5 kat) indir; iz yazılır; sınırı aşan görsel kısmi iner (izde partial), şerit çıkmaz", async () => {
    Object.assign(URL, { createObjectURL: vi.fn(() => "blob:x"), revokeObjectURL: vi.fn() });
    const { user, sent } = await openScreen();
    Object.defineProperty(screen.getByTestId("gantt-grid"), "clientHeight", { configurable: true, value: 500 });
    const { ganttPng } = await import("../ui/gantt/ganttImage");
    const pick = async (name: string) => {
      await user.click(screen.getByRole("button", { name: "Görsel (PNG) indir" }));
      const menu = await screen.findByRole("menu", { name: "Görsel (PNG) indir" });
      expect(within(menu).getAllByRole("menuitem").map((m) => m.textContent)).toEqual(["Ekranda görüneni indir", "Tümünü indir"]);
      const calls = vi.mocked(ganttPng).mock.calls.length;
      await user.click(within(menu).getByRole("menuitem", { name }));
      await waitFor(() => expect(vi.mocked(ganttPng).mock.calls.length).toBe(calls + 1));
      return vi.mocked(ganttPng).mock.calls.at(-1)!;
    };
    const visible = await pick("Ekranda görüneni indir");
    expect(visible[1]).toBe("Kaynak doluluk · Isı haritası · Kaynak grubu · Baz");
    expect(visible[2]).toBe(2);
    await waitFor(() => expect(last(sent, "/api/master-resource-group/gantt/export-log", "POST")?.body).toEqual({ partial: false }));
    const all = await pick("Tümünü indir");
    expect(all[2]).toBe(1.5);
    expect((all[0] as { width: number }).width).toBeGreaterThan((visible[0] as { width: number }).width);   // kaydırmadan bağımsız bütün genişlik
    await waitFor(() => expect(last(sent, "/api/master-resource-group/gantt/export-log", "POST")?.body).toEqual({ partial: true }));   // 2 satırdan 1'i sığdı
    expect(screen.queryByText(/Görsel sınırı/)).toBeNull();                                      // bilgi şeridi yok (K-213)
    expect(document.querySelector(".sc-alert")).toBeNull();
  });

  it("biten planı olmayan senaryoda ve ufuk dışında kalan kutularda not yazar (açıklama kapalıyken de)", async () => {
    await openScreen({ extra: { no_plan: true, outside: 3 } });
    const legend = screen.getByRole("list", { name: "Açıklama" });
    expect(within(legend).getByText("Bu senaryonun biten planı yok; kutular boş.")).toBeInTheDocument();
    expect(within(legend).getByText("3 kutu plan ufkunun dışında kaldı")).toBeInTheDocument();
  });

  it("eski adresler: \"calisma\"lı adres yeni adrese yönlenir; kalkan Gantt ekranının adresleri ana sayfaya gider", async () => {
    const { view } = await openScreen({ path: "/planlama/calisma/kaynak-doluluk" });
    expect(view.router.state.location.pathname).toBe(PATH);
    for (const path of ["/planlama/gantt", "/planlama/calisma/gantt"]) {
      backend();
      const other = renderApp(path, meAs("Key user"));
      await waitFor(() => expect(other.router.state.location.pathname).toBe("/ana-sayfa"));
      other.unmount();
    }
  });

  it("End user açar ve okur (43 okuma, K-216; 8.4A demo düzeltmesi): görünüm serbest, sekme yönetimi yok", async () => {
    const { user } = await openScreen({ role: "End user" });
    expect(screen.queryByText(/yetkiniz yok/i)).toBeNull();
    expect(document.querySelector(".sc-gantt")).not.toBeNull();
    const menu = await settings(user);
    expect(within(menu).getByRole("menuitem", { name: "Gantt ayarları" })).toBeInTheDocument();
    expect(within(menu).queryByRole("menuitem", { name: /Sekme yönetimi/ })).toBeNull();
  });
});
