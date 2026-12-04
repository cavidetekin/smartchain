// Kural penceresi (U-24, K-95, K-96): alan, koşul (tipe göre; sayı ve tarihte "Değer / Alan", sayı alanı
// karşılaştırmasında "Boşları 0 say"), biçim (zemin, yazı rengi, kalın, ikon ve ikon rengi), önizleme. Yazı rengi
// seçilmezse zemine göre okunur renk kendiliğinden (uyarı yok). Değer girişleri filtre menüsündekilerle aynı ortak alanlar.
// Gantt kuralı (K-208, `only`): koşul aynı, biçim yalnız kutunun rengi ya da yalnız ikon (ikon rengi paletten). `fieldPicker` verilirse alan seçici
// ortak açılır alan seçicidir (`ui/FieldSelect`): kaynağın bütün alanları ve ilişkili alanları, gruplu, aranabilir; pencerenin boyu değişmez.
// Tablo kuralında (K-219) ayrıca "Koşul alanı" (koşul başka bir alana bakar; ilişkili alan dahil; varsayılan kolonun kendisi) ve "Boyanan: Hücre ·
// Tüm satır" (satır kuralında yalnız zemin, yazı rengi, kalın). `basic`: biçim yalnız zemin, yazı rengi, kalın (pivot satır başlığı kuralı, K-220);
// `paintRows` verilirse Biçim grubunda "Boyanan" satır alanlarının onay kutularıdır (bir ya da birden çok; demo düzeltmesi).
// Form grupları (K-219 demo düzeltmesi; docs/12 "Form grubu"): en üstte "Alan"; Koşul · Biçim · İkon · Önizleme. Gantt kuralı (`only`) gruplu değildir.
import { type ReactNode, useId, useMemo, useState } from "react";

import { formatDate, formatNumber, formatPercent, percentInput, percentValue, toIsoDate } from "../format";
import { tr } from "../i18n/tr";
import { Checkbox, DateField, Dialog, NumberField, RadioGroup, Segment, SelectField, TextareaField, TextField } from "../ui";
import { ColorPicker } from "../ui/ColorPicker";
import { FieldSelect } from "../ui/FieldSelect";
import { FormGroup, FormPair } from "../ui/FormGroup";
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

