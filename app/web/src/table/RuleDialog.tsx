// Kural penceresi (U-24, K-95, K-96): alan, koşul (tipe göre; sayı ve tarihte "Değer / Alan", sayı alanı
// karşılaştırmasında "Boşları 0 say"), biçim (zemin, yazı rengi, kalın, ikon ve ikon rengi), önizleme. Yazı rengi
// seçilmezse zemine göre okunur renk kendiliğinden (uyarı yok). Değer girişleri filtre menüsündekilerle aynı ortak alanlar.
// Gantt kuralı (K-208, `only`): koşul aynı, biçim yalnız kutunun rengi ya da yalnız ikon (ikon rengi paletten). `fieldPicker` verilirse alan seçici
// ortak açılır alan seçicidir (`ui/FieldSelect`): kaynağın bütün alanları ve ilişkili alanları, gruplu, aranabilir; pencerenin boyu değişmez.
import { useMemo, useState } from "react";

import { formatDate, formatNumber, formatPercent, percentInput, percentValue, toIsoDate } from "../format";
import { tr } from "../i18n/tr";
import { Checkbox, DateField, Dialog, NumberField, RadioGroup, Segment, SelectField, TextareaField, TextField } from "../ui";
import { ColorPicker } from "../ui/ColorPicker";
import { FieldSelect } from "../ui/FieldSelect";
import { valueLabel } from "./filters";
import { RuledValue, RuleIconView } from "./RuleIcon";
import { canUseFieldRef, cellStyle, iconColor, RULE_OPS, refCandidates, ruleKind } from "./rules";
import { type FormatRule, type ListColumn, type RelatedCatalog, type RelationHeading, RULE_ICONS, type RuleCondition, type RuleFormat, type RuleIcon, type RuleOp } from "./types";

const T = tr.table;

const parseIso = (s: string | undefined) => {
  if (!s) return null;
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
};

/** Koşul tamam mı (Kaydet için): değer girişleri dolu. */
export function conditionReady(col: ListColumn, c: RuleCondition): boolean {
  if (c.op === "empty" || c.op === "always") return true;
  if (c.field_ref !== undefined) return Boolean(c.field_ref);
  if (c.op === "between") return ruleKind(col) === "date" ? Boolean(c.from || c.to) : c.min !== undefined || c.max !== undefined;
  if (c.op === "relative") return typeof c.value === "string";
  if (c.op === "in") return Boolean(c.values?.length);
  if (ruleKind(col) === "text") return typeof c.value === "string" && Boolean(c.value.trim());
  return c.value !== undefined && c.value !== "";
}

