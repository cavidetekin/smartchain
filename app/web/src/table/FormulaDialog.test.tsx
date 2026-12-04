// Hesaplanan alan (K-221, fonksiyon 106; docs/12 "Hesaplanan alan"): formül penceresi (gruplar, alan ekleme, işlem ve fonksiyon, denetim, hata satırı,
// Sayı dışında Gösterim ve Toplam gizli, kaydetme) ve Alanlar panelindeki "+ Hesaplanan alan" kısayolunun yetkiye göre görünmesi.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { meAs, mockApi, renderApp } from "../test/helpers";
import type { FormulaCheck } from "./calculatedFields";
import { FormulaDialog } from "./FormulaDialog";
import { backend, COLUMNS, EXPORT_INFO, useTableTestSetup } from "./testBackend";
import type { ListColumn } from "./types";

useTableTestSetup();

const TARGET = { table: "Material", list: "materials" };
const OTHER_CALC = { ...COLUMNS.find((c) => c.field === "SafetyStock")!, field: "Calculated_03", label: "Dört kat", calculated: true,
                     formula: "[Güvenlik stoğu] * 4" } as ListColumn;

function checkReply(formula: string): FormulaCheck {
  if (formula.includes("[Yok]")) {
    return { ok: false, result_kind: null, formula, references: [], error: { message: "Bilinmeyen alan [Yok]", position: formula.indexOf("[Yok]") + 1 } };
  }
  if (formula.includes("[Dört kat]")) {
    return { ok: false, result_kind: null, formula, references: [], error: { message: "Döngü: İki kat → Dört kat → İki kat", position: null } };
  }
  if (formula.startsWith("\"")) return { ok: true, result_kind: "Metin", formula, references: [], error: null };
  return { ok: true, result_kind: "Sayı", formula, references: [{ field: "SafetyStock", label: "Güvenlik stoğu" }], error: null };
}

function dialogApi() {
  const checks: string[] = [];
  const saved: unknown[] = [];
  const m = mockApi({
    "/api/materials/columns": { body: { chunk_size: 100, columns: [...COLUMNS, OTHER_CALC], export: EXPORT_INFO } },
    "/api/calculated-fields/targets": { body: [{ name: "Material", title: "Malzemeler", kind: "table", list: "materials" }] },
    "/api/calculated-fields/check": (_url, init) => {
      const body = JSON.parse(String(init?.body)) as { formula: string };
      checks.push(body.formula);
      return { body: checkReply(body.formula) };
    },
    "/api/calculated-fields": (_url, init) => {
      const body = JSON.parse(String(init?.body));
      saved.push(body);
      return { status: 201, body: { id: 5, field: "Calculated_05", table: "Material", is_active: true, updated_at: null, ...body } };
    },
  });
  return { m, checks, saved };
}

function open() {
  const api = dialogApi();
  const onSaved = vi.fn();
  const user = userEvent.setup();
  render(<FormulaDialog target={TARGET} onClose={() => undefined} onSaved={onSaved} />);
  const dialog = screen.getByRole("dialog", { name: "Hesaplanan alan" });
  const formula = within(dialog).getByRole("textbox", { name: "Formül" }) as HTMLTextAreaElement;
  return { ...api, onSaved, user, dialog, formula };
}

