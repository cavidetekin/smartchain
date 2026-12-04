// Gantt modeli (K-208, docs/12 "Gantt standardı"): koşullar (ekranda yazan yuvarlanmış değere), ısı haritasının renk kademeleri (elle kurulmuş
// örnek), alana göre renk, dolgu oranı, açıklama şeridi, zaman ekseni (tek satır başlık, bugün, yakınlaştırma yalnız genişlik), dönem filtresi,
// ayarın tam biçime getirilmesi ve hazır ayarın görünüm anahtarları olmadan karşılaştırılması, bölme ve eksen yerleşimi.
import { describe, expect, it } from "vitest";

import { tokenColor } from "../palette";
import {
  axisFields, colorOf, CYCLE, emptyBox, fillRatio, fitZoom, focusField, ganttKey, headerRem, iconsOf, inRange, layoutBoxes, legendOf, matches, newAxis, normalizeGantt,
  periodHeader, placeBox, placeRow, presetOf, relativeRange, SEPARATORS, timeAxis, valueColors,
} from "./ganttModel";
import { CL, CL_BOXES, CL_COLUMNS, COLUMNS, GP, GP_BOXES, GROUP, HEAT, PERIODS, SOURCES, SPAN_BOX } from "./testGantt";

const tone = (name: string) => tokenColor(name);
const util = COLUMNS[GP].get("Utilization")!;

describe("kutu bilgisi ayracı ve boş kutu (K-216)", () => {
  it("ayraç · ya da /; eski ayar varsayılanla (·, boş kutu çizilir); boş kutu: kutu bilgisi alanlarının hepsi boş ya da 0", () => {
    const axis = normalizeGantt({ ...HEAT, row: HEAT.row, axes: [{ ...HEAT.axes[0], info: ["A", "B"] }] }).axes[0];
    expect([axis.separator, axis.empty, SEPARATORS.slash]).toEqual(["dot", "show", " / "]);
    expect(emptyBox(axis, { A: 0, B: null })).toBe(true);
    expect(emptyBox(axis, { A: 0, B: 3 })).toBe(false);
    expect(emptyBox({ ...axis, info: [] }, {})).toBe(false);
  });
});

describe("koşullar", () => {
  it("sayıda koşul ekranda yazan yuvarlanmış değere uygulanır (yüzde, alanın ondalığıyla)", () => {
    expect(matches({ op: "lt", value: 0.9 }, 0.8994, util)).toBe(true);      // %89,9 < %90,0
    expect(matches({ op: "lt", value: 0.9 }, 0.8996, util)).toBe(false);     // %90,0 yazar
    expect(matches({ op: "gt", value: 1 }, 1.0004, util)).toBe(false);       // %100,0 yazar: aşım değil
    expect(matches({ op: "gt", value: 1 }, 1.0006, util)).toBe(true);        // %100,1
    expect(matches({ op: "eq", value: 0.5 }, 0.50004, util)).toBe(true);
    expect(matches({ op: "between", min: 0.4, max: 0.7 }, 0.7, util)).toBe(true);
  });

  it("boş değer yalnız `empty` ve `always` koşulunu tutar; metin Türkçe büyük-küçük harfe duyarsız; liste ve alan karşılaştırması", () => {
    expect(matches({ op: "empty" }, null, util)).toBe(true);
    expect(matches({ op: "lt", value: 0.4 }, null, util)).toBe(false);
    expect(matches({ op: "always" }, null, util)).toBe(true);
    expect(matches({ op: "equals", value: "SİPARİŞ" }, "Sipariş", undefined)).toBe(true);
    expect(matches({ op: "contains", value: "par" }, "Sipariş", undefined)).toBe(true);
    expect(matches({ op: "starts_with", value: "üp" }, "ÜP-0001", undefined)).toBe(true);
    expect(matches({ op: "in", values: [true] }, true, undefined)).toBe(true);
    expect(matches({ op: "in", values: [true] }, false, undefined)).toBe(false);
    expect(matches({ op: "gt", field_ref: "Capacity" }, 120, undefined, { Capacity: 100 })).toBe(true);
    expect(matches({ op: "lt", value: "2026-12-01" }, "2026-11-30", undefined)).toBe(true);
  });
});

