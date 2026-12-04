// Kolon menüsü (U-10, K-90, K-95; docs/12 "Görünüm"): taşı, sabitle, grupla, ara toplam (sayı alanlarında),
// koşullu biçim ekle ve biçimi yönet (bütün kurallar; kuralların tek girişi), gizle, genişliği sıfırla. Klavyeyle de erişilir (↑ / ↓ öğeler arasında).
import { ChevronDown, ChevronRight } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { tr } from "../i18n/tr";
import { SelectField } from "../ui";
import { useFloating } from "../ui/popover";
import type { AggFn, AggSpec, GoodDirection, ListColumn } from "./types";
import { aggregateOf, MAX_GROUP_FIELDS, type TableState } from "./viewState";

const T = tr.table;

export type ColumnAction = "left" | "right" | "pin" | "unpin" | "group" | "hide" | "resetWidth" | "ruleAdd" | "ruleManage";

export const isGroupable = (c: ListColumn) => c.filter !== "number";
const isNumber = (c: ListColumn) => c.type === "number" || c.type === "integer";
const FNS: AggFn[] = ["sum", "avg", "avg_nonzero", "wavg", "min", "max", "count", "none"];

export function ColumnMenu({ column, columns, state, ruleLimit, onAction, onAggregate, noGroup, good }: {
  column: ListColumn;
  columns: ListColumn[];
  state: TableState;
  /** Kural sınırına ulaşıldı (K-95): "Koşullu biçim ekle" kapalı. */
  ruleLimit: boolean;
  onAction(action: ColumnAction): void;
  onAggregate(spec: AggSpec): void;
  /** Gruplama kullanılmıyor (ağaç kipi, K-214): "Bu alana göre grupla" kapalı, nedeni ipucunda. */
  noGroup?: string;
  /** Karşılaştırma kipinde sayısal alanın iyi yönü (K-225): "İyi yön ▸ Artış · Azalış · Yok". */
  good?: { value: GoodDirection | null; onChange(next: GoodDirection | null): void };
}) {
  const i = state.order.indexOf(column.field);
  const pinned = i < state.pinned;
  const current = aggregateOf(column, state);
  const [aggOpen, setAggOpen] = useState(false);
  const [weighted, setWeighted] = useState(current.fn === "wavg");
  const weights = columns.filter((c) => isNumber(c) && c.field !== column.field);
  const items: { action: ColumnAction; label: string; disabled?: boolean; reason?: string }[] = [
    { action: "left", label: T.moveLeft, disabled: i <= 0 },
    { action: "right", label: T.moveRight, disabled: i >= state.order.length - 1 },
    pinned ? { action: "unpin", label: T.unpin } : { action: "pin", label: T.pinHere },
    { action: "group", label: T.groupByThis,
      disabled: Boolean(noGroup) || !isGroupable(column) || state.groupBy.includes(column.field) || state.groupBy.length >= MAX_GROUP_FIELDS, reason: noGroup },
    { action: "ruleAdd", label: T.ruleMenuAdd, disabled: ruleLimit },
    { action: "ruleManage", label: T.ruleMenuManage },
    { action: "hide", label: T.hide, disabled: state.order.length <= 1 },
    { action: "resetWidth", label: T.resetWidth, disabled: state.widths[column.field] === undefined },
  ];
  const ref = useRef<HTMLDivElement>(null);
  const subTriggerRef = useRef<HTMLButtonElement>(null);
  const subRef = useRef<HTMLDivElement>(null);
  useFloating(subRef, subTriggerRef, aggOpen, "side");
  const [goodOpen, setGoodOpen] = useState(false);
  const goodTriggerRef = useRef<HTMLButtonElement>(null);
  const goodRef = useRef<HTMLDivElement>(null);
  useFloating(goodRef, goodTriggerRef, goodOpen, "side");
  const C = tr.compare;
  const goodLabel = (v: GoodDirection | null) => (v === "up" ? C.goodUp : v === "down" ? C.goodDown : C.goodNone);
  useEffect(() => ref.current?.querySelector<HTMLButtonElement>("button:not([disabled])")?.focus(), []);

  const item = (it: (typeof items)[number]) => (
    <button key={it.action} type="button" role="menuitem" className="sc-popmenu-item" disabled={it.disabled} title={it.reason}
            onClick={() => onAction(it.action)}>
      {it.label}
    </button>
  );
  return (
    <div className="sc-popmenu" role="menu" ref={ref} aria-label={T.columnMenu(column.label)}
         onKeyDown={(e) => {
           if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
           e.preventDefault();
           const buttons = [...e.currentTarget.querySelectorAll<HTMLButtonElement>("button:not([disabled])")];
           const at = buttons.indexOf(document.activeElement as HTMLButtonElement);
           buttons[(at + (e.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length]?.focus();
         }}>
      {items.slice(0, 4).map(item)}
      {isNumber(column) && (
        <>
          <button type="button" role="menuitem" className="sc-popmenu-item sc-popmenu-sub" aria-haspopup="menu" ref={subTriggerRef}
                  aria-expanded={aggOpen} onClick={() => setAggOpen((o) => !o)}>
            <span>{T.aggregate}</span>
            <span className="sc-muted">{T.aggFns[current.fn]}</span>
            {aggOpen ? <ChevronDown aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
          </button>
          {aggOpen && (
            <div ref={subRef} className="sc-popmenu sc-popmenu-subpanel sc-floating" role="group" aria-label={T.aggregate}>
              {FNS.map((fn) => (
                <button key={fn} type="button" role="menuitemradio" className="sc-popmenu-item"
                        aria-checked={fn === "wavg" ? weighted : !weighted && current.fn === fn}
                        disabled={fn === "wavg" && weights.length === 0}
                        onClick={() => (fn === "wavg" ? setWeighted(true) : onAggregate({ fn }))}>
                  {T.aggFns[fn]}{fn === "wavg" ? "…" : ""}
                </button>
              ))}
              {weighted && (
                <div className="sc-popmenu-field">
                  <SelectField label={T.weightField} value={current.fn === "wavg" ? current.weight ?? "" : ""}
                               onChange={(weight) => weight && onAggregate({ fn: "wavg", weight })}
                               options={[{ value: "", label: T.weightPlaceholder },
                                         ...weights.map((c) => ({ value: c.field, label: c.label }))]} />
                </div>
              )}
            </div>
          )}
        </>
      )}
      {good && (
        <>
          <button type="button" role="menuitem" className="sc-popmenu-item sc-popmenu-sub" aria-haspopup="menu" ref={goodTriggerRef}
                  aria-expanded={goodOpen} onClick={() => setGoodOpen((o) => !o)}>
            <span>{C.good}</span>
            <span className="sc-muted">{goodLabel(good.value)}</span>
            {goodOpen ? <ChevronDown aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
          </button>
          {goodOpen && (
            <div ref={goodRef} className="sc-popmenu sc-popmenu-subpanel sc-floating" role="group" aria-label={C.good}>
              {(["up", "down", null] as const).map((v) => (
                <button key={v ?? "none"} type="button" role="menuitemradio" className="sc-popmenu-item" aria-checked={good.value === v}
                        onClick={() => good.onChange(v)}>
                  {goodLabel(v)}
                </button>
              ))}
            </div>
          )}
        </>
      )}
      {items.slice(4).map(item)}
    </div>
  );
}
