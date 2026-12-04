// Ayar paneli kabuğu (K-216 madde 11 b, docs/12 "Ayar paneli"): grafik, pivot ve Gantt ayar panelleri ortak. Açılış genişliği 400 px; sol kenardaki
// tutamaçtan sürüklenerek 300–720 px arasında genişletilip daraltılır (tutamaçtayken ← genişletir, → daraltır). Genişlik kullanıcı başına tarayıcıda
// hatırlanır ve bütün ayar panellerinde ortaktır. Ölçüler rem cinsindendir (yazı boyutuyla ölçeklenir, U-23); px karşılıkları varsayılan 13 px'tedir.
import { type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode, useRef, useState } from "react";

import { tr } from "../i18n/tr";
import { PANEL_MAX_REM, PANEL_MIN_REM, userPrefs } from "../prefs";
import { useShell } from "../shell/ShellContext";

const STEP_REM = 1.5385;   // klavyede bir adım: 20 px
const clamp = (w: number) => Math.min(PANEL_MAX_REM, Math.max(PANEL_MIN_REM, Math.round(w * 10000) / 10000));
const px = (rem: number) => Math.round(rem * 13);

export function SettingsAside({ label, className, children, minRem }: {
  label: string; className?: string; children: ReactNode;
  /** Panelin en dar açılışı (rem; ör. Sekme yönetimi: koşul satırı tek satıra sığsın). Kullanıcının ortak genişliği daha darsa bu kullanılır, saklanmaz. */
  minRem?: number;
}) {
  const { userId } = useShell();
  const [width, setWidth] = useState(() => Math.max(userPrefs(userId).panelWidth(), minRem ?? 0));
  const current = useRef(width);
  current.current = width;
  const drag = useRef<{ x: number; w: number; rootPx: number } | null>(null);
  const [active, setActive] = useState(false);
  const save = (w: number) => userPrefs(userId).setPanelWidth(w);

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const rootPx = parseFloat(getComputedStyle(document.documentElement).fontSize) || 13;
    drag.current = { x: e.clientX, w: current.current, rootPx };
    e.currentTarget.setPointerCapture?.(e.pointerId);
    setActive(true);
  };
  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (d) setWidth(clamp(d.w + (d.x - e.clientX) / d.rootPx));   // tutamaç sol kenarda: sola çekmek genişletir
  };
  const onPointerUp = () => {
    if (!drag.current) return;
    drag.current = null;
    setActive(false);
    save(current.current);
  };
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const step = e.key === "ArrowLeft" ? STEP_REM : e.key === "ArrowRight" ? -STEP_REM : 0;
    if (!step) return;
    e.preventDefault();
    const next = clamp(current.current + step);
    setWidth(next);
    save(next);
  };

  return (
    <aside className={`sc-chart-panel${className ? ` ${className}` : ""}`} aria-label={label} style={{ "--panel-w": `${width}rem` } as CSSProperties}>
      <div className={`sc-panel-resize${active ? " is-active" : ""}`} role="separator" aria-orientation="vertical" tabIndex={0}
           aria-label={tr.ui.resizePanel} aria-valuemin={px(PANEL_MIN_REM)} aria-valuemax={px(PANEL_MAX_REM)} aria-valuenow={px(width)}
           onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerUp} onKeyDown={onKeyDown} />
      <div className="sc-chart-panel-body">{children}</div>
    </aside>
  );
}
