// Panonun pencereleri (K-224, docs/12 "Pano"): parça formu ("Pano ekle"; düzenleme kipinde parçanın ⚙'i ya da başlığı aynı formu parçanın bilgileriyle
// açar: tür, tablo, görünüm, başlık, seçimiyle filtrelediği parçalar) ve "Filtre alanı" (tablo ve alan). Standart `Dialog`, `FormGroup` ve form
// alanları; tablolar veri sözlüğünde listesi olanlar (`GET /api/screen-tabs/tables`, gruplu).
import { useEffect, useMemo, useState } from "react";

import { emitNotice } from "../../api/client";
import { tr } from "../../i18n/tr";
import { listApi, type ListColumn, type RelatedCatalog, type RelationHeading, type ViewDefinition, type ViewsResponse } from "../../table/types";
import { standardState, toDefinition } from "../../table/viewState";
import { screenTabsApi, type TableChoice, type TableGroup } from "../../tabs/screenTabs";
import { Button, Checkbox, Dialog, FormGroup, Segment, SelectField, TextField, Tooltip } from "..";
import { FieldSelect } from "../FieldSelect";
import { dashboardApi, type FilterMapResponse, linkOf, type SelectKey, selectKeys } from "./dashboardApi";
import { PANEL_OF, PART_KINDS, type PartKind, type PartPanel } from "./partMode";

const T = tr.dashboard;
const NEW = "new";
const OWN = "own";
const CANDIDATE = "__parca";

/** Seçilebilir tablolar: pencere başına bir kez okunur. */
function useTables(): TableGroup[] | null {
  const [groups, setGroups] = useState<TableGroup[] | null>(null);
  useEffect(() => {
    const ctrl = new AbortController();
    screenTabsApi.tables(ctrl.signal).then(setGroups).catch(() => { if (!ctrl.signal.aborted) { setGroups([]); emitNotice(T.tablesFailed); } });
    return () => ctrl.abort();
  }, []);
  return groups;
}

const tableOptions = (groups: readonly TableGroup[], allowed: (l: TableChoice) => boolean) => [
  { value: "", label: T.choose },
  ...groups.flatMap((g) => g.lists.filter(allowed).map((l) => ({ value: l.name, label: l.title, group: g.group }))),
];

/** Görünüm türe uyuyor mu (S-15 B demo düzeltmesi): Pivot → pivotu olan, Grafik → grafiği olan, Özet kartlar → kartı olan, Gantt → Gantt'ı olan. */
export function suits(kind: PartKind, d: ViewDefinition | null | undefined): boolean {
  if (!d) return false;
  switch (kind) {
    case "Pivot": return Boolean(d.pivot && (d.pivot.rows.length || d.pivot.values.length));
    case "Grafik": return Boolean(d.chart);
    case "Özet kartlar": return Boolean(d.cards?.length);
    case "Gantt": return Boolean(d.gantt);
    default: return true;
  }
}

/** Formdaki parça (düzenlenen parçanın bilgileri). */
export interface FormPart { key: string; type: PartKind; list: string; list_title: string; title: string; definition: ViewDefinition | null; targets: string[] }
/** Kaydedilen form: `linkedFrom` yeni parçada bağı olan mevcut parçalar (listelerine eklenir); `open` "Yeni görünüm"de türün ayar paneli;
 *  `settings` "Görünüm ayarları" ile kaydedildi (parçanın ayar şeridi açılır). */
export interface PartForm {
  type: PartKind; list: string; list_title: string; title: string; definition: ViewDefinition; related: ListColumn[] | null;
  targets: string[]; linkedFrom: string[]; open?: PartPanel; settings: boolean;
}
interface OtherPart { key: string; type: PartKind; list: string; title: string; definition: ViewDefinition | null }

