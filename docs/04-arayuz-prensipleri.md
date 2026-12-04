# Arayüz prensipleri (MDD adım 23)

Kaynak: Master Design Document (MDD) 26.10.2026. Bu dosya desteden üretilmiştir; değişiklik önce burada yapılır, deste dilim sonlarında buradan güncellenir (K-54).

### 23. Arayüz prensipleri
<sub>tamamlandı</sub>

- **Ne yapılacak:** Tüm ekranlarda geçerli görsel kimlik ve arayüz standartları: renk paleti ve kullanım kuralları, tablo davranışı (alanlar, sıralama, filtre), görünümler, veri giriş ve dışa aktarım, tutarlılık ve teknik ilkeler. 24. adımdaki ekran tasarımları bu prensiplere uyar. Çıktı: U-1…U-24 arayüz prensipleri, renk paleti, örnek ekranlar
- **Bu adımın slaytları**
  - 1/7  Renk paleti ve kullanım kuralları
  - 2/7  Örnek ekran: kaynak doluluk raporu
  - 3/7  Örnek ekran: manuel planlama
  - 4/7  Tablo davranışı: alanlar, sıralama, filtre
  - 5/7  Görünüm ve tablo düzeni
  - 6/7  Veri giriş ve dışa aktarım
  - 7/7  Tutarlılık ve teknik ilkeler
- **Kararlar**
  - K-30  Ürün paleti indigo + kurşun; durum renkleri hardal (risk) ve kiremit (aşırı yük). Yazı tipleri Instrument Sans ve Inter (K-86).
  - K-31  U-1…U-24 arayüz prensipleri tüm ekran ve raporlar için bağlayıcıdır; yeni ekran bu listeye göre gözden geçirilir.
- **Açık konular:** A-14  Manuel girilen miktar, optimizasyon yeniden çalıştığında sabit mi kalır, yoksa başlangıç önerisi mi sayılır? Cevaba göre hücre bazında kilit gerekir.

### Renk paleti ve kullanım kuralları
<sub>23. Arayüz prensipleri · 1/7</sub>

