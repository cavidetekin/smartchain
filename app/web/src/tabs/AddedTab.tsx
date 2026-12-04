// Eklenen sekmenin içeriği (K-223, docs/12 "Sekme yönetimi"): Tablo sekmesi ortak tablodur (sekmenin listesi, görünüm kapsamı `sekme-<id>`, kilitli
// sabit filtre); detay sekmesinde üst kayda seçilen yolla bağ (`via`) eklenir. Pano sekmesi panodur (K-224, `ui/dashboard`).
import { type ReactNode, useEffect, useRef } from "react";

import { emitNotice } from "../api/client";
import { tr } from "../i18n/tr";
import { DataTable } from "../table/DataTable";
import { type ListFilter, type ListValue } from "../table/types";
import { Dashboard } from "../ui/dashboard/Dashboard";
import { type DetailMaster, MAX_MASTER_IDS, type ScreenTab } from "./screenTabs";

const T = tr.screenTabs;
const NO_ITEMS = () => [];

/** Detay sekmesinin filtresi: seçilen yol (`via`, seçili üst kayıtların kimlikleri; çoklu seçimde hepsi "içinde"). undefined: üst kayıt yok. */
export function useDetailFilters(tab: ScreenTab, master: DetailMaster | null): ListFilter[] | undefined {
  const path = tab.area === "Detay" ? tab.detail_path : null;
  const all = master?.ids ?? [];
  const ids = all.slice(0, MAX_MASTER_IDS);
  const key = path && master ? JSON.stringify([tab.key, path.steps, master.list, ids]) : "";
  const noticed = useRef("");
  useEffect(() => {   // 500 kayıt sınırı (K-223, Ek 1): standart kısa bildirim, ilk 500 kayıt
    if (key && all.length > MAX_MASTER_IDS && noticed.current !== key) {
      noticed.current = key;
      emitNotice(T.capped);
    }
  }, [key, all.length]);
  if (!path) return [];
  if (!master || !ids.length || path.steps == null) return undefined;
  return [{ field: "Id", op: "via", path: { from: path.from, steps: path.steps.map((s) => ({ column: s.column, dir: s.dir, to: s.to })) }, values: ids as ListValue[] }];
}

export function AddedTab({ tab, lead, end, compact = false, master = null }: {
  tab: ScreenTab; lead: ReactNode; end?: ReactNode; compact?: boolean; master?: DetailMaster | null;
}) {
  if (tab.type === "Pano" || !tab.list) return <Dashboard tab={tab} lead={lead} end={end} compact={compact} />;
  return <TableTab tab={tab} lead={lead} end={end} compact={compact} master={master} />;
}

function TableTab({ tab, lead, end, compact, master }: { tab: ScreenTab; lead: ReactNode; end?: ReactNode; compact: boolean; master: DetailMaster | null }) {
  const filters = useDetailFilters(tab, master);
  if (filters === undefined) return null;
  return <DataTable key={`${tab.key}:${JSON.stringify(filters)}`} list={tab.list!} viewScope={tab.key} baseFilters={filters} lockedGroups={tab.fixed_filter}
                    toolbarLead={lead} toolbarEnd={end} compact={compact} cellMenu={compact ? NO_ITEMS : undefined} />;
}
