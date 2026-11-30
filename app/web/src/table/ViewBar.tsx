// Kayıtlı görünüm (U-9, K-89): seçici (görünür etiketsiz, ekran okuyucu adı "Görünüm"), "⋯" menüsü (Kaydet, Farklı
// kaydet, Varsayılan yap, Sil) ve hemen yanında "Sıralamayı temizle" ikonu (1.6 demosu). Kaydedilmemiş değişiklik "⋯" düğmesinin köşesinde indigo noktayla gösterilir.
// Görünümler veritabanında; kullanıcı A-36 gereği şimdilik user_id ile. Açılışta kullanıcının varsayılanı uygulanır, yoksa Standart: şirket Standart'ı varsa o (K-162).
// Standart'ı yalnız System owner ve Admin kaydeder ya da ürün hâline döndürür (sunucunun `can_edit_standard` bilgisi).
// Kapsamlı görünümler (K-208, ör. Gantt ekranı): aynı listenin görünümleri ayrı anahtarda; Standart'ın Gantt'ı hazır ayardır.
import { ArrowUpDown, Settings } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { GanttConfig } from "../ui/gantt/ganttModel";

import { ApiError } from "../api/client";
import { tr } from "../i18n/tr";
import { Checkbox, ConfirmDialog, Dialog, TextField } from "../ui";
import { useFloating } from "../ui/popover";
import { mergeColumns } from "./related";
import { listApi, type ListColumn, type SavedView, type StandardView, type ViewDefinition } from "./types";
import { fromDefinition, isDirty, standardState, type TableState, toDefinition } from "./viewState";

const T = tr.table;

export interface Views {
  ready: boolean;
  error: string | null;
  views: SavedView[];
  defaultId: number | null;
  currentId: number | null;
  baseline: ViewDefinition | null;
  warnings: string[];
  /** Şirket Standart'ı var mı; kullanıcı Standart'ı kaydedebilir mi (K-162). */
  companyStandard: boolean;
  canEditStandard: boolean;
  select(id: number | null): void;
  save(state: TableState): Promise<void>;
  saveAs(state: TableState, name: string, shared: boolean): Promise<void>;
  remove(): Promise<void>;
  toggleDefault(): Promise<void>;
  resetStandard(): Promise<void>;
  dismissWarnings(): void;
}

