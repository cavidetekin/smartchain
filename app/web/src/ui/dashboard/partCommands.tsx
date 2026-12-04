// Pano parçasının sağ tık komutları (K-224 demo düzeltmesi): panoda detay paneli ve başka ekrana geçiş yoktur; yalnız kendi penceresinde açılan
// komutlar kalır: "Pegging zincirini göster" (K-214; tedarik planı, pegging, malzeme hareketleri ve talep satırları) ve "Üretim akışı" (K-200;
// malzeme ve alokasyon kuralı). Komutlar hücre menüsünde Kopyala'nın ardından (⋯ kolonu eklenmez).
import { type ReactNode, useCallback, useState } from "react";

import { tr } from "../../i18n/tr";
import { type ChainStart, PeggingChain } from "../../screens/PeggingChain";
import { ProductionFlow } from "../../screens/ProductionFlow";
import type { CellMenuItem } from "../../table/DataTable";
import type { ListColumn, Row } from "../../table/types";

const CHAIN = tr.materialPlan.chainShow;

/** Listenin satırından açılan pencere: zincirin başlangıcı ya da üretim akışının malzemesi; yoksa null. */
export function commandOf(list: string, r: Row): { chain: ChainStart } | { flow: number } | null {
  switch (list) {
    case "plan-planned-supply": return { chain: { kind: "supply", id: Number(r.Id) } };
    case "plan-pegging": return { chain: { kind: "pegging", id: Number(r.Id) } };
    case "plan-material-transaction": return r.MainMovement === "Transfer" ? null : { chain: { kind: "transaction", id: Number(r.Id) } };
    case "plan-planned-demand": return Number(r.FulfilledQuantity ?? 0) > 0 ? { chain: { kind: "demand", id: Number(r.Id) } } : null;
    case "plan-demand-fulfillment": return r.PlannedDemandId != null ? { chain: { kind: "demand", id: Number(r.PlannedDemandId) } } : null;
    case "materials": return Number.isFinite(Number(r.Id)) ? { flow: Number(r.Id) } : null;
    case "master-allocation-rule": return r.MaterialId != null ? { flow: Number(r.MaterialId) } : null;
    default: return null;
  }
}

export function usePartCommands(list: string): { cellMenu: (col: ListColumn, row: Row) => CellMenuItem[]; element: ReactNode } {
  const [chain, setChain] = useState<ChainStart | null>(null);
  const [flow, setFlow] = useState<number | null>(null);
  const cellMenu = useCallback((_col: ListColumn, row: Row): CellMenuItem[] => {
    const c = commandOf(list, row);
    if (!c) return [];
    return "chain" in c ? [{ label: CHAIN, onClick: () => setChain(c.chain) }] : [{ label: tr.productionFlow.menu, onClick: () => setFlow(c.flow) }];
  }, [list]);
  const element = (
    <>
      {chain && <PeggingChain key={`${chain.kind}:${chain.id}`} start={chain} onClose={() => setChain(null)} />}
      {flow !== null && <ProductionFlow materialId={flow} onClose={() => setFlow(null)} />}
    </>
  );
  return { cellMenu, element };
}
