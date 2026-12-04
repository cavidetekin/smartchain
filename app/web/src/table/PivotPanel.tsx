// Pivot ayar paneli (K-183, docs/12 "Pivot standardı"): Satırlar · Sütunlar · Değerler · Değerlerin yeri · Toplamlar · Sıralama · Başlık biçimi ·
// Satır başlığı biçimi (K-220).
// Grafik panelinin deseni ve sınıfları; alanlar tutamakla sürüklenir. Alan seçici Alanlar panelinin seçici kipidir (ilişkili alanlar dahil).
import { ChevronDown, ChevronRight, GripVertical, Plus, X } from "lucide-react";
import { type DragEvent, type ReactNode, useState } from "react";

import { tr } from "../i18n/tr";
import { BUCKETS, type ChartBucket } from "../ui/chart/chartModel";
import { Checkbox, NumberField, Segment, SelectField, TextField } from "../ui";
import { ColorPicker } from "../ui/ColorPicker";
import { SwitchCell } from "./CellEditors";
import { FieldPanel } from "./FieldPanel";
import {
  canRule, cleanRowFormat, defaultFn, defaultHeaderTarget, dropOrphans, fitHeaderRules, fnLabel, fnsFor, isAxisField, isCalc, isDate, isNumeric, isOperand, isPivotField, nextValueId, type PivotAxis,
  type PivotBold, type PivotConfig, type PivotFn, type PivotHeaderRule, PIVOT_MAX_AXIS, PIVOT_MAX_DISTINCT, PIVOT_MAX_HEADER_RULES, PIVOT_MAX_RULES, PIVOT_MAX_VALUES, type PivotOp,
  PIVOT_OPS, type PivotRule, type PivotValue, valueDisplay,
  valueLabel, valueName,
} from "./pivotModel";
import { RuleDialog } from "./RuleDialog";
import { SettingsAside } from "../ui/SettingsAside";
import { RuledValue } from "./RuleIcon";
import { cellStyle, describeCondition, describeRule, formatStyle, newRuleId, RULE_OPS, ruleKind } from "./rules";
import type { CalculatedValue, FormatRule, ListColumn, RelatedCatalog, RelationHeading } from "./types";

const T = tr.pivot;
type SectionKey = "rows" | "columns" | "values" | "place" | "totals" | "sort" | "bold" | "header";
/** Satır başlığı kuralının penceredeki "alanı": değer (`v:<id>`) ya da satır alanı (`f:<alan>`). */
const HEADER_VALUE = "v:";
const HEADER_FIELD = "f:";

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

