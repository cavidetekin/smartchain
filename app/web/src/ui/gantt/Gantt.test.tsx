// Gantt çizimi (K-208, docs/12 "Gantt standardı"): tek satır eksen ve bugün, satır başlığı sütunları (alt satır, genişlik sürüklenerek), kutular
// (kutu bilgisi ve alan başına yazı kalınlığı, renk, ikon ve ikon rengi), oransal dolgu, çok dönemli kutu ve dönem filtresinde kırpılması, kutular
// bölmede ortalı, açıklama şeridi ve notlar, ortak ipucu bileşeninde ipucu tablosu (~0,6 sn gecikmeli, kutudan kutuya geçerken süre baştan), seçili
// kutular (çerçeve; çoklu), tek tık, Ctrl + tık ve sağ tık, satır başlığına tık ve sağ tık, odak (belirgin ·
// soluk), pegging okları, sürükle-bırak (hedef vurgusu, olay, sabitlenmiş kayıt), yakınlaştırma, Ctrl + tekerlek, Sığdır, anlık görüntü, boş durumlar.
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { createRef } from "react";
import { describe, expect, it, vi } from "vitest";

import { useTableTestSetup } from "../../table/testBackend";
import { tokenColor } from "../palette";
import { TIP_DELAY_MS } from "../Tooltip";
import { Gantt, type GanttApi, type GanttAxisData } from "./Gantt";
import { boxKey, type GanttConfig } from "./ganttModel";
import { CL, CL_BOXES, COLUMNS, GP, GP_BOXES, GROUP, HEAT, PERIODS, ROWS, SPAN_BOX } from "./testGantt";

useTableTestSetup();

const DATA: Record<string, GanttAxisData> = { [GP]: { columns: COLUMNS[GP], boxes: GP_BOXES }, [CL]: { columns: COLUMNS[CL], boxes: CL_BOXES } };
const rgb = (hex: string) => `rgb(${parseInt(hex.slice(1, 3), 16)}, ${parseInt(hex.slice(3, 5), 16)}, ${parseInt(hex.slice(5, 7), 16)})`;

function draw(config: GanttConfig, extra: Partial<Parameters<typeof Gantt>[0]> = {}) {
  const onPick = vi.fn(), onZoom = vi.fn();
  const api = createRef<GanttApi>();
  const props = { rows: ROWS, rowLabels: ["Kaynak grubu"], periods: PERIODS, today: "2026-11-28", config, data: config.axes.map((a) => DATA[a.source]),
                  zoom: 1, onZoom, picked: null, onPick, fontSize: 13, api, ...extra };
  const out = render(<Gantt {...props} />);
  return { ...out, onPick, onZoom, api, props };
}
const boxes = () => [...document.querySelectorAll<HTMLElement>(".sc-gantt-box")];
const rowOf = (id: number) => document.querySelector<HTMLElement>(`.sc-gantt-row[data-row="${id}"]`)!;
const loadsOf = (id: number) => [...rowOf(id).querySelectorAll<HTMLElement>(".sc-gantt-box:not(.is-fill)")];