describe("renk ve ikon", () => {
  it("ısı haritası: doluluk skalasının kademeleri (elle kurulmuş örnek)", () => {
    const axis = HEAT.axes[0];
    const colors = GP_BOXES.map((b) => colorOf(axis, b, COLUMNS[GP], new Map()));
    expect(colors).toEqual([
      tone("occ-over-bg"),     // %130,4
      tone("occ-risk-bg"),     // %95,0
      tone("occ-high-bg"),     // %75,0
      tone("occ-normal-bg"),   // %45,0
      tone("occ-low-bg"),      // %20,0
      tone("occ-low-bg"),      // boş (kapasite yok)
      tone("occ-risk-bg"),     // %89,96 → %90,0 yazar: risk
      tone("occ-risk-bg"),     // %100,04 → %100,0 yazar: risk, aşım değil
    ]);
  });

  it("alana göre renk: ayardaki harita; haritada olmayan değer paletten kalıcı renk (seçenek sırası ya da değerden türetilen)", () => {
    const axis = GROUP.axes[1];
    const byValue = valueColors(axis.color, [...CL_BOXES, { ...CL_BOXES[0], values: { ...CL_BOXES[0].values, Source: "Fason" } }], COLUMNS[CL]);
    expect(Object.fromEntries(byValue)).toMatchObject({ Plan: tone("chart-1"), "Sipariş": tone("chart-4") });
    expect(CYCLE).toContain(byValue.get("Fason"));
    // haritasız: seçenek listesindeki sıra; aynı değer her seferinde ve başka kutu kümesiyle de aynı rengi alır
    const plain = { type: "field" as const, field: "Source" };
    expect(valueColors(plain, CL_BOXES, COLUMNS[CL]).get("Sipariş")).toBe(CYCLE[1]);
    const a = valueColors({ type: "field", field: "SupplyNo" }, CL_BOXES).get("WO-5012");
    expect(valueColors({ type: "field", field: "SupplyNo" }, CL_BOXES.slice(1, 2)).get("WO-5012")).toBe(a);
    expect(colorOf(axis, CL_BOXES[1], COLUMNS[CL], byValue)).toBe(tone("chart-4"));
    expect(valueColors(HEAT.axes[0].color, GP_BOXES).size).toBe(0);
  });

  it("ikonlar koşulu tutan kutuda; dolgu oranı 0–1 arasında (aşım tam dolu, boş 0)", () => {
    const axis = GROUP.axes[1];
    expect(CL_BOXES.map((b) => iconsOf(axis, b, COLUMNS[CL]).map((i) => i.icon))).toEqual([["dot"], [], ["flag"], [], []]);
    const colored = { ...axis, icons: [{ ...axis.icons[0], color: "#123456" }] };
    expect(iconsOf(colored, CL_BOXES[0], COLUMNS[CL])).toEqual([{ icon: "dot", color: "#123456" }]);
    expect(GP_BOXES.slice(0, 2).map((b) => fillRatio(GROUP.axes[0], b))).toEqual([1, 0.95]);
    expect(fillRatio(GROUP.axes[0], GP_BOXES[5])).toBe(0);
  });

  it("kutu ucundan istenen alanlar: kutu bilgisi, ipucu, dolgu, renk ve ikon alanları (yinelenmeden)", () => {
    expect(axisFields(GROUP.axes[0])).toEqual(["Utilization", "Capacity", "Overtime", "Load", "UtilizationWithOvertime", "FreeCapacity", "Overload"]);
    expect(axisFields(GROUP.axes[1])).toEqual(["SupplyNo", "MaterialCode", "Source", "MaterialName", "ProductionQuantity", "CapacityUsage", "PeriodStart", "IsFixed", "IsManual"]);
    expect(axisFields(GROUP.axes[1], ["AllocationKey", "IsFixed"]).slice(-1)).toEqual(["AllocationKey"]);   // ek alanlar (odak, sabitleme) yinelenmeden
  });

  it("açıklama şeridi: kurallar sırayla ve Diğerleri; alana göre değerler; ikon koşulları", () => {
    const columns = (s: string) => COLUMNS[s];
    expect(legendOf(HEAT, columns, [new Map()]).map((l) => l.label)).toEqual(["Doluluk boş", "Doluluk > %100,0", "Doluluk < %40,0", "Doluluk < %70,0", "Doluluk < %90,0", "Diğerleri"]);
    const group = legendOf(GROUP, columns, [new Map(), valueColors(GROUP.axes[1].color, CL_BOXES)]);
    expect(group.map((l) => l.label)).toEqual(["Doluluk > %100,0", "Doluluk < %90,0", "Diğerleri", "Plan", "Sipariş", "Sabitlendi Evet", "Elle değiştirildi Evet"]);
    expect(group.filter((l) => l.icon).map((l) => l.icon)).toEqual(["dot", "flag"]);
  });
});

