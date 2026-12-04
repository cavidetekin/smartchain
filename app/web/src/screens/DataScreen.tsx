// Veri ekranlarının ortak bileşeni (Ana veri 03, İşlem verisi 29; K-168, K-169): aktarılan veri, salt okunur. Sekmeler; çok tablolu sekmede tablo
// seçimi ortak tablonun araç çubuğunun başında açılır liste (kayıt sayılarıyla), tek tablolu sekmede yok (docs/12 "Bölüm ve tablo seçimi").
// Standart görünümde aktarılan bütün alanlar açık; sığmayan kolonlar için tablo kendi içinde yana kayar. İlk sekme varsayılan; son açılan
// sekme ve her sekmenin son tablosu kullanıcı başına hatırlanır.
// Detay kartı (K-171, K-173): satıra tıklamak seçer, ⋯ menüsündeki "Detay" kartı açar; kart açıkken başka satıra tıklamak kartı o kayda geçirir,
// ✕ ya da Esc kapatır. Kart açıkken birden çok satır seçilirse (çoklu seçim) kart seçili kayıtların hepsini tek listede gösterir. Sekmeler Geçmiş ve (ilişkisi olan ana veri tablolarında) İlişkili kayıtlar. Açık kart adreste (kayit, kart) ve tablo
// başına kullanıcı tercihinde.
import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router";

import { ApiError, getJson } from "../api/client";
import { formatNumber } from "../format";
import { tr } from "../i18n/tr";
import { type DataScreenPrefs, userPrefs } from "../prefs";
import { useShell } from "../shell/ShellContext";
import { DataTable, type FieldHints, type RowMenuSpec } from "../table/DataTable";
import type { ListColumn, ListFilter, Row } from "../table/types";
import { UnsavedGuard } from "../table/useTableEdits";
import { Alert, ConfirmDialog, MasterDetail, OverflowTabs } from "../ui";
import { type MenuAction, MenuActions, MenuItem, RowPopMenu } from "../ui/PopMenu";
import { type CardTab, cardOfSlug, HISTORY_TAB, recordUrl, relationSlug, screenQuery, type TabDef, type TableDef } from "./dataScreenTabs";
import { AddedTab } from "../tabs/AddedTab";
import { TabsMenuContext } from "../tabs/TabsMenu";
import { useScreenTabs } from "../tabs/useScreenTabs";
import { ProductionFlow } from "./ProductionFlow";
import { type RecordCard, type RecordsCard, recordsApi } from "./recordsApi";
import { recordLabel, useManualValues } from "./useManualValues";

export type { TabDef, TableDef } from "./dataScreenTabs";

const T = tr.dataScreen;
const MT = tr.manualValues;

export interface DataCounts {
  data_version: number | null;
  /** Güncel veri versiyonundaki satır; veri yüklenmediyse null. */
  tabs: { key: string; tables: { list: string; label: string; count: number | null }[] }[];
}

/** Kolon genişlikleri: kod ve kısa alanlar dar, uzun başlıklı sayı alanları kesilmesin. */
const HINTS: FieldHints = {
  Code: { width: 9 }, MaterialCode: { width: 9 }, ComponentMaterialCode: { width: 9 }, ReferenceMaterialCode: { width: 9 },
  ReferenceProductionVersionCode: { width: 9 }, ResourceCode: { width: 8 }, ResourceGroupCode: { width: 9 }, SupplierCode: { width: 8 },
  CalendarCode: { width: 8 }, RouteCode: { width: 9 }, BOMCode: { width: 9 }, LocationCode: { width: 8 },
  CustomerCode: { width: 8 }, ProjectCode: { width: 8 }, WorkOrderCode: { width: 9 }, ProductionVersionCode: { width: 9 },
  BaseUom: { width: 7 }, ComponentUom: { width: 7 }, CapacityUnit: { width: 8 }, FromUom: { width: 6 }, ToUom: { width: 6 }, Uom: { width: 7 },
  OperationNo: { width: 7.5 }, SequenceNo: { width: 6 }, LineNo: { width: 6 }, Priority: { width: 6 }, Decimals: { width: 6 }, Quantity: { width: 9 },
  MaterialLevel: { width: 9 }, MaterialGroup: { width: 10 }, DefaultSupplyType: { width: 9 },
  WaitingTimeHours: { width: 11 }, TransferTimeHours: { width: 11 }, FixedLeadTimeDays: { width: 12 }, VariableLeadTimeDays: { width: 12 },
  MinimumOrderQuantity: { width: 13 },
};
/** Kart tablolarında hücre menüsü Detay · Kopyala (ek öğe yok, K-173). */
const NO_ITEMS = () => [];
export const HISTORY_HINTS: FieldHints = { RecordLabel: { width: 10 }, At: { width: 10 }, DataVersion: { width: 5 }, FieldLabel: { width: 12 }, OldValue: { width: 11 }, NewValue: { width: 11 },
                                           ChangedBy: { width: 10 }, SourceText: { width: 20 } };

