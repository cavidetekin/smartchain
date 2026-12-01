// İpucu gecikmesi (genel standart, K-213 madde 12; docs/12 "Bilgi bandı, durum çipi, ipucu"): fare ~0,6 sn durunca açılır, öğeye asılı kalır,
// çıkınca kapanır; öğeden öğeye geçerken süre baştan başlar; klavye odağında hemen açılır; sağ tık kapatır.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TIP_DELAY_MS, Tooltip } from "./Tooltip";

describe("Tooltip", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  const draw = () => render(
    <>
      <Tooltip content="Birinci açıklama"><span>Bir</span></Tooltip>
      <Tooltip content="İkinci açıklama" focusable><span>İki</span></Tooltip>
    </>);
  const anchor = (text: string) => screen.getByText(text).closest<HTMLElement>(".sc-tip-anchor")!;

  it("fare ~0,6 sn durunca açılır; daha önce çıkarsa açılmaz; öğeden öğeye geçerken süre baştan başlar; çıkınca kapanır", () => {
    draw();
    fireEvent.mouseEnter(anchor("Bir"));
    act(() => { vi.advanceTimersByTime(TIP_DELAY_MS - 1); });
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.mouseLeave(anchor("Bir"));
    fireEvent.mouseEnter(anchor("İki"));
    act(() => { vi.advanceTimersByTime(TIP_DELAY_MS - 1); });
    expect(screen.queryByRole("tooltip")).toBeNull();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.getByRole("tooltip")).toHaveTextContent("İkinci açıklama");
    fireEvent.mouseLeave(anchor("İki"));
    expect(screen.queryByRole("tooltip")).toBeNull();
    act(() => { vi.advanceTimersByTime(TIP_DELAY_MS * 2); });
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("klavye odağında hemen açılır; sağ tık kapatır", () => {
    draw();
    fireEvent.focus(anchor("İki"));
    expect(screen.getByRole("tooltip")).toHaveTextContent("İkinci açıklama");
    fireEvent.contextMenu(anchor("İki"));
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});