describe("zaman ekseni", () => {
  it("tek satır: haftalık \"H48 · 27.11\", aylık \"Oca 2027\"; sütun genişliği dönem tipine göre; bugün kendi döneminin içinde", () => {
    const t = timeAxis(PERIODS, 1, "2026-11-28");
    expect(t.columns.map((c) => c.width)).toEqual([10, 10, 10, 16]);
    expect(t.columns.map((c) => periodHeader(c.period))).toEqual(["H48 · 27.11", "H49 · 30.11", "H50 · 07.12", "Oca 2027"]);
    expect(periodHeader({ ...PERIODS[0], type: "Gün", label: "27.11.2026" })).toBe("27.11");
    expect(periodHeader({ ...PERIODS[0], label: "Hafta" })).toBe("Hafta · 27.11");
    expect(t.columns.map((c) => c.today)).toEqual([true, false, false, false]);
    expect(t.todayX).toBeCloseTo(10 / 3);          // üç günlük dönemin ikinci günü
    expect(t.width).toBe(46);
    expect(timeAxis(PERIODS, 1, "2026-12-20").todayX).toBeNull();   // iki dönemin arasındaki boşluk: çizgi yok
    expect(timeAxis(PERIODS, 1, null).todayX).toBeNull();
  });

  it("yakınlaştırma yalnız sütun genişliğini ölçekler; Sığdır bütün dönemleri görünen genişliğe sığdırır", () => {
    const t = timeAxis(PERIODS, 0.5, "2026-11-27");
    expect(t.columns.map((c) => c.period.label)).toEqual(PERIODS.map((p) => p.label));
    expect(t.columns.map((c) => c.width)).toEqual([5, 5, 5, 8]);
    expect(fitZoom(PERIODS, 23)).toBeCloseTo(0.5);
    expect(fitZoom([], 23)).toBe(1);
  });
});

describe("göreli koşul ve odak", () => {
  it("göreli tarih koşulu tablodakiyle aynı: bu hafta (Pazartesi başlar) ve sonraki 4 hafta", () => {
    const today = new Date(2026, 10, 30);   // Pazartesi
    expect(relativeRange("this_week", today)).toEqual(["2026-11-30", "2026-12-07"]);
    expect(relativeRange("next_4_weeks", new Date(2026, 11, 2))).toEqual(["2026-11-30", "2026-12-28"]);
    expect(matches({ op: "relative", value: "this_week" }, "2026-12-06", undefined, undefined, today)).toBe(true);
    expect(matches({ op: "relative", value: "this_week" }, "2026-12-07", undefined, undefined, today)).toBe(false);
    expect(matches({ op: "relative", value: "next_4_weeks" }, "2026-12-27", undefined, undefined, today)).toBe(true);
    expect(matches({ op: "relative", value: "this_week" }, null, undefined, undefined, today)).toBe(false);
  });

  it("odak alanı kaynaktan: yoksa kutu etkilenmez; pegging alan değildir", () => {
    expect(focusField(SOURCES[1], "material")).toBe("MaterialCode");
    expect(focusField(SOURCES[0], "material")).toBeNull();
    expect(focusField(SOURCES[1], "pegging")).toBeNull();
    expect(focusField(SOURCES[1], null)).toBeNull();
  });
});

