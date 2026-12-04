// Koşullu biçim, 8.4A (K-219): "Koşul alanı" (koşul başka bir alana bakar; varsayılan kolonun kendisi) ve "Boyanan: Hücre · Tüm satır";
// hücre kuralı satır kuralına üstündür (özellik başına).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { cellFormat } from "./rules";
import { dataRows, lastQuery, openTable, savedView, STANDARD_FIELDS, useTableTestSetup } from "./testBackend";
import type { FormatRule, Row } from "./types";

useTableTestSetup();

const NAME = 1;
const STOCK = 5;
const cell = (row: number, col: number) => dataRows()[row].querySelectorAll("td")[col] as HTMLElement;
const cells = (row: number) => [...dataRows()[row].querySelectorAll("td")] as HTMLElement[];

const newRuleFrom = async (label: string) => {
  await userEvent.click(screen.getByRole("button", { name: `${label} kolon işlemleri` }));
  const menu = await screen.findByRole("menu", { name: `${label} kolon işlemleri` });
  await userEvent.click(within(menu).getByRole("menuitem", { name: "Koşullu biçim ekle…" }));
  return screen.findByRole("dialog", { name: "Yeni biçim kuralı" });
};
const openPanel = async (label: string) => {
  await userEvent.click(screen.getByRole("button", { name: `${label} kolon işlemleri` }));
  const menu = await screen.findByRole("menu", { name: `${label} kolon işlemleri` });
  await userEvent.click(within(menu).getByRole("menuitem", { name: "Biçimi yönet…" }));
  return screen.findByRole("dialog", { name: "Koşullu biçim kuralları" });
};
const pickColor = async (label: string, swatch: string) => {
  await userEvent.click(screen.getByRole("button", { name: new RegExp(`^${label}:`) }));
  const pop = await screen.findByRole("dialog", { name: label });
  await userEvent.click(within(pop).getByRole("button", { name: swatch }));
};
const pickConditionField = async (dialog: HTMLElement, label: string) => {
  await userEvent.click(within(dialog).getByRole("button", { name: /^Koşul alanı:/ }));
  const pop = await screen.findByRole("dialog", { name: "Koşul alanı" });
  await userEvent.click(within(pop).getByRole("button", { name: label }));
};

describe("Koşul alanı (K-219)", () => {
  it("varsayılan kolonun kendisi; başka alan seçilince koşul o alanın tipinde; istekte condition_field; boyanan kolon değişmez", async () => {
    await openTable();
    await screen.findByText("M-0");
    const dialog = await newRuleFrom("Malzeme adı");
    expect(within(dialog).getByRole("button", { name: "Koşul alanı: Malzeme adı" })).toBeInTheDocument();
    expect(within(dialog).getByRole("combobox", { name: "Koşul" })).toHaveValue("equals");   // metin
    await pickConditionField(dialog, "Güvenlik stoğu");
    expect(within(dialog).getByRole("button", { name: "Koşul alanı: Güvenlik stoğu" })).toBeInTheDocument();
    expect(within(dialog).getByRole("combobox", { name: "Koşul" })).toHaveValue("gt");       // sayı koşulları
    expect(within(dialog).getByRole("combobox", { name: "Alan" })).toHaveValue("Name");
    await userEvent.type(within(dialog).getByLabelText("Değer"), "100");
    await userEvent.tab();
    await pickColor("Zemin", "Açık kiremit #f7dcd5");
    await userEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));

    await waitFor(() => expect(lastQuery().rules).toEqual([{ field: "Name", condition: { op: "gt", value: 100 }, condition_field: "SafetyStock" }]));
    await waitFor(() => expect(cell(0, NAME)).toHaveStyle({ backgroundColor: "#f7dcd5" }));   // 1.234 > 100
    expect(cell(0, STOCK).style.backgroundColor).toBe("");                                     // boyanan yalnız Malzeme adı
    expect(cell(1, NAME).style.backgroundColor).toBe("");                                      // 12,25 tutmaz
    expect(cell(0, NAME)).toHaveAttribute("title", "Koşullu biçim: Malzeme adı (Güvenlik stoğu > 100)");
    const panel = await openPanel("Malzeme adı");
    expect(panel).toHaveTextContent("Malzeme adı (Güvenlik stoğu > 100)");
  });

  it("koşul alanı kolonun kendisine geri çekilince boşalır (eski kural biçimi)", async () => {
    await openTable();
    await screen.findByText("M-0");
    const dialog = await newRuleFrom("Malzeme adı");
    await pickConditionField(dialog, "Satılabilir");
    expect(within(dialog).getByRole("combobox", { name: "Koşul" })).toHaveValue("in");
    await pickConditionField(dialog, "Malzeme adı");
    expect(within(dialog).getByRole("combobox", { name: "Koşul" })).toHaveValue("equals");
    await userEvent.type(within(dialog).getByLabelText("Değer"), "x");
    await userEvent.click(within(dialog).getByRole("checkbox", { name: "Kalın" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(lastQuery().rules).toEqual([{ field: "Name", condition: { op: "equals", value: "x" } }]));
  });
});

