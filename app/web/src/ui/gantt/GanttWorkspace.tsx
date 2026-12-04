// Gantt çalışma alanı (K-208, K-213; docs/12 "Gantt standardı"): satır tablosu Gantt kipinde, araç satırı (yakınlaştırma, odak, huni, Açıklama,
// Görsel indir menüsü) ve ayar paneli. Gantt her listenin görünüm kipidir (Planlama › Gantt ekranı K-213 ile kalktı); bugün Kaynak doluluk ›
// Isı haritası kullanır. Ekran satır listesini, görünüm kapsamını ve görselin başlığını verir; detayı ekran kurar (alttaki panel): kutunun ya da
// satır başlığının sağ tık menüsündeki "Detayı göster" `onDetail`'i çağırır. Seçim (K-213 madde 12) tek satırdadır: tek tık kutuyu seçer (indigo
// halka; odak seçiliyse son tıklanan kutuyla uygulanır), Ctrl (⌘) + tık seçime ekler ya da çıkarır, başka satıra tık seçimi o satıra taşır, satır
// başlığına tık satırın bütün kutularını seçer; her değişiklikte `onPick` seçimi bir bütün olarak alır (detay açıksa içerik seçilene geçer).
// ⚙ menüsünde "Gantt görünümü" tabloyla Gantt arasında geçer, "Gantt ayarları" ayar panelini açar; ayar görünümle saklanır (`view.gantt`). Grupla,
// Alanlar ve Detay düğmeleri Gantt'ta yok. Sürükle-bırak olayı karşılayan ekran olmadığı için kapalı (8.7 ve 8.8'de açılır; 8.10 kalktı, K-213 madde 13).
// Görsel indir › Tümünü indir sınırı aşarsa yalnız sığan kısım iner, dosya adında "kismi" yazar; bilgi şeridi yoktur (K-213).
import { ImageDown, Info, Scan, ZoomIn, ZoomOut } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import { ApiError, emitNotice, saveBlob } from "../../api/client";
import { tr } from "../../i18n/tr";
import { useShell } from "../../shell/ShellContext";
import { DataTable } from "../../table/DataTable";
import type { ListFilter } from "../../table/types";
import type { PartMode } from "../dashboard/partMode";
import { Alert } from "..";
import { MenuActions, RowPopMenu } from "../PopMenu";
import { GANTT_ZOOM_MAX, GANTT_ZOOM_MIN, type GanttApi } from "./Gantt";
import { type FocusKey, focusName, type GanttRow, type GanttViewConfig } from "./ganttModel";
import { GanttPanel } from "./GanttPanel";
import { ganttApi, type GanttInfo, type GanttLoaded, type GanttPicked, type GanttRelated, GanttView } from "./GanttView";
import { ZOOM_STEPS } from "../zoom";

const T = tr.gantt;

/** Gantt'taki seçim (K-213 madde 12): tek satırda; kutular (tek tık ya da Ctrl + tıkla birden çok) ya da satırın tamamı (`whole`, satır başlığı). */
export interface GanttSelection { row: GanttRow; boxes: GanttPicked[]; whole: boolean }
/** İç durum: odak son tıklanan kutuyla uygulanır (satır seçiminde yok). */
type Selected = GanttSelection & { anchor: GanttPicked | null };
const publicOf = ({ row, boxes, whole }: Selected): GanttSelection => ({ row, boxes, whole });

/** Gantt kipinin gövdesi: çizim ve ayar paneli. Kip kapanınca (Tablo'ya dönünce) seçim ve menü kapanır. */
function GanttMode({ children, onLeave }: { children: ReactNode; onLeave(): void }) {
  const leave = useRef(onLeave);
  leave.current = onLeave;
  useEffect(() => () => leave.current(), []);
  return <div className="sc-gantt-wrap">{children}</div>;
}

