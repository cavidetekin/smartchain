// Pano (K-224, docs/12 "Pano"): görünüm kipi (parçalar, ortak filtre kutusu, ⊘ yalnız değer seçiliyken, son seçimin hatırlanması), değer listesi
// parçalardan (boşsa nedeni ipucunda), seçilen değerin bütün parça türlerini süzmesi, çapraz süzme (seçim çipi, ✕), düzenleme kipi (parça formu
// dolu açılır, görünüm listesi türe göre süzülür, "Yeni görünüm", seçimin filtrelediği parçalar, yol seçimi, Kaydet bütün düzeni yazar), sağ tık
// (detay yok; kendi penceresinde açılan komut kalır), End user salt okunur.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { AuthProvider } from "../../auth/AuthContext";
import { userPrefs } from "../../prefs";
import { meAs } from "../../test/helpers";
import { backend, calls, chartData, col, savedView, useTableTestSetup } from "../../table/testBackend";
import type { ListFilter } from "../../table/types";
import type { ScreenTab } from "../../tabs/screenTabs";
import type { PivotData, PivotRequest } from "../../table/pivotModel";
import type { DashboardResponse, PartInput } from "./dashboardApi";
import { Dashboard } from "./Dashboard";

const TAB: ScreenTab = {
  id: 9, key: "sekme-9", area: "Ekran", origin: "Eklenen", product_key: null, product_name: null, type: "Pano", name: "Özet pano", list: null,
  list_title: null, table: null, hidden: false, removed: false, roles: [], fixed_filter: [], detail_path: null,
};
const DEF = { v: 1 as const, columns: [{ field: "Code" }, { field: "MaterialGroup" }], pinned: 0, sort: [], filters: [], group_by: [], aggregates: {}, rules: [] };
const PIVOT = { v: 1 as const, open: true, rows: [{ field: "MaterialGroup", bucket: null }], columns: [], values: [{ id: "v1", field: "SafetyStock", fn: "sum" as const }],
                values_on: "columns" as const, totals: { rows: false, columns: false, subtotals: false }, sort: { by: "label" as const, dir: "asc" as const } };
const CHART = { v: 1 as const, open: true, kind: "xy" as const, layout: "full" as const, height: 0.5, x: { field: "MaterialGroup", bucket: null }, split: null,
                order: "value" as const, limit: 12, series: [{ id: "s1", field: null, fn: "count" as const }] };
const GROUP_COL = col("MaterialGroup", "Malzeme grubu", "text", "list");
type Kind = "Tablo" | "Pivot" | "Grafik" | "Özet kartlar" | "Gantt";
const part = (id: number, title: string, x: number, y: number, type: Kind = "Tablo", extra: object = {}, targets: string[] = []) => ({
  id, type, list: "materials", list_title: "Malzeme listesi", title, x, y, w: 6, h: 4, readable: true, definition: { ...DEF, ...extra }, warnings: [],
  related_columns: [], board: { key: `p${id}`, targets, paths: {} },
});
const FILTERS = [{ seq: 0, table: "core.Material", field: "MaterialGroup", list: "materials", label: "Malzeme grubu", column: GROUP_COL }];
const TWO = (canEdit: boolean): DashboardResponse => ({
  tab: { id: 9, name: "Özet pano", screen: "03" }, can_edit: canEdit,
  parts: [part(1, "Malzemeler", 0, 0, "Tablo", {}, ["p2"]), part(2, "Diğer", 6, 0)],
  filters: FILTERS,
});
const ALL_KINDS = (): DashboardResponse => ({
  tab: { id: 9, name: "Özet pano", screen: "03" }, can_edit: false, filters: FILTERS,
  parts: [part(1, "Tablo parçası", 0, 0), part(2, "Pivot parçası", 6, 0, "Pivot", { pivot: PIVOT }), part(3, "Grafik parçası", 0, 4, "Grafik", { chart: CHART }),
          part(4, "Kart parçası", 6, 4, "Özet kartlar", { cards: [{ id: "c1", title: "Malzeme", field: "Code", fn: "count" }] }), part(5, "Gantt parçası", 0, 8, "Gantt")],
});
const TABLES = [{ group: "Ana veri", lists: [{ name: "materials", title: "Malzeme listesi", table: "core.Material", gantt: false }] }];
const CUSTOMER_PATHS = [
  { field: "MaterialGroup", text: "Malzeme listesi → Satış siparişi → Malzeme", path: { from: "core.Material", steps: [{ column: "MaterialId", dir: "child" as const, to: "core.SalesOrderLine" }] } },
  { field: "MaterialGroup", text: "Malzeme listesi → Tahmin → Malzeme", path: { from: "core.Material", steps: [{ column: "MaterialId", dir: "child" as const, to: "core.Forecast" }] } },
];
const pivotData = (req: PivotRequest): PivotData => ({
  row_fields: [{ field: "MaterialGroup", type: "text", bucket: null }], column_fields: [], columns: [{ key: [], level: 0, total: false }],
  values: req.values.map((v) => ({ id: v.id, fn: "sum", field: v.field ?? null, weight: null, decimals: 0, percent: false, from_unit: false })),
  rows: [{ key: ["Çubuk"], level: 1, total: false, cells: req.values.map(() => [5]) }], offset: 0, row_count: 1, week_start: "Pazartesi",
} as unknown as PivotData);