describe("Boyanan: Hücre · Tüm satır (K-219)", () => {
  it("varsayılan Hücre; Tüm satır'da rozet ve ikon yok; satırın görünen bütün hücreleri boyanır; listede 'Tüm satır'", async () => {
    await openTable();
    await screen.findByText("M-0");
    const dialog = await newRuleFrom("Güvenlik stoğu");
    expect(within(dialog).getByRole("radio", { name: "Hücre" })).toBeChecked();
    expect(within(dialog).getByRole("radio", { name: "Rozet" })).toBeInTheDocument();
    await userEvent.type(within(dialog).getByLabelText("Değer"), "100");
    await userEvent.tab();
    await pickColor("Zemin", "Açık kiremit #f7dcd5");
    await userEvent.click(within(dialog).getByRole("radio", { name: "Rozet" }));
    await userEvent.click(within(dialog).getByRole("radio", { name: "Tüm satır" }));
    expect(within(dialog).queryByRole("radio", { name: "Rozet" })).toBeNull();
    expect(within(dialog).queryByRole("radio", { name: "Yukarı ok" })).toBeNull();
    expect(within(dialog).getByTestId("rule-preview")).toHaveStyle({ backgroundColor: "#f7dcd5" });   // rozet değil, hücre
    await userEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));

    await waitFor(() => expect(cells(0).every((c) => c.style.backgroundColor !== "")).toBe(true));
    expect(cells(0).every((c) => c.querySelector(".sc-rule-badge") === null)).toBe(true);
    expect(cells(1).every((c) => c.style.backgroundColor === "")).toBe(true);
    expect(lastQuery().rules).toEqual([{ field: "SafetyStock", condition: { op: "gt", value: 100 } }]);   // boyamayı istemci yapar
    const panel = await openPanel("Güvenlik stoğu");
    expect(within(panel).getByText("Tüm satır")).toBeInTheDocument();
  });

  it("hücre kuralı satır kuralına üstün: hücre kendi zeminini korur, kalın satır kuralından gelir; öteki hücreler satırın zemini", async () => {
    const rules: FormatRule[] = [
      { id: "r", field: "Code", enabled: true, target: "row", condition_field: "SafetyStock", condition: { op: "gt", value: 0 }, format: { fill: "#dce0f7", bold: true } },
      { id: "c", field: "SafetyStock", enabled: true, condition: { op: "gt", value: 100 }, format: { fill: "#f7dcd5" } },
    ];
    await openTable({ views: { views: [savedView(5, "Satır", { columns: STANDARD_FIELDS.map((field) => ({ field })), rules })], default_view_id: 5 } });
    await waitFor(() => expect(cell(0, STOCK)).toHaveStyle({ backgroundColor: "#f7dcd5" }));
    expect(cell(0, STOCK).style.fontWeight).toBe("var(--fw-semibold)");
    expect(cell(0, NAME)).toHaveStyle({ backgroundColor: "#dce0f7" });
    expect(cell(1, STOCK)).toHaveStyle({ backgroundColor: "#dce0f7" });    // 12,25: yalnız satır kuralı
    expect(cell(1, NAME)).toHaveStyle({ backgroundColor: "#dce0f7" });
  });
});

describe("cellFormat önceliği (K-219)", () => {
  const rule = (id: string, field: string, format: FormatRule["format"], target?: "row"): FormatRule =>
    ({ id, field, enabled: true, condition: { op: "always" }, format, ...(target ? { target } : {}) });
  const row = (ids: string[]) => ({ Id: 1, _ruleIds: ids }) as Row;
  const active = [rule("row1", "Code", { fill: "#111111", color: "#222222", bold: true }, "row"),
                  rule("cell1", "SafetyStock", { fill: "#333333", icon: "flag" }),
                  rule("row2", "Name", { fill: "#444444", icon: "star", paint: "badge" }, "row")];

  it("her özellikte önce hücre kuralları, sonra satır kuralları; satır kuralı her kolona", () => {
    expect(cellFormat(active, row(["row1", "cell1"]), "SafetyStock")?.format).toEqual({ fill: "#333333", icon: "flag", color: "#222222", bold: true });
    expect(cellFormat(active, row(["row1", "cell1"]), "Name")?.format).toEqual({ fill: "#111111", color: "#222222", bold: true });
    expect(cellFormat(active, row(["cell1"]), "Name")).toBeNull();
  });

  it("satır kuralı rozet ve ikon vermez; satır kuralları kendi aralarında üstteki kazanır", () => {
    expect(cellFormat(active, row(["row2"]), "Code")?.format).toEqual({ fill: "#444444" });
    expect(cellFormat(active, row(["row2", "row1"]), "Code")?.format).toEqual({ fill: "#111111", color: "#222222", bold: true });
    expect(cellFormat(active, row(["row2", "row1"]), "Code")?.rules.map((r) => r.id)).toEqual(["row1", "row2"]);
  });

  it("rozetli hücre kuralında hücrenin zemini satır kuralından (rozet kendi zeminini korur)", () => {
    const rules = [rule("b", "Status", { fill: "#555555", paint: "badge" }), rule("r", "Code", { fill: "#666666" }, "row")];
    expect(cellFormat(rules, row(["b", "r"]), "Status")).toEqual({ format: { fill: "#555555", paint: "badge" }, rules: [rules[0], rules[1]], cellFill: "#666666" });
    expect(cellFormat(rules, row(["b"]), "Status")?.cellFill).toBeUndefined();
    expect(cellFormat(rules, row(["b", "r"]), "Code")?.cellFill).toBeUndefined();
  });
});
