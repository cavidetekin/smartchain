// Alan özeti (bilgi kartı; K-208, docs/12): sıkı "Alan: değer" düzeni, alanlar alanın genişliğine göre birkaç sütuna dizilir (sütun en az ~15 rem).
// Tablo değildir: sıralama, filtre ve tablo düğmeleri yok. Kayıt kartlarındaki `sc-detail-rows` tek sütunlu ve geniş etiketlidir; bu bileşen
// kısa özetler içindir (ör. Gantt'ta kutu özeti) ve yeniden kullanılır.
import type { ReactNode } from "react";

export interface SummaryItem {
  key: string;
  label: string;
  value: ReactNode;
  /** Sayı, tarih, kod: eşit genişlikte rakamlar (U-20). */
  numeric?: boolean;
}

export function FieldSummary({ label, items, empty }: { label: string; items: readonly SummaryItem[]; empty?: string }) {
  if (!items.length) return <p className="sc-muted sc-summary-empty">{empty}</p>;
  return (
    <dl className="sc-summary" aria-label={label}>
      {items.map((it) => (
        <div key={it.key} className="sc-summary-item">
          <dt>{it.label}:</dt>
          <dd className={it.numeric ? "sc-num" : undefined}>{it.value}</dd>
        </div>
      ))}
    </dl>
  );
}
