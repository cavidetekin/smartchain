// Gantt çizimi (K-208, docs/12 "Gantt standardı"): solda sabit satır başlığı sütunları (genişlik sürüklenerek değişir; sütunda isteğe bağlı alt
// satır), tek satır zaman ekseni (haftalık "H7 · 08.02", aylık "Haz 2027"; tam tarih aralığı ipucunda), bugün çizgisi, bölmeler ve kutu eksenleri,
// çok dönemli kutular (Başlangıç'tan Bitiş'e), açıklama şeridi. Kendi bileşenimiz, dış kütüphane yok. Bileşen veri bilmez: satırları, dönemleri ve
// kutuları kullanan ekran verir. Yakınlaştırma yalnız sütun genişliğini değiştirir (Ctrl + tekerlek imlecin altındaki dönemi yerinde tutar). Satırlar
// dikey sanal kaydırmayla çizilir. Tek tık kutuyu seçer (çerçeve), Ctrl + tık seçime ekler ya da çıkarır, satır başlığına tık satırı seçer (seçimin
// kuralını kullanan katman tutar; K-213 madde 12); sağ tık menüsünü açar; çift tık bu adımda bir şey yapmaz (ileride Düzenle).
// İpucu uygulamanın ortak ipucu bileşeniyle (iki sütunlu tablo; ~0,6 sn gecikmeli, kutuya asılı). Odak: ilgili kutular belirgin, ötekiler soluk; İlişkili (pegging) odağında oklar.
// Sürükle-bırak: olayı karşılayan ekran (onMove) varken, izinli eksende, yetkisi olana; sabitlenmiş kayıt taşınmaz; hedef dönem vurgulanır, çok
// dönemli kutu uzunluğunu korur; bırakınca yalnız olay, plan değişmez. Karşılayan ekran yoksa kutu sürüklenmez, imleç değişmez (8.7 ve 8.8'de açılır).
import { useVirtualizer } from "@tanstack/react-virtual";
import { type KeyboardEvent as ReactKeyboardEvent, type MouseEvent as ReactMouseEvent, memo, type Ref, useEffect, useImperativeHandle, useLayoutEffect, useMemo, useRef, useState } from "react";

import { tr } from "../../i18n/tr";
import { formatCell } from "../../table/DataTable";
import { RuleIconView } from "../../table/RuleIcon";
import type { Row } from "../../table/types";
import { iconColor } from "../../table/rules";
import { FloatingTip, type TipRow, TipTable, useDelayedTip } from "../Tooltip";
import {
  type AxisLayout, boxKey, colorOf, type Columns, fillRatio, fitZoom, type GanttAxis, type GanttBox, type GanttConfig, type GanttPeriod, type GanttRange,
  type GanttRow, headerRem, iconsOf, inRange, layoutBoxes, legendOf, type LegendItem, periodHeader, placeBox, type PlacedBox, placeRow, PX,
  ROW_COLUMN_MAX, ROW_COLUMN_MIN, type RowPlace, SEPARATORS, textOn, timeAxis, type TimeAxis, valueColors, WEIGHTS,
} from "./ganttModel";

const T = tr.gantt;
export const GANTT_ZOOM_MIN = 0.1;
export const GANTT_ZOOM_MAX = 2;
const OVERSCAN = 10;
const TEXT_MIN_REM = 1.7;        // bundan dar kutuda yazı çizilmez
const rem = (px: number) => `${px / PX}rem`;

export interface GanttAxisData { columns: Columns; boxes: readonly GanttBox[] }
export interface GanttPick { axis: number; box: GanttBox }
/** Taşıma olayı: kutu, eski ve yeni dönem (dönem başları); plan değişmez. */
export interface GanttMove { axis: number; box: GanttBox; from: string; to: string; fromEnd: string; toEnd: string }
/** Kutunun görünür kısmının anlık görüntüsü (PNG): ölçüler CSS px, görünür bölgeye göre. */
export interface GanttSnapshot {
  width: number; height: number; header: number; axisHeight: number;
  heads: { label: string; x: number; w: number; today: boolean }[];
  rowHeads: { label: string; x: number; w: number }[];
  rows: { y: number; h: number; cells: { title: string; sub: string; x: number; w: number }[] }[];
  boxes: { x: number; y: number; w: number; h: number; color: string; text: string; fill: { ratio: number; vertical: boolean } | null; dim: boolean }[];
  legend: LegendItem[]; notes: readonly string[];
}
export interface GanttApi {
  fit(): number;
  /** all: bütün satırlar ve (dönem filtresindeki) bütün dönemler, kaydırmadan bağımsız; yoksa ekranda görünen bölge. */
  snapshot(options?: { all?: boolean }): GanttSnapshot | null;
}
/** Odak: kutunun durumu ("on" belirgin, "off" soluk, null etkilenmez). */
export type FocusOf = (axis: number, box: GanttBox) => "on" | "off" | null;
/** Sürükleme izni: true, ya da neden (ipucunda); undefined: eksende izin yok. */
export type DragOf = (axis: number, box: GanttBox) => true | string | undefined;