interface Card { id: string; tab: CardTab }

/** "Üretim akışı" (K-200) hangi tabloda, satırın hangi malzemesiyle açılır: Malzeme'de kaydın kendisi, Alokasyon kuralı'nda satırın malzemesi. */
const FLOW_MATERIAL: Record<string, string> = { materials: "Id", "master-allocation-rule": "MaterialId" };

/** Satır menüsü (K-171): ilk seçenek "Detay", sonra tablonun kendi seçenekleri (ör. "Üretim akışı", K-200); sağ tıkta hücre seçenekleri
 *  (Kopyala, Manuel değeri kaldır) başta. */
function useDetailMenu(open: (row: Row) => void, actions?: (row: Row) => MenuAction[]) {
  const [menu, setMenu] = useState<{ row: Row; anchor: HTMLElement; extra?: MenuAction[] } | null>(null);
  const rowMenu: RowMenuSpec = useMemo(() => ({
    label: (row: Row) => T.rowMenu(recordLabel(row)),
    onOpen: (row: Row, anchor: HTMLElement, extra?: MenuAction[]) => setMenu({ row, anchor, extra }),
  }), []);
  const element = menu ? (
    <RowPopMenu label={T.rowMenu(recordLabel(menu.row))} anchor={menu.anchor} onClose={() => setMenu(null)}>
      <MenuActions items={menu.extra} onDone={() => setMenu(null)} />
      <MenuItem label={T.detail} state={{ allowed: true }} onClick={() => { const row = menu.row; setMenu(null); open(row); }} />
      <MenuActions items={actions?.(menu.row)} onDone={() => setMenu(null)} end={false} />
    </RowPopMenu>
  ) : null;
  return { rowMenu, element };
}
/** only: yalnız bu kaydı gösteren filtre (Veri kalitesinden Kayda git, K-174); adreste, tercihte değil. */
interface Choice { tab: string; tables: Record<string, string>; card: Card | null; only?: string | null }

function tableOf(tabs: TabDef[], choice: Choice): { tab: TabDef; table: TableDef } {
  const tab = tabs.find((t) => t.key === choice.tab) ?? tabs[0];
  return { tab, table: tab.tables.find((x) => x.list === choice.tables[tab.key]) ?? tab.tables[0] };
}

/** Adresten (yoksa tercihten) seçim: sekme, tablo, açık kart. */
function initial(saved: DataScreenPrefs, tabs: TabDef[], search: string): Choice {
  const params = new URLSearchParams(search);
  const fromUrl = tabs.find((t) => t.key === params.get("sekme"));
  const tab = fromUrl ?? tabs.find((t) => t.key === saved.tab) ?? tabs[0];
  const tables = { ...saved.tables };
  const table = tab.tables.find((x) => x.slug === params.get("tablo"));
  if (fromUrl && table) tables[tab.key] = table.list;
  const list = (tab.tables.find((x) => x.list === tables[tab.key]) ?? tab.tables[0]).list;
  const id = params.get("kayit");
  const card = fromUrl ? (id ? { id, tab: cardOfSlug(params.get("kart")) ?? HISTORY_TAB } : null) : saved.cards?.[list] ?? null;
  return { tab: tab.key, tables, card, only: fromUrl ? params.get("yalniz") : null };
}

