// Ortak tablo bileşeni (K-81, K-87, docs/12 "Tablo bileşeni" ve "Görünüm"): alan ekle/çıkar (U-6), çoklu sıralama
// (U-7), tipe göre filtre (U-8), kayıtlı görünüm (U-9), kolon düzeni (U-10), gruplama ve ara toplam (U-11), aktif
// filtre etiketleri ve sayaç (U-12), boş değer (U-13), Excel'e aktarım (U-14), koşullu biçim (U-24, K-95). Sıralama, filtre ve gruplama sunucuda (U-21); gövde sanal.
// Durum tek yerde (TableState, görünüm içeriğiyle birebir); TanStack Table başlık, sıra, sabitleme ve genişliği ondan
// alır. Satırlar parça önbelleğinden (düz) ya da grup başına (gruplu) gelir.
import {
  columnOrderingFeature, columnPinningFeature, columnSizingFeature, columnVisibilityFeature, createColumnHelper,
  rowSortingFeature, type SortingState, tableFeatures, useTable,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import {
  ArrowDown, ArrowUp, ChartColumn, ChevronDown, ChevronRight, Columns3, Download, Ellipsis, FoldVertical, Funnel,
  FunnelX,
  ListCollapse, Rows3, UnfoldVertical, X,
} from "lucide-react";
import {
  type CSSProperties, type DragEvent, type HTMLAttributes, type KeyboardEvent, memo, type MouseEvent as ReactMouseEvent, type ReactNode, type RefObject,
  useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState,
} from "react";

import { ApiError, emitNotice, saveBlob } from "../api/client";
import { formatDate, formatDateTime, formatNumber, formatPercent } from "../format";
import { tr } from "../i18n/tr";
import { useShell } from "../shell/ShellContext";
import { useMe } from "../auth/AuthContext";
import { can } from "../auth/permissions";
import { Alert, Button } from "../ui";
import { type MenuAction, MenuActions, RowPopMenu } from "../ui/PopMenu";
import { userPrefs } from "../prefs";
import { useFloating } from "../ui/popover";
import { type ColumnAction, ColumnMenu } from "./ColumnMenu";
import { ExportDialog } from "./ExportDialog";
import { FieldPanel } from "./FieldPanel";
import type { CalculatedField } from "./calculatedFields";
import { FormulaDialog } from "./FormulaDialog";
import { conditionSentence, groupsFilter } from "../tabs/screenTabs";
import { useTabsMenu } from "../tabs/TabsMenu";
import type { ConditionRow } from "./ConditionEditor";
import { FilterChips, LockedChip } from "./FilterChips";
import { FilterMenu, valueLabel } from "./filters";
import { GroupPanel } from "./GroupPanel";
import { RuleDialog } from "./RuleDialog";
import { RuledValue } from "./RuleIcon";
import type { PivotTarget } from "./PivotGrid";
import { type ChartPick, chartSelection, clampHeight, defaultChart, DEFAULT_HEIGHT, hasPick, NO_PICK } from "../ui/chart/chartModel";
import { bucketLabel } from "../ui/chart/chartOption";
import { type CellEditing, type EditorSpec, type PasteCell, parseClipboard } from "./cellEditing";
import { ChartPane } from "./ChartPane";
import {
  COMPARE_PARTS, CompareCells, CompareChip, compareKeyOf, CompareDialog, compareParts, type CompareParts, isCompareField, partText, scenarioName,
  SIDE_FIELD, useScenarioOptions,
} from "./compare";
import { partName, useCompareNames, withCompareNames } from "./compareNames";
import {
  activeRules, cellFormat, cellStyle, describeRule, newRuleId, RULE_OPS, rowFill, ruleKind, toRequestRule,
} from "./rules";
import { RulesPanel } from "./RulesPanel";
import {
  type AggSpec, type ExportInfo, type ExportScope, type FormatRule, listApi, type GroupNode, type ListColumn, type ListFilter,
  ABOVE_DEFAULT, type AbovePane, type CalculatedValue, clampAbove, type CompareInfo, type ComparePart, type GoodDirection, MAX_RULES, type RelatedCatalog,
  type RelationHeading, type Row, setListCompare, setListScenario, type SortItem, type TreePair,
} from "./types";
import { PivotGrid, reasonOf } from "./PivotGrid";
import { emptyPivot, type PivotConfig, pivotExportRequest, pivotReady } from "./pivotModel";
import { PivotPanel } from "./PivotPanel";
import { type GanttConfig, type GanttPeriod, type GanttViewConfig, normalizeGantt, periodHeader } from "../ui/gantt/ganttModel";
import { GanttFilter } from "../ui/gantt/GanttFilter";
import { isRelatedField, mergeColumns, withDisplayLabels } from "./related";
import { type DisplayItem, flatten, useGroupedQuery } from "./useGroupedQuery";
import { type ListRequest, useListQuery } from "./useListQuery";
import { useMeasures, useTotals } from "./useTotals";
import { cardMeasures, SummaryCards, SummaryCardsPanel } from "../ui/SummaryCards";
import { flattenTree, type TreeItem, useTreeQuery } from "./useTreeQuery";
import { useViews, ViewBar } from "./ViewBar";
import { forceKind, type PartMode } from "../ui/dashboard/partMode";
import { type ViewChoice, ViewMemoryContext } from "../ui/viewMemory";
import {
  aggregateOf, clampWidth, DEFAULT_WIDTH_REM, dropField, MAX_WIDTH_REM, MIN_WIDTH_REM, moveField, requestAggregates,
  standardState, type TableState, toDefinition, withAggregate, withFilter, withOrder,
} from "./viewState";

const T = tr.table;

/** Satır yüksekliği rem cinsinden; tokens.css --row-height ile aynı (testte karşılaştırılır). */
export const ROW_REM = 2.1538;
const PIVOT_NARROW_PX = 880;
/** Görünen satırların üstünde ve altında çizilen tampon satır sayısı (docs/12 performans hedefi). */
export const OVERSCAN = 10;
/** Grup düzeyi başına girinti ve grup okunun (ikon + boşluk) genişliği (rem); veri satırı hizası bunlardan. */
export const GROUP_INDENT_REM = 1.2308;
export const GROUP_ARROW_REM = 1.3077;
/** Klavyeyle genişlik adımı (rem). */
export const WIDTH_STEP_REM = 0.5;

export type CellRender = Record<string, (value: unknown, row: Row) => ReactNode>;
/** Bütün kolonlarda hücre içeriğini saran işlev (ör. kuralla değişen hücrenin izi, K-140); Excel düz metin kalır. */
export type CellWrap = (field: string, row: Row, content: ReactNode) => ReactNode;
/** Kolon ipucu (ör. veri kurallarının Sıra kolonu, K-145): varsayılan genişlik (rem; kullanıcı değiştirince onunki) ve sola hizalama. */
export type FieldHints = Record<string, { width?: number; left?: boolean }>;
/** Hücrenin ek sınıfı (ör. kuralla değişen hücrenin lila zemini, K-143). */
export type CellClass = (field: string, row: Row) => string | undefined;
/** Satırın ek özellikleri (ör. sürükle-bırak, K-143): olay işleyicileri ve ek sınıf. */
export type RowProps = (row: Row) => HTMLAttributes<HTMLTableRowElement>;
/** Çoklu seçim (K-171): seçili satırların kimlikleri; rows() yüklü olmayanları da okur (ör. manuel değerleri kaldırmak için). */
export interface Selection { ids: string[]; rows(): Promise<Row[]> }

/** Satır sonundaki ⋯ menüsü (K-171): bütün tablolarda standart; detay görünümü olan tabloda ilk seçenek "Detay". Sağ tık aynı menüyü açar,
 *  hücreye özgü seçenekler (extra: Kopyala, Manuel değeri kaldır) menünün başına eklenir. */
export interface RowMenuSpec {
  label(row: Row): string;
  onOpen(row: Row, anchor: HTMLElement, extra?: MenuAction[]): void;
}

/** "⋯" kolonunun genişliği (rem). */
const ROW_MENU_REM = 2.5;

/** Hücre menüsünün ek öğesi (ör. manuel değeri kaldır, K-171). */
export type CellMenuItem = MenuAction;

/** Hücrenin ekrandaki metni panoya (K-173): navigator.clipboard yalnız HTTPS'te ya da localhost'ta; yoksa geçici alandan. */
async function copyCell(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // izin yoksa aşağıdaki yol denenir
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.append(area);
  area.select();
  try {
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    area.remove();
  }
}

/** Satır seçim kutusu kolonu (rem; toplu işlem, K-172). */
const SELECT_REM = 2.3077;

const features = tableFeatures({
  rowSortingFeature, columnVisibilityFeature, columnOrderingFeature, columnPinningFeature, columnSizingFeature,
});
const helper = createColumnHelper<typeof features, Row>();
/** fitHeaders: başlığın harf başına genişliği ve sıralama, filtre düğmeleriyle iç boşluk (rem; 13 px'te ölçüldü). */
const HEADER_CHAR_REM = 0.56;
const HEADER_PAD_REM = 3.6;
const NO_DATA: Row[] = [];
const NO_COLUMNS: ListColumn[] = [];

/** Birim bilinmiyorsa miktar ondalığı (docs/02 UnitOfMeasure.Decimals). */
const DEFAULT_UNIT_DECIMALS = 2;

export function formatCell(col: ListColumn, v: unknown, row?: Row): string {
  if (v === null || v === undefined || v === "") return "";
  switch (col.type) {
    case "number": {
      if (col.percent) return formatPercent(Number(v), col.decimals ?? 2);
      // İlişkili miktar alanı kendi kaydının biriminden (K-182); yoksa satırın birimi
      const own = (row?._field_decimals as Record<string, number> | undefined)?.[col.field];
      const unit = typeof own === "number" ? own : row?._unit_decimals;
      const decimals = col.decimals_from_unit ? (typeof unit === "number" ? unit : DEFAULT_UNIT_DECIMALS) : col.decimals ?? 0;
      return formatNumber(Number(v), decimals);
    }
    case "integer": return formatNumber(Number(v));
    case "bool": return valueLabel(Boolean(v));
    case "date": {
      const [y, m, d] = String(v).split("-").map(Number);
      return formatDate(new Date(y, m - 1, d));
    }
    case "datetime": return formatDateTime(new Date(String(v)));
    default: return String(v);
  }
}

/** Grup başlığındaki değer: boş "(Boş)", evet/hayır yazıyla, tarih Türkçe. */
function groupLabel(col: ListColumn | undefined, v: unknown): string {
  if (v === null || v === undefined || v === "") return T.emptyOption;
  return col ? formatCell(col, v) : String(v);
}

/** Ara toplam (K-90): miktarda tek birimin ondalığı; ortalamalar bir ondalık fazla, sayı ondalıksız. */
function formatAggregate(col: ListColumn, spec: AggSpec,
                         node: { aggregates: Record<string, number | null>; unit_decimals: Record<string, number> }) {
  const v = node.aggregates[col.field];
  if (v === null || v === undefined) return "";
  if (spec.fn === "count") return formatNumber(v, 0);
  const base = col.decimals_from_unit ? node.unit_decimals[col.field] ?? DEFAULT_UNIT_DECIMALS : col.decimals ?? 0;
  const digits = ["avg", "avg_nonzero", "wavg"].includes(spec.fn) ? base + 1 : base;
  return col.percent ? formatPercent(v, digits) : formatNumber(v, digits);
}

const isNumeric = (c: ListColumn) => c.type === "number" || c.type === "integer";

/** Açık açılır pencereyi Escape ve dışarı tıklamayla kapatır. */
function useDismiss(ref: RefObject<HTMLElement | null>, active: boolean, close: () => void) {
  useEffect(() => {
    if (!active) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) close();
    };
    const onKey = (e: globalThis.KeyboardEvent) => e.key === "Escape" && close();
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [ref, active, close]);
}

/** Başlığın sağ kenarındaki genişlik tutamağı (U-10): fareyle sürüklenir, odaktayken ← / → 0,5rem. */
function ResizeHandle({ label, width, remPx, onWidth }: {
  label: string; width: number; remPx: number; onWidth(rem: number): void;
}) {
  const onMouseDown = (e: ReactMouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const [x0, w0] = [e.clientX, width];
    const move = (ev: MouseEvent) => onWidth(clampWidth(w0 + (ev.clientX - x0) / remPx));
    const up = () => {
      document.removeEventListener("mousemove", move);
      document.removeEventListener("mouseup", up);
    };
    document.addEventListener("mousemove", move);
    document.addEventListener("mouseup", up);
  };
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    e.stopPropagation();
    onWidth(clampWidth(width + (e.key === "ArrowRight" ? WIDTH_STEP_REM : -WIDTH_STEP_REM)));
  };
  return (
    <div role="separator" aria-orientation="vertical" aria-label={T.widthOf(label)} tabIndex={0}
         aria-valuenow={Math.round(width * 100) / 100} aria-valuemin={MIN_WIDTH_REM} aria-valuemax={MAX_WIDTH_REM}
         className="sc-table-resize" draggable={false} onDragStart={(e) => e.preventDefault()}
         onMouseDown={onMouseDown} onKeyDown={onKeyDown} onClick={(e) => e.stopPropagation()} />
  );
}

type Pop = { kind: "filter" | "column"; field: string; anchor: HTMLElement } | null;

/** Hücrenin kolon düzeninden gelen sabit kısmı (sınıf, sabitleme konumu, girinti): düzen değişmedikçe aynı nesne. */
interface CellSpec {
  col: ListColumn;
  className?: string;
  style?: CSSProperties;
  numeric: boolean;
  /** Karşılaştırma kipi (K-225): alanın dört sanal kolonu ve iyi yönü; hücre A · B · Fark · Fark % olarak çizilir. */
  compare?: { parts: Record<ComparePart, ListColumn>; good: GoodDirection | null };
}

/**
 * Veri satırı. Belleğe alınır (memo): kaydırmada yalnız yeni giren ya da değişen satırlar çizilir; koşullu biçim
 * (K-95) yalnız onlarda hesaplanır. Her kaydırmada görünen bütün satırları yeniden çizmek, özellikle kurallar
 * varken ve geliştirme modunda tabloyu yavaşlatıyordu (1.6 ölçümü, docs/12).
 */
/** Satırın düzenleme durumu (K-172): imleç ve açık düzenleyici yalnız ilgili satıra verilir (öteki satırlar yeniden çizilmesin). */
interface RowEditing {
  spec: CellEditing;
  cursorField: string | null;
  open: { field: string; initial: string | null } | null;
  onCell(index: number, field: string): void;
  onStart(index: number, field: string): void;
  onDone(index: number, field: string, result: { text: string; move: Move } | null): void;
}
type Move = "down" | "right" | "left" | null;

/** Listeli hücrenin düzenleyicisi (K-187): liste açık gelir (ikinci tık gerekmez). Ok tuşları ya da seçeneğin baş harfi işaretler; Enter taslağa
 *  alıp alttaki hücreye, Tab sağdaki hücreye geçer; tıklamak seçer; Esc ve odak kaybı vazgeçer. Liste ekranda sabit konumdadır (tablonun
 *  kaydırma kutusu kesmez), hücrenin hemen altında ve en az hücre genişliğindedir; boş seçenek soluk "—" ile ve öteki seçeneklerle aynı
 *  yükseklikte gösterilir (K-195 demo; docs/12 "Tabloda düzenleme"). Liste açıkken Ctrl+V tablo yapıştırmasıdır (ızgara yakalar). */