interface Setup { data?: DashboardResponse; status?: (key: string, i: number) => object; values?: object; views?: NonNullable<Parameters<typeof backend>[0]>["views"];
                 chart?: NonNullable<Parameters<typeof backend>[0]>["chart"] }
function setup(role: string, opts: Setup = {}) {
  const puts: { parts: PartInput[]; filters: unknown[] }[] = [];
  const pivots: { filters: ListFilter[] }[] = [];
  const valueCalls: { parts: { list: string; field: string }[] }[] = [];
  const data = opts.data ?? TWO(role !== "End user" && role !== "Key user");
  const status = opts.status ?? ((key: string) => (key === "p2" ? { status: "uygulanmaz", reason: "Malzeme grubu bu parçanın tablosunda yok." }
    : { status: "doğrudan", field: "MaterialGroup", text: "doğrudan" }));
  backend({ views: opts.views, chart: opts.chart, routes: {
    "/api/dashboards/9/filter-map": (_url, init) => {
      const body = JSON.parse(String(init?.body)) as { parts: { key: string }[]; filters: unknown[]; selects?: { list: string; field: string }[] };
      return { body: {
        parts: body.parts.map((p) => ({ key: p.key, filters: body.filters.map((_, i) => status(p.key, i)) })),
        selects: (body.selects ?? []).map((s) => ({ ...s, parts: Object.fromEntries(body.parts.map((p) => [p.key, p.key === "p3"
          ? { status: "uygulanmaz", reason: "Yol yok" } : { status: "doğrudan", field: s.field, text: "doğrudan" }])) })),
      } };
    },
    "/api/dashboards/9/values": (_url, init) => {
      valueCalls.push(JSON.parse(String(init?.body)));
      return { body: opts.values ?? { values: [{ value: "Çubuk", count: 3 }, { value: "Levha", count: 2 }] } };
    },
    "/api/dashboards/9": (_url, init) => {
      if (init?.method === "PUT") {
        const body = JSON.parse(String(init.body)) as { parts: PartInput[]; filters: unknown[] };
        puts.push(body);
        return { body: { ...data, can_edit: true, parts: body.parts.map((p, i) => ({ ...p, id: 10 + i, list_title: "Malzeme listesi", readable: true, warnings: [], related_columns: [] })) } };
      }
      return { body: data };
    },
    "/api/materials/pivot": (_url, init) => {
      const body = JSON.parse(String(init?.body)) as PivotRequest & { filters: ListFilter[] };
      pivots.push(body);
      return { body: pivotData(body) };
    },
    "/api/materials/gantt": { body: { sources: [], standard: null } },
    "/api/screen-tabs/tables": { body: TABLES },
  } });
  render(<AuthProvider initialMe={meAs(role)}><Dashboard tab={TAB} lead={<span>sekmeler</span>} /></AuthProvider>);
  return { puts, pivots, valueCalls };
}

