// Talep karşılama (ekran 33; K-216, docs/12 "Talep karşılama"): seçili senaryonun en son biten planında siparişlerin ve tahminlerin karşılanması;
// ekran yalnız okur. Sekmeler (standart sekme şeridi): Karşılama haritası (talep özeti satırında Gantt; kutuda Zamanında / Geciken / Talep; hazır
// görünüm Karşılama) · Sipariş · Tahmin (Talep karşılama satırları) · Müşteri · Proje (toplamlar). Her sekmenin görünümleri kendi kapsamındadır.
// Detay alttaki panelde, her zaman sekmeli; açılış ve yenileme Kaynak doluluk'taki gibi (K-213 madde 12): sağ tık › "Detayı göster", açıkken tek tık
// içeriği değiştirir; haritada Ctrl + tık dönem ekler ya da çıkarır, satır başlığı malzemenin bütün dönemleri. Haritadan, Sipariş ve Tahmin'den
// Karşılama detayı (haritada karşılama dönemi seçilen dönemlerden olanlar) · Pegging (kök talebe süzülü); Müşteri ve Proje'den Siparişler · Tahminler.
// Talep satırlarında ve Karşılama detayında "Pegging zincirini göster" (talebin zinciri, tam pencere; karşılaması olmayan talepte yok).
import { type ReactNode, useCallback, useEffect, useMemo, useState } from "react";

import { tr } from "../i18n/tr";
import { useShell } from "../shell/ShellContext";
import { DataTable } from "../table/DataTable";
import { useRowMenu } from "../table/rowMenu";
import { listApi, type ListFilter, type Row } from "../table/types";
import { type DetailTab, MasterDetail, OverflowTabs } from "../ui";
import { ganttApi } from "../ui/gantt/GanttView";
import { type GanttSelection, GanttWorkspace } from "../ui/gantt/GanttWorkspace";
import { AddedTab } from "../tabs/AddedTab";
import type { DetailMaster } from "../tabs/screenTabs";
import { TabsMenuContext } from "../tabs/TabsMenu";
import { contentKey, useScreenTabs } from "../tabs/useScreenTabs";
import { type ChainStart, PeggingChain, usePeggingMenu } from "./PeggingChain";

const T = tr.demandFulfillment;
const ROW_LIST = "plan-demand-material";
const DEMAND_LIST = "plan-planned-demand";
const FULFILLMENT_LIST = "plan-demand-fulfillment";
const NO_ITEMS = () => [];
const MAX_DEMAND_ROWS = 5000;   // haritadan Pegging'in kök talepleri için okunan en çok karşılama satırı
export const ORDER_TYPES = ["Kesin sipariş", "Teklif", "Beklemedeki sipariş"];
const FORECAST = "Tahmin";
type Tab = "map" | "orders" | "forecasts" | "customers" | "projects";
type DetailKind = "fulfillment" | "pegging" | "orders" | "forecasts";
/** Ürün sekmeleri (anahtarlar `app/shared/screen-tabs.json` "33" ile aynı; K-223). */
export const TABS: { value: Tab; label: string }[] = (["map", "orders", "forecasts", "customers", "projects"] as const).map((t) => ({ value: t, label: T.tabs[t] }));
export const DEMAND_TABS: DetailTab<DetailKind>[] = [{ value: "fulfillment", label: T.detail.fulfillment, count: 1 }, { value: "pegging", label: T.detail.pegging, count: 1 }];
export const OWNER_TABS: DetailTab<DetailKind>[] = [{ value: "orders", label: T.detail.orders, count: 1 }, { value: "forecasts", label: T.detail.forecasts, count: 1 }];
const ORDERS: ListFilter = { field: "DemandType", op: "in", values: ORDER_TYPES };
const FORECASTS: ListFilter = { field: "DemandType", op: "in", values: [FORECAST] };

