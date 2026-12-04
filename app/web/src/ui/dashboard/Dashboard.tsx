// Pano (8.4A, K-224; docs/12 "Pano"): Pano sekmesinin içi. 12 kolonlu ızgarada standart bileşenlerden parçalar (ortak tablonun parça kipi), ortak
// filtre kutusu (parçaların üstünde, pano genişliğinde), çapraz süzme (bir parçadaki seçim seçilen parçaları süzer) ve düzenleme kipi (fonksiyon 105).
// Sayfa bütün olarak kayar (U-22 istisnası); tablo ve pivot parçaları kendi içinde kayar. Bilgi şeridi yok (K-218). Panoda detay paneli ve başka
// ekrana geçiş yoktur; kendi penceresinde açılan komutlar (Pegging zinciri, Üretim akışı) sağ tıkta kalır.
import { FunnelX, Plus, Settings, X } from "lucide-react";
import { type KeyboardEvent as ReactKeyboardEvent, type PointerEvent as ReactPointerEvent, type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, emitNotice } from "../../api/client";
import { useMe } from "../../auth/AuthContext";
import { can } from "../../auth/permissions";
import { tr } from "../../i18n/tr";
import { type SharedValue, userPrefs } from "../../prefs";
import { useShell } from "../../shell/ShellContext";
import { DataTable } from "../../table/DataTable";
import { FilterMenu } from "../../table/filters";
import type { PivotTarget } from "../../table/PivotGrid";
import type { ListColumn, ListFilter, ListValue, Row, ViewDefinition } from "../../table/types";
import type { ScreenTab } from "../../tabs/screenTabs";
import { useTabsMenu } from "../../tabs/TabsMenu";
import { Alert, Button, Tooltip } from "..";
import { OTHER_KEY } from "../chart/chartModel";
import type { GanttSelection } from "../gantt/GanttWorkspace";
import { GanttWorkspace } from "../gantt/GanttWorkspace";
import { useFloating } from "../popover";
import { MenuItem, RowPopMenu } from "../PopMenu";
import {
  appliedCount, chosen, type CrossCond, crossFilters, crossText, dashboardApi, type DashboardResponse, effective, fieldKey, type FilterMapResponse,
  type MapEntry, notApplied, type Route, selectionText, selectKeys, type SharedField, sharedFilters,
} from "./dashboardApi";
import { FilterFieldDialog, type NewFilter, PartDialog, type PartForm } from "./DashboardDialogs";
import { bottom, type Item, moved, placeNew, type Rect, resized, settle } from "./grid";
import { usePartCommands } from "./partCommands";
import type { PartKind, PartPanel, PartPick } from "./partMode";

const T = tr.dashboard;
const ROW_FALLBACK_PX = 76;

/** Panodaki parça (kayıtlı ya da taslak): `key` panoda tekil istemci anahtarı (kayıtta saklanır); `targets` seçimiyle filtrelediği parçalar;
 *  `paths` ortak filtre alanlarının seçilen yolları. */
export interface BoardPart extends Rect {
  key: string;
  type: PartKind;
  list: string;
  list_title: string;
  title: string;
  readable: boolean;
  gone: boolean;
  definition: ViewDefinition | null;
  related: ListColumn[];
  targets: string[];
  paths: Record<string, Route>;
}
export type BoardFilter = Pick<SharedField, "table" | "field" | "list" | "label" | "column">;

const fromServer = (r: DashboardResponse): BoardPart[] => r.parts.map((p) => ({
  key: p.board?.key ?? `p${p.id}`, type: p.type, list: p.list, list_title: p.list_title ?? p.list, title: p.title, x: p.x, y: p.y, w: p.w, h: p.h,
  readable: p.readable, gone: !p.readable && p.warnings.length > 0, definition: p.definition, related: p.related_columns,
  targets: p.board?.targets ?? [], paths: p.board?.paths ?? {},
}));

/** Görünür alana girince true olur ve öyle kalır (parça tembel yüklenir). IntersectionObserver yoksa hemen. */
function useSeen<T extends Element>(): [React.RefObject<T | null>, boolean] {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(() => typeof IntersectionObserver === "undefined");
  useEffect(() => {
    if (seen || !ref.current) return undefined;
    const io = new IntersectionObserver((entries) => { if (entries.some((e) => e.isIntersecting)) setSeen(true); }, { rootMargin: "200px" });
    io.observe(ref.current);
    return () => io.disconnect();
  }, [seen]);
  return [ref, seen];
}

type Form = { mode: "new" } | { mode: "edit"; key: string };

