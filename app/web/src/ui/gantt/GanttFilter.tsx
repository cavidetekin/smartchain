// Gantt filtresi (huni; K-208, docs/12 "Gantt standardı"): dönem aralığı (başlangıç dönemi – bitiş dönemi; yalnız Gantt'a, görünümle saklanır,
// bağlam çubuğundaki Dönem'den bağımsız) ve alan filtresi (satır tablosunun alanları, ilişkili alanlar dahil; ortak açılır alan seçici `ui/FieldSelect`).
// Alan seçilince pencerenin başında
// alanın adı ve listeye dönmek için "‹" yazar, altında tablonun filtre menüsü açılır: işleçler tablodakiyle aynıdır ve filtre tablonunkiyle
// ortaktır (Gantt'ta süzülen satırlar Tablo'da da süzülü).
import { ChevronLeft } from "lucide-react";
import { type Ref, useState } from "react";

import { tr } from "../../i18n/tr";
import { FilterMenu } from "../../table/filters";
import type { ListColumn, ListFilter, RelatedCatalog, RelationHeading } from "../../table/types";
import { FieldSelect } from "../FieldSelect";
import { SelectField } from "../fields";
import { type GanttPeriod, type GanttRange, periodHeader } from "./ganttModel";

const T = tr.gantt.filter;

export function GanttFilter({ ref, list, periods, range, onRange, columns, relations, used, loadRelated, onRelated, filterOf, others, onFilter }: {
  ref?: Ref<HTMLDivElement>;
  /** Satır tablosu (filtre menüsünün değer listesi için). */
  list: string;
  periods: readonly GanttPeriod[];
  range: GanttRange | null;
  onRange(range: GanttRange | null): void;
  /** Satır tablosunun kendi kolonları (ilişkililer başlıkların altında). */
  columns: ListColumn[];
  relations: RelationHeading[];
  /** İlişkili alan sınırına sayılan alanlar. */
  used: string[];
  loadRelated(path: string): Promise<RelatedCatalog>;
  /** Seçilen ilişkili alan tabloda tanınsın. */
  onRelated(column: ListColumn): void;
  filterOf(field: string): ListFilter | undefined;
  /** Öteki alanların filtreleri (değer listesini daraltır), seçilen alanınki hariç. */
  others(field: string): ListFilter[];
  onFilter(field: string, filter: ListFilter | null): void;
}) {
  const [field, setField] = useState<ListColumn | null>(null);
  const from = range?.from ?? null, to = range?.to ?? null;
  const options = [{ value: "", label: T.all }, ...periods.map((p) => ({ value: String(p.no), label: periodHeader(p) }))];
  const set = (next: { from: number | null; to: number | null }) => {
    // başlangıç bitişten sonraysa öteki uç da ona çekilir
    const fixed = next.from !== null && next.to !== null && next.from > next.to ? (next.from !== from ? { ...next, to: next.from } : { ...next, from: next.to }) : next;
    onRange(fixed.from === null && fixed.to === null ? null : fixed);
  };
  if (field) {
    return (
      <div ref={ref} className="sc-table-pop sc-gantt-filter sc-floating" role="dialog" aria-label={T.title}>
        <div className="sc-gantt-filter-field">
          <button type="button" className="sc-tool-btn" aria-label={T.back} title={T.back} onClick={() => setField(null)}><ChevronLeft aria-hidden="true" /></button>
          <h3 className="sc-gantt-filter-head">{field.label}</h3>
        </div>
        <FilterMenu list={list} column={field} filter={filterOf(field.field)} others={others(field.field)}
                    onApply={(f) => { onFilter(field.field, f); setField(null); }} />
      </div>
    );
  }
  return (
    <div ref={ref} className="sc-table-pop sc-gantt-filter sc-floating" role="dialog" aria-label={T.title}>
      <section aria-label={T.period}>
        <h3 className="sc-gantt-filter-head">{T.period}</h3>
        <div className="sc-table-pop-pair">
          <SelectField label={T.from} value={from === null ? "" : String(from)} options={options}
                       onChange={(v) => set({ from: v ? Number(v) : null, to })} />
          <SelectField label={T.to} value={to === null ? "" : String(to)} options={options}
                       onChange={(v) => set({ from, to: v ? Number(v) : null })} />
        </div>
      </section>
      <section aria-label={T.fields}>
        <h3 className="sc-gantt-filter-head">{T.fields}</h3>
        <FieldSelect button label={T.add} columns={columns} relations={relations} used={used} loadRelated={loadRelated}
                     onPick={(c) => { if (c.related) onRelated(c); setField(c); }} />
      </section>
    </div>
  );
}