export function RuleDialog({ rule, isNew, columns: given, plain, only, fieldPicker, onClose, onSave }: {
  /** Düzenlenen kural ya da yeni kural taslağı (alanı seçili). */
  rule: FormatRule;
  isNew: boolean;
  columns: ListColumn[];
  /** Pivot değerinin kuralı (K-183): yalnız değerle karşılaştırma, ikon yok. */
  plain?: boolean;
  /** Gantt kuralı (K-208): yalnız renk ("fill", kutunun rengi) ya da yalnız ikon. */
  only?: "fill" | "icon";
  /** Alan seçici Alanlar panelinin seçici kipi (ilişkili alanlar dahil); verilmezse açılır liste. */
  fieldPicker?: { relations: RelationHeading[]; loadRelated(path: string): Promise<RelatedCatalog> };
  onClose(): void;
  onSave(rule: FormatRule): void;
}) {
  const [extra, setExtra] = useState<ListColumn[]>([]);
  const columns = useMemo(() => [...given, ...extra.filter((c) => !given.some((g) => g.field === c.field))], [given, extra]);
  const byField = useMemo(() => new Map(columns.map((c) => [c.field, c])), [columns]);
  const [field, setField] = useState(rule.field);
  const col = byField.get(field) ?? columns[0];
  const kind = ruleKind(col);
  const [cond, setCond] = useState<RuleCondition>(rule.condition);
  const [format, setFormat] = useState<RuleFormat>(rule.format);
  const ops = RULE_OPS[kind];
  const op = ops.includes(cond.op) ? cond.op : ops[0];
  const byRef = !plain && cond.field_ref !== undefined && canUseFieldRef(col, op);
  const refs = refCandidates(col, columns);

  const changeField = (f: string, picked?: ListColumn) => {
    const next = picked ?? byField.get(f)!;
    setField(f);
    if (ruleKind(next) !== kind) setCond({ op: RULE_OPS[ruleKind(next)][0] });
    else if (cond.field_ref === f) setCond({ op: cond.op, field_ref: "" });
  };
  const setOp = (o: RuleOp) => setCond(canUseFieldRef(col, o) && cond.field_ref !== undefined ? { op: o, field_ref: cond.field_ref }
    : { op: o, ...(o === "relative" ? { value: "this_week" } : {}) });

  const hasFormat = only === "fill" ? Boolean(format.fill) : only === "icon" ? Boolean(format.icon) : Boolean(format.fill || format.color || format.bold || format.icon);
  const condition: RuleCondition = { ...cond, op };
  const ready = conditionReady(col, condition) && hasFormat;

  const sample = kind === "number" ? (col.percent ? formatPercent(0.05, col.decimals ?? 2) : formatNumber(1234, col.decimals ?? 0)) : kind === "date" ? formatDate(new Date())
    : kind === "bool" ? T.yes : col.label;

  const valueInputs = () => {
    if (op === "empty" || op === "always") return null;  // "Her zaman": değer alanı yok
    if (byRef) {
      return (
        <>
          <SelectField label={T.ruleRefField} value={cond.field_ref ?? ""}
                       onChange={(v) => setCond({ ...cond, op, field_ref: v })}
                       options={[{ value: "", label: "—" }, ...refs.map((c) => ({ value: c.field, label: c.label }))]} />
          {kind === "number" && (  // sayıda boşlar 0 sayılır (varsayılan açık); tarihte boşsa tutmaz (K-95)
            <Checkbox label={T.ruleEmptyAsZero} checked={cond.empty_as_zero !== false}
                      onChange={(on) => setCond({ ...cond, op, empty_as_zero: on })} />
          )}
        </>
      );
    }
    if (kind === "number") {
      const decimals = col.decimals ?? 3;
      // Yüzde gösterimli kolonda giriş yüzde, kuralda saklanan oran (K-113).
      const shown = (v: number | null | undefined) => v == null ? null : col.percent ? percentInput(v) : v;
      const stored = (v: number) => col.percent ? percentValue(v) : v;
      const suffix = col.percent ? " (%)" : "";
      if (op === "between") {
        return (
          <div className="sc-table-pop-pair">
            <NumberField label={T.min + suffix} value={shown(cond.min)} decimals={decimals}
                         onChange={(v) => setCond({ ...cond, op, min: v === null ? undefined : stored(v) })} />
            <NumberField label={T.max + suffix} value={shown(cond.max)} decimals={decimals}
                         onChange={(v) => setCond({ ...cond, op, max: v === null ? undefined : stored(v) })} />
          </div>
        );
      }
      return <NumberField label={T.value + suffix} value={typeof cond.value === "number" ? shown(cond.value) : null} decimals={decimals}
                          onChange={(v) => setCond({ op, ...(v !== null ? { value: stored(v) } : {}) })} />;
    }
    if (kind === "date") {
      if (op === "relative") {
        return <RadioGroup label={T.dateRelative} value={String(cond.value ?? "this_week")} onChange={(v) => setCond({ op, value: v })}
                           options={Object.entries(T.relative).map(([v, label]) => ({ value: v, label }))} />;
      }
      if (op === "between") {
        return (
          <div className="sc-table-pop-pair">
            <DateField label={T.from} value={parseIso(cond.from)}
                       onChange={(d) => setCond({ ...cond, op, from: d ? toIsoDate(d) : undefined })} />
            <DateField label={T.to} value={parseIso(cond.to)}
                       onChange={(d) => setCond({ ...cond, op, to: d ? toIsoDate(d) : undefined })} />
          </div>
        );
      }
      return <DateField label={T.value} value={parseIso(typeof cond.value === "string" ? cond.value : undefined)}
                        onChange={(d) => setCond({ op, ...(d ? { value: toIsoDate(d) } : {}) })} />;
    }
    if (kind === "bool") {
      const values = cond.values ?? [];
      return (
        <div className="sc-rule-values" role="group" aria-label={T.ruleOps.in}>
          {[true, false].map((v) => (
            <Checkbox key={String(v)} label={valueLabel(v)} checked={values.includes(v)}
                      onChange={(on) => setCond({ op, values: on ? [...values, v] : values.filter((x) => x !== v) })} />
          ))}
        </div>
      );
    }
    if (op === "in") {
      return <TextareaField label={T.ruleValues} rows={3} value={(cond.values ?? []).join("\n")}
                            onChange={(t) => setCond({ op, values: t.split("\n").map((s) => s.trim()).filter(Boolean) })} />;
    }
    return <TextField label={T.value} value={typeof cond.value === "string" ? cond.value : ""} autoFocus
                      onChange={(v) => setCond({ op, value: v })} />;
  };

  const opLabel = (o: RuleOp) => (kind === "date" && T.ruleDateOps[o]) || T.ruleOps[o];
  const save = () => {
    if (!ready) return;
    const clean: RuleFormat = {
      ...(format.fill ? { fill: format.fill } : {}), ...(format.color ? { color: format.color } : {}),
      ...(format.bold ? { bold: true } : {}), ...(format.icon ? { icon: format.icon } : {}),
      ...(format.icon && format.icon_color ? { icon_color: format.icon_color } : {}),
      ...(!only && format.fill && format.paint === "badge" ? { paint: "badge" as const } : {}),   // rozet yalnız zeminle (K-211)
    };
    onSave({ ...rule, field, condition, format: clean });
  };

  return (
    <Dialog wide title={isNew ? T.ruleTitleNew : T.ruleTitleEdit} onClose={onClose}
            onSubmit={save} submitLabel={T.ruleSave} submitDisabled={!ready}>
      <div className="sc-rule-grid">
        {fieldPicker ? (
          <FieldSelect label={T.ruleField} value={col.label} columns={given.filter((c) => !c.related)} relations={fieldPicker.relations}
                       loadRelated={fieldPicker.loadRelated}
                       onPick={(c) => { if (c.related) setExtra((x) => [...x.filter((y) => y.field !== c.field), c]); changeField(c.field, c); }} />
        ) : (
          <SelectField label={T.ruleField} value={field} onChange={(f) => changeField(f)}
                       options={columns.map((c) => ({ value: c.field, label: c.label }))} />
        )}
        <SelectField label={T.ruleCondition} value={op} onChange={(v) => setOp(v as RuleOp)}
                     options={ops.map((o) => ({ value: o, label: opLabel(o) }))} />
      </div>
      {!plain && canUseFieldRef(col, op) && (
        <Segment<"value" | "field"> label={T.ruleCompare} value={byRef ? "field" : "value"}
                                    onChange={(m) => setCond(m === "field" ? { op, field_ref: "" } : { op })}
                                    options={[{ value: "value", label: T.ruleCompareValue }, { value: "field", label: T.ruleCompareField }]} />
      )}
      {valueInputs()}

      {only === "fill" && (
        <ColorPicker label={tr.gantt.panel.color} value={format.fill} onChange={(fill) => setFormat({ fill })} />
      )}
      {only === "icon" && (
        <>
          <Segment<RuleIcon> label={T.ruleIcon} value={format.icon ?? RULE_ICONS[0]} onChange={(icon) => setFormat({ ...format, icon })}
                             options={RULE_ICONS.map((i) => ({ value: i, label: <><RuleIconView name={i} color={format.icon_color ?? iconColor({ icon: i })} /><span className="sc-visually-hidden">{T.ruleIcons[i]}</span></> }))} />
          <ColorPicker label={T.ruleIconColor} value={format.icon_color} emptyLabel={T.ruleIconDefault}
                       emptyColor={iconColor({ icon: format.icon ?? RULE_ICONS[0] })} onChange={(icon_color) => setFormat({ ...format, icon_color })} />
        </>
      )}
      {!only && (
      <fieldset className="sc-rule-format">
        <legend className="sc-field-label">{T.ruleFormat}</legend>
        <div className="sc-rule-grid">
          <ColorPicker label={T.ruleFill} value={format.fill} onChange={(fill) => setFormat({ ...format, fill, ...(fill ? {} : { paint: undefined }) })} />
          <ColorPicker label={T.ruleColor} value={format.color} onChange={(color) => setFormat({ ...format, color })} />
        </div>
        <Checkbox label={T.ruleBold} checked={Boolean(format.bold)} onChange={(bold) => setFormat({ ...format, bold })} />
        <Segment<"cell" | "badge"> label={T.rulePaint} value={format.fill && format.paint === "badge" ? "badge" : "cell"}
                                   onChange={(v) => setFormat({ ...format, paint: v === "badge" ? "badge" : undefined })}
                                   options={[{ value: "cell", label: T.rulePaintCell },
                                             { value: "badge", label: <span title={format.fill ? undefined : T.rulePaintNeedsFill}>{T.rulePaintBadge}</span>, disabled: !format.fill }]} />
        {!plain && (
          <Segment<RuleIcon | "none"> label={T.ruleIcon} value={format.icon ?? "none"}
                                      onChange={(v) => setFormat({ ...format, icon: v === "none" ? undefined : v })}
                                      options={[{ value: "none", label: T.ruleNoIcon },
                                                ...RULE_ICONS.map((i) => ({ value: i, label: <><RuleIconView name={i} color={iconColor({ icon: i })} /><span className="sc-visually-hidden">{T.ruleIcons[i]}</span></> }))]} />
        )}
        {!plain && format.icon && (
          <ColorPicker label={T.ruleIconColor} value={format.icon_color} emptyLabel={T.ruleIconDefault}
                       emptyColor={iconColor({ icon: format.icon })} onChange={(icon_color) => setFormat({ ...format, icon_color })} />
        )}
      </fieldset>
      )}

      <div className="sc-field">
        <span className="sc-field-label">{T.rulePreview}</span>
        <div className={`sc-rule-preview${kind === "number" ? " is-num" : ""}`} data-testid="rule-preview" style={cellStyle(format)}>
          <RuledValue format={format} numeric={kind === "number"}>
            <span className={kind === "text" || kind === "bool" ? undefined : "sc-num"}>{sample}</span>
          </RuledValue>
        </div>
      </div>
      {!hasFormat && <p className="sc-muted">{T.ruleNeedsFormat}</p>}
    </Dialog>
  );
}
