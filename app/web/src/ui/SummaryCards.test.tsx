// Özet kartları (8.4A, K-222 ve demo düzeltmesi; docs/12 "Özet kartları"): kart (değer biçimi, koşulsuz renk ve ilk tutan renk kuralı, eski kural
// rengi, hedef çubuğu ve hedef oku, alt bilgi türleri, "—" ve nedeni), kart satırı (eşit genişlik, en çok 6, yarım kart istek atmaz), karşılaştırmalı
// kart (iki plan yan yana, fark), yönetim paneli (kapalı liste, aç/kapa, ekle, 6'da gizli, kaldır, sırala, başlık kendiliğinden, renk ve kurallar,
// alt bilgi, salt okunur) ve tabloda (⚙ menüsü yalnız fonksiyon 107 yazma yetkisinde, değerler toplam ucunun `measures`'ından, kişisel görünümde
// panel salt okunur, kişisel görünüme Farklı kaydet kayıtlı kartları taşır).
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { meAs, renderApp } from "../test/helpers";
import { backend, calls, col, savedView, STANDARD_FIELDS, useTableTestSetup } from "../table/testBackend";
import type { ListColumn, SummaryCard as Card, TotalsResponse, ViewsResponse } from "../table/types";
import { cardColors, cardMeasures, cardRule, formatCardValue, ruleColors, SummaryCard, SummaryCards, SummaryCardsPanel } from "./SummaryCards";

const QTY = { ...col("Qty", "Sipariş miktarı", "number", "number"), decimals: 0 };
const PCT = { ...col("OnTime", "Zamanında oranı", "number", "number"), decimals: 1, percent: true };
const NAME = col("Name", "Müşteri", "text", "text");
const COLS: ListColumn[] = [NAME, QTY, PCT, { ...col("Late", "Geciken", "number", "number"), decimals: 0 }];
const card = (extra: Partial<Card> = {}): Card => ({ id: "c1", title: "Toplam sipariş", field: "Qty", fn: "sum", ...extra });
const data = (measures: Record<string, number | null>, extra: Partial<TotalsResponse> = {}): TotalsResponse =>
  ({ count: 1234, aggregates: {}, mixed_units: [], unit_decimals: {}, measures, measure_mixed: [], measure_decimals: {}, ...extra });