const partEl = (name: string) => screen.getByRole("region", { name });
const viaOf = (filters: ListFilter[] | undefined) => (filters ?? []).filter((f) => f.op === "via");
const box = () => screen.getByRole("region", { name: "Ortak filtre" });

async function edit(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByRole("region", { name: "Malzemeler" });
  await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
  await user.click(screen.getByRole("menuitem", { name: "Panoyu düzenle" }));
}

describe("Pano", () => {
  useTableTestSetup();

  it("görünüm kipi: ortak filtre kutusu parçaların üstünde; ⊘ yalnız değer seçiliyken; End user'da düzenleme yok", async () => {
    setup("End user");
    await screen.findByRole("region", { name: "Malzemeler" });
    expect(within(box()).getByRole("button", { name: "Malzeme grubu: Tümü" })).toBeInTheDocument();
    expect(box().compareDocumentPosition(partEl("Malzemeler")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(partEl("Diğer")).queryByTestId("not-applied")).toBeNull();   // değer seçili değil: simge yok
    expect(screen.queryByRole("button", { name: "Tablo ayarları" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Pano ekle" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Parça ayarları" })).toBeNull();
  });

  it("alan yoksa kutu yok", async () => {
    setup("Key user", { data: { ...TWO(false), filters: [] } });
    await screen.findByRole("region", { name: "Malzemeler" });
    expect(screen.queryByRole("region", { name: "Ortak filtre" })).toBeNull();
  });

  it("değer listesi alanı taşıyan parçalardan; seçim hatırlanır, uygulanan parçaya `via` ile eklenir, uygulanmayanda ⊘ ve ipucu", async () => {
    const user = userEvent.setup();
    const { valueCalls } = setup("Key user");
    await user.click(await screen.findByRole("button", { name: "Malzeme grubu: Tümü" }));
    const pop = await screen.findByRole("dialog", { name: "Malzeme grubu filtresi" });
    await user.click(await within(pop).findByRole("checkbox", { name: "Levha" }));
    await waitFor(() => expect(valueCalls.length).toBeGreaterThan(0));
    expect(valueCalls[0].parts).toEqual([{ list: "materials", field: "MaterialGroup", filters: [] }]);   // yalnız uygulanan parça
    expect(calls.values).toHaveLength(0);   // listenin değer ucu kullanılmaz (metin alanında 422 veriyordu)
    await user.click(within(pop).getByRole("button", { name: "Uygula" }));
    expect(await screen.findByRole("button", { name: "Malzeme grubu: Levha" })).toBeInTheDocument();
    expect(userPrefs(0).dashboardFilters(9)["core.Material|MaterialGroup"].values).toEqual(["Levha"]);
    await waitFor(() => expect(calls.queries.some((q) => viaOf(q.filters)[0]?.values?.[0] === "Levha")).toBe(true));
    expect(await within(partEl("Diğer")).findByRole("img", { name: "Uygulanmayan ortak filtre: Malzeme grubu" })).toBeInTheDocument();
    userPrefs(0).setDashboardFilters(9, {});
  });

  it("değer listesi boşsa nedeni ipucunda", async () => {
    const user = userEvent.setup();
    setup("Key user", { values: { values: [], reason: "Alanı taşıyan parçalarda satır yok." } });
    await user.click(await screen.findByRole("button", { name: "Malzeme grubu: Tümü" }));
    const pop = await screen.findByRole("dialog", { name: "Malzeme grubu filtresi" });
    const empty = await within(pop).findByText("Değer yok");
    await user.hover(empty);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Alanı taşıyan parçalarda satır yok.");
  });

  it("seçilen değer bütün parça türlerini süzer: tablo, pivot, grafik, kart ve Gantt", async () => {
    userPrefs(0).setDashboardFilters(9, { "core.Material|MaterialGroup": { values: ["Çubuk"] } });
    const { pivots } = setup("Key user", { data: ALL_KINDS(), status: () => ({ status: "doğrudan", field: "MaterialGroup", text: "doğrudan" }) });
    const want = { field: "MaterialGroup", op: "via", values: ["Çubuk"] };
    await screen.findByRole("region", { name: "Gantt parçası" });
    await waitFor(() => expect(calls.queries.filter((q) => viaOf(q.filters).length).length).toBeGreaterThanOrEqual(2));   // tablo ve Gantt'ın satırları
    await waitFor(() => expect(viaOf(pivots.at(-1)?.filters)).toEqual([want]));
    await waitFor(() => expect(viaOf(calls.charts.at(-1)?.filters)).toEqual([want]));
    await waitFor(() => expect(viaOf((calls.totals.at(-1) as { filters: ListFilter[] } | undefined)?.filters)).toEqual([want]));
    userPrefs(0).setDashboardFilters(9, {});
  });

  it("çapraz süzme: tablo satırına tek tık seçer, filtrelenen parçanın isteğine `via` eklenir, seçim kutuda çip; ✕ kaldırır", async () => {
    const user = userEvent.setup();
    setup("Key user");
    const table = await screen.findByRole("region", { name: "Malzemeler" });
    const row = (await within(table).findByText("M-1", { selector: "td, td *" })).closest("tr")!;
    await user.click(row);
    const chip = await screen.findByTestId("dashboard-cross-chip");
    expect(chip).toHaveTextContent("Malzeme listesi: M-1");
    await waitFor(() => expect(calls.queries.some((q) => viaOf(q.filters).some((f) => f.field === "Id" && f.values?.[0] === (2 as unknown as string)))).toBe(true));
    await user.click(within(chip).getByRole("button", { name: "Malzeme listesi: M-1 seçimini kaldır" }));
    expect(screen.queryByTestId("dashboard-cross-chip")).toBeNull();
  });

  it("sağ tık: detay ve ekrana geçiş yok; kendi penceresinde açılan komut (Üretim akışı) kalır", async () => {
    const user = userEvent.setup();
    setup("Key user");
    const table = await screen.findByRole("region", { name: "Malzemeler" });
    const cell = (await within(table).findByText("M-1", { selector: "td, td *" })).closest("td")!;
    await user.pointer({ keys: "[MouseRight]", target: cell });
    const menu = await screen.findByRole("menu");
    expect(within(menu).getByRole("menuitem", { name: "Üretim akışı" })).toBeInTheDocument();
    expect(within(menu).queryByRole("menuitem", { name: "Detayı göster" })).toBeNull();
  });

  it("düzenleme kipi: + Filtre alanı kutuda; her parçada uygulanış yazar; birden çok yolda yol seçilir ve kaydedilir", async () => {
    const user = userEvent.setup();
    const { puts } = setup("System owner", {
      status: (key) => (key === "p2" ? { status: "ilişkili", ...CUSTOMER_PATHS[0], choices: CUSTOMER_PATHS } : { status: "doğrudan", field: "MaterialGroup", text: "doğrudan" }),
    });
    await edit(user);
    expect(within(box()).getByRole("button", { name: "Filtre alanı" })).toBeInTheDocument();
    expect(await within(box()).findByText("Malzeme grubu · 2/2 parça")).toBeInTheDocument();
    expect(await within(partEl("Malzemeler")).findByText("Malzeme grubu: doğrudan")).toBeInTheDocument();
    const select = await within(partEl("Diğer")).findByRole("combobox", { name: "Malzeme grubu yolu" });
    expect(within(select).getAllByRole("option").map((o) => o.textContent)).toEqual(CUSTOMER_PATHS.map((c) => c.text));
    await user.selectOptions(select, "1");
    await user.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(puts[0].parts[1].board).toEqual({ key: "p2", targets: [], paths: { "core.Material|MaterialGroup": { field: "MaterialGroup", path: CUSTOMER_PATHS[1].path } } });
    expect(puts[0].parts[0].board?.targets).toEqual(["p2"]);
  });

  it("parçanın ⚙'i formu dolu açar; Kaydet uygular, Vazgeç geri alır; Görünüm ayarları şeridi açar", async () => {
    const user = userEvent.setup();
    const { puts } = setup("Admin");
    await edit(user);
    await user.click(within(partEl("Malzemeler")).getByRole("button", { name: "Parça ayarları" }));
    let dialog = await screen.findByRole("dialog", { name: "Parça ayarları" });
    expect(within(dialog).getByRole("radio", { name: "Tablo" })).toHaveAttribute("aria-checked", "true");
    await waitFor(() => expect(within(dialog).getByRole("combobox", { name: "Görünüm" })).toHaveDisplayValue("Parçanın görünümü"));
    expect(within(dialog).getByRole("combobox", { name: "Tablo" })).toHaveDisplayValue("Malzeme listesi");
    expect(within(dialog).getByRole("textbox", { name: "Başlık" })).toHaveValue("Malzemeler");
    expect(within(dialog).getByRole("checkbox", { name: "Diğer" })).toBeChecked();   // seçimiyle filtrelediği parça
    await user.clear(within(dialog).getByRole("textbox", { name: "Başlık" }));
    await user.type(within(dialog).getByRole("textbox", { name: "Başlık" }), "Yeni ad");
    await user.click(within(dialog).getByRole("button", { name: "Vazgeç" }));
    expect(screen.getByRole("region", { name: "Malzemeler" })).toBeInTheDocument();
    await user.click(within(partEl("Malzemeler")).getByRole("button", { name: "Malzemeler" }));   // başlık da formu açar
    dialog = await screen.findByRole("dialog", { name: "Parça ayarları" });
    await user.clear(within(dialog).getByRole("textbox", { name: "Başlık" }));
    await user.type(within(dialog).getByRole("textbox", { name: "Başlık" }), "Yeni ad");
    await user.click(within(dialog).getByRole("checkbox", { name: "Diğer" }));
    await user.click(within(dialog).getByRole("button", { name: "Görünüm ayarları" }));
    const renamed = await screen.findByRole("region", { name: "Yeni ad" });
    expect(await within(renamed).findByRole("button", { name: "Görünüm ayarlarını kapat" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(puts).toHaveLength(1));
    expect([puts[0].parts[0].title, puts[0].parts[0].board?.targets]).toEqual(["Yeni ad", []]);
  });

  it("Pano ekle: görünüm listesi türe göre süzülür, başta Yeni görünüm; başlık tablonun adı; bağı olan parçalar karşılıklı işaretli", async () => {
    const user = userEvent.setup();
    const views = { views: [savedView(5, "Grup pivotu", { ...DEF, pivot: PIVOT }), savedView(6, "Düz liste", DEF)], default_view_id: null };
    const { puts } = setup("Admin", { views });
    await edit(user);
    await user.click(screen.getByRole("button", { name: "Pano ekle" }));
    const dialog = await screen.findByRole("dialog", { name: "Pano ekle" });
    await within(dialog).findByRole("option", { name: "Malzeme listesi" });
    await user.selectOptions(within(dialog).getByRole("combobox", { name: "Tablo" }), "materials");
    const view = within(dialog).getByRole("combobox", { name: "Görünüm" });
    await waitFor(() => expect(within(view).getAllByRole("option").map((o) => o.textContent)).toEqual(["Yeni görünüm", "Standart", "Grup pivotu", "Düz liste"]));
    expect(within(dialog).getByRole("textbox", { name: "Başlık" })).toHaveAttribute("placeholder", "Malzeme listesi");
    await user.click(within(dialog).getByRole("radio", { name: "Pivot" }));
    expect(within(view).getAllByRole("option").map((o) => o.textContent)).toEqual(["Yeni görünüm", "Grup pivotu"]);
    await user.click(within(dialog).getByRole("radio", { name: "Grafik" }));
    expect(within(view).getAllByRole("option").map((o) => o.textContent)).toEqual(["Yeni görünüm"]);   // uygun görünüm yok
    await user.click(within(dialog).getByRole("radio", { name: "Tablo" }));
    await waitFor(() => expect(within(dialog).getByRole("checkbox", { name: "Malzemeler" })).toBeChecked());   // bağı olan işaretli
    await user.selectOptions(view, "v:6");
    await user.click(within(dialog).getByRole("button", { name: "Ekle" }));
    expect(await screen.findByRole("region", { name: "Malzeme listesi" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(puts).toHaveLength(1));
    const added = puts[0].parts[2];
    expect([added.type, added.title, added.x, added.y, added.w, added.h]).toEqual(["Tablo", "Malzeme listesi", 0, 4, 6, 4]);
    expect(added.board?.targets).toEqual(["p1", "p2"]);
    expect(puts[0].parts[0].board?.targets).toEqual(["p2", added.board!.key]);   // yeni parça bağı olan parçanın listesine işaretli eklenir
  });

  it("Pano ekle · Yeni görünüm: parça boş eklenir ve türün ayarı hemen açılır", async () => {
    const user = userEvent.setup();
    setup("Admin");
    await edit(user);
    await user.click(screen.getByRole("button", { name: "Pano ekle" }));
    const dialog = await screen.findByRole("dialog", { name: "Pano ekle" });
    await within(dialog).findByRole("option", { name: "Malzeme listesi" });
    await user.selectOptions(within(dialog).getByRole("combobox", { name: "Tablo" }), "materials");
    await user.click(within(dialog).getByRole("radio", { name: "Özet kartlar" }));
    await waitFor(() => expect(within(dialog).getByRole("combobox", { name: "Görünüm" })).toHaveDisplayValue("Yeni görünüm"));
    expect(within(dialog).queryByRole("group", { name: "Seçim şu parçaları filtreler" })).toBeNull();   // kart seçim yapmaz
    await user.click(within(dialog).getByRole("button", { name: "Ekle" }));
    const added = await screen.findByRole("region", { name: "Malzeme listesi" });
    expect(await within(added).findByText("Özet kartlarını yönet")).toBeInTheDocument();   // türün ayarı açık
    expect(within(added).getByRole("button", { name: "Görünüm ayarlarını kapat" })).toBeInTheDocument();
  });

  it("Pano ekle · Yeni görünüm · Grafik: varsayılan seri karışık birimliyse Say'a döner, uyarıyla açılmaz", async () => {
    const user = userEvent.setup();
    setup("Admin", { chart: (req) => ({ body: chartData(req, { series: req.series.map((x) => ({ id: x.id, data: x.fn === "count" ? [[4, 5, 6]] : null, mixed_units: x.fn !== "count" })) }) }) });
    await edit(user);
    await user.click(screen.getByRole("button", { name: "Pano ekle" }));
    const dialog = await screen.findByRole("dialog", { name: "Pano ekle" });
    await within(dialog).findByRole("option", { name: "Malzeme listesi" });
    await user.selectOptions(within(dialog).getByRole("combobox", { name: "Tablo" }), "materials");
    await user.click(within(dialog).getByRole("radio", { name: "Grafik" }));
    await user.click(within(dialog).getByRole("button", { name: "Ekle" }));
    const added = await screen.findByRole("region", { name: "Malzeme listesi" });
    await waitFor(() => expect(calls.charts.at(-1)?.series).toEqual([{ id: "s1", field: null, fn: "count" }]));
    expect(within(added).queryByText(/Farklı birimler toplanamaz/)).toBeNull();
  });
});
