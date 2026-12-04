// Tarayıcıda hatırlanan tercihler (docs/12): açık gruplar, daraltılmış menü. Kullanıcıya göre ayrı tutulur.
// Yazı boyutu kullanıcı kaydındadır (U-23, 2.3); tarayıcıdaki eski değer bir kez sunucuya taşınır.
// Tarayıcı depolaması kapalıysa (gizli pencere vb.) varsayılanlarla çalışır.

const PREFIX = "smartchain";

function read<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(`${PREFIX}.${key}`);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

/** Ana–detay düzeninde ayracın oranı, ekran başına (K-161). */
export const loadPaneRatio = (id: string): number | null => read<number | null>(`pane.${id}`, null);
export const savePaneRatio = (id: string, ratio: number): void => write(`pane.${id}`, ratio);

function remove(key: string): void {
  try {
    window.localStorage.removeItem(`${PREFIX}.${key}`);
  } catch {
    // depolama yoksa silinecek de yok
  }
}

function write(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(`${PREFIX}.${key}`, JSON.stringify(value));
  } catch {
    // depolama yoksa tercih yalnız bu oturumda geçerli
  }
}

/** Ayar panelinin genişliği (K-216 madde 11 b): rem; varsayılan 400 px, 300–720 px (13 px'te). Bütün ayar panellerinde ortak, kullanıcı başına. */
export const PANEL_DEFAULT_REM = 30.7692;
export const PANEL_MIN_REM = 23.0769;
export const PANEL_MAX_REM = 55.3846;

export const FONT_SIZES = [12, 13, 14, 16] as const;
export type FontSize = (typeof FONT_SIZES)[number];
export const DEFAULT_FONT_SIZE: FontSize = 13;

/** Geçerli boyut ya da null (sunucudan gelen değer de buradan geçer). */
export function validFontSize(value: unknown): FontSize | null {
  return (FONT_SIZES as readonly unknown[]).includes(value) ? (value as FontSize) : null;
}

/** Ortak filtre alanında seçilen değerler (değerlerden biri; `empty`: boş da). */
export interface SharedValue { values: (string | number | boolean)[]; empty?: boolean }

export interface DataScreenPrefs {
  tab: string | null;
  tables: Record<string, string>;
  cards?: Record<string, { id: string; tab: string }>;
}

export function userPrefs(userId: number) {
  const key = (name: string) => `u${userId}.${name}`;
  return {
    openGroups: (): string[] => read<string[]>(key("openGroups"), ["planlama", "takip", "veri", "parametre", "yonetim"]),
    setOpenGroups: (groups: string[]) => write(key("openGroups"), groups),
    collapsed: (): boolean => read<boolean>(key("collapsed"), false),
    setCollapsed: (value: boolean) => write(key("collapsed"), value),
    /** 2.3'ten önce tarayıcıda kalmış yazı boyutu (yalnız taşıma için). */
    legacyFontSize: (): FontSize | null => validFontSize(read<number | null>(key("fontSize"), null)),
    clearLegacyFontSize: () => remove(key("fontSize")),
    /** Bildirimi çıkmış zamanlanmış iş çalıştırmaları (K-163): aynı durma her açılışta yeniden bildirilmez. */
    notifiedFlowRuns: (): number[] => read<number[]>(key("flowRuns"), []),
    setNotifiedFlowRuns: (ids: number[]) => write(key("flowRuns"), ids.slice(-50)),
    /** Veri ekranının (Ana veri, İşlem verisi) son sekmesi ve her sekmenin son tablosu (K-168, K-169). */
    /** Veri ekranının son sekmesi, sekme başına son tablo ve tablo başına açık detay kartı (K-168, K-171). */
    /** Çoklu seçim kolonu (K-171): ⚙ Tablo ayarları menüsünden, tablo başına. */
    multiSelect: (list: string): boolean => read<boolean>(key(`multiSelect.${list}`), false),
    setMultiSelect: (list: string, on: boolean) => write(key(`multiSelect.${list}`), on),
    dataScreen: (id: string): DataScreenPrefs => read<DataScreenPrefs>(key(id), { tab: null, tables: {} }),
    setDataScreen: (id: string, value: DataScreenPrefs) => write(key(id), value),
    /** Ayar panelinin genişliği (grafik, pivot, Gantt; K-216 madde 11 b). */
    panelWidth: (): number => {
      const w = read<unknown>(key("panelWidth"), null);
      return typeof w === "number" && w >= PANEL_MIN_REM && w <= PANEL_MAX_REM ? w : PANEL_DEFAULT_REM;
    },
    setPanelWidth: (rem: number) => write(key("panelWidth"), rem),
    /** Panonun ortak filtresinde son seçim (K-224, Ö-4): pano başına; alan anahtarı (`tablo|alan`) → değerler. Pano tanımını değiştirmez. */
    dashboardFilters: (tabId: number): Record<string, SharedValue> => {
      const v = read<unknown>(key(`dashboard.${tabId}`), {});
      return v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, SharedValue>) : {};
    },
    setDashboardFilters: (tabId: number, value: Record<string, SharedValue>) => write(key(`dashboard.${tabId}`), value),
  };
}

/** U-23: seviye bütün arayüzü ölçekler (ölçüler rem cinsinden). */
export function applyFontSize(size: FontSize): void {
  document.documentElement.style.fontSize = `${size}px`;
}