describe("yerleşim", () => {
  const index = new Map(PERIODS.map((p, i) => [p.start, i]));

  it("alt alta: kutular Başlangıç sırasıyla çakışmayan ilk şeride; çok dönemli kutu birden çok dönem kaplar", () => {
    const g = layoutBoxes([...CL_BOXES, SPAN_BOX], index, "below");
    expect(g.byRow.get(1)!.map((x) => [x.box.values.SupplyNo, x.from, x.to, x.lane])).toEqual([
      ["ÜP-0001", 0, 0, 0], ["WO-5012", 0, 0, 1], ["ÜP-0002", 0, 0, 2], ["ÜP-0003", 2, 2, 0]]);
    expect(g.byRow.get(2)!.map((x) => [x.box.values.SupplyNo, x.from, x.to, x.lane])).toEqual([["ÜP-0004", 1, 1, 0], ["ÜP-0009", 1, 3, 1]]);
    expect([g.most.get(1), g.most.get(2), g.most.get(3)]).toEqual([3, 2, undefined]);
    const after = layoutBoxes([{ ...SPAN_BOX, row: 1, period: PERIODS[1].start }, CL_BOXES[3]], index, "below");
    expect(after.byRow.get(1)!.map((x) => x.lane)).toEqual([0, 1]);                  // ikinci dönemden uzanan kutu üçüncü dönemdekiyle çakışır
  });

  it("yan yana: aynı dönemde başlayan tek dönemlik kutular dönemi paylaşır; çok dönemli kutu altlarında şeritte", () => {
    const g = layoutBoxes([...CL_BOXES, SPAN_BOX], index, "beside");
    expect(g.byRow.get(1)!.filter((x) => x.from === 0).map((x) => [x.lane, x.lanes, x.beside])).toEqual([[0, 3, true], [1, 3, true], [2, 3, true]]);
    expect(g.byRow.get(2)!.map((x) => [x.box.values.SupplyNo, x.lane, x.beside])).toEqual([["ÜP-0004", 0, true], ["ÜP-0009", 1, false]]);
    expect([g.most.get(1), g.most.get(2)]).toEqual([1, 2]);
  });

  it("ısı haritası: tek eksen dönemin tamamında, satırda dikey ortada; yan boşluk dikeyle eşit (dört yanda eşit)", () => {
    const p = placeRow(HEAT, [1]);
    expect(p.axes).toEqual([{ axis: 0, fx: 0, fw: 1, top: 7, height: 30, boxHeight: 30, stretch: false }]);
    expect(p.height).toBe(44);
    expect(p.inset).toBe(7);
    expect(p.bands).toEqual([]);
    expect(p.seps).toEqual([]);
  });

  it("bölmeler yan yana: dönem genişlik payıyla bölünür; dikey dolan eksen satırın içerik yüksekliğini kullanır; kutular alt alta", () => {
    const p = placeRow(GROUP, [1, 3]);
    const [fill, loads] = p.axes;
    expect([fill.fx, fill.fw, loads.fx, loads.fw]).toEqual([0, 0.2, 0.2, 0.8]);
    expect(loads.height).toBe(3 * 23 - 3);                       // üç kutu alt alta
    expect(p.height).toBe(66 + 2 * 4);
    expect([fill.top, loads.top, p.inset]).toEqual([4, 4, 4]);
    expect(fill.stretch).toBe(true);
    expect(fill.boxHeight).toBe(66);
    expect(p.seps).toEqual([{ fx: 0.2, top: null, height: null }]);   // bölmeler arasında boydan boya ayraç
    const lane = (k: number) => ({ box: CL_BOXES[0], from: 0, to: 0, lane: k, lanes: 1, beside: false });
    expect([0, 1, 2].map((k) => placeBox(loads, lane(k), 20).top)).toEqual([4, 27, 50]);
    expect(placeBox(loads, { ...lane(1), lanes: 2, beside: true }, 20)).toEqual({ fx: 0.2 + 0.4, fw: 0.4, top: 4 });
  });

  it("bölmeler alt alta: bölmeler satırda alt alta ve aralarında ayraç; aynı bölmenin eksenleri dönemin içinde yan yana", () => {
    const stacked = { ...GROUP, panes: "stacked" as const };
    const p = placeRow(stacked, [1, 2]);
    expect(p.axes.map((a) => [a.fx, a.fw, a.top])).toEqual([[0, 1, 4], [0, 1, 4 + 30 + 7]]);
    expect(p.bands).toEqual([{ y: 4 + 30 + 3.5, fx: 0, fw: 1 }]);
    const same = { ...stacked, axes: stacked.axes.map((a) => ({ ...a, pane: 1 })) };
    const q = placeRow(same, [1, 2]);
    expect(q.axes.map((a) => [a.fx, a.fw, a.top])).toEqual([[0, 0.2, 4], [0.2, 0.8, 4]]);
    expect(q.axes[0].height).toBe(2 * 23 - 3);                   // dikey dolan eksen bölmenin yüksekliğinde
    expect(q.seps).toEqual([{ fx: 0.2, top: 1, height: 49 }]);
  });

  it("satır başlığının genişliği sütunların toplamı", () => {
    expect(headerRem({ ...HEAT, row: { columns: [{ field: "Code", sub: "Name", width: 10 }, { field: "Name", sub: null, width: 8.5 }] } })).toBe(18.5);
  });
});

