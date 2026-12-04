// Gantt'ın veriyle bağlanması (K-208): satırlar satır tablosunun filtresi ve sıralamasıyla (satır başlığı sütunlarının alanları), kutular her kutu
// ekseninin kaynağından (kutu ucu; Başlangıç ve Bitiş), dönemler senaryonun plan dönemleri (dönem filtresi istemcide; yalnız Gantt'a). Yalnız
// görünüşü değiştiren ayar (renk, kalınlık, yükseklik, dizilim, bölme, satır sütunu genişliği) yeniden istek atmaz: kutular eldeki veriyle anında
// çizilir. Odak (belirgin · soluk), pegging okları ve sürükleme izni burada hesaplanır; çizim `Gantt` bileşenindedir.
import { type Ref, useEffect, useMemo, useState } from "react";

import { ApiError, getJson, postJson } from "../../api/client";
import { tr } from "../../i18n/tr";
import { listApi, type ListColumn, type ListFilter, type Row, type SortItem } from "../../table/types";
import { Alert } from "../Alert";
import { type DragOf, type FocusOf, Gantt, type GanttApi, type GanttAxisData, type GanttMove } from "./Gantt";
import {
  axisFields, boxKey, type Columns, emptyBox, type FocusKey, focusField, type GanttAxis, type GanttBox, type GanttConfig, type GanttPeriod, type GanttRow, type GanttSource,
  type GanttViewConfig,
} from "./ganttModel";

const T = tr.gantt;

/** Satır listesinin Gantt bilgisi: kutu kaynakları ve Standart'ın Gantt'ı (hazır görünüm "Isı haritası"; hazır görünümler görünüm listesinde, K-213). */
export interface GanttInfo { sources: GanttSource[]; standard: GanttConfig | null }
interface BoxesResponse {
  boxes: GanttBox[]; outside: number; truncated: boolean; today: string; no_plan: boolean; periods: GanttPeriod[]; related_columns?: ListColumn[];
}
export interface GanttRelated { source: string; id: number; direction: "up" | "down" }

export const ganttApi = {
  /** Satır listesinin kutu kaynakları ve Standart'ın Gantt'ı. */
  describe: (rowList: string, signal?: AbortSignal) => getJson<GanttInfo>(`/api/${rowList}/gantt`, signal),
  rows: (rowList: string, body: { scenario_id?: number; fields: string[]; sort: SortItem[]; filters: ListFilter[] }, signal?: AbortSignal) =>
    postJson<{ rows: Row[]; truncated: boolean }>(`/api/${rowList}/gantt/rows`, body, signal),
  boxes: (source: string, body: { scenario_id?: number; row_list: string; start_field: string; end_field: string | null; fields: string[]; rows?: number[] },
          signal?: AbortSignal) => postJson<BoxesResponse>(`/api/${source}/gantt`, body, signal),
  /** Seçilen kaydın pegging ile bağlı olduğu kayıtlar. */
  related: (rowList: string, body: { scenario_id?: number; source: string; id: number }, signal?: AbortSignal) =>
    postJson<{ related: GanttRelated[] }>(`/api/${rowList}/gantt/related`, body, signal),
  /** PNG izi ve dosya adı; partial: görsel sınırına sığmadı, yalnız sığan kısım iniyor (dosya adında "kismi", K-213). */
  exportLog: (rowList: string, partial = false) => postJson<{ file_name: string }>(`/api/${rowList}/gantt/export-log`, { partial }),
};

export interface GanttPicked { key: string; axisIndex: number; axis: GanttAxis; box: GanttBox; columns: Columns; row: GanttRow; period: GanttPeriod | null }

/** Yüklenen verinin özeti (ayar paneli ve filtre için): dönemler, eksen başına kolonlar ve kutular. */
export interface GanttLoaded { periods: GanttPeriod[]; columns: Columns[]; boxes: GanttBox[][] }

