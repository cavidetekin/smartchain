// İpucu (K-132, docs/12): açıklama taşıyan ipucu tarayıcınınki yerine bu bileşenle; çok satır alır, odakta da görünür.
// Pencereye asılır: tablo hücresinin ve pencerenin kırpmasından etkilenmez. Sağ tıkta kapanır (açılan hücre menüsünü örtmesin, K-172).
import { type FocusEvent, type MouseEvent, type ReactNode, useId, useState } from "react";
import { createPortal } from "react-dom";

const GAP = 6;

export function Tooltip({ content, focusable = false, children }: {
  content: ReactNode;
  /** İçinde odaklanacak öğe yoksa (ikon, çip) klavyeyle de açılsın. */
  focusable?: boolean;
  children: ReactNode;
}) {
  const [at, setAt] = useState<{ x: number; y: number } | null>(null);
  const id = useId();
  if (!content) return <>{children}</>;
  const show = (e: MouseEvent<HTMLElement> | FocusEvent<HTMLElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    setAt({ x: box.left + box.width / 2, y: box.bottom + GAP });
  };
  const hide = () => setAt(null);
  return (
    <span className="sc-tip-anchor" tabIndex={focusable ? 0 : undefined} aria-describedby={at ? id : undefined}
          onMouseEnter={show} onMouseLeave={hide} onFocus={show} onBlur={hide} onContextMenu={hide}>
      {children}
      {at && createPortal(<div id={id} role="tooltip" className="sc-tooltip" style={{ left: at.x, top: at.y }}>{content}</div>, document.body)}
    </span>
  );
}

/** Ekrana konumlanan ipucu (K-208): imleç ya da öğe konumuna (pencere koordinatı) asılır; içerik serbest (ör. `TipTable`). Tarayıcının kendi
 *  ipucu yerine; pencerenin kenarına taşmaz. */
export function FloatingTip({ x, y, children, label }: { x: number; y: number; children: ReactNode; label?: string }) {
  const left = Math.min(Math.max(x, 8), window.innerWidth - 8);
  const below = y + 220 < window.innerHeight;
  return createPortal(
    <div role="tooltip" aria-label={label} className="sc-tooltip sc-tooltip--table"
         style={{ left, top: below ? y + GAP : undefined, bottom: below ? undefined : window.innerHeight - y + GAP }}>{children}</div>,
    document.body);
}

export interface TipRow { key: string; label: string; value: string; numeric?: boolean }

/** İpucu tablosu (K-208, docs/12): iki sütunlu küçük tablo; başlık satırı yok; solda alan adı (soluk), sağda değer (sayılar sağa yaslı, sayı yazı
 *  tipiyle); satırlar ve sütunlar arasında ince çizgi, dışta ince kenarlık. Öteki ekranlar da kullanabilir. */
export function TipTable({ rows, notes = [] }: { rows: readonly TipRow[]; notes?: readonly string[] }) {
  return (
    <>
      {rows.length > 0 && (
        <table className="sc-tip-table">
          <tbody>
            {rows.map((r) => (
              <tr key={r.key}><th scope="row">{r.label}</th><td className={r.numeric ? "is-num sc-num" : undefined}>{r.value}</td></tr>
            ))}
          </tbody>
        </table>
      )}
      {notes.map((n) => <p key={n} className="sc-tip-note">{n}</p>)}
    </>
  );
}
