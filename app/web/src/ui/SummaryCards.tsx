// Özet kartları (8.4A, K-222 ve demo düzeltmesi; docs/12 "Özet kartları"): görünümün üstündeki 1–6 kart ve yönetim paneli. Tek kart bileşeni
// (`SummaryCard`) kart satırında, pano parçasında ve karşılaştırmalı kartta aynıdır. Değerler sunucudan (`POST …/totals` `measures`, toplam satırının
// yolu; K-210); ikinci değer aynı istekte "<kimlik>~2" kimliğiyle.
// Kart: başlık (ipucunda alan ve yöntem), değer (toplam satırının biçimi; tablo yazısının ~2 katı), hedef varsa ilerleme çubuğu, alt bilgi (Yok ·
// Hedef ve fark · İkinci değer · Serbest metin). Karşılaştırma kipinde iki planın değeri yan yana, altında fark (karşılaştırılan − kendi plan).
// Renk (Gantt renk kuralları gibi): koşulsuz zemin ve yazı rengi; renk kuralları sırayla, ilk tutanın renkleri koşulsuz rengin üstüne, kartın tamamına.
// Değer yoksa "—" ve nedeni ipucunda (birimler farklı, hesap hatası, eksik ayar, satır yok).
// Panel standart ayar paneli (`SettingsAside`); kartlar kapalı liste (Sekme yönetimi kalıbı), tıklayınca ayarlar açılır; yalnız şirket
// görünümlerinde değişir (S-8 A), öteki görünümde panel salt okunur.
import { ArrowDown, ArrowUp, Plus, X } from "lucide-react";
import { type CSSProperties, useState } from "react";

import { formatNumber, formatPercent, percentInput, percentValue } from "../format";
import { tr } from "../i18n/tr";
import { arrowOf, toneOf, toneStyle } from "../table/compare";
import { useCompareNames } from "../table/compareNames";
import type { CardFn, CardFooterKind, CardOp, CardRule, CompareSpec, CompareValues, GoodDirection, ListColumn, MeasureSpec, RelatedCatalog,
  RelationHeading, SummaryCard as Card, TotalsResponse } from "../table/types";
import { ColorPicker } from "./ColorPicker";
import { suggestText } from "./contrast";
import { FieldSelect } from "./FieldSelect";
import { NumberField, Segment, SelectField, TextField } from "./fields";
import { FormGroup, FormPair } from "./FormGroup";
import { DEFAULT_TEXT, tokenColor } from "./palette";
import { SettingsAside } from "./SettingsAside";
import { Tooltip } from "./Tooltip";

const T = tr.cards;
export const CARD_MAX = 6;
export const CARD_MAX_RULES = 5;
export const CARD_FNS: CardFn[] = ["sum", "avg", "wavg", "min", "max", "count"];
export const CARD_OPS: CardOp[] = ["gt", "ge", "lt", "le", "eq", "ne"];
export const CARD_FOOTERS: CardFooterKind[] = ["none", "target", "second", "text"];
/** İkinci değerin ölçü kimliği: kartın kimliği + "~2" (docs/08 "Toplam satırı"). */
export const SECOND = "~2";
const DEFAULT_UNIT_DECIMALS = 2;
/** Eski kural rengi (Kırmızı · Turuncu · Yeşil) → durum renkleri (zemin, yazı); demo düzeltmesinden önce kaydedilmiş kartlar böyle okunur. */
const LEGACY: Record<string, { fill: string; text: string }> = {
  red: { fill: tokenColor("status-over-bg"), text: tokenColor("status-over-text") },
  orange: { fill: tokenColor("status-risk-bg"), text: tokenColor("status-risk-text") },
  green: { fill: tokenColor("status-ok-bg"), text: tokenColor("status-ok-text") },
};
/** Yeni kuralın renkleri: kiremit durum rengi (zemin, yazı). */
const NEW_RULE = LEGACY.red;

const isNumeric = (c: ListColumn | undefined) => c?.type === "number" || c?.type === "integer";

/** Değerin ondalığı: toplam satırının kuralı (kolonun ondalığı, miktarda birimin; ortalamalarda bir fazla; Sayı ondalıksız). */
export function cardDigits(fn: CardFn, col: ListColumn | undefined, unitDecimals?: number): number {
  if (fn === "count") return 0;
  const base = col?.decimals_from_unit ? unitDecimals ?? DEFAULT_UNIT_DECIMALS : col?.decimals ?? 0;
  return fn === "avg" || fn === "wavg" ? base + 1 : base;
}