function CellListBox({ spec, label, onDone }: { spec: EditorSpec; label: string; onDone(result: { text: string; move: Move } | null): void }) {
  const options = spec.options ?? [];
  const [active, setActive] = useState(Math.max(0, options.indexOf(spec.text)));
  const anchor = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  // en az hücre genişliği: konumlanmadan önce verilir (ilk çizimde hücre ölçülmemiştir; stil özelliğiyle verilen genişlik boş kalırdı)
  useLayoutEffect(() => {
    if (list.current && anchor.current) list.current.style.minWidth = `${anchor.current.offsetWidth}px`;
  });
  useFloating(list, anchor, true);
  useEffect(() => list.current?.focus({ preventScroll: true }), []);
  const fold = (t: string) => t.toLocaleLowerCase("tr");
  const onKey = (e: KeyboardEvent<HTMLUListElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") setActive((i) => (options.length ? (i + (e.key === "ArrowDown" ? 1 : -1) + options.length) % options.length : 0));
    else if (e.key === "Enter") onDone({ text: options[active] ?? spec.text, move: "down" });
    else if (e.key === "Tab") onDone({ text: options[active] ?? spec.text, move: e.shiftKey ? "left" : "right" });
    else if (e.key === "Escape") onDone(null);
    else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {   // baş harfle seçim; aynı harfle sıradaki
      const from = fold(options[active]?.charAt(0) ?? "") === fold(e.key) ? active + 1 : 0;
      const order = [...options.keys()].map((i) => (i + from) % options.length);
      const hit = order.find((i) => fold(options[i].charAt(0)) === fold(e.key));
      if (hit === undefined) return;
      setActive(hit);
    } else return;
    e.preventDefault();
    e.stopPropagation();
  };
  const keep = (e: ReactMouseEvent) => { e.preventDefault(); e.stopPropagation(); };   // hücreye yeniden tıklamak listeyi kapatmaz
  return (
    <div ref={anchor} className="sc-cell-editor sc-cell-list-anchor" onMouseDown={keep} onClick={keep} onDoubleClick={keep}>
      <span>{spec.text}</span>
      <ul ref={list} role="listbox" aria-label={label} tabIndex={0} className="sc-cell-list sc-floating"
          aria-activedescendant={undefined} onKeyDown={onKey} onBlur={() => onDone(null)}>
        {options.map((o, i) => (
          <li key={o} role="option" aria-selected={o === spec.text} aria-label={o === "" ? T.emptyChoice : undefined} className={i === active ? "is-active" : undefined}
              onMouseEnter={() => setActive(i)} onClick={(e) => { e.stopPropagation(); onDone({ text: o, move: null }); }}>
            {o === "" ? <span className="sc-cell-list-empty" aria-hidden="true">—</span> : o}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Hücreyi kaplayan düzenleyici: Enter ve Tab taslağa alır, sonraki hücreye geçer; Esc vazgeçer; odak kaybı taslağa alır. */
function CellEditorBox({ spec, label, initial, onDone }: {
  spec: EditorSpec; label: string; initial: string | null; onDone(result: { text: string; move: Move } | null): void;
}) {
  const [text, setText] = useState(initial !== null && spec.kind === "text" ? initial : spec.text);
  const done = useRef(false);
  const box = useRef<HTMLInputElement & HTMLSelectElement>(null);
  useEffect(() => {  // odak kaydırmasız (tablo kaymasın). Yazarak açıldıysa imleç sonda; çift tık, Enter ya da F2 ile açıldıysa değer seçili (K-187)
    const el = box.current;
    if (!el) return;
    el.focus({ preventScroll: true });
    if (el instanceof HTMLInputElement) {
      if (initial === null) el.select();
      else el.setSelectionRange(el.value.length, el.value.length);
    }
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  const finish = (result: { text: string; move: Move } | null) => {
    if (done.current) return;
    done.current = true;
    onDone(result);
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement | HTMLSelectElement>) => {
    if (e.key === "Enter") finish({ text, move: "down" });
    else if (e.key === "Tab") finish({ text, move: e.shiftKey ? "left" : "right" });
    else if (e.key === "Escape") finish(null);
    else return;
    e.preventDefault();
    e.stopPropagation();
  };
  const stop = (e: ReactMouseEvent) => e.stopPropagation();
  if (spec.kind === "select") return <CellListBox spec={spec} label={label} onDone={finish} />;
  return (
    <input ref={box} className="sc-cell-editor" aria-label={label} value={text} placeholder={spec.placeholder} onChange={(e) => setText(e.target.value)}
           onKeyDown={onKey} onBlur={() => finish({ text, move: null })} onClick={stop} onDoubleClick={stop} />
  );
}

/** Hücreyi en az kaydırmayla görünür yapar: yapışkan başlığın altında ve sabit kolonların sağında kalsın (tarayıcının odak kaydırması
 *  bunları hesaba katmaz, K-172). */
function revealCell(box: HTMLElement, el: HTMLElement) {
  const b = box.getBoundingClientRect();
  const r = el.getBoundingClientRect();
  const head = box.querySelector("thead")?.getBoundingClientRect().height ?? 0;
  const pinned = el.classList.contains("is-pinned") ? b.left
    : Math.max(b.left, ...[...box.querySelectorAll<HTMLElement>("thead th.is-pinned")].map((th) => th.getBoundingClientRect().right));
  if (r.top < b.top + head) box.scrollTop -= b.top + head - r.top;
  else if (r.bottom > b.bottom) box.scrollTop += r.bottom - b.bottom;
  if (r.left < pinned) box.scrollLeft -= pinned - r.left;
  else if (r.right > b.right) box.scrollLeft += r.right - b.right;
}

/** Ağaç kipinde satırın yeri (K-214): girinti, aç / kapat düğmesi, filtreye uymayan ata. */
interface RowTree {
  key: string;
  depth: number;
  /** Çocuğu yoksa null (düğme yok, hiza korunur). */
  open: boolean | null;
  context: boolean;
  onToggle(key: string): void;
}

/** Ağaç kipinde seviye başına girinti (rem; docs/12 "Ağaç kipi"). */
export const TREE_INDENT_REM = 1.25;

const DataRow = memo(function DataRow({ index, row, cells, selected, picked, onSelect, active, ruleText, cellRender, cellWrap, cellClass, rowProps, rowMenu, measure, edit, check, onMenu, onPick, tree }: {
  index: number;
  row: Row | undefined;
  cells: CellSpec[];
  selected: boolean;
  /** Çoklu seçimde seçili (K-171): açık indigo. */
  picked?: boolean;
  /** Tıklama: Ctrl / Shift ile çoklu seçim (true dönerse satırın kendi tıklaması çalışmaz). */
  onSelect(index: number, row: Row, e: ReactMouseEvent): boolean;
  active: FormatRule[];
  ruleText: Map<string, string>;
  cellRender?: CellRender;
  cellWrap?: CellWrap;
  cellClass?: CellClass;
  rowProps?: RowProps;
  rowMenu?: RowMenuSpec;
  /** Pencere kipinde satır yüksekliği ölçülür (alt satıra kayan metin, sanal kaydırma kaymasın). */
  measure?: (el: HTMLTableRowElement | null) => void;
  edit?: RowEditing;
  /** Satır seçim kutusu (toplu işlem): işaretli mi, değişince. */
  check?: { checked: boolean; label: string; onChange(next: boolean): void };
  /** Hücre menüsü (sağ tık, K-173) ve kopyalanacak hücrenin seçimi (tıklama). */
  onMenu?: (index: number, col: ListColumn, row: Row, anchor: HTMLElement) => void;
  onPick?: (index: number, field: string) => void;
  tree?: RowTree;
}) {
  const extra = row && rowProps ? rowProps(row) : {};  // satırın onClick'i seçimden sonra çalışır (ör. Veri aktarım raporu, K-156)
  return (
    <tr ref={measure} data-index={index} aria-rowindex={index + 2} aria-current={selected || undefined} {...extra}
        className={row ? [`sc-table-row${selected ? " is-selected" : ""}${picked ? " is-picked" : ""}${tree?.context ? " is-context" : ""}`, extra.className].filter(Boolean).join(" ") : "is-placeholder"}
        title={tree?.context ? T.treeContext : undefined}
        aria-selected={row && check ? Boolean(picked) : undefined}
        onMouseDown={row ? (e) => { if (e.shiftKey || e.ctrlKey || e.metaKey) e.preventDefault(); } : undefined}
        onClick={row ? (e) => { if (!onSelect(index, row, e)) extra.onClick?.(e); } : undefined}>
      {check && (
        <td className="sc-table-check is-pinned" style={{ left: 0 }} onClick={(e) => e.stopPropagation()}>
          {row && <input type="checkbox" aria-label={check.label} checked={check.checked} onChange={(e) => check.onChange(e.target.checked)} />}
        </td>
      )}
      {cells.map(({ col, className, style, numeric, compare }, ci) => {
        if (compare) {
          const { parts, good } = compare;
          return (
            <td key={col.field} className={[className, "sc-cmp-td"].filter(Boolean).join(" ")} style={style}
                {...(onMenu ? { "data-cell": `${index}|${col.field}` } : {})}>
              {row ? (
                <CompareCells parts={parts} good={good} value={row[parts.d.field] as number | null | undefined}
                              text={(k) => partText(k, formatCell(parts[k], row[parts[k].field], row), row[parts[k].field] as number | null | undefined)}
                              styleOf={(k) => { const f = cellFormat(active, row, parts[k].field); return f ? cellStyle(f.format) : undefined; }} />
              ) : ""}
            </td>
          );
        }
        const cf = row ? cellFormat(active, row, col.field) : null;
        const editable = Boolean(row && edit?.spec.canEdit(col, row));
        const isCursor = edit?.cursorField === col.field;
        const open = row && edit?.open?.field === col.field ? edit.open : null;
        const content = row ? (cellRender?.[col.field] ? cellRender[col.field](row[col.field], row) : formatCell(col, row[col.field], row)) : null;
        const classes = [className, row && cellClass?.(col.field, row), editable ? "is-editable" : "", isCursor ? "is-cursor" : "", open ? "is-editing" : ""];
        return (
          <td key={col.field} className={classes.filter(Boolean).join(" ") || undefined} style={cf ? { ...style, ...cellStyle(cf.format), ...(cf.cellFill ? { backgroundColor: cf.cellFill } : {}) } : style}
              title={cf ? T.ruleCellHint(cf.rules.map((r) => ruleText.get(r.id)).join("; ")) : undefined}
              {...(edit || onMenu ? { "data-cell": `${index}|${col.field}` } : {})}
              {...(edit ? {
                tabIndex: isCursor ? 0 : -1,
                onClick: (e: ReactMouseEvent) => {
                  edit.onCell(index, col.field);
                  // listeli hücre tek tıkla liste açık gelir (K-187); Ctrl / Shift ile tıklamak satır seçimidir
                  if (editable && row && !open && !e.ctrlKey && !e.shiftKey && !e.metaKey && edit.spec.editor(col, row).kind === "select") edit.onStart(index, col.field);
                },
                onDoubleClick: editable ? () => edit.onStart(index, col.field) : undefined,
              } : onPick ? { onClick: () => onPick(index, col.field) } : {})}
              onContextMenu={row && onMenu ? (e: ReactMouseEvent<HTMLTableCellElement>) => {  // hücrenin tamamında (metnin dışında da)
                e.preventDefault();
                edit?.onCell(index, col.field);
                onPick?.(index, col.field);
                onMenu(index, col, row, e.currentTarget);
              } : undefined}>
            {row && open ? (
              <CellEditorBox spec={edit!.spec.editor(col, row)} label={edit!.spec.label(col, row)} initial={open.initial}
                             onDone={(result) => edit!.onDone(index, col.field, result)} />
            ) : row ? (
              <>
                {tree && ci === 0 && <TreeToggle tree={tree} />}
                <RuledValue format={cf?.format} numeric={numeric}>
                  {cellWrap ? cellWrap(col.field, row, content) : content}
                </RuledValue>
              </>
            ) : ""}
          </td>
        );
      })}
      {rowMenu && <RowMenuCell row={row} menu={rowMenu} fill={rowFill(active, row)} />}
    </tr>
  );
});

/** İlk kolondaki girinti ve ▸ / ▾ düğmesi (K-214): Enter ve boşluk düğmenin kendisinde; tıklama satırı seçmez. */
function TreeToggle({ tree }: { tree: RowTree }) {
  return (
    <span className="sc-tree-lead" style={{ paddingLeft: `${tree.depth * TREE_INDENT_REM}rem` }}>
      {tree.open === null ? <span className="sc-tree-spacer" aria-hidden="true" /> : (
        <button type="button" className="sc-tree-toggle" aria-expanded={tree.open} aria-label={tree.open ? T.treeCollapse : T.treeExpand}
                title={tree.open ? T.treeCollapse : T.treeExpand}
                onClick={(e) => { e.stopPropagation(); tree.onToggle(tree.key); }}>
          {tree.open ? <ChevronDown aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
        </button>
      )}
    </span>
  );
}

/** Taslak sıra (K-142): yüklü satırlar Id'ye göre verilen sırayla; sırada olmayan satır sona. Sıra yoksa null. */
function orderedRows(order: readonly string[] | null, count: number, rowAt: (i: number) => Row | undefined): (Row | undefined)[] | null {
  if (!order) return null;
  const byId = new Map<string, Row>();
  const rest: Row[] = [];
  for (let i = 0; i < count; i++) {
    const r = rowAt(i);
    if (r) byId.set(String(r.Id), r);
  }
  const out: (Row | undefined)[] = order.map((id) => byId.get(id));
  for (const [id, r] of byId) if (!order.includes(id)) rest.push(r);
  return [...out, ...rest];
}

/** Sağda sabit "⋯" hücresi (2.3): alan paneline, görünüme ve Excel'e girmez. */
function RowMenuCell({ row, menu, fill }: { row: Row | undefined; menu: RowMenuSpec; fill?: string }) {
  return (
    <td className="sc-table-rowmenu" style={fill ? { backgroundColor: fill } : undefined}>
      {row && (
        <button type="button" className="sc-table-filter-btn" aria-haspopup="menu" aria-label={menu.label(row)}
                onClick={(e) => { e.stopPropagation(); menu.onOpen(row, e.currentTarget); }}>
          <Ellipsis aria-hidden="true" />
        </button>
      )}
    </td>
  );
}

/** Gantt görünüm kipinin yuvası (K-208): ekran çizimi ve araçları verir, durum (ayar, açık mı, dönem filtresi) tablonun görünümündedir. */
export interface GanttSlot {
  /** Standart'ın Gantt ayarı (hazır ayar); ⚙ menüsünde Gantt bununla açılır. */
  standard: GanttConfig | null;
  /** Dönem filtresinin seçenekleri: yüklenen plan dönemleri. */
  periods: readonly GanttPeriod[];
  /** Gantt açıkken şeridin sağında, görünüm seçiminden önce (yakınlaştırma, odak); huni ardından gelir. Ayara bağlıysa işlev. */
  actions?: ReactNode | ((gantt: GanttViewConfig) => ReactNode);
  /** Gantt açıkken tablo düğmelerinde, Grafik'ten sonra (Detay, Açıklama). */
  buttons?: ReactNode;
  render(ctx: GanttContext): ReactNode;
}

export interface GanttContext {
  gantt: GanttViewConfig;
  /** Tablonun filtresi (huni ile ortak) ve sıralaması. */
  filters: ListFilter[];
  sort: SortItem[];
  setGantt(next: GanttViewConfig): void;
  /** "Gantt ayarları" paneli açık mı (görünüme girmez). */
  panel: boolean;
  closePanel(): void;
  /** Seçili görünüm Standart mı (hazır ayar düğmeleri yalnız orada). */
  isStandard: boolean;
  /** Satır tablosunun bilinen kolonları: kendi kolonları ve tanınan ilişkili alanlar (satır sütunlarının adları için). */
  columns: ListColumn[];
  /** Seçilen ilişkili alan tabloda tanınsın. */
  addRelated(column: ListColumn): void;
}

export function DataTable({ list, cellRender, cellWrap, cellClass, rowProps, fieldHints, rowMenu, reloadKey = 0, baseFilters, pivotMenu, pivotSelect, toolbarLead, toolbarEnd, compact = false, gantt: ganttSlot, viewScope, toolbarActions, fit = false, fitHeaders = false, onColumns, above, reveal: revealRow, cellEditing, wrapFields, rowOrder, selectedRowId, cellMenu, onSelection, selectionMenu, lockedGroups, part }: {
  list: string;
  /** Alana göre hücre içeriği (ör. rozet); Excel düz metin kalır. */
  cellRender?: CellRender;
  cellWrap?: CellWrap;
  cellClass?: CellClass;
  rowProps?: RowProps;
  fieldHints?: FieldHints;
  /** Satır işlemleri: sağda sabit "⋯" kolonu. */
  rowMenu?: RowMenuSpec;
  /** Artınca (işlemden sonra) satırlar yeniden okunur. */
  reloadKey?: number;
  /** Sabit filtre (ör. tek parti, K-129): her sorguya eklenir, etiketlerde görünmez, kaldırılamaz; Excel de yalnız bu satırları alır. */
  baseFilters?: ListFilter[];
  /** Pivotta sağ tık (K-213, K-215): satır başlığı ve hücre (ör. "Detayı göster"); menü bütün seçimle açılır. */
  pivotMenu?(target: PivotTarget, anchor: HTMLElement): void;
  /** Pivotta seçim değişti (K-215: tek tık, Ctrl + tık, satır başlığı); ekran detay açıksa içeriği seçime geçirir. */
  pivotSelect?(target: PivotTarget): void;
  /** Şeridin solunda: ekranın sekmeleri ve tablo seçimi (K-168, K-173). */
  toolbarLead?: ReactNode;
  /** Araç çubuğunun başında (ör. tablo içi düzenlemenin Kaydet ve Vazgeç'i, K-132). */
  toolbarActions?: ReactNode;
  /** Varsayılan genişlik en az başlığı sığdırır (K-169; veri ekranları: tablo yana kayar, başlık kesilmez). Kullanıcının genişliği önce gelir. */
  fitHeaders?: boolean;
  /** Hücre düzenleme standardı (K-172): imleç, ok tuşları, düzenleyici, yapıştırma. */
  cellEditing?: CellEditing;
  /** Çoklu seçim değişince (K-171; ör. detay kartı seçili kayıtların hepsini gösterir). */
  onSelection?: (ids: string[]) => void;
  /** Seçili satıra sağ tıkta "Seçili n satır" grubunun toplu işlemleri (K-171); boşsa grup yok. */
  selectionMenu?: (selection: Selection) => MenuAction[];
  /** Kolonlar yüklenince (ör. manuel değer düzenleyicileri kolon tipini bilsin, K-170). */
  onColumns?: (columns: ListColumn[]) => void;
  /** Pencere kipi (docs/12): tablo pencereye sığar, kolon genişliği içerikten; sabitleme ve genişlik ayarı yok. */
  fit?: boolean;
  /** Pencere kipinde kalan genişliği alıp alt satıra kayan uzun metin kolonları (ör. Sorun). */
  wrapFields?: readonly string[];
  /** Taslak satır sırası (Id listesi; ör. veri kurallarının sırası, K-142): verilirse ve gruplama yoksa satırlar bu sırayla çizilir.
   *  Bütün satırların yüklü olduğu küçük listeler içindir. */
  rowOrder?: readonly string[] | null;
  /** Seçili satırı dışarıdan verir (ana–detay düzeni, K-161): detay kapanınca işaret kalkar; verilmezse tıklanan satır işaretli kalır. */
  selectedRowId?: number | string | null;
  /** Hücreye özgü sağ tık seçenekleri (K-171): Kopyala'nın ardından. Sağ tık her tabloda açılır; satır menüsü varsa onu bu seçenekler başta
   *  olarak açar, yoksa yalnız bunlar. Ctrl+C seçili hücreyi kopyalar. */
  cellMenu?: (col: ListColumn, row: Row) => CellMenuItem[];
  /** Şeridin en sağında (ör. detay kartında Büyüt ve ✕, K-173). */
  toolbarEnd?: ReactNode;
  /** Şerit ile tablo arasındaki bölme (ör. Geçerlilik zaman çubuğu, K-188): tabloda yüklenen satırlarla çizilir; tabloyla arasında tutamaç vardır,
   *  yüksekliği ve yakınlaştırması görünümle saklanır. Gruplamada, pivotta ve grafik açıkken yoktur. */
  above?: (rows: Row[], pane: AbovePane & { setZoom(zoom: number): void }) => ReactNode;
  /** Bu satırı görünür alana getir (ör. zaman çubuğunda dilime tıklanınca); `n` aynı satır için yeniden tetikler. Seçili gösterme `selectedRowId` ile. */
  reveal?: { id: number | string; n: number } | null;
  /** Alçak şerit (detay kartı, K-173). */
  compact?: boolean;
  /** Gantt görünüm kipi (K-208, docs/12 "Gantt standardı"): ⚙ menüsünde "Gantt görünümü" ve "Gantt ayarları" (pivottaki gibi); açıkken tablonun
   *  yerinde Gantt çizilir (şerit, filtre etiketleri ve görünüm aynı kalır), yakınlaştırmanın yanında huni (alan filtresi tablonunkiyle ortak, dönem
   *  filtresi yalnız Gantt'a). Ayar görünümle saklanır (`view.gantt`). */
  gantt?: GanttSlot;
  /** Görünümlerin kapsamı (K-208; ör. "gantt": aynı listenin görünümleri, Standart'ı ve varsayılan seçimi tablonun kendi ekranındakilerden ayrı). */
  viewScope?: string;
  /** Sekmenin sabit filtresi (K-223): koşul grupları her sorguya eklenir (`groups`); filtre satırının başında kilitli çip, kaldırılamaz. */
  lockedGroups?: ConditionRow[][];
  /** Pano parçası (K-224): görünüm sunucudan okunmaz, parçanın içeriğidir; tür açık görünüşü belirler. Şerit yalnız parça ⚙ açıkken (görünüm
   *  seçici ve görünüm kaydetme öğeleri olmadan); düzenleme kipinde her değişiklik `onChange`'e gider. */
  part?: PartMode;
}) {
  const { fontSize, userId, trackExport, scenario } = useShell();
  const tabsMenu = useTabsMenu();   // ⚙ › "Sekme yönetimi" (K-223): sekmeli ekranın ya da detay panelinin bağlamından
  // Tablonun kendi kolonları; bilinen kolonlar (columns) = bunlar + tanınan ilişkili kolonlar (K-182)
  const [baseColumns, setColumns] = useState<ListColumn[] | null>(null);
  const [relations, setRelations] = useState<RelationHeading[]>([]);
  const [relatedColumns, setRelatedColumns] = useState<ListColumn[]>([]);
  const addRelated = useCallback((cols: ListColumn[]) => setRelatedColumns((x) => mergeColumns(x, cols)), []);
  const catalogs = useRef(new Map<string, Promise<RelatedCatalog>>());
  const loadRelated = useCallback((path: string) => {
    const key = `${list} ${path}`;
    let found = catalogs.current.get(key);
    if (!found) {
      found = listApi(list).related(path);
      catalogs.current.set(key, found);
      found.catch(() => catalogs.current.delete(key));  // hata saklanmaz: yeniden denenebilir
    }
    return found;
  }, [list]);
  const [chunkSize, setChunkSize] = useState(0);
  const [trees, setTrees] = useState<TreePair[]>([]);
  const [exportInfo, setExportInfo] = useState<ExportInfo | null>(null);
  const [period, setPeriod] = useState<{ table: boolean; scenario?: boolean; standardPivot?: unknown; calculated: CalculatedValue[]; chartValue?: string }>({ table: false, calculated: [] });
  const scenarioRef = useRef(scenario?.id);
  scenarioRef.current = scenario?.id;
  if (period.table || period.scenario) setListScenario(list, scenario?.id);  // senaryo değişince sonraki istekler yenisini taşır
  const [pivotExporting, setPivotExporting] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [columnsError, setColumnsError] = useState<ApiError | null>(null);
  const [columnsAttempt, setColumnsAttempt] = useState(0);
  // Hesaplanan alan (K-221): Alanlar panelinin "+ Hesaplanan alan"ı fonksiyon 106 yazma yetkisinde; eklenen alan tabloda açılır
  const me = useMe();
  const [calcTarget, setCalcTarget] = useState<{ table: string; list: string } | null>(null);
  const [calcOpen, setCalcOpen] = useState(false);
  const [calcAdded, setCalcAdded] = useState<ListColumn[]>([]);
  const [state, setState] = useState<TableState | null>(null);
  // Karşılaştırma kipi (K-225): listenin bilgisi (kolonlar cevabından), sanal kolonlar (`?compare=1`), pencere
  const [compareInfo, setCompareInfo] = useState<CompareInfo | null>(null);
  const [compareColumns, setCompareColumns] = useState<ListColumn[]>([]);
  const [compareDialog, setCompareDialog] = useState(false);
  const compareSpec = compareInfo && state?.compare && !(ganttSlot && state.gantt?.open && !state.pivot?.open) ? state.compare : null;
  const compareKey = compareKeyOf(compareSpec);
  setListCompare(list, compareSpec);   // kip açıkken bütün istekler `compare` taşır (dağılım noktaları hariç)
  const scenarioOptions = useScenarioOptions(Boolean(compareInfo && (compareDialog || compareSpec?.kind === "scenario")));
  // İki seviyeli ilişkili alan tabloda kısa adıyla (başlık, çip, grafik, gruplama, kural listeleri); tam yol ipucunda
  const orderKey = (state?.order ?? []).join(" ");
  const compareShown = compareSpec ? compareColumns : NO_COLUMNS;
  // alan adlarında A / B yerine planın adı (K-225 demo düzeltmesi): "Toplam tedarik (Baz)", "Toplam tedarik · Fark"; tek kaynak compareNames.ts
  const compareNames = useCompareNames(compareSpec, scenarioOptions);
  const columns = useMemo(() => (baseColumns
    ? withCompareNames(withDisplayLabels(mergeColumns(mergeColumns(baseColumns, relatedColumns), compareShown), state?.order ?? []), compareNames) : null),
    [baseColumns, relatedColumns, orderKey, compareShown, compareNames]);
  const parts: CompareParts = useMemo(() => compareParts(columns?.filter((c) => c.compare) ?? NO_COLUMNS), [columns]);
  const sideOn = Boolean(compareSpec && compareInfo && !compareInfo.rows && compareShown.some((c) => c.field === SIDE_FIELD));
  const [panel, setPanel] = useState<"fields" | "group" | "rules" | "filter" | null>(null);
  /** Kural penceresi; from: liste panelinden açıldıysa kapanınca panel geri açılır. */
  const [editing, setEditing] = useState<{ rule: FormatRule; isNew: boolean; from: "panel" | "menu" } | null>(null);
  /** Kural listesi kolon menüsünden açılır: o kolonun "⋯" düğmesinin yanında; "Kural ekle" o kolonla başlar. */
  const [rulesFrom, setRulesFrom] = useState<{ anchor: HTMLElement; field: string } | null>(null);
  const [pop, setPop] = useState<Pop>(null);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [drag, setDrag] = useState<{ field: string; over?: string; side?: "before" | "after" } | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const popRef = useRef<HTMLDivElement>(null);
  const groupBtnRef = useRef<HTMLButtonElement>(null);
  const fieldsBtnRef = useRef<HTMLButtonElement>(null);
  const filterBtnRef = useRef<HTMLButtonElement>(null);
  const panelPopRef = useRef<HTMLDivElement>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  // Çoklu seçim (K-171): kimlikler; kolon ⚙ menüsünden, kullanıcı ve tablo başına
  const [multiOn, setMultiOn] = useState(() => userPrefs(userId).multiSelect(list));
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set());
  const anchorRef = useRef<number | null>(null);
  const plainRef = useRef(false);  // son tıklama düz tık mıydı: ilk Ctrl tıklamada o satır da seçime girer
  const rowClickRef = useRef<(index: number, row: Row, e: ReactMouseEvent) => boolean>(() => false);
  const onRowSelect = useCallback((index: number, row: Row, e: ReactMouseEvent) => rowClickRef.current(index, row, e), []);
  /** Hücre imleci ve açık düzenleyici (K-172): satır sırası (index) ve alan. */
  const [cursor, setCursor] = useState<{ index: number; field: string } | null>(null);
  const [openCell, setOpenCell] = useState<{ index: number; field: string; initial: string | null } | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    listApi(list).columns(ctrl.signal)
      .then(({ columns: cols, chunk_size, export: info, relations: rels, period_table, scenario_list, standard_pivot, calculated_values, chart_value, trees: pairs,
               calc_target, compare }) => {
        // Dönem tablosu (K-184): istekler seçili senaryoyu taşır; ürünün Standart'ı pivot; hazır hesaplanan değerler
        setListScenario(list, period_table || scenario_list ? scenarioRef.current : undefined);
        setPeriod({ table: Boolean(period_table), scenario: Boolean(scenario_list), standardPivot: standard_pivot, calculated: calculated_values ?? [], chartValue: chart_value });
        setColumns(cols);
        setCalcTarget(calc_target ?? null);
        setCompareInfo(compare ?? null);
        setCalcAdded([]);
        setRelations(rels ?? []);
        setTrees(pairs ?? []);
        onColumns?.(cols);
        setChunkSize(chunk_size);
        setExportInfo(info);
        setColumnsError(null);
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setColumnsError(e instanceof ApiError ? e : new ApiError(0, "network", String(e)));
      });
    return () => ctrl.abort();
  }, [list, columnsAttempt]);
  // Sanal kolonlar (K-225): kip ilk açılınca bir kez okunur (A · B · Fark · Fark % ve anahtarsız listede Taraf)
  const wantCompare = Boolean(compareSpec);
  useEffect(() => {
    if (!wantCompare || compareColumns.length) return undefined;
    const ctrl = new AbortController();
    listApi(list).columns(ctrl.signal, true).then(({ columns: cols }) => setCompareColumns(cols.filter((c) => c.compare))).catch(() => undefined);
    return () => ctrl.abort();
  }, [list, wantCompare, compareColumns.length, columnsAttempt]);

  // detayda seçilen görünüm korunur (K-214 madde 14 f): detay panelinin belleği liste ve kapsam başına
  const viewMemory = useContext(ViewMemoryContext);
  const memoryKey = `${list}|${viewScope ?? ""}`;
  const remember = useMemo(() => (viewMemory ? { get: () => viewMemory.get(memoryKey), set: (c: ViewChoice) => { viewMemory.set(memoryKey, c); } } : undefined),
                           [viewMemory, memoryKey]);
  const partView = useMemo(() => (part ? { definition: part.definition, related: part.related } : undefined), [Boolean(part)]);  // eslint-disable-line react-hooks/exhaustive-deps
  const views = useViews(list, userId, baseColumns, setState, relatedColumns, addRelated, period.standardPivot, ganttSlot?.standard ?? null, viewScope, remember, partView);
  const update = useCallback((fn: (s: TableState) => TableState) => setState((s) => (s ? fn(s) : s)), []);
  /** Kaydedilen hesaplanan alan tabloda açılır (K-221); kolon bilgisi sunucudan, görünüm yeniden kurulmadan. */
  const onCalcSaved = async (f: CalculatedField) => {
    setCalcOpen(false);
    emitNotice(tr.calcField.saved(f.label));
    try {
      const col = (await listApi(list).columns()).columns.find((c) => c.field === f.field);
      if (!col) return;
      setCalcAdded((x) => mergeColumns(x, [col]));
      addRelated([col]);
      update((st) => (st.order.includes(col.field) ? st : withOrder(st, [...st.order, col.field])));
    } catch {
      // kolon tablo yeniden açılınca görünür
    }
  };
  const raw = state ?? standardState(columns ?? [], period.standardPivot, ganttSlot?.standard ?? null);
  const partKind = part?.kind;
  const s = useMemo(() => (partKind ? forceKind(raw, partKind) : raw), [raw, partKind]);
  const cardsOnly = partKind === "Özet kartlar";   // S-17 A: kartlar, tablo gizli
  const partBar = !part || part.settings;          // parçada şerit yalnız parça ⚙ açıkken
  // Parça içeriği düzenleme kipinde panoya döner; türün ayarı yoksa (görünümde pivot, grafik ya da Gantt kurulmamışsa) kurulur
  const partChange = useRef(part?.onChange);
  partChange.current = part?.onChange;
  const partEditing = Boolean(part?.editing);
  useEffect(() => {
    if (partEditing && state) partChange.current?.(toDefinition(state));
  }, [state, partEditing]);
  const byField = useMemo(() => new Map((columns ?? []).map((c) => [c.field, c])), [columns]);
  // Ağaç kipi (K-214): seçilen çift listede tanımlıysa; pivot ya da Gantt açıkken yok. Açıkken gruplama kullanılmaz (görünümde kalır).
  const treePair = (s.tree ? trees.find((t) => t.id === s.tree) : undefined) ?? null;
  const treeOn = Boolean(treePair) && !s.pivot?.open && !(ganttSlot && s.gantt?.open);
  const grouped = s.groupBy.length > 0 && !treeOn;
  /** Kolonun varsayılan genişliği (rem): ipucu ya da tipin varsayılanı; fitHeaders'ta başlık (sıralama ve filtre düğmeleriyle) kesilmesin. */
  const baseWidth = (f: string): number => {
    const c = byField.get(f);
    const w = (fieldHints?.[f]?.width ?? DEFAULT_WIDTH_REM[c?.type ?? "text"]) * (parts.has(f) ? COMPARE_PARTS.length : 1);   // karşılaştırma grubu dört alt kolon
    return fitHeaders && c ? Math.max(w, clampWidth(c.label.length * HEADER_CHAR_REM + HEADER_PAD_REM)) : w;
  };

  // Anahtarsız listede karşılaştırma kipinde "Taraf" kolonu başta (K-225); görünüme girmez
  const order = useMemo(() => (sideOn ? [SIDE_FIELD, ...s.order.filter((f) => f !== SIDE_FIELD)] : s.order), [sideOn, s.order]);
  // TanStack durumu TableState'ten türetilir (genişlikler rem).
  const sorting: SortingState = useMemo(() => s.sort.map((x) => ({ id: x.field, desc: x.dir === "desc" })), [s.sort]);
  const defs = useMemo(() => (columns ?? []).map((c) => helper.accessor((r) => r[c.field], {
    id: c.field, header: c.label, size: baseWidth(c.field), minSize: MIN_WIDTH_REM, maxSize: MAX_WIDTH_REM,
  })), [columns]);
  const table = useTable({
    features, columns: defs, data: NO_DATA,
    state: {
      sorting,
      columnVisibility: Object.fromEntries((columns ?? []).map((c) => [c.field, order.includes(c.field)])),
      columnOrder: [...order, ...(columns ?? []).map((c) => c.field).filter((f) => !order.includes(f))],
      columnPinning: { start: order.slice(0, s.pinned), end: [] },
      columnSizing: Object.fromEntries(order.map((f) => [f, s.widths[f] ?? baseWidth(f)])),
    },
    onSortingChange: (u) => update((st) => {
      const next = typeof u === "function" ? u(st.sort.map((x) => ({ id: x.field, desc: x.dir === "desc" }))) : u;
      return { ...st, sort: next.map((x) => ({ field: x.id, dir: x.desc ? "desc" : "asc" })) };
    }),
    manualSorting: true, enableMultiSort: true, enableSortingRemoval: true, sortDescFirst: false,
    isMultiSortEvent: (e: unknown) => Boolean((e as { shiftKey?: boolean } | undefined)?.shiftKey),
  });
  const visible = useMemo(() => order.map((f) => byField.get(f)).filter((c): c is ListColumn => Boolean(c)),
    [order, byField]);
  const width = (f: string) => s.widths[f] ?? baseWidth(f);
  const pinnedCount = fit ? 0 : s.pinned + (sideOn && s.pinned > 0 ? 1 : 0);
  const selRem = multiOn && !grouped && !fit ? SELECT_REM : 0;
  const wrapKey = (wrapFields ?? []).join(",");
  const pinStart = (i: number) => selRem + visible.slice(0, i).reduce((sum, c) => sum + width(c.field), 0);

  const ready = Boolean(columns && state && views.ready && chunkSize);
  useEffect(() => {   // parçanın türünün ayarı görünümde yoksa kurulur (K-224): boş pivot, varsayılan grafik, Standart'ın Gantt'ı
    if (!partKind || !ready || !columns) return;
    // ⚙'deki Grafik gibi: varsayılan seri karışık birimliyse Say'a döner (uyarıyla açılmaz)
    if (partKind === "Grafik" && state && !state.chart && defaultChart(columns, state.order, period.chartValue)) setChartFresh(true);
    setState((st) => {
      if (!st) return st;
      if (partKind === "Pivot" && !st.pivot) return { ...st, pivot: emptyPivot() };
      if (partKind === "Gantt" && !st.gantt && ganttSlot?.standard) return { ...st, gantt: normalizeGantt({ ...ganttSlot.standard, period: null }, true) };
      if (partKind === "Grafik" && !st.chart) {
        const chart = defaultChart(columns, st.order, period.chartValue);
        return chart ? { ...st, chart: { ...chart, open: true, layout: "full" } } : st;
      }
      return st;
    });
  }, [partKind, ready]);  // eslint-disable-line react-hooks/exhaustive-deps
  const partOpen = useRef(part?.open);
  useEffect(() => {   // "Yeni görünüm"le eklenen parça (K-224 demo düzeltmesi): türün ayar paneli açılışta açılır (grafiğinki ChartPane'de)
    const want = partOpen.current;
    if (!want || !ready) return;
    partOpen.current = undefined;
    if (want === "pivot") setPivotPanel(true);
    else if (want === "gantt") setGanttPanel(true);
    else if (want === "cards") openCards();
    else if (want === "fields") setPanel("fields");
  }, [ready]);  // eslint-disable-line react-hooks/exhaustive-deps
  // Koşullu biçim (K-95): ekrana uygulanan kurallar aktif, alanı görünen ve karşılaştırılan alanı listede olanlar.
  const known = useMemo(() => new Set((columns ?? []).map((c) => c.field)), [columns]);
  // Karşılaştırma kipinde görünen alanın sanal kolonlarına bağlı kurallar da uygulanır (K-225)
  const ruleOrder = useMemo(() => [...order, ...order.flatMap((f) => (parts.has(f) ? COMPARE_PARTS.map((k) => parts.get(f)![k].field) : []))], [order, parts]);
  const active = useMemo(() => activeRules(s.rules, ruleOrder, known), [s.rules, ruleOrder, known]);
  const goodKey = JSON.stringify(compareSpec?.good ?? {});
  /** Kural özetleri kural başına bir kez (hücre ipucunda her çizimde yeniden kurulmasın). */
  const ruleText = useMemo(() => new Map(active.map((r) => [r.id, describeRule(r, byField)])), [active, byField]);
  // Satır hücrelerinin sabit kısmı; kolon düzeni (sıra, genişlik, sabitleme, gruplu girinti) değişmedikçe aynı.
  // Gruplu görünümde veri satırının ilk hücresi, en alt grubun adıyla aynı hizada başlar (girinti + ok + boşluk).
  const groupDepth = grouped ? s.groupBy.length : 0;
  const cellSpecs: CellSpec[] = useMemo(() => {
    const widthOf = (f: string) => s.widths[f] ?? baseWidth(f);
    const cols = order.map((f) => byField.get(f)).filter((c): c is ListColumn => Boolean(c));
    const goods = JSON.parse(goodKey) as Record<string, GoodDirection>;
    const indent = groupDepth ? `calc(var(--space-2) + ${(groupDepth - 1) * GROUP_INDENT_REM + GROUP_ARROW_REM}rem)` : undefined;
    let left = selRem;
    return cols.map((col, i) => {
      const pinned = i < pinnedCount;
      const style: CSSProperties | undefined = pinned ? { left: `${left}rem` } : undefined;
      left += widthOf(col.field);
      const className = [isNumeric(col) ? (fieldHints?.[col.field]?.left ? "sc-num" : "is-num sc-num") : "",
                         pinned ? `is-pinned${i === pinnedCount - 1 ? " is-pinned-last" : ""}` : "",
                         wrapKey.split(",").includes(col.field) ? "is-wrap" : ""].filter(Boolean).join(" ") || undefined;
      const cmp = parts.get(col.field);
      return { col, numeric: isNumeric(col), className, style: i === 0 && indent ? { ...style, paddingLeft: indent } : style,
               ...(cmp ? { compare: { parts: cmp, good: goods[col.field] ?? null } } : {}) };
    });
  }, [order, s.widths, pinnedCount, wrapKey, groupDepth, byField, selRem, parts, goodKey]);
  const lockedOn = Boolean(lockedGroups?.some((g) => g.length));
  const baseKey = JSON.stringify([...(baseFilters ?? []), ...(lockedOn ? [groupsFilter(lockedGroups!)] : [])]);
  const fixed = useMemo(() => JSON.parse(baseKey) as ListFilter[], [baseKey]);
  // Grafik seçimi ve iniş (K-179): geçici (görünüme girmez); tablo da seçilenlerin kayıtlarına süzülür
  const [chartPick, setChartPick] = useState<ChartPick>(NO_PICK);
  const selectionKey = JSON.stringify(chartSelection(s.chart, chartPick, scenario?.id) ?? null);
  const chartSel = useMemo(() => JSON.parse(selectionKey) as ReturnType<typeof chartSelection> | null ?? undefined, [selectionKey]);
  const pickResetKey = JSON.stringify([list, fixed, s.filters, s.chart?.x.field, s.chart?.x.bucket, s.chart?.split, s.chart?.kind, s.chart?.facet, Boolean(s.chart?.open), views.currentId]);
  const chartImage = useRef<(() => Promise<string | null>) | null>(null);  // "Grafiği ekle" (K-179): çizilmiş grafiğin görseli
  useEffect(() => setChartPick(NO_PICK), [pickResetKey]);  // filtre, yatay eksen, dönem, kırılım, tür, küçük grafik alanı ya da görünüm değişince ve grafik kapanınca temizlenir
  // Pano parçasında grafik seçimi panoya döner (çapraz süzme, K-224 demo düzeltmesi); ilk boş seçim bildirilmez
  const partPick = useRef(part?.onPick);
  partPick.current = part?.onPick;
  const pickSeen = useRef(false);
  useEffect(() => {
    if (!pickSeen.current) { pickSeen.current = true; return; }
    if (s.chart) partPick.current?.({ kind: "chart", chart: s.chart, pick: chartPick });
  }, [chartPick]);  // eslint-disable-line react-hooks/exhaustive-deps
  const partRows = useRef(new Map<string, Row>());   // pano parçasında seçili satırlar (tek tık seçer, Ctrl + tık ekler ya da çıkarır)
  const requestKey = JSON.stringify([order, s.sort, s.filters, fixed, active.map(toRequestRule), selectionKey, compareKey]);
  const request: ListRequest | null = useMemo(() => (ready && !cardsOnly ? {
    fields: order, sort: s.sort, filters: [...fixed, ...s.filters], ...(active.length ? { rules: active.map(toRequestRule) } : {}),
    ...(chartSel ? { chart_selection: chartSel } : {}),
    ...(compareSpec ? { compare: { kind: compareSpec.kind, ...(compareSpec.kind === "scenario" ? { scenario_id: compareSpec.scenario_id ?? null } : {}) } } : {}),
  } : null), [ready, requestKey, cardsOnly]);
  // Karşılaştırma kipi değişince grafik, pivot, kart ve toplam yeniden sorar (K-225)
  const dataReload = compareKey ? `${reloadKey}|${compareKey}` : reloadKey; // requestKey alanları, sıralamayı, filtreleri, kuralları ve grafik seçimini taşır
  // Grafik (K-178): tablonun filtresini çizer; açık ya da kapalı olması, düzeni ve yüksekliği görünümün parçasıdır
  const chartFilters = useMemo(() => [...fixed, ...s.filters], [fixed, JSON.stringify(s.filters)]);  // eslint-disable-line react-hooks/exhaustive-deps
  // Özet kartları (K-222, docs/12): bütün görünüm türlerinin üstünde; değerler toplam satırının yolundan (Gantt'ın dönem filtresi uygulanmaz).
  // Yalnız şirket görünümünde (Standart, hazır, paylaşılan) ve fonksiyon 107 yazma yetkisinde değişir; öteki görünümde panel salt okunur (S-8 A).
  const cards = useMemo(() => s.cards ?? [], [s.cards]);
  const cardSpecs = useMemo(() => cardMeasures(cards, new Map((columns ?? []).map((c) => [c.field, c]))), [cards, columns]);   // yarım düzenlenmiş kart istek atmaz
  const excelCards = useMemo(() => {
    const valid = new Set(cardSpecs.map((m) => m.id));
    return cards.filter((c) => valid.has(c.id)).map(({ footer: _footer, ...c }) => c);
  }, [cards, cardSpecs]);
  const measured = useMeasures(list, ready ? chartFilters : null, chartSel, cardSpecs, dataReload);
  const [cardsPanel, setCardsPanel] = useState(false);
  const [cardsTop, setCardsTop] = useState(0);
  const toolbarRef = useRef<HTMLDivElement>(null);
  const chartOpen = Boolean(s.chart?.open);
  // Pivot (K-183): açıkken tablonun yerinde pivot ızgarası; ayarlar görünümle saklanır, panelin açık olması saklanmaz
  const pivotOn = Boolean(s.pivot?.open);
  const [pivotPanel, setPivotPanel] = useState(false);
  // Dar alanda panel ızgaranın üstüne açılır (grafik bölmesindeki kural)
  const pivotWrapRef = useRef<HTMLDivElement>(null);
  const [pivotNarrow, setPivotNarrow] = useState(false);
  useEffect(() => {
    const el = pivotWrapRef.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const measure = () => setPivotNarrow(el.clientWidth < PIVOT_NARROW_PX);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [pivotOn]);
  const setPivot = useCallback((pivot: PivotConfig | null) => update((st) => ({ ...st, pivot })), [update]);
  // Gantt (K-208): ⚙ menüsünden açılır; ayar, açık olması ve dönem filtresi görünümle saklanır, panelin açık olması saklanmaz. Pivotla birlikte açılmaz.
  const ganttOn = Boolean(ganttSlot && s.gantt?.open) && !pivotOn;
  const [ganttPanel, setGanttPanel] = useState(false);
  const setGantt = useCallback((next: GanttViewConfig | null) => update((st) => ({ ...st, gantt: next })), [update]);
  const toggleGantt = () => {
    setPanel(null);
    if (ganttOn) {
      setGantt(s.gantt ? { ...s.gantt, open: false } : null);
      setGanttPanel(false);
      return;
    }
    if (pivotOn) setPivot(s.pivot ? { ...s.pivot, open: false } : null);
    if (s.tree) update((st) => ({ ...st, tree: null }));
    setGantt(s.gantt ? { ...s.gantt, open: true } : ganttSlot?.standard ? normalizeGantt({ ...ganttSlot.standard, period: null }, true) : null);
  };
  const togglePivot = () => {
    setPanel(null);
    if (!pivotOn && ganttOn) {
      setGantt(s.gantt ? { ...s.gantt, open: false } : null);
      setGanttPanel(false);
    }
    if (pivotOn) {
      const kept = views.baseline?.pivot || (s.pivot && (s.pivot.rows.length || s.pivot.values.length));
      setPivot(kept && s.pivot ? { ...s.pivot, open: false } : null);
      setPivotPanel(false);
    } else {
      if (s.tree) update((st) => ({ ...st, tree: null }));
      setPivot(s.pivot ? { ...s.pivot, open: true } : emptyPivot());
      setPivotPanel(true);
    }
  };
  /** Ağaç görünümü (K-214): çift seçilince pivot ve Gantt kapanır (ayarları kalır); "Kapalı" düz tabloya döner. */
  const chooseTree = (id: string | null) => {
    setPanel(null);
    if (id) {
      if (pivotOn) {
        const kept = views.baseline?.pivot || (s.pivot && (s.pivot.rows.length || s.pivot.values.length));
        setPivot(kept && s.pivot ? { ...s.pivot, open: false } : null);
        setPivotPanel(false);
      }
      if (ganttOn) {
        setGantt(s.gantt ? { ...s.gantt, open: false } : null);
        setGanttPanel(false);
      }
    }
    update((st) => ({ ...st, tree: id }));
  };
  const pivotFields = s.pivot ? [...s.pivot.rows.map((a) => a.field), ...s.pivot.columns.map((a) => a.field),
    ...s.pivot.values.flatMap((v) => [v.field, v.weight].filter((f): f is string => Boolean(f)))] : [];
  const chartFull = s.chart?.layout === "full";
  const chartPossible = useMemo(() => Boolean(columns && defaultChart(columns, s.order)), [columns, s.order]);
  const baselineChart = views.baseline?.chart ?? null;
  const [chartFresh, setChartFresh] = useState(false);  // varsayılan grafik yeni kuruldu: çizilemiyorsa (karışık birim) Adet'e döner
  const toggleChart = () => update((st) => {
    if (!st.chart) setChartFresh(true);
    if (st.chart?.open) return { ...st, chart: baselineChart ? { ...st.chart, open: false } : null };  // görünümde grafik yoksa kapatınca iz kalmaz
    return { ...st, chart: st.chart ? { ...st.chart, open: true } : defaultChart(columns ?? [], st.order, period.chartValue) };
  });
  // Tablonun üstündeki bölme (K-188): yükseklik oranı ve yakınlaştırma görünümün parçası
  const setAbove = (change: Partial<AbovePane>) => update((st) => ({ ...st, above: clampAbove({ ...(st.above ?? ABOVE_DEFAULT), ...change }) }));
  const onAboveSplit = (e: ReactMouseEvent) => {
    e.preventDefault();
    const pane = rootRef.current?.querySelector<HTMLElement>(".sc-above-pane");
    const scroll = scrollRef.current;
    if (!pane || !scroll) return;
    const move = (ev: globalThis.MouseEvent) => {
      const top = pane.getBoundingClientRect().top;
      const bottom = scroll.getBoundingClientRect().bottom;
      if (bottom > top) setAbove({ height: (ev.clientY - top) / (bottom - top) });
    };
    const up = () => {
      document.removeEventListener("mousemove", move);
      document.removeEventListener("mouseup", up);
    };
    document.addEventListener("mousemove", move);
    document.addEventListener("mouseup", up);
  };
  const setChartHeight = (ratio: number) => update((st) => (st.chart ? { ...st, chart: { ...st.chart, height: clampHeight(ratio) } } : st));
  const onChartSplit = (e: ReactMouseEvent) => {
    e.preventDefault();
    const pane = rootRef.current?.querySelector<HTMLElement>(".sc-chart-pane");
    const scroll = pivotOn ? pivotWrapRef.current : scrollRef.current;  // pivot açıkken alttaki bölme pivottur (tablo gizli)
    if (!pane || !scroll) return;
    const move = (ev: globalThis.MouseEvent) => {
      const top = pane.getBoundingClientRect().top;
      const bottom = scroll.getBoundingClientRect().bottom;
      if (bottom > top) setChartHeight((ev.clientY - top) / (bottom - top));
    };
    const up = () => {
      document.removeEventListener("mousemove", move);
      document.removeEventListener("mouseup", up);
    };
    document.addEventListener("mousemove", move);
    document.addEventListener("mouseup", up);
  };
  // Filtre şeridindeki çip (K-179): "Grafik seçimi: 3 dönem ✕"; yalnız iniş varsa "Grafik: Kas 2026 ✕" (✕ en üste döner)
  const pickChip = useMemo(() => {
    if (!s.chart?.open || !hasPick(chartPick)) return null;
    if (chartPick.items.length) {
      const C = tr.chart;
      const dated = chartPick.drill.length > 0 || s.chart.x.bucket !== null;
      const parts = Boolean(s.chart.facet) || (Boolean(s.chart.split) && s.chart.kind === "xy");  // kırılımda ve küçük grafiklerde her öğe bir parça
      const unit = parts ? C.selectionUnits.part : dated ? C.selectionUnits.period : C.selectionUnits.value;
      const n = parts ? chartPick.items.length : new Set(chartPick.items.map((i) => i.x)).size;
      return { label: C.selectionChip(n, unit), clearLabel: C.clearSelection, clear: () => setChartPick((p) => ({ ...p, items: [] })) };
    }
    const last = chartPick.drill[chartPick.drill.length - 1];
    return { label: tr.chart.drillChip(last.keys.length === 1 ? bucketLabel(last.keys[0], last.bucket) : tr.chart.periods(last.keys.length)), clearLabel: tr.chart.clearDrill, clear: () => setChartPick(NO_PICK) };
  }, [chartPick, s.chart?.open, s.chart?.split, s.chart?.x.bucket, s.chart?.facet, s.chart?.kind]);
  const flat = useListQuery(list, grouped || treeOn ? null : request, chunkSize);
  const treeKeyOp = treePair && byField.get(treePair.key)?.filter === "list" ? "in" : "eq";
  const treeData = useTreeQuery(list, treeOn ? request : null, treeOn ? treePair : null, chunkSize, treeKeyOp);
  const aggKey = JSON.stringify(requestAggregates(columns ?? [], s));
  const aggregates = useMemo(() => JSON.parse(aggKey) as Record<string, AggSpec>, [aggKey]);
  const g = useGroupedQuery(list, grouped ? request : null, s.groupBy, chunkSize, aggregates);
  // Toplam satırı (K-210): düz görünümde ayrı istekle, gruplu görünümde gruplu cevabın kökünden; pivot ve Gantt açıkken tablo gizli
  const totalsOn = Boolean(s.totals) && !s.pivot?.open && !(ganttSlot && s.gantt?.open);
  const flatTotals = useTotals(list, totalsOn && !grouped ? request : null, aggregates, dataReload);
  const totalsNode = !totalsOn ? null : grouped
    ? (g.tree ? { count: g.tree.filtered, aggregates: g.tree.aggregates, mixed_units: g.tree.mixed_units ?? [], unit_decimals: g.tree.unit_decimals ?? {} } : null)
    : flatTotals;
  const shownReload = useRef(reloadKey);
  const reload = treeOn ? treeData.refresh : grouped ? g.retry : flat.refresh;
  useEffect(() => {
    if (shownReload.current === reloadKey) return;
    shownReload.current = reloadKey;
    reload();
  }, [reloadKey, reload]);
  const pickKey = JSON.stringify([list, fixed, s.filters]);
  useEffect(() => setPicked(new Set()), [pickKey]);
  const onSelectionRef = useRef(onSelection);
  onSelectionRef.current = onSelection;
  useEffect(() => onSelectionRef.current?.([...picked]), [picked]);
  // Esc önce seçimi temizler (K-171): pencere, menü ya da düzenleyici açıksa onlar kapanır; seçim yoksa kartın Esc'i çalışır
  useEffect(() => {
    if (!picked.size) return undefined;
    const key = (e: globalThis.KeyboardEvent) => {
      if (e.key !== "Escape" || document.querySelector("[role=dialog], [role=menu], .sc-cell-editor")) return;
      e.stopPropagation();
      setPicked(new Set());
    };
    window.addEventListener("keydown", key, true);
    return () => window.removeEventListener("keydown", key, true);
  }, [picked]);
  const groupKey = JSON.stringify([s.groupBy, s.filters]);
  useEffect(() => setCollapsed(new Set()), [groupKey]);
  const display: DisplayItem[] | null = useMemo(
    () => (grouped && g.tree ? flatten(g.tree.groups, s.groupBy, collapsed) : null),
    [grouped, g.tree, s.groupBy, collapsed]);
  // Ağaç kipi: açılışta bütün düğümler açık; çift ya da filtre değişince yeniden
  const [treeClosed, setTreeClosed] = useState<ReadonlySet<string>>(new Set());
  const treeResetKey = JSON.stringify([s.tree, s.filters, fixed]);
  useEffect(() => setTreeClosed(new Set()), [treeResetKey]);
  const toggleTree = useCallback((key: string) => setTreeClosed((c) => {
    const next = new Set(c);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    return next;
  }), []);
  const treeItems: TreeItem[] | null = useMemo(() => (treeOn && treeData.status === "ready" ? flattenTree(treeData.roots, treeClosed) : null),
    [treeOn, treeData.status, treeData.roots, treeClosed]);
  /** Satır başına ağaç bilgisi; nesneler ağaç değişmedikçe aynı (satırlar belleğe alınır). */
  const treeRows = useMemo(() => treeItems?.map((it): RowTree => ({
    key: it.key, depth: it.depth, open: it.hasChildren ? it.open : null, context: it.context, onToggle: toggleTree,
  })) ?? null, [treeItems, toggleTree]);

  const count = treeOn ? treeItems?.length ?? 0 : grouped ? display?.length ?? 0 : flat.filtered;
  const ordered = orderedRows(grouped || treeOn ? null : rowOrder ?? null, count, flat.row);
  const treeStatus = treeData.status === "tooMany" ? "ready" : treeData.status;
  const status = treeOn ? treeStatus : grouped ? g.status : flat.status;
  const rowAtIndex = useCallback((i: number) => (treeItems ? treeItems[i]?.row : ordered ? ordered[i] : flat.row(i)), [treeItems, ordered, flat]);
  // Hücre imleci yalnız düzenlenebilir kolonu olan tabloda (K-172): öteki tabloda yalnız satır vurgusu
  const gridOn = Boolean(cellEditing) && !grouped && (columns ?? []).some((c) => cellEditing!.editableColumn(c));
  /** İmleç klavyeyle (ya da düzenleyiciden) taşındı: görünür alana getirilir. Fareyle kaydırma imleci geri çekmez (K-172). */
  const reveal = useRef(false);
  const startEdit = useCallback((index: number, field: string, initial: string | null) => {
    const row = rowAtIndex(index);
    const col = byField.get(field);
    if (!cellEditing || !row || !col || !cellEditing.canEdit(col, row)) return;
    reveal.current = true;
    setCursor({ index, field });
    setOpenCell({ index, field, initial });
  }, [cellEditing, rowAtIndex, byField]);
  const moveCursor = useCallback((from: { index: number; field: string }, di: number, dj: number) => {
    const j = visible.findIndex((c) => c.field === from.field);
    const index = Math.min(Math.max(from.index + di, 0), Math.max(count - 1, 0));
    const field = visible[Math.min(Math.max(j + dj, 0), visible.length - 1)]?.field ?? from.field;
    reveal.current = true;
    setCursor({ index, field });
  }, [visible, count]);
  /** Düzenleyici açıkken yapıştırma (K-195 demo): düzenleyici kapanır, kapanırken gelen taslağa alma (odak kaybı) yok sayılır. */
  const pasting = useRef(false);
  const finishEdit = useCallback((index: number, field: string, result: { text: string; move: Move } | null) => {
    if (pasting.current) return;
    const row = rowAtIndex(index);
    const col = byField.get(field);
    if (result && row && col && cellEditing) {
      cellEditing.commit(col, row, result.text);
      const selection = selectionRef.current;
      if (selection && selection.ids.length > 1 && selection.ids.includes(String(row.Id))) {
        void selection.rows().then((rows) => rows.forEach((other) => {
          if (other.Id !== row.Id && cellEditing.canEdit(col, other)) cellEditing.commit(col, other, result.text);
        }));
      }
    }
    setOpenCell(null);
    if (result?.move) moveCursor({ index, field }, result.move === "down" ? 1 : 0, result.move === "right" ? 1 : result.move === "left" ? -1 : 0);
  }, [rowAtIndex, byField, cellEditing, moveCursor]);
  /** Klavye ve yapıştırma yalnız hücreden ya da tablo kutusundan (imleç hücresi kaydırmayla çizimden çıkınca odak kutuda kalır). */
  // Hücre menüsü ve kopyalama (K-173): imleçli tabloda imleç hücresi, ötekinde son tıklanan hücre
  const menuOn = true;  // sağ tık ve Ctrl+C her tabloda (K-171)
  const [menu, setMenu] = useState<{ anchor: HTMLElement; items: MenuAction[] } | null>(null);
  const [pick, setPick] = useState<{ index: number; field: string } | null>(null);
  const pickedRef = useRef(picked);
  pickedRef.current = picked;
  const selectionRef = useRef<Selection | null>(null);
  const onMenu = useCallback((_index: number, col: ListColumn, row: Row, anchor: HTMLElement) => {
    const text = (anchor.textContent ?? "").trim();
    const sel = selectionRef.current;
    // Seçili satırda "Seçili n satır" grubu başta (K-171)
    const bulk = sel && pickedRef.current.has(String(row.Id)) ? selectionMenu?.(sel) ?? [] : [];
    const items: MenuAction[] = [
      ...(bulk.length ? [{ kind: "heading" as const, label: T.pickedRows(formatNumber(sel!.ids.length)) }, ...bulk, { kind: "separator" as const, label: "" }] : []),
      { label: T.copy, onClick: () => void copyText(text) },
      ...(cellMenu?.(col, row) ?? []),
    ];
    if (rowMenu) rowMenu.onOpen(row, anchor, items);  // ekranın satır menüsü, hücre seçenekleri başta
    else setMenu({ anchor, items });
  }, [rowMenu, cellMenu, selectionMenu]);
  const onPick = useCallback((index: number, field: string) => setPick({ index, field }), []);
  // Kopyalamada bildirim yok (K-171); yalnız pano kullanılamazsa
  async function copyText(text: string) {
    if (!(await copyCell(text))) emitNotice(T.copyFailed);
  }
  const selectAll = async () => {
    try {
      const r = await listApi(list).ids([...fixed, ...s.filters], undefined, chartSel);  // Ctrl + A grafik seçimindeki kayıtları seçer
      setPicked(new Set(r.ids));
      if (r.truncated) emitNotice(T.selectionMax);
    } catch (e) {
      emitNotice(e instanceof ApiError ? e.message : T.loadError);
    }
  };
  const onSelectKey = (e: KeyboardEvent<HTMLDivElement>): boolean => {
    if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== "a" || openCell) return false;
    const el = e.target as HTMLElement;
    if (el !== scrollRef.current && (!el.closest?.("td[data-cell]") || el.closest("input, select, textarea"))) return false;
    e.preventDefault();
    void selectAll();
    return true;
  };
  const onCopyKey = (e: KeyboardEvent<HTMLDivElement>): boolean => {
    if (!menuOn || !(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== "c" || window.getSelection()?.toString()) return false;
    const target = gridOn ? cursor : pick;
    const el = target && scrollRef.current?.querySelector<HTMLElement>(`td[data-cell="${target.index}|${target.field}"]`);
    if (!el) return false;
    e.preventDefault();
    void copyText((el.textContent ?? "").trim());
    return true;
  };
  const fromGrid = (target: EventTarget) => target === scrollRef.current || Boolean((target as HTMLElement).closest?.("td[data-cell]"))
    && !(target as HTMLElement).closest("button, input, select, a, textarea");
  const onGridKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!gridOn || !cursor || openCell || !fromGrid(e.target)) return;
    const j = visible.findIndex((c) => c.field === cursor.field);
    switch (e.key) {
      case "ArrowUp": moveCursor(cursor, -1, 0); break;
      case "ArrowDown": moveCursor(cursor, 1, 0); break;
      case "ArrowLeft": moveCursor(cursor, 0, -1); break;
      case "ArrowRight": moveCursor(cursor, 0, 1); break;
      case "Tab":
        if ((e.shiftKey && j <= 0) || (!e.shiftKey && j >= visible.length - 1)) return;  // sınırda odak tablodan çıkar
        moveCursor(cursor, 0, e.shiftKey ? -1 : 1);
        break;
      case "Enter": case "F2": startEdit(cursor.index, cursor.field, null); break;
      case "Delete": {  // seçili hücrenin değerini kaldırma (manuel değer, K-172); düzenleyiciyi açmaz
        const row = rowAtIndex(cursor.index);
        const col = byField.get(cursor.field);
        if (!row || !col || !cellEditing?.clear?.(col, row)) return;
        break;
      }
      default: {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "d") {   // aşağı doldur (K-187): en üstteki seçili satırın değeri öteki seçili satırlara
          const col = byField.get(cursor.field);
          const selection = selectionRef.current;
          if (!col || !cellEditing || !selection || selection.ids.length < 2) return;
          const ids = new Set(selection.ids);
          const source = loadedRows().find((r) => ids.has(String(r.Id)));
          if (!source) return;
          const text = cellEditing.editor(col, source).text;
          void selection.rows().then((rows) => rows.forEach((other) => {
            if (other.Id !== source.Id && cellEditing.canEdit(col, other)) cellEditing.commit(col, other, text);
          }));
          break;
        }
        if (e.key.length !== 1 || e.ctrlKey || e.metaKey || e.altKey) return;
        const row = rowAtIndex(cursor.index);
        const col = byField.get(cursor.field);
        // listeli hücrede harf listeyi açar (baş harfle seçim listede sürer); metin ve sayıda yazılan harf değerin yerine geçer
        const listed = Boolean(row && col && cellEditing?.canEdit(col, row) && cellEditing.editor(col, row).kind === "select");
        startEdit(cursor.index, cursor.field, listed ? null : e.key);
      }
    }
    e.preventDefault();
  };
  const onGridPaste = (e: React.ClipboardEvent<HTMLDivElement>) => {
    if (!gridOn || !cursor || !cellEditing?.paste) return;
    const text = e.clipboardData.getData("text/plain");
    if (!text) return;
    const lines = parseClipboard(text);
    if (openCell) {
      // Düzenleyici açık (K-195 demo): listeli hücrede Ctrl+V o hücreden başlayan tablo yapıştırmasıdır (liste kapanır). Sayı ve metin hücresinde
      // panoda birden çok hücre varsa yine tablo yapıştırması; tek değer düzenleyiciye yazılır (tarayıcının kendi yapıştırması).
      const row = rowAtIndex(openCell.index);
      const col = byField.get(openCell.field);
      const listed = Boolean(row && col && cellEditing.editor(col, row).kind === "select");
      if (!listed && lines.length < 2 && (lines[0]?.length ?? 0) < 2) return;
      pasting.current = true;
      setOpenCell(null);
      window.setTimeout(() => { pasting.current = false; }, 80);   // düzenleyicinin kapanırken gelen odak kaybı geçsin
      scrollRef.current?.focus({ preventScroll: true });
    } else if (!fromGrid(e.target)) return;
    e.preventDefault();
    const j = visible.findIndex((c) => c.field === cursor.field);
    const cells: PasteCell[] = [];
    lines.forEach((line, r) => line.forEach((value, c) => {
      const index = cursor.index + r;
      cells.push({ row: index < count ? rowAtIndex(index) : undefined, col: visible[j + c], text: value });
    }));
    cellEditing.paste(cells);
  };
  const error = treeOn ? treeData.error : grouped ? g.error : flat.error;
  const filtered = treeOn ? treeData.filtered : grouped ? g.tree?.filtered ?? 0 : flat.filtered;
  const total = treeOn ? treeData.total : grouped ? g.tree?.total ?? 0 : flat.total;
  const treeTooMany = treeOn && treeData.status === "tooMany";

  const rowPx = Math.round(fontSize * ROW_REM);
  const virtualizer = useVirtualizer({
    count, getScrollElement: () => scrollRef.current, estimateSize: () => rowPx, overscan: OVERSCAN,
    ...(fit ? { measureElement: (el: Element) => el.getBoundingClientRect().height || rowPx } : {}),
  });
  useEffect(() => virtualizer.measure(), [rowPx, virtualizer]);
  const items = virtualizer.getVirtualItems();
  // İmleç hücresine odak. Yalnız klavyeyle taşınan imleç görünür alana getirilir (reveal); fareyle kaydırırken imleç hücresi çizimden
  // çıkarsa odak tablo kutusuna geçer (klavye çalışmaya devam eder), kaydırma geri çekilmez (K-172). Odak tablonun dışındaysa (ör. açık
  // pencere, araç çubuğu) ya da tablodaki bir düğme ve kutudaysa alınmaz.
  // İstenen satır görünür alana gelir (K-188: zaman çubuğunda dilime tıklamak, "Kayda git"). Satır henüz yüklenmemiş bir parçadaysa parçalar
  // sırayla yüklenir ve her yüklemede yeniden bakılır; listede yoksa (süzülmüş olabilir) bırakılır.
  const revealId = revealRow?.id, revealN = revealRow?.n;
  const revealPending = useRef<number | string | null>(null);
  useEffect(() => { revealPending.current = revealId ?? null; }, [revealId, revealN]);
  useEffect(() => {
    const want = revealPending.current;
    if (want === null || grouped || (treeOn && !treeItems)) return;
    for (let i = 0; i < count; i++) {
      const found = rowAtIndex(i);
      if (!found) {
        if (!treeOn) flat.ensure(i, Math.min(count - 1, i + (chunkSize ?? 100) - 1));
        return;
      }
      if (found.Id === want) {
        revealPending.current = null;
        virtualizer.scrollToIndex(i, { align: "center" });   // başlık satırı üstte yer kaplar: ortalanınca satır hep görünür
        return;
      }
    }
    if (count > 0) revealPending.current = null;
  }, [revealId, revealN, rowAtIndex, count]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!cursor || openCell || !gridOn) return;
    const box = scrollRef.current;
    if (!box) return;
    const el = box.querySelector<HTMLElement>(`td[data-cell="${cursor.index}|${cursor.field}"]`);
    const activeEl = document.activeElement;
    const ours = activeEl === document.body || activeEl === box || Boolean(activeEl?.matches("td[data-cell]") && box.contains(activeEl));
    if (!el) {
      if (reveal.current) virtualizer.scrollToIndex(cursor.index);
      else if (activeEl === document.body) box.focus({ preventScroll: true });
      return;
    }
    if (!ours) {
      reveal.current = false;
      return;
    }
    if (activeEl !== el) el.focus({ preventScroll: true });
    if (reveal.current) {
      reveal.current = false;
      revealCell(box, el);
    }
  }, [cursor, openCell, gridOn, items, virtualizer]);
  const first = items[0]?.index ?? 0;
  const last = items[items.length - 1]?.index ?? 0;
  const { ensure: ensureFlat } = flat;
  const { ensure: ensureGroup } = g;
  useEffect(() => {
    if (!items.length || treeOn) return;
    if (!grouped) {
      ensureFlat(first, last);
      return;
    }
    if (!display) return;
    const leaves = new Map<string, { keys: DisplayItem & { kind: "row" }; lo: number; hi: number }>();
    for (let i = first; i <= last && i < display.length; i++) {
      const it = display[i];
      if (it.kind !== "row") continue;
      const cur = leaves.get(it.leaf);
      leaves.set(it.leaf, cur ? { ...cur, hi: it.index } : { keys: it, lo: it.index, hi: it.index });
    }
    leaves.forEach(({ keys, lo, hi }) => ensureGroup(keys.leaf, keys.keys, lo, hi));
  }, [first, last, items.length, grouped, treeOn, display, ensureFlat, ensureGroup]);

  const closePop = useCallback(() => setPop(null), []);
  const closePanel = useCallback(() => setPanel(null), []);
  useDismiss(popRef, pop !== null, closePop);
  useDismiss(panelRef, panel !== null, closePanel);

  const openPop = (kind: "filter" | "column", field: string, anchor: HTMLElement) =>
    setPop((p) => (p?.kind === kind && p.field === field ? null : { kind, field, anchor }));
  // Bütün açılır öğeler ortak yerleşimle görünür alana sığar (docs/12, ui/popover).
  useFloating(popRef, pop?.anchor ?? null, pop !== null);
  useFloating(panelPopRef, panel === "group" ? groupBtnRef : panel === "rules" ? rulesFrom?.anchor ?? null : panel === "filter" ? filterBtnRef : fieldsBtnRef, panel !== null);

  const openRule = (field: string, from: "panel" | "menu") => {
    const col = byField.get(field) ?? columns?.[0];
    if (!col) return;
    setEditing({ rule: { id: newRuleId(s.rules), field: col.field, enabled: true, condition: { op: RULE_OPS[ruleKind(col)][0] },
                         format: {} }, isNew: true, from });
    setPanel(null);
  };
  const closeRule = (from: "panel" | "menu") => {
    setEditing(null);
    if (from === "panel") setPanel("rules");
  };

  const setFilter = (field: string, f: ListFilter | null) => {
    update((st) => ({ ...st, filters: withFilter(st.filters, field, f) }));
    setPop(null);
  };
  const others = useMemo(() => [...fixed, ...s.filters.filter((f) => f.field !== pop?.field)], [fixed, s.filters, pop?.field]);
  const filterOf = (field: string) => s.filters.find((f) => f.field === field);

  const columnAction = (field: string, action: ColumnAction) => {
    if (action === "ruleAdd" || action === "ruleManage") {
      if (pop) setRulesFrom({ anchor: pop.anchor, field });
      setPop(null);
      if (action === "ruleAdd") openRule(field, "menu");
      else setPanel("rules");
      return;
    }
    update((st) => {
      const i = st.order.indexOf(field);
      switch (action) {
        case "left": return { ...st, order: moveField(st.order, field, -1) };
        case "right": return { ...st, order: moveField(st.order, field, 1) };
        case "pin": return { ...st, pinned: i + 1 };
        case "unpin": return { ...st, pinned: 0 };
        case "group": return { ...st, groupBy: [...st.groupBy, field] };
        case "hide": return withOrder(st, st.order.filter((f) => f !== field));
        case "resetWidth": {
          const widths = { ...st.widths };
          delete widths[field];
          return { ...st, widths };
        }
        default:
          return st;
      }
    });
    setPop(null);
  };
  const onHeaderKey = (field: string, e: KeyboardEvent) => {
    if (!e.altKey || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
    e.preventDefault();
    update((st) => ({ ...st, order: moveField(st.order, field, e.key === "ArrowLeft" ? -1 : 1) }));
  };
  const dragOver = (field: string, e: DragEvent<HTMLTableCellElement>) => {
    if (!drag || drag.field === field) return;
    e.preventDefault();
    const r = e.currentTarget.getBoundingClientRect();
    const side = e.clientX < r.left + r.width / 2 ? "before" : "after";
    if (drag.over !== field || drag.side !== side) setDrag({ ...drag, over: field, side });
  };
  const drop = (field: string, e: DragEvent) => {
    e.preventDefault();
    if (drag && drag.field !== field) {
      update((st) => ({ ...st, order: dropField(st.order, drag.field, field, drag.side ?? "before") }));
    }
    setDrag(null);
  };
  /** Düzey başına grup kimlikleri (toplu daralt / aç, Alt+tıklama). */
  const idsByLevel = useMemo(() => {
    const levels: string[][] = [];
    const walk = (nodes: GroupNode[], depth: number) => nodes.forEach((n) => {
      (levels[depth] ??= []).push(JSON.stringify(n.key));
      if (n.children) walk(n.children, depth + 1);
    });
    walk(g.tree?.groups ?? [], 0);
    return levels;
  }, [g.tree]);
  const allGroupIds = idsByLevel.flat();
  /** Alt+tıklama: bu düzeydeki bütün gruplar, tıklanan grubun tersi duruma geçer (U-11). */
  const toggleLevel = (depth: number, id: string) => setCollapsed((c) => {
    const close = !c.has(id);
    const next = new Set(c);
    (idsByLevel[depth] ?? []).forEach((x) => (close ? next.add(x) : next.delete(x)));
    return next;
  });
  const toggleGroup = (id: string) => setCollapsed((c) => {
    const next = new Set(c);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });

  /** Ekrandaki görünüm durumu + kapsam (K-91): anlık dosya iner, arka plandaki iş bildirimle izlenir. */
  const runExport = async (scope: ExportScope, withChart = false) => {
    let chartPng: string | undefined;
    if (withChart) {  // "Grafiği ekle" (K-179): görsel tarayıcıda üretilir, dosyaya "Grafik" sayfası olarak girer
      const url = await chartImage.current?.().catch(() => null);
      if (!url) throw new Error(T.exportChartFailed);
      chartPng = url.split(",")[1];
    }
    const result = await listApi(list).export({
      fields: s.order, widths: s.widths, sort: s.sort, filters: [...fixed, ...s.filters], group_by: grouped ? s.groupBy : [], aggregates,  // ağaç kipinde düz liste (K-214)
      scope: fixed.length ? { ...scope, rows: "filtered" } : scope,  // "Tümü" sabit filtreyi aşmaz
      rules: active,
      ...(chartSel ? { chart_selection: chartSel } : {}),  // "ekrandaki filtrelerle" kapsamında grafik seçimi de (K-179)
      ...(chartPng ? { chart_image: chartPng } : {}),
      ...(s.totals ? { totals: true } : {}),   // toplam satırı (K-210)
      ...(excelCards.length ? { cards: excelCards } : {}),   // özet kartları Bilgi sayfasında (K-222): geçerli kartlar, alt bilgisiz (Excel'e yazılmaz)
    });
    if (result.kind === "file") saveBlob(result.blob, result.fileName);
    else trackExport({ jobId: result.job_id, title: exportInfo?.title ?? list, fileName: result.file_name, rows: result.rows });
    setExporting(false);
  };

  // Pivot açıkken Excel düğmesi pivotu ekrandaki şekille aktarır: pencere açılmaz, dosya hemen iner (K-183)
  const exportPivot = async () => {
    if (!s.pivot || pivotExporting) return;
    setPivotExporting(true);
    try {
      const byField = new Map((columns ?? []).map((c) => [c.field, c]));
      const file = await listApi(list).pivotExport({ ...pivotExportRequest(s.pivot, chartFilters, chartSel, scenario?.id, byField), title: exportInfo?.title });
      saveBlob(file.blob, file.fileName);
    } catch (e) {
      emitNotice(e instanceof ApiError ? e.message : tr.pivot.exportFailed);
    } finally {
      setPivotExporting(false);
    }
  };

  // Kolonlar gelmeden (yükleniyor, hata) de şeridin solu ve sağ ucu çizilir: sekmeler ve kartın Büyüt / ✕'i kaybolmaz (K-173)
  const bareStrip = (toolbarLead || toolbarEnd) ? (
    <div className={`sc-table-toolbar${compact ? " sc-table-toolbar--compact" : ""}`}>
      <div className="sc-table-toolbar-main">{toolbarLead}</div>
      <div className="sc-table-tools">{toolbarEnd}</div>
    </div>
  ) : null;
  if (columnsError) {
    return (
      <>
        {bareStrip}
        <Alert tone="error" title={T.loadError}>
          {columnsError.message} <Button size="sm" onClick={() => setColumnsAttempt((n) => n + 1)}>{T.retry}</Button>
        </Alert>
      </>
    );
  }
  if (!columns || !state) return <>{bareStrip}<p className="sc-muted">{T.loading}</p></>;

  const paddingTop = items[0]?.start ?? 0;
  const replaced = ganttOn;
  // Dönem filtresinin çipi (yalnız Gantt'ta): "Dönem: H49 · 30.11 – Oca 2027"
  const ganttRange = ganttOn ? s.gantt?.period ?? null : null;
  const periodName = (no: number | null, end: "from" | "to") => {
    const all = ganttSlot?.periods ?? [];
    if (no === null) return all.length ? periodHeader(end === "from" ? all[0] : all[all.length - 1]) : "…";
    const p = all.find((x) => x.no === no);
    return p ? periodHeader(p) : String(no);
  };
  const aboveOn = Boolean(above) && !grouped && !pivotOn && !chartOpen && !replaced;
  const abovePane = s.above ?? ABOVE_DEFAULT;
  const extraCols = (rowMenu ? 1 : 0) + (selRem ? 1 : 0);
  /** Başlıktaki kutu: yüklü satırların hepsi (parça parça yüklenir; filtrelenmiş liste kaydırdıkça gelir). */
  const loadedRows = (): Row[] => {
    const rows: Row[] = [];
    for (let i = 0; i < count; i++) {
      const r = rowAtIndex(i);
      if (r) rows.push(r);
    }
    return rows;
  };
  const allPicked = picked.size > 0 && picked.size >= filtered;
  const somePicked = picked.size > 0 && !allPicked;
  const togglePick = (id: string, on?: boolean) => setPicked((p) => {
    const next = new Set(p);
    if (on ?? !next.has(id)) next.add(id);
    else next.delete(id);
    return next;
  });
  /** Satır tıklaması (K-171): Ctrl ekler ya da çıkarır (ilk Ctrl tıklamada son tıklanan satır da girer), Shift aralığı seçer; düz tık seçimi temizler. */
  const onRowClick = (index: number, row: Row, e: ReactMouseEvent): boolean => {
    const id = String(row.Id);
    if (partPick.current) {   // pano parçası (çapraz süzme): seçili satırı yeniden tıklamak seçimi kaldırır
      const m = new Map(partRows.current);
      const toggle = e.ctrlKey || e.metaKey;
      if (toggle) {
        if (m.has(id)) m.delete(id);
        else m.set(id, row);
      } else if (m.size === 1 && m.has(id)) m.clear();
      else { m.clear(); m.set(id, row); }
      partRows.current = m;
      partPick.current({ kind: "rows", rows: [...m.values()] });
      setPicked(toggle && m.size > 1 ? new Set(m.keys()) : new Set());
      setSelectedId(m.size === 1 ? (m.values().next().value as Row).Id : null);
      anchorRef.current = index;
      return true;
    }
    if (e.ctrlKey || e.metaKey) {
      const anchorRow = plainRef.current && anchorRef.current !== null && !grouped ? rowAtIndex(anchorRef.current) : undefined;  // güncelleyiciden önce
      setPicked((p) => {
        const next = new Set(p);
        if (!next.size && anchorRow && String(anchorRow.Id) !== id) next.add(String(anchorRow.Id));
        if (next.has(id)) next.delete(id);
        else next.add(id);
        return next;
      });
      anchorRef.current = index;
      plainRef.current = false;
      return true;
    }
    if (e.shiftKey && anchorRef.current !== null && !grouped) {
      const [lo, hi] = [Math.min(anchorRef.current, index), Math.max(anchorRef.current, index)];
      setPicked((p) => {
        const next = new Set(p);
        for (let i = lo; i <= hi; i++) {
          const r = rowAtIndex(i);
          if (r) next.add(String(r.Id));
        }
        return next;
      });
      return true;
    }
    anchorRef.current = index;
    plainRef.current = true;
    // düzenlenebilir tabloda seçili satırın hücresine tıklamak seçimi bozmaz (K-187: girilen değer seçili satırların hepsine uygulanır)
    if (picked.size && !(gridOn && picked.has(id))) setPicked(new Set());
    setSelectedId(row.Id);
    return false;
  };
  rowClickRef.current = onRowClick;
  // Seçili satırlar (yüklü olmayanlar da): Id filtresiyle parça parça okunur
  selectionRef.current = picked.size ? {
    ids: [...picked],
    rows: async () => {
      const have = new Map(loadedRows().map((r) => [String(r.Id), r]));
      const missing = [...picked].filter((id) => !have.has(id));
      for (let i = 0; i < missing.length; i += chunkSize) {
        const part = missing.slice(i, i + chunkSize);
        const r = await listApi(list).query({ fields: s.order, sort: [], filters: [...fixed, { field: "Id", op: "in", values: part }], offset: 0, limit: chunkSize });
        r.rows.forEach((row) => have.set(String(row.Id), row));
      }
      return [...picked].map((id) => have.get(id)).filter((r): r is Row => Boolean(r));
    },
  } : null;
  const paddingBottom = items.length ? virtualizer.getTotalSize() - items[items.length - 1].end : 0;
  const popColumn = pop ? byField.get(pop.field) : undefined;
  const multi = s.sort.length > 1;
  const pinnedCell = (i: number): { className: string; style?: CSSProperties } =>
    i < pinnedCount ? { className: `is-pinned${i === pinnedCount - 1 ? " is-pinned-last" : ""}`, style: { left: `${pinStart(i)}rem` } }
                 : { className: "" };
  const colClass = (c: ListColumn, i: number) =>
    [isNumeric(c) ? (fieldHints?.[c.field]?.left ? "sc-num" : "is-num sc-num") : "", pinnedCell(i).className].filter(Boolean).join(" ") || undefined;

  const renderRow = (key: string | number | bigint, index: number, row: Row | undefined, tree?: RowTree) => (
    <DataRow key={String(key)} index={index} row={row} tree={tree} cells={cellSpecs} selected={Boolean(row) && row!.Id === (selectedRowId !== undefined ? selectedRowId : selectedId)}
             picked={Boolean(row) && picked.has(String(row!.Id))} onSelect={onRowSelect} active={active} ruleText={ruleText} cellRender={cellRender} cellWrap={cellWrap} cellClass={cellClass} rowProps={rowProps} rowMenu={rowMenu}
             measure={fit ? virtualizer.measureElement : undefined}
             edit={gridOn && cellEditing ? {
               spec: cellEditing, cursorField: cursor?.index === index ? cursor.field : null,
               open: openCell?.index === index ? openCell : null,
               onCell: (i, f) => setCursor({ index: i, field: f }), onStart: (i, f) => startEdit(i, f, null), onDone: finishEdit,
             } : undefined}
             onMenu={menuOn ? onMenu : undefined} onPick={menuOn && !gridOn ? onPick : undefined}
             check={selRem && row ? {
               checked: picked.has(String(row.Id)), label: T.selectRow,
               onChange: (next) => { togglePick(String(row.Id), next); anchorRef.current = index; },
             } : selRem ? { checked: false, label: "", onChange: () => {} } : undefined} />
  );
  // Grup adı, ara toplamı olmayan baştaki kolonları kaplar (kesilmesin); sabit kolon varsa sabit bölgeyi aşmaz.
  const firstAgg = visible.findIndex((c) => aggregateOf(c, s).fn !== "none");
  const leading = Math.max(1, firstAgg === -1 ? visible.length : firstAgg);
  const aggCell = (c: ListColumn, node: Pick<GroupNode, "aggregates" | "mixed_units" | "unit_decimals">) => {
    const spec = aggregateOf(c, s);
    if (spec.fn === "none") return "";
    const cmp = parts.get(c.field);
    if (cmp) {   // karşılaştırma (K-225): A ve B kendi ara toplamı, Fark ve Fark % ara toplamlardan (sunucu)
      const text = (k: ComparePart) => {
        if (node.mixed_units.includes(cmp[k].field)) return <span className="sc-muted" title={T.mixedUnits} aria-label={T.mixedUnits}>—</span>;
        return partText(k, formatAggregate(cmp[k], k === "p" ? { fn: "sum" } : spec, node), node.aggregates[cmp[k].field]);
      };
      return <CompareCells parts={cmp} good={compareSpec?.good?.[c.field] ?? null} value={node.aggregates[cmp.d.field]} text={text} />;
    }
    if (node.mixed_units.includes(c.field)) {
      return <span className="sc-muted" title={T.mixedUnits} aria-label={T.mixedUnits}>—</span>;
    }
    const label = spec.fn === "wavg" ? T.weightedBy(byField.get(spec.weight ?? "")?.label ?? "") : T.aggFns[spec.fn];
    const value = formatAggregate(c, spec, node);
    return value && <span title={label}><span className="sc-agg-fn">{T.aggShort[spec.fn]}</span>{value}</span>;
  };
  const labelSpan = pinnedCount > 0 ? Math.min(leading, pinnedCount) : leading;
  const showTotals = Boolean(totalsNode && totalsNode.count > 0 && status === "ready");   // satır yokken gizli (K-210)
  const renderGroup = (key: string | number | bigint, index: number, it: DisplayItem & { kind: "group" }) => {
    const open = !collapsed.has(it.id);
    const field = s.groupBy[it.depth];
    return (
      <tr key={String(key)} aria-rowindex={index + 2} aria-level={it.depth + 1} aria-expanded={open} tabIndex={0}
          className={`sc-table-group sc-table-group--${it.depth === 0 ? 1 : 2}`} title={T.groupToggleHint}
          onClick={(e) => (e.altKey ? toggleLevel(it.depth, it.id) : toggleGroup(it.id))}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              if (e.altKey) toggleLevel(it.depth, it.id);
              else toggleGroup(it.id);
            }
          }}>
        <td colSpan={labelSpan} className={labelSpan === pinnedCount ? "is-pinned is-pinned-last" : pinnedCell(0).className || undefined}
            style={pinnedCell(0).style}>
          <span className="sc-tgroup-head" style={{ paddingLeft: `${it.depth * GROUP_INDENT_REM}rem` }}>
            {open ? <ChevronDown aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
            <span className="sc-tgroup-value">{groupLabel(byField.get(field), it.node.key[it.depth])}</span>
            <span className="sc-muted sc-num">· {T.groupRows(formatNumber(it.node.count))}</span>
          </span>
        </td>
        {visible.slice(labelSpan).map((c, j) => (
          <td key={c.field} className={colClass(c, j + labelSpan)} style={pinnedCell(j + labelSpan).style}>
            {aggCell(c, it.node)}
          </td>
        ))}
        {rowMenu && <td className="sc-table-rowmenu" />}
      </tr>
    );
  };

  // Özet kartları (K-222): yönetim yalnız fonksiyon 107 yazma yetkisinde; şirket görünümünde düzenlenir, öteki görünümde salt okunur
  const currentView = views.views.find((v) => v.id === views.currentId) ?? null;
  const canManageCards = Boolean(me && can(me, 107, "write"));
  const cardsEditable = canManageCards && (part ? part.editing   // parçanın kartları pano düzenlemesiyle (K-224)
    : currentView ? currentView.is_shared && currentView.is_owner : views.currentPreset ? views.canEditPresets : views.canEditStandard);
  const openCards = () => {   // panel şeridin altından başlar, görünümün üstüne biner
    const root = rootRef.current?.getBoundingClientRect();
    const bar = toolbarRef.current?.getBoundingClientRect();
    setCardsTop(root && bar ? bar.bottom - root.top : 0);
    setCardsPanel(true);
  };

  return (
    <div className="sc-table" ref={rootRef}>
      {views.error && <Alert tone="risk">{views.error}</Alert>}
      {views.warnings.length > 0 && partBar && (
        <Alert tone="info" title={T.viewWarnings} onClose={views.dismissWarnings}>{views.warnings.join(" ")}</Alert>
      )}
      {status === "error" && (
        <Alert tone="error" title={T.loadError}>
          {error ? reasonOf(error) : ""} <Button size="sm" onClick={treeOn ? treeData.retry : grouped ? g.retry : flat.retry}>{T.retry}</Button>
        </Alert>
      )}

      {/* Araç çubuğu ve filtre / gruplama satırı sayfa zemininde; tablo çerçevesi başlık satırından başlar (U-22, docs/12) */}
      {partBar && <div className={`sc-table-toolbar${compact ? " sc-table-toolbar--compact" : ""}`} ref={toolbarRef}>
        <div className="sc-table-toolbar-main">{toolbarLead}</div>
        <div className="sc-table-tools" ref={panelRef}>
          {toolbarActions}
          {ganttOn && s.gantt && (typeof ganttSlot?.actions === "function" ? ganttSlot.actions(s.gantt) : ganttSlot?.actions)}
          {ganttOn && (
            <button type="button" className={`sc-tool-btn${s.filters.length || ganttRange ? " has-mark" : ""}`} ref={filterBtnRef} aria-expanded={panel === "filter"}
                    aria-haspopup="dialog" aria-label={tr.gantt.filter.button} title={tr.gantt.filter.button}
                    onClick={() => setPanel((p) => (p === "filter" ? null : "filter"))}><Funnel aria-hidden="true" /></button>
          )}
          <ViewBar views={views} state={s} onClearSort={() => update((st) => ({ ...st, sort: [] }))} part={Boolean(part)}
                   pivot={!part || partKind === "Pivot" ? { on: pivotOn, toggle: togglePivot, openPanel: () => setPivotPanel(true) } : undefined}
                   gantt={ganttSlot && (ganttSlot.standard || s.gantt) && (!part || partKind === "Gantt") ? { on: ganttOn, toggle: toggleGantt, openPanel: () => setGanttPanel(true) } : undefined}
                   multi={fit || part ? undefined : { on: multiOn, toggle: () => { const next = !multiOn; setMultiOn(next); userPrefs(userId).setMultiSelect(list, next); } }}
                   totals={pivotOn || ganttOn ? undefined : { on: Boolean(s.totals), toggle: () => update((st) => ({ ...st, totals: !st.totals })) }}
                   tree={trees.length ? { pairs: trees, value: treeOn ? treePair!.id : null, choose: chooseTree } : undefined}
                   cards={canManageCards ? { open: openCards } : undefined}
                   compare={compareInfo && !ganttOn ? { open: () => setCompareDialog(true) } : undefined}
                   tabs={part ? undefined : tabsMenu ?? undefined}>
            {/* Gantt'ta Grupla ve Alanlar yok (K-208 demo 4); tablo ve pivotta var */}
            {!ganttOn && (
              <button type="button" className={`sc-tool-btn${s.groupBy.length ? " has-mark" : ""}`} ref={groupBtnRef} aria-expanded={panel === "group"}
                      aria-label={T.group(s.groupBy.length)}
                      title={pivotOn ? `${T.group(s.groupBy.length)} · ${tr.pivot.notInPivot}` : treeOn ? `${T.group(s.groupBy.length)} · ${T.notInTree}` : T.group(s.groupBy.length)}
                      disabled={pivotOn || treeOn} onClick={() => setPanel((p) => (p === "group" ? null : "group"))}><Rows3 aria-hidden="true" /></button>
            )}
            {grouped && (
              <div className="sc-btn-group" role="group" aria-label={T.groupToggles}>
                <button type="button" className="sc-tool-btn" aria-label={T.collapseAll} title={T.collapseAll}
                        onClick={() => setCollapsed(new Set(allGroupIds))}><FoldVertical aria-hidden="true" /></button>
                <button type="button" className="sc-tool-btn" aria-label={T.expandAll} title={T.expandAll}
                        onClick={() => setCollapsed(new Set())}><UnfoldVertical aria-hidden="true" /></button>
                {s.groupBy.length >= 2 && (
                  <button type="button" className="sc-tool-btn" aria-label={T.expandLevel1} title={T.expandLevel1}
                          onClick={() => setCollapsed(new Set(idsByLevel.slice(1).flat()))}><ListCollapse aria-hidden="true" /></button>
                )}
              </div>
            )}
            {!ganttOn && (
              <button type="button" className="sc-tool-btn" ref={fieldsBtnRef} aria-expanded={panel === "fields"}
                      aria-label={T.fields(visible.length, baseColumns!.length)}
                      title={pivotOn ? `${T.fields(visible.length, baseColumns!.length)} · ${tr.pivot.notInPivot}` : T.fields(visible.length, baseColumns!.length)}
                      disabled={pivotOn} onClick={() => setPanel((p) => (p === "fields" ? null : "fields"))}><Columns3 aria-hidden="true" /></button>
            )}
            {exportInfo && (
              <button type="button" className="sc-tool-btn" aria-label={T.exportButton} title={T.exportButton}
                      disabled={pivotOn && (pivotExporting || !s.pivot || !pivotReady(s.pivot))}
                      onClick={() => (pivotOn ? void exportPivot() : setExporting(true))}><Download aria-hidden="true" /></button>
            )}
            {!part && (
              <button type="button" className={`sc-tool-btn${chartOpen ? " is-on" : ""}`} aria-label={tr.chart.chart} title={chartOpen ? tr.chart.close : tr.chart.chart}
                      aria-pressed={chartOpen} disabled={!chartOpen && !chartPossible} onClick={toggleChart}><ChartColumn aria-hidden="true" /></button>
            )}
            {ganttOn && ganttSlot?.buttons}
          </ViewBar>
          {toolbarEnd}
          {panel === "filter" && ganttOn && (
            <GanttFilter ref={panelPopRef} list={list} periods={ganttSlot?.periods ?? []} range={ganttRange}
                         onRange={(period) => update((st) => (st.gantt ? { ...st, gantt: { ...st.gantt, period } } : st))}
                         columns={baseColumns!} relations={relations} loadRelated={loadRelated}
                         used={[...new Set(s.filters.map((f) => f.field))].filter(isRelatedField)}
                         onRelated={(col) => addRelated([col])} filterOf={filterOf}
                         others={(field) => [...fixed, ...s.filters.filter((f) => f.field !== field)]}
                         onFilter={(field, f) => { update((st) => ({ ...st, filters: withFilter(st.filters, field, f) })); setPanel(null); }} />
          )}
          {panel === "group" && (
            <GroupPanel ref={panelPopRef} columns={columns} groupBy={s.groupBy}
                        onChange={(groupBy) => update((st) => ({ ...st, groupBy }))} />
          )}
          {panel === "rules" && (
            <RulesPanel ref={panelPopRef} rules={s.rules} columns={columns} visible={s.order}
                        onChange={(rules) => update((st) => ({ ...st, rules }))}
                        onEdit={(rule) => { setEditing({ rule, isNew: false, from: "panel" }); setPanel(null); }}
                        onAdd={() => openRule(rulesFrom?.field ?? s.order[0], "panel")} />
          )}
          {panel === "fields" && (
            <FieldPanel ref={panelPopRef} columns={mergeColumns(baseColumns!, calcAdded)} relations={relations} order={s.order} loadRelated={loadRelated}
                        onAddCalculated={me && calcTarget && can(me, 106, "write") ? () => { setPanel(null); setCalcOpen(true); } : undefined}
                        onToggleRelated={(col, on) => {
                          if (on) addRelated([col]);
                          update((st) => withOrder(st, on ? [...st.order, col.field] : st.order.filter((f) => f !== col.field)));
                        }}
                        visibility={Object.fromEntries(columns.map((c) => [c.field, s.order.includes(c.field)]))}
                        onToggle={(field, on) => update((st) => withOrder(st, on ? [...st.order, field] : st.order.filter((f) => f !== field)))}
                        onReset={() => update((st) => withOrder(st, standardState(baseColumns!).order))} />
          )}
        </div>
      </div>}

      {partBar && (s.filters.length > 0 || grouped || pickChip || ganttRange || compareSpec || lockedOn) && (
        <div className="sc-table-status">
          {lockedOn && <LockedChip text={conditionSentence(lockedGroups!, (f) => byField.get(f)?.label ?? f)} />}
          {compareSpec && (
            <CompareChip a={scenario?.name ?? ""} b={compareSpec.kind === "previous" ? tr.compare.previous
              : scenarioName(scenarioOptions.find((o) => o.id === compareSpec.scenario_id)) || "…"}
                         onOpen={() => setCompareDialog(true)} onClear={() => update((st) => ({ ...st, compare: null }))} />
          )}
          {ganttRange && (
            <span className="sc-chip-filter" data-testid="gantt-period-chip">
              <span className="sc-chip-filter-text">{tr.gantt.filter.chip(periodName(ganttRange.from, "from"), periodName(ganttRange.to, "to"))}</span>
              <button type="button" className="sc-chip-filter-x" aria-label={tr.gantt.filter.clearPeriod} title={tr.gantt.filter.clearPeriod}
                      onClick={() => update((st) => (st.gantt ? { ...st, gantt: { ...st.gantt, period: null } } : st))}><X aria-hidden="true" /></button>
            </span>
          )}
          <FilterChips filters={s.filters} byField={byField} onRemove={(f) => setFilter(f, null)}
                       onEdit={(f, el) => openPop("filter", f, el)} />
          {pickChip && (
            <span className="sc-chip-filter sc-chip-chart" data-testid="chart-chip">
              <span className="sc-chip-filter-text">{pickChip.label}</span>
              <button type="button" className="sc-chip-filter-x" aria-label={pickChip.clearLabel} title={pickChip.clearLabel} onClick={pickChip.clear}><X aria-hidden="true" /></button>
            </span>
          )}
          {s.filters.length > 0 && (
            <Button size="sm" variant="ghost" icon={FunnelX} onClick={() => update((st) => ({ ...st, filters: [] }))}>{T.clearFilters}</Button>
          )}
          {grouped && (
            <span className="sc-table-grouped">{T.groupedBy(s.groupBy.map((f) => byField.get(f)?.label ?? f).join(" › "))}</span>
          )}
        </div>
      )}

      <SummaryCards cards={cards} columns={columns} data={measured.data} failed={measured.failed} error={measured.error} compare={compareSpec} />
      {cardsOnly && cards.length === 0 && <div className="sc-board-empty"><p className="sc-muted">{tr.dashboard.noCards}</p></div>}
      {cardsPanel && (
        <div className="sc-summary-panel-host" style={{ top: `${cardsTop}px` }}>
          <SummaryCardsPanel cards={cards} columns={columns} baseColumns={mergeColumns(baseColumns!, calcAdded)} visible={s.order} relations={relations}
                             loadRelated={loadRelated} onRelated={addRelated} readOnly={!cardsEditable}
                             used={[...new Set([...s.order, ...s.filters.map((f) => f.field), ...cards.flatMap((c) => [c.field, c.weight ?? ""])])].filter(isRelatedField)}
                             onChange={(next) => update((st) => ({ ...st, cards: next }))} onClose={() => setCardsPanel(false)} />
        </div>
      )}
      {menu && (
        <RowPopMenu label={T.cellMenu} anchor={menu.anchor} onClose={() => setMenu(null)}>
          <MenuActions items={menu.items} onDone={() => setMenu(null)} end={false} />
        </RowPopMenu>
      )}
      {aboveOn && (
        <>
          <div className="sc-above-pane" style={{ flex: `${abovePane.height} 1 0` }}>{above!(loadedRows(), { ...abovePane, setZoom: (zoom) => setAbove({ zoom }) })}</div>
          <div role="separator" aria-orientation="horizontal" aria-label={T.aboveResize} tabIndex={0} className="sc-md-splitter sc-chart-splitter"
               aria-valuenow={Math.round(abovePane.height * 100)} aria-valuemin={15} aria-valuemax={85}
               onMouseDown={onAboveSplit} onDoubleClick={() => setAbove({ height: ABOVE_DEFAULT.height })}
               onKeyDown={(e) => {
                 if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
                 e.preventDefault();
                 setAbove({ height: abovePane.height + (e.key === "ArrowDown" ? 0.05 : -0.05) });
               }} />
        </>
      )}
      {chartOpen && s.chart && (
        <>
          <ChartPane list={list} columns={columns} filters={chartFilters} chart={s.chart} reloadKey={dataReload} compare={compareSpec} compareNames={compareNames} style={chartFull ? { flex: "1 1 0" } : { flex: `${s.chart.height} 1 0` }}
                     fresh={chartFresh} onSettled={() => setChartFresh(false)} pick={chartPick} onPick={setChartPick}
                     canExport={Boolean(exportInfo) && !part} imageRef={chartImage} part={part ? { editing: part.editing, panel: part.open === "chart" } : undefined}
                     onChange={(chart) => update((st) => ({ ...st, chart }))} onClose={toggleChart} />
          {!chartFull && (
            <div role="separator" aria-orientation="horizontal" aria-label={tr.chart.resize} tabIndex={0} className="sc-md-splitter sc-chart-splitter"
                 aria-valuenow={Math.round(s.chart.height * 100)} aria-valuemin={15} aria-valuemax={85}
                 onMouseDown={onChartSplit} onDoubleClick={() => setChartHeight(DEFAULT_HEIGHT)}
                 onKeyDown={(e) => {
                   if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
                   e.preventDefault();
                   setChartHeight((s.chart?.height ?? DEFAULT_HEIGHT) + (e.key === "ArrowDown" ? 0.05 : -0.05));
                 }} />
          )}
        </>
      )}
      {pivotOn && s.pivot && (
        <div className={`sc-pivot-wrap${pivotNarrow ? " is-narrow" : ""}`} ref={pivotWrapRef}
             style={chartOpen && s.chart ? (chartFull ? { display: "none" } : { flex: `${1 - s.chart.height} 1 0` }) : undefined}>
          <PivotGrid list={list} columns={columns} pivot={s.pivot} filters={chartFilters} selection={chartSel} chunkSize={chunkSize ?? 100}
                     reloadKey={dataReload} compare={compareSpec} compareNames={compareNames} onFilter={(field, anchor) => openPop("filter", field, anchor)} isFiltered={(field) => Boolean(filterOf(field))}
                     onWidths={(widths) => setPivot({ ...s.pivot!, widths })} onMenu={pivotMenu} onSelect={pivotSelect} />
          {pivotPanel && (
            <PivotPanel pivot={s.pivot} columns={columns} baseColumns={baseColumns!} relations={relations} loadRelated={loadRelated} onRelated={addRelated}
                        periodTable={period.table} calculated={period.calculated} compare={Boolean(compareSpec)}
                        usedFields={[...new Set([...pivotFields, ...s.filters.map((f) => f.field)])].filter(isRelatedField)}
                        onChange={setPivot} onClose={() => setPivotPanel(false)} />
          )}
        </div>
      )}
      {replaced && s.gantt && ganttSlot && (
        <div className="sc-table-replace" style={chartOpen && s.chart ? (chartFull ? { display: "none" } : { flex: `${1 - s.chart.height} 1 0` }) : undefined}>
          {ganttSlot.render({ gantt: s.gantt, filters: chartFilters, sort: s.sort, setGantt: (next) => setGantt(next), panel: ganttPanel,
                              closePanel: () => setGanttPanel(false), isStandard: views.currentId === null, columns, addRelated: (c) => addRelated([c]) })}
        </div>
      )}
      <div className="sc-table-scroll" ref={scrollRef} data-testid="table-scroll" tabIndex={-1}
           style={pivotOn || replaced || cardsOnly ? { display: "none" } : chartOpen && s.chart ? (chartFull ? { display: "none" } : { flex: `${1 - s.chart.height} 1 0` })
             : aboveOn ? { flex: `${1 - abovePane.height} 1 0` } : undefined}
           onKeyDown={(e) => { if (!onSelectKey(e) && !onCopyKey(e) && gridOn) onGridKey(e); }} onPaste={gridOn ? onGridPaste : undefined}>
        <table className={`sc-table-grid${fit ? " sc-table-grid--fit" : ""}`} aria-rowcount={count + (showTotals ? 2 : 1)} aria-colcount={visible.length + extraCols}
               style={fit ? undefined : { width: `${visible.reduce((sum, c) => sum + width(c.field), (rowMenu ? ROW_MENU_REM : 0) + selRem)}rem`,
                                         // sabitlenmiş kolonların genişliği: karşılaştırma grubunun başlığı yatay kaydırmada bunun sağında kalır (K-225)
                                         ["--pin-w" as string]: `${pinStart(pinnedCount)}rem`, ["--rowmenu-w" as string]: `${rowMenu ? ROW_MENU_REM : 0}rem` }}>
          {!fit && (
            <colgroup>
              {selRem > 0 && <col style={{ width: `${SELECT_REM}rem` }} />}
              {visible.map((c) => <col key={c.field} style={{ width: `${width(c.field)}rem` }} />)}
              {rowMenu && <col style={{ width: `${ROW_MENU_REM}rem` }} />}
            </colgroup>
          )}
          <thead>
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id} aria-rowindex={1}>
                {selRem > 0 && (
                  <th scope="col" className="sc-table-check is-pinned" style={{ left: 0 }}>
                    <input type="checkbox" aria-label={T.selectAll} checked={allPicked} ref={(el) => { if (el) el.indeterminate = somePicked; }}
                           onChange={() => (picked.size ? setPicked(new Set()) : void selectAll())} />
                  </th>
                )}
                {group.headers.map((h) => {
                  const col = byField.get(h.column.id)!;
                  const i = order.indexOf(col.field);
                  const dir = h.column.getIsSorted();
                  const cmp = parts.get(col.field);
                  const side = col.field === SIDE_FIELD;
                  const isFiltered = Boolean(filterOf(col.field));
                  const pin = pinnedCell(i);
                  const dropClass = drag?.over === col.field ? ` is-drop-${drag.side}` : "";
                  return (
                    <th key={h.id} scope="col" style={pin.style} draggable={!side}
                        className={[isNumeric(col) && !fieldHints?.[col.field]?.left ? "is-num" : "", cmp ? "sc-cmp-th" : "", pin.className, dropClass.trim()].filter(Boolean).join(" ") || undefined}
                        aria-sort={dir === "asc" ? "ascending" : dir === "desc" ? "descending" : undefined}
                        onDragStart={(e) => { e.dataTransfer?.setData("text/plain", col.field); setDrag({ field: col.field }); }}
                        onDragOver={side ? undefined : (e) => dragOver(col.field, e)} onDrop={side ? undefined : (e) => drop(col.field, e)}
                        onDragEnd={() => setDrag(null)}>
                      <div className="sc-table-head">
                        <button type="button" className="sc-table-sort" title={col.note ?? undefined}
                                onClick={h.column.getToggleSortingHandler()} onKeyDown={(e) => onHeaderKey(col.field, e)}>
                          <span className="sc-table-label">{col.label}</span>
                          {gridOn && cellEditing!.editableColumn(col) && <span className="sc-table-edit-mark" title={T.editableColumn} aria-label={T.editableColumn}>✎</span>}
                          {dir === "asc" && <ArrowUp aria-hidden="true" />}
                          {dir === "desc" && <ArrowDown aria-hidden="true" />}
                          {dir && multi && (
                            <span className="sc-table-sort-n sc-num" aria-label={T.sortPriority(h.column.getSortIndex() + 1)}>
                              {h.column.getSortIndex() + 1}
                            </span>
                          )}
                        </button>
                        <span className={`sc-table-head-tools${isFiltered ? " has-filter" : ""}`}>
                          <button type="button" className={`sc-table-filter-btn${isFiltered ? " is-active" : ""}`}
                                  aria-label={T.filterOf(col.label)} aria-pressed={isFiltered} aria-haspopup="dialog"
                                  onClick={(e) => openPop("filter", col.field, e.currentTarget)}>
                            <Funnel aria-hidden="true" />
                          </button>
                          <button type="button" className="sc-table-filter-btn sc-table-menu-btn" aria-label={T.columnMenu(col.label)}
                                  aria-haspopup="menu" onClick={(e) => openPop("column", col.field, e.currentTarget)}>
                            <Ellipsis aria-hidden="true" />
                          </button>
                        </span>
                      </div>
                      {cmp && (
                        <div className="sc-cmp-head" role="group" aria-label={col.label}>
                          {COMPARE_PARTS.map((k) => {
                            const f = cmp[k].field;
                            const at = s.sort.findIndex((x) => x.field === f);
                            const pdir = at >= 0 ? s.sort[at].dir : null;
                            return (
                              <button key={k} type="button" className="sc-cmp-head-part" title={cmp[k].label} aria-label={cmp[k].label}
                                      aria-sort={pdir === "asc" ? "ascending" : pdir === "desc" ? "descending" : undefined}
                                      onClick={(e) => update((st) => {
                                        const cur = st.sort.find((x) => x.field === f);
                                        const next = cur ? (cur.dir === "asc" ? { field: f, dir: "desc" as const } : null) : { field: f, dir: "asc" as const };
                                        const rest = e.shiftKey ? st.sort.filter((x) => x.field !== f) : [];
                                        return { ...st, sort: next ? [...rest, next] : rest };
                                      })}>
                                {partName(k, compareNames)}
                                {pdir === "asc" && <ArrowUp aria-hidden="true" />}
                                {pdir === "desc" && <ArrowDown aria-hidden="true" />}
                              </button>
                            );
                          })}
                        </div>
                      )}
                      {!fit && (
                        <ResizeHandle label={col.label} width={width(col.field)} remPx={fontSize}
                                      onWidth={(rem) => update((st) => ({ ...st, widths: { ...st.widths, [col.field]: rem } }))} />
                      )}
                    </th>
                  );
                })}
                {rowMenu && <th scope="col" className="sc-table-rowmenu" aria-label={T.rowActions} />}
              </tr>
            ))}
          </thead>
          <tbody>
            {status === "loading" && (
              <tr className="sc-table-state"><td colSpan={visible.length + extraCols}>{T.loading}</td></tr>
            )}
            {treeTooMany && (
              <tr className="sc-table-state"><td colSpan={visible.length + extraCols}>{T.treeTooMany}</td></tr>
            )}
            {status === "ready" && filtered === 0 && (
              <tr className="sc-table-state">
                <td colSpan={visible.length + extraCols}>
                  {T.empty}
                  {s.filters.length > 0 && (
                    <> · <Button size="sm" variant="ghost" onClick={() => update((st) => ({ ...st, filters: [] }))}>{T.clearFilters}</Button></>
                  )}
                </td>
              </tr>
            )}
            {status !== "loading" && paddingTop > 0 && <tr aria-hidden="true" className="sc-table-spacer" style={{ height: paddingTop }} />}
            {status !== "loading" && items.map((it) => {
              if (treeItems) return renderRow(it.key, it.index, treeItems[it.index]?.row, treeRows?.[it.index]);
              if (!grouped) return renderRow(it.key, it.index, ordered ? ordered[it.index] : flat.row(it.index));
              const d = display?.[it.index];
              if (!d) return null;
              return d.kind === "group" ? renderGroup(it.key, it.index, d) : renderRow(it.key, it.index, g.row(d.leaf, d.index));
            })}
            {status !== "loading" && paddingBottom > 0 && <tr aria-hidden="true" className="sc-table-spacer" style={{ height: paddingBottom }} />}
          </tbody>
          {showTotals && totalsNode && (
            <tfoot>
              <tr className="sc-table-total" aria-rowindex={count + 2} aria-label={T.totalsName}>
                {selRem > 0 && <td className="sc-table-check is-pinned" style={{ left: 0 }} />}
                <td colSpan={labelSpan} className={labelSpan === pinnedCount ? "is-pinned is-pinned-last" : pinnedCell(0).className || undefined}
                    style={pinnedCell(0).style}>
                  <span className="sc-ttotal-head sc-num">{T.totalsLabel(formatNumber(totalsNode.count))}</span>
                </td>
                {visible.slice(labelSpan).map((c, j) => (
                  <td key={c.field} className={colClass(c, j + labelSpan)} style={pinnedCell(j + labelSpan).style}>{aggCell(c, totalsNode)}</td>
                ))}
                {rowMenu && <td className="sc-table-rowmenu" />}
              </tr>
            </tfoot>
          )}
        </table>
      </div>

      {compareDialog && compareInfo && (
        <CompareDialog info={compareInfo} value={s.compare} scenarioId={scenario?.id} options={scenarioOptions}
                       fields={visible.filter((c) => (parts.size ? parts.has(c.field) : isCompareField(c)))}
                       onClose={() => setCompareDialog(false)}
                       onApply={(next) => { setCompareDialog(false); update((st) => ({ ...st, compare: next })); }} />
      )}
      {calcOpen && calcTarget && (
        <FormulaDialog target={calcTarget} onClose={() => setCalcOpen(false)} onSaved={(f) => void onCalcSaved(f)} />
      )}
      {editing && (
        <RuleDialog rule={editing.rule} isNew={editing.isNew} columns={columns}
                    conditionFields={{ relations, loadRelated, onRelated: (c) => addRelated([c]) }}
                    onClose={() => closeRule(editing.from)}
                    onSave={(rule) => {
                      update((st) => ({ ...st, rules: editing.isNew ? [...st.rules, rule]
                        : st.rules.map((x) => (x.id === rule.id ? rule : x)) }));
                      closeRule(editing.from);
                    }} />
      )}

      {exporting && exportInfo && (
        <ExportDialog info={exportInfo} filtered={filtered} total={fixed.length ? filtered : total} visibleColumns={visible.length}
                      allColumns={baseColumns!.length + visible.filter((c) => c.related).length} hasFilters={s.filters.length > 0} chart={Boolean(chartOpen && chartImage.current)}
                      onClose={() => setExporting(false)} onExport={runExport} />
      )}

      {pop && popColumn && (
        <div className={pop.kind === "filter" ? "sc-table-pop sc-floating" : "sc-table-pop sc-table-pop--menu sc-floating"} ref={popRef}
             role={pop.kind === "filter" ? "dialog" : undefined}
             aria-label={pop.kind === "filter" ? T.filterOf(popColumn.label) : undefined}>
          {pop.kind === "filter" ? (
            <FilterMenu list={list} column={popColumn} filter={filterOf(popColumn.field)} others={others}
                        onApply={(f) => setFilter(popColumn.field, f)} />
          ) : (
            <ColumnMenu column={popColumn} columns={columns} state={s} ruleLimit={s.rules.length >= MAX_RULES} noGroup={treeOn ? T.notInTree : undefined}
                        good={parts.has(popColumn.field) ? {
                          value: compareSpec?.good?.[popColumn.field] ?? null,
                          onChange: (v) => {
                            update((st) => {
                              if (!st.compare) return st;
                              const good = { ...st.compare.good };
                              if (v) good[popColumn.field] = v;
                              else delete good[popColumn.field];
                              return { ...st, compare: { ...st.compare, good } };
                            });
                            setPop(null);
                          },
                        } : undefined}
                        onAction={(a) => columnAction(popColumn.field, a)}
                        onAggregate={(spec) => { update((st) => withAggregate(st, popColumn, spec)); setPop(null); }} />
          )}
        </div>
      )}
    </div>
  );
}
