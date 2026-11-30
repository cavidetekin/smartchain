// Gantt (ekran 14; K-208, docs/12 "Gantt standardı"). Gantt, satır tablosunun bir görünüm kipidir: ⚙ menüsünde "Gantt görünümü" (pivottaki gibi)
// tabloyla Gantt arasında geçer, "Gantt ayarları" ayar panelini açar; ayar görünümle saklanır (`view.gantt`). Ekranın görünümleri satır tablosunun
// görünümlerinden ayrı kapsamdadır (`?scope=gantt`). Açılış: kişisel görünüm → kullanıcının varsayılanı → şirket standardı (Admin belirler) →
// ürünün Standart'ı (ısı haritası). Hazır ayarın düzenlenmesi bu ekranda yok (8.2'de Kaynak doluluk sekmelerinde). Şeridin sağında yakınlaştırma,
// odak ve huni (alan süzgeci tablonunkiyle ortak, dönem süzgeci yalnız Gantt'a); tablo düğmelerinde Açıklama ve Görsel (menü: Ekranda görüneni ·
// Tümünü); Grupla, Alanlar ve Detay düğmeleri Gantt'ta yok. Tıklama: tek tık kutuyu seçer (indigo halka) ve odak seçiliyse odağı uygular; alt bölme
// açıksa içeriği seçilen kutuya geçer. Detay sağ tık menüsündeki "Detayı göster" ile açılır; ✕ ve Esc alt bölmeyi kapatır, seçim kalır; çift tık bu
// adımda bir şey yapmaz (ileride Düzenle). İlişkili odağında bağlı kayıtlara oklar. Sürükle-bırak olayı karşılayan ekran olmadığı için kapalı (8.10).
// Alt bölme ana–detay standardıyla (K-161, K-173): ilk sekme "Kutu özeti", kaynağa göre öteki sekmeler sonra. Ekran senaryoya bağlıdır (K-207).
import { ImageDown, Info, Scan, ZoomIn, ZoomOut } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import { ApiError, emitNotice, saveBlob } from "../api/client";
import { tr } from "../i18n/tr";
import { useShell } from "../shell/ShellContext";
import { DataTable, formatCell } from "../table/DataTable";
import type { ListFilter } from "../table/types";
import { Alert, type DetailTab, FieldSummary, MasterDetail } from "../ui";
import { MenuActions, RowPopMenu } from "../ui/PopMenu";
import { GANTT_ZOOM_MAX, GANTT_ZOOM_MIN, type GanttApi } from "../ui/gantt/Gantt";
import { type FocusKey, focusName, type GanttViewConfig } from "../ui/gantt/ganttModel";
import { GanttPanel } from "../ui/gantt/GanttPanel";
import { ganttApi, type GanttInfo, type GanttLoaded, type GanttPicked, type GanttRelated, GanttView } from "../ui/gantt/GanttView";
import { ZOOM_STEPS } from "../ui/zoom";

const T = tr.gantt;
const ROW_LIST = "master-resource-group";
const NO_ITEMS = () => [];
type Tab = "box" | "loads";

/** Kutunun ayrıntısında açılan tablo: kutu kaynağı → liste ve kutuya göre sabit süzgeç. */
const DETAIL_TABLES: Record<string, { list: string; label: string; filters(p: GanttPicked): ListFilter[] }> = {
  "plan-resource-group-period": {
    list: "plan-capacity-load", label: T.detail.loads,
    filters: (p) => [{ field: "ResourceGroupId", op: "eq", value: p.box.row }, { field: "PeriodStart", op: "between", from: p.box.period, to: p.box.period }],
  },
};

/** Ayrıntının sekmeleri: önce her zaman "Kutu özeti", sonra kaynağa göre (tek sekme olsa da sekme görünür, K-171). */
const tabsOf = (p: GanttPicked): DetailTab<Tab>[] => [
  { value: "box", label: T.detail.box, count: 1 },
  ...(DETAIL_TABLES[p.axis.source] ? [{ value: "loads" as const, label: DETAIL_TABLES[p.axis.source].label, count: 1 }] : []),
];