- İndigo — aksiyon, seçim, aktif durum
- **U-1:** Ekran ağırlıkla nötrdür
- Yaklaşık %70 kurşun, %20 indigo, %10 durum rengi. Göz yalnızca istisnaya gider.
- EEF0FB · DCE0F7 · 8F98E3 · 4F5BD5 · 333A94 · 1E2257
- **Düğme renkleri (K-131):** Ana aksiyon (Kaydet, Veri çek, Çekimi başlat) indigo dolgulu. İkincil aksiyon (Bağlantıyı test et, Önizleme, Hata raporunu indir gibi) tonal mor: açık lila zemin (#EDE9FE), koyu mor yazı (#6D28D9). Geri dönüşü olmayan aksiyon (Sil, Çekimi kapat) kiremit çerçeveli. Vazgeç ve tablo araç çubuğu nötr. Yeşil, sarı, kırmızı düğmede kullanılmaz.
- **U-2:** Durum renkleri yalnızca durum içindir
- Kurşun — zemin, metin, çizgi
- Hardal = risk, kiremit = aşırı yük veya gecikme, yeşil = olumlu. Dekor için kullanılmaz.
- **U-3:** Renk tek başına anlam taşımaz

| F4F5F7 | E6E8EC | B4B9C2 | 5A606B | 3F444D |
|---|---|---|---|---|
|  |  |  |  | Durum her zaman değer, etiket veya ikonla birlikte gösterilir (renk körlüğü). |
| Doluluk skalası ve durum renkleri |  |  |  |  |
| %55 | %82 | %94 | %108 | + i |
|  |  |  |  | İndigo aksiyon ve seçimdir U-4 |
|  |  |  |  | Ana buton, seçili satır, aktif menü. Manuel değişiklik indigo çerçeveyle işaretlenir. |
| %40–69 | %70–89 | risk | aşırı yük | olumlu bilgi |
| Yazı tipleri  Instrument Sans (metin) · Inter, eşit genişlikte rakamlar (sayı, tarih, kod; K-86) |  |  |  | Grafik serileri sabit sıradadır |
|  |  |  |  | U-5 |
|  |  |  |  | İndigo, petrol, hardal, kurşun, erik, kahve; altıdan sonra aynı sıranın açık tonları. İlk altı renk beyaz zeminde en az 3:1. Kiremit ve kırmızı durum rengidir: varsayılan sırada yoktur; kullanıcı kendi grafiğinde rengi koşullu biçimlendirmedeki renk seçiciyle serbestçe seçer (K-178). |

### Örnek ekran: kaynak doluluk raporu
<sub>23. Arayüz prensipleri · 2/7</sub>

![Örnek ekran: kaynak doluluk raporu](mockups/m23-0291-ornek-ekran-kaynak-doluluk-raporu.png)

- **Nötr zemin (U-1):** Menü, kartlar ve tablo kurşun tonlarında; indigo seçim ve ana butonda, tonal mor ikincil butonda (K-131).
- **Doluluk skalası (U-2):** Normal yük indigo tonlarında, risk hardal, %100 üstü kiremit.
- **Değer + renk (U-3):** Her hücrede yüzde yazar; renk yalnızca vurgu yapar.
- **Dünden farkı:** Değişim odaklı planlama: önceki plana göre kaç puan değiştiği görünür.

### Örnek ekran: manuel planlama
<sub>23. Arayüz prensipleri · 3/7</sub>

![Örnek ekran: manuel planlama](mockups/m23-0292-ornek-ekran-manuel-planlama.png)

- **Bucket bazlı giriş:** Planlamacı ürün × hafta miktarını yazar; sabit dönemdeki bucket gri ve kilitli.
- **Manuel değişiklik (U-4):** Değişen hücre indigo çerçeveyle işaretlenir, sayaç başlıkta görünür.
- **Kümülatif eksik (U-2):** Talebe göre eksik kalan haftalar kiremit renkte gösterilir.
- **Anlık kaynak etkisi:** Her değişiklikte doluluk yeniden hesaplanır; kaydet yalnızca etkilenen kısmı yeniden planlar.

### Tablo davranışı: alanlar, sıralama, filtre
<sub>23. Arayüz prensipleri · 4/7</sub>

- **U-6 · Alan ekle / çıkar:** Kullanıcı her tabloya o tablonun tanımlı alanlarından istediğini ekler veya çıkarır. Kapalı alanlar bir listeden geri açılır.
- **U-7 · Her alan sıralanabilir:** Tüm alanlar artan / azalan sıralanır. Birden fazla alanla sıralama yapılabilir (örn. önce kaynak grubu, sonra doluluk); sıralama önceliği görünür.
- **U-8 · Her alan filtrelenebilir:** Filtre tipi alanın veri tipine göre gelir; birden fazla alanda aynı anda filtre uygulanır.
- **U-8 filtre tipleri**
- **Metin**
- **Liste değerleri**
- **Sayı**
- **Tarih ve bucket:** içerir / içermez, eşittir, ile başlar; metinle arama çoklu seçim, liste içinde arama aralık (min–maks), eşit, büyük / küçük aralık; göreli seçim (bu hafta, sonraki 4 hafta)

### Görünüm ve tablo düzeni
<sub>23. Arayüz prensipleri · 5/7</sub>

- **U-9 · Kayıtlı görünüm:** Kolon seti, sıralama ve filtre bir isimle kaydedilir. Kişisel veya paylaşılan olabilir; kullanıcı varsayılan görünümünü seçer.
- **U-10 · Kolon düzeni:** Kolonlar sürüklenerek sıralanır, genişliği ayarlanır; ilk kolonlar sabitlenir, yatay kaydırmada kaybolmaz.
- **U-11 · Gruplama ve ara toplam:** Tablo bir veya birden fazla alana göre gruplanır (örn. kaynak grubu, ürün ailesi); grup başına ara toplam alınır.
- **U-12 · Aktif filtre görünür:** Uygulanan filtreler tablonun üstünde etiket olarak durur, tek tıkla temizlenir. Kayıt sayısı "120 / 840" gibi gösterilir.
- **U-13 · Boş değer seçeneği:** Her filtrede "boş" seçilebilir; eksik veri ayrıca bulunabilir.
- **U-22 · Ana tablo ekrana sığar:** Ekranın ana tablosu görünür alanı doldurur ve görünürlüğü en yüksek öğedir. Kenar menü daraltılıp açılabilir; daraltılınca alan tabloya geçer. **İstisna (K-224):** Pano sekmesi bütün olarak aşağı kayar; tablo ve pivot parçaları kendi içinde kayar. Tablo sekmeleri ekrana sığmaya devam eder.
- **U-23 · Yazı boyutu kullanıcıya göre ayarlanır:** Varsayılan yazı boyutu sıkıdır; ekrana en çok bilgi sığar (U-22). Kullanıcı kendi ayarından dört seviyeden birini seçer: Küçük 12 px · Standart 13 px (varsayılan) · Rahat 14 px · Büyük 16 px. Seviye yalnız yazıyı değil bütün arayüzü ölçekler: satır yüksekliği, boşluk, ikon ve menü birlikte değişir, düzen bozulmaz. Ayar kullanıcıya özeldir, kaydedilir ve her girişte hatırlanır. Excel çıktısını ve rapor baskısını etkilemez.
- **U-24 · Koşullu biçimlendirme:** Kullanıcı her tabloda kolon bazında kural tanımlar: koşul ve biçim. Koşul, alanın tipine göre gelir: sayı ve tarihte büyük, küçük, arası, eşittir, boş (tarihte göreli seçimler de); metin ve liste alanlarında eşittir, içerir, ile başlar, listedekilerden biri, boş. Biçim: hücre zemin rengi, yazı rengi, kalın yazı ve hücreye ikon (sabit ikon setinden); bunlar ayrı ayrı ya da birlikte seçilir. Zemin seçiliyken boyama "Hücre" (hücrenin tamamı) ya da "Rozet" (yalnız değer, yuvarlak köşeli etiket; ikon rozetin dışında) olabilir (K-211). Her tipte "Her zaman" koşulu da vardır: koşulsuz kolon biçimi, kolonun bütün hücrelerine (boşlar dahil) uygulanır; listede "Kolon biçimi" olarak görünür, sırası ve önceliği diğer kurallarla aynıdır. Renk, Excel'deki gibi bir paletten serbestçe seçilir; paletin başında ürün renkleri (indigo, hardal, kiremit, yeşil, petrol, kurşun tonları) öneri olarak durur. Yazı rengi seçilmemişse zemine göre okunur yazı rengi (koyu ya da beyaz, en az 4,5:1) kendiliğinden kullanılır; kullanıcının seçtiği yazı rengine dokunulmaz. İkonun rengi ayrıca seçilebilir; seçilmezse ikonun anlamına uygun varsayılan renk kullanılır. İkon değerin ters tarafında durur: sağa yaslı sayıda hücrenin başında, sola yaslı metin ve tarihte sonunda; değerlerin hizası ikonlu ve ikonsuz satırlarda aynı kalır. Hücredeki değer her zaman yazar; biçim değeri gizlemez (U-3). Bir kolona birden fazla kural sırayla uygulanır; aynı biçim özelliğinde üstteki kural geçerlidir. Kurallar görünümle kaydedilir (U-9) ve Excel'e aktarımda taşınır (U-14). Durum renklerinin anlamı (U-2) sistemin kendi gösterimleri için geçerlidir; kullanıcı kuralları kullanıcının sorumluluğundadır.

### Veri giriş ve dışa aktarım
<sub>23. Arayüz prensipleri · 6/7</sub>

- **U-14 · Excel'e aktarım:** Ekranda ne görünüyorsa o aktarılır: aynı kolonlar, filtre ve sıralama.
- **U-15 · Excel'den yapıştırma:** Düzenlenebilir tablolarda Excel'den blok kopyala-yapıştır ve toplu düzenleme yapılır.
- **U-16 · Değişiklik izi:** Manuel değiştirilen hücre her ekranda aynı şekilde işaretlenir; kimin ne zaman değiştirdiği görülür.

### Tutarlılık ve teknik ilkeler
<sub>23. Arayüz prensipleri · 7/7</sub>

- **U-17 · Global bağlam:** Senaryo, plan versiyonu ve bucket seçimi her ekranın başlığında aynı yerde durur ve ekranlar arasında taşınır.
- **U-18 · Detaya iniş:** Hücreye tıklayınca ilgili kayıtlara filtresiyle gidilir (örn. aşırı yüklü hafta → o haftanın üretim siparişleri). Detay her bileşende (tablo, pivot, Gantt) aynı yolla açılır: tek tık seçer, sağ tık › "Detayı göster" alttaki detay panelini açar (K-213).
- **Genel kurallar (K-213):** ekranlarda bilgi şeridi kullanılmaz; bir girdi değeri değişince ona bağlı bütün alanlar yeniden hesaplanır (ekran eski değeri göstermez).
- **U-19 · Format standardı:** Sayılar 1.234,5; tarihler gg.aa.yyyy; haftalar H44. Birimler kolon başlığında yazılır.
- **U-20 · Fontlar ürünle paketlenir:** Kurulum internetsiz olduğu için yazı tipleri ve tüm arayüz varlıkları dışarıdan yüklenmez. Metin Instrument Sans; sayı, tarih ve kod Inter, rakamlar eşit genişlikte (K-86).
- **U-21 · Sunucu tarafı işlem:** Filtre, sıralama ve gruplama sunucuda yapılır; binlerce satırda ekran yavaşlamaz.
