// Menünün ve ekranların tek tanımı (docs/12, K-82). Yeni ekran önce buraya eklenir.
// step: ekranın geleceği geliştirme adımı (GELISTIRME_ADIMLARI.md); description: docs/05'teki tek satır.
import type { LucideIcon } from "lucide-react";
import {
  Activity, Boxes, CalendarClock, CalendarRange, ClipboardList, Database, Factory, FileChartColumn, Gauge,
  GitCompareArrows, HeartPulse, House, KeyRound, Lightbulb, ListChecks, ListOrdered, Moon, Network, Package, PackageCheck, Plug, ScrollText, Send,
  Settings, ShieldCheck, SlidersHorizontal, SlidersVertical, Table2, TriangleAlert, Upload, Users, WandSparkles, Ruler,
} from "lucide-react";

export type GroupId = "planlama" | "takip" | "veri" | "parametre" | "yonetim";

export interface Screen {
  no: string;
  name: string;
  path: string;
  group: GroupId | null;
  /** Bir ekranın altında listelenir (menüde en çok iki seviye, K-82). */
  parent?: string;
  step: string;
  description: string;
  icon: LucideIcon;
  /** Senaryoya bağlı ekran (K-177): seçili senaryonun verisini gösterir; senaryo değişince baştan yüklenir. */
  scenarioBound?: boolean;
  /** Çalışma açık değilken gri ve kapalı (K-43, K-82). */
  requiresWorkspace?: boolean;
  /** Ekranı görme yetkisinin bağlı olduğu fonksiyon (K-100): okuma yetkisi yoksa menüde görünmez. */
  fn: number;
  /** Ekranı bu fonksiyonun okuma yetkisi de açar (ör. Sistem ayarları: 96 ya da 92; K-164). */
  orFn?: number;
}

export interface Group {
  id: GroupId;
  icon: LucideIcon;
}

// Menü sırası: Ana sayfa · Planlama · Takip · Veri · Parametre · Yönetim (K-82).
export const GROUPS: Group[] = [
  { id: "planlama", icon: CalendarRange },
  { id: "takip", icon: Activity },
  { id: "veri", icon: Database },
  { id: "parametre", icon: SlidersHorizontal },
  { id: "yonetim", icon: Settings },
];

// K-207: çalışma katmanı kalktı; ekranlar kilitsizdir, seçili senaryonun planını gösterir ve doğrudan Planlama'nın altındadır.
// Plan okuma ekranları 43 okumayla (K-216; End user da görür, docs/06 istisnası); müdahale ve yayın ekranları kendi fonksiyonuyla (End user görmez).
const W = { group: "planlama" as const, fn: 43 };