/** Kutu özeti: kutunun ipucu alanları, bilgi kartı (sıkı "Alan: değer", genişliğe göre sütunlar); şerit standart alt tablonunki gibi. */
function BoxSummary({ picked, strip, controls }: { picked: GanttPicked; strip: ReactNode; controls: ReactNode }) {
  const items = picked.axis.tip.flatMap((f) => {
    const col = picked.columns.get(f);
    return col ? [{ key: f, label: col.label, value: formatCell(col, picked.box.values[f]), numeric: col.type === "number" || col.type === "integer" || col.type === "date" }] : [];
  });
  return (
    <div className="sc-table sc-gantt-summary">
      <div className="sc-table-toolbar sc-table-toolbar--compact">
        <div className="sc-table-toolbar-main">{strip}</div>
        <div className="sc-table-tools">{controls}</div>
      </div>
      <div className="sc-summary-card"><FieldSummary label={T.detail.box} items={items} /></div>
    </div>
  );
}

/** Gantt kipinin gövdesi: çizim ve ayar paneli. Kip kapanınca (Tablo'ya dönünce) seçim ve alt bölme kapanır. */
function GanttMode({ children, onLeave }: { children: ReactNode; onLeave(): void }) {
  const leave = useRef(onLeave);
  leave.current = onLeave;
  useEffect(() => () => leave.current(), []);
  return <div className="sc-gantt-wrap">{children}</div>;
}

