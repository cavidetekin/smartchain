// Ekranın sekmeleri (K-223, docs/12 "Sekme yönetimi"): ürün sekmeleri (ekranın kendi dizisi) sunucunun sırası, adı, gizlisi ve kaldırılanıyla
// birleşir; eklenen sekmeler araya girer. Sunucu okunamazsa (ör. bağlantı) ürün sekmeleri olduğu gibi kalır. System owner için ⚙ menü öğeleri ve
// Sekme yönetimi paneli de buradan.
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { useMe } from "../auth/AuthContext";
import { can } from "../auth/permissions";
import type { DetailTab, TabOption } from "../ui";
import { type DetailMaster, SCREEN_TABS, type ScreenTab, type ScreenTabsResponse, screenTabsApi } from "./screenTabs";
import { TabManager } from "./TabManager";
import type { TabsMenu } from "./TabsMenu";

export interface ScreenTabs {
  screenNo: string;
  /** Şeridin sekmeleri: görünen ürün sekmeleri (adı sunucudan) ve eklenen sekmeler, sırayla. */
  options: TabOption<string>[];
  /** Seçili değer görünmüyorsa (gizlendi, kaldırıldı) ilk görünen sekme. */
  current(value: string): string;
  /** Eklenen sekme (değer `sekme-<id>`); ürün sekmesinde undefined. */
  added(value: string): ScreenTab | undefined;
  /** Detay sekmeleri: bağlamın ürün sekmeleri (sıra, ad, görünürlük sunucudan) ve üst kaydın tablosundan başlayan eklenen sekmeler. */
  detailTabs<K extends string>(products: readonly DetailTab<K>[], master: DetailMaster | null): DetailTab<string>[];
  /** Detay sekmesinin içerik anahtarı: bağlı Tablo sekmesinde seçili üst kayıtlar; Pano'da yok (seçim değişince yalnız içeriği değişen sekme
   *  yenilenir, K-223 demo düzeltmesi). */
  contentKey(tab: ScreenTab, master: DetailMaster | null): string;
  /** Ekranın tablosunun ⚙ öğesi: yalnız ekran sekmeleri (fonksiyon 104). */
  menu: TabsMenu | null;
  /** Detay tablosunun ⚙ öğesi: yalnız detay sekmeleri (fonksiyon 104). */
  detailMenu(master: DetailMaster | null): TabsMenu | null;
  /** Açıksa Sekme yönetimi paneli. */
  panel: ReactNode;
}

const visible = (t: ScreenTab) => !t.hidden && !t.removed;

/** Detay sekmesinin içerik anahtarı (bkz. ScreenTabs.contentKey). */
export function contentKey(tab: ScreenTab, master: DetailMaster | null): string {
  return tab.type === "Tablo" && tab.detail_path?.steps != null ? `${tab.key}:${(master?.ids ?? []).join(",")}` : tab.key;
}

export function useScreenTabs(screenNo: string, products: readonly TabOption<string>[]): ScreenTabs {
  const me = useMe();
  const manage = Boolean(me && can(me, 104, "write"));
  const [data, setData] = useState<ScreenTabsResponse | null>(null);
  const [open, setOpen] = useState<{ area: "Ekran" | "Detay"; master: DetailMaster | null } | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    screenTabsApi.get(screenNo, ctrl.signal).then(setData).catch(() => undefined);   // okunamazsa ürün sekmeleri
    return () => ctrl.abort();
  }, [screenNo]);

  const productKey = products.map((p) => p.value).join("|");
  const options = useMemo(() => {
    if (!data) return [...products];
    const byKey = new Map(products.map((p) => [p.value, p]));
    return data.tabs.filter((t) => t.area === "Ekran" && visible(t) && (t.origin === "Eklenen" || byKey.has(t.key)))
      .map((t) => ({ value: t.key, label: t.name || (byKey.get(t.key)?.label ?? t.key) }));
  }, [data, productKey]);  // eslint-disable-line react-hooks/exhaustive-deps

  const current = useCallback((value: string) => (options.some((o) => o.value === value) ? value : options[0]?.value ?? value), [options]);
  const added = useCallback((value: string) => data?.tabs.find((t) => t.origin === "Eklenen" && t.key === value), [data]);

  const detailTabs = useCallback(<K extends string>(own: readonly DetailTab<K>[], master: DetailMaster | null): DetailTab<string>[] => {
    if (!data) return [...own];
    const byKey = new Map(own.map((t) => [t.value as string, t]));
    const out: DetailTab<string>[] = [];
    for (const t of data.tabs) {
      if (t.area !== "Detay" || !visible(t)) continue;
      if (t.origin === "Ürün") {
        const p = byKey.get(t.key);
        if (p) out.push({ ...p, label: t.name || p.label });
      } else if (t.type === "Pano" || (master && t.detail_path?.from === master.table && t.detail_path.steps != null)) {   // Pano'nun bağı yok: her üst kayıtta; yolsuz eski sekme görünmez
        out.push({ value: t.key, label: t.name, count: 1 });
      }
    }
    return out.length ? out : [...own];
  }, [data]);

  const menu = useMemo(() => (manage ? { open: () => setOpen({ area: "Ekran", master: null }) } : null), [manage]);
  const detailMenu = useCallback((master: DetailMaster | null) => (manage ? { open: () => setOpen({ area: "Detay", master }) } : null), [manage]);
  const registry = SCREEN_TABS[screenNo];
  const panel = open && data ? (
    <TabManager screenNo={screenNo} data={data} area={open.area}
                master={open.area === "Detay" ? open.master ?? (registry?.master ? { ...registry.master, ids: [] } : null) : null}
                onSaved={setData} onClose={() => setOpen(null)} />
  ) : null;

  return { screenNo, options, current, added, detailTabs, contentKey, menu, detailMenu, panel };
}

/** Alt bileşenlerin (ör. Kapasite yönetimi'nin sekme bileşenleri) ekranın sekmelerine erişimi. */
export const ScreenTabsContext = createContext<ScreenTabs | null>(null);
export const useScreenTabsContext = () => useContext(ScreenTabsContext);
