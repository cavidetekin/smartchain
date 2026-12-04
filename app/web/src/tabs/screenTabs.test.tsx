// Sekme yönetimi (K-223): ürün sekmeleri kaydı ekranların sekme dizileriyle aynı; ekranın sekmeleri sunucunun sırası, adı ve gizlisiyle birleşir,
// sığmayanlar "Diğer"de; sabit filtre kilitli çip (kaldırılamaz) ve her sorguda `groups`.
import { render, renderHook, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { DETAIL_TABS as UT_DETAIL, TABS as UT } from "../screens/ResourceUtilization";
import { DETAIL_TABS as MP_DETAIL, TABS as MP } from "../screens/MaterialPlan";
import { DEMAND_TABS, OWNER_TABS, TABS as DF } from "../screens/DemandFulfillment";
import { GROUP_TABS, HISTORY_TABS as CM_HISTORY, RESOURCE_TABS, TABS as CM } from "../screens/CapacityManagement";
import { HISTORY_TABS as MC_HISTORY, TABS as MC } from "../screens/ModelConstraints";
import { TABS as PM } from "../screens/PriorityManagement";
import { TABS as DQ } from "../screens/DataQuality";
import { MASTER_TABS, TRANSACTION_TABS } from "../screens/dataScreenTabs";
import { DataTable } from "../table/DataTable";
import { backend, calls, useTableTestSetup } from "../table/testBackend";
import { mockApi } from "../test/helpers";
import { OverflowTabs } from "../ui";
import { conditionSentence, SCREEN_TABS, type ScreenTab } from "./screenTabs";
import { contentKey, useScreenTabs } from "./useScreenTabs";
import { useDetailFilters } from "./AddedTab";
import { NOTICE_EVENT } from "../api/client";

const pairs = (tabs: readonly { value: string; label: string }[]) => tabs.map((t) => ({ key: t.value, label: t.label }));
const unique = (...lists: readonly { value: string; label: string }[][]) =>
  pairs(lists.flat().filter((t, i, all) => all.findIndex((x) => x.value === t.value) === i));

describe("ürün sekmeleri kaydı", () => {
  it("her ekranın sekme dizisi app/shared/screen-tabs.json ile aynı (anahtar, sıra, ad)", () => {
    expect(Object.keys(SCREEN_TABS).sort()).toEqual(["03", "05", "10", "15", "29", "30", "31", "32", "33"]);
    expect(SCREEN_TABS["03"].screen).toEqual(MASTER_TABS.map((t) => ({ key: t.key, label: t.label })));
    expect(SCREEN_TABS["29"].screen).toEqual(TRANSACTION_TABS.map((t) => ({ key: t.key, label: t.label })));
    expect(SCREEN_TABS["10"].screen).toEqual(pairs(UT));
    expect(SCREEN_TABS["10"].detail).toEqual(pairs(UT_DETAIL));
    expect(SCREEN_TABS["15"].screen).toEqual(pairs(MP));
    expect(SCREEN_TABS["15"].detail).toEqual(pairs(MP_DETAIL));
    expect(SCREEN_TABS["33"].screen).toEqual(pairs(DF));
    expect(SCREEN_TABS["33"].detail).toEqual(unique(DEMAND_TABS, OWNER_TABS));
    expect(SCREEN_TABS["30"].screen).toEqual(pairs(CM));
    expect(SCREEN_TABS["30"].detail).toEqual(unique(GROUP_TABS, RESOURCE_TABS, CM_HISTORY));
    expect(SCREEN_TABS["31"].screen).toEqual(pairs(MC));
    expect(SCREEN_TABS["31"].detail).toEqual(pairs(MC_HISTORY));
    expect(SCREEN_TABS["32"].screen).toEqual(pairs(PM));
    expect(SCREEN_TABS["05"].screen).toEqual(pairs(DQ));
    for (const [no, s] of Object.entries(SCREEN_TABS)) expect(Boolean(s.master), no).toBe(Boolean(s.detail));   // detayı olan ekranın varsayılan üst kaydı
  });

  it("sabit filtrenin okunur cümlesi: grup içi ve, gruplar arası veya", () => {
    const label = (f: string) => ({ Status: "Durum", Qty: "Miktar", Late: "Geciken" }[f] ?? f);
    expect(conditionSentence([[{ field: "Status", operator: "=", value: "Geciken", compare_field: null }],
                              [{ field: "Status", operator: "=", value: "Karşılanmayan", compare_field: null },
                               { field: "Qty", operator: ">", value: null, compare_field: "Late" }]], label))
      .toBe("Durum = Geciken veya Durum = Karşılanmayan ve Miktar > Geciken");
    expect(conditionSentence([[{ field: "Status", operator: "Boş", value: null, compare_field: null }]], label)).toBe("Durum boş");
  });
});

const tab = (key: string, name: string, extra: Partial<ScreenTab> = {}): ScreenTab => ({
  id: null, key, area: "Ekran", origin: "Ürün", product_key: key, product_name: name, type: "Tablo", name, list: null, list_title: null, table: null,
  hidden: false, removed: false, roles: [], fixed_filter: [], detail_path: null, ...extra,
});

function Strip() {
  const tabs = useScreenTabs("15", MP);
  const [value, setValue] = useState("stock");
  const current = tabs.current(value);
  return (
    <div data-width={380}>
      <OverflowTabs<string> label="Sekmeler" value={current} options={tabs.options} onChange={setValue} />
      <output data-testid="current">{current}</output>
    </div>
  );
}

describe("useScreenTabs", () => {
  const sizes = Object.getOwnPropertyDescriptors(HTMLElement.prototype);
  beforeEach(() => {
    Object.defineProperty(HTMLElement.prototype, "offsetWidth", {
      configurable: true, get() { const el = this as HTMLElement; return el.hasAttribute("data-tab") ? 100 : el.hasAttribute("data-more") ? 60 : 0; },
    });
    Object.defineProperty(HTMLElement.prototype, "clientWidth", { configurable: true, get() { return Number((this as HTMLElement).dataset.width ?? 0); } });
  });
  afterEach(() => {
    Object.defineProperty(HTMLElement.prototype, "offsetWidth", sizes.offsetWidth);
    delete (HTMLElement.prototype as { clientWidth?: number }).clientWidth;
  });

  it("sunucunun sırası, adı ve gizlisi; eklenen sekmeler araya girer; sığmayanlar Diğer'de; seçili sekme gizliyse ilk görünen", async () => {
    const user = userEvent.setup();
    mockApi({ "/api/screens/15/tabs": { body: { screen: "15", can_manage: false, tabs: [
      tab("status", "Durum"), tab("stock", "Stok haritası", { hidden: true }), tab("summary", "Özet"),
      tab("sekme-7", "Geciken siparişler", { id: 7, origin: "Eklenen", product_key: null, list: "transaction-sales-order" }),
      tab("sekme-8", "Pano", { id: 8, origin: "Eklenen", product_key: null, type: "Pano" })] } } });
    render(<Strip />);
    await waitFor(() => expect(screen.getByTestId("current")).toHaveTextContent("status"));   // Stok haritası gizlendi: ilk görünen
    const strip = screen.getByRole("radiogroup", { name: "Sekmeler" });
    expect(within(strip).getAllByRole("radio").map((r) => r.textContent)).toEqual(["Durum", "Özet", "Geciken siparişler"]);
    await user.click(within(strip).getByRole("button", { name: /Diğer/ }));
    await user.click(within(screen.getByRole("menu", { name: "Diğer" })).getByRole("menuitem", { name: "Pano" }));
    expect(screen.getByTestId("current")).toHaveTextContent("sekme-8");
    expect(within(strip).getByRole("button", { name: /Pano/ })).toHaveClass("is-current");   // seçili sekme Diğer'in adında
  });

  it("detay sekmeleri: yolu olan eklenen sekme üst kaydın tablosunda; yolsuz eski sekme görünmez; içerik anahtarı yalnız bağlı Tablo sekmesinde seçimle değişir", async () => {
    const steps = [{ column: "MaterialId", dir: "child" as const, to: "core.SalesOrderLine" }];
    const linked = tab("sekme-9", "Siparişler", { id: 9, area: "Detay", origin: "Eklenen", product_key: null, list: "transaction-sales-order",
                                                  detail_path: { from: "core.Material", steps } });
    const legacy = tab("sekme-10", "Eski", { id: 10, area: "Detay", origin: "Eklenen", product_key: null, list: "transaction-sales-order",
                                             detail_path: { from: "core.Material", steps: null } });
    const board = tab("sekme-11", "Pano", { id: 11, area: "Detay", origin: "Eklenen", product_key: null, type: "Pano" });
    mockApi({ "/api/screens/15/tabs": { body: { screen: "15", can_manage: false, tabs: [
      tab("chart", "Grafik", { area: "Detay" }), linked, legacy, board] } } });
    let names: string[] = [];
    function Detail() {
      const tabs = useScreenTabs("15", MP);
      names = tabs.detailTabs([{ value: "chart", label: "Grafik", count: 1 }], { table: "core.Material", list: "materials", ids: [1, 2] }).map((t) => t.label);
      return null;
    }
    render(<Detail />);
    await waitFor(() => expect(names).toEqual(["Grafik", "Siparişler", "Pano"]));
    expect(contentKey(linked, { table: "core.Material", list: "materials", ids: [1, 2] })).toBe("sekme-9:1,2");
    expect(contentKey(linked, { table: "core.Material", list: "materials", ids: [1, 3] })).toBe("sekme-9:1,3");
    expect(contentKey(board, { table: "core.Material", list: "materials", ids: [1, 3] })).toBe("sekme-11");   // Pano seçimle yenilenmez
  });

  it("sunucu okunamazsa ürün sekmeleri olduğu gibi", async () => {
    mockApi({});
    render(<Strip />);
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.getByTestId("current")).toHaveTextContent("stock");
  });
});