interface PeriodPick { label: string; start: string }
/** Detayın konusu: malzeme ve seçilen dönemler (haritadan; null: malzemenin tamamı), talep satırı ya da müşteri · proje. */
type Picked =
  | { kind: "material"; id: number; title: string; periods: PeriodPick[] | null }
  | { kind: "demand"; id: number; title: string }
  | { kind: "customer" | "project"; id: number; title: string };

/** Talep özetinin malzemeleri: Gantt'ın satır kimliği malzeme kimliğidir. */
function useMaterials() {
  const { scenario } = useShell();
  const [rows, setRows] = useState<Row[]>([]);
  useEffect(() => {
    const ctrl = new AbortController();
    ganttApi.rows(ROW_LIST, { scenario_id: scenario?.id, fields: ["MaterialCode", "MaterialName"], sort: [], filters: [] }, ctrl.signal)
      .then((r) => setRows(r.rows)).catch(() => undefined);
    return () => ctrl.abort();
  }, [scenario?.id]);
  return useMemo(() => new Map(rows.map((r) => [Number(r.Id), r])), [rows]);
}

/** Haritada seçilen malzemenin Karşılama detayındaki satırlarının talepleri (Pegging'in kök talep filtresi). undefined: okunuyor. */
function useDemandIds(pick: Picked | null, filters: ListFilter[]): number[] | undefined {
  const key = pick?.kind === "material" ? JSON.stringify(filters) : "";
  const [read, setRead] = useState<{ key: string; ids: number[] } | null>(null);
  useEffect(() => {
    if (!key) return undefined;
    const ctrl = new AbortController();
    // sorgu parça parça (parça büyüklüğü ListChunkSize, kolon cevabından); okunamazsa Pegging boş açılır, beklemede kalmaz
    (async () => {
      const api = listApi(FULFILLMENT_LIST);
      const chunk = (await api.columns(ctrl.signal)).chunk_size || 100;
      const ids = new Set<number>();
      for (let offset = 0; offset < MAX_DEMAND_ROWS; offset += chunk) {
        const r = await api.query({ fields: ["PlannedDemandId"], sort: [], offset, limit: chunk, filters }, ctrl.signal);
        r.rows.forEach((row) => ids.add(Number(row.PlannedDemandId)));
        if (r.rows.length < chunk) break;
      }
      setRead({ key, ids: [...ids] });
    })().catch(() => { if (!ctrl.signal.aborted) setRead({ key, ids: [] }); });
    return () => ctrl.abort();
  }, [key]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!pick) return [];
  if (pick.kind === "demand") return [pick.id];
  if (pick.kind !== "material") return [];
  return read && read.key === key ? read.ids : undefined;
}

const demandTitle = (r: Row) => (r.OrderNo ? `${String(r.OrderNo)} / ${String(r.LineNo ?? "")}` : `${T.forecast} · ${String(r.MaterialCode ?? "")}`);
const pickTitle = (p: Picked) => (p.kind !== "material" ? p.title
  : [p.title, ...(!p.periods?.length ? [] : p.periods.length === 1 ? [p.periods[0].label] : [T.periodsPicked(p.periods.length)])].join(" · "));

