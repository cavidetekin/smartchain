// Gantt görselinin üst sınırı (K-208 demo 4, docs/12 "Gantt standardı"): en çok 16.000 px kenar ve 100 milyon piksel alan (çözünürlük katıyla);
// aşılırsa sınıra sığan satırlar çizilir ve kaç satırın sığdığı döner.
import { describe, expect, it } from "vitest";

import type { GanttSnapshot } from "./Gantt";
import { fitShot } from "./ganttImage";

function shot(rows: number, width: number): GanttSnapshot {
  const axisHeight = 32, h = 30;
  return {
    width, height: axisHeight + rows * h, header: 200, axisHeight,
    heads: [{ label: "H48", x: 200, w: 130, today: false }, { label: "H99", x: width - 10, w: 130, today: false }],
    rowHeads: [{ label: "Kaynak grubu", x: 0, w: 200 }],
    rows: Array.from({ length: rows }, (_, i) => ({ y: axisHeight + i * h, h, cells: [{ title: `R${i}`, sub: "", x: 0, w: 200 }] })),
    boxes: Array.from({ length: rows }, (_, i) => ({ x: 210, y: axisHeight + i * h + 4, w: 100, h: 22, color: "#4f46e5", text: "", fill: null, dim: false })),
    legend: [], notes: [],
  };
}

describe("fitShot", () => {
  it("sınırın altındaki görsel olduğu gibi çizilir", () => {
    const input = shot(40, 1600);
    const out = fitShot(input, 1.5);
    expect(out.shot).toBe(input);
    expect(out).toMatchObject({ shown: 40, total: 40 });
  });

  it("uzun görsel kenar sınırına sığan satırda kesilir; kesilen satırların kutuları da çizilmez", () => {
    const out = fitShot(shot(2000, 1600), 1.5);
    expect(out.total).toBe(2000);
    expect(out.shown).toBeLessThan(2000);
    expect(out.shown).toBeGreaterThan(300);
    expect(out.shot.height * 1.5).toBeLessThanOrEqual(16000);
    expect(out.shot.boxes).toHaveLength(out.shown);
    expect(out.shot.rows.at(-1)!.y + out.shot.rows.at(-1)!.h).toBe(out.shot.height);
  });

  it("geniş görsel kenar sınırına kırpılır; alan sınırı yüksekliği de daraltır; sınırın dışındaki dönem başlığı çizilmez", () => {
    const out = fitShot(shot(2000, 20000), 1.5);
    expect(out.shot.width * 1.5).toBeLessThanOrEqual(16000);
    expect(out.shot.heads.map((h) => h.label)).toEqual(["H48"]);
    const area = (out.shot.width + 32) * 1.5 * (out.shot.height + 34 + 32) * 1.5;
    expect(area).toBeLessThanOrEqual(100_000_000);
  });
});
