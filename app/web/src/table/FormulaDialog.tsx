// Hesaplanan alan penceresi (K-221, fonksiyon 106; docs/12 "Hesaplanan alan"): form gruplu (FormGroup; K-221 demo düzeltmesi):
// Tanım (Tablo · Etiket · Açıklama) · Formül (Sonuç türü; formül kutusu; altında düğme satırı: işlemler, Fonksiyon, + Alan ekle; hata varsa altında
// tek satır) · Gösterim (yalnız Sayı: Ondalık · Yüzde) · Toplam (yalnız Sayı: Ara toplam yöntemi + ağırlık alanı). Formül yazmayı bırakınca sunucuda
// denetlenir (`check`: ayrıştırma, tür, döngü); önizleme tablosu yok. Standart bileşenler: Dialog, FormGroup, FieldSelect, Segment; bilgi şeridi yok (K-218).
import { CircleAlert } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";

import { ApiError } from "../api/client";
import { tr } from "../i18n/tr";
import { Alert, Button, Checkbox, Dialog, FormGroup, FormPair, NumberField, SearchSelect, Segment, SelectField, TextField } from "../ui";
import { FieldSelect } from "../ui/FieldSelect";
import { MenuItem, RowPopMenu } from "../ui/PopMenu";
import { Tooltip } from "../ui/Tooltip";
import {
  AGGREGATES, type CalcTarget, type CalculatedField, calculatedFieldsApi, type FormulaCheck, RESULT_KINDS, type ResultKind, WEIGHTED,
} from "./calculatedFields";
import { type ListColumn, listApi, type RelatedCatalog, type RelationHeading } from "./types";

const T = tr.calcField;
const LABEL_MAX = 40;  // K-88
export const CHECK_DELAY_MS = 400;
const OPERATORS = ["+", "−", "×", "÷", "(", ")"];
const COMPARISONS = ["=", "≠", "<", ">", "≤", "≥"];
const SPACED = new Set(["+", "−", "×", "÷", "=", "≠", "<", ">", "≤", "≥"]);

