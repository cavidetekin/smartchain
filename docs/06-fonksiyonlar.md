# Fonksiyonlar (MDD adım 24 · çalışma prensipleri ve mockuplar)

Kaynak: Master Design Document (MDD) 26.10.2026. Bu dosya desteden üretilmiştir; değişiklik önce burada yapılır, deste dilim sonlarında buradan güncellenir (K-54).

### A · Veri alma
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **01 · Veri çekme:** ERP'deki güncel veriyi entegrasyon tanımlarına göre ham veri tablolarına (Staging) almak ve yüklemeye hazır bir ham veri partisi oluşturmak.
- **02 · Excel şablonu indirme:** Her varlık için veri sözleşmesine birebir uyan, açıklamalı ve örnek satırlı boş Excel şablonu vermek; Excel yolunun hatasız olmasını sağlamak.
- **03 · Excel ile yükleme:** Entegrasyonu olmayan ya da ERP'de tutulmayan varlıkları (kaynak, takvim, vardiya gibi) Excel şablonuyla ham veriye almak; sonrası ERP'den çekilen veriyle aynı yoldan ilerler.
- **04 · Validasyon:** Staging'in güncel hâlini yüklemeden önce yapısal, mantıksal ve tablolar arası kontrollerden geçirmek (referans ve bütünlük 4.4); hatalı satırın versiyona girmesini engellemek, uyarılı veriyi görünür kılmak.
- **05 · Tam aktarım:** Staging'in işlenmiş katmanını (veri kuralları uygulanmış, valide edilmiş) bütün tablolarıyla yeni bir veri versiyonuna aktarmak; ana veri ve işlem verisinin hepsi (K-149). Gece akışının standart yolu.
- **06 · Kısmi aktarım:** Yalnız seçilen işlem verisi gruplarını (Talep, Stok, Üretim, Satın alma, İzin) yeni veri versiyonuna aktarmak; ana veri ve seçilmeyen gruplar önceki versiyonda kalır (K-150). Gün içi tazelemenin yolu.
- **07 · Veri versiyonlama:** Her yüklemenin dondurulmuş, karşılaştırılabilir bir veri kesiti oluşturması; her plan hesabının hangi veriyle yapıldığının bilinmesi ve onaylı planların verisinin hep saklanması.
- **08 · Veri aktarım geçmişi:** Çekim, Excel yüklemesi, validasyon, tam ve kısmi aktarımların kim, ne zaman, hangi varlıklar, hangi sonuçla yapıldığını izlenebilir tutmak; sorun olduğunda geriye bakabilmek.
- **09 · Ham veri temizliği:** Ham veri tablolarındaki eski partileri düzenli silerek disk alanını korumak; geçmiş kaydını ve versiyonlanmış veriyi etkilemeden.

### 01 · Veri çekme
<sub>24. Ekranlar ve fonksiyonlar · F01 · A Veri alma · Çalışma prensibi 1/2</sub>

- Yöntemi SQL olan tablolarda müşterinin view'larını okuyup ham veri tablolarına (Staging) almak ve yüklemeye hazır ham veri partileri oluşturmak (K-130). Çekim veri versiyonu açmaz; yükleme ayrı bir adımdır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (gece, zamanlanmış; 5.6) · elle: Key user ve üstü
  - Nereden: Zamanlanmış iş (5.6) · Veri yükleme ekranı 'Veri çek', satır menüsünde tek tablo · Entegrasyon ekranı 'Bağlantıyı test et' (yalnız okur)
- **01:** İş kuyruğuna 'Veri çekme' işi yazılır (Job, 'Veri çekme' kanalı; elle ve gece çekim aynı kanal). Aynı anda ikinci bir çekim başlatılamaz (409).
- **02:** Tablolar tanımlı sırayla işlenir. Atlananlar nedeniyle yazılır: yöntemi SQL değil, çekim kapalı, view tanımsız. Sonra sinyal (`ERP_LoadLog`), uyum denetimi ve view tanımının görüntüsü.
- **GIRDI**
  - `adm.IntegrationEntity`: yöntem, çekim anahtarı, view
  - `IntegrationDatabase` ayarı (aynı instance, Windows kimliği)
  - `ERP_LoadLog` sinyali
  - Varlık sırası: referans verisi (birim, takvim, kaynak, malzeme) → ağaç ve rota → işlem verisi (stok, sipariş, üretim siparişi)
  - Son okunan sinyal (`ImportBatch.SignalId`)
- **03:** View her zaman tam okunur; satırlar Excel'le aynı kontrol kodundan geçer (K-129), geçerliler ham veri tablolarına (stg.*), sorunlar bulgu listesine yazılır. Tablo başına bir parti: yöntem SQL, kaynak view, sinyal, zaman, satır sayısı. Tekrar eden anahtarda iki satır da düşer.
- **04:** İlerleme iş panelinde anlık görünür. Hata alan tablo işaretlenir, sıradaki tabloyla devam edilir.
- **05:** Geçici hatada (zaman aşımı, bağlantı kopması) aralıklı 3 deneme yapılır; kalıcı hatada varlık 'hata' ile kapanır, önceki ham veri korunur.
- **ÇIKTI**
  - Dolu ham veri tabloları (stg.*) ve ImportBatch kaydı: tablo bazında durum, satır ve hata sayısı
  - İş sonucu (tablo, durum, denemeler, hata metni) · Entegrasyon ekranında 'son okuma'
  - Elle çekimde sonuç penceresi; ana sayfada gece akışı satırı 5.6'da
- **06:** Parti 'Alındı' olur ve staging'in güncel hâline işlenir (K-133); tablonun validasyonu (04) arka planda başlar. Toplu çekimde tablolar arası validasyon bütün tablolar bitince çalışır (K-134). Gece akışında validasyon sonrası tam aktarım (05) devam eder (5.6).
- **Sinyal (K-130):** Bir tablo için kendi satırı ile toplu satırlara birlikte bakılır. En son başlayan bitmemişse 'Veri güncellemesi devam ediyor'; değilse en son biten geçerlidir, son okunanla aynıysa 'Yeni veri yok' (elle çekimde o satırda 'Yine de oku'). Okuma sırasında yenileme başladıysa parti 'Tamamlanmadı'.

### 01 · Veri çekme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F01 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Çekim geçerli veriyi değiştirmez; ekranlar ve açık çalışmalar mevcut veri versiyonunu görmeye devam eder.
  - Aynı anda tek çekim.
  - View'ı tanımsız tablo çekilmez, satırda uyarı (ekran 02 ve 23).
  - Smartchain entegrasyon veritabanına yazmaz, DDL çalıştırmaz.
  - Ham veri 1 hafta saklanır (09).
  - Çekim yöntemi tablo bazında tektir. Excel'den yükleme yöntemden bağımsız her zaman açıktır (K-130); yükleme en yeni partiyi alır (5.2).
  - Çekim anahtarı yalnız SQL çekimini durdurur.
- **HATA VE ISTISNA**
  - Bağlantı ya da kimlik hatası: 3 deneme, sonra tablo 'hata'; diğer tablolar devam eder.
  - Kısmi başarı: çekilemeyenler bir önceki partide kalır, kullanıcı 'Bu tablo için yeniden dene' ile tek tabloyu tekrar çeker.
  - 'Veri güncellemesi devam ediyor' ve 'Yeni veri yok' hata değildir; önceki ham veri korunur.
  - Hiçbir varlık çekilemezse gece akışı 'veri yok' ile durur; senaryolar son veri versiyonuyla çalışır ve 'eski veri' etiketi taşır (parametre, öneri).
  - Uyum denetimi: eksik zorunlu kolon ya da okunamayan view tablo hatasıdır, önceki ham veri korunur; eksik isteğe bağlı kolon, fazla kolon ve tip farkı uyarıdır; dönüşmeyen satır satır hatasıdır.
- **ETKISI VE TETIKLENENLER**
  - Validasyon (04) 3.4'te bağlanır.
  - Entegrasyon ekranı 'son okuma' güncellenir; ana sayfa 'gece akışı' 5.6'da.
  - Elle tetikleme denetim izine (AuditLog) yazılır.
  - Sistem sağlığı: iş kuyruğu ve süre kaydı.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Çekim yalnız ham veriyi doldurur; geçerli tablolar, kurallar ve planlar yüklemeyle (05 / 06) etkilenir.
- **ÖRNEK:** 22:00 Malzeme 8.412 satır (4 dk) → 22:04 Ürün ağacı 21.904 satır (9 dk) → Rota 3 denemede zaman aşımı → 22:21 çekim 6/7 varlıkla kapanır, validasyon başlar.
- **AÇIK KONU:** Çekim başarısız olduğunda gece senaryoları son veri versiyonuyla çalışsın mı, yoksa atlansın mı? Öneri: çalışsın, 'eski veri' etiketiyle.

### 01 · Veri çekme · Başlatma
<sub>24. Ekranlar ve fonksiyonlar · F01 · A Veri alma · Mockup 1/3</sub>

![01 · Veri çekme · Başlatma](mockups/m24f-0338-01-veri-cekme-baslatma.png)

- **Onay penceresi:** Hangi varlıklar hangi yöntemle çekilecek, tahmini süre ve atlanan varlıklar önceden görünür.
- **Etki uyarısı:** Çekimin açık çalışmaları ve ekranları etkilemediği açıkça yazılır.
- **Uygulama (3.3, K-130):** Yalnız SQL tabloları: tablo, kaynak (view), durum; neden çipin ipucunda, 'Yeni veri yok' satırında 'Yine de oku', düğmede sayı ('3 tabloyu çek'). Mockup'tan farklar: API satırları, bilgi bantları ve tahmini süre yok (geçmiş ölçüm yok), gece akışı uyarısı 5.6'da.
- **Tek birincil buton:** Vazgeç ve Çekimi başlat; birincil aksiyon indigo.
- **Son çekim bilgisi:** Pencerenin altında son çekim zamanı ve kim yaptığı.

### 01 · Veri çekme · Çekim sürüyor
<sub>24. Ekranlar ve fonksiyonlar · F01 · A Veri alma · Mockup 2/3</sub>

![01 · Veri çekme · Çekim sürüyor](mockups/m24f-0339-01-veri-cekme-cekim-suruyor.png)

- **Varlık bazında ilerleme:** Her varlık için satır sayısı ve ilerleme çubuğu; sıradakiler gri.
- **Canlı akış:** Sağda zaman damgalı adımlar; WebSocket ile güncellenir.
- **Butonlar kilitli:** Çekim sırasında yükleme butonları pasif; iş durumu üstteki şeritte.
- **Ekranlar etkilenmez:** Alt başlıkta parti numarası; veri versiyonu değişmez.
- **Uygulama (3.3, K-130):** Bu pencere ayrı yapılmaz: ilerleme iş panelinde ve bildirimde.

### 01 · Veri çekme · Sonuç ve hata
<sub>24. Ekranlar ve fonksiyonlar · F01 · A Veri alma · Mockup 3/3</sub>

![01 · Veri çekme · Sonuç ve hata](mockups/m24f-0340-01-veri-cekme-sonuc-ve-hata.png)

- **Kısmi başarı:** 6 / 7 varlık çekildi; Rota hata ile işaretli, diğerleri validasyona girdi.
- **Hata detayı:** Deneme zamanları ve neden; önceki ham verinin korunduğu belirtilir.
- **Tek varlık tekrar:** Rota için yeniden dene: tüm çekimi baştan başlatmak gerekmez.
- **Bildirim:** Sağ altta uyarı tonunda bildirim; üstte validasyonun başladığı görünür.
- **Uygulama (3.3, K-130):** Sonuç penceresi: tablo, kaynak, okunan, geçerli, hatalı, durum, neden; okunmayan tabloda '—'. Yalnız gerektiğinde küçük düğme: bulgusu olan satırda 'Bulgular', hatalı satırda 'Yeniden dene'. Validasyon 3.4'te bağlanır.

### 02 · Excel şablonu indirme
<sub>24. Ekranlar ve fonksiyonlar · F02 · A Veri alma · Çalışma prensibi 1/2</sub>

- Her varlık için veri sözleşmesine birebir uyan, açıklamalı ve örnek satırlı boş Excel şablonu vermek; Excel yolunun hatasız olmasını sağlamak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Veri yükleme ekranı · varlık satırı menüsü 'Şablonu indir' · Entegrasyon ekranı Excel kartı
- **01:** Kullanıcı varlık satırından 'Şablonu indir' seçer.
- **02:** Sistem sözleşmeden (docs/03) sütunları üretir: 1. satır teknik alan adı, veri 2. satırdan. Zorunlu alanın başlığı koyu indigo, ötekiler açık indigo. Etiket, açıklama, tip, boş bırakılırsa, Smartchain değerleri ve örnek Açıklama sayfasında.
- **GIRDI**
  - Varlık seçimi
  - Sözleşme (docs/03): alan, tip, zorunluluk, yoksa ne olur, açıklama; etiket FieldDefinition'dan
- **03:** Zorlama yoktur: açılır liste ve Excel doğrulaması konmaz (K-58, K-110). Değer listeleri ve referansın hangi tablonun kodu olduğu Açıklama sayfasında yazar; değer listeli alanlarda ERP'nin farklı değerleri veri kuralıyla bu değerlere çevrilir, ham alanlar bayrağa dönüştürülür (K-121); tutarsızlık validasyonda görünür.
- **04:** Tarih ve sayı biçimleri sabitlenir; sütun genişlikleri ayarlanır.
- **05:** Şablon sürümü ve varlık adı gizli bir sayfaya yazılır; yüklemede (03) bu bilgiyle tanınır.
- **06:** Dosya 'smartchain_<varlık>_v<sürüm>.xlsx' adıyla indirilir; indirme denetim izine yazılır.
- **ÇIKTI**
  - xlsx dosyası: veri sayfası, Açıklama sayfası, gizli sürüm bilgisi
  - Denetim izi kaydı (kim, hangi varlık, hangi sürüm)

### 02 · Excel şablonu indirme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F02 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Şablon elle sürdürülmez, her seferinde sözleşmeden üretilir.
  - Sözleşme değişince şablon sürümü artar (test zorunlu kılar); etiket değişikliği artırmaz. Eski sürümle yükleme uyarı verir (03).
  - Yalnız etiketli ek alan şablonda yer alır.
  - Yalnız o varlığın alanları; sistem alanları (Id, versiyon) şablonda yoktur.
  - Şablon dilde Türkçe açıklama, alan adları sözleşmedeki teknik adlardır; eşleme yoktur.
- **HATA VE ISTISNA**
  - Bilinmeyen varlık: 'Varlık bulunamadı'.
  - Dosya üretilemezse hata bildirimi; log kaydı.
  - Tarayıcı indirmeyi engellerse yeniden deneme bağlantısı.
- **ETKISI VE TETIKLENENLER**
  - Yok; yalnız dosya üretir.
  - Denetim izi kaydı.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez.
- **ÖRNEK:** Kaynak şablonu v3: 17 alan, 2 zorunlu (LocationCode, Code). Rota şablonunda ResourceRole için Smartchain değerleri: Primary, Secondary; boş bırakılırsa Primary kabul edilir. Başka bir değer yazılabilir, validasyonda bilgi olarak görünür.
- **Uygulama (3.1, K-110):** Şablon bilgisi önizleme sayfası yerine satır menüsünden açılan pencere. Mockup'taki 2. ve 3. satır, açılır liste, Kodlar sayfası, `CalendarId`, "v3" ve "Takvim ve vardiya" satırı geçersiz (K-65, K-110). Ekran 02 iskelet: tablo listesi ve satır menüsü; sayılar ve yükleme düğmeleri 3.3–5.5'te. Entegrasyon ekranı Excel kartı 5.6'da aynı uca bağlanır.

### 02 · Excel şablonu indirme · Menüden indirme
<sub>24. Ekranlar ve fonksiyonlar · F02 · A Veri alma · Mockup 1/2</sub>

![02 · Excel şablonu indirme · Menüden indirme](mockups/m24f-0343-02-excel-sablonu-indirme-menuden-indirme.png)

- **Satır menüsü:** Varlık satırındaki menüde şablon, Excel yükleme ve son yükleme bir arada.
- **Sürüm görünür:** Menüde şablon sürümü yazar; kullanıcı elindeki dosyayla karşılaştırabilir.
- **Pasif seçenek:** Yetki ya da bağlam dışı seçenekler gizlenmez, pasif gösterilir.
- **Tek tık:** İndirme için ek pencere yok; önizleme isteğe bağlı.

### 02 · Excel şablonu indirme · Şablon önizleme
<sub>24. Ekranlar ve fonksiyonlar · F02 · A Veri alma · Mockup 2/2</sub>

![02 · Excel şablonu indirme · Şablon önizleme](mockups/m24f-0344-02-excel-sablonu-indirme-sablon-onizleme.png)

- **Tek başlık satırı:** Teknik ad, zorunlu alanda koyu; veri 2. satırdan başlar (K-110).
- **Açıklama sayfası:** Etiket, tip, boş bırakılırsa, Smartchain değerleri ve örnek. Açılır liste ve Kodlar sayfası yok.
- **Sözleşmeden üretim:** Şablon bilgisi: sürüm, alan sayısı, zorunlu alanlar.

### 03 · Excel ile yükleme
<sub>24. Ekranlar ve fonksiyonlar · F03 · A Veri alma · Çalışma prensibi 1/2</sub>

- Entegrasyonu olmayan ya da ERP'de tutulmayan varlıkları (kaynak, tahmin gibi; takvim ve vardiya ekrandan: K-65) Excel şablonuyla ham veriye almak; sonrası ERP'den çekilen veriyle aynı yoldan ilerler.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Veri yükleme ekranı · 'Excel'den yükle' · varlık satırı menüsü
- **01:** Dosya sürükle-bırak ya da seçimle alınır; gizli sayfadan varlık ve şablon sürümü tanınır, kolonlar 1. satırdaki teknik adla bulunur (eşleme yok, K-110).
- **02:** Yükleme modu seçilir: 'ekle / güncelle' dosyadaki kayıtları işler (`LoadType` Değişen); 'tam' dosyada olmayan kayıtları silinmiş sayar (`LoadType` Tam, uyarı ile).
- **GIRDI**
  - Şablondan üretilmiş xlsx dosyası (tek varlık)
  - Yükleme modu: ekle / güncelle ya da tam
  - Sözleşme (tip, uzunluk, zorunluluk)
- **03:** Satır bazlı ön kontrol: tip, uzunluk, sayı aralığı, zorunlu alan, tekrar eden anahtar; değer listesi dışı değer bilgi olarak. Sonuç sayılarla ve satır listesiyle gösterilir. Kontrol kodu fonksiyon 04'ün yapısal kontrolüyle ortaktır (`app/integration/structural.py`).
- **04:** Kullanıcı hatalı satırları atlayarak devam eder ya da hata raporunu (hata sütunu eklenmiş xlsx) indirip vazgeçer.
- **ÇIKTI**
  - ImportBatch (Excel) ve ham veri satırları
  - Hata raporu xlsx (isteğe bağlı)
  - Veri aktarım geçmişi kaydı; dosya bir hafta ham veriyle birlikte saklanır
- **05:** Dosya bir kez okunur: geçerli satırlar kontrol sırasında ham veriye yazılır, parti 'Ön kontrol'de olduğu için kimse okumaz. 'Devam' partiyi 'Alındı' yapar, 'vazgeç' satırları ve dosyayı siler. ImportBatch (yöntem = Excel) dosya adı, kullanıcı ve şablon sürümünü taşır. Büyük dosyada ön kontrol iş kuyruğunda çalışır (K-129).
- **06:** 'Devam' pencereyi kapatır; parti staging'in güncel hâline işlenir (K-133), validasyon (04) arka planda başlar, bitince bildirim gelir. Ardından tam ya da kısmi aktarım (05 / 06).

### 03 · Excel ile yükleme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F03 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Excel'den yükleme yöntem ve çekim anahtarından bağımsız her zaman açıktır (K-130); partide yöntem kayıtlı kalır, yükleme en yeni partiyi alır (5.2). Yöntem değişince açık ön kontrol etkilenmez.
  - Tek dosya tek varlık; en fazla 200.000 satır ve 100 MB (parametre). Dosya başka varlığın şablonuysa reddedilir.
  - Aynı anahtarın tekrarı hata: iki satır da ham veriye alınmaz, hangisinin doğru olduğunu sistem seçmez (K-129).
  - BOŞSA 'hata (satır atlanır)' alanlar burada reddedilir; 'hata (kurallardan sonra)' alanlar (`Resource.CapacityUnit` gibi) reddedilmez, kontrolü kurallardan sonra validasyondadır (K-138). 'Kaynak ve kaynak grubu ikisi boş' kontrolü de validasyondadır (3.4).
  - Eski şablon sürümüyle yükleme uyarı verir; tanınmayan kolon bilgi olarak listelenir, eksik zorunlu kolon hatadır.
  - Yükleme veri versiyonu açmaz; versiyon 05 / 06 ile oluşur.
- **HATA VE ISTISNA**
  - Dosya tanınmadı (gizli sayfa yok): satırın varlığı kabul edilir, uyarı verilir; kolonlar yine teknik adla bulunur.
  - Tüm satırlar hatalı: parti 'Hatalı' kalır, devam edilemez, rapor indirilir.
  - Dosya bozuk ya da çok büyük: anlaşılır mesaj, limit yazılır.
  - Ön kontrol yarıda kalırsa parti 'Tamamlanmadı', satırları silinir; yeniden yükleme gerekir.
- **ETKISI VE TETIKLENENLER**
  - Validasyon (04) arka planda başlar; çip 'Sırada'.
  - Veri yükleme ekranında varlık satırı 'Excel · bekliyor' olur.
  - Denetim izi: dosya adı, satır sayısı, kullanıcı.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; etkiler yüklemeyle (05 / 06) oluşur.
- **Uygulama (3.2, K-129):** Hata raporu yalnız hatalı satırları, özgün değerleriyle ve sonda 'Hata' kolonuyla verir; düzeltilip yeniden yüklenebilir. Pencere iki adımdır: Dosya, Ön kontrol (3.4, K-134). 5 MB'a kadar istek içinde, üstü 'Excel ön kontrol' işi; büyük dosyada yanlış tablo ve eksik kolon işte anlaşılır, parti 'Hatalı' olur.
- **Uygulama (5.5, K-158):** uygulandı. Veri yükleme üst şeridinde "Veri yükle": birden çok dosya seçilir, her dosyanın tablosu şablondaki teknik addan anlaşılır (büyük dosya açılmadan), hepsi tek listede ön kontrol edilir. Tanınmayan şablon, eski sürüm ve aynı tabloya ikinci dosya satırda nedeniyle reddedilir, yükleme kaydı açılmaz. Mod dosya başına, başlangıçta Ekle / güncelle. "Devam" kontrolden geçen bütün dosyaları alır; geçerli satırı olmayan dosya bırakılır. Her dosya ayrı yüklemedir. Satır menüsündeki tek dosyalık yükleme kalır.
- **Mockup'tan farklar (3.2 demosu, K-129):**
  - Değer listesi dışı değer her satırda ayrı değil, alan ve değer başına tek satır bilgi olarak gösterilir; satır no o değerin ilk görüldüğü satırdır, bilgi sayısı da buna göre sayılır (en çok 1000). ERP'nin kendi değerleri her satırda bilgi üretirdi: 200.000 satırda 154 sn yerine 52 sn. "Kod listesinde yok" hata değil bilgidir (K-110).
  - 1. adımda satır sayısı ve şablon sürümü gösterilmez: tarayıcıda xlsx okuyucu yok, bu bilgi yüklemeden sonra 2. adımda gelir. Alt başlıkta yalnız tablo adı var.
  - Mod metinleri: **Ekle / güncelle:** Sadece dosyadaki kayıtlar güncellenir, mevcut kayıtlar korunur · **Tam:** Mevcut kayıtlar silinir, yeni kayıtlar yüklenir.
  - Ön kontrol tablosu: "Kod" yerine "Kayıt", anahtarın tamamı (`FAB01 · SAT-040`); "Alan" veri sözlüğündeki Türkçe etiket; tekrar eden anahtarda Alan ve Değer boş, Sorun "Aynı kayıt 201 ve 202. satırlarda".
  - Yanlış tablonun dosyası: "Bu dosya Malzeme tablosu içermemektedir." (seçilen tablonun adı); hata görünürken "Ön kontrole geç" pasif, yeni dosya seçilince açılır.
  - Bilgi düzeyi dosya bulguları (tanınmayan kolon) bant olarak değil, tabloda satır olarak görünür; uyarılar (eski şablon) bant olarak kalır.
  - Büyük dosya: bekleme metni "Pencereyi kapatabilirsiniz. İş tamamlanınca tekrar açabilirsiniz.", üstünde durum (sırada, dosya açılıyor, n satır). İş bitince "Ön kontrol bitti" bildirimi; bildirimdeki ve iş listesindeki "Sonucu aç" o işin penceresini açar; "⋯ → Excel'den yükle" de aynı yere döner.
  - Denetim izinde mod pencerede görünen adla yazılır ("Ekle / güncelle", "Tam"); vazgeç denetim izine yazılmaz. 'Excel · bekliyor' 5.5'te, dosya ve terk edilen parti temizliği 5.4'te.
- **ÖRNEK:** smartchain_kaynak_v1.xlsx · 46 satır: 3 hata (boş kod, çok uzun ad, sayı alanında metin), 1 bilgi (değer listesi dışı tip). Kullanıcı 43 satırla devam eder, hata raporunu indirir.

### 03 · Excel ile yükleme · Dosya ve mod
<sub>24. Ekranlar ve fonksiyonlar · F03 · A Veri alma · Mockup 1/2</sub>

![03 · Excel ile yükleme · Dosya ve mod](mockups/m24f-0347-03-excel-ile-yukleme-dosya-ve-mod.png)

- **Sürükle-bırak:** Dosya alanı; varlık ve şablon sürümü dosyadan otomatik tanınır.
- **Mod seçimi:** Ekle / güncelle varsayılan; 'tam' modun sonucu (silinmiş sayma) açıkça yazılır.
- **Adım göstergesi:** Dosya → ön kontrol; kullanıcı nerede olduğunu görür. Validasyon pencerede değil, arka planda (3.4, K-134).
- **Sınır uyarısı:** ERP'den gelen varlıklar için doğru yol bilgi kutusunda gösterilir.

### 03 · Excel ile yükleme · Ön kontrol
<sub>24. Ekranlar ve fonksiyonlar · F03 · A Veri alma · Mockup 2/2</sub>

![03 · Excel ile yükleme · Ön kontrol](mockups/m24f-0348-03-excel-ile-yukleme-on-kontrol.png)

- **Sayılarla özet:** Okunan, geçerli, hatalı, uyarı; karar vermeden önce tek bakış.
- **Satır bazında sorun:** Satır no, kayıt, alan, değer ve anlaşılır sorun metni; öneri parantezde.
- **İki çıkış yolu:** Hata raporunu indir ve düzelt, ya da geçerli satırlarla devam et.
- **Uyarı yüklenir:** Uyarı seviyesi satır alınır, veri kalitesi listesine düşer.

### 04 · Validasyon
<sub>24. Ekranlar ve fonksiyonlar · F04 · A Veri alma · Çalışma prensibi 1/2</sub>

- Staging'in güncel hâlini yüklemeden önce yapısal, mantıksal ve tablolar arası kontrollerden geçirmek; hatalı satırın versiyona girmesini engellemek, uyarılı veriyi görünür kılmak (K-133, K-134).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her batch staging'e alınınca otomatik) · elle 'Yeniden valide et': Key user ve üstü; işlenmiş katmanı ham veriden kurar, veri kurallarını da baştan uygular (19, K-142)
  - Nereden: Excel yüklemesinde 'Devam' (03), çekimde tablonun okunması (01) · Veri yükleme ekranı, "Validasyon" çipinin çekmecesi
- **01:** Parti "Alındı" olunca güncel hâle işlenir (K-133) ve "Veri işleme" kanalına "Validasyon" işi yazılır; çip "Sırada" olur. Kullanıcı beklemez.
- **02:** Rules: işlenmiş katman ham katmanın güncel hâlinden kurulur ve tablonun aktif veri kuralları onun üzerinde çalışır (19, K-140). Çip "Kurallar çalışıyor".
- **03:** Tablo içi validasyon: "hata (kurallardan sonra)" alanları (K-138), ardından tablonun hazır kuralları ve kullanıcı kuralları işlenmiş katman üzerinde çalışır (K-140). Çip "Valide ediliyor". Yapısal kontroller de burada, arka planda çalışır; kural listesinde görünmez (K-139).
- **GIRDI**
  - Staging'in işlenmiş katmanı (`prc.<Tablo>`: ham katmanın güncel hâli, kurallar uygulanmış; K-140); core'a bakılmaz. `IsActive` = Hayır olan satır hiçbir validasyon kuralına girmez (tablo içi, tablolar arası, yapısal); `IsActive` boşsa zorunlu alan bulgusu yazılır (K-145)
  - Validasyon kuralları (`adm.ValidationRule`, koşulları): sınıf, aktiflik
  - Sözleşme: BOŞSA, değer listeleri, anahtar
  - Hata eşiği (`IntegrationEntity.ErrorThresholdPct`)
- **04:** Tablolar arası validasyon: başka tabloya bakan hazır kurallar. Toplu çekimde bütün tablolar bitince bir kez; tek tablo yüklemesinde o tabloyu okuyan kurallar yenilenir, bulgu satırın ait olduğu tablonun çipine yazılır. Bakılan tablonun güncel verisi yoksa kural atlanır, Bilgi: "Karşılaştırılacak veri yok".
- **05:** Bulgular `ValidationFinding`'e yazılır; bir kural yeniden çalışınca o kuralın o tablodaki bulguları yenilenir. Hata bulunan güncel satırın `RowStatus`'u Hatalı olur.
- **ÇIKTI**
  - Tablo başına çip: Geçti / Uyarılı · n / Hatalı · n
  - Kural bazında bulgular (Kural, Sınıf, Satır sayısı) ve hatalı kayıtlar (Excel)
  - Hata oranı ve eşik; bildirim
- **06:** Bitince bildirim gelir ("Validasyon bitti · Malzeme · Uyarılı · 3", "Sonucu aç" çekmeceyi açar). Birden fazla tablonun validasyonu birlikte bittiğinde tek özet bildirim çıkar ("Validasyon bitti · 25 tablo: 4 geçti, 3 uyarılı, 16 hatalı, 2 tamamlanamadı"; "Sonucu aç" Veri yükleme ekranındaki tablo listesine götürür; tamamlanamayan varsa kırmızı; K-181; uygulandı, 7.5). Birlikte koşan işlerde kilitlenen iş düşmez, yeniden koşar (K-181). İş panelinde iş kart olarak görünür (K-139). Gece akışında tam aktarım (05) devam eder (5.6).

### 04 · Validasyon · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F04 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Validasyon yalnız okur; değer değiştirmez (değeri rules değiştirir). Yazdığı yalnız bulgu ve `RowStatus`'tur.
  - Validasyon staging'in işlenmiş katmanına aittir, veri kalitesi aktarılmış veriye (20, K-174): takipli Uyarı kuralları `core`'da yeniden çalışır; Hata satırı aktarılmadığı için veri kalitesinde görünmez. Ön kontrol bulguları partiye aittir (03); çekmece güncel hâlin validasyonunu gösterir.
  - Sınıf: Hata satırı aktarılmaz; Uyarı aktarılır; Bilgi yalnız bilgidir. Sınıf Validasyon kuralları ekranında (27) değiştirilir.
  - Hata oranı = Hata bulunan güncel kayıt / güncel kayıt (ön kontrol hesaba girmez). Eşik tablo başınadır, varsayılanı yoktur, boşsa kontrol edilmez (K-135); 3.4'te yalnız gösterilir, load'a etkisi 5.2'de.
  - Küme kuralları (döngü, toplam, çakışma) tablonun işlenmiş katmanına bakar.
  - Aktarılırsa yeni, değişen, silinen ön izlemesi ve "satır sayısı az" uyarısı yoktur; satır sayısı değişimi ve yeni gelen, gelmeyen, güncellenen kayıtlar Dünden bugüne ekranında raporlanır (5.5b, K-158, K-159).
- **HATA VE ISTISNA**
  - İş düşerse çip "Valide edilemedi"; önceki bulgular kalır, "Yeniden valide et" ile tekrarlanır.
  - Motor servisi kapalıysa iş sırada bekler, çip "Sırada".
  - Hata eşiği aşılan tablo gece akışında aktarılmaz, önceki versiyon kalır (5.2).
- **ETKISI VE TETIKLENENLER**
  - Veri yükleme ekranında çip ve çekmece; bildirim.
  - Aktarım (05 / 06) Hatalı satırı almaz.
  - Gece akışında tam aktarım (05) devam eder.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; validasyon değer yazmaz.
- **ÖRNEK:** Rota 6.230 güncel kayıt, 3 Hata (iki satırda kaynak ve kaynak grubu boş, bir negatif süre), 5 Uyarı. Eşik %5, oran %0,05: çip "Hatalı · 3"; aktarım hatalı satırları atlar.
- **Uygulama (3.4, K-133…K-139):** İş tipi "Validasyon", kanal "Veri işleme" (sınır `JobLimitProcessing`, performans ölçümüyle). Rota ve üretim siparişi operasyonunda "kaynak ve kaynak grubu ikisi boş" kontrolü ön kontrolden validasyona taşındı (hazır kural, Hata). Değer listesi dışı değer ön kontrol penceresinde de görünür (partiye ait).

### 04 · Validasyon · hazır kurallar
<sub>24. Ekranlar ve fonksiyonlar · F04 · A Veri alma · Geliştirme 3.4 (K-137, K-139)</sub>

- Kod kataloğu bu tablodan yazılır (`app/validation/catalog.py`); test ikisini karşılaştırır. AD ekranda "Kural" kolonudur; KOD varsayılan görünümde gizlidir. SINIF katalogdaki sınıftır, Validasyon kuralları ekranında değişir. Tür: Yapısal (listede görünmez, arka planda çalışır), Mantıksal (tablo içi), Küme (tablo içi, tablonun bütün güncel hâline bakar), Tablolar arası (OKUNAN tabloya bakar).
- **Birim dönüşümü alanları (ALL.UOM_CONVERSION):** BOM: ComponentUom · SalesOrderLine: Uom · Forecast: Uom · Stock: Uom · WorkOrder: Uom · WorkOrderComponent: Uom · PurchaseOrderLine: Uom. Malzeme alanı BOM'da ComponentMaterialCode, ötekilerde MaterialCode.
- **Referans, pasif ebeveyn ve bütünlük (K-146):** REF ve INACTIVE kuralları docs/03 "İlişki haritası"ndan üretilir: zorunlu ilişki yoksa Hata, isteğe bağlı bağlantı doluysa ve yoksa Uyarı, "Zorunlu (doluysa)" (rota ve üretim siparişi operasyonunda kaynak ve kaynak grubu; anahtarın parçası olan bağlantı, K-153) doluysa ve yoksa Hata, ebeveyn pasifse haritadaki sınıf. Ebeveyn aranırken işlenmiş katmanın bütün satırlarına bakılır (pasif ebeveyn de vardır); kontrol edilen satır pasifse hiçbir kurala girmez (K-145). Mesaj değerle: "Malzeme bulunamadı: MAM-099". OKUNAN'da "(boş olabilir)": o tablonun verisi yoksa kural atlanmaz.
- **TAKİP (K-174):** "Veri kalitesinde takip" ilk değeri; yalnız Uyarı'da (Hata ve Bilgi'de boş). Evet olan kural yüklenmiş veride (`core`) de çalışır ve bulgusu veri kalitesi uyarısıdır (20). Ölçüt: sorun ana tabloda kaldıkça plan yanlış çıkar mı. Validasyon kuralları ekranında değişir; "İlk hâline döndür" bu tablodaki hâline getirir. 86 Uyarı kuralından 53'ü Evet.
- **Uygulama (6.5, K-174):** uygulandı. `ValidationRule.TrackQuality` (geçiş 0056; ilk değerler katalogdan, `RuleDef.tracked`); Validasyon kuralları'nda Takip kolonu ve pencere anahtarı; üç tarihli kural (SO.PAST_DUE, WO.PAST_DUE, PO.PAST_DUE); test katalogu bu tablonun TAKİP kolonuyla karşılaştırır (Uyarı 86, Evet 53, Hayır 33).
- **DÜZENLENİR (K-139):** "Evet": koşul editörle ifade edilir; ad, mesaj, koşul, sınıf ve aktiflik pencerede değişir, "İlk hâline döndür" bu tablodaki hâline getirir. "Sınıf, aktiflik": döngü, toplam, çakışma, bayrak sayımı, bugünle karşılaştırma, hesaplı fark ya da tablolar arası; yalnız sınıf ve aktiflik tablodan değişir. "Kilitli": yapısal kontrol.
- **Negatif değer alanları (ALL.NEGATIVE):** Material: GoodsReceiptDays, SafetyStock, StockCoverageDays, MaxStock, MinLot, MaxLot, LotMultiple, QtyPerBox, QtyPerPallet, ScrapRatio, ShelfLifeDays · UomConversion: Factor · ProductionVersion: BaseQuantity · BOM: Quantity, ScrapRatio · Routing: Consumption, ResourceNumber, TransferQuantity, WaitingTimeHours, TransferTimeHours · MaterialReference: TimeFactor · EmployeeAbsence: HoursPerDay · MaterialSupplier: QuotaRatio, FixedLeadTimeDays, VariableLeadTimeDays, MinimumOrderQuantity, OrderLotSize, MaximumOrderQuantity · SalesOrderLine: OpenQuantity, OrderedQuantity, DeliveredQuantity · Forecast: Quantity · BorrowPayback: BorrowedQuantity, PaidBackQuantity · Stock: Quantity · WorkOrder: OrderedQuantity, OpenQuantity, CompletedQuantity, ScrapQuantity · WorkOrderComponent: RequiredQuantity, IssuedQuantity, UnitUsage, ScrapRatio · WorkOrderOperation: ResourceNumber, PlannedConsumption, ConfirmedConsumption, TransferQuantity, WaitingTimeHours, TransferTimeHours · PurchaseOrderLine: OpenQuantity, OrderedQuantity, ReceivedQuantity · ProductionConfirmation: ConfirmedQuantity. Dışarıda: RemainingOverTimeYear, RemainingOverTimeMonth, öncelik alanları, satır ve sıra numaraları, ek alanlar.

| KOD | TABLO | AD | KOŞUL | SINIF | TAKİP | TÜR | DÜZENLENİR | OKUNAN |
|---|---|---|---|---|---|---|---|---|
| STR.TYPE | Hepsi | Tip uymuyor | Tip ya da sayı aralığı uymuyor | Hata |  | Yapısal | Kilitli |  |
| STR.LENGTH | Hepsi | Metin alana sığmıyor | Metin alana sığmıyor | Hata |  | Yapısal | Kilitli |  |
| STR.REQUIRED | Hepsi | Zorunlu alan boş | Zorunlu alan boş: "hata (satır atlanır)" ön kontrolde, "hata (kurallardan sonra)" validasyonda | Hata |  | Yapısal | Kilitli |  |
| STR.DUPLICATE | Hepsi | Aynı kayıt birden fazla satırda | Aynı anahtar birden fazla satırda | Hata |  | Yapısal | Kilitli |  |
| ALL.OUT_OF_LIST | Hepsi | Liste dışı değer | Değer listeli alanda liste dışı değer (K-110) | Bilgi |  | Mantıksal | Sınıf, aktiflik |  |
| LOC.NO_FLAG | Location | Lokasyon tipi yok | Tesis ≠ Evet ve Depo ≠ Evet ve Fason deposu ≠ Evet | Uyarı | Hayır | Mantıksal | Evet |  |
| ALL.NEGATIVE | Hepsi | Negatif değer | Miktar, süre, gün, oran, saat ya da kat alanlarından biri < 0 | Hata |  | Mantıksal | Evet |  |
| UOM.FACTOR | UomConversion | Çarpan sıfır ya da negatif | Çarpan ≤ 0 | Hata |  | Mantıksal | Evet |  |
| UOM.SAME_UOM | UomConversion | Kaynak ve hedef birim aynı | Hedef birim = Kaynak birim | Hata |  | Mantıksal | Evet |  |
| UOM.INVERSE | UomConversion | Ters dönüşümle tutarsız | A→B ve B→A tanımlı, çarpımları 1 değil | Uyarı | Evet | Küme | Sınıf, aktiflik |  |
| UOM.NEW_UOM | UomConversion | Yeni birim | Birim kodu malzemelerin temel birimlerinde geçmiyor (K-112) | Bilgi |  | Tablolar arası | Sınıf, aktiflik | Material |
| ALL.RATIO_RANGE | Hepsi | Oran 0–1 dışında | Fire oranı ya da kota oranı < 0 veya > 1 | Hata |  | Mantıksal | Evet |  |
| MAT.MINLOT_MAXLOT | Material | Minimum lot maksimum lottan büyük | Minimum lot > Maksimum lot | Hata |  | Mantıksal | Evet |  |
| MAT.SAFETY_MAX | Material | Güvenlik stoğu maksimum stoktan büyük | Güvenlik stoğu > Maksimum stok | Uyarı | Evet | Mantıksal | Evet |  |
| MAT.ZERO_PACK | Material | Lot katı, kutu ya da palet miktarı sıfır | Lot katı = 0 veya Kutu içi miktar = 0 veya Palet içi miktar = 0 | Uyarı | Evet | Mantıksal | Evet |  |
| MAT.SUPPLY_CONFLICT | Material | Tedarik türü bayraklarla çelişiyor | Tedarik türü = Üretim ve Üretilebilir ≠ Evet veya Tedarik türü = Satın alma ve Satın alınabilir ≠ Evet veya Tedarik türü = Fason ve Fasona verilebilir ≠ Evet | Uyarı | Evet | Mantıksal | Evet |  |
| MAT.NO_SUPPLY | Material | Aktif malzemenin tedarik yolu yok | Üretilebilir ≠ Evet ve Satın alınabilir ≠ Evet ve Fasona verilebilir ≠ Evet ve Aktif = Evet | Uyarı | Evet | Mantıksal | Evet |  |
| MAT.SAFETY_COVERAGE | Material | Güvenlik stoğu hem miktar hem gün | Stok gün kapsamı boş değil ve Güvenlik stoğu boş değil | Bilgi |  | Mantıksal | Evet |  |
| ALL.DATE_ORDER | Hepsi | Başlangıç bitişten sonra | Başlangıç tarihi > bitiş tarihi (geçerlilik ya da plan tarihleri) | Hata |  | Mantıksal | Evet |  |
| PV.BASEQTY | ProductionVersion | Baz miktar sıfır ya da negatif | Baz miktar ≤ 0 | Hata |  | Mantıksal | Evet |  |
| PV.BASEQTY_DIFFERS | ProductionVersion | Aynı ağaçta baz miktar farklı | Aynı ürün ağacını kullanan versiyonlarda baz miktar farklı (K-115) | Uyarı | Evet | Küme | Sınıf, aktiflik |  |
| PV.EXPIRED | ProductionVersion | Aktif versiyonun geçerliliği bitmiş | Aktif versiyonun geçerlilik bitişi geçmişte | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| BOM.SELF | BOM | Bileşen üretilen malzemenin kendisi | Bileşen kodu = Üretilen malzeme kodu | Hata |  | Mantıksal | Evet |  |
| BOM.CYCLE | BOM | Ürün ağacında döngü | Malzeme dolaylı olarak kendi bileşeni | Hata |  | Küme | Sınıf, aktiflik |  |
| BOM.ZERO_QTY | BOM | Bileşen miktarı sıfır | Bileşen miktarı = 0 | Uyarı | Evet | Mantıksal | Evet |  |
| BOM.PRIORITY_NO_GROUP | BOM | Alternatif önceliği var, grubu yok | Alternatif önceliği boş değil ve Alternatif grubu boş | Uyarı | Evet | Mantıksal | Evet |  |
| BOM.SINGLE_ALTERNATIVE | BOM | Alternatif grupta tek satır | Alternatif grupta tek satır | Uyarı | Hayır | Küme | Sınıf, aktiflik |  |
| RTG.RESOURCE_NUMBER | Routing | Kaynak adedi 1'den az | Kaynak adedi < 1 | Hata |  | Mantıksal | Evet |  |
| RTG.ZERO_CONSUMPTION | Routing | Tüketim sıfır | Kaynak tüketimi = 0 | Uyarı | Evet | Mantıksal | Evet |  |
| RTG.PRIORITY_NO_GROUP | Routing | Alternatif önceliği var, grubu yok | Alternatif önceliği boş değil ve Alternatif grubu boş | Uyarı | Evet | Mantıksal | Evet |  |
| RTG.SUBCON_RESOURCE | Routing | Fason operasyonun kaynak grubu fason değil | Fason operasyon = Evet ama kaynak grubu fason değil | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| RTG.NUMBER_OVER_GROUP | Routing | Kaynak adedi gruptaki kaynak sayısından büyük | Kaynak adedi > gruptaki kaynak sayısı (K-180) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroupMember |
| REF.SELF | MaterialReference | Malzeme kendisine benzetilmiş | Referans ürün = Benzetilen ürün | Hata |  | Mantıksal | Evet |  |
| REF.CYCLE | MaterialReference | Referans zincirinde döngü | Referans zincirinde döngü | Hata |  | Küme | Sınıf, aktiflik |  |
| REF.TIMEFACTOR | MaterialReference | Süre çarpanı sıfır ya da negatif | Süre çarpanı ≤ 0 | Hata |  | Mantıksal | Evet |  |
| RG.TYPE_FLAGS | ResourceGroup | Grup tipi tek değil | İşçi, Makine, Fırın, Kalıp, Diğer, Fason bayraklarından hiçbiri ya da birden fazlası Evet | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| RG.SUBCON_CONFLICT | ResourceGroup | Fason bayrağı fasoncuyla çelişiyor | Fasoncu boş ve Fason = Evet veya Fasoncu boş değil ve Fason ≠ Evet | Uyarı | Evet | Mantıksal | Evet |  |
| RES.MONTH_YEAR | Resource | Aylık kalan fazla mesai yıllıktan büyük | Aylık kalan fazla mesai (saat) > Yıllık kalan fazla mesai (saat) | Uyarı | Evet | Mantıksal | Evet |  |
| RG.PHASE1_UNUSED | ResourceGroup | Fırın ya da kalıp Faz 1'de kullanılmaz | Fırın = Evet veya Kalıp = Evet | Bilgi |  | Mantıksal | Evet |  |
| RGM.UNIT_MISMATCH | ResourceGroupMember | Kaynağın gruplarının kapasite birimi farklı | Kaynağın üye olduğu grupların kapasite birimi farklı (K-180) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| RGM.MIXED_TYPES | ResourceGroupMember | Kaynak farklı tipte gruplara üye | Kaynağın üye olduğu grupların tip bayrakları farklı (K-180) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| ABS.HOURS | EmployeeAbsence | Günlük izin saati 0–24 dışında | Günlük saat ≤ 0 veya Günlük saat > 24 | Hata |  | Mantıksal | Evet |  |
| ABS.NOT_EMPLOYEE | EmployeeAbsence | İzin kaydının kaynağı işçi değil | Kaynak hiçbir işçi grubuna üye değil | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroupMember, ResourceGroup |
| ABS.OVERLAP | EmployeeAbsence | İzinler çakışıyor | Aynı kişinin izinleri çakışıyor | Uyarı | Evet | Küme | Sınıf, aktiflik |  |
| MS.MIN_MAX | MaterialSupplier | Minimum sipariş maksimumdan büyük | Minimum sipariş miktarı > Maksimum sipariş miktarı | Hata |  | Mantıksal | Evet |  |
| MS.LOT | MaterialSupplier | Sipariş katı sıfır ya da negatif | Sipariş katı ≤ 0 | Hata |  | Mantıksal | Evet |  |
| MS.NO_BASIS | MaterialSupplier | Tedarik süresi var, süre esası yok | Tedarik süresi esası boş ve Sabit tedarik süresi (gün) boş değil veya Tedarik süresi esası boş ve Değişken tedarik süresi boş değil | Hata |  | Mantıksal | Evet |  |
| MS.NO_LEADTIME | MaterialSupplier | Tedarik süresi yok | Sabit tedarik süresi (gün) boş ve Değişken tedarik süresi boş | Uyarı | Evet | Mantıksal | Evet |  |
| MS.QUOTA_SUM | MaterialSupplier | Kota toplamı 1 değil | Aynı malzeme ve lokasyonda dolu kota oranlarının toplamı 1 değil | Uyarı | Evet | Küme | Sınıf, aktiflik |  |
| SO.ZERO_OPEN | SalesOrderLine | Açık miktar sıfır | Açık miktar = 0 | Uyarı | Hayır | Mantıksal | Evet |  |
| SO.DELIVERED | SalesOrderLine | Teslim edilen sipariş miktarından büyük | Teslim edilen miktar > Sipariş miktarı | Uyarı | Hayır | Mantıksal | Evet |  |
| SO.OPEN_MISMATCH | SalesOrderLine | Açık miktar sipariş eksi teslime eşit değil | Açık miktar ≠ Sipariş miktarı − Teslim edilen miktar (üçü de doluysa) | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| SO.PAST_DUE | SalesOrderLine | Teslim tarihi geçmiş açık satış siparişi | Açık miktar > 0 ve İstek tarihi geçmişte | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| STK.LINE_NO_ORDER | Stock | Sipariş satırı var, sipariş no yok | Bağlı sipariş satırı boş değil ve Bağlı sipariş no boş | Hata |  | Mantıksal | Evet |  |
| STK.ACCEPT_DATE | Stock | Kabul tarihi kaliteye girişten önce | Beklenen kabul tarihi < Kaliteye giriş tarihi | Hata |  | Mantıksal | Evet |  |
| STK.STATUS_FLAGS | Stock | Stok durumu tek değil | Kullanılabilir, Kalitede, Bloke bayraklarından hiçbiri ya da birden fazlası Evet | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| STK.QUALITY_NO_DATE | Stock | Kalitedeki stokun kabul tarihi yok | Beklenen kabul tarihi boş ve Kalitede = Evet | Uyarı | Evet | Mantıksal | Evet |  |
| STK.EXPIRED | Stock | Son kullanma tarihi geçmiş | Kullanılabilir stokta son kullanma tarihi geçmiş | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| STK.NON_STOCKABLE | Stock | Stok tutulamaz malzemede stok | Stok tutulamaz malzemede stok kaydı (K-113) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Material |
| STK.ZERO_QTY | Stock | Stok miktarı sıfır | Miktar = 0 | Bilgi |  | Mantıksal | Evet |  |
| BP.SAME_PROJECT | BorrowPayback | Ödünç veren ve alan proje aynı | Ödünç alan proje = Ödünç veren proje | Hata |  | Mantıksal | Evet |  |
| BP.QTY | BorrowPayback | Ödünç miktarı sıfır ya da negatif | Ödünç miktarı ≤ 0 | Hata |  | Mantıksal | Evet |  |
| BP.DUE_DATE | BorrowPayback | Geri ödeme tarihi ödünçten önce | Geri ödeme tarihi < Ödünç tarihi | Hata |  | Mantıksal | Evet |  |
| BP.PAID | BorrowPayback | Geri ödenen ödünçten fazla | Geri ödenen miktar > Ödünç miktarı | Uyarı | Hayır | Mantıksal | Evet |  |
| WO.QTY | WorkOrder | Üretim siparişi miktarı sıfır ya da negatif | Üretim siparişi miktarı ≤ 0 | Hata |  | Mantıksal | Evet |  |
| WO.START_DUE | WorkOrder | Başlangıç bitişten sonra | Başlangıç > Bitiş | Hata |  | Mantıksal | Evet |  |
| WO.SELF_PARENT | WorkOrder | Üretim siparişi kendisinin yeniden işlemesi | Orijinal üretim siparişi = Üretim siparişi no | Hata |  | Mantıksal | Evet |  |
| WO.LINE_NO_ORDER | WorkOrder | Sipariş satırı var, sipariş no yok | Bağlı sipariş satırı boş değil ve Bağlı sipariş no boş | Hata |  | Mantıksal | Evet |  |
| WO.OPEN_ORDERED | WorkOrder | Açık miktar üretim siparişi miktarından büyük | Açık miktar > Üretim siparişi miktarı | Uyarı | Evet | Mantıksal | Evet |  |
| WO.ZERO_OPEN | WorkOrder | Açık miktar sıfır | Açık miktar = 0 | Uyarı | Hayır | Mantıksal | Evet |  |
| WO.TYPE_FLAGS | WorkOrder | Üretim siparişi tipi tek değil | Üretim, Fason, Yeniden işleme bayraklarından hiçbiri ya da birden fazlası Evet | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| WO.PAST_DUE | WorkOrder | Bitiş tarihi geçmiş açık üretim siparişi | Açık miktar > 0 ve Bitiş geçmişte | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| WO.REWORK_NO_PARENT | WorkOrder | Yeniden işlemenin orijinal üretim siparişi yok | Orijinal üretim siparişi boş ve Yeniden işleme = Evet | Uyarı | Hayır | Mantıksal | Evet |  |
| WOC.ISSUED | WorkOrderComponent | Çekilen gereken miktardan fazla | Çekilen miktar > Gereken miktar | Uyarı | Hayır | Mantıksal | Evet |  |
| WOO.RESOURCE_NUMBER | WorkOrderOperation | Kaynak adedi 1'den az | Kaynak adedi < 1 | Hata |  | Mantıksal | Evet |  |
| WOO.CONFIRMED | WorkOrderOperation | Teyit edilen tüketim planlanandan fazla | Teyit edilen tüketim > Planlanan tüketim | Uyarı | Hayır | Mantıksal | Evet |  |
| PO.ZERO_OPEN | PurchaseOrderLine | Açık miktar sıfır | Açık miktar = 0 | Uyarı | Hayır | Mantıksal | Evet |  |
| PO.RECEIVED | PurchaseOrderLine | Teslim alınan sipariş miktarından büyük | Teslim alınan miktar > Sipariş miktarı | Uyarı | Hayır | Mantıksal | Evet |  |
| PO.TYPE_FLAGS | PurchaseOrderLine | Sipariş tipi tek değil | Satın alma talebi, Satın alma, Fason bayraklarından hiçbiri ya da birden fazlası Evet | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| PO.SUBCON_NO_WO | PurchaseOrderLine | Fason siparişin üretim siparişi yok | Fasonda bağlı üretim siparişi boş ve Fason = Evet | Uyarı | Evet | Mantıksal | Evet |  |
| PO.NO_SUPPLIER | PurchaseOrderLine | Tedarikçi yok | Tedarikçi boş ve Satın alma talebi ≠ Evet | Uyarı | Hayır | Mantıksal | Evet |  |
| PO.NO_DATE | PurchaseOrderLine | İstenen ve teyit tarihi yok | İstenen tarih boş ve Tedarikçi teyit tarihi boş | Uyarı | Evet | Mantıksal | Evet |  |
| PO.PAST_DUE | PurchaseOrderLine | Tarihi geçmiş açık satın alma siparişi | Açık miktar > 0 ve Tedarikçi teyit tarihi (boşsa İstenen tarih) geçmişte | Uyarı | Evet | Mantıksal | Sınıf, aktiflik |  |
| PC.QTY | ProductionConfirmation | Teyit miktarı sıfır ya da negatif | Teyit miktarı ≤ 0 | Hata |  | Mantıksal | Evet |  |
| PC.MATERIAL | ProductionConfirmation | Malzeme üretim siparişininkinden farklı | Malzeme, üretim siparişinin malzemesinden farklı | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | WorkOrder |
| ALL.REF_LOCATION | Hepsi | Lokasyon bulunamadı | Lokasyon kodu Lokasyon tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Location |
| ALL.UOM_CONVERSION | Hepsi | Birim dönüşümü yok | Birim dolu, malzemenin temel biriminden farklı ve dönüşüm yok (malzemeye özel ya da genel, iki yönden biri; K-112) | Hata |  | Tablolar arası | Sınıf, aktiflik | Material, UomConversion |
| UOM.REF_MATERIAL | UomConversion | Malzeme bulunamadı | Malzeme kodu dolu ve Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| PV.REF_MATERIAL | ProductionVersion | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| PV.INACTIVE_MATERIAL | ProductionVersion | Malzeme pasif | Malzeme bulunuyor ama pasif (Aktif = Hayır) | Bilgi |  | Tablolar arası | Sınıf, aktiflik | Material |
| PV.REF_BOM | ProductionVersion | Ürün ağacı bulunamadı | Ürün ağacı kodu Ürün ağacı tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | BOM |
| PV.REF_ROUTE | ProductionVersion | Rota bulunamadı | Rota kodu Rota tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Routing |
| BOM.REF_MATERIAL | BOM | Üretilen malzeme bulunamadı | Üretilen malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| BOM.REF_COMPONENT | BOM | Bileşen bulunamadı | Bileşen kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| BOM.INACTIVE_COMPONENT | BOM | Bileşen pasif | Bileşen bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Material |
| RTG.REF_RESOURCE_GROUP | Routing | Kaynak grubu bulunamadı | Kaynak grubu kodu Kaynak grubu tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| RTG.INACTIVE_RESOURCE_GROUP | Routing | Kaynak grubu pasif | Kaynak grubu bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| REF.REF_MATERIAL | MaterialReference | Benzetilen ürün bulunamadı | Benzetilen ürün kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| REF.REF_REFERENCE_MATERIAL | MaterialReference | Referans ürün bulunamadı | Referans ürün kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| REF.REF_REFERENCE_VERSION | MaterialReference | Referans versiyon bulunamadı | Referans versiyon kodu dolu ve Üretim versiyonu tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | ProductionVersion |
| RG.REF_SUBCONTRACTOR | ResourceGroup | Fasoncu bulunamadı | Fasoncu kodu dolu ve Tedarikçi tablosunda yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Supplier |
| RGM.REF_RESOURCE_GROUP | ResourceGroupMember | Kaynak grubu bulunamadı | Kaynak grubu kodu Kaynak grubu tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| RGM.REF_RESOURCE | ResourceGroupMember | Kaynak bulunamadı | Kaynak kodu Kaynak tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Resource |
| ABS.REF_RESOURCE | EmployeeAbsence | Kaynak bulunamadı | Kaynak kodu Kaynak tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Resource |
| MS.REF_MATERIAL | MaterialSupplier | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| MS.REF_SUPPLIER | MaterialSupplier | Tedarikçi bulunamadı | Tedarikçi kodu Tedarikçi tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Supplier |
| MS.INACTIVE_SUPPLIER | MaterialSupplier | Tedarikçi pasif | Tedarikçi bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Supplier |
| SO.REF_CUSTOMER | SalesOrderLine | Müşteri bulunamadı | Müşteri kodu Müşteri tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Customer |
| SO.INACTIVE_CUSTOMER | SalesOrderLine | Müşteri pasif | Müşteri bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Customer |
| SO.REF_MATERIAL | SalesOrderLine | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| SO.INACTIVE_MATERIAL | SalesOrderLine | Malzeme pasif | Malzeme bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Material |
| SO.REF_PROJECT | SalesOrderLine | Proje bulunamadı | Proje kodu dolu ve Proje tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Project |
| FC.REF_MATERIAL | Forecast | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| FC.INACTIVE_MATERIAL | Forecast | Malzeme pasif | Malzeme bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Material |
| FC.REF_CUSTOMER | Forecast | Müşteri bulunamadı | Müşteri kodu dolu ve Müşteri tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Customer |
| FC.REF_PROJECT | Forecast | Proje bulunamadı | Proje kodu dolu ve Proje tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Project |
| STK.REF_MATERIAL | Stock | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| STK.INACTIVE_MATERIAL | Stock | Malzeme pasif | Malzeme bulunuyor ama pasif (Aktif = Hayır) | Bilgi |  | Tablolar arası | Sınıf, aktiflik | Material |
| STK.REF_PROJECT | Stock | Bağlı proje bulunamadı | Bağlı proje kodu dolu ve Proje tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Project |
| STK.REF_CUSTOMER | Stock | Bağlı müşteri bulunamadı | Bağlı müşteri kodu dolu ve Müşteri tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Customer |
| STK.REF_SALES_ORDER | Stock | Bağlı sipariş bulunamadı | Bağlı sipariş numarası dolu ve Satış siparişi tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | SalesOrderLine |
| BP.REF_MATERIAL | BorrowPayback | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| BP.REF_LENDING_PROJECT | BorrowPayback | Ödünç veren proje bulunamadı | Ödünç veren proje kodu Proje tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Project |
| BP.REF_BORROWING_PROJECT | BorrowPayback | Ödünç alan proje bulunamadı | Ödünç alan proje kodu Proje tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Project |
| WO.REF_MATERIAL | WorkOrder | Üretilen malzeme bulunamadı | Üretilen malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| WO.INACTIVE_MATERIAL | WorkOrder | Üretilen malzeme pasif | Üretilen malzeme bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Material |
| WO.REF_VERSION | WorkOrder | Üretim versiyonu bulunamadı | Üretim versiyonu kodu dolu ve Üretim versiyonu tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | ProductionVersion |
| WO.REF_PROJECT | WorkOrder | Bağlı proje bulunamadı | Bağlı proje kodu dolu ve Proje tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Project |
| WO.REF_CUSTOMER | WorkOrder | Bağlı müşteri bulunamadı | Bağlı müşteri kodu dolu ve Müşteri tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Customer |
| WO.REF_SALES_ORDER | WorkOrder | Bağlı sipariş bulunamadı | Bağlı sipariş numarası dolu ve Satış siparişi tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | SalesOrderLine |
| WO.REF_PARENT_WORK_ORDER | WorkOrder | Orijinal üretim siparişi bulunamadı | Orijinal üretim siparişi numarası dolu ve Üretim siparişi tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | WorkOrder |
| WOC.REF_WORK_ORDER | WorkOrderComponent | Üretim siparişi bulunamadı | Üretim siparişi numarası Üretim siparişi tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | WorkOrder |
| WOC.REF_MATERIAL | WorkOrderComponent | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| WOO.REF_WORK_ORDER | WorkOrderOperation | Üretim siparişi bulunamadı | Üretim siparişi numarası Üretim siparişi tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | WorkOrder |
| WOO.REF_RESOURCE_GROUP | WorkOrderOperation | Kaynak grubu bulunamadı | Kaynak grubu kodu Kaynak grubu tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | ResourceGroup |
| PO.REF_MATERIAL | PurchaseOrderLine | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| PO.INACTIVE_MATERIAL | PurchaseOrderLine | Malzeme pasif | Malzeme bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Material |
| PO.REF_SUPPLIER | PurchaseOrderLine | Tedarikçi bulunamadı | Tedarikçi kodu dolu ve Tedarikçi tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Supplier |
| PO.INACTIVE_SUPPLIER | PurchaseOrderLine | Tedarikçi pasif | Tedarikçi bulunuyor ama pasif (Aktif = Hayır) | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Supplier |
| PO.REF_PROJECT | PurchaseOrderLine | Bağlı proje bulunamadı | Bağlı proje kodu dolu ve Proje tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Project |
| PO.REF_CUSTOMER | PurchaseOrderLine | Bağlı müşteri bulunamadı | Bağlı müşteri kodu dolu ve Müşteri tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Customer |
| PO.REF_SALES_ORDER | PurchaseOrderLine | Bağlı sipariş bulunamadı | Bağlı sipariş numarası dolu ve Satış siparişi tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | SalesOrderLine |
| PO.REF_WORK_ORDER | PurchaseOrderLine | Bağlı üretim siparişi bulunamadı | Bağlı üretim siparişi numarası dolu ve Üretim siparişi tablosunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | WorkOrder |
| PC.REF_WORK_ORDER | ProductionConfirmation | Üretim siparişi bulunamadı | Üretim siparişi numarası Üretim siparişi tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | WorkOrder |
| PC.REF_MATERIAL | ProductionConfirmation | Malzeme bulunamadı | Malzeme kodu Malzeme tablosunda yok | Hata |  | Tablolar arası | Sınıf, aktiflik | Material |
| MAT.NO_VERSION | Material | Üretilen malzemenin aktif versiyonu yok | Tedarik türü = Üretim; aktif (Aktif = Evet) üretim versiyonu ve benzetilen ürün kaydı yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ProductionVersion, MaterialReference (boş olabilir) |
| MAT.NO_SUPPLIER | Material | Satın alınan malzemenin aktif tedarikçisi yok | Tedarik türü = Satın alma; kaydı ve tedarikçisi aktif malzeme tedarikçisi yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | MaterialSupplier, Supplier (boş olabilir) |
| MAT.NO_SUBCONTRACTOR | Material | Fason malzemenin fason tedarikçisi yok | Tedarik türü = Fason; tedarikçisi fasoncu (Fasoncu mu = Evet) ve aktif olan aktif malzeme tedarikçisi yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | MaterialSupplier, Supplier |
| BOM.NO_VERSION | BOM | Ağaç hiçbir versiyonda kullanılmıyor | Ürün ağacı kodu aynı malzemenin hiçbir üretim versiyonunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | ProductionVersion |
| BOM.OPERATION_NOT_IN_ROUTE | BOM | Bileşenin operasyonu rotada yok | Operasyon no dolu ve ağacı kullanan bir versiyonun rotasında bu operasyon yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ProductionVersion, Routing |
| RTG.NO_VERSION | Routing | Rota hiçbir versiyonda kullanılmıyor | Rota kodu hiçbir üretim versiyonunda yok | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | ProductionVersion |
| REF.NO_VERSION | MaterialReference | Referans ürünün aktif versiyonu yok | Referans ürün bulunuyor ve aktif (Aktif = Evet) üretim versiyonu yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | Material, ProductionVersion |
| RG.NO_RESOURCE | ResourceGroup | Kaynak grubunda kaynak yok | Gruba üye kaynak yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroupMember |
| RES.UNUSED | Resource | Kaynak hiçbir grupta yok | Kaynak hiçbir grup eşleşmesinde geçmiyor (K-180) | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ResourceGroupMember (boş olabilir) |
| SUP.NO_MATERIAL | Supplier | Tedarikçi hiçbir malzemeye bağlı değil | Tedarikçi hiçbir malzeme tedarikçisi kaydında yok ve hiçbir kaynak grubunun fasoncusu değil | Bilgi |  | Tablolar arası | Sınıf, aktiflik | MaterialSupplier, ResourceGroup (boş olabilir) |
| SO.NOT_SELLABLE | SalesOrderLine | Malzeme satılabilir değil | Malzemenin Satılabilir alanı Evet değil | Uyarı | Hayır | Tablolar arası | Sınıf, aktiflik | Material |
| WO.NO_STRUCTURE | WorkOrder | Üretim siparişinin versiyonu ve kendi yapısı yok | Üretim versiyonu boş ya da bulunamadı; üretim siparişinin bileşeni ve operasyonu yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | ProductionVersion (boş olabilir), WorkOrderComponent (boş olabilir), WorkOrderOperation (boş olabilir) |
| WOC.OPERATION_NOT_IN_WO | WorkOrderComponent | Bileşenin operasyonu üretim siparişinde yok | Operasyon no dolu, üretim siparişinin operasyonları var ve bu operasyon aralarında yok | Uyarı | Evet | Tablolar arası | Sınıf, aktiflik | WorkOrderOperation |
| PO.SUPPLIER_NOT_LISTED | PurchaseOrderLine | Tedarikçi malzemenin tedarikçilerinde yok | Fason olmayan siparişte tedarikçi bulunuyor ve bu malzemenin malzeme tedarikçisi kayıtlarında yok | Bilgi |  | Tablolar arası | Sınıf, aktiflik | Supplier, MaterialSupplier |

- Müşteri: yalnız ortak kurallar (lokasyondan bağımsızdır; tablolar arası kural yoktur).
- **Uygulama (4.4, K-146):** referans, pasif ebeveyn ve bütünlük kuralları Tablolar arası adımda çalışır; her biri tek `INSERT … SELECT … WHERE [NOT] EXISTS`.

### 04 · Validasyon · Sonuç özeti
<sub>24. Ekranlar ve fonksiyonlar · F04 · A Veri alma · Mockup 1/2</sub>

![04 · Validasyon · Sonuç özeti](mockups/m24f-0351-04-dogrulama-sonuc-ozeti.png)

- **Varlık bazında sayılar:** Yeni, değişen, silinen, hata ve uyarı tek tabloda; durum çipi renkli.
- **Kontrol türü kırılımı:** Yapısal, mantıksal, tablolar arası (referans, pasif ebeveyn ve bütünlük dahil, K-146); sorunun kaynağı anlaşılır.
- **Seviye açıklaması:** Altta tek cümle: hata yüklenmez, uyarı yüklenir.
- **Yeniden valide et:** Kaynakta düzeltme ya da kural değişikliği sonrası tekrar; rapor indirilebilir.
- **Uygulama (3.4):** Ayrı özet ekranı yoktur: sonuç Veri yükleme tablosunda "Validasyon" çipidir (K-134, K-139); kontrol türü kırılımı yok (K-139); yeni, değişen ve silinen sayıları 5.5'te.

### 04 · Validasyon · Varlık detayı
<sub>24. Ekranlar ve fonksiyonlar · F04 · A Veri alma · Mockup 2/2</sub>

![04 · Validasyon · Varlık detayı](mockups/m24f-0352-04-dogrulama-varlik-detayi.png)

- **Çekmece:** Seçilen varlığın bulguları sağdan açılır; sayfa bağlamı kaybolmaz.
- **Satır, kontrol, sorun:** Her bulguda ne, nerede, neden.
- **Yükleme davranışı:** Eşik ve bu tablodaki oran yazılır.
- **Mockup'tan farklar (3.4, K-134, K-139):**
  - Çekmece çipe tıklayınca açılır, başlığı "Validasyon · Malzeme". Üstte son partinin zamanı, yöntemi ve kişisi, güncel kayıt sayısı; altında dört kart: Hatalı satır, Uyarılı satır, Bilgilendirme satırı, Hata oranı (büyük oran, altında küçük "eşik yok" ya da "eşik %0,50"). Kontrol türü kırılımı yok.
  - İki görünüm: "Bulgular" kural bazındadır (Kural, Sınıf çipi, Satır sayısı; ağırdan hafife, çoktan aza); kurala tıklayınca "Kayıtlar" o kurala takılan satırlarla süzülmüş açılır. "Kayıtlar": işlenmiş katmanın satırları, üç seçenekle: Bulgulu satırlar / Kuralla değişenler / Tüm satırlar (K-143); ilk iki kolon Sorun ve Sınıf, sonra kaydın alanları; kuralla değişen hücrede mor köşe ve ipucu. Veri yükleme satır menüsünde "Veriyi gör" çekmeceyi Kayıtlar · Tüm satırlar ile açar.
  - "Hatalı kayıtları indir": Kayıtlar görünümünün Excel'i, Sınıf kolonuyla süzülebilir. "Yeniden valide et": Key user ve üstü.
  - Öneri kolonu ve "Kaynağa git" yok; atla ya da dışarıda bırak seçimi yok (aktarım davranışı 5.2'de eşiğe bağlı).

### 05 · Tam aktarım
<sub>24. Ekranlar ve fonksiyonlar · F05 · A Veri alma · Çalışma prensibi 1/3</sub>

- Staging'in işlenmiş katmanını (veri kuralları uygulanmış, valide edilmiş; K-140) bütün tablolarıyla yeni bir veri versiyonuna almak; değerin kaynağını yazıp türetilmiş alanları hesaplayarak veriyi plana hazır hale getirmek. Ana veri ve işlem verisinin hepsi (K-149). Gece akışının standart yolu.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (gece, doğrulama sonrası) · elle: Key user ve üstü
  - Nereden: Gece akışı · Veri yükleme ekranı 'Tam aktar'
- **01:** Yeni veri versiyonu açılır (DataVersion: tam, kim, ne zaman). Yükleme tek işlem olarak çalışır; ekranlar bitene kadar önceki versiyonu gösterir.
- **02:** Her tablo için işlenmiş katman geçerli tablolara yazılır: yeni kayıt eklenir, değişen kayıt yeni satır olarak versiyonlanır; staging'in güncel hâlinde olmayan kayıt ve `IsActive` = Hayır kayıt core'da kapatılır (silinmiş sayılır, `VersionTo`); fiziksel silme yok. Hata bulunan satır aktarılmaz, core'daki önceki hâli açık kalır (K-149).
- **Kod→Id (K-146):** ilişki kodları docs/03 "İlişki haritası"yla `core` Id'sine çevrilir; ebeveyn tablolar önce aktarılır, aynı veri versiyonunda. Zorunlu ilişkisi çevrilemeyen satır (referans Hatası, `RowStatus` Hatalı) aktarılmaz. İsteğe bağlı bağlantı çevrilemezse satır aktarılır, bağlantı boş yazılır; uyarı veri kalitesinde kalır. `IsActive` = Hayır satırı ve pasif ebeveyne bakan satır aktarılmaz (K-145); haritada pasif sınıfı olmayan isteğe bağlı bağlantıda ebeveyn pasifse bağlantı boş yazılır. `UomConversion` aynı koddaki her lokasyonun malzemesine bağlanır (K-112).
- **GIRDI**
  - Staging'in işlenmiş katmanı (`prc.*`; veri kuralları uygulanmış, `RowStatus`; K-140)
  - Hata eşiği (K-135)
  - Kural izi (`adm.DataRuleEffect`): hangi alanı hangi kural değiştirdi
- **03:** Değerin kaynağı yazılır (K-148): ERP değeri `FieldValueSource.ErpValue`'ya, kaynağı ERP ya da kural (hangi kural, kural izinden). Manuel değerin aktarımda korunması 6.2'de (fonksiyon 12, 13) manuel değer girme ekranıyla birlikte gelir.
- **04:** Veri kuralları aktarımda çalışmaz: staging'de uygulanmıştır (fonksiyon 19, K-140); aktarım işlenmiş katmanı okur.
- **05:** Türetilmiş alanlar hesaplanır: LLC, birim dönüşümleri. Boş alan boş kalır, anlamı BOŞSA kolonundadır (K-138).
- **ÇIKTI**
  - Yeni veri versiyonu (DataVersion + tüm varlıklar için DataVersionEntity)
  - Güncel ana veri ve işlem verisi; FieldValueSource (değer kaynağı)
  - Veri kalitesi uyarıları; veri aktarım geçmişi ve denetim izi kaydı
- **06:** Veri kalitesi kontrolü (20) ayrı iş olarak yeni versiyon üzerinde çalışır; uyarılar listeye düşer (K-174).
- **07:** Versiyon kapatılır (önceki versiyonun geçerliliği biter); gece akışında senaryolar bu versiyonla başlar. Elle yüklemede sonuç bildirimi ve geçmiş kaydı.

### 05 · Tam aktarım · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F05 · A Veri alma · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Ya hep ya hiç: yükleme ortasında hata olursa geri alınır, önceki versiyon geçerli kalır.
  - Manuel değerin aktarımda korunması 6.2'de manuel değer girme ekranıyla birlikte gelir (K-148); hangi alanların elle değiştirilebileceği orada konuşulur.
  - Açık çalışmalar açıldıkları veri versiyonuna bağlı kalır; yayında (76) 'daha yeni veri var' uyarısı alırlar.
  - Hata eşiğini aşan tablo aktarılmaz, önceki versiyon kalır (K-135); veri aktarım raporunda oran ve eşikle tek satır not (K-151).
  - Yükleme sırasında ikinci yükleme ve çekim başlatılamaz.
- **HATA VE ISTISNA**
  - Veritabanı hatası: işlem geri alınır, ana sayfa ve Sistem sağlığı kaydı; ham veri partisi yeniden kullanılabilir.
  - Kural hatası aktarımı etkilemez: kurallar staging'de çalışır, çalışamayan kural "Çalışmadı" olur (K-141).
  - Süre aşımı (parametre, öneri 30 dk): işlem geri alınır, destek paketi için log.
  - Yükleme sonrası veri kalitesi kontrolü çökerse yükleme geçerli kalır; "Veri kalitesi" işi Hatalı olur, Sistem sağlığına düşer (K-174).
- **ETKISI VE TETIKLENENLER**
  - Gece akışında senaryolar (40) başlar.
  - Açık çalışmalarda 'yeni veri var' bildirimi.
  - Veri kalitesi listesi ve ana sayfa 'dünden bugüne' güncellenir.
  - Ana veri ekranları yeni versiyonu gösterir; veri aktarım geçmişi ve denetim izi.
- **ÖRNEK:** Parti #1187 → v232: 9 varlık, 90 yeni, 1.158 değişen, 15 silinen; Rota'da 3 satır aktarılmadı (Hata; önceki hâlleri açık). Kuralla değişen 14 kaydın kaynağı "kural" yazıldı, veri kalitesi 3 yeni uyarı üretti. Süre 2 dk 48 sn.

- **Uygulama (5.2, K-149, K-153):** iş "Aktarım" (kanal Veri işleme), Veri yükleme ekranında "Tam aktar": onay penceresi ("n tablo aktarılacak") tablo başına güncel satır, Hatalı ve aktarılmayacak tabloları (veri gelmedi, eşik) notuyla gösterir. Sonuç penceresi tablo başına Yeni, Güncellenen, Silinen, Aktarılmayan ve not (K-154). Veri yükleme tablosunda tablo başına Toplam satır, Hatalı, Uyarılı, Bilgi. Kimlik, kapatma, Smartchain'de tanımlanan kolonlar, Lokasyon, Birim ve değerin kaynağı K-153'te. 5.5'e kalanlar: son aktarım zamanı, aktarılmamış yeni veri, sağ paneller.

### 05 · Tam aktarım · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F05 · A Veri alma · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Geçerli değer ve kaynağı:** FieldValueSource Her alan için kaynak (ERP ya da hangi kural) yazılır, K-148; manuel değer 6.2
- **Kural sonuçları:** DataRuleEffect Kurallar staging'de çalışır (K-140); aktarım kural izini okur
- **En alt seviye kodu (LLC):** Material Ürün ağacı değiştiyse yeniden hesaplanır
- **Türetilmiş alanlar:** Birim dönüşümü Yeni ve değişen kayıtlar için
- **Veri kalitesi uyarıları:** Veri kalitesi listesi Yeni versiyon üzerinde yeniden değerlendirilir: var olan uyarı devam eder, sorunu kalkan uyarı (yok sayılmış olsa da) silinir, yok sayılan uyarının kaydı değiştiyse yeniden Açık olur (K-174)
- **Dünden bugüne farkı:** Ana sayfa Önceki versiyonla karşılaştırma
- **Plan:** Senaryolar · çalışmalar Otomatik değil: gece senaryoları yeni versiyonla çalışır, açık çalışma eski versiyonda kalır

### 05 · Tam aktarım · Onay
<sub>24. Ekranlar ve fonksiyonlar · F05 · A Veri alma · Mockup 1/3</sub>

![05 · Tam aktarım · Onay](mockups/m24f-0356-05-tam-yukleme-onay.png)

- **Ne olacak:** Varlık bazında yeni, değişen, silinen ve atlanan sayıları onaydan önce görünür.
- **Hatalı satır kararı:** Doğrulamadan gelen davranış seçimi burada da değiştirilebilir.
- **Yan etki uyarısı:** Açık çalışmaların eski versiyonda kalacağı kırmızı kutuda yazar.
- **Otomatik adımlar:** Kalite kontrolünün yükleme sonunda çalışacağı belirtilir; kurallar staging'de uygulanmıştır (K-140).

### 05 · Tam aktarım · Aktarılıyor
<sub>24. Ekranlar ve fonksiyonlar · F05 · A Veri alma · Mockup 2/3</sub>

![05 · Tam aktarım · Aktarılıyor](mockups/m24f-0357-05-tam-yukleme-yukleniyor.png)

- **Adım adım ilerleme:** Versiyon açma, tablolar, değerin kaynağı, türetilmiş alanlar, kalite, kapatma.
- **Arka planda devam:** Pencere kapatılsa da iş sürer; üstteki şerit durumu gösterir.
- **Güvence:** Hata olursa v231'in geçerli kalacağı yazılır.
- **Süre tahmini:** Önceki yüklemelerden tahmin; kullanıcı beklemeyi planlar.

### 05 · Tam aktarım · Sonuç
<sub>24. Ekranlar ve fonksiyonlar · F05 · A Veri alma · Mockup 3/3</sub>

![05 · Tam aktarım · Sonuç](mockups/m24f-0358-05-tam-yukleme-sonuc.png)

- **Bildirim:** Yeşil bildirim: versiyon, varlık sayısı, süre; yan etki tek satırda.
- **Bağlam güncellendi:** Alt başlıkta geçerli versiyon v232 oldu.
- **Sonraki adım:** Veri kalitesine git ve v231 ile farkı gör bağlantıları.
- **Geçmiş kaydı:** Veri aktarım geçmişine elle aktarım satırı eklendi.

### 06 · Kısmi aktarım
<sub>24. Ekranlar ve fonksiyonlar · F06 · A Veri alma · Çalışma prensibi 1/3</sub>

- Yalnız seçilen işlem verisi gruplarını yeni veri versiyonuna almak; ana veri aktarılmaz, seçilmeyen gruplar core'da olduğu gibi kalır (K-150). Gruplar: **Talep** (Satış siparişi, Tahmin, Proje), **Stok** (Stok, Ödünç ve geri ödeme), **Üretim** (Üretim siparişi, Üretim siparişi bileşeni, Üretim siparişi operasyonu, Üretim gerçekleşmesi), **Satın alma** (Satın alma siparişi), **İzin** (Çalışan izni). Proje katalogda Ana veridir, kısmi aktarımda istisna olarak Talep grubuyla gelir. Gün içi talep, stok ve üretim tazelemesinin yolu.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · sistem (zamanlanmış iş adımı; zamanlanmış işleri kurulumda System owner tanımlar, hangi grupların aktarılacağı zamanlanmış iş tanımında seçilir, 5.6)
  - Nereden: Veri yükleme ekranı · grup seçimi + 'Seçilenleri yükle' · zamanlanmış iş (ör. öğlen Talep ve Stok)
- **01:** Kullanıcı ya da zamanlanmış iş tanımı grupları seçer. Bağımlılık önerisi yoktur: bağlı olduğu ana veri core'da olmayan satır aktarılmaz, veri aktarım raporunda "ana verisi aktarılmadı" olarak sayılır, bir sonraki tam aktarımda girer (K-150).
- **02:** Onay penceresinde seçilen grupların tabloları ve sayıları, 'seçilmeyen gruplar ve ana veri v231 değerlerini korur' bilgisi gösterilir.
- **GIRDI**
  - Staging'in işlenmiş katmanı ve grup seçimi
  - İlişki haritası (docs/03, K-146): satırın baktığı ana veri core'da var mı
  - Hata eşiği, kural izi (05 ile aynı)
- **03:** Yeni veri versiyonu 'kısmi' olarak açılır; DataVersionEntity'ye aktarılan varlıklar yazılır.
- **04:** Seçilen grupların tabloları 05'teki adımlarla yazılır (yeni, değişen; güncel hâlde olmayan ve `IsActive` = Hayır kayıt kapatılır; değerin kaynağı).
- **05:** Türetilmiş alanlar yalnız aktarılan tablolarda ve onlara bağlı alanlarda hesaplanır; veri kalitesi kontrolü aynı kapsamda (kapsamdaki tablolar ve onları okuyan kurallar; önem bütün uyarılarda yeniden hesaplanır, K-174). Veri kuralları staging'de uygulanmıştır (K-140).
- **ÇIKTI**
  - Kısmi veri versiyonu (DataVersion.LoadType = kısmi, DataVersionEntity)
  - Seçilen gruplarda güncel veri ve değer kaynağı; ana verisi aktarılmadığı için bekleyen satır sayısı (K-151)
  - Kapsam dahilinde veri kalitesi uyarıları; veri aktarım geçmişi kaydı
- **06:** Versiyon kapatılır; seçilmeyen gruplar ve ana veri önceki satırları taşır. Sonuç bildirimi, geçmiş ve denetim izi kaydı.

### 06 · Kısmi aktarım · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F06 · A Veri alma · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Yalnız işlem verisi grupları aktarılır; ana veri (malzeme, ağaç, rota, kaynak, tedarikçi, müşteri…) yalnız tam aktarımda gelir (K-149, K-150). Satırın baktığı ana veri core'da yoksa satır aktarılmaz, raporda bekleyen satır sayısı olarak görünür.
  - Kısmi aktarım da tam aktarım gibi ya hep ya hiç çalışır.
  - Seçilmeyen grupların verisi staging'de kalır; sonraki kısmi ya da tam aktarımda girer.
  - Kısmi aktarım zamanlanmış bir zamanlanmış iş adımı olabilir (ör. öğlen Talep ve Stok); gruplar zamanlanmış iş tanımında seçilir (5.6). Hata eşiği aşılan tablo kısmi aktarımda da aktarılmaz (K-135).
- **HATA VE ISTISNA**
  - Ana verisi core'da olmayan satır: aktarılmaz, raporda "ana verisi aktarılmadı" sayısı (K-151).
  - Yükleme hatası: geri alınır, önceki versiyon geçerli.
  - Seçilen grubun staging'de yüklenmemiş yeni verisi yoksa onayda yazılır ("yeni veri yok").
- **ETKISI VE TETIKLENENLER**
  - Açık çalışmalara 'yeni veri var' bildirimi (seçime bağlı).
  - Veri kalitesi listesi kapsam dahilinde güncellenir.
  - Ana sayfa 'dünden bugüne' ve ana veri ekranları.
- **ÖRNEK:** Öğlen akışı Talep ve Stok gruplarını aktarır: Satış siparişi, Tahmin, Proje, Stok, Ödünç ve geri ödeme. Yeni bir malzeme koduna bakan 2 sipariş satırı aktarılmaz (malzeme gece tam aktarımda gelecek), raporda "ana verisi aktarılmadı · 2". v232 kısmi: 5 tablo yeni, öteki tablolar v231'den. 38 sn.

- **Uygulama (5.3, K-155):** Veri yükleme ekranında "Kısmi aktar": pencerede grup seçimi (hiçbiri seçili açılır), seçilen grupların tabloları güncel satır, Hatalı ve notuyla; başlatılamıyorsa nedeni. Sonuç "Veri aktarım raporu" (tam aktarımla aynı pencere). Bağlı ana verisi mevcut veride olmayan satırın mevcut hâli kalır, notu "bekliyor". Gelen veride pasif ama mevcut veride aktif ana veriye bakan satır aktarılır.

### 06 · Kısmi aktarım · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F06 · A Veri alma · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Geçerli değer ve kaynağı:** FieldValueSource Yalnız aktarılan varlıkların alanları
- **Kural sonuçları:** DataRuleEffect Kurallar staging'de çalışır (K-140); aktarılan tablolarda kural izi okunur
- **Çapraz referanslar:** Stok → Malzeme, Sipariş → Müşteri / Proje Yüklenen satırın ana verisi core'da aranır (ilişki haritası, K-146); yoksa satır bekler
- **LLC:** Material Kısmi aktarımda hesaplanmaz (ana veri aktarılmaz)
- **Veri kalitesi uyarıları:** Veri kalitesi listesi Yüklenen varlıklar için; diğerleri olduğu gibi kalır
- **Plan:** Çalışmalar Otomatik değil; kullanıcı çalışmada 'yeniden hesapla' der

### 06 · Kısmi aktarım · Seçim ve bağımlılık
<sub>24. Ekranlar ve fonksiyonlar · F06 · A Veri alma · Mockup 1/3</sub>

![06 · Kısmi aktarım · Seçim ve bağımlılık](mockups/m24f-0362-06-kismi-yukleme-secim-ve-bagimlilik.png)

- **Mockup eski hâl:** varlık seçimi ve bağımlılık önerisi gösterir; geçerli kural K-150'dir (grup seçimi, öneri yok).
- **Grup seçimi:** Talep, Stok, Üretim, Satın alma, İzin; buton etiketi seçilen grup sayısını gösterir.
- **Korunanlar:** Seçilmeyen grupların ve ana verinin önceki versiyondan geleceği açıkça yazar.

### 06 · Kısmi aktarım · Onay
<sub>24. Ekranlar ve fonksiyonlar · F06 · A Veri alma · Mockup 2/3</sub>

![06 · Kısmi aktarım · Onay](mockups/m24f-0363-06-kismi-yukleme-onay.png)

- **Kapsam:** Yüklenecek gruplar, tabloları ve sayıları; kısmi versiyonun ne olduğu bir cümleyle (K-150).
- **Kalite kapsamı:** Yalnız aktarılan gruplarda çalışacağı belirtilir.
- **Bildirim seçeneği:** Açık çalışmalara haber verme kullanıcının elinde.
- **Süre:** Kısmi aktarım kısa sürer; tahmin yazılır.

### 06 · Kısmi aktarım · Sonuç
<sub>24. Ekranlar ve fonksiyonlar · F06 · A Veri alma · Mockup 3/3</sub>

![06 · Kısmi aktarım · Sonuç](mockups/m24f-0364-06-kismi-yukleme-sonuc.png)

- **Versiyon listesi:** v232 kısmi, hangi gruplar, kim; önceki versiyonlar altında.
- **Bağlam:** Alt başlıkta 'v232 (kısmi)'; kullanıcı kısmi olduğunu hep görür.
- **Bildirim:** Yeşil bildirimde varlıklar ve v231'den taşınan sayısı.
- **Açıklama:** Kısmi versiyonun taşıma mantığı kartın altında tek cümle.

### 07 · Veri versiyonlama
<sub>24. Ekranlar ve fonksiyonlar · F07 · A Veri alma · Çalışma prensibi 1/2</sub>

- Her aktarımın dondurulmuş, karşılaştırılabilir bir veri kesiti oluşturması; her plan hesabının hangi veriyle yapıldığının bilinmesi ve onaylı planların verisinin hep saklanması.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (aktarım içinde otomatik) · görüntüleme ve fark: Key user ve üstü · sabitleme: Admin ve üstü
  - Nereden: Tam ve kısmi aktarım (05 / 06) içinde · Veri yükleme ekranı 'Versiyonlar' çekmecesi
- **01:** Aktarımda DataVersion satırı açılır: tür (tam / kısmi), kim, zaman; DataVersionEntity ile aktarılan tablolar ve sayıları (K-151, K-153).
- **02:** Geçerli tablolarda kayıtlar satır bazında versiyonlanır (VersionFrom / VersionTo): değişen kayıt aynı Id ile yeni satır olur, eskisinin VersionTo'su yeni versiyon − 1 olur (aralık kapsayıcı); değişmeyen kayda dokunulmaz; silinen kayıt kapanır, fiziksel silinmez (K-153).
- **GIRDI**
  - Aktarım (tam / kısmi) ve aktarılan varlıklar
  - Saklama ayarı (SystemSetting: sıkıştırma süresi, öneri 90 gün)
  - Onaylı plan bağları (PlanVersion → PlanRun → DataVersion)
- **03:** Plan hesapları (PlanRun) DataVersionId ile bağlanır; onaylı plan yayınlanınca bağlı versiyon otomatik 'sabit' olur.
- **04:** Ekranlar geçerli versiyonu okur; geçmiş versiyon salt okunur açılabilir, iki versiyon arasında varlık ve satır bazında fark alınır.
- **05:** Saklama: onaylıya bağlı ve sabitlenmiş versiyonlar hep kalır; diğerleri süre sonunda satır detayı sıkıştırılarak özet bilgiye indirgenir.
- **ÇIKTI**
  - DataVersion / DataVersionEntity kayıtları; satır versiyonları
  - Versiyon listesi ve fark raporu (varlık ve satır bazında, Excel'e aktarılabilir)
  - Çalışma ve plan ekranlarında 'veri versiyonu' bağlam bilgisi
- **06:** Versiyon bilgisi çalışma, yayın ve rapor ekranlarında bağlam olarak gösterilir.

### 07 · Veri versiyonlama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F07 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Versiyon değiştirilemez; yalnız yeni yükleme yeni versiyon açar.
  - Onaylı plana bağlı versiyon silinmez ve sıkıştırılmaz.
  - Kısmi versiyonda aktarılmayan varlıklar önceki versiyonun satırlarını işaret eder; kopyalanmaz.
  - Çalışma açıldığı versiyonda kalır; versiyon değiştirmek için çalışma yeniden açılır (öneri: 'çalışmayı yeni veriyle yenile' sonraki faz).
  - Elle sabitleme Admin ve üstü; sabit versiyon elle çözülebilir (onaylıya bağlı değilse).
- **HATA VE ISTISNA**
  - Yükleme çökerse açık kalan versiyon 'tamamlanmadı' işaretlenir, geçerli sayılmaz; bir sonraki yükleme temizler.
  - Fark raporu büyükse (> 50.000 satır) özet gösterilir, detay Excel'e alınır.
  - Sıkıştırma işi hata verirse versiyon olduğu gibi kalır, Sistem sağlığına düşer.
- **ETKISI VE TETIKLENENLER**
  - Ana sayfa 'dünden bugüne' karşılaştırması.
  - Yayın kontrolleri: 'daha yeni veri var'.
  - Raporlarda veri versiyonu bilgisi.
  - Disk kullanımı: Sistem sağlığında versiyon sayısı ve boyut.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; versiyon kaydı yazılır. Fark raporu istek üzerine hesaplanır.
- **ÖRNEK:** v231 (tam, gece) onaylı plan v14'e bağlı → sabit. v232 (kısmi, Stok + sipariş) gün içi. v228 hiçbir plana bağlı değil → 90 gün sonra özet bilgiye iner.

### 07 · Veri versiyonlama · Versiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · F07 · A Veri alma · Mockup 1/2</sub>

![07 · Veri versiyonlama · Versiyon listesi](mockups/m24f-0367-07-veri-versiyonlama-versiyon-listesi.png)

- **Liste:** Versiyon, tür, varlıklar, kim, kimin kullandığı ve saklama durumu.
- **Sabit versiyon:** Onaylı plana bağlı versiyon 'sabit' etiketli; silinemeyeceği yazar.
- **Aksiyonlar:** Fark gör, salt okunur aç, sabitle; yetki yoksa pasif.
- **Saklama kuralı:** Bilgi kutusunda 90 gün kuralı ve kimin değiştirebileceği.

### 07 · Veri versiyonlama · Versiyon farkı
<sub>24. Ekranlar ve fonksiyonlar · F07 · A Veri alma · Mockup 2/2</sub>

![07 · Veri versiyonlama · Versiyon farkı](mockups/m24f-0368-07-veri-versiyonlama-versiyon-farki.png)

- **Varlık bazında fark:** Yeni, değişen, silinen sayıları ve örnek farklar; satıra inilir.
- **Taşınan varlıklar:** Kısmi versiyonda değişmeyen varlıklar 'taşındı' olarak görünür.
- **Plan etkisi:** Farkın plana olası etkisi tahmini olarak; hesap için çalışma gerekir.
- **Excel'e aktar:** Fark raporu indirilebilir; End user da görebilir.

### 08 · Veri aktarım geçmişi
<sub>24. Ekranlar ve fonksiyonlar · F08 · A Veri alma · Çalışma prensibi 1/2</sub>

- Çekim, Excel yüklemesi, validasyon, tam ve kısmi aktarımların kim, ne zaman, hangi varlıklar, hangi sonuçla yapıldığını izlenebilir tutmak; sorun olduğunda geriye bakabilmek.
- **Uygulama (5.4, K-156):** geçmiş yalnız aktarımları (Tam / Kısmi) listeler; çekim ve Excel partileri Veri yükleme tablosunda ve validasyon çekmecesindedir. Veri yükleme üst şeridinde "Veri aktarım geçmişi" düğmesi, sağdan çekmece: ortak tablo, en yeni üstte, varsayılan filtre yok; tarih, tür ve gruplar, başlatan, veri, süre, durum (Bitti / Hata), toplam yeni, güncellenen, silinen, aktarılmayan. Satıra tıklayınca Veri aktarım raporu penceresi; rapor Excel'e aktarılır. Hatayla biten aktarımda raporda hata metni. Aşağıdaki çekim, Excel, filtre varsayılanı (son 7 gün), hata raporu, ham veri ve versiyon farkı bağlantıları bu adımda yoktur.
- **Veri aktarım raporu (5.4, K-151):** tablo başına yalnız özet sayılar: yeni, değişen, kapatılan, aktarılmayan; satır satır liste ve neden listesi yok (ayrıntı validasyon çekmecesinde). İki tek satır not: eşik aşıldığı için tablo aktarılmadı (oran ve eşikle); kısmi aktarımda ana verisi aktarılmadığı için bekleyen satır sayısı. Her tablonun son aktarım zamanı (tam / kısmi) ve staging'de aktarılmamış yeni veri olup olmadığı. Özet kayıtlar temizlikte silinmez (09).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Görüntüleme: Key user ve üstü (End user görmez) · dışa aktarma: aynı
  - Nereden: Veri yükleme ekranı 'Veri aktarım geçmişi' kartı → tam liste · Sistem sağlığı bağlantısı
- **01:** Liste zaman sırasına göre açılır; her satırda tür (çekim, Excel, tam, kısmi), kullanıcı, varlıklar, satır ve hata sayısı, süre, oluşan versiyon ve sonuç.
- **02:** Filtreler satırları daraltır; varsayılan son 7 gün.
- **03:** Satır seçilince detay çekmecesi: varlık bazında sayılar, süreler, çalışan kurallar, hata raporu bağlantısı.
- **GIRDI**
  - ImportBatch ve DataVersion kayıtları
  - İş kuyruğu (Job) süre ve hata bilgileri
  - Filtreler: tarih aralığı, tür, kullanıcı, sonuç
- **04:** Çekmeceden hata raporu, ham veri (saklama süresi içindeyse) ve versiyon farkı açılır.
- **05:** Liste Excel'e aktarılabilir.
- **ÇIKTI**
  - Geçmiş listesi ve detay görünümü
  - Hata raporu (xlsx) ve ham veri görünümü bağlantıları
  - Excel dışa aktarımı

### 08 · Veri aktarım geçmişi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F08 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Geçmiş kaydı silinmez; ham veri silinse de kayıt ve sayıları kalır.
  - Gece ve elle işlemler aynı listede, tür etiketiyle ayrılır.
  - End user veri yükleme alanını görmez.
- **HATA VE ISTISNA**
  - Ham veri temizlenmişse 'Ham veriyi gör' pasif, açıklaması yazar.
  - Hata raporu üretilemezse bildirim; satır listesi çekmecede yine görünür.
- **ETKISI VE TETIKLENENLER**
  - Yok; salt okunur görünüm.
  - Denetim izi: dışa aktarma kaydı.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez.

### 08 · Veri aktarım geçmişi · Liste ve filtre
<sub>24. Ekranlar ve fonksiyonlar · F08 · A Veri alma · Mockup 1/2</sub>

![08 · Veri aktarım geçmişi · Liste ve filtre](mockups/m24f-0371-08-yukleme-gecmisi-liste-ve-filtre.png)

- **Tek liste:** Çekim, Excel ön kontrolü, tam ve kısmi aktarım aynı akışta; tür etiketi ayırır.
- **Sonuç çipi:** Tamam, uyarılı, hata; uyarının nedeni çipte kısa yazar.
- **Filtreler:** Tarih, tür, kullanıcı, sonuç; varsayılan son 7 gün.
- **Versiyon bağlantısı:** Yüklemenin oluşturduğu versiyon sütunda; tıklayınca versiyon listesi.

### 08 · Veri aktarım geçmişi · Yükleme detayı
<sub>24. Ekranlar ve fonksiyonlar · F08 · A Veri alma · Mockup 2/2</sub>

![08 · Veri aktarım geçmişi · Yükleme detayı](mockups/m24f-0372-08-yukleme-gecmisi-yukleme-detayi.png)

- **Çekmece:** Varlık bazında satır, yeni, değişen, silinen, hata ve süre.
- **Zaman çizgisi:** Çekim, doğrulama ve yükleme saatleri tek satırda.
- **Bağlantılar:** Hata raporu, ham veri, versiyon farkı; ham veri süresi dolmuşsa pasif.
- **Saklama bilgisi:** Ham verinin ne zaman silineceği altta yazar.

### 09 · Ham veri temizliği
<sub>24. Ekranlar ve fonksiyonlar · F09 · A Veri alma · Çalışma prensibi 1/2</sub>

- Ham veri tablolarındaki eski partileri düzenli silerek disk alanını korumak; geçmiş kaydını ve versiyonlanmış veriyi etkilemeden.
- **Uygulama (5.4, K-156):** saklama süresi `RawDataRetentionDays` (1–30 gün) Sistem ayarları'nda System owner girer; varsayılan yok, boşsa temizlik çalışmaz. Yalnız System owner başlatır: Veri aktarım geçmişi çekmecesinde "Ham veri temizliği"; onay penceresinde silinecek parti, satır ve dosya sayısı. Admin ve Key user son temizliğin sonucunu görür. Silinen: yaşı süreyi geçen partilerin güncel olmayan ham satırları, ön kontrol bulguları ve Excel dosyaları; terk edilen "Ön kontrol" partisi (durumu "Vazgeçildi"). Her varlığın son başarılı partisini koruma kuralı kalkar (güncel hâl zaten kalır, K-133). Sonuç iş sonucunda, bildirimde ve denetim izinde; zamanlama, Entegrasyon ekranındaki satır ve Sistem sağlığı 5.6'da.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (zamanlanmış, 5.6) · ayar ve 'Şimdi çalıştır': System owner · sonucu görme: Admin ve Key user
  - Nereden: Entegrasyon ve zamanlanmış işler ekranı · 'Ham veri temizliği' satırı
- **01:** İş kuyruğuna temizlik işi düşer (gece kanalı, düşük öncelik); gece akışıyla çakışırsa akış bitene kadar bekler.
- **02:** Yaşı saklama süresini geçen partiler bulunur; staging'in güncel satırları silinmez (K-133).
- **GIRDI**
  - Saklama süresi (SystemSetting `RawDataRetentionDays`; varsayılan yok, boşsa temizlik çalışmaz)
  - ImportBatch kayıtları (parti yaşı, varlık, durum)
  - Zamanlama
- **03:** Seçilen partilerin stg.* satırları ve ekli Excel dosyaları silinir; ImportBatch kaydı 'ham veri silindi' işaretlenir, sayıları kalır. Veri aktarım raporunun özet kayıtları silinmez, yalnız ayrıntı verisi silinir (K-151); staging'in güncel satırı silinmez (K-133).
- **04:** Silinen boyut ve parti sayısı Sistem sağlığına yazılır.
- **05:** Hata olursa iş sonraki hafta yeniden dener; log tutulur.
- **ÇIKTI**
  - Boşalan disk alanı; Sistem sağlığında temizlik kaydı
  - ImportBatch üzerinde 'ham veri silindi' işareti

### 09 · Ham veri temizliği · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F09 · A Veri alma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Geçmiş kayıtları, veri versiyonları ve geçerli tablolar hiç etkilenmez.
  - Saklama süresi System owner ayarıdır; 1–30 gün, varsayılan yok (K-156).
  - Dünden bugüne karşılaştırmasının "dün" hâlini oluşturan satırlar, partisi eski olsa da silinmez; yeni günün verisi gelince bir sonraki temizlikte silinir (K-160).
- **HATA VE ISTISNA**
  - Silme sırasında kilit çakışması: iş bekler ve tekrar dener; 3 denemede olmazsa Sistem sağlığına hata.
  - Disk doluysa temizlik yine de çalışır; yükleme ve çekim için eşik uyarısı ayrı (94).
- **ETKISI VE TETIKLENENLER**
  - Veri aktarım geçmişinde 'Ham veriyi gör' pasifleşir.
  - Sistem sağlığı disk metriği güncellenir.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez.

### 09 · Ham veri temizliği · Zamanlanmış iş ayarı
<sub>24. Ekranlar ve fonksiyonlar · F09 · A Veri alma · Mockup 1/1</sub>

![09 · Ham veri temizliği · Zamanlanmış iş ayarı](mockups/m24f-0375-09-ham-veri-temizligi-zamanlanmis-is-ayari.png)

- **Entegrasyon ekranında:** Temizlik, diğer zamanlanmış işlerle aynı listede; çekmeceden ayarlanır.
- **Kurallar görünür:** Ne silinir, ne kalır; kullanıcı güvenle bırakır.
- **Son çalışma:** Ne zaman, ne kadar silindi; sorun varsa burada görünür.
- **Şimdi çalıştır:** Disk sıkışınca elle tetikleme; aç / kapat anahtarı.

### B · Ana veri ve veri kuralları
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- **10 · Ana veri görüntüleme:** Kaynak, malzeme, ürün ağacı, rota, tedarikçi, müşteri, proje, takvim ve vardiya ana verisini tek düzende, arama ve filtreyle görüntülemek; her değeri kaynağıyla birlikte göstermek.
- **11 · Değerin kaynağını gösterme:** Her alanın geçerli değerinin nereden geldiğini (ERP, kural, elle) ve ezilmiş değerleri göstermek; kullanıcı veriye güvenirken neyin kimin kararı olduğunu bilir.
- **12 · Manuel değer girme:** ERP'de olmayan ya da hatalı bir değeri kullanıcının eliyle düzeltmesi; alanın sözlük ayarına göre ERP ve kuralı ezerek ya da ezmeyerek, izlenebilir ve geri alınabilir biçimde.
- **13 · Manuel değeri kaldırma:** Elle girilmiş bir değeri kaldırıp alanı öncelik sırasındaki bir sonraki kaynağa (kural ya da ERP) geri döndürmek; iz bırakarak ve geri alınabilir biçimde.
- **14 · Değişiklik geçmişi:** Bir kaydın alanlarının zaman içinde nasıl değiştiğini tek zaman çizgisinde göstermek: elle girişler, kural sonuçları ve ERP yüklemeleri; kim, ne zaman, eski ve yeni değer.
- **15 · Excel ile toplu düzeltme (öneri):** Çok sayıda kaydı tek tek düzeltmek yerine filtrelenmiş listeyi Excel'e alıp düzeltmek ve değişen hücreleri manuel değer olarak geri yüklemek; aynı izlenebilirlik ve geri alma ile.
- **16 · Veri kuralı tanımlama:** ERP'den gelmeyen ya da ham değerden türeyen alanları kod bilmeden yazılan koşul–sonuç kurallarıyla tamamlamak; kurallar her partide staging'in işlenmiş katmanında çalışır (K-140, K-141).
- **17 · Kural önizleme:** Faz 1 dışı (K-142). Bir kuralı kaydetmeden önce geçerli veri üzerinde deneyip hangi kayıtların nasıl değişeceğini, hangilerinin ERP ya da manuel değer nedeniyle atlanacağını göstermek; yanlış kuralın veriyi bozmasını önlemek.
- **18 · Kural sıralama ve aç / kapa:** Tablonun kurallarının çalışma sırasını belirlemek ve bir kuralı silmeden kapatmak; sonraki kural öncekinin sonucunu görür, aynı alanda sonuncu kazanır (K-141).
- **19 · Kural uygulama:** Tablonun aktif kurallarını sırayla staging'in işlenmiş katmanında çalıştırmak; ham veri değişmez, her çalıştırma ham veriden başlar (K-140).
- **20 · Veri kalitesi kontrolü:** Ana veri ve işlem verisini plan için gerekli tutarlılık kontrollerinden geçirip önem sırasıyla uyarı listesi üretmek; önceki listeyle karşılaştırıp neyin yeni, neyin kapandığını göstermek.
- **21 · Kalite düzeltme aksiyonu:** Veri kalitesi uyarısından doğrudan düzeltmeye geçmek: kayda gidip elle düzeltmek, önerilen kuralı uygulamak, uyarıyı gerekçeyle 'bilerek böyle' kapatmak ya da kişiye atamak; tek tek ya da toplu.
- **99 · Malzeme blokajı:** Malzeme için belli tarihlerde yeni tedarik planı (üretim, satın alma ya da ikisi) çıkarılmasını durdurmak (K-193).
- **100 · Validasyon kuralı tanımlama:** Staging'deki veride hangi durumun Hata, Uyarı ya da Bilgi olacağını tablo başına tanımlamak; hazır kuralların sınıfını değiştirmek ya da kapatmak, kullanıcı kuralı eklemek, hata eşiğini girmek (K-136).
- **101 · Dünden bugüne:** Ham veride tablo başına son veri ile önceki günün son verisini karşılaştırmak: satır sayısı değişimi, yeni gelen, gelmeyen ve güncellenen kayıtlar (K-159, K-160).
- **102 · İşlem verisi görüntüleme:** Satış siparişi, tahmin, proje, stok, ödünç, üretim siparişi, satın alma siparişi ve çalışan izni verisini Ana veri'nin düzeninde, salt okunur görüntülemek (K-169).
- **103 · Model kısıtları:** Kaynak grubunun kısıtsız kapasite çarpanını ve hedef doluluğunu senaryo bazında yönetmek (Baz + fark); değer hücreye yazılır, yalnız kritik gruplarda uygulanır (7.10, K-189).

### 10 · Ana veri görüntüleme
<sub>24. Ekranlar ve fonksiyonlar · F10 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Kaynak, malzeme, ürün ağacı, rota, tedarikçi, müşteri, proje, takvim ve vardiya ana verisini tek düzende, arama ve filtreyle görüntülemek; her değeri kaynağıyla birlikte göstermek.

- **Uygulama (6.1, K-168, K-169):** uygulandı. Yalnız aktarılan veri, salt okunur; sekmeler Malzeme · Ürün ağacı ve rota · Kaynak · Tedarikçi ve müşteri · Lokasyon ve birim (Proje İşlem verisi'nde, 102), çok tablolu sekmede araç çubuğunun başında tablo seçimi. Tablo tam genişlik ("liste solda, detay sağda" yerine); detay kartı yok. Takvim Kapasite yönetimi'nde (7.9, K-167). Standart görünümde aktarılan bütün alanlar açık, sığmayan kolonlarda tablo yana kayar; Aktif filtresi yok, Aktif kolonu gizli (Lokasyon'da açık) (K-169).
- **Uygulama (7.5, K-180):** planlama birimi kaynak grubudur. Kaynak sekmesi: Kaynak · Kaynak grubu · Kaynak grup eşleşmesi. Kaynak'ta kimlik, ham tip (yalnız bilgi), üretim yeri, kalan fazla mesai ve geçici kapasite alanları (salt okunur; 7.9'da kalkar); tip bayrakları, Kritik, Kapasite birimi ve Fasoncu Kaynak grubu'nda. Kaynak grup eşleşmesi tarihsizdir, ek alan taşır. Rota ve Üretim siparişi operasyonu'nda kaynak kolonu yoktur, Kaynak grubu zorunludur; tüketimler grubun kapasite biriminin ondalığıyla. İlişkili kayıtlar: Kaynak → Kaynak grup eşleşmesi; Kaynak grubu → Kaynak grup eşleşmesi, Rota, Üretim siparişi operasyonu; Tedarikçi → Malzeme tedarikçisi, Fason kaynak grubu. Vardiya kavramı kalktı.
- **İlişkili alanlar (7.6, K-182; uygulandı):** her tabloda, satırın bağlı olduğu kaydın alanları Alanlar panelinden kolon olarak eklenebilir (ör. Kaynak grup eşleşmesinde "Kaynak grubu · Kritik"); salt okunur, veri kopyalanmaz. Kayıt kartındaki "İlişkili kayıtlar" (K-173) ayrı özelliktir: orada çok karşılıklı ilişkiler tablo olarak açılır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Tüm roller görüntüler (End user salt okunur) · düzenleme butonları Key user ve üstünde
  - Nereden: Ana veri ekranı (menü · Veri) · uyarı ve plan ekranlarından 'kaynağa git' bağlantıları
- **01:** Sekme seçilir (varsayılan Kaynak); liste geçerli veri versiyonundan sayfa sayfa okunur (50 satır, kaydırdıkça devam).
- **02:** Arama kod ve ad üzerinde anında çalışır; filtreler grup, tip, kritik ve değer kaynağına göre daraltır (ör. 'yalnız manuel değer olanlar').
- **GIRDI**
  - Geçerli veri versiyonu (ya da seçilen geçmiş versiyon, salt okunur)
  - Sekme (varlık), arama metni, filtreler (grup, tip, kritik, değer kaynağı, pasif kayıtlar)
  - Sütun ve sıralama tercihi (kullanıcı bazında saklanır)
- **03:** Sütunlar veri sözlüğünden gelir; kullanıcı sütun gizleyip sıralama yapar, tercih kullanıcıya kaydedilir.
- **04:** Satır seçilince sağda detay kartı açılır: tüm alanlar ve kaynak etiketi, ilişkili kayıtlar (rota, üretim siparişi, duruş, uyarı), değişiklik geçmişi (14).
- **05:** Versiyon seçiciyle geçmiş bir veri versiyonu salt okunur açılabilir; başlıkta 'salt okunur · v229' uyarısı görünür.
- **ÇIKTI**
  - Liste görünümü (arama, filtre, sıralama) ve detay kartı
  - Excel dışa aktarımı (filtrelenmiş liste, kaynak etiketi sütunuyla)
  - Kullanıcı tercihleri (sütun, sıralama)
- **06:** Filtrelenmiş liste Excel'e aktarılır (End user dahil); dışa aktarma denetim izine yazılır.

### 10 · Ana veri görüntüleme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F10 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Ekran geçerli veri versiyonunu okur; çalışma içinde açılırsa geçici değerler (WorkspaceOverride) 'çalışma' etiketiyle görünür.
  - Pasif (ERP'de silinmiş ya da Aktif = Hayır) kayıtlar aktarımda kapatılır (K-149), ekranda görünmez; versiyonsuz Lokasyon pasif kalır, Aktif kolonunda görünür (K-169).
  - End user düzenleme butonlarını hiç görmez; yetki ekranda değil sunucuda da kontrol edilir.
  - Her sekme aynı düzeni kullanır: liste solda, detay sağda, lejant altta.
- **HATA VE ISTISNA**
  - Liste yüklenemezse hata durumu ve 'yeniden dene'; önceki görünüm korunur.
  - Arama sonucu yoksa boş durum: 'Eşleşen kayıt yok · filtreleri temizle'.
  - Çok büyük varlıkta (ürün ağacı 20.000+) sayfalama; 'tümünü Excel'e al' seçeneği.
- **ETKISI VE TETIKLENENLER**
  - Yok; salt okunur görünüm.
  - Dışa aktarma denetim izine yazılır.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; salt okunur görünüm.
- **ÖRNEK:** 'torna' araması + Tip: Makine + Kaynak etiketi: elle → 46 kaynaktan 2 satır (TRN-01, TRN-02). TRN-01 seçilince sağda 38 rota operasyonu, 6 açık üretim siparişi ve 1 duruş kaydı görünür.

### 10 · Ana veri görüntüleme · Arama ve filtre
<sub>24. Ekranlar ve fonksiyonlar · F10 · B Ana veri ve kurallar · Mockup 1/2</sub>

![10 · Ana veri görüntüleme · Arama ve filtre](mockups/m24f-0379-10-ana-veri-goruntuleme-arama-ve-filtre.png)

- **Anında arama:** Kod ve ad üzerinde yazdıkça daralır; filtre çipleri tek tıkla kaldırılır.
- **Kaynak etiketine göre filtre:** 'Manuel değer olanlar' gibi filtreler veri kalitesi takibini kolaylaştırır.
- **İlişkili kayıtlar:** Detay kartında rota, üretim siparişi, duruş ve uyarı sayıları; tek tıkla gidilir.
- **Klavye:** Ok tuşlarıyla satır, Enter ile detay, E ile düzenleme; altta ipucu.

### 10 · Ana veri görüntüleme · Detay kartı
<sub>24. Ekranlar ve fonksiyonlar · F10 · B Ana veri ve kurallar · Mockup 2/2</sub>

![10 · Ana veri görüntüleme · Detay kartı](mockups/m24f-0380-10-ana-veri-goruntuleme-detay-karti.png)

- **Tüm alanlar tek kartta:** Listede görünmeyen alanlar (takvim, kapasite kaynağı) detayda.
- **Kaynak sütunu:** Her alanın yanında ERP, kural (numarasıyla) ya da elle; boşsa alanın BOŞSA anlamı.
- **Rol farkı:** Düzenle butonu Key user ve üstünde; End user düzenleyemez, görünüm ve Excel serbest (K-99).
- **Geçmişe geçiş:** Geçmiş butonu değişiklik geçmişini (14) açar.
- **Üretim akışı (7.16, K-200; uygulandı, sürüm 0.59.0):** malzemenin altındaki ve üstündeki olası akışlar ürün ağacından çizilir (satır menüsünde "Üretim akışı"; ekran 03). Görüntülemedir, ayrı fonksiyon numarası yoktur: bu fonksiyonun okuma yetkisiyle açılır. Çizilen kenarlar: güncel ve aktif üretim versiyonlarının ağaç satırları (geçerlilik tarihi süzülmez), kendi versiyonu olmayan malzemede benzetilen ürünün ağacı; açık üretim siparişinin bileşenleri çizilmez. Hayalet malzeme kutu olarak görünür.

### 11 · Değerin kaynağını gösterme
<sub>24. Ekranlar ve fonksiyonlar · F11 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Her alanın geçerli değerinin nereden geldiğini (ERP, kural, elle) ve ezilmiş değerleri göstermek; kullanıcı veriye güvenirken neyin kimin kararı olduğunu bilir.

- **Karar (6.2, K-170):** manuel değerli hücrede köşe işareti; kaynak ipucu yalnız değer ERP'den olduğu gibi gelmiyorsa çıkar: "Manuel değer: <değer> · <kişi> · <tarih saat>" ya da "Kural: <kural adı>"; alttaki değer güncellendiyse ikinci satır "ERP'den gelen değer güncellendi: a → b" ya da "Kural sonucu güncellendi (<kural adı>): a → b" (K-172); her tabloda süzülebilir "Manuel değer" kolonu (boş, "Var", "Var / ERP Güncellendi", "Var / Kural Güncellendi").
- **Uygulama (6.2, K-170, K-172):** uygulandı.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Tüm roller görür
  - Nereden: Ana veri hücreleri ve detay kartı · hücre ipucu · parametre ve plan ekranlarındaki ana veri alanları
- **01:** Yükleme (05/06), kural uygulama (19) ve elle giriş (12) her alan için kaynak kaydını yazar; ezilen ERP değeri FieldValueSource.ErpValue'da saklanır.
- **02:** Hücrede değerin yanında kısa etiket görünür: ERP, kural, elle, vars. Renk ile birlikte metin kullanılır; renk tek başına anlam taşımaz.
- **GIRDI**
  - FieldValueSource: alan bazında kaynak (Source), kural numarası, saklanan ERP değeri
  - ManualValue: manuel değer, kim, ne zaman, geçerlilik
  - FieldDefinition: alanın öncelik sırası ve BOŞSA anlamı (K-138)
- **03:** Hücre üzerine gelince ipucu açılır: geçerli değer, elle giren ve tarih, kuralın adı ve ürettiği değer, ERP değeri ve alanın öncelik sırası; değer boşsa BOŞSA anlamı.
- **04:** Filtre ile 'kaynağı elle olanlar', 'kuralla değişenler', 'boş kalanlar' listelenir; sağda dağılım görünür.
- **05:** Lejant tablo altında sabittir; Excel dışa aktarımında her alan için kaynak sütunu eklenir.
- **ÇIKTI**
  - Hücre etiketi ve ipucu
  - Kaynağa göre filtre ve dağılım
  - Excel'de kaynak sütunları

### 11 · Değerin kaynağını gösterme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F11 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Kaynak bilgisi alan bazındadır; aynı kaydın alanları farklı kaynaktan gelebilir.
  - ERP değeri ezilse de saklanır ve ipucunda gösterilir; manuel değer kaldırılınca (13) geri döner.
  - Kural kaynaklı değerde kural numarası bağlantıdır; tıklayınca kural editörü (16) açılır.
  - Varsayılan değer yoktur (K-138); 'boş kalan' alanlar veri kalitesi için ipucudur, anlamı veri sözlüğündeki Boşsa'dır.
- **HATA VE ISTISNA**
  - Eski versiyonlardan kalan kayıtta kaynak bilgisi yoksa 'bilinmiyor' etiketi; sonraki yüklemede dolar.
  - İpucu klavyeyle de açılır (hücrede Enter); ekran okuyucu için etiket metni hücre içeriğindedir.
- **ETKISI VE TETIKLENENLER**
  - Yok; görüntüleme.
  - Filtreler Veri kalitesi ekranı ve toplu düzeltme (15) ile paylaşılır.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez.
- **ÖRNEK:** CNC torna 1 · Verim: geçerli %85 (elle, Cavide 21.10), kural 3 %80 (ezildi), ERP değeri gelmiyor. Öncelik: elle › kural › ERP.

### 11 · Değerin kaynağını gösterme · Hücre ipucu
<sub>24. Ekranlar ve fonksiyonlar · F11 · B Ana veri ve kurallar · Mockup 1/2</sub>

![11 · Değerin kaynağını gösterme · Hücre ipucu](mockups/m24f-0383-11-degerin-kaynagini-gosterme-hucre-ipucu.png)

- **Katmanlar tek bakışta:** Geçerli değer, elle giren, kuralın ürettiği ve ERP değeri alt alta.
- **Ezilen değer kaybolmaz:** Kural 3'ün %80 değeri 'ezildi' notuyla görünür; ERP gelmiyorsa bu da yazar.
- **Öncelik sırası:** Alanın sözlükteki öncelik sırası ipucunun altında; kullanıcı neden bu değer anlar.
- **Erişilebilirlik:** Etiket metin olarak var; renk ikincil. İpucu klavyeyle de açılır.

### 11 · Değerin kaynağını gösterme · Kaynağa göre filtre
<sub>24. Ekranlar ve fonksiyonlar · F11 · B Ana veri ve kurallar · Mockup 2/2</sub>

![11 · Değerin kaynağını gösterme · Kaynağa göre filtre](mockups/m24f-0384-11-degerin-kaynagini-gosterme-kaynaga-gore-filtre.png)

- **Filtre çipleri:** Değer kaynağı: kural ve Alan: Verim; liste 7 satıra iner.
- **Dağılım kartı:** Alanın değerleri hangi kaynaktan geliyor; boş kalanlar hemen bulunur.
- **Kalite ipucu:** Değeri boş kalan 5 kaynak için doğrudan liste bağlantısı.
- **Aynı filtre her yerde:** Veri kalitesi ve toplu düzeltme ekranları aynı filtreyi kullanır.

### 12 · Manuel değer girme
<sub>24. Ekranlar ve fonksiyonlar · F12 · B Ana veri ve kurallar · Çalışma prensibi 1/3</sub>

- ERP'de olmayan ya da hatalı bir değeri kullanıcının eliyle düzeltmesi; alanın sözlük ayarına göre ERP ve kuralı ezerek ya da ezmeyerek, izlenebilir ve geri alınabilir biçimde.

- **Karar (6.2, K-170):** yalnız "Manuel: Evet" alanlara, Key user ve üstü, hücre içinde ve düzenleme çubuğuyla (K-132); kurulumda bütün alanlar Hayır; anahtar, ilişki ve sistem alanları Manuel olamaz; manuel > kural > ERP, aktarımda korunur, süresiz; yerinde güncelleme ve denetim izi; Excel'den yapıştırmada geçerli hücreler taslağa girer, manuel olmayan ya da geçersiz hücreler nedeniyle listelenir. Veri sözlüğünde 6.2'de yalnız Manuel düzenlenir; Değer önceliği sabit, Senaryo Aşama 8'de.
- **Uygulama (6.2, K-170, K-172):** uygulandı. Hücre düzenleme standardı (docs/12): düz metin, ✎, çift tıklama, Enter, F2 ya da yazmaya başlama; yapıştırmada neden ve alan bazında özet; kaydetme ya hep ya hiç.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Ana veri hücresi (çift tık) · detay kartı 'Düzenle' · Veri kalitesi satırı 'Düzelt'
- **01:** Hücre çift tık ya da detay kartta 'Düzenle': alan sözlükte manuel değer alamıyorsa düzenleme kapalıdır ve ipucu nedenini yazar.
- **02:** Değer tipine göre giriş alanı açılır (sayı, açılır liste, tarih); aralık, zorunluluk ve birim anında kontrol edilir, hata satır altında kırmızı.
- **GIRDI**
  - Kayıt ve alan; yeni değer (tip: sayı, liste, tarih, evet/hayır)
  - FieldDefinition: ManualOverrides (Manuel), aralık ve zorunluluk, EditableInWorkspace (Senaryo)
  - İsteğe bağlı: geçerlilik tarihi (ValidUntil) ve not
- **03:** Yanında davranış kutusu: 'ERP ve kuralı ezer' ya da 'ERP gelince ezilir' (alan ayarından); Enter kaydet, Esc vazgeç.
- **04:** Onay penceresinde etki önizlemesi: eski ve yeni değer, türetilmiş alanlar (ör. haftalık net kapasite), onaylı plandaki tahmini doluluk, kapanabilecek uyarı.
- **05:** Kaydet: ManualValue yazılır, FieldValueSource.Source = elle, ERP ve kural değerleri saklanır; denetim izine kim, ne zaman, eski ve yeni değer.
- **ÇIKTI**
  - ManualValue kaydı ve güncel FieldValueSource
  - Denetim izi (AuditLog) satırı; detay kartında geçmiş
  - Türetilmiş alanlar (kapasite) ve ilgili veri kalitesi uyarılarının durumu
- **06:** Türetilmiş alanlar hemen hesaplanır; veri kalitesi kontrolü o tabloda yeniden çalışır (ayrı iş), kaydın yok sayılmış uyarıları hemen Açık olur (K-174); plan otomatik değişmez (çalışmada yeniden hesap).
- **07:** Geçerlilik tarihi verildiyse süre dolunca değer kurala ya da ERP'ye döner, geçmişe 'süresi doldu' kaydı düşer.

### 12 · Manuel değer girme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F12 · B Ana veri ve kurallar · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Yalnız veri sözlüğünde 'manuel değer alabilir' alanlar; işlem verisi (sipariş miktarı, stok) elle değiştirilemez, ERP'de düzeltilir.
  - Manuel değer veri versiyonu açmaz; geçerli versiyon üzerinde elle katman olarak durur, sonraki yüklemelerde korunur (alan ayarı 'elle ezer' ise).
  - Çalışmadaki geçici değişiklik (55) ayrıdır; ana veriyi değiştirmez. Buradaki değer kalıcıdır.
  - Aynı alanı iki kullanıcı değiştirirse son yazan uyarılır: 'Mert 2 dk önce %82 yaptı, üzerine yazılsın mı?'; sessizce ezme yok.
  - End user hücreyi düzenleyemez; sunucu da reddeder.
- **HATA VE ISTISNA**
  - Validasyon hatası (aralık, tip): kaydet pasif, mesaj satır altında.
  - Çakışma: başka kullanıcının yeni değeri gösterilir; üzerine yaz ya da vazgeç.
  - Türetilmiş hesap hatası: değer kaydedilir, türetilmiş alan 'hesaplanamadı' işaretli, Sistem sağlığına düşer.
- **ETKISI VE TETIKLENENLER**
  - Türetilmiş alanlar (dönem kapasitesi) güncellenir.
  - Veri kalitesi uyarısı kapanabilir ya da yeni uyarı doğabilir.
  - Ana sayfa 'dünden bugüne' değişiklik sayısı.
  - Plan: çalışmada 'yeniden hesapla' gerekir; gece senaryoları yeni değerle çalışır.
- **ÖRNEK:** Freze merkezi verimi kural 3 ile %80. Ekim ölçümü %85: manuel değer girilir, ERP ve kuralı ezer. Haftalık net kapasite 180 → 191 sa; H46 doluluğu tahmini %108 → %101; 'düşük verim' uyarısı kapanır.
- **AÇIK KONU:** Manuel değer için varsayılan geçerlilik süresi olmalı mı (ör. 90 gün sonra hatırlatma)? Öneri: süresiz, ama 90 günü geçen manuel değerler veri kalitesinde 'gözden geçir' uyarısı alsın.

### 12 · Manuel değer girme · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F12 · B Ana veri ve kurallar · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Geçerli değer ve kaynağı:** FieldValueSource Alan 'elle' olur; ERP ve kural değerleri saklanır
- **Kural sonucu bu kayıtta:** DataRule → hedef alan Manuel değer kuralı eziyorsa kural bu kayıtta uygulanmaz
- **Türetilmiş kapasite:** Günlük kapasite × adet × verim → dönem kapasitesi Kaynak kapasite alanlarından biri değiştiyse hemen
- **Veri kalitesi uyarısı:** Veri kalitesi listesi Bu kayıt ve alan için kontrol yeniden çalışır
- **Doluluk ve plan:** CapacityLoad · PlanMetric · PlanWarning Otomatik değil: çalışmada yeniden hesap ya da gece senaryosu

### 12 · Manuel değer girme · Hücrede düzenleme
<sub>24. Ekranlar ve fonksiyonlar · F12 · B Ana veri ve kurallar · Mockup 1/3</sub>

![12 · Manuel değer girme · Hücrede düzenleme](mockups/m24f-0388-12-elle-deger-girme-hucrede-duzenleme.png)

- **Çift tık ile düzenleme:** Hücre giriş alanına dönüşür; imleç ve odak halkası görünür.
- **Davranış kutusu:** Değer ERP ve kuralı ezecek mi, alan ayarından okunup yanında yazar.
- **Anında kontrol:** Aralık ve tip hücrede denetlenir; Enter kaydet, Esc vazgeç.
- **Eşzamanlılık:** Aynı alana bakan başka kullanıcı varsa uyarı; sessiz ezme yok.

### 12 · Manuel değer girme · Etki önizlemesi ve onay
<sub>24. Ekranlar ve fonksiyonlar · F12 · B Ana veri ve kurallar · Mockup 2/3</sub>

![12 · Manuel değer girme · Etki önizlemesi ve onay](mockups/m24f-0389-12-elle-deger-girme-etki-onizlemesi-ve-onay.png)

- **Ne değişecek:** Eski ve yeni değer; türetilmiş kapasite ve tahmini doluluk etkisi.
- **Geçerlilik tarihi:** İsteğe bağlı; süre dolunca değer kural ya da ERP'ye döner.
- **Plan uyarısı:** Planın otomatik değişmediği, yeniden hesap gerektiği açıkça yazar.
- **Kim ve ne zaman:** Pencere altında kaydeden ve zaman; denetim izine aynen gider.

### 12 · Manuel değer girme · Sonuç
<sub>24. Ekranlar ve fonksiyonlar · F12 · B Ana veri ve kurallar · Mockup 3/3</sub>

![12 · Manuel değer girme · Sonuç](mockups/m24f-0390-12-elle-deger-girme-sonuc.png)

- **Etiket 'elle' oldu:** Hücrede elle etiketi; kural ve ERP değerleri ipucunda saklanır.
- **Geçmiş satırı:** Detay kartında kim, ne zaman, eski ve yeni değer; kural kaynaklı eski satırlar da görünür.
- **Yan etkiler bildirimde:** Türetilmiş kapasite güncellendi, 1 uyarı kapandı.
- **Geri yol:** Manuel değeri kaldır butonu (13) her zaman elinizin altında.

### 13 · Manuel değeri kaldırma
<sub>24. Ekranlar ve fonksiyonlar · F13 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Elle girilmiş bir değeri kaldırıp alanı öncelik sırasındaki bir sonraki kaynağa (kural ya da ERP) geri döndürmek; iz bırakarak ve geri alınabilir biçimde.

- **Karar (6.2, K-170):** hücre menüsünden ya da seçili kayıtlarda toplu; değer kural ya da ERP'ye döner, denetim izine yazılır. Veri sözlüğünde Manuel kapatılınca "n kayıtta manuel değer kaldırılacak" uyarısı; onayla manuel değerler kalkar.
- **Uygulama (6.2, K-170, K-172):** uygulandı. Tekil kaldırma hücre menüsünden (sağ tık, hücrenin tamamında) ya da seçili hücrede Delete; toplu kaldırma seçili kayıtlarda (6.3 tablo standardı, K-171: çoklu seçimle, seçili satırın sağ tık menüsünde "Seçili n satır · Manuel değerleri kaldır"; şeritteki düğme kalktı) (seçim kutuları yalnız manuel alanı olan tabloda).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Detay kartı 'Manuel değeri kaldır' · hücre menüsü · toplu: Excel ile toplu düzeltme (15) ya da manuel değer listesi
- **01:** 'Manuel değeri kaldır' seçilir; onay penceresi şu anki manuel değeri ve geri dönecek değeri kaynağıyla gösterir.
- **02:** Etki önizlemesi: türetilmiş alanlar ve onaylı plandaki tahmini etki (ör. doluluk yükselir).
- **GIRDI**
  - Kayıt, alan ve mevcut ManualValue
  - Öncelik sırasındaki sonraki değer (FieldValueSource: kural sonucu, ERP değeri)
- **03:** Onaylanınca ManualValue kapatılır (ValidUntil = şimdi), silinmez; FieldValueSource yeni kaynağa göre güncellenir.
- **04:** Türetilmiş alanlar yeniden hesaplanır, veri kalitesi kontrolü o tabloda yeniden çalışır (K-174); denetim izine 'manuel değer kaldırıldı' yazılır.
- **05:** Bildirimde 'Geri al' bağlantısı: kaldırılan manuel değer tek tıkla yeniden açılır (geçerliliği devam eder).
- **ÇIKTI**
  - Kapatılmış ManualValue kaydı ve güncel FieldValueSource
  - Denetim izi satırı; detay kartında geçmiş
  - Türetilmiş alanlar

### 13 · Manuel değeri kaldırma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F13 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Geri dönülecek değer öncelik sırasıyla belirlenir: kural sonucu varsa kural, yoksa ERP.
  - Kaldırma silme değildir; geçmişte görünür ve geri alınabilir.
  - Süresi dolan manuel değerler aynı yolu otomatik izler (12).
  - Çalışmadaki geçici değişiklikler bu işlemden etkilenmez.
- **HATA VE ISTISNA**
  - Geri dönülecek değer yoksa (kural yok, ERP gelmiyor): alan boş kalır (anlamı BOŞSA) ve zorunluysa veri kalitesi 'kritik' uyarı üretir; onayda uyarılır.
  - Çakışma: başka kullanıcı az önce değiştirdiyse pencere yenilenir.
- **ETKISI VE TETIKLENENLER**
  - Türetilmiş kapasite güncellenir.
  - Veri kalitesi uyarısı doğabilir ya da kapanabilir.
  - Plan: çalışmada yeniden hesap gerekir.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Geçerli değer ve kaynağı:** FieldValueSource Alan kural ya da ERP değerine döner
- **Türetilmiş kapasite:** Dönem kapasitesi Kapasite alanıysa hemen
- **Veri kalitesi uyarısı:** Veri kalitesi listesi Bu kayıt için kontrol yeniden
- **Doluluk ve plan:** CapacityLoad · PlanMetric Otomatik değil; çalışmada yeniden hesap
- **ÖRNEK:** CNC torna 1 verimi elle %85; kaldırılınca kural 3'ün %80'i geçerli olur. Haftalık net kapasite 136 → 128 sa; H47 doluluğu tahmini %112 → %119. Bildirimden 'Geri al' ile %85'e dönülebilir.

### 13 · Manuel değeri kaldırma · Onay ve etki
<sub>24. Ekranlar ve fonksiyonlar · F13 · B Ana veri ve kurallar · Mockup 1/2</sub>

![13 · Manuel değeri kaldırma · Onay ve etki](mockups/m24f-0393-13-elle-degeri-kaldirma-onay-ve-etki.png)

- **Geri dönecek değer:** Kaldırınca hangi değer ve hangi kaynak geçerli olacak, önceden görünür.
- **Etki:** Kapasite ve tahmini doluluk; kullanıcı sonucu bilerek onaylar.
- **Yıkıcı aksiyon rengi:** Kaldır butonu kiremit; vazgeç her zaman solunda.
- **Silme değil kapatma:** Manuel değerin geçmişte kalacağı ve geri alınabileceği yazar.

### 13 · Manuel değeri kaldırma · Sonuç ve geri al
<sub>24. Ekranlar ve fonksiyonlar · F13 · B Ana veri ve kurallar · Mockup 2/2</sub>

![13 · Manuel değeri kaldırma · Sonuç ve geri al](mockups/m24f-0394-13-elle-degeri-kaldirma-sonuc-ve-geri-al.png)

- **Etiket değişti:** Hücrede 'kural' etiketi; değer %80.
- **Geçmişte iz:** 'Elle kaldırıldı' satırı eski ve yeni değerle.
- **Geri al:** Detay kartında ve bildirimde tek tıkla geri alma.
- **Yan etki:** Türetilmiş kapasitenin güncellendiği bildirimde.

### 14 · Değişiklik geçmişi
<sub>24. Ekranlar ve fonksiyonlar · F14 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Bir kaydın alanlarının zaman içinde nasıl değiştiğini tek zaman çizgisinde göstermek: elle girişler, kural sonuçları ve ERP yüklemeleri; kim, ne zaman, eski ve yeni değer.

- **Karar (6.3, K-171):** detay kartının Geçmiş sekmesinde: tarih, veri numarası, alan, eski değer, yeni değer, kaynak (aktarım türü ya da Smartchain'de değiştiren kişi ve ekran). Kart "Detay ›" rozeti ya da satır menüsüyle açılır; denetim izinde "Kayda git" (K-108).
- **Karar (6.3, K-173):** geçmiş `adm.FieldChange`'ten okunur (değişiklik anında yazılır: aktarım, manuel değer, Aşama 7 girişleri); eski geçmiş geçişte versiyonlardan bir kez doldurulur; kural değiştirdiyse kaynakta "Kural: <ad>". End user Geçmiş'i görür (salt okunur; yalnız veri değişiklikleri). "Bu değere dön" (04) sonraya; hücre ipucundan Geçmiş'e geçiş yok.
- **Uygulama (6.3, K-171, K-173):** uygulandı. Geçmiş `record-history` listesi (`adm.FieldChange`, geçiş 0055; eski geçmiş versiyonlardan ve denetim izinden dolduruldu); denetim izinde "Kayda git".

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Görüntüleme: Key user ve üstü · geçmişe dönme: Key user ve üstü · tam denetim izi: Admin ve üstü
  - Nereden: Detay kartı 'Geçmiş' · hücre ipucundan · Yönetim → denetim izi (98, tüm kayıtlar)
- **01:** Kayıt seçilip 'Geçmiş' açılır; sistem üç kaynağı (denetim izi, elle/kural kayıtları, versiyon farkları) tek zaman çizgisinde birleştirir.
- **02:** Her satırda zaman, alan, eski → yeni değer, kim (kullanıcı, kural numarası ya da sistem + versiyon) ve kaynak türü; not varsa görünür.
- **GIRDI**
  - AuditLog (elle değişiklikler, kaldırmalar)
  - FieldValueSource ve ManualValue geçmişi (kural ve elle)
  - Veri versiyonları arasındaki alan farkları (ERP yüklemeleri)
  - Filtreler: alan, kaynak, kişi, tarih aralığı
- **03:** Filtreler alan, kaynak, kişi ve tarihe göre daraltır; değişmeyen yükleme satırları varsayılan gizlidir.
- **04:** 'Bu değere dön' eski değeri yeni bir manuel değer olarak kaydeder (12 ile aynı yol, onaylı); eski kayıt değiştirilmez.
- **05:** Liste Excel'e aktarılır; Admin tüm kayıtlar için denetim izi ekranına (98) geçer.
- **ÇIKTI**
  - Zaman çizgisi görünümü (filtreli)
  - Geçmişe dönüş: yeni ManualValue + denetim izi
  - Excel dışa aktarımı

### 14 · Değişiklik geçmişi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F14 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Geçmiş silinmez; ham veri temizliği ve versiyon sıkıştırması geçmişi etkilemez (sayısal özet kalır).
  - Kural kaynaklı değişikliklerde kural numarası bağlantıdır; kural silinmiş değil pasif olabilir.
  - Geçmişe dönüş her zaman manuel değer olarak yazılır; alan manuel değer alamıyorsa seçenek pasif.
  - End user geçmişi görmez; detay kartında yalnız geçerli değer.
- **HATA VE ISTISNA**
  - Eski versiyonlarda alan bazlı fark yoksa (sıkıştırılmış) satır 'özet' olarak görünür.
  - Birleştirme büyükse (1.000+ satır) sayfalama; Excel tam liste.
- **ETKISI VE TETIKLENENLER**
  - Geçmişe dönüş: 12 ile aynı etkiler (türetilmiş alanlar, veri kalitesi, plan yeniden hesap).
  - Görüntüleme: yok.
- **YENİDEN HESAPLANACAK ALANLAR:** Görüntüleme yeniden hesap gerektirmez. 'Bu değere dön' seçilirse 12 Manuel değer girme ile aynı alanlar yeniden hesaplanır (FieldValueSource, türetilmiş kapasite, veri kalitesi; plan çalışmada).
- **ÖRNEK:** CNC torna 1: 01.10 ERP'den oluştu; 02.10 kural 1 ile Tip = Makine; 20.10 kural 3 ile Verim %80 ve Kritik = Evet; 21.10 Cavide elle %85; 23.10 elle kaldırıldı, %80'e döndü. Tek çizgide 8 satır.

### 14 · Değişiklik geçmişi · Zaman çizgisi
<sub>24. Ekranlar ve fonksiyonlar · F14 · B Ana veri ve kurallar · Mockup 1/2</sub>

![14 · Değişiklik geçmişi · Zaman çizgisi](mockups/m24f-0397-14-degisiklik-gecmisi-zaman-cizgisi.png)

- **Üç kaynak tek çizgide:** Elle, kural ve ERP yüklemesi aynı listede; 'Kim' sütunu kural numarasını ya da versiyonu yazar.
- **Filtreler:** Alan, kaynak, kişi ve tarih; değişmeyen yükleme satırları gizli.
- **Bu değere dön:** Geçmişteki değer tek tıkla geri alınır; manuel değer olarak kaydedilir.
- **Dışa aktarma:** Excel'e aktar ve tam denetim izine geçiş (Admin).

### 14 · Değişiklik geçmişi · Geçmişe dönüş onayı
<sub>24. Ekranlar ve fonksiyonlar · F14 · B Ana veri ve kurallar · Mockup 2/2</sub>

![14 · Değişiklik geçmişi · Geçmişe dönüş onayı](mockups/m24f-0398-14-degisiklik-gecmisi-gecmise-donus-onayi.png)

- **Seçilen ve şu anki değer:** Hangi değere dönüleceği ve kaynağı açıkça yazar.
- **Yeni kayıt mantığı:** Eski kayıt değişmez; geri dönüş yeni manuel değer olarak eklenir.
- **Otomatik not:** Geçmişten dönüldüğü notu hazır gelir, değiştirilebilir.
- **Aynı yol:** Kaydetme 12'deki onay ve etki kurallarını izler.

### 15 · Excel ile toplu düzeltme (öneri)
<sub>24. Ekranlar ve fonksiyonlar · F15 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Çok sayıda kaydı tek tek düzeltmek yerine filtrelenmiş listeyi Excel'e alıp düzeltmek ve değişen hücreleri manuel değer olarak geri yüklemek; aynı izlenebilirlik ve geri alma ile.

- **Durum (K-167):** Sonraya bırakıldı; ilerleyen aşamalarda yeniden değerlendirilecek. Excel'le gelen veri Veri yükleme'den yüklenir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Ana veri ekranı 'Excel ile toplu düzelt' · Veri kalitesi 'toplu düzelt' (seçili uyarılar)
- **01:** 'Excel'e al': filtrelenmiş liste indirilir; manuel değer alabilen alanlar düzenlenebilir, diğerleri gri ve kilitli; her hücrenin kaynak etiketi ve gizli kayıt anahtarı dosyadadır.
- **02:** Kullanıcı Excel'de değerleri değiştirir (liste alanlarında açılır liste).
- **GIRDI**
  - Kapsam: sekme ve filtre (ör. verimi boş kalan kaynaklar)
  - Veri sözlüğü: hangi alanlar manuel değer alabilir (düzenlenebilir), hangileri kilitli
  - Düzeltilmiş xlsx; gizli kayıt anahtarı ve kaynak etiketleri
- **03:** Dosya geri yüklenir; sistem gizli anahtarla kayıtları eşler ve yalnız değişen hücreleri bulur (dosya değeri ≠ geçerli değer).
- **04:** Ön kontrol: tip, aralık, kod listesi; hatalı hücreler listelenir ve atlanır.
- **05:** Önizleme: kayıt, alan, şu an (kaynağıyla) → yeni; 'ERP'yi ezer' gibi dikkat gerektirenler işaretli. Kullanıcı onaylar.
- **06:** Her değişiklik ManualValue olarak yazılır; hepsi tek toplu işlem numarasına bağlanır (denetim izi); türetilmiş alanlar ve veri kalitesi kapsam için yeniden çalışır.
- **ÇIKTI**
  - Toplu işlem kaydı (numara, kullanıcı, dosya, N değişiklik) ve her hücre için ManualValue
  - Hata raporu xlsx
  - Türetilmiş alanlar ve veri kalitesi güncellemesi
- **07:** Sonuç bildirimi ve 'Tümünü geri al': toplu işlemin tüm manuel değerleri tek seferde kapatılır.

### 15 · Excel ile toplu düzeltme (öneri) · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F15 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Değişmeyen hücreler dokunulmaz; dosyadaki her hücre manuel değer olmaz.
  - Kilitli alanlar dosyada değiştirilse bile alınmaz, ön kontrolde 'kilitli alan' uyarısı.
  - Her hücre 12'deki kurallara tabidir (alan ayarı, aralık, çakışma); toplu işlem bu kuralları atlamaz.
  - Bir toplu işlemde en fazla 5.000 değişiklik (parametre); fazlası bölünür.
  - Geri alma toplu işlem bazındadır; tek hücre de ayrıca geri alınabilir (13).
- **HATA VE ISTISNA**
  - Gizli anahtar bozulmuşsa (satır kopyalanmış) kayıt kodla eşlenir; eşleşmeyen satır hatalı.
  - Dosya başka sekmeye aitse reddedilir.
  - Başka kullanıcı aynı hücreyi dosya alındıktan sonra değiştirdiyse önizlemede 'çakışma' işareti; kullanıcı seçer.
- **ETKISI VE TETIKLENENLER**
  - Türetilmiş alanlar (kapasite) kapsam için güncellenir.
  - Veri kalitesi uyarıları kapanabilir.
  - Plan: çalışmada yeniden hesap gerekir.
  - Ana sayfa değişiklik sayısı.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Geçerli değer ve kaynağı:** FieldValueSource Değişen her hücre 'elle' olur
- **Türetilmiş kapasite:** Dönem kapasitesi Kapsamdaki kaynaklar için
- **Veri kalitesi uyarıları:** Veri kalitesi listesi Kapsamdaki kayıtlar için kontrol yeniden
- **Doluluk ve plan:** CapacityLoad · PlanMetric Otomatik değil; çalışmada yeniden hesap
- **ÖRNEK:** Verimi boş kalan 5 kaynak Excel'e alınır, ölçüm değerleri girilir, geri yüklenir: 6 değişen hücre, 1 hatalı (olmayan takvim) atlanır, 5 manuel değer toplu işlem #T-118 olarak kaydedilir.
- **AÇIK KONU:** Bu fonksiyon öneri. Alternatif: yalnız tek tek düzeltme (12) ve kurallar (16). Toplu düzeltme ilk kurulumda (ERP'de olmayan 40+ alan) zaman kazandırır.

### 15 · Excel ile toplu düzeltme (öneri) · Excel'e alma
<sub>24. Ekranlar ve fonksiyonlar · F15 · B Ana veri ve kurallar · Mockup 1/3</sub>

![15 · Excel ile toplu düzeltme (öneri) · Excel'e alma](mockups/m24f-0401-15-excel-ile-toplu-duzeltme-oneri-excel-e-alma.png)

- **Adım göstergesi:** Excel'e al → düzelt ve yükle → önizleme → sonuç.
- **Düzenlenebilir / kilitli:** Hangi alanların manuel değer alabildiği çiplerle; kilitliler gri.
- **Gizli anahtar:** Dosya kayıtları güvenle eşler; kaynak etiketleri de dosyada.
- **Kapsam:** Filtre dosyaya yansır; yalnız ilgili satırlar.

### 15 · Excel ile toplu düzeltme (öneri) · Önizleme
<sub>24. Ekranlar ve fonksiyonlar · F15 · B Ana veri ve kurallar · Mockup 2/3</sub>

![15 · Excel ile toplu düzeltme (öneri) · Önizleme](mockups/m24f-0402-15-excel-ile-toplu-duzeltme-oneri-onizleme.png)

- **Yalnız değişenler:** 46 satırdan 6 değişen hücre; her biri şu an → yeni.
- **Dikkat işaretleri:** 'ERP'yi ezer' ve hatalı satırlar ayrı renkte; kullanıcı bilerek onaylar.
- **Hata raporu:** Atlanan hücreler raporla indirilir.
- **Tek onay:** Uygula butonu değişiklik sayısını yazar.

### 15 · Excel ile toplu düzeltme (öneri) · Sonuç ve geri al
<sub>24. Ekranlar ve fonksiyonlar · F15 · B Ana veri ve kurallar · Mockup 3/3</sub>

![15 · Excel ile toplu düzeltme (öneri) · Sonuç ve geri al](mockups/m24f-0403-15-excel-ile-toplu-duzeltme-oneri-sonuc-ve-geri-al.png)

- **Toplu işlem numarası:** Üst şeritte işlem numarası, kim, kaç değer; detay ve geri al.
- **Hücreler 'elle' oldu:** Listede değişen hücreler elle etiketiyle.
- **Yan etkiler:** Bildirimde kapasite ve kapanan uyarı sayısı.
- **Tek seferde geri:** Toplu işlemin tüm manuel değerleri birlikte kapatılabilir.

### 16 · Veri kuralı tanımlama
<sub>24. Ekranlar ve fonksiyonlar · F16 · B Ana veri ve kurallar · Çalışma prensibi 1/2 (Geliştirme 4.1, K-140, K-141, K-142)</sub>

- ERP'den gelmeyen ya da ham değerden türeyen alanları (bayraklar, eksik değerler) kod bilmeden yazılan koşul–sonuç kurallarıyla tamamlamak. Kurallar her partide staging'in işlenmiş katmanında kendiliğinden çalışır, ham veri değişmez (K-140).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: System owner ve Admin ekler, değiştirir, siler · Key user görür · End user ekranı görmez
  - Nereden: Veri kuralları ekranı (04), Veri menüsü
- **01:** Liste tablo seçimiyle açılır ("Tümü" ya da bir tablo): Tablo, Sıra, Kural, Koşul (okunur cümle), Sonuç (okunur: "Tesis = Evet", "Temin süresi + 2", "İstenen tarih = Sipariş tarihi + Temin süresi gün", "boşalt"), Seçenek (Yalnız boşsa / Her zaman), Aktif, Durum (her zaman dolu: soluk yeşil "Çalıştı" ve ipucunda son çalışma, kırmızı "Çalışmadı" ve ipucunda neden, gri "Pasif", gri "Uygulanmadı"; K-145). "Tümü"de Tablo kolonu da görünür.
- **02:** "Yeni kural" (üst şerit; tablo seçiliyken) pencereyi açar: başlığın sağında Aktif anahtarı; Kural adı ve Hedef alan yan yana (hedef listesinde anahtar ve sistem alanları yok); altında koşul editörü (validasyon kurallarıyla ortak, K-139): "Koşullar", "Koşul Grubu n" kartları, aralarında "VEYA", sembol operatörler. Koşulsuz kural tablonun bütün satırlarına uygulanır.
- **GIRDI**
  - Tablonun sözleşme alanları, tipleri ve değer listeleri (docs/03)
  - Kural adı, hedef alan, koşullar, sonuç, seçenek
- **03:** Sonuç bölümü dört parçalı seçimdir: **Değer** (hedef tipine göre giriş: sayı Türkçe, tarih gg.aa.yyyy, bayrak Evet / Hayır, değer listesinde seçim), **Alan** (başka bir alanın değeri; aynı tür, metin hedef her türü alır), **Formül** (kaynak alan, operatör ve "Değer / Alan" anahtarıyla operand: sayıda + − × ÷, tarihte + gün ve − gün), **Boşalt** (hedefi bilerek boşaltır).
- **04:** Seçenek iki parçalıdır: "Yalnız boşsa" (hedef doluysa dokunulmaz) ya da "Her zaman"; Boşalt'ta Her zaman.
- **ÇIKTI**
  - DataRule ve DataRuleCondition kayıtları; tablonun sonuna sıra numarası
  - Denetim izi (kural başına eski ve yeni değer)
  - "Kurallar yeniden uygulansın mı?" sorusu
- **05:** Pencere kuralı tek kayıtla yazar; listedeki Aktif ve sıra toplu kaydedilir (Kaydet / Vazgeç, K-132). Kayıttan sonra değişen tablolar için "Kurallar yeniden uygulansın mı?" onayı çıkar; kabul edilirse o tablolarda zincir çalışır (19, ardından 04), iş panelinde görünür (onay bandı yok).
- **06:** Satır menüsünde "Düzenle" ve "Sil" (onay penceresi). Silinen kuralın koşulları ve izi de silinir; etkisi bir sonraki uygulamada kalkar.

### 16 · Veri kuralı tanımlama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F16 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Kural tek tablo içindedir; ana veri ve işlem verisi tablolarında yazılır. Tablolar arası veri kuralı yoktur.
  - Bir kuralın tek hedef alanı vardır; aynı alana birden fazla kural olabilir, sonra çalışan kazanır (18).
  - Kapsam kuralla belirlenir: kapsam dışı satıra `IsActive` = Hayır yazılır; o satır validasyona girmez, aktarıma girmez (K-145; ayrı aktarım filtresi yok).
  - Anahtar alanlar (`Code`, `LocationCode` ve tablonun öteki anahtar alanları) ve sistem alanları hedef olamaz.
  - Kural adı tabloda tekildir.
  - Editörde yalnız etiketi tanımlı ek alanlar listelenir; Koşul ve Sonuç metinleri güncel etiketle yazılır, etiket değişince yeniden üretilir (K-144).
  - Varsayılan kural yoktur; kurallar kurulumda projeye göre eklenir. Kural eklenir, silinir, pasif yapılır.
  - Kural ham veriyi değiştirmez; işlenmiş katmanda çalışır (K-140).
  - Staging'de ERP–kural önceliği yoktur; manuel değerin korunması aktarımın işidir (5.1).
  - Değer, Alan ya da Formül boş çıkarsa hücre değişmez; bölen sıfırsa o satırda sonuç boş sayılır.
- **HATA VE ISTISNA**
  - Tip uyuşmazlığı (sabit hedefe uymuyor, alan türleri uyumsuz, formül tipe uymuyor): pencerede alanın altında mesaj, Kaydet pasif; sunucu da reddeder.
  - Aynı adlı kural ya da hedefi anahtar alan olan kural kaydedilmez.
- **ETKISI VE TETIKLENENLER**
  - Kayıt kendiliğinden uygulanmaz; "Kurallar yeniden uygulansın mı?" sorusu (19). Bir sonraki parti kuralı zaten uygular.
  - Kural listesi güncellenir.
- **YENİDEN HESAPLANACAK ALANLAR:** Tanımlama yeniden hesap gerektirmez; etkisi bir sonraki uygulamadadır (19).
- **ÖRNEK:** Admin, Lokasyon için "Tesis bayrağı" kuralını ekler: Tip = PLANT (ERP'nin lokasyon tipi, K-143) ise Tesis = Evet, Yalnız boşsa. Kaydeder ve "Kurallar yeniden uygulansın mı?" sorusunu kabul eder; Lokasyon'daki "bayrak yok" bulgusu kalkar.

### 16 · Veri kuralı tanımlama · Kural editörü
<sub>24. Ekranlar ve fonksiyonlar · F16 · B Ana veri ve kurallar · Mockup 1/2</sub>

![16 · Veri kuralı tanımlama · Kural editörü](mockups/m24f-0406-16-veri-kurali-tanimlama-kural-editoru.png)

- **Mockup'tan farklar (K-141, K-142):** Pencere 3.4'ün D13 düzenindedir (Aktif anahtarı başlıkta, Koşullar, Koşul Grubu, VEYA ayracı, sembol operatörler); iç içe parantez yok. Sonuç Değer / Alan / Formül / Boşalt; altında Seçenek. Çakışma ayarları, geçerlilik tarihi ve açıklama yok.

### 16 · Veri kuralı tanımlama · Önizleme ve kaydet
<sub>24. Ekranlar ve fonksiyonlar · F16 · B Ana veri ve kurallar · Mockup 2/2</sub>

![16 · Veri kuralı tanımlama · Önizleme ve kaydet](mockups/m24f-0407-16-veri-kurali-tanimlama-onizleme-ve-kaydet.png)

- **Mockup'tan farklar (K-142):** Önizleme ve etki sayıları yok (17 Faz 1 dışı). Tek çıkış "Kaydet"; ardından "Kurallar yeniden uygulansın mı?" sorusu.

### 17 · Kural önizleme
<sub>24. Ekranlar ve fonksiyonlar · F17 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- **Faz 1 dışı (K-142):** Önizleme Faz 1'de yoktur; kural kaydedilir ve "Kuralları yeniden uygula" ile uygulanır, sonuç validasyonda ve Kayıtlar görünümündeki hücre izinde görünür. Aşağıdaki metin ve mockup ileriki faz için kayıttır; yetki matrisinde 17 kalır, hiçbir uç noktada kullanılmaz.

- Bir kuralı kaydetmeden önce geçerli veri üzerinde deneyip hangi kayıtların nasıl değişeceğini, hangilerinin ERP ya da manuel değer nedeniyle atlanacağını göstermek; yanlış kuralın veriyi bozmasını önlemek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Kural editörü 'Önizle' · kural listesinde satır menüsü 'Önizle' (mevcut kural için yeniden)
- **01:** Koşullar geçerli veri üzerinde salt okunur çalıştırılır; hiçbir tablo yazılmaz.
- **02:** Sonuç sayılarla özetlenir: eşleşen, değişecek, aynı kalacak, ERP ezer nedeniyle atlanacak, manuel değer nedeniyle atlanacak.
- **GIRDI**
  - Kural taslağı (koşullar, sonuç, çakışma ayarları)
  - Geçerli veri versiyonu
  - Diğer aktif kurallar ve sıraları (sıra simülasyonu için)
- **03:** Satır listesi: kayıt, şu anki değer (kaynağıyla), kural sonrası değer, sonuç çipi; 'yalnız değişenler' filtresi; ilk 200 satır ekranda, tamamı Excel'e.
- **04:** Sıra simülasyonu: kural mevcut sırasında ve farklı sıralarda çalışsa sonuç değişir mi; aynı hedef alana yazan kurallar listelenir.
- **05:** Önizlemeden doğrudan 'Kaydet ve uygula' ya da editöre dönüp düzeltme; önizleme sonucu kural kaydına özet olarak eklenir.
- **ÇIKTI**
  - Önizleme özeti ve satır listesi (ekran, Excel)
  - Kural kaydında son önizleme özeti (sayılar, tarih)

### 17 · Kural önizleme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F17 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Önizleme yazmaz; geçerli veri değişmez.
  - Önizleme sonucu kaydedildiği anki veriye aittir; veri değişirse 'önizleme eski' uyarısı ve yeniden önizleme istenir.
  - Büyük tablolarda (ürün ağacı) önizleme örneklemle başlar, tam sayım arka planda tamamlanır.
  - Önizleme olmadan kural aktif kaydedilemez.
- **HATA VE ISTISNA**
  - Koşul hatalıysa (tip uyumsuz) önizleme çalışmaz, editörde hata.
  - Süre 10 sn'yi aşarsa arka plana alınır, bitince bildirim.
- **ETKISI VE TETIKLENENLER**
  - Yok; salt okunur.
  - Kural kaydında önizleme özeti.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; önizleme yazmaz.
- **ÖRNEK:** 'Torna kodları makinedir' önizlemesi: 14 eşleşen; 12 değişir (2'sinde ERP değeri kural tarafından ezilir), 1 aynı kalır, 1'inde manuel değer korunur. Sıra değişse sonuç aynı.

### 17 · Kural önizleme · Önizleme çekmecesi
<sub>24. Ekranlar ve fonksiyonlar · F17 · B Ana veri ve kurallar · Mockup 1/1</sub>

![17 · Kural önizleme · Önizleme çekmecesi](mockups/m24f-0410-17-kural-onizleme-onizleme-cekmecesi.png)

- **Sayılar önce:** Eşleşen, değişecek, aynı kalan, elle kalan; tek bakışta etki.
- **Satır satır:** Şu an (kaynak etiketiyle) → kural sonrası; sonuç çipi nedeni yazar.
- **Sıra simülasyonu:** Kuralın farklı sırada çalışması sonucu değiştirir mi; çakışan alan var mı.
- **Buradan kaydet:** Önizlemeden doğrudan kaydet ve uygula ya da Excel'e al.

### 18 · Kural sıralama ve aç / kapa
<sub>24. Ekranlar ve fonksiyonlar · F18 · B Ana veri ve kurallar · Çalışma prensibi 1/2 (Geliştirme 4.1, K-141, K-142)</sub>

- Tablonun kurallarının çalışma sırasını belirlemek ve bir kuralı silmeden kapatmak; sonraki kuralın öncekinin sonucunu gördüğünü ve aynı alanda sonuncunun kazandığını yönetmek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: System owner ve Admin · Key user görür · End user ekranı görmez
  - Nereden: Veri kuralları ekranı (04), tablo seçiliyken
- **01:** Liste Sıra ile gelir; kural satırdan sürüklenir (tutamak işarettir), hedef konum çizgiyle görünür; sıra yalnız sürükle-bırakla değişir (K-145). "Tümü" seçiliyken sıra değişmez (ipucu "Sırayı değiştirmek için tablo seçin").
- **02:** Aktif anahtarı satırdadır; pasif kural çalışmaz, listede kalır.
- **GIRDI**
  - DataRule listesi (Seq, IsActive)
- **03:** Sıra ve aktiflik taslaktır; Kaydet ile toplu ve tek işlemde yazılır, Vazgeç eski hâline döndürür (K-132); kaydedilmemiş değişiklikle çıkışta uyarı.
- **ÇIKTI**
  - Güncel Seq ve IsActive
  - Denetim izi (eski ve yeni sıra, aktiflik)
- **04:** Kayıttan sonra "Kurallar yeniden uygulansın mı?" sorusu (19).

### 18 · Kural sıralama ve aç / kapa · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F18 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Kurallar sırayla çalışır; sonraki kural öncekinin sonucunu görür (X → Y → Z).
  - Aynı alana yazan kurallarda sonuncu kazanır; engellenmez.
  - Sıra tablo başınadır; her zaman 1, 2, 3…: yeni kural, silme, sıra kaydı ve demo kuralı yüklemesinden sonra yeniden numaralanır (K-144).
  - Pasif ya da silinen kuralın etkisi bir sonraki uygulamada kendiliğinden kalkar, çünkü işlenmiş katman her çalıştırmada ham veriden kurulur (K-140).
- **HATA VE ISTISNA**
  - Sıra tablonun bütün kurallarıyla gelir; bu arada başka biri kural eklediyse ya da sildiyse kayıt reddedilir ve liste yenilenir.
- **ETKISI VE TETIKLENENLER**
  - Kendiliğinden uygulanmaz; "Kurallar yeniden uygulansın mı?" (19).
- **YENİDEN HESAPLANACAK ALANLAR:** Sıra ve aktiflik tek başına yeniden hesap gerektirmez; etkisi bir sonraki uygulamadadır (19).
- **ÖRNEK:** Stok'ta 1. kural "Durum = Serbest ise Kullanılabilir = Evet", 2. kural "Bloke = Evet ise Kullanılabilir = Hayır". 2. kural sonra çalıştığı için bloke stokta Hayır kazanır; sıra değişirse Evet kalır.

### 18 · Kural sıralama ve aç / kapa · Sürükle-bırak sıra
<sub>24. Ekranlar ve fonksiyonlar · F18 · B Ana veri ve kurallar · Mockup 1/2</sub>

![18 · Kural sıralama ve aç / kapa · Sürükle-bırak sıra](mockups/m24f-0413-18-kural-siralama-ve-ac-kapa-surukle-birak-sira.png)

- **Mockup'tan farklar (K-142):** Sıra ortak tabloda, satır tutamağıyla ya da Alt + ok ile; "Sırayı kaydet ve uygula" yerine toplu Kaydet ve ardından "Kurallar yeniden uygulansın mı?". Çakışma uyarısı ve etki sayısı yok; sağdaki özet yok.

### 18 · Kural sıralama ve aç / kapa · Kapatma onayı
<sub>24. Ekranlar ve fonksiyonlar · F18 · B Ana veri ve kurallar · Mockup 2/2</sub>

![18 · Kural sıralama ve aç / kapa · Kapatma onayı](mockups/m24f-0414-18-kural-siralama-ve-ac-kapa-kapatma-onayi.png)

- **Mockup'tan farklar (K-141, K-142):** Kapatma onayı ve gerekçe yok; Aktif anahtarı toplu kayıtla. Kural silinebilir (onay penceresiyle).

### 19 · Kural uygulama
<sub>24. Ekranlar ve fonksiyonlar · F19 · B Ana veri ve kurallar · Çalışma prensibi 1/2 (Geliştirme 4.1, K-134, K-140, K-141, K-142)</sub>

- Tablonun aktif kurallarını sırayla staging'in işlenmiş katmanında çalıştırıp alanları doldurmak; ham veriyi değiştirmeden, her çalıştırmada ham veriden başlayarak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her parti staging'e yazılınca, zincirin ilk adımı) · elle: System owner ve Admin ("Kuralları yeniden uygula", kayıttan sonraki onay) · "Yeniden valide et" (04, Key user ve üstü) aynı zinciri başlatır
  - Nereden: Excel yüklemesi ve SQL çekimi · Veri kuralları ekranı (04) · Veri yükleme çekmecesi
- **01:** Tetik gelir; "Validasyon" işi (kanal "Veri işleme") kuyruğa girer; Veri yükleme çipi "Kurallar çalışıyor".
- **02:** İşlenmiş katman kurulur: `prc.<Tablo>` boşaltılır, `stg.<Tablo>`'nun güncel satırları kopyalanır; tablonun kural izi silinir.
- **GIRDI**
  - Ham katmanın güncel satırları (`IsCurrent = 1`)
  - Tablonun aktif kuralları (Seq sırasıyla) ve koşulları
- **03:** Kurallar Seq sırasıyla çalışır: koşula uyan satırlarda (Yalnız boşsa'da hedefi boş olanlarda) sonuç hesaplanır ve yazılır; sonuç boşsa ya da değer aynıysa hücre değişmez. Değişen her hücre için kural izi (`DataRuleEffect`): son kural ve ham değer.
- **04:** Kuralın tamamını etkileyen hatada kural geri alınır, "Çalışmadı" ve nedeni yazılır, sonraki kurala geçilir. Başarılı kuralda "Çalıştı" ve zaman.
- **ÇIKTI**
  - İşlenmiş katman (`prc.<Tablo>`)
  - Kural izi (`DataRuleEffect`)
  - Kural durumu (Çalıştı / Çalışmadı, neden, zaman)
- **05:** Ardından tablo içi validasyon ve bu tabloyu okuyan tablolar arası validasyon çalışır (04, K-134); toplu çekimde tablolar arası validasyon bütün tablolar bitince.

### 19 · Kural uygulama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F19 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Ham katman hiç değişmez; her çalıştırma ham veriden başlar, formül birikmez (K-140).
  - Tek kural tek başına uygulanmaz; her zaman tablonun bütün aktif kuralları sırayla.
  - "Kuralları yeniden uygula": tablo seçiliyse o tablo (bu tabloyu okuyan tablolar arası validasyon dahil); "Tümü"de kuralı olan bütün tablolar, tablolar arası validasyon sonda.
  - Kural değişikliği kendiliğinden uygulanmaz (K-142).
  - Önizleme ve etki sayısı yoktur.
- **HATA VE ISTISNA**
  - Çalışmayan kural atlanır; öteki kurallar ve validasyon devam eder. Bölen sıfırsa o satırda hücre değişmez, kural öteki satırlarda çalışır.
  - İş düşerse işlenmiş katman önceki hâlinde kalır, çip "Valide edilemedi" (04).
- **ETKISI VE TETIKLENENLER**
  - Validasyon bulguları (04).
  - Çekmecenin Kayıtlar görünümünde kuralla değişen hücrede işaret ve ipucu: "Kural 3 · Lokasyon bayrakları · ham değer: boş".
  - Aktarım (5.2) işlenmiş katmanı okur.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **İşlenmiş katman:** `prc.<Tablo>` Her çalıştırmada ham veriden baştan
- **Kural izi:** `adm.DataRuleEffect` Her çalıştırmada yeniden
- **Validasyon bulguları:** Veri yükleme çekmecesi Kurallardan hemen sonra (04)
- **Değer kaynağı ve türetilmiş alanlar:** Ana tablolar Aktarımda (5.x)
- **ÖRNEK:** Gece çekiminde Lokasyon bayrakları Tip'ten, Stok bayrakları Durum'dan, Teklif bayrağı Sipariş tipinden dolar; "bayrak yok" ve stok durum bulguları çıkmaz. Bölen sıfır olan iki satırda formül kuralı hücreyi değiştirmez, öteki satırlarda çalışır.
- **Uygulama (4.1, K-140…K-142):** uygulandı. İşlenmiş katman `app/validation/processed.py`, kurallar `app/validation/rules_step.py` (kural başına savepoint, değişen satırlar geçici tabloda, bölen `NULLIF`), sonuç denetimi ve SQL ifadesi `app/validation/data_rule.py`. Kayıt `PUT /api/data-rules` (16, sıra 18), uygulama `POST /api/data-rules/apply` (19); çok tablolu uygulamada işler tek işlemde yazılır, grup ilk işin Id'sidir, tablolar arası validasyon sonda. Ekran 04 `screens/DataRules.tsx`.

### 19 · Kural uygulama · Uygulama sürüyor
<sub>24. Ekranlar ve fonksiyonlar · F19 · B Ana veri ve kurallar · Mockup 1/2</sub>

![19 · Kural uygulama · Uygulama sürüyor](mockups/m24f-0417-19-kural-uygulama-uygulama-suruyor.png)

- **Mockup'tan farklar (K-142):** İlerleme Veri yükleme çipinde ("Kurallar çalışıyor") ve iş panelinde; kural bazında sayı yok. Uygulama sürerken ekran kullanılabilir.

### 19 · Kural uygulama · Uygulama raporu
<sub>24. Ekranlar ve fonksiyonlar · F19 · B Ana veri ve kurallar · Mockup 2/2</sub>

![19 · Kural uygulama · Uygulama raporu](mockups/m24f-0418-19-kural-uygulama-uygulama-raporu.png)

- **Mockup'tan farklar (K-142):** Rapor yok; sonuç validasyon çekmecesinde ve hücre izinde, kural durumu (Çalışmadı ve nedeni) Veri kuralları listesinde.

### 20 · Veri kalitesi kontrolü
<sub>24. Ekranlar ve fonksiyonlar · F20 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Yüklenmiş veride (`core`) planı bozan sorunları bulup veri kalitesi uyarısı olarak tutmak: önem (Yüksek, Normal) talep zincirinden, durum (Yeni, Açık, Yok sayıldı) önceki kontrolle eşleştirmeden (K-174).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem; ayrı iş ("Veri kalitesi", Veri işleme kanalı)
  - Nereden: tam ve kısmi aktarım (05 / 06) sonunda · manuel değer girme ve kaldırma (12, 13) sonunda, o tabloda · aktarım olmasa da günde bir kez gün dönümünde (tarihli kurallar veri gelmeden de bozulur)
- **01:** Kapsam belirlenir: aktarımda aktarılan tablolar ve onları okuyan kurallar, manuel değerde o tablo, gün dönümünde hepsi.
- **02:** Takipli kurallar çalışır: validasyon kataloğunda "Veri kalitesinde takip: Evet" olan aktif Uyarı kuralları (kullanıcı kuralları dahil) `core`'un güncel satırlarında; kural metni validasyondakiyle aynıdır. `core`'da kodu kaybolan "bağlı kayıt bulunamadı" kuralı (RES.REF_SUBCONTRACTOR) işlenmiş staging'de çalışır, bulgu kaydın `core` karşılığına bağlanır.
- **GIRDI**
  - Güncel veri versiyonu (`core`)
  - Takipli Uyarı kuralları (ValidationRule.TrackQuality) ve Smartchain verisi kontrolleri
  - Önceki uyarılar ve durumları; yok saymadan sonraki kayıt değişiklikleri (FieldChange, K-173)
  - Açık talep: açık satış siparişi (aktif, açık miktarı > 0; teklif ve beklemede dahil), varsayılan parametre setinin ufkundaki tahmin
- **03:** Smartchain verisi kontrolleri çalışır: kapasitesi tanımsız kaynak (aktif ve kritik, günlük kapasite boş; K-117). Aşama 7 ekranları kendi kontrollerini ekler.
- **04:** Talep zinciri kümesi baştan hesaplanır (tek geçiş, seviye seviye): talebin malzemesi; her seviyede aktif üretim versiyonları, ağaç satırları ve bileşenleri (alternatifler dahil), rota satırları, rotadaki kaynak ve kaynak grupları, malzeme tedarikçileri; kendi ağacı olmayan üründe benzetilen ürünün ağacı ve rotası; açık üretim siparişlerinin bileşen ve operasyonları. Uyarının kaydı ya da malzemesi kümedeyse Yüksek, değilse Normal.
- **05:** Eşleştirme (kimlik kural + kayıt): ilk kez çıkan → Yeni; önceden olan → Açık (tespit tarihi korunur); Yok sayıldı korunur, kaydı yok saymadan sonra değiştiyse (ERP'den yeni versiyon ya da manuel değer) Açık olur; çıkmayan uyarı **silinir**, yok sayılmış olsa da (kapandı durumu ve geçmiş yok; aynı sorun yeniden çıkarsa Yeni gelir).
- **ÇIKTI**
  - Veri kalitesi uyarıları (DataQualityWarning): durum, önem, tablo, kayıt, kontrol, mesaj, tespit tarihi, gerekçe
  - Talep zinciri kümesi (DemandChain)
  - Ana sayfa özeti (yüksek önemde uyarı ve yeni sayısı)
- **06:** Detay kartı açılınca Talep zinciri o kayıttan yukarı (nerede kullanılıyor) çıkılarak bulunur; uyarı başına en çok 1.000 yol.

- **Uygulama (6.5, K-174):** uygulandı. `app/quality/` (kontrol `run.py`, talep zinciri `chain.py`, Smartchain kontrolleri `checks.py`); kurallar `core`'un `prc` biçimli izdüşümünde (`sqlkit.core_layer`), RES.REF_SUBCONTRACTOR işlenmiş staging'de iş anahtarıyla; iş tipi "Veri kalitesi" (Veri işleme kanalı, öncelik −1, kuyrukta bekleyenle birleşir) aktarımdan, manuel değerden sonra ve gün dönümünde; tablolar `adm.DataQualityWarning`, `adm.DemandChain`, `adm.DemandChainPath` (geçiş 0056, 0057). Ölçüm (202 malzeme): planlar hazırken 2,1 sn, soğukken 8,8 sn (4,3 sn sorgu derlemesi); iyileştirme Bekleyen kontroller'de.
- **Uygulama (7.5, K-180):** "kapasitesi tanımsız kaynak" kontrolü aktif, en az bir aktif kritik gruba üye ve günlük kapasitesi boş kaynağa bakar (kritiklik kaynak grubundadır; kontrol 7.9'da yeniden ele alınır). Talep zinciri rota ve üretim siparişi operasyonundan kaynak grubuna, gruptan grup eşleşmesiyle kaynağa iner. Kaynak grubuna taşınan ve yeni kurallar veri kalitesinde takiplidir: grup tipi tek değil, fason bayrağı çelişkisi, fasoncu bulunamadı, kaynağın gruplarının kapasite birimi farklı, kaynak farklı tipte gruplara üye, kaynak adedi gruptaki kaynak sayısından büyük, rotadaki kaynak grubu pasif, kaynak grubunda kaynak yok, kaynak hiçbir grupta yok.

### 20 · Veri kalitesi kontrolü · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F20 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Ayrı kural listesi yoktur; kontrol listesi validasyon kurallarının "Takip" ayarı ve Smartchain verisi kontrolleridir. Kural pasifleşir ya da takip kapanırsa uyarıları sonraki kontrolde silinir.
  - Önem her kontrolde yeniden hesaplanır; talebi gelen malzemenin uyarısı kendiliğinden Yüksek olur. Güvenlik stoğu zincir başlatmaz.
  - Sorun kalkınca uyarı silinir, yok sayılmış uyarı da; yok saymanın süresi yoktur, kayıt değişene kadar geçerlidir.
  - Kontrol yalnız uyarıları yazar; veriyi değiştirmez.
- **HATA VE ISTISNA**
  - Kontrol çökerse aktarım geçerli kalır; iş Hatalı olur, Sistem sağlığına düşer; uyarılar önceki hâlinde kalır.
  - Aynı anda tek kontrol çalışır; kuyrukta bekleyen varsa yenisi eklenmez.
- **ETKISI VE TETIKLENENLER**
  - Veri kalitesi ekranı (05) ve Ana sayfa özeti (9.1).
  - Ayrı bildirim (e-posta, açılır) yok.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Uyarılar:** Veri kalitesi Kapsamdaki kurallar ve tablolar için eşleştirilir; önem bütün uyarılarda
- **Talep zinciri:** DemandChain Her kontrolde baştan; yollar (DemandChainPath) silinir, kart açılınca yeniden
- **Plan:** — Kontrol planı değiştirmez
- **ÖRNEK:** Aktarımdan sonra kontrol: HAM-012'nin tedarikçi satırında iki tedarik süresi boş (MS.NO_LEADTIME). HAM-012, SO-1182'nin ağacında (MAM-002 → ALT-001 → HAM-012): uyarı Yüksek, Yeni. Ertesi gün aynı sorun sürüyor: Açık. Tedarikçi satırına manuel değer girilince sorun kalkar, uyarı silinir.

### 20 · Veri kalitesi kontrolü · Kontrol çalışıyor
<sub>24. Ekranlar ve fonksiyonlar · F20 · B Ana veri ve kurallar · Mockup 1/2</sub>

![20 · Veri kalitesi kontrolü · Kontrol çalışıyor](mockups/m24f-0421-20-veri-kalitesi-kontrolu-kontrol-calisiyor.png)

- **Mockup geçersiz (K-174):** kontrol ayrı iştir, ilerlemesi iş panelindedir; kontrol grupları ve bilerek böyle yoktur.

### 20 · Veri kalitesi kontrolü · Değişim özeti
<sub>24. Ekranlar ve fonksiyonlar · F20 · B Ana veri ve kurallar · Mockup 2/2</sub>

![20 · Veri kalitesi kontrolü · Değişim özeti](mockups/m24f-0422-20-veri-kalitesi-kontrolu-degisim-ozeti.png)

- **Mockup geçersiz (K-174):** kapanan uyarı silinir, değişim özeti ve sağdaki sayılar yoktur; durum Yeni · Açık · Yok sayıldı. Güncel mockup `plans/6.5-mockups/veri-kalitesi.html`.

### 21 · Kalite düzeltme aksiyonu
<sub>24. Ekranlar ve fonksiyonlar · F21 · B Ana veri ve kurallar · Çalışma prensibi 1/2</sub>

- Veri kalitesi uyarısından düzeltmeye geçmek: kaydı açmak, eksik alanı dolduracak veri kuralını başlatmak ya da uyarıyı gerekçeyle yok saymak; tek tek ya da toplu (K-174).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Yok say ve Yok saymayı kaldır: Key user ve üstü (21 yazma); Kural oluştur: Veri kurallarını düzenleyebilenler (16 yazma); End user listeyi ve kartı görür
  - Nereden: Veri kalitesi ekranında satırın ⋯ menüsü ve sağ tık; çoklu seçimde "Seçili n satır" grubu
- **01:** "Detay": detay kartı açılır (Kayıt; Yüksek sekmesinde Talep zinciri).
- **02:** "Kayda git": Ana veri ya da İşlem verisi ekranında tablo yalnız o kayıtla süzülmüş gelir ("Bütün kayıtları göster" filtreyi kaldırır); düzeltme manuel değerle (12) yapılır.
- **GIRDI**
  - Uyarı (kural, kayıt, alan)
  - Yok sayma gerekçesi
  - Çoklu seçim
- **03:** "Kural oluştur": Veri kuralları ekranı o tablo ve alanla yeni kural penceresini açar (19). Boş alan türü sorunlarda anlamlıdır; ötekinde pasif, nedeni ipucunda.
- **04:** "Yok say": gerekçe zorunlu; seçilen bütün uyarılara aynı gerekçe yazılır; uyarı Yok sayılan sekmesine geçer; denetim izi. Kayıt değişene kadar geçerli (ERP'den yeni versiyon ya da manuel değer); süre yok.
- **05:** "Yok saymayı kaldır": uyarı Açık olur, Yüksek ya da Normal sekmesine döner; denetim izi.
- **ÇIKTI**
  - Uyarının durumu ve gerekçesi
  - Denetim izi
- **06:** Kişiye atama ve "ERP'de düzelt" yoktur; düzeltme kaynağında (ERP) ya da Smartchain'de manuel değer ve veri kuralıyla yapılır, sonraki kontrolde uyarı kalkar.

- **Uygulama (6.5, K-174):** uygulandı. `POST /api/data-quality/ignore` (gerekçe zorunlu, toplu) ve `unignore`; denetim izine "Veri kalitesi: uyarı yok sayıldı" / "yok sayma kaldırıldı"; manuel değer kaydında yok sayılan uyarı hemen Açık; Kural oluştur Veri kuralları'nı `?tablo=&alan=&yeni=1` ile açar.

### 21 · Kalite düzeltme aksiyonu · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F21 · B Ana veri ve kurallar · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Aksiyon doğrudan veriyi değiştirmez; düzeltme 12, 15 ya da 19 üzerinden yapılır ve onların kurallarına uyar.
  - Yok say gerekçesiz yapılamaz; süre yoktur; sorun kalkınca yok sayılan uyarı da silinir.
  - Toplu Yok say her uyarıya uygulanır (önem ve kuraldan bağımsız).
- **HATA VE ISTISNA**
  - Kayıt artık yoksa Kayda git uyarı verir; uyarı sonraki kontrolde silinir.
- **ETKISI VE TETIKLENENLER**
  - Uyarının durumu; Ana sayfa özeti.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Uyarı durumu:** Veri kalitesi Yok say ve kaldır anında
- **Plan:** Senaryolar · çalışmalar Otomatik değil
- **ÖRNEK:** Normal sekmesinde numune lotlarının "Son kullanma tarihi geçmiş" üç uyarısı seçilir, sağ tık → Seçili 3 satır → Yok say, gerekçe "Numune lotları, üretimde kullanılmıyor.": üçü Yok sayılan sekmesine geçer. Lotlardan biri ERP'de değişince o uyarı yeniden Açık olur.

### 21 · Kalite düzeltme aksiyonu · Önerilen kuralı uygula
<sub>24. Ekranlar ve fonksiyonlar · F21 · B Ana veri ve kurallar · Mockup 1/3</sub>

![21 · Kalite düzeltme aksiyonu · Önerilen kuralı uygula](mockups/m24f-0425-21-kalite-duzeltme-aksiyonu-onerilen-kurali-uygula.png)

- **Mockup geçersiz (K-174):** öneri ve önizleme yok; "Kural oluştur" Veri kuralları'nın yeni kural penceresini açar.

### 21 · Kalite düzeltme aksiyonu · Bilerek böyle
<sub>24. Ekranlar ve fonksiyonlar · F21 · B Ana veri ve kurallar · Mockup 2/3</sub>

![21 · Kalite düzeltme aksiyonu · Bilerek böyle](mockups/m24f-0426-21-kalite-duzeltme-aksiyonu-bilerek-boyle.png)

- **Mockup geçersiz (K-174):** "Yok say" penceresinde yalnız Gerekçe vardır (süre ve sorumlu yok).

### 21 · Kalite düzeltme aksiyonu · Sonuç
<sub>24. Ekranlar ve fonksiyonlar · F21 · B Ana veri ve kurallar · Mockup 3/3</sub>

![21 · Kalite düzeltme aksiyonu · Sonuç](mockups/m24f-0427-21-kalite-duzeltme-aksiyonu-sonuc.png)

- **Mockup geçersiz (K-174):** kapanan uyarı listede görünmez; geri alma "Yok saymayı kaldır"dır.

### 99 · Malzeme blokajı
<sub>24. Ekranlar ve fonksiyonlar · F99 · B Ana veri ve kurallar · Çalışma prensibi (Geliştirme 7.13, K-193)</sub>

- Malzeme için belli tarihlerde yeni tedarik planı (üretim, satın alma ya da ikisi) çıkarılmasını durdurmak. Mockup yok.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü; End user görür
  - Nereden: Model kısıtları ekranı (31), üçüncü sekme "Malzeme blokajı"; tablo seçimi Kayıtlar · Geçerlilik
- **Anlam:** blokaj yalnız yeni plan önerilerini durdurur. Açık üretim siparişleri ve açık satın alma siparişleri etkilenmez; plan onları gelecek arz sayar. Ürün ağacı için ek kural yoktur: eldeki stok kullanılır; stok bitince üst ürün kendiliğinden üretilemez. Satış blokajı yoktur.
- **01:** "Yeni kayıt": malzeme (aramalı), tür (Üretim · Satın alma · Üretim ve satın alma), başlangıç, bitiş (boşsa süresiz), dönemi kapatma oranı (%) ve sebep girilir. Pencere tür ve oran boş açılır; zorunlu alan boşken Kaydet pasiftir.
- **02:** Tür malzemenin tedarik biçimine uymalıdır: üretilmeyen malzemeye (`IsProducible` Hayır) "Üretim" içeren, satın alınmayan malzemeye (`IsPurchasable` Hayır) "Satın alma" içeren tür girilmez; alan boşsa izin verilir. Pencerede uymayan seçenek pasiftir.
- **03:** Kayıt saklanır, iz bırakır (Geçmiş). Tür, tarihler, oran ve sebep tabloda da düzenlenir; lokasyon ve malzeme kayıttan sonra değişmez.
- **04:** Geçerlilik: plan dönemi başına sonuç. Bir gün, türü o tedarik biçimini kapsayan geçerli kayıtlardan herhangi biri kapsıyorsa blokajlıdır (üst üste binen kayıtlar birleşir). Blokajlı gün ÷ dönemin takvim günü, dönemi kapatma oranına eşit ya da ondan büyükse dönem kapalı, küçükse açıktır (oran %50: 30 günün 14'ü açık, 15'i ve 16'sı kapalı). Kayıtların oranları farklıysa en düşük oran geçerlidir. Üretim ve Satın alma ayrı hesaplanır.
- **GIRDI**
  - LocationId, MaterialId, HoldType, StartDate, EndDate, ClosePct, Reason (`param.MaterialHold`)
- **Senaryo (K-176):** Baz + fark. Baz'ı izleyen senaryo Baz'ın kayıtlarını okur; değiştirdiği alan fark olarak durur, Baz kaydı o senaryo için geçersiz yapılabilir, "Senaryo farkını kaldır" Baz'a döndürür. Blokajlar birleştiği için aynı malzeme ve başlangıçla iki kayıt serbesttir (senaryo çakışması kuralı uygulanmaz).
- **Kurallar:** Entegrasyon tablosu değildir: ERP'den ya da Excel'den gelmez, yüklemede ezilmez. Malzeme aktarımla kapanırsa kayıt durur ve veri kalitesinde uyarı çıkar (`SC.HOLD_ORPHAN`).
- **YENİDEN HESAPLANACAK ALANLAR:** Plan kendiliğinden değişmez; blokaj bir sonraki plan hesabında dikkate alınır. Motor değerleri motor arayüzünden okur (`PlanningData.material_holds`, docs/09); uygulanışı Aşama 10.
- **Uygulama (7.13, K-193):** uygulandı (7.13; sürüm 0.53.0, geçiş 0072, K-193; AllocationRule kaldırıldı).

### 100 · Validasyon kuralı tanımlama
<sub>24. Ekranlar ve fonksiyonlar · F100 · B Ana veri ve kurallar · Çalışma prensibi (Geliştirme 3.4, K-136)</sub>

- Staging'deki veride hangi durumun Hata, Uyarı ya da Bilgi olacağını tablo başına tanımlamak: hazır kuralları düzenlemek ya da kapatmak, kod bilmeden kullanıcı kuralı eklemek, tablonun hata eşiğini girmek. Mockup yok.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: System owner ve Admin düzenler · Key user görür · End user ekranı görmez
  - Nereden: Validasyon kuralları ekranı (27), Veri menüsü
- **01:** Liste tablo seçimiyle açılır ("Tümü" ya da bir tablo): Tablo, Kural (kullanıcı dilinde ad), Koşul (okunur cümle), Sınıf, Mesaj, Tür (Hazır / Kullanıcı), Kontrol türü (Mantıksal / Tablolar arası; varsayılan görünümde açık, K-146), Aktif; Kod kolonu varsayılan görünümde gizli, Alanlar'dan açılır. Yapısal kontroller listede görünmez, arka planda çalışır (K-139).
- **02:** Sınıf kolonu saydam pastel çiptir (Hata açık kırmızı, Uyarı açık sarı, Bilgi açık mavi-gri); tıklayınca seçim kutusu açılır. Aktif tablodan değişir. Koşulu editörle ifade edilen hazır kural (docs 04 tablosunda DÜZENLENİR "Evet") ve kullanıcı kuralı pencerede düzenlenir: ad, mesaj, koşul, sınıf, aktiflik. Hazır kuralda "İlk hâline döndür" katalogdaki hâline getirir; hazır kural silinmez. Öteki hazır kurallarda yalnız sınıf ve aktiflik değişir. Kullanıcı kuralı silinebilir.
- **GIRDI**
  - `adm.ValidationRule` ve `ValidationRuleCondition`
  - Sözleşme: tablonun alanları, tipleri, değer listeleri (koşul editörü)
  - `IntegrationEntity.ErrorThresholdPct` (seçili tablo)
- **03:** "Yeni kural" seçili tablo için kullanıcı kuralı açar. Pencere: başlığın sağında Aktif anahtarı; ad ve mesaj yan yana; sınıf üç parçalı seçim, seçili olan kendi pastel renginde. Koşul editörü (ortak bileşen; 4.2 veri kuralları da kullanır): bölüm başlığı "Koşullar"; her grup "Koşul Grubu 1, 2…" kartı, aralarında belirgin "VEYA"; her koşul tek satır (alan, operatör, değer), ikinci satırdan itibaren solda "ve"; değer kutusunun solunda "Değer / Alan" anahtarı (Alan seçilince öteki alan seçilir); Boş ve Boş değil'de değer kutusu yok. "+ Koşul ekle" grubun içinde, "+ VEYA grubu ekle" en altta ikincil düğme. Operatörler: =, ≠, >, <, ≥, ≤, İçerir, İle başlar, Listede (virgülle), Boş, Boş değil; ≠ boş değeri de kapsar. Tablolar arası kullanıcı kuralı yoktur.
- **04:** Üst şerit (docs/12 · Üst şerit): Tablo, Hata eşiği (%) ve Yeni kural; beyaz kart içinde tek satır, etiketler alanın solunda. Eşik boşsa eşik kontrolü yapılmaz (K-135). "Tümü" seçiliyken eşik ve Yeni kural pasiftir.
- **ÇIKTI**
  - Güncellenmiş kurallar ve eşik
  - Denetim izi (kural başına eski ve yeni değer)
  - "Yeniden valide et" önerisi
- **05:** Değişiklikler toplu ve tek işlemde kaydedilir (Kaydet / Vazgeç, K-132); kaydedilmemiş değişiklikle çıkışta uyarı. Kaydedince değişen tablolar için "Yeniden valide et" önerilir; kabul edilirse o tablolarda zincir (04) çalışır, iş panelinde görünür (onay bandı yok, K-139).
- **Kurallar:** Kural adı tabloda tekil; koşulsuz kullanıcı kuralı kaydedilmez; alan–alan karşılaştırmasında iki alanın tipi uyumlu olmalı; Listede değeri virgülle ayrılır. Sınıf, aktiflik ve koşul değişikliği yalnız bir sonraki validasyonda etkilidir; mevcut bulgular yeniden validasyona kadar kalır. Düzenlenmiş hazır kuralın adı, mesajı ve koşulu sürüm yükseltmesinde ezilmez (`IsCustomized`).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; etkisi bir sonraki validasyondadır (04).
- **ÖRNEK:** Admin, Malzeme için "Minimum lot boş değil ve Maksimum lot boş" (VE) VEYA "Lot katı > Maksimum lot" kullanıcı kuralını Uyarı olarak ekler, "Güvenlik stoğu maksimum stoktan büyük" kuralının koşuluna "Maksimum stok > 0" ekler, "Güvenlik stoğu hem miktar hem gün" kuralını kapatır, eşiği %2 yapar, kaydeder ve "Yeniden valide et"i onaylar.
- **Uygulama (3.4, K-139):** uygulandı. Sınıf ve aktiflik tablo içinde, toplu kayıtla (K-132); kural penceresi (kullanıcı kuralı, düzenlenebilir hazır kural, İlk hâline döndür, silme) tek kayıtla. Kaydedince değişen tablolar için "Yeniden valide et" onayı. Eşik seçili tablonun şeridinde, toplu kayıtla. Kural kodu: hazır kuralda katalog kodu, kullanıcı kuralında KUL-n.

### 101 · Dünden bugüne
<sub>24. Ekranlar ve fonksiyonlar · F101 · A Veri alma · Çalışma prensibi</sub>

- ERP'den gelen verinin önceki güne göre ne kadar ve nasıl değiştiğini görmek; sessiz veri kaybını ve beklenmeyen değişiklikleri fark etmek. Karşılaştırma ham veriyle yapılır, veri kurallarının etkisi karışmaz.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Bütün roller görür; End user salt okunur
  - Nereden: Veri grubunda Dünden bugüne ekranı
- **01:** Yükleme sonrası tablo validasyon işinin başında tablonun son hâli ile önceki günün son hâli karşılaştırılır, sonuç saklanır.
- **02:** "Bugün" tablonun güncel hâli, "dün" son verinin gününden önceki günlerde işlenen son partinin anındaki hâlidir; o gün veri gelmediyse daha eski bir gün alınır, tarih ekranda yazar. Aynı gün gelen yeni yükleme "dün"ü değiştirmez.
- **03:** Üst tabloda satır seçilince Yeni gelenler, Gelmeyenler ve Güncellenenler açılır.
- **Uygulama (5.5b, K-160):** uygulandı. Ekle / güncelle yüklemesi "gelmeyen" üretmez; Tam yüklemede ön kontrolde düşen satır "gelmeyen" sayılmaz. Etiketsiz ek alanlar karşılaştırılmaz. Hesap düşerse satırda "Hesaplanamadı" yazar, validasyon sürer. Ana sayfa özet sayıları aynı API'den alır; bağlantı ana sayfa adımında.

### 102 · İşlem verisi görüntüleme
<sub>24. Ekranlar ve fonksiyonlar · F102 · B Ana veri ve kurallar · Çalışma prensibi (6.1, K-169)</sub>

- Aktarılan işlem verisini plan öncesi kontrol için görmek: siparişler, tahminler, projeler, stok, ödünç, üretim siparişleri, satın alma siparişleri, çalışan izinleri.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Bütün roller görür; End user salt okunur
  - Nereden: Veri grubunda İşlem verisi ekranı (29)
- **01:** Sekme aktarım grubudur (Talep, Stok, Üretim, Satın alma, İzin); çok tablolu sekmede tablo araç çubuğunun başındaki açılır listeden seçilir.
- **02:** Liste geçerli veri versiyonundan okunur; ilişkiler kodla görünür, Standart görünümde aktarılan bütün alanlar açıktır.
- **KURALLAR VE SINIRLAR**
  - Salt okunur: işlem verisi Smartchain'de değiştirilmez, ERP'de düzeltilir.
  - Miktarlar malzemenin temel biriminin ondalığıyla; üretim siparişi operasyonunun tüketimleri kaynağın kapasite biriminin.
- **Uygulama (6.1, K-169):** uygulandı.

### C · Parametre
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **22 · Parametreler:** Senaryonun planlama parametrelerini ve hedeflerini yönetmek; her senaryo parametrelerinin tamamını taşır (K-175).
- **23 · Zaman yapısı:** Senaryonun ufkunu ve dönem dizisini tanımlamak (dönem tipi, kapsam, kapsam birimi); tarihler plan başlangıcından hesaplanır. Parametreler ekranının Zaman başlığı (K-175).
- **24 · Kapasite yönetimi:** Kaynak kapasitesini etkileyen veriyi Kapasite yönetimi ekranında (7.9, K-167) yönetmek: verim, dönem üst limitleri, fazla mesai limitleri; parametre değil veridir.
- **25 · Öncelik yönetimi:** Müşteri, proje ve sipariş satırı için 1–5 öncelik grubunu girmek; talebin geçerli öncelik grubunu sabit hiyerarşiyle hesaplamak (K-195).
- **26 · Uyarı eşikleri:** (7.11, K-190: dört kategoride uyarıların kademeli eşiği, önemi ve aktifliği senaryo bazında; eski tanım geçersiz) Yedi kategorideki uyarıların eşiklerini, önem seviyelerini, mesaj şablonlarını ve görünürlüğünü set bazında yönetmek; motorun hangi durumda uyarı üreteceğini parametrik kılmak (veri kalitesi kontrolünün eşiği yoktur, K-174).
- **27 · Senaryo yönetimi:** Kopyalayarak yeni senaryo açmak, yeniden adlandırmak, pasif yapmak, silmek, Baz'dan ayırmak; senaryolar arasında geçmek (K-177).
- **28 · Gece çalışsın ve gece sırası:** Senaryonun gece akışında hesaplanıp hesaplanmayacağını ve gece çalışanların sırasını belirlemek (K-177).

### 22 · Parametreler
<sub>24. Ekranlar ve fonksiyonlar · F22 · C Parametre · Geliştirme 7.1 (K-175)</sub>

- Senaryonun planlama parametrelerini yönetmek. "Parametre seti" ayrı bir kavram değildir: her senaryo parametrelerinin tamamını kendisi taşır, senaryolar arasında paylaşılan set yoktur (K-175). Eski mockuplar (m24f-0431…0433) geçersiz; güncel mockup `plans/7.1-mockups/parametreler.html`.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (okuma ve yazma); End user ekranı görmez
  - Nereden: Parametreler ekranı (06); ekran bağlam çubuğunda seçili senaryonun parametrelerini gösterir, ekranda ayrıca senaryo seçimi yoktur
- **01:** Şeritte ana başlıklar: Model · Hedefler · Talep · Malzeme · Kapasite · Planlama ufku · Plan kararlılığı · Uyarı eşikleri (7.11, K-190).
- **02:** Form başlığında solda alt başlıklar, sağda sıkı kart; değer değişince Kaydet ve Vazgeç etkinleşir (kartın altında, sağda). Tek alt başlıklı başlıkta sol menü yoktur.
- **03:** "Kaydet" yalnız değişen parametreleri yazar; biri geçersizse hiçbiri yazılmaz, sorun alanın altında gösterilir.
- **04:** Kaydedilmemiş değişiklikle başka alt başlığa, başlığa ya da ekrana geçilirse uyarı çıkar (K-132).
- **05:** Her değişiklik denetim izine yazılır (parametre, eski → yeni). Kayıtta not istenmez; set sürümü ve değişiklik özeti penceresi yoktur.
- **06:** Yeni değerler bir sonraki plan hesabında geçerlidir.
- **GIRDI**
  - Senaryo (7.1'de yalnız Baz)
  - Parametre değerleri, hedeflerin sırası, süre bütçesi, ödün payı ve aktifliği
- **ÇIKTI**
  - PlanningSetting (senaryo, anahtar, değer), ObjectiveDefinition (senaryonun hedefleri)
  - Denetim izi: "Parametre değişikliği", "Hedef değişikliği"

### 22 · Parametreler · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F22 · C Parametre · Geliştirme 7.1 (K-175)</sub>

- **Baz senaryo:** kurulumda tek senaryo "Baz" gelir, görünür başlangıç değerleriyle; kullanıcı değiştirir. Baz silinemez ve pasif yapılamaz. Senaryo yönetimi (kopyalayarak yeni senaryo, yeniden adlandırma, pasif, silme, "Gece çalışsın", gece sırası, senaryolar arası geçiş) ayrı adımdadır (fonksiyon 27, 28); şema şimdiden parametreleri senaryoya bağlar.
- **Parametre kataloğu** (`app/params/catalog.py`; test bu tabloyla karşılaştırır). Değerler `PlanningSetting`'te metin olarak durur: Evet/Hayır "1"/"0", seçenek ekrandaki adıyla; boş bırakılabilen sayının satırı yoktur.

| ANAHTAR | BAŞLIK | PARAMETRE | DEĞERLER | BAŞLANGIÇ |
|---|---|---|---|---|
| `ModelType` | Model › Model tipi | Model tipi | LP · MILP | LP |
| `ProductionMinLot` | Model › Model tipi | Üretimde minimum lot | Evet · Hayır | Hayır |
| `ProductionLotMultiple` | Model › Model tipi | Üretimde lot katı | Evet · Hayır | Hayır |
| `ProductionMaxLot` | Model › Model tipi | Üretimde maksimum lot | Evet · Hayır | Hayır |
| `RoundPurchaseToLot` | Model › Model tipi | Satın alma planını sipariş lotuna yuvarla | Evet · Hayır | Evet |
| `CustomAllocation` | Model › Çözüm | Özel alokasyon | Dikkate al · Dikkate alma | Dikkate al |
| `OptimalityGapPct` | Model › Çözüm | Optimality gap (%) | sayı | 1 |
| `MrpWarmStart` | Model › Çözüm | MRP ile başlangıç çözümü | Evet · Hayır | Evet |
| `FullPeggingMethod` | Pegging | Full pegging yöntemi | FIFO · Talep termini | FIFO |
| `IncludeFirmOrders` | Talep › Plana giren talep | Kesin sipariş | Evet · Hayır | Evet |
| `IncludeQuotes` | Talep › Plana giren talep | Teklif | Evet · Hayır | Hayır |
| `IncludeOnHold` | Talep › Plana giren talep | Beklemedeki sipariş | Evet · Hayır | Hayır |
| `IncludeForecast` | Talep › Plana giren talep | Tahmin | Evet · Hayır | Evet |
| `PastDueDemand` | Talep › Karşılama | Geçmiş tarihli açık talep | Gecikmiş say · Bugüne çek | Gecikmiş say |
| `AllowPartialFulfillment` | Talep › Karşılama | Kısmi karşılama | Evet · Hayır | Evet |
| `MaxLatenessDays` | Talep › Karşılama | En fazla gecikebilecek gün | tam sayı | boş |
| `MaterialConstraint` | Malzeme › Kısıt ve stok | Malzeme kısıtı | Evet · Hayır | Evet |
| `UseQualityStock` | Malzeme › Kısıt ve stok | Kalitedeki stok kullanılabilir | Evet · Hayır | Hayır |
| `MaxStockMode` | Malzeme › Kısıt ve stok | Maksimum stok | Kısıt · Yalnız uyarı | Yalnız uyarı |
| `SafetyStockMode` | Malzeme › Güvenlik stoğu | Güvenlik stoğu | Dikkate alma · Esnek hedef · Kesin kısıt | Esnek hedef |
| `SafetyStockBasis` | Malzeme › Güvenlik stoğu | Güvenlik stoğu ve stok gün kapsamı ikisi de doluysa | Büyük olan · Yalnız miktar · Yalnız gün | Büyük olan |
| `SupplierSelectionRule` | Malzeme › Tedarik | Tedarikçi seçim kuralı | En kısa tedarik süresi · Öncelik | Öncelik |
| `OpenSupplyDate` | Malzeme › Tedarik | Açık tedarikin tarihi | Teyit tarihi · İstenen tarih | Teyit tarihi |
| `PastDueSupply` | Malzeme › Tedarik | Tarihi geçmiş açık tedarik | Bugüne çek · Plana alma | Bugüne çek |
| `ResourceConstraint` | Kapasite | Kaynak kısıtı | Kısıtsız · Kısıtlı · Kısmi | Kısıtlı |
| `UseOvertime` | Kapasite | Ek mesai | Evet · Hayır | Hayır |
| `UseSubcontracting` | Kapasite | Fason | Evet · Hayır | Hayır |
| `LaborConstraint` | Kapasite | İşçi kısıtı | Evet · Hayır | Hayır |
| `ReportAxisSameAsPlan` | Planlama ufku › Raporlama ekseni | Raporlama ekseni planla aynı | Evet · Hayır | Evet |
| `WeekStart` | Planlama ufku › Takvim ayarları | Hafta başlangıcı | Pazartesi · Salı · Çarşamba · Perşembe · Cuma · Cumartesi · Pazar | Pazartesi |
| `PlanStart` | Planlama ufku › Takvim ayarları | Plan başlangıcı | Bugün · Veri versiyonunun tarihi | Bugün |
| `BucketDate` | Planlama ufku › Takvim ayarları | Dönem içi tarih | Dönem başı · Dönem sonu | Dönem sonu |
| `FixPeriod` | Plan kararlılığı | Sabit dönem | tam sayı | 0 |
| `FixPeriodUnit` | Plan kararlılığı | Sabit dönem birimi | Gün · Hafta · Ay | Gün |
| `OpenWorkOrders` | Plan kararlılığı | Açık üretim siparişleri | Sabit · Yalnız öteleme önerisi · Serbest | Yalnız öteleme önerisi |
| `OpenPurchaseOrders` | Plan kararlılığı | Açık satın alma siparişleri | Sabit · Öneri üret | Sabit |
| `KeepLockedRecords` | Plan kararlılığı | Sabitlenmiş kararlar korunsun | Evet · Hayır | Evet |

**Pegging (7.17, K-201; uygulandı, sürüm 0.60.0).** Parametreler'in Pegging sekmesi pegging'in sıralama ayarlarını tutar; hesap bu ayarları Aşama 10'da okur. "Full pegging yöntemi" yukarıdaki tablodadır. İki ölçüt listesi `param.PeggingCriterion`'dadır: **İhtiyaç sırası** (Dönem · Kesin sipariş · Teklif · Beklemedeki sipariş · Tahmin · Üretim siparişi · Üretim planı · Öncelik grubu · İhtiyaç tarihi · Sipariş no) ve **Tedarik sırası** (Dönem · Stok · Kalitedeki stok · Üretim siparişi · Satın alma siparişi · Tedarik tarihi · Üretim planı · Satın alma planı · Son kullanma tarihi). İki listede aynı adlı türler (Üretim siparişi, Üretim planı) kendi tarafındadır: ihtiyaçta üretim ihtiyacı, tedarikte üretim girişi (K-212). Ölçütler yukarıdan aşağı uygulanır; kullanıcı yalnız sırayı ve yönlü ölçütün yönünü (Artan · Azalan; arzda Dönem'de ayrıca İhtiyaca en yakın) değiştirir. Talep türleri Hedefler'deki türlerle aynı kaynaktandır. "Özel alokasyon" model parametresidir (Model › Çözüm); model de pegging de ona uyar.

- **Model:** üretim lot kuralları (minimum lot, lot katı, maksimum lot) yalnız MILP'te uygulanır; LP'de anahtarlar pasif ve gridir, değerleri korunur. Satın alma kararı modelde süreklidir; öneri sonradan sipariş lotuna yuvarlanır (K-27).
- **Talep:** "Plana giren talep" alt başlığında talep tipleri ayrı ayrı açılır (Kesin sipariş, Teklif, Beklemedeki sipariş, Tahmin; K-60, K-127). "En fazla gecikebilecek gün" boşsa sınırsızdır.
- **Malzeme:** güvenlik stoğu ve stok gün kapsamı ikisi de doluysa hangisinin geçerli olacağı (K-113); tedarikçi seçim kuralı (K-118); teyit tarihi boş açık arzda istenen tarih kullanılır; tarihi geçmiş açık arz bugüne çekilir ya da plana alınmaz.
- **Kapasite:** kaynak kısıtı, fazla mesai, fason ve işçi kısıtı anahtarları. Limitler ve verim parametre değil veridir: Kapasite yönetimi (7.9).
- **Plan kararlılığı:** sabit dönem değer ve birimdir (Gün, Hafta, Ay), ekranda tek satırda. Sınırı Planlama ufku'ndaki kapsam kuralıyla hesaplanır: plan başlangıcından başlar; Hafta ve Ay'da içinde bulunulan hafta ya da ay sayıya dahildir ve periyot takvim sınırında biter; 0 sabit dönem yok demektir. Kayıtlı değerin son günü alanın altında yazılır. Ayrıca açık üretim siparişleri (Sabit, Yalnız öteleme önerisi, Serbest), açık satın alma siparişleri ve "Sabitlenmiş kararlar korunsun" (planlamacının sabitlediği kararlar; docs'ta eski adı "kilit").
- **Hedefler (leksikografik, ağırlık yok; K-175, K-196):** hedef türleri sabittir; **hedef listesi tamamen kullanıcınındır**: sistem kendiliğinden satır üretmez, bölmez, kaldırmaz, süre paylaştırmaz. Her satır bir hedef ve bir kapsamdır ve ayrı bir çözüm adımıdır. Sıra sürüklenir (farklı hedeflerin satırları iç içe olabilir), motor aktif satırları sırayla çözer. Satır: Sıra · Grup · Hedef · Kapsam · Açıklama · Süre bütçesi (sn) · Ödün payı (%; üst hedeften verilebilecek en çok ödün, 0 = katı) · Aktif. Kapalı satır çözülmez; sırası, süresi ve payı boştur, listenin sonunda durur. Altta toplam: satır sayısı ve süre; senaryonun süre bütçesi aktif satırların sürelerinin toplamıdır, ayrı bir senaryo süre parametresi yoktur. Süre 1 ya da daha büyük tam sayı, ödün payı 0–100. Liste boş olabilir; satır varsa en az biri aktiftir (Kaydet'te denetlenir).
- **Hedefler, grupları, eksenleri ve başlangıç değerleri** (türün süresi başlangıçta aktif gelen satırlarına eşit bölünür; toplam 1.140 sn):

| KOD | HEDEF | GRUP | EKSEN 1 | EKSEN 2 | SÜRE BÜTÇESİ (sn) | ÖDÜN PAYI (%) | AKTİF |
|---|---|---|---|---|---|---|---|
| UNMET_DEMAND | Karşılanmayan talep | Talep | Talep türü: Kesin sipariş · Teklif · Beklemedeki sipariş · Tahmin | Öncelik grubu: 1–5 | 420 | 0 (Tahmin satırı 2) | Evet |
| LATENESS | Gecikme | Talep | Talep türü | Öncelik grubu | 420 | 0 (Tahmin satırı 2) | Evet |
| SAFETY_STOCK | Güvenlik stoğunun altı | Malzeme | Malzeme seviyesi: Hammadde · Yarı mamul · Nihai ürün | Malzeme grubu: verideki gruplar | 60 | 5 | Evet |
| OVERTIME | Ek mesai | Kaynak | Kaynak grubu tipi: İşçi · Makine · Diğer (Fason sunulmaz) |  | 60 | 5 | Evet |
| SUBCONTRACT | Fason | Diğer | kapsam almaz |  | 60 | 5 | Evet |
| OVER_TARGET_LOAD | Hedef doluluğun üstü | Kaynak | Kaynak grubu tipi: İşçi · Makine · Fason · Diğer |  |  |  | Hayır |
| ALTERNATIVE | Alternatif önceliği | Diğer | kapsam almaz |  | 60 | 5 | Evet |
| EARLY_BUILD | Erken üretim ve stok | Malzeme | Malzeme seviyesi | Malzeme grubu | 60 | 5 | Evet |
| PLAN_DEVIATION | Önceki plandan sapma | Diğer | kapsam almaz |  |  |  | Hayır |

- **Kalkan türler (K-196):** "Karşılanmayan tahmin" ve "Tahmin gecikmesi" yoktur; talep türü Tahmin olan satırlarla anlatılır (süreleri talep hedeflerine eklendi: 300 + 120 = 420). **Tahmin satırlarının ödün payı korunur:** başlangıç düzeninde talep hedeflerinin Tahmin satırı eski başlangıç değeriyle (%2) gelir (öteki talep satırları %0); geçişte mevcut senaryoların Tahmin satırları kendi değerini taşır. Sessizce 0'a inmez.
- **Sınıflar:** talep türü sipariş satırında teklif işaretliyse Teklif (beklemede de işaretli olsa), değilse beklemedeyse Beklemedeki sipariş, değilse Kesin sipariş; tahmin satırı Tahmin. Öncelik grubu, Öncelik yönetimi'nin geçerli öncelik grubudur (fonksiyon 25). Kaynak grubu tipi dört bayraktan (İşçi, Makine, Fason, Diğer) tam biri işaretliyse odur; değilse belirsizdir.
- **Kapsam:** eksenlerdeki seçimlerin çarpımıdır. Seçim yapılmayan eksen "tümü" demektir ve kapsamda yazılmaz; kapsamda yalnız seçilenler, kategori adıyla yazar ("Talep türü: Kesin sipariş, Teklif · Öncelik grubu: 1, 2, 3"). Hiç seçim yoksa satır hedefin tamamını kapsar ("Tümü"). Bir eksende hepsini seçmek ile hiç seçmemek aynıdır: o eksen kapsama yazılmaz (malzeme grubunda "hepsi", verideki grupların tamamıdır). Kapsam almayan hedeflerde (Fason, Alternatif önceliği, Önceki plandan sapma) kapsam yoktur.
- **Örtüşme ve boşluk:** kapsamlar örtüşebilir: aynı hedef, aynı ya da kesişen kapsamla birden çok satırda olabilir (kullanıcı aynı talebi sırayla birden fazla hedefe koyabilir); örtüşen satırlar ayrı ayrı hesaplanır. Hiçbir satırın kapsamadığı kayıt hiçbir hedefe girmez: tanımlanmayan kapsam için amaç fonksiyonu yoktur ve uyarı verilmez. Ana satır, "Kalanlar", kendiliğinden bölme ve süre paylaştırma yoktur.
- **Belirsiz sınıf:** bir eksende sınıfı belirsiz kayıt (malzeme seviyesi ya da grubu boş malzeme; tipi belirsiz kaynak grubu) yalnız o ekseni "tümü" olan satırlara girer. Ek mesaide fason grupları da öyledir (Fason sunulmaz).
- **Yeni hedef tanımla:** pencere (aşağıda). Yeni satır listenin sonuna (aktiflerin sonuna), aktif olarak eklenir; yerini kullanıcı sürükleyerek belirler. Süre bütçesi ve ödün payı zorunludur (varsayılan yok, K-138).
- **Düzenle:** satır menüsünden; satırın mevcut seçimleriyle aynı pencere açılır (grup, hedef, kapsam, açıklama, süre, ödün payı). Kapalı satırda süre ve ödün payı boştur ve pencerede düzenlenmez (satır açılınca tabloda girilir).
- **Hedefi sil:** her satır silinebilir; silinen satırın kapsamı başka satıra geçmez.
- **Pencere (pencere ve form standardı):** alan sırası Grup (Talep · Malzeme · Kaynak · Diğer) → Hedef (seçilen gruba göre süzülür) → kapsam seçimleri (hedefin eksenleri; aramalı çoklu seçimli liste) → Açıklama → Süre bütçesi → Ödün payı. Grup ve Hedef aramalı seçimdir; seçilmeden önce boştur, listelerde boş seçenek yoktur. Seçim yapılmayan (ya da hepsi seçilen) kapsam alanı "tümü" demektir. Zorunlu alan eksikken "Tanımla" (düzenlemede "Kaydet") pasiftir, mesaj gösterilmez. Seçenek işaretlenirken pencerenin boyutu değişmez; kapsam almayan hedefte kapsam satırı yoktur (pencere bir kez kısalır).
- **Plana alınmayan talep türü:** Parametreler › Talep'te kapalı türlerden oluşan satır durur ama motor o sınıfı aramaz. Ekranda ayrı görünümü ve ipucu yoktur: soluk yalnız "kapalı satır" demektir (kapalı satırın tamamı aynı solukta). Kapsamdaki kayıt sayısı gösterilmez.
- **Başlangıç düzeni** (yeni kurulum ve sentetik yüklemenin açtığı senaryolar; 24 satır): talep hedefleri talep türüne, malzeme hedefleri malzeme seviyesine, kaynak hedefleri kaynak grubu tipine göre ayrı satırlarda; kapsam almayan hedefler birer satır. Sıra: Karşılanmayan talep · Kesin sipariş, Gecikme · Kesin sipariş, sonra öteki talep türleri aynı ikiliyle; Güvenlik stoğunun altı (Nihai ürün · Yarı mamul · Hammadde); Ek mesai (İşçi · Makine · Diğer); Fason; Alternatif önceliği; Erken üretim ve stok; kapalılar sonda. Plana alınmayan türlerin satırları ve kurulumda kapalı hedefler (Hedef doluluğun üstü, Önceki plandan sapma) kapalı gelir. Talep ayarlarının başlangıç değerleriyle (Tahmin planda; Teklif ve Beklemedeki sipariş değil) 15 satır aktiftir.
- **Başlangıç düzenine getir:** onaylı işlem; senaryonun hedef satırları, senaryonun o andaki Talep ayarlarına göre başlangıç düzeniyle baştan yazılır (kullanıcının satırları, sıra, süre ve açıklamalar silinir).
- **İşlemler ve taslak:** "Yeni hedef tanımla", "Düzenle", "Hedefi sil" ve "Başlangıç düzenine getir" hemen yazılır; tabloda kaydedilmemiş değişiklik (sıra, süre, ödün payı, aktiflik) varken dördü de pasiftir.
- **Mevcut senaryolar:** geçiş 0075 en az değişiklikle taşıdı (her hedefin satırı ve iki Tahmin satırı; sıra, süre, ödün payı ve aktiflik değişmez). Geçiş 0076 ana satır kavramını kaldırır: "Kalanlar" satırı içerdiği türleri açıkça yazan normal satıra dönüşür (ör. Talep türü: Kesin sipariş, Teklif, Beklemedeki sipariş); ayrımı olmayan hedefin satırı kapsamsız ("Tümü") kalır; sıra, süre ve ödün payı korunur. Hiçbir türü kalmamış "Kalanlar" satırı (başlangıç düzenindeki kapalı satırlar) kaldırılır.
- **Uygulama (7.14b, K-196):** uygulandı (sürüm 0.56.0). `app/params/objectives.py` (kapsam, `rows_of`, ekleme, düzenleme, silme, başlangıç düzeni), `POST /api/parameters/objectives`, `PUT` ve `DELETE /api/parameters/objectives/{id}`, `POST /api/parameters/objectives/reset`; geçiş 0075 ve 0076; ekran `screens/Objectives.tsx`.
- **Parametre olmayanlar:** tedarikçi limiti Model kısıtları ekranının ikinci sekmesidir (7.12, K-191) ve malzeme blokajı aynı ekranın üçüncü sekmesidir (7.13, K-193); fazla mesai limitleri, fason limitleri, kısıtsız kaynak dönem limiti ve verim Kapasite yönetimi'ndedir (7.9). Talep çarpanı parametre değildir, sipariş üzerinde bir fonksiyon olarak ayrıca ele alınır; tahmin tüketimi ileriki fazdadır.
- **Hata durumları:** geçersiz değer (liste dışı seçenek, sayı olmayan değer, sınır dışı) kaydı durdurur; bilinmeyen anahtar reddedilir.
- **YENİDEN HESAPLANACAK ALANLAR:** kayıt hesap başlatmaz; bir sonraki plan hesabı (gece ya da çalışma) yeni değerleri okur. Veri kalitesinin tahmin ufku bir sonraki kontrolde güncellenir.
- **Uygulama (7.1, K-175):** uygulandı. `app/params/` (katalog, servis), `GET/PUT /api/parameters`, `GET/PUT /api/parameters/objectives`; geçiş 0058 (parametre seti kalktı, Baz açıldı). Motor `ScenarioParameters` ile okur (docs/09).

### 23 · Zaman yapısı
<sub>24. Ekranlar ve fonksiyonlar · F23 · C Parametre · Geliştirme 7.1 (K-175)</sub>

- Senaryonun planlama ufkunu ve dönem dizisini tanımlamak. Ayrı ekran değildir: Parametreler ekranının "Planlama ufku" başlığıdır (alt başlıklar Ufuk ve dönemler · Raporlama ekseni · Takvim ayarları). Eski mockuplar (m24f-0434, 0435) geçersiz; güncel mockup `plans/7.1-mockups/parametreler.html`.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Parametreler › Planlama ufku
- **01:** Ufuk ve dönemler bir tablodur; her satır ufkun bir parçasıdır: Sıra · Dönem tipi · Kapsam (sayı) · Kapsam birimi · Başlangıç · Bitiş. Dönem tipi dönemlerin büyüklüğü, kapsam o parçanın ne kadar sürdüğüdür.
- **02:** Kullanıcı tarih girmez. Başlangıç ve Bitiş düzenlenemez; plan başlangıcına göre hesaplanan sonuçtur ve her gün kendiliğinden kayar.
- **03:** Satır eklenir, silinir, sırası sürüklenir; değişiklik taslaktır, tarihler, alttaki ufuk şeridi ve dönem listesi taslağa göre kaydetmeden güncellenir. Kaydet ve Vazgeç tablonun altında, sağda.
- **Dönem listesi:** parça tablosunun ve şeridin altında, hesaplanan dönemlerin salt okunur tablosu: Dönem (1, 2, …) · Başlangıç · Bitiş · Dönem tipi · Gün sayısı. Kısa hafta ve yarım ay burada görünür. Raporlama ekseninde de aynı liste.
- **04:** Raporlama ekseni planla aynıdır ya da aynı yapıda ayrı bir dizidir. "Planla aynı" kapatılınca ikinci tablo kaydetmeden hemen açılır, açılınca hemen kapanır; kayıt yine Kaydet iledir.
- **05:** Takvim ayarları: hafta başlangıcı, plan başlangıcı (bugün ya da veri versiyonunun tarihi), dönem içi tarih (dönem başı ya da dönem sonu).
- **06:** Kayıt denetim izine yazılır ("Dönem dizisi değişikliği": eski dizi → yeni dizi).
- **GIRDI**
  - Parçalar: dönem tipi (Gün · Hafta · Ay · Çeyrek · Yıl), kapsam, kapsam birimi (Gün · Hafta · Ay · Çeyrek · Yıl)
  - Hafta başlangıcı, plan başlangıcı, dönem içi tarih; raporlama ekseni
- **ÇIKTI**
  - TimeBucketDefinition (senaryo, eksen, sıra, dönem tipi, kapsam, kapsam birimi)
  - Hesaplanan parça ve dönem tarihleri (saklanmaz; `app/params/horizon.py`)

### 23 · Zaman yapısı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F23 · C Parametre · Geliştirme 7.1 (K-175)</sub>

- **İki yazım:**
  - "Hafta · 3 · Ay" + "Ay · 6 · Ay": içinde bulunulan ay + 2 ay haftalık, sonra 6 ay aylık.
  - "Hafta · 12 · Hafta" + "Ay · 6 · Ay": 12 hafta haftalık, sonra 6 ay aylık.
  - "Gün · 14 · Gün": 14 gün, günlük.
- **Kapsam:** parça öncekinin bittiği günün ertesinde başlar (ilki plan başlangıcında). Kapsam birimi Gün ise parça o kadar gün sürer. Hafta, Ay, Çeyrek ya da Yıl ise içinde bulunulan hafta, ay, çeyrek ya da yıl sayıya dahildir ve parça o birimin takvim sınırında biter (hafta sonu, ay sonu, çeyrek sonu, yıl sonu). Örnek: "Ay · 2 · Çeyrek" içinde bulunulan çeyrek ve izleyen çeyrek boyunca aylık; "Çeyrek · 1 · Yıl" yıl sonuna kadar çeyreklik.
- **Dönemler takvime oturur:** haftalık dönemler hafta başlangıcı gününde başlar; aylık dönemler ay sonunda biter (çeyrek ve yıl da öyle). Parçanın başında ya da sonunda sınıra denk gelmeyen dönem kısa kalır ve kabul edilir: ay sonunda biten haftalık parçanın son haftası kısa olabilir; haftalık parça ay ortasında biterse aylık parçanın ilk dönemi yarım aydır ve sayıya dahildir. Böylece dönem sınırları günden güne kaymaz.
- **Denetimler:** en az bir satır; kapsam en az 1; kapsam birimi dönem tipinden küçük olamaz (çeyrek ve yıl dönem tipinde kapsam birimi Ay, Çeyrek ya da Yıl olabilir); dönemler inceden kabaya sıralanır (Gün, Hafta, Ay, Çeyrek, Yıl), ters sıra olmaz. Dönem tipleri plan ve raporlama ekseninde aynıdır.
- **Başlangıç değeri:** Hafta · 3 · Ay + Ay · 6 · Ay; hafta başlangıcı Pazartesi; plan başlangıcı bugün; dönem içi tarih dönem sonu; raporlama ekseni planla aynı.
- **Örnek (plan başlangıcı 16.11.2026 Pazartesi):** Hafta · 3 · Ay → 16.11.2026–31.01.2027, 11 hafta; Ay · 6 · Ay → 01.02.2027–31.07.2027. Hafta · 12 · Hafta → 16.11.2026–07.02.2027; ardından Ay · 6 · Ay → 08.02.2027–31.07.2027, ilk dönem 08.02–28.02 (yarım ay).
- **Etkiler:** motor ve raporlar dönem dizisini buradan okur; veri kalitesinin tahmin ufku (K-174) Baz senaryonun plan dizisinin son günüdür.
- **Açık kalanlar:** dönemden uzun operasyonun bölünmesi ve sabit dönemin dönemlerle ilişkisi motor tasarımında (Aşama 10).
- **Uygulama (7.1, K-175):** uygulandı. `app/params/horizon.py`; `GET/PUT /api/parameters/time-buckets/{plan|rapor}`, `POST …/preview` (taslağın tarihleri ve dönem listesi); `TimeBucketDefinition.Axis` ve `SpanUnit` (geçiş 0058).

### 24 · Kapasite yönetimi
<sub>24. Ekranlar ve fonksiyonlar · F24 · C Parametre · Çalışma prensibi 1/3</sub>

- Kaynak kapasitesini etkileyen veriyi Kapasite yönetimi ekranında (7.9, K-167) yönetmek: kaynak × dönem verim, kısıtsız kaynak ve fason için dönem üst limitleri, vardiya × dönem fazla mesai limitleri. Bunlar parametre değil veridir; senaryoya bağlıdır (`ScenarioDefinitionId`, K-175).

- **Kapsam (K-167):** Kapasite yönetimi ekranına (7.9) döner. Kayıt yerinde güncellenir, yeni veri versiyonu açmaz.
- **Uygulama (7.5, K-180):** vardiya kavramı kalktı: vardiya tanımı, vardiya planı, "kapasite kaynağı", paralel adet ve vardiyaya bağlı fazla mesai limiti (`OvertimeLimit`) yoktur; aşağıdaki "vardiya × dönem" anlatımı geçersizdir, ek mesai limiti 7.9'da yeniden tasarlanır. Sonraki adımın kararları: kapasite kaynakta hesaplanır, grupta toplanır; plan ve yük kaynak grubu düzeyindedir; kapasite girişleri senaryolu ayrı tablolardadır (K-176), grup ya da kaynak için girilir; adlandırılmış takvim yerine "çalışma düzeni" (haftanın günleri: tam, yarım, çalışılmıyor) ve fabrika takvimi gelir; fason parametreleri ayrı ele alınır; hedef doluluk 7.10'da. Kaynaktaki günlük kapasite, takvim ve fason parametreleri ile takvim, duruş, kapasite profili, verim ve dönem limiti tabloları o adıma kadar geçici olarak durur. Metindeki "Parametre setleri" atfı K-175 ile geçersizdir (tek kavram senaryo).
- **Uygulama (7.9, K-185):** bu bölümün aşağıdaki "verim matrisi", "dönem limitleri" ve "vardiya" anlatımı geçersizdir; geçerli tasarım şudur (ayrıntı `plans/7.9.md`, docs/02 "Kapasite girişleri", docs/08 "Kapasite yönetimi", docs/12 "Kapasite yönetimi"):
  - **Ekran:** Kapasite yönetimi (ekran 30), menüde Parametreler ile Senaryolar arasında; senaryoya bağlı. Girişleri Key user ve üstü yapar; End user görür (salt okunur), görünüm, pivot ve Excel serbesttir.
  - **Girişler (hepsi senaryolu, `param`):** çalışma düzeni (`WorkPattern`: günlük kapasite ve haftanın günleri tam · yarım · çalışılmıyor), verimlilik (`ResourceEfficiency`), ek mesai limiti (`OvertimeLimit`: günlük), bakım ve duruş (`ResourceDowntime`), fabrika takvimi (`FactoryCalendar`: çalışılmıyor ya da yarım gün). İlk dördü kaynak grubuna ya da kaynağa girilir; ilk üçü geçerlilik aralıklıdır (başlangıç zorunlu, bitiş boşsa süresiz). Kayıt yeni veri versiyonu açmaz.
  - **Geçerlilik kuralı (tek işlev):** bir gün için önce seviye (kaynakta o günü kapsayan kayıt varsa kaynağınki, yoksa grubunki), sonra o seviyede o günü kapsayanlardan başlangıcı en ileri olan. Geçici kayıt bitince bir önceki geçerli olur. Birden fazla gruba üye kaynak her grupta o grubun değeriyle hesaplanır; gruplar farklı değer veriyorsa veri kalitesi uyarır.
  - **Hesap (kaynak grubu × kaynak × gün):** çalışma günü çalışma düzeninden (1 · 0,5 · 0). Duruş = fabrika takvimi, bakım ve duruş, çalışan izni (ERP; günlük saat doluysa saat ÷ günlük kapasite, en çok 1; boşsa tam gün) birleşimi: en büyüğü alınır, günün çalışma değerini aşamaz, gün bir kez düşer. Toplam kapasite = çalışma günü × günlük kapasite × verimlilik; kullanılabilir kapasite = (çalışma günü − duruş) × günlük kapasite × verimlilik; ek mesai limiti = (çalışma günü − duruş) × günlük limit. Verimlilik girilmemişse %100.
  - **Lokasyon (K-194):** Fabrika takvimi lokasyon bazlıdır: kayıt lokasyon ister ve yalnız o lokasyonun kaynak gruplarına ve kaynaklarına uygulanır. Giriş pencerelerinde Lokasyon ayrı ve ilk alandır; kod listeleri seçili lokasyona süzülür (docs/12 "Pencere ve form standardı").
  - **Senaryo (K-176):** Baz'ı izleyen senaryo Baz'ın satırlarını okur; değiştirdiği alanı fark satırında tutar (`BaseRowId`, `OverriddenFields`), bir Baz satırını kendisi için geçersiz yapabilir (`IsValid`), kendi satırını ekleyebilir. Baz'dan ayrılınca o anki geçerli değerler tam kopyalanır.
  - **Kapasite özeti:** dönem tablosu "Kaynak grubu × dönem" (K-184); bütün gruplar (kritik olmayan ve fason dahil). Değerler: Kaynak sayısı · Çalışma günü · Duruş · Çalışılabilir gün · Ortalama günlük kapasite · Toplam günlük kapasite · Verimlilik · Toplam kapasite · Kullanılabilir kapasite · Ek mesai limiti · Kalan fazla mesai (ay) · Kalan fazla mesai (yıl; ikisi ERP'den, dönemlere dağıtılmaz).
  - **Motor:** yalnız kritik grupları kısıtlar; kapasiteyi aynı hesap işlevinden okur (docs/09).
  - **Geçerlilik görünümü (7.9c, K-188):** Çalışma düzeni, Verimlilik ve Ek mesai limitleri'nde tablo seçimi Kayıtlar · Geçerlilik. Geçerlilik her kaynak için hangi aralıkta hangi değerin uygulandığını ve hangi kayıttan geldiğini gösterir (zaman çubuğu senaryonun ufku; tablo kayıtların kendi tarihleriyle); salt okunur. Bakım ve duruşlar'da "Gün" kaydın kayıp gününü gösterir (çalışma düzeninden). Aktarım yalnız etkilenen kaynakların önbelleğini yeniler; kapanan kaynağa ya da gruba girilmiş kayıt veri kalitesinde uyarıdır (`SC.CAP_ORPHAN`).
  - **Kalkanlar:** kaynaktaki günlük kapasite, takvim ve fason parametre alanları; `Calendar`, `CalendarDay`, `ResourceCapacityProfile`, `ResourcePeriodLimit`. Fason limitleri ve kısıtsız kaynak dönem limiti Faz 1 kapsamında yeniden tasarlanana kadar yoktur.
  - **Durum:** 7.9a (tablolar, çözümleme, hesap, önbellek, Kapasite özeti) uygulandı (7.9a; sürüm 0.47.0, geçiş 0067, K-185, K-186); giriş ekranları uygulandı (7.9b; sürüm 0.48.0, K-187); geçerlilik görünümü ve aktarım bağlantısı uygulandı (7.9c; sürüm 0.49.0, K-188). 7.9 kapandı.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Parametre setleri · 'Verim', 'Dönem limitleri', 'Fazla mesai' sekmeleri · Kaynak bazlı planlamadan 'geçici' olmayan kalıcı değişiklik için bağlantı
- **01:** Verim sekmesi: kaynak × dönem matrisi; varsayılan sütunu ana verideki verimdir (kilitli), dönem hücresi istisna girilir; toplu doldurma (değer + dönem aralığı), satırı varsayılana döndürme, Excel'e al / yükle.
- **02:** Dönem limitleri sekmesi: kısıtsız kaynak ve fason kaynaklar için bucket bazında üst limit, kaynağın kendi biriminde (adet, ton, saat); boş = sınırsız.
- **GIRDI**
  - Kaynak listesi ve ana verideki varsayılan verim, günlük kapasite, adet, takvim
  - Bucket dizisi (zaman yapısı)
  - Vardiya tanımları; kısıtsız kaynak ve fason kaynaklar (kapasite birimiyle)
- **03:** Fazla mesai sekmesi: vardiya × günlük / haftalık / aylık limit ve uygulanan kaynak grupları; tutarlılık kontrolü (haftalık ≤ günlük × çalışma günü).
- **04:** Her hücrede anında validasyon (aralık %10–%150, negatif yok); hata varsa Kaydet kapalı, hatalı sekme işaretli.
- **05:** 'Kaydet': değişiklik listesi ve yeniden hesaplanacaklar (dönem kapasitesi farkı, etkilenen senaryolar ve çalışmalar) gösterilir; not istenir; set sürümü artar.
- **ÇIKTI**
  - ResourceEfficiency (kaynak × dönem), ResourcePeriodLimit, OvertimeLimit kayıtları
  - Dönem kapasitesi (GrossCapacity, NetCapacity) hazır tablo
  - Set sürümü ve denetim izi
- **06:** Kaydedilince ResourceEfficiency, ResourcePeriodLimit, OvertimeLimit yazılır; dönem kapasitesi (net) hemen yeniden hesaplanır, doluluk ve uyarılar yeni plan hesabında güncellenir.

### 24 · Kapasite yönetimi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F24 · C Parametre · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Varsayılan verim ana veridedir (ERP / kural / elle); set yalnız dönem istisnalarını tutar; istisna yoksa varsayılan geçerli.
  - Net kapasite = (çalışma günü × adet − duruş günü × etkilenen adet) × günlük kapasite × verim; verim 0 kapasiteyi sıfırlar (uyarı).
  - Fazla mesai yalnız 'fazla mesai açık' senaryolarda kapasiteye eklenir; limitler model kısıtıdır.
  - Fason ve kısıtsız kaynakta üst limit boşsa sınırsız; model o dönemde istediği kadar yükler (uyarı eşiği ile izlenir).
  - Çalışmadaki geçici değişiklik (55) seti değiştirmez; kalıcı olması için buradan girilir.
- **HATA VE ISTISNA**
  - Aralık dışı değer: hücre kırmızı, Kaydet kapalı.
  - Vardiya limitleri çelişkili: açıklamalı hata (haftalık ≤ günlük × gün).
  - Excel yüklemede eşleşmeyen kaynak / dönem satırı atlanır, raporlanır.
  - Bucket dizisi değişmişse eski dönem istisnaları yeni bucket'lara eşlenir; eşlenemeyen 'gözden geçir' listesinde.
- **ETKISI VE TETIKLENENLER**
  - Dönem kapasitesi hemen; doluluk ve kapasite uyarıları yeni plan hesabında.
  - Gece senaryoları yeni değerlerle.
  - Açık çalışmalarda 'parametre değişti' bildirimi.
  - Kaynak doluluk raporu 'kapasite' satırı yeni hesapta değişir.
- **ÖRNEK:** Freze merkezi H46–H49 verim %80 → %85: net kapasite +11 sa/hafta; Montajcı W-011 H48–H49 %92 → %80. Fason kaplama H47–H48 limiti 300 → 400 adet. 2. vardiya haftalık 15 → 18 sa.

### 24 · Kapasite yönetimi · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F24 · C Parametre · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Dönem kapasitesi (brüt, net):** CapacityLoad.GrossCapacity / NetCapacity Hemen: verim, limit ya da fazla mesai değişen kaynak × dönem
- **Doluluk oranları:** Kaynak doluluk raporu (Load / NetCapacity) Yeni plan hesabında; mevcut planda 'kapasite değişti' işareti
- **Kapasite uyarıları:** PlanWarning (doluluk, aşırı yük) Yeni hesapta eşiklerle yeniden
- **Model kısıtları:** Fazla mesai ve fason üst limitleri Bir sonraki çözümde
- **Senaryo metrikleri:** PlanMetric Gece senaryoları yeni değerlerle
- **Açık çalışma:** Workspace · PlanRun Otomatik değil; yeniden hesapta

### 24 · Kapasite yönetimi · Verim matrisi
<sub>24. Ekranlar ve fonksiyonlar · F24 · C Parametre · Mockup 1/3</sub>

![24 · Kapasite yönetimi · Verim matrisi](mockups/m24f-0442-24-kapasite-parametreleri-verim-matrisi.png)

- **Kaynak × dönem:** Varsayılan sütunu kilitli (ana veri); dönem istisnaları mavi çerçeveli.
- **Toplu doldurma:** Değer ve dönem aralığı seçilip birden çok hücre doldurulur.
- **Formül görünür:** Net kapasite formülü altta; kullanıcı etkiyi bilir.
- **Excel yolu:** Matris Excel'e alınır ve yüklenir; satır varsayılana döndürülebilir.

### 24 · Kapasite yönetimi · Limitler ve fazla mesai
<sub>24. Ekranlar ve fonksiyonlar · F24 · C Parametre · Mockup 2/3</sub>

![24 · Kapasite yönetimi · Limitler ve fazla mesai](mockups/m24f-0443-24-kapasite-parametreleri-limitler-ve-fazla-mesai.png)

- **Kaynağın birimi:** Fason ve kısıtsız kaynak limitleri adet, ton ya da saat; boş = sınırsız.
- **Vardiya × dönem:** Günlük, haftalık, aylık limit ve uygulanan kaynak grupları.
- **Tutarlılık hatası:** Haftalık limit günlük × gün ile çelişince hücre kırmızı, Kaydet kapalı, neden yazar.
- **Senaryo bağı:** Fazla mesainin yalnız açık senaryolarda eklendiği bilgi kutusunda.

### 24 · Kapasite yönetimi · Kaydet ve yeniden hesap
<sub>24. Ekranlar ve fonksiyonlar · F24 · C Parametre · Mockup 3/3</sub>

![24 · Kapasite yönetimi · Kaydet ve yeniden hesap](mockups/m24f-0444-24-kapasite-parametreleri-kaydet-ve-yeniden-hesap.png)

- **Değişiklik listesi:** Sekme, hücre ve eski → yeni; kaç hücre.
- **Yeniden hesaplanacak:** Dönem kapasitesi hemen (sayıyla), doluluk ve uyarılar yeni hesapta.
- **Kim etkilenir:** Gece senaryoları ve açık çalışma ayrı ayrı.
- **Sürüm:** Set sürümü artar; önceki değerlere dönülebilir.

### 103 · Model kısıtları
<sub>24. Ekranlar ve fonksiyonlar · F103 · C Parametre · Çalışma prensibi 1/1</sub>

- Kaynak grubunun model kısıtlarını Model kısıtları ekranında (ekran 31; 7.10, K-189) yönetmek: kısıtsız kapasite çarpanı ve hedef doluluk. Parametre değil veridir; senaryoya bağlıdır (Baz + fark, K-176).
  - Kim: Key user ve üstü yazar; End user görür (salt okunur), görünüm, pivot ve Excel serbesttir
  - Nereden: Model kısıtları ekranı (menüde Parametre grubunda, Kapasite yönetimi ile Senaryolar arasında)
- **Girdiler (kaynak grubu başına, tarihsiz, tek değer):**
  - **Kısıtsız kapasite çarpanı:** Kaynak kısıtı = "Kısıtsız" olan senaryoda (fonksiyon 22) grubun dönem üst sınırı = kullanılabilir kapasite × çarpan. En az 1, iki ondalık. Boşsa sınır yok; varsayılan değer yok (K-138). "Kısmi" kaynak kısıtında davranış motor tasarımına kalır (A-46).
  - **Hedef doluluk (%):** kesin sınır değil, hedef. Model gerekirse üstüne çıkar ama azaltmaya çalışır; karşılığı hedefler listesindeki "Hedef doluluğun üstü" (fonksiyon 22). Kesin sınır kullanılabilir kapasitedir (ve açıksa ek mesai). 0'dan büyük, en çok 100; "%85" biçiminde gösterilir. Boşsa hedef yok.
- **Kritiklik:** ikisi de yalnız kritik gruplarda uygulanır; kritik olmayan grup için hiçbir koşulda kısıt yazılmaz. Giriş kısıtlanmaz: değer bütün gruplara girilebilir ve saklanır; motor yalnız kritik grupların değerini okur (grup sonradan kritik olursa değer uygulanır).
- **Ekran:** sekmeli (bu adımda tek sekme "Kaynak grubu"; ileride başka sekmeler eklenebilir). Her kaynak grubu bir satır (kaydı olmayan dahil): Kaynak grubu · Ad · Kritik · Kapasite birimi · Kısıtsız kapasite çarpanı · Hedef doluluk (%) · Kaynağı. "Yeni kayıt" ve pencere yok: değer hücreye yazılır, silmek için hücre boşaltılır.
- **Senaryo (K-176):** Baz'ı izleyen senaryo Baz'ın değerlerini okur; değiştirdiği değeri fark olarak tutar (hücre işaretli, ipucunda Baz'daki değer; "Kaynağı": Senaryo farkı). Her senaryoda her grup tek satırdır: senaryonun kendi kaydı ile Baz'ın kaydı aynı gruptaysa senaryonun değeri geçerlidir ve fark sayılır. Satır menüsünde "Senaryo farkını kaldır" (değeri senaryodan gelen her satırda) değeri Baz'a döndürür; Baz'da değer yoksa boşaltır. Baz'dan ayrılınca o anki değerler tam kopyalanır.
- **Geçmiş:** ⋯ › Detay kartında (yalnız Geçmiş); kaynak grubu kimliğiyle tutulur, "Değiştiren" ve senaryo adıyla.
- **Motor:** değerleri motor arayüzünden okur (`PlanningData.model_constraints`, docs/09): yalnız kritik ve güncel gruplar. Uygulaması Aşama 10'da. İki değer Kapasite özeti'ne alan olarak eklenmez.
- **Uygulama (7.10, K-189):** uygulandı (7.10; sürüm 0.50.0, geçiş 0068, K-189; iki demo).
- **Tedarikçi limiti (7.12, K-191; aynı ekranın ikinci sekmesi, fonksiyon 103):** uygulandı (7.12; sürüm 0.52.0, geçiş 0070 ve 0071, K-191; A-47 kapandı).
  - **İki kayıt türü (pencerede seçilir):** Üst limit (tedarikçi, malzeme, başlangıç, isteğe bağlı bitiş, limit, limitin dönemi: Gün · Hafta · Ay · Çeyrek · Yıl, isteğe bağlı sebep; pencere bu tür seçili açılır) ve Tedarikçi kapanışı (tedarikçi, başlangıç ve bitiş, isteğe bağlı sebep; malzeme boşsa bütün malzemeler; birden fazla malzeme seçilirse her biri ayrı kayıt).
  - **Kurallar:** limit yalnız tanımlı, aktif ve güncel malzeme tedarikçisi kaydına girilir; kayıt yoksa tedarikçi o malzemede sınırsızdır. Limit sıfırdan büyük, malzemenin temel biriminde. Aynı tedarikçi ve malzemede o günü kapsayan üst limit kayıtlarından başlangıcı en ileri olan geçerlidir; aynı başlangıçlı ikinci kayıt reddedilir. Kapanışlar birleşir; kapalı günde limit de varsa kapanış kazanır.
  - **Plan dönemine çevirme:** limit günlük ortalamaya çevrilir (Gün 1, Hafta 7; Ay, Çeyrek, Yıl için takvim günü) ve dönemin günleri için toplanır; kapalı günün katkısı sıfır. Dönemde limitsiz ve açık gün varsa dönem sınırsızdır; limiti olmayan tedarikçi yalnız dönemin tamamı kapalıysa o dönemde kapalıdır. Çok tedarikçili malzemede üst sınır limitlerin toplamıdır; birinin limiti yoksa sınırsız. Açık satın alma siparişleri limitten düşer.
  - **Ekran:** Kayıtlar · Geçerlilik; Kapasite yönetimi'ndeki bileşenlerle (Yeni kayıt, ⋯ menüsü, tablo içi düzenleme, senaryo farkı, kartta Geçmiş; zaman çubuğu). Lokasyon tablonun kendi alanıdır.
  - **Senaryo:** Baz + fark; izleyen senaryoda aynı tedarikçi, malzeme ve başlangıç için hem senaryonun hem Baz'ın kaydı varsa tek kayıt, senaryonun değeri, "Senaryo farkı" (genel kural, K-191 madde 10; Kapasite yönetimi girişlerinde de).
- **Malzeme blokajı (7.13, K-193; aynı ekranın üçüncü sekmesi, fonksiyon 99):** uygulandı (7.13; sürüm 0.53.0, geçiş 0072, K-193; AllocationRule kaldırıldı). Tanımı fonksiyon 99'da.


### 25 · Öncelik yönetimi
<sub>24. Ekranlar ve fonksiyonlar · F25 · C Parametre · Çalışma prensibi (Geliştirme 7.14a, K-195)</sub>

- Müşteri, proje ve sipariş satırı için 1–5 öncelik grubunu girmek; talebin geçerli öncelik grubunu sabit hiyerarşiyle hesaplamak. Eski "Alokasyon ve öncelik kuralı" tasarımı (ölçüt sırası, yön, ağırlık; `PriorityRule`) ve mockup'ları (m24f-0447, m24f-0448) geçersizdir (K-192, K-195).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü; End user görür
  - Nereden: Öncelik yönetimi ekranı (32); sekmeler Müşteri · Proje · Sipariş
- **Öncelik grubu:** 1–5 arası tam sayı; küçük olan önce gelir. Üç düzeyde girilebilir, hepsi isteğe bağlıdır.
- **01:** Müşteri, Proje ya da Sipariş sekmesinde "Öncelik grubu" hücresine 1–5 yazılır ya da listeden seçilir; hücre boşaltılırsa değer kalkar. Birden çok satır seçiliyken birine yazılan değer hepsine uygulanır (K-187); Excel'den yapıştırılabilir.
- **02:** Her düzeyde Öncelik grubu doluysa o, boşsa ERP önceliği (mevcut `Priority` alanı; 1–5 dışındaysa yok sayılır) alınır.
- **03:** Hiyerarşi sabittir: siparişin değeri varsa o; yoksa projesinin; o da yoksa müşterisinin; hiçbiri yoksa 5. Tahminde proje → müşteri; ikisi de yoksa 5.
- **04:** Sipariş ve tahminde "Geçerli öncelik grubu" ve "Öncelik kaynağı" (Sipariş · Proje · Müşteri · Yok) hesaplanır; girilen değerle ayrı kolonlardır. İşlem verisi › Satış siparişi ve Tahmin listelerinde de alan olarak açılabilir (seçili senaryoya göre).
- **Kartlar:** Müşteri ve Proje sekmelerinde kayıt seçilince o kaydın açık siparişleri ve tahminleri; Sipariş sekmesinde siparişin müşterisi ve projesi (kendi ERP önceliği ve öncelik gruplarıyla); Geçmiş.
- **GIRDI**
  - Level, RecordId, PriorityGroup (`param.DemandPriority`)
- **Senaryo (K-176):** Baz + fark. İzleyen senaryo Baz'ın değerlerini okur; değiştirdiği hücre işaretlidir (ipucunda Baz'daki değer). Baz'ın değeri izleyen senaryoda boşaltılırsa fark "boş" olarak durur; "Senaryo farkını kaldır" Baz'a döndürür. Kayıt başına tek satır: senaryonun kendi değeri aynı kaydın Baz değerinin önüne geçer (K-191).
- **Veri kalitesi:** ERP önceliği 1–5 dışındaysa uyarı (`SC.PRIORITY_RANGE`, Normal).
- **YENİDEN HESAPLANACAK ALANLAR:** Plan kendiliğinden değişmez; öncelikler bir sonraki plan hesabında dikkate alınır. Motor `PlanningData.demand_priorities` ile okur (docs/09); uygulanışı Aşama 10. Eşit öncelikte istek tarihi erken olan önce karşılanır (K-192).
- **Uygulama (7.14a, K-195):** uygulandı (sürüm 0.56.0, geçiş 0074; 7.14b ile birlikte kapandı).

### 26 · Uyarı eşikleri
<sub>24. Ekranlar ve fonksiyonlar · F26 · C Parametre · Çalışma prensibi 1/3</sub>

- **Uygulama (7.11, K-190):** uygulandı (7.11; sürüm 0.51.0, geçiş 0069, K-190; iki demo). Bu bölümün aşağıdaki eski tasarımı ve mockup'ları (m24f-0452, m24f-0453) **geçersizdir (K-190)**; geçerli tasarım:
  - **Kapsam:** yalnız eşiklerin tanımı, girişi ve saklanması. Uyarı üretimi, uyarı listesi, önizleme, mesaj şablonu, "nerede görünsün", bildirim ayarı ve satır çekmecesi yok. Veri kalitesi uyarıları bu ekrana girmez (K-174).
  - **Yer:** Parametreler ekranı (ekran 06) › "Uyarı eşikleri" başlığı; seçili senaryonun eşikleri. Kim: Key user ve üstü (fonksiyon 26).
  - **Düzen ve tablo:** öteki başlıklardaki gibi solda alt başlıklar (Talep · Malzeme · Kapasite · Plan kalitesi), sağda seçili kategorinin kartı; Vazgeç ve Kaydet kartın altında. Kolonlar: Uyarı · Birim · Yön ("Aşınca" / "Altına düşünce") · Düşük · Orta · Yüksek · Kritik · Aktif. Her önem için ayrı eşik (kademeli); boş hücre o kademenin kullanılmadığını gösterir. Eşiksiz uyarıda dört önem kolonunun yerinde tek seçim düğmesi ("Düşük | Orta | Yüksek | Kritik"). Yüzde "%95" biçiminde. Değişen hücre işaretli; kaydetme kategori başınadır, Vazgeç geri alır; kaydedilmemiş değişiklikle başka kategoriye geçişte uyarı. Kapatılan uyarının satırı belirgin soluktur.
  - **Kural:** bir nesne için tek uyarı çıkar; önemi tuttuğu en yüksek kademedir. Yön uyarıya göre sabittir ve eşik dahil değildir: "aşınca" değer eşikten büyük, "altında" değer eşikten küçük olunca; eşiğe eşit değer uyarı vermez.
  - **Uyarılar:** Talep: Gecikme (gün; sipariş satırı, istenen tarihe göre; aşınca) · OTIF oranı (%; plan geneli; altında) · Karşılama oranı (%; plan geneli; altında) · Karşılanmayan sipariş (eşiksiz) · Karşılanmayan tahmin (eşiksiz). Malzeme (malzeme başına): Malzeme eksiği (gün; eksiğin bugünden kaç gün sonra başladığı; altında) · Güvenlik stoğunun altı (%; dönem sonu stoğu ÷ güvenlik stoğu; altında) · Fazla stok (%; dönem sonu stoğu ÷ maksimum stok; aşınca) · Geciken satın alma planı (gün; aşınca) · Raf ömrü (gün; son kullanma tarihine kalan gün; altında; Faz 1'de yalnız uyarı). Kapasite (kaynak grubu ve dönem başına): Aşırı yük (%; yük ÷ kullanılabilir kapasite; aşınca) · Hedef doluluğun üstü (%; yük ÷ hedef kapasite; aşınca; hedef girilmemiş grupta çıkmaz) · Düşük doluluk (%; altında) · Ek mesai kullanımı (%; planlanan ek mesai ÷ limit; aşınca). Plan kalitesi (eşiksiz): Süre bütçesi doldu · Kısıt gevşetildi · Yedek yöntem çalıştı.
  - **Önemlerin anlamı sabittir:** Kritik yayın öncesi kontrolde sayılır ve ana sayfada öne çıkar; Yüksek planı etkiler; Orta izlenir; Düşük bilgi niteliğindedir.
  - **Doğrulama:** gün tam sayı; yüzde en çok iki ondalık; 0 ya da büyük. Dolu kademeler yöne göre sıralı olmalı (aşınca: Düşük < Orta < Yüksek < Kritik; altında tersi); sıra bozuksa hücre reddedilir. Aktif eşikli uyarıda en az bir kademe dolu. Kapatılan uyarının değerleri durur.
  - **Senaryolar:** eşikler ayardır (tam kopya): kopyalanan senaryo kaynağının eşiklerini alır; Baz'daki değişiklik izleyen senaryoya akmaz; fark işareti yok.
  - **Başlangıç değerleri** kurulumda görünür gelir (K-190 madde 7).
  - **İlk sürüm:** liste, uyarı ekranları (Aşama 8) ve sipariş önceliği (7.14) geldiğinde yeniden gözden geçirilecek; talep uyarıları sipariş önceliğiyle birleştirilecek.
  - **Aşama 8 notu:** plan uyarıları listesi (Önem · Uyarı · nesne · Dönem · Değer · Eşik), uyarıdan ilgili kayda geçiş, doluluk hücrelerinin bu eşiklerle renklenmesi.
- **Eski tasarım (geçersiz, K-190):** Yedi kategorideki uyarıların eşiklerini, önem seviyelerini, mesaj şablonlarını ve görünürlüğünü set bazında yönetmek; motorun hangi durumda uyarı üreteceğini parametrik kılmak (veri kalitesi kontrolünün eşiği yoktur, K-174).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Parametre setleri · 'Uyarı eşikleri' sekmesi · uyarı iş listesinden 'tanımı aç'
- **01:** Liste kategoriye göre açılır; her satırda eşik hücresi, önem seçimi ve aktif anahtarı doğrudan düzenlenir; değiştirilen eşikler işaretli.
- **02:** Satır çekmecesi: eşik ayrıntısı (çoklu eşik: bucket sayısı + yüzde), mesaj şablonu ve örnek çıktı, nerede görüneceği (iş listesi, ana sayfa, planlama satırı, rapor), bildirim davranışı.
- **GIRDI**
  - WarningDefinition listesi: kod, kategori (teslim, kapasite, malzeme, ana veri, işlem verisi, proje, plan kalitesi), eşik(ler), önem, aktif, mesaj şablonu
  - Mevcut plan çıktısı ve veri (önizleme için)
- **03:** Önizleme: yeni eşiklerle mevcut plan çıktısı ve veri üzerinden kaç uyarı olurdu; şu an ile karşılaştırma.
- **04:** 'Kaydet': WarningDefinition yazılır, set sürümü artar; uyarı listesi mevcut plan çıktısı ve veri üzerinden yeniden üretilir (plan hesabı gerekmez).
- **05:** Kapatılmış ve 'bilerek böyle' uyarılar korunur; yeni eşiğe göre doğan uyarılar 'yeni', artık eşik altında kalanlar 'kapandı' olur.
- **ÇIKTI**
  - WarningDefinition kayıtları (eşik, önem, aktif, şablon, görünürlük)
  - Yeniden üretilmiş uyarı listesi (PlanWarning ve veri kalitesi) ve özet sayılar
  - Set sürümü, denetim izi
- **06:** Bir sonraki plan hesabı yeni tanımlarla uyarı üretir.

### 26 · Uyarı eşikleri · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F26 · C Parametre · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Eşik ve önem set bazındadır; senaryolar farklı eşiklerle değerlendirilebilir, uyarı iş listesi onaylı planın setini kullanır.
  - Kritik: plan sonucunu bozar ya da teslimi tehdit eder; yüksek: planı etkiler; orta / düşük: izlenir. Sınıf anlamı sabit, hangi uyarının hangi sınıfta olduğu parametrik.
  - Pasif uyarı üretilmez; açık uyarıları 'tanım pasif' notuyla kapanır.
  - Mesaj şablonu alan yer tutucularıyla yazılır; Faz 1'de açıklama metni şablondan, LLM kapalı.
  - Eşik değişikliği plan hesabı gerektirmez; uyarılar mevcut çıktıdan yeniden üretilir.
- **HATA VE ISTISNA**
  - Eşik tip hatası (yüzde yerine metin): hücre kırmızı, Kaydet kapalı.
  - Çelişkili eşik (risk %90 > aşırı yük %85): uyarı, kaydedilebilir ama işaretli.
  - Önizleme büyük planda uzun sürerse arka planda; bitince sayılar güncellenir.
- **ETKISI VE TETIKLENENLER**
  - Uyarı iş listesi, ana sayfa ve Veri kalitesi sayıları hemen değişir.
  - Planlama ekranlarındaki uyarı işaretleri (sipariş satırı, doluluk hücresi) yeni eşiklerle.
  - Motor ve veri kalitesi kontrolü sonraki çalışmada yeni tanımları kullanır.
- **ÖRNEK:** 'Ard arda yüksek doluluk' eşiği 3 bucket · %95: önizlemede 3 → 5 uyarı. 'Kritik gecikme' 7 → 10 gün: 2 kritik uyarıdan biri yüksek seviyeye iner. Kaydedince liste planı yeniden hesaplamadan güncellenir.

### 26 · Uyarı eşikleri · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F26 · C Parametre · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Plan uyarıları:** PlanWarning Mevcut plan çıktısı üzerinden yeni eşiklerle hemen yeniden üretilir
- **Veri kalitesi uyarıları:** Veri kalitesi listesi Ana veri ve işlem verisi kategorileri hemen
- **Özet sayılar:** Ana sayfa · Uyarı iş listesi · Veri kalitesi KPI Hemen
- **Doluluk hücre renkleri:** Kaynak doluluk raporu (risk / aşırı yük eşikleri) Hemen (görüntüleme)
- **Plan sonucu:** PlanMetric · PlannedSupply Değişmez; eşikler planı etkilemez

### 26 · Uyarı eşikleri · Eşik listesi ve önizleme
<sub>24. Ekranlar ve fonksiyonlar · F26 · C Parametre · Mockup 1/2</sub>

**Geçersiz (K-190).**

![26 · Uyarı eşikleri · Eşik listesi ve önizleme](mockups/m24f-0452-26-uyari-esikleri-esik-listesi-ve-onizleme.png)

- **Kategoriye göre liste:** Eşik, önem ve aktif satırda düzenlenir; değiştirilenler mavi çerçeveli.
- **Önizleme:** Yeni eşikle kaç uyarı olurdu; şu an ile fark.
- **Plan hesabı gerekmez:** Uyarıların mevcut çıktıdan yeniden üretildiği bilgi kutusunda.
- **Sınıf anlamı:** Kritik, yüksek, orta ne demek altta tek satır.

### 26 · Uyarı eşikleri · Uyarı tanımı çekmecesi
<sub>24. Ekranlar ve fonksiyonlar · F26 · C Parametre · Mockup 2/2</sub>

**Geçersiz (K-190).**

![26 · Uyarı eşikleri · Uyarı tanımı çekmecesi](mockups/m24f-0453-26-uyari-esikleri-uyari-tanimi-cekmecesi.png)

- **Eşik ve önem:** Ayrıntılı eşik, önem ve aktiflik; önceki değer notu.
- **Mesaj şablonu:** Yer tutucularla şablon ve gerçek veriyle örnek; LLM kapalı, metin buradan.
- **Nerede görünür:** İş listesi, ana sayfa, planlama satırı, rapor; seçilebilir.
- **Etki notu:** Bu değişiklikle kaç uyarının seviye değiştireceği.

### 27 · Senaryo yönetimi
<sub>24. Ekranlar ve fonksiyonlar · F27 · C Parametre · Geliştirme 7.3 (K-177)</sub>

- Senaryoları yönetmek: kopyalayarak yeni senaryo açmak, yeniden adlandırmak, pasif yapmak, silmek, Baz'dan ayırmak; senaryolar arasında geçmek. Ekranda tek kavram "senaryo"dur: parametrelerinin tamamını taşıyan kayıt (K-175). Eski mockuplar (m24f-0461, 0462) geçersiz; güncel mockup `plans/7.3-mockups/senaryo-yonetimi.html`.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: yeni senaryo, kopyalama, yeniden adlandırma, pasif / aktif, Baz'dan ayır ve silme Admin ve üstü; listeyi Key user da görür; senaryo geçişi herkes (End user dahil)
  - Nereden: Senaryolar ekranı (07): şeritte "Yeni senaryo", satırın ⋯ menüsü ve sağ tık; geçiş bağlam çubuğundan
- **01:** "Yeni senaryo" (ya da satırda "Kopyala"): Senaryo adı · Kopyalanacak senaryo · Baz'ı izler. Yeni senaryo her zaman var olan bir senaryodan kopyalanır; aktif, "Gece çalışsın" kapalı ve sırasız açılır.
- **02:** "Parametreler": o senaryoyu seçer ve Parametreler ekranını açar (pasif senaryoda da; bağlam çubuğu adını gösterir).
- **03:** "Yeniden adlandır": ad tekildir, en çok 100 karakter.
- **04:** "Baz'dan ayır": onay penceresi ("Bu senaryo Baz'dan ayrılacak: Baz'daki değişiklikler artık yansımaz. Bu işlem geri alınamaz."). Yalnız Baz'ı izleyen senaryoda.
- **05:** "Pasif yap": pasif senaryo bağlam çubuğundaki listede görünmez ve gece çalışmaz (gece anahtarı kapanır, sırası boşalır); parametreleri durur ve Senaryolar ekranından açılıp düzenlenebilir. "Aktif yap" geri alır.
- **06:** "Sil": onay penceresi silinecek plan versiyonu sayısını söyler; senaryo parametreleri ve plan versiyonlarıyla (plan hesapları ve çıktıları) birlikte silinir.
- **07:** Senaryo geçişi: bağlam çubuğundaki "Senaryo: <ad>" tıklanır, aktif senaryolar listelenir (Baz başta); seçilince senaryoya bağlı açık ekran o senaryonun verisini gösterir.
- **GIRDI**
  - Senaryo adı, kopyalanacak senaryo, "Baz'ı izler" seçimi
  - Senaryonun plan versiyonları ve yayınlanmış planı
- **ÇIKTI**
  - ScenarioDefinition (ad, aktif, Baz'ı izler) ve senaryoya bağlı tabloların satırları
  - Kullanıcının seçili senaryosu (AppUser.ScenarioDefinitionId)
  - Denetim izi: "Senaryo oluşturuldu", "Senaryo adı değişti", "Senaryo pasif yapıldı", "Senaryo aktif yapıldı", "Senaryo Baz'dan ayrıldı", "Senaryo silindi"

### 27 · Senaryo yönetimi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F27 · C Parametre · Geliştirme 7.3 (K-177)</sub>

- **Baz:** silinemez, pasif yapılamaz, yeniden adlandırılamaz; "Baz'ı izler" Baz'da boştur.
- **Kopyalama (K-176 d, i):** ayar tabloları (parametreler, hedefler, planlama ufku, öncelik ve alokasyon kuralları) tam kopyalanır; "Baz'ı izler" seçimi taşınır. Veri tablolarında (Baz + fark: tedarikçi limitleri, verim, dönem limitleri, fazla mesai limitleri; 7.9'dan itibaren kapasite tabloları) kaynak Baz ise satır kopyalanmaz (Baz'ın satırları temel veridir, yeni senaryo onları Baz'dan okur), değilse kaynağın kendi satırları kopyalanır.
- **Kayıt defteri:** senaryo kimliği taşıyan her tablo türüyle (Ayar ya da Veri) `app/params/scenario_tables.py`'dedir; kopyalama, silme ve ayırma bu listeyi dolaşır. Yeni tablo açan adım tablosunu buraya ekler; test modeldeki bütün senaryo tablolarının listede olduğunu doğrular.
- **Baz'ı izler ve Baz'dan ayır (K-176 e):** seçim senaryoda saklanır. Ayırma tek yönlüdür; yeniden bağlama yoktur. Ayırmada (ve "Baz'ı izler: Hayır" ile açılan senaryoda) her veri tablosunun "Baz'ın o anki değerlerini tam kopyala" işlevi çağrılır. Fark yapısı ve çözümleme katmanı 7.9'da geldiği için 7.3'te seçim kaydedilir ve gösterilir; işlevler 7.9'da ve sonraki adımlarda bağlanır.
- **Silme:** yayınlanmış planı (onaylı plan) olan senaryo silinemez, yalnız pasif yapılır. Silinen senaryoyu seçmiş kullanıcılar Baz'a düşer. Denetim izi senaryonun adını saklar; silinse de okunur.
- **Seçili senaryo:** kullanıcı bazında hatırlanır; yeniden girişte son seçilen açılır, o senaryo pasifse ya da silindiyse Baz. Senaryoya bağlı uçlar senaryoyu istekle alır (`scenario_id`): iki sekmede iki senaryo açıkken yanlış senaryoya yazılmaz.
- **Senaryoya bağlı ekranlar:** bugün Parametreler; sonraki adımlarda Kapasite yönetimi, Öncelik yönetimi, Uyarı eşikleri, Tedarikçi limitleri, Malzeme blokajı ve plan ekranları. Geçişte bu ekranlar yeni senaryoyla baştan yüklenir; kaydedilmemiş değişiklik varsa geçiş onay ister.
- **Smartchain'de girilen veri** (kapasite, limitler, blokaj) versiyonlanmaz ve plan hesabı için kopyası tutulmaz; eski planın çıktıları kendi değerlerini taşır, eski girdi değeri değişiklik geçmişinden okunur.
- **Hata durumları:** boş ya da kullanılan ad; Baz'da yasak işlem; Baz'ı izlemeyen senaryoda ayırma; yayınlanmış planı olan senaryoda silme; Admin altında yönetim işlemi (403).
- **YENİDEN HESAPLANACAK ALANLAR:** yönetim işlemleri hesap başlatmaz. Silme senaryonun plan versiyonlarını ve çıktılarını siler.
- **Uygulama (7.3, K-177):** uygulandı. `app/params/scenarios.py`, `scenario_tables.py`; `/api/scenarios` uçları; liste `scenarios`; geçiş 0062.

### 28 · Gece çalışsın ve gece sırası
<sub>24. Ekranlar ve fonksiyonlar · F28 · C Parametre · Geliştirme 7.3 (K-177)</sub>

- Senaryonun gece akışında hesaplanıp hesaplanmayacağını ve gece çalışanların sırasını belirlemek. Eski mockuplar (m24f-0463, 0464) geçersiz.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Senaryolar ekranı, "Gece çalışsın" kolonundaki anahtar ve satırın sürüklenmesi
- **01:** "Gece çalışsın" anahtarı açılır ya da kapatılır; değişiklik taslaktır (lila), şeritteki Kaydet ile yazılır.
- **02:** Gece sırası satır sürüklenerek değişir; yalnız gece çalışanlar arasında. Anahtarı açılan senaryo sıranın sonuna girer, kapatılanın sırası boşalır.
- **03:** "Kaydet" anahtarları ve sırayı toplu yazar; sıra 1'den boşluksuzdur. Her değişen senaryo denetim izine düşer ("Gece ayarı değişti").
- **GIRDI**
  - Senaryoların "Gece çalışsın" seçimi ve listedeki sırası
- **ÇIKTI**
  - ScenarioDefinition.RunsNightly, NightlyPriority

### 28 · Gece çalışsın ve gece sırası · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F28 · C Parametre · Geliştirme 7.3 (K-177)</sub>

- **Kalıcı anahtar:** kapalı senaryo yeniden açılana kadar gece akışında hesaplanmaz; senaryo ve parametreleri durur. Tek gecelik atlama, süre ve neden sorusu yoktur.
- **Baz** öteki senaryolar gibidir: gece anahtarı kapatılabilir, sırası değişebilir.
- **Pasif senaryo** gece çalışmaz; anahtarı pasiftir.
- **Süre bütçesi** senaryonun hedeflerinden gelir (aktif hedeflerin sürelerinin toplamı, fonksiyon 22); listede gösterilir, burada düzenlenmez.
- **Gece akışı (10.11):** aktif ve "Gece çalışsın: Evet" senaryoları gece sırasıyla hesaplar (`nightly_scenarios()`); sıra yalnız bitiş zamanını etkiler. 7.3'te bu alanlar saklanır ve gösterilir; bugün zamanlanmış iş veri çekme, validasyon, aktarım ve temizlik adımlarından oluşur.
- **Son çalışma:** senaryonun son plan hesabının bitiş zamanı ve durumu; plan hesabı yokken boş.
- **Uygulama (7.3, K-177):** uygulandı. `PUT /api/scenarios/nightly`; `scenarios.save_nightly`, `nightly_scenarios`.

### D · Planlama motoru (arka planda)
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- **29 · Ön hesap:** Hesaptan önce veriyi modele hazırlamak: zaman yapısı, dönem kapasitesi, talep sırası ve LLC sırasıyla proje bazlı netleştirme.
- **30 · MRP patlatma:** Bağımsız talebi ağaç üzerinden bağımlı talebe çevirmek; dört aşamalı netleştirmeyle net ihtiyaç, sipariş adayları ve pegging iskeleti.
- **31 · Model kurma:** MRP iskeletinden kapasiteli optimizasyon modelini kurmak: değişkenler, kısıtlar, amaç; LP ya da MILP, çözücüden bağımsız.
- **32 · Çözücü adaptörü:** İş modelini seçilen çözücünün biçimine çevirmek, çözdürmek ve sonucu geri okumak; çözücü değişse iş modeli değişmez.
- **33 · Kurallı yerleştirme ve sezgisel:** Model çözüm üretemezse ya da süre dolarsa yedek yol: öncelik sırasıyla kapasiteye yerleştiren kurallı algoritma ve yerel iyileştirme.
- **34 · Süre bütçesi:** Her hesap türüne ayrı süre sınırı; süre dolunca o ana kadar bulunan en iyi uygun çözümü saklamak ve durumu açıkça göstermek.
- **35 · Son hesap:** Model çıktısını kullanıcı diline çevirmek: satın alma yuvarlama, tedarik planı kayıtları, pegging ile proje geri yazma, doluluk ve stok.
- **36 · Mevcut arz önerileri:** Yeni sipariş yerine mevcut açık arzı düzeltmeyi önermek: öne çek, ertele, iptal, azalt; her öneri neden ve etkisiyle.
- **37 · Uyarı üretme:** Hesap sonunda yedi kategoride uyarı üretmek; eşik ve önem parametrik; önceki hesaba göre yeni, güncellenen, kapanan işaretli.
- **38 · Metrik hesaplama:** Her hesap için aynı tanımla karşılaştırılabilir metrikler: teslim, gecikme, doluluk, fazla mesai, fason, stok değeri, satın alma.
- **39 · Açıklama üretme:** Gecikme, eksik ve aşırı yükün nedenini kullanıcı diline çevirmek; Faz 1'de LLM kapalı, pegging ve kapasite verisinden şablon cümleler.

### 29 · Ön hesap
<sub>24. Ekranlar ve fonksiyonlar · F29 · D Planlama motoru · Çalışma prensibi 1/3</sub>

- **Uygulama (7.5, K-180):** plan ve yük kaynak grubu düzeyindedir (`CapacityLoad` kaynak grubu × dönem); kapasite kaynakta hesaplanır, grupta toplanır; kritik olmayan grup sonsuz kapasitelidir; birden fazla gruba üye kaynağın kapasitesini yalnız kritik grupların yükü kullanır. Metindeki "kaynak" ve "vardiya" anlatımı Aşama 10'da bu modele göre yeniden yazılır.

- Hesaptan önce veriyi modele hazırlamak: zaman yapısı, dönem kapasitesi, talep sırası ve LLC sırasıyla proje bazlı netleştirme.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her plan hesabının ilk aşaması) · sonucu görür: Key user ve üstü
  - Nereden: Gece senaryosu (40) ve çalışma yeniden hesabı (46) başında otomatik · izi: Pegging ekranı ve Sistem sağlığı hesap kaydı
- **01:** Zaman yapısı kurulur: günlük, haftalık, aylık bucket dizisi ve sabit dönem. Her kaynak için dönem kapasitesi: (çalışma günü × adet − duruş günü × etkilenen adet) × günlük kapasite × verim → CapacityLoad brüt, duruş kaybı, net.
- **02:** Talep hazırlanır: sipariş satırları, tahmin netleme (sipariş tahmini tüketir), teklifler (`IsQuote`) parametreye göre; öncelik kuralıyla (müşteri sınıfı, tarih, proje, tip) sıralanır.
- **GIRDI**
  - Veri versiyonu: stok (lot, sahip), açık siparişler ve üretim siparişleri, ağaç, rota, takvim, vardiya, duruş
  - Parametre seti: zaman yapısı, öncelik ve alokasyon kuralı, 'aynı proje arzı varken yeni arz' ayarı
  - Çalışma geçici değişiklikleri ve sabitlemeler (WorkspaceOverride)
- **03:** Sahiplik: stok lotları ve açık arz proje ya da ortak olarak etiketlenir; pasif ve hatalı kayıtlar dışarıda kalır.
- **04:** LLC sırasıyla proje bazlı netleştirme: her malzemede önce aynı projenin stoğu ve kesin arzı, sonra ortak stok ve ortak arz. Not: özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- **05:** Aynı projenin kesin arzı (üretim siparişi, satın alma) ihtiyacı karşılıyorsa yeni arz ihtiyacı doğmaz; tarih uymuyorsa öne çek / ertele adayı olarak işaretlenir (36).
- **ÇIKTI**
  - CapacityLoad brüt / duruş / net kapasite satırları (kaynak × bucket)
  - Kullanılabilir stok ve kesin arz (tek havuz) + proje kırılımı (pegging için saklanır)
  - Model girdi paketi ve ön uyarılar (PlanWarning adayı)
- **06:** Çalışma geçici değişiklikleri uygulanır: verim, duruş, fazla mesai limiti; sabitlenmiş hücreler sabit değer olarak model girdisine girer.
- **07:** Model girdi paketi üretilir: talep × bucket, kaynak × bucket net kapasite, ağaç katsayıları, kısıt sabitleri. Tutarsızlık (döngü, eksik rota) uyarıyla kaydedilir.

### 29 · Ön hesap · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F29 · D Planlama motoru · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Netleştirme her zaman LLC sırasıyla ve öncelik kuralıyla; proje stoğu başka projeye verilmez. Not: özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
  - Model proje görmez: tek havuz. Proje kırılımı yalnız ön ve son hesaptadır.
  - 'Aynı projenin kesin arzı varken yeni arz üretilsin mi' parametresi varsayılan hayır.
  - Sabit dönemdeki üretim siparişleri olduğu gibi alınır; kapasiteden düşülür.
  - Faz 1: set-up, kalıp, fırın ve raf ömrü ön hesapta yoktur (raf ömrü yalnız uyarı).
- **HATA VE ISTISNA**
  - Ürün ağacı döngüsü: malzeme ve bağlı talep hesaptan çıkarılır, kritik uyarı; hesap devam eder.
  - Rota yok: ürün kapasite tüketmeden planlanır ('rota yoksa' parametresi), uyarı.
  - Takvimsiz kaynak: standart takvim varsayılır, uyarı.
  - Negatif stok: sıfır kabul edilir (parametre), uyarı.
- **ETKISI VE TETIKLENENLER**
  - MRP patlatma (30) ve model kurma (31) bu paketi kullanır.
  - Pegging ekranında proje / ortak kırılımı ve netleştirme izi görünür.
  - Sistem sağlığında aşama süreleri.
- **ÖRNEK:** Ağaç A → B → C (2 adet) → D. X projesi için A talebi 100 (H46). D stoğu: X'e ayrılmış 60, ortak 50. LLC sırasıyla ihtiyaç D = 200: 60 proje stoğu + 50 ortak, 90 eksik. Model tek havuzda 90 D kararı verir; son hesap bu 90'ı pegging ile X projesine yazar.
- **Not (K-198):** proje grubu ve takip kuralı kalktı; paylaşım sırası açık konusu geçersiz.

### 29 · Ön hesap · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F29 · D Planlama motoru · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Dönem kapasitesi:** CapacityLoad · GrossCapacity, DowntimeLoss, NetCapacity Her hesapta; takvim, vardiya, duruş, verim ya da adet değişince
- **Kullanılabilir stok:** Ön hesap ara tablosu (proje / ortak) Stok, açık arz ya da sahiplik değişince
- **Net talep (bucket bazlı):** Model girdisi Sipariş, tahmin, teklif ya da öncelik kuralı değişince
- **Kesin arz etiketi:** WorkOrder, PurchaseOrderLine → girdi 'Aynı proje arzı' kuralı ve tarih farkına göre
- **LLC:** Material Yalnız ürün ağacı değiştiyse
- **Sabitleme ve geçici değer sabitleri:** WorkspaceOverride → girdi Her manuel değişiklikte

### 29 · Ön hesap · Netleştirme izi
<sub>24. Ekranlar ve fonksiyonlar · F29 · D Planlama motoru · Mockup 1/2</sub>

![29 · Ön hesap · Netleştirme izi](mockups/m24f-0466-29-on-hesap-netlestirme-izi.png)

- **Sahiplik görünür:** Stok lotları ve açık arz proje ya da ortak etiketiyle; netleştirmenin ham maddesi.
- **Öncelik sırası:** İhtiyaçlar öncelik kuralıyla sıralı; her satırda nasıl karşılandığı yazılır.
- **Tek havuz sonucu:** Modele giden sayılar tek cümlede: stok, kesin arz, net ihtiyaç.
- **Pegging'den erişim:** İz, Pegging ekranından çekmece olarak açılır; ayrı ekran değil.

### 29 · Ön hesap · Hesap aşamaları
<sub>24. Ekranlar ve fonksiyonlar · F29 · D Planlama motoru · Mockup 2/2</sub>

![29 · Ön hesap · Hesap aşamaları](mockups/m24f-0467-29-on-hesap-hesap-asamalari.png)

- **Sistem sağlığında:** Her hesabın aşamaları ve süreleri; ön hesap ilk aşama.
- **Sayılarla özet:** Bucket, kapasite satırı, talep ve stok sayıları; beklenmedik sayı hemen fark edilir.
- **Kesin arz eşlemesi:** Aynı projenin arzıyla karşılanan ihtiyaç sayısı; yeni sipariş açılmadı.
- **Varsayımlar:** Takvimsiz kaynak ve negatif stok gibi varsayımlar uyarı olarak altta.

### 30 · MRP patlatma
<sub>24. Ekranlar ve fonksiyonlar · F30 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- **Not (K-198):** özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- Bağımsız talebi ağaç üzerinden bağımlı talebe çevirmek; dört aşamalı netleştirmeyle net ihtiyaç, sipariş adayları ve pegging iskeleti.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (ön hesaptan sonra, her plan hesabında)
  - Nereden: Plan hesabı aşaması · izi: Pegging ekranı çekmecesi ve Malzeme planı 'MRP adayları' görünümü
- **01:** Hazırlık: talepler öncelik sırasında; malzemeler LLC sırasına dizilir (0 = son ürün). Aynı seviyedeki ihtiyaçlar öncelik kuralıyla işlenir.
- **02:** Sahip belirleme: her ihtiyaç proje ya da ortak etiketini taşır; sahipli ihtiyaç önce sahipli arzla eşleşir.
- **GIRDI**
  - Ön hesap paketi: net talep, kullanılabilir stok, kesin arz, sahiplik
  - Malzeme ana verisi: tedarik tipi, temin süresi, güvenlik stoğu, fire; ürün ağacı katsayıları
  - Parametreler: öncelik kuralı, netleştirme sırası, 'negatif stok', 'rota yoksa', patlatma derinliği
- **03:** Dört aşamalı netleştirme, bucket sırasıyla: (1) proje stoğu, (2) projenin kesin arzı, (3) ortak stok, (4) ortak kesin arz. Kalan = net ihtiyaç.
- **04:** Tedarik planı adayı: net ihtiyaç için temin süresi geriye sayılarak başlangıç bucket'ı; tür (üretim, satın alma, fason) malzeme ana verisinden.
- **05:** Bağımlı talep: üretim adayı × ağaç katsayısı (fire dahil) alt malzemelere ihtiyaç olarak iner; zamanlama operasyon süreleriyle bucket bazında ofsetlenir.
- **ÇIKTI**
  - Net ihtiyaç (malzeme × bucket) ve bağımlı talep
  - Tedarik planı adayları (tür, miktar, başlangıç, bitiş)
  - Pegging iskeleti ve zamanlama uyarıları (temin süresi, sabit dönem)
- **06:** Pegging iskeleti: her arz–talep eşleşmesi ve her bağımlı talebin üst kaynağı kaydedilir.
- **07:** Son işlemler: temin süresi içinde kalan eksikler ve sabit döneme düşen adaylar işaretlenir; model için 'sabit' (kesin arz, sabitleme) ve 'karar' (aday) ayrımı yapılır.

### 30 · MRP patlatma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F30 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Netleştirme sırası ve öncelik kuralı parametriktir (PriorityRule, PlanningSetting); varsayılan: proje stoğu → proje arzı → ortak stok → ortak arz.
  - Aynı projenin kesin arzı varsa yeni aday açılmaz; tarih farkı 36'ya gider.
  - Sabit döneme düşen aday açılmaz, ihtiyaç ilk açık bucket'a kayar ve uyarı üretir.
  - Tahmin, siparişle tüketilir; kalan tahmin bağımsız talep sayılır (parametre).
  - Patlatma derinliği sınırı (varsayılan 20 seviye); aşılırsa döngü şüphesiyle durur.
- **HATA VE ISTISNA**
  - Ağaç döngüsü: malzeme ve altı atlanır, kritik uyarı.
  - Tedarik süresinin sabit ve değişken kısmı boş: süre 0 sayılmaz, motor bu tedarik satırını kullanmaz; veri kalitesinde uyarı.
  - Katsayı sıfır ya da negatif: satır atlanır, ana veri uyarısı.
  - Aday sayısı limiti (parametre) aşılırsa hesap durur; büyük veri uyarısı Sistem sağlığına.
- **ETKISI VE TETIKLENENLER**
  - Model kurma (31) adayları karar değişkeni olarak alır.
  - Malzeme planı 'MRP adayları' görünümü ve Pegging çekmecesi.
  - Uyarı üretme (37) temin süresi ve sabit dönem uyarılarını kullanır.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Net ihtiyaç:** Malzeme × bucket ara tablosu Talep, stok, arz ya da ağaç değişince
- **Bağımlı talep:** Alt malzeme ihtiyaçları Üst seviye adayı ya da katsayı değişince
- **Tedarik planı adayları:** PlannedSupply (taslak) Net ihtiyaç ya da temin süresi değişince
- **Pegging iskeleti:** Pegging (aday) Her hesapta baştan
- **Temin süresi uyarıları:** PlanWarning adayı Başlangıç bucket'ı geçmişe ya da sabit döneme düşünce
- **Stok projeksiyonu (ön):** Malzeme planı Net ihtiyaç ve adaylardan
- **ÖRNEK:** A → B → C (2) → D; A talebi 100 (H46). Temin: A ve B 1 hafta, C 1 hafta, D satın alma 2 hafta. A üretimi H45–H46 → B ihtiyacı 100 H45 → B üretimi H44 (sabit dönem: H45'e kayar, uyarı) → C 200 H44 → D 200 H43: başlangıç H41 geçmişte → 'temin süresi içinde eksik' uyarısı.
- **AÇIK KONU:** Tahmin tüketim penceresi (geriye / ileriye kaç bucket) parametre seti içinde mi tutulsun?

### 30 · MRP patlatma · Dört aşamalı netleştirme
<sub>24. Ekranlar ve fonksiyonlar · F30 · D Planlama motoru · Mockup 1/2</sub>

![30 · MRP patlatma · Dört aşamalı netleştirme](mockups/m24f-0470-30-mrp-patlatma-dort-asamali-netlestirme.png)

- **Seviye seviye:** LLC sırasıyla her malzemede ihtiyaç, bucket ve dört aşamanın sonucu.
- **Net ihtiyaç kırmızı:** Karşılanamayan miktar son sütunda; aday sipariş buradan doğar.
- **Aday listesi:** Tür, miktar, başlangıç ve bitiş; sabit döneme düşen uyarılı.
- **Sınır açık:** Adayların son halinin modelden geleceği yazılır.

### 30 · MRP patlatma · MRP adayları görünümü
<sub>24. Ekranlar ve fonksiyonlar · F30 · D Planlama motoru · Mockup 2/2</sub>

![30 · MRP patlatma · MRP adayları görünümü](mockups/m24f-0471-30-mrp-patlatma-mrp-adaylari-gorunumu.png)

- **Malzeme planında sekme:** Malzeme × hafta görünümünün yanında MRP adayları listesi.
- **Zamanlama etiketi:** Temin süresi içinde, sabit dönem, uygun; renkle ve metinle.
- **Pegging sütunu:** Adayın hangi siparişlere hizmet ettiği görünür.
- **Sayı özeti:** Kart başlığında aday ve uyarı sayısı.

### 31 · Model kurma
<sub>24. Ekranlar ve fonksiyonlar · F31 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- **Uygulama (7.5, K-180):** plan ve yük kaynak grubu düzeyindedir (`CapacityLoad` kaynak grubu × dönem); kapasite kaynakta hesaplanır, grupta toplanır; kritik olmayan grup sonsuz kapasitelidir; birden fazla gruba üye kaynağın kapasitesini yalnız kritik grupların yükü kullanır. Metindeki "kaynak" ve "vardiya" anlatımı Aşama 10'da bu modele göre yeniden yazılır.

- MRP iskeletinden kapasiteli optimizasyon modelini kurmak: değişkenler, kısıtlar, amaç; LP ya da MILP, çözücüden bağımsız.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her plan hesabında) · model tipi ve ağırlıklar: Admin ve üstü (senaryo tanımı, parametre seti)
  - Nereden: Plan hesabı aşaması · ayarları: Gece senaryo tanımı 'Model ayarları' · izi: Sistem sağlığı hesap kaydı
- **01:** Model tipi senaryo tanımından okunur: LP ya da MILP. Her zaman MILP çalışmaz; tip parametriktir.
- **02:** Karar değişkenleri: üretim P[malzeme, kaynak, bucket], satın alma Q (her zaman sürekli), stok I, geç karşılama B, fazla mesai O, fason S. MILP'de yalnız üretim tarafı tamsayı (parti / üretim siparişi sayısı).
- **GIRDI**
  - Ön hesap paketi ve MRP adayları (30)
  - Senaryo tanımı: model tipi, eksen ayarları (fazla mesai, fason, talep çarpanı, malzeme kısıtı)
  - Parametre seti: amaç ağırlıkları, limitler, alokasyon; çalışma sabitlemeleri
- **03:** Kısıtlar: malzeme dengesi (stok akışı + ağaç katsayıları), kapasite (Σ tüketim ≤ net kapasite + fazla mesai), fazla mesai ve dönem üst limitleri, alokasyon payları, sabit dönemdeki ve sabitlenmiş değerler eşitlik olarak.
- **04:** Amaç: ağırlıklı toplam — gecikme × öncelik, fazla mesai, fason, stok taşıma, erken üretim; ağırlıklar parametre setinden.
- **05:** Boyut kontrolü: talebi olmayan malzeme–bucket değişkenleri elenir; değişken ve kısıt sayısı sınırla karşılaştırılır (bucket birleştirme önerisi).
- **ÇIKTI**
  - Model nesnesi (iş modeli katmanı, çözücüden bağımsız)
  - Model özeti: tip, değişken ve kısıt sayısı, elenen değişken, gevşetilen kısıt
  - Plan kalitesi uyarı adayları (gevşetme, boyut)
- **06:** Olursuzluk önlemi: kapasite ve sabitleme kısıtlarına ağır cezalı gevşetme değişkeni eklenir; gevşeme olursa plan kalitesi uyarısı üretilir.
- **07:** Model nesnesi ve özeti (boyut, gevşetme) adaptöre (32) verilir; özet SolverLog'a yazılır.

### 31 · Model kurma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F31 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Satın alma değişkeni hiçbir zaman tamsayı değildir; yuvarlama son hesapta (35).
  - Sabitlenmiş ve sabit dönemdeki değerler eşitlik kısıtıdır; model onlara dokunmaz.
  - Faz 1 dışı: set-up, kalıp, fırın, raf ömrü; model bunları içermez.
  - Eksen ayarı kapalıysa ilgili değişken (fazla mesai, fason) üst sınırı sıfırdır; değişken silinmez, böylece senaryolar aynı yapıdadır.
  - Amaç ağırlıkları parametre setindedir; senaryolar farklı ağırlıkla çalışabilir.
- **HATA VE ISTISNA**
  - Çelişen sabitlemeler (aynı kaynakta kapasiteyi aşan iki sabitleme): gevşetme devreye girer, uyarı 'kısıt gevşetildi: …'.
  - Boyut sınırı aşımı: hesap durur, 'bucket yapısını kabalaştır' önerisi; System owner sınırı değiştirebilir.
  - Eksik katsayı (rota tüketimi boş): operasyon kapasite tüketmez, ana veri uyarısı.
  - Model kurulamazsa kurallı yerleştirme (33) devreye girer, plan 'kurallı' etiketi taşır.
- **ETKISI VE TETIKLENENLER**
  - Çözücü adaptörü (32) modeli alır.
  - Gevşetme ve boyut uyarıları Uyarı listesine (plan kalitesi).
  - Sistem sağlığında model özeti.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Karar değişkeni seti:** Model nesnesi Talep, stok ya da kapasite satırları değişince (her hesapta baştan kurulur)
- **Kısıt katsayıları:** Kapasite ve malzeme dengesi Verim, duruş, ağaç ya da rota değişince
- **Amaç ağırlıkları:** Parametre seti → model Set değişince
- **Sabitleme ve sabit dönem sabitleri:** WorkspaceOverride → eşitlik kısıtı Her manuel değişiklikte
- **Model özeti:** SolverLog Her kurulumda
- **ÖRNEK:** 8 kaynak × 46 bucket × 120 malzeme: 14.820 değişken, 9.140 kısıt. LP 40 sn, aynı model MILP 6 dk. Fazla mesai kapalı senaryoda O değişkenlerinin üst sınırı 0; model yapısı aynı kalır.
- **AÇIK KONU:** Amaç ağırlıklarının birimi (para mı, puan mı) ve müşteriye nasıl anlatılacağı. Çözücü seçimi geliştirmede.

### 31 · Model kurma · Model ayarları
<sub>24. Ekranlar ve fonksiyonlar · F31 · D Planlama motoru · Mockup 1/2</sub>

![31 · Model kurma · Model ayarları](mockups/m24f-0474-31-model-kurma-model-ayarlari.png)

- **Senaryo tanımında:** Model tipi ve amaç ağırlıkları senaryo tanımının çekmecesinde.
- **LP / MILP seçimi:** İki seçenek, her birinin ne demek olduğu bir satırla; satın alma sürekli notu.
- **Ağırlık tablosu:** Bileşen, ağırlık, birim; parametre setinden gelir, burada görülür ve değiştirilir.
- **Faz 1 dışı:** Modelde olmayanlar açıkça yazılı; beklenti yönetimi.

### 31 · Model kurma · Model özeti
<sub>24. Ekranlar ve fonksiyonlar · F31 · D Planlama motoru · Mockup 2/2</sub>

![31 · Model kurma · Model özeti](mockups/m24f-0475-31-model-kurma-model-ozeti.png)

- **Boyut bilgisi:** Değişken ve kısıt sayıları türlerine göre; büyüme izlenir.
- **Elenen değişken:** Talebi olmayan malzeme–bucket çiftleri; neden hızlı olduğu anlaşılır.
- **Gevşetilen kısıt:** Hangi kısıt, ne kadar, neden; uyarıya tek tıkla.
- **Sistem sağlığından:** Hesap kaydının içinde; kullanıcıyı ayrı ekrana göndermez.

### 32 · Çözücü adaptörü
<sub>24. Ekranlar ve fonksiyonlar · F32 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- İş modelini seçilen çözücünün biçimine çevirmek, çözdürmek ve sonucu geri okumak; çözücü değişse iş modeli değişmez.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem · çözücü ve parametreleri: System owner
  - Nereden: Plan hesabı aşaması · ayarları: Sistem ayarları → Motor · izi: Sistem sağlığı çözüm kaydı
- **01:** Adaptör arayüzü sabittir: kur (değişken sınırları, kısıt matrisi, amaç), çöz (zaman limiti, gap, iş parçacığı), oku (değerler, durum, gölge fiyatlar).
- **02:** Model nesnesi seçilen çözücünün biçimine çevrilir; ölçekleme (katsayı aralığı) kontrol edilir, gerekirse otomatik ölçeklenir.
- **GIRDI**
  - Model nesnesi (31)
  - Sistem ayarları: çözücü, MIP gap eşiği, iş parçacığı sayısı, süre bütçeleri
  - Hesap bağlamı: kanal (gece / hesaplama), süre bütçesi (34)
- **03:** Çözüm başlatılır; ilerleme (süre, gap, en iyi uygun çözüm) Job.Progress'e yazılır ve ekrana düşer.
- **04:** Durum okunur: optimal, uygun (süre bütçesi doldu), olursuz, sınırsız, hata.
- **05:** Değişken değerleri iş modeline geri yazılır; LP'de kapasite kısıtlarının gölge fiyatları darboğaz açıklaması (39) için saklanır.
- **ÇIKTI**
  - Çözüm: değişken değerleri ve durum (iş modelinde)
  - SolverLog kaydı; isteğe bağlı model dosyası
  - Job ilerleme bilgisi
- **06:** SolverLog: çözücü, sürüm, süre, durum, gap, iterasyon, amaç değeri; model isteğe bağlı dosya olarak (.lp) saklanır.

### 32 · Çözücü adaptörü · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F32 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Adaptör arayüzü dışında çözücüye özel kod yoktur; yeni çözücü yeni adaptör demektir.
  - Çözücü ve parametreleri yalnız System owner değiştirir; değişiklik denetim izine yazılır.
  - Adaptör testi: aynı küçük model iki çözücüde çözülüp amaç değeri karşılaştırılır (kurulum ve sürüm sonrası).
  - Çözücü kapalı ağda kurulum paketiyle gelir; lisanslı çözücü lisans dosyasıyla.
- **HATA VE ISTISNA**
  - Çözücü çökmesi: bir kez tekrar; yine olmazsa kurallı yerleştirme (33), plan 'kurallı' etiketi, Sistem sağlığına hata.
  - Sayısal sorun (ölçekleme uyarısı): yeniden ölçekleme ve tekrar; log.
  - Olursuz: gevşetme analizi sonucu uyarı; sabitleme çelişkisi kullanıcıya adıyla söylenir.
  - Süre bütçesi doldu ve uygun çözüm yok: 33 devreye girer.
- **ETKISI VE TETIKLENENLER**
  - Son hesap (35) değerleri kullanır.
  - Sistem sağlığı çözüm kaydı; süre ve gap metrikleri.
  - Plan kalitesi uyarıları (durum optimal değilse).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Çözüm değerleri:** İş modeli (P, Q, I, B, O, S) Her çözümde; ekran alanlarını son hesap (35) doldurur
- **Gölge fiyatlar:** İş modeli · kapasite kısıtları LP çözümünde; açıklama (39) için
- **Çözüm kaydı:** SolverLog Her çözümde
- **İlerleme:** Job.Progress Çözüm sırasında sürekli
- **ÖRNEK:** Aynı model: HiGHS 41 sn optimal, CBC 1 dk 50 sn optimal, amaç değeri aynı (1.284.300). Adaptör testi iki sonucu karşılaştırır ve farkı 0 olarak raporlar.
- **AÇIK KONU:** Çözücü seçimi geliştirme aşamasında (HiGHS aday). MILP için performans testi gerçek müşteri boyutunda yapılacak.

### 32 · Çözücü adaptörü · Çözücü ayarı
<sub>24. Ekranlar ve fonksiyonlar · F32 · D Planlama motoru · Mockup 1/2</sub>

![32 · Çözücü adaptörü · Çözücü ayarı](mockups/m24f-0478-32-cozucu-adaptoru-cozucu-ayari.png)

- **System owner ekranı:** Çözücü listesi, gap eşiği, iş parçacığı ve süre bütçeleri Motor sekmesinde.
- **Seçenekler:** Açık kaynak çözücüler seçilebilir; ticari çözücü lisans olmadan pasif.
- **Adaptör testi:** Aynı model iki çözücüde; amaç değeri farkı sağdaki kartta.
- **Kapalı ağ notu:** Çözücünün kurulum paketiyle geldiği bilgi kutusunda.

### 32 · Çözücü adaptörü · Çözüm kaydı
<sub>24. Ekranlar ve fonksiyonlar · F32 · D Planlama motoru · Mockup 2/2</sub>

![32 · Çözücü adaptörü · Çözüm kaydı](mockups/m24f-0479-32-cozucu-adaptoru-cozum-kaydi.png)

- **Durum ve süre:** Optimal mı, süre bütçesi mi; süre ve iterasyon.
- **Geri okuma adımları:** Değerler, gölge fiyatlar, son hesaba devir; hangi aşamada olduğu.
- **Log ve model dosyası:** Destek için çözücü logu ve model dosyası indirilebilir.
- **Sistem sağlığında:** Hesap kaydının altında; planlamacı ayrı araç kullanmaz.

### 33 · Kurallı yerleştirme ve sezgisel
<sub>24. Ekranlar ve fonksiyonlar · F33 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- Model çözüm üretemezse ya da süre dolarsa yedek yol: öncelik sırasıyla kapasiteye yerleştiren kurallı algoritma ve yerel iyileştirme.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (otomatik yedek) · senaryo tanımında 'kurallı' seçilebilir: Admin ve üstü
  - Nereden: Model olursuz / hata / süre bütçesi dolup uygun çözüm yoksa otomatik · Senaryo tanımı 'yöntem' ayarı
- **01:** Tetik: model olursuz ya da hata verdi, süre bütçesi doldu ve uygun çözüm yok, ya da senaryo tanımında yöntem 'kurallı' seçildi.
- **02:** Talepler öncelik kuralıyla sıralanır (müşteri sınıfı, tarih, proje, tip); sabitlenmiş ve sabit dönemdeki yükler önce kapasiteye yazılır.
- **GIRDI**
  - Ön hesap paketi ve MRP adayları
  - Öncelik kuralı, alternatif kaynak sırası (rota), fazla mesai ve fason limitleri
  - Sabitlemeler ve sabit dönem; süre bütçesinin kalan kısmı
- **03:** Her talep için ağaç üzerinden geriye doğru operasyonlar en erken uygun bucket'a yerleştirilir; alternatif kaynaklar rota sırasıyla denenir; kalan kapasite güncellenir.
- **04:** Kapasite yetmezse sırayla: fazla mesai (limit içinde), fason (senaryoda açıksa), erteleme (gecikme). Malzeme temin süresi içindeki eksik → erteleme.
- **05:** Sonuç modelle aynı çıktı yapısına yazılır (PlannedSupply, CapacityLoad, DemandFulfillment); plan 'yöntem: kurallı' etiketi taşır.
- **ÇIKTI**
  - Uygun plan (modelle aynı tablolar) ve 'kurallı' etiketi
  - Yerleştirme izi: hangi talep neden ertelendi
  - Plan kalitesi uyarısı: 'model çözüm bulamadı, kurallı yerleştirme kullanıldı'
- **06:** Sezgisel iyileştirme (parametre, varsayılan açık): kalan süre bütçesinde yerel arama ile gecikmeleri azaltma; her adım uygunluğu korur.
- **07:** Metrikler ve uyarılar aynı tanımla üretilir; senaryo karşılaştırmasında kurallı plan işaretli görünür.

### 33 · Kurallı yerleştirme ve sezgisel · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F33 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Kurallı yerleştirme sabitleme, sabit dönem ve limit kurallarına modelle aynı şekilde uyar.
  - Sonuç her zaman uygundur; kapasite aşımı yoktur, eksik gecikme olarak görünür.
  - Kurallı plan yayınlanabilir; yayın öncesi kontrolde yöntem bilgisi gösterilir.
  - Sezgisel iyileştirme süre bütçesini aşamaz; her ara sonuç saklanır.
- **HATA VE ISTISNA**
  - Kurallı yerleştirme de başarısız olursa (veri hatası): hesap 'hata' durumunda biter, önceki plan geçerli, Sistem sağlığına kayıt.
  - Alternatif kaynak tanımsız ve kapasite yoksa talep ertelenir; neden metni 'kapasite yok'.
  - Sonsuz döngü koruması: adım sayısı sınırı.
- **ETKISI VE TETIKLENENLER**
  - Senaryo karşılaştırmasında 'kurallı' etiketi.
  - Uyarı listesi: plan kalitesi uyarısı.
  - Sistem sağlığı: yöntem ve süre.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Tedarik planı kayıtları:** PlannedSupply Modelin yerine kurallı sonuç yazılır
- **Kaynak yükü:** CapacityLoad · Load, Overtime Yerleştirme sırasında bucket bucket
- **Teslim ve gecikme:** DemandFulfillment Her talep yerleştikçe
- **Metrikler:** PlanMetric Aynı tanımla; EngineUsed = kurallı
- **Plan kalitesi uyarısı:** PlanWarning Yöntem kurallıysa
- **ÖRNEK:** Kısıtlı malzeme senaryosu: MILP 30 dk'da uygun çözüm bulamadı. Kurallı yerleştirme 50 sn'de plan üretti (gecikme 112 gün), yerel iyileştirme 4 dk'da 96 güne indirdi. Senaryo 'kurallı' etiketiyle ana sayfada.
- **AÇIK KONU:** Sezgisel iyileştirmenin kapsamı (yalnız gecikme mi, fazla mesai de mi) ve varsayılan açık olup olmayacağı (öneri: açık).

### 33 · Kurallı yerleştirme ve sezgisel · Kurallı senaryo
<sub>24. Ekranlar ve fonksiyonlar · F33 · D Planlama motoru · Mockup 1/1</sub>

![33 · Kurallı yerleştirme ve sezgisel · Kurallı senaryo](mockups/m24f-0482-33-kuralli-yerlestirme-ve-sezgisel-kuralli-senaryo.png)

- **Etiket:** Senaryo kartında 'kurallı yerleştirme' sarı etiket; diğerleri LP / MILP.
- **Neden kurallı:** Sarı kutuda model durumu ve karşılaştırmanın yine geçerli olduğu.
- **Yerleştirme izi:** Adımlar ve sayıları: sıralama, yerleştirme, fazla mesai, erteleme, iyileştirme.
- **Çıkış yolları:** Modeli daha uzun bütçeyle yeniden dene ya da bu planla çalışma aç.

### 34 · Süre bütçesi
<sub>24. Ekranlar ve fonksiyonlar · F34 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- Her hesap türüne ayrı süre sınırı; süre dolunca o ana kadar bulunan en iyi uygun çözümü saklamak ve durumu açıkça göstermek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem · bütçeler: senaryo tanımı (Admin ve üstü), sistem ayarı (System owner)
  - Nereden: Her plan hesabında · ayarlar: Gece senaryo tanımı, System owner → Motor · görünüm: çalışma şeridi, Senaryolar
- **01:** Bütçe belirlenir: gece senaryosunda tanımdan, aktif hesaplamada ve termin sorgusunda sistem ayarından.
- **02:** Aşamalara pay verilir: ön hesap + MRP için küçük pay (ör. %15), kalan model ve son hesaba; aşama payını aşan hesap uyarı yazar.
- **GIRDI**
  - Senaryo tanımı süre bütçesi (gece), sistem ayarı (aktif hesaplama 3 dk, termin sorgusu 30 sn)
  - Gece bitiş sınırı (06:00)
  - Gap eşiği (optimal sayma sınırı)
- **03:** Çözücüye zaman limiti ve 'en iyi uygun çözümü sakla' parametresi geçilir; ilerleme (süre, gap) ekrana düşer.
- **04:** Süre dolunca: uygun çözüm varsa durum 'süre bütçesi · gap %x' ile plan yazılır; yoksa kurallı yerleştirme (33).
- **05:** Gece bitiş sınırı ayrıdır: 06:00'ı aşan senaryo durdurulur, en iyi çözüm saklanır, ana sayfada 'süre aşımı' görünür.
- **ÇIKTI**
  - PlanRun.Status: optimal / süre bütçesi / kurallı / hata
  - Çalışma şeridinde süre ve gap; gece senaryosunda etiket
  - Plan kalitesi uyarısı (gap eşiği aşıldıysa)
- **06:** Planlanan ve gerçek süre, gap ve durum SolverLog ve PlanRun'a yazılır; Sistem sağlığında izlenir.

### 34 · Süre bütçesi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F34 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Aktif hesaplamada kullanıcı en fazla bütçe kadar bekler; bütçe ekran süresini de kapsar.
  - Gap eşiği altı optimal sayılır (varsayılan %1).
  - Kullanıcı aktif hesaplamayı erken durdurup en iyi çözümü alabilir.
  - Bütçe hesap türü bazında; aynı çalışmada tekrar hesap aynı bütçeyle.
- **HATA VE ISTISNA**
  - Bütçe dolmadan çözücü hata verirse 32 kuralları (tekrar, kurallı).
  - Gece bitiş sınırında birden fazla senaryo durursa ana sayfa hepsini listeler; 41 ile gündüz yeniden çalıştırılır.
  - Çok kısa bütçe (model kurulumu bile sığmıyor): hesap 'bütçe yetersiz' ile durur, System owner'a uyarı.
- **ETKISI VE TETIKLENENLER**
  - Senaryolar ve çalışma özeti durum etiketi.
  - Uyarı listesi: plan kalitesi.
  - Sistem sağlığı: süre istatistikleri.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Süre bütçesi hesabı sınırlar; sonuç alanlarını son hesap (35) yazar. PlanRun.Status ve SolverLog güncellenir.
- **ÖRNEK:** Aktif hesaplama: 3 dk bütçe; 2:41'de gap %1,8. Süre dolunca en iyi uygun çözüm kullanılır, 'gap %1,8' etiketi ve plan kalitesi uyarısı yazılır. Gece: Kısıtlı malzeme 30 dk bütçeyi 00:58'de aştı, en iyi çözüm saklandı.

### 34 · Süre bütçesi · Hesap sırasında
<sub>24. Ekranlar ve fonksiyonlar · F34 · D Planlama motoru · Mockup 1/2</sub>

![34 · Süre bütçesi · Hesap sırasında](mockups/m24f-0485-34-sure-butcesi-hesap-sirasinda.png)

- **Şeritte süre ve gap:** Üstteki şeritte geçen süre, bütçe ve gap; kullanıcı ne kadar bekleyeceğini bilir.
- **Çekmecede ayrıntı:** Kanal, bütçe, aşama payı ve ne olacağı.
- **Erken durdurma:** Kullanıcı 'şimdi durdur ve en iyiyi kullan' diyebilir.
- **Gece farkı:** Gece bütçesi ve bitiş sınırı notta.

### 34 · Süre bütçesi · Bütçe dolunca
<sub>24. Ekranlar ve fonksiyonlar · F34 · D Planlama motoru · Mockup 2/2</sub>

![34 · Süre bütçesi · Bütçe dolunca](mockups/m24f-0486-34-sure-butcesi-butce-dolunca.png)

- **Uyarı tonunda bildirim:** Hesap bitti ama optimal değil; sarı bildirim, gap yazılı.
- **Plan yine kullanılabilir:** En iyi uygun çözüm plana yazıldı; kullanıcı devam edebilir.
- **Uyarı kaydı:** Plan kalitesi uyarısı iş listesine düştü; yayın kontrolünde görünür.
- **Tekrar seçeneği:** Yeniden hesap aynı bütçeyle; daha uzun bütçe System owner'da.

### 35 · Son hesap
<sub>24. Ekranlar ve fonksiyonlar · F35 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- **Not (K-198):** özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- Model çıktısını kullanıcı diline çevirmek: satın alma yuvarlama, tedarik planı kayıtları, pegging ile proje geri yazma, doluluk ve stok.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (çözümden sonra, her plan hesabında)
  - Nereden: Plan hesabı aşaması · izi: Öneriler ekranı (hesaplanan / yuvarlanmış), Pegging ekranı
- **01:** Değişken değerleri okunur: üretim, satın alma, stok, geç karşılama, fazla mesai, fason.
- **02:** Satın alma yuvarlanır: minimum, parti katı ve kutu kuralıyla (yön parametre, varsayılan yukarı); tedarikçi atanır; tarih temin süresinden geriye. PlannedSupply'a hesaplanan ve yuvarlanmış miktar ayrı yazılır.
- **GIRDI**
  - Çözüm değerleri (32) ya da kurallı sonuç (33)
  - Malzeme–tedarikçi parametreleri: minimum, parti katı, kutu, yuvarlama yönü
  - Ön hesap proje kırılımı ve pegging iskeleti (29, 30)
- **03:** Üretim ve fason tedarik planı kayıtlarını oluşturulur: bucket, kaynak, miktar. MILP'de miktar zaten tamsayı; LP'de parti kuralı uyumsuzluğu uyarı olarak işaretlenir.
- **04:** Pegging kurulur: arz–talep bağları; proje stoğu ve arzı önce aynı projeye, modelin tek havuz kararı öncelik sırasıyla projelere dağıtılır ve proje numarası geri yazılır.
- **05:** DemandFulfillment: her talep için planlanan tarih, eksik miktar, gecikme günü.
- **ÇIKTI**
  - PlannedSupply (hesaplanan ve yuvarlanmış miktar, tarihler, proje)
  - Pegging, DemandFulfillment, CapacityLoad.Load / Overtime
  - Stok projeksiyonu ve son hesap uyarı adayları
- **06:** CapacityLoad.Load ve Overtime doldurulur; doluluk yüzdesi (yük / net kapasite) hesaplanır.
- **07:** Stok projeksiyonu bucket bazında; yuvarlama farkı stok projeksiyonuna eklenir, 'fazla stok' eşiği uyarı adayı olur.

### 35 · Son hesap · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F35 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Satın alma yuvarlaması yalnız son hesapta; model sürekli karar verir.
  - Yuvarlama farkı kapasiteyi değiştirmez; üretimde yuvarlama yapılmaz (LP'de yalnız uyarı).
  - Pegging deterministiktir: aynı girdi aynı bağ; proje arzı başka projeye bağlanmaz.
  - Sabit dönemdeki kesin arz olduğu gibi bağlanır, yeni tedarik planı yazılmaz.
- **HATA VE ISTISNA**
  - Tedarikçi parametresi eksik: yuvarlama yapılmaz, uyarı 'parti kuralı yok'.
  - Pegging kapanmayan bağ (arz > talep): fazla arz stok projeksiyonuna, bilgi uyarısı.
  - Doluluk > %100 (gevşetme ya da sabitleme): aşırı yük uyarısı, kaynak kırmızı.
  - Son hesap hatası: plan yazılmaz, önceki plan geçerli, Sistem sağlığı.
- **ETKISI VE TETIKLENENLER**
  - Tüm planlama ekranları bu tabloları gösterir.
  - Mevcut arz önerileri (36), uyarı (37), metrik (38), açıklama (39) son hesaptan beslenir.
  - Çalışmada 'değişiklik etkisi' metrik farkı buradan.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Tedarik planı kayıtları:** PlannedSupply · Quantity, RoundedQuantity, dönem Her hesapta; model kararı değişince
- **Arz–talep bağı ve proje:** Pegging Her hesapta baştan; proje numaraları geri yazılır
- **Teslim ve gecikme:** DemandFulfillment · PlannedDate, ShortQty, DelayDays Her hesapta
- **Kaynak yükü ve doluluk:** CapacityLoad · Load, Overtime Her hesapta; kapasite ya da plan değişince
- **Stok projeksiyonu:** Malzeme planı Tedarik planı ve yuvarlama farkından
- **Fazla stok, parti uyarıları:** PlanWarning adayı Yuvarlama farkı eşiği aşınca
- **ÖRNEK:** Rulman R-12: model 912,4 adet (H46). Minimum 500, kutu 100, yön yukarı → 1.000. Pegging: 400 PRJ-2041 (SO-1182), 512 ortak (SO-1185, M-45), 88 yuvarlama farkı ortak stok. Doluluk: Freze H46 yük 243 sa / net 225 sa = %108.

### 35 · Son hesap · Yuvarlama ve pegging
<sub>24. Ekranlar ve fonksiyonlar · F35 · D Planlama motoru · Mockup 1/2</sub>

![35 · Son hesap · Yuvarlama ve pegging](mockups/m24f-0489-35-son-hesap-yuvarlama-ve-pegging.png)

- **Hesaplanan ve yuvarlanmış:** Modelin sürekli kararı ile kurallardan sonraki miktar yan yana; kural adımları görünür.
- **Proje geri yazma:** Yuvarlanmış miktarın proje ve ortak dağılımı; yuvarlama farkı ayrı satır.
- **Kapasite notu:** Satın alma yuvarlaması kapasiteyi etkilemez; fazla stok eşiği uyarısı.
- **Öneriler ekranından:** Satır seçilince çekmece; kullanıcı 'neden 1.000' sorusuna yanıt bulur.

### 35 · Son hesap · Arzdan yukarı pegging
<sub>24. Ekranlar ve fonksiyonlar · F35 · D Planlama motoru · Mockup 2/2</sub>

![35 · Son hesap · Arzdan yukarı pegging](mockups/m24f-0490-35-son-hesap-arzdan-yukari-pegging.png)

- **Arzdan yukarı ağaç:** Bir satın alma siparişinin hangi projeye ve siparişe gittiği.
- **Proje etiketi:** Son hesapta geri yazılan proje numarası ağaçta çip olarak.
- **Son hesap özeti:** Tedarik planı, yuvarlama, pegging bağı ve doluluk satırı sayıları.
- **Öne çek bağlantısı:** Arzın önerilen tarihi başlıkta; 36 ile bağ.

### 36 · Mevcut arz önerileri
<sub>24. Ekranlar ve fonksiyonlar · F36 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- **Yeniden ele alınacak (8.12; K-202):** mevcut arz önerilerinin tablosu (`SupplyRecommendation`) kalktı; planlı siparişin yerini Tedarik planı (`PlannedSupply`: Üretim planı · Satın alma planı) aldı. Bu fonksiyonun metni ve mockup'ı eski yapıya göredir; 8.10'da yeniden yazılır.

- Yeni sipariş yerine mevcut açık arzı düzeltmeyi önermek: öne çek, ertele, iptal, azalt; her öneri neden ve etkisiyle.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (son hesaptan sonra) · karar: Key user ve üstü (68)
  - Nereden: Plan hesabı aşaması · görünüm: Öneriler ekranı 'Mevcut arz için öneriler'
- **01:** Her kesin arz için pegging'den ihtiyaç tarihi ve miktarı alınır.
- **02:** Tarih farkı hesaplanır: ihtiyaç arzdan önceyse 'öne çek', sonraysa 'ertele'; bağı olmayan arz 'iptal' (ya da kısmi bağ: 'azalt').
- **GIRDI**
  - Kesin arz listesi ve pegging bağları (35)
  - İhtiyaç tarihleri (DemandFulfillment) ve sabit dönem
  - Parametreler: en küçük fark eşiği (gün / bucket), öne çekme uygunluğu (temin süresi, kapasite), öneri türleri
- **03:** Uygunluk kontrolü: öne çekmede tedarikçi temin süresi ya da üretim siparişinde kapasite; sabit dönemdeki arz dokunulmaz; fark eşiğin altındaysa öneri üretilmez.
- **04:** Etki hesaplanır: öneri uygulanırsa hangi siparişlerin gecikmesi ne kadar azalır (what-if, pegging üzerinden); etki puanı.
- **05:** SupplyRecommendation yazılır: tür, mevcut tarih, önerilen tarih, önerilen miktar, neden metni (39).
- **ÇIKTI**
  - SupplyRecommendation kayıtları (tür, tarih, miktar, neden, etki)
  - Öneriler ekranı 'mevcut arz' listesi
  - Karar alanları (68) için taslak
- **06:** Öneriler ekranında listelenir; karar (onay, ret, beklet) yayınla birlikte dışa aktarılır (Faz 1: Excel; ERP'ye geri yazma yok).

### 36 · Mevcut arz önerileri · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F36 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Aynı projenin kesin arzı varken yeni arz açılmaz; düzeltme önerisi üretilir (ön hesap kuralı).
  - Sabit dönemdeki arz için öneri yok.
  - Fark eşiği parametre (varsayılan 1 bucket); daha küçük fark öneri değildir.
  - İptal önerisi yalnız bağı olmayan arz için; kısmi bağda 'azalt'.
  - Öneri ERP'yi değiştirmez; kullanıcı kararı Excel'e çıkar (Faz 1).
- **HATA VE ISTISNA**
  - Temin süresi bilinmiyor: öne çek uygunluğu 'bilinmiyor', öneri uyarılı.
  - Çelişen öneriler (aynı arz için iki talep): tek öneri, etki puanı yüksek olan; diğer talep notta.
  - Pegging kapanmadıysa (fazla arz): iptal yerine 'azalt' ve bilgi uyarısı.
- **ETKISI VE TETIKLENENLER**
  - Öneriler ekranı; karar fonksiyonları (66, 68).
  - Açıklama metinleri (39) 'ne yapılabilir' bölümünde.
  - Yayın: kararlar dışa aktarım dosyasına.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Öneri listesi:** SupplyRecommendation Her hesapta baştan; kesin arz ya da ihtiyaç tarihi değişince
- **Etki (what-if):** DemandFulfillment (geçici) Öneri bazında pegging üzerinden
- **Öneri neden metni:** SupplyRecommendation.Reason (39) Her hesapta
- **Karar durumu:** Kullanıcı kararı Hesap değişince karar korunur, öneri değiştiyse 'yeniden gözden geçir' işareti
- **ÖRNEK:** PO-7781 (1.000 R-12, H48): ihtiyaç H45. Temin 14 gün, bugün H44 → H45 mümkün. Öneri: öne çek H45; etki: SO-1182 gecikme 9 → 2 gün, SO-1185 5 → 0; puan 87. Yeni sipariş açılmadı.
- **AÇIK KONU:** Öneri kararlarının ERP'ye otomatik yazılması Faz 1'de yok; Faz 2 için API gereksinimi.

### 36 · Mevcut arz önerileri · Öneri detayı
<sub>24. Ekranlar ve fonksiyonlar · F36 · D Planlama motoru · Mockup 1/1</sub>

![36 · Mevcut arz önerileri · Öneri detayı](mockups/m24f-0493-36-mevcut-arz-onerileri-oneri-detayi.png)

- **Neden ve etki:** İhtiyaç tarihi, fark, uygunluk ve etkilenen siparişler tek çekmecede.
- **Etki puanı:** Öneriler puanla sıralanır; önce en çok işe yarayan.
- **Yeni sipariş yok notu:** Aynı projenin arzı olduğu için yeni sipariş açılmadığı yazılır.
- **Karar butonları:** Onayla, reddet, beklet; onay yayınla Excel'e çıkar.

### 37 · Uyarı üretme
<sub>24. Ekranlar ve fonksiyonlar · F37 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- Hesap sonunda yedi kategoride uyarı üretmek; eşik ve önem parametrik; önceki hesaba göre yeni, güncellenen, kapanan işaretli.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her plan hesabının sonunda) · eşikler: Admin ve üstü (parametre seti)
  - Nereden: Plan hesabı aşaması · görünüm: Uyarı iş listesi (20), Ana sayfa, çalışma özeti
- **01:** Uyarı tanımları okunur; kapalı tanımlar atlanır.
- **02:** Teslim: gecikme > eşik; kapasite: doluluk > %100, ardışık bucket > %95, %30 altı; malzeme: temin süresi içinde eksik, güvenlik stoğu altı, fazla stok; raf ömrü yalnız uyarı.
- **03:** Ana veri ve işlem verisi: hesapta tespit edilen varsayımlar (rota yok, takvimsiz kaynak, negatif stok, parti kuralı yok); proje: ayrılmış stok yetersiz; plan kalitesi: gevşetme, süre bütçesi, kurallı yöntem, LP parti uyumsuzluğu.
- **GIRDI**
  - Son hesap tabloları: DemandFulfillment, CapacityLoad, stok projeksiyonu, PlannedSupply
  - Uyarı tanımları (WarningDefinition): kod, kategori, eşik, önem
  - Ön hesap ve model notları: varsayımlar, gevşetme, süre bütçesi, yöntem
- **04:** Her uyarı PlanWarning'e yazılır: kod, nesne, değer, eşik, şablon mesaj (39).
- **05:** Önceki hesapla (çalışmada bir önceki hesap, senaryoda dünkü senaryo) eşlenir: aynı nesne + kod → güncellendi; yoksa yeni; artık yok → kapandı.
- **06:** Onaylı plan yayınlanınca uyarılar iş listesine (20) taşınır; mevcut açık kayıtlarla eşlenir, notlar ve atamalar korunur.
- **ÇIKTI**
  - PlanWarning kayıtları (kategori, önem, nesne, değer, mesaj)
  - Yeni / güncellenen / kapanan işaretleri
  - Ana sayfa ve çalışma özeti sayıları

### 37 · Uyarı üretme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F37 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Eşik ve önem yalnız uyarı tanımlarından gelir; kodda sabit eşik yoktur.
  - Aynı nesne için aynı koddan tek uyarı; değer güncellenir.
  - Senaryo uyarıları senaryo ile silinir; onaylı plan uyarıları iş listesinde yaşar.
  - Raf ömrü Faz 1'de yalnız uyarı üretir; plan kararına girmez.
- **HATA VE ISTISNA**
  - Uyarı tanımı hatalı (eşik boş): tanım atlanır, sistem uyarısı.
  - Çok sayıda uyarı (> 5.000): kategori bazında özetlenir, detay Excel'e.
  - Eşleme belirsiz (nesne anahtarı değişti): uyarı yeni sayılır, eskisi kapanır.
- **ETKISI VE TETIKLENENLER**
  - Uyarı iş listesi (20), ana sayfa kritikler.
  - Yayın öncesi kontrol (76) kritik uyarı sayısı.
  - Çalışma özeti 'değişiklik etkisi' uyarı farkı.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Plan uyarıları:** PlanWarning Her hesapta baştan üretilir
- **Yeni / güncellenen / kapanan:** PlanWarning karşılaştırma Önceki hesaba göre
- **İş listesi kayıtları:** Uyarı iş listesi Yalnız yayında; notlar ve atamalar korunur
- **Ana sayfa sayıları:** Ana sayfa Gece senaryoları bitince
- **ÖRNEK:** Freze merkezi H46 doluluk %108 → kapasite, kritik (eşik %100), 'güncellendi: 104 → 108'. Rulman R-12 H45 400 eksik, temin 14 gün → malzeme, yüksek, 'yeni'. Boya hattı 4 hafta %28 → kapandı (bu hesapta %32).

### 37 · Uyarı üretme · Hesap sonu uyarıları
<sub>24. Ekranlar ve fonksiyonlar · F37 · D Planlama motoru · Mockup 1/1</sub>

![37 · Uyarı üretme · Hesap sonu uyarıları](mockups/m24f-0496-37-uyari-uretme-hesap-sonu-uyarilari.png)

- **Fark çipleri:** Yeni, güncellenen, kapanan: önceki hesaba göre fark çipleri; kullanıcı yalnız değişeni okur.
- **Değer ve eşik:** Her satırda ölçülen değer ve eşik yan yana; neden uyarı olduğu belli.
- **Yedi kategori:** Teslim, kapasite, malzeme, ana veri, işlem verisi, proje, plan kalitesi.
- **Eşikler görünür:** Sağda parametre setindeki eşikler; raf ömrü yalnız uyarı notu.

### 38 · Metrik hesaplama
<sub>24. Ekranlar ve fonksiyonlar · F38 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- Her hesap için aynı tanımla karşılaştırılabilir metrikler: teslim, gecikme, doluluk, fazla mesai, fason, stok değeri, satın alma.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her plan hesabının sonunda) · metrik seti ve ağırlıklar: Admin ve üstü
  - Nereden: Plan hesabı aşaması · görünüm: Senaryolar (karşılaştırma), Çalışma özeti, Ana sayfa
- **01:** Metrik tanımları okunur (sabit küme + parametreler); her metrik için kaynak tablo ve formül bellidir.
- **02:** Teslim metrikleri DemandFulfillment'tan: zamanında oran, geciken satır, toplam gecikme (gün, isteğe bağlı miktar ağırlıklı).
- **GIRDI**
  - Son hesap tabloları: DemandFulfillment, CapacityLoad, PlannedSupply, stok projeksiyonu
  - Metrik tanımları ve parametreler (gecikme ağırlığı, birim maliyet kaynağı, kısıtlı kaynak filtresi)
  - Karşılaştırma referansı: kaynak senaryo, önceki hesap, onaylı plan, dünkü senaryo
- **03:** Kapasite metrikleri CapacityLoad'dan: ortalama doluluk (kısıtlı kaynaklar), aşırı yüklü kaynak-bucket sayısı, fazla mesai saati; fason miktarı PlannedSupply'dan.
- **04:** Stok değeri: dönem sonu stok × birim maliyet (malzeme ana verisinden; yoksa adet olarak).
- **05:** PlanMetric'e yazılır; referansa göre fark hesaplanır (senaryo, önceki hesap, onaylı plan). En iyi değer yönü (yüksek iyi / düşük iyi) tanımda.
- **06:** Çalışmada her hesabın metrik farkı son değişikliklere bağlanır ('değişiklik etkisi'). Senaryo silinse de metrik özeti 30 gün saklanır.
- **ÇIKTI**
  - PlanMetric kayıtları (hesap × metrik)
  - Fark hesapları (kaynak senaryo, önceki hesap, onaylı plan, dün)
  - Değişiklik etkisi satırları (44)

### 38 · Metrik hesaplama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F38 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Metrik tanımı tüm hesap türlerinde aynıdır; yöntem (LP, MILP, kurallı) metriği değiştirmez.
  - Ortalama doluluk yalnız kısıtlı kaynaklar üzerinden; kısıtsız ve fason dahil değildir.
  - Birim maliyet yoksa stok değeri adet olarak gösterilir ve 'maliyet yok' etiketi taşır.
  - Metrik özeti senaryo silinse de 30 gün kalır (dünden bugüne için).
- **HATA VE ISTISNA**
  - Kaynak tablo boş (hesap yarım): metrik 'hesaplanamadı', karşılaştırmada '—'.
  - Maliyet verisi kısmen boş: stok değeri 'eksik maliyet' uyarısıyla.
  - Referans hesap silinmiş: fark '—', bilgi.
- **ETKISI VE TETIKLENENLER**
  - Senaryo karşılaştırma (42), çalışma özeti, ana sayfa 'dünden bugüne'.
  - Yayın öncesi fark tablosu (80).
  - Değişiklik izi etki sütunu (44).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Metrik değerleri:** PlanMetric Her hesapta baştan
- **Fark sütunları:** Senaryo karşılaştırma, çalışma özeti Referans değişince ya da yeni hesapta
- **Değişiklik etkisi:** Değişiklik izi Değişiklikten sonraki hesapta
- **Dünden bugüne:** Ana sayfa Gece senaryoları bitince, dünkü özetle
- **ÖRNEK:** Fazla mesai senaryosu: zamanında teslim 402/421 = %95,5… Çalışmada WO-5521 taşındıktan sonra hesap: gecikme 9 → 2 gün, fazla mesai 200 → 224 sa; etki satırı değişikliğe bağlanır.

### 38 · Metrik hesaplama · Metrik tanımları
<sub>24. Ekranlar ve fonksiyonlar · F38 · D Planlama motoru · Mockup 1/2</sub>

![38 · Metrik hesaplama · Metrik tanımları](mockups/m24f-0499-38-metrik-hesaplama-metrik-tanimlari.png)

- **Tanım ve kaynak:** Her metrik için formül ve kaynak tablo; planlamacı neyi karşılaştırdığını bilir.
- **Aynı tanım:** Model, MILP ve kurallı planlar aynı metrikle karşılaştırılır notu.
- **Senaryolardan erişim:** Karşılaştırma ekranında çekmece; ayrı ekran değil.
- **Saklama:** Metrik özeti senaryo silinse de kalır.

### 38 · Metrik hesaplama · Çalışma özeti farkları
<sub>24. Ekranlar ve fonksiyonlar · F38 · D Planlama motoru · Mockup 2/2</sub>

![38 · Metrik hesaplama · Çalışma özeti farkları](mockups/m24f-0500-38-metrik-hesaplama-calisma-ozeti-farklari.png)

- **Üç referans:** Kaynak senaryo, önceki hesap, bu hesap; fark renkli.
- **Değişiklik etkisi:** Her değişikliğin metrik farkı; neyin işe yaradığı görünür.
- **Kötüleşen de görünür:** Fazla mesai artışı kırmızı; takas açık.
- **Çalışma özeti:** Menüde Çalışma › Özet; yeniden hesap ve yayın buradan (K-82).

### 39 · Açıklama üretme
<sub>24. Ekranlar ve fonksiyonlar · F39 · D Planlama motoru · Çalışma prensibi 1/2</sub>

- Gecikme, eksik ve aşırı yükün nedenini kullanıcı diline çevirmek; Faz 1'de LLM kapalı, pegging ve kapasite verisinden şablon cümleler.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her plan hesabının sonunda) · şablonlar: System owner
  - Nereden: Plan hesabı aşaması · görünüm: Pegging 'Neden geç?', Sipariş bazlı 'neden' sütunu, uyarı mesajları, öneri nedenleri
- **01:** Her geciken ya da eksik talep için pegging zinciri talepten aşağı taranır; ilk darboğazlar bulunur: doluluk > %100 kaynak, temin süresi içinde eksik malzeme, kayan arz.
- **02:** Nedenler etkiye göre sıralanır (en fazla 3): malzeme eksiği, arz kayması, kapasite; LP gölge fiyatı sıralamaya yardım eder.
- **03:** Her neden için şablon seçilir ve değişkenler doldurulur: '{malzeme} {bucket}'te {eksik} eksik; açık sipariş {arz_tarihi}'de.'
- **GIRDI**
  - Pegging zinciri ve DemandFulfillment
  - CapacityLoad (doluluk, gölge fiyat), SupplyRecommendation
  - Açıklama şablonları (değişkenli cümleler) ve veri sözlüğü adları
- **04:** 'Ne yapılabilir' kuralla üretilir: ilgili mevcut arz önerisi varsa (36), fazla mesai limit içinde kalıyorsa, rotada alternatif kaynak varsa.
- **05:** Metinler DemandFulfillment, PlanWarning ve SupplyRecommendation mesaj alanlarına yazılır; ekranlar oradan okur.
- **ÇIKTI**
  - Neden metinleri (en fazla 3) ve 'ne yapılabilir' önerileri
  - Uyarı ve öneri mesajları
  - Pegging ağacında neden numaraları
- **06:** Dil modeli açıldığında (sonraki faz) aynı veri ve nedenler serbest metne çevrilir; şablon yolu yedek kalır.

### 39 · Açıklama üretme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F39 · D Planlama motoru · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Faz 1'de LLM kapalı; yalnız şablon.
  - Her metin veriye dayanır: her cümlenin kaynağı (tablo, alan) saklanır ve ekranda gösterilebilir.
  - Şablonlar Türkçe ve sade; değişken adları veri sözlüğünden; System owner düzenler, sürümlenir.
  - En fazla 3 neden; kalanlar ağaçta görünür.
- **HATA VE ISTISNA**
  - Şablon değişkeni boş (ör. arz tarihi yok): cümle kısa biçimiyle yazılır ('açık sipariş yok').
  - Zincir çok uzun (> 20 seviye): ilk 3 neden ve 'devamı ağaçta'.
  - Şablon hatası (sözlükte olmayan değişken): varsayılan şablon kullanılır, sistem uyarısı.
- **ETKISI VE TETIKLENENLER**
  - Pegging, Sipariş bazlı, Uyarılar, Öneriler ekranlarındaki metinler.
  - Yayın notuna otomatik özet (isteğe bağlı).
  - Ana sayfa kritik uyarı metinleri.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Neden metinleri:** DemandFulfillment (açıklama) Her hesapta; pegging ya da doluluk değişince
- **Ne yapılabilir:** Öneri bağlantıları SupplyRecommendation ve limitler değişince
- **Uyarı mesajları:** PlanWarning.Message Her hesapta
- **Öneri nedenleri:** SupplyRecommendation.Reason Her hesapta
- **ÖRNEK:** SO-1182/1 için: (1) Rulman R-12 H45'te 400 eksik; açık sipariş H48'de. (2) Gövde G-120'nin 60 adedi H48'e kaydı. (3) Freze merkezi H46 doluluk %108. Ne yapılabilir: PO-7781'i H45'e öne çek · Freze H46 +16 sa fazla mesai · WO-5524'ü CNC torna 2'ye aktar.
- **AÇIK KONU:** LLM açıldığında (sonraki faz) kapalı ağda yerel model gereksinimi ve donanımı.

### 39 · Açıklama üretme · Şablon yönetimi
<sub>24. Ekranlar ve fonksiyonlar · F39 · D Planlama motoru · Mockup 1/2</sub>

![39 · Açıklama üretme · Şablon yönetimi](mockups/m24f-0503-39-aciklama-uretme-sablon-yonetimi.png)

- **LLM kapalı:** Faz 1'de dil modeli kapalı; şablon yolu açıkça yazılı.
- **Şablon tablosu:** Her neden türü için cümle kalıbı ve kaynak tablolar.
- **Değişken adları:** Veri sözlüğünden; yanlış ad yazılamaz.
- **System owner:** Şablonlar yalnız System owner ekranından düzenlenir.

### 39 · Açıklama üretme · Neden metni ekranda
<sub>24. Ekranlar ve fonksiyonlar · F39 · D Planlama motoru · Mockup 2/2</sub>

![39 · Açıklama üretme · Neden metni ekranda](mockups/m24f-0504-39-aciklama-uretme-neden-metni-ekranda.png)

- **Numaralı nedenler:** En fazla 3 neden; ağaçta aynı numaralarla işaretli.
- **Ne yapılabilir:** Kurallardan üretilen öneriler; öneri puanı ve limitler yazılı.
- **Kaynak satırı:** Her metnin hangi veriden geldiği altta; güven verir.
- **Aksiyona geçiş:** Öneriler ve Kaynak bazlı ekranlara tek tık.

### E · Senaryo ve çalışma
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **40 · Gece akışı:** Her gece aynı sırayla: senaryo temizliği, veri çekme, validasyon, tam aktarım, senaryoların sırayla ve paralel çalışması.
- **41 · Senaryoyu yeniden çalıştırma (öneri):** Hata veren ya da süre bütçesini aşan gece senaryosunu gündüz yeniden başlatmak; ya da tanım değişikliğinden sonra bir senaryoyu yeniden üretmek.
- **42 · Senaryo karşılaştırma:** Gece senaryolarını aynı metriklerle yan yana görmek, en iyi değeri işaretlemek ve farkın hangi siparişlerden, kaynaklardan geldiğine inmek; çalışma açma kararı buradan verilir.
- **43 · Çalışma açma:** Bir gece senaryosu üzerinde kullanıcının kendi çalışma alanını açmak; değişiklikler bu alana yazılır, yeniden hesap ve yayın buradan yapılır.
- **44 · Değişiklik izi:** Çalışmadaki her manuel değişikliği (ekran, kayıt, eski ve yeni değer, sabitleme, etki) kaydetmek; geri alma, yayın notu ve denetim için tek kaynak.
- **45 · Değişikliği geri alma:** Çalışmadaki tek bir değişikliği ya da tümünü geri almak; bağımlı değişiklikleri önceden göstermek; iz bütünlüğünü korumak.
- **46 · Yeniden hesap:** Çalışmadaki değişikliklerden sonra planı yeniden çözmek; varsayılan olarak yalnız etkilenen kısmı (kaynak, malzeme, bucket komşuluğu) çözerek süreyi kısaltmak.
- **47 · Eş zamanlı çalışma sınırı:** Sunucuyu korumak: aynı anda en fazla 3 aktif hesaplama (hesaplama kanalı); fazlası sırada bekler ve sırası görünür.
- **48 · İş bitti bildirimi:** Uzun süren işlerin (yeniden hesap, yükleme, senaryo, sıradaki işin başlaması) bittiğini kullanıcıya anında, ekranı yenilemeden bildirmek ve ilgili ekranı tazelemek.
- **49 · Çalışma kapatma:** Yayınlanmayan çalışmayı kullanıcının kapatması ya da gece temizliğinde silinmesi; slotun boşalması.

### 40 · Gece akışı
<sub>24. Ekranlar ve fonksiyonlar · F40 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Her gece aynı sırayla: senaryo temizliği, veri çekme, validasyon, tam aktarım, senaryoların sırayla ve paralel çalışması. Sabaha karşılaştırılabilir senaryolar hazır olur.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (zamanlanmış) · zamanlama ve senaryo tanımları: Admin ve üstü
  - Nereden: Zamanlanmış iş (21:30 silme, 22:00 çekim) · görünüm: Ana sayfa, Gece senaryoları, Sistem sağlığı
- **01:** 21:30 temizlik: önceki gecenin senaryoları ve yayınlanmamış çalışmalar silinir; onaylı planlar ve bağlı veri versiyonları kalır (49).
- **02:** 22:00 veri çekme (01) → validasyon (04) → tam aktarım (05): yeni veri versiyonu. Hata eşiği aşan varlık dışarıda kalır (kısmiye döner).
- **GIRDI**
  - Zamanlanmış iş tanımları (saatler), aktif senaryo tanımları ve öncelik sırası
  - Sistem ayarları: paralel senaryo sayısı (2), gece bitiş sınırı (06:00), 'yükleme başarısızsa' davranışı
  - Veri çekme ve yükleme fonksiyonları (01, 04, 05)
- **03:** Aktif senaryo tanımları öncelik sırasıyla iş kuyruğuna (Job, gece kanalı) yazılır; aynı anda en fazla 2 senaryo (sistem ayarı) çalışır.
- **04:** Her senaryo bir plan hesabıdır: ön hesap (29) → MRP (30) → model (31–32) → son hesap (35) → öneri, uyarı, metrik, açıklama (36–39).
- **05:** Süre bütçesi senaryo tanımından; 06:00 bitiş sınırını aşan senaryo durdurulur, en iyi çözüm saklanır (34).
- **ÇIKTI**
  - Yeni veri versiyonu ve 4–6 senaryo (Scenario + PlanRun ve bağlı tablolar)
  - Ana sayfa özeti ve Sistem sağlığı kayıtları
  - Kritik uyarılar ve 'dünden bugüne' karşılaştırması
- **06:** Akış bitince ana sayfa özeti hazırlanır: adımlar, süreler, hatalar, kritik uyarılar, dünden bugüne (82). Bildirim uygulama içidir (kapalı ağ).

### 40 · Gece akışı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F40 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Gece kanalı hesaplama kanalından ayrıdır; gece akışı aktif hesaplamaları engellemez, kaynak paylaşımı sistem ayarıyla (işçi sayısı).
  - Yükleme başarısızsa senaryolar son veri versiyonuyla çalışır ve 'eski veri' etiketi taşır (parametre, öneri).
  - Gece akışı sırasında elle çekim ve yükleme kapalıdır.
  - Senaryolar yalnız bir gün yaşar; onaylı plan bir çalışmadan yayınlanır (77).
  - Akış saatleri ve paralellik Admin ayarıdır; bitiş sınırı System owner ayarıdır.
- **HATA VE ISTISNA**
  - Veri çekme başarısız: 01 kuralları; senaryolar son versiyonla ya da atlanır (parametre).
  - Bir senaryo hata verirse diğerleri devam eder; hata ana sayfada kırmızı.
  - Sunucu yeniden başlarsa yarım kalan işler kuyruktan yeniden alınır (heartbeat); tamamlanan adımlar tekrarlanmaz.
  - 06:00'a yetişmeyen senaryo durdurulur; gündüz yeniden çalıştırılabilir (41).
- **ETKISI VE TETIKLENENLER**
  - Ana sayfa (82) ve Senaryolar (42).
  - Veri kalitesi listesi ve uyarılar (yayınla).
  - Sistem sağlığı: süreler, hatalar, kuyruk.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Veri versiyonu ve türetilmiş alanlar:** DataVersion, FieldValueSource, LLC Tam aktarım ile (05)
- **Senaryo plan çıktıları:** PlanRun → CapacityLoad, PlannedSupply, Pegging, DemandFulfillment Her senaryoda baştan
- **Uyarı ve metrik:** PlanWarning, PlanMetric Her senaryoda
- **Dünden bugüne:** Ana sayfa Dünkü senaryo özetiyle
- **Silinen senaryolar:** Scenario, Workspace 21:30 temizlikte
- **ÖRNEK:** 21:30 silme → 22:00 çekim 21 dk → 22:18 yükleme v231 → 22:30 Baz ve Fazla mesai paralel (41 / 47 dk) → 23:20 Fason ve Talep +%10 → 00:30 Kısıtlı malzeme 30 dk bütçeyi aştı → 00:58 akış bitti, 4/5 senaryo tamam.
- **AÇIK KONU:** Yükleme başarısız olduğunda senaryoların eski veriyle çalışması (öneri) kararı. Paralel senaryo sayısı sunucu boyutuna göre belirlenecek.

### 40 · Gece akışı · Gece zaman çizelgesi
<sub>24. Ekranlar ve fonksiyonlar · F40 · E Senaryo ve çalışma · Mockup 1/2</sub>

![40 · Gece akışı · Gece zaman çizelgesi](mockups/m24f-0508-40-gece-akisi-gece-zaman-cizelgesi.png)

- **Tek çizelge:** Silme, çekim, yükleme ve senaryolar saat ekseninde; paralellik görünür.
- **Canlı durum:** Şu an çizgisi ve çalışan senaryo kırmızı; bitiş sınırı sağda.
- **Sıra ve paralellik:** Öncelik sırası ve en fazla 2 paralel senaryo altta yazılı.
- **Yönetim erişimi:** Zamanlamayı düzenleme ve ana sayfaya geçiş butonları.

### 40 · Gece akışı · Sabah özeti çekmecesi
<sub>24. Ekranlar ve fonksiyonlar · F40 · E Senaryo ve çalışma · Mockup 2/2</sub>

![40 · Gece akışı · Sabah özeti çekmecesi](mockups/m24f-0509-40-gece-akisi-sabah-ozeti-cekmecesi.png)

- **Adım adım sonuç:** Her adımın başlangıcı, süresi ve durumu; hata kırmızı.
- **Hata açıklaması:** Süre aşımında ne olduğu ve planın nasıl üretildiği.
- **Gece ayarları:** Paralel sayı, bitiş sınırı ve yükleme başarısızsa davranışı.
- **Sonraki adım:** Hatalı senaryoyu yeniden çalıştır ya da senaryolara git.

### 41 · Senaryoyu yeniden çalıştırma (öneri)
<sub>24. Ekranlar ve fonksiyonlar · F41 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Hata veren ya da süre bütçesini aşan gece senaryosunu gündüz yeniden başlatmak; ya da tanım değişikliğinden sonra bir senaryoyu yeniden üretmek. Aktif hesaplamaları bekletmez.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Senaryolar ekranı · senaryo kartı menüsü 'Yeniden çalıştır' · Ana sayfa hata satırı
- **01:** Kullanıcı senaryo kartından 'Yeniden çalıştır' seçer; pencere senaryonun dünkü durumunu (hata, süre aşımı, kurallı) özetler.
- **02:** Veri versiyonu seçilir: gece versiyonu (karşılaştırma bozulmaz) ya da güncel versiyon (gün içi yükleme varsa, uyarıyla).
- **GIRDI**
  - Senaryo tanımı (parametre seti, model tipi, eksenler)
  - Veri versiyonu seçimi: gece versiyonu ya da güncel
  - Bu çalıştırmaya özel süre bütçesi (isteğe bağlı)
- **03:** Süre bütçesi bu çalıştırma için değiştirilebilir (ör. 30 → 60 dk); kanal gece, öncelik düşük: aktif hesaplamalar beklemez.
- **04:** Yeni PlanRun kuyruğa girer; mevcut senaryo sonucu bitene kadar görünür kalır, kartta 'yeniden · süre' etiketi ve üst şeritte ilerleme.
- **ÇIKTI**
  - Yeni PlanRun ve senaryo sonucu (eskisinin yerine)
  - Senaryo kartında 'yeniden çalıştırıldı · kim · saat' bilgisi
  - Bildirim ve denetim izi
- **05:** Hesap bitince yeni sonuç eskisinin yerine geçer; bildirim (48) gelir. Bu senaryodan açılmış çalışmalar eski PlanRun'a bağlı kalır ve uyarı alır.
- **06:** Ana sayfa ve senaryo karşılaştırması güncellenir; işlem denetim izine yazılır.

### 41 · Senaryoyu yeniden çalıştırma (öneri) · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F41 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Aynı anda tek senaryo yeniden çalıştırılır; ikinci istek kuyrukta bekler.
  - Gece kanalı düşük öncelik: hesaplama kanalındaki aktif hesaplamalar önce.
  - Güncel veri versiyonu seçilirse kartta 'v232' etiketi; karşılaştırma ekranı farklı versiyonu uyarır.
  - Senaryo yine gece silinir; sonuç kalıcı değildir.
  - End user bu işlemi göremez.
- **HATA VE ISTISNA**
  - Yeniden çalıştırma da süre aşarsa: en iyi çözüm, 'süre bütçesi' etiketi; kurallı plana düşerse yine 'kurallı'.
  - Senaryo tanımı bu arada silindiyse: işlem reddedilir, açıklama.
  - Gece akışı başladıysa (21:30 sonrası) gündüz yeniden çalıştırma kapalıdır.
- **ETKISI VE TETIKLENENLER**
  - Senaryolar ve ana sayfa güncellenir.
  - Bağlı açık çalışmalara 'kaynak senaryo yenilendi' uyarısı.
  - Sistem sağlığı: iş kaydı.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Senaryo plan çıktıları:** PlanRun ve bağlı tablolar Yeni hesapta baştan; eskisi bitince değiştirilir
- **Metrik ve karşılaştırma:** PlanMetric Yeni hesapta
- **Ana sayfa satırı:** Ana sayfa Hesap bitince
- **Bağlı çalışma uyarısı:** Workspace Kaynak senaryo yenilendi işareti
- **ÖRNEK:** Kısıtlı malzeme gece 30 dk'da süre aştı (kurallı plan). 09:50'de Cavide 60 dk bütçeyle, v231 ile yeniden başlattı; 10:38'de MILP gap %0,9 ile bitti, kart güncellendi, bildirim geldi.
- **AÇIK KONU:** Öneri fonksiyon; kabul edilirse Senaryolar ekranına menü ve ana sayfaya kısayol eklenir.

### 41 · Senaryoyu yeniden çalıştırma (öneri) · Menüden başlatma
<sub>24. Ekranlar ve fonksiyonlar · F41 · E Senaryo ve çalışma · Mockup 1/3</sub>

![41 · Senaryoyu yeniden çalıştırma (öneri) · Menüden başlatma](mockups/m24f-0512-41-senaryoyu-yeniden-calistirma-oneri-menuden-baslatma.png)

- **Kart menüsü:** Senaryo kartında menü: yeniden çalıştır, çalışma aç, Excel, tanıma git.
- **Hatalı senaryo:** Süre aşan senaryo kartı farklı renkte; menü aynı yerde.
- **Yetki:** End user menüyü görmez; Key user ve üstü.
- **Ana sayfa kısayolu:** Hata satırından da aynı pencere açılır.

### 41 · Senaryoyu yeniden çalıştırma (öneri) · Seçenekler ve onay
<sub>24. Ekranlar ve fonksiyonlar · F41 · E Senaryo ve çalışma · Mockup 2/3</sub>

![41 · Senaryoyu yeniden çalıştırma (öneri) · Seçenekler ve onay](mockups/m24f-0513-41-senaryoyu-yeniden-calistirma-oneri-secenekler-ve-onay.png)

- **Veri versiyonu seçimi:** Gece versiyonu (karşılaştırılabilir) ya da güncel; sonucu yazılı.
- **Süre bütçesi:** Bu çalıştırmaya özel bütçe; tanım değişmez.
- **Kanal bilgisi:** Gece kanalı, düşük öncelik; aktif hesaplamalar beklemez.
- **Eski sonuç kalır:** Bitene kadar eski sonuç görünür; bağlı çalışma uyarısı.

### 41 · Senaryoyu yeniden çalıştırma (öneri) · Hesap sürüyor
<sub>24. Ekranlar ve fonksiyonlar · F41 · E Senaryo ve çalışma · Mockup 3/3</sub>

![41 · Senaryoyu yeniden çalıştırma (öneri) · Hesap sürüyor](mockups/m24f-0514-41-senaryoyu-yeniden-calistirma-oneri-hesap-suruyor.png)

- **Kart etiketi:** Senaryo kartında 'yeniden · 14 / 60 dk' çipi.
- **Üst şerit:** İlerleme, süre ve gap; kullanıcı başka işine devam eder.
- **Karşılaştırma korunur:** Mevcut sonuç tabloda kalır; bitince yenisiyle değişir.
- **Bildirim:** Bitince iş bitti bildirimi (48) gelir.

### 42 · Senaryo karşılaştırma
<sub>24. Ekranlar ve fonksiyonlar · F42 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- **Raporlar'a taşındı (K-204):** Senaryo karşılaştırma ayrı ekran değildir; Raporlar altında "Senaryo karşılaştırma raporu" olur (geliştirme 9.7). Metin eski tasarımdır.
- Gece senaryolarını aynı metriklerle yan yana görmek, en iyi değeri işaretlemek ve farkın hangi siparişlerden, kaynaklardan geldiğine inmek; çalışma açma kararı buradan verilir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user onaylı plan raporunda görür, senaryoları görmez
  - Nereden: Senaryolar ekranı (8) · Çalışma özeti 'kaynak senaryoya göre' sütunu
- **01:** Gece senaryoları kartlar halinde listelenir: durum, ana metrik, yöntem etiketi (LP / MILP / kurallı), veri versiyonu.
- **02:** Karşılaştırma tablosu metrik × senaryo; her metrik için en iyi değer yönüne göre yeşil işaretlenir; baz senaryoya göre fark sütunu isteğe bağlı.
- **GIRDI**
  - PlanMetric satırları (senaryo × metrik) (38)
  - Kullanıcı tercihi: metrik seti, baz senaryo, fark gösterimi
  - Detay için DemandFulfillment ve CapacityLoad (iki senaryo)
- **03:** Metrik seti ve baz senaryo kullanıcı tercihinde saklanır (varsayılan 8 metrik).
- **04:** Metrik hücresi tıklanınca fark çekmecesi: iki senaryo arasında farkı yaratan siparişler ya da kaynaklar ve fark nedeni (39 metinleri).
- **05:** Farklı veri versiyonuyla hesaplanmış senaryo varsa tabloda uyarı etiketi; karşılaştırma yine gösterilir.
- **ÇIKTI**
  - Karşılaştırma tablosu ve fark çekmecesi
  - Excel dışa aktarımı
  - Çalışma açma geçişi
- **06:** Tablo Excel'e aktarılır; seçilen senaryoda çalışma açılır (43).

### 42 · Senaryo karşılaştırma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F42 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Karşılaştırma yalnız okur; senaryoyu değiştirmez.
  - Yöntem farkı (kurallı) tabloda görünür; metrik tanımı aynı olduğu için karşılaştırma geçerlidir.
  - Senaryo silinse de metrik özeti 30 gün kalır; detay çekmecesi silinmiş senaryoda açılmaz.
  - Kullanıcı tercihi kullanıcı başına saklanır.
- **HATA VE ISTISNA**
  - Senaryo hata ile bittiyse sütun '—' ve kırmızı durum; detay yok.
  - Veri versiyonu farkı: uyarı etiketi, tablo yine gösterilir.
  - Çok sayıda senaryo (> 8): yatay kaydırma, sabit metrik sütunu.
- **ETKISI VE TETIKLENENLER**
  - Çalışma açma (43).
  - Excel raporu (86).
  - Kullanıcı tercih kaydı.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; PlanMetric okunur. Fark çekmecesi iki senaryonun DemandFulfillment ve CapacityLoad tablolarından istek üzerine hesaplanır.
- **ÖRNEK:** Geciken satır: Baz 6, Fazla mesai 2. Fark çekmecesi: SO-1182, SO-1185, SO-1194, SO-1197 fazla mesaiyle zamanında; SO-1190 ve SO-1201 her ikisinde geç (geçmiş talep, R-12 eksik). Bedel +184 sa fazla mesai.

### 42 · Senaryo karşılaştırma · Metrik farkı çekmecesi
<sub>24. Ekranlar ve fonksiyonlar · F42 · E Senaryo ve çalışma · Mockup 1/2</sub>

![42 · Senaryo karşılaştırma · Metrik farkı çekmecesi](mockups/m24f-0517-42-senaryo-karsilastirma-metrik-farki-cekmecesi.png)

- **Hücreden detaya:** Metrik hücresi tıklanınca farkı yaratan siparişler listelenir.
- **İki senaryo yan yana:** Her sipariş için iki senaryodaki tarih ve gecikme; renkli.
- **Fark nedeni:** Şablon açıklama (39): hangi kaynak, kaç saat fazla mesai.
- **Bedel özeti:** Kazancın bedeli (fazla mesai saati) tek cümlede; çalışma aç butonu.

### 42 · Senaryo karşılaştırma · Karşılaştırma ayarları
<sub>24. Ekranlar ve fonksiyonlar · F42 · E Senaryo ve çalışma · Mockup 2/2</sub>

![42 · Senaryo karşılaştırma · Karşılaştırma ayarları](mockups/m24f-0518-42-senaryo-karsilastirma-karsilastirma-ayarlari.png)

- **Metrik seti:** Gösterilecek metrikler çiplerle seçilir; kullanıcıya özel saklanır.
- **Baz senaryo:** Fark sütunları seçilen baza göre; mutlak ya da yüzde.
- **En iyi değer:** Yeşil işaret ve sıralama isteğe bağlı.
- **Varsayılana dön:** Tek tıkla 8 metrik varsayılanı.

### 43 · Çalışma açma
<sub>24. Ekranlar ve fonksiyonlar · F43 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- **Çalışma katmanı kalktı (K-207):** "Çalışma" (çalışma aç / kaydet / at, `Workspace`, `WorkspaceOverride`) yoktur; her şey senaryoya bağlıdır, kişisel deneme için kullanıcı kendi senaryosunu açar. Müdahale aynı planın üstünde, ayrı alanlarda yapılır. Fonksiyon 43–49'un metinleri eski tasarımdır; 8.6 Müdahale altyapısı adımında yeniden ele alınır.
- Bir gece senaryosu üzerinde kullanıcının kendi çalışma alanını açmak; değişiklikler bu alana yazılır, yeniden hesap ve yayın buradan yapılır. Senaryo olduğu gibi kalır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user açamaz
  - Nereden: Senaryolar ekranı 'Çalışma aç' · senaryo kartı menüsü · Ana sayfa 'Baz senaryoda çalışma aç'
- **01:** Kullanıcı senaryo seçer, 'Çalışma aç' der; pencere senaryo bilgisini, açık çalışmaları ve slot durumunu gösterir.
- **02:** Sınır kontrolü: 3 aktif hesaplama varsa açılmaz; kullanıcı sıraya girer ya da kendi çalışmasını kapatır (47, 49).
- **GIRDI**
  - Kaynak senaryo (PlanRun, veri versiyonu, parametre seti)
  - Çalışma adı (varsayılan senaryo + kullanıcı)
  - Eş zamanlı sınır ve açık çalışma listesi (47)
- **03:** Workspace kaydı: sahip, senaryo, durum = açık, CurrentPlanRunId = senaryonun hesabı. Veri kopyalanmaz; değişiklikler WorkspaceOverride'da tutulur.
- **04:** Menüde Çalışma grubunun ekranları açılır ve bağlam çubuğunda çalışmanın adı görünür (K-82) (özet, doluluk, manuel planlama görünümleri, malzeme, öneriler, pegging, termin, yayın); çalışma veri versiyonuna bağlı kalır.
- **ÇIKTI**
  - Workspace kaydı; menüde çalışma ekranları ve bağlam çubuğunda çalışma adı
  - Bildirim: çalışma açıldı
  - Denetim izi kaydı
- **05:** Başkaları çalışmayı yalnız sahibi izin verirse salt okunur görür; aynı çalışmada iki kişi değişiklik yapamaz.
- **06:** Açılış denetim izine yazılır; kullanıcı bir sonraki girişte açık çalışmasına döner.

### 43 · Çalışma açma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F43 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Kullanıcı başına en fazla 1 açık çalışma (öneri); yeni açmak için eskisi kapatılır ya da yayınlanır.
  - Çalışma veri versiyonunu değiştirmez; yeni veri için yeni çalışma açılır.
  - Yayınlanmayan çalışma gece silinir (49).
  - Salt okunur paylaşım isteğe bağlı; değişiklik yalnız sahibi.
  - Admin başka kullanıcının çalışmasını kapatabilir, değiştiremez.
- **HATA VE ISTISNA**
  - Sınır dolu: pencere nedenini ve açık çalışmaları gösterir; sıraya girme seçeneği.
  - Senaryo bu arada silindiyse (gece akışı başladı): açma reddedilir.
  - Kullanıcının zaten açık çalışması varsa: ona dönme ya da kapatıp yeni açma seçeneği.
- **ETKISI VE TETIKLENENLER**
  - Aktif hesaplama sayacı (47) artar.
  - Çalışma özeti ve planlama ekranları bu bağlamda açılır.
  - Sistem sağlığı: açık çalışmalar.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; çalışma senaryonun hesabına bağlanır. İlk yeniden hesap (46) kullanıcı değişiklik yapınca çalışır.
- **ÖRNEK:** 09:05 Cavide 'Fazla mesai açık' senaryosunda çalışma açar (slot 3/3). Değişiklik yapmadan özet senaryoyla aynıdır. Mert'in çalışması salt okunur paylaşılmadığı için görünmez.
- **AÇIK KONU:** Kullanıcı başına tek açık çalışma kuralı (öneri). Salt okunur paylaşımın varsayılanı.

### 43 · Çalışma açma · Açma penceresi
<sub>24. Ekranlar ve fonksiyonlar · F43 · E Senaryo ve çalışma · Mockup 1/3</sub>

![43 · Çalışma açma · Açma penceresi](mockups/m24f-0521-43-calisma-acma-acma-penceresi.png)

- **Senaryo bilgisi:** Kaynak senaryo, yöntem, veri versiyonu ve saat tek satırda.
- **Slot durumu:** Açık çalışmalar ve 2 / 3 bilgisi; kullanıcı sınırı önceden görür.
- **Ad ve paylaşım:** Ad otomatik; salt okunur paylaşım isteğe bağlı, varsayılan kapalı.
- **Ne olacak:** Değişikliklerin ayrı tutulduğu ve gece silineceği bilgi kutusunda.

### 43 · Çalışma açma · Çalışma açıldı
<sub>24. Ekranlar ve fonksiyonlar · F43 · E Senaryo ve çalışma · Mockup 2/3</sub>

![43 · Çalışma açma · Çalışma açıldı](mockups/m24f-0522-43-calisma-acma-calisma-acildi.png)

- **Çalışma bağlamı:** Bağlam çubuğunda çalışma adı; planlama ekranları menüde Çalışma grubunun altında, üst sekme yok (K-82).
- **Bildirim:** Yeşil bildirim: kaynak senaryo ve değişiklik yok.
- **Özet aynı:** Değişiklik yapılmadan metrikler senaryoyla aynı.
- **Geri dönüş:** Sonraki girişte kullanıcı açık çalışmasına döner.

### 43 · Çalışma açma · Sınır dolu
<sub>24. Ekranlar ve fonksiyonlar · F43 · E Senaryo ve çalışma · Mockup 3/3</sub>

![43 · Çalışma açma · Sınır dolu](mockups/m24f-0523-43-calisma-acma-sinir-dolu.png)

- **Açık neden:** 3 / 3 slot kimde, ne zamandır; boşta kalan işaretli.
- **Üç seçenek:** Kendi çalışmanı kapat, sıraya gir, Admin'den kapatmasını iste.
- **Sıraya gir:** Slot boşalınca bildirim; kullanıcı beklemek zorunda değil.
- **Admin yetkisi:** Boşta kalan çalışmayı Admin kapatabilir (49).

### 44 · Değişiklik izi
<sub>24. Ekranlar ve fonksiyonlar · F44 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Çalışmadaki her manuel değişikliği (ekran, kayıt, eski ve yeni değer, sabitleme, etki) kaydetmek; geri alma, yayın notu ve denetim için tek kaynak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her manuel değişiklikte) · görüntüleme: çalışma sahibi, Admin ve üstü
  - Nereden: Çalışma özeti 'Değişiklikler' kartı → tam liste · her değişikliğin çekmecesi
- **01:** Her manuel değişiklik WorkspaceOverride'a yazılır: tablo, kayıt, alan, eski değer, yeni değer, sabitleme, kullanıcı, zaman; aynı anda AuditLog.
- **02:** Tek işlemle birden fazla hücre değişiyorsa (sürükle-bırak, bölme) tek değişiklik grubu olarak numaralanır.
- **GIRDI**
  - Manuel planlama ve öneri kararları (50–68) tarafından yapılan değişiklikler
  - WorkspaceOverride kayıtları; hesap sonrası metrikler (38)
  - Kullanıcı ve zaman bilgisi
- **03:** Yeniden hesap (46) bitince metrik farkı son değişikliklere bağlanır ve 'etki' sütununa yazılır.
- **04:** Liste: numara, saat, ekran, kayıt, eski → yeni, sabitleme, etki, durum (aktif / geri alındı); filtre ve Excel.
- **05:** Çekmece: değişikliğin ayrıntısı, etkilediği metrikler ve ona dayanan sonraki değişiklikler (bağımlılık).
- **ÇIKTI**
  - WorkspaceOverride ve AuditLog kayıtları
  - Değişiklik listesi ve çekmecesi; Excel dışa aktarımı
  - Yayın notu ekleri
- **06:** Yayında (77) aktif değişiklikler yayın notuna eklenir; çalışma silinse de yayınlanan çalışmanın izi onaylı planla kalır.

### 44 · Değişiklik izi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F44 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Hiçbir değişiklik silinmez; geri alınan 'geri alındı' işaretiyle kalır.
  - Etki, değişiklikten sonraki hesabın metrik farkıdır; iki değişiklik arasında hesap yoksa etki birlikte yazılır.
  - End user değişiklik izini görmez.
  - Yayınlanmayan çalışma gece silinince WorkspaceOverride gider, AuditLog kalır.
- **HATA VE ISTISNA**
  - Hesap yapılmadan yayın denenirse: 'etki hesaplanmadı' uyarısı, yayın kontrolü (76) durdurur.
  - Kayıt bu arada veri versiyonunda değiştiyse (yeni çalışma): değişiklik 'kaynak değişti' etiketiyle görünür.
  - Çok sayıda değişiklik (> 500): sayfalama ve filtre; Excel.
- **ETKISI VE TETIKLENENLER**
  - Geri alma (45) ve yayın notu (79).
  - Çalışma özeti kartı ve değişiklik etkisi (38).
  - Denetim izi (98).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; iz yazılır. 'Etki' sütunu yeniden hesap (46) sonrasında doldurulur.
- **ÖRNEK:** #4 Gantt: WO-5521 H47 → H46 60 + H48 40, sabitlenmiş. Hesap #4822 sonrası etki: CNC torna 1 H47 %112 → %98, SO-1182 gecikme 9 → 2 gün, fazla mesai +24 sa. #5 (12 onay) bu hesaba dayanır.

### 44 · Değişiklik izi · Değişiklik çekmecesi
<sub>24. Ekranlar ve fonksiyonlar · F44 · E Senaryo ve çalışma · Mockup 1/2</sub>

![44 · Değişiklik izi · Değişiklik çekmecesi](mockups/m24f-0526-44-degisiklik-izi-degisiklik-cekmecesi.png)

- **Eski ve yeni:** Kayıt, eski değer, yeni değer, sabitleme ve hangi hesapla işlendiği.
- **Etki tablosu:** Hesap sonrası metrik farkı; neyi değiştirdiği sayıyla.
- **Bağımlı değişiklikler:** Bu hesaba dayanan sonraki kararlar; geri almadan önce görünür.
- **Geri al butonu:** Kırmızı; onay penceresi 45'te.

### 44 · Değişiklik izi · Tam liste
<sub>24. Ekranlar ve fonksiyonlar · F44 · E Senaryo ve çalışma · Mockup 2/2</sub>

![44 · Değişiklik izi · Tam liste](mockups/m24f-0527-44-degisiklik-izi-tam-liste.png)

- **Filtre ve sayaç:** Ekran, kullanıcı, durum; aktif ve geri alınan sayısı.
- **Geri alınan kalır:** Geri alınan satır gri, silinmez; iz bütünlüğü.
- **Sabitleme sütunu:** Hangi değişikliklerin modeli bağladığı görünür.
- **Yayın notu:** Aktif liste yayın notuna eklenir; Excel'e alınır.

### 45 · Değişikliği geri alma
<sub>24. Ekranlar ve fonksiyonlar · F45 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Çalışmadaki tek bir değişikliği ya da tümünü geri almak; bağımlı değişiklikleri önceden göstermek; iz bütünlüğünü korumak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Çalışma sahibi · Admin (başkasının çalışmasında yalnız tümünü geri alma, slot kurtarma için)
  - Nereden: Çalışma özeti değişiklik listesi 'Geri al' · değişiklik çekmecesi · 'Tümünü geri al'
- **01:** Kullanıcı listeden ya da çekmeceden 'Geri al' seçer; tümü için 'Tümünü geri al'.
- **02:** Bağımlılık kontrolü: aynı kaydı sonradan değiştiren ya da bu hesaba dayanan kararlar (öneri onayları) listelenir; uyarı.
- **03:** Onay penceresi: ne geri alınacak (yeni → eski), kilidin kalkacağı, planın 'yeniden hesap gerekli' durumuna geçeceği.
- **GIRDI**
  - WorkspaceOverride kayıtları ve bağımlılık bilgisi (44)
  - Mevcut hesap durumu (son hesap, kaydedilmemiş değişiklik)
  - Kullanıcı seçimi: tek değişiklik ya da tümü
- **04:** WorkspaceOverride satırı silinmez, 'geri alındı' işaretlenir (kim, ne zaman); AuditLog kaydı.
- **05:** Değer kaynak senaryo değerine döner; ekranlarda hücre normal görünüme geçer, sabitleme kalkar; kaynak yükü önizlemesi güncellenir.
- **ÇIKTI**
  - Güncellenmiş değişiklik listesi (geri alındı işaretli)
  - Plan durumu: yeniden hesap gerekli (tekil) ya da senaryoya dönüş (tümü)
  - Denetim izi kaydı
- **06:** Tümü geri alınırsa çalışma kaynak senaryo hesabına döner (yeni hesap gerekmez); öneri kararları korunur ve 'yeniden gözden geçir' işareti alır.

### 45 · Değişikliği geri alma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F45 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Geri alma silmez; iz kalır.
  - Geri alınan değişikliğe dayanan öneri kararları silinmez, işaretlenir.
  - Yeniden hesap sırasında geri alma yapılamaz; hesap bitince.
  - Tümünü geri alma çalışmayı senaryo hesabına bağlar; yeniden hesap gerekmez.
  - Yayınlanmış çalışmada geri alma yoktur; yeni çalışma açılır.
- **HATA VE ISTISNA**
  - Kaynak değer artık geçerli değilse (senaryo yeniden çalıştırıldı): kullanıcıya bildirilir, güncel senaryo değeri kullanılır.
  - Bağımlı değişiklik zinciri uzunsa (> 10): özetlenir, tam liste çekmecede.
  - Hesap sürüyorken istek: 'hesap bitince' uyarısı, buton pasif.
- **ETKISI VE TETIKLENENLER**
  - Plan durumu ve çalışma özeti.
  - Manuel planlama ekranlarında hücre ve sabitleme görünümü.
  - Yeniden hesap (46) gerekliliği.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Etkilenen hücre değerleri:** Manuel planlama görünümleri Kaynak senaryo değerine döner; model kararına açılır
- **Kaynak yükü önizlemesi:** CapacityLoad (geçici) Anında; kesin değer yeniden hesapta
- **Sabitleme sabitleri:** WorkspaceOverride → model girdisi Sabitleme kalkar
- **Plan durumu:** Workspace 'Yeniden hesap gerekli' ya da senaryoya dönüş
- **Öneri kararı işaretleri:** SupplyRecommendation / PlannedSupply karar Hesaba dayanan kararlar 'yeniden gözden geçir'
- **ÖRNEK:** #4 (WO-5521 bölme) geri alınır: WO-5521 H47 100'e döner, sabitleme kalkar, plan 'yeniden hesap gerekli'. #5'teki 12 onay korunur; yeni hesaptan sonra 3 öneri değiştiği için 'yeniden gözden geçir' işareti alır.

### 45 · Değişikliği geri alma · Tek değişiklik onayı
<sub>24. Ekranlar ve fonksiyonlar · F45 · E Senaryo ve çalışma · Mockup 1/2</sub>

![45 · Değişikliği geri alma · Tek değişiklik onayı](mockups/m24f-0530-45-degisikligi-geri-alma-tek-degisiklik-onayi.png)

- **Yeni → eski:** Ne geri alınacağı ve kilidin kalkacağı tabloda.
- **Bağımlılık uyarısı:** Bu hesaba dayanan onaylar; korunur ama işaretlenir.
- **Plan durumu:** Yeniden hesap gerekeceği bilgi kutusunda.
- **Kırmızı buton:** Geri alma tehlikeli aksiyon; kiremit birincil buton.

### 45 · Değişikliği geri alma · Tümünü geri alma
<sub>24. Ekranlar ve fonksiyonlar · F45 · E Senaryo ve çalışma · Mockup 2/2</sub>

![45 · Değişikliği geri alma · Tümünü geri alma](mockups/m24f-0531-45-degisikligi-geri-alma-tumunu-geri-alma.png)

- **Kapsam listesi:** Tüm aktif değişiklikler; korunacak olanlar işaretli.
- **Senaryoya dönüş:** Çalışma başlangıç hesabına döner; yeni hesap gerekmez.
- **Sabitlemeler kalkar:** Kırmızı kutuda sonuçlar: sabitleme, öneri kararları.
- **Onay kutusu:** Yeniden hesap seçeneği; burada gerekmediği yazılı.

### 46 · Yeniden hesap
<sub>24. Ekranlar ve fonksiyonlar · F46 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Çalışmadaki değişikliklerden sonra planı yeniden çözmek; varsayılan olarak yalnız etkilenen kısmı (kaynak, malzeme, bucket komşuluğu) çözerek süreyi kısaltmak. Ekran kilitlenmez; sonuç bildirimle gelir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Çalışma sahibi (Key user ve üstü)
  - Nereden: Manuel planlama ekranlarında 'Kaydet ve yeniden planla' · Çalışma özeti 'Yeniden hesapla'
- **01:** Kullanıcı 'Kaydet ve yeniden planla' der; pencere son hesaptan beri değişiklikleri ve kapsamı gösterir.
- **02:** Etki alanı belirlenir: değişen hücrelerin kaynak, malzeme (ağaç yukarı ve aşağı) ve bucket komşuluğu; kapsam dışı değişkenler önceki değerlerinde sabitlenir. 'Tüm plan' seçilebilir.
- **GIRDI**
  - Son hesaptan beri değişiklikler (WorkspaceOverride) ve sabitlemeler
  - Kapsam seçimi: etkilenen kısım (varsayılan) ya da tüm plan
  - Süre bütçesi (aktif hesaplama, 3 dk) ve kuyruk durumu (47)
- **03:** Job (hesaplama kanalı, yüksek öncelik) kuyruğa girer; 3 sınırı doluysa sıra ve tahmini süre gösterilir (47).
- **04:** Hesap aşamaları çalışır (29–39, kapsam içinde); ilerleme üst şeritte; ekran kullanılabilir, yeni değişiklik 'hesap bitince tekrar gerekecek' uyarısıyla yapılabilir.
- **ÇIKTI**
  - Yeni PlanRun ve bağlı tablolar (kapsam içinde güncel)
  - Değişen hücre ve sipariş vurguları; değişiklik etkisi
  - Bildirim; Sistem sağlığı iş kaydı
- **05:** Bitince yeni PlanRun çalışmanın geçerli hesabı olur; önceki hesap karşılaştırma için kısa süre saklanır; bildirim (48) ve ekran tazeleme.
- **06:** Değişen hücreler ve siparişler ekranlarda vurgulanır (eski değer altında); değişiklik etkisi (44) yazılır.

### 46 · Yeniden hesap · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F46 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Sabitlenmiş değerler ve sabit dönem sabittir.
  - Etkilenen kısım varsayılan; sonuç tüm planla aynı olmayabilir, kullanıcı isterse tüm planı çözer (öneri).
  - Süre bütçesi 3 dk (sistem ayarı); dolarsa en iyi çözüm (34).
  - Hesap sırasında geri alma ve yayın kapalı; değişiklik yapılabilir.
  - Aynı çalışmada aynı anda tek hesap.
- **HATA VE ISTISNA**
  - Olursuzluk (sabitleme çelişkisi): gevşetme ve uyarı; çelişen sabitlemeler adıyla listelenir.
  - Süre bütçesi doldu: en iyi çözüm, uyarı tonunda bildirim.
  - Kuyruk dolu: sıraya alınır, tahmini bekleme; kullanıcı iptal edebilir.
  - Hesap çökmesi: önceki hesap geçerli kalır, hata bildirimi, Sistem sağlığı.
- **ETKISI VE TETIKLENENLER**
  - Tüm planlama ekranları yeni hesabı gösterir.
  - Değişiklik izi etki sütunu (44), uyarılar (37), metrikler (38).
  - Yayın kontrolü 'son değişiklikten sonra hesap yapıldı' (76).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Kaynak yükü ve doluluk:** CapacityLoad · Load, Overtime Kapsam içindeki kaynak × bucket
- **Tedarik planı kayıtları ve öneriler:** PlannedSupply, SupplyRecommendation Kapsam içindeki malzemeler
- **Pegging:** Pegging Kapsam içinde baştan; dışı korunur
- **Teslim ve gecikme:** DemandFulfillment Kapsamdaki talepler
- **Uyarı ve metrik:** PlanWarning, PlanMetric Tüm plan için yeniden (hızlı)
- **Açıklama metinleri:** DemandFulfillment, PlanWarning Değişen talepler için
- **Değişiklik etkisi:** Değişiklik izi Son değişikliklere bağlanır
- **ÖRNEK:** WO-5521 bölündü (sabitlenmiş). Etkilenen kısım: CNC torna 1, Freze, Montaj A; G-120, A-10, K-22 ve altı; H45–H51. Hesap 58 sn: CNC torna 1 H47 %112 → %98, Freze H46 %108 → %95, SO-1182 9 → 2 gün.
- **AÇIK KONU:** Etkilenen kısım çözümünün tüm plan çözümünden sapma payı; kullanıcıya 'tam çözüm öner' eşiği (öneri).

### 46 · Yeniden hesap · Kapsam ve başlatma
<sub>24. Ekranlar ve fonksiyonlar · F46 · E Senaryo ve çalışma · Mockup 1/3</sub>

![46 · Yeniden hesap · Kapsam ve başlatma](mockups/m24f-0534-46-yeniden-hesap-kapsam-ve-baslatma.png)

- **Değişiklik özeti:** Son hesaptan beri ne değişti; neyin hesaplanacağı belli.
- **Etkilenen kısım:** Kaynak, malzeme ve bucket kapsamı ve tahmini süre; tüm plan seçeneği.
- **Sabitler:** Sabitleme ve sabit dönemin korunacağı yazılı.
- **Kuyruk bilgisi:** Hemen başlayıp başlamayacağı pencerede.

### 46 · Yeniden hesap · Hesap sürüyor
<sub>24. Ekranlar ve fonksiyonlar · F46 · E Senaryo ve çalışma · Mockup 2/3</sub>

![46 · Yeniden hesap · Hesap sürüyor](mockups/m24f-0535-46-yeniden-hesap-hesap-suruyor.png)

- **Şerit:** Aşama, süre ve gap üstte; ekran sabitlenmez.
- **Uyarı bildirimi:** Yeni değişiklik yapılırsa tekrar hesap gerekeceği söylenir.
- **Serbest gezinme:** Kullanıcı başka sekmeye geçebilir; bildirim takip eder.
- **Kuyruk durumu:** Sırada bekliyorsa sıra ve tahmini süre şeritte.

### 46 · Yeniden hesap · Sonuç ve değişenler
<sub>24. Ekranlar ve fonksiyonlar · F46 · E Senaryo ve çalışma · Mockup 3/3</sub>

![46 · Yeniden hesap · Sonuç ve değişenler](mockups/m24f-0536-46-yeniden-hesap-sonuc-ve-degisenler.png)

- **Değişen hücreler:** Mavi çerçeveli hücreler; eski değer altında ok ile.
- **Yeşil bildirim:** Süre, durum ve kaç hücre / sipariş değişti.
- **Değişenleri göster:** Filtre ile yalnız değişen satırlar.
- **Etki yazıldı:** Değişiklik izi etki sütunu doldu; özet metrikler güncel.

### 47 · Eş zamanlı çalışma sınırı
<sub>24. Ekranlar ve fonksiyonlar · F47 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Sunucuyu korumak: aynı anda en fazla 3 aktif hesaplama (hesaplama kanalı); fazlası sırada bekler ve sırası görünür. Gece kanalı ayrı; kısa işler için küçük kota.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem · sınır: System owner · takılan işi iptal: Admin ve üstü
  - Nereden: Her aktif hesaplamada (46, termin sorgusu) · görünüm: hesap penceresi, üst şerit, Sistem sağlığı
- **01:** Aktif hesaplama isteği Job tablosuna 'hesaplama' kanalıyla yazılır; aktif sayısı sorgulanır (satır kilidiyle, yarış önlenir).
- **02:** Sınır doluysa iş 'sırada' olur; kullanıcıya sıra numarası ve tahmini bekleme (sürüyor işlerin kalan süresinden) gösterilir; iptal edebilir.
- **GIRDI**
  - Sistem ayarı: eş zamanlı aktif hesaplama (3), kısa iş kotası (1, öneri), kalp atışı eşiği
  - Job tablosu: kanal, durum, kalp atışı, süre
  - İstek: kullanıcı, iş türü, tahmini süre
- **03:** Kısa işler (termin sorgusu ≤ 30 sn) ayrı küçük kotadan çalışır; uzun hesapları beklemez (öneri).
- **04:** Çalışan iş kalp atışı yazar; 2 × süre bütçesi boyunca kalp atışı yoksa 'takıldı' sayılır, Admin iptal eder ya da sistem otomatik kapatır (parametre); slot boşalır.
- **05:** Slot boşalınca sıradaki iş otomatik başlar; kullanıcıya bildirim (48).
- **ÇIKTI**
  - Job durumu (çalışıyor, sırada, takıldı, bitti, iptal)
  - Kullanıcıya sıra ve tahmini bekleme
  - Sistem sağlığı kuyruk görünümü
- **06:** Sistem sağlığı kuyruğu canlı gösterir: kanal, kullanıcı, durum, süre, kalp atışı.

### 47 · Eş zamanlı çalışma sınırı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F47 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Sınır System owner ayarıdır (sunucu boyutuna göre); gece kanalı sınıra dahil değildir ama işçi sayısını paylaşır.
  - Aynı çalışmada aynı anda tek hesap.
  - Sıradaki iş kullanıcı tarafından iptal edilebilir; başkasının işi yalnız Admin tarafından (takıldıysa).
  - Sunucu yeniden başlarsa 'çalışıyor' işler 'yeniden başlatıldı' olarak kuyruğa döner.
- **HATA VE ISTISNA**
  - Takılan iş: kalp atışı yok → Admin iptal / otomatik kapatma; kullanıcıya 'hesap iptal edildi, yeniden deneyin'.
  - Kuyruk çok uzun (> 5): uyarı; System owner'a sınır önerisi.
  - Job tablosu erişilemez: hesap başlatılamaz, anlaşılır hata, Sistem sağlığı.
- **ETKISI VE TETIKLENENLER**
  - Yeniden hesap (46) ve termin sorgusu başlama zamanı.
  - Sistem sağlığı (94) kuyruk ve sınır metrikleri.
  - Bildirimler (48).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; kuyruk yönetimidir. Job.Status, Progress ve HeartbeatAt güncellenir.
- **ÖRNEK:** 09:46 Cavide hesap ister; Mert, Selin ve Ayşe'nin işleri sürüyor (3/3). İş 1. sıraya girer, tahmini 1 dk 20 sn; Ayşe'nin termin sorgusu kısa kotada bittiği için slot etkilenmez; Mert'in işi bitince Cavide'nin hesabı başlar.
- **AÇIK KONU:** Kısa iş kotası (öneri) ve takılan iş için otomatik kapatma süresi.

### 47 · Eş zamanlı çalışma sınırı · Sıraya alındı
<sub>24. Ekranlar ve fonksiyonlar · F47 · E Senaryo ve çalışma · Mockup 1/2</sub>

![47 · Eş zamanlı çalışma sınırı · Sıraya alındı](mockups/m24f-0539-47-es-zamanli-calisma-siniri-siraya-alindi.png)

- **Açık neden:** 3 / 3 kimde, ne kadar kaldı; tahmini bekleme süresi.
- **Beklerken devam:** Kullanıcı ekranı kullanmaya devam eder; şeritte sıra.
- **Kısa iş kotası:** Termin sorgusunun ayrı kotadan çalıştığı bilgi kutusunda (öneri).
- **İptal:** Sıradaki istek iptal edilebilir.

### 47 · Eş zamanlı çalışma sınırı · Kuyruk yönetimi
<sub>24. Ekranlar ve fonksiyonlar · F47 · E Senaryo ve çalışma · Mockup 2/2</sub>

![47 · Eş zamanlı çalışma sınırı · Kuyruk yönetimi](mockups/m24f-0540-47-es-zamanli-calisma-siniri-kuyruk-yonetimi.png)

- **Canlı kuyruk:** Kanal, kullanıcı, durum, süre, kalp atışı; takılan iş kırmızı.
- **Takılan işi iptal:** Admin kırmızı butonla slot kurtarır.
- **Sayaçlar:** Aktif hesaplama, sırada, kısa iş kotası, gece kanalı ayrı.
- **Sınır ayarı:** System owner sınırı buradan değiştirir.

### 48 · İş bitti bildirimi
<sub>24. Ekranlar ve fonksiyonlar · F48 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Uzun süren işlerin (yeniden hesap, yükleme, senaryo, sıradaki işin başlaması) bittiğini kullanıcıya anında, ekranı yenilemeden bildirmek ve ilgili ekranı tazelemek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem · her kullanıcı kendi işlerinin bildirimini alır; Admin sistem olaylarını
  - Nereden: WebSocket kanalı · bildirim merkezi (çan) · ekran içi bildirim
- **01:** Job durumu değişince sunucu ilgili kullanıcılara WebSocket mesajı yayınlar (iş sahibi; sistem olaylarında Admin).
- **02:** İstemci bildirimi sağ altta gösterir (ton: yeşil tamam, sarı süre bütçesi, kırmızı hata) ve bildirim merkezine yazar (son 20).
- **GIRDI**
  - Job durum değişiklikleri (bitti, hata, süre bütçesi, sırada → çalışıyor)
  - Kullanıcı tercihleri (bildirim türleri, ses)
  - Bağlantı durumu
- **03:** Kullanıcı ilgili çalışma ekranındaysa ekran tazelenir ve değişen hücreler vurgulanır; başka ekrandaysa bildirimden tek tıkla gider.
- **04:** Bağlantı koparsa istemci 10 sn'de yeniden bağlanır ve son durumu sorgular (yedek: 30 sn'de bir sorgu); kaçan bildirim merkeze düşer.
- **05:** Gece işleri bildirim merkezi yerine ana sayfaya yazılır (gece kimse bağlı değildir).
- **ÇIKTI**
  - Ekran bildirimi ve bildirim merkezi kaydı
  - Ekran tazeleme ve değişen hücre vurguları
  - Bağlantı durumu göstergesi
- **06:** Kapalı ağda e-posta ve SMS yoktur; bildirim uygulama içidir.

### 48 · İş bitti bildirimi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F48 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Bildirim yalnız iş sahibine; paylaşılan çalışmada salt okunur izleyenlere de (isteğe bağlı).
  - Bildirimler saklanmaz; son 20 oturum boyunca, ana sayfa gece için.
  - Ekran tazeleme kullanıcının kaydedilmemiş girişini silmez; önce uyarır.
  - Kapalı ağ: uygulama içi bildirim dışında kanal yok.
- **HATA VE ISTISNA**
  - WebSocket bağlanamıyor (proxy, port): yedek sorgu devreye girer, göstergede 'yedek mod'.
  - Bildirim kaçtı: merkezde görünür; ekran tazelenmemişse 'yenile' uyarısı.
  - Kullanıcı çıkış yaptıysa: bir sonraki girişte 'siz yokken' listesi.
- **ETKISI VE TETIKLENENLER**
  - Çalışma ekranları tazelenir.
  - Kuyruk (47) sıradaki iş başladı bildirimi.
  - Ana sayfa (gece işleri).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; bildirim ve ekran tazeleme. Değişen hücre vurguları hesabın (46) kendi çıktısından okunur.
- **ÖRNEK:** 09:46 Cavide Sipariş bazlı ekranındayken hesap biter: yeşil bildirim, tablo tazelenir, SO-1182 planlanan H48 → H46 vurgulanır. Mert başka ekranda; bildirimden tek tıkla doluluk ekranına gider.

### 48 · İş bitti bildirimi · Ekran içi bildirim
<sub>24. Ekranlar ve fonksiyonlar · F48 · E Senaryo ve çalışma · Mockup 1/2</sub>

![48 · İş bitti bildirimi · Ekran içi bildirim](mockups/m24f-0543-48-is-bitti-bildirimi-ekran-ici-bildirim.png)

- **Sağ altta bildirim:** Süre, durum ve ne değiştiği; ekranı kapatmaz.
- **Otomatik tazeleme:** Açık ekran yeni hesapla yenilenir; kaydedilmemiş giriş varsa önce uyarır.
- **Ton:** Yeşil tamam, sarı bütçe, kırmızı hata.
- **Tek tık:** Başka ekrandan ilgili ekrana geçiş.

### 48 · İş bitti bildirimi · Bildirim merkezi
<sub>24. Ekranlar ve fonksiyonlar · F48 · E Senaryo ve çalışma · Mockup 2/2</sub>

![48 · İş bitti bildirimi · Bildirim merkezi](mockups/m24f-0544-48-is-bitti-bildirimi-bildirim-merkezi.png)

- **Son 20:** Oturum boyunca bildirimler; renk çubuğu türü gösterir.
- **Bağlantı durumu:** WebSocket bağlı mı, yedek sorgu modu açık mı.
- **Tercihler:** Hangi bildirimler, ses; başkalarının yayınları isteğe bağlı.
- **Kapalı ağ:** E-posta yok; yalnız uygulama içi.

### 49 · Çalışma kapatma
<sub>24. Ekranlar ve fonksiyonlar · F49 · E Senaryo ve çalışma · Çalışma prensibi 1/2</sub>

- Yayınlanmayan çalışmayı kullanıcının kapatması ya da gece temizliğinde silinmesi; slotun boşalması. Yayınlanmış çalışmanın izi onaylı planla kalır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Çalışma sahibi · Admin (işlem yapılmayan çalışmayı kapatma) · sistem (gece 21:30)
  - Nereden: Bağlam çubuğu 'Çalışmayı kapat' · Sistem sağlığı açık çalışmalar · gece akışı temizliği
- **01:** Kullanıcı 'Çalışmayı kapat' der; pencere kaydedilmemiş değişiklik, yayın durumu ve sonuçları gösterir; 'önce yayınla' seçeneği sunulur.
- **02:** Onayla: Workspace durumu = kapalı, slot boşalır (47), sıradaki iş başlar; kaydedilmemiş değişiklik atılır, kayıtlı değişiklikler iz olarak kalır.
- **GIRDI**
  - Workspace durumu, kaydedilmemiş değişiklikler, yayın durumu
  - Son işlem zamanı (boşta kalma)
  - Gece temizlik zamanı ve saklama kuralları
- **03:** Kapatılan çalışma aynı gün 'devam et' ile yeniden açılabilir (öneri); gece silinince açılamaz.
- **04:** Admin, Sistem sağlığından işlem yapılmayan (eşik: 1 sa, parametre) çalışmayı kapatabilir; sahibine bildirim.
- **05:** Gece 21:30: yayınlanmayan çalışmalar silinir (WorkspaceOverride gider, AuditLog kalır); yayınlanmış çalışmanın hesabı ve izi onaylı planla saklanır.
- **ÇIKTI**
  - Workspace durumu (kapalı / silindi), boşalan slot
  - Sahibine bildirim (Admin kapatmasında)
  - Denetim izi
- **06:** Kapatma ve silme denetim izine yazılır.

### 49 · Çalışma kapatma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F49 · E Senaryo ve çalışma · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Yayınlanmış çalışma silinmez; hesap ve değişiklik izi onaylı plana bağlıdır.
  - Admin kapatır ama çalışmayı değiştiremez ve yayınlayamaz.
  - Kapatma geri alınamaz; aynı gün 'devam et' (öneri) dışında.
  - Gece temizliği onaylı planları ve veri versiyonlarını etkilemez.
- **HATA VE ISTISNA**
  - Hesap sürerken kapatma: hesap iptal edilir, sonra kapanır (uyarı).
  - Kapatma sırasında yayın başladıysa: yayın öncelikli, kapatma beklemeye alınır.
  - Gece temizliğinde sabitlenmiş kayıt: tekrar denenir, ana sayfaya not.
- **ETKISI VE TETIKLENENLER**
  - Eş zamanlı sınır (47) slot boşalır.
  - Senaryolar ekranı 'çalışma aç' yeniden mümkün.
  - Sistem sağlığı açık çalışma listesi.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Workspace.Status güncellenir; silmede WorkspaceOverride ve PlanRun (yayınlanmamışsa) temizlenir.
- **ÖRNEK:** Selin 08:05'te çalışma açtı, 1 sa 50 dk işlem yapmadı; slot 3/3 dolu. Admin Sistem sağlığından kapatır, Selin'e bildirim gider, Cavide'nin sıradaki hesabı başlar. 21:30'da yayınlanmayan 2 çalışma silinir.
- **AÇIK KONU:** Aynı gün 'devam et' ile yeniden açma (öneri) ve boşta kalma eşiği (1 sa).

### 49 · Çalışma kapatma · Kapatma onayı
<sub>24. Ekranlar ve fonksiyonlar · F49 · E Senaryo ve çalışma · Mockup 1/2</sub>

![49 · Çalışma kapatma · Kapatma onayı](mockups/m24f-0547-49-calisma-kapatma-kapatma-onayi.png)

- **Kaydedilmemiş uyarı:** Kaybolacak değişiklik adıyla; kullanıcı bilerek kapatır.
- **Önce yayınla:** Üç seçenek: vazgeç, önce yayınla, kapat; kapat kırmızı.
- **Ne kalır ne gider:** İz kalır, çalışma gece silinir; bilgi kutusunda.
- **Devam et:** Aynı gün yeniden açma (öneri).

### 49 · Çalışma kapatma · Admin kapatması
<sub>24. Ekranlar ve fonksiyonlar · F49 · E Senaryo ve çalışma · Mockup 2/2</sub>

![49 · Çalışma kapatma · Admin kapatması](mockups/m24f-0548-49-calisma-kapatma-admin-kapatmasi.png)

- **Boşta kalan çalışma:** İşlem yapılmayan çalışma sarı; Admin kapatma butonu.
- **Sahibine bildirim:** Kapatılan kullanıcıya bildirim, değişiklikler iz olarak kalır.
- **Gece temizliği kuralı:** Ne silinir, ne kalır; sağdaki kartta.
- **Slot kurtarma:** Kapatınca sıradaki hesap başlar.

### F · Manuel planlama
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- **50 · Ürün bazlı · üretim miktarı girme:** Ürün × dönem tablosunda üretim miktarını elle belirlemek; değer sabitlenir, model planın kalanını etrafında çözer.
- **51 · Ürün bazlı · talebe eşitle:** Bir ürünün üretim satırını dönem dönem talebe ya da net talebe eşitlemek; bilinen bir başlangıç noktası kurmak.
- **52 · Kaynak bazlı · yük taşıma:** Kaynak bazlı görünümde bir yükü (üretim siparişi ya da tedarik planı) başka döneme taşımak; taşınan yük sabitlenir.
- **53 · Kaynak bazlı · alternatif kaynağa aktarma:** Bir yükü rotadaki alternatif kaynağa aktarmak; süre çarpanı ve birimle yük yeniden hesaplanır, iki kaynak birlikte görülür.
- **54 · Kaynak bazlı · fasona aktarma:** Bir yükü iç kaynaktan fason kaynağa aktarmak; temin süresine göre teslim hesaplanır, planlı fason siparişi oluşur.
- **55 · Geçici kaynak parametresi:** Verim, fazla mesai, çalışma günü ve duruşu yalnız bu çalışmada geçici değiştirmek; kapasite ve doluluk anında yeniden.
- **56 · Sipariş bazlı · öncelik değiştirme:** Sipariş satırının modeldeki önceliğini değiştirmek; sipariş kapasite ve malzeme paylaşımında öne ya da arkaya geçer.
- **57 · Sipariş bazlı · hedef tarih ve koruma:** Siparişe hedef dönem vermek ve korumak; koruma açıkken model siparişi en geç bu dönemde karşılamak zorundadır.
- **58 · Manuel pegging:** Belirli bir stok lotunu ya da arzı belirli bir siparişe elle bağlamak; model bu bağı sabit alır.
- **59 · Gantt · sürükle-bırak:** Gantt'ta çubuğu başka döneme ya da kaynak satırına taşımak; çubuk bucket sınırına oturur, saat düzeyi yoktur.
- **60 · Gantt · bölme ve birleştirme:** Bir üretim siparişi ya da tedarik planı çubuğunu miktarla parçalara bölmek ve parçaları yeniden tek çubukta birleştirmek.
- **61 · Sabitleme ve sabitlemeyi kaldırma:** Hücre, çubuk, sipariş hedefi ya da pegging bağını sabitleyip modelin dokunmamasını sağlamak; sabitleme kaldırınca model karar verir.
- **62 · Anlık etki önizlemesi:** Her manuel değişiklikte, model çalışmadan, kaynak yükü, stok projeksiyonu ve teslim tahmininin ekranda hemen güncellenmesi.
- **63 · Sabit dönem koruması:** Sabit dönemdeki plan değerlerinin hiçbir görünümde değişmemesi ve modelin dokunmaması; üretim ERP üretim siparişleriyle yürür.

### 50 · Ürün bazlı · üretim miktarı girme
<sub>24. Ekranlar ve fonksiyonlar · F50 · F Manuel planlama · Çalışma prensibi 1/3</sub>

- Ürün × dönem tablosunda üretim miktarını elle belirlemek; değer sabitlenir, model planın kalanını etrafında çözer.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (çalışmanın sahibi)
  - Nereden: Çalışma → Ürün bazlı planlama ekranı · üretim satırındaki hücre
- **01:** Hücreye tıklanır ya da F2 ile düzenleme açılır; mevcut değer seçili gelir. Enter kaydeder, Esc vazgeçer, ok tuşları hücreler arasında gezer.
- **02:** Girilen değer anında doğrulanır: boş ya da negatif kabul edilmez; sabit dönem hücresi açılmaz; minimum parti ve kat kuralına uymayan değer uyarı alır (parametreye göre engel).
- **GIRDI**
  - Ürün, dönem (bucket) ve yeni üretim miktarı
  - Rota (kaynak tüketimi) ve ürün ağacı: anlık etki ve bağımlı talep için
  - Parametreler: sabit dönem, parti kuralları (minimum parti, kat), doluluk eşikleri
- **03:** Hücre 'elle, sabitlenmiş' görünümüne geçer (indigo çerçeve, sabitleme); değişiklik taslak listesine düşer ve başlıkta 'n değişiklik kaydedilmedi' görünür.
- **04:** Anlık etki (62) çalışır: aynı satırda stok projeksiyonu ve kümülatif eksik, altta rotadaki kaynakların doluluğu o dönem için tahmini olarak güncellenir; eşik aşımı sarı/kırmızı ve metinle gösterilir.
- **ÇIKTI**
  - Çalışmaya bağlı elle plan kaydı (ManualPlanEntry, öneri): ürün, dönem, miktar, sabitleme, kim, zaman
  - Değişiklik izi satırı (ekran, değişiklik, tahmini ve gerçekleşen etki)
  - Yeniden hesap işi (Job) ve yeni plan hesabı (PlanRun) çıktıları
- **05:** 'Kaydet ve yeniden planla' ile değer çalışmaya yazılır (ManualPlanEntry, öneri), değişiklik izine girer ve yeniden hesap işi hesaplama kanalına alınır.
- **06:** Model sabitlenmiş değeri sabit alır; aynı ürünün diğer dönemlerini, bağımlı talebi ve etkilenen kaynakları yeniden çözer. Sonuç dört görünüme birden düşer; değişiklik izinde tahmini ve gerçekleşen etki yan yana yazılır.
- **07:** Sabitleme kaldırılırsa (61) değer bir sonraki yeniden hesapta tekrar modelin kararına bırakılır.

### 50 · Ürün bazlı · üretim miktarı girme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F50 · F Manuel planlama · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Sabit dönem hücresi değiştirilemez (63).
  - Manuel değer varsayılan olarak sabitlenmiştir; model ona dokunmaz (A-14 önerisi, açık).
  - Kapasite üstü değer engellenmez, uyarı verir; karar kullanıcınındır. Negatif ve boş değer engellenir.
  - Bir çalışmayı aynı anda yalnız sahibi düzenler; başka kullanıcı salt okunur açar.
  - Değişiklik kaydedilene kadar yalnız taslaktır; sayfa kapanırsa taslak tarayıcıda saklanır ve geri dönüşte sorulur (öneri).
- **HATA VE ISTISNA**
  - Geçersiz değer: hücre kırmızı, altında mesaj; Enter kabul etmez.
  - Yeniden hesap hata ya da süre aşımı: son geçerli plan kalır, değişiklik izinde 'uygulanamadı' işareti ve neden; kullanıcı değeri değiştirip tekrar dener.
  - Model sabitlenmiş değerlerle çözüm bulamazsa (kapasite kesinlikle yetmez): çözüm en yakın uygun plana yumuşatılır, 'karşılanamayan sabitleme' uyarısı üretilir.
  - Bağlantı koparsa taslak kaybolmaz; yeniden bağlanınca 'kaydedilmemiş değişiklik var' uyarısı.
- **ETKISI VE TETIKLENENLER**
  - Anlık etki önizlemesi (62) ve değişiklik izi (44).
  - Yeniden hesap (46) hesaplama kanalında; bitince WebSocket bildirimi (48).
  - Kaynak doluluk, sipariş bazlı ve Gantt görünümleri aynı değeri gösterir; uyarılar ve metrikler güncellenir.
- **ÖRNEK:** G-120 H45 üretimi 40 → 45: stok projeksiyonu H45'ten itibaren +5; CNC torna 1 H45 %92 → %95, Freze merkezi %101 → %104 (aşırı yük uyarısı). Kaydedince model H46 üretimini 50 → 45'e çeker, Freze H46 %108 → %103 olur, SO-1185 gecikmesi 5 → 3 gün.
- **AÇIK KONU:** A-14: elle girilen değer varsayılan olarak sabitlenmiş mi (model dokunmaz) yoksa öneri mi (model değiştirebilir)? Öneri: sabitlenmiş; kullanıcı isterse kilidi kaldırır.

### 50 · Ürün bazlı · üretim miktarı girme · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F50 · F Manuel planlama · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Stok projeksiyonu, kümülatif eksik:** Ürün bazlı ekran (anlık) Aynı ürün satırı, girilen dönem ve sonrası; kaydetmeden
- **Kaynak yükü ve doluluk %:** CapacityLoad.Load (anlık tahmin → model) Rotadaki kaynaklar, ilgili dönem; rota tüketimi × miktar
- **Bağımlı talep (alt seviye brüt ihtiyaç):** Ön hesap / MRP Yeniden hesapta, ürün ağacı üzerinden
- **Tedarik planı kayıtları:** PlannedSupply Yeniden hesapta; elle miktar modele sabit girer, komşu dönemler yeniden dağıtılır
- **Planlanan tarih ve gecikme:** DemandFulfillment Bu ürünü bekleyen siparişler
- **Arz–talep bağı:** Pegging Yeniden hesapta
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası; anlık uyarı sayacı ekranda

### 50 · Ürün bazlı · üretim miktarı girme · Hücre düzenleme
<sub>24. Ekranlar ve fonksiyonlar · F50 · F Manuel planlama · Mockup 1/3</sub>

![50 · Ürün bazlı · üretim miktarı girme · Hücre düzenleme](mockups/m24f-0553-50-urun-bazli-uretim-miktari-girme-hucre-duzenleme.png)

- **Odaklı hücre:** Tıklanan hücre indigo çerçeve ve imleçle düzenleme modunda; eski değer seçili gelir.
- **Klavye:** Enter kaydet, Esc vazgeç, ok tuşları hücre gezer; ipucu tablonun altında.
- **Sabit dönem kolonu:** H44 gri ve kilitli; tıklanınca açılmaz, açıklama ipucu çıkar (63).
- **Kaydetmeden:** Değer taslaktır; üstte 'kaydedilmedi' sayacı ve Geri al butonu.

### 50 · Ürün bazlı · üretim miktarı girme · Anlık etki
<sub>24. Ekranlar ve fonksiyonlar · F50 · F Manuel planlama · Mockup 2/3</sub>

![50 · Ürün bazlı · üretim miktarı girme · Anlık etki](mockups/m24f-0554-50-urun-bazli-uretim-miktari-girme-anlik-etki.png)

- **Sabitlenmiş değer:** Girilen 45 sabitleme ikonuyla; sarı zemin anlık güncellenen hücreleri gösterir.
- **Satır içi etki:** Stok projeksiyonu ve kümülatif eksik H45'ten itibaren yeniden hesaplandı.
- **Kaynak şeridi:** Rotadaki kaynaklarda eski → yeni doluluk ve fark; 'tahmini' etiketi.
- **Eşik uyarısı:** Freze merkezi %104: renk değişti ve metinle açıklandı; karar kullanıcıda.

### 50 · Ürün bazlı · üretim miktarı girme · Yeniden hesap sonucu
<sub>24. Ekranlar ve fonksiyonlar · F50 · F Manuel planlama · Mockup 3/3</sub>

![50 · Ürün bazlı · üretim miktarı girme · Yeniden hesap sonucu](mockups/m24f-0555-50-urun-bazli-uretim-miktari-girme-yeniden-hesap-sonucu.png)

- **Model sonucu:** Sabitlenmiş 45 aynen; model H46 ve H49'u yeniden dağıttı (sarı hücreler).
- **Tahmin ve gerçek:** Değişiklik izinde tahmini etki ile model sonucu yan yana.
- **Dört görünüm:** Sonuç kaynak doluluk, sipariş ve Gantt görünümlerine de yansır.
- **Bildirim:** Yeniden hesap bitince sağ altta süreyle birlikte bildirim.

### 51 · Ürün bazlı · talebe eşitle
<sub>24. Ekranlar ve fonksiyonlar · F51 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Bir ürünün üretim satırını dönem dönem talebe ya da net talebe eşitlemek; bilinen bir başlangıç noktası kurmak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Ürün bazlı planlama ekranı · satır sonundaki 'Talebe eşitle' ya da üst buton (seçili ürünler)
- **01:** Satırdan ya da üst butondan açılan pencerede kapsam (seçili ürün / tüm ürünler), eşitleme türü (talep / net talep) ve seçenekler belirlenir; kaç hücrenin değişeceği yazılır.
- **02:** Sistem sabit dönemi atlar, her açık dönem için üretim = talep (ya da talep − stok projeksiyonu, negatifse 0) yazar.
- **GIRDI**
  - Ürün(ler) ve açık dönemler
  - Talep satırı; net talep seçeneğinde stok projeksiyonu
  - Seçenekler: manuel değerleri ez, sonucu sabitle, parti kurallarına yuvarla
- **03:** 'Parti kurallarına yuvarla' açıksa minimum parti ve kat uygulanır (öneri); 'sonucu sabitle' açıksa hücreler elle sabitlenmiş olur, kapalıysa modelin başlangıç değeri olarak işaretlenir.
- **04:** Anlık etki (62): stok projeksiyonu düzleşir, kaynak şeridi yeniden hesaplanır; değişen hücreler sarı.
- **05:** İşlem tek bir değişiklik olarak taslağa ve değişiklik izine girer; 'Geri al' tümünü birden geri alır.
- **ÇIKTI**
  - Dönem başına elle plan kayıtları (ManualPlanEntry, öneri) · tek işlem kimliğiyle gruplanmış
  - Değişiklik izi satırı (kapsam, hücre sayısı, seçenekler)
  - Yeniden hesap işi
- **06:** 'Kaydet ve yeniden planla' ile değerler çalışmaya yazılır; model sabitlenmiş değerleri sabit, sabitlenmemişleri başlangıç olarak kullanır.

### 51 · Ürün bazlı · talebe eşitle · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F51 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Sabit dönem atlanır.
  - Mevcut manuel değerler yalnız 'ez' seçeneği açıksa değişir; aksi halde korunur ve sayısı yazılır.
  - Net talep eşitlemesi stok projeksiyonunu sıfıra çeker; güvenlik stoğu parametresi varsa onu hedefler (öneri). "Güvenlik stoğu için üretim/satın alma yapılsın mı" Aşama 10 motor parametresidir; bu satırla birlikte orada karara bağlanır (K-174).
  - Toplu kapsamda (tüm ürünler) işlem sayısı ve süre yazılır; 50 üründen fazlası için onay ikinci kez istenir.
- **HATA VE ISTISNA**
  - Talep satırı boş ürün: atlanır, bilgi mesajı.
  - Parti yuvarlama sonucu talebi aşan toplam: uyarı, kullanıcı görür.
  - Yeniden hesap hatası: 50 ile aynı; işlem grup olarak 'uygulanamadı' işaretlenir.
- **ETKISI VE TETIKLENENLER**
  - Anlık etki (62), değişiklik izi (44), yeniden hesap (46).
  - Kaynak doluluk ve sipariş görünümleri; uyarılar.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Üretim hücreleri (satır):** ManualPlanEntry (öneri) Açık dönemler; tek işlem grubu
- **Stok projeksiyonu, kümülatif eksik:** Ürün bazlı ekran (anlık) Tüm satır
- **Kaynak yükü ve doluluk:** CapacityLoad (anlık → model) Rotadaki kaynaklar, tüm açık dönemler
- **Bağımlı talep, tedarik planı kayıtları:** MRP, PlannedSupply Yeniden hesapta
- **Teslim ve gecikme, pegging:** DemandFulfillment, Pegging Yeniden hesapta
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası
- **ÖRNEK:** K-22: üretim [40, 40, 30, 50, 50, 40, 40] → talep [40, 40, 40, 50, 50, 40, 40]; yalnız H47 değişti (30 → 40), stok projeksiyonu −5 → 5, kümülatif eksik kapandı; Freze H47 %97 → %102.

### 51 · Ürün bazlı · talebe eşitle · Seçenekler
<sub>24. Ekranlar ve fonksiyonlar · F51 · F Manuel planlama · Mockup 1/2</sub>

![51 · Ürün bazlı · talebe eşitle · Seçenekler](mockups/m24f-0558-51-urun-bazli-talebe-esitle-secenekler.png)

- **Kapsam ve tür:** Seçili ürün ya da tüm ürünler; talep ya da net talep (öneri).
- **Manuel değer kararı:** Mevcut manuel değerlerin ezilip ezilmeyeceği ve sayısı açıkça sorulur.
- **Sabitleme seçeneği:** Sonuç sabitlenmiş ya da modelin başlangıç noktası olarak işaretlenir.
- **Etki sayısı:** Kaç hücrenin değişeceği ve tek işlemde geri alınabileceği yazılır.

### 51 · Ürün bazlı · talebe eşitle · Sonuç ve geri al
<sub>24. Ekranlar ve fonksiyonlar · F51 · F Manuel planlama · Mockup 2/2</sub>

![51 · Ürün bazlı · talebe eşitle · Sonuç ve geri al](mockups/m24f-0559-51-urun-bazli-talebe-esitle-sonuc-ve-geri-al.png)

- **Satır eşitlendi:** 7 hücre sabitlenmiş; yalnız değişen H47 sarı, kümülatif eksik kapandı.
- **Tek işlem:** Geri al butonu 7 hücreyi birden eski haline döndürür.
- **Kaynak etkisi:** Freze merkezi H47 %97 → %102; eşik aşımı renk ve metinle.
- **Kaydedilmedi sayacı:** 7 değişiklik taslakta; kaydedince yeniden hesap başlar.

### 52 · Kaynak bazlı · yük taşıma
<sub>24. Ekranlar ve fonksiyonlar · F52 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Kaynak bazlı görünümde bir yükü (üretim siparişi ya da tedarik planı) başka döneme taşımak; taşınan yük sabitlenir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Çalışma → Kaynak bazlı planlama ekranı · yük satırı 'Taşı' (Gantt'ta sürükle-bırak 59 aynı işi yapar)
- **01:** Yük satırında 'Taşı' seçilir; hedef dönem listesi her dönemin doluluğuyla açılır. Sabit dönem seçilemez; talep tarihinden geç dönemler 'gecikme' notuyla gösterilir.
- **02:** Hedef seçilince önizleme penceresi: kaynağın önce / sonra doluluğu (eski ve yeni dönem), etkilenen siparişlerin tahmini teslim tarihi, bağlı operasyon ve malzeme tarihlerinin kayması.
- **GIRDI**
  - Yük: üretim siparişi ya da tedarik planı, mevcut dönem, süre (kaynağın biriminde)
  - Hedef dönem
  - Kaynağın dönem kapasitesi ve doluluğu; yükü bekleyen siparişlerin talep tarihi; bağlı operasyonlar ve malzeme ihtiyaç tarihleri
- **03:** Doğrulama: operasyon sırası korunur (op 20 op 10'dan önceye gidemez), malzeme temin tarihinden önceye taşınırsa uyarı; aşırı yük uyarı olarak gösterilir, engellenmez.
- **04:** Onay ile yük yeni dönemde elle sabitlenmiş işaretlenir, taslağa ve değişiklik izine düşer; anlık etki şeridi güncellenir. 'Geri al' tek tıkla eski dönemi getirir.
- **05:** 'Kaydet ve yeniden planla': model yükü sabit alır; aynı üretim siparişinin diğer operasyonlarını, bileşen ihtiyaçlarını ve bu yükü bekleyen siparişleri yeniden çözer.
- **ÇIKTI**
  - Elle plan kaydı (ManualPlanEntry, öneri): yük, yeni dönem, sabitleme
  - Değişiklik izi satırı; üretim siparişi için SupplyRecommendation (ertele / öne çek)
  - Yeniden hesap işi ve güncel plan çıktıları
- **06:** Sonuçta değişiklik izine gerçekleşen etki yazılır; üretim siparişi ERP'de olduğundan taşınma ERP'ye geri yazılmaz, 'ertele / öne çek' önerisi olarak Öneriler ekranına düşer.

### 52 · Kaynak bazlı · yük taşıma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F52 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Hedef sabit dönem olamaz; sabitlenmiş yük önce açılmalıdır (61).
  - Çok dönemli yük bütün olarak taşınır; parçalamak için 'Böl' (60).
  - Bağlı operasyon sırası bozulamaz: engellenir, nedeni yazılır.
  - Taşınan yük üretim siparişiyse ERP'deki tarih değişmez; plan içinde sabitlenmiş kabul edilir ve öneri üretilir.
- **HATA VE ISTISNA**
  - Hedefte malzeme tarihi yetişmiyor: uyarı, kullanıcı taşıyabilir; model malzemeyi öne çekmeyi dener, olmazsa 'malzeme eksik' uyarısı.
  - Yeniden hesapta çözüm bulunamazsa sabitleme yumuşatılır, uyarı üretilir (50 ile aynı).
  - Aynı üretim siparişinde ikinci taşıma: önceki taslak güncellenir, iz tek satırda tutulur.
- **ETKISI VE TETIKLENENLER**
  - Anlık etki (62), değişiklik izi (44), yeniden hesap (46).
  - Gantt ve ürün bazlı görünümler aynı değişikliği gösterir.
  - Öneriler ekranına ertele / öne çek satırı (üretim siparişi için).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Kaynak yükü ve doluluk:** CapacityLoad.Load (anlık → model) Aynı kaynak, eski ve yeni dönem
- **Etkilenen siparişlerin tarihi:** DemandFulfillment.PlannedDate, DelayDays Anlık tahmin; yeniden hesapta kesinleşir
- **Bağlı operasyon tarihleri:** WorkOrderOperation / PlannedSupply Yeniden hesapta; sonraki operasyonlar kayar
- **Bileşen ihtiyaç tarihleri:** MRP / Pegging Yeniden hesapta; malzeme planı ve öneriler güncellenir
- **Mevcut arz önerileri:** SupplyRecommendation Üretim siparişi için ertele / öne çek satırı
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Aşırı yük, gecikme; yeniden hesap sonrası
- **ÖRNEK:** WO-5530 (Kapak K-22, 22 sa) H46 → H47: Freze H46 %108 → %96, H47 %97 → %109. SO-1190/1 gecikmesi 4 → 11 gün tahmini; sistem H48 alternatifini önerir.

### 52 · Kaynak bazlı · yük taşıma · Hedef dönem seçimi
<sub>24. Ekranlar ve fonksiyonlar · F52 · F Manuel planlama · Mockup 1/3</sub>

![52 · Kaynak bazlı · yük taşıma · Hedef dönem seçimi](mockups/m24f-0562-52-kaynak-bazli-yuk-tasima-hedef-donem-secimi.png)

- **Dönem listesi:** Her dönemin doluluğu yanında; sabit dönem pasif.
- **Gecikme notu:** Talep tarihinden geç dönemler notla işaretli; seçilebilir ama uyarılı.
- **Gantt bağlantısı:** Aynı iş sürükle-bırakla da yapılabilir; menüden geçiş.
- **Satır bağlamı:** Seçili yük vurgulu; Taşı, Aktar, Böl aynı yerde.

### 52 · Kaynak bazlı · yük taşıma · Önizleme ve onay
<sub>24. Ekranlar ve fonksiyonlar · F52 · F Manuel planlama · Mockup 2/3</sub>

![52 · Kaynak bazlı · yük taşıma · Önizleme ve onay](mockups/m24f-0563-52-kaynak-bazli-yuk-tasima-onizleme-ve-onay.png)

- **Önce / sonra:** Kaynağın dört dönemdeki doluluğu; H47 aşırı yüke geçiyor, metinle uyarı.
- **Etkilenen işler:** Sipariş, bağlı operasyon ve malzeme tarihleri tahmini olarak listelenir.
- **Alternatif:** Sistem H48'i dene seçeneği sunar; kullanıcı yine de taşıyabilir.
- **Kaydetmeden:** Pencere taslak oluşturur; yeniden hesap kaydedince başlar.

### 52 · Kaynak bazlı · yük taşıma · Taşındı · taslak
<sub>24. Ekranlar ve fonksiyonlar · F52 · F Manuel planlama · Mockup 3/3</sub>

![52 · Kaynak bazlı · yük taşıma · Taşındı · taslak](mockups/m24f-0564-52-kaynak-bazli-yuk-tasima-tasindi-taslak.png)

- **Sabitlenmiş yük:** WO-5530 H47'de sabitleme ikonuyla; model bu yükü taşımaz.
- **Etki şeridi:** Önce / sonra doluluğu ekranda kaldı; tahmini etiketi.
- **Değişiklik izi:** Kim, ne zaman, ne; tek tıkla geri al.
- **Kaydedilmedi:** Başlıkta sayaç; Kaydet ve yeniden planla ile model çözer.

### 53 · Kaynak bazlı · alternatif kaynağa aktarma
<sub>24. Ekranlar ve fonksiyonlar · F53 · F Manuel planlama · Çalışma prensibi 1/3</sub>

- Bir yükü rotadaki alternatif kaynağa aktarmak; süre çarpanı ve birimle yük yeniden hesaplanır, iki kaynak birlikte görülür.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Kaynak bazlı planlama ekranı · yük satırı 'Aktar' · Gantt'ta çubuğu başka kaynak satırına bırakma (59)
- **01:** 'Aktar' ile alternatif listesi açılır: yalnız rotada tanımlı alternatifler; her biri için birim, süre çarpanı, bu yükün yeni süresi ve hedef dönemdeki önce → sonra doluluğu.
- **02:** Miktar seçilir: tamamı ya da bir kısmı (kısmi aktarım bölme (60) ile iki parça oluşturur).
- **GIRDI**
  - Yük (üretim siparişi / tedarik planı, operasyon, süre)
  - Rotadaki alternatif kaynaklar: süre çarpanı, kapasite birimi, işçilik satırları
  - Alternatiflerin dönem doluluğu ve limitleri
- **03:** Önizleme: iki kaynağın önce / sonra doluluğu, işçi kaynaklarının yükü, kapasite birimi uyumu; aşırı yük uyarı olarak gösterilir.
- **04:** Onay ile yükün kaynak ataması elle sabitlenmiş olarak taslağa yazılır; anlık etki şeridi iki kaynağı birden günceller.
- **05:** 'Kaydet ve yeniden planla': model yükü yeni kaynakta sabit alır; süreyi çarpanla hesaplar, işçilik satırlarını ve bağlı operasyonları yeniden çözer.
- **ÇIKTI**
  - Elle plan kaydı (ManualPlanEntry, öneri): yük, yeni kaynak, süre, sabitleme
  - Değişiklik izi; üretim siparişi için SupplyRecommendation 'kaynak değiştir' (öneri)
  - Yeniden hesap işi ve güncel plan çıktıları
- **06:** Üretim siparişi ERP'de başka kaynağa atanmışsa aktarım ERP'ye yazılmaz; Öneriler ekranına 'kaynak değiştir' önerisi düşer (öneri).

### 53 · Kaynak bazlı · alternatif kaynağa aktarma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F53 · F Manuel planlama · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Yalnız rotada tanımlı alternatifler; rota dışı kaynak için ana veride rota düzeltilir (12).
  - Kapasite birimi farklıysa ve dönüşüm yoksa aktarım engellenir, nedeni yazılır.
  - Süre çarpanı rotadan gelir; kullanıcı çarpanı burada değiştiremez (geçici parametre değil).
  - Alternatif kaynak kritik değilse (kısıtsız) doluluk gösterilmez, dönem üst limiti kontrol edilir.
- **HATA VE ISTISNA**
  - Alternatifte işçi kaynaklarının kapasitesi aşılıyor: uyarı; model yeniden hesapta işçi kısıtını uygular.
  - Alternatif yok: buton pasif, ipucu 'rotada alternatif tanımlı değil'.
  - Yeniden hesapta çözümsüzlük: sabitleme yumuşatılır, uyarı (50 ile aynı).
- **ETKISI VE TETIKLENENLER**
  - Anlık etki iki kaynakta (62); değişiklik izi (44); yeniden hesap (46).
  - Gantt'ta çubuk satır değiştirir; kaynak doluluk raporu iki kaynakta güncellenir.
  - Öneriler ekranına 'kaynak değiştir' satırı (öneri).
- **ÖRNEK:** WO-5521 (G-120, 38 sa) Freze merkezi → CNC torna 2 (çarpan 1,15 → 44 sa): Freze H46 %108 → %87, CNC torna 2 H46 %85 → %97; işçi kaynakları %79 → %83. Aşırı yük kalmadı, risk bandı var.

### 53 · Kaynak bazlı · alternatif kaynağa aktarma · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F53 · F Manuel planlama · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Yük süresi (alternatif birim ve çarpan):** Hesap (anlık) Aktarımda; 38 sa × 1,15 = 44 sa
- **Kaynak yükü ve doluluk · iki kaynak:** CapacityLoad.Load (anlık → model) Kaynak ve hedef kaynak, ilgili dönem
- **İşçi yükü:** CapacityLoad (işçi kaynakları) Alternatifin işçilik satırındaki kaynaklar; anlık tahmin
- **Operasyon kaynak ataması:** WorkOrderOperation / PlannedSupply.ResourceId Yeniden hesapta sabit; bağlı operasyonlar yeniden
- **Teslim ve gecikme, pegging:** DemandFulfillment, Pegging Yeniden hesapta
- **Mevcut arz önerileri:** SupplyRecommendation Üretim siparişi için 'kaynak değiştir' (öneri)
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası

### 53 · Kaynak bazlı · alternatif kaynağa aktarma · Alternatif seçimi
<sub>24. Ekranlar ve fonksiyonlar · F53 · F Manuel planlama · Mockup 1/3</sub>

![53 · Kaynak bazlı · alternatif kaynağa aktarma · Alternatif seçimi](mockups/m24f-0568-53-kaynak-bazli-alternatif-kaynaga-aktarma-alternatif-secimi.png)

- **Rotadan gelen liste:** Yalnız rotadaki alternatifler; birim, süre çarpanı, yeni süre ve doluluk.
- **Önce → sonra:** Her alternatifin hedef dönemdeki doluluğu seçmeden görünür.
- **İşçi yükü:** Alternatifin işçilik satırındaki kaynakların yükü de listede.
- **Kısmi aktarım:** Bir kısmı seçilirse bölme (60) devreye girer.

### 53 · Kaynak bazlı · alternatif kaynağa aktarma · Önizleme
<sub>24. Ekranlar ve fonksiyonlar · F53 · F Manuel planlama · Mockup 2/3</sub>

![53 · Kaynak bazlı · alternatif kaynağa aktarma · Önizleme](mockups/m24f-0569-53-kaynak-bazli-alternatif-kaynaga-aktarma-onizleme.png)

- **İki kaynak birlikte:** Boşalan ve dolan kaynağın dört dönemi yan yana.
- **Kontrol listesi:** Birim uyumu, eşik, işçi yükü; Faz 1 dışı kısıtlar gri.
- **ERP notu:** Üretim siparişi ERP'de; aktarım planda sabitlenmiş, ERP için öneri üretilir.
- **Tahmini etiketi:** Önizleme model değildir; yeniden hesap kesinleştirir.

### 53 · Kaynak bazlı · alternatif kaynağa aktarma · Aktarıldı · taslak
<sub>24. Ekranlar ve fonksiyonlar · F53 · F Manuel planlama · Mockup 3/3</sub>

![53 · Kaynak bazlı · alternatif kaynağa aktarma · Aktarıldı · taslak](mockups/m24f-0570-53-kaynak-bazli-alternatif-kaynaga-aktarma-aktarildi-taslak.png)

- **Satırda yeni kaynak:** WO-5521 satırında CNC torna 2 ve yeni süre sabitlenmiş.
- **Etki şeridi:** İki kaynağın H46 doluluğu eski → yeni ve fark.
- **Bildirim:** Taslak oluştu; öneri satırının ekleneceği belirtilir.
- **Geri al:** Tek tıkla eski kaynağa döner; kaydedilmedi sayacı üstte.

### 54 · Kaynak bazlı · fasona aktarma
<sub>24. Ekranlar ve fonksiyonlar · F54 · F Manuel planlama · Çalışma prensibi 1/3</sub>

- Bir yükü iç kaynaktan fason kaynağa aktarmak; temin süresine göre teslim hesaplanır, planlı fason siparişi oluşur.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Kaynak bazlı planlama ekranı · yük satırı 'Aktar' → fason · Öneriler ekranındaki fason önerisinden
- **01:** 'Aktar → Fason' ile uygun fason kaynaklar listelenir: yalnız bu malzeme ve operasyon için tanımlı tedarikçiler; temin süresi, dönem limiti, kalan kapasite ve hesaplanan teslim dönemi.
- **02:** Miktar (tamamı / bir kısmı) ve gönderim dönemi seçilir; sistem teslimi hesaplar: gönderim + sabit gün + miktar × birim başına gün → bucket'a oturtulur.
- **GIRDI**
  - Yük ve miktar
  - Fason kaynaklar: tedarikçi, temin süresi (sabit + birim başına), dönem üst limiti, mevcut kullanım
  - Malzeme–tedarikçi ilişkisi (bu operasyon için tanımlı fasoncular)
- **03:** Kontroller: dönem üst limiti (ResourcePeriodLimit) aşılırsa uyarı ya da engel (parametre); fasona gidecek yarı mamul ve bileşenin hazır olma tarihi kontrol edilir.
- **04:** Önizleme: iç kaynağın boşalan yükü, fason limit kullanımı, etkilenen siparişlerin teslim tarihi.
- **05:** Onay ile planlı fason siparişi (PlannedSupply, tür = fason) elle sabitlenmiş oluşturulur; üretim siparişiyse Öneriler ekranına 'fasona çevir' önerisi düşer.
- **ÇIKTI**
  - Planlı fason siparişi (PlannedSupply: tür fason, tedarikçi, miktar, gönderim ve teslim tarihi, sabitleme)
  - Değişiklik izi; üretim siparişi için SupplyRecommendation 'fasona çevir'
  - Yeniden hesap işi ve güncel plan çıktıları
- **06:** 'Kaydet ve yeniden planla': model fason siparişini sabit alır; bileşen ihtiyaçlarını gönderim tarihine, ürün arzını teslim tarihine göre yeniden çözer.

### 54 · Kaynak bazlı · fasona aktarma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F54 · F Manuel planlama · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Yalnız tanımlı fasoncular; fason kaynak sonsuz kapasitelidir, dönem üst limiti ve temin süresiyle sınırlanır.
  - Fason teslim tarihi bucket'a oturur; saat düzeyi yok.
  - Maliyet karşılaştırması Faz 1'de yok; karar kullanıcınındır.
  - Fasona giden yarı mamul hazır değilse gönderim dönemi ileri alınır, uyarı verilir.
- **HATA VE ISTISNA**
  - Dönem limiti aşımı: uyarı; parametre 'limit aşılamaz' ise engel ve alternatif dönem önerisi.
  - Fasoncu tanımlı değil: seçenek pasif, ipucu 'malzeme–tedarikçi ilişkisi yok'.
  - Temin süresiyle teslim talep tarihini geçiyor: gecikme uyarısı, kullanıcı karar verir.
- **ETKISI VE TETIKLENENLER**
  - Anlık etki (62): iç kaynak boşalır, fason limit kullanımı artar.
  - Malzeme planı: bileşen ihtiyaç tarihi gönderim dönemine kayar.
  - Öneriler ekranı: planlı fason siparişi ve 'fasona çevir' satırı.
- **ÖRNEK:** WO-5521 100 adet → Mert Makine: temin 3 + 100 × 0,1 = 13 gün, gönderim H46 başı → teslim H48. Freze H46 %108 → %87; fason H46 limit kullanımı 56 → 156 sa (limit 200).

### 54 · Kaynak bazlı · fasona aktarma · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F54 · F Manuel planlama · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **İç kaynak yükü ve doluluk:** CapacityLoad.Load (anlık → model) Boşalan kaynak ve dönem
- **Fason dönem limiti kullanımı:** CapacityLoad (fason kaynağı) / ResourcePeriodLimit Gönderim dönemi
- **Fason teslim tarihi:** PlannedSupply.DueDate (hesap) Gönderim + sabit + miktar × birim gün
- **Bileşen ihtiyaç tarihleri:** MRP / Pegging Yeniden hesapta; gönderim dönemine kayar
- **Teslim ve gecikme:** DemandFulfillment Bu yükü bekleyen siparişler
- **Mevcut arz önerileri:** SupplyRecommendation Üretim siparişi için 'fasona çevir'
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric (fason miktarı) Yeniden hesap sonrası

### 54 · Kaynak bazlı · fasona aktarma · Fasoncu seçimi
<sub>24. Ekranlar ve fonksiyonlar · F54 · F Manuel planlama · Mockup 1/2</sub>

![54 · Kaynak bazlı · fasona aktarma · Fasoncu seçimi](mockups/m24f-0574-54-kaynak-bazli-fasona-aktarma-fasoncu-secimi.png)

- **Uygun fasoncular:** Yalnız bu operasyon için tanımlı tedarikçiler; temin, limit, kullanım, teslim.
- **Teslim hesabı:** Sabit + birim başına gün formülü ve sonucu bilgi kutusunda.
- **Limit çubuğu:** Dönem üst limitinin ne kadarının dolu olduğu görsel.
- **Miktar ve gönderim:** Tamamı ya da bir kısmı; gönderim dönemi bileşen hazırlığına bağlı.

### 54 · Kaynak bazlı · fasona aktarma · Aktarıldı · taslak
<sub>24. Ekranlar ve fonksiyonlar · F54 · F Manuel planlama · Mockup 2/2</sub>

![54 · Kaynak bazlı · fasona aktarma · Aktarıldı · taslak](mockups/m24f-0575-54-kaynak-bazli-fasona-aktarma-aktarildi-taslak.png)

- **Satırda fason:** WO-5521 fasona sabitlenmiş; teslim dönemi yazılı.
- **İki etki:** İç kaynak boşaldı, fason limit kullanımı arttı; ikisi de şeritte.
- **Etkilenenler:** Sipariş teslimi, planlı fason siparişi ve öneri satırı.
- **Geri al:** Taslak; kaydedilmedi sayacı ve geri al.

### 55 · Geçici kaynak parametresi
<sub>24. Ekranlar ve fonksiyonlar · F55 · F Manuel planlama · Çalışma prensibi 1/3</sub>

- Verim, fazla mesai, çalışma günü ve duruşu yalnız bu çalışmada geçici değiştirmek; kapasite ve doluluk anında yeniden.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Kaynak bazlı planlama ekranı · 'Kaynak parametreleri' kartı (yalnız veri sözlüğünde 'Senaryo' işaretli alanlar)
- **01:** Kartta alan seçilir; mevcut değer ve kaynağı (ERP / kural / elle) görünür. Yeni değer girilir; duruş için tarih aralığı, etkilenen adet ve tür.
- **02:** Dönem kapasitesi anında formülle yeniden hesaplanır: (çalışma günü × adet − duruş günü × etkilenen adet) × günlük kapasite × verim, artı fazla mesai; sonuç kartta ve şeritte 'önce / sonra' olarak gösterilir.
- **GIRDI**
  - Kaynak ve değiştirilecek alan: verim, fazla mesai (dönem), çalışma günü (dönem), duruş (tarih aralığı, etkilenen adet, tür), günlük kapasite
  - Kapasite formülü girdileri: takvim, adet, günlük kapasite
  - Limitler: fazla mesai üst limiti (OvertimeLimit), verim aralığı
- **03:** Doluluk % yeni kapasiteye göre güncellenir; fazla mesai limiti ve verim aralığı kontrol edilir, aşım uyarı ya da engel (parametre).
- **04:** 'Uygula (bu çalışmada)' ile değer WorkspaceOverride'a (tablo, kayıt, alan, değer) ve değişiklik izine yazılır; kartta 'çalışma' etiketi görünür.
- **05:** 'Kaydet ve yeniden planla': model yeni kapasiteyle çözer, yük dağılımı değişebilir; sonuç şeride ve metriklere düşer.
- **ÇIKTI**
  - WorkspaceOverride kayıtları (kaynak, alan, değer, kim, zaman)
  - Değişiklik izi; anında hesaplanan dönem kapasitesi (CapacityLoad Gross / Downtime / Net)
  - Yeniden hesap işi ve plan çıktıları; yayında override'lar plan versiyonuyla saklanır
- **06:** Kalıcı olması istenirse 'Ana veriye taşı' ile değer manuel değer (12) olarak ana veriye yazılır (öneri); aksi halde çalışma silinince override da gider, yayınlanan planla birlikte saklanır.

### 55 · Geçici kaynak parametresi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F55 · F Manuel planlama · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Yalnız veri sözlüğünde 'Senaryo' işaretli alanlar; diğerleri salt okunur, ipucu ile ana veriye yönlendirir.
  - Geçici değer ana veriyi ve diğer kullanıcıların çalışmalarını etkilemez; çalışma silinince kaybolur.
  - Fazla mesai üst limiti aşılamaz (engel); verim %30–%120 aralığı (parametre).
  - Duruş kapasiteden düşülür: tam gün ve etkilenen adet bazında; saat düzeyi Faz 1'de yok.
  - Yayınlanan planın override'ları plan versiyonuyla saklanır, böylece plan yeniden üretilebilir.
- **HATA VE ISTISNA**
  - Limit aşımı: alan kırmızı, mesaj; uygulanmaz.
  - Duruş aralığı sabit döneme denk geliyorsa uyarı: dondurulmuş plan değişmez, yalnız doluluk raporu etkilenir.
  - Yeniden hesapta çözümsüzlük (kapasite çok düştü): en yakın plan, 'karşılanamayan talep' uyarısı.
- **ETKISI VE TETIKLENENLER**
  - Dönem kapasitesi ve doluluk anında (62); değişiklik izi (44); yeniden hesap (46).
  - Kaynak doluluk raporu, Gantt ve sipariş görünümleri; fazla mesai metriği.
  - Yayın: override'lar onaylı plana bağlanır (76).
- **ÖRNEK:** Freze merkezi 2 adet, 22,5 sa/gün, verim %80: H46 kapasite 5 × 2 × 22,5 × 0,8 = 180 sa. 2 gün 1 adet bakım: (10 − 2) × 22,5 × 0,8 = 144 sa; yük 194 sa → %108'den %135'e. +32 sa fazla mesai ile 176 sa, %110.

### 55 · Geçici kaynak parametresi · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F55 · F Manuel planlama · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Brüt kapasite, duruş kaybı, net kapasite:** CapacityLoad.GrossCapacity / DowntimeLoss / NetCapacity Anında, formülle; etkilenen dönemler
- **Doluluk %:** Kaynak bazlı ve doluluk ekranı (anlık) Yük / yeni net kapasite
- **Fazla mesai kullanımı ve limit:** CapacityLoad.Overtime, OvertimeLimit Anında; limit kontrolü
- **Kaynak yükü (dağılım):** CapacityLoad.Load Yeniden hesapta; model yükü yeni kapasiteye göre dağıtır
- **Teslim ve gecikme:** DemandFulfillment Yeniden hesapta
- **Uyarılar ve metrikler:** PlanWarning (aşırı yük, limit), PlanMetric (fazla mesai sa) Anlık uyarı; metrik yeniden hesapta
- **Geçici değer kaydı:** WorkspaceOverride Uygulandığında; yayınla PlanVersion'a bağlanır

### 55 · Geçici kaynak parametresi · Duruş girişi
<sub>24. Ekranlar ve fonksiyonlar · F55 · F Manuel planlama · Mockup 1/3</sub>

![55 · Geçici kaynak parametresi · Duruş girişi](mockups/m24f-0579-55-gecici-kaynak-parametresi-durus-girisi.png)

- **Form:** Tarih aralığı, etkilenen adet, tür ve not; alanlar kartın içinde.
- **Formül görünür:** Kapasite hesabı sayılarla yazılır: 144 sa, %135.
- **Önce / sonra:** Kapasite ve doluluk satırları şeritte; H46 kiremit.
- **Yalnız bu çalışmada:** Buton etiketi kapsamı söyler; ana veri değişmez.

### 55 · Geçici kaynak parametresi · Üç geçici değişiklik
<sub>24. Ekranlar ve fonksiyonlar · F55 · F Manuel planlama · Mockup 2/3</sub>

![55 · Geçici kaynak parametresi · Üç geçici değişiklik](mockups/m24f-0580-55-gecici-kaynak-parametresi-uc-gecici-degisiklik.png)

- **Çalışma etiketi:** Geçici değerler 'çalışma' etiketiyle; ana veri değeri parantezde.
- **Birleşik etki:** Duruş, fazla mesai ve 6. gün birlikte: H46 %110, H47 %81.
- **Ana veriye taşı:** Kalıcı olması istenirse manuel değer olarak ana veriye (öneri).
- **Tümünü geri al:** Üç değişiklik tek tıkla geri alınır; iz kalır.

### 55 · Geçici kaynak parametresi · Yeniden hesap sonucu
<sub>24. Ekranlar ve fonksiyonlar · F55 · F Manuel planlama · Mockup 3/3</sub>

![55 · Geçici kaynak parametresi · Yeniden hesap sonucu](mockups/m24f-0581-55-gecici-kaynak-parametresi-yeniden-hesap-sonucu.png)

- **Model sonucu:** Yeni kapasiteyle yük yeniden dağıldı: H46 %99, H47 %86.
- **Metrik farkı:** Zamanında teslim, fazla mesai, aşırı yük önce / sonra.
- **Saklama:** Yayınlanırsa geçici parametreler planla birlikte saklanır.
- **Bildirim:** Süreyle birlikte; rapora geçiş bağlantısı.

### 56 · Sipariş bazlı · öncelik değiştirme
<sub>24. Ekranlar ve fonksiyonlar · F56 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Sipariş satırının modeldeki önceliğini değiştirmek; sipariş kapasite ve malzeme paylaşımında öne ya da arkaya geçer.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Sipariş bazlı planlama ekranı · öncelik hücresi ya da satır menüsü · çoklu seçimle toplu
- **01:** Öncelik hücresine tıklanır; liste anlamlarıyla açılır (1 kritik … 5 düşük), varsayılan değer ve kaynağı gösterilir.
- **02:** Yeni değer seçilir, neden notu girilir (zorunlu, öneri); değişiklik taslağa düşer. Anlık etki yoktur: ekranda 'yeniden hesap gerekir' notu.
- **GIRDI**
  - Sipariş satırı ve yeni öncelik (1–5)
  - Varsayılan öncelik: müşteri sınıfı / proje / sipariş tipinden türeyen (öncelik kuralı, 25)
  - Neden notu (zorunlu, öneri)
- **03:** 'Kaydet ve yeniden planla': öncelik çalışmaya (WorkspaceOverride · SalesOrderLine.Priority) ve değişiklik izine yazılır; yeniden hesap başlar.
- **04:** Model öncelik kuralını (PriorityRule) yeni değerle uygular; kapasite ve kısıtlı malzeme öncelik sırasına göre dağıtılır.
- **05:** Sonuç: bu siparişin ve yer değiştiren siparişlerin planlanan tarihi ve gecikmesi; 'önceliğin etkisi' çekmecesinde önce / sonra listelenir.
- **ÇIKTI**
  - WorkspaceOverride (sipariş, öncelik, neden, kim, zaman)
  - Değişiklik izi; etki listesi (önce / sonra, etkilenen siparişler)
  - Yeniden hesap işi ve güncel DemandFulfillment
- **06:** Öncelik sabitlenmiş görünür; geri alınırsa varsayılana döner ve yeniden hesap gerekir.

### 56 · Sipariş bazlı · öncelik değiştirme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F56 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Öncelik çalışmaya özeldir; ERP'deki sipariş değişmez. Yayınlanan planla birlikte saklanır.
  - Öncelik modelin kararını belirlemez, sıralamayı belirler; koruma (57) kesin kısıttır.
  - Toplu değişiklikte neden notu tek girilir, tüm satırlara yazılır.
  - Öncelik 1 sayısı sınırlanabilir (parametre, öneri): 'en fazla 10 kritik sipariş', aksi halde sıralama anlamını yitirir.
- **HATA VE ISTISNA**
  - Neden boşsa kaydedilmez (zorunluysa).
  - Yeniden hesap sonrası sipariş yine gecikiyorsa 'öncelik yetmedi' uyarısı ve neden (malzeme / kapasite); hedef tarih ve koruma (57) önerilir.
  - Çok sayıda siparişte öncelik 1: uyarı, sıralama etkisi azalır.
- **ETKISI VE TETIKLENENLER**
  - Değişiklik izi (44), yeniden hesap (46).
  - Sipariş bazlı, Gantt ve malzeme planı görünümleri; öneriler (öne çek) güncellenir.
  - Uyarılar: geriye kayan siparişler için gecikme uyarısı.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Öncelik sırası:** PriorityRule sıralaması (anlık) Siparişin listedeki sırası; model girdisi
- **Planlanan tarih ve gecikme:** DemandFulfillment Bu sipariş ve kapasite / malzeme paylaşan diğer siparişler
- **Arz–talep bağı:** Pegging Kısıtlı arz öncelikli siparişe bağlanır
- **Kaynak yükü dağılımı:** CapacityLoad.Load Yeniden hesapta; dönemler arası kayma
- **Tedarik planı tarihleri:** PlannedSupply Bileşen üretim / satın alma öne çekilebilir
- **Mevcut arz önerileri:** SupplyRecommendation Öne çek / ertele önerileri
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası
- **ÖRNEK:** SO-1185/2 (Orion Enerji, G-120) öncelik 3 → 1: model siparişi H48'den H47'ye alır; aynı ürünü bekleyen SO-1201/2 (öncelik 4) H50 → H51'e kayar. Rulman R-12 için öne çek önerisi üretilir.

### 56 · Sipariş bazlı · öncelik değiştirme · Öncelik seçimi
<sub>24. Ekranlar ve fonksiyonlar · F56 · F Manuel planlama · Mockup 1/2</sub>

![56 · Sipariş bazlı · öncelik değiştirme · Öncelik seçimi](mockups/m24f-0584-56-siparis-bazli-oncelik-degistirme-oncelik-secimi.png)

- **Anlamlı liste:** 1–5 sayıları açıklamalarıyla; varsayılan ve kaynağı belirtilir.
- **Neden notu:** Zorunlu açıklama alanı (öneri); denetim izinde görünür.
- **Anlık etki yok:** Önceliğin ancak yeniden hesapla uygulanacağı açıkça yazılır.
- **Kural görünür:** Öncelik kuralının sırası sağ kartta; parametreye bağlantı.

### 56 · Sipariş bazlı · öncelik değiştirme · Önceliğin etkisi
<sub>24. Ekranlar ve fonksiyonlar · F56 · F Manuel planlama · Mockup 2/2</sub>

![56 · Sipariş bazlı · öncelik değiştirme · Önceliğin etkisi](mockups/m24f-0585-56-siparis-bazli-oncelik-degistirme-onceligin-etkisi.png)

- **Önce / sonra:** Öne geçen ve geriye kayan siparişler aynı listede; renkli çip.
- **Sabitlenmiş öncelik:** Satırda öncelik 1 ve sabitleme; varsayılan ve kim yaptığı yanında.
- **Geriye kayan:** SO-1201/2 vurgulu; neden sütununda 'SO-1185 öne geçti'.
- **Öneri bağlantısı:** Malzeme öne çek önerisine tek tıkla geçiş.

### 57 · Sipariş bazlı · hedef tarih ve koruma
<sub>24. Ekranlar ve fonksiyonlar · F57 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Siparişe hedef dönem vermek ve korumak; koruma açıkken model siparişi en geç bu dönemde karşılamak zorundadır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Sipariş bazlı planlama ekranı · hedef hücresi / seçili satır kartı · termin sorgusundan (72) 'sipariş olarak ekle'
- **01:** Hedef dönem seçicide dönemler doluluk tonuyla listelenir; sabit dönem seçilemez. Talep tarihinden geç hedef için 'müşteriyle teyitli' onay kutusu işaretlenir (öneri).
- **02:** Koruma modu seçilir: açık = kesin kısıt (model geçemez), kapalı = tercih (ceza ile; mümkünse uyar).
- **GIRDI**
  - Sipariş satırı, hedef dönem (bucket), koruma modu (kesin / tercih)
  - Talep tarihi; talepten geç hedefte 'müşteriyle teyitli' onayı (öneri)
  - Fizibilite ön kontrolü için malzeme temin süreleri ve kritik kaynak doluluğu
- **03:** Fizibilite ön kontrolü (termin sorgusu mantığı, 72): malzeme temin süresi ve kritik kaynak kapasitesi hedefe yetişir mi; yetişmiyorsa neden listelenir.
- **04:** 'Hedefi uygula' ile hedef ve koruma taslağa ve değişiklik izine yazılır; satırda sabitleme ikonu.
- **05:** 'Kaydet ve yeniden planla': model korumayı kısıt olarak uygular; bileşen üretim ve satın almayı öne çeker, kapasiteyi düşük öncelikli siparişlerden alır.
- **06:** Sonuç çekmecesi: hedefin bedeli (kayan siparişler, fazla mesai, öne çek önerileri). Çözüm yoksa koruma otomatik 'tercih'e yumuşatılır ve 'karşılanamayan hedef' uyarısı üretilir.
- **ÇIKTI**
  - WorkspaceOverride (sipariş, hedef dönem, koruma modu, teyit, kim)
  - Değişiklik izi ve etki listesi
  - Yeniden hesap işi; DemandFulfillment, SupplyRecommendation (öne çek) güncel

### 57 · Sipariş bazlı · hedef tarih ve koruma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F57 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Hedef sabit döneme konamaz.
  - Koruma kesin kısıttır; çözümsüzlükte sistem yumuşatır ve uyarır, sessizce geçmez.
  - Talepten geç hedef müşteri teyidi ister (öneri); teyitsiz hedef 'gecikme' olarak raporlanır.
  - Çok sayıda korumalı sipariş model esnekliğini düşürür; 'n korumalı sipariş' uyarısı (parametre).
- **HATA VE ISTISNA**
  - Fizibilite ön kontrolü 'mümkün değil' derse hedef yine uygulanabilir; sonuç 'karşılanamayan hedef' uyarısıyla döner.
  - Malzeme temin süresi hedefe yetişmiyor: öne çek önerisi; tedarikçi teyidi gerekir, planda uyarı kalır.
  - Yeniden hesap çözümsüz: koruma 'tercih'e alınır, kullanıcı bilgilendirilir.
- **ETKISI VE TETIKLENENLER**
  - Değişiklik izi (44), yeniden hesap (46).
  - Öneriler: öne çek satırları; malzeme planı ihtiyaç tarihleri.
  - Diğer siparişlerde gecikme uyarıları; metrikler.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Fizibilite ön kontrolü:** Termin sorgusu mantığı (anlık) Hedef seçildiğinde; malzeme ve kritik kaynak
- **Planlanan tarih ve gecikme:** DemandFulfillment Bu sipariş (kısıt) ve kapasite / malzeme kaybeden siparişler
- **Bileşen üretim ve satın alma tarihleri:** PlannedSupply Hedefe göre geriye doğru öne çekilir
- **Mevcut arz önerileri:** SupplyRecommendation Öne çek önerileri (PO, WO)
- **Kaynak yükü, fazla mesai:** CapacityLoad.Load / Overtime Yeniden hesapta
- **Arz–talep bağı:** Pegging Korumalı sipariş önce bağlanır
- **Uyarılar ve metrikler:** PlanWarning (karşılanamayan hedef), PlanMetric Yeniden hesap sonrası
- **ÖRNEK:** SO-1182/1 talep H46, plan H48 (9 gün). Hedef H47 korumalı: model Rulman R-12 satın almasını H45'e çekmeyi önerir, Freze H46'ya +16 sa fazla mesai yazar; SO-1194/3 H48 → H49'a kayar.

### 57 · Sipariş bazlı · hedef tarih ve koruma · Hedef ve koruma
<sub>24. Ekranlar ve fonksiyonlar · F57 · F Manuel planlama · Mockup 1/2</sub>

![57 · Sipariş bazlı · hedef tarih ve koruma · Hedef ve koruma](mockups/m24f-0588-57-siparis-bazli-hedef-tarih-ve-koruma-hedef-ve-koruma.png)

- **Dönem seçici:** Dönemler doluluk tonuyla; sabit dönem gri; seçili H47 çerçeveli.
- **Koruma modu:** Kesin kısıt ya da tercih; farkı tek cümleyle yazılı.
- **Fizibilite:** Malzeme ve kaynak kontrolleri hedeften önce; neden ve çözüm.
- **Teyit:** Talepten geç hedefte müşteri teyidi onay kutusu (öneri).

### 57 · Sipariş bazlı · hedef tarih ve koruma · Hedefin etkisi
<sub>24. Ekranlar ve fonksiyonlar · F57 · F Manuel planlama · Mockup 2/2</sub>

![57 · Sipariş bazlı · hedef tarih ve koruma · Hedefin etkisi](mockups/m24f-0589-57-siparis-bazli-hedef-tarih-ve-koruma-hedefin-etkisi.png)

- **Bedel görünür:** Korumanın kimden ne aldığı: kayan sipariş, fazla mesai, öne çek.
- **Sabitlenmiş hedef:** Satırda H47 ve sabitleme; neden sütununda 'hedef · teyitli'.
- **Yumuşatma seçeneği:** Bedel kabul edilmezse koruma tercih moduna alınabilir.
- **Öneri bağlantısı:** Öne çek önerilerine geçiş.

### 58 · Manuel pegging
<sub>24. Ekranlar ve fonksiyonlar · F58 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- **Not (K-198):** özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- Belirli bir stok lotunu ya da arzı belirli bir siparişe elle bağlamak; model bu bağı sabit alır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Sipariş bazlı planlama ekranı · seçili satır 'Arz bağla' · Pegging ekranından (70) arz düğümünde 'bu siparişe bağla'
- **01:** 'Arz bağla' ile ihtiyaç satırı için uygun arzlar listelenir; her arz için sahip, tarih, toplam ve kullanılabilir miktar (başka siparişe bağlı kısım düşülmüş).
- **02:** Arz seçilir, miktar girilir (kullanılabilir ile sınırlı); kısmi bağ mümkün; not eklenir.
- **GIRDI**
  - Sipariş satırı ve bağlanacak ürün / bileşen ihtiyacı
  - Uygun arz listesi: stok lotları (sahip: proje / ortak), açık üretim siparişi, satın alma, tedarik planı; tarih ve kullanılabilir miktar
  - Proje stoğu paylaşım kuralı (parametre); miktar
- **03:** Doğrulama: başka projeye ayrılmış stok bağlanamaz (paylaşım kuralı izin vermiyorsa); arz tarihi ihtiyaç tarihinden geçse gecikme uyarısı; miktar aşımı engel.
- **04:** 'Bağla' ile pegging kaydı 'manuel' işaretli olarak taslağa ve değişiklik izine yazılır; satır kartında bağ ve sabitleme görünür.
- **05:** 'Kaydet ve yeniden planla': model manuel bağı sabit alır, kalan ihtiyacı ve arzı kaybeden diğer siparişleri yeniden çözer.
- **ÇIKTI**
  - Pegging kaydı (IsManual, öneri): arz, talep, miktar, kim, zaman, not
  - Değişiklik izi; sipariş kartında bağ bilgisi
  - Yeniden hesap işi; güncel Pegging ve DemandFulfillment
- **06:** Bağ kaldırılabilir; kaldırınca bir sonraki yeniden hesapta model bağı yeniden kurar.

### 58 · Manuel pegging · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F58 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Manuel bağ sabittir; model onu değiştirmez, yalnız kalanı planlar.
  - Proje stoğu paylaşım kuralı (parametre): yalnız kendi projesi / grup içi / ortak.
  - Bağlanan miktar kullanılabilir miktarı aşamaz; aynı arz birden fazla siparişe kısmi bağlanabilir.
  - Bağ çalışmaya aittir; yayınlanan planla saklanır, gece senaryolarına taşınıp taşınmayacağı parametre (öneri, açık).
- **HATA VE ISTISNA**
  - Arz ERP'de kaybolursa (stok tüketildi, üretim siparişi iptal): bağ 'geçersiz' işaretlenir, uyarı, model serbest çözer.
  - Proje stoğu kısıtı: seçenek pasif, neden ipucu.
  - Arz tarihi talebi karşılamıyor: uyarı, bağ yine kurulabilir; gecikme raporlanır.
- **ETKISI VE TETIKLENENLER**
  - Değişiklik izi (44), yeniden hesap (46).
  - Pegging ekranı: manuel bağ etiketli; arzı kaybeden siparişlerde yeni bağlar.
  - Malzeme planı ve öneriler: kalan ihtiyaç için tedarik planı çıkabilir.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Arz–talep bağı:** Pegging Manuel bağ sabit; diğer bağlar yeniden kurulur
- **Kullanılabilir stok / proje netleştirme:** Ön hesap Bağlanan miktar kullanılabilirden düşülür
- **Planlanan tarih ve gecikme:** DemandFulfillment Bu sipariş ve arzı kaybeden siparişler
- **Tedarik planı kayıtları:** PlannedSupply Kalan ihtiyaç için yeni ihtiyaç çıkabilir
- **Mevcut arz önerileri:** SupplyRecommendation Yeniden hesapta
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası
- **ÖRNEK:** SO-1182/1 için G-120 ihtiyacı 100: lot L-2291 (PRJ-2041, 40 adet) elle bağlanır; model kalan 60'ı WO-5521'den verir. Daha önce bu lotu alan SO-1185/2 artık L-2302 (24) + WO-5521 (36) ile karşılanır.

### 58 · Manuel pegging · Arz seçimi
<sub>24. Ekranlar ve fonksiyonlar · F58 · F Manuel planlama · Mockup 1/2</sub>

![58 · Manuel pegging · Arz seçimi](mockups/m24f-0592-58-manuel-pegging-arz-secimi.png)

- **Uygun arzlar:** Stok lotları, üretim siparişi, satın alma, tedarik planı; sahip ve kullanılabilir miktar.
- **Kısıtlı satır:** Başka projeye ayrılmış lot pasif; nedeni yanında.
- **Miktar girişi:** Kullanılabilirle sınırlı; kısmi bağ; not alanı.
- **Bağ kalıcılığı:** Bağın sabit olduğu bilgi kutusunda açıklanır.

### 58 · Manuel pegging · Bağ ve etkisi
<sub>24. Ekranlar ve fonksiyonlar · F58 · F Manuel planlama · Mockup 2/2</sub>

![58 · Manuel pegging · Bağ ve etkisi](mockups/m24f-0593-58-manuel-pegging-bag-ve-etkisi.png)

- **Manuel etiketi:** Pegging ağacında elle bağ 'manuel' ve sabitle; model bağları gri.
- **Kalan model:** Bağlanmayan 60 adedi model başka arzdan verdi.
- **Diğer siparişler:** Arzı kaybeden SO-1185/2 nereden karşılandı, önce / sonra.
- **Bağı kaldır:** Tek tıkla; sonraki yeniden hesapta model yeniden kurar.

### 59 · Gantt · sürükle-bırak
<sub>24. Ekranlar ve fonksiyonlar · F59 · F Manuel planlama · Çalışma prensibi 1/3</sub>

- **Gantt altyapısı (K-208):** fonksiyon 59, 8.1'de kurulan Gantt altyapısına 8.7 Ürün bazlı (ekran 11; dönemler arası) ve 8.8 Kaynak bazlı (ekran 12; dönemler arası; kaynak satırları arası değil, alternatif gruba aktarma sağ tıkla) planlama adımlarında, o ekranların Gantt görünümünde bağlanır (8.10 kalktı, K-213 madde 13). Altyapıda (8.1c) sürükle-bırak yalnız olay üretir ve bilgi şeridinde yazar, yalnız dönem değişir (satır değişimi yoktur; alternatif gruba aktarma sağ tıkla, 8.8); eksende izin "Evet" ve fonksiyon 59 yetkisi gerekir, "açık çalışma" şartı yoktur (K-207); sabitlenmiş kayıt taşınmaz; çok dönemli kutu uzunluğunu koruyarak kayar.
- Gantt'ta çubuğu başka döneme ya da kaynak satırına taşımak; çubuk bucket sınırına oturur, saat düzeyi yoktur.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Çalışma → Gantt ekranı (satır: kaynak ya da sipariş) · fare ile sürükleme ya da klavye (Alt + ok)
- **01:** Çubuk tutulur (fare ya da klavye seçimi); sürükleme hayaleti görünür, geçerli hedefler aydınlanır, geçersizler (sabit dönem, sabitlenmiş çubuk üstü, rota dışı kaynak) gri ve engelli imleçle gösterilir.
- **02:** Sürüklerken hedef hücrede ipucu balonu: hedef dönemlerin önce → sonra doluluğu ve etkilenen siparişin tahmini gecikmesi (anlık etki, 62).
- **GIRDI**
  - Çubuk: üretim siparişi / tedarik planı, kaynak, dönem aralığı, süre
  - Hedef dönem ve (satır değişiyorsa) hedef kaynak
  - Kısıtlar: sabit dönem, sabitlemeler, operasyon sırası, rota alternatifleri
- **03:** Bırakınca çubuk hedef bucket'ın başına oturur; dönem sayısı korunur. Başka kaynak satırına bırakıldıysa alternatif kaynak kontrolleri (53) çalışır ve süre çarpanla yeniden hesaplanır.
- **04:** Doğrulama: aynı üretim siparişinin operasyon sırası bozulamaz; malzeme hazır tarihinden önceye taşınırsa uyarı; aşırı yük uyarı, engel değil.
- **ÇIKTI**
  - Elle plan kaydı (ManualPlanEntry, öneri): yük, yeni dönem / kaynak, sabitleme
  - Değişiklik izi ve anlık etki; üretim siparişi için ertele / öne çek / kaynak değiştir önerisi
  - Yeniden hesap işi ve güncel plan çıktıları
- **05:** Çubuk elle sabitlenmiş görünümüne geçer; taslağa ve değişiklik izine düşer; sağ kartta önce / sonra etkisi ve 'Geri al'.
- **06:** 'Kaydet ve yeniden planla': model çubuğu sabit alır, bağlı operasyonları, malzemeyi ve bekleyen siparişleri yeniden çözer. Klavye: Alt + ← → dönem, Shift + ↑ ↓ satır; Ctrl + Z geri al.

### 59 · Gantt · sürükle-bırak · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F59 · F Manuel planlama · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Çubuk bucket sınırına oturur; saat düzeyi yok.
  - Sabit döneme bırakılamaz; sabitlenmiş çubuk sürüklenemez (önce sabitleme kaldır, 61).
  - Çok dönemli çubuk bütün taşınır; parçalamak için böl (60).
  - Satır değiştirme yalnız rota alternatifine; Shift ile açılır, yanlışlıkla satır kaymasını önler.
  - Sürükle-bırak fare dışı erişim için klavye eşdeğerine sahiptir.
- **HATA VE ISTISNA**
  - Geçersiz hedefe bırakma: çubuk eski yerine döner, kırmızı ipucu nedenini yazar.
  - Operasyon sırası ihlali: engel ve neden ('op 20, op 10'dan önce olamaz').
  - Anlık etki 1 sn içinde gelmezse balon 'hesaplanıyor' gösterir; bırakma yine mümkündür.
  - Yeniden hesapta çözümsüzlük: sabitleme yumuşatılır, uyarı (50 ile aynı).
- **ETKISI VE TETIKLENENLER**
  - Anlık etki (62), değişiklik izi (44), yeniden hesap (46).
  - Kaynak bazlı ve ürün bazlı görünümler aynı taşınmayı gösterir.
  - Öneriler ekranına üretim siparişi için öneri satırı.
- **ÖRNEK:** WO-5530 (Freze, H45–H46) H47–H48'e sürüklenir: balon 'Freze %97 → %109, %92 → %103'. Bırakınca çubuk H47 başına oturur, sabitlenir; SO-1190/1 gecikmesi 4 → 11 gün tahmini. Geri al tek tık.

### 59 · Gantt · sürükle-bırak · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F59 · F Manuel planlama · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Kaynak yükü ve doluluk:** CapacityLoad.Load (anlık → model) Eski ve yeni dönem; satır değiştiyse iki kaynak
- **Etkilenen siparişlerin tarihi:** DemandFulfillment Anlık tahmin balonda; yeniden hesapta kesinleşir
- **Bağlı operasyon tarihleri:** WorkOrderOperation / PlannedSupply Yeniden hesapta; sonraki operasyonlar kayar
- **Bileşen ihtiyaç tarihleri:** MRP / Pegging Yeniden hesapta
- **Süre (satır değiştiyse):** Hesap (anlık) Alternatif kaynak çarpanı ve birimi
- **Mevcut arz önerileri:** SupplyRecommendation Üretim siparişi için ertele / öne çek / kaynak değiştir
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası

### 59 · Gantt · sürükle-bırak · Sürükleme anı
<sub>24. Ekranlar ve fonksiyonlar · F59 · F Manuel planlama · Mockup 1/3</sub>

![59 · Gantt · sürükle-bırak · Sürükleme anı](mockups/m24f-0597-59-gantt-surukle-birak-surukleme-ani.png)

- **Hayalet ve balon:** Hedefte kesikli hayalet; balonda önce → sonra doluluk ve 'tahmini'.
- **Geçerli / geçersiz:** Sağ kartta geçerli hedefler ve geçersiz alanlar yazılı.
- **Klavye eşdeğeri:** Esc, Alt + ok, Shift; fare dışı erişim.
- **Bucket oturma:** Çubuk ancak bucket başına bırakılabilir; saat yok.

### 59 · Gantt · sürükle-bırak · Bırakıldı · taslak
<sub>24. Ekranlar ve fonksiyonlar · F59 · F Manuel planlama · Mockup 2/3</sub>

![59 · Gantt · sürükle-bırak · Bırakıldı · taslak](mockups/m24f-0598-59-gantt-surukle-birak-birakildi-taslak.png)

- **Sabitlenmiş çubuk:** Yeni yerinde koyu çerçeve ve sabitleme; model taşımaz.
- **Etki tablosu:** Dört dönemde eski → yeni doluluk ve fark; sarı / kiremit.
- **Gecikme tahmini:** Etkilenen siparişin yeni gecikmesi notta.
- **Geri al, böl, sabitleme:** Sonraki adımlar aynı kartta.

### 59 · Gantt · sürükle-bırak · Satır değiştirme
<sub>24. Ekranlar ve fonksiyonlar · F59 · F Manuel planlama · Mockup 3/3</sub>

![59 · Gantt · sürükle-bırak · Satır değiştirme](mockups/m24f-0599-59-gantt-surukle-birak-satir-degistirme.png)

- **Shift ile satır:** Başka kaynak satırına bırakma yalnız Shift basılıyken; yanlış kaymayı önler.
- **Alternatif kontrolü:** Rota alternatifi mi, süre çarpanı ne; balonda yazar.
- **Aynı kurallar:** Satır değiştirme 53 ile aynı kontrolleri yapar.
- **Süre yeniden:** Yeni kaynakta süre çarpanla hesaplanır (44 sa).

### 60 · Gantt · bölme ve birleştirme
<sub>24. Ekranlar ve fonksiyonlar · F60 · F Manuel planlama · Çalışma prensibi 1/3</sub>

- **Gantt altyapısı (K-208):** fonksiyon 60, 8.1'de kurulan Gantt altyapısına 8.7 Ürün bazlı (ekran 11) ve 8.8 Kaynak bazlı (ekran 12) planlama adımlarında, o ekranların Gantt görünümünde bağlanır (8.10 kalktı, K-213 madde 13). Altyapıda sürükle-bırak yalnız olay üretir ve yalnız dönem değişir (satır değişimi yoktur); "açık çalışma" şartı yoktur, fonksiyon yetkisi yeter (K-207).
- Bir üretim siparişi ya da tedarik planı çubuğunu miktarla parçalara bölmek ve parçaları yeniden tek çubukta birleştirmek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Gantt ekranı · çubuk seçili 'Böl' / 'Birleştir' · Kaynak bazlı ekranda 'Böl' · kısmi aktarım (53, 54) içinden
- **01:** 'Böl' penceresinde miktar kaydırıcıyla ya da sayıyla ayrılır; her parçanın süresi orantıyla hesaplanır (set-up Faz 1'de yok, ek süre gelmez).
- **02:** Parti kuralları kontrol edilir: minimum parti altına inen parça uyarı alır (parametre: engel).
- **GIRDI**
  - Çubuk (üretim siparişi / tedarik planı), miktar, süre, dönem aralığı
  - Parça miktarı (kaydırıcı ya da sayı); parti kuralları (minimum parti, kat)
  - 2. parçanın yeri: sonraki dönem ya da sürükleyerek
- **03:** 2. parça varsayılan olarak sonraki döneme, aynı kaynağa konur; kullanıcı sonra sürükleyebilir (59) ya da alternatif / fasona aktarabilir (53, 54).
- **04:** Parçalar aynı üretim siparişine bağlı kalır ('1/2', '2/2'); yeni parça elle sabitlenmiş, taslağa ve değişiklik izine düşer; anlık etki şeridi güncellenir.
- **05:** 'Birleştir': aynı işin parçaları seçilir, en erken başlangıca tek çubuk; süre toplanır.
- **ÇIKTI**
  - Parça kayıtları (ManualPlanEntry, öneri): iş referansı, parça no, miktar, dönem, kaynak, sabitleme
  - Değişiklik izi; üretim siparişi için SupplyRecommendation 'böl' (öneri)
  - Yeniden hesap işi; parça bazlı DemandFulfillment ve Pegging
- **06:** 'Kaydet ve yeniden planla': model parçaları ayrı yükler olarak sabit alır; teslim parça bazında (kısmi sevkiyat parametresi) hesaplanır. Üretim siparişi ERP'de tekse bölme 'bölme önerisi' olarak Öneriler ekranına düşer (öneri).

### 60 · Gantt · bölme ve birleştirme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F60 · F Manuel planlama · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Parça miktarları toplamı değişmez; miktar sıfır olamaz.
  - Minimum parti ve kat kuralı: uyarı ya da engel (parametre).
  - Set-up ve kalıp kısıtı Faz 1 dışında; bölme ek süre ya da maliyet getirmez.
  - Birleştirme yalnız aynı üretim siparişinin parçaları için; farklı işler birleşmez.
  - Kısmi teslim parametresi kapalıysa teslim son parçanın tarihidir.
- **HATA VE ISTISNA**
  - Minimum parti ihlali: alan kırmızı, neden; parametre engelse buton pasif.
  - Parçalardan biri sabit döneme denk gelirse engel.
  - Yeniden hesap: parçalar sabit; çözümsüzlükte sabitleme yumuşatılır (50 ile aynı).
- **ETKISI VE TETIKLENENLER**
  - Anlık etki (62), değişiklik izi (44), yeniden hesap (46).
  - Kaynak bazlı ve sipariş bazlı görünümlerde parça satırları; pegging parça bazında.
  - Öneriler ekranı: üretim siparişi için bölme önerisi (öneri).
- **ÖRNEK:** WO-5521 100 adet (38 sa, H46–H47) → 60 (23 sa, H46–H47) + 40 (15 sa, H48): CNC torna 1 H47 %112 → %100, H48 %98 → %108. SO-1182/1 teslimi 60 adet H47, 40 adet H48 (kısmi sevkiyat açık).

### 60 · Gantt · bölme ve birleştirme · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F60 · F Manuel planlama · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Parça süreleri:** Hesap (anlık) Miktar oranıyla; set-up yok
- **Kaynak yükü ve doluluk:** CapacityLoad.Load (anlık → model) Parçaların dönemleri
- **Teslim (parça bazında):** DemandFulfillment Kısmi sevkiyat parametresine göre; yeniden hesapta
- **Arz–talep bağı:** Pegging Parça bazında yeniden kurulur
- **Bileşen ihtiyaç tarihleri:** MRP Parça başlangıçlarına göre
- **Mevcut arz önerileri:** SupplyRecommendation Üretim siparişi için 'böl' (öneri)
- **Uyarılar ve metrikler:** PlanWarning, PlanMetric Yeniden hesap sonrası

### 60 · Gantt · bölme ve birleştirme · Bölme penceresi
<sub>24. Ekranlar ve fonksiyonlar · F60 · F Manuel planlama · Mockup 1/2</sub>

![60 · Gantt · bölme ve birleştirme · Bölme penceresi](mockups/m24f-0603-60-gantt-bolme-ve-birlestirme-bolme-penceresi.png)

- **Kaydırıcı:** Miktar kaydırıcıyla ya da sayıyla; parçaların süresi anında.
- **Parti kuralı:** Minimum parti ve kat bilgisi kaydırıcının altında.
- **2. parça yeri:** Sonraki dönem varsayılan; sürükleyerek seçme seçeneği.
- **Faz 1 notu:** Set-up modellenmediği, parçaların aynı işe bağlı kaldığı yazılı.

### 60 · Gantt · bölme ve birleştirme · Bölündü · taslak
<sub>24. Ekranlar ve fonksiyonlar · F60 · F Manuel planlama · Mockup 2/2</sub>

![60 · Gantt · bölme ve birleştirme · Bölündü · taslak](mockups/m24f-0604-60-gantt-bolme-ve-birlestirme-bolundu-taslak.png)

- **İki çubuk:** 1/2 ve 2/2 etiketli; yeni parça sabitlenmiş ve koyu çerçeveli.
- **Etki:** CNC torna 1 üç dönemde eski → yeni doluluk.
- **Kısmi teslim:** Siparişin iki tarihte teslimi; parametre notu.
- **Birleştir / geri al:** Parçalar tek çubuğa dönebilir; taslak geri alınır.

### 61 · Sabitleme ve sabitlemeyi kaldırma
<sub>24. Ekranlar ve fonksiyonlar · F61 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Hücre, çubuk, sipariş hedefi ya da pegging bağını sabitleyip modelin dokunmamasını sağlamak; sabitleme kaldırınca model karar verir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Tüm planlama görünümleri: sabitleme ikonu, sağ tık menüsü, L kısayolu; çalışma özetindeki 'Sabitlenmiş değerler' listesi
- **01:** Öğe seçilir; sabitleme ikonu, sağ tık 'Sabitle' ya da L ile sabitlenir. Çoklu seçimle toplu sabitleme ('bu kaynaktaki tüm çubuklar').
- **02:** Kapsam seçilir (öneri): miktar, dönem, kaynak; varsayılan miktar + dönem. Elle değişiklikler zaten sabitlenmiş gelir (A-14 önerisi).
- **GIRDI**
  - Öğe: üretim hücresi, Gantt çubuğu, yük satırı, sipariş (öncelik / hedef), pegging bağı
  - Sabitleme kapsamı (öneri): miktar, dönem, kaynak ayrı ayrı
  - Sabitleme eşiği parametresi (uyarı sınırı)
- **03:** Sabitlenmiş öğe koyu çerçeve ve sabitleme ikonuyla gösterilir; çalışma özetinde 'Sabitlenmiş değerler' sayacı artar.
- **04:** Sabitleme kaldırılınca öğe modele döner; 'bir sonraki yeniden hesapta değişebilir' uyarısı; sabit dönem kilidi kaldırılamaz.
- **05:** 'Kaydet ve yeniden planla': sabitlemeler elle plan kayıtlarında (ManualPlanEntry, öneri) ve override'larda IsLocked olarak tutulur; model sabitlenmiş öğeleri sabit alır.
- **ÇIKTI**
  - Sabitleme kayıtları (öğe, kapsam, kim, zaman) · ManualPlanEntry / WorkspaceOverride (öneri)
  - Sabitlenmiş değerler listesi (çalışma özeti); değişiklik izi
  - Yeniden hesapta sabit kısıtlar
- **06:** Yayınlanan planla sabitlemeler saklanır; gece senaryolarına taşınıp taşınmayacağı parametre (öneri, açık konu).

### 61 · Sabitleme ve sabitlemeyi kaldırma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F61 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Sabit dönem sistem kilididir, kaldırılamaz.
  - Sabitlenmiş öğe sürüklenemez, düzenlenemez; önce açılır.
  - Sabitlemeler çalışmaya aittir; yayınla birlikte saklanır.
  - Sabitleme sayısı eşiği aşınca uyarı; çözümsüzlükte sabitlemeler en yeni'den eskiye yumuşatılır ve hangi kilidin gevşediği yazılır.
- **HATA VE ISTISNA**
  - Çözümsüzlük: model sabitlemeleri sırayla gevşetir, 'karşılanamayan sabitleme' uyarısı ve liste.
  - Öğe ERP'de kaybolduysa (üretim siparişi kapandı) sabitleme 'geçersiz', listede işaretli.
  - Yetkisiz kullanıcı (End user) sabitleme ikonlarını görür ama değiştiremez.
- **ETKISI VE TETIKLENENLER**
  - Yeniden hesap (46): sabitlenmiş öğeler kısıt.
  - Çalışma özeti sabitleme sayacı; değişiklik izi.
  - Yayın: sabitlemeler plan versiyonuyla saklanır (76).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Sabitlenmiş öğe:** ManualPlanEntry / WorkspaceOverride.IsLocked (öneri) Model karar değişkeni → sabit; yeniden hesapta değişmez
- **Diğer plan çıktıları:** PlannedSupply, CapacityLoad, DemandFulfillment, Pegging Yeniden hesapta sabitlemelerin etrafında yeniden çözülür
- **Sabitleme kaldırılınca:** Aynı tablolar Öğe serbest; bir sonraki yeniden hesapta değişebilir
- **Sabitleme sayacı:** Çalışma özeti (anlık) Her sabitleme / açma
- **Uyarılar:** PlanWarning (karşılanamayan sabitleme, sabitleme eşiği) Anlık eşik; yeniden hesap sonrası çözümsüzlük
- **ÖRNEK:** Modelin H46–H47'ye koyduğu WO-5521 'böyle kalsın' diye sabitlenir (miktar + dönem). Sonraki yeniden hesapta CNC torna 1 aşırı yüklenirse model WO-5521'i değil diğer yükleri taşır; çözüm yoksa en yeni sabitleme gevşetilir ve uyarı yazılır.
- **AÇIK KONU:** Onaylı plandaki sabitlemeler ve manuel bağlar bir sonraki gece senaryolarına taşınsın mı? Öneri: parametre, varsayılan taşınır; ertesi gün hâlâ geçerli olanlar işaretlenir.

### 61 · Sabitleme ve sabitlemeyi kaldırma · Sağ tık menüsü
<sub>24. Ekranlar ve fonksiyonlar · F61 · F Manuel planlama · Mockup 1/2</sub>

![61 · Sabitleme ve sabitlemeyi kaldırma · Sağ tık menüsü](mockups/m24f-0607-61-kilitleme-ve-kilit-kaldirma-sag-tik-menusu.png)

- **Sabitle:** Menüde sabitleme, kapsam, böl, fasona aktar; klavye kısayolu L.
- **Kapsam alt menüsü:** Miktar, dönem, kaynak ayrı ayrı sabitlenebilir (öneri).
- **Model kararını sabitle:** Elle değişmeyen çubuk da 'böyle kalsın' diye sabitlenir.
- **Toplu sabitleme:** Kaynak satırındaki tüm çubuklar tek seçenekle.

### 61 · Sabitleme ve sabitlemeyi kaldırma · Sabitlenmiş değerler listesi
<sub>24. Ekranlar ve fonksiyonlar · F61 · F Manuel planlama · Mockup 2/2</sub>

![61 · Sabitleme ve sabitlemeyi kaldırma · Sabitlenmiş değerler listesi](mockups/m24f-0608-61-kilitleme-ve-kilit-kaldirma-kilitli-degerler-listesi.png)

- **Tek liste:** Dört görünümdeki tüm sabitlemeler: öğe, kapsam, kaynak, kim.
- **Sistem kilidi:** Sabit dönem kilidi listede ama açılamaz.
- **Eşik uyarısı:** 7 / 40; esneklik ve yumuşatma kuralı notta.
- **Toplu aç:** Seçilenleri aç; Excel'e aktar.

### 62 · Anlık etki önizlemesi
<sub>24. Ekranlar ve fonksiyonlar · F62 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Her manuel değişiklikte, model çalışmadan, kaynak yükü, stok projeksiyonu ve teslim tahmininin ekranda hemen güncellenmesi.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (otomatik, her taslak değişiklikte) · gören: çalışmanın sahibi
  - Nereden: Ürün bazlı, kaynak bazlı, sipariş bazlı ve Gantt görünümlerinde etki şeridi, balon ve 'Taslak değişiklikler' çekmecesi
- **01:** Değişiklik taslağa düşer (henüz kaydedilmedi); 'hızlı etki' servisi tetiklenir, hedef < 1 sn.
- **02:** Doğrudan etki hesaplanır: rota tüketimi × miktar → kaynak × dönem yük ve doluluk; stok projeksiyonu = önceki + üretim − talep; bu yükü bekleyen siparişlerin teslim dönemi basit kuralla.
- **03:** Fark gösterimi: değişen hücreler sarı; eski → yeni ve fark (pt / gün); eşik aşımı renk + metin ('aşırı yük'). Her yerde 'tahmini' etiketi.
- **GIRDI**
  - Taslak değişiklikler (değer, konum, tür)
  - Rota tüketimi, kapasite formülü girdileri, ürün ağacı (tek seviye)
  - Doluluk eşikleri, kısmi teslim parametresi
- **04:** Birden fazla taslak değişiklik birikir; çekmecede her birinin tahmini etkisi ve toplam etki (aşırı yüklü kaynak-hafta, gecikme); her satır ayrı geri alınır.
- **05:** 'Kaydet ve yeniden planla' ile gerçek sonuç gelir; değişiklik izinde tahmini etki ile gerçekleşen etki yan yana yazılır (öneri).
- **ÇIKTI**
  - Ekranda fark şeridi / balon / çekmece (kalıcı kayıt yok)
  - Taslak değişiklik listesi ve birikmiş tahmini etki
  - Değişiklik izinde 'tahmini etki' alanı (kaydedildiğinde)
- **06:** Servis 1 sn içinde yanıt vermezse 'hesaplanıyor' gösterilir; önizleme hiçbir zaman kaydedilmez.

### 62 · Anlık etki önizlemesi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F62 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Önizleme modelin yerine geçmez: bağımlı talep (alt seviyeler), yeniden dağılım ve öncelik etkisi hesaplanmaz; yalnız doğrudan etki.
  - 'Tahmini' etiketi her zaman görünür; renkler modelin sonucuyla aynı skalada.
  - Önizleme sunucuda hesaplanır ama kaydedilmez; sayfa yenilenince taslakla birlikte yeniden hesaplanır.
  - Öncelik (56) gibi dolaylı değişikliklerde önizleme yoktur; 'yeniden hesap gerekir' yazılır.
- **HATA VE ISTISNA**
  - Servis yanıt vermezse: 'hesaplanıyor', 3 sn sonra 'önizleme alınamadı'; kaydetme engellenmez.
  - Tahmin ile model sonucu belirgin farklıysa (ör. 10 pt üstü) değişiklik izinde işaretlenir; kullanıcı önizlemeye ne kadar güveneceğini öğrenir (öneri).
  - Çok sayıda taslak (> 50): toplam etki hesabı yavaşlar; 'kaydetmeniz önerilir' uyarısı.
- **ETKISI VE TETIKLENENLER**
  - Tüm manuel planlama fonksiyonlarına görsel geri bildirim.
  - Değişiklik izi: tahmini etki alanı.
  - Kaydedene kadar başka hiçbir şey değişmez.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Kaynak yükü ve doluluk (doğrudan):** Ekran tahmini (CapacityLoad benzeri) Etkilenen kaynak × dönem; her taslak değişiklikte
- **Stok projeksiyonu, kümülatif eksik:** Ekran tahmini Değişen ürün satırı
- **Teslim tahmini (gecikme günü):** Ekran tahmini (DemandFulfillment benzeri) Bu yükü bekleyen siparişler; basit kural
- **Aşırı yük ve gecikme sayacı:** Ekran Toplam tahmini etki
- **Gerçek plan çıktıları:** Model (yeniden hesap) Kaydedildiğinde; önizleme ile fark izde
- **ÖRNEK:** Üç taslak değişiklik birikti: G-120 H45 +5, K-22 H47 +10, WO-5530 taşındı. Çekmece toplam etkiyi gösterir: aşırı yüklü kaynak-hafta 1 → 4, toplam gecikme 41 → 48 gün (tahmini). Kullanıcı taşımayı geri alır, kalan ikisini kaydeder.

### 62 · Anlık etki önizlemesi · Fark şeridi
<sub>24. Ekranlar ve fonksiyonlar · F62 · F Manuel planlama · Mockup 1/2</sub>

![62 · Anlık etki önizlemesi · Fark şeridi](mockups/m24f-0611-62-anlik-etki-onizlemesi-fark-seridi.png)

- **Eski → yeni:** Değişen doluluk hücrelerinde eski ve yeni değer, fark ve 'tahmini'.
- **Satır içi:** Stok projeksiyonu ve kümülatif eksik sarı; iki ürün aynı anda.
- **Teslim ve uyarı:** Aşırı yük sayısı ve etkilenen siparişlerin teslimi küçük tabloda.
- **Sınır:** Doğrudan etki olduğu, modelin kesinleştireceği her yerde yazılı.

### 62 · Anlık etki önizlemesi · Taslak değişiklikler
<sub>24. Ekranlar ve fonksiyonlar · F62 · F Manuel planlama · Mockup 2/2</sub>

![62 · Anlık etki önizlemesi · Taslak değişiklikler](mockups/m24f-0612-62-anlik-etki-onizlemesi-taslak-degisiklikler.png)

- **Birikmiş liste:** Üç görünümden gelen taslaklar tek listede; her birinin tahmini etkisi.
- **Toplam etki:** Aşırı yük, geciken sipariş ve toplam gecikme önce / sonra.
- **Ayrı geri al:** Her taslak kendi satırından geri alınır; tümünü geri al da var.
- **Kaydet:** Üçü birlikte modele gider; süre tahmini yazılı.

### 63 · Sabit dönem koruması
<sub>24. Ekranlar ve fonksiyonlar · F63 · F Manuel planlama · Çalışma prensibi 1/2</sub>

- Sabit dönemdeki plan değerlerinin hiçbir görünümde değişmemesi ve modelin dokunmaması; üretim ERP üretim siparişleriyle yürür.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her görünümde otomatik) · dönem uzunluğu: Admin ve üstü (parametre seti) · çalışmada geçici değişiklik: Admin ve üstü (öneri)
  - Nereden: Zaman yapısı parametresi (23) · tüm planlama görünümlerinde gri / kilitli hücre ve çubuklar · ipucu ve parametreye bağlantı
- **01:** Zaman yapısından sabit dönem alınır; bucket'lar işaretlenir (ör. H44).
- **02:** Tüm görünümlerde sabit dönemdeki hücre ve çubuklar gri ve kilitli; tıklama ya da bırakma denemesinde ipucu: dönem, değerin kaynağı (ERP üretim siparişi) ve parametre bağlantısı.
- **03:** Model sabit dönemdeki üretim siparişlerini tarih ve miktarıyla sabit alır; bu döneme tedarik planı üretmez; karşılanamayan talep uyarı olur ('sabit dönemde karşılanamayan talep').
- **GIRDI**
  - Sabit dönem uzunluğu (TimeBucketDefinition / parametre seti)
  - ERP'deki açık üretim siparişleri (tarih, miktar, kaynak) ve gerçekleşmeler
  - Çalışmada geçici değişiklik isteği (öneri)
- **04:** Sürükle-bırak hedefi olarak reddedilir (kırmızı hayalet); talebe eşitle ve toplu işlemler dönemi atlar; yük taşıma hedef listesinde pasif.
- **05:** Kapasite ve doluluk sabit dönem için ERP üretim siparişlerinden hesaplanır ve raporlanır; geçici duruş girilirse yalnız doluluk raporu değişir, plan değişmez.
- **06:** Dönem uzunluğu parametre setinden değiştirilir (Admin); çalışmada geçici olarak 0 ya da 2 hafta yapmak WorkspaceOverride ile mümkündür, yalnız Admin ve üstü, tüm plan yeniden hesaplanır (öneri).
- **ÇIKTI**
  - Görünümlerde sabitlenmiş / gri dönem; ipucu metinleri
  - Model kısıtı: sabit dönem sabit; PlanWarning 'sabit dönemde karşılanamayan talep'
  - Geçici değişiklikte WorkspaceOverride ve denetim izi kaydı (öneri)

### 63 · Sabit dönem koruması · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F63 · F Manuel planlama · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Sabit dönem Key user tarafından hiçbir görünümde değiştirilemez; sistem kilididir.
  - Model bu döneme tedarik planı üretmez, üretim siparişi taşımaz.
  - Dönem uzunluğu parametre setine aittir; senaryolar farklı setlerle farklı sabit dönemle çalışabilir.
  - Çalışmada geçici kaldırma Admin ve üstü; denetim izine 'sabit dönem kaldırıldı' yazılır (öneri).
  - Sabit dönemdeki üretim siparişinin miktar kalanı gerçekleşmelerden (ProductionConfirmation), operasyon kalanı WorkOrderOperation'dan okunur.
- **HATA VE ISTISNA**
  - Sabit dönemde talep karşılanamıyor: uyarı, model sonraki döneme kaydırır; kullanıcı ERP'de üretim siparişi açmalıdır (ERP'ye yazma Faz 1'de yok).
  - Geçici kaldırma sonrası yayın: yayın kontrolünde 'sabit dönem kaldırılmış' uyarısı, onay ister.
  - ERP üretim siparişi sabit dönemde yoksa (yeni ürün): model uyarı üretir, tedarik planı yine üretmez.
- **ETKISI VE TETIKLENENLER**
  - Tüm manuel planlama fonksiyonları: dönem reddi.
  - Model: kısıt; uyarılar.
  - Yayın kontrolleri (76): geçici kaldırma uyarısı.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Sabit dönem planı:** PlannedSupply / WorkOrder (`IsFixed`) Değişmez; ERP üretim siparişlerinden
- **Sabit dönem yükü ve doluluk:** CapacityLoad ERP üretim siparişlerinden hesaplanır; geçici duruş yalnız raporu etkiler
- **Karşılanamayan talep:** PlanWarning, DemandFulfillment Sabit dönemde arz yetmezse; sonraki döneme kayar
- **Dönem uzunluğu değişirse:** Tüm plan (PlanRun) Parametre ya da geçici değişiklikte tamamı yeniden hesaplanır
- **Görünüm durumu:** Ekran (anlık) Hangi bucket'ların sabitlenmiş olduğu
- **ÖRNEK:** H44 dondurulmuş: WO-5530'u H44'e sürüklemek kırmızı hayaletle reddedilir. SO-1190/1'in 40 adet K-22 talebi H44'te karşılanamıyor → uyarı, plan H45'e kaydırır; sahada üretim siparişi açılması gerekir.
- **AÇIK KONU:** Çalışmada sabit dönemi geçici kaldırma (0 hafta) olsun mu? Öneri: Admin ve üstü, yayın öncesi uyarıyla.

### 63 · Sabit dönem koruması · Bırakma engeli
<sub>24. Ekranlar ve fonksiyonlar · F63 · F Manuel planlama · Mockup 1/3</sub>

![63 · Sabit dönem koruması · Bırakma engeli](mockups/m24f-0615-63-dondurulmus-donem-korumasi-birakma-engeli.png)

- **Kırmızı hayalet:** Sabit dönemdeki bucket üstünde hayalet kırmızı; ipucu nedeni ve parametre yolunu yazar.
- **Sabit değerler:** Sağ kartta sabit dönemdeki üretim siparişleri ve karşılanamayan talep.
- **Parametre bağlantısı:** Dönem uzunluğu zaman yapısı parametresinden; tek tıkla geçiş.
- **Model kuralı:** Tedarik planı üretilmediği bilgi kutusunda.

### 63 · Sabit dönem koruması · Hücre ipucu
<sub>24. Ekranlar ve fonksiyonlar · F63 · F Manuel planlama · Mockup 2/3</sub>

![63 · Sabit dönem koruması · Hücre ipucu](mockups/m24f-0616-63-dondurulmus-donem-korumasi-hucre-ipucu.png)

- **Tıklama engeli:** Gri hücreye tıklayınca düzenleme açılmaz; ipucu çıkar.
- **Değerin kaynağı:** Değerin hangi ERP üretim siparişlerinden geldiği yazılı.
- **Kim değiştirir:** Parametre Admin yetkisinde; Key user yönlendirilir.
- **Tutarlı görünüm:** Gri + sabitleme tüm görünümlerde aynı anlam.

### 63 · Sabit dönem koruması · Geçici kaldırma (öneri)
<sub>24. Ekranlar ve fonksiyonlar · F63 · F Manuel planlama · Mockup 3/3</sub>

![63 · Sabit dönem koruması · Geçici kaldırma (öneri)](mockups/m24f-0617-63-dondurulmus-donem-korumasi-gecici-kaldirma-oneri.png)

- **Seçenekler:** Parametre değeri, 0 hafta (kaldır), 2 hafta; yalnız bu çalışmada.
- **Risk uyarısı:** Sahayla uyumsuzluk riski kırmızı kutuda; denetim izine yazılır.
- **Etkisi:** Hücreler açılır, model üretebilir, tüm plan yeniden hesaplanır.
- **Yetki:** Key user için buton pasif; Admin ve üstü uygular.

### G · Malzeme ve öneriler
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **64 · Malzeme planı:** Çalışmadaki plan hesabının malzeme sonuçlarını dönem bazında göstermek: brüt ihtiyaç, açık arz, tedarik planı, stok projeksiyonu ve eksik; projeye ayrılmış stok ile ortak stoğu ayrı izlemek.
- **65 · Eksik filtresi:** Malzeme planında yalnız eksiği olan malzemeleri öne çıkarmak; temin süresi içinde kalan, yeni siparişle kapanamayacak eksikleri ayrıca işaretleyerek planlamacının önce nereye bakacağını söylemek.
- **66 · Planlı sipariş kararı:** Plan hesabının ürettiği üretim, satın alma ve fason önerilerini tek tek değerlendirip onaylamak, reddetmek ya da bekletmek; gerekirse yuvarlanmış miktarı ve tarihi elle düzeltmek. Yayına yalnız karar verilmiş öneriler girer.
- **67 · Toplu karar:** Filtreyle daraltılmış öneri satırlarını tek işlemde onaylamak, bekletmek ya da reddetmek; onaydan önce istisnaları (elle değiştirilmiş, yetişmeyecek) göstererek yanlış toplu onayı önlemek.
- **68 · Mevcut arz önerisi kararı:** Açık satın alma siparişleri ve üretim siparişleri için üretilen öne çek, ertele, azalt ve iptal önerilerini değerlendirmek; yeni sipariş açmadan önce mevcut arzı düzelterek stok ve gecikmeyi azaltmak.
- **69 · Önerileri dışa aktarma:** Onaylanan planlı siparişleri ve mevcut arz önerilerini ERP'de işlenebilir Excel dosyalarına çıkarmak; Faz 1'de ERP'ye geri yazma olmadığından aktarımın izini elle işaretle tutmak.

### 64 · Malzeme planı
<sub>24. Ekranlar ve fonksiyonlar · F64 · G Malzeme ve öneriler · Çalışma prensibi 1/2</sub>

- **Not (K-198):** özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- **8.3 (K-214):** ekran plan ekranıdır (seçili senaryonun en son biten planı; çalışma katmanı yok, K-207). Değerler malzeme × dönem dönem tablosundan (stok denklemi, Toplam tedarik, Toplam ihtiyaç, Kalan ihtiyaç, gecikme); hücreden pegging penceresi yerine alttaki detayda Pegging sekmesi ve kayıttan açılan Pegging zinciri (tam pencere). Yapılmayanlar: "yeniden hesap gerekli" şeridi, Öneriler ekranına geçiş (8.12), End user için rapordaki ayrı görünüm (Aşama 9). Proje kırılımı (malzeme × alokasyon anahtarı × dönem) bekleyen konu.
- Çalışmadaki plan hesabının malzeme sonuçlarını dönem bazında göstermek: brüt ihtiyaç, açık arz, tedarik planı, stok projeksiyonu ve eksik; projeye ayrılmış stok ile ortak stoğu ayrı izlemek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (çalışma içinde) · End user onaylı planın aynı görünümünü raporda salt okunur görür
  - Nereden: Menü · Çalışma › 'Malzeme planı' · Pegging ve uyarı ekranlarından malzeme bağlantısı · Raporlar (onaylı plan)
- **01:** Malzeme listesi yüklenir; eksiği olanlar üstte, eksik miktarı yanında. Filtreler: sadece eksikler (65), tedarik tipi, proje, tedarikçi.
- **02:** Seçilen malzeme için dönem satırları gösterilir: brüt ihtiyaç, açık arz (kesin), tedarik planı (öneri), stok projeksiyonu, eksik. Değerler plan hesabından okunur; ekranda hesap yapılmaz.
- **GIRDI**
  - Plan hesabı çıktıları (PlanRun): brüt ihtiyaç (bağımsız + bağımlı talep), DemandFulfillment, PlannedSupply, Pegging
  - Açık arz: PurchaseOrderLine, WorkOrder; stok (Stock, proje ya da ortak sahipli)
  - Malzeme parametreleri: temin süresi, güvenlik stoğu, minimum parti; zaman yapısı (bucket)
- **03:** Stok projeksiyonu = dönem başı stok + arz − ihtiyaç; güvenlik stoğunun altına inen dönem renkli, eksi değer kırmızı.
- **04:** Temin süresi içinde kalan eksik ayrıca işaretlenir: yeni sipariş yetişmez, çözüm öne çekmedir. Planlamacıya alternatif tedarikçi bilgisi de gösterilir, değişikliği o yapar; motor tek tedarikçiyle çalışır.
- **05:** Proje kırılımı: projeye ayrılmış stok, ortak stoktan karşılanan miktar ve proje eksiği ayrı satırlarda; ortak stok öncelik kuralına göre dağıtılır.
- **ÇIKTI**
  - Malzeme × dönem görünümü ve proje kırılımı
  - Hücre bazında pegging penceresi; Pegging (70) ve Öneriler (16) ekranlarına geçiş
  - Excel çıktısı
- **06:** Hücreye tıklanınca pegging penceresi açılır: ihtiyacı oluşturan talepler ya da arzın kaynağı (sipariş numarası, üretim siparişi).
- **07:** Görünüm Excel'e aktarılır (malzeme × dönem, seçili filtreyle).

### 64 · Malzeme planı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F64 · G Malzeme ve öneriler · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Ekran yalnız son plan hesabını gösterir; çalışmada değişiklik yapıldıysa 'yeniden hesap gerekli' şeridi çıkar, değerler eski hesaptan kalır.
  - Sabit dönemde tedarik planı üretilmez; o dönemin eksiği ancak mevcut arzın öne çekilmesiyle kapanır.
  - Miktarlar malzemenin kendi biriminde; satın alma tedarik planını hesaplanan ve yuvarlanmış miktarla ayrı gösterilir.
  - Proje stoğu yalnız kendi projesine, ortak stok önce yüksek öncelikli projeye gider (parametre seti, öncelik kuralı).
  - End user bu ekranı çalışma içinde görmez; onaylı plan için aynı görünüm Raporlar altındadır.
- **HATA VE ISTISNA**
  - Plan hesabı yoksa (yeni açılmış çalışma, hesap sürüyor): boş durum ve 'hesap bekleniyor' mesajı; önceki hesap varsa o gösterilir ve 'eski' etiketi konur.
  - Malzeme planda yoksa (talep ve arz sıfır): listede görünmez; arama ile bulunup 'planda hareket yok' bilgisiyle açılır.
  - Birim dönüşümü eksik malzeme: değer yanında uyarı işareti, Veri kalitesi bağlantısı.
- **ETKISI VE TETIKLENENLER**
  - Eksik hücreden Öneriler (16) ve Pegging (70) ekranlarına geçiş.
  - Excel dışa aktarımı dışa aktarım izine yazılır.
  - Hiçbir değeri değiştirmez; planı etkilemez.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; ekran plan hesabı çıktısını okur. Çalışmada değişiklik sonrası 'yeniden hesapla' (46) çalışınca brüt ihtiyaç, arz, stok projeksiyonu ve eksik satırları yeni PlanRun'dan yeniden yüklenir.
- **ÖRNEK:** Rulman R-12: eldeki 1.400, güvenlik 300. H45 ihtiyaç 1.200, açık PO-7781 H48'de → H45 projeksiyonu −600; temin süresi 14 gün olduğundan H45 eksiği 'temin süresi içinde' işaretlenir, öneri PO-7781'i öne çekmektir.

### 64 · Malzeme planı · Hücreden pegging
<sub>24. Ekranlar ve fonksiyonlar · F64 · G Malzeme ve öneriler · Mockup 1/2</sub>

![64 · Malzeme planı · Hücreden pegging](mockups/m24f-0621-64-malzeme-plani-hucreden-pegging.png)

- **Beş satır:** Brüt ihtiyaç, açık arz, tedarik planı, stok projeksiyonu, eksik; her dönem için.
- **Hücre detayı:** Tıklanan ihtiyaç hücresi talepleri açar: üretim siparişi, planlı, sipariş bağımlı.
- **Temin süresi işareti:** Yetişmeyecek eksik ayrı satırda kırmızı; çözüm öne çekmedir.
- **Proje kırılımı:** Ayrılmış stok ve ortak stok alt kartta ayrı izlenir.

### 64 · Malzeme planı · Proje görünümü
<sub>24. Ekranlar ve fonksiyonlar · F64 · G Malzeme ve öneriler · Mockup 2/2</sub>

![64 · Malzeme planı · Proje görünümü](mockups/m24f-0622-64-malzeme-plani-proje-gorunumu.png)

- **Proje filtresi:** PRJ-2041 seçilince yalnız o projenin ihtiyacı ve ayrılmış stoğu görünür.
- **Ortak stoktan karşılanan:** Projeye ayrılmış stok bitince ortak stok devreye girer; satırda görünür.
- **Proje eksiği:** Ortak stok da yetmezse proje eksiği; tedarik planı proje numarasıyla gelir.
- **Öncelik:** Ortak stoğu hangi projenin aldığı öncelik kuralına göre, altta listelenir.

### 65 · Eksik filtresi
<sub>24. Ekranlar ve fonksiyonlar · F65 · G Malzeme ve öneriler · Çalışma prensibi 1/2</sub>

- **8.3 (K-214):** "Sadece eksikler" Malzeme durumu'nun Eksikler hazır görünümüdür (Eksik = Evet: dönem sonu stok < 0 ya da kalan ihtiyaç > 0); Özet'te İlk eksik dönem ve Temin süresi içinde eksik, malzeme × dönemde Temin süresi içinde alanı. Yapılmayanlar: çipler, "yetişmez · kapasite · tedarik planı" etiketleri ve yetişmez açıklama penceresi, alternatif tedarikçi önerisi.
- Malzeme planında yalnız eksiği olan malzemeleri öne çıkarmak; temin süresi içinde kalan, yeni siparişle kapanamayacak eksikleri ayrıca işaretleyerek planlamacının önce nereye bakacağını söylemek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user raporda aynı filtreyi kullanır
  - Nereden: Malzeme planı ekranı · 'Sadece eksikler' anahtarı ve sıralama menüsü · Ana sayfa 'malzeme' uyarısından
- **01:** 'Sadece eksikler' açılınca liste, herhangi bir dönemde stok projeksiyonu sıfırın altına inen malzemelerle sınırlanır; isteğe bağlı 'güvenlik stoğu altı' da sayılır.
- **02:** Her malzeme için ilk eksik dönemi ve miktarı hesaplanır; liste varsayılan olarak ilk eksik tarihine göre sıralanır (miktar ve ada göre de sıralanabilir).
- **GIRDI**
  - Malzeme × dönem stok projeksiyonu (plan hesabı)
  - Temin süresi (Material / MaterialSupplier), güvenlik stoğu
  - Bugünün tarihi ve zaman yapısı (dönem başlangıçları)
  - Kullanıcının filtre tercihi (kalıcı)
- **03:** 'Temin süresi içinde' kontrolü: ilk eksik tarihi − bugün < temin süresi ise malzeme 'yetişmez' etiketi alır; üretim malzemesinde kısıt kapasite ise 'kapasite' etiketi.
- **04:** Çipler sayıları gösterir (eksik 6, temin süresi içinde 2); çip tıklanınca alt filtre uygulanır.
- **05:** Etiketin üzerine gelince neden, önerilen çözüm (öne çekme) ve alternatif tedarikçi bilgisi gösterilir; tedarikçi değişikliğini planlamacı yapar, motor tek tedarikçiyle çalışır; Öneriler ekranına geçiş.
- **ÇIKTI**
  - Filtrelenmiş ve sıralanmış malzeme listesi; çip sayıları
  - Malzeme bazında 'yetişmez' / 'kapasite' / 'tedarik planı' durum etiketi
  - Öneriler ve Pegging ekranlarına bağlantı
- **06:** Filtre tercihi kullanıcı bazında saklanır; ekran bir sonraki açılışta aynı filtreyle gelir.

### 65 · Eksik filtresi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F65 · G Malzeme ve öneriler · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Eksik tanımı plan hesabından gelir; ekran yalnız filtreler ve sıralar.
  - Motor, parametre setinde seçilen kurala göre tek tedarikçi kullanır: en kısa tedarik süresi (sabit + miktar × değişken) ya da önceliğe göre (`Priority`).
  - Sabit dönemdeki eksik her zaman 'yetişmez' sayılır.
  - Filtre Excel çıktısına da uygulanır; başlıkta filtre bilgisi yazar.
- **HATA VE ISTISNA**
  - Temin süresi boşsa malzeme 'temin süresi bilinmiyor' etiketi alır; Veri kalitesi listesine bağlantı.
  - Plan hesabı eski ise filtre yine çalışır ama 'eski hesap' şeridi görünür.
  - Hiç eksik yoksa boş durum: 'Bu planda eksik malzeme yok' ve filtreyi kaldırma bağlantısı.
- **ETKISI VE TETIKLENENLER**
  - Yok; görünüm filtresi.
  - Kullanıcı tercihi kaydedilir.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Etiketler (yetişmez, kapasite) ekranda, plan hesabı çıktısı ve bugünün tarihiyle anlık türetilir; yeni plan hesabında kendiliğinden yenilenir.
- **ÖRNEK:** 23 Ekim'de Rulman R-12'nin ilk eksiği H45 (3 Kasım), 11 gün sonra; temin süresi 14 gün → 'yetişmez'. Kapak K-22 üretim malzemesi, H47 eksiği Freze kapasitesinden → 'kapasite'.

### 65 · Eksik filtresi · Filtre ve sıralama
<sub>24. Ekranlar ve fonksiyonlar · F65 · G Malzeme ve öneriler · Mockup 1/2</sub>

![65 · Eksik filtresi · Filtre ve sıralama](mockups/m24f-0625-65-eksik-filtresi-filtre-ve-siralama.png)

- **Çipler:** Eksik 6, temin süresi içinde 2; çipler sayı gösterir ve alt filtre uygular.
- **Sıralama menüsü:** İlk eksik tarihi, miktar ya da ad; kullanıcı tercihi saklanır.
- **Durum etiketi:** Yetişmez, kapasite, tedarik planı: eksiğin nasıl kapanacağı bir bakışta.
- **Tanım altta:** Eksik tanımı tek cümleyle; güvenlik stoğu seçeneği menüde.

### 65 · Eksik filtresi · Yetişmez açıklaması
<sub>24. Ekranlar ve fonksiyonlar · F65 · G Malzeme ve öneriler · Mockup 2/2</sub>

![65 · Eksik filtresi · Yetişmez açıklaması](mockups/m24f-0626-65-eksik-filtresi-yetismez-aciklamasi.png)

- **Neden:** Eksik tarihi, bugün, kalan gün ve temin süresi; hesap görünür.
- **Önerilen çözüm:** Mevcut arzı öne çekme önerisi doğrudan Öneriler ekranına bağlanır.
- **Alternatif:** Daha kısa temin süreli tedarikçi varsa önerilir.
- **Planı değiştirmez:** Açıklama penceresi bilgi verir; karar Öneriler ekranında alınır.

### 66 · Planlı sipariş kararı
<sub>24. Ekranlar ve fonksiyonlar · F66 · G Malzeme ve öneriler · Çalışma prensibi 1/3</sub>

- **Yeniden ele alınacak (8.12; K-202):** mevcut arz önerilerinin tablosu (`SupplyRecommendation`) kalktı; planlı siparişin yerini Tedarik planı (`PlannedSupply`: Üretim planı · Satın alma planı) aldı. Bu fonksiyonun metni ve mockup'ı eski yapıya göredir; 8.10'da yeniden yazılır.

- Plan hesabının ürettiği üretim, satın alma ve fason önerilerini tek tek değerlendirip onaylamak, reddetmek ya da bekletmek; gerekirse yuvarlanmış miktarı ve tarihi elle düzeltmek. Yayına yalnız karar verilmiş öneriler girer.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user yalnız onaylı plandaki sonucu görür
  - Nereden: Öneriler ekranı (16) satır kararı ve çekmece · Malzeme planı eksik hücresinden · Pegging düğümünden
- **01:** Satır seçilince çekmece açılır: hesaplanan ve yuvarlanmış miktar, tarih, tedarikçi/kaynak ve bu siparişin karşıladığı talepler.
- **02:** Kullanıcı isterse yuvarlanmış miktarı ya da tarihi düzeltir; sistem minimum, kat ve temin süresi kontrolünü anında yapar, sonucu (fazla stok, geç teslim) yazar. Manuel değer sabitlenir.
- **GIRDI**
  - PlannedOrder: tür, malzeme, proje, hesaplanan miktar, yuvarlanmış miktar, tarih, tedarikçi ya da kaynak
  - Satın alma parametreleri: minimum, kat (parti), kutu; tedarikçi temin süresi
  - Karşıladığı talepler (Pegging)
  - Reddetme nedeni listesi (parametre)
- **03:** Karar verilir: onayla (yayına girer), beklet (karar yok, yayında 'bekleyen karar' uyarısı), reddet (neden zorunlu, not isteğe bağlı).
- **04:** Reddetmede sonraki davranış seçilir: model bu malzeme ve dönem için yeniden önermesin (eksik uyarı olarak kalır) ya da sonraki hesapta yeniden önersin.
- **05:** Karar PlannedOrderDecision'a yazılır (öneri: veri modeline karar durumu, neden, kim, zaman eklenir); çalışma değişiklik izine düşer.
- **06:** Miktar ya da tarih elle değiştiyse 'yeniden hesap gerekli' şeridi çıkar; stok projeksiyonu ve bağlı talepler yeniden hesapta güncellenir.
- **ÇIKTI**
  - Karar durumu, neden ve not (PlannedOrderDecision, öneri)
  - Elle miktar ya da tarih: sabitlenmiş değer (WorkspaceOverride)
  - Çalışma değişiklik izi kaydı; yayına girecek öneri listesi
- **07:** Üst sayaç güncellenir: onaylı / bekleyen / reddedilen; yayın öncesi kontrol (76) bekleyenleri sayar.

### 66 · Planlı sipariş kararı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F66 · G Malzeme ve öneriler · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Satın alma miktarı hesapta hep süreklidir; yuvarlama son hesapta parti, minimum ve kutuya göre yapılır. Elle miktar da aynı kurallara uymalıdır (hata verir).
  - Sabit dönemde planlı sipariş yoktur; tarih sabit döneme çekilemez.
  - Aynı projenin kesin arzı varsa model yeni sipariş yerine öne çekme önerir (68); kullanıcı yine de yeni sipariş isterse parametre açık olmalıdır.
  - Reddedilen öneri yayına girmez; 'yeniden önermesin' seçildiyse çalışma boyunca sabitleme olarak kalır, eksik uyarıya dönüşür.
  - Karar yalnız bu çalışma içindir; gece senaryoları her gece kararsız başlar.
- **HATA VE ISTISNA**
  - Elle miktar minimumun altında ya da kat dışında: hata, kaydedilmez; en yakın geçerli miktar önerilir.
  - Tedarikçi malzemeye tanımlı değil: tedarikçi seçimi boş gelir, uyarı; karar beklet olarak kalır.
  - Aynı öneri başka kullanıcının çalışmasında farklı karar aldıysa etkilenmez; çalışmalar bağımsızdır (yayında hangi çalışma yayınlanırsa onun kararları geçerli).
  - Yeniden hesap sonrası öneri kaybolduysa (ihtiyaç kalmadı) kararı 'geçersiz' işaretlenir, listede gri görünür.
- **ETKISI VE TETIKLENENLER**
  - Yayın öncesi kontrol: bekleyen karar sayısı.
  - Yeniden hesap (46): elle miktar ve tarih sabitlenmiş olarak modele girer.
  - Malzeme planı: onaylanan planlı sipariş 'onaylı' etiketiyle görünür.
  - Dışa aktarma (69): onaylı öneriler listeye girer.
- **ÖRNEK:** Rulman R-12: model 1.000 önerdi (min. 500, kat 500). Kullanıcı 1.500'e çıkardı → +500 stok (≈ 4 hafta) uyarısıyla kabul, sabitlenmiş. Çelik çubuk Ç-40 reddedildi (tedarikçi kapasitesi yok), 'yeniden önermesin' seçildi → eksik uyarıya döndü.

### 66 · Planlı sipariş kararı · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F66 · G Malzeme ve öneriler · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Karar durumu ve sayaçlar:** PlannedOrderDecision · Öneriler ekranı Her kararda anında
- **Planlı sipariş miktarı ve tarihi:** PlannedOrder (sabitlenmiş) · WorkspaceOverride Elle düzeltmede anında; model sonraki hesapta kilitli alır
- **Stok projeksiyonu ve eksik:** Malzeme planı (PlanRun) Miktar ya da tarih değiştiyse yeniden hesapta
- **Karşılanan talepler ve gecikme:** DemandFulfillment · Pegging Yeniden hesapta; red ile ihtiyaç karşılıksız kalabilir
- **Uyarılar:** PlanWarning · Uyarı listesi Red → 'karşılanmayan ihtiyaç' uyarısı; bekleyen karar uyarısı yayına kadar
- **Yayına girecek liste:** Yayın (77) · Dışa aktarma (69) Her kararda

### 66 · Planlı sipariş kararı · Satır kararı ve miktar
<sub>24. Ekranlar ve fonksiyonlar · F66 · G Malzeme ve öneriler · Mockup 1/3</sub>

![66 · Planlı sipariş kararı · Satır kararı ve miktar](mockups/m24f-0630-66-planli-siparis-karari-satir-karari-ve-miktar.png)

- **Çekmece:** Hesaplanan, yuvarlanmış, tarih, tedarikçi ve karşılanan talepler bir arada.
- **Elle miktar:** Hücrede düzeltilir; kat ve minimum kontrolü anında, sonucu (fazla stok) yazar.
- **Sabitleme:** Manuel değer sabitlenir; model sonraki hesapta değiştiremez.
- **Üç karar:** Onayla birincil; beklet ve reddet ikincil buton.

### 66 · Planlı sipariş kararı · Reddetme
<sub>24. Ekranlar ve fonksiyonlar · F66 · G Malzeme ve öneriler · Mockup 2/3</sub>

![66 · Planlı sipariş kararı · Reddetme](mockups/m24f-0631-66-planli-siparis-karari-reddetme.png)

- **Neden zorunlu:** Listeden neden, serbest not; denetim izine gider.
- **Sonraki davranış:** Model yeniden önermesin ya da sonraki hesapta yeniden önersin; seçim kullanıcıda.
- **Sonuç yazılı:** Red kaydının yayın ve ERP listesine etkisi notta.
- **Tehlikeli buton:** Reddet kiremit renkte; yanlışlıkla basmayı zorlaştırır.

### 66 · Planlı sipariş kararı · Sonuç ve sayaç
<sub>24. Ekranlar ve fonksiyonlar · F66 · G Malzeme ve öneriler · Mockup 3/3</sub>

![66 · Planlı sipariş kararı · Sonuç ve sayaç](mockups/m24f-0632-66-planli-siparis-karari-sonuc-ve-sayac.png)

- **Bildirim:** Karar ve miktar; yayına girecek onaylı / bekleyen / reddedilen sayısı.
- **Yeniden hesap şeridi:** Elle miktar değiştiği için hesap gerektiği üstte sürekli görünür.
- **Satır durumu:** Karar çipleri renkli: onaylı yeşil, bekleyen sarı, reddedilen kırmızı.
- **Alt başlık:** Bekleyen karar sayısı başlıkta güncellenir; yayın kontrolü aynı sayıyı kullanır.

### 67 · Toplu karar
<sub>24. Ekranlar ve fonksiyonlar · F67 · G Malzeme ve öneriler · Çalışma prensibi 1/2</sub>

- **Yeniden ele alınacak (8.12; K-202):** mevcut arz önerilerinin tablosu (`SupplyRecommendation`) kalktı; planlı siparişin yerini Tedarik planı (`PlannedSupply`: Üretim planı · Satın alma planı) aldı. Bu fonksiyonun metni ve mockup'ı eski yapıya göredir; 8.10'da yeniden yazılır.

- Filtreyle daraltılmış öneri satırlarını tek işlemde onaylamak, bekletmek ya da reddetmek; onaydan önce istisnaları (elle değiştirilmiş, yetişmeyecek) göstererek yanlış toplu onayı önlemek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Öneriler ekranı · satır onay kutuları + 'Seçilenleri onayla / beklet / reddet' · filtre çubuğu
- **01:** Kullanıcı filtre uygular ve satırları işaretler; 'tümünü seç' yalnız filtreye uyan satırları seçer, seçim sayısı butonda yazar.
- **02:** Toplu aksiyon tıklanınca onay penceresi: tedarikçi/kaynak bazında özet (satır, miktar), dikkat gerektiren satırlar ayrı listede (elle değiştirilmiş, yetişmez, sabit döneme yakın).
- **GIRDI**
  - Filtre: tür, tedarikçi, dönem, proje, durum (kararsız)
  - Seçilen satırlar (PlannedOrder, SupplyRecommendation)
  - İstisna kuralları: elle değiştirilmiş miktar, temin süresi içinde, sabit döneme yakın
- **03:** Kullanıcı istisnaları onaydan çıkarabilir (bekletmeye alınır). Toplu reddetmede tek bir neden tüm satırlara uygulanır.
- **04:** Onayla: kararlar tek işlem (toplu karar numarasıyla) olarak kaydedilir; her satır ayrı karar kaydı alır, toplu numara ortak.
- **ÇIKTI**
  - Satır bazında karar kayıtları, ortak toplu karar numarası
  - Onay penceresi özeti (kayıt olarak saklanır); değişiklik izi satırı
  - Geri alma kaydı (kullanıldıysa)
- **05:** Sonuç bildirimi 'geri al' bağlantısı taşır: 10 dakika içinde (parametre) toplu karar tek adımda geri alınır, satırlar kararsıza döner.
- **06:** Sayaçlar ve yayın öncesi kontrol güncellenir.

### 67 · Toplu karar · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F67 · G Malzeme ve öneriler · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Toplu onay yalnız kararsız ya da bekleyen satırlara uygulanır; onaylı/reddedilmiş satır seçilemez (gri).
  - Elle değiştirilmiş miktar toplu onayda korunur; toplu işlem miktarı değiştirmez.
  - Yetişmeyecek satır onaylanabilir ama pencerede açıkça işaretlenir; varsayılan onaydan çıkarmaz (öneri).
  - Geri alma süresi dolduktan sonra satırlar tek tek değiştirilir.
  - Toplu reddetme nedeni zorunludur.
- **HATA VE ISTISNA**
  - Seçim boşsa buton pasif.
  - Onay sırasında başka kullanıcı aynı çalışmada değilse çakışma yoktur; çalışma tek sahiplidir.
  - Kısmi hata (bir satır artık mevcut değil, yeniden hesap sildi): o satır atlanır, bildirimde 'n satır atlandı' yazar, diğerleri kaydedilir.
  - Geri alma süresi dolmuşsa bağlantı pasif, açıklama yazar.
- **ETKISI VE TETIKLENENLER**
  - Yayın öncesi kontrol: bekleyen karar sayısı.
  - Dışa aktarma listesi.
  - Değişiklik izi: tek satır 'toplu karar #T-118 · 4 satır'.
  - Geri alma değişiklik izine ayrı satır olarak düşer.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Karar durumu · sayaçlar:** PlannedOrderDecision · Öneriler ekranı Toplu işlem sonunda bir kerede
- **Yayına girecek liste:** Yayın (77) · Dışa aktarma (69) Anında
- **Bekleyen karar uyarısı:** Yayın öncesi kontrol (76) Anında
- **Stok projeksiyonu · gecikme:** Malzeme planı · DemandFulfillment Yalnız red ya da miktar değişikliği varsa, yeniden hesapta
- **ÖRNEK:** Filtre: satın alma, H45–H48 → 4 satır. Onay penceresi: Rulman R-12 elle 1.500 (sabitlenmiş), Çelik çubuk H45 için yetişmez. Kullanıcı yetişmeyeni onaydan çıkarmaz, 4 satır onaylanır; 10 dk geri alma.

### 67 · Toplu karar · Seçim
<sub>24. Ekranlar ve fonksiyonlar · F67 · G Malzeme ve öneriler · Mockup 1/3</sub>

![67 · Toplu karar · Seçim](mockups/m24f-0635-67-toplu-karar-secim.png)

- **Filtre çipleri:** Tür, tedarikçi, dönem; seçim sayısı butonda.
- **Tümünü seç:** Yalnız filtreye uyan satırlar; görünmeyen satır seçilmez.
- **Üç toplu aksiyon:** Onayla birincil; beklet ve reddet ikincil.
- **Uyarı önceden:** Elle değiştirilmiş ve yetişmeyecek satırların onayda listeleneceği altta yazar.

### 67 · Toplu karar · Onay penceresi
<sub>24. Ekranlar ve fonksiyonlar · F67 · G Malzeme ve öneriler · Mockup 2/3</sub>

![67 · Toplu karar · Onay penceresi](mockups/m24f-0636-67-toplu-karar-onay-penceresi.png)

- **Özet:** Tedarikçi bazında satır ve miktar; ne onaylandığı bir bakışta.
- **Dikkat gerektirenler:** Elle değiştirilmiş ve yetişmeyecek satırlar ayrı; onaydan çıkarma seçeneği.
- **Geri alma güvencesi:** 10 dakika tek adımda geri alma bilgisi pencerede.
- **Kim ve ne zaman:** Karar sahibi ve zamanı solda; denetim izi.

### 67 · Toplu karar · Sonuç ve geri al
<sub>24. Ekranlar ve fonksiyonlar · F67 · G Malzeme ve öneriler · Mockup 3/3</sub>

![67 · Toplu karar · Sonuç ve geri al](mockups/m24f-0637-67-toplu-karar-sonuc-ve-geri-al.png)

- **Bildirim:** Onaylanan sayı ve geri alma geri sayımı; toplu karar numarası.
- **Satırlar güncel:** Dört satır yeşil onaylı; bekleyen sayısı başlıkta düştü.
- **Tek adımda geri al:** Toplu karar bir bütün olarak geri alınır; satırlar kararsıza döner.
- **İz:** Değişiklik izinde tek satır: toplu karar ve satır sayısı.

### 68 · Mevcut arz önerisi kararı
<sub>24. Ekranlar ve fonksiyonlar · F68 · G Malzeme ve öneriler · Çalışma prensibi 1/3</sub>

- **Yeniden ele alınacak (8.12; K-202):** mevcut arz önerilerinin tablosu (`SupplyRecommendation`) kalktı; planlı siparişin yerini Tedarik planı (`PlannedSupply`: Üretim planı · Satın alma planı) aldı. Bu fonksiyonun metni ve mockup'ı eski yapıya göredir; 8.10'da yeniden yazılır.

- Açık satın alma siparişleri ve üretim siparişleri için üretilen öne çek, ertele, azalt ve iptal önerilerini değerlendirmek; yeni sipariş açmadan önce mevcut arzı düzelterek stok ve gecikmeyi azaltmak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Öneriler ekranı · 'Mevcut arz için öneriler' tablosu ve çekmece · Malzeme planı 'yetişmez' açıklamasından
- **01:** Satır seçilince çekmece: önce / sonra zaman çizgisi, önerinin kapattığı eksik ya da kaydırdığı ihtiyaç, tedarikçi uygunluğu (temin süresi sınırında ise 'teyit gerekir').
- **02:** Karar: onayla (öneri yayına ve ERP işlem listesine girer), beklet, reddet (neden zorunlu).
- **GIRDI**
  - SupplyRecommendation: arz (PO / WO), eylem (öne çek, ertele, azalt, iptal, hızlandır), mevcut ve önerilen tarih / miktar, neden
  - Tedarikçi temin süresi ve üretim siparişi bayrakları (`IsStarted`, `IsFixed`)
  - Parametre: aynı projenin kesin arzı varken yeni sipariş açılsın mı
- **03:** Reddetmede eksiğin nasıl kapanacağı seçilir: model yeni planlı sipariş açsın (parametre bu çalışmada açılır), eksik kalsın (gecikme uyarısı), alternatif tedarikçi önerilsin.
- **04:** Onaylanan öne çekme / erteleme, sonraki hesapta arzın yeni tarihiyle (kesin arz olarak) alınır; iptal onayı arzı plandan çıkarır.
- **05:** Karar SupplyRecommendation durumuna ve değişiklik izine yazılır; tarih değişikliği yeniden hesap gerektirir (şerit).
- **06:** Yayında onaylı öneriler 'ERP'de yapılacak işlemler' listesinde yer alır (Faz 1'de Excel; ERP'ye geri yazma yok).
- **ÇIKTI**
  - Karar durumu ve neden (SupplyRecommendation)
  - Kabul edilen yeni tarih / miktar: sabitlenmiş arz değişikliği (WorkspaceOverride)
  - ERP işlem listesi satırı (yayında); değişiklik izi

### 68 · Mevcut arz önerisi kararı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F68 · G Malzeme ve öneriler · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Aynı projenin kesin arzı varsa model yeni sipariş yerine öne çekme önerir; red durumunda yeni sipariş ancak parametre açılırsa üretilir.
  - `IsStarted` üretim siparişi iptal önerisi almaz; yalnız azalt ya da ertele. `IsFixed` üretim siparişinin tarihi ve miktarı için öneri üretilmez.
  - Öne çekme önerisi tedarikçi temin süresini aşamaz; sınırda ise 'teyit gerekir' etiketiyle gelir.
  - Sabit dönemdeki arz ertelenemez; öne çekilebilir.
  - Onaylanan öneri ERP'de gerçekleşene kadar planda 'kabul edilmiş öneri' olarak izlenir; bir sonraki veri yüklemesinde ERP tarihi gelince öneri kapanır.
- **HATA VE ISTISNA**
  - Arz ERP'de artık yok (yeni veri versiyonu): öneri 'geçersiz' işaretlenir, karar alınamaz.
  - Tedarikçi temin süresi boş: 'teyit gerekir' etiketi ve Veri kalitesi bağlantısı.
  - Red + yeni sipariş seçildi ama yetişmiyor: model yine açar, 'yetişmez' uyarısıyla; kullanıcı bilgilendirilir.
  - Yeniden hesap sırasında karar verilemez; butonlar pasif.
- **ETKISI VE TETIKLENENLER**
  - Yeniden hesap gerekli şeridi (tarih / miktar değişti).
  - Malzeme planı arz satırı: kabul edilen tarihle.
  - Yayın: ERP işlem listesi.
  - Uyarılar: eksik ve gecikme uyarıları yeniden hesapta.
- **ÖRNEK:** PO-7781 (R-12, 1.000, H48) için 'H45'e çek' önerisi: Mekan Rulman 14 gün, kalan 11 gün → sınırda, teyit gerekir. Onaylanırsa H45 eksiği kapanır, SO-1182 zamanında. Reddedilirse model yeni sipariş açmaz; eksik uyarı olur.

### 68 · Mevcut arz önerisi kararı · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F68 · G Malzeme ve öneriler · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Öneri durumu:** SupplyRecommendation · Öneriler ekranı Her kararda anında
- **Arz tarihi / miktarı:** PurchaseOrderLine · WorkOrder (çalışma kopyası, sabitlenmiş) Onayda anında; model sonraki hesapta kesin arz olarak alır
- **Stok projeksiyonu · eksik:** Malzeme planı (PlanRun) Yeniden hesapta
- **Gecikme ve karşılanma:** DemandFulfillment · Pegging Yeniden hesapta
- **Yeni planlı sipariş:** PlannedOrder Red + 'yeni sipariş açsın' seçildiyse yeniden hesapta
- **ERP işlem listesi:** Yayın (77) · Dışa aktarma (69) Onayda anında

### 68 · Mevcut arz önerisi kararı · Öneri çekmecesi
<sub>24. Ekranlar ve fonksiyonlar · F68 · G Malzeme ve öneriler · Mockup 1/2</sub>

![68 · Mevcut arz önerisi kararı · Öneri çekmecesi](mockups/m24f-0641-68-mevcut-arz-onerisi-karari-oneri-cekmecesi.png)

- **Önce / sonra:** Zaman çizgisi: eksik, mevcut arz tarihi, önerilen tarih; etki bir bakışta.
- **Tedarikçi uygunluğu:** Temin süresi sınırında ise 'teyit gerekir'; kullanıcı tedarikçiyle konuşur.
- **Reddedilirse ne olur:** Parametrenin sonucu çekmecede yazar: yeni sipariş açılmaz.
- **Birincil aksiyon:** Onayla · H45'e çek; öneri tipi butonda okunur.

### 68 · Mevcut arz önerisi kararı · Reddetme ve alternatif
<sub>24. Ekranlar ve fonksiyonlar · F68 · G Malzeme ve öneriler · Mockup 2/2</sub>

![68 · Mevcut arz önerisi kararı · Reddetme ve alternatif](mockups/m24f-0642-68-mevcut-arz-onerisi-karari-reddetme-ve-alternatif.png)

- **Neden zorunlu:** Tedarikçi öne çekemiyor gibi listeden neden.
- **Eksik nasıl kapansın:** Yeni sipariş (parametre açılır), eksik kalsın ya da alternatif tedarikçi.
- **Yetişmez uyarısı:** Yeni siparişin de yetişmeyeceği seçeneğin yanında yazar.
- **Yeniden hesap:** Red yeniden hesabı tetikler; sonuç sipariş bazlı ekranda görünür.

### 69 · Önerileri dışa aktarma
<sub>24. Ekranlar ve fonksiyonlar · F69 · G Malzeme ve öneriler · Çalışma prensibi 1/2</sub>

- **Yeniden ele alınacak (8.12; K-202):** mevcut arz önerilerinin tablosu (`SupplyRecommendation`) kalktı; planlı siparişin yerini Tedarik planı (`PlannedSupply`: Üretim planı · Satın alma planı) aldı. Bu fonksiyonun metni ve mockup'ı eski yapıya göredir; 8.10'da yeniden yazılır.

- Onaylanan planlı siparişleri ve mevcut arz önerilerini ERP'de işlenebilir Excel dosyalarına çıkarmak; Faz 1'de ERP'ye geri yazma olmadığından aktarımın izini elle işaretle tutmak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user onaylı planın öneri raporunu Raporlar'dan indirir
  - Nereden: Öneriler ekranı 'Excel'e aktar' · Yayın sonrası 'ERP işlem listesini indir' · Raporlar (onaylı plan)
- **01:** Kullanıcı kapsamı seçer; varsayılan 'onaylanan öneriler'. Bekleyen ve reddedilenler yalnız 'tümü' kapsamında, durum sütunuyla çıkar.
- **02:** Biçim seçilir; birden fazla biçim aynı dosyada ayrı sayfalar olur. Satın alma talebi tedarikçi bazlı sayfalara bölünür.
- **GIRDI**
  - Karar durumlu öneriler (PlannedOrder + karar, SupplyRecommendation + karar)
  - Kapsam: onaylananlar / seçili / tümü
  - Biçim şablonları: satın alma talebi (tedarikçi bazlı), üretim siparişi açma listesi, ERP işlem listesi, ham liste
- **03:** Dosya üretilir: başlıkta çalışma / onaylı plan versiyonu, veri versiyonu, hesap zamanı ve kullanıcı; satırlarda öneri numarası (PS-, AR-) kalıcıdır.
- **04:** Dışa aktarım izine yazılır (kim, ne, hangi plan, kaç satır).
- **05:** ERP takibi (öneri): kullanıcı satırı 'ERP'ye aktarıldı' olarak belge numarasıyla işaretler; bir sonraki veri yüklemesinde ERP'den gelen sipariş / üretim siparişi öneriyle eşlenir ve öneri kapanır.
- **06:** Yayınlanmış plan için aynı dosya Raporlar'dan tekrar üretilebilir; içerik yayın anındaki kararlardır.
- **ÇIKTI**
  - xlsx: satın alma talebi, üretim siparişi listesi, ERP işlem listesi, ham liste (seçime göre sayfalar)
  - Dışa aktarım izi kaydı
  - ERP aktarım işareti ve belge numarası (öneri)

### 69 · Önerileri dışa aktarma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F69 · G Malzeme ve öneriler · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Faz 1'de ERP'ye geri yazma yok; dosya ERP'de elle işlenir (öneri: Faz 2'de API ile geri yazma).
  - Yuvarlanmış miktar dosyada esas; hesaplanan miktar ayrı sütunda bilgi.
  - Öneri numarası çalışma boyunca ve yayında sabittir; dosya yeniden üretilince aynı numaralar gelir.
  - End user yalnız onaylı planın dosyasını indirebilir; çalışma dosyası Key user ve üstüne açıktır.
- **HATA VE ISTISNA**
  - Kapsamda satır yoksa buton pasif, açıklama yazar.
  - Dosya üretim hatası: bildirim ve Sistem sağlığı kaydı; iz kaydı 'başarısız' olarak düşer.
  - ERP'den gelen belge öneriyle eşleşmezse (miktar farklı): öneri açık kalır, 'ERP'de farklı miktar' uyarısı.
- **ETKISI VE TETIKLENENLER**
  - Dışa aktarım izi.
  - ERP aktarım işareti (öneri) Öneriler ekranında sütun olarak görünür.
  - Planı etkilemez.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Dışa aktarım planı değiştirmez; ERP'den gelen gerçek belge bir sonraki veri yüklemesinde açık arz olarak plana girer ve öneri kapanır.
- **ÖRNEK:** Yayın v15 sonrası: 38 onaylı planlı sipariş → satın alma talebi (Mekan Rulman, Anadolu Çelik, Ege Conta sayfaları), 6 üretim siparişi, 6 ERP işlemi (öne çek / ertele). Ertesi gün PO-7840 ERP'den gelince PS-2041 kapanır.
- **AÇIK KONU:** ERP'ye geri yazma (satın alma talebi ve üretim siparişi açma) Faz 1 dışında; elle işaretleme yeterli mi, yoksa Faz 1'de SQL arayüz tablosuna yazma düşünülsün mü?

### 69 · Önerileri dışa aktarma · Kapsam ve biçim
<sub>24. Ekranlar ve fonksiyonlar · F69 · G Malzeme ve öneriler · Mockup 1/2</sub>

![69 · Önerileri dışa aktarma · Kapsam ve biçim](mockups/m24f-0645-69-onerileri-disa-aktarma-kapsam-ve-bicim.png)

- **Kapsam seçimi:** Onaylananlar varsayılan; seçili satırlar ya da tümü (durum sütunuyla).
- **Biçimler:** Satın alma talebi, üretim siparişi listesi, ERP işlem listesi; aynı dosyada sayfalar.
- **Sınır bilgisi:** Faz 1'de ERP'ye geri yazma olmadığı bilgi kutusunda yazar.
- **Adım göstergesi:** Kapsam → biçim → dosya; üç adım tek pencerede.

### 69 · Önerileri dışa aktarma · Sonuç ve ERP takibi
<sub>24. Ekranlar ve fonksiyonlar · F69 · G Malzeme ve öneriler · Mockup 2/2</sub>

![69 · Önerileri dışa aktarma · Sonuç ve ERP takibi](mockups/m24f-0646-69-onerileri-disa-aktarma-sonuc-ve-erp-takibi.png)

- **Bildirim:** Dosya adı, sayfa ve satır sayısı; iz kaydı.
- **ERP durumu sütunu:** Hangi öneri ERP'de belgeye dönüştü, belge numarasıyla (öneri).
- **Elle işaretleme:** Belge no ve tarih girilir; sonraki yüklemede otomatik eşleme.
- **Açık konu:** Geri yazma Faz 2; işaret bilgi amaçlı.

### H · Analiz
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **70 · Pegging:** Bir talebin hangi stok, üretim siparişi, satın alma ya da tedarik planıyla karşılandığını (talepten aşağı) ve bir arzın hangi talepleri beslediğini (arzdan yukarı) ağaç olarak göstermek; eksikliğin nerede doğduğunu düğüm düğüm görünür kılmak.
- **71 · Gecikme nedeni:** Geciken ya da karşılanmayan her talep için gecikmeyi oluşturan kapasite, malzeme, öncelik ve sabitleme nedenlerini katkı sırasına göre bulmak ve planlamacının anlayacağı sade bir cümleyle açıklamak; Faz 1'de dil modeli kapalı, açıklama şablondan üretilir.
- **72 · Termin sorgusu:** Yeni bir talep için (ürün, miktar, istenen tarih) mevcut planı bozmadan en erken teslim tarihini, bölerek teslim seçeneğini ve termini kısıtlayan kaynak ya da malzemeyi hesaplamak; satış ve planlamanın teklif öncesi sorusuna hızlı cevap vermek.
- **73 · Olay senaryosu:** Planı bozmadan 'ne olursa' sorusuna cevap vermek: kaynak duruşu, tedarikçi gecikmesi, sipariş iptali, talep değişimi ya da yeni kaynak gibi bir olayın termin, kapasite ve malzeme üzerindeki etkisini önce / sonra olarak göstermek.
- **74 · Ürün simülasyonu:** Henüz ERP'de tanımlı olmayan ya da değiştirilmiş bir ürün (yeni bileşen, farklı adet, ek operasyon) sipariş olarak gelirse planın nasıl değişeceğini görmek; teklif aşamasında termin ve kapasite etkisini ana veriye dokunmadan hesaplamak.
- **75 · Olayı çalışmaya uygulama:** Termin sorgusu, olay senaryosu ya da ürün simülasyonu sonucunu geçici analizden çıkarıp çalışmanın gerçek değişikliği haline getirmek: taslak sipariş, geçici duruş ya da taslak ürün çalışmaya girer, değişiklik izine yazılır ve yeniden hesap başlar.

### 70 · Pegging
<sub>24. Ekranlar ve fonksiyonlar · F70 · H Analiz · Çalışma prensibi 1/2</sub>

- **Not (K-198):** özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- Bir talebin hangi stok, üretim siparişi, satın alma ya da tedarik planıyla karşılandığını (talepten aşağı) ve bir arzın hangi talepleri beslediğini (arzdan yukarı) ağaç olarak göstermek; eksikliğin nerede doğduğunu düğüm düğüm görünür kılmak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (çalışma) · End user onaylı plan pegging'ini raporda salt okunur görür
  - Nereden: Menü · Çalışma › 'Pegging' · Sipariş bazlı, Malzeme planı ve Uyarılar ekranlarından 'pegging' bağlantısı
- **01:** Başlangıç seçilir: arama kutusuna sipariş, malzeme, proje ya da arz belgesi yazılır; ya da başka ekrandan bağlantıyla gelinir. Yön: talepten aşağı ya da arzdan yukarı.
- **02:** Ağaç Pegging tablosundan kurulur: talep → arz (stok, üretim siparişi, satın alma, tedarik planı) → alt seviye ihtiyaç → …; her düğümde miktar, dönem, proje etiketi.
- **GIRDI**
  - Plan hesabının Pegging tablosu (arz–talep bağları, miktar, dönem) ve DemandFulfillment
  - Ürün ağacı (BOM), stok sahipliği (proje / ortak), açık arz ve tedarik planı kayıtları
  - PlanWarning: kapasite ve malzeme kısıt işaretleri
  - Başlangıç noktası: sipariş satırı, tahmin, proje ya da arz belgesi
- **03:** Kısıt işaretleri düğüme eklenir: aşırı yüklü kaynak (kapasite), eksik malzeme (adet), bölünmüş üretim siparişi, temin süresi içinde eksik; işaretler PlanWarning'den gelir.
- **04:** Düğümler genişletilip daraltılır; 'yalnız kısıtlı düğümler' filtresi sorunlu yolu bırakır. Kapsam: tüm seviyeler ya da n seviye.
- **05:** Düğüm menüsünden ilgili ekrana geçilir: kaynak bazlı planlama, kaynak doluluk, malzeme planı, öneriler, uyarı.
- **06:** Sağda özet: eksikliğin nedeni (71), arz için 'kimi besliyor' ve ertelenirse etkilenenler.
- **ÇIKTI**
  - Pegging ağacı (iki yön) ve düğüm işaretleri
  - Proje pegging görünümü: ayrılmış stok, ortak stok kullanımı, proje arzı
  - Diğer ekranlara bağlantılar; Excel çıktısı
- **07:** Ağaç ya da alt ağaç Excel'e aktarılır (düzey, düğüm, miktar, dönem, işaret sütunlarıyla).

### 70 · Pegging · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F70 · H Analiz · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Ağaç plan hesabı çıktısıdır; ekranda hesap yapılmaz. Çalışmada değişiklik varsa 'yeniden hesap gerekli' şeridi görünür.
  - Proje stoğu yalnız kendi projesinin düğümlerinde görünür; ortak stok dağılımı öncelik kuralına göredir ve düğümde 'öncelik n' yazar.
  - Aynı projenin kesin arzı varsa yeni tedarik planı düğümü oluşmaz; öne çekme önerisi düğüme bağlanır.
  - Arzdan yukarı ağaçta güvenlik stoğuna giden miktar ayrı düğümdür.
  - Sabit dönemdeki arz değiştirilemez; düğümde sabitleme işareti.
- **HATA VE ISTISNA**
  - Pegging kaydı yok (talep karşılanmamış): düğüm 'karşılıksız' olarak kırmızı, miktar yazılır.
  - Çok büyük ağaç (> 2.000 düğüm): ilk 3 seviye açık gelir, kalanı isteğe bağlı; Excel tamamını verir.
  - Döngüsel ağaç (veri hatası): düğüm 'döngü' işaretiyle kesilir, Veri kalitesi bağlantısı.
  - Plan hesabı sürüyor: önceki hesabın ağacı 'eski' etiketiyle gösterilir.
- **ETKISI VE TETIKLENENLER**
  - Yok; salt okunur analiz.
  - Düğüm menüsünden geçilen ekranlarda bağlam (kaynak, malzeme, sipariş) seçili gelir.
  - Excel dışa aktarımı ize yazılır.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Pegging her plan hesabının son hesabında baştan üretilir; çalışmadaki değişiklik yeniden hesapla (46) ağaca yansır.
- **ÖRNEK:** SO-1182/1 talepten aşağı: A-10 → G-120 (stok 40 + WO-5521 60, Freze H46 %108) → R-12 (PO-7781 H48, 400 eksik). Arzdan yukarı PO-7781: 3 sipariş + güvenlik stoğu; ertelenirse SO-1203/1 de gecikir.

### 70 · Pegging · Talepten aşağı · menü
<sub>24. Ekranlar ve fonksiyonlar · F70 · H Analiz · Mockup 1/3</sub>

![70 · Pegging · Talepten aşağı · menü](mockups/m24f-0650-70-pegging-talepten-asagi-menu.png)

- **Kısıtlı düğüm:** Aşırı yüklü kaynak ve eksik malzeme ağaçta kırmızı; sorunlu yol bir bakışta.
- **Düğüm menüsü:** Sağ tık: kaynak bazlı planlama, doluluk, uyarı, daralt, Excel.
- **Neden paneli:** Sağda şablon cümlelerle neden ve işaret açıklaması.
- **Yön değiştirme:** Talepten aşağı / arzdan yukarı tek tıkla; bağlam korunur.

### 70 · Pegging · Arzdan yukarı
<sub>24. Ekranlar ve fonksiyonlar · F70 · H Analiz · Mockup 2/3</sub>

![70 · Pegging · Arzdan yukarı](mockups/m24f-0651-70-pegging-arzdan-yukari.png)

- **Arz kökü:** PO-7781'den yukarı: hangi ihtiyaç, hangi üst seviye, hangi sipariş.
- **Kimi besliyor:** Sağda sipariş listesi ve durumları; güvenlik stoğu payı ayrı.
- **Ertelenirse:** Olası etki tek cümle; ayrıntı için olay senaryosuna geçiş.
- **Aksiyon:** Öne çekme önerisine doğrudan bağlantı.

### 70 · Pegging · Proje pegging
<sub>24. Ekranlar ve fonksiyonlar · F70 · H Analiz · Mockup 3/3</sub>

![70 · Pegging · Proje pegging](mockups/m24f-0652-70-pegging-proje-pegging.png)

- **Proje kökü:** Projenin siparişleri, ayrılmış stoğu, ortak stoktan aldığı ve proje arzı ayrı dallarda.
- **Ortak stok önceliği:** Ortak stoktan karşılanan miktarın hangi öncelikle alındığı düğümde.
- **Kesin arz kuralı:** Aynı projenin arzı varken yeni sipariş açılmadığı özetle yazar.
- **Arama ve kapsam:** Proje, sipariş, malzeme ya da arz belgesi aranır; seviye kapsamı seçilir.

### 71 · Gecikme nedeni
<sub>24. Ekranlar ve fonksiyonlar · F71 · H Analiz · Çalışma prensibi 1/2</sub>

- Geciken ya da karşılanmayan her talep için gecikmeyi oluşturan kapasite, malzeme, öncelik ve sabitleme nedenlerini katkı sırasına göre bulmak ve planlamacının anlayacağı sade bir cümleyle açıklamak; Faz 1'de dil modeli kapalı, açıklama şablondan üretilir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (son hesapta otomatik) · görüntüleme: Key user ve üstü; End user onaylı planın gecikme raporunda görür
  - Nereden: Sipariş bazlı planlama 'Neden' sütunu ve sağ panel · Pegging 'Neden geç?' · Uyarı iş listesi (teslim uyarısı) · Gecikme raporu
- **01:** Son hesapta her gecikmeli talep için pegging zinciri taranır; zincirdeki her düğümde tarih farkı (istenen − planlanan) hesaplanır.
- **02:** Darboğaz adayları sınıflanır: kapasite (yük > net kapasite olan kaynak-dönem), malzeme (eksik ya da temin süresi), öncelik (daha öncelikli talep aynı kapasiteyi aldı), sabitleme / manuel değer, sabit dönem.
- **GIRDI**
  - DemandFulfillment (gecikme günü, planlanan tarih), Pegging zinciri
  - CapacityLoad (yük / net kapasite), PlanWarning (eksik malzeme, aşırı yük)
  - Öncelik kuralı ve aynı kaynağı paylaşan diğer talepler
  - Sabitlenmiş değerler ve sabit dönem bilgisi
  - Şablon cümle tanımları (parametre)
- **03:** Her adayın gecikmeye katkısı gün olarak tahmin edilir (o kısıt olmasaydı düğüm kaç gün erken olurdu); en büyük 1–3 neden seçilir.
- **04:** Şablon cümle kurulur: '<sipariş> <n> gün gecikiyor. Ana neden <kısıt> (+x gün); ikinci neden <kısıt> (+y gün).' Neden kodları DemandFulfillment'a bağlı saklanır (öneri: ReasonCode alanı).
- **05:** Ekranda sipariş satırında özet (ilk neden), panelde tam liste ve katkılar; pegging ağacında ilgili düğümler işaretli.
- **ÇIKTI**
  - Neden kodları ve katkı günleri (DemandFulfillment'a bağlı, öneri alan)
  - Şablon açıklama cümlesi; ekran paneli ve rapor metni
  - Aksiyon önerileri ve tahmini etkileri; ilgili ekranlara bağlantı
- **06:** 'Ne yapılabilir' listesi: her nedene karşılık aksiyon (fazla mesai, öne çekme, alternatif kaynak, öncelik) ve tahmini etki; 'Dene' ilgili ekrana ya da olay senaryosuna (73) götürür.
- **07:** Uyarı iş listesine teslim uyarısı neden koduyla düşer; gecikme raporunda aynı metin kullanılır.

### 71 · Gecikme nedeni · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F71 · H Analiz · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Açıklama her plan hesabında yeniden üretilir; elle düzenlenmez.
  - Katkı günleri tahmindir; kesin sonuç ancak aksiyon uygulanıp yeniden hesaplanınca görülür (ekranda yazar).
  - Öncelik nedeni yalnız daha yüksek öncelikli talep aynı kaynak-dönemi aldıysa yazılır ve hangi sipariş olduğu belirtilir.
  - Faz 1'de dil modeli kapalı: cümleler şablon; Faz 2'de dil modeli şablonu zenginleştirebilir (açık).
  - Sabitlenmiş ya da elle girilmiş değer nedense 'manuel değer' olarak ayrıca işaretlenir; kullanıcı kendi kararını görür.
- **HATA VE ISTISNA**
  - Pegging zinciri eksikse (karşılıksız talep): neden 'arz yok' olarak yazılır, malzeme eksiği gösterilir.
  - Birden çok eşit katkılı neden: ilk üçü listelenir, 've n neden daha' notu.
  - Katkı hesaplanamıyorsa (döngüsel kısıt): neden listelenir, gün yerine '—'.
  - Talep sabit dönemde: neden 'sabit dönem; plan değişmez' şablonu.
- **ETKISI VE TETIKLENENLER**
  - Uyarı iş listesi: teslim uyarısı neden koduyla.
  - Gecikme raporu metni.
  - Aksiyon bağlantıları: kaynak bazlı, öneriler, sipariş önceliği, olay senaryosu.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; nedenler her plan hesabının son hesabında baştan üretilir ve yeni hesapla değişir. Aksiyon 'Dene' butonları çalışmada değişiklik yapınca yeniden hesap gerekir (46).
- **ÖRNEK:** SO-1182/1 9 gün: Freze H46 %108 (+5 gün), R-12 eksiği (+4 gün), öncelik (SO-1170 kapasiteyi önce aldı, +0). Aksiyon: Freze fazla mesai +16 sa → −5 gün; PO-7781 öne çek → −4 gün.
- **AÇIK KONU:** Faz 2'de dil modeli açılırsa şablon cümle zenginleştirilsin mi, yoksa şablon kalıp mı olsun? Neden kodu alanı veri modeline eklenecek (öneri).

### 71 · Gecikme nedeni · Neden paneli
<sub>24. Ekranlar ve fonksiyonlar · F71 · H Analiz · Mockup 1/2</sub>

![71 · Gecikme nedeni · Neden paneli](mockups/m24f-0655-71-gecikme-nedeni-neden-paneli.png)

- **Şablon cümle:** Tek paragraf: kaç gün, ana neden, ikinci neden; dil modeli kapalı.
- **Katkıya göre sıra:** Her nedenin gün katkısı; kapasite, malzeme, öncelik etiketleri.
- **Satırda özet:** Tabloda 'Neden' sütununda ilk neden; detay panelde.
- **Pegging bağlantısı:** Ağaçta ilgili düğümler işaretli olarak açılır.

### 71 · Gecikme nedeni · Aksiyon önerileri
<sub>24. Ekranlar ve fonksiyonlar · F71 · H Analiz · Mockup 2/2</sub>

![71 · Gecikme nedeni · Aksiyon önerileri](mockups/m24f-0656-71-gecikme-nedeni-aksiyon-onerileri.png)

- **Ne yapılabilir:** Nedene karşılık aksiyonlar: fazla mesai, öne çekme, alternatif kaynak, öncelik.
- **Tahmini etki:** Her aksiyonun gün kazancı; yan etkisi varsa (SO-1170 +4 gün) kırmızı.
- **Dene:** İlgili ekrana bağlamla geçiş; uygulamak yeniden hesap gerektirir.
- **Tahmin uyarısı:** Etkinin tahmin olduğu altta yazar; kesin sonuç hesapla.

### 72 · Termin sorgusu
<sub>24. Ekranlar ve fonksiyonlar · F72 · H Analiz · Çalışma prensibi 1/3</sub>

- **Not (K-198):** özel alokasyon kuralı (K-198); netleştirme sırası Aşama 10'da yeniden yazılacak.
- Yeni bir talep için (ürün, miktar, istenen tarih) mevcut planı bozmadan en erken teslim tarihini, bölerek teslim seçeneğini ve termini kısıtlayan kaynak ya da malzemeyi hesaplamak; satış ve planlamanın teklif öncesi sorusuna hızlı cevap vermek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user sorgu çalıştıramaz
  - Nereden: Menü · Çalışma › 'Termin ve olaylar' · Sipariş bazlı ekranda 'yeni talep dene' · Ana sayfa kısayolu
- **01:** Form doldurulur; ürün mevcut ürünlerden seçilir (taslak ürün için 74). Kısıt seçenekleri işaretlenir; varsayılan 'mevcut plan korunur'.
- **02:** Geçici hesap hesaplama kanalında kuyruğa girer (yüksek öncelik, kısa süre bütçesi): talep çalışmanın plan kopyasına eklenir, diğer talepler sabit tutulur, kalan kapasite ve stokla ileriye doğru çizelgelenir.
- **GIRDI**
  - Ürün (mevcut ürün), miktar, istenen tarih; isteğe bağlı müşteri / proje, öncelik, bölünebilirlik
  - Çalışmanın son plan hesabı: kalan kapasite (CapacityLoad), stok projeksiyonu, açık arz
  - Kısıt seçenekleri: mevcut plan korunur, fazla mesai, fason
  - Ürün ağacı, rota, temin süreleri
- **03:** Sonuç: en erken tam teslim, bölerek teslim (ilk parti miktarı ve tarihi), istenirse fazla mesai ya da fasonla alternatif tarih (öneri).
- **04:** Kısıtlayanlar listelenir: kaynak-dönem (eksik saat ya da adet), malzeme (stok / temin süresi), hangi çözümle açılacağı.
- **05:** Zaman çizgisi: malzeme, operasyon ve montaj adımlarının dönemleri; kısıtlı adım kırmızı.
- **ÇIKTI**
  - Termin sonucu: en erken tamamı, bölerek, alternatifler; kısıtlayan liste; zaman çizgisi
  - Geçici PlanRun (çalışmaya bağlı, kaydedilmezse temizlenir)
  - Kayıtlı sorgu listesi; isteğe bağlı taslak sipariş (75)
- **06:** Sorgu kaydedilebilir (çalışma içinde liste), senaryo olarak karşılaştırılabilir, ya da sipariş olarak çalışmaya eklenir (75). Hiçbiri yapılmazsa plan değişmez.

### 72 · Termin sorgusu · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F72 · H Analiz · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Sorgu planı değiştirmez; mevcut siparişler kaymaz ('mevcut plan korunur' varsayılan). Seçenek kapatılırsa sorgu, önceliğe göre diğer talepleri kaydırabilir ve sonuçta etkilenenler listelenir.
  - Sabit döneme teslim mümkün değildir; en erken tarih sabit dönemden sonradır.
  - Geçici hesap süre bütçesi kısadır (System owner ayarı, öneri 60 sn); aşılırsa en iyi bulunan sonuç 'yaklaşık' etiketiyle verilir.
  - Aynı anda en fazla 3 aktif hesaplama; sorgu kuyruğa girerse bekleme süresi gösterilir.
  - Sorgu sonucu çalışmanın veri versiyonuna ve son hesabına bağlıdır; hesap eskiyse uyarı.
- **HATA VE ISTISNA**
  - Ürün ağacı ya da rotası eksik: sorgu çalışmaz, Veri kalitesi bağlantısı verilir.
  - Süre bütçesi aşımı: yaklaşık sonuç ve 'kesin için çalışmaya ekleyip hesaplayın' notu.
  - Miktar minimum partinin altında: uyarı, yuvarlanmış miktarla hesaplanır.
  - Kuyruk dolu: 'sıradasınız, ~n sn' bilgisi; iptal edilebilir.
- **ETKISI VE TETIKLENENLER**
  - Çalışmada değişiklik yok (kaydedilmedikçe).
  - Kayıtlı sorgu listesi; senaryo karşılaştırma (80) için geçici hesap.
  - Çalışmaya ekleme (75) değişiklik izine ve yeniden hesaba gider.
- **ÖRNEK:** A-10 · 100 · H47: Freze H46–H47 kapasitesi 40 adedi H49'a iter; bölerek 60 adet H47, kalan 40 H49. Fazla mesai 12 sa ile tamamı H48. R-12 ortak stoktan yetiyor. Hesap 18 sn, plan değişmedi.

### 72 · Termin sorgusu · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F72 · H Analiz · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Geçici kapasite yükü:** CapacityLoad (geçici PlanRun) Sorgu hesabında; asıl plan değişmez
- **Geçici malzeme projeksiyonu:** Malzeme planı (geçici PlanRun) Sorgu hesabında
- **Termin ve bölme sonucu:** DemandFulfillment (geçici) Sorgu hesabında
- **Etkilenen diğer talepler:** DemandFulfillment (geçici) Yalnız 'mevcut plan korunur' kapalıysa
- **Asıl plan:** Çalışma PlanRun Yalnız çalışmaya eklenirse (75), yeniden hesapta

### 72 · Termin sorgusu · Sorgu formu
<sub>24. Ekranlar ve fonksiyonlar · F72 · H Analiz · Mockup 1/2</sub>

![72 · Termin sorgusu · Sorgu formu](mockups/m24f-0660-72-termin-sorgusu-sorgu-formu.png)

- **Üç zorunlu alan:** Ürün, miktar, istenen tarih; proje ve öncelik isteğe bağlı.
- **Kısıt seçenekleri:** Mevcut plan korunur varsayılan; fazla mesai ve fason açılabilir.
- **Geçici hesap:** Üst şeritte hesaplanıyor; hesaplama kanalı, saniyeler.
- **Son sorgular:** Çalışmadaki önceki sorgular sonuçlarıyla listede.

### 72 · Termin sorgusu · Sonuç
<sub>24. Ekranlar ve fonksiyonlar · F72 · H Analiz · Mockup 2/2</sub>

![72 · Termin sorgusu · Sonuç](mockups/m24f-0661-72-termin-sorgusu-sonuc.png)

- **Üç cevap:** En erken tamamı, bölerek, fazla mesai ile; ikincisi bölünebilirse.
- **Kısıtlayanlar:** Kaynak-dönem ve malzeme; eksik miktar ve çözüm yolu.
- **Zaman çizgisi:** Malzeme → işleme → montaj adımları; kısıtlı adım kırmızı.
- **Üç çıkış:** Kaydet, senaryo olarak karşılaştır, sipariş olarak çalışmaya ekle.

### 73 · Olay senaryosu
<sub>24. Ekranlar ve fonksiyonlar · F73 · H Analiz · Çalışma prensibi 1/3</sub>

- Planı bozmadan 'ne olursa' sorusuna cevap vermek: kaynak duruşu, tedarikçi gecikmesi, sipariş iptali, talep değişimi ya da yeni kaynak gibi bir olayın termin, kapasite ve malzeme üzerindeki etkisini önce / sonra olarak göstermek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Menü · Çalışma › 'Termin ve olaylar' · Pegging 'ertelenirse' bağlantısı · Gecikme nedeni 'Dene' · Kaynak doluluk ekranından 'duruş dene'
- **01:** Olay tipi seçilir, parametreler girilir; kaynak ve sipariş alanları mevcut kayıtlardan seçilir (yazarak arama).
- **02:** 'Etkiyi hesapla' ile geçici hesap hesaplama kanalına girer: olay çalışmanın plan kopyasına uygulanır (duruş → dönem kapasitesi düşer; gecikme → arz tarihi kayar; iptal → talep çıkar).
- **GIRDI**
  - Olay tipi ve parametreleri: duruş (kaynak, adet, dönem), tedarikçi gecikmesi (arz, +gün), sipariş iptali / talep değişimi (satır, miktar), kaynak ekleme (kapasite, dönem)
  - Çalışmanın son plan hesabı ve veri versiyonu
  - Kısıt seçeneği: mevcut plan korunur (yalnız etkilenen işler kayar) ya da serbest yeniden çizelgeleme
- **03:** Varsayılan 'mevcut plan korunur': yalnız etkilenen işler ileri kayar, diğer siparişlerin yeri değişmez; seçenek kapatılırsa model etkilenen bölgeyi önceliğe göre yeniden çizelgeler.
- **04:** Sonuç önce / sonra olarak gösterilir: kaynak kapasitesi ve doluluk şeridi, etkilenen siparişler ve yeni tarihleri, metrik farkı (zamanında teslim, gecikme, aşırı yük).
- **05:** 'Ne yapılabilir' önerileri (fazla mesai, fason, alternatif kaynak) işaretlenip etki yeniden hesaplanabilir (zincir senaryo).
- **06:** Olay kaydedilir (çalışmada liste), plan karşılaştırmaya (80) gönderilir ya da çalışmaya uygulanır (75). Uygulanmazsa plan değişmez.
- **ÇIKTI**
  - Önce / sonra etki görünümü: kaynak, sipariş, metrik
  - Geçici PlanRun ve PlanMetric farkı
  - Kayıtlı olay (parametreleriyle); uygulanırsa WorkspaceOverride / geçici duruş kaydı (75)

### 73 · Olay senaryosu · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F73 · H Analiz · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Olay planı değiştirmez; yalnız 'uygula' (75) değiştirir.
  - Duruş kapasiteyi formülle düşürür: (çalışma günü × adet − duruş günü × etkilenen adet) × günlük kapasite × verim.
  - Sabit dönemdeki olay yalnız bilgi verir; plan o dönemde değişmez (uyarı).
  - Geçici hesap süre bütçesi kısa; aşılırsa 'yaklaşık' etiketi.
  - Aynı anda bir çalışmada tek geçici hesap; ikinci istek kuyruğa girer.
- **HATA VE ISTISNA**
  - Olay parametresi tutarsız (bitiş < başlangıç, adet > kaynak adedi): form hatası, hesap başlamaz.
  - Etkilenen iş yok: 'bu olay planı etkilemiyor' boş durumu.
  - Geçici hesap başarısız: hata bildirimi, Sistem sağlığı kaydı; kayıtlı olay silinmez.
  - Plan hesabı eskiyse (çalışmada hesaplanmamış değişiklik var): önce yeniden hesap önerilir.
- **ETKISI VE TETIKLENENLER**
  - Çalışmada değişiklik yok (uygulanmadıkça).
  - Kayıtlı olay listesi; plan karşılaştırma (80).
  - Uygulama (75): değişiklik izi ve yeniden hesap.
- **ÖRNEK:** Freze merkezi 1 adet H46–H47 bakım: kapasite 180 → 90 sa, doluluk %108 → %216; 3 sipariş gecikir (SO-1182/1 +2 hafta), zamanında teslim %98,0 → %93,4. 'Fazla mesai +24 sa' işaretlenince 2 sipariş kurtulur.

### 73 · Olay senaryosu · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F73 · H Analiz · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Dönem kapasitesi:** CapacityLoad.NetCapacity (geçici PlanRun) Duruş ya da kaynak ekleme olayında, geçici hesapta
- **Kapasite doluluk oranı:** Kaynak doluluk (geçici) Geçici hesapta; önce / sonra
- **Arz tarihi:** PurchaseOrderLine / WorkOrder (geçici kopya) Tedarikçi gecikmesi olayında
- **Talep seti:** SalesOrderLine (geçici kopya) İptal ya da talep değişiminde
- **Gecikme ve karşılanma:** DemandFulfillment (geçici) Her olay hesabında
- **Metrikler ve uyarılar:** PlanMetric · PlanWarning (geçici) Her olay hesabında; önce / sonra farkı
- **Asıl plan:** Çalışma PlanRun Yalnız uygulanırsa (75), yeniden hesapta

### 73 · Olay senaryosu · Olay formu
<sub>24. Ekranlar ve fonksiyonlar · F73 · H Analiz · Mockup 1/2</sub>

![73 · Olay senaryosu · Olay formu](mockups/m24f-0665-73-olay-senaryosu-olay-formu.png)

- **Olay tipleri:** Duruş, tedarikçi gecikmesi, sipariş iptali, talep değişimi, kaynak ekleme; çiplerle.
- **Duruş parametreleri:** Kaynak, etkilenen adet, dönem, tür; kapasite formülü arkada.
- **Plan korunur:** Varsayılan: yalnız etkilenen işler kayar; serbest yeniden çizelgeleme seçenek.
- **Kayıtlı olaylar:** Çalışmadaki olaylar durumlarıyla; hesaplanan, uygulanan.

### 73 · Olay senaryosu · Etki · önce / sonra
<sub>24. Ekranlar ve fonksiyonlar · F73 · H Analiz · Mockup 2/2</sub>

![73 · Olay senaryosu · Etki · önce / sonra](mockups/m24f-0666-73-olay-senaryosu-etki-once-sonra.png)

- **Kaynak şeridi:** Kapasite saat ve doluluk önce / sonra; duruş etkisi hücrede.
- **Etkilenen siparişler:** Önce / sonra tarih ve fark; etkilenmeyen satır da görünür.
- **Metrik farkı:** Zamanında teslim, geciken satır, gecikme günü, aşırı yük.
- **Zincir senaryo:** 'Ne yapılabilir' işaretlenip etki yeniden hesaplanır; sonra uygula.

### 74 · Ürün simülasyonu
<sub>24. Ekranlar ve fonksiyonlar · F74 · H Analiz · Çalışma prensibi 1/3</sub>

- Henüz ERP'de tanımlı olmayan ya da değiştirilmiş bir ürün (yeni bileşen, farklı adet, ek operasyon) sipariş olarak gelirse planın nasıl değişeceğini görmek; teklif aşamasında termin ve kapasite etkisini ana veriye dokunmadan hesaplamak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü
  - Nereden: Menü · Çalışma › 'Termin ve olaylar' · ürün simülasyonu sekmesi · Termin sorgusunda 'ürünü değiştirerek dene'
- **01:** Taslak ürün oluşturulur: mevcut ürün seçilir, ağacı ve rotası çalışma kapsamına kopyalanır; ya da boş taslak açılır.
- **02:** Ağaç ve rota düzenlenir: bileşen adedi değiştirilir, yeni bileşen eklenir (tedarik tipi ve temin süresiyle), operasyon eklenir (kaynak ve süre). Düzenlemeler yalnız bu çalışmada tutulur.
- **GIRDI**
  - Temel alınan mevcut ürün (ağaç ve rota kopyalanır) ya da boş taslak
  - Taslak düzenlemeleri: bileşen ekle / çıkar / adet, operasyon ekle / çıkar / süre / kaynak
  - Miktar, istenen tarih, proje; kısıt seçenekleri (mevcut plan korunur, yeni bileşen için satın alma öner)
  - Çalışmanın son plan hesabı
- **03:** Miktar ve istenen tarih girilir; 'Simüle et' ile geçici hesap hesaplama kanalında çalışır (72 ile aynı motor, taslak ürünle).
- **04:** Sonuç: termin, kısıtlayan (kaynak ya da yeni bileşen), kaynak doluluk önce / sonra, ek malzeme ihtiyacı ve durumu, mevcut plana göre metrik farkı.
- **05:** Taslak kaydedilir (çalışmada taslak listesi), karşılaştırmaya gönderilir ya da çalışmaya uygulanır (75): taslak ürün ve sipariş satırı çalışmaya geçici olarak girer.
- **06:** Sipariş gerçekten alınırsa ürün ERP'de tanımlanır ve veri yüklemesiyle gelir; taslak silinir ya da arşivlenir.
- **ÇIKTI**
  - Taslak ürün tanımı (çalışma kapsamında; ana veri değil)
  - Simülasyon sonucu: termin, kısıtlayan, kaynak ve malzeme etkisi, metrik farkı
  - Kayıtlı taslak; uygulanırsa geçici ürün + taslak sipariş (75)

### 74 · Ürün simülasyonu · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F74 · H Analiz · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Taslak ürün ana veriye yazılmaz; çalışma yayınlansa da taslak ürün onaylı plana 'taslak' etiketiyle girer, ERP'ye aktarılmaz (öneri).
  - Yeni bileşenin tedarikçisi yoksa temin süresi elle girilir; yoksa 'tedarikçi tanımsız' uyarısıyla satın alma planı üretilmez.
  - Rota operasyonu mevcut bir kaynağa bağlanmak zorundadır; taslak kaynak yok (kaynak ekleme olay senaryosuyla, 73).
  - Geçici hesap süre bütçesi 72 ile aynıdır.
  - Taslaklar çalışmayla birlikte silinir; kalıcı olması için yayınlanmalı ya da dışa aktarılmalıdır.
- **HATA VE ISTISNA**
  - Ağaçta döngü ya da sıfır adet: form hatası, simülasyon başlamaz.
  - Yeni bileşen için birim yok: varsayılan 'adet', uyarı.
  - Simülasyon süre bütçesini aşarsa 'yaklaşık' etiketi.
  - Temel alınan ürünün rotası eksikse taslak boş rota ile açılır, uyarı.
- **ETKISI VE TETIKLENENLER**
  - Çalışmada değişiklik yok (uygulanmadıkça).
  - Taslak listesi; plan karşılaştırma (80).
  - Uygulama (75): geçici ürün ve sipariş, değişiklik izi, yeniden hesap.
- **ÖRNEK:** A-10-X: A-10 kopyası, Kapak 4 → 6, yeni Sensör S-1 (21 gün), yeni kalibrasyon operasyonu 0,5 sa. 50 adet, istenen H50 → termin H51; kısıt S-1 temin süresi. Zamanında teslim %98,0 → %97,2.

### 74 · Ürün simülasyonu · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F74 · H Analiz · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Taslak ürün ağacı ve rotası:** Çalışma kapsamı (geçici BOM / rota) Her düzenlemede anında
- **Termin ve bölme:** DemandFulfillment (geçici PlanRun) Simülasyonda
- **Kaynak yükü ve doluluk:** CapacityLoad (geçici) Simülasyonda; yeni operasyonlar dahil
- **Ek malzeme ihtiyacı ve planlı satın alma:** Malzeme planı · PlannedSupply (geçici) Simülasyonda; yeni bileşenler için
- **Metrik farkı:** PlanMetric (geçici) Simülasyonda; mevcut plana göre
- **Asıl plan:** Çalışma PlanRun Yalnız uygulanırsa (75), yeniden hesapta

### 74 · Ürün simülasyonu · Taslak ürün
<sub>24. Ekranlar ve fonksiyonlar · F74 · H Analiz · Mockup 1/2</sub>

![74 · Ürün simülasyonu · Taslak ürün](mockups/m24f-0670-74-urun-simulasyonu-taslak-urun.png)

- **Kopyala ve düzenle:** Mevcut ürünün ağacı ve rotası kopyalanır; adet, bileşen, operasyon değiştirilir.
- **Yeni bileşen:** Tedarikçi yoksa temin süresi elle; uyarı satırda kırmızı.
- **Çalışma kapsamı:** Taslak ana veriye yazılmaz; kart başlığında yazar.
- **Taslak listesi:** Çalışmadaki taslaklar durumlarıyla; sonra tekrar açılır.

### 74 · Ürün simülasyonu · Simülasyon sonucu
<sub>24. Ekranlar ve fonksiyonlar · F74 · H Analiz · Mockup 2/2</sub>

![74 · Ürün simülasyonu · Simülasyon sonucu](mockups/m24f-0671-74-urun-simulasyonu-simulasyon-sonucu.png)

- **Termin ve kısıt:** Termin, kısıtlayan bileşen ya da kaynak, ek kapasite ihtiyacı.
- **Kaynak önce / sonra:** Yeni operasyonun yükü dahil doluluk şeridi.
- **Malzeme etkisi:** Ek ihtiyaç ve durumu; tedarikçisiz bileşen kırmızı.
- **Sonraki adım:** Teklif için termin; sipariş alınırsa ürün ERP'den gelir.

### 75 · Olayı çalışmaya uygulama
<sub>24. Ekranlar ve fonksiyonlar · F75 · H Analiz · Çalışma prensibi 1/3</sub>

- Termin sorgusu, olay senaryosu ya da ürün simülasyonu sonucunu geçici analizden çıkarıp çalışmanın gerçek değişikliği haline getirmek: taslak sipariş, geçici duruş ya da taslak ürün çalışmaya girer, değişiklik izine yazılır ve yeniden hesap başlar.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (çalışmanın sahibi)
  - Nereden: Termin sorgusu sonucu 'Sipariş olarak çalışmaya ekle' · Olay senaryosu 'Olayı çalışmaya uygula' · Ürün simülasyonu 'Çalışmaya uygula' · Kayıtlı sorgu / olay listesi
- **01:** Onay penceresi çalışmaya nelerin ekleneceğini listeler: taslak sipariş satırı, geçici duruş kaydı, taslak ürün + sipariş, ya da talep değişikliği; her biri hangi tabloya (çalışma kopyası) yazılacağıyla.
- **02:** Seçenekler: yeni kayıt diğer siparişleri kaydırabilsin (önceliğe göre tam yeniden hesap) ya da mevcut plan korunsun (kalan kapasiteye yerleşir, sorgu sonucuyla aynı); sabitle (model tarihini değiştirmesin).
- **GIRDI**
  - Geçici analiz kaydı: sorgu (#Q), olay (#E) ya da taslak ürün ve parametreleri
  - Uygulama seçenekleri: diğer siparişler kayabilsin / mevcut plan korunsun; sabitle
  - Çalışmanın mevcut değişiklik izi ve son plan hesabı
- **03:** Uygula: kayıtlar WorkspaceOverride / çalışma kopyalarına yazılır (SalesOrderLine taslak, ResourceDowntime geçici, taslak BOM / rota); değişiklik izine tek satır düşer (kaynak analiz numarasıyla).
- **04:** Yeniden hesap (46) otomatik başlar; hesaplama kanalı, ilerleme üst şeritte. Hesap bitince metrikler ve ekranlar güncellenir.
- **05:** Bildirimde 'Geri al': uygulama tek adımda geri alınır (kayıtlar çıkar, yeniden hesap tekrar başlar).
- **ÇIKTI**
  - Çalışma kopyasında yeni kayıtlar: taslak sipariş (SalesOrderLine · taslak), geçici duruş (ResourceDowntime · çalışma), taslak ürün (BOM / rota kopyası), WorkspaceOverride
  - Değişiklik izi satırı (kaynak analiz numarasıyla); yeniden hesap işi
  - Geri alma kaydı (kullanılırsa)
- **06:** Yayında geçici kayıtlar etiketiyle görünür: taslak sipariş ERP listesine girmez; geçici duruş onaylı planın kapasite varsayımı olarak yayın notuna yazılır (öneri).

### 75 · Olayı çalışmaya uygulama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F75 · H Analiz · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Uygulama yalnız çalışmanın sahibi tarafından yapılır; çalışma tek sahiplidir.
  - Taslak sipariş ve taslak ürün ERP'ye aktarılmaz; yayında 'taslak' etiketiyle kalır ve raporlarda ayrı sayılır.
  - Geçici duruş ana veri ResourceDowntime'a yazılmaz; gerçek duruş ERP ya da ana veri ekranından (12) girilir.
  - Uygulanan analiz kaydı 'uygulandı' durumuna geçer; tekrar uygulanamaz, geri alınabilir.
  - Sabit döneme giren kayıt (duruş H44) uygulanabilir ama plan o dönemde değişmez; uyarı.
- **HATA VE ISTISNA**
  - Çalışmada yeniden hesap sürüyorsa uygulama kuyruğa alınır; buton 'sırada' olur.
  - Geçici kayıt çakışıyor (aynı kaynak için iki geçici duruş): ikincisi uyarıyla birleştirilir ya da reddedilir.
  - Yeniden hesap başarısız: kayıtlar kalır, 'hesaplanamadı' uyarısı; kullanıcı geri alabilir.
  - Analiz kaydı eski veri versiyonuna aitse (çalışma yenilendi): uyarı, yine de uygulanabilir.
- **ETKISI VE TETIKLENENLER**
  - Yeniden hesap (46) başlar; CapacityLoad, DemandFulfillment, PlannedSupply, PlanWarning, PlanMetric yenilenir.
  - Değişiklik izi ve çalışma özeti.
  - Yayın (77): geçici kayıtlar etiketli; yayın öncesi kontrolde bilgi satırı.
  - Analiz kaydı durumu 'uygulandı'.
- **ÖRNEK:** Sorgu #Q-18 (A-10 · 100 · H47) uygulandı: SO-SIM-01 taslak sipariş, sabitlenmiş, öncelik 2, 'diğer siparişler kayabilsin'. Yeniden hesap 1 dk 50 sn; SO-1185/2 1 hafta kaydı. Geri al ile hepsi çıkar.

### 75 · Olayı çalışmaya uygulama · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F75 · H Analiz · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Çalışma kayıtları:** WorkspaceOverride · taslak SalesOrderLine · geçici ResourceDowntime Uygulamada anında
- **Dönem kapasitesi:** CapacityLoad.NetCapacity Geçici duruş uygulandıysa, yeniden hesapta
- **Kapasite doluluk ve yük:** CapacityLoad.Load · Kaynak doluluk Yeniden hesapta
- **Talep karşılanma ve gecikme:** DemandFulfillment · Pegging Yeniden hesapta; taslak sipariş dahil
- **Tedarik planı kayıtları ve öneriler:** PlannedSupply · SupplyRecommendation Yeniden hesapta
- **Uyarılar ve metrikler:** PlanWarning · PlanMetric Yeniden hesapta
- **Değişiklik izi ve sayaç:** Workspace · çalışma özeti Uygulamada anında

### 75 · Olayı çalışmaya uygulama · Onay penceresi
<sub>24. Ekranlar ve fonksiyonlar · F75 · H Analiz · Mockup 1/2</sub>

![75 · Olayı çalışmaya uygulama · Onay penceresi](mockups/m24f-0675-75-olayi-calismaya-uygulama-onay-penceresi.png)

- **Ne eklenecek:** Taslak sipariş ve nereye yazılacağı; sorgu notu değişiklik izine.
- **İki yerleşim seçeneği:** Diğer siparişler kayabilsin ya da mevcut plan korunsun; farkı yazar.
- **Sabitleme:** Taslak siparişi sabitle: model tarihini değiştirmez.
- **Sonuç bilgisi:** Değişiklik izi, yeniden hesap süresi, geri alma ve yayın etiketi.

### 75 · Olayı çalışmaya uygulama · Uygulandı · yeniden hesap
<sub>24. Ekranlar ve fonksiyonlar · F75 · H Analiz · Mockup 2/2</sub>

![75 · Olayı çalışmaya uygulama · Uygulandı · yeniden hesap](mockups/m24f-0676-75-olayi-calismaya-uygulama-uygulandi-yeniden-hesap.png)

- **Değişiklik izi:** Yeni satır: taslak sipariş, sabitleme işareti, hesaplanıyor durumu, geri al.
- **Yeniden hesap şeridi:** Hesaplama kanalında ilerleme; metrikler hesap bitince dolar.
- **Geçici kayıtlar:** Çalışmadaki taslak ve geçici kayıtlar sağda listelenir.
- **Bildirimde geri al:** Tek adımda geri alma; kayıtlar çıkar, hesap yenilenir.

### I · Yayın
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **76 · Yayın öncesi kontrol:** Çalışmayı onaylı plan yapmadan önce veri yaşı, daha yeni veri, çakışan yayın, bekleyen karar, kritik uyarı ve hesap güncelliğini otomatik kontrol etmek; engelleri kapatmak, uyarıları görünür kılmak ve kontrol sonucunu yayın kaydına yazmak.
- **77 · Onaylı plan yayınlama:** Bir çalışmanın son plan hesabını, kararlarıyla birlikte dondurup onaylı plan versiyonu yapmak; veri versiyonunu sabitlemek, çalışmayı salt okunur hale getirmek ve istenirse yeni planı varsayılan ilan etmek. Onaylı plan yalnız çalışmadan yayınlanır.
- **78 · Varsayılan yap:** Birden fazla onaylı plan arasında raporların, uyarı listesinin ve End user görünümünün kaynağı olan 'varsayılan' planı belirlemek; yayın sırasında ya da sonradan, geri alınabilir şekilde.
- **79 · Yayın notu:** Her onaylı plana, neden ve hangi varsayımlarla yayınlandığını anlatan kısa bir not eklemek; notun planla birlikte saklanmasını ve listede, rapor kapağında ve ana sayfada görünmesini sağlamak.
- **80 · Plan karşılaştırma:** İki planı (onaylı plan, gece senaryosu ya da çalışma) metrik, sipariş, kaynak ve öneri düzeyinde yan yana karşılaştırmak; yayın kararı, çakışma değerlendirmesi ve 'ne değişti' sorusu için tek görünüm.
- **81 · Onaylı plan saklama:** Yayınlanmış her planı, bağlı plan çıktılarını, kararları, değişiklik izini ve veri versiyonunu kalıcı olarak saklamak; gece temizliğinin yalnız senaryoları ve yayınlanmamış çalışmaları silmesini garanti etmek.

### 76 · Yayın öncesi kontrol
<sub>24. Ekranlar ve fonksiyonlar · F76 · I Yayın · Çalışma prensibi 1/2</sub>

- Çalışmayı onaylı plan yapmadan önce veri yaşı, daha yeni veri, çakışan yayın, bekleyen karar, kritik uyarı ve hesap güncelliğini otomatik kontrol etmek; engelleri kapatmak, uyarıları görünür kılmak ve kontrol sonucunu yayın kaydına yazmak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (Yayın ekranı açılınca ve her değişiklikte otomatik) · görüntüleme: Key user ve üstü
  - Nereden: Menü · Çalışma › 'Yayın' · Çalışma özeti 'Yayına hazırla' · yayın onay penceresinden önce
- **01:** Yayın ekranı açılınca kontroller çalışır; her çalışma değişikliğinde ve yeniden hesap bitince yenilenir (anlık).
- **02:** Veri yaşı: çalışmanın veri versiyonunun yaşı; eşik (öneri 36 saat) aşılırsa uyarı. Daha yeni veri: çalışmanın versiyonundan sonra yükleme varsa uyarı, hangi varlıklar olduğu yazılır.
- **GIRDI**
  - Workspace: açılış zamanı, veri versiyonu, son değişiklik ve son hesap zamanı
  - DataVersion listesi (daha yeni versiyon var mı), PlanVersion listesi (çalışma açıldıktan sonra yayın var mı)
  - Öneri kararları (bekleyen sayısı), PlanWarning (kritik), geçici kayıtlar
  - Kontrol tanımları: hangisi engel, hangisi uyarı (System owner ayarı)
- **03:** Çakışan yayın: çalışma açıldıktan sonra başka onaylı plan yayınlandıysa 'çakışma' uyarısı; karşılaştırma bağlantısı verilir (çakışma kuralları açık konu).
- **04:** Bekleyen karar: kararsız tedarik planı ve arz önerisi sayısı. Kritik uyarı: plan hesabındaki kritik PlanWarning sayısı.
- **05:** Hesap güncelliği: son değişiklikten sonra yeniden hesap yoksa 'engel'; yayın butonu kapanır, 'Yeniden hesapla' önerilir.
- **06:** Geçici kayıtlar (taslak sipariş, geçici duruş) bilgi olarak listelenir; yayın notuna otomatik eklenir.
- **ÇIKTI**
  - Kontrol listesi: engel / uyarı / tamam / bilgi ve açıklamalar
  - Yayın butonunun durumu; yayın kaydına eklenecek kontrol özeti
  - Bağlantılar: yeniden hesapla, karşılaştır, öneriler, uyarılar
- **07:** Sonuç: engel varsa yayın kapalı; yalnız uyarı varsa yayınlanabilir, uyarılar yayın kaydına yazılır (kim, hangi uyarıyla yayınladı).

### 76 · Yayın öncesi kontrol · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F76 · I Yayın · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Hesap güncelliği her zaman engeldir; diğer kontrollerin engel mi uyarı mı olduğu System owner ayarıdır (öneri: daha yeni veri ve çakışma uyarı, kritik uyarı eşiği > 3 ise engel).
  - Kontroller yalnız okur; çalışmayı değiştirmez.
  - Çakışan yayın kuralı taslaktır: Faz 1'de 'son yayınlanan geçerli' + karşılaştırma uyarısı; kilit / birleştirme yok (açık konu).
  - End user yayın ekranını görmez; Key user ve üstü yayınlar.
  - Kontrol sonucu yayın kaydının parçasıdır; sonradan 'hangi uyarıyla yayınlandı' sorusuna cevap verir.
- **HATA VE ISTISNA**
  - Kontrol çalışmazsa (hata): yayın güvenli tarafta kapalı kalır, 'kontroller alınamadı, tekrar dene'.
  - Yeniden hesap sürerken: hesap güncelliği 'bekleniyor', yayın kapalı.
  - Çalışma başka kullanıcınınsa: ekran salt okunur, yayın yok (çalışma tek sahipli).
  - Daha yeni veri çok fazla değişiklik içeriyorsa (> %20 sipariş): öneri 'çalışmayı yeni veriyle yenile' (sonraki faz).
- **ETKISI VE TETIKLENENLER**
  - Yayın butonu açılır / kapanır.
  - Yayın kaydına kontrol özeti (77).
  - Bağlantılarla öneriler, uyarılar, karşılaştırma ekranlarına geçiş.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; kontroller okuma kontrolüdür. Hesap güncelliği engeli kullanıcıyı yeniden hesaba (46) yönlendirir; o hesap sonrası kontroller kendiliğinden yenilenir.
- **ÖRNEK:** Çalışma 09:00'da v231 ile açıldı; 14:41'de v232 (kısmi) yüklendi → 'daha yeni veri' uyarısı. Mert 10:05'te v14'ü yayınladı → 'çakışma' uyarısı. 15:52 değişiklik, 15:20 hesap → engel; yeniden hesap sonrası engel kalkar.
- **AÇIK KONU:** Çakışma kuralları taslak: çalışma açıldıktan sonra başka yayın olunca ne olmalı? Faz 1 önerisi: son yayın geçerli, karşılaştırma uyarısı zorunlu; sabitleme yok.

### 76 · Yayın öncesi kontrol · Engel var
<sub>24. Ekranlar ve fonksiyonlar · F76 · I Yayın · Mockup 1/2</sub>

![76 · Yayın öncesi kontrol · Engel var](mockups/m24f-0680-76-yayin-oncesi-kontrol-engel-var.png)

- **Kontrol listesi:** Engel, uyarı, tamam, bilgi; her satırda açıklama ve zaman.
- **Engel yayını kapatır:** Hesap güncel değil: yayın butonu pasif, 'Yeniden hesapla' birincil.
- **Uyarılar bilgilendirir:** Daha yeni veri, çakışan yayın, bekleyen karar; yayına izin verir.
- **Fark özeti:** Onaylı plana göre fark aynı ekranda; karar için bağlam.

### 76 · Yayın öncesi kontrol · Engel kalktı
<sub>24. Ekranlar ve fonksiyonlar · F76 · I Yayın · Mockup 2/2</sub>

![76 · Yayın öncesi kontrol · Engel kalktı](mockups/m24f-0681-76-yayin-oncesi-kontrol-engel-kalkti.png)

- **Otomatik yenileme:** Yeniden hesap bitince kontroller yeniden çalışır; bildirim.
- **Yayın açıldı:** Engel yok; 3 uyarı yayın kaydına yazılacak.
- **Çakışma notu:** Mert'in yayını üzerine yazılacağı sarı kutuda; karşılaştırma önerilir.
- **Varsayılan yap:** Yayın penceresinden önce seçenek burada görünür.

### 77 · Onaylı plan yayınlama
<sub>24. Ekranlar ve fonksiyonlar · F77 · I Yayın · Çalışma prensibi 1/3</sub>

- Bir çalışmanın son plan hesabını, kararlarıyla birlikte dondurup onaylı plan versiyonu yapmak; veri versiyonunu sabitlemek, çalışmayı salt okunur hale getirmek ve istenirse yeni planı varsayılan ilan etmek. Onaylı plan yalnız çalışmadan yayınlanır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (çalışmanın sahibi) · End user yayınlayamaz
  - Nereden: Yayın ekranı 'Yayınla' · Çalışma özeti 'Yayına hazırla' → Yayın
- **01:** Onay penceresi: çalışma, veri versiyonu, yeni plan numarası, hesap zamanı, yayın notu, varsayılan seçimi ve yayın kaydına girecek uyarılar gösterilir.
- **02:** 'Yayınla' ile yayın atomik işlem olarak başlar: önce kontroller yeniden çalıştırılır (bu arada başka yayın olduysa durdurulur ve yeni çakışma gösterilir).
- **GIRDI**
  - Çalışma ve güncel plan hesabı (PlanRun): tedarik planı kayıtları, arz önerileri, DemandFulfillment, CapacityLoad, Pegging, PlanWarning, PlanMetric
  - Öneri kararları, sabitlenmiş değerler, geçici kayıtlar, WorkspaceOverride
  - Yayın öncesi kontrol sonucu (76); yayın notu (79); 'varsayılan yap' seçimi (78)
  - Çakışma kuralı (taslak) ve mevcut PlanVersion listesi
- **03:** PlanRun kopyalanıp dondurulur: tüm plan çıktıları ve kararlar PlanVersion'a bağlanır; çalışma kopyasındaki sabitlenmiş değerler ve geçici kayıtlar planın varsayımı olarak kaydedilir.
- **04:** DataVersion sabitlenir (IsPinned); 'varsayılan yap' seçildiyse yeni PlanVersion IsCurrent olur, önceki varsayılan 'önceki' durumuna düşer.
- **05:** Çalışma 'yayınlandı' durumuna geçer ve salt okunur kalır; raporlar, uyarı listesi ve End user görünümü varsayılan plana bağlanır.
- **06:** Yayın kaydı yazılır: kim, ne zaman, hangi uyarılarla, hangi veri versiyonuyla, kontrol özeti; denetim izi.
- **ÇIKTI**
  - PlanVersion (v15) ve dondurulmuş plan çıktıları; DataVersion sabit
  - Yayın kaydı (kontrol özeti, uyarılar, not, kim, zaman); denetim izi
  - Çalışma durumu 'yayınlandı'; varsayılan plan değişimi (seçildiyse)
- **07:** Bildirim ve sonraki adımlar: ERP işlem listesi (69), yayın notu düzenleme (79), karşılaştırma (80), yeni çalışma.

### 77 · Onaylı plan yayınlama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F77 · I Yayın · Çalışma prensibi 2/3</sub>

- **KURALLAR VE SINIRLAR**
  - Onaylı plan yalnız çalışmadan yayınlanır; senaryo doğrudan yayınlanmaz.
  - Yayın atomiktir: aynı anda iki yayın olmaz; ikinci istek kontrolleri yeniden alır ve çakışmayı gösterir.
  - Çakışma kuralı taslak: son yayınlanan geçerli; önceki yayın silinmez, 'önceki' olarak kalır (açık konu).
  - Yayınlanan çalışma değiştirilemez; devam etmek için senaryodan yeni çalışma açılır (öneri: 'bu plandan çalışma aç' kısayolu).
  - Onaylı plan ve bağlı veri versiyonu hiç silinmez (81).
- **HATA VE ISTISNA**
  - Yayın sırasında veritabanı hatası: işlem geri alınır, önceki onaylı plan ve varsayılan değişmez; bildirim ve Sistem sağlığı kaydı.
  - Yayın sırasında yeni çakışma (başka kullanıcı yayınladı): durdurulur, fark gösterilir; 'yine de yayınla' ile devam edilebilir.
  - Kontroller engel verirse (hesap eskidi): yayın başlamaz.
  - Çalışma sahibi değilse: buton görünmez.
- **ETKISI VE TETIKLENENLER**
  - Varsayılan plan değişir (78); raporlar (21), uyarı iş listesi (20) ve ana sayfa yeni plana bağlanır.
  - End user görünümü v15 olur.
  - ERP işlem listesi dışa aktarılabilir (69).
  - Çalışma salt okunur; gece temizliğinde silinmez (yayınlandı).
- **ÖRNEK:** Cavide 16:04'te v15'i yayınladı: hesap 15:58, v231 sabit, varsayılan; uyarılar: daha yeni veri (v232), çakışan yayın (v14 Mert 10:05), 3 bekleyen karar. Çalışma salt okunur; ERP listesi indirildi.
- **AÇIK KONU:** Çakışma kuralları: iki Key user aynı gün yayınlarsa 'son yayın geçerli' yeterli mi, yoksa yayın kilidi ya da onay akışı mı gerekir?

### 77 · Onaylı plan yayınlama · yeniden hesaplanacak alanlar
<sub>24. Ekranlar ve fonksiyonlar · F77 · I Yayın · Çalışma prensibi 3/3</sub>

- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Onaylı plan versiyonu:** PlanVersion · IsCurrent Yayında; 'varsayılan yap' ile anında
- **Dondurulmuş plan çıktıları:** PlannedSupply, SupplyRecommendation, DemandFulfillment, CapacityLoad, Pegging, PlanWarning, PlanMetric (PlanVersion'a bağlı kopya) Yayında bir kerede
- **Veri versiyonu sabitleme:** DataVersion.IsPinned Yayında
- **Çalışma durumu:** Workspace.Status Yayında; salt okunur
- **Raporların kaynağı:** Raporlar (21) · varsayılan plan Varsayılan değiştiyse anında
- **Uyarı listesi bağlamı:** Uyarı iş listesi (20) · PlanWarning Varsayılan plana göre yeniden listelenir; notlar ve atamalar korunur
- **Ana sayfa 'dünden bugüne':** Ana sayfa Ertesi sabah; onaylı plan karşılaştırması v15'e göre
- **Yayın kaydı ve denetim izi:** AuditLog · yayın kaydı Yayında

### 77 · Onaylı plan yayınlama · Onay penceresi
<sub>24. Ekranlar ve fonksiyonlar · F77 · I Yayın · Mockup 1/3</sub>

![77 · Onaylı plan yayınlama · Onay penceresi](mockups/m24f-0685-77-onayli-plan-yayinlama-onay-penceresi.png)

- **Ne yayınlanıyor:** Çalışma, veri versiyonu, yeni plan no, hesap zamanı tek bakışta.
- **Not ve varsayılan:** Yayın notu zorunlu alan gibi öne çıkar; varsayılan yap işaretli.
- **Uyarılar kayda girer:** Hangi uyarılarla yayınlandığı pencerede çiplerle; sonra sorulmaz.
- **Sonuç bilgisi:** Çalışma salt okunur olur; ERP listesi ayrı adım.

### 77 · Onaylı plan yayınlama · Yeni çakışma
<sub>24. Ekranlar ve fonksiyonlar · F77 · I Yayın · Mockup 2/3</sub>

![77 · Onaylı plan yayınlama · Yeni çakışma](mockups/m24f-0686-77-onayli-plan-yayinlama-yeni-cakisma.png)

- **Atomik kontrol:** Yayın anında kontroller yeniden alınır; başka yayın olduysa durur.
- **Fark gösterilir:** Diğer kullanıcının planıyla bu çalışma yan yana.
- **Taslak kural:** Son yayınlanan geçerli; görüşme önerisi sarı kutuda.
- **Tehlikeli devam:** Yine de yayınla kiremit renkte; varsayılan aksiyon karşılaştırmadır.

### 77 · Onaylı plan yayınlama · Yayınlandı
<sub>24. Ekranlar ve fonksiyonlar · F77 · I Yayın · Mockup 3/3</sub>

![77 · Onaylı plan yayınlama · Yayınlandı](mockups/m24f-0687-77-onayli-plan-yayinlama-yayinlandi.png)

- **Yayın kaydı:** Adım adım ne yapıldı: dondurma, sabitleme, varsayılan, salt okunur.
- **Onaylı plan listesi:** v15 varsayılan, v14 önceki; hepsi saklanır.
- **Sonraki adımlar:** ERP listesi, not düzenleme, karşılaştırma, yeni çalışma.
- **Bildirim:** Raporlar, uyarılar ve End user görünümünün v15'e geçtiği yazar.

### 78 · Varsayılan yap
<sub>24. Ekranlar ve fonksiyonlar · F78 · I Yayın · Çalışma prensibi 1/2</sub>

- Birden fazla onaylı plan arasında raporların, uyarı listesinin ve End user görünümünün kaynağı olan 'varsayılan' planı belirlemek; yayın sırasında ya da sonradan, geri alınabilir şekilde.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Yayın sırasında: Key user ve üstü · sonradan değiştirme: Admin ve üstü (öneri)
  - Nereden: Yayın onay penceresi 'Varsayılan yap' · Onaylı planlar listesi satır menüsü · Raporlar ekranı plan seçicisi
- **01:** Yayında: 'Varsayılan yap' işaretliyse yeni PlanVersion IsCurrent olur, önceki varsayılan 'önceki'ye düşer (77 içinde atomik).
- **02:** Sonradan: onaylı planlar listesinde satır menüsünden 'Varsayılan yap'; onay penceresi şu anki ve yeni varsayılanı, etkileri ve neden alanını gösterir.
- **GIRDI**
  - PlanVersion listesi (IsCurrent, yayınlayan, zaman, veri versiyonu, not)
  - Hedef plan ve neden (sonradan değiştirmede zorunlu, öneri)
  - Varsayılana bağlı tüketiciler: raporlar, uyarı iş listesi, ana sayfa, End user görünümü, ERP işlem listesi
- **03:** Onayla: IsCurrent tek bir planda olacak şekilde değiştirilir (aynı anda tek geçerli); denetim izine neden ve kullanıcı yazılır.
- **04:** Tüketiciler yeni varsayılana bağlanır: raporlar, uyarı iş listesi (notlar ve atamalar korunur, uyarılar yeni plana göre yeniden listelenir), ana sayfa, End user görünümü, ERP işlem listesi.
- **05:** Çalışması açık kullanıcılara bildirim: 'varsayılan plan v14 oldu' (çalışmalar etkilenmez; onlar senaryoya bağlı).
- **ÇIKTI**
  - PlanVersion.IsCurrent değişimi; denetim izi (neden, kim, zaman)
  - Tüketicilerin yeni plana bağlanması; bildirim
  - Onaylı planlar listesinde durum etiketleri
- **06:** Geri alma: eski plan tekrar varsayılan yapılabilir; hiçbir plan silinmez.

### 78 · Varsayılan yap · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F78 · I Yayın · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Aynı anda tek varsayılan plan vardır.
  - Varsayılan değiştirmek planları değiştirmez ve silmez; yalnız 'hangi plan görünür' sorusunu cevaplar.
  - Yayınsız (çalışma) plan varsayılan yapılamaz; önce yayınlanmalıdır.
  - Uyarı iş listesindeki notlar ve atamalar plan değişiminde korunur; kapanmış uyarı yeni planda tekrar görünürse yeniden açılır (uyarıyla).
  - Sonradan değiştirme yetkisi Admin ve üstü (öneri); yayın sırasında Key user seçebilir.
- **HATA VE ISTISNA**
  - Hedef plan zaten varsayılan: menü seçeneği pasif.
  - Değişim sırasında rapor üretimi sürüyorsa: rapor eski plandan tamamlanır, sonraki rapor yeni plandan; bildirimde yazar.
  - Veritabanı hatası: değişim geri alınır, eski varsayılan kalır.
  - Hedef planın veri versiyonu sıkıştırılmışsa (81): raporlar özet verir, detay kısıtlı; uyarı.
- **ETKISI VE TETIKLENENLER**
  - Raporlar (21), uyarı iş listesi (20), ana sayfa (82) ve End user görünümü yeni plana geçer.
  - ERP işlem listesi (69) yeni planın kararlarından.
  - Bildirim: açık çalışması olan ve Admin kullanıcılara.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Varsayılan plan işareti:** PlanVersion.IsCurrent Onayda anında; tek plan
- **Raporların kaynağı:** Raporlar (21) Anında; sonraki rapor yeni plandan
- **Uyarı iş listesi:** Uyarı iş listesi (20) · PlanWarning Anında yeniden listelenir; not ve atamalar korunur
- **End user görünümü:** Onaylı plan salt okunur ekranlar Anında
- **Ana sayfa karşılaştırması:** Ana sayfa (82) Ertesi sabah, yeni varsayılana göre
- **ERP işlem listesi:** Dışa aktarma (69) Sonraki dışa aktarımda
- **ÖRNEK:** Fazla mesai onayı alınamayınca Admin v15 yerine v14'ü (fason planı) varsayılan yaptı; neden yazıldı. Raporlar ve End user v14'e döndü; v15 'önceki' olarak kaldı, iki gün sonra tekrar varsayılan yapıldı.

### 78 · Varsayılan yap · Satır menüsü
<sub>24. Ekranlar ve fonksiyonlar · F78 · I Yayın · Mockup 1/2</sub>

![78 · Varsayılan yap · Satır menüsü](mockups/m24f-0690-78-varsayilan-yap-satir-menusu.png)

- **Onaylı planlar listesi:** Plan, yayınlayan, zaman, veri, not, durum; varsayılan yeşil.
- **Menü:** Varsayılan yap, karşılaştır, notu düzenle, raporları bu plandan aç.
- **Sil yok:** Onaylı plan silinmez; seçenek pasif ve açıklamalı.
- **Bu plandan çalışma aç:** Öneri: onaylı plandan yeni çalışma kısayolu.

### 78 · Varsayılan yap · Onay ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F78 · I Yayın · Mockup 2/2</sub>

![78 · Varsayılan yap · Onay ve etkiler](mockups/m24f-0691-78-varsayilan-yap-onay-ve-etkiler.png)

- **Şu anki → yeni:** İki plan yan yana; kim, ne zaman.
- **Etkiler listesi:** Raporlar, uyarılar, ana sayfa, ERP listesi; kullanıcı ne değişeceğini bilir.
- **Neden zorunlu:** Sonradan değiştirmede neden; denetim izine gider.
- **Geri alınabilir:** Planlar silinmez; eski plan tekrar varsayılan yapılabilir.

### 79 · Yayın notu
<sub>24. Ekranlar ve fonksiyonlar · F79 · I Yayın · Çalışma prensibi 1/2</sub>

- Her onaylı plana, neden ve hangi varsayımlarla yayınlandığını anlatan kısa bir not eklemek; notun planla birlikte saklanmasını ve listede, rapor kapağında ve ana sayfada görünmesini sağlamak.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Yayında: Key user ve üstü (çalışma sahibi) · sonradan düzenleme: Admin ve üstü · görüntüleme: herkes (End user dahil)
  - Nereden: Yayın onay penceresi (77) · Onaylı planlar listesi satır menüsü 'Yayın notunu düzenle' · Rapor kapağı
- **01:** Yayın penceresinde başlık ve not alanı açılır; sistem değişiklik izinden, geçici kayıtlardan ve kontrol uyarılarından otomatik özet önerir, tek tıkla nota eklenir.
- **02:** Kullanıcı neden ve varsayımları yazar (ör. bekleyen onay, tedarikçi teyidi); etiket ekler.
- **03:** Not yayın kaydıyla birlikte PlanVersion'a bağlı saklanır; boş bırakılırsa otomatik özet not olarak kaydedilir (parametre: not zorunlu mu, öneri evet).
- **GIRDI**
  - Başlık ve serbest metin; etiketler (isteğe bağlı)
  - Otomatik özet: kaynak senaryo, değişiklik listesi, varsayımlar (geçici kayıtlar), yayın uyarıları
  - Düzenleme geçmişi (önceki sürümler)
- **04:** Not onaylı planlar listesinde, rapor kapağında, ana sayfa 'onaylı plan' kartında ve End user görünümünde gösterilir.
- **05:** Sonradan düzenleme: Admin ve üstü; her düzenleme geçmişe eklenir (kim, ne zaman, önceki metin); yayın anındaki not değişmez olarak kalır.
- **06:** Notlar arama ile bulunur (başlık, etiket, metin).
- **ÇIKTI**
  - Yayın notu (başlık, metin, etiketler) PlanVersion'a bağlı
  - Düzenleme geçmişi; denetim izi
  - Rapor kapağı ve liste metinleri

### 79 · Yayın notu · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F79 · I Yayın · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Yayın anındaki not değiştirilemez; düzenleme yeni sürüm olarak eklenir, ikisi de görünür.
  - Not zorunluluğu parametredir (öneri: zorunlu, en az başlık).
  - Otomatik özet değiştirilebilir; kaynak verisi (değişiklik izi) ayrıca saklandığı için not özetle çelişse de iz bozulmaz.
  - End user notu görür ama düzenleyemez.
- **HATA VE ISTISNA**
  - Not kaydedilemezse yayın yine tamamlanır; not 'kaydedilemedi' uyarısıyla sonradan eklenir (yayın nota bağlı değildir).
  - Çok uzun not (> 4.000 karakter): kısaltma uyarısı.
  - Düzenleme çakışması (iki Admin aynı anda): ikinci kaydeden uyarı alır, önceki metin gösterilir.
- **ETKISI VE TETIKLENENLER**
  - Onaylı planlar listesi, rapor kapağı, ana sayfa ve End user görünümü metni güncellenir.
  - Denetim izi: düzenleme kaydı.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; not metin alanıdır, plan hesabını etkilemez.
- **ÖRNEK:** v15 notu: 'Fazla mesai ile SO-1182 öne alındı. 40 sa fazla mesai onayı bekleniyor; alınamazsa v14 planına dönülür. PO-7781 teyidi Mekan Rulman'dan.' Otomatik özet eklendi; etiketler: fazla mesai, SO-1182.

### 79 · Yayın notu · Not editörü
<sub>24. Ekranlar ve fonksiyonlar · F79 · I Yayın · Mockup 1/1</sub>

![79 · Yayın notu · Not editörü](mockups/m24f-0694-79-yayin-notu-not-editoru.png)

- **Başlık ve metin:** Kısa başlık listede, metin rapor kapağında; imleç metinde.
- **Otomatik özet:** Değişiklikler, varsayımlar ve uyarılar sistemden; tek tıkla eklenir.
- **Etiketler:** Arama ve filtre için; serbest etiket.
- **Düzenleme kuralı:** Yayın sonrası Admin düzenler; geçmiş tutulur; bilgi kutusunda yazar.

### 80 · Plan karşılaştırma
<sub>24. Ekranlar ve fonksiyonlar · F80 · I Yayın · Çalışma prensibi 1/2</sub>

- İki planı (onaylı plan, gece senaryosu ya da çalışma) metrik, sipariş, kaynak ve öneri düzeyinde yan yana karşılaştırmak; yayın kararı, çakışma değerlendirmesi ve 'ne değişti' sorusu için tek görünüm.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü · End user yalnız onaylı planlar arası karşılaştırmayı raporda görür
  - Nereden: Yayın ekranı 'Karşılaştır' · Senaryolar ekranı 'yan yana' · Onaylı planlar listesi · Termin / olay sonucu 'senaryo olarak karşılaştır'
- **01:** A ve B seçilir (varsayılan: mevcut varsayılan plan ↔ açık çalışma). Farklı veri versiyonlarıysa uyarı: fark hem plan hem veri kaynaklı olabilir.
- **02:** Metrik farkı tablosu: zamanında teslim, gecikme, fazla mesai, fason, doluluk, stok, öneri sayısı; B'nin daha iyi olduğu değerler yeşil, kötü kırmızı (yön metriğe göre).
- **03:** Kırılım kartı 'sadece değişenler': sipariş tarihleri, kaynak-hafta dolulukları, tedarik planı kayıtları, arz önerileri; her satırda değişen sayısı ve örnek.
- **GIRDI**
  - A ve B kaynakları: PlanVersion, Scenario ya da Workspace plan hesabı (PlanRun)
  - PlanMetric, DemandFulfillment, CapacityLoad, PlannedSupply, SupplyRecommendation (her iki PlanRun)
  - Kapsam: tüm ufuk ya da dönem aralığı; filtre: proje, müşteri, kaynak grubu
- **04:** Detay görünümleri: sipariş bazında (talep, A tarihi, B tarihi, fark, B'nin nedeni), kaynak bazında (A / B doluluk şeridi), öneri bazında (yalnız A'da, yalnız B'de, miktarı değişen).
- **05:** Filtreler: sadece değişenler, kötüleşenler, proje, müşteri; sıralama farka göre.
- **06:** Excel'e aktarım (metrik + seçilen kırılım); karşılaştırma bağlantısı yayın kaydına eklenebilir.
- **ÇIKTI**
  - Metrik farkı tablosu; kırılım özeti
  - Sipariş / kaynak / öneri detay farkları
  - Excel çıktısı; yayın kaydına bağlantı (isteğe bağlı)

### 80 · Plan karşılaştırma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F80 · I Yayın · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Karşılaştırma yalnız okur; iki planı da değiştirmez.
  - Metrik yönleri tanımlıdır (zamanında teslim ↑ iyi, fazla mesai ↓ iyi); renk yalnız bilgi, 'daha iyi' kararı kullanıcıya aittir.
  - Senaryo gece silinince karşılaştırma yapılamaz; PlanMetric özeti kısa süre kalır (metrik düzeyinde karşılaştırma mümkün, detay değil).
  - Farklı veri versiyonlu planlar karşılaştırılabilir; uyarı sürekli görünür.
  - End user yalnız onaylı plan ↔ onaylı plan karşılaştırmasını görür.
- **HATA VE ISTISNA**
  - B hesaplanmamış (çalışmada hesap yok): 'önce yeniden hesapla'.
  - Çok büyük fark seti (> 10.000 satır): kırılım özeti gösterilir, detay Excel'e.
  - Silinmiş senaryo seçildi: yalnız metrik karşılaştırması, detay pasif.
  - Aynı plan iki kez seçildi: uyarı, fark sıfır.
- **ETKISI VE TETIKLENENLER**
  - Yok; salt okunur.
  - Yayın kaydına bağlantı (isteğe bağlı).
  - Excel dışa aktarımı ize yazılır.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Farklar iki PlanRun çıktısından anlık hesaplanır; çalışma tarafı yeniden hesaplanınca karşılaştırma kendiliğinden yenilenir.
- **ÖRNEK:** A: v14 (fason) ↔ B: çalışma (fazla mesai): zamanında teslim %96,3 → %98,0, fazla mesai 0 → 224 sa, fason 620 → 0. Sipariş detayında 7 değişen, 1 kötüleşen (SO-1203/1 +1 hafta, taslak sipariş kapasiteyi aldı).

### 80 · Plan karşılaştırma · Metrik ve kırılım
<sub>24. Ekranlar ve fonksiyonlar · F80 · I Yayın · Mockup 1/2</sub>

![80 · Plan karşılaştırma · Metrik ve kırılım](mockups/m24f-0697-80-plan-karsilastirma-metrik-ve-kirilim.png)

- **A ↔ B seçici:** Onaylı plan, senaryo ya da çalışma; aynı veri versiyonu bilgisi sağda.
- **Metrik yönü:** Yeşil B daha iyi; renk bilgi, karar kullanıcıda.
- **Sadece değişenler:** Sipariş, kaynak, öneri kırılımında değişen sayısı ve örnek.
- **Detaya iniş:** Sipariş ya da kaynak detayına tek tıkla; Excel.

### 80 · Plan karşılaştırma · Sipariş detayı
<sub>24. Ekranlar ve fonksiyonlar · F80 · I Yayın · Mockup 2/2</sub>

![80 · Plan karşılaştırma · Sipariş detayı](mockups/m24f-0698-80-plan-karsilastirma-siparis-detayi.png)

- **Satır bazında fark:** Talep, A tarihi, B tarihi, fark; kötüleşen kırmızı.
- **Neden sütunu:** B planının gecikme nedeni şablonu (71) satırda.
- **Filtre çipleri:** Sadece değişenler, kötüleşenler, proje.
- **Geri dönüş:** Metriklere dön; bağlam korunur.

### 81 · Onaylı plan saklama
<sub>24. Ekranlar ve fonksiyonlar · F81 · I Yayın · Çalışma prensibi 1/2</sub>

- Yayınlanmış her planı, bağlı plan çıktılarını, kararları, değişiklik izini ve veri versiyonunu kalıcı olarak saklamak; gece temizliğinin yalnız senaryoları ve yayınlanmamış çalışmaları silmesini garanti etmek.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (yayında ve gece temizliğinde otomatik) · saklama ayarı: System owner · görüntüleme: herkes (End user dahil)
  - Nereden: Yayın (77) içinde otomatik · Gece akışı senaryo silme işi · Onaylı planlar listesi · Sistem sağlığı disk metriği
- **01:** Yayında PlanRun kopyası PlanVersion'a bağlanır; plan çıktıları (tedarik planı, öneri, karşılanma, kapasite yükü, pegging, uyarı, metrik) 'onaylı' olarak işaretlenir ve silme kapsamından çıkar.
- **02:** DataVersion sabitlenir (IsPinned); versiyon sıkıştırma işi (07) sabit versiyonları atlar.
- **GIRDI**
  - PlanVersion ve bağlı PlanRun çıktıları; Workspace (yayınlanmış) ve değişiklik izi; DataVersion (sabit)
  - Gece temizliği kuralı: silinecek Scenario ve yayınlanmamış Workspace kayıtları
  - Saklama ayarları (SystemSetting): arşivleme süresi (öneri 2 yıl), PlanMetric özet süresi (öneri 30 gün)
- **03:** Yayınlanmış çalışma salt okunur saklanır: kararlar, sabitlenmiş değerler, geçici kayıtlar ve değişiklik izi planın açıklaması olarak kalır.
- **04:** Gece akışında senaryo silme işi: Scenario ve bağlı PlanRun'lar silinir (PlanMetric özeti 30 gün kalır); yayınlanmamış Workspace'ler silinir; onaylı planlara bağlı hiçbir kayıt silinmez (kısıtla korunur).
- **05:** Arşivleme (öneri): 2 yıldan eski planların satır düzeyi çıktıları özet bilgiye indirgenir; metrikler, not ve yayın kaydı kalır.
- **ÇIKTI**
  - Kalıcı onaylı plan kaydı ve çıktıları; sabit veri versiyonu
  - Gece temizliği logu (silinen senaryo ve çalışma sayısı)
  - Onaylı planlar listesi; disk metrikleri
- **06:** Sistem sağlığında planların disk kullanımı ve sabit veri versiyonu sayısı izlenir.

### 81 · Onaylı plan saklama · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F81 · I Yayın · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Onaylı plan hiçbir kullanıcı tarafından silinemez (System owner dahil; arşivleme özet bırakır).
  - Yayınlanmamış çalışma, kaynak senaryo silinince gider; kullanıcı yayınlamadıysa kaybolur (uyarı akşam bildirimiyle, öneri).
  - Senaryo silinse de o senaryodan yayınlanmış plan bağımsız saklanır (kopya).
  - Veri versiyonu onaylı plana bağlıysa sıkıştırılmaz; bağ kalkmaz.
  - Saklama süreleri System owner ayarıdır; kısaltmak mevcut planları silmez.
- **HATA VE ISTISNA**
  - Gece temizliği onaylıya bağlı kaydı silmeye kalkarsa (hata): kısıt engeller, iş hata verir, Sistem sağlığına düşer; plan korunur.
  - Disk eşiği aşıldı: temizlik planları silmez; uyarı ve arşivleme önerisi.
  - Arşivlenmiş plan detayı istendi: özet gösterilir, 'detay arşivlendi' notu.
- **ETKISI VE TETIKLENENLER**
  - Sistem sağlığı disk ve sayaçlar.
  - Onaylı planlar listesi durumları (varsayılan, önceki, arşiv).
  - Gece akışı logu.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; saklama kaydı ve kısıttır. Arşivleme yalnız satır düzeyi çıktıları özetler; metrikler yeniden hesaplanmaz.
- **ÖRNEK:** 15 onaylı plan, 18 GB; hepsi sabit veri versiyonuyla. Gece temizliği 5 senaryoyu ve 2 yayınlanmamış çalışmayı sildi; v2 (7 Ağustos) 2 yıl sonra özet bilgiye iner (öneri).
- **AÇIK KONU:** Arşivleme süresi ve kapsamı (2 yıl, satır düzeyi) System owner ayarı olarak yeterli mi; müşteri sözleşmesine göre değişebilir mi?

### 81 · Onaylı plan saklama · Saklama görünümü
<sub>24. Ekranlar ve fonksiyonlar · F81 · I Yayın · Mockup 1/1</sub>

![81 · Onaylı plan saklama · Saklama görünümü](mockups/m24f-0701-81-onayli-plan-saklama-saklama-gorunumu.png)

- **Plan listesi:** Her plan veri versiyonu, durum ve saklama türüyle; silme seçeneği yok.
- **Kurallar:** Ne silinir, ne kalır; gece temizliğinin kapsamı açık.
- **Disk metrikleri:** Planların disk kullanımı ve sabit versiyon sayısı; sistem sağlığıyla aynı.
- **Arşiv (öneri):** 2 yıldan eski plan özet bilgiye iner; System owner ayarı.

### J · Takip ve rapor
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- Her fonksiyon için: çalışma prensibi (nasıl çalışır · kurallar ve etkiler, 2 slayt) ve adım adım mockup. Yeniden hesaplanacak alanlar 2. slaytta.
- **82 · Sabah özeti:** Planlamacının güne tek ekrandan başlaması: gece akışının sonucu, kritik uyarılar ve dünden bugüne veride ve planda değişenler.
- **83 · Uyarı iş listesi:** Plan ve veri uyarılarını tek listede, önem ve kategoriye göre bir iş gibi takip etmek: filtrele, not ekle, sorumlu ata, izle, nedeniyle kapat.
- **84 · Uyarıdan kayda gitme:** Uyarıdan tek tıkla ilgili kayda ya da planlama ekranına, doğru bağlamla (çalışma, kaynak, bucket, sipariş) geçmek; dönüşte liste ve filtre korunur.
- **85 · Rapor görüntüleme:** Hazır raporları onaylı plan ya da seçilen senaryo / çalışma kaynağından ekranda, filtre ve gruplamayla görüntülemek.
- **86 · Excel'e aktarma:** Her tablo ve raporu, kaynağını ve filtrelerini taşıyan bir Excel dosyası olarak indirmek.
- **87 · Dışa aktarım izi:** Kim, hangi raporu ya da tabloyu, hangi plandan, hangi filtrelerle ve ne zaman indirdi: dışarı çıkan her veri için izlenebilirlik ve aynı raporu yeniden açabilme.

### 82 · Sabah özeti
<sub>24. Ekranlar ve fonksiyonlar · F82 · J Takip ve rapor · Çalışma prensibi 1/2</sub>

- Planlamacının güne tek ekrandan başlaması: gece akışının sonucu, kritik uyarılar ve dünden bugüne veride ve planda değişenler. Çalışma buradan açılır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (tam görünüm) · End user: onaylı plan ve uyarılar, salt okunur
  - Nereden: Giriş sonrası açılış ekranı · menü 'Ana sayfa' · gece akışı bitince otomatik tazelenir
- **01:** Ekran açılınca son gece akışının iş kayıtları okunur: her adımın başlangıcı, süresi, durumu; süre aşımı ve hata kırmızı işaretlenir.
- **02:** Özet kartlar dolar: biten senaryo sayısı, kritik uyarı sayısı (dünle fark), ana senaryonun zamanında teslim oranı, veri durumu (son yükleme ve uyarı sayısı).
- **GIRDI**
  - Gece akışı iş kayıtları (Job): adım, başlangıç, süre, durum
  - Senaryo metrikleri (PlanMetric) ve açık uyarılar (PlanWarning, veri kalitesi)
  - Önceki sabahın veri versiyonu ve onaylı planı (fark referansı)
  - Ana senaryo seçimi (varsayılan Baz) ve uyarı önem sırası (WarningDefinition)
- **03:** Açık uyarılar önem ve kategoriye göre sıralanır; ilk beş gösterilir, sayaçlar dünkü sabahla karşılaştırılır.
- **04:** 'Dünden bugüne': önceki sabahın veri versiyonu ve onaylı planı ile bugünkü veri versiyonu karşılaştırılır (açık sipariş, iptal, geciken, doluluk, darboğaz, satın alma planı).
- **05:** Ekran canlıdır (WebSocket): gece akışı sürüyorsa adımlar ilerledikçe, gün içinde yükleme yapılırsa fark tablosu tazelenir.
- **06:** Aksiyonlar: 'Uyarılara git' (kritik filtresiyle, 83), 'Baz senaryoda çalışma aç' (43), hatalı senaryo satırında 'Yeniden çalıştır' (41), fark satırından detay çekmecesi.
- **ÇIKTI**
  - Özet kartlar, gece akışı tablosu, kritik uyarı listesi, dünden bugüne fark tablosu
  - Fark detayı çekmecesi (hangi siparişler, hangi kaynaklar)
  - Kalıcı kayıt yok; görünüm anlık hesaplanır

### 82 · Sabah özeti · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F82 · J Takip ve rapor · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Karşılaştırma referansı önceki sabahın tam aktarımı ve o anki onaylı plandır; gün içi kısmi aktarımlar 'bugün' tarafını tazeler.
  - End user çalışma açamaz, senaryo metriklerini görmez; yalnız onaylı plan kartları ve uyarıları.
  - Uyarı sayaçları kapatılmış ve 'izleniyor' uyarıları içermez.
  - Ana senaryo parametre setinde seçilir; özet kartlar o senaryoyu referans alır.
  - Görüntüleme denetim izine yazılmaz; yalnız buradan tetiklenen aksiyonlar yazılır.
- **HATA VE ISTISNA**
  - Gece akışı hiç çalışmadıysa 'gece akışı çalışmadı' şeridi; son başarılı akış ve tarihi gösterilir.
  - Senaryo süre aşımı: satır kırmızı, 'yeniden çalıştır' seçeneği; diğer senaryolar kullanılabilir.
  - Önceki sabah verisi yoksa (ilk gün, sıkıştırılmış versiyon) fark sütunu '—'.
  - WebSocket koparsa 'bağlantı yeniden kuruluyor' şeridi; veri son durumla kalır, 30 sn'de bir yeniden dener.
- **ETKISI VE TETIKLENENLER**
  - Çalışma açma (43), uyarı listesi (83), senaryo yeniden çalıştırma (41) buradan tetiklenir.
  - Fark detayından sipariş bazlı planlama ve kaynak doluluk ekranlarına geçilir.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Gece akışı özeti:** Job Her adım bitince (canlı)
- **Senaryo metrikleri:** PlanMetric Senaryo hesabı bitince
- **Uyarı sayaçları:** PlanWarning · veri kalitesi Yeni plan hesabı, yükleme ya da uyarı kapatma (83) sonrası
- **Dünden bugüne farkı:** DataVersion karşılaştırması Yeni veri versiyonu oluşunca; referans önceki sabah
- **Onaylı plan göstergeleri:** PlanVersion · DemandFulfillment Yeni onaylı plan yayınlanınca (77)
- **ÖRNEK:** 23.10 sabahı: 4 / 5 senaryo bitti, Kısıtlı malzeme 00:30'da süre aşımı. Kritik uyarı 7 (dün 5). Geciken sipariş 4 → 6; darboğaz CNC torna 1'den Freze merkezine geçti.

### 82 · Sabah özeti · Hatalı senaryo aksiyonu
<sub>24. Ekranlar ve fonksiyonlar · F82 · J Takip ve rapor · Mockup 1/3</sub>

![82 · Sabah özeti · Hatalı senaryo aksiyonu](mockups/m24f-0705-82-sabah-ozeti-hatali-senaryo-aksiyonu.png)

- **Satır menüsü:** Süre aşan senaryo satırında yeniden çalıştırma, log ve senaryolar ekranı seçenekleri.
- **Gündüz çalıştırma:** Gece kanalı yerine gündüz kuyruğuna girer; hesaplama işlerini bekletmez.
- **Durum çipleri:** Tamam, uyarılı, süre aşımı; renk ve metin birlikte.
- **Tek ekran:** Akış, kritik uyarılar ve fark aynı anda; kaydırma yok.

### 82 · Sabah özeti · Dünden bugüne detayı
<sub>24. Ekranlar ve fonksiyonlar · F82 · J Takip ve rapor · Mockup 2/3</sub>

![82 · Sabah özeti · Dünden bugüne detayı](mockups/m24f-0706-82-sabah-ozeti-dunden-bugune-detayi.png)

- **Referans açık:** Hangi veri versiyonu ve onaylı planla karşılaştırıldığı üstte yazar.
- **Yeni gecikenler:** Hangi sipariş, kaç gün, neden; eskiler ayrı satırda.
- **Darboğaz değişimi:** Kaynak ve doluluk; senaryodaki durum da gösterilir.
- **Aksiyona geçiş:** Sipariş bazlı planlamada aç; Excel'e aktar.

### 82 · Sabah özeti · End user görünümü
<sub>24. Ekranlar ve fonksiyonlar · F82 · J Takip ve rapor · Mockup 3/3</sub>

![82 · Sabah özeti · End user görünümü](mockups/m24f-0707-82-sabah-ozeti-end-user-gorunumu.png)

- **Salt okunur:** Üst şerit rolü ve kapsamı açıklar; çalışma açma yok.
- **Onaylı plan odağı:** Kartlar onaylı plan değerlerini gösterir, senaryo metrikleri yok.
- **Gece akışı:** Yalnız veri ve rapor hazırlık adımları; senaryo satırları gizli.
- **Raporlara git:** End user'ın ana yolu raporlar ve Excel.

### 83 · Uyarı iş listesi
<sub>24. Ekranlar ve fonksiyonlar · F83 · J Takip ve rapor · Çalışma prensibi 1/2</sub>

- Plan ve veri uyarılarını tek listede, önem ve kategoriye göre bir iş gibi takip etmek: filtrele, not ekle, sorumlu ata, izle, nedeniyle kapat. Aynı uyarı plan hesapları arasında kimliğini korur.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Not, atama, kapatma: Key user ve üstü · End user: onaylı plan uyarılarını görür ve Excel'e alır
  - Nereden: Menü 'Uyarılar' · ana sayfa 'Uyarılara git' · ekranlardaki uyarı çipleri
- **01:** Liste açılır: varsayılan kaynak onaylı plan ve geçerli veri versiyonu; açık uyarılar önem sırasıyla, kategori çipleri sayılarıyla.
- **02:** Filtreler daraltır (kategori çipi, önem, durum, sorumlu, metin); filtre kullanıcı bazında hatırlanır ve kaydedilebilir.
- **GIRDI**
  - Plan uyarıları (PlanWarning: onaylı plan, seçili senaryo ya da çalışma) ve veri kalitesi uyarıları
  - Uyarı tanımları (WarningDefinition: kategori, önem, eşik)
  - Uyarı iş kaydı: durum, sorumlu, notlar (öneri: PlanWarning'e bağlı yeni tablo)
  - Filtreler: kategori, önem, durum, sorumlu, kayıt araması
- **03:** Satır seçilince sağ panel: nesne, değer ve eşik, ilk görülme, kaç gündür açık, notlar (zaman damgalı), sorumlu, durum.
- **04:** Not eklenir; sorumlu atanır (atanan kullanıcının ana sayfada 'size atanan' sayacı, öneri); durum 'izleniyor' yapılabilir.
- **05:** Kapatma: neden zorunlu (çözüldü / kabul edildi / yanlış uyarı); onay penceresi; aynı nesnenin benzer uyarıları birlikte kapatılabilir.
- **06:** Uyarı kimliği nesne + uyarı kodudur: sonraki hesapta aynı koşul sürüyorsa kayıt güncellenir (ilk görülme korunur); koşul kalkmışsa otomatik 'çözüldü'.
- **ÇIKTI**
  - Uyarı iş kayıtları: durum, sorumlu, notlar, kapatma nedeni
  - Filtreli liste ve Excel çıktısı
  - Denetim izi: atama ve kapatma kayıtları
- **07:** 'Kaynağa git' (84) ilgili kayda ya da planlama ekranına bağlamla geçer.

### 83 · Uyarı iş listesi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F83 · J Takip ve rapor · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Uyarı kimliği nesne + kod bazlıdır; plan hesapları arasında taşınır, notlar kaybolmaz.
  - Kapatılan uyarı aynı koşulla yeniden üretilirse 'yeniden açıldı' etiketiyle listeye döner.
  - 'Yanlış uyarı' nedeniyle kapatılanlar eşik gözden geçirme listesine düşer (parametre setinde, öneri).
  - End user yalnız onaylı plan uyarılarını görür; senaryo ve çalışma uyarıları Key user ve üstü.
  - Kritik uyarı eşikleri parametre setindedir (26); liste yalnız gösterir.
- **HATA VE ISTISNA**
  - Hesap sürerken liste son tamamlanan hesabı gösterir; başlıkta 'hesap sürüyor' etiketi.
  - İki kullanıcı aynı uyarıyı aynı anda kapatırsa ikincisi 'zaten kapatıldı (Mert, 09:41)' uyarısı alır; üzerine yazmaz.
  - Atanan kullanıcı kapatılırsa atama kaldırılır, uyarı 'sorumsuz' listesine düşer.
  - Uyarı nesnesi ERP'de silinmişse (iptal sipariş) 'kayıt artık yok' etiketi; kapatmaya aday.
- **ETKISI VE TETIKLENENLER**
  - Uyarı sayaçları (ana sayfa, kategori çipleri) anında güncellenir.
  - Atama → sorumluya bildirim; kapatma → denetim izi.
  - 'Kaynağa git' → ilgili ekran (84).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Uyarı sayaçları:** Ana sayfa · kategori çipleri Her kapatma, açma ve yeni plan hesabında
- **Uyarı eşlemesi:** PlanWarning ↔ uyarı iş kaydı Yeni plan hesabında aynı nesne + kod eşleştirilir; ilk görülme korunur
- **Otomatik kapanış:** Uyarı iş kaydı Yeni hesapta koşul oluşmadıysa 'çözüldü'
- **Sorumlu özeti:** Ana sayfa 'size atanan' Atama değişince (öneri)
- **Eşik inceleme listesi:** WarningDefinition 'Yanlış uyarı' nedeniyle kapatılınca (öneri)
- **ÖRNEK:** Freze merkezi H46–H47 %108 uyarısı 22.10'da açıldı; Cavide not ekledi, Mert'e atadı. Fazla mesai çalışması v15 olarak yayınlanınca sonraki hesapta koşul kalktı → otomatik 'çözüldü'.

### 83 · Uyarı iş listesi · Filtreleme
<sub>24. Ekranlar ve fonksiyonlar · F83 · J Takip ve rapor · Mockup 1/3</sub>

![83 · Uyarı iş listesi · Filtreleme](mockups/m24f-0710-83-uyari-is-listesi-filtreleme.png)

- **Kategori çipleri:** Her kategoride açık uyarı sayısı; seçili çip indigo.
- **Önem filtresi:** Çoklu seçim; filtre kaydedilebilir ve kullanıcıya hatırlanır.
- **Boş seçim durumu:** Sağ panel 'uyarı seçin' boş durumu gösterir; hata değil.
- **Sayaç:** Kaç uyarı var, kaçı gösteriliyor; filtre yüzünden kaybolan yok.

### 83 · Uyarı iş listesi · Not ve atama
<sub>24. Ekranlar ve fonksiyonlar · F83 · J Takip ve rapor · Mockup 2/3</sub>

![83 · Uyarı iş listesi · Not ve atama](mockups/m24f-0711-83-uyari-is-listesi-not-ve-atama.png)

- **Not alanı:** Zaman damgalı notlar; yazılan not odak çerçevesiyle.
- **Sorumlu seçimi:** Kullanıcı listesi; 'siz' işaretli; sorumsuz bırakma seçeneği.
- **Tek buton:** 'Notu kaydet ve ata' iki işlemi birlikte yapar; ayrı tıklama yok.
- **Uyarı kimliği:** #A-2041: hesaplar arasında aynı kalır, notlar bağlı kalır.

### 83 · Uyarı iş listesi · Kapatma onayı
<sub>24. Ekranlar ve fonksiyonlar · F83 · J Takip ve rapor · Mockup 3/3</sub>

![83 · Uyarı iş listesi · Kapatma onayı](mockups/m24f-0712-83-uyari-is-listesi-kapatma-onayi.png)

- **Neden zorunlu:** Çözüldü, kabul edildi, yanlış uyarı; her birinin sonucu yazılı.
- **Toplu kapatma:** Aynı kaynağın benzer uyarısı tek onayla kapatılabilir.
- **Yeniden açılma kuralı:** Koşul geri gelirse uyarı etiketle döner; bilgi kutusunda.
- **Denetim izi:** Kapatma kim, ne zaman, neden ile kaydedilir.

### 84 · Uyarıdan kayda gitme
<sub>24. Ekranlar ve fonksiyonlar · F84 · J Takip ve rapor · Çalışma prensibi 1/2</sub>

- Uyarıdan tek tıkla ilgili kayda ya da planlama ekranına, doğru bağlamla (çalışma, kaynak, bucket, sipariş) geçmek; dönüşte liste ve filtre korunur.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Key user ve üstü (hedefte değişiklik yapabilir) · End user: salt okunur hedefler
  - Nereden: Uyarı iş listesi 'Kaynağa git' · ana sayfa uyarı satırı · ekranlardaki uyarı çipleri
- **01:** Uyarı koduna ve nesne tipine göre hedefler listelenir: teslim → sipariş bazlı; kapasite → kaynak doluluk ya da kaynak bazlı; malzeme → malzeme planı; ana veri → kayıt; işlem verisi → veri kalitesi; proje → pegging.
- **02:** Bağlam belirlenir: uyarı bir çalışmaya aitse o çalışma içinde açılır; onaylı plana aitse ve kullanıcının açık çalışması yoksa hedef salt okunur açılır, 'çalışma aç' önerilir.
- **GIRDI**
  - Uyarının nesne tipi ve kimliği (PlanWarning.ObjectType, ObjectId) ve uyarı kodu
  - Uyarı kodu → hedef ekran eşlemesi (WarningDefinition.TargetScreen, öneri)
  - Bağlam: uyarının ait olduğu plan hesabı (onaylı plan, senaryo ya da çalışma) ve bucket
- **03:** Hedef ekran ilgili kayıt seçili, bucket'a kaydırılmış ve üstte uyarı şeridiyle açılır ('Uyarıdan geldiniz · #A-2041').
- **04:** 'Uyarılara dön' bağlantısı listeyi aynı filtre ve kaydırma konumuyla geri getirir; tarayıcı geri tuşu da çalışır.
- **05:** Hedefte yapılan değişiklik (ör. yük aktarma) uyarı kaydına 'aksiyon alındı' notu olarak düşer (öneri).
- **ÇIKTI**
  - Hedef ekranda bağlamlı görünüm (seçili kayıt, bucket, uyarı şeridi)
  - Uyarı kaydında aksiyon notu (öneri)
  - Kalıcı veri yok

### 84 · Uyarıdan kayda gitme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F84 · J Takip ve rapor · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Geçiş aynı sekmede olur; bağlam (çalışma, senaryo) URL'de taşınır, paylaşılabilir.
  - End user yalnız salt okunur hedeflere gider (rapor, onaylı plan görünümleri).
  - Hedef eşlemesi uyarı tanımındadır; System owner düzenler.
  - Silinmiş nesne (ERP'de iptal edilen sipariş) için hedef yok; 'kayıt artık yok' mesajı, uyarı kapatmaya aday.
- **HATA VE ISTISNA**
  - Yetkisiz hedef (End user → kaynak bazlı planlama): uyarı detayı gösterilir, yönlendirme yapılmaz; mesaj kimin yapabileceğini söyler.
  - Nesne bulunamadı: açıklama ve 'uyarıyı kapat' kısayolu.
  - Çalışma açılması gerekiyor ama aktif hesaplama sınırı dolu: 'kuyrukta 1. sırada' bilgisiyle bekletme.
- **ETKISI VE TETIKLENENLER**
  - Hedef ekran açılır; uyarı 'görüldü' işareti alır (öneri).
  - Hedefte yapılan değişiklikler kendi fonksiyonlarını tetikler (52–63).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; gezinme ve bağlam taşıma. Hedefte yapılan değişiklikler kendi fonksiyonlarının (52–63) yeniden hesaplarını tetikler.

### 84 · Uyarıdan kayda gitme · Hedef seçimi
<sub>24. Ekranlar ve fonksiyonlar · F84 · J Takip ve rapor · Mockup 1/2</sub>

![84 · Uyarıdan kayda gitme · Hedef seçimi](mockups/m24f-0715-84-uyaridan-kayda-gitme-hedef-secimi.png)

- **Birden fazla hedef:** Kapasite uyarısı için doluluk, kaynak bazlı planlama ve ana veri seçenekleri.
- **Bağlam satırı:** Hangi çalışmada açılacağı menüde görünür.
- **Tek tık:** Varsayılan hedef ilk sırada; Enter ile gidilir.
- **Yetkiye göre:** End user'da yalnız salt okunur hedefler listelenir.

### 84 · Uyarıdan kayda gitme · Hedefte bağlam
<sub>24. Ekranlar ve fonksiyonlar · F84 · J Takip ve rapor · Mockup 2/2</sub>

![84 · Uyarıdan kayda gitme · Hedefte bağlam](mockups/m24f-0716-84-uyaridan-kayda-gitme-hedefte-baglam.png)

- **Uyarı şeridi:** Üstte uyarı kimliği ve bağlam; geri dönüş bağlantısı sağda.
- **Seçili kayıt:** Freze merkezi satırı seçili, H46 sütununa kaydırılmış.
- **Aksiyon notu:** Burada yapılan değişiklik uyarı kaydına not olarak düşer.
- **Filtre korunur:** Dönüşte liste aynı filtre ve konumla açılır.

### 85 · Rapor görüntüleme
<sub>24. Ekranlar ve fonksiyonlar · F85 · J Takip ve rapor · Çalışma prensibi 1/2</sub>

- Hazır raporları onaylı plan ya da seçilen senaryo / çalışma kaynağından ekranda, filtre ve gruplamayla görüntülemek. End user'ın plana ulaştığı ana yol; rapor tanımları 25. adımda.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Tüm roller · senaryo ve çalışma kaynağı: Key user ve üstü · End user yalnız onaylı plan (varsayılan)
  - Nereden: Menü 'Raporlar' · rapor kartı 'Görüntüle' · çalışma ekranı 'Raporlar' (çalışma kaynaklı)
- **01:** Rapor listesi açılır; kaynak seçici varsayılan onaylı planı gösterir, Key user senaryo ya da çalışma seçebilir.
- **02:** Rapor seçilince sorgu seçilen plan hesabı üzerinde çalışır (CapacityLoad, DemandFulfillment, PlannedSupply, Pegging…); büyük sonuç sayfalanır, toplamlar tam hesaplanır.
- **GIRDI**
  - Rapor tanımı (25. adım): alanlar, varsayılan filtre ve gruplama, rol bazlı sütun kısıtı (öneri)
  - Kaynak: onaylı plan (PlanVersion), senaryo (Scenario) ya da çalışma (Workspace) → plan hesabı (PlanRun)
  - Filtreler: dönem, kaynak grubu, müşteri, proje; sütun seçimi, sıralama
  - Kullanıcı rolü
- **03:** Filtre ve gruplama paneli: dönem, müşteri, proje, kaynak grubu; sütun seçimi ve sıralama. Rapor bazında son filtre hatırlanır.
- **04:** Görünüm: tablo, isteğe bağlı grafik; hücreden detaya geçiş (pegging, sipariş, kaynak). Grafik, ortak tablonun grafiğidir (7.4, K-178; docs/12 "Grafik standardı"): rapora özel grafik bileşeni yoktur, kullanıcı rapor tablosunun grafiğini kendisi ayarlar ve görünümle kaydeder. Uygulama: 7.4a uygulandı (her tabloda grafik, ayar paneli, görünümle kaydetme). 7.4b (K-179): Say ve Benzersiz say, çizgi biçimi, grafikten tabloya seçim (rapor tablosu seçilen dönemlerin kayıtlarına süzülür), zaman ekseninde iniş çıkış, yakınlaştırma kaydırıcısı. 7.4c'ye kalanlar: küçük çoğullar (Veri › "Küçük grafiklere böl"; en çok 12 + "Diğer"; ortak ya da ayrı ölçek; kırılımla birlikte kullanılabilir) · dışa aktarma (grafik başlığındaki menüden Görsel (PNG) ve Veri (Excel); tablonun Excel'ine "Grafiği ekle"; görsel olarak, düzenlenebilir Excel grafiği yok; denetim izine "Dışa aktarım" kaydı) · pasta ve halka (tek seri, kategori ekseni, dilim sayısı "Gösterilecek değer sayısı"na uyar; çok serili grafikte yalnız ilk seri çizilir) · dağılım (iki sayısal alan, satır başına nokta, isteğe bağlı renk kırılımı; en çok 2.000 nokta, aşımda eşit aralıklı örnekleme ve uyarı). 7.4b ve 7.4c uygulandı (K-179; sürüm 0.41.0): Say ve Benzersiz say, çizgi biçimi, grafikten tabloya seçim, iniş çıkış, yakınlaştırma; grafik türü (pasta, halka, dağılım), küçük çoğullar ve grafiğin dışa aktarımı (Görsel, Veri; docs/12 "Grafik standardı").
- **05:** Başlıkta kaynak ve zaman damgası sabittir: 'Onaylı plan v14 · veri v231 · hesap 22.10 17:40'.
- **06:** Aksiyonlar: Excel'e aktar (86), yazdır / PDF (öneri), aynı filtrelerle bağlantıyı kopyala (öneri).
- **ÇIKTI**
  - Ekran görünümü (tablo, özet kartlar, grafik)
  - Dışa aktarım için hazır sorgu (filtre ve sütunlarla)
  - Kalıcı kayıt yok; görüntüleme denetim izine yazılmaz

### 85 · Rapor görüntüleme · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F85 · J Takip ve rapor · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Rapor tek bir plan hesabından okunur; farklı hesapları karıştırmaz. Karşılaştırma ayrı rapordur (80).
  - End user yalnız varsayılan onaylı planı seçebilir; kaynak seçici kilitlidir.
  - Senaryo gece silinince ona bağlı rapor açılmaz; PlanMetric özeti kalır.
  - Rapor sorgusu iş kuyruğuna girmez; 30 sn üstü sorguda filtre daraltma istenir.
  - Rol bazlı sütun kısıtı rapor tanımında (öneri: maliyet sütunları yalnız Admin ve üstü).
- **HATA VE ISTISNA**
  - Sorgu zaman aşımı: kısmi sonuç gösterilmez; 'dönem ya da filtreyi daraltın' mesajı.
  - Kaynak artık yok (senaryo silinmiş): 'kaynak silindi' ve onaylı plana geçiş önerisi.
  - Boş sonuç: boş durum ekranı ('bu filtrede geciken sipariş yok').
  - Rapor tanımı hatalı (olmayan alan): rapor listede 'tanım hatası' ile pasif, System owner'a uyarı.
- **ETKISI VE TETIKLENENLER**
  - Excel'e aktarma (86) ve dışa aktarım izi (87).
  - Hücreden detaya geçiş: pegging (70), sipariş bazlı (13), kaynak doluluk (10).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Rapor verisi:** PlanRun çıktıları Kaynak (plan / senaryo / çalışma) değişince yeniden sorgulanır
- **Toplamlar ve gruplar:** Rapor sorgusu Filtre, gruplama ya da sütun değişince
- **Varsayılan kaynak:** PlanVersion.IsCurrent Yeni onaylı plan 'varsayılan yap' ile yayınlanınca (78)
- **Senaryo kaynaklı raporlar:** Scenario Gece senaryo silinince kaynak listesinden düşer
- **ÖRNEK:** Ayşe (End user) gecikme raporunu açar: kaynak onaylı plan v14 kilitli; müşteriye göre gruplar, 6 geciken satır, toplam 41 gün; Excel'e alır. Cavide aynı raporu Fazla mesai senaryosundan açıp karşılaştırır.

### 85 · Rapor görüntüleme · Kaynak seçimi
<sub>24. Ekranlar ve fonksiyonlar · F85 · J Takip ve rapor · Mockup 1/3</sub>

![85 · Rapor görüntüleme · Kaynak seçimi](mockups/m24f-0719-85-rapor-goruntuleme-kaynak-secimi.png)

- **Kaynak seçici:** Onaylı plan sürümleri, bu gecenin senaryoları ve açık çalışmalar tek listede.
- **Varsayılan işaretli:** Raporların varsayılan kaynağı ilk sırada ve etiketli.
- **Gruplanmış liste:** Plan, senaryo, çalışma ayrı bloklar; karışmaz.
- **Rol farkı:** End user bu listeyi görmez; seçici kilitli.

### 85 · Rapor görüntüleme · Rapor görünümü
<sub>24. Ekranlar ve fonksiyonlar · F85 · J Takip ve rapor · Mockup 2/3</sub>

![85 · Rapor görüntüleme · Rapor görünümü](mockups/m24f-0720-85-rapor-goruntuleme-rapor-gorunumu.png)

- **Özet kartlar:** Rapora özgü dört gösterge; tablodan önce bağlam verir.
- **Filtre ve gruplama:** Dönem, müşteri, proje, gruplama, sütun seçimi tek satırda.
- **Zaman damgası:** Kaynak, veri versiyonu ve hesap zamanı hem başlıkta hem sağ kartta.
- **Detaya iniş:** Satırdan siparişe ya da nedenden kaynağa geçilir.

### 85 · Rapor görüntüleme · End user görünümü
<sub>24. Ekranlar ve fonksiyonlar · F85 · J Takip ve rapor · Mockup 3/3</sub>

![85 · Rapor görüntüleme · End user görünümü](mockups/m24f-0721-85-rapor-goruntuleme-end-user-gorunumu.png)

- **Kilitli kaynak:** Onaylı plan v14; kilit simgesi ve açıklama.
- **Serbest filtre:** Filtreleme, gruplama ve Excel End user'da da var.
- **Gizli aksiyonlar:** Yazdır ve bağlantı yerine tek buton: Excel'e aktar.
- **Üst şerit:** Rolün kapsamı tek cümleyle.

### 86 · Excel'e aktarma
<sub>24. Ekranlar ve fonksiyonlar · F86 · J Takip ve rapor · Çalışma prensibi 1/2</sub>

- Her tablo ve raporu, kaynağını ve filtrelerini taşıyan bir Excel dosyası olarak indirmek. End user için de geçerli; büyük dışa aktarımlar arka planda hazırlanır.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Tüm roller · End user yalnız onaylı plan kaynaklı tablo ve raporlar
  - Nereden: Rapor ekranı, tablo kartları, uyarı listesi, ana veri, öneriler, senaryo karşılaştırma: 'Excel'e aktar'
- **01:** Kullanıcı 'Excel'e aktar' der; kapsam penceresi: satırlar (filtrelenmiş / tümü), sütunlar (görünen / tümü), gruplama ve ara toplamlar, 'Bilgi' sayfası.
- **02:** Satır sayısı 50.000'e kadar anlık üretilir; üstü iş kuyruğunda arka planda hazırlanır, hazır olunca bildirimle 'İndir' gelir (en fazla 500.000 satır).
- **GIRDI**
  - Ekrandaki sorgu: filtreler, sıralama, gruplama, görünür sütunlar
  - Kaynak bilgisi: plan / senaryo / çalışma, veri versiyonu, hesap zamanı
  - Kapsam seçimi: filtrelenmiş ya da tüm satırlar, görünen ya da tüm sütunlar
- **03:** Dosya oluşur: veri sayfası (dondurulmuş başlık, filtre açık, sayı ve tarih biçimleri) + 'Bilgi' sayfası (kaynak, filtreler, kim, zaman, Smartchain sürümü).
- **04:** Dosya adı: smartchain_<rapor>_<kaynak>_<tarih-saat>.xlsx; tarayıcı indirir.
- **05:** Dışa aktarım izi (87) yazılır; büyük dosyalar sunucuda 24 saat indirilebilir kalır.
- **ÇIKTI**
  - xlsx dosyası (veri + Bilgi sayfası)
  - Dışa aktarım izi kaydı (AuditLog)
  - Büyük aktarımda iş kaydı (Job) ve bildirim

### 86 · Excel'e aktarma · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F86 · J Takip ve rapor · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Dışa aktarılan dosya sisteme geri yüklenemez; yükleme için şablon (02) kullanılır.
  - 'Bilgi' sayfası her dosyada bulunur; kaynak ve zaman damgası olmadan rapor dolaşmaz.
  - Sayılar sayı, tarihler tarih olarak yazılır (metin değil); yerel ayar Türkçe.
  - Rol bazlı gizli sütunlar dosyaya da girmez (öneri).
  - Satır limiti 500.000; üstü için filtre daraltma istenir.
  - Grafik (K-179; uygulandı, 7.4c): tablonun grafiği açık ve çizilmişken pencerede "Grafiği ekle" kutusu çıkar; işaretlenirse dosyaya "Grafik" sayfası (görsel) eklenir. Grafiğin kendi menüsünden Görsel (PNG) ve Veri (Excel) ayrıca indirilir (docs/12 "Grafik standardı"); hepsi dışa aktarım izine (87) düşer. Excel'in düzenlenebilir grafiği yoktur.
- **HATA VE ISTISNA**
  - Sorgu hatası ya da zaman aşımı: dosya üretilmez, mesaj.
  - Arka plan işi başarısız: bildirim ve Sistem sağlığı kaydı; kullanıcı yeniden dener.
  - İz yazılamazsa dışa aktarım yapılmaz (denetim bütünlüğü, öneri).
  - Tarayıcı indirmeyi engellerse 'yeniden indir' bağlantısı 24 saat geçerli.
- **ETKISI VE TETIKLENENLER**
  - Dışa aktarım izi (87).
  - Büyük aktarım iş kuyruğuna girer; Sistem sağlığında görünür (93, 94).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; ekrandaki sorgu dosyaya yazılır. Toplamlar ve ara toplamlar dosyada formül değil, değer olarak bulunur.
- **ÖRNEK:** Gecikme raporu, 6 filtrelenmiş satır, 9 sütun → anında indirilir. Pegging raporu, tüm satırlar (142.000) → arka planda 40 sn, bildirimle 'İndir'.

### 86 · Excel'e aktarma · Kapsam seçimi
<sub>24. Ekranlar ve fonksiyonlar · F86 · J Takip ve rapor · Mockup 1/2</sub>

![86 · Excel'e aktarma · Kapsam seçimi](mockups/m24f-0724-86-excel-e-aktarma-kapsam-secimi.png)

- **Satır ve sütun kapsamı:** Filtrelenmiş / tümü, görünen / tümü; sayılar yanında yazar.
- **Bilgi sayfası:** Varsayılan açık; kaynak ve filtreler dosyaya gömülür.
- **Dosya adı önizleme:** Rapor, kaynak ve zaman damgasıyla; tahmin yok.
- **Sınır bilgisi:** Geri yükleme yapılamayacağı önceden söylenir.

### 86 · Excel'e aktarma · Arka planda hazırlama
<sub>24. Ekranlar ve fonksiyonlar · F86 · J Takip ve rapor · Mockup 2/2</sub>

![86 · Excel'e aktarma · Arka planda hazırlama](mockups/m24f-0725-86-excel-e-aktarma-arka-planda-hazirlama.png)

- **Üst şerit:** Büyük aktarımın ilerlemesi; kullanıcı çalışmaya devam eder.
- **Hazır bildirimi:** Dosya adı ve boyutla; 'İndir' bildirimin içinde.
- **Kuyruk:** İş hesaplama kanalında; gece işlerini etkilemez.
- **24 saat:** Dosya sunucuda bir gün kalır; sonra iz kaydı kalır.

### 87 · Dışa aktarım izi
<sub>24. Ekranlar ve fonksiyonlar · F87 · J Takip ve rapor · Çalışma prensibi 1/2</sub>

- Kim, hangi raporu ya da tabloyu, hangi plandan, hangi filtrelerle ve ne zaman indirdi: dışarı çıkan her veri için izlenebilirlik ve aynı raporu yeniden açabilme.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Kendi kayıtları: tüm roller · tüm kullanıcılar: Admin ve üstü
  - Nereden: Raporlar ekranı 'Son dışa aktarımlar' → tam liste · Denetim izi (98) 'dışa aktarım' filtresi
- **01:** Her dışa aktarım (86) aynı işlem içinde AuditLog'a yazılır; iz yazılamazsa dışa aktarım yapılmaz (öneri).
- **02:** Raporlar ekranında son 20 kayıt görünür; 'tümü' filtreli tam listeyi açar (tarih, kullanıcı, rapor, kaynak).
- **GIRDI**
  - AuditLog (Action = dışa aktarım): kullanıcı, zaman, rapor / tablo, kaynak (plan, senaryo, çalışma, veri versiyonu), filtre özeti, sütunlar, satır sayısı, dosya adı, boyut, süre
  - Filtreler: tarih, kullanıcı, rapor, kaynak
- **03:** Satır seçilince detay çekmecesi: filtreler, sütunlar, satır sayısı, dosya adı, süre; 'aynı filtrelerle raporu aç' ve 'yeniden indir' (24 saat içinde).
- **04:** Liste Excel'e aktarılabilir; bu da iz bırakır.
- **05:** Kayıtlar silinmez; saklama süresiz (System owner ayarıyla sınırlanabilir, öneri).
- **ÇIKTI**
  - İz listesi ve detay görünümü
  - 'Aynı filtrelerle aç' bağlantısı (85)
  - Excel çıktısı

### 87 · Dışa aktarım izi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F87 · J Takip ve rapor · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - İz kaydı silinemez ve düzenlenemez; dosyanın kendisi saklanmaz, yalnız üstbilgi.
  - End user ve Key user kendi kayıtlarını görür; tüm liste Admin ve üstü.
  - Kaynak senaryo silinmiş olsa da kayıt kalır; 'yeniden aç' o durumda pasif.
  - Denetim izinin (98) bir görünümüdür; aynı tablodan okur.
- **HATA VE ISTISNA**
  - İz yazılamazsa dışa aktarım hata verir ve Sistem sağlığına düşer.
  - Yeniden indirme süresi (24 sa) geçmişse 'aynı filtrelerle aç' önerilir.
  - Liste sorgusu büyükse tarih aralığı daraltılır.
- **ETKISI VE TETIKLENENLER**
  - Rapor görüntüleme (85) 'aynı filtrelerle aç' ile.
  - Denetim izi (98) ile tek kaynak.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; yalnızca ekleme yapılan kayıt listesi.
- **ÖRNEK:** Ayşe 23.10 09:02'de gecikme raporunu Delta Makine filtresiyle indirdi (2 satır). Admin listede görür; 'aynı filtrelerle aç' ile Ayşe'nin gördüğü raporu birebir açar.

### 87 · Dışa aktarım izi · Liste ve filtre
<sub>24. Ekranlar ve fonksiyonlar · F87 · J Takip ve rapor · Mockup 1/2</sub>

![87 · Dışa aktarım izi · Liste ve filtre](mockups/m24f-0728-87-disa-aktarim-izi-liste-ve-filtre.png)

- **Tam üstbilgi:** Kullanıcı, rapor, kaynak, filtre özeti, satır ve boyut tek satırda.
- **End user kaydı:** Rol etiketiyle görünür; kimin ne indirdiği belli.
- **Filtreler:** Tarih, kullanıcı, rapor, kaynak; Admin tüm kullanıcıları görür.
- **Silinmez:** Alt notta kuralın özeti: üstbilgi kalır, dosya saklanmaz.

### 87 · Dışa aktarım izi · Kayıt detayı
<sub>24. Ekranlar ve fonksiyonlar · F87 · J Takip ve rapor · Mockup 2/2</sub>

![87 · Dışa aktarım izi · Kayıt detayı](mockups/m24f-0729-87-disa-aktarim-izi-kayit-detayi.png)

- **Çekmece:** Filtreler, sütunlar, satır, boyut, süre ve dosya adı.
- **Aynı filtrelerle aç:** Raporu kaydedilen bağlamla yeniden açar; doğrulama için.
- **Yeniden indir:** 24 saat içinde dosya sunucudan tekrar alınır.
- **Denetim izi bağı:** Kaydın silinemez olduğu bilgi kutusunda.

### K · Yönetim ve sistem
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon prensipleri ve mockuplar</sub>

- **88 · Kullanıcı yönetimi:** Yerel kullanıcıları açmak, kapatmak, rol atamak ve şifre sıfırlamak; kapalı ağda dış dizin olmadan erişimi yönetmek.
- **89 · Giriş ve oturum:** Yerel kullanıcıyla güvenli giriş, şifre yönetimi ve oturum süresi; kapalı ağda dizin servisi olmadan kimlik doğrulama.
- **90 · Rol bazlı yetki:** Her fonksiyonun ve ekranın hangi rolle kullanılabileceğini tek matriste tanımlamak ve her istekte sunucuda doğrulamak; arayüz yetkisiz aksiyonu gizler ya da pasifler.
- **91 · Entegrasyon tanımı:** ERP ile veri alışverişini varlık bazında tanımlamak: yöntem (API, SQL arayüz tabloları, Excel), bağlantı, servis hesabı ve alan eşlemesi; hepsi tek veri sözleşmesine bağlıdır.
- **92 · Zamanlanmış işler:** Gece akışını (çekim → validasyon ve yükleme → senaryolar) ve bakım işlerini (senaryo silme, ham veri temizliği, versiyon sıkıştırma) zamanlamak, aç / kapa, sıra ve bağımlılıkla yönetmek.
- **93 · İş kuyruğu yönetimi (öneri):** Çalışan ve bekleyen işleri (gece senaryoları, aktif hesaplamalar, yüklemeler, büyük dışa aktarımlar) görmek; bekleyeni iptal etmek, çalışanı en iyi çözümle durdurmak, öncelik vermek. Daha önce konuşulmadı (öneri).
- **94 · Sistem sağlığı:** Uygulama, veritabanı ve motorun durumunu tek ekranda görmek: servisler, kuyruk, son çalışmalar ve süre trendleri, hatalar, disk.
- **95 · Destek paketi:** Kapalı ağda uzaktan erişim olmadığından sorun incelemesi için log, ayar, sürüm ve iş kayıtlarını (isteğe bağlı anonim model girdisini) tek şifreli pakette dışa almak; biz paketi inceleyip çözüm üretiriz.
- **96 · Sistem ayarları:** Yalnız bizim hesabımızın gördüğü ayarlar: veri sözlüğü (alan sınıfı, değer önceliği, Manuel, Senaryo), motor ayarları (çözücü, süre bütçeleri, işçi sayısı, eş zamanlı sınır), saklama süreleri, lisans ve sürüm.
- **97 · Sürüm güncelleme (öneri):** Kapalı ağda yeni Smartchain sürümünü imzalı kurulum paketiyle güvenle uygulamak: ön kontrol, bakım modu, yedek, şema geçişi, servisler, sağlık kontrolü ve gerekirse otomatik geri alma. Daha önce konuşulmadı (öneri).
- **98 · Denetim izi (öneri):** Veri, parametre, plan, kullanıcı ve sistem değişikliklerinin merkezi, yalnızca eklenen ve silinemeyen kaydı: kim, ne zaman, neyi, eski ve yeni değer.
- **104 · Sekme yönetimi:** Tablo sekmeli ekranların ekran sekmelerini ve detay panelinin sekmelerini yönetmek: sırala, gizle, kaldır, adını değiştir; Tablo ya da Pano sekmesi ekle (sabit filtre, gören roller, detayda üst kayda en çok 3 adımlı yol); ürün varsayılanına dön. Yalnız System owner (8.4A, K-223).
- **105 · Pano düzenleme:** Pano sekmesinin parçalarını (özet kartlar, tablo, pivot, Gantt, grafik) 12 kolonlu ızgarada eklemek, taşımak, boyutlandırmak, kaldırmak ve ortak filtre alanlarını seçmek. Admin ve System owner; Key user ve End user görür, filtre değerini seçer (8.4A, K-224).
- **106 · Hesaplanan alan:** Veri sözlüğünde tablonun ve ilişkili alanların değerlerinden formülle şirket genelinde alan tanımlamak (+ − × ÷, Eğer, En küçük / En büyük, Yuvarla, Tarih farkı); sunucuda satır düzeyinde hesaplanır, bütün bileşenlerde kullanılır. Admin ve System owner tanımlar; öteki roller kullanır (8.4A, K-221).
- **107 · Özet kart yönetimi:** Şirket görünümlerinin üstüne en çok 6 özet kart koymak: alan ve yöntem, hedef, renk kuralları. Admin ve System owner; Key user ve End user görür (8.4A, K-222).

### 88 · Kullanıcı yönetimi
<sub>24. Ekranlar ve fonksiyonlar · F88 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Yerel kullanıcıları açmak, kapatmak, rol atamak ve şifre sıfırlamak; kapalı ağda dış dizin olmadan erişimi yönetmek. Kullanıcı silinmez, pasif olur.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Admin ve üstü · System owner rolünü yalnız System owner verir
  - Nereden: Menü 'Kullanıcılar' (Yönetim) · kullanıcı satırı aksiyonları
- **01:** 'Kullanıcı ekle': ad soyad, benzersiz kullanıcı adı, rol; sistem politikaya uygun geçici şifre üretir ve bir kez ekranda gösterir (kapalı ağ, e-posta yok).
- **02:** İlk girişte şifre değiştirme zorunludur (89); hesap o ana kadar 'ilk giriş bekliyor' durumundadır.
- **GIRDI**
  - AppUser: ad, kullanıcı adı, rol, durum, son giriş, kilit
  - Rol tanımları (90) ve şifre politikası (SystemSetting)
  - Lisans kullanıcı sınırı (License)
- **03:** Rol değiştirme anında etkilidir: açık oturum bir sonraki istekte yeni yetkilerle çalışır, kullanıcıya bildirim düşer.
- **04:** Kapatma: onay penceresi etkileri listeler (oturum, atanmış uyarılar, açık çalışmalar); uyarılar devredilebilir; kullanıcı pasif olur, silinmez.
- **05:** Şifre sıfırlama yeni geçici şifre üretir; kilitli hesabı (5 hatalı giriş) Admin açar.
- **ÇIKTI**
  - AppUser kaydı (yeni, güncel ya da pasif)
  - Geçici şifre (bir kez gösterilir, saklanmaz)
  - Denetim izi kayıtları; lisans sayacı
- **06:** Her işlem denetim izine yazılır: kim, kimi, hangi alan, eski ve yeni değer.

### 88 · Kullanıcı yönetimi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F88 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Kullanıcı silinmez; geçmiş kayıtların (yayın, not, dışa aktarım) bütünlüğü için pasif edilir.
  - Son aktif Admin kapatılamaz; System owner hesabı kapatılamaz ve rolü değiştirilemez.
  - Kullanıcı kendi rolünü düşüremez, kendini kapatamaz.
  - Kullanıcı adı oluşturulduktan sonra değiştirilemez (öneri).
  - Aktif kullanıcı sayısı lisans sınırını aşamaz; sınırda ekleme engellenir.
- **HATA VE ISTISNA**
  - Kullanıcı adı çakışması: alan altında hata, öneri (burak2).
  - Lisans sınırı dolu: 'Oluştur' pasif, mesajda sınır ve kimin artırabileceği (System owner).
  - Kapatılan kullanıcının açık çalışması varsa uyarı: çalışma gece silinir ya da Admin devralır (öneri).
  - Geçici şifre penceresi kapandıysa yalnız yeni sıfırlama; eski şifre geri getirilemez.
- **ETKISI VE TETIKLENENLER**
  - Rol bazlı yetki (90) anında.
  - Atanmış uyarılar (83) devredilir ya da sorumsuz listesine düşer.
  - Lisans sayacı (96) güncellenir; denetim izi (98).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Yetki önbelleği:** Sunucu oturumu Rol değişince bir sonraki istekte yenilenir
- **Aktif kullanıcı sayısı:** License · Kullanıcılar ekranı Ekleme ve kapatma sonrası
- **Atanmış uyarılar:** Uyarı iş kaydı Kapatılan kullanıcının uyarıları devredilir ya da sorumsuz kalır
- **Açık çalışmalar:** Workspace Kapatılan kullanıcının yayınlanmamış çalışmaları gece silinir
- **Menü ve buton görünürlüğü:** Arayüz Rolün bir sonraki sayfa yüklemesinde
- **ÖRNEK:** Burak D. End user olarak açılır (lisans 12 / 12 dolar). Geçici şifre bir kez gösterilir; Burak ilk girişte şifresini değiştirir. Okan Y. kapatılır, 3 uyarısı Mert'e devredilir.
- **Uygulama (2.3, K-101):** Kurallar K-101'de ayrıntılıdır. Lisans sınırı ve sayacı, uyarı devri ve açık çalışma satırları bağlı oldukları adımlarda gelir; o zamana kadar pencerelerde görünmez (GELISTIRME "Sonraya bırakılanlar"). Rol değişikliği menüye bir sonraki istekte yansır (K-100); bildirim, kullanıcının açık ekranında geçici bildirimdir. Mockup'taki "Birim (bilgi)" alanı AppUser'da yoktur, uygulanmaz.
- **System owner gizli (2.3, K-101):** System owner hesapları Kullanıcılar listesinde, Excel'inde ve `GET /api/users/{id}`'de yalnız System owner'a görünür; Admin için yokmuş gibidir (listede yok, adresle istenirse 404). Admin'in rol listesinde System owner yoktur. "Son aktif Admin" sayımı değişmez. Pencere metinleri "Arayüz metni" kuralına göre sadeleşti (docs/12); mockup'lardaki ilk giriş adımları, teslim önerisi, denetim satırı, etki listesi ve kapalı ağ notu uygulanmaz.

### 88 · Kullanıcı yönetimi · Kullanıcı ekleme
<sub>24. Ekranlar ve fonksiyonlar · F88 · K Yönetim ve sistem · Mockup 1/3</sub>

![88 · Kullanıcı yönetimi · Kullanıcı ekleme](mockups/m24f-0733-88-kullanici-yonetimi-kullanici-ekleme.png)

- **Kısa form:** Ad, kullanıcı adı, rol; kullanıcı adının değiştirilemeyeceği yazar.
- **Rol kapsamı görünür:** Seçilen rolün ne yapabildiği formda listelenir; yanlış rol azalır.
- **Kapalı ağ notu:** E-posta yok; geçici şifrenin nasıl iletileceği önceden söylenir.
- **Lisans uyarısı:** Sınıra yaklaşınca sarı not; dolunca buton pasif.

### 88 · Kullanıcı yönetimi · Geçici şifre
<sub>24. Ekranlar ve fonksiyonlar · F88 · K Yönetim ve sistem · Mockup 2/3</sub>

![88 · Kullanıcı yönetimi · Geçici şifre](mockups/m24f-0734-88-kullanici-yonetimi-gecici-sifre.png)

- **Bir kez gösterim:** Şifre kopyalanabilir; pencere kapanınca geri gelmez.
- **İlk giriş akışı:** Zorunlu şifre değişikliği ve politika zaman çizgisinde.
- **Teslim yolu:** Kurum içi güvenli kanal önerisi; sistem saklamaz.
- **Denetim izi:** Kim ne zaman oluşturdu pencerenin altında.

### 88 · Kullanıcı yönetimi · Kapatma onayı
<sub>24. Ekranlar ve fonksiyonlar · F88 · K Yönetim ve sistem · Mockup 3/3</sub>

![88 · Kullanıcı yönetimi · Kapatma onayı](mockups/m24f-0735-88-kullanici-yonetimi-kapatma-onayi.png)

- **Etkiler listesi:** Oturum, atanmış uyarılar, açık çalışmalar, geçmiş kayıtlar tek tek.
- **Devretme:** Uyarılar başka kullanıcıya tek adımda devredilir.
- **Kırmızı buton:** Yıkıcı işlem kiremit renkte; Vazgeç her zaman solda.
- **Silme yok:** Pasif etme ve geri açma kuralı kutuda.

### 89 · Giriş ve oturum
<sub>24. Ekranlar ve fonksiyonlar · F89 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Yerel kullanıcıyla güvenli giriş, şifre yönetimi ve oturum süresi; kapalı ağda dizin servisi olmadan kimlik doğrulama.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Tüm kullanıcılar · politika ayarları: System owner · kilit açma: Admin ve üstü
  - Nereden: Giriş sayfası · sağ üst kullanıcı menüsü 'Şifre değiştir' · oturum zaman aşımı penceresi
- **01:** Giriş sayfası kullanıcı adı ve şifre alır; hata mesajı geneldir ('kullanıcı adı ya da şifre hatalı'), kullanıcının varlığı sızdırılmaz; kalan deneme sayısı gösterilir.
- **02:** Başarılı girişte sunucu oturumu açılır (HttpOnly çerez, kurum sertifikasıyla HTTPS); giriş denetim izine yazılır; ana sayfa açılır.
- **GIRDI**
  - Kullanıcı adı ve şifre; AppUser (şifre özeti, durum, kilit, ilk giriş işareti)
  - SystemSetting: şifre politikası (en az 10 karakter, harf + rakam, son 5 şifreden farklı, 90 gün; öneri), hareketsizlik sınırı 30 dk (öneri), 5 hatalı girişte 15 dk kilit
- **03:** İlk giriş ya da sıfırlama sonrası şifre değiştirme zorunludur; politika kontrolleri yazarken anlık görünür.
- **04:** Hareketsizlikte 25. dakikada uyarı penceresi (kalan süre); 30. dakikada oturum kapanır. Kaydedilmemiş manuel planlama değişiklikleri tarayıcıda taslak kalır ve sonraki girişte sorulur (öneri).
- **05:** 5 hatalı giriş hesabı 15 dk kilitler; süre dolunca otomatik açılır, Admin elle açabilir. Kilit ve denemeler denetim izine yazılır.
- **ÇIKTI**
  - Sunucu oturumu ve çerez
  - Denetim izi: giriş, çıkış, başarısız deneme, kilit, şifre değişikliği
  - Yeni şifre özeti (hash)
- **06:** Çıkış: oturum sunucuda sonlandırılır, WebSocket kapanır. Aynı kullanıcı birden çok tarayıcıda oturum açabilir; aktif hesaplama sayacı kullanıcı değil çalışma bazlıdır.

### 89 · Giriş ve oturum · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F89 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Şifreler geri alınamaz özet (tuzlu hash) olarak saklanır; ekranda ve logda asla düz metin yok.
  - 'Beni hatırla' yok (paylaşımlı bilgisayar riski, öneri); oturum tarayıcı kapanınca biter.
  - Servis hesapları (entegrasyon) arayüzden giriş yapamaz.
  - End user da aynı giriş akışını kullanır; rol oturuma bağlanır (90).
  - Politika değerleri System owner ayarıdır; değişiklik bir sonraki şifre değişiminde geçerli.
- **HATA VE ISTISNA**
  - Kilitli hesap: kalan süre ve 'yöneticinize başvurun'.
  - Pasif hesap: 'hesap kapalı' mesajı, deneme sayılmaz.
  - Sunucu erişilemez ya da bakım modunda: bakım sayfası (97).
  - Politika ihlali: alan altında hangi kuralın sağlanmadığı; buton pasif.
- **ETKISI VE TETIKLENENLER**
  - Rol bazlı yetki (90) oturuma bağlanır.
  - Ana sayfa (82) açılır.
  - Denetim izi (98).
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; oturum ve yetki bilgisi her istekte doğrulanır.
- **Metinler (2.3c):** Arayüz metinleri docs/12 "Arayüz metni" kuralına göre sadeleşti; yukarıdaki ve mockup'lardaki metinlerden farklı olanlarda docs/12 geçerlidir.
- **ÖRNEK:** Burak geçici şifreyle girer, politikaya uygun yeni şifre belirler. Cavide 25 dk hareketsiz kalınca uyarı alır, 'Devam et' der; oturum uzar, kaydedilmemiş değişiklikleri kaybolmaz.

### 89 · Giriş ve oturum · Giriş sayfası
<sub>24. Ekranlar ve fonksiyonlar · F89 · K Yönetim ve sistem · Mockup 1/3</sub>

![89 · Giriş ve oturum · Giriş sayfası](mockups/m24f-0738-89-giris-ve-oturum-giris-sayfasi.png)

- **Sade sayfa:** Kullanıcı adı, şifre, tek buton; kurum ve sürüm bilgisi altta.
- **Genel hata mesajı:** Kullanıcının var olup olmadığı belli olmaz; kalan deneme yazılır.
- **Kilit kuralı:** 5 hatalı giriş → 15 dk; mesajda önceden belirtilir.
- **Beni hatırla yok:** Paylaşımlı bilgisayar riski; not satırında.

### 89 · Giriş ve oturum · Zorunlu şifre değişikliği
<sub>24. Ekranlar ve fonksiyonlar · F89 · K Yönetim ve sistem · Mockup 2/3</sub>

![89 · Giriş ve oturum · Zorunlu şifre değişikliği](mockups/m24f-0739-89-giris-ve-oturum-zorunlu-sifre-degisikligi.png)

- **İlk giriş:** Geçici şifre sonrası yeni şifre penceresi; atlanamaz.
- **Canlı politika kontrolü:** Her kural yazarken yeşil/kırmızı; buton tümü sağlanınca açılır.
- **Eşleşme hatası:** Tekrar alanı uyuşmuyorsa alan altında kısa mesaj.
- **Politika kaynağı:** Kuralların System owner ayarı olduğu alt başlıkta.

### 89 · Giriş ve oturum · Oturum zaman aşımı
<sub>24. Ekranlar ve fonksiyonlar · F89 · K Yönetim ve sistem · Mockup 3/3</sub>

![89 · Giriş ve oturum · Oturum zaman aşımı](mockups/m24f-0740-89-giris-ve-oturum-oturum-zaman-asimi.png)

- **Geri sayım:** Kalan süre büyük; kullanıcı ne olacağını bilir.
- **Kaydedilmemiş iş:** Taslak saklama bilgisi; değişiklik kaybı korkusu azalır.
- **İki seçenek:** Devam et birincil; şimdi çıkış ikincil.
- **Arka plan bulanık:** Pencere odakta; sayfa etkileşimi kilitli.

### 90 · Rol bazlı yetki
<sub>24. Ekranlar ve fonksiyonlar · F90 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Her fonksiyonun ve ekranın hangi rolle kullanılabileceğini tek matriste tanımlamak ve her istekte sunucuda doğrulamak; arayüz yetkisiz aksiyonu gizler ya da pasifler.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Sistem (her istekte) · matris görüntüleme: Admin ve üstü · değişiklik: Faz 1'de sabit, System owner görür
  - Nereden: Sistem ayarları 'Yetki matrisi' sekmesi · tüm API uç noktaları
- **01:** Sunucu her isteği rol + fonksiyon + bağlam üçlüsüyle doğrular; arayüzdeki kontroller yalnız görünürlük içindir, güvenlik sunucudadır.
- **02:** Dört rol (adlar her yerde böyle, K-99): System owner (her şey + motor, lisans, veri sözlüğü, sürüm), Admin (kullanıcı, entegrasyon, işler, sağlık + Key user yetkileri), Key user (planlama, çalışma, yayın, parametre, veri düzeltme), End user (görüntüleme ve raporlama: görünüm, alan, koşullu biçim, Excel; fonksiyon çalıştırmaz, veriyi elle değiştirmez).
- **GIRDI**
  - Oturumdaki rol (AppUser.Role)
  - Fonksiyon kimliği (bu listedeki 99 fonksiyon) ve nesne bağlamı (çalışma sahibi mi, onaylı plan mı)
  - Yetki matrisi (Faz 1: kodda sabit)
- **03:** Nesne bağlamı: çalışmayı yalnız sahibi değiştirir; diğer Key user'lar salt okunur görür (devralma Admin ile, öneri). End user yalnız onaylı planı görür.
- **04:** Arayüz: yetkisiz menü öğesi gizlenir; bağlam dışı buton pasifleşir ve nedenini söyler (araç ipucu).
- **05:** Yetkisiz istek 403 ile reddedilir ve denetim izine yazılır (olağan dışı deneme sayılır).
- **ÇIKTI**
  - Her istekte izin ya da ret
  - Matris görünümü ve Excel çıktısı
  - Denetim izi: ret kayıtları
- **06:** Matris Kullanıcılar ekranından (22) açılır; Admin ve System owner görür ve Excel'e aktarır (2.4); Faz 2'de düzenlenebilir (öneri). Pencerede grup yalnız adıyladır, istisnalar pencerede yoktur; fonksiyon numaraları ve istisnalar Excel'de, fonksiyon düzeyinde görünür.

- **Yetki matrisi (K-100; Faz 1'de kodda sabit, `app/api/permissions.py`):** grup düzeyinde; hücreler: tam, sahibi (hepsini okur, yalnız kendi nesnesini değiştirir), kendi (yalnız kendi kayıtları), salt okunur, yok. Tablo kodla birebir (test).

| Grup | Fonksiyonlar | System owner | Admin | Key user | End user |
|---|---|---|---|---|---|
| A · Veri alma | 01–09 | tam | tam | tam | yok |
| B · Ana veri | 10–15 | tam | tam | tam | salt okunur |
| B · Veri kuralları | 16–19 | tam | tam | salt okunur | yok |
| B · Veri kalitesi | 20–21 | tam | tam | tam | salt okunur |
| C · Parametre | 22–28 | tam | tam | tam | yok |
| D · Planlama motoru | 29–39 | tam | tam | tam | yok |
| E · Senaryo ve çalışma | 40–49 | tam | tam | tam | yok |
| F · Manuel planlama | 50–63 | tam | tam | sahibi | yok |
| G · Malzeme ve öneriler | 64–69 | tam | tam | tam | salt okunur |
| H · Analiz | 70–75 | tam | tam | tam | salt okunur |
| I · Yayın | 76–81 | tam | tam | tam | yok |
| J · Takip ve rapor | 82–87 | tam | tam | tam | salt okunur |
| K · Kullanıcı, entegrasyon, işler, sağlık | 88–95 | tam | tam | yok | yok |
| K · Sistem ayarları, sürüm | 96–97 | tam | yok | yok | yok |
| K · Denetim izi | 98 | tam | tam | kendi | yok |
| B · Malzeme blokajı | 99 | tam | tam | tam | salt okunur |
| B · Validasyon kuralları | 100 | tam | tam | salt okunur | yok |
| A · Dünden bugüne | 101 | tam | tam | tam | salt okunur |
| B · İşlem verisi | 102 | tam | tam | tam | salt okunur |
| C · Model kısıtları | 103 | tam | tam | tam | salt okunur |
| K · Sekme yönetimi | 104 | tam | yok | yok | yok |
| K · Pano, hesaplanan alan, özet kart | 105–107 | tam | tam | salt okunur | salt okunur |

- **Fonksiyon istisnaları:** 89 Giriş ve oturum herkese tam · 86 Excel'e aktarma End user'a tam · 48 İş bitti bildirimi End user'a kendi (kendi aktarım işleri) · 87 Dışa aktarım izi End user'a kendi · 90 Rol bazlı yetki Admin'e salt okunur · 92 Zamanlanmış işler Admin'e salt okunur (K-163) · 09 Ham veri temizliği Admin ve Key user'a salt okunur (K-156) · 24 Kapasite yönetimi End user'a salt okunur (K-185) · 25 Öncelik yönetimi End user'a salt okunur (K-195) · 43 Çalışma açma End user'a salt okunur: çalışma katmanı kalktığından (K-207) 43 okuma plan ekranlarının ortak okuma yetkisidir (K-216); End user Kaynak doluluk, Malzeme planı ve Talep karşılama ekranlarını, plan listelerini, plan koşularını ve pegging zincirini görür; görünüm, filtre, alanlar, koşullu biçim, pivot, grafik ve Excel serbest, planlama fonksiyonu ve veri değişikliği yok (K-99; demo düzeltmesi 8.4A).
- **Raporlama serbestliği (K-99):** görünüm kaydetme, alan ekleme ve çıkarma, sıralama, filtre, gruplama ve koşullu biçim fonksiyon sayılmaz; okuma yetkisi olan her listede herkese açıktır.

### 90 · Rol bazlı yetki · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F90 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - End user fonksiyon çalıştıramaz ve veriyi elle değiştiremez; raporlama tarafında serbesttir: görünüm kaydeder, alan ekler ve çıkarır, koşullu biçim verir, Excel'e aktarır (K-99).
  - Yetki sunucuda; arayüz güvenilmez.
  - Rol değişikliği bir sonraki istekte geçerlidir; oturum kapatılmaz.
  - Servis hesapları yalnız entegrasyon uç noktalarını kullanır; arayüz yetkisi yoktur.
  - Sistem ayarlarını Admin dahi görmez.
- **HATA VE ISTISNA**
  - 403: kullanıcıya 'bu işlem için … yetkisi gerekir' ve kimden isteyeceği; teknik detay yok.
  - Çalışma sahibi değilken değişiklik denemesi: 'salt okunur' şeridi ve 'kopyasını aç' önerisi (öneri).
  - Rolü bilinmeyen oturum (bozuk kayıt): oturum kapatılır, Admin'e uyarı.
- **ETKISI VE TETIKLENENLER**
  - Menü ve buton görünürlüğü.
  - Kullanıcı yönetimi (88) ile rol atamaları.
  - Denetim izi (98).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Menü ve aksiyon görünürlüğü:** Arayüz Oturum açılışında ve rol değişince
- **Çalışma sahipliği:** Workspace.OwnerUserId Devralma (öneri) ya da sahibin kapatılmasıyla
- **Yetki önbelleği:** Sunucu oturumu Rol değişince bir sonraki istekte
- **ÖRNEK:** Ayşe (End user) uyarı listesini görür; 'Kapat' pasif, ipucu Key user yetkisi istediğini söyler; Excel'e aktarabilir. Mert (Key user) Cavide'nin çalışmasını salt okunur görür.

### 90 · Rol bazlı yetki · Yetki matrisi
<sub>24. Ekranlar ve fonksiyonlar · F90 · K Yönetim ve sistem · Mockup 1/2</sub>

![90 · Rol bazlı yetki · Yetki matrisi](mockups/m24f-0743-90-rol-bazli-yetki-yetki-matrisi.png)

- **Rol × fonksiyon grubu:** Dört rol, on bir grup; istisnalar (kendi çalışması, salt okunur) hücrede.
- **Sunucu doğrulaması:** Alt notta: arayüz görünürlük, güvenlik sunucuda.
- **Faz 1 sabit:** Matris kodda; görüntülenir ve Excel'e alınır; düzenleme Faz 2 önerisi.
- **Kurallar kartı:** End user, çalışma sahipliği ve 403 kuralı yan panelde.

### 90 · Rol bazlı yetki · End user'da pasif aksiyon
<sub>24. Ekranlar ve fonksiyonlar · F90 · K Yönetim ve sistem · Mockup 2/2</sub>

![90 · Rol bazlı yetki · End user'da pasif aksiyon](mockups/m24f-0744-90-rol-bazli-yetki-end-user-da-pasif-aksiyon.png)

- **Pasif butonlar:** Kaynağa git, Ata, Kapat gri; gizlenmez, nedeni ipucunda.
- **Üst şerit:** Rol ve kapsam her ekranda görünür.
- **Not alanı kilitli:** Yazılamayacağı alanın içinde yazar; boş değil.
- **Excel serbest:** Görüntüleme ve indirme End user'ın hakkı.

### 91 · Entegrasyon tanımı
<sub>24. Ekranlar ve fonksiyonlar · F91 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Tablo başına çekim yöntemini tanımlamak (Excel ya da SQL), entegrasyon veritabanına bağlanmak, view'ı atamak ve sözleşmeye uyduğunu denetlemek (K-130). Alan eşlemesi yoktur: view sözleşme kolonlarıyla birebirdir.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Yöntem, veritabanı ve view adı: System owner · çekim anahtarı, test ve önizleme: Admin ve üstü · Key user yöntem ve çekimi ekran 02'de salt okunur görür · End user görmez
  - Nereden: Menü 'Entegrasyon' (ekran 23) · Veri yükleme ekranı (ekran 02): Yöntem ve Çekim kolonları
- **01:** Bağlantı tek ayardır: entegrasyon veritabanının adı (aynı instance, Windows kimliği, şifre saklanmaz). 'Bağlantıyı test et' erişim, kimlik, bitti sinyali ve bütün view'ların uyumu adımlarını çalıştırır; test yalnız okur.
- **02:** Tablo satırında yöntem seçilir, yöntemi SQL ise view adı girilir; view gerçekten var olmalıdır. Değişiklikler tablonun Kaydet düğmesiyle toplu ve tek işlemde kaydedilir (K-132), denetim izine yazılır. Kullanıcıdan SQL alınmaz.
- **GIRDI**
  - `IntegrationDatabase` ayarı
  - `adm.IntegrationEntity`: yöntem, çekim anahtarı, view
  - Sözleşme: docs/03 `stg.*` tabloları
- **03:** Uyum denetimi: kolon adı birebir. Eksik zorunlu kolon ya da okunamayan view hata; eksik isteğe bağlı kolon, fazla kolon ve tip farkı uyarı. Sonuç 'Alan uyumu 14 / 15' olarak görünür: tam uyumda yeşil, yalnız isteğe bağlı kolon eksikse sarı, zorunlu kolon eksikse kırmızı. Tekrar eden anahtar alan uyumunu etkilemez, testte not olarak yazılır.
- **04:** Önizleme: 20 satır okunur, Excel'le aynı kontrol kodundan geçer; sorunlar satırda görünür, hiçbir şey yazılmaz.
- **05:** View sürümleri: her denetim ve okumada tanım okunur, değiştiyse yeni sürüm kaydedilir; uyum denetimi başarısız olsa da. Smartchain view oluşturmaz ve geri yüklemez; geri dönüş kurulumcunundur.
- **ÇIKTI**
  - Tablo başına yöntem, çekim ve view; kolon uyumu ve son durum
  - Test sonucu ve önizleme
  - View sürüm geçmişi · denetim izi

### 91 · Entegrasyon tanımı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F91 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Çekim yöntemi tablo başına tektir; `IntegrationEntity` satırı yoksa ya da yöntem boşsa tablo Excel sayılır. Excel'den yükleme her zaman açıktır.
  - Faz 1 yöntemleri Excel ve SQL; API Faz 1'de hiç görünmez, 11.5'te eklenir.
  - Çekim anahtarı bütün tablolarda kullanılabilir, yalnız SQL çekimini durdurur. Kapatırken sebep zorunlu; sebep, kişi ve tarih ipucunda; açarken uyarı.
  - Entegrasyon veritabanı Smartchain'in instance'ındadır; ERP tablolarına doğrudan bağlanılmaz, müşteri ETL'i ham tabloları doldurur. Smartchain yalnız okur.
  - Faz 1'de ERP'ye yazma yok; öneriler Excel ile çıkar (69).
  - View ile veri kuralı sınırı docs/03'te: Smartchain'in hiçbir zaman görmemesi gereken satır view'da, bugün dışarıda kalıp yarın girebilecek satır veri kuralıyla `IsActive` = Hayır (K-145).
- **HATA VE ISTISNA**
  - Test başarısız: hangi adımda (erişim, kimlik, sinyal, view) ve ne yapılacağı; ayar yine de kaydedilir.
  - View kalkmış ya da zorunlu kolon eksik: tablo çekimde hata, önceki ham veri korunur.
  - Sözleşme değiştiyse (ürün sürümü): satırda 'yeniden denetle'. Yeni sürüm zorunlu alan eklerse sürüm notunda 'view güncellemesi gerekir'.
  - Şifrelenmiş view: tanım okunamaz, sürüm tutulamaz, uyarı.
- **ETKISI VE TETIKLENENLER**
  - Veri çekme (01) kapsamı.
  - Ekran 02 ve 23 durumları; denetim izi.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez. Ayar bir sonraki çekimde geçerli olur.
- **ÖRNEK:** Rota: yöntem SQL, view `View_Routing`, 15 kolondan 14'ü uyuyor; `OverlapQty` isteğe bağlı, uyarı. Önizlemede bir satırda süre metin, satır hatası; view düzeltilir.
- **Mockup'tan farklar (3.3, K-130):** Aşağıdaki görseller eski tasarımdandır. Alan eşlemesi, dönüşüm listesi, 'Faz 1 dışı alan' etiketi, servis hesabı anahtar değiştirme, tanımı kaydetmeden önizleme ve tanım geri alma kalktı; `SC_*` adları yerine view; artımlı alan adımı yerine bitti sinyali; tablo içi düzenleme tablonun Kaydet düğmesiyle (K-132).

### 91 · Entegrasyon tanımı · Alan eşlemesi
<sub>24. Ekranlar ve fonksiyonlar · F91 · K Yönetim ve sistem · Mockup 1/3</sub>

![91 · Entegrasyon tanımı · Alan eşlemesi](mockups/m24f-0747-91-entegrasyon-tanimi-alan-eslemesi.png)

- **ERP alanı → sözlük alanı:** Her satırda dönüşüm ve durum; eşlenmemiş alan kırmızı.
- **Faz 1 dışı alanlar:** Set-up gibi alanlar gri etiketle; eşlenir ama kullanılmaz.
- **Zorunluluk kuralı:** İsteğe bağlı alan varsayılanla geçer; zorunlu eksikse varlık atlanır.
- **Önizleme butonu:** Kaydetmeden örnek veriyle görme.

### 91 · Entegrasyon tanımı · Bağlantı testi
<sub>24. Ekranlar ve fonksiyonlar · F91 · K Yönetim ve sistem · Mockup 2/3</sub>

![91 · Entegrasyon tanımı · Bağlantı testi](mockups/m24f-0748-91-entegrasyon-tanimi-baglanti-testi.png)

- **Adım adım:** Erişim, kimlik, şema, örnek okuma, artımlı alan; süreleriyle.
- **Örnek satırlar:** Eşlenmiş haliyle 3 satır; dönüşümün doğru çalıştığı görünür.
- **Yalnız okur:** Testin ham veriye yazmadığı bilgi kutusunda.
- **Son test kaydı:** Sonuç ekranda 'son test' olarak kalır.

### 91 · Entegrasyon tanımı · Önizleme ve doğrulama
<sub>24. Ekranlar ve fonksiyonlar · F91 · K Yönetim ve sistem · Mockup 3/3</sub>

![91 · Entegrasyon tanımı · Önizleme ve doğrulama](mockups/m24f-0749-91-entegrasyon-tanimi-onizleme-ve-dogrulama.png)

- **20 satır örnek:** Gerçek veriyle eşleme; referans hatası ve sıfır süre uyarısı.
- **Kaydetmeden önce:** Tanım henüz kaydedilmedi; alt başlıkta yazar.
- **Eşleme özeti:** Eşli alan sayısı ve dönüşümler kartta.
- **Geri dönüş:** Eşlemeye dön ya da tanımı kaydet.

### 92 · Zamanlanmış işler
<sub>24. Ekranlar ve fonksiyonlar · F92 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Gece akışını (çekim → validasyon ve yükleme → senaryolar) ve bakım işlerini (senaryo silme, ham veri temizliği, versiyon sıkıştırma) zamanlamak, aç / kapa, sıra ve bağımlılıkla yönetmek.

- **Uygulama (5.6, K-163, K-164):** uygulandı. Sistem ayarları → "Zamanlanmış işler" sekmesi: üst şeritte iki bekleme süresi (Vazgeç, Kaydet) ve "Yeni zamanlanmış iş"; ortak tabloda liste, seçilen işin geçmişi alt kartta (ana–detay); satır menüsünde düzenle (Admin'de görüntüle), şimdi çalıştır (System owner, onaylı) ve geçmiş. Pencerede adımlar: 1 · İş tanımı, 2 · Zamanlama, 3 · Veri çekimi, 4 · Veri aktarımı, 5 · Ham veri temizliği. Zincir sabittir: Veri çekimi → validasyon → aktarım → temizlik; teknik hata aktarımdan önce durdurur, veri bulgusu durdurmaz. Zamanlayıcı motor servisinin içindedir; zamanlanmış iş durunca ya da başlamayınca bağlam çubuğunda çip. Senaryolar, versiyon sıkıştırma ve 06:00 bitiş sınırı ilgili aşamalarda.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Admin ve üstü · 'şimdi çalıştır': Admin ve üstü
  - Nereden: Entegrasyon ve zamanlanmış işler ekranı · Gece senaryoları ekranı (senaryo sırası)
- **01:** Liste: iş, zaman, sonraki çalışma, son sonuç ve süre, aktif anahtarı.
- **02:** Düzenleme çekmecesi: saat ve günler, bağımlılık ('yüklemeden sonra'), kanal, öncelik; çakışma kontrolü aynı anda iki ağır işi engeller.
- **GIRDI**
  - İş tanımları: tür, saat ve günler, bağımlılık, kanal, öncelik, aktif
  - SystemSetting: bitiş sınırı (06:00), gece paralel senaryo (2)
  - Sunucu saati (kapalı ağda zaman sunucusu yok; sunucu saati referans)
- **03:** Gece akışı zinciri sabittir: 22:00 çekim → validasyon ve tam aktarım → senaryolar (sıra ve paralellik Gece senaryoları ekranında) → 06:00 bitiş sınırı.
- **04:** Zincir davranışı: çekim ya da yükleme hata verirse senaryolar son veri versiyonuyla 'eski veri' etiketiyle çalışır (parametre, 01); bir senaryo hata verirse diğerleri sürer.
- **05:** 'Şimdi çalıştır': iş gece kanalına anında girer; gece akışıyla çakışırsa sıraya alınır. Kapsam seçilir (yalnız çekim ya da tüm zincir).
- **ÇIKTI**
  - İş tanımları ve sonraki çalışma zamanları
  - Job kayıtları (her çalıştırma)
  - Denetim izi: tanım değişikliği ve elle tetikleme
- **06:** Bitiş sınırı aşılınca çalışan senaryo durdurulur, o ana kadarki en iyi çözüm saklanır (34); her çalışma Job tablosuna, sonuç ana sayfaya ve Sistem sağlığına yazılır.

### 92 · Zamanlanmış işler · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F92 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Zincir sırası değiştirilemez; yalnız saat, günler ve senaryo listesi değişir.
  - Zamanlar çakışamaz; sistem kaydetmeden kontrol eder.
  - Aktif / pasif tanımı silmez.
  - Hafta sonu çalışması parametredir (varsayılan açık).
  - Gece akışı saatinde (22:00–06:00) sürüm güncelleme (97) ve elle tam aktarım yapılamaz.
- **HATA VE ISTISNA**
  - İş başlatılamadı (işçi servisi kapalı): bir sonraki döngüde yeniden; Sistem sağlığı ve ana sayfaya uyarı.
  - Zincir ortasında hata: kalan adımların davranışı parametreyle (devam / dur).
  - Sunucu saati kayması (yaz saati): işler sunucu saatine göre; değişimde bir kez uyarı (öneri).
  - Çakışan tanım kaydedilemez; hangi işle çakıştığı yazılır.
- **ETKISI VE TETIKLENENLER**
  - Gece akışı (40), ana sayfa (82), Sistem sağlığı (94).
  - Job tablosu ve iş kuyruğu (93).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Sonraki çalışma zamanları:** Zamanlanmış iş listesi Saat, gün ya da aktiflik değişince
- **Gece akışı zinciri:** Job (planlanan) Senaryo listesi ya da sırası değişince (27, 28)
- **Bitiş sınırı tahmini:** Entegrasyon ekranı · zamanlama Senaryo süre bütçeleri değişince
- **Çakışma uyarıları:** Zamanlanmış iş listesi Yeni iş eklenince ya da saat değişince
- **ÖRNEK:** Veri çekme her gün 22:00; Pazar 03:00 ham veri temizliği zincir bitince çalışır. Cavide 15:12'de 'şimdi çalıştır' der: çekim + yükleme + 5 senaryo gündüz kanalında, tahmini bitiş 18:20.

### 92 · Zamanlanmış işler · İş düzenleme
<sub>24. Ekranlar ve fonksiyonlar · F92 · K Yönetim ve sistem · Mockup 1/2</sub>

![92 · Zamanlanmış işler · İş düzenleme](mockups/m24f-0752-92-zamanlanmis-isler-is-duzenleme.png)

- **Zincir görünür:** İşin zincirdeki yeri ve sonraki adımlar zaman çizgisinde.
- **Çakışma kontrolü:** Diğer işlerle çakışıp çakışmadığı kaydetmeden önce listelenir.
- **Sunucu saati:** Kapalı ağda zaman sunucusu yok; referans alt başlıkta.
- **Son çalışma:** Süre ve sonuç tanımın yanında; sorun varsa buradan görülür.

### 92 · Zamanlanmış işler · Şimdi çalıştır onayı
<sub>24. Ekranlar ve fonksiyonlar · F92 · K Yönetim ve sistem · Mockup 2/2</sub>

![92 · Zamanlanmış işler · Şimdi çalıştır onayı](mockups/m24f-0753-92-zamanlanmis-isler-simdi-calistir-onayi.png)

- **Kapsam seçimi:** Yalnız çekim ya da tüm zincir; tahmini süreler yanında.
- **Yan etkiler:** Açık çalışmalar, yeni versiyon ve senaryo silinmesi sarı kutuda.
- **Tahmini bitiş:** Alt başlıkta; kullanıcı beklemeyi planlar.
- **Bitiş sınırı:** Gündüz çalıştırmada uygulanmadığı belirtilir.

### 93 · İş kuyruğu yönetimi (öneri)
<sub>24. Ekranlar ve fonksiyonlar · F93 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Çalışan ve bekleyen işleri (gece senaryoları, aktif hesaplamalar, yüklemeler, büyük dışa aktarımlar) görmek; bekleyeni iptal etmek, çalışanı en iyi çözümle durdurmak, öncelik vermek. Daha önce konuşulmadı (öneri).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Görüntüleme: Key user ve üstü (kendi işleri), Admin ve üstü (tümü) · iptal: kendi işi Key user, başkasının işi Admin ve üstü
  - Nereden: Sistem sağlığı 'İş kuyruğu' · çalışma ekranı kuyruk durumu · üstteki iş şeridi
- **01:** Liste canlıdır (WebSocket): çalışan, kuyrukta, son 24 saatte tamamlanan; aktif hesaplama sayacı (2 / 3) ve tahmini bekleme.
- **02:** Bekleyen iş iptali: kuyruktan çıkar, sahibine nedeniyle bildirim; çalışma 'hesaplanmadı' kalır, önceki sonuç korunur.
- **03:** Çalışan motor işi: 'durdur ve en iyi çözümü sakla' (34) ya da 'iptal' (sonuç yok). Yükleme işleri durdurulamaz (ya hep ya hiç); yalnız beklenir.
- **GIRDI**
  - Job tablosu: tür, kanal, öncelik, durum, kim, ilerleme, kalp atışı, deneme sayısı
  - SystemSetting: eş zamanlı aktif hesaplama (3), işçi sayısı
  - Kullanıcı rolü
- **04:** Öncelik: Admin bekleyen işi öne alır; gece kanalı işleri gündüz kanalını bloke etmez (ayrı işçi havuzu, öneri).
- **05:** Takılı iş: kalp atışı 2 dk gelmezse 'yanıt vermiyor'; bir kez otomatik yeniden kuyruk (Attempt + 1), sonra hata ve Sistem sağlığı kaydı.
- **ÇIKTI**
  - Job durumu değişiklikleri
  - Sahibine bildirim
  - Denetim izi: iptal, durdurma, öne alma
- **06:** Kuyruk doluysa (3 aktif hesaplama) yeni istek bekler; çalışma ekranında sıra ve tahmini süre görünür.

### 93 · İş kuyruğu yönetimi (öneri) · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F93 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Yükleme işleri iptal edilemez.
  - İptal edilen hesaplamada çalışmanın önceki sonucu korunur; kullanıcı yeniden hesaplar.
  - Kendi işini herkes, başkasının işini yalnız Admin iptal eder; neden zorunlu.
  - Gece kanalında öne alma yok; sıra Gece senaryoları ekranından yönetilir.
  - Durdurulan motor işi 'en iyi çözüm' ile biter ve çalışmada 'erken durduruldu' etiketi taşır.
- **HATA VE ISTISNA**
  - Durdurma 30 sn içinde motor tarafından onaylanmazsa zorla sonlandırma; log ve Sistem sağlığı kaydı.
  - İşçi çökmesi: kalp atışı kaybı → yeniden kuyruk (en fazla 2 deneme), sonra hata.
  - İptal anında iş zaten başladıysa 'durdur' seçeneğine dönüştürülür; kullanıcıya sorulur.
- **ETKISI VE TETIKLENENLER**
  - Çalışma ekranı (46) kuyruk durumu ve bildirimleri.
  - Sistem sağlığı (94).
  - Denetim izi (98).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Kuyruk sırası ve bekleme tahmini:** Job İptal, öncelik ya da tamamlanma sonrası
- **Aktif hesaplama sayacı:** Sistem sağlığı · üst şerit İş başlayınca ve bitince
- **Çalışma durumu:** Workspace.CurrentPlanRunId İptal edilen hesapta önceki PlanRun geçerli kalır
- **İşçi havuzu kullanımı:** SystemSetting · Sistem sağlığı İşçi sayısı değişince (96)
- **Uygulama (2.5, K-107):** Görme ve başkasının işini iptal 93'te (Admin ve System owner); kendi işini görme ve iptal 48'de, bütün rollerde iş panelinden (K-100). Neden yalnız başkasının işinde zorunlu. Yükleme işi sıradayken de iptal edilemez. Her iş kuyruğa girerken kısa özetini yazar (`Job.Summary`): şimdilik Excel; öteki türler kendi adımlarında. Çalışan işi durdurma ve iptal 10.5'te; tahmini bekleme ve ayrı işçi havuzu kararı 10.13'te; iptalde çalışmanın durumu 8.2'de.
- **ÖRNEK:** Cavide'nin yeniden hesabı çalışıyor (0:42), Mert'inki kuyrukta. Admin gece akışını gündüz çalıştırmak için Mert'in bekleyen işini nedeniyle iptal eder; Mert bildirim alır, önceki sonucu korunur.
- **AÇIK KONU:** Gece kanalı ve hesaplama kanalı için ayrı işçi havuzu ayrılsın mı? Öneri: evet, gece işleri gündüzü bloke etmesin.

### 93 · İş kuyruğu yönetimi (öneri) · Çalışan iş aksiyonları
<sub>24. Ekranlar ve fonksiyonlar · F93 · K Yönetim ve sistem · Mockup 1/2</sub>

![93 · İş kuyruğu yönetimi (öneri) · Çalışan iş aksiyonları](mockups/m24f-0756-93-is-kuyrugu-yonetimi-oneri-calisan-is-aksiyonlari.png)

- **Satır menüsü:** Durdur ve en iyi çözümü sakla, iptal, log; öne alma yalnız bekleyende.
- **En iyi çözüm:** Durdurma sonuç verir; iptal vermez; fark menüde yazar.
- **Canlı liste:** Süre ve ilerleme WebSocket ile; sayfa yenileme yok.
- **Yetki:** Başkasının işi için seçenekler Admin olmayanlarda pasif.

### 93 · İş kuyruğu yönetimi (öneri) · İptal onayı
<sub>24. Ekranlar ve fonksiyonlar · F93 · K Yönetim ve sistem · Mockup 2/2</sub>

![93 · İş kuyruğu yönetimi (öneri) · İptal onayı](mockups/m24f-0757-93-is-kuyrugu-yonetimi-oneri-iptal-onayi.png)

- **Sonuç listesi:** Bildirim, çalışma durumu ve sayaç etkisi tek tek.
- **Neden zorunlu:** İş sahibinin bildiriminde görünür; keyfi iptal azalır.
- **Admin kuralı:** Başkasının işini yalnız Admin; denetim izi notu.
- **Önceki sonuç korunur:** Kullanıcı veri kaybetmez; yeniden hesaplar.

### 94 · Sistem sağlığı
<sub>24. Ekranlar ve fonksiyonlar · F94 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Uygulama, veritabanı ve motorun durumunu tek ekranda görmek: servisler, kuyruk, son çalışmalar ve süre trendleri, hatalar, disk. Kapalı ağda uzaktan izleme olmadığı için yerel gözlem noktası.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Admin ve üstü · System owner tüm detayı görür
  - Nereden: Menü 'Sistem sağlığı' · ana sayfa hata satırı bağlantısı · hata bildirimleri
- **01:** Üst kartlar: kuyruk, aktif hesaplama sayacı, son 7 gün hata, disk kullanımı; eşik aşımı kırmızı.
- **02:** Servis durumu: uygulama servisi, işçi servisi (meşgul işçi), SQL Server bağlantısı ve havuzu, zamanlayıcı, WebSocket bağlantı sayısı; son kalp atışıyla.
- **GIRDI**
  - Job (süre, durum, kalp atışı), SolverLog (çözüm süresi, boşluk, durum)
  - Servis kalp atışları: uygulama, işçi, SQL Server bağlantısı, zamanlayıcı, WebSocket
  - Disk ve veritabanı boyutu, versiyon sayısı; eşikler (SystemSetting)
- **03:** Son çalışmalar ve süre trendi: gece senaryoları ve hesaplamalar; süre bütçesine yaklaşma (bütçenin %90'ı) sarı, aşım kırmızı.
- **04:** Hatalar: zaman, bileşen, mesaj, sistem aksiyonu (otomatik tekrar, en iyi çözüm); satırdan detay çekmecesi ve 'destek paketine ekle' (95).
- **05:** Eşikler: disk %85, kuyruk bekleme > 10 dk, süre bütçesinin %90'ı → ekranda ve ana sayfada uyarı (öneri).
- **06:** Ekran canlıdır (WebSocket, 30 sn yedek yenileme); servis yanıt vermiyorsa son bilinen durum ve zamanı gösterilir.
- **ÇIKTI**
  - Görünüm; eşik uyarıları (ana sayfa)
  - Hata detayı ve çözüm logu özeti
  - Destek paketi (95) bağlantısı

### 94 · Sistem sağlığı · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F94 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Ekranda özet log; ham log yalnız destek paketinde.
  - Eşikler System owner ayarıdır.
  - Key user ve End user bu ekranı görmez; onlara kuyruk durumu çalışma ekranında yeter.
  - Hata kayıtları 90 gün saklanır (`SystemEventRetentionDays`), sonra silinir; log dosyaları 30 gün saklanır.
- **HATA VE ISTISNA**
  - Veritabanı bağlantısı yok: uygulama 'bakım' sayfası; ekran açılamaz, servis loglarına bakılır.
  - İşçi servisi kapalı: kuyruk büyür, kart kırmızı, ana sayfaya uyarı.
  - Kalp atışı gecikmesi (yük): 'yavaş' etiketi, 2 dk üstü 'yanıt vermiyor'.
- **ETKISI VE TETIKLENENLER**
  - Destek paketi (95), iş kuyruğu (93).
  - Ana sayfa (82) eşik uyarıları.
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Özet kartlar ve servis durumu:** Sistem sağlığı 30 sn ya da WebSocket olayında
- **Süre trendleri:** SolverLog · Job Her hesap bitince
- **Disk ve versiyon metrikleri:** Sistem sağlığı Yükleme (05), temizlik (09), sıkıştırma (07) sonrası
- **Eşik uyarıları:** Ana sayfa Eşik aşılınca (öneri)
- **Uygulama (2.5, K-106):** Hatalar `SystemEvent`'te; System owner teknik özeti de görür. Servisler: Uygulama, Motor, Veritabanı, Anlık bildirim. Eşikler Sistem ayarları'nda: disk ve kuyruk bekleme. Süre trendi ve bütçe rengi 10.13'te, zamanlayıcı 5.6'da, ana sayfa uyarısı 9.1'de, "Destek paketine ekle" 11.1'de. Hata detayı çekmece yerine ortak pencerede.
- **ÖRNEK:** Baz senaryosu son 7 gün 38–41 dk; bütçe 45 dk → %91, sarı. Kısıtlı malzeme 30 dk bütçeyi aştı, boşluk %4,7 ile en iyi çözüm saklandı; öneri bütçeyi 45 dk yapmak.

### 94 · Sistem sağlığı · Genel görünüm
<sub>24. Ekranlar ve fonksiyonlar · F94 · K Yönetim ve sistem · Mockup 1/2</sub>

![94 · Sistem sağlığı · Genel görünüm](mockups/m24f-0760-94-sistem-sagligi-genel-gorunum.png)

- **Servis durumu:** Beş servis, kalp atışı ve kapasite bilgisi; kırmızı olunca ilk bakılacak yer.
- **Süre trendi:** Senaryo sürelerinin bütçeye göre seyri; kesik çizgi bütçe.
- **Kuyruk ve hatalar:** Canlı kuyruk ve son hatalar sistemin ne yaptığıyla.
- **Eşikler:** Disk ve kuyruk eşikleri kartlarda; aşım kırmızı.

### 94 · Sistem sağlığı · Hata detayı
<sub>24. Ekranlar ve fonksiyonlar · F94 · K Yönetim ve sistem · Mockup 2/2</sub>

![94 · Sistem sağlığı · Hata detayı](mockups/m24f-0761-94-sistem-sagligi-hata-detayi.png)

- **Çözüm logu özeti:** Model boyutu, boşluk seyri, bütçe dolumu zaman damgalı.
- **Sistem aksiyonu:** En iyi çözüm saklandı, yeniden deneme yok; neden yazılı.
- **Öneri:** Bütçe ya da kapsam değişikliği; ilgili ekrana bağlantı.
- **Destek paketine ekle:** Hata kaydı pakete tek tıkla dahil edilir.

### 95 · Destek paketi
<sub>24. Ekranlar ve fonksiyonlar · F95 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Kapalı ağda uzaktan erişim olmadığından sorun incelemesi için log, ayar, sürüm ve iş kayıtlarını (isteğe bağlı anonim model girdisini) tek şifreli pakette dışa almak; biz paketi inceleyip çözüm üretiriz.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Admin ve üstü · model girdisi içeren paket: System owner onayı (öneri)
  - Nereden: Sistem sağlığı 'Destek paketi dışa al' · hata detayı 'Destek paketine ekle'
- **01:** Kapsam seçilir; hassas içerik uyarısı gösterilir. Şifre, anahtar ve lisans anahtarı hiçbir koşulda pakete girmez.
- **02:** Paket arka planda düşük öncelikle üretilir: loglar, SolverLog ve Job kayıtları, ayarlar (şifresiz), manifest (sürüm, şema, lisans özeti, SHA-256 özetleri); isteğe bağlı anonim model girdisi.
- **GIRDI**
  - Kapsam: zaman aralığı, ilgili hata kaydı, içerik seçimi (loglar, SolverLog ve Job, ayarlar, sürüm ve şema, model girdisi, veri kalitesi özeti)
  - Maskeleme kuralları (müşteri ve malzeme adları, öneri)
- **03:** Şifreli zip oluşur; parola ekranda bir kez gösterilir, saklanmaz.
- **04:** İçerik listesi ve boyut gösterilir; 'İndir'. Paket sunucuda 7 gün kalır.
- **05:** Paket, kurumun dosya aktarım kuralıyla bize ulaştırılır; parola ayrı kanaldan. Paket kimliği yazışmalarda referanstır.
- **06:** Oluşturma ve indirme denetim izine yazılır.
- **ÇIKTI**
  - Şifreli zip: loglar, csv kayıtlar, ayarlar, manifest, isteğe bağlı model girdisi
  - Paket kimliği ve kayıt (AuditLog)
  - Sistem sağlığında 'son paket' bilgisi

### 95 · Destek paketi · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F95 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Şifre, anahtar, lisans anahtarı asla pakette yok; ayarlar bu alanlar çıkarılarak alınır.
  - Model girdisi yalnız seçilirse ve anonimleştirilmiş (öneri); boyut sınırı 500 MB.
  - Paket şifreli; parola paketle aynı kanaldan gönderilmez.
  - 7 gün sonra sunucudan silinir; kayıt kalır.
  - Kullanıcı adları loglarda kalır (iz sürme için gerekli); kişisel veri başka içermez.
- **HATA VE ISTISNA**
  - Log dosyası kilitliyse kopya alınır; alınamazsa paket eksik işaretli üretilir ve eksik yazılır.
  - Disk yetersiz: üretim başlamaz, boyut ve gereken alan yazılır.
  - Üretim süresi aşımı (10 dk): kısmi paket ve uyarı.
  - Model girdisi anonimleştirilemiyorsa (eşleme eksik) o parça dışarıda bırakılır.
- **ETKISI VE TETIKLENENLER**
  - Denetim izi (98).
  - Sistem sağlığı 'son paket'.
  - Bizim tarafta inceleme; çözüm sürüm güncellemesi (97) ya da ayar değişikliği olarak döner.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez.
- **ÖRNEK:** Kısıtlı malzeme süre aşımı için paket: son 3 gün log, SolverLog #8841, ayarlar; 12,2 MB, parola ekranda. Paket SP-2026-1023-01 kurum içi aktarımla bize ulaşır, parola telefonla.

### 95 · Destek paketi · Kapsam seçimi
<sub>24. Ekranlar ve fonksiyonlar · F95 · K Yönetim ve sistem · Mockup 1/3</sub>

![95 · Destek paketi · Kapsam seçimi](mockups/m24f-0764-95-destek-paketi-kapsam-secimi.png)

- **İçerik onay kutuları:** Log, çözüm kayıtları, ayarlar, sürüm varsayılan; model girdisi isteğe bağlı.
- **Hassas veri notu:** Şifrelerin hariç tutulduğu, adların maskelendiği yazar.
- **İlgili hata:** Hata detayından gelinirse kayıt otomatik bağlanır.
- **Tahmin:** Boyut ve süre pencerenin altında.

### 95 · Destek paketi · Hazırlanıyor
<sub>24. Ekranlar ve fonksiyonlar · F95 · K Yönetim ve sistem · Mockup 2/3</sub>

![95 · Destek paketi · Hazırlanıyor](mockups/m24f-0765-95-destek-paketi-hazirlaniyor.png)

- **Adım adım:** Toplama, kayıtlar, ayarlar, manifest, zip; ilerleme çubuğu.
- **Düşük öncelik:** Aktif hesaplamaları yavaşlatmadığı bilgi kutusunda.
- **Arka planda:** Pencere kapatılır, üst şerit ilerlemeyi gösterir.
- **Paket kimliği:** Alt başlıkta; yazışmalarda referans.

### 95 · Destek paketi · Hazır ve indirme
<sub>24. Ekranlar ve fonksiyonlar · F95 · K Yönetim ve sistem · Mockup 3/3</sub>

![95 · Destek paketi · Hazır ve indirme](mockups/m24f-0766-95-destek-paketi-hazir-ve-indirme.png)

- **İçerik listesi:** Dosya, içerik ve boyut; ne gönderildiği belli.
- **Parola bir kez:** Kopyalanabilir; pencere kapanınca gelmez.
- **Ulaştırma adımları:** Kapalı ağ için 3 adım; parola ayrı kanaldan.
- **Saklama:** 7 gün sunucuda; kayıt denetim izinde.

### 96 · Sistem ayarları
<sub>24. Ekranlar ve fonksiyonlar · F96 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Yalnız bizim hesabımızın gördüğü ayarlar: veri sözlüğü (alan sınıfı, değer önceliği, Manuel, Senaryo), motor ayarları (çözücü, süre bütçeleri, işçi sayısı, eş zamanlı sınır), saklama süreleri, lisans ve sürüm.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: System owner (Admin'in ötesinde; Admin bu ekranı görmez)
  - Nereden: Menü 'Sistem ayarları'
- **01:** Veri sözlüğü: alan listesi; sınıf (ana veri / parametre / işlem verisi), değer önceliği sırası (elle, kural, ERP, varsayılan), Manuel (elle girilen değer öteki kaynakları ezer mi), Senaryo (alan çalışmada değiştirilebilir mi), Zorunlu, Varsayılan değer. Etki sayısı ve ne zaman geçerli olacağı gösterilir.
- **02:** Motor: çözücü seçimi (adaptör listesi; geliştirmede karar), süre bütçeleri (aktif hesaplama, gece senaryo bazında), işçi sayısı, eş zamanlı aktif hesaplama, gece paralel senaryo, LLM açıklama (Faz 1 kapalı).
- **GIRDI**
  - FieldDefinition (veri sözlüğü), SystemSetting (motor, saklama, eşikler, politikalar), License, sürüm bilgisi
  - Çözücü adaptörü listesi
  - Kuyruk durumu (uygulama zamanı için)
- **03:** İşçi sayısı gibi servis gerektiren değişiklikler kuyruk boşalınca uygulanır; onay penceresi ayar adını yazdırır (yanlışlıkla değişim önlenir).
- **04:** Saklama: ham veri (7 gün), senaryo (gece), versiyon sıkıştırma (90 gün), destek paketi (7 gün), hata kayıtları (90 gün).
- **ÇIKTI**
  - Güncel SystemSetting, FieldDefinition, License kayıtları
  - Servis yeniden başlatma (gerekirse) ve etkilenen işlerin listesi
  - Silinemez denetim izi kayıtları
- **05:** Lisans: çevrimdışı imzalı dosya yüklenir, imza yerelde doğrulanır; kullanıcı sayısı ve bitiş; 30 gün kala uyarı.
- **06:** Sürüm: mevcut sürüm, değişiklik notu, güncelleme (97). Her değişiklik denetim izine silinemez kayıt olarak yazılır.

### 96 · Sistem ayarları · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F96 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Admin dahil hiçbir rol bu ekranı görmez.
  - Veri sözlüğü sınıf değişikliği (ör. ana veri → parametre) büyük etkidir: bir sonraki yüklemede uygulanır, açık çalışmalar kendi versiyonunda kalır.
  - Süre bütçesi en az 1 dk; eş zamanlı aktif hesaplama 1–6; işçi sayısı sunucu çekirdeğini aşamaz.
  - Lisans bitişinde giriş engellenmez, yeni çalışma açılamaz (öneri).
  - Çözücü değişikliği yalnız kuyruk boşken ve test hesabı geçince.
- **HATA VE ISTISNA**
  - Lisans imzası geçersiz ya da müşteri eşleşmiyor: yüklenmez, neden yazılır.
  - Çözücü adaptörü bulunamadı ya da test hesabı başarısız: eski çözücü kalır.
  - İşçi servisi yeniden başlatılamadı: eski ayara dönülür, Sistem sağlığı kaydı.
  - Veri sözlüğünde zorunlu alan kaldırma: ekranlar ve kurallar bu alanı kullanıyorsa engellenir, liste gösterilir.
- **ETKISI VE TETIKLENENLER**
  - Yükleme (05) değer öncelikleri; Senaryo işaretli alanlar (55).
  - Motor (29–39) ve kuyruk (93).
  - Kullanıcı sınırı (88); zamanlanmış saklama işleri (09, 07).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Alan öncelikleri ve değer kaynağı:** FieldValueSource Veri sözlüğü değişince; bir sonraki yüklemede ya da 'şimdi uygula' ile
- **Senaryo işaretli alan listesi:** WorkspaceOverride izinleri Anında
- **İşçi havuzu ve eş zamanlı sınır:** Job işleyici Kuyruk boşalınca servis yeniden başlar
- **Süre bütçeleri:** PlanRun Bir sonraki hesaptan itibaren
- **Lisans sayaçları:** License · Kullanıcılar ekranı Lisans yüklenince
- **Saklama işleri:** Zamanlanmış işler Süre değişince sonraki çalışmada
- **Uygulama (2.4, K-104, K-105):** Şimdilik veri sözlüğünde yalnız etiket düzenlenir; öteki alanlar pencerede pasif form öğesidir (liste, onay kutusu, metin kutusu), alan açıklaması salt okunurdur (`Description`, docs/02 AÇIKLAMA'dan); düzenleme, kilitler, etki sayısı ve "Şimdi uygula" 5.1'de. Değer önceliği sürüklenmez (docs/02 modeli). Şifre ve oturum ayarları bu ekrandadır. Motor ayarları 10.13'te, lisans 11.3'te, sürüm güncelleme 11.2'de.
- **ÖRNEK:** Kaynak.Verim için öncelik manuel > kural > ERP, Senaryo işaretli. İşçi sayısı 8 → 12: kuyruktaki 1 iş bitince servis yeniden başlar. Lisans 12 → 20 kullanıcı, 2027 sonuna kadar.

### 96 · Sistem ayarları · Veri sözlüğü alanı
<sub>24. Ekranlar ve fonksiyonlar · F96 · K Yönetim ve sistem · Mockup 1/3</sub>

![96 · Sistem ayarları · Veri sözlüğü alanı](mockups/m24f-0769-96-sistem-sahibi-ayarlari-veri-sozlugu-alani.png)

- **Sıralanabilir öncelik:** Elle, kural, ERP, varsayılan sürükleyerek sıralanır; üstteki kazanır.
- **Anahtarlar:** Manuel ve Senaryo tek bakışta.
- **Etki sayısı:** Kaç kayıt etkilenir, ne zaman geçerli; 'şimdi uygula' seçeneği.
- **Açık çalışmalar:** Kendi versiyonunda kaldığı notta yazar.

### 96 · Sistem ayarları · Motor ayarı onayı
<sub>24. Ekranlar ve fonksiyonlar · F96 · K Yönetim ve sistem · Mockup 2/3</sub>

![96 · Sistem ayarları · Motor ayarı onayı](mockups/m24f-0770-96-sistem-sahibi-ayarlari-motor-ayari-onayi.png)

- **Şu an → yeni:** Her ayar için eski, yeni ve ne zaman geçerli.
- **Servis etkisi:** Yeniden başlatma, çalışan iş ve bekleme süresi kırmızı kutuda.
- **Yazarak onay:** Ayar adını yazmadan Uygula çalışmaz.
- **Silinemez iz:** System owner işlemi denetim izinde kalıcı.

### 96 · Sistem ayarları · Lisans yükleme
<sub>24. Ekranlar ve fonksiyonlar · F96 · K Yönetim ve sistem · Mockup 3/3</sub>

![96 · Sistem ayarları · Lisans yükleme](mockups/m24f-0771-96-sistem-sahibi-ayarlari-lisans-yukleme.png)

- **Çevrimdışı doğrulama:** İmza yerelde kontrol edilir; internet gerekmez.
- **Mevcut → yeni:** Kullanıcı, bitiş, modüller karşılaştırmalı.
- **Bitiş davranışı:** Giriş engellenmez, yeni çalışma açılmaz; önceden yazılı.
- **Uyarı süresi:** 30 gün kala ana sayfada.

### 97 · Sürüm güncelleme (öneri)
<sub>24. Ekranlar ve fonksiyonlar · F97 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Kapalı ağda yeni Smartchain sürümünü imzalı kurulum paketiyle güvenle uygulamak: ön kontrol, bakım modu, yedek, şema geçişi, servisler, sağlık kontrolü ve gerekirse otomatik geri alma. Daha önce konuşulmadı (öneri).

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: System owner (yerinde biz ya da bizim gözetimimizde müşteri BT'si)
  - Nereden: Sistem ayarları 'Sürüm' sekmesi · (sunucudaki kurulum aracı aynı adımları çalıştırır)
- **01:** Paket yüklenir; imza ve sürüm zinciri doğrulanır (atlanan ara sürüm varsa paket zinciri ister).
- **02:** Ön kontrol: disk, yedek alınabilirliği, şema geçişi kuru çalıştırma, çalışan iş ve açık çalışma sayısı, gece akışı penceresi dışında olma.
- **03:** Bakım modu: yeni giriş kapanır, kullanıcılara 10 dk uyarı, kuyruk boşalır, kaydedilmemiş değişiklikler taslak olarak saklanır.
- **GIRDI**
  - İmzalı kurulum paketi: uygulama, işçi, şema geçiş betikleri, değişiklik notu
  - Mevcut sürüm ve şema sürümü; yedek alanı; bakım penceresi
  - Kuyruk ve oturum durumu
- **04:** Yedek: veritabanı tam yedek + uygulama klasörü; yedek alınamazsa güncelleme başlamaz.
- **05:** Uygula: dosyalar kopyalanır, şema geçişi işlem içinde çalışır, servisler yeniden başlar.
- **06:** Sağlık kontrolü: giriş, ana sayfa, küçük test hesabı; geçmezse yedekten otomatik geri alma; geçerse bakım modu kapanır, kullanıcılara sürüm notu gösterilir. Tümü denetim izine yazılır.
- **ÇIKTI**
  - Yeni sürüm ve şema; yedek
  - Güncelleme raporu (adımlar, süreler, sonuç)
  - Denetim izi; kullanıcı sürüm notu

### 97 · Sürüm güncelleme (öneri) · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F97 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - İmzasız ya da zinciri bozuk paket uygulanmaz.
  - Gece akışı saatinde (22:00–06:00) güncelleme yapılmaz.
  - Geri alma tek adım: son yedek.
  - Veri versiyonları, onaylı planlar ve denetim izi şema geçişinde korunur; geçiş betikleri bunlara dokunmaz.
  - Kullanıcı bildirimi ve bakım penceresi zorunludur.
- **HATA VE ISTISNA**
  - Şema geçişi hata: işlem geri alınır, eski sürüm ve yedek geçerli; log pakete eklenir.
  - Servis başlamadı: 2 deneme, sonra otomatik geri alma.
  - Sağlık kontrolü başarısız: otomatik geri alma, System owner'a özet.
  - Yedek alınamadı: güncelleme başlamaz, disk ve neden yazılır.
- **ETKISI VE TETIKLENENLER**
  - Bakım modu ve oturumlar (89).
  - Kuyruk (93) boşaltılır.
  - Yeni alanlar veri sözlüğüne varsayılanla eklenir (96).
- **YENİDEN HESAPLANACAK ALANLAR:** Alan Nerede Ne zaman / neden
- **Veritabanı şeması:** Şema geçiş betikleri Güncellemede; mevcut veri korunur
- **Veri sözlüğü varsayılanları:** FieldDefinition Yeni alan geldiğinde varsayılan ayarla eklenir
- **Türetilmiş alanlar:** Material (LLC) vb. Geçiş gerektiriyorsa güncelleme sonrası tek seferlik yeniden hesap
- **Önbellekler ve yetki matrisi:** Sunucu Servisler yeniden başlayınca
- **ÖRNEK:** 1.0.3 → 1.1.0: ön kontrolde 1 çalışan iş bekleniyor; bakım modu 15:42, yedek 3,1 GB, şema geçişi 3 betik, sağlık kontrolü geçti, 15:51 kullanıcılar sürüm notuyla geri döner.

### 97 · Sürüm güncelleme (öneri) · Paket ve imza
<sub>24. Ekranlar ve fonksiyonlar · F97 · K Yönetim ve sistem · Mockup 1/3</sub>

![97 · Sürüm güncelleme (öneri) · Paket ve imza](mockups/m24f-0774-97-surum-guncelleme-oneri-paket-ve-imza.png)

- **İmza ve zincir:** Yayıncı imzası ve sürüm sırası doğrulanmadan ilerlenmez.
- **İçerik ve not:** Paketin içinde ne var, neler değişiyor; karar vermeden önce.
- **Zaman kuralı:** Gece akışı penceresinde yapılamayacağı sarı notta.
- **Kapalı ağ:** Paket kurum içi aktarımla gelir; indirme yok.

### 97 · Sürüm güncelleme (öneri) · Ön kontrol
<sub>24. Ekranlar ve fonksiyonlar · F97 · K Yönetim ve sistem · Mockup 2/3</sub>

![97 · Sürüm güncelleme (öneri) · Ön kontrol](mockups/m24f-0775-97-surum-guncelleme-oneri-on-kontrol.png)

- **Adım göstergesi:** Paket, ön kontrol, bakım, uygula, sağlık; nerede olduğu belli.
- **Kontrol listesi:** Geçen, bekleyen ve uyarı; çalışan iş bitmeden ilerlenmez.
- **Bakım modu etkisi:** Giriş kapanması, oturum sonu, taslak saklama bilgi kutusunda.
- **Onay butonu:** Süreyi (10 dk) adında taşır.

### 97 · Sürüm güncelleme (öneri) · Uygulama ve geri alma
<sub>24. Ekranlar ve fonksiyonlar · F97 · K Yönetim ve sistem · Mockup 3/3</sub>

![97 · Sürüm güncelleme (öneri) · Uygulama ve geri alma](mockups/m24f-0776-97-surum-guncelleme-oneri-uygulama-ve-geri-alma.png)

- **Zaman damgalı adımlar:** Yedek boyutu ve süreleri; şema geçişi işlem içinde.
- **Otomatik geri alma:** Sağlık kontrolü geçmezse yedekten; süresi yazılı.
- **Elle geri al:** Her adımda buton; bakım modu üst şeritte.
- **Arka planda:** Pencere kapatılabilir; durum şeritte.

### 98 · Denetim izi (öneri)
<sub>24. Ekranlar ve fonksiyonlar · F98 · K Yönetim ve sistem · Çalışma prensibi 1/2</sub>

- Veri, parametre, plan, kullanıcı ve sistem değişikliklerinin merkezi, yalnızca eklenen ve silinemeyen kaydı: kim, ne zaman, neyi, eski ve yeni değer. Değişiklik geçmişi (14) ve dışa aktarım izi (87) bu kaynaktan okur. Daha önce konuşulmadı (öneri); AuditLog veri modelinde var.

#### NASIL ÇALIŞIR

- **KIM VE NEREDEN**
  - Kim: Görüntüleme: Admin ve üstü (tümü) · Key user: kendi kayıtları (öneri) · yazma: sistem (her değişiklikte)
  - Nereden: Yönetim menüsü 'Denetim izi' (Admin ve üstü) · kayıt ekranlarındaki 'Değişiklik geçmişi' · Raporlar 'Dışa aktarım izi'
- **01:** Her yazma işlemi (manuel değer, kural, parametre, yayın, uyarı kapatma, kullanıcı, ayar, dışa aktarım, giriş, iş iptali) aynı veritabanı işlemi içinde AuditLog'a yazılır; yazılamazsa işlem geri alınır.
- **02:** Toplu otomatik işlemler (yükleme, kural uygulama) tek özet kayıt (varlık, sayılar) bırakır; satır bazlı eski ve yeni değer veri versiyonlarında (07) tutulur.
- **GIRDI**
  - AuditLog: UserId, At, Action, ObjectType, ObjectKey, OldValue, NewValue; bağlam (çalışma, plan hesabı, iş)
  - Filtreler: tarih, kullanıcı, nesne tipi, işlem, nesne anahtarı
- **03:** Liste: filtre (tarih, kullanıcı, nesne, işlem) ve nesne anahtarı araması; satır seçilince detay: eski ve yeni değer, bağlı kayıtlar (çalışma, iş, yayın), ilgili kayda bağlantı.
- **04:** 'Bu nesnenin tüm geçmişi': aynı nesne anahtarına ait kayıtlar zaman sırasında.
- **05:** Kayıtlar yalnızca eklenir; uygulama kullanıcısının veritabanında güncelleme ve silme yetkisi yoktur.
- **ÇIKTI**
  - AuditLog kayıtları; filtreli liste ve detay
  - Nesne geçmişi görünümü
  - Excel çıktısı (iz bırakır)
- **06:** Saklama süresiz; Excel'e aktarma iz bırakır. Özet zinciri (hash) ile kurcalama tespiti Faz 2 önerisi.

### 98 · Denetim izi (öneri) · kurallar ve etkiler
<sub>24. Ekranlar ve fonksiyonlar · F98 · K Yönetim ve sistem · Çalışma prensibi 2/2</sub>

- **KURALLAR VE SINIRLAR**
  - Görüntüleme iz bırakmaz; yazma bırakır.
  - Kimse izi değiştiremez ve silemez; Key user yalnız kendi kayıtlarını görür, Admin ve System owner tümünü, End user görmez.
  - End user'ın işlemleri giriş, dışa aktarım ve paylaşılan görünüm değişiklikleridir.
  - Denetim kaydı yazılamazsa asıl işlem başarısız olur (denetim bütünlüğü).
  - Yükleme ve kural uygulaması özet kayıt; satır detayı veri versiyonunda.
- **HATA VE ISTISNA**
  - AuditLog yazılamıyor (disk, kilit): işlem geri alınır, kullanıcıya 'denetim kaydı yazılamadı', Sistem sağlığı kırmızı.
  - Liste sorgusu büyük: tarih daraltma istenir; dışa aktarım arka planda.
  - Nesne silinmiş ya da pasif: 'kayda git' pasif, geçmiş yine görünür.
- **ETKISI VE TETIKLENENLER**
  - Değişiklik geçmişi (14), dışa aktarım izi (87), uyarı geçmişi (83) aynı kaynaktan.
  - Sistem sağlığı (94) yazma hatasında uyarır.
- **YENİDEN HESAPLANACAK ALANLAR:** Yeniden hesap gerektirmez; yalnızca eklenen kayıt. Nesne geçmişi ve filtreli listeler istek üzerine sorgulanır.
- **Uygulama (2.6, K-108, K-109):** Silinemezlik veritabanı yetkisiyle: uygulama hesabında `adm.AuditLog` için güncelleme ve silme yok. System owner kayıtlarında kimlik gizli, işlem görünür. Detay çekmece yerine ortak pencerede. "Bağlı kayıtlar" ve "Kayda git" 6.3 ve 8.x'te, yüklemelerin özet kaydı 5.2'de, yayın kayıtları 8.12'de, özet zinciri Faz 2'de. Mockup'taki "Silinemez" etiketi alınmadı: bütün kayıtlar silinemez, etiket bir şey ayırt etmez. Eski ve Yeni değerde anahtarlar ve bilinen değerler Türkçe ("Neden: Hatalı şifre · Kalan deneme: 1"), ayar kayıtlarında Nesne formdaki ad ("Disk uyarı eşiği (%)"); ham kolonlar saklandığı gibi.
- **ÖRNEK:** Cavide G-120 H45 üretimini 40 → 45 yaptı (09:20). Kayıt: kim, çalışma, eski/yeni değer; bağlı kayıtlar: değişiklik izi, yeniden hesap işi ve bu değeri içeren yayın v15.

### 98 · Denetim izi (öneri) · Liste ve filtre
<sub>24. Ekranlar ve fonksiyonlar · F98 · K Yönetim ve sistem · Mockup 1/2</sub>

![98 · Denetim izi (öneri) · Liste ve filtre](mockups/m24f-0779-98-denetim-izi-oneri-liste-ve-filtre.png)

- **Tek kaynak:** Veri, plan, kullanıcı, sistem ve giriş kayıtları aynı listede; işlem türü sütunda.
- **Eski → yeni:** Değer değişimi satırda okunur; detay çekmecede.
- **Özet kayıt:** Yükleme gibi toplu işlemler tek satır; detay veri versiyonunda.

### 98 · Denetim izi (öneri) · Kayıt detayı
<sub>24. Ekranlar ve fonksiyonlar · F98 · K Yönetim ve sistem · Mockup 2/2</sub>

![98 · Denetim izi (öneri) · Kayıt detayı](mockups/m24f-0780-98-denetim-izi-oneri-kayit-detayi.png)

- **Eski ve yeni:** Renkli iki kutu; kaynağı (model, elle, kilitli) etiketle.
- **Bağlı kayıtlar:** Değişiklik izi, yeniden hesap işi ve yayın zincir halinde.
- **Nesne geçmişi:** Aynı nesnenin tüm değişiklikleri tek tıkla.
- **Bütünlük notu:** Yalnızca ekleme; hash zinciri Faz 2 önerisi.