export function DataScreen({ id, screenNo, title, sections, tabs, countsUrl }: {
  /** Hatırlanan seçimin anahtarı (ekran başına). */
  id: string;
  /** Ekran numarası (sekme yönetimi, K-223; `app/shared/screen-tabs.json`). */
  screenNo: string;
  title: string;
  /** Sekme grubunun erişilebilir adı. */
  sections: string;
  tabs: TabDef[];
  countsUrl: string;
}) {
  const { userId } = useShell();
  const { search, pathname } = useLocation();
  const navigate = useNavigate();
  const prefs = userPrefs(userId);
  const [choice, setChoice] = useState<Choice>(() => initial(prefs.dataScreen(id), tabs, search));
  const [counts, setCounts] = useState<Map<string, number | null>>(new Map());
  const [columns, setColumns] = useState<ListColumn[] | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [pending, setPending] = useState<Choice | null>(null);  // kaydedilmemiş manuel değerle sekme ya da tablo değişiyor
  const [picked, setPicked] = useState<string[]>([]);  // çoklu seçim (K-171)
  // Sekme yönetimi (K-223): sıra, ad ve görünürlük sunucudan; eklenen sekme seçiliyken tablo seçimi adreste değil (ekrandan çıkınca ilk sekme)
  const screenTabs = useScreenTabs(screenNo, useMemo(() => tabs.map((t) => ({ value: t.key, label: t.label })), [tabs]));
  const [addedKey, setAddedKey] = useState<string | null>(null);
  const extra = addedKey ? screenTabs.added(addedKey) : undefined;

  useEffect(() => {
    const ctrl = new AbortController();
    getJson<DataCounts>(countsUrl, ctrl.signal)
      .then((r) => setCounts(new Map(r.tabs.flatMap((t) => t.tables.map((x) => [x.list, x.count] as const)))))
      .catch(() => { /* sayılar gelmezse seçimde yalnız adlar görünür */ });
    return () => ctrl.abort();
  }, [countsUrl]);

  const { tab, table } = tableOf(tabs, choice);
  // seçili ürün sekmesi gizlendiyse ya da kaldırıldıysa ilk görünen sekme
  const shownTab = extra ? extra.key : screenTabs.current(tab.key);
  useEffect(() => {
    if (extra || shownTab === tab.key) return;
    if (screenTabs.added(shownTab)) setAddedKey(shownTab);
    else setChoice((c) => ({ ...c, tab: shownTab, card: null, only: null }));
  }, [shownTab, tab.key, extra]);  // eslint-disable-line react-hooks/exhaustive-deps
  const manual = useManualValues(table.list, columns, () => setReloadKey((n) => n + 1));  // manuel değer (K-170)
  const cardOf = (next: Omit<Choice, "card" | "only">): Card | null => prefs.dataScreen(id).cards?.[tableOf(tabs, { ...next, card: null }).table.list] ?? null;
  const choose = (next: Omit<Choice, "card" | "only">) => {
    const full = { ...next, card: cardOf(next), only: null };  // tablo değişince o tablonun hatırlanan kartı; tek kayıt filtresi kalkar
    if (manual.dirty) setPending(full);
    else setChoice(full);
  };

  // Adres ve hatırlanan seçim (kullanıcı başına). Adres dışarıdan değişince (geri tuşu, "Kayda git", ilişkili satırın rozeti) seçim adresten.
  const query = screenQuery(tab, table, choice.card, choice.only ?? null);
  useEffect(() => {
    const saved = prefs.dataScreen(id);
    const cards = { ...(saved.cards ?? {}) };
    if (choice.card) cards[table.list] = choice.card;
    else delete cards[table.list];
    prefs.setDataScreen(id, { tab: choice.tab, tables: choice.tables, cards });
    if (search.replace(/^\?/, "") !== query) navigate(`${pathname}?${query}`, { replace: true });
  }, [query]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (search.replace(/^\?/, "") === query || !new URLSearchParams(search).get("sekme")) return;
    setChoice(initial(prefs.dataScreen(id), tabs, search));
  }, [search]);  // eslint-disable-line react-hooks/exhaustive-deps

  const label = (x: TableDef) => {
    const n = counts.get(x.list);
    return typeof n === "number" ? T.tableWithCount(x.label, formatNumber(n)) : x.label;
  };
  const picker = tab.tables.length > 1 ? (
    <select className="sc-input sc-select sc-viewbar-select" aria-label={T.table} value={table.list}
            onChange={(e) => choose({ ...choice, tables: { ...choice.tables, [tab.key]: e.target.value } })}>
      {tab.tables.map((x) => <option key={x.list} value={x.list}>{label(x)}</option>)}
    </select>
  ) : null;

  // Şeridin solu (K-173): ekranın sekmeleri (sığmayanlar "Diğer ▾") ve tablo seçimi
  const lead = (
    <>
      <OverflowTabs<string> label={sections} value={shownTab} options={screenTabs.options}
                            onChange={(key) => {
                              if (screenTabs.added(key)) { setAddedKey(key); return; }
                              setAddedKey(null);
                              choose({ ...choice, tab: key });
                            }} />
      {!extra && picker}
    </>
  );

  // Yalnız bir kayıt (Veri kalitesinden Kayda git, K-174): tablo kaydın Id'siyle süzülü; "Bütün kayıtları göster" filtreyi kaldırır
  const only = choice.only ?? null;
  const onlyFilters = useMemo<ListFilter[] | undefined>(() => (only ? [{ field: "Id", op: "in", values: [only] }] : undefined), [only]);
  const showAll = () => setChoice((c) => ({ ...c, only: null }));

  // Detay kartı
  const card = choice.card;
  const setCard = useCallback((next: Card | null) => setChoice((c) => ({ ...c, card: next })), []);
  const openCard = useCallback((row: Row) => setChoice((c) => ({ ...c, card: { id: String(row.Id), tab: c.card?.tab ?? HISTORY_TAB } })), []);
  const [flow, setFlow] = useState<number | null>(null);  // Üretim akışı penceresi (K-200); adrese yazılmaz
  const flowField = FLOW_MATERIAL[table.list];
  const flowActions = useCallback((row: Row): MenuAction[] => {
    const material = flowField ? Number(row[flowField]) : NaN;
    return Number.isFinite(material) && row[flowField] != null ? [{ label: tr.productionFlow.menu, onClick: () => setFlow(material) }] : [];
  }, [flowField]);
  const detailMenu = useDetailMenu(openCard, flowActions);
  const rowProps = useCallback((row: Row) => (card ? { onClick: () => openCard(row) } : {}), [card, openCard]);

  return (
    <section className="sc-page--fill">
      <header className="sc-page-head">
        <h1>{title}</h1>
      </header>
      {manual.paste && (
        <Alert tone={manual.paste.rejected ? "risk" : "info"} onClose={manual.closePaste} title={MT.pasteSummary(manual.paste.taken, manual.paste.rejected)}>
          {manual.paste.details.length > 0 && manual.paste.details.join(" ")}
        </Alert>
      )}
      {only && (
        <Alert tone="info">
          {T.onlyRecord} <button type="button" className="sc-link-btn" onClick={showAll}>{T.showAll}</button>
        </Alert>
      )}
      {extra ? (
        <TabsMenuContext.Provider value={screenTabs.menu}><AddedTab key={extra.key} tab={extra} lead={lead} /></TabsMenuContext.Provider>
      ) : (
      <TabsMenuContext.Provider value={screenTabs.menu}>
      <RecordCardLayout screen={id} list={table.list} card={card} many={card && picked.length > 1 ? picked : null} onCard={setCard} onClose={() => setCard(null)}
                        master={(
                          <DataTable key={`${table.list}:${only ?? ""}`} list={table.list} baseFilters={onlyFilters} fieldHints={HINTS} toolbarLead={lead} fitHeaders onColumns={setColumns} reloadKey={reloadKey}
                                     cellRender={manual.cellRender} cellWrap={manual.cellWrap} cellClass={manual.cellClass} toolbarActions={manual.editBar}
                                     cellEditing={manual.cellEditing} selectionMenu={manual.selectionMenu} onSelection={setPicked} rowMenu={detailMenu.rowMenu} rowProps={rowProps} cellMenu={manual.menuItems}
                                     selectedRowId={card ? (Number.isNaN(Number(card.id)) ? card.id : Number(card.id)) : undefined} />
                        )} />
      </TabsMenuContext.Provider>
      )}
      {screenTabs.panel}
      {detailMenu.element}
      {flow !== null && <ProductionFlow materialId={flow} onClose={() => setFlow(null)} />}
      <UnsavedGuard dirty={manual.dirty} />
      {pending && (
        <ConfirmDialog title={tr.table.unsavedTitle} message={tr.table.unsavedText} confirmLabel={tr.table.unsavedLeave} danger
                       onCancel={() => setPending(null)} onConfirm={() => { manual.discard(); setChoice(pending); setPending(null); }} />
      )}
    </section>
  );
}

