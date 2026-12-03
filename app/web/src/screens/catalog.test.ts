// Ekran kataloğu: menünün tek tanımı (K-82, docs/12).
import { describe, expect, it } from "vitest";

import { childrenOf, GROUPS, SCREENS } from "./catalog";

describe("ekran kataloğu", () => {
  it("33 ekranın 08, 09 ve 14 dışındakileri birer kez içerir", () => {
    // 08 Senaryo karşılaştırma ayrı ekran değildir: Raporlar altında rapor olur (K-204); 09 Çalışma kalktı (K-207); 14 Gantt kalktı (K-213: her listenin görünümü);
    // 33 Talep karşılama yeni okuma ekranı (K-216)
    const nos = SCREENS.map((s) => s.no).sort();
    expect(nos).toEqual(Array.from({ length: 33 }, (_, i) => String(i + 1).padStart(2, "0")).filter((n) => !["08", "09", "14"].includes(n)));
    expect(new Set(SCREENS.map((s) => s.path)).size).toBe(30);
  });

  it("grup sırası K-82'deki gibi", () => {
    expect(GROUPS.map((g) => g.id)).toEqual(["planlama", "takip", "veri", "parametre", "yonetim"]);
    expect(SCREENS[0]).toMatchObject({ no: "01", name: "Ana sayfa", group: null });
  });

  it("planlama ekranları (10–19 ve 33) doğrudan Planlama'nın altında, kilitsiz; adreslerinde \"calisma\" yok (K-207)", () => {
    const planning = SCREENS.filter((s) => s.group === "planlama");
    expect(planning.map((s) => s.no)).toEqual(["10", "11", "12", "13", "15", "33", "16", "17", "18", "19"]);   // 33 Talep karşılama Malzeme planı'nın altında (K-216)
    expect(planning.every((s) => !s.parent && !s.requiresWorkspace && /^\/planlama\/[a-z-]+$/.test(s.path))).toBe(true);
    expect(SCREENS.some((s) => s.path === "/planlama/gantt")).toBe(false);
  });

  it("en çok iki seviye: alt ekranın altında ekran yok", () => {
    for (const s of SCREENS.filter((x) => x.parent)) {
      expect(childrenOf(s.no)).toEqual([]);
      expect(SCREENS.find((p) => p.no === s.parent)?.parent).toBeUndefined();
    }
  });

  it("her ekranın geleceği adım ve tanımı var", () => {
    for (const s of SCREENS) {
      expect(s.step).toMatch(/^\d+\.\d+[a-z]?$/);
      expect(s.description.length).toBeGreaterThan(10);
    }
    expect(SCREENS.find((s) => s.no === "22")?.step).toBe("2.3");
    expect(SCREENS.find((s) => s.no === "18")?.step).toBe("10.12");
  });
});
