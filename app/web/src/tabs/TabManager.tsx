// Sekme yönetimi paneli (8.4A, K-223; docs/12 "Sekme yönetimi"): standart ayar paneli; yalnız açıldığı bölümün sekmeleri (ekran ⚙'si ekran,
// detay ⚙'si detay sekmeleri). Liste: sıra (↑ ↓), ad ve etiket (Ürün · Eklenen · Gizli), eklenen sekmede alt satır "tablo / yol · 🔒 filtre ·
// roller"; satıra tıklayınca düzenleme açılır, yeniden tıklayınca kapanır. Bütün değişiklikler (sırala, gizle, kaldır, ekle, düzenle, ürün
// varsayılanına dön) taslaktadır: altta Kaydet tek PUT'la yazar, Vazgeç geri alır; kaydedilmemiş değişiklikle kapatmada standart onay.
import { ArrowDown, ArrowUp, Lock, Plus, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { ApiError, emitNotice } from "../api/client";
import { ROLES } from "../auth/permissions";
import { tr } from "../i18n/tr";
import { ConditionEditor, type ConditionRow, rowComplete } from "../table/ConditionEditor";
import { type ColumnsResponse, listApi, type ListColumn } from "../table/types";
import { Badge, Button, Checkbox, ConfirmDialog, RadioGroup, Segment, SelectField, TextField } from "../ui";
import { SettingsAside } from "../ui/SettingsAside";
import {
  type Area, conditionFields, conditionSentence, type DetailMaster, type PathOption, SCREEN_TABS, type ScreenTab, type ScreenTabsResponse,
  screenTabsApi, type TabInput, type TableGroup, type ViaStep,
} from "./screenTabs";

const T = tr.screenTabs;
const OWNER = "System owner";
const OTHERS = ROLES.filter((r) => r !== OWNER);
const PANEL_MIN_REM = 40;   // ~520 px: koşul satırı (Alan · İşlem · Değer/Alan · Değer) tek satıra sığar

interface Draft extends ScreenTab {
  /** İstemci anahtarı: kayıtlı sekmede `key`, yeni sekmede `yeni-<n>`. */
  ck: string;
}

const toDrafts = (tabs: ScreenTab[]): Draft[] => tabs.map((t) => ({ ...t, ck: t.key }));
const plain = (s: ViaStep): ViaStep => ({ column: s.column, dir: s.dir, to: s.to });
const pathKey = (steps: readonly ViaStep[]) => (steps.length ? steps.map((s) => `${s.dir}:${s.column}:${s.to}`).join("|") : "self");

/** Sekmenin eksiği (Kaydet'in pasif nedeni); tamamsa null. */
function missing(d: Draft): string | null {
  if (d.origin === "Ürün") return null;
  if (d.type === "Pano") return d.name.trim() ? null : T.nameNeeded;
  if (!d.list) return T.tableNeeded;
  if (!d.fixed_filter.every((g) => g.every(rowComplete))) return T.conditionNeeded;
  if (d.area === "Detay" && d.detail_path?.steps == null && d.id === null) return T.pathNeeded;
  return null;
}

function input(d: Draft): TabInput {
  if (d.origin === "Ürün") return { key: d.key, name: d.name.trim() && d.name.trim() !== d.product_name ? d.name.trim() : null, hidden: d.hidden, removed: d.removed };
  const path = d.area === "Detay" && d.type === "Tablo" && d.detail_path
    ? { from: d.detail_path.from, steps: d.detail_path.steps ? d.detail_path.steps.map(plain) : null }
    : null;
  return {
    ...(d.id ? { id: d.id } : { client_key: d.ck }), type: d.type, name: d.name.trim() || null, list: d.type === "Tablo" ? d.list : null, hidden: d.hidden,
    roles: d.roles, fixed_filter: d.type === "Tablo" ? d.fixed_filter.filter((g) => g.length) : [], ...(path ? { detail_path: path } : {}),
  };
}

const signature = (items: Draft[]) => JSON.stringify(items.map(input));
const reasonOf = (e: unknown) => (e instanceof ApiError ? [e.message, ...(e.details ?? []).map((x) => x.problem)].filter(Boolean).join(" ") : String(e));

/** "Ürün varsayılanına dön" (taslakta): bölümün ürün sekmeleri ürün sırasıyla ürün sekmelerinin yerlerine; ad, gizleme ve kaldırma sıfırlanır.
 *  Eklenen sekmeler yerinde kalır. */
export function productDefault(items: readonly Draft[], area: Area, order: readonly string[]): Draft[] {
  const next = [...items];
  const slots = next.flatMap((d, i) => (d.area === area && d.origin === "Ürün" ? [i] : []));
  const byKey = new Map(slots.map((i) => [next[i].key, next[i]]));
  const keys = [...order.filter((k) => byKey.has(k)), ...[...byKey.keys()].filter((k) => !order.includes(k))];
  slots.forEach((slot, n) => {
    const d = byKey.get(keys[n])!;
    next[slot] = { ...d, name: d.product_name ?? d.name, hidden: false, removed: false };
  });
  return next;
}

/** Listelerin kolonları (koşul editörü, cümleler); liste başına bir istek. */
function useColumns() {
  const cache = useRef(new Map<string, Promise<ColumnsResponse>>());
  const [known, setKnown] = useState<Record<string, ColumnsResponse>>({});
  const load = (list: string | null | undefined) => {
    if (!list || cache.current.has(list)) return;
    const p = listApi(list).columns();
    cache.current.set(list, p);
    p.then((r) => setKnown((k) => ({ ...k, [list]: r }))).catch(() => cache.current.delete(list));
  };
  return { known, load };
}

export function TabManager({ screenNo, data, area, master, onSaved, onClose }: {
  screenNo: string;
  data: ScreenTabsResponse;
  /** Panelin bölümü: ekran ⚙'sinden Ekran, detay ⚙'sinden Detay. */
  area: Area;
  /** Detay sekmesinin üst kaydı (yeni sekmenin yolu buradan başlar). */
  master: DetailMaster | null;
  onSaved(next: ScreenTabsResponse): void;
  onClose(): void;
}) {
  const [base, setBase] = useState<Draft[]>(() => toDrafts(data.tabs));
  const [items, setItems] = useState<Draft[]>(base);
  const [openCk, setOpenCk] = useState<string | null>(null);
  const [tables, setTables] = useState<TableGroup[]>([]);
  const [confirm, setConfirm] = useState<{ kind: "close" } | { kind: "remove"; ck: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [pathLabels, setPathLabels] = useState<Record<string, string>>({});   // seçilen yolun cümlesi (kaydedilmemiş sekmenin alt satırı)
  const columns = useColumns();
  const seq = useRef(0);

  useEffect(() => {
    const ctrl = new AbortController();
    screenTabsApi.tables(ctrl.signal).then(setTables).catch(() => undefined);
    return () => ctrl.abort();
  }, []);
  useEffect(() => { items.forEach((d) => columns.load(d.list)); }, [items.map((d) => d.list).join("|")]);  // eslint-disable-line react-hooks/exhaustive-deps

  const dirty = signature(items) !== signature(base);
  const shown = items.filter((d) => d.area === area && !d.removed);
  const problem = items.filter((d) => d.area === area).map(missing).find(Boolean) ?? null;

  const change = (fn: (cur: Draft[]) => Draft[]) => setItems(fn);
  const patch = (ck: string, p: Partial<Draft>) => change((cur) => cur.map((d) => (d.ck === ck ? { ...d, ...p } : d)));
  const move = (ck: string, dir: -1 | 1) => change((cur) => {
    const row = shown.findIndex((d) => d.ck === ck);
    const other = shown[row + dir];
    if (!other) return cur;
    const next = [...cur];
    const a = next.findIndex((d) => d.ck === ck);
    const b = next.findIndex((d) => d.ck === other.ck);
    [next[a], next[b]] = [next[b], next[a]];
    return next;
  });
  const add = () => {
    const ck = `yeni-${++seq.current}`;
    const draft: Draft = {
      id: null, key: ck, ck, area, origin: "Eklenen", product_key: null, product_name: null, type: "Tablo", name: "", list: null, list_title: null, table: null,
      hidden: false, removed: false, roles: [], fixed_filter: [], detail_path: area === "Detay" && master ? { from: master.table, steps: null } : null,
    };
    setItems((cur) => [...cur, draft]);
    setOpenCk(ck);
  };
  const remove = (d: Draft) => {
    if (d.origin === "Ürün") patch(d.ck, { removed: true });
    else if (d.id === null) change((cur) => cur.filter((x) => x.ck !== d.ck));   // kaydedilmemiş yeni sekme
    else setConfirm({ kind: "remove", ck: d.ck });
  };
  const resetProducts = () => {
    const registry = SCREEN_TABS[screenNo];
    setItems((cur) => productDefault(cur, area, (area === "Ekran" ? registry?.screen : registry?.detail)?.map((p) => p.key) ?? []));
  };
  const discard = () => { setItems(base); setOpenCk(null); };
  const save = async () => {
    setBusy(true);
    try {
      const res = await screenTabsApi.save(screenNo, { screen: items.filter((d) => d.area === "Ekran").map(input),
                                                       detail: items.filter((d) => d.area === "Detay").map(input) });
      const next = toDrafts(res.tabs);
      setBase(next);
      setItems(next);
      setOpenCk(null);
      onSaved(res);
    } catch (e) {
      emitNotice(T.saveFailed(reasonOf(e)));
    } finally {
      setBusy(false);
    }
  };
  const close = () => (dirty ? setConfirm({ kind: "close" }) : onClose());

  const sub = (d: Draft) => {
    if (d.origin === "Ürün") return null;
    const cols = d.list ? columns.known[d.list]?.columns ?? [] : [];
    const label = (f: string) => cols.find((c) => c.field === f)?.label ?? f;
    const table = d.type === "Pano" ? T.types.Pano : d.list_title ?? tableTitle(tables, d.list) ?? "";
    const steps = d.detail_path?.steps;
    const path = d.area === "Detay" && d.type === "Tablo" && steps
      ? pathLabels[`${d.ck}:${pathKey(steps)}`] ?? d.detail_path?.label ?? null : null;
    const fixed = d.fixed_filter.map((g) => g.filter(rowComplete)).filter((g) => g.length);   // yazılırken eksik koşul cümleye girmez
    return [path ? `${table} / ${path}` : table, fixed.length ? `🔒 ${conditionSentence(fixed, label)}` : null,
            d.roles.length ? d.roles.join(", ") : null].filter(Boolean).join(" · ");
  };

  return (
    <div className="sc-tabs-panel-host">
      <SettingsAside label={T.title} className="sc-pivot-panel sc-tabs-panel" minRem={PANEL_MIN_REM}>
        <div className="sc-pivot-panel-head">
          <span className="sc-panel-title">{T.title}</span>
          <button type="button" className="sc-tool-btn" aria-label={T.close} title={T.close} onClick={close}><X aria-hidden="true" /></button>
        </div>
        <div className="sc-tabs-panel-body">
          {shown.length === 0 && <p className="sc-muted">{T.empty}</p>}
          <ol className="sc-tabs-list">
            {shown.map((d, i) => {
              const isOpen = openCk === d.ck;
              const line = sub(d);
              return (
                <li key={d.ck} className={`sc-tabs-row${d.hidden ? " is-hidden" : ""}${isOpen ? " is-open" : ""}`} aria-label={d.name || T.newTab}>
                  <div className="sc-tabs-row-head">
                    <div className="sc-tabs-move">
                      <button type="button" className="sc-tool-btn" aria-label={`${T.up}: ${d.name}`} title={T.up} disabled={i === 0}
                              onClick={() => move(d.ck, -1)}><ArrowUp aria-hidden="true" /></button>
                      <button type="button" className="sc-tool-btn" aria-label={`${T.down}: ${d.name}`} title={T.down} disabled={i === shown.length - 1}
                              onClick={() => move(d.ck, 1)}><ArrowDown aria-hidden="true" /></button>
                    </div>
                    <button type="button" className="sc-tabs-row-main" aria-expanded={isOpen} aria-label={T.edit(d.name || T.newTab)}
                            onClick={() => setOpenCk(isOpen ? null : d.ck)}>
                      <span className="sc-tabs-row-title">
                        <span className="sc-tabs-row-name">{d.name || T.newTab}</span>
                        <Badge tone={d.origin === "Ürün" ? "info" : "neutral"}>{d.origin === "Ürün" ? T.product : T.added}</Badge>
                        {d.hidden && <Badge tone="muted">{T.hidden}</Badge>}
                      </span>
                      {line && <span className="sc-tabs-row-sub" title={line}>{line}</span>}
                    </button>
                    <div className="sc-tabs-row-actions">
                      <Button size="sm" variant="ghost" onClick={() => patch(d.ck, { hidden: !d.hidden })}>{d.hidden ? T.show : T.hide}</Button>
                      <Button size="sm" variant="ghost" onClick={() => remove(d)}>{T.remove}</Button>
                    </div>
                  </div>
                  {isOpen && (d.origin === "Ürün" ? (
                    <div className="sc-tabs-editor">
                      <TextField label={T.name} value={d.name} maxLength={60} placeholder={d.product_name ?? ""} onChange={(v) => patch(d.ck, { name: v })}
                                 onBlur={() => { if (!d.name.trim()) patch(d.ck, { name: d.product_name ?? "" }); }} />
                    </div>
                  ) : (
                    <TabEditor draft={d} tables={tables} columns={columns} master={master} onPatch={(p) => patch(d.ck, p)}
                               onPathLabel={(steps, label) => setPathLabels((cur) => ({ ...cur, [`${d.ck}:${pathKey(steps)}`]: label }))} />
                  ))}
                </li>
              );
            })}
          </ol>
          <div className="sc-tabs-tools">
            <Button variant="secondary" size="sm" icon={Plus} onClick={add} disabled={area === "Detay" && !master}>{T.add}</Button>
            <Button variant="ghost" size="sm" onClick={resetProducts}>{T.reset}</Button>
          </div>
          <div className="sc-tabs-foot">
            <Button variant="ghost" size="sm" onClick={discard} disabled={!dirty || busy}>{T.discard}</Button>
            <Button variant="primary" size="sm" onClick={() => void save()} busy={busy}
                    disabled={!dirty} disabledReason={dirty && problem ? problem : undefined}>{T.save}</Button>
          </div>
        </div>
      </SettingsAside>
      {confirm?.kind === "close" && (
        <ConfirmDialog title={tr.table.unsavedTitle} message={tr.table.unsavedText} confirmLabel={tr.table.unsavedLeave} danger
                       onCancel={() => setConfirm(null)} onConfirm={() => { setConfirm(null); onClose(); }} />
      )}
      {confirm?.kind === "remove" && (
        <ConfirmDialog title={T.removeTitle} danger confirmLabel={T.remove} onCancel={() => setConfirm(null)}
                       message={T.removeMessage(items.find((d) => d.ck === confirm.ck)?.name ?? "")}
                       onConfirm={() => { const ck = confirm.ck; setConfirm(null); change((cur) => cur.filter((d) => d.ck !== ck)); setOpenCk(null); }} />
      )}
    </div>
  );
}

const tableTitle = (tables: TableGroup[], list: string | null) => (list ? tables.flatMap((g) => g.lists).find((l) => l.name === list)?.title : undefined);

/** Eklenen sekmenin formu: (detayda) üst kayıt, tür, ad, tablo, (detayda) bağ, sabit filtre, gören roller. */
function TabEditor({ draft: d, tables, columns, master, onPatch, onPathLabel }: {
  draft: Draft; tables: TableGroup[]; columns: ReturnType<typeof useColumns>; master: DetailMaster | null;
  onPatch(p: Partial<Draft>): void; onPathLabel(steps: ViaStep[], label: string): void;
}) {
  const cols: ListColumn[] = d.list ? columns.known[d.list]?.columns ?? [] : [];
  const fields = conditionFields(cols);
  const checked = (r: string) => r === OWNER || !d.roles.length || d.roles.includes(r);
  const toggleRole = (r: string, on: boolean) => {
    const current = OTHERS.filter(checked);
    const next = on ? [...current, r] : current.filter((x) => x !== r);
    onPatch({ roles: next.length === OTHERS.length ? [] : OTHERS.filter((x) => next.includes(x)) });
  };
  const from = d.detail_path?.from ?? master?.table ?? "";
  const pickTable = (list: string) => {
    const old = tableTitle(tables, d.list);
    const title = tableTitle(tables, list) ?? null;
    const untouched = !d.name.trim() || d.name === old;   // elle değiştirilmemiş ad yeni tablonun adını alır
    onPatch({ list: list || null, list_title: title, fixed_filter: [], detail_path: d.area === "Detay" ? { from, steps: null } : null,
              ...(untouched ? { name: title ?? "" } : {}) });
  };
  const options = tables.flatMap((g) => g.lists.map((l) => ({ value: l.name, label: l.title, group: g.group })));
  const values = d.list ? (field: string, search: string, signal: AbortSignal) =>
    listApi(d.list!).values({ field, search, filters: [] }, signal).then((r) => r.flatMap((v) => (v.value === null || v.value === undefined ? [] : [String(v.value)]))) : undefined;
  return (
    <div className="sc-tabs-editor">
      {d.area === "Detay" && <MasterLine master={master} from={from} />}
      <Segment<"Tablo" | "Pano"> label={T.type} value={d.type} options={[{ value: "Tablo", label: T.types.Tablo }, { value: "Pano", label: T.types.Pano }]}
                                onChange={(type) => onPatch(type === "Pano" ? { type, list: null, list_title: null, fixed_filter: [], detail_path: null } : {
                                  type, detail_path: d.area === "Detay" ? { from, steps: null } : null })} />
      <TextField label={T.name} value={d.name} maxLength={60} error={d.type === "Pano" && !d.name.trim() ? T.nameNeeded : undefined}
                 onChange={(v) => onPatch({ name: v })} />
      {d.type === "Tablo" && (
        <>
          <SelectField label={T.table} value={d.list ?? ""} error={d.list ? undefined : T.tableNeeded} onChange={pickTable}
                       options={[{ value: "", label: T.choose }, ...options]} />
          {d.area === "Detay" && d.list && d.detail_path && (
            <DetailLink draft={d} master={master} onPatch={onPatch} onPathLabel={onPathLabel} />
          )}
          {d.list && (
            <div className="sc-tabs-fixed">
              <span className="sc-field-label"><Lock aria-hidden="true" className="sc-tabs-lock" /> {T.fixed}</span>
              <ConditionEditor fields={fields} groups={d.fixed_filter} loadValues={values} hideTitle
                               onChange={(groups: ConditionRow[][]) => onPatch({ fixed_filter: groups })} />
            </div>
          )}
        </>
      )}
      <fieldset className="sc-tabs-roles">
        <legend className="sc-field-label">{T.roles}</legend>
        {ROLES.map((r) => (
          <span key={r} title={r === OWNER ? T.ownerAlways : undefined}>
            <Checkbox label={r} checked={checked(r)} disabled={r === OWNER} onChange={(on) => toggleRole(r, on)} />
          </span>
        ))}
      </fieldset>
    </div>
  );
}

/** Formun başı (detay sekmesi): "Üst kayıt: Malzeme". Ad sunucudan (yol ucunun `from_title`'ı). */
function MasterLine({ master, from }: { master: DetailMaster | null; from: string }) {
  const [title, setTitle] = useState<string | null>(null);
  const list = master && master.table === from ? master.list : null;
  useEffect(() => {
    if (!list) return undefined;
    const ctrl = new AbortController();
    screenTabsApi.paths(list, list, ctrl.signal).then((r) => setTitle(r.from_title ?? null)).catch(() => undefined);
    return () => ctrl.abort();
  }, [list]);
  return <p className="sc-tabs-master"><span className="sc-field-label">{T.master}</span> <strong>{title ?? from.split(".").pop()}</strong></p>;
}

/** Detay sekmesinin bağı (K-223 demo düzeltmesi): üst kayıttan hedefe bütün yollar okunur cümle listesi; tek yol kendiliğinden seçilir. */
function DetailLink({ draft: d, master, onPatch, onPathLabel }: {
  draft: Draft; master: DetailMaster | null; onPatch(p: Partial<Draft>): void; onPathLabel(steps: ViaStep[], label: string): void;
}) {
  const path = d.detail_path!;
  const masterList = master && master.table === path.from ? master.list : null;
  const [paths, setPaths] = useState<PathOption[] | null>(null);
  useEffect(() => {
    if (!masterList || !d.list) return undefined;
    const ctrl = new AbortController();
    setPaths(null);
    screenTabsApi.paths(masterList, d.list, ctrl.signal).then((r) => setPaths(r.paths)).catch(() => setPaths([]));
    return () => ctrl.abort();
  }, [masterList, d.list]);
  const choose = (option: PathOption) => {
    onPathLabel(option.steps, option.label);
    onPatch({ detail_path: { from: path.from, steps: option.steps.map(plain), label: option.label } });
  };
  useEffect(() => {   // tek yol: kendiliğinden seçilir
    if (paths && paths.length === 1 && path.steps == null) choose(paths[0]);
  }, [paths]);  // eslint-disable-line react-hooks/exhaustive-deps
  const value = path.steps ? pathKey(path.steps) : "";
  const byKey = useMemo(() => new Map((paths ?? []).map((p) => [pathKey(p.steps), p])), [paths]);
  return (
    <div className="sc-tabs-link">
      {!masterList ? (
        <><span className="sc-field-label">{T.path}</span><p className="sc-muted">{path.label ?? T.pathNone}</p></>
      ) : paths === null ? (
        <><span className="sc-field-label">{T.path}</span><p className="sc-muted">{T.pathLoading}</p></>
      ) : paths.length === 0 ? (
        <><span className="sc-field-label">{T.path}</span><p className="sc-muted">{T.pathNone}</p></>
      ) : (
        <>
          <RadioGroup label={T.path} value={value} onChange={(v) => { const p = byKey.get(v); if (p) choose(p); }}
                      options={paths.map((p) => ({ value: pathKey(p.steps), label: p.label }))} />
          {path.steps == null && <p className="sc-field-error">{T.pathNeeded}</p>}
        </>
      )}
    </div>
  );
}