export function RuleDialog({ rule, isNew, columns: given, plain, only, basic, fieldPicker, conditionFields, paintRows, onClose, onSave }: {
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
  /** Biçim yalnız zemin, yazı rengi, kalın (rozet ve ikon yok; pivot satır başlığı kuralı, K-220). */
  basic?: boolean;
  /** Tablo kuralının "Koşul alanı" seçicisinin ilişkili alanları (K-219); seçilen ilişkili alan kaydedince `onRelated` ile tanıtılır. */
  conditionFields?: { relations: RelationHeading[]; loadRelated(path: string): Promise<RelatedCatalog>; onRelated(column: ListColumn): void };
  /** Pivot satır başlığı kuralının boyanan satır alanları (demo düzeltmesi): seçenekler, kayıtlı seçim ve kuralın alanına göre varsayılan. */
  paintRows?: { fields: { field: string; label: string }[]; targets?: string[]; fallback(ruleField: string): string | undefined };
  onClose(): void;
  /** `targets`: boyanan satır alanları; varsayılan seçiliyse verilmez (yalnız `paintRows` ile). */
  onSave(rule: FormatRule, targets?: string[]): void;
}) {
  const [extra, setExtra] = useState<ListColumn[]>([]);
  const columns = useMemo(() => [...given, ...extra.filter((c) => !given.some((g) => g.field === c.field))], [given, extra]);
  const byField = useMemo(() => new Map(columns.map((c) => [c.field, c])), [columns]);
  const [field, setField] = useState(rule.field);
  const paintId = useId();
  const [painted, setPainted] = useState<string[] | null>(() => (paintRows?.targets?.length ? paintRows.targets : null));   // null: varsayılan
  const col = byField.get(field) ?? columns[0];
  const table = !plain && !only;   // tablo kuralı: koşul alanı ve boyanan (K-219)
  const [condField, setCondField] = useState<string | undefined>(table ? rule.condition_field : undefined);
  const [target, setTarget] = useState<"cell" | "row">(table && rule.target === "row" ? "row" : "cell");
  const lean = basic || target === "row";   // yalnız zemin, yazı rengi, kalın
  /** Koşulun baktığı alan: koşul alanı ya da boyanan kolonun kendisi. */
  const condCol = (condField && byField.get(condField)) || col;
  const kind = ruleKind(condCol);
  const [cond, setCond] = useState<RuleCondition>(rule.condition);
  const [format, setFormat] = useState<RuleFormat>(rule.format);
  const ops = RULE_OPS[kind];
  const op = ops.includes(cond.op) ? cond.op : ops[0];
  const byRef = !plain && cond.field_ref !== undefined && canUseFieldRef(condCol, op);
  const refs = refCandidates(condCol, columns);

  /** Koşulun baktığı alan değişince: tipi değiştiyse koşul baştan; karşılaştırılan alan kendisi olduysa boşalır. */
  const conditionMoved = (next: ListColumn) => {
    if (ruleKind(next) !== kind) setCond({ op: RULE_OPS[ruleKind(next)][0] });
    else if (cond.field_ref === next.field) setCond({ op: cond.op, field_ref: "" });
  };
  const changeField = (f: string, picked?: ListColumn) => {
    const next = picked ?? byField.get(f)!;
    setField(f);
    if (condField === f) setCondField(undefined);   // koşul alanı kolonun kendisi oldu
    else if (!condField) conditionMoved(next);
  };
  const changeCondField = (picked: ListColumn) => {
    if (picked.related) setExtra((x) => [...x.filter((y) => y.field !== picked.field), picked]);
    setCondField(picked.field === field ? undefined : picked.field);
    conditionMoved(picked);
  };
  const setOp = (o: RuleOp) => setCond(canUseFieldRef(condCol, o) && cond.field_ref !== undefined ? { op: o, field_ref: cond.field_ref }
    : { op: o, ...(o === "relative" ? { value: "this_week" } : {}) });

  const hasFormat = only === "fill" ? Boolean(format.fill) : only === "icon" ? Boolean(format.icon)
    : Boolean(format.fill || format.color || format.bold || (!lean && format.icon));
  const condition: RuleCondition = { ...cond, op };
  const paintDefault = paintRows?.fallback(field);
  const paintSel = paintRows ? paintRows.fields.map((f) => f.field).filter((f) => (painted ?? (paintDefault ? [paintDefault] : [])).includes(f)) : [];
  const ready = conditionReady(condCol, condition) && hasFormat && (!paintRows || paintSel.length > 0);

  const sampleKind = ruleKind(col);   // önizleme boyanan kolonun örneğini çizer
  const sample = sampleKind === "number" ? (col.percent ? formatPercent(0.05, col.decimals ?? 2) : formatNumber(1234, col.decimals ?? 0)) : sampleKind === "date" ? formatDate(new Date())
    : sampleKind === "bool" ? T.yes : col.label;

  /** Tek değer girişi (Karşılaştır'ın yanında ya da tek başına) ve altına gelen ek (sayıda "Boşları 0 say"); tam genişlik gerekenler `wide`. */
  const valueInputs = (): { main: ReactNode; extra?: ReactNode; wide?: boolean } | null => {
    if (op === "empty" || op === "always") return null;  // "Her zaman": değer alanı yok
    if (byRef) {
      return {
        main: <SelectField label={T.ruleRefField} value={cond.field_ref ?? ""}
                           onChange={(v) => setCond({ ...cond, op, field_ref: v })}
                           options={[{ value: "", label: "—" }, ...refs.map((c) => ({ value: c.field, label: c.label }))]} />,
        // sayıda boşlar 0 sayılır (varsayılan açık); tarihte boşsa tutmaz (K-95)
        extra: kind === "number" && <Checkbox label={T.ruleEmptyAsZero} checked={cond.empty_as_zero !== false}
                                              onChange={(on) => setCond({ ...cond, op, empty_as_zero: on })} />,
      };
    }
    if (kind === "number") {
      const decimals = condCol.decimals ?? 3;
      // Yüzde gösterimli kolonda giriş yüzde, kuralda saklanan oran (K-113).
      const shown = (v: number | null | undefined) => v == null ? null : condCol.percent ? percentInput(v) : v;
      const stored = (v: number) => condCol.percent ? percentValue(v) : v;
      const suffix = condCol.percent ? " (%)" : "";
      if (op === "between") {
        return {
          wide: true,
          main: (
            <FormPair>
              <NumberField label={T.min + suffix} value={shown(cond.min)} decimals={decimals}
                           onChange={(v) => setCond({ ...cond, op, min: v === null ? undefined : stored(v) })} />
              <NumberField label={T.max + suffix} value={shown(cond.max)} decimals={decimals}
                           onChange={(v) => setCond({ ...cond, op, max: v === null ? undefined : stored(v) })} />
            </FormPair>
          ),
        };
      }
      return { main: <NumberField label={T.value + suffix} value={typeof cond.value === "number" ? shown(cond.value) : null} decimals={decimals}
                                  onChange={(v) => setCond({ op, ...(v !== null ? { value: stored(v) } : {}) })} /> };
    }
    if (kind === "date") {
      if (op === "relative") {
        return { wide: true, main: <RadioGroup label={T.dateRelative} value={String(cond.value ?? "this_week")} onChange={(v) => setCond({ op, value: v })}
                                               options={Object.entries(T.relative).map(([v, label]) => ({ value: v, label }))} /> };
      }
      if (op === "between") {
        return {
          wide: true,
          main: (
            <FormPair>
              <DateField label={T.from} value={parseIso(cond.from)}
                         onChange={(d) => setCond({ ...cond, op, from: d ? toIsoDate(d) : undefined })} />
              <DateField label={T.to} value={parseIso(cond.to)}
                         onChange={(d) => setCond({ ...cond, op, to: d ? toIsoDate(d) : undefined })} />
            </FormPair>
          ),
        };
      }
      return { main: <DateField label={T.value} value={parseIso(typeof cond.value === "string" ? cond.value : undefined)}
                                onChange={(d) => setCond({ op, ...(d ? { value: toIsoDate(d) } : {}) })} /> };
    }
    if (kind === "bool") {
      const values = cond.values ?? [];
      return {
        wide: true,
        main: (
          <div className="sc-rule-values" role="group" aria-label={T.ruleOps.in}>
            {[true, false].map((v) => (
              <Checkbox key={String(v)} label={valueLabel(v)} checked={values.includes(v)}
                        onChange={(on) => setCond({ op, values: on ? [...values, v] : values.filter((x) => x !== v) })} />
            ))}
          </div>
        ),
      };
    }
    if (op === "in") {
      return { wide: true, main: <TextareaField label={T.ruleValues} rows={3} value={(cond.values ?? []).join("\n")}
                                                onChange={(t) => setCond({ op, values: t.split("\n").map((s) => s.trim()).filter(Boolean) })} /> };
    }
    return { main: <TextField label={T.value} value={typeof cond.value === "string" ? cond.value : ""} autoFocus
                              onChange={(v) => setCond({ op, value: v })} /> };
  };

  const shownFormat: RuleFormat = lean ? { fill: format.fill, color: format.color, bold: format.bold } : format;
  const opLabel = (o: RuleOp) => (kind === "date" && T.ruleDateOps[o]) || T.ruleOps[o];
  const save = () => {
    if (!ready) return;
    const icon = !lean && format.icon;
    const clean: RuleFormat = {
      ...(format.fill ? { fill: format.fill } : {}), ...(format.color ? { color: format.color } : {}),
      ...(format.bold ? { bold: true } : {}), ...(icon ? { icon: format.icon } : {}),
      ...(icon && format.icon_color ? { icon_color: format.icon_color } : {}),
      ...(!only && !lean && format.fill && format.paint === "badge" ? { paint: "badge" as const } : {}),   // rozet yalnız zeminle (K-211)
    };
    const { condition_field: _c, target: _t, ...base } = rule;
    if (condField && condCol.related) conditionFields?.onRelated(condCol);   // ilişkili koşul alanı tabloya kolon eklenmeden tanınır
    const saved: FormatRule = { ...base, field, condition, format: clean, ...(condField ? { condition_field: condField } : {}), ...(target === "row" ? { target: "row" as const } : {}) };
    const isDefault = paintSel.length === 1 && paintSel[0] === paintDefault;   // varsayılan seçim saklanmaz (eski kayıtlarla aynı biçim)
    onSave(saved, paintRows && !isDefault ? paintSel : undefined);
  };

  const fieldInput = fieldPicker ? (
    <FieldSelect label={T.ruleField} value={col.label} columns={given.filter((c) => !c.related)} relations={fieldPicker.relations}
                 loadRelated={fieldPicker.loadRelated}
                 onPick={(c) => { if (c.related) setExtra((x) => [...x.filter((y) => y.field !== c.field), c]); changeField(c.field, c); }} />
  ) : (
    <SelectField label={T.ruleField} value={field} onChange={(f) => changeField(f)}
                 options={columns.map((c) => ({ value: c.field, label: c.label }))} />
  );
  const opInput = (
    <SelectField label={T.ruleCondition} value={op} onChange={(v) => setOp(v as RuleOp)}
                 options={ops.map((o) => ({ value: o, label: opLabel(o) }))} />
  );
  const compare = !plain && canUseFieldRef(condCol, op) && (
    <Segment<"value" | "field"> label={T.ruleCompare} value={byRef ? "field" : "value"}
                                onChange={(m) => setCond(m === "field" ? { op, field_ref: "" } : { op })}
                                options={[{ value: "value", label: T.ruleCompareValue }, { value: "field", label: T.ruleCompareField }]} />
  );
  const preview = (
    <div className={`sc-rule-preview${sampleKind === "number" ? " is-num" : ""}`} data-testid="rule-preview" style={cellStyle(shownFormat)}>
      <RuledValue format={shownFormat} numeric={sampleKind === "number"}>
        <span className={sampleKind === "text" || sampleKind === "bool" ? undefined : "sc-num"}>{sample}</span>
      </RuledValue>
    </div>
  );

  if (only) {   // Gantt kuralı (K-208): gruplu değil; koşul, ardından yalnız renk ya da yalnız ikon
    const value = valueInputs();
    return (
      <Dialog wide title={isNew ? T.ruleTitleNew : T.ruleTitleEdit} onClose={onClose}
              onSubmit={save} submitLabel={T.ruleSave} submitDisabled={!ready}>
        <div className="sc-rule-grid">{fieldInput}{opInput}</div>
        {compare}
        {value?.main}
        {value?.extra}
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
        <div className="sc-field">
          <span className="sc-field-label">{T.rulePreview}</span>
          {preview}
        </div>
        {!hasFormat && <p className="sc-muted">{T.ruleNeedsFormat}</p>}
      </Dialog>
    );
  }

  const value = valueInputs();
  const showPaint = !lean;   // Gösterim: Dolgu · Rozet (K-211); satır kuralında ve satır başlığı kuralında yok
  const togglePaint = (f: string, on: boolean) => setPainted(on ? [...paintSel, f] : paintSel.filter((x) => x !== f));
  return (
    <Dialog wide title={isNew ? T.ruleTitleNew : T.ruleTitleEdit} onClose={onClose}
            onSubmit={save} submitLabel={T.ruleSave} submitDisabled={!ready}>
      <FormPair>{fieldInput}</FormPair>
      <FormGroup title={T.ruleCondition}>
        <FormPair>
          {table && (
            <FieldSelect label={T.ruleConditionField} value={condCol.label} columns={given.filter((c) => !c.related)}
                         relations={conditionFields?.relations ?? []} loadRelated={conditionFields?.loadRelated} onPick={changeCondField} />
          )}
          {opInput}
        </FormPair>
        {value && (compare || !value.wide ? <FormPair>{compare}{value.main}</FormPair> : value.main)}
        {value?.extra}
      </FormGroup>
      <FormGroup title={T.ruleFormat}>
        {(table || showPaint) && (
          <FormPair>
            {table && (
              <Segment<"cell" | "row"> label={T.ruleTarget} value={target} onChange={setTarget}
                                       options={[{ value: "cell", label: T.ruleTargetCell }, { value: "row", label: T.ruleTargetRow }]} />
            )}
            {showPaint && (
              <Segment<"cell" | "badge"> label={T.rulePaint} value={format.fill && format.paint === "badge" ? "badge" : "cell"}
                                         onChange={(v) => setFormat({ ...format, paint: v === "badge" ? "badge" : undefined })}
                                         options={[{ value: "cell", label: T.rulePaintCell },
                                                   { value: "badge", label: <span title={format.fill ? undefined : T.rulePaintNeedsFill}>{T.rulePaintBadge}</span>, disabled: !format.fill }]} />
            )}
          </FormPair>
        )}
        {paintRows && (
          <div className="sc-field" role="group" aria-labelledby={paintId}>
            <span className="sc-field-label" id={paintId}>{T.ruleTarget}</span>
            <div className="sc-rule-values">
              {paintRows.fields.map((f) => (
                <Checkbox key={f.field} label={f.label} checked={paintSel.includes(f.field)} onChange={(on) => togglePaint(f.field, on)} />
              ))}
            </div>
          </div>
        )}
        <FormPair>
          <ColorPicker label={T.ruleFill} value={format.fill} onChange={(fill) => setFormat({ ...format, fill, ...(fill ? {} : { paint: undefined }) })} />
          <ColorPicker label={T.ruleColor} value={format.color} onChange={(color) => setFormat({ ...format, color })} />
        </FormPair>
        <Checkbox label={T.ruleBold} checked={Boolean(format.bold)} onChange={(bold) => setFormat({ ...format, bold })} />
      </FormGroup>
      {!plain && !lean && (
        <FormGroup title={T.ruleIcon}>
          <FormPair>
            <Segment<RuleIcon | "none"> label={T.ruleIcon} value={format.icon ?? "none"}
                                        onChange={(v) => setFormat({ ...format, icon: v === "none" ? undefined : v })}
                                        options={[{ value: "none", label: T.ruleNoIcon },
                                                  ...RULE_ICONS.map((i) => ({ value: i, label: <><RuleIconView name={i} color={iconColor({ icon: i })} /><span className="sc-visually-hidden">{T.ruleIcons[i]}</span></> }))]} />
            {format.icon && (
              <ColorPicker label={T.ruleIconColor} value={format.icon_color} emptyLabel={T.ruleIconDefault}
                           emptyColor={iconColor({ icon: format.icon })} onChange={(icon_color) => setFormat({ ...format, icon_color })} />
            )}
          </FormPair>
        </FormGroup>
      )}
      <FormGroup title={T.rulePreview}>
        {preview}
        {!hasFormat && <p className="sc-muted">{T.ruleNeedsFormat}</p>}
      </FormGroup>
    </Dialog>
  );
}