export const SCREENS: Screen[] = [
  { no: "01", fn: 82, name: "Ana sayfa", path: "/ana-sayfa", group: null, step: "9.1", icon: House,
    description: "Gece akışının özeti, kritik uyarılar, dünden bugüne veride ve planda ne değişti." },

  // 08 Senaryo karşılaştırma ayrı ekran değildir: Raporlar altında rapor olur (K-204, geliştirme 9.7)
  // 09 Çalışma menüde yok (K-207): Çalışma katmanı kalktı; planlama ekranları doğrudan Planlama'nın altında
  { ...W, no: "10", name: "Kaynak doluluk", path: "/planlama/kaynak-doluluk", step: "8.2", icon: Gauge,
    description: "Kaynak grubu × dönem doluluğu: ısı haritası, kapasite doluluk, özet; detaya iniş." },
  { ...W, fn: 50, no: "11", name: "Ürün bazlı planlama", path: "/planlama/urun-bazli", step: "8.7", icon: Package,
    description: "Ürün × dönem: talep, üretim, stok projeksiyonu, kümülatif eksik." },
  { ...W, fn: 52, no: "12", name: "Kaynak bazlı planlama", path: "/planlama/kaynak-bazli", step: "8.8", icon: Factory,
    description: "Kaynak × dönem: yükü taşıma, alternatif kaynağa ya da fasona aktarma." },
  { ...W, fn: 56, no: "13", name: "Sipariş bazlı planlama", path: "/planlama/siparis-bazli", step: "8.9",
    icon: ClipboardList, description: "Sipariş satırları, planlanan tarih, gecikme ve nedeni; öncelik ve hedef tarih." },
  // 14 Gantt ekran olarak kalktı (K-213 madde 10): Gantt her listenin görünüm kipidir (Kaynak doluluk › Isı haritası)
  { ...W, no: "15", name: "Malzeme planı", path: "/planlama/malzeme-plani", step: "8.3", icon: Boxes,
    description: "Malzeme × dönem: stok haritası, malzeme durumu, özet; pegging ve pegging zinciri." },
  // 33 Talep karşılama (K-216): yeni okuma ekranı; Sipariş bazlı planlama (13) ayrı ekran, 8.9
  { ...W, no: "33", name: "Talep karşılama", path: "/planlama/talep-karsilama", step: "8.4", icon: PackageCheck,
    description: "Siparişlerin ve tahminlerin karşılanması: karşılama haritası, sipariş ve tahmin satırları, müşteri ve proje toplamları." },
  { ...W, no: "16", name: "Öneriler", path: "/planlama/oneriler", step: "8.12", icon: Lightbulb,
    description: "Planlı siparişler ve mevcut arz için öneriler." },
  { ...W, no: "17", name: "Pegging", path: "/planlama/pegging", step: "8.5", icon: Network,
    description: "Talepten aşağı, arzdan yukarı ağaç; eksikliğin nedeni." },
  { ...W, no: "18", name: "Termin ve olaylar", path: "/planlama/termin-olaylar", step: "10.12",
    icon: CalendarClock, description: "Ürün, miktar ve tarihle termin sorgusu; olay senaryolarıyla etki analizi." },
  { ...W, fn: 77, no: "19", name: "Yayın", path: "/planlama/yayin", step: "8.13", icon: Send,
    description: "Onaylı plan yayını; eski veri ve çakışma uyarıları." },

  { no: "20", fn: 83, name: "Uyarılar", path: "/takip/uyarilar", group: "takip", step: "9.2", icon: TriangleAlert,
    description: "Kategoriye ve öneme göre uyarılar; filtre, not, kapatma." },
  { no: "21", fn: 85, name: "Raporlar", path: "/takip/raporlar", group: "takip", step: "9.3", icon: FileChartColumn,
    description: "Onaylı plan ve senaryo raporları; Excel'e aktarım. Raporlar 9.4'te bu başlığın altına gelir." },

  { no: "02", fn: 3, name: "Veri yükleme", path: "/veri/veri-yukleme", group: "veri", step: "3.1", icon: Upload,
    description: "Çekilen veriyi görme, doğrulama sonucu, tam ya da kısmi aktarım, veri aktarım geçmişi." },
  { no: "28", fn: 101, name: "Dünden bugüne", path: "/veri/dunden-bugune", group: "veri", step: "5.5b", icon: GitCompareArrows,
    description: "Ham veride tablo başına dünden bugüne satır sayısı değişimi; yeni gelen, gelmeyen ve güncellenen kayıtlar." },
  { no: "04", fn: 16, name: "Veri kuralları", path: "/veri/veri-kurallari", group: "veri", step: "4.1", icon: WandSparkles,
    description: "Tablo başına sıralı veri kuralları: koşul, sonuç, seçenek; sıra, aç / kapa, kuralları yeniden uygula." },
  { no: "27", fn: 100, name: "Validasyon kuralları", path: "/veri/validasyon-kurallari", group: "veri", step: "3.4", icon: ListChecks,
    description: "Staging'de hangi durumun Hata, Uyarı ya da Bilgi olduğu; hazır ve kullanıcı kuralları, hata eşiği." },
  { no: "03", fn: 10, name: "Ana veri", path: "/veri/ana-veri", group: "veri", step: "6.1", icon: Table2,
    description: "Malzeme, ürün ağacı ve rota, kaynak, tedarikçi ve müşteri, lokasyon ve birim; aktarılan veri, salt okunur." },
  { no: "29", fn: 102, name: "İşlem verisi", path: "/veri/islem-verisi", group: "veri", step: "6.1", icon: ListOrdered,
    description: "Satış siparişi, tahmin, proje, stok, ödünç, üretim siparişi, satın alma siparişi, çalışan izni; aktarılan veri, salt okunur." },
  { no: "05", fn: 20, name: "Veri kalitesi", path: "/veri/veri-kalitesi", group: "veri", step: "6.5", icon: ShieldCheck,
    description: "Ana veri ve işlem verisi uyarıları; düzeltme listesi." },

  { no: "06", fn: 22, name: "Parametreler", path: "/parametre/parametreler", group: "parametre", step: "7.1", scenarioBound: true,
    icon: SlidersVertical, description: "Seçili senaryonun parametreleri: model, hedefler, talep, malzeme, kapasite, zaman, plan kararlılığı." },
  { no: "30", fn: 24, name: "Kapasite yönetimi", path: "/parametre/kapasite-yonetimi", group: "parametre", step: "7.9", scenarioBound: true,
    icon: CalendarRange, description: "Seçili senaryonun kapasitesi: kaynak grubu × dönem özeti; çalışma düzeni, duruş, verimlilik ve ek mesai girişleri." },
  { no: "31", fn: 103, name: "Model kısıtları", path: "/parametre/model-kisitlari", group: "parametre", step: "7.10", scenarioBound: true,
    icon: Ruler, description: "Seçili senaryoda kaynak grubunun model kısıtları: kısıtsız kapasite çarpanı ve hedef doluluk." },
  { no: "32", fn: 25, name: "Öncelik yönetimi", path: "/parametre/oncelik-yonetimi", group: "parametre", step: "7.14", scenarioBound: true,
    icon: ListOrdered, description: "Seçili senaryoda müşteri, proje ve sipariş satırının öncelik grubu (1–5); geçerli öncelik sabit hiyerarşiyle hesaplanır." },
  { no: "07", fn: 27, name: "Senaryolar", path: "/parametre/senaryolar", group: "parametre", step: "7.3",
    icon: Moon, description: "Senaryoların listesi ve yönetimi: yeni senaryo, gece çalışsın ve gece sırası, Baz'ı izler." },

  { no: "22", fn: 88, name: "Kullanıcılar", path: "/yonetim/kullanicilar", group: "yonetim", step: "2.3", icon: Users,
    description: "Kullanıcı açma, kapatma, rol atama, şifre sıfırlama." },
  { no: "23", fn: 91, name: "Entegrasyon", path: "/yonetim/entegrasyon", group: "yonetim", step: "3.3", icon: Plug,
    description: "SQL kaynağı, view'lar, kolon uyumu, bağlantı testi ve önizleme." },
  { no: "24", fn: 94, name: "Sistem sağlığı", path: "/yonetim/sistem-sagligi", group: "yonetim", step: "2.5", icon: HeartPulse,
    description: "Servis durumu, iş kuyruğu, son çalışmalar, hatalar." },
  { no: "26", fn: 98, name: "Denetim izi", path: "/yonetim/denetim-izi", group: "yonetim", step: "2.6", icon: ScrollText,
    description: "Kim, ne zaman, neyi değiştirdi; eski ve yeni değer." },
  { no: "25", fn: 96, orFn: 92, name: "Sistem ayarları", path: "/yonetim/sistem-ayarlari", group: "yonetim", step: "2.4", icon: KeyRound,
    description: "Veri sözlüğü, giriş ve oturum, sistem sağlığı ayarları, zamanlanmış işler, sürüm." },
];

export const HOME = SCREENS[0];
/** Parametreler ekranının adresi (Senaryolar ekranında "Parametreler"). */
export const PARAMETERS_PATH = SCREENS.find((s) => s.no === "06")!.path;

export function screensInGroup(group: GroupId): Screen[] {
  return SCREENS.filter((s) => s.group === group && !s.parent);
}

export function childrenOf(no: string): Screen[] {
  return SCREENS.filter((s) => s.parent === no);
}

export function screenByPath(path: string): Screen | undefined {
  return SCREENS.find((s) => s.path === path);
}