interface Prepared { axis: GanttAxis; columns: Columns; layout: AxisLayout; byValue: Map<string, string> }
interface Geo { key: string; axis: number; placed: PlacedBox; left: number; width: number; top: number; height: number; stretch: boolean }

/** Satırın kutularının yeri: left ve width rem (izleğin başından), top ve height px. Dönem filtresinin dışında kalan kısım kırpılır. */
function rowGeometry(rowId: number, place: RowPlace, prepared: readonly Prepared[], time: TimeAxis, lo: number): Geo[] {
  const out: Geo[] = [];
  const hi = lo + time.columns.length - 1;
  const inset = place.inset / PX;
  for (const ap of place.axes) {
    const p = prepared[ap.axis];
    for (const placed of p.layout.byRow.get(rowId) ?? []) {
      const a = Math.max(placed.from, lo), b = Math.min(placed.to, hi);
      if (a > b) continue;
      const ca = time.columns[a - lo], cb = time.columns[b - lo];
      const at = placeBox(ap, placed, ap.boxHeight);
      const left = ca.x + at.fx * ca.width + inset, right = cb.x + (at.fx + at.fw) * cb.width - inset;
      out.push({ key: boxKey(ap.axis, placed.box), axis: ap.axis, placed, left, width: Math.max(inset, right - left), top: at.top, height: ap.boxHeight, stretch: ap.stretch });
    }
  }
  return out;
}

function boxParts(axis: GanttAxis, box: GanttBox, columns: Columns): { field: string; text: string; weight: number }[] {
  return axis.info.flatMap((f) => {
    const c = columns.get(f);
    const text = c ? formatCell(c, box.values[f], box.values as Row) : "";
    return text ? [{ field: f, text, weight: WEIGHTS[axis.weights[f] ?? "normal"] }] : [];
  });
}

export function tipRows(axis: GanttAxis, box: GanttBox, columns: Columns): TipRow[] {
  const rows: TipRow[] = axis.tip.flatMap((f) => {
    const c = columns.get(f);
    return c ? [{ key: f, label: c.label, value: formatCell(c, box.values[f], box.values as Row), numeric: c.type === "number" || c.type === "integer" || c.type === "date" }] : [];
  });
  // gerçek tarihler (ufkun dışına taşan kutuda dönemden farklıdır)
  const date = (field: string | null, value: string | null | undefined) => {
    if (!field || !value || axis.tip.includes(field)) return;
    const c = columns.get(field);
    rows.push({ key: `_${field}`, label: c?.label ?? field, value: c ? formatCell(c, value) : value, numeric: true });
  };
  date(axis.start, box.dates?.start);
  date(axis.end, box.dates?.end);
  return rows;
}

