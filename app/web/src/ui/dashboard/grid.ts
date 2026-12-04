// Pano ızgarası (K-224, docs/12 "Pano"): 12 kolon, parça en az 2 × 2 (Ö-2). Taşıma ve boyutlandırma kolona ve satıra oturur; bırakınca çakışan
// parçalar aşağı kayar, ardından bütün parçalar boşluk kalmayacak şekilde yukarı toplanır. Saf işlevler (kendi bileşenimiz; bağımlılık yok).

export const COLUMNS = 12;
export const MIN_W = 2;
export const MIN_H = 2;
export const MAX_H = 40;

export interface Rect { x: number; y: number; w: number; h: number }
export interface Item extends Rect { key: string }

export const overlaps = (a: Rect, b: Rect): boolean => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** Taşıma: başlangıç yerine göre kolon ve satır farkı; ızgaranın içinde kalır. */
export function moved(start: Rect, dx: number, dy: number): Rect {
  return { ...start, x: clamp(start.x + dx, 0, COLUMNS - start.w), y: Math.max(0, start.y + dy) };
}

/** Boyutlandırma (sağ alt köşe): en az 2 × 2, sağ kenarı aşmaz. */
export function resized(start: Rect, dw: number, dh: number): Rect {
  return { ...start, w: clamp(start.w + dw, MIN_W, COLUMNS - start.x), h: clamp(start.h + dh, MIN_H, MAX_H) };
}

/** Bütün parçalar yukarı toplanır (y, x sırasıyla; her parça çakışmadan çıkabildiği en üst satıra). */
export function compact(items: readonly Item[]): Item[] {
  const order = [...items].sort((a, b) => a.y - b.y || a.x - b.x);
  const placed: Item[] = [];
  for (const it of order) {
    let y = it.y;
    while (y > 0 && !placed.some((p) => overlaps(p, { ...it, y: y - 1 }))) y -= 1;
    placed.push({ ...it, y });
  }
  return items.map((it) => placed.find((p) => p.key === it.key)!);
}

/** Bırakma: `key` yeni yerinde sabit; çakışan parçalar (y, x sırasıyla) aşağı kayar, sonra hepsi yukarı toplanır. */
export function settle(items: readonly Item[], key: string, next: Rect): Item[] {
  const fixed: Item = { ...next, key };
  const others = items.filter((it) => it.key !== key).sort((a, b) => a.y - b.y || a.x - b.x);
  const placed: Item[] = [fixed];
  for (const it of others) {
    const cur = { ...it };
    while (placed.some((p) => overlaps(p, cur))) cur.y += 1;
    placed.push(cur);
  }
  const done = compact(placed);
  return items.map((it) => done.find((p) => p.key === it.key)!);
}

/** Izgaranın satır sayısı (en alttaki parçanın alt kenarı). */
export const bottom = (items: readonly Rect[]): number => items.reduce((m, r) => Math.max(m, r.y + r.h), 0);

/** Yeni parçanın yeri: en altta, solda; Özet kartlar 12 × 2, öteki türler 6 × 4 (docs/12). */
export function placeNew(items: readonly Rect[], cards: boolean): Rect {
  return { x: 0, y: bottom(items), w: cards ? COLUMNS : 6, h: cards ? 2 : 4 };
}