export function FormulaDialog({ target, editing, onClose, onSaved }: {
  /** Alanlar panelinden: yer (tablo ya da liste adı) ve liste; verilmezse (veri sözlüğü) Tablo seçilir. */
  target?: { table: string; list: string };
  /** Düzenlenen alan. */
  editing?: CalculatedField;
  onClose(): void;
  onSaved(field: CalculatedField): void;
}) {
  const [targets, setTargets] = useState<CalcTarget[] | null>(null);
  const [place, setPlace] = useState<{ table: string; list: string } | null>(target ?? null);
  const [columns, setColumns] = useState<ListColumn[]>([]);
  const [relations, setRelations] = useState<RelationHeading[]>([]);
  const [label, setLabel] = useState(editing?.label ?? "");
  const [formula, setFormula] = useState(editing?.formula ?? "");
  const [kind, setKind] = useState<ResultKind>(editing?.result_kind ?? "Sayı");
  const [decimals, setDecimals] = useState<number | null>(editing?.decimals ?? null);
  const [percent, setPercent] = useState(editing?.is_percent ?? false);
  const [aggregate, setAggregate] = useState(editing?.default_aggregate ?? "");
  const [weight, setWeight] = useState<string | null>(editing?.weight_field ?? null);
  const [description, setDescription] = useState(editing?.description ?? "");
  const [check, setCheck] = useState<FormulaCheck | null>(null);
  const [checking, setChecking] = useState(false);
  const [functionsAt, setFunctionsAt] = useState<HTMLElement | null>(null);
  const [errors, setErrors] = useState<{ label?: string; formula?: string; weight?: string; other?: string }>({});
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const formulaId = useId();

  // Yerler: Tablo seçimi (sözlükten) ve kilitli Tablo alanının adı (Alanlar panelinden, düzenlemede)
  useEffect(() => {
    const ctrl = new AbortController();
    calculatedFieldsApi.targets(ctrl.signal).then((found) => {
      setTargets(found);
      if (editing && !target) {
        const t = found.find((x) => x.name === editing.table);
        if (t) setPlace({ table: t.name, list: t.list });
      }
    }).catch(() => undefined);
    return () => ctrl.abort();
  }, [target, editing]);

  // Alan seçicinin alanları: yerin listesinin kolonları (öteki hesaplanan alanlar dahil, düzenlenen hariç) ve ilişkileri
  useEffect(() => {
    if (!place) return undefined;
    const ctrl = new AbortController();
    listApi(place.list).columns(ctrl.signal).then((r) => {
      setColumns(r.columns.filter((c) => c.field !== editing?.field));
      setRelations(r.relations ?? []);
    }).catch(() => undefined);
    return () => ctrl.abort();
  }, [place, editing]);
  const loadRelated = useMemo(() => {
    const cache = new Map<string, Promise<RelatedCatalog>>();
    return (path: string) => {
      if (!place) return Promise.reject(new Error("yer yok"));
      let found = cache.get(path);
      if (!found) {
        found = listApi(place.list).related(path);
        cache.set(path, found);
      }
      return found;
    };
  }, [place]);

  // Yazmayı bırakınca denetim (ayrıştırma, tür, döngü; veri okunmaz)
  useEffect(() => {
    if (!place || !formula.trim()) {
      setCheck(null);
      return undefined;
    }
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => {
      setChecking(true);
      calculatedFieldsApi.check({ table: place.table, formula, list: place.list, ...(editing ? { id: editing.id } : {}) }, ctrl.signal)
        .then((r) => {
          setCheck(r);
          if (r.ok && r.result_kind) setKind(r.result_kind);
          setErrors((e) => ({ ...e, formula: undefined }));
        })
        .catch((e: unknown) => {
          if (!ctrl.signal.aborted) setErrors((x) => ({ ...x, other: e instanceof ApiError ? e.message : String(e) }));
        })
        .finally(() => {
          if (!ctrl.signal.aborted) setChecking(false);
        });
    }, CHECK_DELAY_MS);
    return () => {
      window.clearTimeout(timer);
      ctrl.abort();
    };
  }, [formula, place, editing]);

  /** İmlecin yerine yazar; kalıptaki | imlecin yeni yeridir. */
  const insert = (text: string) => {
    const el = box.current;
    const start = el?.selectionStart ?? formula.length;
    const end = el?.selectionEnd ?? formula.length;
    const caret = text.includes("|") ? text.indexOf("|") : text.length;
    const plain = text.replace("|", "");
    setFormula(formula.slice(0, start) + plain + formula.slice(end));
    window.requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(start + caret, start + caret);
    });
  };
  const operator = (op: string) => insert(SPACED.has(op) ? ` ${op} ` : op);

  const number = kind === "Sayı";
  const formulaError = errors.formula ?? (check?.error ? T.errorAt(check.error.position, check.error.message) : undefined);
  const needsWeight = number && aggregate === WEIGHTED && !weight;
  const ready = Boolean(place && label.trim() && formula.trim() && check?.ok && !checking && !needsWeight);
  const numericColumns = columns.filter((c) => (c.type === "number" || c.type === "integer") && !c.calculated);
  const weightLabel = numericColumns.find((c) => c.field === weight)?.label ?? "";

  const submit = async () => {
    if (!place) return;
    setBusy(true);
    setErrors({});
    const body = { table: place.table, list: place.list, label: label.trim(), formula, result_kind: kind, decimals: number ? decimals : null,
                   is_percent: number && percent, default_aggregate: number && aggregate ? aggregate : null,
                   weight_field: number && aggregate === WEIGHTED ? weight : null, description: description.trim() || null };
    try {
      onSaved(editing ? await calculatedFieldsApi.update(editing.id, body) : await calculatedFieldsApi.create(body));
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      const detail = err?.details?.[0] as { field?: string; problem?: string; position?: number } | undefined;
      const message = detail?.problem ?? err?.message ?? String(e);
      if (detail?.field === "formula") setErrors({ formula: T.errorAt(detail.position ?? null, message) });
      else if (detail?.field === "label") setErrors({ label: message });
      else if (detail?.field === "weight_field") setErrors({ weight: message });
      else setErrors({ other: err?.message ?? String(e) });
      setBusy(false);
    }
  };

  return (
    <Dialog title={editing ? T.editTitle(editing.label) : T.title} onClose={onClose} onSubmit={() => void submit()} submitLabel={T.save}
            busy={busy} submitDisabled={!ready} wide className="sc-formula-dialog">
      <FormGroup title={T.groupDefinition}>
        <FormPair>
          <SearchSelect label={T.table} value={place?.table ?? ""} disabled={Boolean(target || editing)} emptyText={T.noTable}
                        onChange={(v) => { const t = targets?.find((x) => x.name === v); setPlace(t ? { table: t.name, list: t.list } : null); }}
                        options={(targets ?? []).map((t) => ({ value: t.name, code: t.name, name: t.title }))} />
          <TextField label={T.label} maxLength={LABEL_MAX} value={label} onChange={setLabel} error={errors.label} />
        </FormPair>
        <TextField label={T.description} maxLength={400} value={description} onChange={setDescription} />
      </FormGroup>
      <FormGroup title={T.groupFormula}>
        <FormPair>
          <Segment<ResultKind> label={T.resultKind} value={kind} onChange={setKind} options={RESULT_KINDS.map((k) => ({ value: k, label: k }))} />
        </FormPair>
        <div className={`sc-field sc-formula${formulaError ? " is-invalid" : ""}`}>
          {/* grubun başlığı "Formül"; aynı ad kutunun üstünde ikinci kez yazılmaz, ekran okuyucuda kalır */}
          <label htmlFor={formulaId} className="sc-visually-hidden">{T.formula}</label>
          <textarea ref={box} id={formulaId} className="sc-input sc-textarea sc-num sc-formula-input" value={formula} rows={5} spellCheck={false}
                    aria-invalid={Boolean(formulaError)} aria-describedby={formulaError ? `${formulaId}-msg` : undefined}
                    onChange={(e) => setFormula(e.target.value)} />
          <div className="sc-formula-tools" role="toolbar" aria-label={T.operators}>
            <div className="sc-formula-ops">
              {OPERATORS.map((op) => <OperatorButton key={op} op={op} onClick={() => operator(op)} />)}
              <span className="sc-formula-gap" aria-hidden="true" />
              {COMPARISONS.map((op) => <OperatorButton key={op} op={op} onClick={() => operator(op)} />)}
            </div>
            <div className="sc-formula-end">
              <Button size="sm" variant="neutral" aria-haspopup="menu" aria-expanded={Boolean(functionsAt)}
                      onClick={(e) => setFunctionsAt(functionsAt ? null : e.currentTarget)}>{T.functions}</Button>
              <FieldSelect button label={T.addField} columns={columns} relations={relations} loadRelated={loadRelated} disabled={!place}
                           onPick={(c) => insert(`[${c.label}]`)} />
            </div>
          </div>
          {formulaError && <p className="sc-field-error" id={`${formulaId}-msg`}><CircleAlert aria-hidden="true" /> {formulaError}</p>}
        </div>
      </FormGroup>
      {number && (
        <FormGroup title={T.groupDisplay}>
          <FormPair>
            <NumberField label={T.decimals} value={decimals} onChange={setDecimals} />
            <div className="sc-field sc-formula-percent">
              <span className="sc-field-label" aria-hidden="true">&nbsp;</span>
              <Checkbox label={T.percent} checked={percent} onChange={setPercent} />
            </div>
          </FormPair>
        </FormGroup>
      )}
      {number && (
        <FormGroup title={T.groupTotal}>
          <FormPair>
            <SelectField label={T.aggregate} value={aggregate} onChange={setAggregate}
                         tip={percent && aggregate === "Toplam" ? T.percentSumTip : undefined}
                         options={[{ value: "", label: T.noAggregate }, ...AGGREGATES.map((a) => ({ value: a, label: a }))]} />
            {aggregate === WEIGHTED && (
              <div>
                <FieldSelect label={T.weight} value={weightLabel} columns={numericColumns} onPick={(c) => setWeight(c.field)} />
                {errors.weight && <p className="sc-field-error">{errors.weight}</p>}
              </div>
            )}
          </FormPair>
        </FormGroup>
      )}
      {errors.other && <Alert tone="error">{errors.other}</Alert>}
      {functionsAt && (
        <RowPopMenu label={T.functions} anchor={functionsAt} onClose={() => setFunctionsAt(null)}>
          {T.functionList.map((f) => (
            <MenuItem key={f.name} label={f.name} state={{ allowed: true, reason: f.tip }}
                      onClick={() => { setFunctionsAt(null); insert(f.template); }} />
          ))}
        </RowPopMenu>
      )}
    </Dialog>
  );
}

/** İşlem düğmesi: küçük nötr, adı ipucunda ve ekran okuyucuda. */
function OperatorButton({ op, onClick }: { op: string; onClick(): void }) {
  return (
    <Tooltip content={T.operatorTips[op]}>
      <Button size="sm" variant="neutral" aria-label={T.operatorTips[op]} onClick={onClick}>{op}</Button>
    </Tooltip>
  );
}
