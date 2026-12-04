// Sekme yönetimi paneli (K-223, docs/12 "Sekme yönetimi"; 8.4A demo düzeltmesi): yalnız açıldığı bölümün sekmeleri; satıra tıklayınca form açılır,
// yeniden tıklayınca kapanır; sırala, gizle, kaldır, adını değiştir, roller, sekme ekle, detay bağı (yol cümleleri), ürün varsayılanına dön. Bütün
// değişiklikler taslakta: Kaydet tek PUT, Vazgeç geri alır, kaydedilmemiş değişiklikle kapatmada onay.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { col } from "../table/testBackend";
import { mockApi, type Reply } from "../test/helpers";
import { type DetailMaster, type ScreenTab, type ScreenTabsResponse, type TabInput } from "./screenTabs";
import { TabManager } from "./TabManager";

const product = (key: string, name: string, area: "Ekran" | "Detay" = "Ekran"): ScreenTab => ({
  id: null, key, area, origin: "Ürün", product_key: key, product_name: name, type: "Tablo", name, list: null, list_title: null, table: null,
  hidden: false, removed: false, roles: [], fixed_filter: [], detail_path: null,
});
const LATE: ScreenTab = {
  id: 7, key: "sekme-7", area: "Ekran", origin: "Eklenen", product_key: null, product_name: null, type: "Tablo", name: "Geciken siparişler",
  list: "transaction-sales-order", list_title: "Satış siparişi", table: "core.SalesOrderLine", hidden: false, removed: false, roles: ["Key user"],
  fixed_filter: [[{ field: "Status", operator: "=", value: "Geciken", compare_field: null }]], detail_path: null,
};
const STEP_SO = { column: "MaterialId", dir: "child" as const, to: "core.SalesOrderLine", label: "Satış siparişi" };
const LINKED: ScreenTab = {
  ...LATE, id: 9, key: "sekme-9", area: "Detay", name: "Siparişler", roles: [], fixed_filter: [],
  detail_path: { from: "core.Material", steps: [{ column: "MaterialId", dir: "child", to: "core.SalesOrderLine" }], label: "Malzeme → Satış siparişi" },
};
const DATA: ScreenTabsResponse = { screen: "15", can_manage: true, tabs: [
  product("stock", "Stok haritası"), product("status", "Malzeme durumu"), product("summary", "Özet"), LATE,
  product("chart", "Grafik", "Detay"), product("periods", "Dönem özeti", "Detay"), LINKED, product("movements", "Hareketler", "Detay"),
  product("supply", "Tedarik planı", "Detay"), product("pegging", "Pegging", "Detay")] };
const TABLES = [{ group: "Ana veri", lists: [{ name: "materials", title: "Malzeme listesi", table: "core.Material" }] },
                { group: "İşlem verisi", lists: [{ name: "transaction-sales-order", title: "Satış siparişi", table: "core.SalesOrderLine" }] }];
const SO_COLUMNS = [col("OrderNo", "Sipariş no", "text", "text"), col("Status", "Sipariş durumu", "text", "text"), col("CustomerCode", "Müşteri kodu", "text", "list")];
const MASTER: DetailMaster = { table: "core.Material", list: "materials", ids: [5] };

type Body = { screen: TabInput[]; detail: TabInput[] };

function setup(paths = [
  { steps: [STEP_SO], label: "Malzeme → Satış siparişi" },
  { steps: [{ column: "MaterialId", dir: "child", to: "core.Stock", label: "Stok" }, { column: "StockId", dir: "child", to: "core.SalesOrderLine", label: "Satış siparişi" }],
    label: "Malzeme → Stok → Satış siparişi" }]) {
  const puts: Body[] = [];
  const values: string[] = [];
  mockApi({
    "/api/screens/15/tabs": (_url, init): Reply => {
      const body = JSON.parse(String(init?.body)) as Body;
      puts.push(body);
      return { body: DATA };
    },
    "/api/screen-tabs/tables": { body: TABLES },
    "/api/transaction-sales-order/columns": { body: { chunk_size: 100, columns: SO_COLUMNS, relations: [] } },
    "/api/transaction-sales-order/values": (_url, init): Reply => {
      const body = JSON.parse(String(init?.body)) as { field: string };
      values.push(body.field);
      return { body: body.field === "CustomerCode" ? [{ value: "MUS-1", count: 2 }, { value: "MUS-2", count: 1 }, { value: null, count: 1 }] : [{ value: "Açık", count: 3 }] };
    },
    "/api/materials/columns": { body: { chunk_size: 100, columns: [col("Code", "Malzeme kodu", "text", "text")], relations: [] } },
    "/api/materials/paths": (url): Reply => (url.includes("to=materials")
      ? { body: { from: "core.Material", from_title: "Malzeme", to: "core.Material", paths: [{ steps: [], label: "Kaydın kendisi" }] } }
      : { body: { from: "core.Material", from_title: "Malzeme", to: "core.SalesOrderLine", paths } }),
  });
  return { puts, values };
}

