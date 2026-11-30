// Toplam satırı (K-210, docs/12): düz görünümde süzgeçten geçen bütün satırların ara toplamları sunucudan (`POST …/totals`). Süzgeç, görünen alanlar,
// ara toplam türleri ya da grafik seçimi değişince yeniden istenir; kural ve sıralama değişince istenmez. Gruplu görünümde kullanılmaz (değerler
// gruplu cevabın kökünden gelir).
import { useEffect, useMemo, useState } from "react";

import { listApi, type AggSpec, type TotalsResponse } from "./types";
import type { ListRequest } from "./useListQuery";

export function useTotals(list: string, request: ListRequest | null, aggregates: Record<string, AggSpec>, reloadKey?: unknown): TotalsResponse | null {
  const api = useMemo(() => listApi(list), [list]);
  const key = request
    ? JSON.stringify([request.fields, request.filters, request.chart_selection ?? null, aggregates, reloadKey ?? null])
    : "";
  const [data, setData] = useState<{ key: string; totals: TotalsResponse } | null>(null);
  useEffect(() => {
    if (!request) return undefined;
    const ctrl = new AbortController();
    api.totals({ fields: request.fields, aggregates, filters: request.filters, ...(request.chart_selection ? { chart_selection: request.chart_selection } : {}) },
               ctrl.signal)
      .then((totals) => setData({ key, totals }))
      .catch(() => undefined);   // toplam satırı yardımcıdır: hata tabloyu durdurmaz, satır görünmez
    return () => ctrl.abort();
  }, [api, key]);  // eslint-disable-line react-hooks/exhaustive-deps
  return request ? data?.totals ?? null : null;   // yenilenirken eski değer kalır (satır kaybolup gelmesin)
}