/** Değer ekrandaki biçimle; yüzde kolonda yüzde (Sayı hariç). */
export function formatCardValue(v: number, fn: CardFn, col: ListColumn | undefined, unitDecimals?: number): string {
  const d = cardDigits(fn, col, unitDecimals);
  return col?.percent && fn !== "count" ? formatPercent(v, d) : formatNumber(v, d);
}

const shown = (v: number, fn: CardFn, col: ListColumn | undefined) => (col?.percent && fn !== "count" ? v * 100 : v);
const round = (v: number, d: number) => Math.round(v * 10 ** d) / 10 ** d;

/** Kuralın renkleri (yeni biçim ya da eski `color`). */
export function ruleColors(r: CardRule): { fill: string | null; text: string | null } {
  if (r.fill || r.text) return { fill: r.fill ?? null, text: r.text ?? null };
  const old = r.color ? LEGACY[r.color] : undefined;
  return old ? { fill: old.fill, text: old.text } : { fill: null, text: null };
}

/** İlk tutan renk kuralı (docs/12): ekranda yazan yuvarlanmış değere uygulanır; hedefe karşı kural hedef yoksa tutmaz; değer yoksa hiçbiri. */
export function cardRule(card: Card, value: number | null | undefined, col: ListColumn | undefined, unitDecimals?: number): CardRule | null {
  if (value === null || value === undefined) return null;
  const d = cardDigits(card.fn, col, unitDecimals);
  const v = round(shown(value, card.fn, col), d);
  for (const r of card.rules ?? []) {
    const raw = r.against === "target" ? card.target : r.value;
    if (raw === null || raw === undefined) continue;
    const ref = round(shown(raw, card.fn, col), d);
    const hit = r.op === "gt" ? v > ref : r.op === "ge" ? v >= ref : r.op === "lt" ? v < ref : r.op === "le" ? v <= ref : r.op === "eq" ? v === ref : v !== ref;
    if (hit) return r;
  }
  return null;
}

/** Kartın renkleri: koşulsuz renk, üstüne ilk tutan kuralın renkleri; zemin seçilip yazı seçilmemişse okunur yazı rengi. */
export function cardColors(card: Card, value: number | null | undefined, col: ListColumn | undefined, unitDecimals?: number): { fill: string | null; text: string | null } {
  const rule = cardRule(card, value, col, unitDecimals);
  const rc = rule ? ruleColors(rule) : { fill: null, text: null };
  const fill = rc.fill ?? card.fill ?? null;
  const text = rc.text ?? card.text ?? (fill ? suggestText(fill, DEFAULT_TEXT) : null);
  return { fill, text };
}

/** Alanın ve yöntemin sorunu (istek atılmadan; değer yerine "—" ve ipucunda neden): alan yok, metinde yalnız Sayı, ağırlık eksik. */
export function measureProblem(field: string | null | undefined, fn: CardFn | null | undefined, weight: string | null | undefined,
                               byField: Map<string, ListColumn>): string | null {
  const col = field ? byField.get(field) : undefined;
  if (!field || !fn) return T.problems.incomplete;
  if (!col) return T.problems.noField;
  if (fn !== "count" && !isNumeric(col)) return T.problems.notNumber;
  if (fn === "wavg") {
    const w = weight || col.aggregate_weight || null;
    if (!w || w === field || !isNumeric(byField.get(w))) return T.problems.weight;
  }
  return null;
}

/** Kartların sunucuya giden ölçüleri: geçerli değerler ve geçerli ikinci değerler (yarım düzenlenmiş kart istek atmaz; 422 olmaz). */
export function cardMeasures(cards: Card[], byField: Map<string, ListColumn>): MeasureSpec[] {
  const out: MeasureSpec[] = [];
  for (const c of cards) {
    if (!measureProblem(c.field, c.fn, c.weight, byField)) out.push({ id: c.id, field: c.field, fn: c.fn, ...(c.fn === "wavg" && c.weight ? { weight: c.weight } : {}) });
    const f = c.footer;
    if (f?.kind === "second" && f.field && f.fn && !measureProblem(f.field, f.fn, f.weight, byField)) {
      out.push({ id: c.id + SECOND, field: f.field, fn: f.fn, ...(f.fn === "wavg" && f.weight ? { weight: f.weight } : {}) });
    }
  }
  return out;
}

