// ⚙ › "Sekme yönetimi" (K-223, docs/12): ekranın ve detay panelinin tabloları menü öğesini bu bağlamdan alır. Ekran ana tabloyu, MasterDetail detay
// bölümünü kendi değeriyle sarar (detay ekranınkini miras almaz). Yalnız fonksiyon 104 yazma yetkisinde değer verilir.
import { createContext, useContext } from "react";

export interface TabsMenu { open(): void }

export const TabsMenuContext = createContext<TabsMenu | null>(null);

export function useTabsMenu(): TabsMenu | null {
  return useContext(TabsMenuContext);
}