export function GanttScreen() {
  const { scenario, fontSize } = useShell();
  const [info, setInfo] = useState<GanttInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [legend, setLegend] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [selected, setSelected] = useState<GanttPicked | null>(null);
  const [detail, setDetail] = useState<{ open: boolean; tab: Tab }>({ open: false, tab: "box" });
  const [menu, setMenu] = useState<{ pick: GanttPicked; anchor: HTMLElement } | null>(null);
  const [loaded, setLoaded] = useState<GanttLoaded | null>(null);
  const [focus, setFocus] = useState<FocusKey | null>(null);
  const [related, setRelated] = useState<GanttRelated[]>([]);
  const [saving, setSaving] = useState(false);
  const [pngMenu, setPngMenu] = useState<HTMLElement | null>(null);
  const [pngNote, setPngNote] = useState<string | null>(null);
  const api = useRef<GanttApi>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    ganttApi.describe(ROW_LIST, ctrl.signal)
      .then(setInfo)
      .catch((e: unknown) => { if (!ctrl.signal.aborted) setError(e instanceof ApiError ? e.message : T.failed); });
    return () => ctrl.abort();
  }, []);

  // İlişkili (pegging) odağı: seçili kaydın bağlı kayıtları sunucudan
  const pegging = focus === "pegging" && selected !== null && Boolean(info?.sources.find((s) => s.list === selected.axis.source)?.pegging);
  useEffect(() => {
    if (!pegging || !selected) { setRelated([]); return undefined; }
    const ctrl = new AbortController();
    ganttApi.related(ROW_LIST, { scenario_id: scenario?.id, source: selected.axis.source, id: selected.box.id }, ctrl.signal)
      .then((r) => setRelated(r.related))
      .catch(() => { if (!ctrl.signal.aborted) setRelated([]); });
    return () => ctrl.abort();
  }, [pegging, selected?.key, scenario?.id]);  // eslint-disable-line react-hooks/exhaustive-deps

  // Tek tık seçer; alt bölme açıksa içerik seçilen kutuya geçer (sekme kutuda varsa korunur)
  const select = useCallback((pick: GanttPicked) => {
    setSelected(pick);
    setDetail((d) => ({ ...d, tab: tabsOf(pick).some((t) => t.value === d.tab) ? d.tab : "box" }));
  }, []);
  const showDetail = useCallback((pick: GanttPicked) => {
    select(pick);
    setDetail((d) => ({ ...d, open: true }));
  }, [select]);
  const closeDetail = useCallback(() => setDetail((d) => ({ ...d, open: false })), []);
  const leave = useCallback(() => { setSelected(null); setDetail({ open: false, tab: "box" }); setMenu(null); setPngNote(null); }, []);
  const stepZoom = (dir: 1 | -1) => setZoom((z) => (dir > 0 ? ZOOM_STEPS.find((s) => s > z + 0.001) ?? GANTT_ZOOM_MAX
    : [...ZOOM_STEPS].reverse().find((s) => s < z - 0.001) ?? Math.max(GANTT_ZOOM_MIN, Math.min(z, ZOOM_STEPS[0]))));

  const head = <header className="sc-page-head"><h1>{T.title}</h1></header>;
  if (error || !info) return <section className="sc-page--fill">{head}{error ? <Alert tone="error">{error}</Alert> : <p className="sc-muted">{T.loading}</p>}</section>;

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
  const open = detail.open && selected !== null;
  /** PNG: ekranda görünen bölge (2 kat) ya da bütün Gantt (süzgeçten geçen bütün satırlar ve dönemler; 1,5 kat; üst sınırla). İz yazılmazsa inmez. */
  const download = async (all: boolean) => {
    const shot = api.current?.snapshot({ all });
    if (!shot || saving) return;
    setSaving(true);
    setPngNote(null);
    try {
      const { ganttPng } = await import("../ui/gantt/ganttImage");
      const out = await ganttPng(shot, [T.title, T.rowLabels[ROW_LIST], scenario?.name].filter(Boolean).join(" · "), all ? 1.5 : 2);
      const { file_name } = await ganttApi.exportLog(ROW_LIST);
      saveBlob(out.blob, file_name);
      if (all && out.shown < out.total) setPngNote(T.pngLimit(out.total, out.shown));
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

  const pick = open ? selected : null;
  const table = pick ? DETAIL_TABLES[pick.axis.source] : undefined;
  // Başlık ekranda yazmaz (standart alt tablo, K-173); ekran okuyucu adı ve büyütme şeridi için
  const title = pick ? [pick.row.cells[0]?.title, pick.period?.label].filter(Boolean).join(" · ") : "";
  return (
    <section className="sc-page--fill">
      {head}
      {pngNote && <Alert tone="info" onClose={() => setPngNote(null)}>{pngNote}</Alert>}
      <MasterDetail<Tab> id="gantt" onClose={closeDetail} hideTitle
        master={
          <DataTable list={ROW_LIST} viewScope="gantt"
                     gantt={{
                       standard: info.standard, periods: loaded?.periods ?? [], actions, buttons,
                       render: (ctx) => (
                         <GanttMode onLeave={leave}>
                           <GanttView rowList={ROW_LIST} rowLabels={ctx.gantt.row.columns.map((c) => ctx.columns.find((x) => x.field === c.field)?.label ?? c.field)}
                                      config={ctx.gantt} sources={info.sources}
                                      filters={ctx.filters} sort={ctx.sort} scenarioId={scenario?.id} zoom={zoom} onZoom={setZoom} fontSize={fontSize} api={api}
                                      picked={selected?.key ?? null} onPick={select} onMenu={(p, anchor) => { select(p); setMenu({ pick: p, anchor }); }}
                                      legend={legend} onLoaded={setLoaded} focus={focus && ctx.gantt.focus.includes(focus) ? focus : null} selected={selected}
                                      related={related}
                                      onColumnWidth={(i, width) => ctx.setGantt({ ...ctx.gantt, row: { columns: ctx.gantt.row.columns.map((c, k) => (k === i ? { ...c, width } : c)) } })} />
                           {ctx.panel && (
                             <GanttPanel gantt={ctx.gantt} rowList={ROW_LIST} rowColumns={ctx.columns} sources={info.sources} onChange={ctx.setGantt}
                                         onClose={ctx.closePanel} onRowRelated={ctx.addRelated} />
                           )}
                         </GanttMode>
                       ),
                     }} />
        }
        detail={pick ? {
          title, tabsLabel: T.detail.tabs, tabs: tabsOf(pick), tab: detail.tab, onTab: (tab) => setDetail((d) => ({ ...d, tab })),
          renderBody: ({ tabs: strip, controls }) => (detail.tab === "loads" && table
            ? <DataTable key={`${pick.key}:loads`} list={table.list} baseFilters={table.filters(pick)} compact cellMenu={NO_ITEMS} toolbarLead={strip} toolbarEnd={controls} />
            : <BoxSummary key={`${pick.key}:box`} picked={pick} strip={strip} controls={controls} />),
        } : null} />
      {pngMenu && (
        <RowPopMenu label={T.png} anchor={pngMenu} onClose={() => setPngMenu(null)}>
          <MenuActions items={[{ label: T.pngVisible, onClick: () => void download(false) }, { label: T.pngAll, onClick: () => void download(true) }]}
                       onDone={() => setPngMenu(null)} end={false} />
        </RowPopMenu>
      )}
      {menu && (
        <RowPopMenu label={T.boxMenu} anchor={menu.anchor} onClose={() => setMenu(null)}>
          <MenuActions items={[{ label: T.detailShow, onClick: () => showDetail(menu.pick) }]} onDone={() => setMenu(null)} end={false} />
        </RowPopMenu>
      )}
    </section>
  );
}
