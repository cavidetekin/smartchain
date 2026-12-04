// Karşılaştırma kipi (8.4A, K-225; docs/12 "Karşılaştırma kipi ve görselleri", docs/08 "Karşılaştırma kipi"): sanal alanların eşlemi, fark yönü ve rengi,
// tablo hücresinin dört parçası (A · B · Fark · Fark %), Karşılaştır penceresi ve araç çubuğu çipi. Renkler tokens.css'teki `--compare-*` adlarıyla.
import { X } from "lucide-react";
import { type CSSProperties, type ReactNode, useEffect, useState } from "react";

import { getJson } from "../api/client";
import { formatDateTime, formatNumber, formatPercent } from "../format";
import { tr } from "../i18n/tr";
import { type ScenarioOption, scenarioApi } from "../shell/scenarioApi";
import { Dialog, FormGroup, Segment, SelectField } from "../ui";
import type { CompareInfo, ComparePart, CompareSpec, GoodDirection, ListColumn } from "./types";

const T = tr.compare;
export const COMPARE_PARTS: ComparePart[] = ["a", "b", "d", "p"];
export const SIDE_FIELD = "CompareSide";

/** Ana alan → dört sanal kolon (`F__a`, `F__b`, `F__d`, `F__p`); kolonlar cevabındaki `compare` bilgisinden. */
export type CompareParts = Map<string, Record<ComparePart, ListColumn>>;
export function compareParts(columns: readonly ListColumn[]): CompareParts {
  const out = new Map<string, Partial<Record<ComparePart, ListColumn>>>();
  for (const c of columns) {
    const m = c.compare;
    if (!m || m.part === "side" || !m.field) continue;
    out.set(m.field, { ...out.get(m.field), [m.part]: c });
  }
  const full: CompareParts = new Map();
  for (const [f, p] of out) if (COMPARE_PARTS.every((k) => p[k])) full.set(f, p as Record<ComparePart, ListColumn>);
  return full;
}

/** Sunucunun karşılaştırma alanı kuralı (docs/08): sayı alanları ve varsayılan hesaplaması olan tam sayı alanları; ilişkili ve sanal alan değil. */
export const isCompareField = (c: ListColumn) =>
  !c.related && !c.compare && (c.type === "number" || (c.type === "integer" && Boolean(c.aggregate) && c.aggregate !== "none"));

/** Kipin istek anahtarı: veriyi değiştiren kısım (iyi yön yalnız gösterimdir). */
export const compareKeyOf = (c: CompareSpec | null | undefined) =>
  c ? JSON.stringify([c.kind, c.kind === "scenario" ? c.scenario_id ?? null : null]) : "";

export type Tone = "better" | "worse" | "neutral";
/** Farkın tonu: iyi yön seçiliyse iyileşme ya da kötüleşme; seçili değilse ya da fark 0 / boşsa nötr. */
export function toneOf(d: number | null | undefined, good: GoodDirection | null | undefined): Tone {
  if (d === null || d === undefined || d === 0 || !good) return "neutral";
  return (d > 0) === (good === "up") ? "better" : "worse";
}
/** Yön işareti: ▲ artış, ▼ azalış; 0 ya da boşsa yok. Renkten bağımsız her zaman yazar (U-3). */
export const arrowOf = (d: number | null | undefined) => (d === null || d === undefined || d === 0 ? "" : d > 0 ? "▲" : "▼");
/** Tonun yazı ve zemin rengi (CSS değişkenleri; tek tanım docs/12). */
export function toneStyle(tone: Tone, fill = true): CSSProperties | undefined {
  if (tone === "neutral") return undefined;
  return { color: `var(--compare-${tone}-text)`, ...(fill ? { background: `var(--compare-${tone}-bg)` } : {}) };
}

/** İşaretli metin: "+3", "−35", yüzde "+%3,1". */
export function signed(d: number, text: string): string {
  return d > 0 ? `+${text}` : d < 0 ? `−${text}` : text;
}

/** Bir sayının, kolonun biçimiyle (ondalık, yüzde) yazımı; digits verilirse onunla. */
export function formatBy(col: Pick<ListColumn, "percent" | "decimals" | "type">, v: number, digits?: number): string {
  const d = digits ?? (col.type === "integer" ? 0 : col.decimals ?? 2);
  return col.percent ? formatPercent(v, d) : formatNumber(v, d);
}