/** Alt bilginin türü: kayıtlı değilse hedef varsa "Hedef ve fark", yoksa "Yok" (demo düzeltmesinden önceki kartlar). */
export const footerKind = (card: Card): CardFooterKind => card.footer?.kind ?? (card.target !== null && card.target !== undefined ? "target" : "none");

/** Yeni kart: tablonun görünen ilk sayı kolonu (yoksa ilk kolon), Toplam (sayı değilse Sayı); başlık alanın etiketi. */
export function newCard(columns: ListColumn[], visible: string[], cards: Card[]): Card {
  const shownCols = visible.map((f) => columns.find((c) => c.field === f)).filter((c): c is ListColumn => Boolean(c));
  const col = shownCols.find(isNumeric) ?? shownCols[0] ?? columns[0];
  const used = new Set(cards.map((c) => c.id));
  let n = 1;
  while (used.has(`c${n}`)) n += 1;
  return { id: `c${n}`, title: col?.label ?? "", field: col?.field ?? "", fn: isNumeric(col) ? "sum" : "count" };
}

/** Hedefe göre durum: "▲ 2" (değer hedefin üstünde) ya da "▼ 3"; hedef yöne göre iyileşme ya da kötüleşme rengi. */
function TargetNote({ value, target, good, format }: { value: number | null; target: number; good: GoodDirection; format(v: number): string }) {
  const d = value === null ? null : value - target;
  const tone = toneOf(d, good);
  const arrow = arrowOf(d);
  return (
    <p className="sc-summary-foot sc-num" data-testid="card-foot">
      {T.targetText(format(target))}
      {d !== null && <>{" · "}<span className="sc-summary-delta" style={toneStyle(tone, false)} data-tone={tone}>{arrow ? `${arrow} ` : ""}{format(Math.abs(d))}</span></>}
    </p>
  );
}