interface Loaded {
  /** Verinin ait olduğu ayar ve istek anahtarı: yeni isteğin verisi gelene kadar çizim bununla kalır. */
  config: GanttConfig; key: string;
  rows: GanttRow[]; rowsTruncated: boolean; data: GanttAxisData[]; periods: GanttPeriod[]; today: string | null;
  outside: number; truncated: boolean; noPlan: boolean;
}

const text = (v: unknown) => (v === null || v === undefined ? "" : String(v));

/** Eksenin istediği ek alanlar: şeritteki odak seçeneklerinin alanları ve (sürüklemede) sabitleme alanı. */
const extraFields = (config: GanttConfig, axis: GanttAxis, source: GanttSource | undefined) => [
  ...config.focus.map((k) => focusField(source, k)).filter((f): f is string => Boolean(f)),
  ...(axis.drag && source?.fixed ? [source.fixed] : []),
];

/** İsteği değiştiren kısım: satır alanları ve eksen başına kaynak, tarihler ve istenen alanlar (görünüş ayarları dahil değil). */
const fetchKey = (config: GanttConfig, sources: readonly GanttSource[]) => JSON.stringify([
  config.row.columns.map((c) => [c.field, c.sub]),
  config.axes.map((a) => [a.source, a.start, a.end, axisFields(a, extraFields(config, a, sources.find((s) => s.list === a.source)))]),
]);