/** "Pano ekle" ve parça formu: seçilen görünümün içeriği parçaya kopyalanır (S-16 A); başlık boşsa tablonun adı. */
export function PartDialog({ tabId, part, others, onSave, onClose }: {
  tabId: number; part: FormPart | null; others: OtherPart[]; onSave(form: PartForm): void; onClose(): void;
}) {
  const groups = useTables();
  const [kind, setKind] = useState<PartKind>(part?.type ?? "Tablo");
  const [list, setList] = useState(part?.list ?? "");
  const [choice, setChoice] = useState(part ? OWN : "");
  const [title, setTitle] = useState(part?.title ?? "");
  const [targets, setTargets] = useState<string[] | null>(part ? part.targets : null);
  const [views, setViews] = useState<{ list: string; data: ViewsResponse; columns: ListColumn[]; pivot?: unknown } | null>(null);
  const lists = useMemo(() => new Map((groups ?? []).flatMap((g) => g.lists).map((l) => [l.name, l])), [groups]);
  const picked = lists.get(list);
  useEffect(() => {   // Gantt'a geçince Gantt'ı olmayan tablo düşer
    if (kind === "Gantt" && picked && !picked.gantt) setList("");
  }, [kind, picked]);
  useEffect(() => {
    if (!list) { setViews(null); return undefined; }
    const ctrl = new AbortController();
    const api = listApi(list);
    Promise.all([api.views(ctrl.signal), api.columns(ctrl.signal)])
      .then(([data, cols]) => setViews({ list, data, columns: cols.columns, pivot: cols.standard_pivot }))
      .catch(() => { if (!ctrl.signal.aborted) setViews(null); });
    return () => ctrl.abort();
  }, [list]);
  const ready = views && views.list === list ? views : null;
  const own = Boolean(part && list === part.list);
  // Türe uyan görünümler; başta "Yeni görünüm", düzenlenen parçada ardından "Parçanın görünümü"
  const viewOptions = useMemo(() => {
    if (!ready) return [];
    const standard = ready.data.standard?.definition ?? toDefinition(standardState(ready.columns, ready.pivot));
    const all = [
      ...(ready.data.presets?.length ? ready.data.presets.map((p) => ({ value: `p:${p.name}`, label: p.title, definition: p.definition }))
        : [{ value: "std", label: T.standard, definition: standard }]),
      ...ready.data.views.map((v) => ({ value: `v:${v.id}`, label: v.name, definition: v.definition })),
    ];
    return [{ value: NEW, label: T.newView, definition: null as ViewDefinition | null },
            ...(own && (kind === part!.type || suits(kind, part!.definition)) ? [{ value: OWN, label: T.ownView, definition: part!.definition }] : []),
            ...all.filter((o) => suits(kind, o.definition))];
  }, [ready, kind, own, part]);
  // Seçim listede değilse (tür ya da tablo değişti): düzenlenen parçada kendi görünümü, yoksa uyan ilk görünüm, o da yoksa "Yeni görünüm"
  const current = viewOptions.some((o) => o.value === choice) ? choice : viewOptions.some((o) => o.value === OWN) ? OWN : viewOptions[1]?.value ?? NEW;
  const definition = (): ViewDefinition | null => {
    if (!ready) return null;
    if (current === NEW) {
      const base = toDefinition(standardState(ready.columns, null));
      return { ...base, chart: null, pivot: null, gantt: null, cards: undefined };
    }
    return viewOptions.find((o) => o.value === current)?.definition ?? null;
  };
  const def = ready ? definition() : null;
  const defKey = JSON.stringify([kind, list, current, def?.chart?.x, def?.chart?.split, def?.pivot?.rows, def?.pivot?.columns, def?.gantt?.axes?.map((a) => a.source)]);

  // Bağlar: bu parçanın seçimi hangi parçaları süzebilir; yeni parçada hangi mevcut parçaların seçimi bu parçayı süzebilir
  const candidate = part?.key ?? CANDIDATE;
  const myKeys = useMemo(() => (picked ? selectKeys(kind, list, def) : []), [defKey, Boolean(picked)]);  // eslint-disable-line react-hooks/exhaustive-deps
  const [links, setLinks] = useState<{ key: string; selects: FilterMapResponse["selects"] } | null>(null);
  useEffect(() => {
    if (!picked || !ready || !others.length) { setLinks(null); return undefined; }
    const keys: SelectKey[] = [...myKeys, ...others.flatMap((o) => selectKeys(o.type, o.list, o.definition))];
    const unique = keys.filter((k, i) => keys.findIndex((x) => x.list === k.list && x.field === k.field) === i);
    const ctrl = new AbortController();
    dashboardApi.filterMap(tabId, { parts: [...others.map((o) => ({ key: o.key, list: o.list })), { key: candidate, list }], filters: [], selects: unique }, ctrl.signal)
      .then((r) => setLinks({ key: defKey, selects: r.selects }))
      .catch(() => { if (!ctrl.signal.aborted) setLinks({ key: defKey, selects: [] }); });
    return () => ctrl.abort();
  }, [defKey, Boolean(ready)]);  // eslint-disable-line react-hooks/exhaustive-deps
  const known = links && links.key === defKey ? links : null;
  const linkTo = (key: string) => (known ? linkOf(myKeys, known.selects, key) : { ok: false });
  useEffect(() => {   // yeni parçada bağı olan parçalar işaretli gelir
    if (!part && known && targets === null) setTargets(others.filter((o) => linkTo(o.key).ok).map((o) => o.key));
  }, [known]);  // eslint-disable-line react-hooks/exhaustive-deps
  const changeKind = (k: PartKind) => { setKind(k); if (!part) setTargets(null); };
  const changeList = (l: string) => { setList(l); if (!part) setTargets(null); };
  const changeView = (v: string) => { setChoice(v); if (!part) setTargets(null); };

  const fallback = picked ? picked.title : "";
  const submit = (settings: boolean) => {
    if (!picked || !def) return;
    const linkedFrom = !part && known ? others.filter((o) => linkOf(selectKeys(o.type, o.list, o.definition), known.selects, candidate).ok).map((o) => o.key) : [];
    const keepRelated = current === OWN;
    onSave({
      type: kind, list, list_title: picked.title, title: title.trim() || fallback, definition: JSON.parse(JSON.stringify(def)) as ViewDefinition,
      related: keepRelated ? null : ready?.data.related_columns ?? [], targets: (targets ?? []).filter((k) => linkTo(k).ok || part?.targets.includes(k)),
      linkedFrom, ...(current === NEW ? { open: PANEL_OF[kind] } : {}), settings: settings || current === NEW,
    });
  };
  const reasonOf = (r: string | undefined) => (r === "noSelect" ? T.noSelect(kind) : r ?? T.noLink);
  return (
    <Dialog title={part ? T.partTitle : T.addTitle} onClose={onClose} onSubmit={() => submit(false)} submitLabel={part ? T.save : T.addSubmit}
            submitDisabled={!picked || !ready} busy={groups === null}
            extraActions={<Button variant="secondary" onClick={() => submit(true)} disabled={!picked || !ready}>{T.viewSettings}</Button>}>
      <FormGroup title={T.partGroup}>
        <Segment<PartKind> label={T.kind} value={kind} options={PART_KINDS.map((k) => ({ value: k, label: k }))} onChange={changeKind} />
        <SelectField label={T.table} value={list} onChange={changeList}
                     options={tableOptions(groups ?? [], (l) => kind !== "Gantt" || Boolean(l.gantt))} />
        <SelectField label={T.view} value={ready ? current : ""} onChange={changeView} disabled={!ready}
                     options={ready ? viewOptions.map(({ value, label }) => ({ value, label })) : [{ value: "", label: T.choose }]} />
        <TextField label={T.title} value={title} onChange={setTitle} placeholder={fallback} maxLength={100} />
      </FormGroup>
      {kind !== "Özet kartlar" && others.length > 0 && (
        <FormGroup title={T.targetsGroup}>
          <div className="sc-dash-targets">
            {others.map((o) => {
              const link = linkTo(o.key);
              const box = (
                <Checkbox label={o.title} checked={(targets ?? []).includes(o.key)} disabled={!link.ok}
                          onChange={(on) => setTargets((cur) => (on ? [...(cur ?? []), o.key] : (cur ?? []).filter((k) => k !== o.key)))} />
              );
              return <div key={o.key}>{link.ok || !known ? box : <Tooltip content={reasonOf(link.reason)} focusable>{box}</Tooltip>}</div>;
            })}
          </div>
        </FormGroup>
      )}
    </Dialog>
  );
}