/** Tek kart. value undefined: henüz gelmedi (boş); null: değer yok ("—", nedeni ipucunda). */
export function SummaryCard({ card, column, columns = [], weightLabel, value, mixed = false, unitDecimals, problem, second, compare, names, good }: {
  card: Card;
  column?: ListColumn;
  /** Bilinen kolonlar (ikinci değerin etiketi ve biçimi için). */
  columns?: ListColumn[];
  /** Ağırlıklı ortalamada ağırlık alanının etiketi (ipucunda). */
  weightLabel?: string;
  value: number | null | undefined;
  mixed?: boolean;
  unitDecimals?: number;
  /** Değer yoksa nedeni (ipucunda): istek hatası ya da eksik ayar. */
  problem?: string | null;
  /** İkinci değer (alt bilgi): değer, birimin ondalığı ve birimi; birimi karışıksa mixed. */
  second?: { value: number | null | undefined; decimals?: number; unit?: string; mixed?: boolean; problem?: string | null };
  /** Karşılaştırmalı kart (K-225): kendi plan (A) ve karşılaştırılan (B) yan yana, altında fark. */
  compare?: CompareValues | null;
  names?: { a: string; b: string };
  /** Karşılaştırma penceresindeki hedef yön (kartın kendi hedef yönü yoksa). */
  good?: GoodDirection | null;
}) {
  const fieldLabel = column?.short_label ?? column?.label ?? card.field;
  const title = card.title || fieldLabel;
  const fnText = card.fn === "wavg" && weightLabel ? T.weightedBy(weightLabel) : T.fns[card.fn];
  const fmt = (v: number) => formatCardValue(v, card.fn, column, unitDecimals);
  const fmtDiff = (v: number) => formatCardValue(v, card.fn === "count" ? "count" : "sum", column, unitDecimals);
  const direction: GoodDirection = card.good ?? good ?? "up";
  // karşılaştırmada renk ve hedef kendi planın (A) değerine bakar: kip açılıp kapanınca kartın rengi değişmez
  const own = compare ? compare.a : value;
  const has = own !== null && own !== undefined;
  const colors = cardColors(card, own, column, unitDecimals);
  const style: CSSProperties = { ...(colors.fill ? { backgroundColor: colors.fill } : {}), ...(colors.text ? { color: colors.text } : {}) };
  const painted = Boolean(colors.fill || colors.text);
  const target = card.target ?? null;
  const ratio = has && target !== null ? (target > 0 ? Math.min(1, Math.max(0, own / target)) : own >= target ? 1 : 0) : 0;
  const reason = mixed ? T.mixedUnits : problem ?? (value === null && !compare ? T.problems.noRows : null);
  const dash = (why: string | null) => (why ? <Tooltip content={why} focusable><span aria-label={why}>—</span></Tooltip> : "—");
  const kind = footerKind(card);

  let foot = null;
  if (compare) {
    const d = compare.d;
    const tone = toneOf(d, direction);
    const arrow = arrowOf(d);
    const pct = compare.p === null || compare.p === undefined ? "" : ` (${compare.p < 0 ? "−" : compare.p > 0 ? "+" : ""}${formatPercent(Math.abs(compare.p), 1)})`;
    const text = d === null || d === undefined ? "—" : `${arrow ? `${arrow} ` : ""}${fmtDiff(Math.abs(d))}${pct}`;
    foot = (
      <Tooltip content={tr.compare.diffDirection}>
        <p className="sc-summary-foot sc-num" data-testid="card-compare">
          <span className={`sc-summary-delta${tone === "neutral" ? " sc-muted" : ` is-${tone}`}`} style={toneStyle(tone, false)} data-tone={tone}>{text}</span>
        </p>
      </Tooltip>
    );
  } else if (kind === "target" && target !== null) {
    foot = <TargetNote value={has ? own : null} target={target} good={direction} format={fmtDiff} />;
  } else if (kind === "second" && card.footer?.field) {
    const f = card.footer;
    const col = columns.find((c) => c.field === f.field);
    const label = col?.short_label ?? col?.label ?? f.field ?? "";
    const fn2 = f.fn ?? "count";
    const v2 = second?.value;
    const why = second?.mixed ? T.mixedUnits : second?.problem ?? (v2 === null ? T.problems.noRows : null);
    const shownValue = v2 === null || v2 === undefined ? (v2 === null || why ? "—" : " ")
      : `${formatCardValue(v2, fn2, col, second?.decimals)}${second?.unit ? ` ${second.unit}` : ""}`;
    foot = (
      <Tooltip content={`${label} · ${T.fns[fn2]}: ${why ?? shownValue}`}>
        <p className="sc-summary-foot sc-num" data-testid="card-foot" aria-label={why ? `${label} — ${why}` : undefined}>{label} {shownValue}</p>
      </Tooltip>
    );
  } else if (kind === "text" && card.footer?.text) {
    foot = <p className="sc-summary-foot" data-testid="card-foot">{card.footer.text}</p>;
  }

  return (
    <section className={`sc-card sc-kpi sc-summary-card${painted ? " is-painted" : ""}${compare ? " is-compare" : ""}`} aria-label={title} style={style}>
      <Tooltip content={<>{title}<br />{fieldLabel} · {fnText}</>}>
        <span className="sc-summary-title">{title}</span>
      </Tooltip>
      {compare ? (
        <div className="sc-summary-pair" data-testid="card-pair">
          {(["a", "b"] as const).map((side) => {
            const v = compare[side];
            return (
              <div key={side} className="sc-summary-side">
                <span className="sc-summary-plan">{names?.[side] ?? side.toUpperCase()}</span>
                <p className="sc-summary-value sc-num" data-testid={`card-value-${side}`}>
                  {v === null || v === undefined ? dash(mixed ? T.mixedUnits : problem ?? T.problems.noRows) : fmt(v)}
                </p>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="sc-summary-value sc-num" data-testid="card-value">
          {has ? fmt(own) : value === null ? dash(reason) : " "}
        </p>
      )}
      {target !== null && !compare && (
        <span className="sc-progress sc-summary-bar" role="progressbar" aria-label={T.target} aria-valuemin={0} aria-valuemax={100}
              aria-valuenow={Math.round(ratio * 100)}>
          <span className="sc-progress-fill" style={{ width: `${ratio * 100}%`, ...(colors.text ? { background: colors.text } : {}) }} />
        </span>
      )}
      {foot}
    </section>
  );
}

/** Kart satırı: görünümün üstünde, eşit genişlikte ve eşit yükseklikte kartlar (docs/12). Kart yoksa çizilmez. Karşılaştırma kipinde (K-225) aynı
 *  kartlar karşılaştırmalı. error: isteğin hatası (bütün kartların ipucunda). */
export function SummaryCards({ cards, columns, data, failed = false, error, compare }: {
  cards: Card[];
  columns: ListColumn[];
  data: TotalsResponse | null;
  failed?: boolean;
  error?: string | null;
  compare?: CompareSpec | null;
}) {
  const names = useCompareNames(compare);
  if (!cards.length) return null;
  const byField = new Map(columns.map((c) => [c.field, c]));
  const failedWhy = failed ? T.problems.failed(error ?? null) : null;
  return (
    <div className="sc-summary-cards" role="group" aria-label={T.row} style={{ gridTemplateColumns: `repeat(${cards.length}, minmax(0, 1fr))` }}>
      {cards.map((c) => {
        const col = byField.get(c.field);
        const weight = c.fn === "wavg" ? c.weight ?? col?.aggregate_weight ?? null : null;
        const local = measureProblem(c.field, c.fn, c.weight, byField);
        const value = local || failed ? null : data?.measures ? (data.measures[c.id] ?? null) : undefined;
        const f = c.footer;
        const sid = c.id + SECOND;
        const local2 = f?.kind === "second" ? measureProblem(f.field, f.fn, f.weight, byField) : null;
        const second = f?.kind === "second" ? {
          value: local2 || failed ? null : data?.measures ? (data.measures[sid] ?? null) : undefined,
          decimals: data?.measure_decimals?.[sid], unit: data?.measure_units?.[sid], mixed: Boolean(data?.measure_mixed?.includes(sid)),
          problem: local2 ?? failedWhy,
        } : undefined;
        return (
          <SummaryCard key={c.id} card={c} column={col} columns={columns} weightLabel={weight ? byField.get(weight)?.label ?? weight : undefined}
                       value={value} mixed={Boolean(data?.measure_mixed?.includes(c.id))} problem={local ?? failedWhy} second={second}
                       compare={compare && !failed && !local ? data?.compare_measures?.[c.id] ?? null : null} names={names}
                       good={compare?.good?.[c.field] ?? null} unitDecimals={data?.measure_decimals?.[c.id]} />
        );
      })}
    </div>
  );
}

/** Yönetim paneli (⚙ › "Özet kartlarını yönet"): kartlar kapalı liste (başlık, ↑↓, ✕), tıklayınca ayarları açılır, yeniden tıklayınca kapanır;
 *  "+ Kart ekle" (6'da gizli). readOnly: kişisel ya da başkasının görünümü. */
export function SummaryCardsPanel({ cards, columns, baseColumns, visible, relations = [], loadRelated, onRelated, used = [], readOnly = false, onChange, onClose }: {
  cards: Card[];
  /** Bilinen bütün kolonlar (tablonun kolonları, hesaplanan ve tanınan ilişkili kolonlar): etiket ve tip için. */
  columns: ListColumn[];
  /** Seçicinin üst listesi (tablonun kendi kolonları ve hesaplanan alanlar). */
  baseColumns: ListColumn[];
  /** Tablonun görünen alanları (yeni kartın alanı). */
  visible: string[];
  relations?: RelationHeading[];
  loadRelated?(path: string): Promise<RelatedCatalog>;
  /** Seçilen ilişkili alan tabloya kolon eklenmeden tanınır. */
  onRelated?(columns: ListColumn[]): void;
  /** İlişkili alan sınırına sayılan alanlar. */
  used?: string[];
  readOnly?: boolean;
  onChange(next: Card[]): void;
  onClose(): void;
}) {
  const [openId, setOpenId] = useState<string | null>(null);
  const byField = new Map(columns.map((c) => [c.field, c]));
  const label = (f: string | null | undefined) => (f ? byField.get(f)?.label ?? f : "");
  const move = (i: number, d: number) => {
    const next = [...cards];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    onChange(next);
  };
  const add = () => {
    const card = newCard(columns, visible, cards);
    onChange([...cards, card]);
    setOpenId(card.id);
  };
  const heading = <span className="sc-summary-panel-title">{T.manage}</span>;

  return (
    <SettingsAside label={T.manage} className="sc-pivot-panel sc-summary-panel">
      <div className="sc-pivot-panel-head">
        {readOnly ? <Tooltip content={T.readOnly} focusable>{heading}</Tooltip> : heading}
        <button type="button" className="sc-tool-btn" aria-label={T.close} title={T.close} onClick={onClose}><X aria-hidden="true" /></button>
      </div>
      <div className="sc-summary-panel-body">
        {cards.length === 0 && <p className="sc-muted">{T.empty}</p>}
        <ol className="sc-tabs-list sc-summary-edit-list">
          {cards.map((c, i) => {
            const name = T.card(i + 1, c.title || label(c.field));
            const isOpen = openId === c.id;
            const fnText = T.fns[c.fn];
            return (
              <li key={c.id} className={`sc-tabs-row sc-summary-edit${isOpen ? " is-open" : ""}`} aria-label={name}>
                <div className="sc-tabs-row-head">
                  <div className="sc-tabs-move">
                    {!readOnly && (
                      <>
                        <button type="button" className="sc-tool-btn" aria-label={`${T.up}: ${name}`} title={T.up} disabled={i === 0}
                                onClick={() => move(i, -1)}><ArrowUp aria-hidden="true" /></button>
                        <button type="button" className="sc-tool-btn" aria-label={`${T.down}: ${name}`} title={T.down} disabled={i === cards.length - 1}
                                onClick={() => move(i, 1)}><ArrowDown aria-hidden="true" /></button>
                      </>
                    )}
                  </div>
                  <button type="button" className="sc-tabs-row-main" aria-expanded={isOpen} aria-label={T.edit(name)}
                          onClick={() => setOpenId(isOpen ? null : c.id)}>
                    <span className="sc-tabs-row-name">{name}</span>
                    <span className="sc-tabs-row-sub">{label(c.field)} · {fnText}</span>
                  </button>
                  <div className="sc-tabs-row-actions">
                    {!readOnly && (
                      <button type="button" className="sc-tool-btn" aria-label={`${T.remove}: ${name}`} title={T.remove}
                              onClick={() => onChange(cards.filter((_, j) => j !== i))}><X aria-hidden="true" /></button>
                    )}
                  </div>
                </div>
                {isOpen && (
                  <CardEditor card={c} name={name} byField={byField} baseColumns={baseColumns} relations={relations} loadRelated={loadRelated}
                              onRelated={onRelated} used={used} readOnly={readOnly}
                              onChange={(patch) => onChange(cards.map((x, j) => (j === i ? { ...x, ...patch } : x)))} />
                )}
              </li>
            );
          })}
        </ol>
        {!readOnly && cards.length < CARD_MAX && (
          <button type="button" className="sc-chart-add" onClick={add}>
            <Plus aria-hidden="true" /> {T.add}
          </button>
        )}
      </div>
    </SettingsAside>
  );
}

/** Kartın ayarları (form grubu): Değer · Hedef · Alt bilgi · Renk · Renk kuralları. */
function CardEditor({ card: c, name, byField, baseColumns, relations, loadRelated, onRelated, used, readOnly, onChange }: {
  card: Card;
  name: string;
  byField: Map<string, ListColumn>;
  baseColumns: ListColumn[];
  relations: RelationHeading[];
  loadRelated?(path: string): Promise<RelatedCatalog>;
  onRelated?(columns: ListColumn[]): void;
  used: string[];
  readOnly: boolean;
  onChange(patch: Partial<Card>): void;
}) {
  const label = (f: string | null | undefined) => (f ? byField.get(f)?.label ?? f : "");
  const col = byField.get(c.field);
  const numeric = isNumeric(col);
  const pct = Boolean(col?.percent) && c.fn !== "count";
  const toInput = (v: number | null | undefined) => (v === null || v === undefined ? null : pct ? percentInput(v) : v);
  const fromInput = (v: number | null) => (v === null ? null : pct ? percentValue(v) : v);
  const digits = c.fn === "count" ? 0 : pct ? 2 : col?.decimals ?? 2;
  const weight = c.weight ?? col?.aggregate_weight ?? null;
  const footer = c.footer ?? { kind: footerKind(c) };
  const col2 = footer.field ? byField.get(footer.field) : undefined;
  const weight2 = footer.weight ?? col2?.aggregate_weight ?? null;
  const pick = (picked: ListColumn) => {
    if (picked.related) onRelated?.([picked]);
  };
  const pickField = (picked: ListColumn) => {
    pick(picked);
    const untouched = !c.title || c.title === label(c.field);   // elle değiştirilmemiş başlık yeni alanın adını alır
    const fn = isNumeric(picked) ? c.fn : "count";
    onChange({ field: picked.field, fn, weight: fn === "wavg" ? null : c.weight ?? null, ...(untouched ? { title: picked.label } : {}) });
  };
  const setFooter = (patch: Partial<NonNullable<Card["footer"]>>) => onChange({ footer: { ...footer, ...patch } });
  const changeFooterKind = (kind: CardFooterKind) => {
    if (kind === "second") {
      const first = footer.field ? byField.get(footer.field) : baseColumns.find((x) => isNumeric(x) && x.field !== c.field) ?? baseColumns.find(isNumeric);
      onChange({ footer: { kind, field: first?.field ?? null, fn: footer.fn ?? (isNumeric(first) ? "sum" : "count"), weight: footer.weight ?? null } });
    } else onChange({ footer: { kind, ...(kind === "text" ? { text: footer.text ?? "" } : {}) } });
  };
  const setRule = (k: number, patch: Partial<CardRule>) => onChange({ rules: (c.rules ?? []).map((r, j) => {
    if (j !== k) return r;
    const next = { ...r, ...patch };
    if ("fill" in patch || "text" in patch) {   // eski biçimdeki kural renk değişince yeni biçime geçer
      const old = ruleColors(r);
      return { op: next.op, against: next.against, value: next.value, fill: "fill" in patch ? patch.fill ?? null : old.fill, text: "text" in patch ? patch.text ?? null : old.text };
    }
    return next;
  }) });
  const fnOptions = (isNum: boolean) => CARD_FNS.map((fn) => ({ value: fn, label: T.fns[fn], disabled: !isNum && fn !== "count" }));
  const weightProblem = c.fn === "wavg" && measureProblem(c.field, c.fn, c.weight, byField) === T.problems.weight ? T.problems.weight : undefined;
  const weight2Problem = footer.kind === "second" && footer.fn === "wavg" && measureProblem(footer.field, footer.fn, footer.weight, byField) === T.problems.weight
    ? T.problems.weight : undefined;

  return (
    <div className="sc-tabs-editor sc-summary-edit-body">
      <FormGroup title={T.groups.value}>
        <TextField label={T.title} value={c.title} maxLength={40} disabled={readOnly} onChange={(title) => onChange({ title })} />
        <FormPair>
          <FieldSelect label={T.field} value={label(c.field)} columns={baseColumns} relations={relations} loadRelated={loadRelated} used={used}
                       disabled={readOnly} onPick={pickField} />
          <SelectField label={T.fn} value={c.fn} disabled={readOnly} options={fnOptions(numeric)}
                       onChange={(fn) => onChange({ fn: fn as CardFn, weight: fn === "wavg" ? c.weight ?? col?.aggregate_weight ?? null : null })} />
        </FormPair>
        {c.fn === "wavg" && (
          <FieldSelect label={T.weight} value={label(weight)} columns={baseColumns} relations={relations} loadRelated={loadRelated} used={used}
                       disabled={readOnly} allowed={(x) => isNumeric(x) && x.field !== c.field}
                       onPick={(picked) => { pick(picked); onChange({ weight: picked.field }); }} />
        )}
        {weightProblem && <p className="sc-field-error" role="alert">{weightProblem}</p>}
      </FormGroup>
      <FormGroup title={T.groups.target}>
        <FormPair>
          <NumberField label={T.target} value={toInput(c.target)} decimals={digits} disabled={readOnly}
                       onChange={(v) => onChange({ target: fromInput(v) })} />
          <Segment<GoodDirection> label={tr.compare.good} value={c.good ?? "up"}
                                  options={[{ value: "up", label: T.goodUp, disabled: readOnly }, { value: "down", label: T.goodDown, disabled: readOnly }]}
                                  onChange={(good) => onChange({ good })} />
        </FormPair>
      </FormGroup>
      <FormGroup title={T.groups.footer}>
        <SelectField label={T.footer} value={footer.kind} disabled={readOnly}
                     options={CARD_FOOTERS.map((k) => ({ value: k, label: T.footers[k] }))} onChange={(k) => changeFooterKind(k as CardFooterKind)} />
        {footer.kind === "target" && c.target === null || footer.kind === "target" && c.target === undefined
          ? <p className="sc-field-help sc-muted">{T.footerNeedsTarget}</p> : null}
        {footer.kind === "second" && (
          <>
            <FormPair>
              <FieldSelect label={T.secondField} value={label(footer.field)} columns={baseColumns} relations={relations} loadRelated={loadRelated} used={used}
                           disabled={readOnly}
                           onPick={(picked) => { pick(picked); setFooter({ field: picked.field, fn: isNumeric(picked) ? footer.fn ?? "sum" : "count", weight: null }); }} />
              <SelectField label={T.secondFn} value={footer.fn ?? "count"} disabled={readOnly} options={fnOptions(isNumeric(col2))}
                           onChange={(fn) => setFooter({ fn: fn as CardFn, weight: fn === "wavg" ? footer.weight ?? col2?.aggregate_weight ?? null : null })} />
            </FormPair>
            {footer.fn === "wavg" && (
              <FieldSelect label={T.secondWeight} value={label(weight2)} columns={baseColumns} relations={relations} loadRelated={loadRelated} used={used}
                           disabled={readOnly} allowed={(x) => isNumeric(x) && x.field !== footer.field}
                           onPick={(picked) => { pick(picked); setFooter({ weight: picked.field }); }} />
            )}
            {weight2Problem && <p className="sc-field-error" role="alert">{weight2Problem}</p>}
          </>
        )}
        {footer.kind === "text" && (
          <TextField label={T.footerText} value={footer.text ?? ""} maxLength={60} disabled={readOnly} onChange={(text) => setFooter({ text })} />
        )}
      </FormGroup>
      <FormGroup title={T.groups.color}>
        <FormPair>
          <ColorFieldRO label={T.fill} value={c.fill ?? undefined} readOnly={readOnly} onChange={(fill) => onChange({ fill: fill ?? null })} />
          <ColorFieldRO label={T.text} value={c.text ?? undefined} readOnly={readOnly} onChange={(text) => onChange({ text: text ?? null })} />
        </FormPair>
      </FormGroup>
      <FormGroup title={T.rules}>
        {(c.rules ?? []).length === 0 && <p className="sc-muted sc-summary-rules-empty">{T.noRules}</p>}
        {(c.rules ?? []).map((r, k) => {
          const rc = ruleColors(r);
          return (
            <div key={k} className="sc-summary-rule" role="group" aria-label={`${T.rules} ${k + 1}`}>
              <div className="sc-summary-rule-cond">
                <select className="sc-input sc-select" aria-label={T.op} value={r.op} disabled={readOnly}
                        onChange={(e) => setRule(k, { op: e.target.value as CardOp })}>
                  {CARD_OPS.map((op) => <option key={op} value={op}>{T.ops[op]}</option>)}
                </select>
                <Segment<"value" | "target"> label={T.against} hideLabel value={r.against}
                                             options={[{ value: "value", label: T.againstValue, disabled: readOnly },
                                                       { value: "target", label: T.againstTarget, disabled: readOnly }]}
                                             onChange={(against) => setRule(k, { against, value: against === "value" ? r.value ?? 0 : null })} />
                {r.against === "value" ? (
                  <NumberField label={T.value} value={toInput(r.value)} decimals={digits} disabled={readOnly}
                               onChange={(v) => setRule(k, { value: fromInput(v) ?? 0 })} />
                ) : <span />}
                {!readOnly ? (
                  <button type="button" className="sc-tool-btn" aria-label={`${T.removeRule} ${k + 1}`} title={T.removeRule}
                          onClick={() => onChange({ rules: (c.rules ?? []).filter((_, j) => j !== k) })}><X aria-hidden="true" /></button>
                ) : <span />}
              </div>
              <FormPair>
                <ColorFieldRO label={T.fill} value={rc.fill ?? undefined} readOnly={readOnly} onChange={(fill) => setRule(k, { fill: fill ?? null })} />
                <ColorFieldRO label={T.text} value={rc.text ?? undefined} readOnly={readOnly} onChange={(text) => setRule(k, { text: text ?? null })} />
              </FormPair>
            </div>
          );
        })}
        {!readOnly && (c.rules ?? []).length < CARD_MAX_RULES && (
          <button type="button" className="sc-chart-add" aria-label={`${T.addRule}: ${name}`}
                  onClick={() => onChange({ rules: [...(c.rules ?? []), { op: "gt", against: "value", value: 0, fill: NEW_RULE.fill, text: NEW_RULE.text }] })}>
            <Plus aria-hidden="true" /> {T.addRule}
          </button>
        )}
      </FormGroup>
    </div>
  );
}

/** Standart renk seçici (tam palet); salt okunurda yalnız rengi gösterir. */
function ColorFieldRO({ label, value, readOnly, onChange }: { label: string; value?: string; readOnly: boolean; onChange(hex: string | undefined): void }) {
  if (!readOnly) return <ColorPicker label={label} value={value} onChange={onChange} />;
  return (
    <div className="sc-field sc-color-field">
      <span className="sc-field-label">{label}</span>
      <button type="button" className="sc-color-button" disabled aria-label={tr.table.colorChoose(label, value ?? tr.table.colorNone)}>
        <span className={`sc-swatch${value ? "" : " is-empty"}`} style={value ? { backgroundColor: value } : undefined} />
        <span className="sc-num">{value ?? tr.table.colorNone}</span>
      </button>
    </div>
  );
}