export function GanttWorkspace({ rowList, viewScope, imageTitle, onDetail, onPick, toolbarLead, toolbarEnd, reloadKey, part, baseFilters }: {
  /** Pano parçası (K-224): görünüm parçanın içeriğidir (ortak tablonun parça kipi). */
  part?: PartMode;
  /** Ek filtre (panonun ortak filtresi): her isteğe eklenir. */
  baseFilters?: ListFilter[];
  /** Satır tablosu (ör. Kaynak grubu). */
  rowList: string;
  /** Görünüm kapsamı (Planlama › Gantt `gantt`, Kaynak doluluk › Isı haritası `kaynak-doluluk`). */
  viewScope: string;
  /** Görselin başlığının ilk parçası (ekranın adı). */
  imageTitle: string;
  /** Kutunun ve satır başlığının sağ tık menüsündeki "Detayı göster" (detayı ekran kurar); verilmezse sağ tık menüsü yok. */
  onDetail?(selection: GanttSelection): void;
  /** Seçim değişti (detay açıksa ekran içeriği seçilene geçirir). */
  onPick?(selection: GanttSelection): void;
  /** Tablonun şeridinin solu (ör. ekranın sekmeleri). */
  toolbarLead?: ReactNode;
  /** Şeridin en sağı (ör. pano parçasında "Görünüm ayarlarını kapat"). */
  toolbarEnd?: ReactNode;
  /** Değişince satırlar ve kutular yeniden okunur (ör. duruş girildi; K-213 bağımlı alanlar). */
  reloadKey?: number;
}) {
  const { scenario, fontSize } = useShell();
  const [info, setInfo] = useState<GanttInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [legend, setLegend] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [selection, setSelection] = useState<Selected | null>(null);
  const current = useRef<Selected | null>(null);
  const selected = selection?.anchor ?? null;
  const [menu, setMenu] = useState<{ selection: Selected; anchor: HTMLElement } | null>(null);
  const [loaded, setLoaded] = useState<GanttLoaded | null>(null);
  const [focus, setFocus] = useState<FocusKey | null>(null);
  const [related, setRelated] = useState<GanttRelated[]>([]);
  const [saving, setSaving] = useState(false);
  const [pngMenu, setPngMenu] = useState<HTMLElement | null>(null);
  const api = useRef<GanttApi>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    ganttApi.describe(rowList, ctrl.signal)
      .then(setInfo)
      .catch((e: unknown) => { if (!ctrl.signal.aborted) setError(e instanceof ApiError ? e.message : T.failed); });
    return () => ctrl.abort();
  }, [rowList]);

  // İlişkili (pegging) odağı: seçili kaydın bağlı kayıtları sunucudan
  const pegging = focus === "pegging" && selected !== null && Boolean(info?.sources.find((s) => s.list === selected.axis.source)?.pegging);
  useEffect(() => {
    if (!pegging || !selected) { setRelated([]); return undefined; }
    const ctrl = new AbortController();
    ganttApi.related(rowList, { scenario_id: scenario?.id, source: selected.axis.source, id: selected.box.id }, ctrl.signal)
      .then((r) => setRelated(r.related))
      .catch(() => { if (!ctrl.signal.aborted) setRelated([]); });
    return () => ctrl.abort();
  }, [pegging, selected?.key, scenario?.id]);  // eslint-disable-line react-hooks/exhaustive-deps

  // Seçim (tek satırda): ekran detay açıksa içeriği seçilene geçirir
  const pickRef = useRef(onPick);
  pickRef.current = onPick;
  const apply = useCallback((next: Selected) => { current.current = next; setSelection(next); pickRef.current?.(publicOf(next)); }, []);
  const pickBox = useCallback((p: GanttPicked, toggle: boolean) => {
    const cur = current.current;
    if (toggle && cur && cur.row.id === p.box.row) {
      const has = cur.boxes.some((b) => b.key === p.key);
      const boxes = has ? cur.boxes.filter((b) => b.key !== p.key) : [...cur.boxes, p];
      if (!boxes.length) { current.current = null; setSelection(null); return; }   // son kutu da çıktı: seçim yok, detay olduğu gibi kalır
      apply({ row: cur.row, boxes, whole: false, anchor: has ? boxes[boxes.length - 1] : p });
    } else {
      apply({ row: p.row, boxes: [p], whole: false, anchor: p });
    }
  }, [apply]);
  const pickRow = useCallback((row: GanttRow, boxes: GanttPicked[]) => apply({ row, boxes, whole: true, anchor: null }), [apply]);
  const leave = useCallback(() => { current.current = null; setSelection(null); setMenu(null); }, []);
  const stepZoom = (dir: 1 | -1) => setZoom((z) => (dir > 0 ? ZOOM_STEPS.find((s) => s > z + 0.001) ?? GANTT_ZOOM_MAX
    : [...ZOOM_STEPS].reverse().find((s) => s < z - 0.001) ?? Math.max(GANTT_ZOOM_MIN, Math.min(z, ZOOM_STEPS[0]))));

  if (error || !info) return error ? <Alert tone="error">{error}</Alert> : <p className="sc-muted">{T.loading}</p>;

  // Şeridin sağı: yakınlaştırma ve odak (huni ardından, görünüm seçiminden önce); Açıklama ve PNG tablo düğmelerinde Grafik'ten sonra
  const actions = (gantt: GanttViewConfig) => {
    const current = focus && gantt.focus.includes(focus) ? focus : null;
    return (
      <>
        <div className="sc-flow-tools sc-gantt-tools">
          <span className="sc-flow-zoom" aria-live="polite">{T.zoomLevel(Math.round(zoom * 100))}</span>
          <button type="button" className="sc-tool-btn" aria-label={T.zoomOut} title={T.zoomOut} disabled={zoom <= GANTT_ZOOM_MIN + 0.001}
                  onClick={() => stepZoom(-1)}><ZoomOut aria-hidden="true" /></button>
          <button type="button" className="sc-tool-btn" aria-label={T.zoomIn} title={T.zoomIn} disabled={zoom >= GANTT_ZOOM_MAX - 0.001}
                  onClick={() => stepZoom(1)}><ZoomIn aria-hidden="true" /></button>
          <button type="button" className="sc-tool-btn" aria-label={T.zoomFit} title={T.zoomFit}
                  onClick={() => { const z = api.current?.fit(); if (z) setZoom(Math.floor(z * 100) / 100); }}><Scan aria-hidden="true" /></button>
          <button type="button" className="sc-tool-btn sc-tool-btn--text" aria-label={T.zoomResetTitle} title={T.zoomResetTitle} disabled={Math.abs(zoom - 1) < 0.001}
                  onClick={() => setZoom(1)}>{T.zoomReset}</button>
        </div>
        {gantt.focus.length > 0 && (
          <select className={`sc-input sc-select sc-gantt-focus-select${current ? " is-on" : ""}`} aria-label={T.focus} value={current ?? ""}
                  onChange={(e) => setFocus((e.target.value || null) as FocusKey | null)}>
            <option value="">{T.focusNone}</option>
            {gantt.focus.map((k) => <option key={k} value={k}>{focusName(k, gantt.axes, info.sources)}</option>)}
          </select>
        )}
      </>
    );
  };
  /** PNG: ekranda görünen bölge (2 kat) ya da bütün Gantt (filtreden geçen bütün satırlar ve dönemler; 1,5 kat; üst sınırla). İz yazılmazsa inmez. */
  const download = async (all: boolean) => {
    const shot = api.current?.snapshot({ all });
    if (!shot || saving) return;
    setSaving(true);
    try {
      const { ganttPng } = await import("./ganttImage");
      const out = await ganttPng(shot, [imageTitle, T.rowLabels[rowList], scenario?.name].filter(Boolean).join(" · "), all ? 1.5 : 2);
      // sınırı aşan görsel: yalnız sığan kısım iner, dosya adında "kismi" (K-213; bilgi şeridi yok)
      const { file_name } = await ganttApi.exportLog(rowList, out.shown < out.total);
      saveBlob(out.blob, file_name);
    } catch (e) {
      emitNotice(e instanceof ApiError ? e.message : T.pngFailed);
    } finally {
      setSaving(false);
    }
  };
  const buttons = (
    <>
      <button type="button" className={`sc-tool-btn${legend ? " is-on" : ""}`} aria-label={T.legendToggle} title={legend ? T.legendHide : T.legendShow}
              aria-pressed={legend} onClick={() => setLegend((v) => !v)}><Info aria-hidden="true" /></button>
      <button type="button" className="sc-tool-btn" aria-label={T.png} title={T.png} aria-haspopup="menu" aria-expanded={pngMenu !== null} disabled={saving}
              onClick={(e) => { const at = e.currentTarget; setPngMenu((m) => (m ? null : at)); }}><ImageDown aria-hidden="true" /></button>
    </>
  );

  return (
    <>
      <DataTable list={rowList} viewScope={viewScope} toolbarLead={toolbarLead} toolbarEnd={toolbarEnd} reloadKey={reloadKey} part={part} baseFilters={baseFilters}
                     gantt={{
                       standard: info.standard, periods: loaded?.periods ?? [], actions, buttons,
                       render: (ctx) => (
                         <GanttMode onLeave={leave}>
                           <GanttView rowList={rowList} rowLabels={ctx.gantt.row.columns.map((c) => ctx.columns.find((x) => x.field === c.field)?.label ?? c.field)}
                                      config={ctx.gantt} sources={info.sources}
                                      filters={ctx.filters} sort={ctx.sort} scenarioId={scenario?.id} zoom={zoom} onZoom={setZoom} fontSize={fontSize} api={api}
                                      reloadKey={reloadKey}
                                      picked={selection?.boxes.map((b) => b.key) ?? []} pickedRow={selection?.whole ? selection.row.id : null}
                                      onPick={pickBox} onRowPick={pickRow}
                                      onMenu={onDetail ? (p, anchor) => {
                                        // seçili kutuya sağ tık seçimi korur; seçili olmayan kutu tek başına seçilir
                                        const cur = current.current;
                                        if (!cur || !cur.boxes.some((b) => b.key === p.key)) pickBox(p, false);
                                        setMenu({ selection: current.current!, anchor });
                                      } : undefined}
                                      onRowMenu={onDetail ? (row, boxes, anchor) => { pickRow(row, boxes); setMenu({ selection: current.current!, anchor }); } : undefined}
                                      legend={legend} onLoaded={setLoaded} focus={focus && ctx.gantt.focus.includes(focus) ? focus : null} selected={selected}
                                      related={related}
                                      onColumnWidth={(i, width) => ctx.setGantt({ ...ctx.gantt, row: { columns: ctx.gantt.row.columns.map((c, k) => (k === i ? { ...c, width } : c)) } })} />
                           {ctx.panel && (
                             <GanttPanel gantt={ctx.gantt} rowList={rowList} rowColumns={ctx.columns} sources={info.sources} onChange={ctx.setGantt}
                                         onClose={ctx.closePanel} onRowRelated={ctx.addRelated} />
                           )}
                         </GanttMode>
                       ),
                     }} />
      {pngMenu && (
        <RowPopMenu label={T.png} anchor={pngMenu} onClose={() => setPngMenu(null)}>
          <MenuActions items={[{ label: T.pngVisible, onClick: () => void download(false) }, { label: T.pngAll, onClick: () => void download(true) }]}
                       onDone={() => setPngMenu(null)} end={false} />
        </RowPopMenu>
      )}
      {menu && (
        <RowPopMenu label={menu.selection.whole ? T.rowMenu : T.boxMenu} anchor={menu.anchor} onClose={() => setMenu(null)}>
          <MenuActions items={[{ label: T.detailShow, onClick: () => onDetail?.(publicOf(menu.selection)) }]} onDone={() => setMenu(null)} end={false} />
        </RowPopMenu>
      )}
    </>
  );
}