describe("Gantt", () => {
  it("tek satır eksen: haftalık dönemde hafta ve başlangıç günü, aylıkta ay; tam aralık ipucunda; bugünün dönemi işaretli; satır başlığında ad ve alt satır", () => {
    draw(HEAT);
    expect(document.querySelectorAll(".sc-gantt-tier")).toHaveLength(1);
    const periods = [...document.querySelectorAll(".sc-gantt-th")];
    expect(periods.map((e) => e.textContent)).toEqual(["H48 · 27.11", "H49 · 30.11", "H50 · 07.12", "Oca 2027"]);
    expect(periods.map((e) => e.getAttribute("aria-current"))).toEqual(["date", null, null, null]);
    expect(periods[1]).toHaveAttribute("title", "H49 2026 · 30.11.2026 – 06.12.2026");
    expect(screen.getByTestId("gantt-today")).toBeInTheDocument();
    expect(document.querySelector(".sc-gantt-corner")).toHaveTextContent("Kaynak grubu");
    expect(within(rowOf(1)).getByText("ISL5")).toBeInTheDocument();
    expect(within(rowOf(1)).getByText("Isıl işlem")).toBeInTheDocument();
  });

  it("satır başlığı sütunları: alanlar yan yana, solda sabit; alt satır isteğe bağlı; genişlik kenarı sürüklenerek değişir", () => {
    const onColumnWidth = vi.fn();
    const two = { ...HEAT, row: { columns: [{ field: "Code", sub: "Name", width: 10 }, { field: "Name", sub: null, width: 8 }] } };
    const rows = [{ id: 1, cells: [{ title: "ISL5", sub: "Isıl işlem" }, { title: "Isıl işlem", sub: "" }] }, { id: 2, cells: [{ title: "CG-MON", sub: "Montaj" }, { title: "Montaj", sub: "" }] }];
    draw(two, { rows, rowLabels: ["Grup kodu", "Grup adı"], onColumnWidth });
    expect([...document.querySelectorAll(".sc-gantt-corner .sc-gantt-rh-cell")].map((e) => e.textContent)).toEqual(["Grup kodu", "Grup adı"]);
    const cells = [...rowOf(1).querySelectorAll<HTMLElement>(".sc-gantt-rh-cell")];
    expect(cells.map((c) => c.style.width)).toEqual(["10rem", "8rem"]);
    expect(cells[1].querySelector(".sc-gantt-rh-sub")).toBeNull();                         // ikinci sütunda alt satır yok
    expect(parseFloat(document.querySelector<HTMLElement>(".sc-gantt-today")!.style.left)).toBeCloseTo(18 + 10 / 3);   // izlek sütunların sağından
    const handle = screen.getByRole("separator", { name: "Grup kodu sütununun genişliği" });
    fireEvent.mouseDown(handle, { clientX: 100 });
    fireEvent.mouseMove(document, { clientX: 152 });
    fireEvent.mouseUp(document);
    expect(onColumnWidth).toHaveBeenLastCalledWith(0, 14);                                    // 52 px = 4 rem
  });

  it("ısı haritası: her hücrede doluluk yazar (U-3), renk doluluk skalasından; kutu bölmede ortalı, dört yanda eşit boşluk", () => {
    draw(HEAT);
    const first = within(rowOf(1)).getAllByRole("button");
    expect(first.map((b) => b.textContent)).toEqual(["%130,4", "%95,0", "%75,0", "%45,0"]);
    expect(first.map((b) => b.style.background)).toEqual(["occ-over-bg", "occ-risk-bg", "occ-high-bg", "occ-normal-bg"].map((t) => rgb(tokenColor(t))));
    expect(within(rowOf(2)).getAllByRole("button").map((b) => b.textContent)).toEqual(["%20,0", "", "%90,0", "%100,0"]);
    // satır 44 px, kutu 30 px: üstte 7 px; yanlarda da 7 px (dönem 10 rem)
    expect(parseFloat(first[1].style.top)).toBeCloseTo(7 / 13);
    expect(parseFloat(first[1].style.left)).toBeCloseTo(10 + 7 / 13);
    expect(parseFloat(first[1].style.width)).toBeCloseTo(10 - 14 / 13);
  });

  it("ipucu uygulamanın ortak ipucu bileşeninde iki sütunlu tablo: solda alan adı, sağda değer (sayı sağa yaslı); tarayıcının ipucu yok", async () => {
    draw(HEAT);
    const box = within(rowOf(1)).getAllByRole("button")[0];
    expect(box).not.toHaveAttribute("title");
    fireEvent.mouseEnter(box);
    const tip = await screen.findByRole("tooltip");
    const rows = [...tip.querySelectorAll("tr")].map((tr) => [tr.querySelector("th")!.textContent, tr.querySelector("td")!.textContent]);
    expect(rows.slice(0, 4)).toEqual([["Kapasite", "100,00"], ["Ek mesai", "0,00"], ["Yük", "130,40"], ["Doluluk", "%130,4"]]);
    expect(tip.querySelector("thead")).toBeNull();
    expect(tip.querySelector("td")).toHaveClass("is-num");
    fireEvent.mouseLeave(box);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("açıklama şeridi: kurallar, Diğerleri ve notlar", () => {
    draw(HEAT, { notes: ["3 kutu plan ufkunun dışında kaldı"] });
    const legend = screen.getByRole("list", { name: "Açıklama" });
    expect(within(legend).getAllByRole("listitem").map((li) => li.textContent)).toEqual(
      ["Doluluk boş", "Doluluk > %100,0", "Doluluk < %40,0", "Doluluk < %70,0", "Doluluk < %90,0", "Diğerleri", "3 kutu plan ufkunun dışında kaldı"]);
  });

  it("Kaynak grubu: oransal kutu değer kadar dolar; yük kutularında kutu bilgisi alan başına kalınlıkla, renk ve ikonlar", () => {
    const bold = { ...GROUP, axes: [GROUP.axes[0], { ...GROUP.axes[1], weights: { SupplyNo: "bold" as const, MaterialCode: "light" as const } }] };
    draw(bold);
    const fills = [...rowOf(1).querySelectorAll<HTMLElement>(".sc-gantt-box.is-fill")];
    expect(fills.map((b) => b.querySelector<HTMLElement>(".sc-gantt-fill")!.dataset.fill)).toEqual(["100", "95", "75", "45"]);
    expect(fills.every((b) => b.classList.contains("is-vertical"))).toBe(true);
    expect(fills[0].querySelector<HTMLElement>(".sc-gantt-fill")!.style.background).toBe(rgb(tokenColor("status-over")));
    const loads = loadsOf(1);
    expect(loads.map((b) => b.textContent)).toEqual(["ÜP-0001 · YM-001", "WO-5012 · YM-001", "ÜP-0002 · YM-001", "ÜP-0003 · YM-002"]);
    expect([...loads[0].querySelectorAll<HTMLElement>(".sc-gantt-box-text > span")].map((s) => s.style.fontWeight)).toEqual(["600", "400"]);
    expect(loads.map((b) => b.style.background)).toEqual([tokenColor("chart-1"), tokenColor("chart-4"), tokenColor("chart-1"), tokenColor("chart-1")].map(rgb));
    expect(loads.map((b) => b.querySelectorAll(".sc-rule-icon").length)).toEqual([1, 0, 1, 0]);
    const tops = loads.slice(0, 3).map((b) => parseFloat(b.style.top));
    expect(tops[0]).toBeLessThan(tops[1]);
    expect(tops[1]).toBeLessThan(tops[2]);
    expect(loads[0].style.left).toBe(loads[1].style.left);
  });

  it("çok dönemli kutu Başlangıç'ın döneminden Bitiş'in dönemine uzanır; dönem filtresinde görünen kısma kırpılır; ipucunda gerçek tarihler", async () => {
    const axis = { ...GROUP.axes[1], end: "PeriodEnd" };
    const config = { ...HEAT, axes: [axis] };
    const { unmount } = draw(config, { data: [{ columns: COLUMNS[CL], boxes: [SPAN_BOX] }] });
    const span = loadsOf(2)[0];
    const inset = parseFloat(span.style.left) - 10;
    expect(inset).toBeGreaterThan(0);                                                       // ikinci dönemin başı + yan boşluk
    expect(parseFloat(span.style.width)).toBeCloseTo(36 - 2 * inset);                      // 10 + 10 + 16 rem
    fireEvent.mouseEnter(span);
    const tip = await screen.findByRole("tooltip");
    expect([...tip.querySelectorAll("tr")].map((r) => r.textContent).slice(-1)).toEqual(["Bitiş15.03.2027"]);
    unmount();
    draw(config, { data: [{ columns: COLUMNS[CL], boxes: [SPAN_BOX] }], range: { from: 3, to: null } });
    const clipped = loadsOf(2)[0];
    expect(parseFloat(clipped.style.left)).toBeCloseTo(inset);                             // filtrenin ilk dönemi
    expect(parseFloat(clipped.style.width)).toBeCloseTo(26 - 2 * inset);
  });

  it("tek tık kutuyu seçer, Ctrl (⌘) + tık seçime ekler; sağ tık menüyü ister; çift tık bir şey yapmaz; seçili kutular çerçeveli", () => {
    const onMenu = vi.fn();
    const { onPick, rerender, props } = draw(GROUP, { onMenu });
    const load = loadsOf(1)[1];
    fireEvent.click(load);
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ axis: 1, key: boxKey(1, CL_BOXES[1]), box: CL_BOXES[1] }), false);
    fireEvent.click(load, { ctrlKey: true });
    expect(onPick).toHaveBeenLastCalledWith(expect.objectContaining({ key: boxKey(1, CL_BOXES[1]) }), true);
    fireEvent.click(load, { metaKey: true });
    expect(onPick).toHaveBeenLastCalledWith(expect.objectContaining({ key: boxKey(1, CL_BOXES[1]) }), true);
    fireEvent.contextMenu(load);
    expect(onMenu).toHaveBeenCalledWith(expect.objectContaining({ axis: 1, box: CL_BOXES[1] }), load);
    onPick.mockClear();
    fireEvent.doubleClick(load);
    expect(onPick).not.toHaveBeenCalled();
    rerender(<Gantt {...props} picked={boxKey(1, CL_BOXES[1])} />);
    expect(boxes().filter((b) => b.classList.contains("is-picked")).map((b) => b.textContent)).toEqual(["WO-5012 · YM-001"]);
    expect(boxes().find((b) => b.classList.contains("is-picked"))).toHaveAttribute("aria-pressed", "true");
    rerender(<Gantt {...props} picked={[boxKey(1, CL_BOXES[0]), boxKey(1, CL_BOXES[1])]} />);
    expect(boxes().filter((b) => b.classList.contains("is-picked"))).toHaveLength(2);
  });

  it("satır başlığı: tık satırı seçer (Enter da), sağ tık menüsünü ister; seçili satırın başlığı vurgulu; verilmezse tıklanmaz", () => {
    const onRowPick = vi.fn(), onRowMenu = vi.fn();
    const { rerender, props } = draw(HEAT, { onRowPick, onRowMenu });
    const head = rowOf(2).querySelector<HTMLElement>(".sc-gantt-rh")!;
    expect(head).toHaveAttribute("role", "button");
    expect(head).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(head);
    expect(onRowPick).toHaveBeenCalledWith(2);
    fireEvent.keyDown(head, { key: "Enter" });
    expect(onRowPick).toHaveBeenCalledTimes(2);
    fireEvent.contextMenu(head);
    expect(onRowMenu).toHaveBeenCalledWith(2, head);
    rerender(<Gantt {...props} pickedRow={2} />);
    expect(rowOf(2).querySelector(".sc-gantt-rh")).toHaveClass("is-picked");
    expect(rowOf(1).querySelector(".sc-gantt-rh")).not.toHaveClass("is-picked");
    rerender(<Gantt {...props} onRowPick={undefined} onRowMenu={undefined} />);
    expect(rowOf(2).querySelector(".sc-gantt-rh")).not.toHaveAttribute("role");
  });

  it("ipucu gecikmesi: ~0,6 sn beklemeden açılmaz, kutuya asılı kalır; kutudan kutuya geçerken süre baştan başlar; fare çıkınca kapanır", () => {
    vi.useFakeTimers();
    try {
      draw(HEAT);
      const [a, b] = within(rowOf(1)).getAllByRole("button");
      fireEvent.mouseEnter(a);
      act(() => { vi.advanceTimersByTime(TIP_DELAY_MS - 100); });
      expect(screen.queryByRole("tooltip")).toBeNull();
      fireEvent.mouseLeave(a);
      fireEvent.mouseEnter(b);                                                  // kutudan kutuya: süre baştan
      act(() => { vi.advanceTimersByTime(TIP_DELAY_MS - 100); });
      expect(screen.queryByRole("tooltip")).toBeNull();
      act(() => { vi.advanceTimersByTime(100); });
      const tip = screen.getByRole("tooltip");
      const at = tip.style.top;
      fireEvent.mouseMove(b, { clientX: 400, clientY: 300 });                  // fareyle gezmez
      expect(screen.getByRole("tooltip").style.top).toBe(at);
      fireEvent.mouseLeave(b);
      expect(screen.queryByRole("tooltip")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("odak: ilgili kutular belirgin, ötekiler soluk; odak alanı olmayan kutu etkilenmez; pegging oku seçilenden bağlı kutuya", () => {
    const focusOf = (axis: number, box: { values: Record<string, unknown> }) => (axis === 0 ? null : box.values.MaterialCode === "YM-001" ? "on" as const : "off" as const);
    draw(GROUP, { focusOf, arrows: { from: boxKey(1, CL_BOXES[0]), to: [{ key: boxKey(1, CL_BOXES[3]), direction: "up" }, { key: boxKey(1, CL_BOXES[4]), direction: "down" }] } });
    expect(loadsOf(1).map((b) => (b.classList.contains("is-dim") ? "soluk" : b.classList.contains("is-focus") ? "belirgin" : ""))).toEqual(["belirgin", "belirgin", "belirgin", "soluk"]);
    expect([...rowOf(1).querySelectorAll(".sc-gantt-box.is-fill")].some((b) => b.classList.contains("is-dim"))).toBe(false);
    const arrows = screen.getByTestId("gantt-arrows");
    expect(arrows.querySelectorAll("path[marker-end]")).toHaveLength(2);
    expect(arrows.querySelectorAll("path:not([marker-end])")).toHaveLength(1);         // yalnız ok ucunun şekli; hale yok
  });

  it("sürükle-bırak olayı karşılayan ekran yoksa (onMove yok) kapalı: izin olsa da kutu tutulmaz, imleç değişmez, hedef çıkmaz", () => {
    draw(GROUP, { dragOf: () => true as const });
    const grid = screen.getByTestId("gantt-grid");
    grid.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1000, bottom: 600, width: 1000, height: 600, x: 0, y: 0, toJSON: () => ({}) });
    expect(document.querySelectorAll(".sc-gantt-box.is-draggable, .sc-gantt-box.is-locked")).toHaveLength(0);
    fireEvent.mouseDown(loadsOf(1)[1], { button: 0, clientX: 13 * 16 });
    fireEvent.mouseMove(document, { clientX: 13 * 36 });
    expect(screen.queryByTestId("gantt-drop")).toBeNull();
    fireEvent.mouseUp(document);
  });

  it("sürükle-bırak: izinli kutu sürüklenir, hedef dönem vurgulanır, bırakınca olay; sabitlenmiş kutu taşınmaz (ipucunda neden)", async () => {
    const onMove = vi.fn();
    const dragOf = (_axis: number, box: { values: Record<string, unknown> }) => (box.values.IsFixed ? "Sabitlenmiş kayıt taşınmaz" : true as const);
    draw(GROUP, { dragOf, onMove });
    const grid = screen.getByTestId("gantt-grid");
    grid.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1000, bottom: 600, width: 1000, height: 600, x: 0, y: 0, toJSON: () => ({}) });
    const [fixed, free] = loadsOf(1);
    expect(fixed).toHaveClass("is-locked");
    expect(free).toHaveClass("is-draggable");
    fireEvent.mouseDown(fixed, { button: 0, clientX: 13 * 16 });
    fireEvent.mouseMove(document, { clientX: 13 * 36 });
    fireEvent.mouseUp(document);
    expect(onMove).not.toHaveBeenCalled();
    fireEvent.mouseEnter(fixed);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Sabitlenmiş kayıt taşınmaz");
    fireEvent.mouseLeave(fixed);
    fireEvent.mouseDown(free, { button: 0, clientX: 13 * 16 });                             // ilk dönemin içi (satır başlığı 15,5 rem)
    fireEvent.mouseMove(document, { clientX: 13 * 36 });                                   // üçüncü dönem
    expect(screen.getByTestId("gantt-drop")).toBeInTheDocument();
    fireEvent.mouseUp(document);
    expect(onMove).toHaveBeenCalledWith(expect.objectContaining({ axis: 1, box: CL_BOXES[1], from: PERIODS[0].start, to: PERIODS[2].start, toEnd: PERIODS[2].start }));
    expect(screen.queryByTestId("gantt-drop")).toBeNull();
  });

  it("yakınlaştırma yalnız sütun genişliğini değiştirir: eksen dönem dönem kalır", () => {
    const widths = () => [...document.querySelectorAll<HTMLElement>(".sc-gantt-th")].map((e) => e.style.width);
    const { unmount } = draw(HEAT);
    expect(widths()).toEqual(["10rem", "10rem", "10rem", "16rem"]);
    unmount();
    draw(HEAT, { zoom: 0.5 });
    expect(widths()).toEqual(["5rem", "5rem", "5rem", "8rem"]);
  });

  it("Ctrl + tekerlek yakınlaştırır (tekerlek tek başına kaydırır); Sığdır görünen genişliğe göre; anlık görüntü görünen bölgenin kutularını verir", () => {
    const { onZoom, api } = draw(HEAT);
    const grid = screen.getByTestId("gantt-grid");
    fireEvent.wheel(grid, { deltaY: -100 });
    expect(onZoom).not.toHaveBeenCalled();
    fireEvent.wheel(grid, { deltaY: -100, ctrlKey: true });
    expect(onZoom).toHaveBeenCalledWith(1.22);
    Object.defineProperty(grid, "clientWidth", { configurable: true, value: 13 * (15.5 + 23) });
    expect(api.current!.fit()).toBeCloseTo(0.5);
    Object.defineProperty(grid, "clientHeight", { configurable: true, value: 600 });
    const shot = api.current!.snapshot()!;
    expect(shot.rowHeads.map((h) => h.label)).toEqual(["Kaynak grubu"]);
    expect(shot.heads[0].label).toBe("H48 · 27.11");
    expect(shot.boxes.length).toBeGreaterThan(0);
    expect(shot.rows[0].cells[0]).toMatchObject({ title: "ISL5", sub: "Isıl işlem" });
    // Tümü: kaydırmadan bağımsız bütün satırlar ve dönemler
    grid.scrollTop = 400;
    Object.defineProperty(grid, "clientHeight", { configurable: true, value: 10 });
    const all = api.current!.snapshot({ all: true })!;
    expect(all.heads.map((h) => h.label)).toEqual(["H48 · 27.11", "H49 · 30.11", "H50 · 07.12", "Oca 2027"]);
    expect(all.rows.map((r) => r.cells[0].title)).toEqual(["ISL5", "CG-MON"]);
    expect(all.width).toBe(13 * (15.5 + 46));
  });

  it("satır ya da dönem yoksa açıklama yazar", () => {
    const { unmount } = draw(HEAT, { rows: [] });
    expect(screen.getByText("Gösterilecek satır yok.")).toBeInTheDocument();
    unmount();
    draw(HEAT, { periods: [] });
    expect(screen.getByText("Senaryonun plan dönemi yok.")).toBeInTheDocument();
  });
});