export function Dashboard({ tab, lead, end, compact = false }: { tab: ScreenTab; lead: ReactNode; end?: ReactNode; compact?: boolean }) {
  const { userId } = useShell();
  const me = useMe();
  const tabsMenu = useTabsMenu();
  const tabId = tab.id ?? 0;
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<BoardPart[]>([]);
  const [draftFilters, setDraftFilters] = useState<BoardFilter[]>([]);
  const [version, setVersion] = useState(0);   // kayıt ya da vazgeçince parçalar yeniden kurulur
  const [settingsKey, setSettingsKey] = useState<string | null>(null);
  const [openPanel, setOpenPanel] = useState<{ key: string; panel: PartPanel } | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [addingFilter, setAddingFilter] = useState(false);
  const [saving, setSaving] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuBtn = useRef<HTMLButtonElement>(null);
  const counter = useRef(0);
  const reveal = useRef<string | null>(null);
  const [selection, setSelection] = useState<Record<string, SharedValue>>(() => userPrefs(userId).dashboardFilters(tabId));
  // Çapraz süzme: parça anahtarı → seçimin koşulları (geçici; saklanmaz). ✕ ile kalkınca parça yeniden kurulur (seçim işareti de kalkar).
  const [picks, setPicks] = useState<Record<string, CrossCond[]>>({});
  const [resets, setResets] = useState<Record<string, number>>({});

  useEffect(() => {
    const ctrl = new AbortController();
    dashboardApi.get(tabId, ctrl.signal)
      .then((r) => { setData(r); setError(null); })
      .catch((e: unknown) => { if (!ctrl.signal.aborted) setError(e instanceof ApiError ? e.message : T.loadFailed); });
    return () => ctrl.abort();
  }, [tabId, attempt]);

  const saved = useMemo(() => (data ? fromServer(data) : []), [data]);
  const savedFilters: BoardFilter[] = data?.filters ?? [];
  const parts = editing ? draft : saved;
  const fields = editing ? draftFilters : savedFilters;
  const canEdit = Boolean(data?.can_edit && me && can(me, 105, "write"));

  // Parça × ortak filtre ve çapraz süzmenin seçim alanları × parça eşlemesi (sunucudan; düzenleme kipinde taslak için de)
  const selects = useMemo(() => {
    const all = parts.flatMap((p) => selectKeys(p.type, p.list, p.definition));
    return all.filter((k, i) => all.findIndex((x) => x.list === k.list && x.field === k.field) === i);
  }, [parts]);
  const mapKey = JSON.stringify([parts.map((p) => [p.key, p.list]), fields.map((f) => [f.table, f.field]), selects]);
  const [map, setMap] = useState<{ key: string; byPart: Record<string, MapEntry[]>; selects: FilterMapResponse["selects"] }>({ key: "", byPart: {}, selects: [] });
  useEffect(() => {
    if (!data || !parts.length || (!fields.length && !selects.length)) { setMap({ key: mapKey, byPart: {}, selects: [] }); return undefined; }
    const ctrl = new AbortController();
    dashboardApi.filterMap(tabId, { parts: parts.map((p) => ({ key: p.key, list: p.list })), filters: fields.map((f) => ({ table: f.table, field: f.field })), selects },
                           ctrl.signal)
      .then((r) => setMap({ key: mapKey, byPart: Object.fromEntries(r.parts.map((p) => [p.key, p.filters])), selects: r.selects ?? [] }))
      .catch(() => undefined);
    return () => ctrl.abort();
  }, [mapKey, Boolean(data)]);  // eslint-disable-line react-hooks/exhaustive-deps
  const byPart = map.key === mapKey ? map.byPart : {};
  const mapSelects = map.key === mapKey ? map.selects : [];

  const choose = (f: BoardFilter, v: SharedValue | null) => {
    setSelection((cur) => {
      const next = { ...cur };
      if (v && chosen(v)) next[fieldKey(f)] = v;
      else delete next[fieldKey(f)];
      userPrefs(userId).setDashboardFilters(tabId, next);
      return next;
    });
  };
  const onPick = useCallback((key: string, conds: CrossCond[]) => setPicks((cur) => {
    if (!conds.length && !cur[key]) return cur;
    const next = { ...cur };
    if (conds.length) next[key] = conds;
    else delete next[key];
    return next;
  }), []);
  const clearPick = (key: string) => {
    setPicks((cur) => { const next = { ...cur }; delete next[key]; return next; });
    setResets((cur) => ({ ...cur, [key]: (cur[key] ?? 0) + 1 }));
  };

  // --- düzenleme kipi ---
  const reset = () => { setSettingsKey(null); setOpenPanel(null); setPicks({}); setForm(null); };
  const startEdit = () => {
    setDraft(saved.map((p) => ({ ...p })));
    setDraftFilters(savedFilters.map((f) => ({ ...f })));
    reset();
    setEditing(true);
  };
  const cancel = () => {
    setEditing(false);
    reset();
    setVersion((v) => v + 1);
  };
  const save = async () => {
    setSaving(true);
    try {
      const kept = draft.filter((p) => p.definition);
      const keys = new Set(kept.map((p) => p.key));
      const body = {
        parts: kept.map((p) => ({ type: p.type, list: p.list, title: p.title.trim() || p.list_title, x: p.x, y: p.y, w: p.w, h: p.h, definition: p.definition!,
                                  board: { key: p.key, targets: p.targets.filter((k) => keys.has(k) && k !== p.key),
                                           paths: Object.fromEntries(Object.entries(p.paths).filter(([k]) => draftFilters.some((f) => fieldKey(f) === k))) } })),
        filters: draftFilters.map((f) => ({ table: f.table, field: f.field })),
      };
      const r = await dashboardApi.save(tabId, body);
      setData(r);
      setEditing(false);
      reset();
      setVersion((v) => v + 1);
      emitNotice(T.saved);
    } catch (e) {
      emitNotice(T.saveFailed(e instanceof ApiError ? e.message : String(e)));
    } finally {
      setSaving(false);
    }
  };
  const newKey = () => {
    const taken = new Set(draft.map((p) => p.key));
    let key = "";
    do { counter.current += 1; key = `n${counter.current}`; } while (taken.has(key));
    return key;
  };
  const applyForm = (f: PartForm) => {
    if (form?.mode === "edit") {
      const key = form.key;
      setDraft((cur) => cur.map((p) => {
        if (p.key !== key) return p;
        const replaced = f.related !== null;   // başka görünüm seçildi: içerik yenisiyle değişir, parça yeniden kurulur
        return { ...p, type: f.type, list: f.list, list_title: f.list_title, title: f.title, definition: f.definition,
                 related: f.related ?? p.related, targets: f.targets, ...(replaced || f.list !== p.list ? { paths: {} } : {}) };
      }));
      if (f.related !== null || f.open) setVersion((v) => v + 1);
      if (f.open) setOpenPanel({ key, panel: f.open });
      setSettingsKey(f.settings ? key : null);
    } else {
      const key = newKey();
      setDraft((cur) => [
        ...cur.map((p) => (f.linkedFrom.includes(p.key) ? { ...p, targets: [...p.targets, key] } : p)),
        { key, ...placeNew(cur, f.type === "Özet kartlar"), type: f.type, list: f.list, list_title: f.list_title, title: f.title,
          readable: true, gone: false, definition: f.definition, related: f.related ?? [], targets: f.targets, paths: {} },
      ]);
      if (f.open) setOpenPanel({ key, panel: f.open });
      setSettingsKey(f.settings ? key : null);
      reveal.current = key;
    }
    setForm(null);
  };
  const addFilter = (f: NewFilter) => {
    setDraftFilters((cur) => [...cur, { table: f.table, field: f.field, list: f.list, label: f.label, column: f.column }]);
    setAddingFilter(false);
  };
  const place = useCallback((key: string, rect: Rect) => setDraft((cur) => {
    const items: Item[] = cur.map((p) => ({ key: p.key, x: p.x, y: p.y, w: p.w, h: p.h }));
    const done = new Map(settle(items, key, rect).map((it) => [it.key, it]));
    return cur.map((p) => ({ ...p, ...done.get(p.key)! }));
  }), []);
  const removePart = (key: string) => setDraft((cur) => {
    const rest = cur.filter((p) => p.key !== key).map((p) => (p.targets.includes(key) ? { ...p, targets: p.targets.filter((k) => k !== key) } : p));
    if (!rest.length) return rest;
    const first = rest[0];
    const done = new Map(settle(rest, first.key, first).map((it) => [it.key, it]));
    return rest.map((p) => ({ ...p, ...done.get(p.key)! }));
  });
  const setDefinition = useCallback((key: string, definition: ViewDefinition) =>
    setDraft((cur) => cur.map((p) => (p.key === key ? { ...p, definition } : p))), []);
  const setRoute = (key: string, f: BoardFilter, route: Route) =>
    setDraft((cur) => cur.map((p) => (p.key === key ? { ...p, paths: { ...p.paths, [fieldKey(f)]: route } } : p)));

  useEffect(() => {   // yeni parça görünür alana kayar
    if (!reveal.current) return;
    const el = document.querySelector(`[data-part="${reveal.current}"]`);
    reveal.current = null;
    (el as HTMLElement | null)?.scrollIntoView?.({ block: "nearest" });
  }, [draft.length]);

  if (error) return (
    <div className="sc-table sc-board">
      <Toolbar compact={compact} lead={lead} end={end} />
      <Alert tone="error" title={T.loadFailed}>{error} <Button size="sm" onClick={() => setAttempt((n) => n + 1)}>{tr.table.retry}</Button></Alert>
    </div>
  );
  if (!data) return <div className="sc-table sc-board"><Toolbar compact={compact} lead={lead} end={end} /><p className="sc-muted">{T.loading}</p></div>;

  const keys = parts.map((p) => p.key);
  const menuItems = [...(canEdit ? [{ label: T.edit, run: startEdit }] : []), ...(tabsMenu ? [{ label: tr.screenTabs.menu, run: () => tabsMenu.open() }] : [])];
  const main = editing ? <>{lead}<Button variant="secondary" icon={Plus} onClick={() => setForm({ mode: "new" })}>{T.add}</Button></> : lead;
  const tools = editing ? (
    <>
      <Button onClick={cancel} disabled={saving}>{T.cancel}</Button>
      <Button variant="primary" onClick={() => void save()} busy={saving}>{T.save}</Button>
      {end}
    </>
  ) : (
    <>
      {menuItems.length > 0 && (
        <button type="button" ref={menuBtn} className="sc-tool-btn" aria-label={tr.table.viewMenu} title={tr.table.viewMenu} aria-haspopup="menu"
                aria-expanded={menuOpen} onClick={() => setMenuOpen((v) => !v)}><Settings aria-hidden="true" /></button>
      )}
      {end}
    </>
  );
  const crossChips = parts.filter((p) => picks[p.key]?.length);
  const showBox = editing || fields.length > 0 || crossChips.length > 0;
  // Parçanın değerleri: alanı taşıyan (uygulanan) parçalar, seçilen yolla
  const valueParts = (i: number) => parts.flatMap((p) => {
    const e = effective(byPart[p.key]?.[i], p.paths[fieldKey(fields[i])]);
    return e && e.status !== "uygulanmaz" && e.field && p.readable && p.definition
      ? [{ list: p.list, field: e.field, ...(e.path ? { path: e.path } : {}), filters: p.definition.filters }] : [];
  });
  const formPart = form?.mode === "edit" ? parts.find((p) => p.key === form.key) ?? null : null;

  return (
    <div className="sc-table sc-board">
      <Toolbar compact={compact} lead={main} end={tools} />
      <div className="sc-dash-scroll" data-testid="dashboard-scroll">
        {showBox && (
          <section className="sc-dash-filters" aria-label={T.filterBox} data-testid="dashboard-filters">
            {editing ? fields.map((f, i) => (
              <span key={fieldKey(f)} className="sc-chip-filter" data-testid="dashboard-filter-chip">
                <span className="sc-chip-filter-text">{T.filterChip(f.label, appliedCount(byPart, keys, i), parts.length)}</span>
                <button type="button" className="sc-chip-filter-x" aria-label={T.removeFilter(f.label)} title={T.removeFilter(f.label)}
                        onClick={() => setDraftFilters((cur) => cur.filter((x) => fieldKey(x) !== fieldKey(f)))}><X aria-hidden="true" /></button>
              </span>
            )) : fields.map((f, i) => (
              <SharedFilterControl key={fieldKey(f)} field={f} value={selection[fieldKey(f)]} onChange={(v) => choose(f, v)}
                                   loadValues={(search, signal) => dashboardApi.values(tabId, { search, parts: valueParts(i) }, signal)} />
            ))}
            {!editing && crossChips.map((p) => (
              <span key={p.key} className="sc-chip-filter" data-testid="dashboard-cross-chip">
                <span className="sc-chip-filter-text">{crossText(picks[p.key])}</span>
                <button type="button" className="sc-chip-filter-x" aria-label={T.crossClear(crossText(picks[p.key]))} title={T.crossClear(crossText(picks[p.key]))}
                        onClick={() => clearPick(p.key)}><X aria-hidden="true" /></button>
              </span>
            ))}
            {editing && (
              <Button variant="secondary" size="sm" icon={Plus} onClick={() => setAddingFilter(true)} disabled={draftFilters.length >= 8}>{T.addFilter}</Button>
            )}
          </section>
        )}
        {parts.length === 0 ? (
          <div className="sc-board-empty"><p className="sc-muted">{editing ? T.emptyEdit : T.empty}</p></div>
        ) : (
          <Grid parts={parts} editing={editing} onPlace={place}
                body={(p) => (
                  <PartBody key={`${editing ? "e" : "v"}${version}:${p.key}:${resets[p.key] ?? 0}`} part={p} editing={editing} settings={editing && settingsKey === p.key}
                            open={openPanel?.key === p.key ? openPanel.panel : undefined}
                            filters={[...sharedFilters(byPart[p.key], fields, selection, p.paths), ...crossFilters(p.key, parts, picks, mapSelects)]}
                            onDefinition={setDefinition} onPick={editing ? undefined : onPick} onCloseSettings={() => setSettingsKey(null)} />
                )}
                chrome={(p) => ({
                  missing: editing ? [] : notApplied(byPart[p.key], fields, selection),
                  applies: editing ? fields.map((f, i) => ({ field: f, entry: effective(byPart[p.key]?.[i], p.paths[fieldKey(f)]), raw: byPart[p.key]?.[i] })) : [],
                  onRoute: (f, route) => setRoute(p.key, f, route),
                  onSettings: () => setForm({ mode: "edit", key: p.key }), settingsOn: settingsKey === p.key,
                  onRemove: () => removePart(p.key),
                })} />
        )}
      </div>
      {menuOpen && menuBtn.current && (
        <RowPopMenu label={tr.table.viewMenu} anchor={menuBtn.current} onClose={() => setMenuOpen(false)}>
          {menuItems.map((it) => <MenuItem key={it.label} label={it.label} state={{ allowed: true }} onClick={() => { setMenuOpen(false); it.run(); }} />)}
        </RowPopMenu>
      )}
      {form && (
        <PartDialog tabId={tabId} onClose={() => setForm(null)} onSave={applyForm}
                    part={formPart ? { key: formPart.key, type: formPart.type, list: formPart.list, list_title: formPart.list_title, title: formPart.title,
                                       definition: formPart.definition, targets: formPart.targets } : null}
                    others={parts.filter((p) => p.key !== formPart?.key).map((p) => ({ key: p.key, type: p.type, list: p.list, title: p.title, definition: p.definition }))} />
      )}
      {addingFilter && <FilterFieldDialog taken={draftFilters.map(fieldKey)} onAdd={addFilter} onClose={() => setAddingFilter(false)} />}
    </div>
  );
}

