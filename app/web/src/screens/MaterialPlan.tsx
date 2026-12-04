// Malzeme planı (ekran 15; K-214, docs/12 "Malzeme planı"): seçili senaryonun en son biten planı (K-177); ekran yalnız okur.
// Sekmeler (standart sekme şeridi): Stok haritası (Özet satırında Gantt; kutuda Dönem sonu stok; hazır görünüm Stok) · Malzeme durumu (malzeme × dönem
// pivotu; Standart · Detaylı · Eksikler) · Özet (malzeme başına tablo). Her sekmenin görünümleri kendi kapsamındadır; bileşen geçişi standarttaki gibi.
// Detay alttaki panelde, her zaman sekmeli; açılış ve yenileme Kaynak doluluk'taki gibi (K-213 madde 12): Stok haritasında kutunun ve satır başlığının,
// pivotta satır başlığının ve hücrenin, Özet'te satırın sağ tık menüsündeki "Detayı göster"; açıkken tek tık içeriği değiştirir; Ctrl + tık dönem ekler
// ya da çıkarır; satır başlığı malzemenin bütün dönemleri. Detay sekmeleri: Grafik (hazır görünüm Stok) · Dönem özeti (pivot) · Hareketler · Tedarik
// planı (seçilen dönemler `PeriodKey` ile) · Pegging (Tek seviye · Ağaç; malzemenin kendi tarafındaki dönemle, `SideKeys`). Aynı malzemede dönem
// değişince Grafik ve Dönem özeti yeniden okunmaz; detayda seçilen görünüm içerik değişince korunur (K-214 madde 14 f). Hareketler (Transfer hariç),
// Tedarik planı ve Pegging satırlarının sağ tık menüsündeki "Pegging zincirini göster" zinciri tam pencerede açar (K-214 madde 14 e).
import { type ReactNode, useCallback, useEffect, useMemo, useState } from "react";

import { tr } from "../i18n/tr";
import { useShell } from "../shell/ShellContext";
import { DataTable } from "../table/DataTable";
import { pivotPeriods, type PivotTarget } from "../table/PivotGrid";
import { useRowMenu } from "../table/rowMenu";
import { listApi, type ListFilter, type Row } from "../table/types";
import { type DetailTab, MasterDetail, OverflowTabs } from "../ui";
import { MenuActions, RowPopMenu } from "../ui/PopMenu";
import { ganttApi } from "../ui/gantt/GanttView";
import { type GanttSelection, GanttWorkspace } from "../ui/gantt/GanttWorkspace";
import { AddedTab } from "../tabs/AddedTab";
import { TabsMenuContext } from "../tabs/TabsMenu";
import { contentKey, useScreenTabs } from "../tabs/useScreenTabs";
import { type ChainStart, PeggingChain, usePeggingMenu } from "./PeggingChain";

const T = tr.materialPlan;
const ROW_LIST = "plan-material-summary";
const PERIOD_LIST = "plan-material-period";
const NO_ITEMS = () => [];
type Tab = "stock" | "status" | "summary";
type DetailKind = "chart" | "periods" | "movements" | "supply" | "pegging";
/** Ürün sekmeleri (anahtarlar `app/shared/screen-tabs.json` "15" ile aynı; K-223). */
export const TABS: { value: Tab; label: string }[] = [
  { value: "stock", label: T.tabs.stock }, { value: "status", label: T.tabs.status }, { value: "summary", label: T.tabs.summary }];
export const DETAIL_TABS: DetailTab<DetailKind>[] = [
  { value: "chart", label: T.detail.chart, count: 1 }, { value: "periods", label: T.detail.periods, count: 1 },
  { value: "movements", label: T.detail.movements, count: 1 }, { value: "supply", label: T.detail.supply, count: 1 },
  { value: "pegging", label: T.detail.pegging, count: 1 }];

interface PeriodPick { label: string; start?: string }
/** Detayın konusu: malzeme ve seçilen dönemler (null: malzemenin tamamı, filtresiz). */
interface Picked { id: number; code: string; name: string; periods: PeriodPick[] | null }

/** Planın malzemeleri (Özet listesinin satırları): pivotun satır anahtarı koddur, detay kimlikle süzer. */
function useMaterials() {
  const { scenario } = useShell();
  const [rows, setRows] = useState<Row[]>([]);
  useEffect(() => {
    const ctrl = new AbortController();
    ganttApi.rows(ROW_LIST, { scenario_id: scenario?.id, fields: ["MaterialCode", "MaterialName"], sort: [], filters: [] }, ctrl.signal)
      .then((r) => setRows(r.rows)).catch(() => undefined);
    return () => ctrl.abort();
  }, [scenario?.id]);
  return useMemo(() => ({
    byId: new Map(rows.map((r) => [Number(r.Id), r])),
    byCode: new Map(rows.map((r) => [String(r.MaterialCode), r])),
  }), [rows]);
}