export function GanttView({ rowList, rowLabels, config, sources, filters, sort, scenarioId, reloadKey = 0, zoom, onZoom, fontSize, api, picked, pickedRow = null, onPick,
                            onRowPick, onRowMenu, onMenu, legend,
                            onLoaded, focus = null, selected = null, related = [], canDrag, onMove, onColumnWidth }: {
  rowList: string;
  /** Satır başlığı sütunlarının adları. */
  rowLabels: readonly string[];
  config: GanttViewConfig;
  sources: readonly GanttSource[];
  /** Satır tablosunun filtresi ve sıralaması: Gantt satırları tabloyla aynıdır (huni filtresi tablonunkiyle ortak). */
  filters: ListFilter[];
  sort: SortItem[];
  scenarioId: number | undefined;
  reloadKey?: number;
  zoom: number;
  onZoom(zoom: number): void;
  fontSize: number;
  api?: Ref<GanttApi>;
  /** Seçili kutuların anahtarları. */
  picked: readonly string[];
  /** Satırın tamamı seçiliyse satır (satır başlığı vurgulu). */
  pickedRow?: number | null;
  /** Tek tık; toggle: Ctrl (⌘) + tık. */
  onPick(pick: GanttPicked, toggle: boolean): void;
  /** Satır başlığına tık: satır ve bütün kutuları. */
  onRowPick?(row: GanttRow, boxes: GanttPicked[]): void;
  onRowMenu?(row: GanttRow, boxes: GanttPicked[], anchor: HTMLElement): void;
  onMenu?(pick: GanttPicked, anchor: HTMLElement): void;
  /** Açıklama şeridi açık mı (varsayılan kapalı; şeritteki "Açıklama" düğmesi). */
  legend: boolean;
  onLoaded?(loaded: GanttLoaded): void;
  /** Şeritte seçilen odak; seçili kutuyla uygulanır. */
  focus?: FocusKey | null;
  selected?: GanttPicked | null;
  /** İlişkili (pegging) odağında seçili kaydın bağlı kayıtları (sunucudan). */
  related?: readonly GanttRelated[];
  /** Sürükleme izni: true ya da yetki yoksa neden. Sürükleme yalnız olayı karşılayan ekran `onMove` verirse açılır (8.7 ve 8.8'e kadar hiçbiri vermez). */
  canDrag?: true | string;
  onMove?(move: GanttMove): void;
  onColumnWidth?(index: number, width: number): void;
}) {
  const [state, setState] = useState<{ status: "loading" | "ready" | "error"; error: string | null; loaded: Loaded | null }>({ status: "loading", error: null, loaded: null });
  const key = fetchKey(config, sources);
  const requestKey = JSON.stringify([rowList, key, filters, sort, scenarioId, reloadKey]);
  const sourceOf = (list: string) => sources.find((s) => s.list === list);

  useEffect(() => {
    const ctrl = new AbortController();
    setState((s) => ({ ...s, status: "loading", error: null }));
    (async () => {
      const cols = config.row.columns;
      const fields = [...new Set(cols.flatMap((c) => [c.field, ...(c.sub ? [c.sub] : [])]))];
      const found = await ganttApi.rows(rowList, { scenario_id: scenarioId, fields, sort, filters }, ctrl.signal);
      const rows: GanttRow[] = found.rows.map((r) => ({ id: Number(r.Id), cells: cols.map((c) => ({ title: text(r[c.field]), sub: c.sub ? text(r[c.sub]) : "" })) }));
      const ids = filters.length ? rows.map((r) => r.id) : undefined;   // filtre yoksa bütün satırların kutuları
      const lists = [...new Set(config.axes.map((a) => a.source))];
      const columnLists = await Promise.all(lists.map((s) => listApi(s).columns(ctrl.signal)));
      const base = new Map(lists.map((s, i) => [s, columnLists[i].columns]));
      const answers = await Promise.all(config.axes.map((a) => ganttApi.boxes(a.source, {
        scenario_id: scenarioId, row_list: rowList, start_field: a.start, end_field: a.end,
        fields: axisFields(a, extraFields(config, a, sourceOf(a.source))), rows: ids }, ctrl.signal)));
      // eksenin kolonları: kaynağın kolonları + istenen ilişkili alanların kolonları
      const columnsOf = (i: number): Columns => new Map<string, ListColumn>([...base.get(config.axes[i].source)!, ...(answers[i].related_columns ?? [])].map((c) => [c.field, c]));
      setState({ status: "ready", error: null, loaded: {
        config, key, rows, rowsTruncated: found.truncated, periods: answers[0]?.periods ?? [], today: answers[0]?.today ?? null,
        // "Boş kutuyu çizme" (K-216): kutu bilgisi alanlarının hepsi boş ya da 0 olan kutu çizilmez
        data: config.axes.map((a, i) => ({ columns: columnsOf(i), boxes: a.empty === "hide" ? answers[i].boxes.filter((b) => !emptyBox(a, b.values)) : answers[i].boxes })),
        outside: answers.reduce((n, a) => n + a.outside, 0), truncated: answers.some((a) => a.truncated), noPlan: answers.some((a) => a.no_plan),
      } });
    })().catch((e: unknown) => {
      if (ctrl.signal.aborted) return;
      setState((s) => ({ ...s, status: "error", error: e instanceof ApiError ? e.message : T.failed }));
    });
    return () => ctrl.abort();
  }, [requestKey]);  // eslint-disable-line react-hooks/exhaustive-deps

  const loaded = state.loaded;
  useEffect(() => {
    if (loaded) onLoaded?.({ periods: loaded.periods, columns: loaded.data.map((d) => d.columns), boxes: loaded.data.map((d) => [...d.boxes]) });
  }, [loaded]);  // eslint-disable-line react-hooks/exhaustive-deps
  // Görünüş ayarı değiştiyse (istek aynı) kutular eldeki veriyle yeni ayarla çizilir
  const draw = loaded && loaded.key === key ? config : loaded?.config;
  const notes = useMemo(() => (!loaded ? [] : [
    ...(loaded.noPlan ? [T.noPlan] : []), ...(loaded.outside ? [T.outside(loaded.outside)] : []),
    ...(loaded.truncated ? [T.truncated] : []), ...(loaded.rowsTruncated ? [T.rowsTruncated] : []),
  ]), [loaded]);

  // odak: seçili kutunun odak alanındaki değer; kaynağında odak alanı olmayan kutu etkilenmez
  const focusOf = useMemo<FocusOf | undefined>(() => {
    if (!focus || !selected || !draw || !loaded) return undefined;
    if (focus === "pegging") {
      if (!sourceOf(selected.axis.source)?.pegging) return undefined;
      const ids = new Set(related.map((r) => `${r.source}:${r.id}`));
      return (axis, box) => {
        const src = draw.axes[axis]?.source;
        if (!src || !sourceOf(src)?.pegging) return null;
        return boxKey(axis, box) === selected.key || ids.has(`${src}:${box.id}`) ? "on" : "off";
      };
    }
    const field = focusField(sourceOf(selected.axis.source), focus);
    const value = field ? selected.box.values[field] : undefined;
    if (value === undefined || value === null || value === "") return undefined;
    return (axis, box) => {
      const f = focusField(sourceOf(draw.axes[axis]?.source ?? ""), focus);
      if (!f) return null;
      return box.values[f] === value ? "on" : "off";
    };
  }, [focus, selected, draw, loaded, related, sources]);  // eslint-disable-line react-hooks/exhaustive-deps

  const arrows = useMemo(() => {
    if (focus !== "pegging" || !selected || !draw || !loaded || !related.length) return null;
    const to: { key: string; direction: "up" | "down" }[] = [];
    draw.axes.forEach((a, i) => {
      const byId = new Map(loaded.data[i]?.boxes.map((b) => [b.id, b]) ?? []);
      related.filter((r) => r.source === a.source).forEach((r) => { const b = byId.get(r.id); if (b) to.push({ key: boxKey(i, b), direction: r.direction }); });
    });
    return { from: selected.key, to };
  }, [focus, selected, draw, loaded, related]);

  const dragOf = useMemo<DragOf>(() => (axis, box) => {
    const a = draw?.axes[axis];
    if (!a?.drag) return undefined;
    if (canDrag !== undefined && canDrag !== true) return canDrag;
    const fixed = sourceOf(a.source)?.fixed;
    return fixed && box.values[fixed] === true ? T.fixedNoMove : true;
  }, [draw, canDrag, sources]);  // eslint-disable-line react-hooks/exhaustive-deps

  if (state.status === "error") return <Alert tone="error">{state.error}</Alert>;
  if (!loaded || !draw) return <p className="sc-muted">{T.loading}</p>;
  const toPicked = (p: { key: string; axis: number; box: GanttBox }): GanttPicked => ({
    key: p.key, axisIndex: p.axis, axis: draw.axes[p.axis], box: p.box, columns: loaded.data[p.axis].columns,
    row: loaded.rows.find((r) => r.id === p.box.row)!, period: loaded.periods.find((x) => x.start === p.box.period) ?? null,
  });
  /** Satırın bütün kutuları (eksen sırasıyla, dönem sırasıyla). */
  const rowBoxes = (id: number) => loaded.data.flatMap((d, axis) => d.boxes.filter((b) => b.row === id).map((box) => toPicked({ key: boxKey(axis, box), axis, box })));
  const rowOf = (id: number) => loaded.rows.find((r) => r.id === id)!;
  return (
    <Gantt rows={loaded.rows} rowLabels={rowLabels} periods={loaded.periods} range={config.period} today={loaded.today} config={draw} data={loaded.data}
           zoom={zoom} onZoom={onZoom} fontSize={fontSize} api={api} picked={picked} pickedRow={pickedRow} notes={notes} legend={legend}
           emptyPeriods={loaded.periods.length ? T.noPeriodsInRange : undefined} focusOf={focusOf} arrows={arrows} dragOf={dragOf}
           onMove={onMove} onColumnWidth={onColumnWidth}
           onPick={(p, toggle) => onPick(toPicked(p), Boolean(toggle))} onMenu={onMenu ? (p, anchor) => onMenu(toPicked(p), anchor) : undefined}
           onRowPick={onRowPick ? (id) => onRowPick(rowOf(id), rowBoxes(id)) : undefined}
           onRowMenu={onRowMenu ? (id, anchor) => onRowMenu(rowOf(id), rowBoxes(id), anchor) : undefined} />
  );
}
