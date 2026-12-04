// Kaynak doluluk (ekran 10; K-213, docs/12 "Kaynak doluluk"): yalnız kaynak grubu düzeyi; seçili senaryonun en son biten planı (K-177).
// Sekmeler tablonun şeridinin solunda (standart sekme şeridi): Isı haritası (Kaynak grubu satırında Gantt; hazır görünümler Doluluk · Ek mesaili
// doluluk) · Kapasite doluluk (plan dönem listesinin pivotu; Standart · Detaylı · Darboğazlar) · Özet (grup başına tablo). Her sekmenin görünümleri
// kendi kapsamındadır; bileşen geçişi (Tablo · Pivot · Gantt) standarttaki gibi açıktır.
// Detay alttaki panelde, her zaman sekmeli (K-213 genel kural): Isı haritasında kutunun ve satır başlığının, pivotta satır başlığının ve hücrenin,
// Özet'te satırın sağ tık menüsündeki "Detayı göster" ile açılır; detay açıkken tek tık (Isı haritası ve Özet) içeriği seçilene geçirir; ✕ ve Esc
// kapatır. Isı haritasında çoklu seçim (K-213 madde 12): Ctrl + tık dönemi ekler ya da çıkarır, satır başlığı grubun bütün dönemlerini seçer.
// Detay sekmeleri: Grafik (hazır görünüm "Saat") · Dönem özeti (pivot) · Planlı işler (kapasite yükleri; seçilen dönemlerin hepsi, `PeriodKey`
// filtresiyle; grup seçiliyse filtresiz) · Duruşlar · Çalışma düzeni (Kapasite yönetiminin giriş tabloları; değişince ekranın tabloları yeniden
// okunur: kapasite ve bağlı alanlar hemen yeniden hesaplanır, yük yeniden hesapta). Seçilen dönem vurgulanmaz. Detay yalnız içeriği değişen sekmeyi
// yeniler (genel kural): aynı grupta seçim değişince yalnız Planlı işler yeniden okunur; başka gruba geçince bütün sekmeler yeni grupla yüklenir.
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
import { EntryTable } from "./CapacityEntries";
import { AddedTab } from "../tabs/AddedTab";
import { TabsMenuContext } from "../tabs/TabsMenu";
import { contentKey, useScreenTabs } from "../tabs/useScreenTabs";
import { ENTRIES } from "./capacityModel";

const T = tr.utilization;
const ROW_LIST = "master-resource-group";
const PERIOD_LIST = "plan-resource-group-period";
const NO_ITEMS = () => [];
type Tab = "heat" | "capacity" | "summary";
type DetailKind = "chart" | "periods" | "loads" | "downtime" | "patterns";
/** Ürün sekmeleri (anahtarlar `app/shared/screen-tabs.json` "10" ile aynı; K-223). */
export const TABS: { value: Tab; label: string }[] = [
  { value: "heat", label: T.tabs.heat }, { value: "capacity", label: T.tabs.capacity }, { value: "summary", label: T.tabs.summary }];
export const DETAIL_TABS: DetailTab<DetailKind>[] = [
  { value: "chart", label: T.detail.chart, count: 1 }, { value: "periods", label: T.detail.periods, count: 1 }, { value: "loads", label: T.detail.loads, count: 1 },
  { value: "downtime", label: T.detail.downtime, count: 1 }, { value: "patterns", label: T.detail.patterns, count: 1 }];

/** Seçilen dönem: Period alanının değeri; başlangıç biliniyorsa (Isı haritası) ISO tarih. */
interface PeriodPick { label: string; start?: string }
/** Detayın konusu: kaynak grubu ve seçilen dönemler (null: grubun tamamı, filtresiz). */
interface Picked { id: number; code: string; name: string; periods: PeriodPick[] | null }

/** Kaynak gruplarının kodu ve adı (pivotun satır anahtarı koddur; detay kimlikle süzer). */
function useGroups() {
  const { scenario } = useShell();
  const [rows, setRows] = useState<Row[]>([]);
  useEffect(() => {
    const ctrl = new AbortController();
    ganttApi.rows(ROW_LIST, { scenario_id: scenario?.id, fields: ["Code", "Name"], sort: [], filters: [] }, ctrl.signal)
      .then((r) => setRows(r.rows)).catch(() => undefined);
    return () => ctrl.abort();
  }, [scenario?.id]);
  return useMemo(() => ({
    byId: new Map(rows.map((r) => [r.Id, r])),
    byCode: new Map(rows.map((r) => [String(r.Code), r])),
  }), [rows]);
}

