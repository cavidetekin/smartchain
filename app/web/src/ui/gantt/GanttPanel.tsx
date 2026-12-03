// Gantt ayar paneli (K-208, docs/12 "Gantt standardı"): grafik ve pivot panelinin düzeni (bölümler kapalı açılır, panelde ayrı Kaydet yok;
// değişiklik görünümü "değişti" yapar, ⚙ › Kaydet / Farklı kaydet). Bölümler: Satır (sütunlar: alan ve alt satır) · Bölmeler · Odak (şeritte görünen
// seçenekler) · Kutu eksenleri (ekle, kaldır; her eksende kaynak, Başlangıç ve Bitiş, dolgu, yükseklik, dizilim, bölme ve genişlik payı (birden çok
// eksende), kutu bilgisi ve alan başına yazı kalınlığı, ipucu, renk, ikonlar, sürükle-bırak izni). Alan seçiciler ortak açılır paneldir (`ui/FieldSelect`:
// kaynağın bütün alanları ve ilişkili alanları, gruplu, aranabilir; formu itmez); koşullar tablodaki koşullu biçimin penceresiyle (aynı işleçler), renkler
// paletten. Alana göre renkte değerlerin renkleri paletten kalıcı atanır. Panelde açıklama metni yoktur.
import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, Plus, X } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useState } from "react";

import { tr } from "../../i18n/tr";
import { SwitchCell } from "../../table/CellEditors";
import { RuleDialog } from "../../table/RuleDialog";
import { RuleIconView } from "../../table/RuleIcon";
import { describeRule, iconColor, RULE_OPS, ruleKind } from "../../table/rules";
import { listApi, type FormatRule, type ListColumn, type RelatedCatalog, type RelationHeading, type RuleCondition } from "../../table/types";
import { ColorPicker } from "../ColorPicker";
import { FieldSelect } from "../FieldSelect";
import { SettingsAside } from "../SettingsAside";
import { Checkbox, NumberField, Segment, SelectField } from "../fields";
import { tokenColor } from "../palette";
import {
  CYCLE, FOCUS_KEYS, type FocusKey, focusName, type GanttAxis, type GanttColor, type GanttIcon, type GanttRule, type GanttSeparator, type GanttSource, type GanttViewConfig, type GanttWeight,
  MAX_AXES, MAX_AXIS_FIELDS, MAX_COLOR_RULES, MAX_ICONS, MAX_ROW_COLUMNS, newAxis,
} from "./ganttModel";

const T = tr.gantt.panel;

interface SourceInfo { columns: ListColumn[]; relations: RelationHeading[] }
const catalogs = new Map<string, Promise<SourceInfo>>();
/** Kaynağın kolonları ve ilişki başlıkları (oturum boyunca bir kez). */
function sourceInfo(source: string): Promise<SourceInfo> {
  let found = catalogs.get(source);
  if (!found) {
    found = listApi(source).columns().then((r) => ({ columns: r.columns, relations: r.relations ?? [] }));
    catalogs.set(source, found);
    found.catch(() => catalogs.delete(source));
  }
  return found;
}