/** Görünümleri okur, açılışta varsayılanı uygular; seçim ve kayıt işlemleri tablo durumunu (apply) günceller. */
export function useViews(list: string, userId: number, columns: ListColumn[] | null,
                         apply: (s: TableState) => void, related: ListColumn[] = [], onRelated?: (columns: ListColumn[]) => void,
                         standardPivot?: unknown, standardGantt?: GanttConfig | null, viewScope?: string): Views {
  const api = useMemo(() => listApi(list, viewScope), [list, viewScope]);
  const [views, setViews] = useState<SavedView[]>([]);
  const [defaultId, setDefaultId] = useState<number | null>(null);
  const [currentId, setCurrentId] = useState<number | null>(null);
  const [baseline, setBaseline] = useState<ViewDefinition | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [standard, setStandard] = useState<StandardView | null>(null);
  const [canEditStandard, setCanEditStandard] = useState(false);
  const applyRef = useRef(apply);
  applyRef.current = apply;
  const standardRef = useRef<StandardView | null>(null);
  // Tanınan ilişkili kolonlar (K-182): görünümlerden ve bu oturumda panelden gelenler; görünüm uygulanırken tablonun kolonlarına eklenir.
  // Bağımlılık değildir: ilişkili alan eklemek görünümleri yeniden okutmaz.
  const relatedRef = useRef(related);
  relatedRef.current = mergeColumns(relatedRef.current, related);
  const onRelatedRef = useRef(onRelated);
  onRelatedRef.current = onRelated;

  const use = useCallback((view: SavedView | null) => {
    if (!columns) return;
    const company = standardRef.current;
    const known = mergeColumns(columns, relatedRef.current);
    // ürünün Standart'ı: dönem tablosunda liste tanımındaki pivotla (K-184)
    const state = view ? fromDefinition(view.definition, known) : company ? fromDefinition(company.definition, known) : standardState(columns, standardPivot, standardGantt);
    applyRef.current(state);
    setCurrentId(view?.id ?? null);
    setBaseline(toDefinition(state));
    setWarnings(view ? view.warnings : company?.warnings ?? []);
  }, [columns, standardPivot, standardGantt]);
  const setCompany = (s: StandardView | null) => {
    standardRef.current = s;
    setStandard(s);
  };

  useEffect(() => {
    if (!columns) return;
    const ctrl = new AbortController();
    api.views(ctrl.signal)
      .then((r) => {
        setViews(r.views);
        setDefaultId(r.default_view_id);
        standardRef.current = r.standard ?? null;
        setStandard(r.standard ?? null);
        setCanEditStandard(Boolean(r.can_edit_standard));
        if (r.related_columns?.length) {
          relatedRef.current = mergeColumns(relatedRef.current, r.related_columns);
          onRelatedRef.current?.(r.related_columns);
        }
        use(r.views.find((v) => v.id === r.default_view_id) ?? null);
        setReady(true);
      })
      .catch(() => {
        if (ctrl.signal.aborted) return;
        setError(T.viewsError);
        use(null);
        setReady(true);
      });
    return () => ctrl.abort();
  }, [api, userId, columns, use]);

  const current = views.find((v) => v.id === currentId) ?? null;
  return {
    ready, error, views, defaultId, currentId, baseline, warnings, companyStandard: standard !== null, canEditStandard,
    select: (id) => use(views.find((v) => v.id === id) ?? null),
    async save(state) {
      if (!current) {
        if (!canEditStandard) return;
        setCompany(await api.saveStandard(toDefinition(state)));  // şirket Standart'ı (K-162)
        setBaseline(toDefinition(state));
        return;
      }
      const saved = await api.updateView(current.id, { definition: toDefinition(state) });
      setViews((vs) => vs.map((v) => (v.id === saved.id ? saved : v)));
      setBaseline(toDefinition(state));
    },
    async saveAs(state, name, shared) {
      const saved = await api.createView({ name, is_shared: shared, definition: toDefinition(state) });
      setViews((vs) => [...vs, saved].sort((a, b) => a.name.localeCompare(b.name, "tr")));
      setCurrentId(saved.id);
      setBaseline(toDefinition(state));
      setWarnings([]);
    },
    async remove() {
      if (!current) return;
      await api.deleteView(current.id);
      setViews((vs) => vs.filter((v) => v.id !== current.id));
      if (defaultId === current.id) setDefaultId(null);
      use(null);
    },
    async toggleDefault() {
      const next = defaultId === currentId ? null : currentId;
      await api.setDefaultView(next);
      setDefaultId(next);
    },
    async resetStandard() {
      await api.resetStandard();
      setCompany(null);
      if (currentId === null) use(null);
    },
    dismissWarnings: () => setWarnings([]),
  };
}

/** Şeridin sağ yarısı (K-173): görünüm seçici, Sıralamayı temizle, aradaki tablo düğmeleri (children: Grupla, Alanlar, Excel'e aktar) ve en sonda
 *  ⚙ Tablo ayarları (görünüm işleri; 9.3'te Grafik). Kaydedilmemiş değişiklikte ⚙'nin köşesinde nokta. */