/** Seçilen dönemlerin başlangıçları (Planlı işler `PeriodKey` filtreyi). Pivottan yalnız Period değeri gelir: başlangıç grubun plan dönem listesinden
 *  okunur. null: grubun tamamı (filtre yok); undefined: okunuyor. */
function usePeriodStarts(pick: Picked | null): string[] | null | undefined {
  const missing = pick?.periods?.filter((p) => !p.start).map((p) => p.label) ?? [];
  const [read, setRead] = useState<{ key: string; starts: Map<string, string> } | null>(null);
  const key = pick && missing.length ? `${pick.code}|${missing.join("|")}` : "";
  useEffect(() => {
    if (!key || !pick) return undefined;
    const ctrl = new AbortController();
    listApi(PERIOD_LIST).query({ fields: ["Period", "PeriodStart"], sort: [], offset: 0, limit: missing.length,
                                 filters: [{ field: "ResourceGroupCode", op: "in", values: [pick.code] }, { field: "Period", op: "in", values: missing }] }, ctrl.signal)
      .then((r) => setRead({ key, starts: new Map(r.rows.map((row) => [String(row.Period), String(row.PeriodStart)])) }))
      .catch(() => undefined);
    return () => ctrl.abort();
  }, [key]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!pick || !pick.periods) return null;
  if (missing.length && (!read || read.key !== key)) return undefined;
  return pick.periods.map((p) => p.start ?? read?.starts.get(p.label)).filter((s): s is string => Boolean(s));
}

/** Detayın başlığı: grup, tek dönemde dönemin adı, birden çok dönemde "n dönem" (K-213 madde 12). */
const titleOf = (p: Picked) => [`${p.code} · ${p.name}`, ...(!p.periods?.length ? [] : p.periods.length === 1 ? [p.periods[0].label] : [T.periodsPicked(p.periods.length)])].join(" · ");