function Harness({ area = "Ekran" as "Ekran" | "Detay" }) {
  const [closed, setClosed] = useState(false);
  if (closed) return <p>kapandı</p>;
  return <TabManager screenNo="15" data={DATA} area={area} master={area === "Detay" ? MASTER : null} onSaved={() => undefined} onClose={() => setClosed(true)} />;
}

const row = (name: string) => screen.getByRole("listitem", { name });
const names = () => screen.getAllByRole("listitem").map((li) => li.getAttribute("aria-label"));
const keys = (items: TabInput[]) => items.map((t) => t.key ?? t.id ?? t.client_key);
const save = () => screen.getByRole("button", { name: "Kaydet" });

describe("Sekme yönetimi paneli", () => {
  it("yalnız bölümün sekmeleri; bölüm seçimi yok; Ürün etiketi, ürün sekmesinde alt satır yok; eklenende tablo · 🔒 filtre · roller", async () => {
    const user = userEvent.setup();
    setup();
    render(<Harness />);
    expect(screen.queryByRole("radiogroup", { name: "Sekme bölümü" })).toBeNull();
    expect(screen.queryByText("Detay sekmeleri")).toBeNull();
    expect(names()).toEqual(["Stok haritası", "Malzeme durumu", "Özet", "Geciken siparişler"]);
    expect(within(row("Stok haritası")).getByText("Ürün")).toBeInTheDocument();
    expect(within(row("Stok haritası")).queryByText("Ürün sekmesi")).toBeNull();
    expect(row("Stok haritası").querySelector(".sc-tabs-row-sub")).toBeNull();
    expect(within(row("Geciken siparişler")).getByText("Eklenen")).toBeInTheDocument();
    await waitFor(() => expect(within(row("Geciken siparişler")).getByText("Satış siparişi · 🔒 Sipariş durumu = Geciken · Key user")).toBeInTheDocument());
    const main = within(row("Malzeme durumu")).getByRole("button", { name: "Malzeme durumu: düzenle" });
    await user.click(main);
    expect(main).toHaveAttribute("aria-expanded", "true");
    expect(within(row("Malzeme durumu")).getByRole("textbox", { name: "Sekme adı" })).toHaveValue("Malzeme durumu");
    await user.click(main);
    expect(within(row("Malzeme durumu")).queryByRole("textbox", { name: "Sekme adı" })).toBeNull();
  });

  it("detay ⚙'sinden yalnız detay sekmeleri; alt satır 'tablo / yol'; roller herkesse yazılmaz", async () => {
    setup();
    render(<Harness area="Detay" />);
    expect(names()).toEqual(["Grafik", "Dönem özeti", "Siparişler", "Hareketler", "Tedarik planı", "Pegging"]);
    await waitFor(() => expect(within(row("Siparişler")).getByText("Satış siparişi / Malzeme → Satış siparişi")).toBeInTheDocument());
  });

  it("değişiklikler taslakta: Kaydet'e kadar PUT yok; Kaydet tek PUT; Vazgeç geri alır", async () => {
    const user = userEvent.setup();
    const { puts } = setup();
    render(<Harness />);
    expect(save()).toBeDisabled();
    expect(screen.getByRole("button", { name: "Vazgeç" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Yukarı taşı: Stok haritası" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Aşağı taşı: Stok haritası" }));
    await user.click(within(row("Özet")).getByRole("button", { name: "Gizle" }));
    expect(within(row("Özet")).getByText("Gizli")).toBeInTheDocument();
    await user.click(within(row("Stok haritası")).getByRole("button", { name: "Kaldır" }));   // ürün sekmesi: onaysız, listeden kalkar
    expect(screen.queryByRole("listitem", { name: "Stok haritası" })).toBeNull();
    await user.click(within(row("Malzeme durumu")).getByRole("button", { name: "Malzeme durumu: düzenle" }));
    const name = within(row("Malzeme durumu")).getByRole("textbox", { name: "Sekme adı" });
    await user.clear(name);
    await user.type(name, "Durum");
    await new Promise((r) => setTimeout(r, 700));
    expect(puts).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Vazgeç" }));
    expect(names()).toEqual(["Stok haritası", "Malzeme durumu", "Özet", "Geciken siparişler"]);
    expect(save()).toBeDisabled();
    await user.click(within(row("Özet")).getByRole("button", { name: "Gizle" }));
    await user.click(screen.getByRole("button", { name: "Aşağı taşı: Stok haritası" }));
    await user.click(save());
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(keys(puts[0].screen)).toEqual(["status", "stock", "summary", 7]);
    expect(puts[0].screen.find((t) => t.key === "summary")!.hidden).toBe(true);
    expect(keys(puts[0].detail)).toEqual(["chart", "periods", 9, "movements", "supply", "pegging"]);   // öteki bölüm olduğu gibi
  });

  it("ürün varsayılanına dön (taslakta): ad, sıra ve gizleme ilk hâline, kaldırılan geri gelir; eklenen yerinde; Kaydet'le tek PUT", async () => {
    const user = userEvent.setup();
    const { puts } = setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Aşağı taşı: Özet" }));            // Geciken siparişler Özet'in önüne
    await user.click(screen.getByRole("button", { name: "Aşağı taşı: Stok haritası" }));
    await user.click(within(row("Malzeme durumu")).getByRole("button", { name: "Gizle" }));
    await user.click(within(row("Özet")).getByRole("button", { name: "Kaldır" }));
    await user.click(within(row("Malzeme durumu")).getByRole("button", { name: "Malzeme durumu: düzenle" }));
    const nameBox = within(row("Malzeme durumu")).getByRole("textbox", { name: "Sekme adı" });
    await user.clear(nameBox);
    await user.type(nameBox, "Durum");
    expect(names()).toEqual(["Durum", "Stok haritası", "Geciken siparişler"]);
    await user.click(screen.getByRole("button", { name: "Ürün varsayılanına dön" }));
    expect(screen.queryByRole("dialog")).toBeNull();   // onaysız
    expect(names()).toEqual(["Stok haritası", "Malzeme durumu", "Geciken siparişler", "Özet"]);
    expect(within(row("Malzeme durumu")).queryByText("Gizli")).toBeNull();
    expect(puts).toHaveLength(0);
    await user.click(save());
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(puts[0].screen).toEqual([
      { key: "stock", name: null, hidden: false, removed: false }, { key: "status", name: null, hidden: false, removed: false },
      expect.objectContaining({ id: 7 }), { key: "summary", name: null, hidden: false, removed: false }]);
  });

  it("detay bölümünde ürün varsayılanına dön yalnız detay sekmelerini döndürür", async () => {
    const user = userEvent.setup();
    const { puts } = setup();
    render(<Harness area="Detay" />);
    await user.click(within(row("Pegging")).getByRole("button", { name: "Kaldır" }));
    await user.click(screen.getByRole("button", { name: "Yukarı taşı: Tedarik planı" }));
    await user.click(screen.getByRole("button", { name: "Ürün varsayılanına dön" }));
    expect(names()).toEqual(["Grafik", "Dönem özeti", "Siparişler", "Hareketler", "Tedarik planı", "Pegging"]);
    await user.click(within(row("Grafik")).getByRole("button", { name: "Gizle" }));
    await user.click(save());
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(keys(puts[0].detail)).toEqual(["chart", "periods", 9, "movements", "supply", "pegging"]);
    expect(keys(puts[0].screen)).toEqual(["stock", "status", "summary", 7]);
  });

  it("kaydedilmemiş değişiklikle kapatmada standart onay; eklenen sekme onayla kalkar", async () => {
    const user = userEvent.setup();
    setup();
    render(<Harness />);
    await user.click(within(row("Geciken siparişler")).getByRole("button", { name: "Kaldır" }));
    const dialog = await screen.findByRole("dialog", { name: "Sekmeyi sil" });
    expect(dialog).toHaveTextContent("'Geciken siparişler' sekmesi silinsin mi?");
    await user.click(within(dialog).getByRole("button", { name: "Kaldır" }));
    expect(screen.queryByRole("listitem", { name: "Geciken siparişler" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Kapat" }));
    const confirm = await screen.findByRole("dialog", { name: "Kaydedilmemiş değişiklikler var" });
    await user.click(within(confirm).getByRole("button", { name: "Vazgeç" }));
    expect(screen.queryByText("kapandı")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Kapat" }));
    await user.click(within(await screen.findByRole("dialog", { name: "Kaydedilmemiş değişiklikler var" })).getByRole("button", { name: "Kaydetmeden çık" }));
    expect(screen.getByText("kapandı")).toBeInTheDocument();
  });

  it("gören roller: System owner işaretli ve pasif; hepsi seçilince roller yazılmaz", async () => {
    const user = userEvent.setup();
    const { puts } = setup();
    render(<Harness />);
    await user.click(within(row("Geciken siparişler")).getByRole("button", { name: "Geciken siparişler: düzenle" }));
    const owner = within(row("Geciken siparişler")).getByRole("checkbox", { name: "System owner" });
    expect(owner).toBeChecked();
    expect(owner).toBeDisabled();
    await user.click(within(row("Geciken siparişler")).getByRole("checkbox", { name: "Admin" }));
    await waitFor(() => expect(within(row("Geciken siparişler")).getByText(/· Admin, Key user$/)).toBeInTheDocument());
    await user.click(within(row("Geciken siparişler")).getByRole("checkbox", { name: "End user" }));
    await waitFor(() => expect(within(row("Geciken siparişler")).getByText("Satış siparişi · 🔒 Sipariş durumu = Geciken")).toBeInTheDocument());
    await user.click(save());
    await waitFor(() => expect(puts[0].screen.find((t) => t.id === 7)!.roles).toEqual([]));
  });

  it("+ Sekme ekle: tablo seçilene kadar Kaydet pasif (neden ipucunda); sabit filtre boşken '+ Koşul ekle', değer alanın kendi değerlerinden", async () => {
    const user = userEvent.setup();
    const { puts, values } = setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Sekme ekle" }));
    const draft = row("Yeni sekme");
    expect(within(draft).getByText("Tablo seçilmeli")).toBeInTheDocument();
    expect(save()).toBeDisabled();
    expect(save()).toHaveAttribute("title", "Tablo seçilmeli");
    await user.selectOptions(within(draft).getByRole("combobox", { name: "Tablo" }), "transaction-sales-order");
    const added = row("Satış siparişi");
    expect(within(added).queryByRole("button", { name: "VEYA grubu ekle" })).toBeNull();   // boşken yalnız + Koşul ekle
    await user.click(within(added).getByRole("button", { name: "Koşul ekle" }));
    expect(save()).toHaveAttribute("title", "Sabit filtrede eksik koşul var");
    expect(within(added).getByRole("button", { name: "VEYA grubu ekle" })).toBeInTheDocument();
    expect(within(added).getByRole("textbox", { name: "Değer" })).toHaveAttribute("autocomplete", "off");   // metin filtreli alan: serbest metin
    await user.selectOptions(within(added).getByRole("combobox", { name: "Alan" }), "CustomerCode");
    const value = within(added).getByRole("combobox", { name: "Değer" });
    expect(value).toHaveAttribute("autocomplete", "off");
    await user.click(value);
    await waitFor(() => expect(values).toEqual(["CustomerCode"]));   // yalnız liste alanının değerleri okunur
    const list = await screen.findByRole("listbox", { name: "Değer" });
    await waitFor(() => expect(within(list).getAllByRole("option").map((o) => o.textContent)).toEqual(["MUS-1", "MUS-2"]));   // yalnız alanın kendi değerleri
    await user.click(within(list).getByRole("option", { name: "MUS-2" }));
    await user.click(save());
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(puts[0].screen.at(-1)).toMatchObject({ client_key: "yeni-1", type: "Tablo", list: "transaction-sales-order", name: "Satış siparişi",
                                                  fixed_filter: [[{ field: "CustomerCode", operator: "=", value: "MUS-2", compare_field: null }]] });
  });

  it("'Listede' işleminde aramalı çoklu seçim", async () => {
    const user = userEvent.setup();
    const { puts } = setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Sekme ekle" }));
    await user.selectOptions(within(row("Yeni sekme")).getByRole("combobox", { name: "Tablo" }), "transaction-sales-order");
    const added = row("Satış siparişi");
    await user.click(within(added).getByRole("button", { name: "Koşul ekle" }));
    await user.selectOptions(within(added).getByRole("combobox", { name: "Alan" }), "CustomerCode");
    await user.selectOptions(within(added).getByRole("combobox", { name: "Operatör" }), "Listede");
    await user.click(within(added).getByRole("combobox", { name: "Değer" }));
    const list = await screen.findByRole("listbox", { name: "Değer" });
    await waitFor(() => expect(within(list).getAllByRole("option")).toHaveLength(2));
    await user.click(within(list).getByRole("option", { name: "MUS-1" }));
    await user.click(within(list).getByRole("option", { name: "MUS-2" }));
    await user.click(save());
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(puts[0].screen.at(-1)!.fixed_filter).toEqual([[{ field: "CustomerCode", operator: "Listede", value: "MUS-1, MUS-2", compare_field: null }]]);
  });

  it("detay sekmesi: formun başında Üst kayıt; yollar okunur cümle listesi; seçilene kadar Kaydet pasif", async () => {
    const user = userEvent.setup();
    const { puts } = setup();
    render(<Harness area="Detay" />);
    await user.click(screen.getByRole("button", { name: "Sekme ekle" }));
    expect(await within(row("Yeni sekme")).findByText("Malzeme")).toBeInTheDocument();
    expect(within(row("Yeni sekme")).getByText("Üst kayıt:")).toBeInTheDocument();
    await user.selectOptions(within(row("Yeni sekme")).getByRole("combobox", { name: "Tablo" }), "transaction-sales-order");
    const draft = row("Satış siparişi");
    const group = await within(draft).findByRole("group", { name: "Bağ" });
    expect(within(group).getAllByRole("radio").map((r) => r.closest("label")!.textContent)).toEqual(["Malzeme → Satış siparişi", "Malzeme → Stok → Satış siparişi"]);
    expect(within(draft).queryByText(/Alt kayıtlar|Bağlı olduğu|Bağ:|Değer eşlemesi|Üst kayıttan değer/)).toBeNull();
    expect(save()).toHaveAttribute("title", "Bağ seçilmeli");
    await user.click(within(group).getByRole("radio", { name: "Malzeme → Stok → Satış siparişi" }));
    expect(within(draft).getByText("Satış siparişi / Malzeme → Stok → Satış siparişi")).toBeInTheDocument();
    await user.click(save());
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(puts[0].detail.at(-1)!.detail_path).toEqual({ from: "core.Material", steps: [
      { column: "MaterialId", dir: "child", to: "core.Stock" }, { column: "StockId", dir: "child", to: "core.SalesOrderLine" }] });
  });

  it("detay sekmesi: tek yol kendiliğinden seçilir", async () => {
    const user = userEvent.setup();
    const { puts } = setup([{ steps: [STEP_SO], label: "Malzeme → Satış siparişi" }]);
    render(<Harness area="Detay" />);
    await user.click(screen.getByRole("button", { name: "Sekme ekle" }));
    await user.selectOptions(within(row("Yeni sekme")).getByRole("combobox", { name: "Tablo" }), "transaction-sales-order");
    const radio = await within(row("Satış siparişi")).findByRole("radio", { name: "Malzeme → Satış siparişi" });
    await waitFor(() => expect(radio).toBeChecked());
    await user.click(save());
    await waitFor(() => expect(puts[0].detail.at(-1)!.detail_path).toEqual({ from: "core.Material", steps: [{ column: "MaterialId", dir: "child", to: "core.SalesOrderLine" }] }));
  });
});