/** Ana tablo ve detay kartı (ana–detay düzeni, K-161): kartın şeridi tablo standardında; sekmeler tek sıra (Geçmiş ve ilişkiler, sayısız, boş ilişki
 *  pasif), sağda tablo düğmeleri, Büyüt ve ✕; kaydın kodu ve adı gösterilmez (K-171, K-173). */
function RecordCardLayout({ screen, list, card, many, onCard, onClose, master }: {
  screen: string; list: string; card: Card | null;
  /** Çoklu seçimde seçili kayıtlar (K-171): kart hepsini tek listede gösterir. */
  many: string[] | null;
  onCard(card: Card): void; onClose(): void; master: React.ReactNode;
}) {
  const navigate = useNavigate();
  const [record, setRecord] = useState<{ key: string; data: RecordCard | RecordsCard | null; error: string | null } | null>(null);
  const manyKey = many ? many.join(",") : "";
  const key = card ? `${list}|${many ? `*${manyKey}` : card.id}` : null;

  useEffect(() => {
    if (!card || !key) return undefined;
    const ctrl = new AbortController();
    const read = many ? recordsApi.many(list, many, ctrl.signal) : recordsApi.read(list, card.id, ctrl.signal);
    read.then((data) => setRecord({ key, data, error: null }))
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setRecord({ key, data: null, error: e instanceof ApiError && e.status === 404 ? T.notFound : e instanceof Error ? e.message : T.notFound });
      });
    return () => ctrl.abort();
  }, [key]);  // eslint-disable-line react-hooks/exhaustive-deps

  // İlişkili satırın Detay'ı o kaydın kartını açar (ekranın sekmesi ve tablosu değişir)
  const relMenu = useDetailMenu((row) => { const url = rel ? recordUrl(rel.list, row.Id) : null; if (url) navigate(url); });
  const current = record && record.key === key ? record : null;
  const data = current?.data ?? null;
  const relations = (data?.relations ?? []).map((r) => ({ ...r, slug: relationSlug(r.label) }));
  const tabs = [{ value: HISTORY_TAB, label: T.history, count: 1 },
                ...relations.map((r) => ({ value: r.slug, label: r.label, count: r.count }))];  // boş ilişki de seçilir: boş tablo (K-171)
  const rel = relations.find((r) => r.slug === card?.tab);
  const tab: CardTab = rel ? rel.slug : HISTORY_TAB;
  const single = data && "id" in data ? data : null;
  const recordIds = data ? ("ids" in data ? data.ids : [data.id]) : [];
  const historyFilters: ListFilter[] = data ? [{ field: "TableName", op: "in", values: [data.table] }, { field: "RecordKey", op: "in", values: recordIds.length ? recordIds : ["0"] }] : [];
  const historyList = recordIds.length > 1 ? "record-history-many" : "record-history";  // birden çok kayıtta başta Kayıt kolonu (K-171)

  // Kartın şeridi tablo standardında (K-173): solda sekmeler, sağda tablo düğmeleri, Büyüt ve ✕; kaydın kodu ve adı gösterilmez
  const renderBody = ({ tabs: tabStrip, controls }: { tabs: React.ReactNode; controls: React.ReactNode }) => {
    let content: React.ReactNode;
    if (data && rel) {
      content = (
        <DataTable key={`r:${key}:${rel.key}`} list={rel.list} baseFilters={rel.filters} fieldHints={HINTS} cellMenu={NO_ITEMS} compact
                   toolbarLead={tabStrip} toolbarEnd={controls}
                   rowMenu={relMenu.rowMenu} />
      );
    } else if (data) {
      content = <DataTable key={`h:${key}`} list={historyList} baseFilters={historyFilters} fieldHints={HISTORY_HINTS} cellMenu={NO_ITEMS} compact
                           toolbarLead={tabStrip} toolbarEnd={controls} />;
    } else {
      content = (
        <>
          <div className="sc-table-toolbar sc-table-toolbar--compact">
            <div className="sc-table-toolbar-main">{tabStrip}</div>
            <div className="sc-table-tools">{controls}</div>
          </div>
          {current?.error ? <Alert tone="error">{current.error}</Alert> : <p className="sc-muted">{T.loading}</p>}
        </>
      );
    }
    return (
      <div className="sc-card-body">
        {single && !single.current && <Alert tone="risk">{T.closed(single.closed_version)}</Alert>}
        {content}
        {relMenu.element}
      </div>
    );
  };

  return (
    <MasterDetail id={`${screen}-card`} master={master} onClose={onClose} hideTitle
                  detail={card ? {
                    title: many ? T.manyRecords(formatNumber(many.length)) : single?.label ?? card.id, tabsLabel: T.cardTabs, tabs, tab, onTab: (t) => onCard({ ...card, tab: t }), renderBody,
                  } : null} />
  );
}