/** Fark metni: "▲ +3 (+%3,1)"; Fark % yoksa parantez yok. */
export function diffText(col: Pick<ListColumn, "percent" | "decimals" | "type">, d: number | null, p: number | null, digits?: number): string {
  if (d === null || d === undefined) return "";
  const arrow = arrowOf(d);
  const main = signed(d, formatBy(col, Math.abs(d), digits));
  const pct = p === null || p === undefined ? "" : ` (${signed(p, formatPercent(Math.abs(p), 1))})`;
  return `${arrow ? `${arrow} ` : ""}${main}${pct}`;
}

/** Tablonun dört parçalı hücresi (satır, grup satırı, toplam satırı): A ve B nötr; Fark ve Fark % ▲ / ▼ ile, iyi yön seçiliyse renkli. */
export function CompareCells({ parts, text, value, good, styleOf }: {
  parts: Record<ComparePart, ListColumn>;
  /** Parçanın yazısı (biçimlenmiş). */
  text(part: ComparePart): ReactNode;
  /** Fark'ın sayısal değeri (yön ve renk için). */
  value: number | null | undefined;
  good?: GoodDirection | null;
  /** Koşullu biçim (K-95): kural tutan parçanın biçimi; kural kazanır. */
  styleOf?(part: ComparePart): CSSProperties | undefined;
}) {
  const tone = toneOf(value, good);
  const arrow = arrowOf(value);
  return (
    <span className="sc-cmp">
      {COMPARE_PARTS.map((k) => {
        const content = text(k);
        const diff = k === "d" || k === "p";
        const ruled = styleOf?.(k);
        return (
          <span key={k} className={`sc-cmp-part sc-cmp-part--${k}${diff && tone !== "neutral" ? ` is-${tone}` : ""}`} data-part={k}
                title={parts[k].label} style={ruled ?? (diff ? toneStyle(tone) : undefined)}>
            {diff && content !== "" && content !== null && arrow ? <span className="sc-cmp-arrow" aria-hidden="true">{arrow}</span> : null}
            {content}
          </span>
        );
      })}
    </span>
  );
}

/** Biçimlenmiş sayıya işaret: "+3", "−3", "+%5,0", "−%29,2" (biçimin kendi eksisi atılır: "-3", "%-29,2"). */
export function signedFormatted(raw: number | null | undefined, formatted: string): string {
  if (formatted === "" || raw === null || raw === undefined || raw === 0) return formatted;
  const body = formatted.startsWith("%-") ? `%${formatted.slice(2)}` : formatted.replace(/^[-−]/, "");
  return `${raw > 0 ? "+" : "−"}${body}`;
}

/** Fark ve Fark % parçasının işaretli yazısı (tablo hücresi); A ve B olduğu gibi. */
export function partText(part: ComparePart, formatted: string, raw: number | null | undefined): string {
  return part === "d" || part === "p" ? signedFormatted(raw, formatted) : formatted;
}

// --- Plan koşuları (docs/08 "Plan koşuları") -----------------------------------------------------------------------------------------------------
export interface PlanRun { id: number; started_at: string | null; ended_at: string | null; data_version_id: number | null }
export const planRunsApi = (scenarioId: number, signal?: AbortSignal) =>
  getJson<{ runs: PlanRun[] }>(`/api/plan-runs?scenario_id=${scenarioId}`, signal);
const runTime = (r: PlanRun | undefined) => {
  const at = r?.ended_at ?? r?.started_at;
  return at ? formatDateTime(new Date(at)) : null;
};

/** Senaryo seçeneklerinin bir kez okunması (çip ve pencere). */
export function useScenarioOptions(active: boolean): ScenarioOption[] {
  const [options, setOptions] = useState<ScenarioOption[]>([]);
  useEffect(() => {
    if (!active) return undefined;
    const ctrl = new AbortController();
    scenarioApi.options(ctrl.signal).then(setOptions).catch(() => undefined);
    return () => ctrl.abort();
  }, [active]);
  return options;
}
export const scenarioName = (o: ScenarioOption | undefined) => (o ? (o.is_base ? tr.scenarios.baseName(o.name) : o.name) : "");

/** Araç çubuğu çipi (filtre çipiyle aynı biçim; K-218: bilgi şeridi yok): tıklayınca pencere, ✕ kipi kapatır. */
export function CompareChip({ a, b, onOpen, onClear }: { a: string; b: string; onOpen(): void; onClear(): void }) {
  return (
    <span className="sc-chip-filter sc-chip-compare" data-testid="compare-chip">
      <button type="button" className="sc-chip-filter-text" title={T.chipOpen} aria-label={T.chip(a, b)} onClick={onOpen}>
        <span className="sc-chip-filter-label">{T.chipLabel}</span> {a} ↔ {b}
      </button>
      <button type="button" className="sc-chip-filter-x" aria-label={T.clear} title={T.clear} onClick={onClear}><X aria-hidden="true" /></button>
    </span>
  );
}