/** Seçilen dönemlerin başlangıçları: pivottan yalnız Period değeri gelir, başlangıç malzemenin dönem satırlarından okunur. null: filtre yok; undefined: okunuyor. */
function usePeriodStarts(pick: Picked | null): string[] | null | undefined {
  const missing = pick?.periods?.filter((p) => !p.start).map((p) => p.label) ?? [];
  const [read, setRead] = useState<{ key: string; starts: Map<string, string> } | null>(null);
  const key = pick && missing.length ? `${pick.id}|${missing.join("|")}` : "";
  useEffect(() => {
    if (!key || !pick) return undefined;
    const ctrl = new AbortController();
    listApi(PERIOD_LIST).query({ fields: ["Period", "PeriodStart"], sort: [], offset: 0, limit: missing.length,
                                 filters: [{ field: "MaterialId", op: "eq", value: pick.id }, { field: "Period", op: "in", values: missing }] }, ctrl.signal)
      .then((r) => setRead({ key, starts: new Map(r.rows.map((row) => [String(row.Period), String(row.PeriodStart)])) }))
      .catch(() => undefined);
    return () => ctrl.abort();
  }, [key]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!pick || !pick.periods) return null;
  if (missing.length && (!read || read.key !== key)) return undefined;
  return pick.periods.map((p) => p.start ?? read?.starts.get(p.label)).filter((s): s is string => Boolean(s));
}

const titleOf = (p: Picked) => [`${p.code} · ${p.name}`, ...(!p.periods?.length ? [] : p.periods.length === 1 ? [p.periods[0].label] : [T.periodsPicked(p.periods.length)])].join(" · ");