export interface NewFilter { table: string; field: string; list: string; label: string; column: ListColumn }

/** "Filtre alanı": tablo ve alanı (ortak alan seçici; ilişkili alanlar dahil). */
export function FilterFieldDialog({ taken, onAdd, onClose }: { taken: readonly string[]; onAdd(f: NewFilter): void; onClose(): void }) {
  const groups = useTables();
  const [list, setList] = useState("");
  const [cols, setCols] = useState<{ list: string; columns: ListColumn[]; relations: RelationHeading[] } | null>(null);
  const [field, setField] = useState<ListColumn | null>(null);
  const lists = useMemo(() => new Map((groups ?? []).flatMap((g) => g.lists).map((l) => [l.name, l])), [groups]);
  const picked = lists.get(list);
  useEffect(() => {
    setField(null);
    if (!list) { setCols(null); return undefined; }
    const ctrl = new AbortController();
    listApi(list).columns(ctrl.signal)
      .then((r) => setCols({ list, columns: r.columns.filter((c) => !c.compare), relations: r.relations ?? [] }))
      .catch(() => { if (!ctrl.signal.aborted) setCols(null); });
    return () => ctrl.abort();
  }, [list]);
  const ready = cols && cols.list === list ? cols : null;
  const dup = Boolean(picked && field && taken.includes(`${picked.table}|${field.field}`));
  return (
    <Dialog title={T.filterTitle} onClose={onClose} submitLabel={T.addSubmit} submitDisabled={!picked || !field || dup}
            submitReason={dup ? T.duplicate : undefined} busy={groups === null}
            onSubmit={() => { if (picked && field && !dup) onAdd({ table: picked.table, field: field.field, list, label: field.label, column: field }); }}>
      <SelectField label={T.table} value={list} onChange={setList} options={tableOptions(groups ?? [], () => true)} />
      <FieldSelect label={T.field} value={field?.label ?? ""} columns={ready?.columns ?? []} relations={ready?.relations ?? []} disabled={!ready}
                   loadRelated={(path: string): Promise<RelatedCatalog> => listApi(list).related(path)} onPick={setField} />
    </Dialog>
  );
}