type Side = "off" | "scenario" | "previous";

/** Karşılaştır penceresi (⚙ › "Karşılaştır…"; standart Dialog): Karşılaştırılan (Kapalı · Senaryo · Önceki plan), senaryo ve planı; "Hedef yön"
 *  form grubu (başlık ve ince çizgi; docs/12 "Form grubu"). Uygula görünümü değiştirir (kaydedilmemiş). */
export function CompareDialog({ info, value, fields, scenarioId, options, onApply, onClose }: {
  info: CompareInfo;
  value: CompareSpec | null | undefined;
  /** Görünen karşılaştırma alanları (hedef yön listesi). */
  fields: ListColumn[];
  /** Kendi planın senaryosu (bağlam çubuğu). */
  scenarioId: number | undefined;
  options: ScenarioOption[];
  onApply(next: CompareSpec | null): void;
  onClose(): void;
}) {
  const [side, setSide] = useState<Side>(value?.kind ?? "off");
  const others = options;
  const [scenario, setScenario] = useState<number | null>(value?.kind === "scenario" ? value.scenario_id ?? null : null);
  const pickedScenario = scenario ?? others.find((o) => o.id !== scenarioId)?.id ?? others[0]?.id ?? null;
  const [good, setGood] = useState<Record<string, GoodDirection>>(value?.good ?? {});
  const [hint, setHint] = useState<string | null>(null);
  const runsOf = side === "scenario" ? pickedScenario : side === "previous" ? scenarioId ?? null : null;
  useEffect(() => {
    setHint(null);
    if (runsOf === null || runsOf === undefined) return undefined;
    const ctrl = new AbortController();
    planRunsApi(runsOf, ctrl.signal).then(({ runs }) => {
      if (side === "scenario") setHint(runs[0] ? T.plan(runTime(runs[0]) ?? "") : T.noPlan);
      else setHint(runs[1] ? T.previousRun(runTime(runs[1]) ?? "") : T.noPrevious);
    }).catch(() => undefined);
    return () => ctrl.abort();
  }, [side, runsOf]);
  const apply = () => {
    if (side === "off") return onApply(null);
    const kept = Object.fromEntries(Object.entries(good).filter(([, v]) => v === "up" || v === "down"));
    onApply({ kind: side, ...(side === "scenario" ? { scenario_id: pickedScenario } : {}), ...(Object.keys(kept).length ? { good: kept } : {}) });
  };
  return (
    <Dialog title={T.title} onClose={onClose} onSubmit={apply} submitLabel={T.apply} submitDisabled={side === "scenario" && pickedScenario === null}>
      <Segment<Side> label={T.side} value={side} onChange={setSide}
                     options={[{ value: "off", label: T.off }, { value: "scenario", label: T.scenario },
                               { value: "previous", label: <span title={info.previous ? undefined : T.previousOnlyPlan}>{T.previous}</span>, disabled: !info.previous }]} />
      {side === "scenario" && (
        <SelectField label={T.scenario} value={pickedScenario === null ? "" : String(pickedScenario)} help={hint ?? undefined}
                     onChange={(v) => setScenario(v ? Number(v) : null)}
                     options={others.map((o) => ({ value: String(o.id), label: scenarioName(o) }))} />
      )}
      {side === "previous" && hint && <p className="sc-field-help sc-cmp-hint">{hint}</p>}
      {side !== "off" && (
        <FormGroup title={T.good} className="sc-cmp-good">
          {fields.length === 0 && <p className="sc-muted">{T.noFields}</p>}
          {fields.map((c) => (
            <div key={c.field} className="sc-cmp-good-row">
              <span className="sc-cmp-good-label">{c.label}</span>
              <Segment<"up" | "down" | "none"> label={c.label} hideLabel value={good[c.field] ?? "none"}
                       onChange={(v) => setGood((g) => {
                         const next = { ...g };
                         if (v === "none") delete next[c.field];
                         else next[c.field] = v;
                         return next;
                       })}
                       options={[{ value: "up", label: T.goodUp }, { value: "down", label: T.goodDown }, { value: "none", label: T.goodNone }]} />
            </div>
          ))}
        </FormGroup>
      )}
    </Dialog>
  );
}