export function MaterialPlan() {
  const [tab, setTab] = useState<string>("stock");
  const [pick, setPick] = useState<Picked | null>(null);
  const [detailTab, setDetailTab] = useState<string>("chart");
  const tabs = useScreenTabs("15", TABS);   // sekme yönetimi (K-223)
  const current = tabs.current(tab);
  const extra = tabs.added(current);
  const [chain, setChain] = useState<ChainStart | null>(null);
  const [menu, setMenu] = useState<{ target: Picked; anchor: HTMLElement } | null>(null);
  const materials = useMaterials();
  const starts = usePeriodStarts(pick);

  const ofMaterial = useCallback((id: number, periods: PeriodPick[] | null = null): Picked | null => {
    const m = materials.byId.get(id);
    return m ? { id, code: String(m.MaterialCode ?? ""), name: String(m.MaterialName ?? ""), periods } : null;
  }, [materials]);
  const open = (p: Picked | null) => { if (p) setPick(p); };
  const fromGantt = (s: GanttSelection) => {
    const periods = s.boxes.flatMap((b) => (b.period ? [{ label: b.period.label, start: b.period.start }] : []))
      .sort((a, b) => (a.start ?? "").localeCompare(b.start ?? ""));
    return ofMaterial(s.row.id, s.whole || !periods.length ? null : periods);
  };
  const fromPivot = (t: PivotTarget) => {
    const m = materials.byCode.get(String(t.row.MaterialCode ?? ""));
    return m ? ofMaterial(Number(m.Id), pivotPeriods(t)) : null;
  };
  const fromRow = (r: Row) => ofMaterial(Number(r.MaterialId ?? r.Id));
  const summaryMenu = useRowMenu((r) => T.rowActions(String(r.MaterialCode ?? "")), (r) => [{ label: T.detailShow, onClick: () => open(fromRow(r)) }]);
  const showChain = (start: ChainStart) => setChain(start);
  const movementMenu = useRowMenu((r) => T.rowActions(String(r.DocumentNo ?? r.MovementType ?? "")),
                                  (r) => (r.MainMovement === "Transfer" ? [] : [{ label: T.chainShow, onClick: () => showChain({ kind: "transaction", id: Number(r.Id) }) }]));
  const supplyMenu = useRowMenu((r) => T.rowActions(String(r.SupplyNo ?? "")), (r) => [{ label: T.chainShow, onClick: () => showChain({ kind: "supply", id: Number(r.Id) }) }]);
  const peggingMenu = usePeggingMenu(showChain);

  const lead = <OverflowTabs<string> label={T.sections} value={current} options={tabs.options} onChange={setTab} />;
  const master = extra ? <AddedTab key={extra.key} tab={extra} lead={lead} /> : current === "stock"
    ? <GanttWorkspace rowList={ROW_LIST} viewScope="stok-haritasi" imageTitle={`${T.title} · ${T.tabs.stock}`} toolbarLead={lead}
                      onDetail={(p) => open(fromGantt(p))} onPick={(p) => { if (pick) open(fromGantt(p)); }} />
    : current === "status"
      ? <DataTable key="status" list={PERIOD_LIST} viewScope="malzeme-durumu" toolbarLead={lead}
                   pivotMenu={(t, anchor) => { const p = fromPivot(t); if (p) setMenu({ target: p, anchor }); }}
                   pivotSelect={(t) => { if (pick) open(fromPivot(t)); }} />
      : (
        <>
          <DataTable key="summary" list={ROW_LIST} viewScope="malzeme-ozet" toolbarLead={lead} rowMenu={summaryMenu.rowMenu}
                     selectedRowId={pick?.id ?? null} rowProps={(r) => (pick ? { onClick: () => open(fromRow(r)) } : {})} />
          {summaryMenu.element}
        </>
      );

  const material: ListFilter[] = pick ? [{ field: "MaterialId", op: "eq", value: pick.id }] : [];
  const periodKeys: ListFilter[] = starts ? [{ field: "PeriodKey", op: "in", values: starts }] : [];
  // Pegging: malzemenin kendi tarafındaki dönem (tedarik tarafında tedarik dönemi, ihtiyaç tarafında ihtiyaç dönemi; K-214 madde 8)
  const sides: ListFilter[] = pick ? [{ field: "SideKeys", op: "contains", values: starts ? starts.map((s) => `|${pick.id}@${s}|`) : [`|${pick.id}@`] }] : [];
  const detailMaster = pick ? { table: "core.Material", list: "materials", ids: [pick.id] } : null;
  const detailTabs = tabs.detailTabs(DETAIL_TABS, detailMaster);
  const detailCurrent = detailTabs.some((t) => t.value === detailTab) ? detailTab : detailTabs[0]?.value ?? "chart";
  const renderBody = ({ tabs: strip, controls }: { tabs: ReactNode; controls: ReactNode }) => {
    if (!pick) return null;
    const added = tabs.added(detailCurrent);
    if (added) return <AddedTab key={contentKey(added, detailMaster)} tab={added} lead={strip} end={controls} compact master={detailMaster} />;
    const detailTab = detailCurrent as DetailKind;
    // yalnız içeriği değişen sekme yenilenir: Grafik ve Dönem özeti malzemeyle, öteki sekmeler seçilen dönemlerle anahtarlanır (K-213 madde 12)
    const at = `${detailTab}:${pick.id}`;
    const byPeriods = `${at}:${starts?.join(",") ?? "*"}`;
    switch (detailTab) {
      case "chart":
        return <DataTable key={at} list={PERIOD_LIST} viewScope="malzeme-grafik" baseFilters={material} compact cellMenu={NO_ITEMS} toolbarLead={strip} toolbarEnd={controls} />;
      case "periods":
        return <DataTable key={at} list={PERIOD_LIST} viewScope="malzeme-donem" baseFilters={material} compact cellMenu={NO_ITEMS} toolbarLead={strip} toolbarEnd={controls} />;
      case "movements":
        if (starts === undefined) return null;
        return (
          <>
            <DataTable key={byPeriods} list="plan-material-transaction" baseFilters={[...material, ...periodKeys]} compact cellMenu={NO_ITEMS}
                       toolbarLead={strip} toolbarEnd={controls} rowMenu={movementMenu.rowMenu} />
            {movementMenu.element}
          </>
        );
      case "supply":
        if (starts === undefined) return null;
        return (
          <>
            <DataTable key={byPeriods} list="plan-planned-supply" baseFilters={[...material, ...periodKeys]} compact cellMenu={NO_ITEMS}
                       toolbarLead={strip} toolbarEnd={controls} rowMenu={supplyMenu.rowMenu} />
            {supplyMenu.element}
          </>
        );
      case "pegging":
        if (starts === undefined) return null;
        return (
          <>
            <DataTable key={byPeriods} list="plan-pegging" viewScope="malzeme-pegging" baseFilters={sides} compact cellMenu={NO_ITEMS}
                       toolbarLead={strip} toolbarEnd={controls} rowMenu={peggingMenu.rowMenu} />
            {peggingMenu.element}
          </>
        );
    }
  };

  return (
    <section className="sc-page--fill">
      <header className="sc-page-head"><h1>{T.title}</h1></header>
      <MasterDetail<string> id="malzeme-plani" onClose={() => setPick(null)} hideTitle
        master={<TabsMenuContext.Provider value={tabs.menu}>{master}</TabsMenuContext.Provider>}
        detail={pick && extra?.type !== "Pano" ? {
          title: titleOf(pick), tabsLabel: T.detail.tabs, tabs: detailTabs, tab: detailCurrent,
          onTab: setDetailTab, renderBody, menu: tabs.detailMenu(detailMaster),
        } : null} />
      {tabs.panel}
      {menu && (
        <RowPopMenu label={T.rowActions(menu.target.code)} anchor={menu.anchor} onClose={() => setMenu(null)}>
          <MenuActions items={[{ label: T.detailShow, onClick: () => open(menu.target) }]} onDone={() => setMenu(null)} end={false} />
        </RowPopMenu>
      )}
      {chain && <PeggingChain key={`${chain.kind}:${chain.id}`} start={chain} onClose={() => setChain(null)} />}
    </section>
  );
}
