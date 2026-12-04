// Alan seçici (K-208 demo 4, docs/12): her yerde aynı açılır panel. Alan kutusuna (seçili alanın adı) ya da "+ Alan ekle" düğmesine tıklayınca altında,
// formun üstüne binen panel açılır (Alanlar panelinin seçici kipi: arama, gruplar, ilişkili alanlar); seçince kapanır, Esc ve dışarı tık kapatır.
// Panel ekranda sabit konumda yüzer (`useFloating`, renk seçici gibi): formu itmez, pencerenin boyu değişmez. Kullananlar: koşullu biçim ve ikon
// penceresi, Gantt ayar paneli (kutu bilgisi, ipucu, Alana göre renk, satır sütunu), Gantt filtresi (huni).
import { Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { FieldPanel } from "../table/FieldPanel";
import type { ListColumn, RelatedCatalog, RelationHeading } from "../table/types";
import { useFloating } from "./popover";

export function FieldSelect({ label, value, columns, relations = [], loadRelated, used = [], allowed, onPick, button, disabled }: {
  /** Alanın adı (kutunun etiketi) ya da düğmenin yazısı. */
  label: string;
  /** Kutu kipinde seçili alanın görünen adı; `button` verilirse kullanılmaz. */
  value?: string;
  /** Kaynağın kendi kolonları (ilişkililer başlıkların altında). */
  columns: ListColumn[];
  relations?: RelationHeading[];
  loadRelated?(path: string): Promise<RelatedCatalog>;
  /** İlişkili alan sınırına sayılan alanlar. */
  used?: string[];
  allowed?(column: ListColumn): boolean;
  onPick(column: ListColumn): void;
  /** Düğme kipi ("+ Alan ekle"): kutu yerine düğme. */
  button?: boolean;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const anchor = useRef<HTMLButtonElement>(null);
  const pop = useRef<HTMLDivElement>(null);
  useFloating(pop, anchor, open);

  useEffect(() => {
    if (!open) return undefined;
    pop.current?.querySelector<HTMLInputElement>("input")?.focus();   // açılınca arama kutusunda
    const down = (e: MouseEvent) => {
      if (!pop.current?.contains(e.target as Node) && !anchor.current?.contains(e.target as Node)) setOpen(false);
    };
    // Esc yalnız seçiciyi kapatır: odak nerede olursa olsun pencereye, panele ya da alt bölmeye ulaşmaz
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.preventDefault();
      e.stopPropagation();
      setOpen(false);
      anchor.current?.focus();
    };
    document.addEventListener("mousedown", down);
    window.addEventListener("keydown", key, true);
    return () => { document.removeEventListener("mousedown", down); window.removeEventListener("keydown", key, true); };
  }, [open]);
  const trigger = button
    ? <button ref={anchor} type="button" className="sc-chart-add" aria-expanded={open} aria-haspopup="dialog" disabled={disabled}
              onClick={() => setOpen((o) => !o)}><Plus aria-hidden="true" />{label}</button>
    : (
      <div className="sc-field">
        <span className="sc-field-label" aria-hidden="true">{label}</span>
        <button ref={anchor} type="button" className="sc-input sc-select sc-field-select" aria-expanded={open} aria-haspopup="dialog"
                aria-label={`${label}: ${value ?? ""}`} disabled={disabled} onClick={() => setOpen((o) => !o)}>{value}</button>
      </div>
    );
  return (
    <>
      {trigger}
      {open && (
        <div ref={pop} className="sc-floating sc-field-select-pop" role="dialog" aria-label={label}>
          <FieldPanel columns={columns} visibility={{}} onToggle={() => undefined} onReset={() => undefined} relations={relations} order={used}
                      loadRelated={loadRelated} label={label} allowed={allowed}
                      pick={(c) => { setOpen(false); onPick(c); }} />
        </div>
      )}
    </>
  );
}