describe("dönem filtresi ve ayarın biçimi", () => {
  it("dönem aralığı sıra numarasıyla, uçlar dahil; boş uç sınırsız", () => {
    expect(inRange(PERIODS, null).map((p) => p.no)).toEqual([1, 2, 3, 4]);
    expect(inRange(PERIODS, { from: 2, to: 3 }).map((p) => p.no)).toEqual([2, 3]);
    expect(inRange(PERIODS, { from: 3, to: null }).map((p) => p.no)).toEqual([3, 4]);
    expect(inRange(PERIODS, { from: null, to: 1 }).map((p) => p.no)).toEqual([1]);
  });

  it("eski ayar (tek satır başlığı, `date`, eksen düzeyinde `weight`) yeni biçime gelir; hazır ayar görünüm anahtarları olmadan karşılaştırılır", () => {
    const old = { row: { title: "Code", sub: "Name" }, panes: "stacked", focus: [],
                  axes: HEAT.axes.map(({ start: _s, end: _e, weights: _w, ...a }) => ({ ...a, date: "PeriodStart", weight: "bold" })) };
    const view = normalizeGantt(old as unknown as Parameters<typeof normalizeGantt>[0]);
    expect(view).toMatchObject({ v: 1, open: true, period: null, row: { columns: [{ field: "Code", sub: "Name", width: 15.5 }] } });
    expect(view.axes[0]).toMatchObject({ start: "PeriodStart", end: null, weights: { Utilization: "bold" } });
    const fresh = normalizeGantt(HEAT as unknown as Parameters<typeof normalizeGantt>[0]);
    expect(ganttKey(presetOf({ ...fresh, open: false, period: { from: 2, to: 3 } }))).toBe(ganttKey(HEAT));
    expect(ganttKey({ ...fresh, open: false })).not.toBe(ganttKey(fresh));         // Gantt'ı kapatmak görünümü değiştirir
  });

  it("yeni kutu ekseni: kaynağın ilk tarihi Başlangıç, ikincisi Bitiş; ilk metin alanı kutu bilgisi", () => {
    const axis = newAxis(CL, CL_COLUMNS, SOURCES[1].dates, 2);
    expect(axis).toMatchObject({ source: CL, start: "PeriodStart", end: "PeriodEnd", pane: 2, info: ["SupplyNo"], tip: ["SupplyNo"], weights: {}, look: "box" });
  });
});
