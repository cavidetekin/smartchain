// Toplam satırı (K-210, docs/12): düz görünümde filtreden geçen bütün satırların ara toplamları sunucudan (`POST …/totals`). Filtre, görünen alanlar,
// ara toplam türleri ya da grafik seçimi değişince yeniden istenir; kural ve sıralama değişince istenmez. Gruplu görünümde kullanılmaz (değerler
// gruplu cevabın kökünden gelir).
import { useEffect, useMemo, useState } from "react";

import { ApiError } from "../api/client";
import type { ChartSelection } from "../ui/chart/chartModel";
import { listApi, type AggSpec, type ListFilter, type MeasureSpec, type TotalsResponse } from "./types";
import type { ListRequest } from "./useListQuery";

export function useTotals(list: string, request: ListRequest | null, aggregates: Record<string, AggSpec>, reloadKey?: unknown): TotalsResponse | null {
  const api = useMemo(() => listApi(list), [list]);
  const key = request
    ? JSON.stringify([request.fields, request.filters, request.chart_selection ?? null, request.compare ?? null, aggregates, reloadKey ?? null])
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

/** Özet kart değerleri (K-222, docs/12 "Özet kartları"): toplam satırının ucu ve yolu (`measures`), alansız ve ara toplamsız. Bütün görünüm türlerinde
 *  (tablo, pivot, grafik, Gantt, pano parçası) aynı istek. Filtre, grafik seçimi ya da ölçülerin alanı, yöntemi, ağırlığı değişince yeniden istenir
 *  (başlık, hedef, renk ve alt bilgi metni değişince istenmez); yenilenirken eski değer kalır. measures yalnız geçerli ölçülerdir (`cardMeasures`:
 *  yarım düzenlenmiş kart istek atmaz). Hata: failed ve sunucunun nedeni (kartın ipucunda; kart "—" ile susmaz). */
export function useMeasures(list: string, filters: ListFilter[] | null, chartSelection: ChartSelection | undefined, measures: MeasureSpec[],
                            reloadKey?: unknown): { data: TotalsResponse | null; failed: boolean; error: string | null } {
  const api = useMemo(() => listApi(list), [list]);
  const specs = measures.map((m) => ({ id: m.id, field: m.field, fn: m.fn, ...(m.fn === "wavg" && m.weight ? { weight: m.weight } : {}) }));
  const key = filters && specs.length ? JSON.stringify([filters, chartSelection ?? null, specs, reloadKey ?? null]) : "";
  const [data, setData] = useState<{ key: string; totals: TotalsResponse | null; error: string | null } | null>(null);
  useEffect(() => {
    if (!key) return undefined;
    const ctrl = new AbortController();
    api.totals({ fields: [], aggregates: {}, filters: filters!, measures: specs, ...(chartSelection ? { chart_selection: chartSelection } : {}) }, ctrl.signal)
      .then((totals) => setData({ key, totals, error: null }))
      .catch((e: unknown) => { if (!ctrl.signal.aborted) setData({ key, totals: null, error: errorText(e) }); });
    return () => ctrl.abort();
  }, [api, key]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!key) return { data: null, failed: false, error: null };
  const failed = Boolean(data && data.key === key && data.totals === null);
  return { data: data?.totals ?? null, failed, error: failed ? data!.error : null };
}

/** Hatanın okunur nedeni: sunucunun ayrıntısı (alan sorunu) ya da iletisi. */
function errorText(e: unknown): string | null {
  if (e instanceof ApiError) return e.details.map((d) => d.problem).filter(Boolean).join("; ") || e.message || null;
  return e instanceof Error ? e.message || null : null;
}