describe("kart", () => {
  it("değer toplam satırının biçimiyle; ortalamada bir fazla ondalık; yüzde kolonda yüzde; Sayı ondalıksız", () => {
    expect(formatCardValue(1234.4, "sum", QTY)).toBe("1.234");
    expect(formatCardValue(12.345, "avg", QTY)).toBe("12,3");
    expect(formatCardValue(0.9512, "wavg", PCT)).toBe("%95,12");
    expect(formatCardValue(7, "count", PCT)).toBe("7");
  });

  it("ilk tutan renk kuralı; hedefe karşı kural hedef yoksa tutmaz; yuvarlanmış değere; değer yoksa hiçbiri", () => {
    const rules: Card["rules"] = [{ op: "lt", against: "target", fill: "#ff0000" }, { op: "ge", against: "value", value: 10, fill: "#00ff00" },
                                   { op: "gt", against: "value", value: 0, fill: "#0000ff" }];
    expect(cardRule(card({ rules, target: 600 }), 500, QTY)?.fill).toBe("#ff0000");
    expect(cardRule(card({ rules, target: 600 }), 700, QTY)?.fill).toBe("#00ff00");
    expect(cardRule(card({ rules }), 5, QTY)?.fill).toBe("#0000ff");                      // hedef yok: ilk kural atlanır
    expect(cardRule(card({ rules: [{ op: "eq", against: "value", value: 10, fill: "#ff0000" }] }), 10.4, QTY)).not.toBeNull();   // ekranda "10"
    expect(cardRule(card({ rules: [{ op: "ge", against: "value", value: 0.95, fill: "#ff0000" }], fn: "wavg", field: "OnTime" }), 0.94996, PCT)).not.toBeNull();
    expect(cardRule(card({ rules }), null, QTY)).toBeNull();
    expect(cardRule(card(), 5, QTY)).toBeNull();
  });

  it("renk: koşulsuz zemin ve yazı; tutan kural üstüne gelir; zemin seçilip yazı seçilmezse okunur yazı; eski kural rengi durum rengine çevrilir", () => {
    const base = card({ fill: "#eeeeee", text: "#111111", rules: [{ op: "gt", against: "value", value: 100, fill: "#c8452f" }] });
    expect(cardColors(base, 50, QTY)).toEqual({ fill: "#eeeeee", text: "#111111" });
    expect(cardColors(base, 150, QTY)).toEqual({ fill: "#c8452f", text: "#111111" });                 // kuralın yazı rengi yok: koşulsuz yazı
    expect(cardColors(card({ fill: "#1f2340" }), 1, QTY).text).not.toBeNull();                        // koyu zeminde okunur yazı
    expect(ruleColors({ op: "gt", against: "value", value: 1, color: "red" })).toEqual({ fill: "#f7dcd5", text: "#9a2e1a" });
    expect(ruleColors({ op: "gt", against: "value", value: 1, color: "green" })).toEqual({ fill: "#ddf0e4", text: "#254d3b" });
    expect(cardColors(card(), 5, QTY)).toEqual({ fill: null, text: null });
  });

  it("renk kartın tamamına (zemin, yazı); hedef: ilerleme çubuğu ve \"Hedef 600 · ▼ 150\", ok hedef yöne göre renkli", () => {
    const { rerender } = render(<SummaryCard card={card({ target: 600, rules: [{ op: "lt", against: "target", fill: "#f7dcd5", text: "#9a2e1a" }] })}
                                             column={QTY} value={450} />);
    const c = screen.getByRole("region", { name: "Toplam sipariş" });
    expect(within(c).getByTestId("card-value")).toHaveTextContent("450");
    expect(c).toHaveStyle({ backgroundColor: "#f7dcd5", color: "#9a2e1a" });
    expect(c).toHaveClass("is-painted");
    expect(within(c).getByRole("progressbar")).toHaveAttribute("aria-valuenow", "75");
    expect(within(c).getByTestId("card-foot")).toHaveTextContent("Hedef 600 · ▼ 150");
    expect(c.querySelector(".sc-summary-delta")).toHaveAttribute("data-tone", "worse");               // Üstü iyi (varsayılan): altında kötü
    rerender(<SummaryCard card={card({ target: 600, good: "down" })} column={QTY} value={450} />);
    expect(screen.getByRole("region").querySelector(".sc-summary-delta")).toHaveAttribute("data-tone", "better");   // Altı iyi
    expect(screen.getByRole("region")).not.toHaveClass("is-painted");
  });

  it("alt bilgi: Yok · Hedef ve fark · İkinci değer (alan, değer, birim) · Serbest metin; \"N satır\" yok", () => {
    const { rerender } = render(<SummaryCard card={card({ target: 600, footer: { kind: "none" } })} column={QTY} value={660} />);
    expect(screen.queryByTestId("card-foot")).toBeNull();
    expect(screen.getByRole("region")).not.toHaveTextContent("satır");
    rerender(<SummaryCard card={card({ target: 600 })} column={QTY} value={660} />);                                // eski kart: hedef varsa hedef ve fark
    expect(screen.getByTestId("card-foot")).toHaveTextContent("Hedef 600 · ▲ 60");
    rerender(<SummaryCard card={card({ footer: { kind: "second", field: "Late", fn: "sum" } })} column={QTY} columns={COLS} value={660}
                          second={{ value: 624, decimals: 0, unit: "AD" }} />);
    expect(screen.getByTestId("card-foot")).toHaveTextContent("Geciken 624 AD");
    rerender(<SummaryCard card={card({ footer: { kind: "text", text: "Son 4 hafta" } })} column={QTY} value={660} />);
    expect(screen.getByTestId("card-foot")).toHaveTextContent("Son 4 hafta");
  });

  it("değer yoksa \"—\" ve nedeni ipucunda (birimler farklı, hesap hatası); kural uygulanmaz; başlık boşsa alanın etiketi", async () => {
    const { rerender } = render(<SummaryCard card={card({ title: "", rules: [{ op: "gt", against: "value", value: -1, fill: "#ff0000" }] })} column={QTY}
                                             value={null} mixed />);
    expect(screen.getByRole("region", { name: "Sipariş miktarı" })).not.toHaveClass("is-painted");
    expect(screen.getByTestId("card-value")).toHaveTextContent("—");
    expect(screen.getByLabelText("Birimler farklı; toplam yok")).toBeInTheDocument();
    rerender(<SummaryCard card={card()} column={QTY} value={null} problem="Değer hesaplanamadı: Bilinmeyen alan: Qty" />);
    act(() => screen.getByLabelText("Değer hesaplanamadı: Bilinmeyen alan: Qty").closest<HTMLElement>(".sc-tip-anchor")!.focus());
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Bilinmeyen alan");
  });
});