describe("sabit filtre: kilitli çip", () => {
  useTableTestSetup();
  it("çip kilit ikonlu ve ✕'siz; her sorguda groups; kullanıcının filtresi üstüne eklenir ve Filtreleri temizle onu kaldırmaz", async () => {
    backend();
    const groups = [[{ field: "MaterialLevel", operator: "=", value: "Hammadde", compare_field: null }], [{ field: "Code", operator: "İçerir", value: "M-1", compare_field: null }]];
    render(<DataTable list="materials" lockedGroups={groups} />);
    const chip = await screen.findByTestId("locked-chip", {}, { timeout: 5000 });
    expect(chip).toHaveTextContent("Malzeme seviyesi = Hammadde veya Malzeme kodu M-1 içerir");
    expect(chip.querySelector("svg.lucide-lock")).not.toBeNull();
    expect(within(chip).queryByRole("button")).toBeNull();
    await waitFor(() => expect(calls.queries.length).toBeGreaterThan(0));
    expect(calls.queries.at(-1)!.filters).toEqual([{ field: "*", op: "groups", groups }]);
    expect(screen.queryByRole("button", { name: "Filtreleri temizle" })).toBeNull();
  });
});

describe("detay sekmesinin bağı (via)", () => {
  const steps = [{ column: "MaterialId", dir: "child" as const, to: "core.SalesOrderLine" }];
  const linked = tab("sekme-9", "Siparişler", { id: 9, area: "Detay", origin: "Eklenen", product_key: null, list: "transaction-sales-order",
                                                detail_path: { from: "core.Material", steps, label: "Malzeme → Satış siparişi" } });
  it("çoklu seçimde bütün seçili kayıtlar 'içinde'; 500'ü aşınca ilk 500 ve standart kısa bildirim", () => {
    const notices: string[] = [];
    const on = (e: Event) => notices.push((e as CustomEvent<string>).detail);
    window.addEventListener(NOTICE_EVENT, on);
    const { result, rerender } = renderHook(({ ids }) => useDetailFilters(linked, { table: "core.Material", list: "materials", ids }), { initialProps: { ids: [3, 4, 5] as number[] } });
    expect(result.current).toEqual([{ field: "Id", op: "via", path: { from: "core.Material", steps }, values: [3, 4, 5] }]);
    expect(notices).toEqual([]);
    const many = Array.from({ length: 501 }, (_, i) => i + 1);
    rerender({ ids: many });
    expect(result.current![0].values).toHaveLength(500);
    expect(notices).toEqual(["Detay ilk 500 kayıtla gösteriliyor."]);
    window.removeEventListener(NOTICE_EVENT, on);
  });

  it("yolsuz eski sekmede filtre yok (sekme gösterilmez)", () => {
    const legacy = { ...linked, detail_path: { from: "core.Material", steps: null } };
    const { result } = renderHook(() => useDetailFilters(legacy, { table: "core.Material", list: "materials", ids: [3] }));
    expect(result.current).toBeUndefined();
  });
});