function Toolbar({ compact, lead, end }: { compact: boolean; lead: ReactNode; end?: ReactNode }) {
  return (
    <div className={`sc-table-toolbar${compact ? " sc-table-toolbar--compact" : ""}`}>
      <div className="sc-table-toolbar-main">{lead}</div>
      <div className="sc-table-tools">{end}</div>
    </div>
  );
}

interface Applies { field: BoardFilter; entry: MapEntry | undefined; raw: MapEntry | undefined }
interface PartChrome {
  missing: string[]; applies: Applies[]; onRoute(f: BoardFilter, route: Route): void; onSettings(): void; settingsOn: boolean; onRemove(): void;
}

/** Düzenleme kipinde parçanın ortak filtre satırı: her alan nasıl uygulanır (doğrudan · yol · uygulanmaz); birden çok yol varsa yol listeden seçilir. */
function AppliesLine({ applies, onRoute }: { applies: Applies[]; onRoute(f: BoardFilter, route: Route): void }) {
  if (!applies.length) return null;
  return (
    <div className="sc-dash-applies" data-testid="dashboard-applies">
      {applies.map(({ field, entry, raw }) => {
        const label = field.label;
        if (!entry) return <span key={fieldKey(field)} className="sc-dash-apply sc-muted">{label}: …</span>;
        if (entry.status === "uygulanmaz") return (
          <Tooltip key={fieldKey(field)} content={entry.reason} focusable>
            <span className="sc-dash-apply sc-muted">{T.applies(label, T.none)}</span>
          </Tooltip>
        );
        if (entry.status === "doğrudan" || !raw?.choices || raw.choices.length < 2) return (
          <span key={fieldKey(field)} className="sc-dash-apply">{T.applies(label, entry.status === "doğrudan" ? T.direct : entry.text ?? "")}</span>
        );
        const index = Math.max(0, raw.choices.findIndex((c) => c.text === entry.text));
        return (
          <label key={fieldKey(field)} className="sc-dash-apply">
            <span>{label}:</span>
            <select className="sc-input sc-select" aria-label={T.pathOf(label)} value={String(index)}
                    onChange={(e) => { const c = raw.choices![Number(e.target.value)]; onRoute(field, { field: c.field, path: c.path ?? null }); }}>
              {raw.choices.map((c, i) => <option key={c.text + i} value={String(i)}>{c.text}</option>)}
            </select>
          </label>
        );
      })}
    </div>
  );
}