describe("formül penceresi", () => {
  it("gruplar sırayla: Tanım · Formül · Gösterim · Toplam; Tablo kilitli ve adıyla; önizleme tablosu yok", async () => {
    const { dialog } = open();
    expect(within(dialog).getAllByRole("group").map((g) => g.firstElementChild?.textContent))
      .toEqual(["Tanım", "Formül", "Gösterim", "Toplam"]);
    const definition = within(dialog).getByRole("group", { name: "Tanım" });
    expect(within(definition).getByLabelText("Etiket")).toBeInTheDocument();
    expect(within(definition).getByLabelText("Açıklama")).toBeInTheDocument();
    const table = within(definition).getByRole("combobox", { name: "Tablo" });
    expect(table).toBeDisabled();
    await waitFor(() => expect(table).toHaveValue("Material · Malzemeler"));
    expect(within(dialog).getByRole("group", { name: "Gösterim" })).toHaveTextContent("Ondalık");
    expect(within(dialog).getByRole("group", { name: "Toplam" })).toHaveTextContent("Ara toplam yöntemi");
    expect(within(dialog).queryByRole("table")).not.toBeInTheDocument();
  });

  it("düğme satırı formül kutusunun altında: alan seçici etiketi, işlem düğmesi ve fonksiyon kalıbını imlecin yerine yazar", async () => {
    const { user, dialog, formula } = open();
    const tools = within(dialog).getByRole("toolbar", { name: "İşlemler" });
    expect(formula.compareDocumentPosition(tools) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(tools).getAllByRole("button").map((b) => b.textContent)).toEqual(
      ["+", "−", "×", "÷", "(", ")", "=", "≠", "<", ">", "≤", "≥", "Fonksiyon", "Alan ekle"]);
    await user.click(within(dialog).getByRole("button", { name: "Alan ekle" }));
    await user.click(await screen.findByRole("button", { name: "Güvenlik stoğu" }));
    expect(formula.value).toBe("[Güvenlik stoğu]");
    await user.click(within(dialog).getByRole("button", { name: "Çarp" }));
    expect(formula.value).toBe("[Güvenlik stoğu] × ");
    await user.type(formula, "2");
    expect(formula.value).toBe("[Güvenlik stoğu] × 2");
    await user.clear(formula);
    await user.click(within(dialog).getByRole("button", { name: "Fonksiyon" }));
    const menu = await screen.findByRole("menu", { name: "Fonksiyon" });
    expect(within(menu).getAllByRole("menuitem").map((b) => b.textContent)).toEqual(["Eğer", "En küçük", "En büyük", "Yuvarla", "Tarih farkı"]);
    await user.click(within(menu).getByRole("menuitem", { name: "Eğer" }));
    expect(formula.value).toBe("Eğer(; ; )");
    await waitFor(() => expect(formula.selectionStart).toBe(5));   // imleç ilk boşlukta
  });

  it("+ Alan ekle listesinde öteki hesaplanan alanlar da var", async () => {
    const { user, dialog, formula } = open();
    await user.click(within(dialog).getByRole("button", { name: "Alan ekle" }));
    await user.click(await screen.findByRole("button", { name: "Dört kat" }));
    expect(formula.value).toBe("[Dört kat]");
  });

  it("yazmayı bırakınca bir kez denetlenir; Sonuç türü formülden; Metin'de Gösterim ve Toplam gizlenir", async () => {
    const { user, dialog, formula, checks } = open();
    await user.type(formula, "[[Güvenlik stoğu] * 2");
    await waitFor(() => expect(checks).toEqual(["[Güvenlik stoğu] * 2"]), { timeout: 3000 });   // her tuşta değil, bekleyince bir kez
    expect(within(dialog).getByRole("radio", { name: "Sayı" })).toBeChecked();
    await user.clear(formula);
    await user.type(formula, "\"a\"");
    await waitFor(() => expect(within(dialog).getByRole("radio", { name: "Metin" })).toBeChecked(), { timeout: 3000 });
    expect(within(dialog).queryByRole("group", { name: "Gösterim" })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole("group", { name: "Toplam" })).not.toBeInTheDocument();
    await user.click(within(dialog).getByRole("radio", { name: "Sayı" }));
    expect(within(dialog).getByRole("group", { name: "Gösterim" })).toBeInTheDocument();
  });

  it("hatalı formülde hata satırı düğmelerin altında, konumla; Kaydet pasif", async () => {
    const { user, dialog, formula } = open();
    await user.type(within(dialog).getByLabelText("Etiket"), "Bozuk");
    await user.type(formula, "[[Güvenlik stoğu] * [[Yok]");
    const error = await within(dialog).findByText("20. karakterde: Bilinmeyen alan [Yok]", {}, { timeout: 3000 });
    const tools = within(dialog).getByRole("toolbar", { name: "İşlemler" });
    expect(tools.compareDocumentPosition(error) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(formula).toHaveAttribute("aria-invalid", "true");
    expect(formula).toHaveAccessibleDescription("20. karakterde: Bilinmeyen alan [Yok]");
    expect(within(dialog).getByRole("button", { name: "Kaydet" })).toBeDisabled();
  });

  it("döngü hata satırında konumsuz yazar", async () => {
    const { user, dialog, formula } = open();
    await user.type(formula, "[[Dört kat] / 2");
    expect(await within(dialog).findByText("Döngü: İki kat → Dört kat → İki kat", {}, { timeout: 3000 })).toBeInTheDocument();
  });

  it("Kaydet alanı ara toplam yöntemi ve ağırlığıyla gönderir", async () => {
    const { user, dialog, formula, saved, onSaved, checks } = open();
    await user.type(within(dialog).getByLabelText("Etiket"), "Oran");
    await user.type(formula, "[[Güvenlik stoğu] / 100");
    await waitFor(() => expect(checks).toHaveLength(1), { timeout: 3000 });
    await user.selectOptions(within(dialog).getByLabelText("Ara toplam yöntemi"), "Ağırlıklı ortalama");
    expect(within(dialog).getByRole("button", { name: "Kaydet" })).toBeDisabled();   // ağırlık alanı seçilmeli
    await user.click(within(dialog).getByRole("button", { name: /Ağırlık alanı/ }));
    await user.click(await screen.findByRole("button", { name: "Stok gün kapsamı" }));
    await user.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(saved[0]).toMatchObject({ table: "Material", list: "materials", label: "Oran", formula: "[Güvenlik stoğu] / 100", result_kind: "Sayı",
                                     default_aggregate: "Ağırlıklı ortalama", weight_field: "StockCoverageDays" });
  });
});

describe("Alanlar panelinde + Hesaplanan alan (fonksiyon 106)", () => {
  async function fieldsPanel(role: string, calc = true) {
    backend(calc ? { calcTarget: TARGET } : {});
    renderApp("/tablo", meAs(role));
    await screen.findAllByRole("columnheader", {}, { timeout: 5000 });
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /^Alanlar/ }));
    return { user, panel: await screen.findByRole("dialog", { name: /^Alanlar/ }) };
  }

  it.each(["Admin", "System owner"])("%s görür; tıklayınca formül penceresi açılır", async (role) => {
    const { user, panel } = await fieldsPanel(role);
    await user.click(within(panel).getByRole("button", { name: "Hesaplanan alan" }));
    expect(await screen.findByRole("dialog", { name: "Hesaplanan alan" })).toBeInTheDocument();
  });

  it.each(["Key user", "End user"])("%s görmez", async (role) => {
    const { panel } = await fieldsPanel(role);
    expect(within(panel).queryByRole("button", { name: "Hesaplanan alan" })).not.toBeInTheDocument();
  });

  it("hesaplanan alan alamayan listede yok", async () => {
    const { panel } = await fieldsPanel("Admin", false);
    expect(within(panel).queryByRole("button", { name: "Hesaplanan alan" })).not.toBeInTheDocument();
  });
});