const RowView = memo(function RowView({ place, geos, prepared, time, picked, focusOf, dragOf, drop, onPick, onMenu, onHover, onDragStart }: {
  place: RowPlace; geos: Geo[]; prepared: readonly Prepared[]; time: TimeAxis; picked: ReadonlySet<string> | null;
  focusOf?: FocusOf; dragOf?: DragOf; drop: { left: number; width: number; top: number; height: number } | null;
  onPick(pick: GanttPick, toggle: boolean): void; onMenu(pick: GanttPick, e: ReactMouseEvent<HTMLElement>): void;
  onHover(geo: Geo | null, e?: ReactMouseEvent<HTMLElement>): void; onDragStart(geo: Geo, e: ReactMouseEvent<HTMLElement>): void;
}) {
  return (
    <div className="sc-gantt-track" style={{ width: `${time.width}rem` }}>
      {time.columns.map((c) => <div key={c.period.start} className="sc-gantt-cell" style={{ left: `${c.x}rem`, width: `${c.width}rem` }} />)}
      {place.bands.map((b, i) => (b.fx === 0 && b.fw === 1
        ? <div key={`b${i}`} className="sc-gantt-band" style={{ top: rem(b.y), left: 0, width: `${time.width}rem` }} />
        : time.columns.map((c) => <div key={`b${i}-${c.period.start}`} className="sc-gantt-band"
                                       style={{ top: rem(b.y), left: `${c.x + b.fx * c.width}rem`, width: `${b.fw * c.width}rem` }} />)))}
      {place.seps.map((s, i) => time.columns.map((c) => (
        <div key={`s${i}-${c.period.start}`} className="sc-gantt-sep"
             style={{ left: `${c.x + s.fx * c.width}rem`, ...(s.top === null ? { top: 0, bottom: 0 } : { top: rem(s.top), height: rem(s.height ?? 0) }) }} />)))}
      {drop && <div className="sc-gantt-drop" data-testid="gantt-drop" style={{ left: `${drop.left}rem`, width: `${drop.width}rem`, top: rem(drop.top), height: rem(drop.height) }} />}
      {geos.map((g) => {
        const p = prepared[g.axis];
        const box = g.placed.box;
        const fill = p.axis.look === "fill" && p.axis.fill !== null;
        const color = colorOf(p.axis, box, p.columns, p.byValue);
        const parts = g.width >= TEXT_MIN_REM ? boxParts(p.axis, box, p.columns) : [];
        const icons = fill ? [] : iconsOf(p.axis, box, p.columns);
        const focus = focusOf?.(g.axis, box) ?? null;
        const drag = dragOf?.(g.axis, box);
        const label = [...p.axis.tip.map((f) => { const c = p.columns.get(f); return c ? `${c.label}: ${formatCell(c, box.values[f], box.values as Row)}` : ""; }).filter(Boolean),
          parts.map((x) => x.text).join(SEPARATORS[p.axis.separator])].filter(Boolean).join(" · ") || T.box;
        const ratio = fillRatio(p.axis, box);
        const text = parts.map((x, i) => <span key={x.field} style={{ fontWeight: x.weight }}>{i > 0 ? SEPARATORS[p.axis.separator] : ""}{x.text}</span>);
        const on = picked?.has(g.key) ?? false;
        return (
          <button key={g.key} type="button" data-box={g.key} aria-label={label} aria-pressed={on}
                  className={`sc-gantt-box${fill ? " is-fill" : ""}${g.stretch ? " is-vertical" : ""}${on ? " is-picked" : ""}`
                    + `${focus === "on" ? " is-focus" : focus === "off" ? " is-dim" : ""}${drag === true ? " is-draggable" : typeof drag === "string" ? " is-locked" : ""}`}
                  style={{ left: `${g.left}rem`, width: `${g.width}rem`, top: rem(g.top), height: rem(g.height), ...(fill ? {} : { background: color, color: textOn(color) }) }}
                  onClick={(e) => onPick({ axis: g.axis, box }, e.ctrlKey || e.metaKey)} onContextMenu={(e) => onMenu({ axis: g.axis, box }, e)}
                  onMouseEnter={(e) => onHover(g, e)} onMouseLeave={() => onHover(null)}
                  onMouseDown={(e) => { if (drag === true && e.button === 0) onDragStart(g, e); }}>
            {fill
              ? <>
                  <span className="sc-gantt-fill" data-fill={Math.round(ratio * 100)} style={{ [g.stretch ? "height" : "width"]: `${ratio * 100}%`, background: color }} />
                  {/* yazı dolgunun üstüne geliyorsa (dikeyde üstte, yatayda solda) dolgu rengine göre okunur renkte */}
                  <span className="sc-gantt-box-text sc-num" style={ratio >= (g.stretch ? 0.85 : 0.3) ? { color: textOn(color) } : undefined}>{text}</span>
                </>
              : <>
                  <span className="sc-gantt-box-text">{text}</span>
                  {icons.length > 0 && <span className="sc-gantt-box-icons">{icons.map((ic) => <RuleIconView key={ic.icon} name={ic.icon} color={ic.color ?? undefined} />)}</span>}
                </>}
          </button>
        );
      })}
    </div>
  );
});