export function ResourceUtilization() {
  const [tab, setTab] = useState<string>("heat");
  const [pick, setPick] = useState<Picked | null>(null);
  const [detailTab, setDetailTab] = useState<string>("chart");
  const tabs = useScreenTabs("10", TABS);   // sekme yönetimi (K-223)
  const current = tabs.current(tab);
  const extra = tabs.added(current);
  const [menu, setMenu] = useState<{ target: Picked; anchor: HTMLElement } | null>(null);
  const [version, setVersion] = useState(0);   // giriş değişti: tablolar yeniden okunur (K-213 bağımlı alanlar)
  const groups = useGroups();
  const starts = usePeriodStarts(pick);

  const ofGroup = useCallback((id: number, periods: PeriodPick[] | null = null): Picked | null => {
    const g = groups.byId.get(id);
    return g ? { id, code: String(g.Code ?? ""), name: String(g.Name ?? ""), periods } : null;
  }, [groups]);
  const open = (p: Picked | null) => { if (p) setPick(p); };
  const fromGantt = (s: GanttSelection) => {
    const periods = s.boxes.flatMap((b) => (b.period ? [{ label: b.period.label, start: b.period.start }] : []))
      .sort((a, b) => (a.start ?? "").localeCompare(b.start ?? ""));
    return ofGroup(s.row.id, s.whole || !periods.length ? null : periods);
  };
  const fromPivot = (t: PivotTarget) => {
    const g = groups.byCode.get(String(t.row.ResourceGroupCode ?? ""));
    return g ? ofGroup(g.Id, pivotPeriods(t)) : null;
  };
  const fromRow = (r: Row) => ofGroup(Number(r.ResourceGroupId ?? r.Id));
  const rowMenu = useRowMenu((r) => T.rowActions(String(r.ResourceGroupCode ?? "")), (r) => [{ label: T.detailShow, onClick: () => open(fromRow(r)) }]);

  const lead = <OverflowTabs<string> label={T.sections} value={current} options={tabs.options} onChange={setTab} />;
  const master = extra ? <AddedTab key={extra.key} tab={extra} lead={lead} /> : current === "heat"
    ? <GanttWorkspace rowList={ROW_LIST} viewScope="kaynak-doluluk" imageTitle={`${T.title} · ${T.tabs.heat}`} toolbarLead={lead} reloadKey={version}
                      onDetail={(p) => open(fromGantt(p))} onPick={(p) => { if (pick) open(fromGantt(p)); }} />
    : current === "capacity"
      ? <DataTable key="capacity" list={PERIOD_LIST} viewScope="kapasite-doluluk" toolbarLead={lead} reloadKey={version}
                   pivotMenu={(t, anchor) => { const p = fromPivot(t); if (p) setMenu({ target: p, anchor }); }}
                   pivotSelect={(t) => { if (pick) open(fromPivot(t)); }} />
      : (
        <>
          <DataTable key="summary" list="plan-resource-group-summary" viewScope="doluluk-ozet" toolbarLead={lead} reloadKey={version} rowMenu={rowMenu.rowMenu}
                     selectedRowId={pick?.id ?? null} rowProps={(r) => (pick ? { onClick: () => open(fromRow(r)) } : {})} />
          {rowMenu.element}
        </>
      );

  // plan dönem listesinde grup alanı kod (kimlik alan değil); kapasite yüklerinde kimlik
  const group: ListFilter[] = pick ? [{ field: "ResourceGroupCode", op: "in", values: [pick.code] }] : [];
  const groupId: ListFilter[] = pick ? [{ field: "ResourceGroupId", op: "eq", value: pick.id }] : [];
  const detailMaster = pick ? { table: "core.ResourceGroup", list: ROW_LIST, ids: [pick.id] } : null;
  const detailTabs = tabs.detailTabs(DETAIL_TABS, detailMaster);
  const detailCurrent = detailTabs.some((t) => t.value === detailTab) ? detailTab : detailTabs[0]?.value ?? "chart";
  const renderBody = ({ tabs: strip, controls }: { tabs: ReactNode; controls: ReactNode }) => {
    if (!pick) return null;
    const added = tabs.added(detailCurrent);
    if (added) return <AddedTab key={contentKey(added, detailMaster)} tab={added} lead={strip} end={controls} compact master={detailMaster} />;
    const detailTab = detailCurrent as DetailKind;
    // yalnız içeriği değişen sekme yenilenir: grubun sekmeleri grupla, Planlı işler seçilen dönemlerle anahtarlanır (K-213 madde 12)
    const at = `${detailTab}:${pick.id}`;
    const owner = { level: "group" as const, id: pick.id, code: pick.code };
    const entries = [{ field: "OwnerKeys", op: "contains" as const, values: [`,g${pick.id},`] }];
    switch (detailTab) {
      case "chart":
        return <DataTable key={at} list={PERIOD_LIST} viewScope="doluluk-grafik" baseFilters={group} compact cellMenu={NO_ITEMS} toolbarLead={strip}
                          toolbarEnd={controls} reloadKey={version} />;
      case "periods":
        return <DataTable key={at} list={PERIOD_LIST} viewScope="doluluk-donem" baseFilters={group} compact cellMenu={NO_ITEMS} toolbarLead={strip}
                          toolbarEnd={controls} reloadKey={version} />;
      case "loads":
        if (starts === undefined) return null;   // pivottan gelen dönemin başlangıcı okunuyor
        return <DataTable key={`${at}:${starts?.join(",") ?? "*"}`} list="plan-capacity-load" compact cellMenu={NO_ITEMS} toolbarLead={strip} toolbarEnd={controls}
                          reloadKey={version} baseFilters={[...groupId, ...(starts ? [{ field: "PeriodKey", op: "in" as const, values: starts }] : [])]} />;
      case "downtime":
      case "patterns":
        return <EntryTable key={at} spec={ENTRIES[detailTab === "downtime" ? "downtime" : "work-patterns"]} filters={entries} owner={owner} lead={strip}
                           end={controls} compact reloadKey={version} onChanged={() => setVersion((v) => v + 1)} />;
    }
  };

  return (
    <section className="sc-page--fill">
      <header className="sc-page-head"><h1>{T.title}</h1></header>
      <MasterDetail<string> id="kaynak-doluluk" onClose={() => setPick(null)} hideTitle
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
    </section>
  );
}
