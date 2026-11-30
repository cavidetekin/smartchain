// Ortak alan seçici (K-208 demo 4, docs/12): alan kutusu ya da "+ Alan ekle" düğmesi; altında formun üstüne binen yüzen panel (formu itmez);
// arama, seçince kapanır; Esc ve dışarı tık kapatır, Esc pencereye ulaşmaz.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { col } from "../table/testBackend";
import { FieldSelect } from "./FieldSelect";

const COLUMNS = [col("Code", "Kaynak grubu kodu", "text", "text"), col("Name", "Kaynak grubu adı", "text", "text"), col("Capacity", "Kapasite", "number", "number")];

describe("FieldSelect", () => {
  it("alan kutusu seçili alanın adını yazar; panel yüzer (formu itmez), aranır, seçince kapanır", async () => {
    const user = userEvent.setup();
    const onPick = vi.fn();
    render(<form aria-label="Form"><FieldSelect label="Alan" value="Kaynak grubu kodu" columns={COLUMNS} onPick={onPick} /><p>alt</p></form>);
    const trigger = screen.getByRole("button", { name: "Alan: Kaynak grubu kodu" });
    expect(trigger).toHaveTextContent("Kaynak grubu kodu");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    const pop = screen.getByRole("dialog", { name: "Alan" });
    expect(pop).toHaveClass("sc-floating");                           // sabit konumda yüzer: akıştan çıkar, formun boyu değişmez
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    await user.type(within(pop).getByRole("searchbox"), "kap");
    expect(within(pop).getAllByRole("button").map((b) => b.textContent).filter(Boolean)).toEqual(["Kapasite"]);
    await user.click(within(pop).getByRole("button", { name: "Kapasite" }));
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ field: "Capacity" }));
    expect(screen.queryByRole("dialog", { name: "Alan" })).toBeNull();
  });

  it("düğme kipi: \"+ Alan ekle\"; izin verilmeyen alan listede yok; Esc kapatır ve pencereye ulaşmaz; dışarı tık kapatır", async () => {
    const user = userEvent.setup();
    const outer = vi.fn();
    render(
      <div onKeyDown={(e) => { if (e.key === "Escape") outer(); }}>
        <FieldSelect button label="Alan ekle" columns={COLUMNS} allowed={(c) => c.field !== "Code"} onPick={() => undefined} />
        <p>dışarısı</p>
      </div>,
    );
    await user.click(screen.getByRole("button", { name: "Alan ekle" }));
    const pop = screen.getByRole("dialog", { name: "Alan ekle" });
    expect(within(pop).queryByRole("button", { name: "Kaynak grubu kodu" })).toBeNull();
    fireEvent.keyDown(within(pop).getByRole("searchbox"), { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Alan ekle" })).toBeNull();
    expect(outer).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Alan ekle" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Alan ekle" }));
    fireEvent.mouseDown(screen.getByText("dışarısı"));
    expect(screen.queryByRole("dialog", { name: "Alan ekle" })).toBeNull();
  });

  it("kapalıyken (sınıra ulaşıldı) açılmaz", async () => {
    const user = userEvent.setup();
    render(<FieldSelect button disabled label="Alan ekle" columns={COLUMNS} onPick={() => undefined} />);
    await user.click(screen.getByRole("button", { name: "Alan ekle" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