export function ViewBar({ views, state, onClearSort, children, multi, totals, pivot, gantt }: {
  views: Views; state: TableState; onClearSort(): void; children?: ReactNode;
  /** ⚙ menüsünde "Çoklu seçim" (K-171): seçim kutusu kolonunu açar ya da kapatır. */
  multi?: { on: boolean; toggle(): void };
  /** ⚙ menüsünde "Toplam satırı göster" (K-210): görünümle saklanır. */
  totals?: { on: boolean; toggle(): void };
  /** ⚙ menüsünde "Pivot görünümü" (K-183); pivot açıkken "Pivot ayarları" paneli açar. */
  pivot?: { on: boolean; toggle(): void; openPanel(): void };
  /** ⚙ menüsünde "Gantt görünümü" (K-208; pivottaki gibi); Gantt açıkken "Gantt ayarları" paneli açar. */
  gantt?: { on: boolean; toggle(): void; openPanel(): void };
}) {
  const [confirm, setConfirm] = useState<{ kind: "switch"; id: number | null } | { kind: "delete" } | { kind: "reset" } | null>(null);
  const [saveAs, setSaveAs] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const menuPopRef = useRef<HTMLDivElement>(null);
  useFloating(menuPopRef, menuButtonRef, menuOpen);
  const current = views.views.find((v) => v.id === views.currentId) ?? null;
  const dirty = views.baseline ? isDirty(state, views.baseline) : false;

  useEffect(() => {
    if (!menuOpen) return;
    const close = (e: Event) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !menuRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [menuOpen]);

  const choose = (raw: string) => {
    const id = raw ? Number(raw) : null;
    if (dirty) setConfirm({ kind: "switch", id });
    else views.select(id);
  };
  const label = (v: SavedView) => `${v.name}${v.id === views.defaultId ? ` ${T.defaultMark}` : ""}`;  // yalnız ad; varsayılan "Ad *" (K-171)

  const owner = Boolean(current?.is_owner);
  const isDefault = views.defaultId === views.currentId;
  // Nesne bağlamı (K-100): başkasının görünümü salt okunur; Kaydet ve Sil pasif, nedeni araç ipucunda.
  const notOwner = current && !owner ? tr.authz.viewOwnerOnly : undefined;
  // Standart (K-162): System owner ve Admin kaydeder; öteki rollerde nedeni ipucunda.
  const canSave = owner || (!current && views.canEditStandard);
  const saveReason = notOwner ?? (!current && !views.canEditStandard ? tr.authz.standardOnlyAdmins : undefined);
  const items: { label: string; disabled: boolean; strong?: boolean; reason?: string; run(): void }[] = [
    { label: T.save, disabled: !(dirty && canSave), strong: dirty && canSave, reason: saveReason, run: () => views.save(state) },
    { label: T.saveAs, disabled: false, run: () => setSaveAs(true) },
    { label: isDefault && current ? T.removeDefault : T.makeDefault, disabled: isDefault && !current, run: () => views.toggleDefault() },
    { label: T.deleteView, disabled: !owner, reason: notOwner, run: () => setConfirm({ kind: "delete" }) },
    ...(!current && views.canEditStandard
      ? [{ label: T.resetStandard, disabled: !views.companyStandard, reason: views.companyStandard ? undefined : T.noCompanyStandard, run: () => setConfirm({ kind: "reset" }) }]
      : []),
  ];

  return (
    <div className="sc-viewbar">
      <select className="sc-input sc-select sc-viewbar-select" aria-label={T.view} value={views.currentId ?? ""}
              onChange={(e) => choose(e.target.value)}>
        <option value="">{T.standard}{views.defaultId === null ? ` ${T.defaultMark}` : ""}</option>
        {views.views.map((v) => <option key={v.id} value={v.id}>{label(v)}</option>)}
      </select>
      <button type="button" className="sc-tool-btn" aria-label={T.clearSort} title={T.clearSort}
              disabled={state.sort.length === 0} onClick={onClearSort}><ArrowUpDown aria-hidden="true" /></button>
      {children}
      <div className="sc-table-anchor sc-viewbar-anchor" ref={menuRef}>
        <button type="button" className="sc-tool-btn" ref={menuButtonRef} aria-label={T.viewMenu} aria-haspopup="menu"
                aria-expanded={menuOpen} title={dirty ? `${T.viewMenu} · ${T.unsaved}` : T.viewMenu} onClick={() => setMenuOpen((o) => !o)}>
          <Settings aria-hidden="true" />
        </button>
        {dirty && <span className="sc-viewbar-dot" role="img" aria-label={T.unsaved} title={T.unsaved} />}
        {menuOpen && (
          <div ref={menuPopRef} className="sc-table-pop sc-popmenu sc-viewbar-menu sc-floating" role="menu" aria-label={T.viewMenu}>
            {items.map((it) => (
              <button key={it.label} type="button" role="menuitem" disabled={it.disabled} title={it.reason}
                      className={`sc-popmenu-item${it.strong ? " is-strong" : ""}`}
                      onClick={() => { setMenuOpen(false); it.run(); }}>{it.label}</button>
            ))}
            {multi && (
              <>
                <div role="separator" className="sc-popmenu-sep" />
                <button type="button" role="menuitemcheckbox" aria-checked={multi.on} className="sc-popmenu-item sc-popmenu-check"
                        onClick={() => { setMenuOpen(false); multi.toggle(); }}>
                  <span>{T.multiSelect}</span><span className="sc-popmenu-mark" aria-hidden="true">{multi.on ? "✓" : ""}</span>
                </button>
              </>
            )}
            {totals && (
              <>
                {!multi && <div role="separator" className="sc-popmenu-sep" />}
                <button type="button" role="menuitemcheckbox" aria-checked={totals.on} className="sc-popmenu-item sc-popmenu-check"
                        onClick={() => { setMenuOpen(false); totals.toggle(); }}>
                  <span>{T.totalsRow}</span><span className="sc-popmenu-mark" aria-hidden="true">{totals.on ? "✓" : ""}</span>
                </button>
              </>
            )}
            {pivot && (
              <>
                <div role="separator" className="sc-popmenu-sep" />
                <button type="button" role="menuitemcheckbox" aria-checked={pivot.on} className="sc-popmenu-item sc-popmenu-check"
                        onClick={() => { setMenuOpen(false); pivot.toggle(); }}>
                  <span>{tr.pivot.view}</span><span className="sc-popmenu-mark" aria-hidden="true">{pivot.on ? "✓" : ""}</span>
                </button>
                {pivot.on && (
                  <button type="button" role="menuitem" className="sc-popmenu-item" onClick={() => { setMenuOpen(false); pivot.openPanel(); }}>
                    {tr.pivot.settings}
                  </button>
                )}
              </>
            )}
            {gantt && (
              <>
                <div role="separator" className="sc-popmenu-sep" />
                <button type="button" role="menuitemcheckbox" aria-checked={gantt.on} className="sc-popmenu-item sc-popmenu-check"
                        onClick={() => { setMenuOpen(false); gantt.toggle(); }}>
                  <span>{tr.gantt.view}</span><span className="sc-popmenu-mark" aria-hidden="true">{gantt.on ? "✓" : ""}</span>
                </button>
                {gantt.on && (
                  <button type="button" role="menuitem" className="sc-popmenu-item" onClick={() => { setMenuOpen(false); gantt.openPanel(); }}>
                    {tr.gantt.settings}
                  </button>
                )}
              </>
            )}
          </div>
        )}
      </div>
      {saveAs && <SaveAsDialog onClose={() => setSaveAs(false)} onSave={(name, shared) => views.saveAs(state, name, shared)} />}
      {confirm?.kind === "switch" && (
        <ConfirmDialog title={T.switchTitle} message={T.switchMessage} confirmLabel={T.switchConfirm}
                       onCancel={() => setConfirm(null)}
                       onConfirm={() => { views.select(confirm.id); setConfirm(null); }} />
      )}
      {confirm?.kind === "reset" && (
        <ConfirmDialog title={T.resetStandard} message={T.resetStandardMessage} confirmLabel={T.resetStandard} danger
                       onCancel={() => setConfirm(null)}
                       onConfirm={() => { setConfirm(null); void views.resetStandard(); }} />
      )}
      {confirm?.kind === "delete" && current && (
        <ConfirmDialog title={T.deleteTitle} message={T.deleteMessage(current.name)} confirmLabel={T.deleteView} danger
                       onCancel={() => setConfirm(null)}
                       onConfirm={() => { setConfirm(null); views.remove(); }} />
      )}
    </div>
  );
}

function SaveAsDialog({ onClose, onSave }: { onClose(): void; onSave(name: string, shared: boolean): Promise<void> }) {
  const [name, setName] = useState("");
  const [shared, setShared] = useState(false);
  const [error, setError] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!name.trim()) return;
    setBusy(true);
    try {
      await onSave(name.trim(), shared);
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
      setBusy(false);
    }
  };
  return (
    <Dialog title={T.saveAs} onClose={onClose} onSubmit={submit} submitLabel={T.save} busy={busy}>
      <TextField label={T.viewName} value={name} onChange={(v) => { setName(v); setError(undefined); }} required
                 maxLength={100} error={error} />
      <Checkbox label={T.shared} checked={shared} onChange={setShared} />
    </Dialog>
  );
}