/** 12 kolonlu ızgara; düzenleme kipinde başlıktan sürükleyerek taşıma, sağ alt köşeden boyutlandırma, ok tuşlarıyla taşıma ve boyutlandırma. */
function Grid({ parts, editing, onPlace, body, chrome }: {
  parts: BoardPart[]; editing: boolean; onPlace(key: string, rect: Rect): void; body(p: BoardPart): ReactNode; chrome(p: BoardPart): PartChrome;
}) {
  const grid = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<{ key: string; rect: Rect } | null>(null);
  const live = useRef<{ key: string; mode: "move" | "resize"; sx: number; sy: number; start: Rect; rect: Rect } | null>(null);
  const cell = () => {
    const el = grid.current;
    if (!el) return { cw: 1, rh: ROW_FALLBACK_PX };
    const st = getComputedStyle(el);
    const gap = parseFloat(st.columnGap) || 0;
    const row = parseFloat(st.gridAutoRows) || ROW_FALLBACK_PX;
    return { cw: (el.getBoundingClientRect().width + gap) / 12 || 1, rh: row + (parseFloat(st.rowGap) || 0) };
  };
  useEffect(() => {
    if (!drag) return undefined;
    const move = (e: PointerEvent) => {
      const d = live.current;
      if (!d) return;
      const { cw, rh } = cell();
      const dx = Math.round((e.clientX - d.sx) / cw);
      const dy = Math.round((e.clientY - d.sy) / rh);
      d.rect = d.mode === "move" ? moved(d.start, dx, dy) : resized(d.start, dx, dy);
      setDrag({ key: d.key, rect: d.rect });
    };
    const up = () => {
      const d = live.current;
      live.current = null;
      setDrag(null);
      if (d && (d.rect.x !== d.start.x || d.rect.y !== d.start.y || d.rect.w !== d.start.w || d.rect.h !== d.start.h)) onPlace(d.key, d.rect);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    return () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
  }, [drag !== null]);  // eslint-disable-line react-hooks/exhaustive-deps
  const begin = (p: BoardPart, mode: "move" | "resize") => (e: ReactPointerEvent) => {
    if (!editing || e.button !== 0 || (mode === "move" && (e.target as HTMLElement).closest("button, select, label"))) return;
    e.preventDefault();
    const start = { x: p.x, y: p.y, w: p.w, h: p.h };
    live.current = { key: p.key, mode, sx: e.clientX, sy: e.clientY, start, rect: start };
    setDrag({ key: p.key, rect: start });
  };
  const onKey = (p: BoardPart) => (e: ReactKeyboardEvent) => {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!editing || !step || e.target !== e.currentTarget) return;
    e.preventDefault();
    const start = { x: p.x, y: p.y, w: p.w, h: p.h };
    onPlace(p.key, e.shiftKey ? resized(start, step[0], step[1]) : moved(start, step[0], step[1]));
  };
  return (
    <div className={`sc-dash-grid${editing ? " is-editing" : ""}`} ref={grid} style={{ gridTemplateRows: `repeat(${bottom(parts)}, var(--dash-row))` }}>
      {parts.map((p) => {
        const r = drag?.key === p.key ? drag.rect : p;
        const c = chrome(p);
        return (
          <section key={p.key} data-part={p.key} className={`sc-dash-part${drag?.key === p.key ? " is-dragging" : ""}`} aria-label={p.title}
                   style={{ gridColumn: `${r.x + 1} / span ${r.w}`, gridRow: `${r.y + 1} / span ${r.h}` }}>
            <header className="sc-dash-head" onPointerDown={begin(p, "move")} tabIndex={editing ? 0 : undefined}
                    aria-label={editing ? T.move(p.title) : undefined} onKeyDown={onKey(p)}>
              {editing
                ? <button type="button" className="sc-dash-title sc-dash-title-btn" title={T.partSettings} onClick={c.onSettings}>{p.title}</button>
                : <span className="sc-dash-title" title={p.title}>{p.title}</span>}
              {editing && <span className="sc-dash-meta sc-num">{T.meta(p.type, p.list_title, r.w, r.h)}</span>}
              {c.missing.length > 0 && (
                <Tooltip content={T.notApplied(c.missing.join(", "))} focusable>
                  <FunnelX className="sc-dash-missing" role="img" aria-label={T.notApplied(c.missing.join(", "))} data-testid="not-applied" />
                </Tooltip>
              )}
              {editing && (
                <span className="sc-dash-actions">
                  <button type="button" className={`sc-tool-btn${c.settingsOn ? " is-on" : ""}`} aria-label={T.partSettings} title={T.partSettings}
                          onClick={c.onSettings}><Settings aria-hidden="true" /></button>
                  <button type="button" className="sc-tool-btn" aria-label={T.remove} title={T.remove} onClick={c.onRemove}><X aria-hidden="true" /></button>
                </span>
              )}
            </header>
            {editing && <AppliesLine applies={c.applies} onRoute={c.onRoute} />}
            {body(p)}
            {editing && <span className="sc-dash-resize" role="presentation" title={T.resize} onPointerDown={begin(p, "resize")} />}
          </section>
        );
      })}
    </div>
  );
}