function Section({ id, title, count, open, onToggle, children }: { id: string; title: string; count?: number; open: boolean; onToggle(): void; children: ReactNode }) {
  return (
    <section className="sc-chart-section">
      <h3>
        <button type="button" aria-expanded={open} aria-controls={id} onClick={onToggle}>
          {open ? <ChevronDown aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
          <span>{title}</span>
          {count !== undefined && count > 0 && <span className="sc-chart-count sc-num">{count}</span>}
        </button>
      </h3>
      {open && <div id={id} className="sc-chart-section-body">{children}</div>}
    </section>
  );
}

function Toggle({ label, checked, onToggle }: { label: string; checked: boolean; onToggle(next: boolean): void }) {
  return (
    <div className="sc-field sc-field--inline sc-chart-toggle">
      <span className="sc-field-label">{label}</span>
      <SwitchCell label={label} checked={checked} editable size="md" onToggle={onToggle} />
    </div>
  );
}

const move = <V,>(items: V[], i: number, d: -1 | 1): V[] => {
  const j = i + d;
  if (j < 0 || j >= items.length) return items;
  const next = [...items];
  [next[i], next[j]] = [next[j], next[i]];
  return next;
};
const isNumber = (c: ListColumn) => c.type === "number" || c.type === "integer";

/** Yukarı · aşağı · ✕ düğmeleri. */
function Moves({ name, i, n, onMove, onRemove }: { name: string; i: number; n: number; onMove(d: -1 | 1): void; onRemove(): void }) {
  return (
    <>
      <button type="button" className="sc-tool-btn" aria-label={T.moveUp(name)} title={T.moveUp(name)} disabled={i === 0} onClick={() => onMove(-1)}><ArrowUp aria-hidden="true" /></button>
      <button type="button" className="sc-tool-btn" aria-label={T.moveDown(name)} title={T.moveDown(name)} disabled={i === n - 1} onClick={() => onMove(1)}><ArrowDown aria-hidden="true" /></button>
      <button type="button" className="sc-tool-btn" aria-label={T.removeField(name)} title={T.removeField(name)} onClick={onRemove}><X aria-hidden="true" /></button>
    </>
  );
}

/** Kural penceresinin kuralı: Gantt kuralı alan + koşul + renk (ya da ikon); pencere tablodaki biçimle çalışır. */
type Editing = { kind: "rule" | "icon"; index: number | null; rule: FormatRule };

function AxisBody({ axis, index, sources, info, axes, onChange }: {
  axis: GanttAxis; index: number; sources: readonly GanttSource[]; info: SourceInfo | undefined; axes: number; onChange(next: GanttAxis): void;
}) {
  const [related, setRelated] = useState<ListColumn[]>([]);
  const [editing, setEditing] = useState<Editing | null>(null);
  const columns = useMemo(() => {
    const all = new Map<string, ListColumn>((info?.columns ?? []).map((c) => [c.field, c]));
    related.forEach((c) => all.set(c.field, c));
    return all;
  }, [info, related]);
  const list = [...columns.values()];
  const source = sources.find((s) => s.list === axis.source);
  const dates = source?.dates ?? [];
  const set = (patch: Partial<GanttAxis>) => onChange({ ...axis, ...patch });
  const loadRelated = (path: string): Promise<RelatedCatalog> => listApi(axis.source).related(path);
  const known = (c: ListColumn) => { if (c.related) setRelated((r) => [...r.filter((x) => x.field !== c.field), c]); };
  const used = [...axis.info, ...axis.tip].filter((f) => f.includes("/"));
  const adder = (which: "info" | "tip") => (
    <FieldSelect button label={T.addField} columns={info?.columns ?? []} relations={info?.relations ?? []} loadRelated={loadRelated} used={used}
                 disabled={axis[which].length >= MAX_AXIS_FIELDS} allowed={(c) => !axis[which].includes(c.field)}
                 onPick={(c) => { known(c); set({ [which]: [...axis[which], c.field] } as Partial<GanttAxis>); }} />
  );
  const label = (f: string) => columns.get(f)?.label ?? f;
  const numbers = list.filter(isNumber);
  const color = axis.color;
  const setColor = (next: GanttColor) => set({ color: next });
  const changeColorType = (type: GanttColor["type"]) => {
    const current = color.type === "single" ? color.color : color.type === "rules" ? color.color : tokenColor("indigo-500");
    if (type === "single") setColor({ type, color: current });
    if (type === "field") setColor({ type, field: (list.find((c) => c.filter === "list") ?? list[0])?.field ?? "", map: {} });
    if (type === "rules") setColor({ type, color: current, rules: [] });
  };
  const ruleText = (r: { field: string; condition: RuleCondition }) => describeRule(r, columns);
  const firstField = (prefer: (c: ListColumn) => boolean) => (list.find(prefer) ?? list[0])?.field ?? "";
  const draft = (kind: "rule" | "icon"): Editing => {
    const field = kind === "rule" ? firstField(isNumber) : firstField((c) => c.type === "bool");
    const col = columns.get(field);
    return { kind, index: null, rule: { id: "g", field, enabled: true, condition: { op: col ? RULE_OPS[ruleKind(col)][0] : "always" },
                                        format: kind === "rule" ? { fill: CYCLE[0] } : { icon: "dot" } } };
  };
  const rules = color.type === "rules" ? color.rules : [];
  const weightOf = (f: string): GanttWeight => axis.weights[f] ?? "normal";
  const setWeight = (f: string, w: GanttWeight) => {
    const weights = { ...axis.weights };
    if (w === "normal") delete weights[f]; else weights[f] = w;
    set({ weights });
  };
  const removeInfo = (f: string) => { const weights = { ...axis.weights }; delete weights[f]; set({ info: axis.info.filter((x) => x !== f), weights }); };

  return (
    <div className="sc-chart-series-body">
      <SelectField label={T.source} value={axis.source} options={sources.map((s) => ({ value: s.list, label: s.title }))}
                   onChange={(next) => {
                     if (next === axis.source) return;
                     const src = sources.find((s) => s.list === next);
                     void sourceInfo(next).then((x) => onChange({ ...newAxis(next, x.columns, src?.dates ?? [], axis.pane), width: axis.width }));
                   }} />
      <div className="sc-table-pop-pair">
        <SelectField label={T.start} value={axis.start} options={dates.map((d) => ({ value: d.field, label: d.label }))} onChange={(start) => set({ start })} />
        <SelectField label={T.end} value={axis.end ?? ""} options={[{ value: "", label: T.none }, ...dates.map((d) => ({ value: d.field, label: d.label }))]}
                     onChange={(end) => set({ end: end || null })} />
      </div>
      <Segment<GanttAxis["look"]> label={T.look} value={axis.look} options={[{ value: "box", label: T.looks.box }, { value: "fill", label: T.looks.fill }]}
                                 onChange={(look) => set(look === "fill"
                                   ? { look, fill: axis.fill ?? { field: (numbers.find((c) => c.percent) ?? numbers[0])?.field ?? "", direction: "horizontal" } }
                                   : { look, fill: null })} />
      {axis.look === "fill" && axis.fill && (
        <div className="sc-table-pop-pair">
          <SelectField label={T.fill} value={axis.fill.field} options={numbers.map((c) => ({ value: c.field, label: c.label }))}
                       onChange={(field) => set({ fill: { ...axis.fill!, field } })} />
          <Segment<"horizontal" | "vertical"> label={T.direction} value={axis.fill.direction}
                                             options={[{ value: "horizontal", label: T.directions.horizontal }, { value: "vertical", label: T.directions.vertical }]}
                                             onChange={(direction) => set({ fill: { ...axis.fill!, direction } })} />
        </div>
      )}
      <NumberField label={T.height} value={axis.height} onChange={(n) => n !== null && set({ height: Math.max(12, Math.min(80, Math.round(n))) })} />
      <Segment<GanttAxis["stack"]> label={T.stack} value={axis.stack} options={[{ value: "below", label: T.stacks.below }, { value: "beside", label: T.stacks.beside }]}
                                  onChange={(stack) => set({ stack })} />
      {axes > 1 && (
        <div className="sc-table-pop-pair">
          <NumberField label={T.pane} value={axis.pane} onChange={(n) => n !== null && set({ pane: Math.max(1, Math.min(4, Math.round(n))) })} />
          <NumberField label={T.width} value={axis.width} onChange={(n) => n !== null && set({ width: Math.max(1, Math.min(6, Math.round(n))) })} />
        </div>
      )}
      <div className="sc-field sc-gantt-fields" role="group" aria-label={T.info}>
        <span className="sc-field-label">{T.info}</span>
        {axis.info.length > 0 && (
          <ul className="sc-gantt-chips">
            {axis.info.map((f, i) => (
              <li key={f}>
                <span className="sc-gantt-chip-name" title={label(f)}>{label(f)}</span>
                <Segment<GanttWeight> label={T.weightOf(label(f))} hideLabel value={weightOf(f)} onChange={(w) => setWeight(f, w)}
                                      options={(["bold", "normal", "light"] as const).map((w) => ({ value: w, label: <span title={T.weights[w]} aria-label={T.weights[w]}>{T.weightShort[w]}</span> }))} />
                <Moves name={label(f)} i={i} n={axis.info.length} onMove={(d) => set({ info: move(axis.info, i, d) })} onRemove={() => removeInfo(f)} />
              </li>
            ))}
          </ul>
        )}
        {adder("info")}
        {axis.info.length > 1 && (
          <Segment<GanttSeparator> label={T.separator} value={axis.separator} onChange={(separator) => set({ separator })}
                                  options={[{ value: "dot", label: T.separators.dot }, { value: "slash", label: T.separators.slash }]} />
        )}
        <label className="sc-check">
          <input type="checkbox" checked={axis.empty === "hide"} onChange={(e) => set({ empty: e.target.checked ? "hide" : "show" })} />
          <span>{T.hideEmpty}</span>
        </label>
      </div>
      <div className="sc-field sc-gantt-fields" role="group" aria-label={T.tip}>
        <span className="sc-field-label">{T.tip}</span>
        {axis.tip.length > 0 && (
          <ul className="sc-gantt-chips">
            {axis.tip.map((f, i) => (
              <li key={f}>
                <span className="sc-gantt-chip-name" title={label(f)}>{label(f)}</span>
                <Moves name={label(f)} i={i} n={axis.tip.length} onMove={(d) => set({ tip: move(axis.tip, i, d) })} onRemove={() => set({ tip: axis.tip.filter((x) => x !== f) })} />
              </li>
            ))}
          </ul>
        )}
        {adder("tip")}
      </div>

      <fieldset className="sc-rule-format sc-gantt-color" aria-label={`${T.color}: ${index + 1}`}>
        <legend className="sc-field-label">{T.color}</legend>
        <Segment<GanttColor["type"]> label={T.color} hideLabel value={color.type} onChange={changeColorType}
                                    options={(["single", "field", "rules"] as const).map((t) => ({ value: t, label: T.colorTypes[t] }))} />
        {color.type === "single" && <ColorPicker label={T.color} value={color.color} onChange={(c) => c && setColor({ ...color, color: c })} />}
        {color.type === "field" && (
          <FieldSelect label={T.colorField} value={label(color.field)} columns={info?.columns ?? []} relations={info?.relations ?? []} loadRelated={loadRelated}
                       used={used} onPick={(c) => { known(c); set({ color: { type: "field", field: c.field, map: {} } }); }} />
        )}
        {color.type === "rules" && (
          <div className="sc-field sc-pivot-rules" role="group" aria-label={T.rules}>
            <span className="sc-field-label">{T.rules}</span>
            {rules.length > 0 && (
              <ul className="sc-pivot-rule-list">
                {rules.map((r, i) => {
                  const text = ruleText(r);
                  return (
                    <li key={`${i}-${r.field}`}>
                      <span className="sc-gantt-swatch" style={{ background: r.color }} aria-hidden="true" />
                      <button type="button" className="sc-pivot-rule-text" aria-label={T.editRule(text)} title={T.editRule(text)}
                              onClick={() => setEditing({ kind: "rule", index: i, rule: { id: "g", field: r.field, enabled: true, condition: r.condition, format: { fill: r.color } } })}>{text}</button>
                      <button type="button" className="sc-tool-btn" aria-label={T.moveUp(text)} title={T.moveUp(text)} disabled={i === 0}
                              onClick={() => setColor({ ...color, rules: move(rules, i, -1) })}><ArrowUp aria-hidden="true" /></button>
                      <button type="button" className="sc-tool-btn" aria-label={T.removeRule(text)} title={T.removeRule(text)}
                              onClick={() => setColor({ ...color, rules: rules.filter((_, k) => k !== i) })}><X aria-hidden="true" /></button>
                    </li>
                  );
                })}
              </ul>
            )}
            <button type="button" className="sc-chart-add" disabled={rules.length >= MAX_COLOR_RULES || !list.length} onClick={() => setEditing(draft("rule"))}>
              <Plus aria-hidden="true" />{T.addRule}
            </button>
            <ColorPicker label={T.others} value={color.color} onChange={(c) => c && setColor({ ...color, color: c })} />
          </div>
        )}
      </fieldset>

      <div className="sc-field sc-pivot-rules" role="group" aria-label={T.icons}>
        <span className="sc-field-label">{T.icons}</span>
        {axis.icons.length > 0 && (
          <ul className="sc-pivot-rule-list">
            {axis.icons.map((ic, i) => {
              const text = ruleText(ic);
              return (
                <li key={`${i}-${ic.field}`}>
                  <RuleIconView name={ic.icon} color={ic.color ?? iconColor({ icon: ic.icon })} />
                  <button type="button" className="sc-pivot-rule-text" aria-label={T.editRule(text)} title={T.editRule(text)}
                          onClick={() => setEditing({ kind: "icon", index: i, rule: { id: "g", field: ic.field, enabled: true, condition: ic.condition,
                                                                                       format: { icon: ic.icon, ...(ic.color ? { icon_color: ic.color } : {}) } } })}>{text}</button>
                  <button type="button" className="sc-tool-btn" aria-label={T.removeRule(text)} title={T.removeRule(text)}
                          onClick={() => set({ icons: axis.icons.filter((_, k) => k !== i) })}><X aria-hidden="true" /></button>
                </li>
              );
            })}
          </ul>
        )}
        <button type="button" className="sc-chart-add" disabled={axis.icons.length >= MAX_ICONS || !list.length} onClick={() => setEditing(draft("icon"))}>
          <Plus aria-hidden="true" />{T.addIcon}
        </button>
      </div>
      <Toggle label={T.drag} checked={axis.drag} onToggle={(drag) => set({ drag })} />

      {editing && (
        <RuleDialog rule={editing.rule} isNew={editing.index === null} columns={list} only={editing.kind === "rule" ? "fill" : "icon"}
                    fieldPicker={{ relations: info?.relations ?? [], loadRelated }}
                    onClose={() => setEditing(null)}
                    onSave={(r) => {
                      const col = list.find((c) => c.field === r.field);
                      if (!col && r.field.includes("/")) void listApi(axis.source).related(r.field.split("/").slice(0, -1).join("/"))
                        .then((cat) => { const c = cat.fields.find((x) => x.field === r.field); if (c) known(c); });
                      if (editing.kind === "rule" && color.type === "rules") {
                        const rule: GanttRule = { field: r.field, condition: r.condition, color: r.format.fill ?? CYCLE[0] };
                        setColor({ ...color, rules: editing.index === null ? [...rules, rule] : rules.map((x, k) => (k === editing.index ? rule : x)) });
                      }
                      if (editing.kind === "icon") {
                        const icon: GanttIcon = { icon: r.format.icon ?? "dot", field: r.field, condition: r.condition, ...(r.format.icon_color ? { color: r.format.icon_color } : {}) };
                        set({ icons: editing.index === null ? [...axis.icons, icon] : axis.icons.map((x, k) => (k === editing.index ? icon : x)) });
                      }
                      setEditing(null);
                    }} />
      )}
    </div>
  );
}

export function GanttPanel({ gantt, rowList, rowColumns, sources, onChange, onClose, onRowRelated }: {
  gantt: GanttViewConfig;
  /** Satır tablosu (sütun alanının ilişkili alanları için). */
  rowList: string;
  /** Satır tablosunun bilinen kolonları (kendi kolonları ve tanınan ilişkili alanlar). */
  rowColumns: ListColumn[];
  /** Satır sütununa seçilen ilişkili alan tabloda tanınsın. */
  onRowRelated?(column: ListColumn): void;
  /** Satıra uyan kutu kaynakları. */
  sources: readonly GanttSource[];
  onChange(next: GanttViewConfig): void;
  onClose(): void;
}) {
  // ilk açılışta bütün bölümler ve eksenler kapalı (demo 3)
  const [open, setOpen] = useState({ row: false, panes: false, focus: false, axes: false });
  const [expanded, setExpanded] = useState<number | null>(null);
  const [column, setColumn] = useState<number | null>(null);
  const [infos, setInfos] = useState<Record<string, SourceInfo>>({});
  const sourceKey = [...new Set([rowList, ...gantt.axes.map((a) => a.source), ...sources.map((s) => s.list)])].join(",");
  useEffect(() => {
    let live = true;
    sourceKey.split(",").filter(Boolean).forEach((s) => {
      void sourceInfo(s).then((x) => { if (live) setInfos((m) => (m[s] ? m : { ...m, [s]: x })); }, () => undefined);
    });
    return () => { live = false; };
  }, [sourceKey]);
  const toggle = (k: keyof typeof open) => setOpen((o) => ({ ...o, [k]: !o[k] }));
  const setAxis = (i: number, next: GanttAxis) => onChange({ ...gantt, axes: gantt.axes.map((a, k) => (k === i ? next : a)) });
  const panes = Math.max(...gantt.axes.map((a) => a.pane));
  const titleOf = (source: string) => sources.find((s) => s.list === source)?.title ?? source;
  const fieldLabel = (f: string) => rowColumns.find((c) => c.field === f)?.label ?? f;
  const rowInfo = infos[rowList];
  const rowPick = (i: number, key: "field" | "sub") => (c: ListColumn) => {
    if (c.related) onRowRelated?.(c);
    setCols(cols.map((x, k) => (k === i ? { ...x, [key]: c.field } : x)));
  };
  const cols = gantt.row.columns;
  const setCols = (next: typeof cols) => onChange({ ...gantt, row: { columns: next } });
  const addAxis = () => {
    const src = sources.find((s) => s.list === "plan-capacity-load") ?? sources[0];
    if (!src) return;
    void sourceInfo(src.list).then((x) => {
      onChange({ ...gantt, axes: [...gantt.axes, newAxis(src.list, x.columns, src.dates, Math.min(4, panes + 1))] });
      setExpanded(gantt.axes.length);
    });
  };
  const toggleFocus = (k: FocusKey, on: boolean) => onChange({ ...gantt, focus: FOCUS_KEYS.filter((x) => (x === k ? on : gantt.focus.includes(x))) });

  return (
    <SettingsAside label={tr.gantt.settings} className="sc-pivot-panel sc-gantt-panel">
      <div className="sc-pivot-panel-head">
        <span>{tr.gantt.settings}</span>
        <button type="button" className="sc-tool-btn" aria-label={T.close} title={T.close} onClick={onClose}><X aria-hidden="true" /></button>
      </div>
      <Section id="gantt-row" title={T.row} count={cols.length} open={open.row} onToggle={() => toggle("row")}>
        <ul className="sc-chart-series">
          {cols.map((c, i) => {
            const name = `${T.column(i + 1)} · ${fieldLabel(c.field)}`;
            const isOpen = column === i;
            return (
              <li key={i}>
                <div className="sc-chart-series-head">
                  <button type="button" className="sc-chart-series-name sc-pivot-value-chip" aria-expanded={isOpen} aria-label={name} title={name}
                          onClick={() => setColumn(isOpen ? null : i)}><span>{name}</span></button>
                  <button type="button" className="sc-tool-btn" aria-label={T.moveUp(name)} title={T.moveUp(name)} disabled={i === 0}
                          onClick={() => setCols(move(cols, i, -1))}><ArrowUp aria-hidden="true" /></button>
                  <button type="button" className="sc-tool-btn" aria-label={T.moveDown(name)} title={T.moveDown(name)} disabled={i === cols.length - 1}
                          onClick={() => setCols(move(cols, i, 1))}><ArrowDown aria-hidden="true" /></button>
                  <button type="button" className="sc-tool-btn" aria-label={T.removeColumn(name)} title={T.removeColumn(name)} disabled={cols.length === 1}
                          onClick={() => { setCols(cols.filter((_, k) => k !== i)); setColumn(null); }}><X aria-hidden="true" /></button>
                </div>
                {isOpen && (
                  <div className="sc-chart-series-body">
                    <FieldSelect label={T.columnField} value={fieldLabel(c.field)} columns={rowInfo?.columns ?? rowColumns.filter((x) => !x.related)}
                                 relations={rowInfo?.relations ?? []} loadRelated={(path) => listApi(rowList).related(path)} onPick={rowPick(i, "field")} />
                    <div className="sc-gantt-sub">
                      <FieldSelect label={T.rowSub} value={c.sub ? fieldLabel(c.sub) : T.none} columns={rowInfo?.columns ?? rowColumns.filter((x) => !x.related)}
                                   relations={rowInfo?.relations ?? []} loadRelated={(path) => listApi(rowList).related(path)} onPick={rowPick(i, "sub")} />
                      {c.sub && (
                        <button type="button" className="sc-tool-btn" aria-label={T.removeSub} title={T.removeSub}
                                onClick={() => setCols(cols.map((x, k) => (k === i ? { ...x, sub: null } : x)))}><X aria-hidden="true" /></button>
                      )}
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
        <button type="button" className="sc-chart-add" disabled={cols.length >= MAX_ROW_COLUMNS || !rowColumns.length}
                onClick={() => {
                  const free = (x: ListColumn) => !cols.some((c) => c.field === x.field);
                  // önce ilk sütunun alt satır alanı (ör. kod sütununun yanına ad), sonra metin alanları
                  const next = rowColumns.find((x) => x.field === cols[0]?.sub && free(x)) ?? rowColumns.find((x) => x.type === "text" && !x.manual && free(x))
                    ?? rowColumns.find(free) ?? rowColumns[0];
                  setCols([...cols, { field: next.field, sub: null, width: 10 }]);
                  setColumn(cols.length);
                }}>
          <Plus aria-hidden="true" />{T.addColumn}
        </button>
      </Section>
      <Section id="gantt-panes" title={T.panes} open={open.panes} onToggle={() => toggle("panes")}>
        <Segment<GanttViewConfig["panes"]> label={T.panes} hideLabel value={gantt.panes} onChange={(p) => onChange({ ...gantt, panes: p })}
                                          options={[{ value: "stacked", label: T.stacked }, { value: "side", label: T.side }]} />
      </Section>
      <Section id="gantt-focus" title={T.focus} count={gantt.focus.length} open={open.focus} onToggle={() => toggle("focus")}>
        <div className="sc-gantt-focus" role="group" aria-label={T.focus}>
          {FOCUS_KEYS.map((k) => <Checkbox key={k} label={focusName(k, gantt.axes, sources)} checked={gantt.focus.includes(k)} onChange={(on) => toggleFocus(k, on)} />)}
        </div>
      </Section>
      <Section id="gantt-axes" title={T.axes} count={gantt.axes.length} open={open.axes} onToggle={() => toggle("axes")}>
        <ul className="sc-chart-series">
          {gantt.axes.map((axis, i) => {
            const name = T.axis(i + 1, titleOf(axis.source));
            const isOpen = expanded === i;
            return (
              <li key={i}>
                <div className="sc-chart-series-head">
                  <button type="button" className="sc-chart-series-name sc-pivot-value-chip" aria-expanded={isOpen} aria-label={name} title={name}
                          onClick={() => setExpanded(isOpen ? null : i)}><span>{name}</span></button>
                  <button type="button" className="sc-tool-btn" aria-label={T.removeAxis(name)} title={T.removeAxis(name)} disabled={gantt.axes.length === 1}
                          onClick={() => { onChange({ ...gantt, axes: gantt.axes.filter((_, k) => k !== i) }); setExpanded(null); }}><X aria-hidden="true" /></button>
                </div>
                {isOpen && (
                  <AxisBody axis={axis} index={i} sources={sources} info={infos[axis.source]} axes={gantt.axes.length} onChange={(next) => setAxis(i, next)} />
                )}
              </li>
            );
          })}
        </ul>
        <button type="button" className="sc-chart-add" disabled={gantt.axes.length >= MAX_AXES || !sources.length} onClick={addAxis}>
          <Plus aria-hidden="true" />{T.addAxis}
        </button>
      </Section>
    </SettingsAside>
  );
}