export function DemandFulfillment() {
  const [tab, setTab] = useState<string>("map");
  const [pick, setPick] = useState<Picked | null>(null);
  const [detailTab, setDetailTab] = useState<string>("fulfillment");
  const screenTabs = useScreenTabs("33", TABS);   // sekme yönetimi (K-223)
  const currentTab = screenTabs.current(tab);
  const extra = screenTabs.added(currentTab);
  const [chain, setChain] = useState<ChainStart | null>(null);
  const materials = useMaterials();

  const ofMaterial = useCallback((id: number, periods: PeriodPick[] | null): Picked | null => {
    const m = materials.get(id);
    return m ? { kind: "material", id, title: `${String(m.MaterialCode ?? "")} · ${String(m.MaterialName ?? "")}`, periods } : null;
  }, [materials]);
  const open = (p: Picked | null) => { if (p) setPick(p); };
  const fromGantt = (s: GanttSelection) => {
    const periods = s.boxes.flatMap((b) => (b.period ? [{ label: b.period.label, start: b.period.start }] : []))
      .sort((a, b) => a.start.localeCompare(b.start));
    return ofMaterial(s.row.id, s.whole || !periods.length ? null : periods);
  };
  const fromDemand = (r: Row): Picked => ({ kind: "demand", id: Number(r.Id), title: demandTitle(r) });
  const fromOwner = (kind: "customer" | "project") => (r: Row): Picked => {
    const code = kind === "customer" ? r.CustomerCode : r.ProjectCode;
    const name = kind === "customer" ? r.CustomerName : r.ProjectName;
    return { kind, id: Number(r.Id), title: `${String(code ?? "")} · ${String(name ?? "")}` };
  };
  const chainOf = (r: Row) => (Number(r.FulfilledQuantity ?? 0) > 0 ? [{ label: T.chainShow, onClick: () => setChain({ kind: "demand", id: Number(r.Id) }) }] : []);
  const demandMenu = useRowMenu((r) => T.rowActions(demandTitle(r)), (r) => [{ label: T.detailShow, onClick: () => open(fromDemand(r)) }, ...chainOf(r)]);
  const customerMenu = useRowMenu((r) => T.rowActions(String(r.CustomerCode ?? "")), (r) => [{ label: T.detailShow, onClick: () => open(fromOwner("customer")(r)) }]);
  const projectMenu = useRowMenu((r) => T.rowActions(String(r.ProjectCode ?? "")), (r) => [{ label: T.detailShow, onClick: () => open(fromOwner("project")(r)) }]);
  const linesMenu = useRowMenu((r) => T.rowActions(demandTitle(r)), chainOf);
  const fulfillmentMenu = useRowMenu((r) => T.rowActions(demandTitle(r)),
                                     (r) => [{ label: T.chainShow, onClick: () => setChain({ kind: "demand", id: Number(r.PlannedDemandId) }) }]);
  const peggingMenu = usePeggingMenu(setChain);

  const lead = <OverflowTabs<string> label={T.sections} value={currentTab} options={screenTabs.options} onChange={setTab} />;
  const table = (key: Tab, list: string, scope: string, menu: ReturnType<typeof useRowMenu>, toPick: (r: Row) => Picked, base?: ListFilter[]) => (
    <>
      <DataTable key={key} list={list} viewScope={scope} toolbarLead={lead} baseFilters={base} rowMenu={menu.rowMenu}
                 selectedRowId={pick && pick.kind !== "material" ? pick.id : null} rowProps={(r) => (pick ? { onClick: () => open(toPick(r)) } : {})} />
      {menu.element}
    </>
  );
  const master = extra ? <AddedTab key={extra.key} tab={extra} lead={lead} /> : currentTab === "map"
    ? <GanttWorkspace rowList={ROW_LIST} viewScope="karsilama-haritasi" imageTitle={`${T.title} · ${T.tabs.map}`} toolbarLead={lead}
                      onDetail={(p) => open(fromGantt(p))} onPick={(p) => { if (pick) open(fromGantt(p)); }} />
    : currentTab === "orders" ? table("orders", DEMAND_LIST, "talep-siparis", demandMenu, fromDemand, [ORDERS])
      : currentTab === "forecasts" ? table("forecasts", DEMAND_LIST, "talep-tahmin", demandMenu, fromDemand, [FORECASTS])
        : currentTab === "customers" ? table("customers", "plan-demand-customer", "talep-musteri", customerMenu, fromOwner("customer"))
          : table("projects", "plan-demand-project", "talep-proje", projectMenu, fromOwner("project"));

  // Karşılama detayı: haritada malzeme ve seçilen dönemler (karşılama dönemi), talepte talebin kendisi
  const fulfillmentFilters: ListFilter[] = !pick ? []
    : pick.kind === "material"
      ? [{ field: "MaterialId", op: "eq", value: pick.id }, ...(pick.periods ? [{ field: "PeriodKey", op: "in" as const, values: pick.periods.map((p) => p.start) }] : [])]
      : pick.kind === "demand" ? [{ field: "PlannedDemandId", op: "eq", value: pick.id }] : [];
  const demandIds = useDemandIds(pick, fulfillmentFilters);
  // detayın üst kaydı (eklenen detay sekmesinin yolu buradan; K-223): malzeme, talep satırı, müşteri ya da proje
  const detailMaster: DetailMaster | null = !pick ? null
    : pick.kind === "material" ? { table: "core.Material", list: "materials", ids: [pick.id] }
      : pick.kind === "demand" ? { table: "planning.PlannedDemand", list: DEMAND_LIST, ids: [pick.id] }
        : pick.kind === "customer" ? { table: "core.Customer", list: "master-customer", ids: [pick.id] }
          : { table: "core.Project", list: "transaction-project", ids: [pick.id] };
  const tabs = screenTabs.detailTabs(pick && (pick.kind === "customer" || pick.kind === "project") ? OWNER_TABS : DEMAND_TABS, detailMaster);
  const current = tabs.some((t) => t.value === detailTab) ? detailTab : tabs[0]?.value ?? "fulfillment";

  const renderBody = ({ tabs: strip, controls }: { tabs: ReactNode; controls: ReactNode }) => {
    if (!pick) return null;
    const added = screenTabs.added(current);
    if (added) return <AddedTab key={contentKey(added, detailMaster)} tab={added} lead={strip} end={controls} compact master={detailMaster} />;
    const at = `${current}:${pick.kind}:${pick.id}`;
    const scope = pick.kind === "material" ? `${at}:${pick.periods?.map((p) => p.start).join(",") ?? "*"}` : at;
    switch (current as DetailKind) {
      case "fulfillment":
        return (
          <>
            <DataTable key={scope} list={FULFILLMENT_LIST} viewScope="karsilama-detayi" baseFilters={fulfillmentFilters} compact cellMenu={NO_ITEMS}
                       toolbarLead={strip} toolbarEnd={controls} rowMenu={fulfillmentMenu.rowMenu} />
            {fulfillmentMenu.element}
          </>
        );
      case "pegging":
        if (demandIds === undefined) return null;
        return (
          <>
            <DataTable key={`${scope}:${demandIds.join(",")}`} list="plan-pegging" viewScope="talep-pegging" compact cellMenu={NO_ITEMS} rowMenu={peggingMenu.rowMenu}
                       baseFilters={[{ field: "PlannedDemandId", op: "in", values: demandIds.length ? demandIds.map(String) : ["0"] }]} toolbarLead={strip} toolbarEnd={controls} />
            {peggingMenu.element}
          </>
        );
      case "orders":
      case "forecasts": {
        const owner: ListFilter = { field: pick.kind === "customer" ? "CustomerId" : "ProjectId", op: "eq", value: pick.id };
        return (
          <>
            <DataTable key={at} list={DEMAND_LIST} viewScope={current === "orders" ? "talep-siparis" : "talep-tahmin"} compact cellMenu={NO_ITEMS}
                       baseFilters={[owner, current === "orders" ? ORDERS : FORECASTS]} toolbarLead={strip} toolbarEnd={controls} rowMenu={linesMenu.rowMenu} />
            {linesMenu.element}
          </>
        );
      }
    }
  };

  return (
    <section className="sc-page--fill">
      <header className="sc-page-head"><h1>{T.title}</h1></header>
      <MasterDetail<string> id="talep-karsilama" onClose={() => setPick(null)} hideTitle
        master={<TabsMenuContext.Provider value={screenTabs.menu}>{master}</TabsMenuContext.Provider>}
        detail={pick && extra?.type !== "Pano" ? { title: pickTitle(pick), tabsLabel: T.detail.tabs, tabs, tab: current, onTab: setDetailTab, renderBody,
                         menu: screenTabs.detailMenu(detailMaster) } : null} />
      {screenTabs.panel}
      {chain && <PeggingChain key={`${chain.kind}:${chain.id}`} start={chain} onClose={() => setChain(null)} />}
    </section>
  );
}