export function PivotPanel({ pivot, columns, baseColumns, relations, usedFields, loadRelated, onRelated, onChange: emit, onClose, periodTable = false, calculated = [], compare = false }: {
  /** Dönem tablosu (K-184): İlk · Son dönem değeri sunulur. */
  periodTable?: boolean;
  /** Hazır hesaplanan değerler (liste tanımından): seçilince işlenenleriyle birlikte eklenir. */
  calculated?: CalculatedValue[];
  /** Karşılaştırma kipi (K-225): "Benzersiz say" karşılaştırılmaz; seçenek soluk, nedeni ipucunda (yeni değer Say ile gelir). */
  compare?: boolean;
  pivot: PivotConfig;
  /** Bilinen bütün kolonlar (tablonun kolonları ve tanınan ilişkili kolonlar): etiket ve tip için. */
  columns: ListColumn[];
  /** Tablonun kendi kolonları: seçicinin üst listesi. */
  baseColumns: ListColumn[];
  relations: RelationHeading[];
  /** İlişkili alan sınırına sayılan alanlar (pivotun alanları ve filtreler). */
  usedFields: string[];
  loadRelated(path: string): Promise<RelatedCatalog>;
  /** Seçilen ilişkili alan tabloya kolon eklenmeden tanınır. */
  onRelated(columns: ListColumn[]): void;
  onChange(next: PivotConfig): void;
  onClose(): void;
}) {
  // Panel açıldığında bölümler kapalı gelir (grafik panelindeki gibi; başlıkta öğe sayısı görünür). Pivot henüz kurulmamışsa Satırlar, Sütunlar
  // ve Değerler açık gelir. Durum panelle yaşar: açılan bölüm panel kapanana kadar açık kalır, hiçbir yerde saklanmaz (K-183).
  const [open, setOpen] = useState<Record<SectionKey, boolean>>(() => {
    const fresh = pivot.rows.length === 0 && pivot.values.length === 0;
    return { rows: fresh, columns: fresh, values: fresh, place: false, totals: false, sort: false, bold: false, header: false };
  });
  // değeri ya da satır alanı çıkan satır başlığı kuralı da çıkar (K-220)
  const onChange = (next: PivotConfig) => emit(fitHeaderRules(next));
  const [adding, setAdding] = useState<"rows" | "columns" | "values" | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [drag, setDrag] = useState<{ list: "rows" | "columns" | "values"; key: string } | null>(null);
  const [ruleEdit, setRuleEdit] = useState<{ value: string; rule: FormatRule; isNew: boolean } | null>(null);
  const [headerEdit, setHeaderEdit] = useState<{ rule: FormatRule; isNew: boolean } | null>(null);
  const byField = new Map(columns.map((c) => [c.field, c]));
  const section = (key: SectionKey) => ({ id: `pivot-${key}`, open: open[key], onToggle: () => setOpen((o) => ({ ...o, [key]: !o[key] })) });
  const axisUsed = new Set([...pivot.rows, ...pivot.columns].map((a) => a.field));
  const distinctCount = pivot.values.filter((v) => v.fn === "distinct").length;

  const pickAxis = (list: "rows" | "columns", col: ListColumn) => {
    if (col.related) onRelated([col]);
    const axis: PivotAxis = { field: col.field, bucket: isDate(col) ? "month" : null };
    onChange({ ...pivot, [list]: [...pivot[list], axis] });
    setAdding(null);
  };
  const pickValue = (col: ListColumn) => {
    if (col.related) onRelated([col]);
    const fn = defaultFn(col) === "distinct" && (compare || distinctCount >= PIVOT_MAX_DISTINCT) ? "count" : defaultFn(col);
    // varsayılan hesaplama ağırlıklı ortalamaysa ağırlık alanı da liste tanımından (K-183)
    const value: PivotValue = { id: nextValueId(pivot.values), field: fn === "count" ? null : col.field, fn, weight: fn === "wavg" ? col.aggregate_weight ?? null : null,
                                decimals: null };
    onChange({ ...pivot, values: [...pivot.values, value] });
    setAdding(null);
  };
  const operands = pivot.values.filter((v) => isOperand(v, byField));
  // Hazır değer: işlenenleri (alan + hesaplama) pivotta yoksa eklenir, sonra hesaplanan değer onlara bağlanır
  const addReady = (c: CalculatedValue) => {
    let values = [...pivot.values];
    const operand = (side: { field: string; fn: string }) => {
      const found = values.find((v) => !isCalc(v) && v.field === side.field && v.fn === side.fn);
      if (found) return found.id;
      const id = nextValueId(values);
      values = [...values, { id, field: side.field, fn: side.fn as PivotFn, weight: null, decimals: null }];
      return id;
    };
    const a = operand(c.a);
    const b = operand(c.b);
    const id = nextValueId(values);
    values = [...values, { id, kind: "calc", field: null, fn: "sum", weight: null, decimals: c.decimals, name: c.name, a, op: c.op, b, percent: c.percent }];
    if (values.length > PIVOT_MAX_VALUES) return;
    onChange({ ...pivot, values });
    setAdding(null);
  };
  const readyUsed = (c: CalculatedValue) => pivot.values.some((v) => isCalc(v) && v.name === c.name);
  const addCalc = () => {
    const id = nextValueId(pivot.values);
    const value: PivotValue = { id, kind: "calc", field: null, fn: "sum", weight: null, decimals: null, name: null,
                                a: operands[0].id, op: "div", b: (operands[1] ?? operands[0]).id, percent: false };
    onChange({ ...pivot, values: [...pivot.values, value] });
    setAdding(null);
    setExpanded(id);
  };
  // Kuralın penceresi tablodaki koşullu biçimlendirmeninkidir: değer, sayı tipinde tek "alan" olarak verilir
  const ruleColumn = (v: PivotValue): ListColumn => {
    const col = byField.get(v.field ?? "");
    const numeric = !isCalc(v) && v.fn !== "count" && v.fn !== "distinct" && isNumeric(col);
    return { ...(col ?? columns[0]), field: v.id, label: valueName(v, byField), type: "number", options: null,
             percent: isCalc(v) ? Boolean(v.percent) : numeric && Boolean(col?.percent),
             decimals: v.decimals ?? (isCalc(v) ? 2 : numeric ? col?.decimals ?? 0 : 0) } as ListColumn;
  };
  const setRules = (id: string, rules: PivotRule[]) => setValue(id, { rules });
  const setAxis = (list: "rows" | "columns", field: string, patch: Partial<PivotAxis>) =>
    onChange({ ...pivot, [list]: pivot[list].map((a) => (a.field === field ? { ...a, ...patch } : a)) });
  const setValue = (id: string, patch: Partial<PivotValue>) =>
    onChange(dropOrphans({ ...pivot, values: pivot.values.map((v) => (v.id === id ? { ...v, ...patch } : v)) }, byField));
  const removeValue = (id: string) =>
    onChange(dropOrphans({ ...pivot, values: pivot.values.filter((v) => v.id !== id), sort: pivot.sort.by === id ? { by: "name", dir: "asc" } : pivot.sort }, byField));
  const drop = (e: DragEvent, list: "rows" | "columns" | "values", target: string) => {
    e.preventDefault();
    if (!drag || drag.list !== list || drag.key === target) return;
    const keyOf = (x: PivotAxis | PivotValue) => ("id" in x ? x.id : x.field);
    const items = [...pivot[list]] as (PivotAxis | PivotValue)[];
    const moved = items.find((x) => keyOf(x) === drag.key)!;
    const rest = items.filter((x) => keyOf(x) !== drag.key);
    rest.splice(rest.findIndex((x) => keyOf(x) === target), 0, moved);
    onChange({ ...pivot, [list]: rest });
    setDrag(null);
  };
  const dragProps = (list: "rows" | "columns" | "values", key: string) => ({
    className: drag?.key === key && drag.list === list ? "is-dragging" : undefined, draggable: true,
    onDragStart: () => setDrag({ list, key }), onDragEnd: () => setDrag(null),
    onDragOver: (e: DragEvent) => { if (drag && drag.list === list && drag.key !== key) e.preventDefault(); },
    onDrop: (e: DragEvent) => drop(e, list, key),
  });

  // Değerin koşullu biçimi: kural satırları (renk örneği, koşul, ✕), "+ Kural ekle", "Toplamlara da uygula"
  const rulesOf = (v: PivotValue) => {
    const rules = v.rules ?? [];
    const col = ruleColumn(v);
    const one = new Map([[col.field, col]]);
    const name = valueName(v, byField);
    return (
      <div className="sc-field sc-pivot-rules" role="group" aria-label={`${T.rules}: ${name}`}>
        <span className="sc-field-label">{T.rules}</span>
        {rules.length > 0 && (
          <ul className="sc-pivot-rule-list">
            {rules.map((r) => {
              const text = describeCondition({ field: col.field, condition: r.condition }, one);
              return (
                <li key={r.id}>
                  <span className="sc-pivot-rule-swatch sc-num" style={cellStyle(r.format)} aria-hidden="true"><RuledValue format={r.format} numeric>12</RuledValue></span>
                  <button type="button" className="sc-pivot-rule-text" aria-label={T.editRule(text)} title={T.editRule(text)}
                          onClick={() => setRuleEdit({ value: v.id, rule: { ...r, field: col.field }, isNew: false })}>{text}</button>
                  <button type="button" className="sc-tool-btn" aria-label={T.removeRule(text)} title={T.removeRule(text)}
                          onClick={() => setRules(v.id, rules.filter((x) => x.id !== r.id))}><X aria-hidden="true" /></button>
                </li>
              );
            })}
          </ul>
        )}
        <button type="button" className="sc-chart-add" disabled={rules.length >= PIVOT_MAX_RULES}
                onClick={() => setRuleEdit({ value: v.id, isNew: true,
                                             rule: { id: newRuleId(rules.map((r) => ({ ...r, field: col.field }))), field: col.field, enabled: true, condition: { op: "gt" }, format: {} } })}>
          <Plus aria-hidden="true" />{T.addRule}
        </button>
        {rules.length > 0 && <Toggle label={T.rulesOnTotals} checked={Boolean(v.rules_on_totals)} onToggle={(on) => setValue(v.id, { rules_on_totals: on })} />}
      </div>
    );
  };

  // Değerin satır biçimi (K-186): zemin, yazı rengi, kalın; renk seçici koşullu biçimdekiyle aynı
  const rowFormatOf = (v: PivotValue) => {
    const f = v.format ?? {};
    const set = (next: typeof f) => setValue(v.id, { format: cleanRowFormat(next) });
    return (
      <fieldset className="sc-rule-format" aria-label={`${T.rowFormat}: ${valueName(v, byField)}`}>
        <legend className="sc-field-label">{T.rowFormat}</legend>
        <div className="sc-rule-grid">
          <ColorPicker label={tr.table.ruleFill} value={f.fill} onChange={(fill) => set({ ...f, fill })} />
          <ColorPicker label={tr.table.ruleColor} value={f.color} onChange={(color) => set({ ...f, color })} />
        </div>
        <Checkbox label={tr.table.ruleBold} checked={Boolean(f.bold)} onChange={(bold) => set({ ...f, bold })} />
      </fieldset>
    );
  };

  // Satır başlığı biçimi (K-220): kuralın penceresi tablodaki koşullu biçimlendirmeninkidir; "Alan" listesinde değerler ve satır alanları
  const headerColumns: ListColumn[] = [
    ...pivot.values.filter((v) => canRule(v, byField)).map((v) => ({ ...ruleColumn(v), field: HEADER_VALUE + v.id })),
    ...pivot.rows.map((a) => byField.get(a.field)).filter((c): c is ListColumn => Boolean(c)).map((c) => ({ ...c, field: HEADER_FIELD + c.field })),
  ];
  const headerByField = new Map(headerColumns.map((c) => [c.field, c]));
  const headerRules = pivot.header_rules ?? [];
  const toEdit = (r: PivotHeaderRule): FormatRule => ({ id: r.id, enabled: r.enabled, condition: r.condition, format: r.format,
                                                         field: r.on === "value" ? HEADER_VALUE + r.value : HEADER_FIELD + r.field });
  const fromEdit = (r: FormatRule, targets?: string[]): PivotHeaderRule => {
    const on = r.field.startsWith(HEADER_VALUE) ? "value" : "field";
    const key = r.field.slice(2);
    return { id: r.id, enabled: r.enabled, on, ...(on === "value" ? { value: key } : { field: key }), ...(targets?.length ? { targets } : {}),
             condition: r.condition, format: cleanRowFormat(r.format) ?? {} };
  };
  // boyanan satır alanları (demo düzeltmesi): satır alanlarının onay kutuları; varsayılan değer kuralında en içteki, satır alanı kuralında kendisi
  const paintRows = (r: FormatRule) => ({
    fields: pivot.rows.map((a) => ({ field: a.field, label: byField.get(a.field)?.label ?? a.field })),
    targets: headerRules.find((x) => x.id === r.id)?.targets,
    fallback: (ruleField: string) => defaultHeaderTarget(ruleField.startsWith(HEADER_VALUE) ? { on: "value" } : { on: "field", field: ruleField.slice(2) }, pivot.rows),
  });
  const setHeaderRules = (rules: PivotHeaderRule[]) => {
    const { header_rules: _h, ...rest } = pivot;
    onChange(rules.length ? { ...rest, header_rules: rules } : rest);
  };
  const setBold = (patch: Partial<PivotBold>) => {
    const bold = { rows: false, columns: false, values: false, ...pivot.bold, ...patch };
    const { bold: _b, ...rest } = pivot;
    onChange(bold.rows || bold.columns || bold.values ? { ...rest, bold } : rest);
  };
  const addHeaderRule = () => {
    const first = headerColumns[0];
    setHeaderEdit({ isNew: true, rule: { id: newRuleId(headerRules.map(toEdit)), field: first.field, enabled: true,
                                         condition: { op: RULE_OPS[ruleKind(first)][0] }, format: {} } });
  };

  const picker = (list: "rows" | "columns" | "values") => adding === list && (
    <FieldPanel columns={baseColumns} visibility={{}} onToggle={() => undefined} onReset={() => undefined} relations={relations} order={usedFields}
                loadRelated={loadRelated} label={list === "values" ? T.addValue : T.addField}
                allowed={(c) => (list === "values" ? isPivotField(c) : isAxisField(c) && !axisUsed.has(c.field))}
                pick={(c) => (list === "values" ? pickValue(c) : pickAxis(list, c))} />
  );
  const axes = (list: "rows" | "columns") => (
    <>
      <ul className="sc-chart-series">
        {pivot[list].map((a) => {
          const col = byField.get(a.field);
          const name = col?.label ?? a.field;
          return (
            <li key={a.field} {...dragProps(list, a.field)}>
              <div className="sc-chart-series-head">
                <GripVertical className="sc-seq-grip" aria-hidden="true" />
                <span className="sc-chart-series-name sc-pivot-chip" title={col?.note ?? name}><span>{name}</span></span>
                {isDate(col) && (
                  <select className="sc-input sc-select sc-pivot-bucket" aria-label={T.bucketOf(name)} value={a.bucket ?? "month"}
                          onChange={(e) => setAxis(list, a.field, { bucket: e.target.value as ChartBucket })}>
                    {BUCKETS.map((b) => <option key={b} value={b}>{tr.chart.buckets[b]}</option>)}
                  </select>
                )}
                <button type="button" className="sc-tool-btn" aria-label={T.remove(name)} title={T.remove(name)}
                        onClick={() => onChange({ ...pivot, [list]: pivot[list].filter((x) => x.field !== a.field) })}><X aria-hidden="true" /></button>
              </div>
            </li>
          );
        })}
      </ul>
      <button type="button" className="sc-chart-add" disabled={pivot[list].length >= PIVOT_MAX_AXIS} aria-expanded={adding === list}
              onClick={() => setAdding(adding === list ? null : list)}><Plus aria-hidden="true" />{T.addField}</button>
      {picker(list)}
    </>
  );

  return (
    <SettingsAside label={T.settings} className="sc-pivot-panel">
      <div className="sc-pivot-panel-head">
        <span>{T.settings}</span>
        <button type="button" className="sc-tool-btn" aria-label={T.closePanel} title={T.closePanel} onClick={onClose}><X aria-hidden="true" /></button>
      </div>
      <Section title={T.rows} count={pivot.rows.length} {...section("rows")}>{axes("rows")}</Section>
      <Section title={T.columns} count={pivot.columns.length} {...section("columns")}>{axes("columns")}</Section>
      <Section title={T.values} count={pivot.values.length} {...section("values")}>
        <ul className="sc-chart-series">
          {pivot.values.map((v) => {
            const col = byField.get(v.field ?? "");
            const name = valueName(v, byField);
            const shown = valueDisplay(v, byField);
            const isOpen = expanded === v.id;
            const fns = v.fn === "count" && !v.field ? (["count"] as PivotFn[]) : fnsFor(col, periodTable);
            return (
              <li key={v.id} {...dragProps("values", v.id)}>
                <div className="sc-chart-series-head">
                  <GripVertical className="sc-seq-grip" aria-hidden="true" />
                  <button type="button" className="sc-chart-series-name sc-pivot-value-chip" aria-expanded={isOpen} aria-label={name} title={shown.full}
                          onClick={() => setExpanded(isOpen ? null : v.id)}>
                    <span>{shown.top}</span>
                    {shown.bottom !== null && <span className="sc-pivot-calc">{shown.bottom}</span>}
                  </button>
                  <button type="button" className="sc-tool-btn" aria-label={T.remove(name)} title={T.remove(name)} onClick={() => removeValue(v.id)}><X aria-hidden="true" /></button>
                </div>
                {isOpen && isCalc(v) && (
                  <div className="sc-chart-series-body">
                    <TextField label={T.valueName} value={v.name ?? ""} maxLength={60} placeholder={T.calcName}
                               onChange={(text) => setValue(v.id, { name: text ? text : null })} />
                    <SelectField label={T.operandA} value={v.a ?? ""} options={operands.map((o) => ({ value: o.id, label: valueName(o, byField) }))}
                                 onChange={(a) => setValue(v.id, { a })} />
                    <Segment<PivotOp> label={T.operation} value={v.op ?? "div"} onChange={(op) => setValue(v.id, { op })}
                                      options={PIVOT_OPS.map((op) => ({ value: op, label: T.ops[op] }))} />
                    <SelectField label={T.operandB} value={v.b ?? ""} options={operands.map((o) => ({ value: o.id, label: valueName(o, byField) }))}
                                 onChange={(b) => setValue(v.id, { b })} />
                    <Segment<"number" | "percent"> label={T.display} value={v.percent ? "percent" : "number"} onChange={(d) => setValue(v.id, { percent: d === "percent" })}
                                                    options={[{ value: "number", label: T.asNumber }, { value: "percent", label: T.asPercent }]} />
                    <NumberField label={T.decimals} value={v.decimals ?? null} onChange={(n) => setValue(v.id, { decimals: n === null ? null : Math.max(0, Math.min(6, Math.round(n))) })} />
                    {rowFormatOf(v)}
                    {rulesOf(v)}
                  </div>
                )}
                {isOpen && !isCalc(v) && (
                  <div className="sc-chart-series-body">
                    <TextField label={T.valueName} value={v.name ?? ""} maxLength={60} placeholder={valueLabel(v, byField)}
                               onChange={(text) => setValue(v.id, { name: text ? text : null })} />
                    <SelectField label={T.calculation} value={v.fn} tip={compare && fns.includes("distinct") ? tr.compare.distinctNoCompare : undefined}
                                 options={fns.map((fn) => ({ value: fn, label: fnLabel(fn, col),
                                                             disabled: fn === "distinct" && v.fn !== "distinct" && (compare || distinctCount >= PIVOT_MAX_DISTINCT) }))}
                                 onChange={(fn) => setValue(v.id, { fn: fn as PivotFn, weight: fn === "wavg" ? v.weight : null })} />
                    {v.fn === "wavg" && (
                      <SelectField label={T.weight} value={v.weight ?? ""}
                                   options={[{ value: "", label: "" }, ...columns.filter((c) => isNumeric(c) && isPivotField(c) && c.field !== v.field).map((c) => ({ value: c.field, label: c.label }))]}
                                   onChange={(weight) => setValue(v.id, { weight: weight || null })} />
                    )}
                    {v.fn !== "count" && v.fn !== "distinct" && (
                      <NumberField label={T.decimals} value={v.decimals ?? null} onChange={(n) => setValue(v.id, { decimals: n === null ? null : Math.max(0, Math.min(6, Math.round(n))) })} />
                    )}
                    {rowFormatOf(v)}
                    {canRule(v, byField) && rulesOf(v)}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
        <button type="button" className="sc-chart-add" disabled={pivot.values.length >= PIVOT_MAX_VALUES} aria-expanded={adding === "values"}
                onClick={() => setAdding(adding === "values" ? null : "values")}><Plus aria-hidden="true" />{T.addValue}</button>
        {adding === "values" && (
          <button type="button" className="sc-table-pick" disabled={pivot.values.some((v) => v.fn === "count")}
                  onClick={() => { onChange({ ...pivot, values: [...pivot.values, { id: nextValueId(pivot.values), field: null, fn: "count", weight: null, decimals: null }] }); setAdding(null); }}>
            {T.fn.count}
          </button>
        )}
        {picker("values")}
        <button type="button" className="sc-chart-add" disabled={pivot.values.length >= PIVOT_MAX_VALUES || operands.length === 0} onClick={addCalc}>
          <Plus aria-hidden="true" />{T.addCalc}
        </button>
        {calculated.length > 0 && (
          <div className="sc-field sc-pivot-ready" role="group" aria-label={T.readyValues}>
            <span className="sc-field-label">{T.readyValues}</span>
            {calculated.map((c) => (
              <button key={c.name} type="button" className="sc-chart-add" aria-label={T.addReady(c.name)} title={T.addReady(c.name)}
                      disabled={readyUsed(c) || pivot.values.length >= PIVOT_MAX_VALUES} onClick={() => addReady(c)}>
                <Plus aria-hidden="true" />{c.name}
              </button>
            ))}
          </div>
        )}
      </Section>
      <Section title={T.valuesOn} {...section("place")}>
        <Segment label={T.valuesOn} hideLabel value={pivot.values_on} onChange={(values_on) => onChange({ ...pivot, values_on })}
                 options={[{ value: "columns", label: T.onColumns }, { value: "rows", label: T.onRows }]} />
      </Section>
      <Section title={T.totals} {...section("totals")}>
        <Toggle label={T.rowTotal} checked={pivot.totals.rows} onToggle={(rows) => onChange({ ...pivot, totals: { ...pivot.totals, rows } })} />
        <Toggle label={T.columnTotal} checked={pivot.totals.columns} onToggle={(cols) => onChange({ ...pivot, totals: { ...pivot.totals, columns: cols } })} />
        <Toggle label={T.subtotals} checked={pivot.totals.subtotals} onToggle={(subtotals) => onChange({ ...pivot, totals: { ...pivot.totals, subtotals } })} />
      </Section>
      <Section title={T.sort} {...section("sort")}>
        <SelectField label={T.sortBy} value={pivot.sort.by}
                     options={[{ value: "name", label: T.sortName }, ...pivot.values.map((v) => ({ value: v.id, label: valueName(v, byField) }))]}
                     onChange={(by) => onChange({ ...pivot, sort: { by, dir: by === "name" ? "asc" : "desc" } })} />
        <Segment label={T.sortDir} hideLabel value={pivot.sort.dir} onChange={(dir) => onChange({ ...pivot, sort: { ...pivot.sort, dir } })}
                 options={[{ value: "asc", label: T.asc }, { value: "desc", label: T.desc }]} />
      </Section>
      <Section title={T.bold} count={[pivot.bold?.rows, pivot.bold?.columns, pivot.bold?.values].filter(Boolean).length} {...section("bold")}>
        <div className="sc-field" role="group" aria-label={T.bold}>
          <Checkbox label={T.boldRows} checked={Boolean(pivot.bold?.rows)} onChange={(rows) => setBold({ rows })} />
          <Checkbox label={T.boldColumns} checked={Boolean(pivot.bold?.columns)} onChange={(cols) => setBold({ columns: cols })} />
          <Checkbox label={T.boldValues} checked={Boolean(pivot.bold?.values)} onChange={(values) => setBold({ values })} />
        </div>
      </Section>
      <Section title={T.headerRules} count={headerRules.length} {...section("header")}>
        <div className="sc-field sc-pivot-rules" role="group" aria-label={T.headerRules}>
          {headerRules.length > 0 && (
            <ul className="sc-pivot-rule-list">
              {headerRules.map((r) => {
                const text = describeRule(toEdit(r), headerByField);
                return (
                  <li key={r.id}>
                    <span className="sc-pivot-rule-swatch" style={formatStyle(r.format)} aria-hidden="true">Aa</span>
                    <button type="button" className="sc-pivot-rule-text" aria-label={T.editRule(text)} title={T.editRule(text)}
                            onClick={() => setHeaderEdit({ rule: toEdit(r), isNew: false })}>{text}</button>
                    <button type="button" className="sc-tool-btn" aria-label={T.removeRule(text)} title={T.removeRule(text)}
                            onClick={() => setHeaderRules(headerRules.filter((x) => x.id !== r.id))}><X aria-hidden="true" /></button>
                  </li>
                );
              })}
            </ul>
          )}
          <button type="button" className="sc-chart-add" disabled={headerRules.length >= PIVOT_MAX_HEADER_RULES || headerColumns.length === 0}
                  onClick={addHeaderRule}>
            <Plus aria-hidden="true" />{T.addRule}
          </button>
        </div>
      </Section>
      {ruleEdit && (() => {
        const v = pivot.values.find((x) => x.id === ruleEdit.value);
        if (!v) return null;
        return (
          <RuleDialog plain rule={ruleEdit.rule} isNew={ruleEdit.isNew} columns={[ruleColumn(v)]} onClose={() => setRuleEdit(null)}
                      onSave={(r) => {
                        const rule: PivotRule = { id: r.id, enabled: true, condition: r.condition, format: r.format };
                        const rules = v.rules ?? [];
                        setRules(v.id, ruleEdit.isNew ? [...rules, rule] : rules.map((x) => (x.id === rule.id ? rule : x)));
                        setRuleEdit(null);
                      }} />
        );
      })()}
      {headerEdit && (
        <RuleDialog plain basic rule={headerEdit.rule} isNew={headerEdit.isNew} columns={headerColumns} onClose={() => setHeaderEdit(null)}
                    paintRows={paintRows(headerEdit.rule)}
                    onSave={(r, targets) => {
                      const rule = fromEdit(r, targets);
                      setHeaderRules(headerEdit.isNew ? [...headerRules, rule] : headerRules.map((x) => (x.id === rule.id ? rule : x)));
                      setHeaderEdit(null);
                    }} />
      )}
    </SettingsAside>
  );
}