function RowHead({ row, columns, picked, onPick, onMenu }: {
  row: GanttRow; columns: GanttConfig["row"]["columns"]; picked: boolean;
  /** Tık: satırın bütün kutularını seçer (verilmezse satır başlığı tıklanmaz). */
  onPick?(row: number): void;
  onMenu?(row: number, anchor: HTMLElement): void;
}) {
  const name = row.cells.map((c) => c.title).filter(Boolean).join(" · ");
  return (
    <div className={`sc-gantt-rh${onPick ? " is-pickable" : ""}${picked ? " is-picked" : ""}`}
         {...(onPick ? {
           role: "button", tabIndex: 0, "aria-pressed": picked, "aria-label": T.rowPick(name), onClick: () => onPick(row.id),
           onKeyDown: (e: ReactKeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(row.id); } },
         } : {})}
         onContextMenu={onMenu ? (e) => { e.preventDefault(); onMenu(row.id, e.currentTarget); } : undefined}>
      {columns.map((c, i) => {
        const cell = row.cells[i] ?? { title: "", sub: "" };
        return (
          <div key={i} className="sc-gantt-rh-cell" style={{ width: `${c.width}rem` }} title={cell.sub ? `${cell.title} · ${cell.sub}` : cell.title}>
            <div className="sc-gantt-rh-text">
              <span className="sc-gantt-rh-title">{cell.title}</span>
              {c.sub && <span className="sc-gantt-rh-sub">{cell.sub}</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function Gantt({ rows, rowLabels, periods, range = null, today, config, data, zoom, onZoom, picked, pickedRow = null, onPick, onRowPick, onRowMenu, onMenu, fontSize, api, notes,
                        legend: showLegend = true, emptyPeriods, focusOf, arrows, dragOf, onMove, onColumnWidth }: {
  rows: readonly GanttRow[];
  /** Satır başlığı sütunlarının adları (satır tablosunun alan etiketleri). */
  rowLabels: readonly string[];
  /** Senaryonun bütün plan dönemleri; dönem filtresi `range` ile. */
  periods: readonly GanttPeriod[];
  range?: GanttRange | null;
  /** Bugün (ISO); dönemlerin içindeyse bugün çizgisi çizilir. */
  today: string | null;
  config: GanttConfig;
  /** Kutu eksenlerinin verisi, ayardaki eksen sırasıyla. */
  data: readonly GanttAxisData[];
  zoom: number;
  onZoom(zoom: number): void;
  /** Seçili kutuların anahtarları (çerçeveli; tek kutu ya da çoklu seçim). */
  picked: string | readonly string[] | null;
  /** Seçili satır (satır başlığı vurgulu: satırın tamamı seçili). */
  pickedRow?: number | null;
  /** Tek tık: kutuyu seçer; toggle: Ctrl (⌘) + tık, seçime ekler ya da çıkarır. */
  onPick(pick: GanttPick & { key: string }, toggle?: boolean): void;
  /** Satır başlığına tık: satırın bütün kutuları (verilmezse satır başlığı tıklanmaz). */
  onRowPick?(row: number): void;
  /** Satır başlığına sağ tık: satırın menüsü. */
  onRowMenu?(row: number, anchor: HTMLElement): void;
  /** Sağ tık: kutunun menüsü (kutu önce seçilir). */
  onMenu?(pick: GanttPick & { key: string }, anchor: HTMLElement): void;
  /** Yazı boyutu (px): satır yükseklikleri sanal kaydırma için px'e çevrilir. */
  fontSize: number;
  api?: Ref<GanttApi>;
  /** Açıklama şeridinin sonunda yazan notlar (ör. ufkun dışında kalan kutu sayısı). */
  notes?: readonly string[];
  /** Açıklama şeridi (renk kuralları ve notlar) görünür mü. */
  legend?: boolean;
  /** Dönem yokken yazan metin (ör. dönem filtresinde dönem kalmadı). */
  emptyPeriods?: string;
  focusOf?: FocusOf;
  /** Pegging okları: seçilen kutudan bağlı kutulara (yukarı: ihtiyacın sahibi, aşağı: karşılayan). */
  arrows?: { from: string; to: { key: string; direction: "up" | "down" }[] } | null;
  dragOf?: DragOf;
  onMove?(move: GanttMove): void;
  /** Satır başlığı sütununun genişliği sürüklenerek değişti (rem). */
  onColumnWidth?(index: number, width: number): void;
}) {
  const scroll = useRef<HTMLDivElement>(null);
  const visible = useMemo(() => inRange(periods, range), [periods, range]);
  const lo = visible.length ? periods.indexOf(visible[0]) : 0;
  const time = useMemo(() => timeAxis(visible, zoom, today), [visible, zoom, today]);
  const index = useMemo(() => new Map(periods.map((p, i) => [p.start, i])), [periods]);
  const head = headerRem(config);
  const prepared = useMemo<Prepared[]>(() => config.axes.map((axis, i) => {
    const d = data[i] ?? { columns: new Map(), boxes: [] };
    return { axis, columns: d.columns, layout: layoutBoxes(d.boxes, index, axis.stack), byValue: valueColors(axis.color, d.boxes, d.columns) };
  }), [config, data, index]);
  const places = useMemo(() => rows.map((r) => placeRow(config, prepared.map((p) => p.layout.most.get(r.id) ?? 0))), [rows, config, prepared]);
  const geometry = useMemo(() => rows.map((r, i) => rowGeometry(r.id, places[i], prepared, time, lo)), [rows, places, prepared, time, lo]);
  const legend = useMemo(() => legendOf(config, (source) => prepared.find((p) => p.axis.source === source)?.columns ?? new Map(), prepared.map((p) => p.byValue)),
                         [config, prepared]);
  const heightPx = (i: number) => Math.round((places[i]?.height ?? 44) * fontSize / PX);
  const offsets = useMemo(() => { let y = 0; return rows.map((_, i) => { const top = y; y += heightPx(i); return top; }); }, [rows, places, fontSize]);  // eslint-disable-line react-hooks/exhaustive-deps

  const virtualizer = useVirtualizer({ count: rows.length, getScrollElement: () => scroll.current, overscan: OVERSCAN, estimateSize: heightPx });
  useEffect(() => virtualizer.measure(), [places, fontSize, virtualizer]);

  // --- ipucu --------------------------------------------------------------------------------------------------------------------------
  // ~0,6 sn gecikmeli, kutuya asılı (fareyle gezmez); kutudan kutuya geçerken süre baştan başlar (K-213 madde 12)
  const { tip, later: showTip, hide: hideTip } = useDelayedTip<{ x: number; y: number; rows: TipRow[]; notes: string[] }>();
  const hover = useMemo(() => (g: Geo | null, e?: ReactMouseEvent<HTMLElement>) => {
    if (!g || !e) { hideTip(); return; }
    const p = prepared[g.axis];
    const box = e.currentTarget.getBoundingClientRect();
    const drag = onMove ? dragOf?.(g.axis, g.placed.box) : undefined;   // karşılayan ekran yoksa sürükleme notu da yok
    showTip({ x: box.left + Math.min(box.width / 2, 120), y: box.bottom, rows: tipRows(p.axis, g.placed.box, p.columns), notes: typeof drag === "string" ? [drag] : [] });
  }, [prepared, dragOf, onMove, showTip, hideTip]);

  // --- sürükle-bırak ----------------------------------------------------------------------------------------------------------------------
  const [drag, setDrag] = useState<{ key: string; row: number; geo: Geo; target: number } | null>(null);
  const dragged = useRef(false);
  const live = useRef({ zoom, onZoom, fontSize, time, lo, head, onMove, periods });
  live.current = { zoom, onZoom, fontSize, time, lo, head, onMove, periods };
  const colAt = (clientX: number): number | null => {
    const el = scroll.current;
    if (!el) return null;
    const { fontSize: px, time: t, head: h } = live.current;
    const x = (clientX - el.getBoundingClientRect().left + el.scrollLeft) / px - h;
    const i = t.columns.findIndex((c) => x >= c.x && x < c.x + c.width);
    return i < 0 ? (x < 0 ? 0 : t.columns.length - 1) : i;
  };
  const startDrag = useMemo(() => (g: Geo, e: ReactMouseEvent<HTMLElement>) => {
    const startCol = colAt(e.clientX);
    if (startCol === null) return;
    const span = g.placed.to - g.placed.from;
    let target = g.placed.from;
    hideTip();
    const move = (ev: MouseEvent) => {
      const col = colAt(ev.clientX);
      if (col === null) return;
      const { lo: base, periods: all } = live.current;
      target = Math.max(0, Math.min(all.length - 1 - span, g.placed.from + (col + base - (startCol + base))));
      if (target !== g.placed.from) dragged.current = true;
      setDrag({ key: g.key, row: g.placed.box.row, geo: g, target });
    };
    const up = () => {
      document.removeEventListener("mousemove", move);
      document.removeEventListener("mouseup", up);
      setDrag(null);
      const { periods: all, onMove: done } = live.current;
      if (target !== g.placed.from && done) {
        done({ axis: g.axis, box: g.placed.box, from: all[g.placed.from].start, to: all[target].start,
               fromEnd: all[g.placed.to].start, toEnd: all[target + span].start });
      }
      window.setTimeout(() => { dragged.current = false; }, 0);
    };
    document.addEventListener("mousemove", move);
    document.addEventListener("mouseup", up);
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  useImperativeHandle(api, () => ({
    fit: () => {
      const el = scroll.current;
      const available = el ? el.clientWidth / fontSize - head : 0;
      return Math.min(GANTT_ZOOM_MAX, Math.max(GANTT_ZOOM_MIN, fitZoom(visible, available)));
    },
    snapshot: (options) => {
      const el = scroll.current;
      if (!el) return null;
      const px = fontSize, axisH = fontSize * (32 / PX);
      const all = Boolean(options?.all);
      const fullHeight = axisH + rows.reduce((sum, _r, i) => sum + heightPx(i), 0);
      const left = all ? 0 : el.scrollLeft, top = all ? 0 : el.scrollTop;
      const width = all ? (head + time.width) * px : el.clientWidth, height = all ? fullHeight : el.clientHeight;
      const headPx = head * px;
      const inView = (x: number, w: number) => x + w > headPx && x < width;
      const heads = time.columns.map((c) => ({ label: periodHeader(c.period), x: headPx + c.x * px - left, w: c.width * px, today: c.today })).filter((h) => inView(h.x, h.w));
      let x = 0;
      const rowHeads = config.row.columns.map((c, i) => { const out = { label: rowLabels[i] ?? c.field, x, w: c.width * px }; x += c.width * px; return out; });
      const shotRows: GanttSnapshot["rows"] = [], boxes: GanttSnapshot["boxes"] = [];
      rows.forEach((r, i) => {
        const y = axisH + offsets[i] - top, h = heightPx(i);
        if (y + h <= axisH || y >= height) return;
        let cx = 0;
        shotRows.push({ y, h, cells: config.row.columns.map((c, k) => { const cell = { title: r.cells[k]?.title ?? "", sub: c.sub ? r.cells[k]?.sub ?? "" : "", x: cx, w: c.width * px }; cx += c.width * px; return cell; }) });
        for (const g of geometry[i]) {
          const p = prepared[g.axis], box = g.placed.box;
          const bx = headPx + g.left * px - left, bw = g.width * px;
          if (!inView(bx, bw)) continue;
          const fill = p.axis.look === "fill" && p.axis.fill !== null;
          boxes.push({ x: bx, y: y + (g.top * px) / PX, w: bw, h: (g.height * px) / PX, color: colorOf(p.axis, box, p.columns, p.byValue),
                       text: boxParts(p.axis, box, p.columns).map((t) => t.text).join(SEPARATORS[p.axis.separator]), fill: fill ? { ratio: fillRatio(p.axis, box), vertical: g.stretch } : null,
                       dim: focusOf?.(g.axis, box) === "off" });
        }
      });
      return { width, height, header: headPx, axisHeight: axisH, heads, rowHeads, rows: shotRows, boxes, legend: showLegend ? legend : [], notes: notes ?? [] };
    },
  }), [visible, fontSize, head, time, config, rows, offsets, geometry, prepared, focusOf, legend, notes, showLegend, rowLabels]);  // eslint-disable-line react-hooks/exhaustive-deps

  // Ctrl + tekerlek: imlecin altındaki dönem yerinde kalır (tarayıcının sayfa yakınlaştırması yerine)
  const focal = useRef<{ x: number; content: number; zoom: number } | null>(null);
  useEffect(() => {
    const el = scroll.current;
    if (!el) return undefined;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      const { zoom: z, onZoom: set, fontSize: px, head: h } = live.current;
      const next = Math.round(Math.min(GANTT_ZOOM_MAX, Math.max(GANTT_ZOOM_MIN, z * Math.exp(-e.deltaY * 0.002))) * 100) / 100;
      if (next === z) return;
      const x = e.clientX - el.getBoundingClientRect().left - h * px;
      focal.current = { x, content: el.scrollLeft + x, zoom: z };
      set(next);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);
  useLayoutEffect(() => {
    const f = focal.current, el = scroll.current;
    focal.current = null;
    if (f && el) el.scrollLeft = Math.max(0, f.content * (zoom / f.zoom) - f.x);
  }, [zoom]);

  const pickedKey = picked === null ? "" : typeof picked === "string" ? picked : picked.join("\n");
  const pickedSet = useMemo<ReadonlySet<string>>(() => new Set(pickedKey ? pickedKey.split("\n") : []), [pickedKey]);
  const pick = useRef({ onPick, onMenu });
  pick.current = { onPick, onMenu };
  const handlePick = useMemo(() => (p: GanttPick, toggle: boolean) => {
    if (dragged.current) return;
    pick.current.onPick({ ...p, key: boxKey(p.axis, p.box) }, toggle);
  }, []);
  const handleMenu = useMemo(() => (p: GanttPick, e: ReactMouseEvent<HTMLElement>) => {
    if (!pick.current.onMenu) return;
    e.preventDefault();
    hideTip();
    pick.current.onMenu({ ...p, key: boxKey(p.axis, p.box) }, e.currentTarget);
  }, []);

  // satır başlığı sütununun genişliği: kenarı sürüklenerek
  const resize = (i: number, e: ReactMouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const x0 = e.clientX, w0 = config.row.columns[i].width;
    const move = (ev: MouseEvent) => onColumnWidth?.(i, Math.round(Math.min(ROW_COLUMN_MAX, Math.max(ROW_COLUMN_MIN, w0 + (ev.clientX - x0) / fontSize)) * 10) / 10);
    const up = () => { document.removeEventListener("mousemove", move); document.removeEventListener("mouseup", up); };
    document.addEventListener("mousemove", move);
    document.addEventListener("mouseup", up);
  };

  // pegging okları: seçilen kutudan bağlı kutulara (px; gövdeye göre)
  const geoByKey = useMemo(() => {
    const m = new Map<string, { geo: Geo; row: number }>();
    geometry.forEach((list, i) => list.forEach((g) => m.set(g.key, { geo: g, row: i })));
    return m;
  }, [geometry]);
  const lines = useMemo(() => {
    if (!arrows) return [];
    const from = geoByKey.get(arrows.from);
    if (!from) return [];
    const at = (x: { geo: Geo; row: number }, side: "left" | "right") => ({
      x: (head + x.geo.left + (side === "right" ? x.geo.width : 0)) * fontSize, y: offsets[x.row] + ((x.geo.top + x.geo.height / 2) * fontSize) / PX,
    });
    return arrows.to.flatMap((t) => {
      const to = geoByKey.get(t.key);
      if (!to) return [];
      // ok malzemenin gittiği yöne: alttaki (karşılayan) → seçilen → üstteki (ihtiyacın sahibi)
      const [a, b] = t.direction === "up" ? [from, to] : [to, from];
      const p = at(a, "right"), q = at(b, "left");
      if (q.x - p.x < 8) {
        // aynı (ya da önceki) dönem: kaynağın sağ kenarından kısa kavisle hedefin sağ kenarına; yay genişliği iki kutu arasındaki mesafeyle sınırlı
        const r = at(b, "right");
        const bend = Math.min(28, Math.max(8, Math.abs(r.y - p.y) * 0.35));
        const x = Math.max(p.x, r.x);
        return [{ key: t.key, d: `M ${p.x} ${p.y} C ${x + bend} ${p.y}, ${x + bend} ${r.y}, ${r.x + 2} ${r.y}` }];
      }
      // uzak bağ: yumuşak, kısa yay
      const mid = Math.min(60, Math.max(12, (q.x - p.x) / 2));
      return [{ key: t.key, d: `M ${p.x} ${p.y} C ${p.x + mid} ${p.y}, ${q.x - mid} ${q.y}, ${q.x} ${q.y}` }];
    });
  }, [arrows, geoByKey, head, fontSize, offsets]);

  const total = `${head + time.width}rem`;
  const dropOf = (rowIndex: number) => {
    if (!drag || rows[rowIndex]?.id !== drag.row) return null;
    const span = drag.geo.placed.to - drag.geo.placed.from;
    const a = drag.target - lo, b = drag.target + span - lo;
    const ca = time.columns[Math.max(0, a)], cb = time.columns[Math.min(time.columns.length - 1, b)];
    if (!ca || !cb) return null;
    return { left: ca.x, width: cb.x + cb.width - ca.x, top: drag.geo.top - 2, height: drag.geo.height + 4 };
  };
  return (
    <div className="sc-gantt">
      {/* renk kuralları açıklamayla açılır; notlar (biten plan yok, ufuk dışı, sınır) her zaman yazar */}
      {((showLegend && legend.length > 0) || Boolean(notes?.length)) && (
        <ul className="sc-gantt-legend" aria-label={T.legend}>
          {showLegend && legend.map((item) => (
            <li key={item.key}>
              {item.icon ? <RuleIconView name={item.icon} color={item.iconColor ?? iconColor({ icon: item.icon })} />
                : <span className="sc-gantt-swatch" style={{ background: item.color }} aria-hidden="true" />}
              {item.label}
            </li>
          ))}
          {notes?.map((n) => <li key={n} className="sc-gantt-note">{n}</li>)}
        </ul>
      )}
      <div className="sc-gantt-grid" ref={scroll} tabIndex={-1} data-testid="gantt-grid">
        <div className="sc-gantt-axis" style={{ width: total }}>
          <div className="sc-gantt-rh sc-gantt-corner">
            {config.row.columns.map((c, i) => (
              <div key={i} className="sc-gantt-rh-cell" style={{ width: `${c.width}rem` }}>
                <span className="sc-gantt-corner-label">{rowLabels[i] ?? c.field}</span>
                {onColumnWidth && (
                  <span role="separator" aria-orientation="vertical" aria-label={T.columnResize(rowLabels[i] ?? c.field)} className="sc-gantt-col-resize"
                        onMouseDown={(e) => resize(i, e)} />
                )}
              </div>
            ))}
          </div>
          <div className="sc-gantt-tier">
            {time.columns.map((c) => (
              <div key={c.period.start} className={`sc-gantt-th sc-num${c.today ? " is-today" : ""}`} style={{ width: `${c.width}rem` }}
                   title={T.periodTip(c.period)} aria-current={c.today ? "date" : undefined}>{periodHeader(c.period)}</div>
            ))}
          </div>
        </div>
        {rows.length === 0 || visible.length === 0
          ? <p className="sc-muted sc-gantt-empty">{visible.length === 0 ? (periods.length ? emptyPeriods ?? T.noPeriods : T.noPeriods) : T.noRows}</p>
          : (
            <div className="sc-gantt-body" style={{ height: `${virtualizer.getTotalSize()}px`, width: total }}>
              {virtualizer.getVirtualItems().map((v) => {
                const row = rows[v.index];
                const geos = geometry[v.index];
                const mine = geos.some((g) => pickedSet.has(g.key)) ? pickedSet : null;
                return (
                  <div key={row.id} className="sc-gantt-row" data-row={row.id} style={{ top: `${v.start}px`, height: rem(places[v.index].height) }}>
                    <RowHead row={row} columns={config.row.columns} picked={pickedRow === row.id} onPick={onRowPick} onMenu={onRowMenu} />
                    <RowView place={places[v.index]} geos={geos} prepared={prepared} time={time} picked={mine} focusOf={focusOf} dragOf={onMove ? dragOf : undefined}
                             drop={dropOf(v.index)} onPick={handlePick} onMenu={handleMenu} onHover={hover} onDragStart={startDrag} />
                  </div>
                );
              })}
              {time.todayX !== null && <div className="sc-gantt-today" style={{ left: `${head + time.todayX}rem` }} data-testid="gantt-today" />}
              {lines.length > 0 && (
                <svg className="sc-gantt-arrows" width="100%" height="100%" aria-hidden="true" data-testid="gantt-arrows">
                  <defs>
                    <marker id="sc-gantt-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                      <path d="M 0 0 L 10 5 L 0 10 z" />
                    </marker>
                  </defs>
                  {lines.map((l) => <path key={l.key} d={l.d} markerEnd="url(#sc-gantt-arrow)" />)}
                </svg>
              )}
            </div>
          )}
      </div>
      {tip && (tip.rows.length > 0 || tip.notes.length > 0) && (
        <FloatingTip x={tip.x} y={tip.y}><TipTable rows={tip.rows} notes={tip.notes} /></FloatingTip>
      )}
    </div>
  );
}