describe("kart satırı", () => {
  it("kartlar eşit genişlikte; değerler kimlikle; kart yoksa satır yok; hata \"—\" ve neden", () => {
    const cards = Array.from({ length: 6 }, (_, i) => card({ id: `c${i + 1}`, title: `Kart ${i + 1}` }));
    const { rerender, container } = render(<SummaryCards cards={cards} columns={COLS} data={data({ c1: 10, c2: 20, c3: 30, c4: 40, c5: 50, c6: 60 })} />);
    const row = screen.getByRole("group", { name: "Özet kartları" });
    expect(row).toHaveStyle({ gridTemplateColumns: "repeat(6, minmax(0, 1fr))" });
    expect(within(row).getAllByRole("region").map((r) => within(r).getByTestId("card-value").textContent)).toEqual(["10", "20", "30", "40", "50", "60"]);
    rerender(<SummaryCards cards={cards.slice(0, 2)} columns={COLS} data={null} failed error="Sunucu hatası" />);
    expect(screen.getAllByTestId("card-value").map((v) => v.textContent)).toEqual(["—", "—"]);
    expect(screen.getAllByLabelText("Değer hesaplanamadı: Sunucu hatası")).toHaveLength(2);
    rerender(<SummaryCards cards={[]} columns={COLS} data={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("yarım düzenlenmiş kart istek atmaz (ağırlıksız ağırlıklı ortalama, metinde Toplam); ikinci değer kendi kimliğiyle", () => {
    const by = new Map(COLS.map((c) => [c.field, c]));
    const cards = [card(), card({ id: "c2", fn: "wavg" }), card({ id: "c3", field: "Name", fn: "sum" }),
                   card({ id: "c4", footer: { kind: "second", field: "Late", fn: "max" } })];
    expect(cardMeasures(cards, by)).toEqual([{ id: "c1", field: "Qty", fn: "sum" }, { id: "c4", field: "Qty", fn: "sum" },
                                            { id: "c4~2", field: "Late", fn: "max" }]);
    render(<SummaryCards cards={cards.slice(1, 2)} columns={COLS} data={data({})} />);
    expect(screen.getByLabelText("Ağırlıklı ortalama için başka bir sayı alanı seçilmeli")).toBeInTheDocument();
  });
});

describe("karşılaştırmalı kart", () => {
  it("iki planın değeri yan yana, üstlerinde planın adı; altında fark (karşılaştırılan − kendi plan) hedef yöne göre renkli; neden ipucunda", async () => {
    render(<SummaryCards cards={[card({ good: "up" })]} columns={COLS} compare={{ kind: "previous" }}
                         data={data({ c1: 3553 }, { compare_measures: { c1: { a: 4488, b: 3553, d: -935, p: -0.2083 } } })} />);
    const c = screen.getByRole("region", { name: "Toplam sipariş" });
    expect(within(c).getByTestId("card-pair")).toHaveTextContent("Güncel plan4.488Önceki plan3.553");
    expect(within(c).getByTestId("card-value-a")).toHaveClass("sc-summary-value");
    expect(within(c).getByTestId("card-value-b")).toHaveClass("sc-summary-value");
    const foot = within(c).getByTestId("card-compare");
    expect(foot).toHaveTextContent("▼ 935 (−%20,8)");
    expect(foot.querySelector(".sc-summary-delta")).toHaveAttribute("data-tone", "worse");
    act(() => foot.closest<HTMLElement>(".sc-tip-anchor")!.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })));
  });
});

function Panel({ initial, readOnly = false }: { initial: Card[]; readOnly?: boolean }) {
  const [cards, setCards] = useState(initial);
  return (
    <>
      <SummaryCardsPanel cards={cards} columns={COLS} baseColumns={COLS} visible={["Name", "Qty", "Late"]} readOnly={readOnly} onChange={setCards} onClose={() => undefined} />
      <output data-testid="state">{JSON.stringify(cards)}</output>
    </>
  );
}
const state = (): Card[] => JSON.parse(screen.getByTestId("state").textContent ?? "[]");

describe("yönetim paneli", () => {
  it("boşken \"Henüz kart yok.\"; + Kart ekle görünen ilk sayı kolonuyla Toplam; 6 kartta düğme yok", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[]} />);
    expect(screen.getByText("Henüz kart yok.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Kart ekle" }));
    expect(state()[0]).toEqual({ id: "c1", title: "Sipariş miktarı", field: "Qty", fn: "sum" });
    for (let i = 0; i < 5; i++) await user.click(screen.getByRole("button", { name: "Kart ekle" }));
    expect(state().map((c) => c.id)).toEqual(["c1", "c2", "c3", "c4", "c5", "c6"]);
    expect(screen.queryByRole("button", { name: "Kart ekle" })).toBeNull();
  });

  it("kaldır, yukarı ve aşağı taşı; ilk kartta yukarı, son kartta aşağı pasif", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[card(), card({ id: "c2", title: "Geciken", field: "Late" }), card({ id: "c3", title: "Müşteri sayısı", field: "Name", fn: "count" })]} />);
    expect(screen.getByRole("button", { name: "Yukarı taşı: 1. Toplam sipariş" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Aşağı taşı: 3. Müşteri sayısı" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Aşağı taşı: 1. Toplam sipariş" }));
    expect(state().map((c) => c.id)).toEqual(["c2", "c1", "c3"]);
    await user.click(screen.getByRole("button", { name: "Yukarı taşı: 3. Müşteri sayısı" }));
    expect(state().map((c) => c.id)).toEqual(["c2", "c3", "c1"]);
    await user.click(screen.getByRole("button", { name: "Kartı kaldır: 2. Müşteri sayısı" }));
    expect(state().map((c) => c.id)).toEqual(["c2", "c1"]);
  });

  it("kapalı liste: başlıkta alan ve yöntem; tıklayınca ayarlar açılır, yeniden tıklayınca kapanır; bir kart açık", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[card(), card({ id: "c2", title: "Geciken", field: "Late" })]} />);
    const first = screen.getByRole("listitem", { name: "1. Toplam sipariş" });
    expect(within(first).getByText("Sipariş miktarı · Toplam")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Başlık" })).toBeNull();
    const toggle = within(first).getByRole("button", { name: "1. Toplam sipariş: ayarları aç ya da kapat" });
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(within(first).getByRole("textbox", { name: "Başlık" })).toBeInTheDocument();
    expect(within(first).getByRole("group", { name: "Değer" })).toBeInTheDocument();
    expect(within(first).getByRole("group", { name: "Alt bilgi" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "2. Geciken: ayarları aç ya da kapat" }));
    expect(within(first).queryByRole("textbox", { name: "Başlık" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "2. Geciken: ayarları aç ya da kapat" }));
    expect(screen.queryByRole("textbox", { name: "Başlık" })).toBeNull();
  });

  it("alan değişince elle değiştirilmemiş başlık yeni alanın adını alır, değiştirilmiş başlık kalır; metin alanında yalnız Sayı", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[card({ title: "Sipariş miktarı" }), card({ id: "c2", title: "Benim başlığım" })]} />);
    await user.click(screen.getByRole("button", { name: "1. Sipariş miktarı: ayarları aç ya da kapat" }));
    const first = screen.getByRole("listitem", { name: "1. Sipariş miktarı" });
    await user.click(within(first).getByRole("button", { name: "Alan: Sipariş miktarı" }));
    await user.click(within(screen.getByRole("dialog", { name: "Alan" })).getByRole("button", { name: "Geciken" }));
    expect(state()[0]).toMatchObject({ field: "Late", title: "Geciken", fn: "sum" });
    await user.click(screen.getByRole("button", { name: "2. Benim başlığım: ayarları aç ya da kapat" }));
    const second = screen.getByRole("listitem", { name: "2. Benim başlığım" });
    await user.click(within(second).getByRole("button", { name: "Alan: Sipariş miktarı" }));
    await user.click(within(screen.getByRole("dialog", { name: "Alan" })).getByRole("button", { name: "Müşteri" }));
    expect(state()[1]).toMatchObject({ field: "Name", title: "Benim başlığım", fn: "count" });
    const fn = within(screen.getByRole("listitem", { name: "2. Benim başlığım" })).getByRole("combobox", { name: "Yöntem" });
    expect(within(fn).getByRole("option", { name: "Toplam" })).toBeDisabled();
    expect(within(fn).getByRole("option", { name: "Sayı" })).not.toBeDisabled();
  });

  it("ağırlıklı ortalamada Ağırlık alanı (yoksa uyarı); hedef yön; alt bilgi türleri; koşulsuz renk tam paletten", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[card({ field: "OnTime", title: "Zamanında" })]} />);
    await user.click(screen.getByRole("button", { name: "1. Zamanında: ayarları aç ya da kapat" }));
    const item = screen.getByRole("listitem", { name: "1. Zamanında" });
    await user.selectOptions(within(item).getByRole("combobox", { name: "Yöntem" }), "wavg");
    expect(within(item).getByRole("button", { name: /^Ağırlık alanı:/ })).toBeInTheDocument();
    expect(within(item).getByRole("alert")).toHaveTextContent("Ağırlıklı ortalama için başka bir sayı alanı seçilmeli");
    await user.click(within(item).getByRole("radio", { name: "Altı iyi" }));
    expect(state()[0].good).toBe("down");
    const kind = within(item).getByRole("combobox", { name: "Tür" });
    expect(within(kind).getAllByRole("option").map((o) => o.textContent)).toEqual(["Yok", "Hedef ve fark", "İkinci değer", "Serbest metin"]);
    await user.selectOptions(kind, "second");
    expect(state()[0].footer).toMatchObject({ kind: "second", field: "Qty", fn: "sum" });
    expect(within(item).getByRole("button", { name: "İkinci değerin alanı: Sipariş miktarı" })).toBeInTheDocument();
    await user.selectOptions(kind, "text");
    await user.type(within(item).getByRole("textbox", { name: "Metin" }), "Son hafta");
    expect(state()[0].footer).toEqual({ kind: "text", text: "Son hafta" });
    await user.click(within(item).getByRole("button", { name: "Zemin: Renksiz" }));
    expect(screen.getByRole("group", { name: "Tema renkleri" })).toBeInTheDocument();      // tam palet (sabit kısa liste yok)
    await user.click(within(screen.getByRole("group", { name: "Standart renkler" })).getAllByRole("button")[0]);
    expect(state()[0].fill).toMatch(/^#[0-9a-f]{6}$/);
  });

  it("renk kuralı: ekle (zemin ve yazı rengi), Hedef'e karşı (değer kutusu yok), kaldır; yüzde alanda değer yüzde; eski kural rengi okunur", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[card({ field: "OnTime", title: "Zamanında", rules: [{ op: "lt", against: "value", value: 0.5, color: "green" }] })]} />);
    await user.click(screen.getByRole("button", { name: "1. Zamanında: ayarları aç ya da kapat" }));
    const item = screen.getByRole("listitem", { name: "1. Zamanında" });
    const old = within(item).getByRole("group", { name: "Renk kuralları 1" });
    expect(within(old).getByRole("button", { name: "Zemin: #ddf0e4" })).toBeInTheDocument();     // eski Yeşil
    await user.click(within(item).getByRole("button", { name: "Renk kuralı: 1. Zamanında" }));
    expect(state()[0].rules![1]).toEqual({ op: "gt", against: "value", value: 0, fill: "#f7dcd5", text: "#9a2e1a" });
    const rule = within(item).getByRole("group", { name: "Renk kuralları 2" });
    const value = within(rule).getByRole("textbox", { name: "Değer" });
    await user.clear(value);
    await user.type(value, "95{Enter}");
    expect(state()[0].rules![1].value).toBeCloseTo(0.95);
    await user.click(within(rule).getByRole("radio", { name: "Hedef" }));
    expect(state()[0].rules![1]).toMatchObject({ op: "gt", against: "target", value: null });
    expect(within(rule).queryByRole("textbox", { name: "Değer" })).toBeNull();
    await user.click(within(old).getByRole("button", { name: "Yazı rengi: #254d3b" }));
    await user.click(within(screen.getByRole("group", { name: "Standart renkler" })).getAllByRole("button")[0]);
    expect(state()[0].rules![0].color).toBeUndefined();                                                // renk değişince yeni biçime geçer
    expect(state()[0].rules![0].fill).toBe("#ddf0e4");
    await user.click(within(item).getByRole("button", { name: "Kuralı kaldır 1" }));
    expect(state()[0].rules).toHaveLength(1);
  });

  it("salt okunur: alanlar pasif, ekleme, silme ve sıralama yok; neden başlığın ipucunda", async () => {
    const user = userEvent.setup();
    render(<Panel initial={[card({ rules: [{ op: "gt", against: "value", value: 1, fill: "#ff0000" }] })]} readOnly />);
    expect(screen.queryByRole("button", { name: "Kart ekle" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Kartı kaldır/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Yukarı taşı/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: "1. Toplam sipariş: ayarları aç ya da kapat" }));
    expect(screen.queryByRole("button", { name: /^Renk kuralı/ })).toBeNull();
    expect(screen.getByRole("textbox", { name: "Başlık" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Alan: Sipariş miktarı" })).toBeDisabled();
    expect(screen.getAllByRole("button", { name: /^Zemin:/ }).every((b) => (b as HTMLButtonElement).disabled)).toBe(true);
    act(() => screen.getByText("Özet kartlarını yönet", { selector: ".sc-summary-panel-title" }).closest<HTMLElement>(".sc-tip-anchor")!.focus());
    expect(await screen.findByRole("tooltip")).toHaveTextContent("yalnız şirket görünümlerinde");
  });
});

describe("tabloda", () => {
  useTableTestSetup();
  const CARDS: Card[] = [{ id: "c1", title: "Güvenlik stoğu", field: "SafetyStock", fn: "sum", target: 100 }];
  const standardWith = (cards: Card[]) => ({ definition: { v: 1 as const, columns: STANDARD_FIELDS.map((field) => ({ field })), pinned: 0, sort: [], filters: [], group_by: [], cards },
                                            warnings: [], updated_by_name: "Ad Admin", updated_at: "2026-11-11T10:00:00+00:00" });

  async function open(role: string, views?: ViewsResponse) {
    backend({ views: views ?? { views: [], default_view_id: null, standard: standardWith(CARDS), can_edit_standard: role === "Admin" || role === "System owner" },
              totals: { count: 202, measures: { c1: 80 } } as Partial<TotalsResponse> });
    renderApp("/tablo", meAs(role));
    await screen.findAllByRole("columnheader", {}, { timeout: 5000 });
  }

  it("kart satırı tablonun üstünde; değer toplam ucunun measures'ından, alansız ve ara toplamsız", async () => {
    await open("Key user");
    const row = await screen.findByRole("group", { name: "Özet kartları" });
    await waitFor(() => expect(within(row).getByTestId("card-value")).toHaveTextContent("80"));
    const req = calls.totals.find((t) => (t as { measures?: unknown }).measures) as unknown as { fields: string[]; aggregates: object; measures: unknown[] };
    expect(req.fields).toEqual([]);
    expect(req.aggregates).toEqual({});
    expect(req.measures).toEqual([{ id: "c1", field: "SafetyStock", fn: "sum" }]);
    expect(within(row).getByRole("progressbar")).toHaveAttribute("aria-valuenow", "80");
  });

  it("⚙ menüsünde \"Özet kartlarını yönet\" yalnız fonksiyon 107 yazma yetkisinde (Key user görür, yönetemez)", async () => {
    const user = userEvent.setup();
    await open("Key user");
    await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
    expect(screen.queryByRole("menuitem", { name: "Özet kartlarını yönet" })).toBeNull();
  });

  it("Admin Standart'ta kart ekler (kaydedilmemiş değişiklik); kişisel görünümde panel salt okunur", async () => {
    const user = userEvent.setup();
    const personal = savedView(7, "Benim", { columns: STANDARD_FIELDS.map((field) => ({ field })), cards: CARDS }, { is_shared: false, is_owner: true });
    await open("Admin", { views: [personal], default_view_id: null, standard: standardWith(CARDS), can_edit_standard: true });
    await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
    await user.click(screen.getByRole("menuitem", { name: "Özet kartlarını yönet" }));
    const panel = screen.getByRole("complementary", { name: "Özet kartlarını yönet" });
    await user.click(within(panel).getByRole("button", { name: "Kart ekle" }));
    await waitFor(() => expect(within(screen.getByRole("group", { name: "Özet kartları" })).getAllByRole("region")).toHaveLength(2));
    expect(screen.getByRole("button", { name: "Tablo ayarları" })).toHaveAttribute("title", expect.stringContaining("Kaydedilmemiş"));
    await user.click(within(panel).getByRole("button", { name: "Kapat" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "Görünüm" }), "7");
    await user.click(await screen.findByRole("button", { name: "Değişiklikleri bırak" }));
    await waitFor(() => expect(within(screen.getByRole("group", { name: "Özet kartları" })).getAllByRole("region")).toHaveLength(1));
    await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
    await user.click(screen.getByRole("menuitem", { name: "Özet kartlarını yönet" }));
    const ro = screen.getByRole("complementary", { name: "Özet kartlarını yönet" });
    expect(within(ro).queryByRole("button", { name: "Kart ekle" })).toBeNull();
    await user.click(within(ro).getByRole("button", { name: "1. Güvenlik stoğu: ayarları aç ya da kapat" }));
    expect(within(ro).getByRole("textbox", { name: "Başlık" })).toBeDisabled();
  });

  it("Farklı kaydet kişisel görünüme türediği görünümün kayıtlı kartlarını taşır (kopya); kaydedilmemiş kart değişikliği taşınmaz", async () => {
    const user = userEvent.setup();
    await open("Admin");
    await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
    await user.click(screen.getByRole("menuitem", { name: "Özet kartlarını yönet" }));
    await user.click(within(screen.getByRole("complementary", { name: "Özet kartlarını yönet" })).getByRole("button", { name: "Kart ekle" }));
    await waitFor(() => expect(within(screen.getByRole("group", { name: "Özet kartları" })).getAllByRole("region")).toHaveLength(2));
    await user.click(screen.getByRole("button", { name: "Tablo ayarları" }));
    await user.click(screen.getByRole("menuitem", { name: "Farklı kaydet" }));
    const dialog = screen.getByRole("dialog", { name: "Farklı kaydet" });
    await user.type(within(dialog).getByLabelText(/Görünüm adı/), "Benim");
    await user.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.views.some((c) => c.method === "POST")).toBe(true));
    const body = calls.views.filter((c) => c.method === "POST").at(-1)!.body as { is_shared: boolean; definition: { cards?: Card[] } };
    expect(body.is_shared).toBe(false);
    expect(body.definition.cards).toEqual(CARDS);
    await waitFor(() => expect(within(screen.getByRole("group", { name: "Özet kartları" })).getAllByRole("region")).toHaveLength(1));
  });
});