const plain = (v: unknown): v is ListValue | number => typeof v === "string" || typeof v === "number" || typeof v === "boolean";
const shown = (v: unknown) => (v === true ? "Evet" : v === false ? "Hayır" : String(v));

/** Bir alanın seçilen değerleri koşula: boş değer "boş" olarak; tek değerde değerin kendisi, çok değerde "n değer". */
function cond(list: string, field: string, label: string, raw: readonly unknown[]): CrossCond | null {
  const values = [...new Set(raw.filter(plain))];
  const empty = raw.some((v) => v === null || v === undefined);
  if (!values.length && !empty) return null;
  const n = values.length + (empty ? 1 : 0);
  return { list, field, values, ...(empty ? { empty: true } : {}), label, text: n > 1 ? T.values(n) : values.length ? shown(values[0]) : T.blank };
}

/** Parçanın içeriği: görünür alana girince kurulur; türe göre ortak tablo, Gantt ya da kartlar. Seçim çapraz süzme koşuluna çevrilir. */
function PartBody({ part, editing, settings, open, filters, onDefinition, onPick, onCloseSettings }: {
  part: BoardPart; editing: boolean; settings: boolean; open?: PartPanel; filters: ListFilter[]; onDefinition(key: string, d: ViewDefinition): void;
  onPick?(key: string, conds: CrossCond[]): void; onCloseSettings(): void;
}) {
  const [ref, seen] = useSeen<HTMLDivElement>();
  const { key } = part;
  const columns = useRef<ListColumn[]>([]);
  const labelOf = (field: string) => [...columns.current, ...part.related].find((c) => c.field === field)?.label ?? field;
  const pickRef = useRef(onPick);
  pickRef.current = onPick;
  const emit = (conds: (CrossCond | null)[]) => pickRef.current?.(key, conds.filter((c): c is CrossCond => c !== null));
  const firstField = part.definition?.columns[0]?.field;
  const display = (r: Row) => shown(r[firstField ?? "Code"] ?? r.Code ?? r.Id);
  const onChange = useCallback((d: ViewDefinition) => onDefinition(key, d), [key, onDefinition]);
  const onPartPick = useCallback((p: PartPick) => {
    if (p.kind === "rows") {
      emit([p.rows.length ? { list: part.list, field: "Id", values: p.rows.map((r) => r.Id), label: part.list_title,
                              text: p.rows.length === 1 ? display(p.rows[0]) : T.records(p.rows.length) } : null]);
      return;
    }
    const items = p.pick.items.filter((i) => i.x !== OTHER_KEY && i.p !== OTHER_KEY);
    emit([p.chart.x.bucket ? null : cond(part.list, p.chart.x.field, labelOf(p.chart.x.field), items.map((i) => i.x)),
          p.chart.split ? cond(part.list, p.chart.split, labelOf(p.chart.split), items.map((i) => i.p)) : null]);
  }, [part.list, part.list_title, firstField]);  // eslint-disable-line react-hooks/exhaustive-deps
  const mode = useMemo(() => (part.definition
    ? { kind: part.type, definition: part.definition, related: part.related, editing, settings, onChange: editing ? onChange : undefined,
        onPick: onPick ? onPartPick : undefined, open }
    : null), [part.type, editing, settings, onChange, Boolean(onPick)]);  // eslint-disable-line react-hooks/exhaustive-deps
  const onPivot = (t: PivotTarget) => {
    const axes = part.definition?.pivot;
    const flat = (fields: { field: string; bucket?: unknown }[]) => fields.filter((a) => !a.bucket).map((a) => a.field);
    const rowFields = flat(axes?.rows ?? []).filter((f) => f in t.row);
    const colFields = t.columns ? flat(axes?.columns ?? []) : [];
    emit([...rowFields.map((f) => cond(part.list, f, labelOf(f), [t.row[f]])),
          ...colFields.map((f) => cond(part.list, f, labelOf(f), t.columns!.map((c) => c[f])))]);
  };
  const onGantt = (g: GanttSelection) => {
    if (g.whole || !g.boxes.length) {
      emit([{ list: part.list, field: "Id", values: [g.row.id], label: part.list_title, text: g.row.cells[0]?.title ?? String(g.row.id) }]);
      return;
    }
    const sources = [...new Set(g.boxes.map((b) => b.axis.source))];
    emit(sources.map((src) => {
      const boxes = g.boxes.filter((b) => b.axis.source === src);
      const one = boxes.length === 1 ? [g.row.cells[0]?.title, boxes[0].period?.label].filter(Boolean).join(" · ") : T.boxes(boxes.length);
      return { list: src, field: "Id", values: boxes.map((b) => b.box.id), label: part.title, text: one };
    }));
  };
  const commands = usePartCommands(part.list);
  const close = settings ? (
    <button type="button" className="sc-tool-btn" aria-label={T.closeSettings} title={T.closeSettings} onClick={onCloseSettings}><X aria-hidden="true" /></button>
  ) : undefined;
  let content: ReactNode;
  if (part.gone) content = <Empty text={T.gone} />;
  else if (!part.readable || !mode) content = <Empty text={T.noAccess} />;
  else if (!seen) content = <p className="sc-muted">{T.loading}</p>;
  else if (part.type === "Gantt") content = (
    <GanttWorkspace rowList={part.list} viewScope="gantt" imageTitle={part.title} part={mode} baseFilters={filters} onPick={onPick ? onGantt : undefined}
                    toolbarEnd={close} />
  );
  else content = (
    <DataTable list={part.list} part={mode} baseFilters={filters} compact toolbarEnd={close} cellMenu={commands.cellMenu}
               onColumns={(c) => { columns.current = c; }} pivotSelect={onPick ? onPivot : undefined} />
  );
  return <div className="sc-dash-body" ref={ref}>{content}{commands.element}</div>;
}

function Empty({ text }: { text: string }) {
  return <div className="sc-board-empty"><p className="sc-muted">{text}</p></div>;
}

/** Ortak filtre alanı (kutuda): etiket ve seçim kutusu görünümünde düğme; standart liste filtresini açar (değerler alanı taşıyan parçalardan;
 *  liste boşsa nedeni ipucunda). */
function SharedFilterControl({ field, value, onChange, loadValues }: {
  field: BoardFilter; value: SharedValue | undefined; onChange(v: SharedValue | null): void;
  loadValues(search: string, signal: AbortSignal): Promise<{ values: { value: ListValue | null; count: number }[]; reason?: string }>;
}) {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);
  const pop = useRef<HTMLDivElement>(null);
  useFloating(pop, btn, open);
  useEffect(() => {
    if (!open) return undefined;
    const down = (e: MouseEvent) => { if (!pop.current?.contains(e.target as Node) && !btn.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", down);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", down); document.removeEventListener("keydown", key); };
  }, [open]);
  const column: ListColumn | null = field.column ? { ...field.column, filter: "list", values_from_server: true } : null;
  const current: ListFilter | undefined = chosen(value)
    ? (value.values.length ? { field: field.field, op: "in", values: value.values as ListValue[], ...(value.empty ? { empty: true } : {}) } : { field: field.field, op: "empty" })
    : undefined;
  const text = selectionText(value, { all: T.all, blank: T.blank, values: T.values });
  return (
    <span className="sc-strip-field sc-dash-filter">
      <span>{field.label}</span>
      <button type="button" ref={btn} className={`sc-input sc-select${chosen(value) ? " is-on" : ""}`} aria-haspopup="dialog" aria-expanded={open}
              aria-label={`${field.label}: ${text}`} disabled={!column || !field.list} onClick={() => setOpen((o) => !o)}>{text}</button>
      {open && column && field.list && (
        <div ref={pop} className="sc-table-pop sc-floating" role="dialog" aria-label={T.filterOf(field.label)}>
          <FilterMenu list={field.list} column={column} filter={current} others={[]} loadValues={loadValues}
                      onApply={(f) => {
                        setOpen(false);
                        onChange(f ? { values: (f.op === "in" ? f.values ?? [] : []) as SharedValue["values"], ...(f.op === "empty" || f.empty ? { empty: true } : {}) } : null);
                      }} />
        </div>
      )}
    </span>
  );
}
