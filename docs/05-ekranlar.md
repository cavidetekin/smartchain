# Ekranlar (MDD adım 24 · ekran listesi ve ekran mockupları)

Kaynak: Master Design Document (MDD) 26.10.2026. Bu dosya desteden üretilmiştir; değişiklik önce burada yapılır, deste dilim sonlarında buradan güncellenir (K-54).

### 24. Ekranlar ve fonksiyonlar
<sub>tamamlandı</sub>

- **Ne yapılacak:** Üç başlıkta: (1) ekran listesi ve açıklamaları, (2) fonksiyon listesi ve açıklamaları, (3) her ekran için mockup tasarım. Ekranlar 23. adımdaki arayüz prensiplerine uyar. Çıktı: ekran envanteri, fonksiyon listesi, mockuplar
  - Bu adımın slaytları
  - 01–04 Ekran listesi
  - 05–12 Fonksiyon listesi
  - 13–37 Mockup · ekran 01–25
  - 38–78 Prensip · A Veri alma
  - 79–130 Prensip · B Ana veri ve veri kuralları
  - 131–164 Prensip · C Parametre
  - 165–207 Prensip · D Planlama motoru (arka planda)
  - 208–251 Prensip · E Senaryo ve çalışma
  - 252–320 Prensip · F Manuel planlama
  - 321–349 Prensip · G Malzeme ve öneriler
  - 350–379 Prensip · H Analiz
  - 380–404 Prensip · I Yayın
  - 405–432 Prensip · J Takip ve rapor
  - 433–483 Prensip · K Yönetim ve sistem
- **Kararlar**
  - K-42  Manuel planlama dört görünümle yapılır: ürün bazlı, kaynak bazlı, sipariş bazlı ve bucket bazlı Gantt (sürükle-bırak). Dördü aynı planın farklı yüzleridir.
  - K-43  Planlama ekranları bir çalışmanın içinde açılır; End user onaylı planı salt okunur görür.
- **Açık konular**
  - A-19  Fonksiyon listesi, prensipleri ve mockupları ilk taslak; öneri olanlar konuşulacak.
  - A-20  Mockuplar ilk taslak; ekran ekran gözden geçirilecek.

### Ekran listesi
<sub>24. Ekranlar ve fonksiyonlar · Ekran listesi · 1/4</sub>

#### BAŞLANGIÇ

- **01 · Ana sayfa:** Gece akışının özeti (hangi senaryo bitti, hata verdi), kritik uyarılar, dünden bugüne veride ve planda ne değişti.

#### VERI

- **02 · Veri yükleme:** Çekilen veriyi görme, doğrulama sonucu, tam ya da kısmi aktarım, veri aktarım geçmişi.
- **28 · Dünden bugüne:** Ham veride tablo başına dünden bugüne satır sayısı değişimi; yeni gelen, gelmeyen ve güncellenen kayıtlar (5.5b, K-159).
- **03 · Ana veri ekranları:** Kaynak, malzeme, ürün ağacı, rota, tedarikçi, müşteri, proje, takvim, vardiya… Her değerin kaynağı (ERP, kural, elle) görünür; elle düzeltme yapılır.
- **29 · İşlem verisi:** Satış siparişi, tahmin, proje, stok, ödünç, üretim siparişi, satın alma siparişi ve çalışan izni; aktarılan veri, salt okunur (6.1, K-169).
- **04 · Veri kuralları:** Tablo başına sıralı veri kuralları; kural penceresi (koşul, sonuç, seçenek), sıra, aç / kapa, kuralları yeniden uygula (K-141, K-142).
- **27 · Validasyon kuralları:** Staging'de hangi durumun Hata, Uyarı ya da Bilgi olduğu: yapısal kontroller, hazır kurallar, kullanıcı kuralları; tablo başına hata eşiği (K-136).
- **05 · Veri kalitesi:** Ana veri ve işlem verisi uyarıları; düzeltme listesi.

#### PARAMETRE

- **06 · Parametreler:** Seçili senaryonun parametreleri: model, hedefler, talep, malzeme, kapasite, planlama ufku, plan kararlılığı (K-175).
- **30 · Kapasite yönetimi:** Seçili senaryonun kapasitesi: kaynak grubu × dönem özeti (çalışma günü, duruş, günlük kapasite, verimlilik, toplam ve kullanılabilir kapasite, ek mesai limiti); çalışma düzeni, bakım ve duruş, verimlilik, fabrika takvimi ve ek mesai limiti girişleri (7.9, K-185). Menüde Parametreler ile Senaryolar arasında. 7.9a: Kapasite özeti sekmesi uygulandı (7.9a; sürüm 0.47.0, geçiş 0067, K-185, K-186); giriş sekmeleri ve kartlar uygulandı (7.9b; sürüm 0.48.0, K-187); Geçerlilik görünümü (tablo seçimi Kayıtlar · Geçerlilik, zaman çubuğu) uygulandı (7.9c; sürüm 0.49.0, K-188).
- **31 · Model kısıtları:** Seçili senaryoda kaynak grubunun model kısıtları: kısıtsız kapasite çarpanı ve hedef doluluk (7.10, K-189). İkinci sekme "Tedarikçi limiti": satın alınan malzemede tedarikçi üst limiti ve tedarikçi kapanışı; Kayıtlar · Geçerlilik (7.12, K-191). Üçüncü sekme "Malzeme blokajı": malzeme için belli tarihlerde yeni tedarik planı çıkarılmaz; Kayıtlar · Geçerlilik (7.13, K-193; fonksiyon 99). Menüde Kapasite yönetimi ile Senaryolar arasında. Sekmeli (bu adımda tek sekme "Kaynak grubu"); her kaynak grubu bir satır, değer hücreye yazılır. Fonksiyon 103. 7.10: demo bekliyor.
- **32 · Öncelik yönetimi:** Seçili senaryoda müşteri, proje ve sipariş satırının öncelik grubu (1–5); sekmeler Müşteri · Proje · Sipariş; kartta kaydın siparişleri ve tahminleri ya da siparişin müşterisi ve projesi; geçerli öncelik grubu ve kaynağı hesaplanır (7.14a, K-195). Menüde Model kısıtları'nın altında. Fonksiyon 25. Durum: demo bekliyor (7.14a, K-195).
- **07 · Senaryolar:** Senaryoların listesi ve yönetimi: yeni senaryo (kopyalayarak), gece çalışsın ve gece sırası, Baz'ı izler, pasif, silme (K-177).

### Ekran listesi
<sub>24. Ekranlar ve fonksiyonlar · Ekran listesi · 2/4</sub>

#### PLANLAMA

- **08 · Senaryo karşılaştırma:** Senaryoların plan versiyonları, durumu ve metrikleri; yan yana karşılaştırma; çalışma açma. **Raporlar'a taşındı (K-204):** Senaryo karşılaştırma ayrı ekran değildir; Raporlar altında "Senaryo karşılaştırma raporu" olur (geliştirme 9.7). Metin eski tasarımdır.
- **09 · Çalışma:** Bir senaryo üzerindeki çalışma alanı: özet metrikler, yapılan değişiklikler, yeniden hesap, yayın. 10–19 numaralı ekranlar bu bağlamda açılır. **Çalışma katmanı kalktı (K-207):** "Çalışma" (çalışma aç / kaydet / at, `Workspace`, `WorkspaceOverride`) yoktur; her şey senaryoya bağlıdır, kişisel deneme için kullanıcı kendi senaryosunu açar. Müdahale aynı planın üstünde, ayrı alanlarda yapılır. Bu metin eski tasarımdır; 8.6 Müdahale altyapısı adımında yeniden ele alınır.
- **10 · Kaynak doluluk raporu:** Kaynak grubu × dönem doluluğu; detaya iniş. **Geliştirme 8.2 (K-213):** yalnız kaynak grubu düzeyi; sekmeler Isı haritası (Gantt; hazır görünümler Doluluk · Ek mesaili doluluk), Kapasite doluluk (pivot; Standart · Detaylı · Darboğazlar) ve Özet (tablo); detay alttaki panelde (Grafik · Dönem özeti · Planlı işler · Duruşlar · Çalışma düzeni); Isı haritasında çoklu seçim (Ctrl + tık, satır başlığı; K-213 madde 12). Prensip slaytındaki "Dünden farkı" 9.8'de ayrı ekran; gün · hafta · ay seçimi yok (eksen plan dönemleri).
- **11 · Ürün bazlı planlama:** Ürün × dönem: talep, üretim, stok projeksiyonu, kümülatif eksik; üretim miktarı girilir. Gantt görünümünde sürükle-bırak (59, dönemler arası) ve bölme / birleştirme (60) (eski ekran 14'ten; K-213 madde 13).
- **12 · Kaynak bazlı planlama:** Kaynak × dönem: yükü taşıma, alternatif kaynağa ya da fasona aktarma, kaynak parametrelerini geçici değiştirme. Gantt görünümünde sürükle-bırak (59, dönemler arası; kaynak satırları arası değil, alternatif gruba aktarma sağ tıkla) ve bölme / birleştirme (60) (eski ekran 14'ten; K-213 madde 13).
- **13 · Sipariş bazlı planlama:** Sipariş satırları, planlanan tarih, gecikme ve nedeni; öncelik, hedef tarih, koruma, manuel pegging.
- **14 · Gantt (bucket bazlı):** **Ekran olarak kalktı (K-213 madde 10):** Gantt her listenin görünüm kipidir (docs/12 "Gantt standardı"); Kaynak doluluk › Isı haritası Gantt'ı kullanır. Fonksiyon 59 ve 60'ın ikisi de hem 11 Ürün bazlı hem 12 Kaynak bazlı planlamanın Gantt görünümüne taşındı (8.7, 8.8; 59 her ikisinde yalnız dönemler arası; K-213 madde 13). Aşağıdaki eski metin tasarım kaydıdır. Kaynak ya da sipariş satırlı; dönem sınırına oturan sürükle-bırak, bölme, sabitleme. **Gantt altyapısı (K-208, geliştirme 8.1):** Gantt ayarlanabilir ortak bir altyapıdır (satır tablosu + senaryonun plan dönemleri + bir ya da birden çok kutu ekseni; docs/12 "Gantt standardı"). Bu ekran onun ilk kullananıdır: Standart görünümle açılır (Gantt'ı ısı haritası hazır ayarı); görünümler ve Gantt ayarı kullanıcının (ayar paneli, `view.gantt`; 8.1b); odak, pegging okları, sürükle-bırak olayı ve PNG 8.1c; "Isı haritası" ve "Kaynak grubu" 8.2'de Kaynak doluluk'un sekmeleri olur, "Sipariş" 8.4'te. Mockup'taki sabit iki görünüm (kaynak · sipariş) yerine görünümler ayardır. Sürükle-bırak, bölme ve sabitleme müdahaledir (8.10, 8.11).

### Ekran listesi
<sub>24. Ekranlar ve fonksiyonlar · Ekran listesi · 3/4</sub>

#### PLANLAMA

- **15 · Malzeme planı:** Malzeme × dönem: brüt ihtiyaç, arz, stok projeksiyonu, eksik; proje ve ortak stok kırılımı. **8.3 (K-214):** sekmeler Stok haritası (Gantt) · Malzeme durumu (pivot) · Özet (tablo); alttaki detay Grafik · Dönem özeti · Hareketler · Tedarik planı · Pegging; kayıttan açılan Pegging zinciri tam pencerede (docs/12 "Malzeme planı"). Proje ve ortak stok kırılımı (alokasyon dönem tablosu) bekleyen konu.
- **33 · Talep karşılama** (8.4, K-216; yeni okuma ekranı; uygulandı): Siparişlerin ve tahminlerin plandaki karşılanması: malzeme × dönem karşılama haritası (Gantt; Zamanında / Geciken / Talep, durum renkleri), sipariş ve tahmin satırları (durum, gecikme), müşteri ve proje toplamları; detay Karşılama detayı · Pegging, talepten Pegging zinciri. Menüde Malzeme planı'nın altında. Mockup `plans/8.4-mockups/siparis-bazli.html`. Sipariş bazlı planlama (13) ayrı ekrandır (8.9).
- **16 · Öneriler:** Planlı siparişler (üretim, satın alma, fason; yuvarlanmış miktar) ve mevcut arz için öneriler (öne çek, ertele, iptal); onay, ret, bekletme.
- **17 · Pegging:** Talepten aşağı, arzdan yukarı ağaç; eksikliğin nedeni.
- **18 · Termin sorgusu ve olay senaryoları:** Ürün, miktar ve tarihle termin; etki analizi (duruş, gecikme, iptal); ürün simülasyonu.
- **19 · Yayın:** Onaylı plan yayını; eski veri ve çakışma uyarıları; 'varsayılan yap' seçeneği.

### Ekran listesi
<sub>24. Ekranlar ve fonksiyonlar · Ekran listesi · 4/4</sub>

#### TAKIP

- **20 · Uyarı iş listesi:** Kategoriye ve öneme göre uyarılar; filtre, not, kapatma.
- **21 · Raporlar:** Onaylı plan ve senaryo raporları; Excel'e aktarım (25. adımla bağlantılı).

#### YÖNETIM

- **22 · Kullanıcılar:** Kullanıcı açma, kapatma, rol atama, şifre sıfırlama.
- **23 · Entegrasyon ve zamanlanmış işler:** API, Excel ve SQL bağlantıları, servis hesapları, gece akışının zamanlaması.
- **24 · Sistem sağlığı:** İş kuyruğu, son çalışmalar, hatalar, servis durumu, disk; destek paketi 11.1'de.
- **25 · Sistem ayarları:** Veri sözlüğü, motor ayarları (çözücü, süre bütçesi, işçi sayısı, eş zamanlı çalışma sınırı), lisans, sürüm.
- **26 · Denetim izi:** Kim, ne zaman, neyi değiştirdi; eski ve yeni değer, nesnenin geçmişi.

#### SEKMELI EKRANLAR (K-223)

- **Sekme yönetimi:** tablo sekmeli ekranlarda (03 Ana veri, 29 İşlem verisi, 10 Kaynak doluluk, 15 Malzeme planı, 33 Talep karşılama, 30 Kapasite yönetimi, 31 Model kısıtları, 32 Öncelik yönetimi, 05 Veri kalitesi) ⚙ › "Sekme yönetimi" (yalnız System owner, fonksiyon 104): ürün sekmelerini sırala, adını değiştir, gizle, kaldır; Tablo ya da Pano sekmesi ekle (veri sözlüğünden tablo, kilitli sabit filtre, gören roller); "Ürün varsayılanına dön". Detay paneli olan ekranlarda (10, 15, 33, 30, 31) detay sekmeleri detay panelinin ⚙ › "Sekme yönetimi"nden (ekranın ⚙'si yalnız ekran sekmeleri), üst kayda en çok 3 adımlı seçilen yolla. Değişiklikler panelin altındaki Kaydet · Vazgeç'le (8.4A demo düzeltmesi). Parametreler, Sistem ayarları ve Sistem sağlığı dışarıda. Ürün sekmeleri `app/shared/screen-tabs.json`; ayrıntı docs/12 "Sekme yönetimi".

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 1/8</sub>

#### VERI ALMA

- **01 · Veri çekme:** Müşterinin view'larından SQL ile (K-130); gece zamanlanmış, istenirse elle tetiklenir.
- **02 · Excel şablonu indirme:** Her varlık için veri sözleşmesine uygun boş şablon.
- **03 · Excel ile yükleme:** Kullanıcı şablonu doldurup yükler.
- **04 · Validasyon:** Zorunlu alan, tip, birim, referans (olmayan kaynak ya da malzeme), ağaç döngüsü, negatif değer; staging'in güncel hâli üzerinde, otomatik zincirle (K-133, K-134).
- **05 · Tam aktarım:** Ana veri ve işlem verisinin hepsi yeni veri versiyonu olarak aktarılır (K-149).
- **06 · Kısmi aktarım:** Seçilen işlem verisi grupları aktarılır; ana veri ve seçilmeyen gruplar önceki versiyonda kalır (K-150).
- **07 · Veri versiyonlama:** Her aktarım bir veri versiyonu açar (VersionFrom / VersionTo).
- **08 · Veri aktarım geçmişi:** Kim, ne zaman, hangi varlıkları yükledi; sonuç ne oldu.
- **09 · Ham veri temizliği:** Ham veri 1 hafta sonra otomatik silinir.

#### ANA VERI VE VERI KURALLARI

- **10 · Ana veri görüntüleme:** Arama, filtre ve sekmeler: kaynak, malzeme, ağaç, rota, tedarikçi, müşteri, proje, takvim, vardiya.
- **11 · Değerin kaynağını gösterme:** Her alanda ERP, kural, elle ya da varsayılan etiketi.
- **12 · Manuel değer girme:** Alanın ayarına göre ERP'yi ve kuralı ezer ya da ezmez.

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 2/8</sub>

#### ANA VERI VE VERI KURALLARI (DEVAM)

- **13 · Manuel değeri kaldırma:** Değer ERP'ye ya da kurala geri döner.
- **14 · Değişiklik geçmişi:** Alan bazında eski ve yeni değer, kişi, tarih.
- **15 · Excel ile toplu düzeltme:** Ana veri dışa aktarılır, düzeltilir, manuel değer olarak geri yüklenir. (öneri)
- **16 · Veri kuralı tanımlama:** EĞER … O HALDE … kalıbıyla kural yazılır.
- **17 · Kural önizleme:** Kaydetmeden önce hangi kayıtların nasıl değişeceği görülür.
- **18 · Kural sıralama ve aç / kapa:** Kurallar sırayla uygulanır; tek tek devre dışı bırakılabilir.
- **19 · Kural uygulama:** Her parti staging'e alınınca (çekim ya da Excel yükleme) otomatik çalışır; elle de tetiklenebilir (K-142).
- **20 · Veri kalitesi kontrolü:** Ana veri ve işlem verisi uyarıları önem sırasıyla üretilir.
- **21 · Kalite düzeltme aksiyonu:** Satırdan düzeltme ekranına gidilir ya da önerilen kural uygulanır.
- **99 · Malzeme blokajı:** Malzeme için belli tarihlerde yeni tedarik planı (üretim, satın alma ya da ikisi) çıkarılmaz (K-193; Model kısıtları'nın üçüncü sekmesi).

#### PARAMETRE

- **22 · Parametreler:** Senaryonun parametreleri ve hedefleri.
- **23 · Zaman yapısı:** Ufuk ve dönem dizisi, raporlama ekseni, takvim ayarları (Parametreler › Planlama ufku).
- **24 · Kapasite yönetimi:** Kapasite yönetimi ekranı (30): çalışma düzeni, bakım ve duruş, verimlilik, fabrika takvimi, ek mesai limiti; kaynak grubu × dönem kapasite özeti (K-185).
- **25 · Öncelik yönetimi:** Müşteri, proje ve sipariş satırı için 1–5 öncelik grubu; sabit hiyerarşiyle (sipariş → proje → müşteri) geçerli öncelik (K-195; ekran 32). Eski ölçüt sırası tasarımı ve alokasyon geçersizdir (K-192).

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 3/8</sub>

#### PARAMETRE (DEVAM)

- **26 · Uyarı eşikleri:** Uyarıların kademeli eşikleri, önemi ve aktifliği; Parametreler ekranında "Uyarı eşikleri" başlığı (7.11, K-190).
- **27 · Senaryo yönetimi:** Kopyalayarak yeni senaryo, yeniden adlandırma, pasif, silme, Baz'dan ayır; senaryo geçişi.
- **28 · Gece çalışsın ve gece sırası:** Senaryonun gece akışında hesaplanıp hesaplanmayacağı ve sırası.

#### PLANLAMA MOTORU (ARKA PLANDA)

- **29 · Ön hesap:** LLC hesaplama, proje bazlı netleştirme, kullanılabilir stok.
- **30 · MRP patlatma:** Bağımlı talep, 4 aşamalı netleştirme, tedarik planı; öncelik ve kısıtlar parametrik.
- **31 · Model kurma:** İş modelinden LP ya da MILP kurulur.
- **32 · Çözücü adaptörü:** Model seçilen çözücünün girdisine çevrilir; sonuç geri okunur.
- **33 · Kurallı yerleştirme ve sezgisel:** Model çözüm bulamazsa ya da süre biterse yedek yol.
- **34 · Süre bütçesi:** Süre aşılınca o ana kadar bulunan en iyi çözüm saklanır.
- **35 · Son hesap:** Satın alma yuvarlama (parti, minimum, kutu), pegging, proje numaralarını geri yazma.
- **36 · Mevcut arz önerileri:** Açık sipariş ve üretim siparişleri için öne çek, ertele, iptal önerisi.
- **37 · Uyarı üretme:** 7 kategori: teslim, kapasite, malzeme, ana veri, işlem verisi, proje, plan kalitesi.
- **38 · Metrik hesaplama:** Zamanında teslim, gecikme, doluluk, fazla mesai, fason, stok değeri.

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 4/8</sub>

#### PLANLAMA MOTORU (ARKA PLANDA) (DEVAM)

- **39 · Açıklama üretme:** Faz 1'de şablon cümlelerle; LLM kapalı.

#### SENARYO VE ÇALIŞMA

- **40 · Gece akışı:** Veri çekme, doğrulama, aktarım ve senaryolar sırayla ya da paralel çalışır.
- **41 · Senaryoyu yeniden çalıştırma:** Hata veren ya da süre aşan senaryo gündüz yeniden başlatılır. (öneri)
- **42 · Senaryo karşılaştırma:** Metrikler yan yana; en iyi değer işaretlenir. (Raporlar'a taşındı; K-204)
- **43 · Çalışma açma:** Bir gece senaryosundan çalışma açılır.
- **44 · Değişiklik izi:** Her değişiklik ekran, kişi, zaman ve etkisiyle kaydedilir.
- **45 · Değişikliği geri alma:** Tek tek ya da hepsi birden.
- **46 · Yeniden hesap:** Etkilenen kısım yeniden çözülür; iş kuyruğa girer.
- **47 · Eş zamanlı çalışma sınırı:** En fazla 3 aktif hesaplama; fazlası kuyrukta bekler.
- **48 · İş bitti bildirimi:** Hesap bitince ekrana anlık bildirim (WebSocket).
- **49 · Çalışma kapatma:** Yayınlanmayan çalışma, kaynak senaryo gece silinince gider.

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 5/8</sub>

#### MANUEL PLANLAMA

- **50 · Ürün bazlı · üretim miktarı girme:** Hücreye değer yazılır; manuel değer kilitlenir (A-14 önerisi).
- **51 · Ürün bazlı · talebe eşitle:** Üretim satırı talebe eşitlenir.
- **52 · Kaynak bazlı · yük taşıma:** Yük başka döneme taşınır.
- **53 · Kaynak bazlı · alternatif kaynağa aktarma:** Rotadaki alternatif kaynağa aktarılır.
- **54 · Kaynak bazlı · fasona aktarma:** Yük fason kaynağa verilir.
- **55 · Geçici kaynak parametresi:** Verim, fazla mesai, çalışma günü yalnız bu çalışmada değişir.
- **56 · Sipariş bazlı · öncelik değiştirme:** Siparişin önceliği değiştirilir.
- **57 · Sipariş bazlı · hedef tarih ve koruma:** Siparişe hedef tarih verilir ve korunur.
- **58 · Manuel pegging:** Belirli stok ya da arz belirli siparişe bağlanır.
- **59 · Gantt · sürükle-bırak:** Çubuk başka bucket'a ya da başka kaynağa bırakılır.
- **60 · Gantt · bölme ve birleştirme:** Üretim siparişi miktarla bölünür ya da birleştirilir.
- **61 · Sabitleme ve sabitlemeyi kaldırma:** Hücre, üretim siparişi ya da sipariş sabitlenir; model sabitlenmiş olana dokunmaz.
- **62 · Anlık etki önizlemesi:** Değişiklik yapılırken kaynak yükü hemen güncellenir.
- **63 · Sabit dönem koruması:** Sabit dönemdeki bucket'ta değişiklik engellenir.

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 6/8</sub>

#### MALZEME VE ÖNERILER

- **64 · Malzeme planı:** Brüt ihtiyaç, arz, stok projeksiyonu, eksik; proje kırılımı. 8.3'te malzeme × dönem stok denklemiyle (K-214).
- **65 · Eksik filtresi:** Yalnız eksiği olan malzemeler; temin süresi içindeki eksik ayrıca işaretli. 8.3'te Eksikler hazır görünümü ve Temin süresi içinde alanı (K-214).
- **66 · Planlı sipariş kararı:** Onayla, reddet, beklet.
- **67 · Toplu karar:** Seçilen satırlar topluca onaylanır.
- **68 · Mevcut arz önerisi kararı:** Öne çek, ertele, iptal önerileri onaylanır ya da reddedilir.
- **69 · Önerileri dışa aktarma:** Excel olarak; ERP'ye geri yazma açık konu (öneri: Faz 1'de yok).

#### ANALIZ

- **70 · Pegging:** Talepten aşağı ya da arzdan yukarı ağaç.
- **71 · Gecikme nedeni:** Kapasite ve malzeme zinciri sade dille.
- **72 · Termin sorgusu:** Ürün, miktar, tarih; en erken tam teslim ve bölerek teslim önerisi.
- **73 · Olay senaryosu:** Duruş, tedarikçi gecikmesi, sipariş iptali, talep değişimi etkisi.
- **74 · Ürün simülasyonu:** Yeni sipariş ya da ürün eklenirse plan nasıl değişir.
- **75 · Olayı çalışmaya uygulama:** Sorgu ya da olay sonucu çalışmaya eklenir.

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 7/8</sub>

#### YAYIN

- **76 · Yayın öncesi kontrol:** Veri yaşı, daha yeni veri, çakışan yayın, bekleyen karar, kritik uyarı.
- **77 · Onaylı plan yayınlama:** Yalnız çalışmadan; yeni plan versiyonu oluşur.
- **78 · Varsayılan yap:** Raporlar ve End user bu planı görür.
- **79 · Yayın notu:** Yayına açıklama eklenir.
- **80 · Plan karşılaştırma:** Onaylı plan, senaryo ve çalışma arasında fark.
- **81 · Onaylı plan saklama:** Onaylı plan ve veri versiyonu silinmez.

#### TAKIP VE RAPOR

- **82 · Sabah özeti:** Gece akışı sonucu, kritik uyarılar, dünden bugüne değişenler.
- **83 · Uyarı iş listesi:** Filtre, not, atama, izleme, kapatma.
- **84 · Uyarıdan kayda gitme:** Uyarıdan ilgili ekrana ve kayda geçiş.
- **85 · Rapor görüntüleme:** Kaynak: onaylı plan ya da senaryo.
- **86 · Excel'e aktarma:** Her tablo ve rapor; End user da kullanabilir.
- **87 · Dışa aktarım izi:** Kim hangi raporu hangi plandan aldı.

### Fonksiyon listesi
<sub>24. Ekranlar ve fonksiyonlar · Fonksiyon listesi · 8/8</sub>

#### YÖNETIM VE SISTEM

- **88 · Kullanıcı yönetimi:** Açma, kapatma, rol atama, şifre sıfırlama.
- **89 · Giriş ve oturum:** Yerel kullanıcıyla giriş, şifre değiştirme, oturum zaman aşımı.
- **90 · Rol bazlı yetki:** System owner, Admin, Key user, End user; her fonksiyonda kontrol.
- **91 · Entegrasyon tanımı:** Yöntem, bağlantı, view, uyum denetimi ve test (K-130).
- **92 · Zamanlanmış işler:** Veri çekme, senaryolar, ham veri ve senaryo temizliği.
- **93 · İş kuyruğu yönetimi:** Çalışan ve bekleyen işler; iş iptal edilebilir. (öneri)
- **94 · Sistem sağlığı:** Son çalışmalar, hatalar, süreler, disk.
- **95 · Destek paketi:** Log ve ayarlar paket olarak dışa alınır; uzaktan erişim olmadığı için.
- **96 · Sistem ayarları:** Veri sözlüğü (alan sınıfı, öncelik, Manuel), motor ayarları, lisans.
- **97 · Sürüm güncelleme:** Kapalı ağda kurulum paketiyle. (öneri)
- **98 · Denetim izi:** Tüm veri, parametre, plan ve kullanıcı değişikliklerinin merkezi kaydı. (öneri)

### Ana sayfa
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 01/25</sub>

![Ana sayfa](mockups/m24e-0310-sabah-ekrani.png)

- **Gece akışı özeti:** Veri çekmeden senaryolara kadar her adımın süresi ve durumu tek tabloda.
- **Hata görünür:** Süre aşımı ya da hata veren senaryo kırmızı; kalan senaryolar yine kullanılabilir.
- **Kritik uyarılar:** Önem sırasına göre ilk beş uyarı; tıklayınca uyarı iş listesine gider.
- **Dünden bugüne:** Veride ve planda ne değişti; güne buradan başlanır, sonra çalışma açılır.

### Veri yükleme
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 02/25</sub>

![Veri yükleme](mockups/m24e-0311-veri-yukleme.png)

- **Önce doğrula:** Her varlık için yeni, değişen, silinen ve hatalı kayıt sayısı aktarımdan önce görünür.
- **Kısmi aktarım:** Hatalı varlık seçilmeden diğerleri aktarılır; yeni veri versiyonu oluşur.
- **Hata detayı:** Hatalı satır ve nedeni sağda; düzeltme kaynakta ya da elle yapılır.
- **Geçmiş:** Gece ve elle aktarımlar kullanıcı ve sonuçla birlikte saklanır.
- **Aşama 5 (K-150, K-151, K-154):** her tablo için gelen verinin özeti: Toplam satır, Hatalı, Uyarılı, Bilgi (5.2'de geldi). Kısmi aktarım işlem verisi grubu seçimiyle (Talep, Stok, Üretim, Satın alma, İzin); ana veri yalnız tam aktarımda gelir (yukarıdaki "hatalı varlık seçilmeden diğerleri yüklenir" maddesinin yerine geçer). Veri aktarım raporu tablo başına özet sayılar (yeni, değişen, kapatılan, aktarılmayan).
- **Uygulama (3.1, K-110):** iskelet: 25 tablo ortak tabloda, satır menüsünde şablon indirme ve şablon bilgisi. Yöntem 3.3'te; sayılar, üst düğmeler, sağ paneller 5.5'te.
- **Uygulama (3.2, K-129):** satır menüsünde "Excel'den yükle" açılır: Dosya ve Ön kontrol adımları (3.4'te doğrulama adımı kalktı, arka planda çalışır). "Son yükleme zamanı" kolonu, ipucunda ham veriye alınma zamanı olduğu yazılır.
- **Uygulama (3.3, K-130, K-132):** Yöntem (Excel, SQL; yalnız System owner) ve Çekim (bütün satırlarda aç/kapa anahtarı; Admin ve üstü) kolonları hücre içi düzenlenir, tablonun sağ üstündeki Kaydet ile toplu kaydedilir; Key user salt okunur görür. Çekim kapatılırken sebep zorunlu; ipucunda sebep, kişi ve tarih; açarken uyarı. Yöntem SQL, view tanımsızsa tablo adının yanında sarı üçgen. Üstte "Veri çek": onay ve sonuç penceresi; satır menüsünde tek tablo. "Excel'den yükle" her zaman açık. "Seçilenleri yükle" ve "Tam aktar" 5.5'te.
- **Uygulama (4.1, K-143):** tablo, kullanıcının çekim ve validasyon işleri bitince kendiliğinden yenilenir; satır menüsünde "Veriyi gör" (çekmece, Kayıtlar · Tüm satırlar); çekmecenin Kayıtlar görünümünde Bulgulu satırlar / Kuralla değişenler / Tüm satırlar.
- **Uygulama (3.4, K-133, K-134, K-139):** "Validasyon" kolonunda tablo başına çip: gri Sırada → Kurallar çalışıyor → Valide ediliyor → yeşil Geçti / sarı Uyarılı · n / kırmızı Hatalı · n; iş düşerse Valide edilemedi. Çipe tıklayınca sağdan çekmece ("Validasyon · Malzeme"): son parti (zaman, yöntem, kişi), güncel kayıt sayısı; dört kart: Hatalı satır, Uyarılı satır, Bilgilendirme satırı, Hata oranı (altında "eşik yok" ya da "eşik %0,50"); "Bulgular" kural bazında (Kural, Sınıf, Satır sayısı; kurala tıklayınca Kayıtlar o kurala süzülür) ve "Kayıtlar" (ilk kolonlar Sorun ve Sınıf); "Hatalı kayıtları indir" ve "Yeniden valide et" (Key user ve üstü). Excel'den yükle penceresinde "Devam" pencereyi kapatır, validasyon bitince bildirim gelir.
- **Uygulama (5.3, K-155):** üst şeritte "Tam aktar"ın yanında ikincil "Kısmi aktar" (Key user ve üstü). Pencerede gruplar onay kutusuyla, yanında tabloları; açılınca hiçbiri seçili değil, seçim yokken başlat pasif. Seçilen grupların tabloları güncel satır, Hatalı, durum ve notla; süren iş ya da seçilen gruplarda validasyonu bitmemiş tablo varsa nedeni yazar, başlat pasif. Bitince "Veri aktarım raporu".
- **Uygulama (5.4, K-156):** üst şeritte "Veri aktarım geçmişi" düğmesi: sağdan çekmece, geçmiş aktarımların ortak tablosu; satıra tıklayınca Veri aktarım raporu (Excel'e aktarılır). Çekmecenin üstünde son ham veri temizliğinin sonucu ve "Ham veri temizliği" (yalnız System owner).
- **Uygulama (5.4 demo, K-157):** üst şeritte iki düğme: "Veri çek" (ana) ve "Veri aktarımı ▾" (ikincil); menüde "Tam veri aktarımı", "Kısmi veri aktarımı", ayırıcı, "Veri aktarım geçmişi" (yukarıdaki ayrı düğmelerin yerine). Ham veri temizliği penceresinde tek uyarı cümlesi ve "Silinecek: n yükleme · n eski satır · n dosya (boyut)".
- **Uygulama (5.5, K-158):** üst şeritte "Veri çek", "Veri yükle" (birden çok Excel dosyası; tek listede ön kontrol, mod dosya başına) ve "Veri aktarma ▾". Tabloda "Son aktarım" kolonu ve "Yeni veri" çipi; şablon bilgisi kolonları varsayılan olarak gizli. Yukarıdaki "Önce doğrula" (yeni, değişen, silinen ön izlemesi), "Kısmi aktarım" (hatalı varlık seçimi) ve sağ paneller yapılmaz; hata detayı validasyon çekmecesinde, geçmiş Veri aktarım geçmişi çekmecesinde.

### Dünden bugüne
<sub>24. Ekranlar ve fonksiyonlar · Ekran 28</sub>

- **Üst tablo:** tablo başına bir satır: tablo, dünkü veri, bugünkü veri, bugünkü yükleme (Tam / Ekle / güncelle / Karma), dünkü satır, bugünkü satır, değişim %, yeni gelen, gelmeyen, güncellenen, durum. Önceki verisi olmayan tabloda karşılaştırma alanları "—", durum "Önceki veri yok".
- **Alt tablo:** satır seçilince Yeni gelenler ve Gelmeyenler (tablonun bütün alanları), Güncellenenler (kayıt, alan, dünkü değer, bugünkü değer).
- **Uygulama (5.5b, K-159, K-160):** uygulandı. İki tablo da ortak tablo (sıralama, filtre, Excel, koşullu biçim); End user da görür.
- **Uygulama (5.5b demosu, K-161):** ana–detay düzeni (docs/12): kart × ile, Esc ile ya da seçili satıra yeniden tıklayınca kapanır, üst tablo bütün yüksekliği alır; iki tablo arasında sürüklenebilir ayraç (çift tıklayınca ilk orana döner); kart başlığında "Büyüt"; kart kayıt olan ilk sekmeyle açılır. "Kayıt" kolonu Yeni gelenler ve Gelmeyenler'de varsayılan gizli.

### Ana veri ekranları
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 03/25</sub>

![Ana veri ekranları](mockups/m24e-0312-ana-veri-ekranlari.png)

- **Tek ekran, sekmeler:** Kaynak, malzeme, ürün ağacı, rota, takvim ve diğer ana veriler aynı düzende.
- **Değerin kaynağı:** Her hücrede ERP, kural ya da elle etiketi görünür; varsayılan yoktur (K-138).
- **Elle düzeltme:** Manuel değer girilir; alanın ayarına göre ERP ve kuralı ezer ya da ezmez.
- **İz:** Her değişiklik kim, ne zaman, eski ve yeni değerle geçmişte tutulur.
- **Malzeme blokajı (fonksiyon 99, K-193):** Model kısıtları ekranının üçüncü sekmesi (7.13); ana veri ekranında yok.
- **Uygulama (6.1, K-168, K-169):** uygulandı. Yalnız aktarılan veri, salt okunur; beş sekme: Malzeme · Ürün ağacı ve rota · Kaynak · Tedarikçi ve müşteri · Lokasyon ve birim (Proje İşlem verisi'nde, K-169). Çok tablolu sekmede tablo seçimi araç çubuğunun başında açılır liste (kayıt sayılarıyla). Takvim ana veride değil, Kapasite yönetimi'nde (7.9, K-167). Manuel değer ve değerin kaynağı 6.2'de. Standart görünümde aktarılan bütün alanlar açık, tablo yana kayar; Aktif filtresi yok (K-169).
- **Uygulama (6.2, K-170, K-172):** uygulandı. "Manuel: Evet" alanlarda manuel değer hücre içinde (Ana veri ve İşlem verisi); ilk kolon "Manuel değer", köşe işareti, kaynak ipucu yalnız manuel değer ve kural sonucunda.
- **Karar (6.3, K-171, K-173):** detay kartı ("Detay ›" rozeti): Geçmiş ve İlişkili kayıtlar; İşlem verisi'nde yalnız Geçmiş. Denetim izinde "Kayda git".
- **Uygulama (6.3, K-171, K-173):** uygulandı. Detay simgesi (›) tablonun en sağında dar kolonda; hücre menüsü Detay · Kopyala · Manuel değeri kaldır, Ctrl+C; kartın sekmeleri tek sıra: Geçmiş ve tablonun ilişkileri (boş ilişki pasif).
- **Uygulama (7.5, K-180):** planlama birimi kaynak grubudur. Kaynak sekmesi: Kaynak · Kaynak grubu · Kaynak grup eşleşmesi. Kaynak'ta kimlik, ham tip (yalnız bilgi), üretim yeri, kalan fazla mesai ve geçici kapasite alanları (salt okunur; 7.9'da kalkar); tip bayrakları, Kritik, Kapasite birimi ve Fasoncu Kaynak grubu'nda. Kaynak grup eşleşmesi tarihsizdir, ek alan taşır. Rota ve Üretim siparişi operasyonu'nda kaynak kolonu yoktur, Kaynak grubu zorunludur; tüketimler grubun kapasite biriminin ondalığıyla. İlişkili kayıtlar: Kaynak → Kaynak grup eşleşmesi; Kaynak grubu → Kaynak grup eşleşmesi, Rota, Üretim siparişi operasyonu; Tedarikçi → Malzeme tedarikçisi, Fason kaynak grubu. Vardiya kavramı kalktı.
- **İlişkili alanlar (7.6, K-182; uygulandı):** her tabloda, satırın bağlı olduğu kaydın alanları Alanlar panelinden kolon olarak eklenebilir (ör. Kaynak grup eşleşmesinde "Kaynak grubu · Kritik"); salt okunur, veri kopyalanmaz. Kayıt kartındaki "İlişkili kayıtlar" (K-173) ayrı özelliktir: orada çok karşılıklı ilişkiler tablo olarak açılır.
- **Üretim akışı (7.16, K-200; uygulandı, sürüm 0.59.0):** Malzeme ve Alokasyon kuralı tablolarında satırın ⋯ menüsünde "Üretim akışı" ("Detay"dan sonra): satırın malzemesi için tam pencere boyunda salt okunur pencere. Kapalı açılır; solda malzemeyi kullananlar, sağda kullandıkları + işaretiyle seviye seviye açılır; birden çok ürün ağacı varsa önce "Alternatif 1, 2 …" kutuları; okta bir üst malzeme için gereken miktar; "Tümünü kapat"; çift tıklama seçili malzemeyi değiştirir; 20'den çok açılımda "+N malzeme". Alt başlıkta malzemenin kodu, adı ve lokasyonu; malzeme benzetilen ürünse altında kalın not. Kutular malzeme seviyesine göre renkli (hayalet gri); alternatif grubu üyesinde "veya G1" etiketi. Başlıkta yakınlaştırma (− · + · Sığdır · %100), PNG indirme (açık çizimin tamamı) ve "Tümünü kapat"; altta renk açıklaması ve "Kapat". Yalnız ürün ağacı verisinden çizilir (plan, senaryo, stok yok); bütün roller açabilir. Malzeme kartında sekmesi yoktur.

### İşlem verisi
<sub>Ekran 29 · geliştirme 6.1 · K-169 (mockup yok; Ana veri ekranının düzeni) · uygulandı</sub>

- **Ne:** aktarılan işlem verisi, salt okunur; Ana veri ekranının bileşeni ve kuralları (tablo seçimi, Standart görünüm, sayı biçimi).
- **Sekmeler (aktarım grupları, K-150):** Talep (Satış siparişi · Tahmin · Proje) · Stok (Stok · Ödünç ve geri ödeme) · Üretim (Üretim siparişi · Üretim siparişi bileşeni · Üretim siparişi operasyonu · Üretim gerçekleşmesi) · Satın alma (Satın alma siparişi) · İzin (Çalışan izni). Tek tablolu sekmede tablo seçimi görünmez.
- **Özel alokasyon (K-198; uygulandı, sürüm 0.57.0):** Stok, Üretim siparişi ve Satın alma siparişi tablolarında sahip alanları aynı adı taşır: "Bağlı proje", "Bağlı müşteri" ve "Bağlı sipariş no" açık gelir; "Bağlı sipariş satırı" ve "Bağlı sipariş alt satırı" Alanlar'da durur, kapalı gelir. İç bağ kolonu (eski "Sahip / Bağlı sipariş satırı") gösterilmez; ilişkili alan grupları "Bağlı proje · …", "Bağlı müşteri · …", "Bağlı sipariş · …" başlığını taşır. "Özel alokasyon" (yüklemede hesaplanır) açık gelir; "Alokasyon seviyesi" (Sipariş · Proje · Müşteri) ve "Alokasyon anahtarı" kapalı gelir. Hiçbiri elle değiştirilemez. Ana veri › Malzeme'de "Özel alokasyon" yalnız ERP'den ya da veri kuralıyla gelir; manuel değer girilemez.
- **Alokasyon kuralı (K-199; uygulandı, sürüm 0.58.0):** Ana veri › Malzeme sekmesinin tablo seçiminde üçüncü tablo (Malzeme · Benzetilen ürün · Alokasyon kuralı). Kolonlar: Lokasyon · Malzeme · Alokasyon seviyesi · Alokasyon anahtarı · Sebep (Kendi arzı · Alt seviye arzı) · Kaynak malzeme (metin, ör. "SAT-009 +2"; ilişkili alanı yoktur). Sistem üretir; salt okunur, manuel değer girilemez. Malzeme kartında aynı adla sekme o malzemenin satırlarını gösterir. İşlem verisi'nde yoktur.
- **Yetki:** fonksiyon 102; bütün roller görür, End user salt okunur (görünüm, alan, Excel serbest).

### Veri kuralları
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 04/25</sub>

![Veri kuralları](mockups/m24e-0313-veri-kurallari.png)

- **Kural listesi:** Kurallar sırayla uygulanır; her kuralın kaç kaydı değiştirdiği görünür.
- **Koşul ve sonuç:** EĞER … O HALDE … kalıbı; kod bilmeden kural yazılır.
- **Öncelik seçenekli:** ERP ile çakışırsa kim ezer, manuel değer varsa ne olur: alan bazında seçilir.
- **Önizleme:** Kaydetmeden önce hangi kayıtların nasıl değişeceği listelenir.
- **Uygulama (4.1, K-140, K-141, K-142):** Veri menüsünde Veri yüklemeden sonra, adres `/veri/veri-kurallari`. Validasyon kuralları ile aynı desende. Üst şerit (docs/12 · Üst şerit): tablo seçimi ("Tümü" ya da tablo), "Yeni kural" ("Tümü"de pasif) ve "Kuralları yeniden uygula". Liste: Sıra, Kural, Koşul (okunur cümle), Sonuç (okunur cümle), Seçenek (Yalnız boşsa / Her zaman), Aktif, Durum ("Çalışmadı" çipi); "Tümü"de Tablo kolonu. Sıra tablo seçiliyken satır tutamağıyla sürüklenir ya da Alt + ok ile taşınır; sıra ve aktiflik toplu kaydedilir (K-132). Kural penceresi 3.4'ün düzeninde (Aktif anahtarı başlıkta, Kural adı ve Hedef alan, koşul editörü), altında Sonuç (Değer / Alan / Formül / Boşalt) ve Seçenek. Kaydedince "Kurallar yeniden uygulansın mı?" sorusu. System owner ve Admin düzenler, Key user salt okunur görür, End user görmez. Mockup'tan farklar: etki sayısı, ERP ve elle önceliği ve önizleme yok (K-142; manuel değer 5.1'de). Fonksiyon 16, 18, 19.
- **Ekran 27 · Validasyon kuralları (3.4, K-136, K-139):** Bu ekran 25 ekranlık ilk listede yoktu; Veri menüsünde Veri kurallarından sonra. Mockup yok. Liste: Tablo, Kural (kullanıcı dilinde ad), Koşul (okunur cümle), Sınıf (pastel çip), Mesaj, Tür (Hazır / Kullanıcı), Kontrol türü (Mantıksal / Tablolar arası, K-146), Aktif; Kod gizli kolon. Üst şerit (docs/12 · Üst şerit): tablo seçimi, seçili tablonun hata eşiği ve "Yeni kural" ("Tümü"de pasif). Yapısal kontroller listede görünmez; koşulu editörle ifade edilen hazır kural pencerede düzenlenir ("İlk hâline döndür" ile), ötekilerde sınıf ve aktiflik değişir; hazır kural silinmez; "Yeni kural" ile kullanıcı kuralı, koşul editörü ortak bileşen (docs/12). Değişiklik toplu kaydedilir (K-132), kaydedince "Yeniden valide et" önerilir. System owner ve Admin düzenler, Key user salt okunur görür, End user görmez. Fonksiyon 100, kural listesi docs/06 fonksiyon 04.

### Veri kalitesi
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 05/25</sub>

![Veri kalitesi](mockups/m24e-0314-veri-kalitesi.png)

- **Mockup geçersiz (K-174):** kartlar, sağ panel, üç önem seviyesi ve satırdaki düğmeler yok. Güncel mockup `plans/6.5-mockups/veri-kalitesi.html`.
- **Kaynak:** yüklenmiş verideki (`core`) sorunlar: validasyon kataloğunda "Veri kalitesinde takip: Evet" olan Uyarı kuralları ve Smartchain verisi kontrolleri (kapasitesi tanımsız kaynak, K-117). Validasyonda Hata alan satır burada yoktur (aktarılmamıştır).
- **Şerit (docs/12):** solda sekmeler Yüksek · Normal · Yok sayılan, sağda standart simgeler; tablo ekranı kaplar. Ekran Yüksek sekmesiyle açılır; yok sayılan uyarı yalnız Yok sayılan sekmesinde.
- **Önem:** Yüksek, sorunlu kayıt açık bir talebin (satış siparişi, tahmin) zincirindeyse; değilse Normal. Önem kolonu yoktur, sekme önemdir.
- **Kolonlar:** Durum (Yeni · Açık; Yok sayılan sekmesinde Yok sayıldı) · Tablo · Kayıt · Mesaj · Tespit tarihi. Gizli: Kontrol (kuralın ya da Smartchain kontrolünün adı; gruplamak için) ve Gerekçe; Yok sayılan sekmesinin Standart görünümünde Gerekçe açık. Sıralama Durum (Yeni önce), sonra Tespit tarihi.
- **Kayıt:** iş anahtarı alan etiketleriyle ("Malzeme: HAM-022 · Tedarikçi: TED-02", "Kaynak: T-05"); etiketler veri sözlüğünden (K-88).
- **Kayda git:** kayıt Ana veri ya da İşlem verisi ekranında yalnız o kayıt süzülmüş açılır; "Bütün kayıtları göster" filtreyi kaldırır.
- **⋯ ve sağ tık:** Detay · Kayda git · Kural oluştur · Yok say (Yok sayılan sekmesinde "Yok saymayı kaldır") · Kopyala; çoklu seçimde "Seçili n satır" grubunda Yok say. Yok say gerekçe ister.
- **Detay kartı:** Kayıt · Talep zinciri (yalnız Yüksek sekmesinde): Talep · Talep tipi · Malzeme yolu · Talep tarihi · Açık miktar.
- **Ana sayfa:** tek satır özet ("Veri kalitesi: 12 yüksek önemde uyarı, 3 yeni"); tıklayınca Yüksek sekmesi (9.1).
- **Karar (6.5, K-174):** fonksiyon 20 ve 21; yaşam döngüsü ve ne zaman çalıştığı docs/06'da.
- **Uygulama (6.5, K-174):** uygulandı. Uyarılar `data-quality-warnings`, Yok sayılan sekmesi `data-quality-ignored` listesi; Kayıt alan etiketleriyle; Kayda git süzülmüş (`yalniz=<Id>`); detay kartı Kayıt · Talep zinciri; Ana sayfa özeti API'si (`GET /api/data-quality/summary`) hazır, gösterimi 9.1'de.
### Parametreler
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 06/25</sub>

![Parametre setleri](mockups/m24e-0315-parametre-setleri.png)

- **Mockup geçersiz (K-175):** parametre seti, set listesi ve sekmeleri yok. Güncel mockup `plans/7.1-mockups/parametreler.html`.
- **Pegging (7.17, K-201; uygulandı, sürüm 0.60.0):** Hedefler'in yanında yeni sekme. "Full pegging yöntemi" (FIFO · Talep termini) ve yan yana iki ölçüt listesi: İhtiyaç sırası ve Tedarik sırası (K-212). Ölçütler sürüklenerek ya da klavyeyle (Alt + ↑ / ↓) sıralanır; yönü olan ölçütte yön seçilir. Ölçüt eklenmez, silinmez. "Özel alokasyon" (Dikkate al · Dikkate alma) Model › Çözüm'dedir.
- **Tek kavram senaryo:** ekran, bağlam çubuğunda seçili senaryonun parametrelerini gösterir; ekranda ayrıca senaryo seçimi yoktur. 7.1'de tek senaryo Baz'dır.
- **Şerit:** yalnız ana başlıklar: Model · Hedefler · Talep · Malzeme · Kapasite · Planlama ufku · Plan kararlılığı · Uyarı eşikleri (7.11, K-190; alt başlıkları Talep · Malzeme · Kapasite · Plan kalitesi).
- **Form başlıkları:** Sistem ayarları düzeni (docs/12): solda alt başlıklar, sağda sıkı kart, Kaydet ve Vazgeç kartın altında, 44×24 anahtarlar. Tek alt başlıklı başlıkta sol menü yok.
- **Tablo başlıkları** (Hedefler, Planlama ufku › Ufuk ve dönemler): tablo standardının görünümü ve hücre düzenleme standardı; sıra sürüklenir; Kaydet ve Vazgeç tablonun altında, sağda.
- **Hedefler:** tablo sayfanın tamamını kaplar: Sıra · Grup · Hedef · Kapsam · Açıklama · Süre bütçesi (sn) · Ödün payı (%) · Aktif; altta satır sayısı ve toplam süre, onun altında grup renklerinin açıklaması. Leksikografik: ağırlık yok. Hedef listesi kullanıcınındır (K-196): "Yeni hedef tanımla", satırda "Düzenle" ve "Hedefi sil", "Başlangıç düzenine getir"; kapsamlar örtüşebilir. "Başlangıç düzenine getir" ve "Yeni hedef tanımla" şeridin solunda, sekmelerin yanındadır; Vazgeç ve Kaydet yalnız değişiklik olunca tablonun sağ üstünde çıkar. Kapalı satırın tamamı soluktur.
- **Planlama ufku:** yalnız dönem tipi, kapsam ve kapsam birimi girilir; Başlangıç ve Bitiş hesaplanan sonuçtur; altta ufku gösteren şerit ve hesaplanan dönemlerin salt okunur listesi (Dönem · Başlangıç · Bitiş · Dönem tipi · Gün sayısı). Raporlama ekseni "planla aynı" kapatılınca ikinci tablo kaydetmeden açılır.
- **Plan kararlılığı:** sabit dönem değer ve birimle (Gün, Hafta, Ay) tek satırda; altında son günü.
- **Yetki:** Key user ve üstü düzenler; End user görmez.
- **Karar (7.1, K-175):** fonksiyon 22 ve 23; parametre listesi ve kurallar docs/06'da.
- **Uygulama (7.1, K-175):** uygulandı. Baz senaryonun parametreleri (`/api/parameters`), hedefler, ufuk ve dönemler (dönem listesiyle), raporlama ekseni, sabit dönem; bağlam çubuğunda "Senaryo: Baz". Senaryo altyapısının kuralları K-176'da; senaryo yönetimi 7.3'te.
### Senaryolar
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 07/25</sub>

![Gece senaryo tanımları](mockups/m24e-0316-gece-senaryo-tanimlari.png)

- **Mockup geçersiz (K-177):** parametre seti, eksen anahtarları, süre bütçesi alanı ve tek gecelik atlama yok. Güncel mockup `plans/7.3-mockups/senaryo-yonetimi.html`.
- **Liste (docs/12 tablo standardı):** Gece sırası · Senaryo · Model · Baz'ı izler · Gece çalışsın · Süre bütçesi (sn) · Son çalışma · Aktif. Şeridin solunda "Yeni senaryo". Baz adının yanında "*" ile; pasif senaryo soluk.
- **Gece çalışsın:** kalıcı anahtar; kapalı senaryo yeniden açılana kadar gece hesaplanmaz. Gece sırası satır sürüklenerek, yalnız gece çalışanlar arasında. İkisi tablo içi düzenlemedir (Vazgeç ve Kaydet şeritte).
- **⋯ ve sağ tık:** Parametreler · Kopyala · Yeniden adlandır · Baz'dan ayır · Pasif yap / Aktif yap · Sil. Baz silinemez, pasif yapılamaz, yeniden adlandırılamaz.
- **Yeni senaryo:** her zaman var olan bir senaryodan kopyalanır: Senaryo adı · Kopyalanacak senaryo · Baz'ı izler.
- **Senaryo geçişi:** bağlam çubuğundaki "Senaryo: <ad>" tıklanır; aktif senaryolar listelenir. Seçim kullanıcı bazında hatırlanır.
- **Yetki:** yönetim işlemleri Admin ve üstü; gece ayarı ve parametreler Key user ve üstü; geçiş herkes; End user ekranı görmez.
- **Karar (7.3, K-177):** fonksiyon 27 ve 28; kurallar docs/06'da.
- **Uygulama (7.3, K-177):** uygulandı. Liste (`scenarios`), yönetim işlemleri (`/api/scenarios`), "Gece çalışsın" ve gece sırası, bağlam çubuğundan senaryo geçişi (kullanıcı bazında hatırlanır); Parametreler seçili senaryoyla açılır. Denetim izi ve iş listelerinde "Senaryo" kolonu.
### Senaryo karşılaştırma
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 08/25</sub>

![Senaryolar](mockups/m24e-0317-senaryolar.png)

- **Raporlar'a taşındı (K-204):** Senaryo karşılaştırma ayrı ekran değildir; Raporlar altında "Senaryo karşılaştırma raporu" olur (geliştirme 9.7). Metin eski tasarımdır.

- **Gece sonuçları:** Gece çalışan senaryolar durum ve ana metrikleriyle listelenir.
- **Yan yana karşılaştırma:** Teslim, gecikme, fazla mesai, fason, doluluk ve stok aynı tabloda.
- **Çalışma aç:** Kullanıcı seçtiği senaryo üzerinde çalışma açar; onaylı plan buradan doğar.
- **Geçicidir:** Senaryolar ertesi gece silinir; yalnızca onaylı planlar kalır.

### Çalışma
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 09/25</sub>

![Çalışma](mockups/m24e-0318-calisma.png)

- **Çalışma katmanı kalktı (K-207):** "Çalışma" (çalışma aç / kaydet / at, `Workspace`, `WorkspaceOverride`) yoktur; her şey senaryoya bağlıdır, kişisel deneme için kullanıcı kendi senaryosunu açar. Müdahale aynı planın üstünde, ayrı alanlarda yapılır. Bu metin eski tasarımdır; 8.6 Müdahale altyapısı adımında yeniden ele alınır.

- **Senaryo üzerinde çalışma:** Gece senaryosundan açılır; değişiklikler bu çalışmaya yazılır.
- **Değişiklik izi:** Hangi ekranda ne değişti ve etkisi; tek tek geri alınabilir.
- **Yeniden hesap:** Değişiklikten sonra etkilenen kısım yeniden çözülür; kuyruk durumu görünür.
- **Çalışmanın ekranları (K-82):** Doluluk, manuel planlama, Gantt, yayın… menüde Çalışma grubunun altında açılır; mockup'taki üst çubuk kullanılmaz. Bağlam çubuğunda çalışmanın adı durur.

### Kaynak doluluk raporu
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 10/25</sub>

![Kaynak doluluk raporu](mockups/m24e-0319-kaynak-doluluk-raporu.png)

- **Kaynak × dönem:** Her hücre doluluk yüzdesi; bucket seçimi günlük, haftalık, aylık.
- **Renk skalası:** Normal indigo tonlarında, %90–100 hardal, %100 üstü kiremit.
- **Dünden farkı:** Son sütun dünkü onaylı plana göre doluluk değişimini gösterir.
- **Detaya iniş:** Kaynak ve hafta seçilince yükü oluşturan üretim siparişleri sağda listelenir.

### Ürün bazlı planlama
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 11/25</sub>

![Ürün bazlı planlama](mockups/m24e-0320-urun-bazli-planlama.png)

- **Dört satır:** Her ürün için talep, üretim, stok projeksiyonu ve kümülatif eksik.
- **Üretim girilir:** Üretim hücresi değiştirilir; manuel değer kilitlenir ve model ona dokunmaz.
- **Sabit dönem:** İlk bucket gri ve kilitli; değiştirilemez.
- **Anlık etki:** Alttaki kaynak şeridi değişiklikle birlikte güncellenir; kaydedince yeniden çözülür.

### Kaynak bazlı planlama
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 12/25</sub>

![Kaynak bazlı planlama](mockups/m24e-0321-kaynak-bazli-planlama.png)

- **Kaynağın yükü:** Seçili kaynağın yükü üretim siparişi ve tedarik planı bazında haftalara dağılmış görünür.
- **Taşı, böl, aktar:** Yük başka haftaya, alternatif kaynağa ya da fasona aktarılır.
- **Önce / sonra:** Aktarımın iki kaynaktaki etkisi kaydetmeden önce görünür.
- **Geçici parametre:** Verim, fazla mesai, çalışma günü yalnız bu çalışmada değişir.

### Sipariş bazlı planlama
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 13/25</sub>

![Sipariş bazlı planlama](mockups/m24e-0322-siparis-bazli-planlama.png)

- **Sipariş görünümü:** Her satırda talep ve planlanan tarih, gecikme ve nedeni.
- **Gecikme nedeni:** Kapasite ya da malzeme zinciri sağda adım adım görünür.
- **Öncelik ve hedef:** Öncelik değiştirilir, hedef tarih verilir; koruma ile kilitlenir.
- **Manuel pegging:** Belirli stok ya da arz belirli siparişe elle bağlanabilir.

### Gantt (bucket bazlı)
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 14/25</sub>

![Gantt (bucket bazlı)](mockups/m24e-0323-gantt-bucket-bazli.png)

- **Ekran kalktı (K-213 madde 10):** Planlama › Gantt ekranı yoktur; Gantt her listenin görünüm kipidir. Bu bölüm tasarım kaydıdır. Sürükle-bırak (59, dönemler arası) ve bölme / birleştirme (60) hem ekran 11'in hem ekran 12'nin Gantt görünümünde (8.7, 8.8; K-213 madde 13).
- **Gantt altyapısı (K-208, geliştirme 8.1):** Gantt ayarlanabilir ortak bir altyapıdır (satır tablosu + senaryonun plan dönemleri + bir ya da birden çok kutu ekseni; docs/12 "Gantt standardı"). Bu ekran onun ilk kullananıdır: Standart görünümle açılır (Gantt'ı ısı haritası hazır ayarı); görünümler ve Gantt ayarı kullanıcının (ayar paneli, `view.gantt`; 8.1b); odak, pegging okları, sürükle-bırak olayı ve PNG 8.1c; "Isı haritası" ve "Kaynak grubu" 8.2'de Kaynak doluluk'un sekmeleri olur, "Sipariş" 8.4'te. Mockup'taki sabit iki görünüm (kaynak · sipariş) yerine görünümler ayardır. Sürükle-bırak, bölme ve sabitleme müdahaledir (8.10, 8.11).

- **Bucket bazlı:** Çubuklar dönem sınırına oturur; saat düzeyinde çizelgeleme yok.
- **Sürükle-bırak:** Çubuk başka haftaya ya da başka kaynağa bırakılır; etki hemen görünür.
- **Böl ve sabitle:** Üretim siparişi miktarla bölünür; sabitlenmiş çubuğu model taşımaz.
- **İki görünüm:** Satırlar kaynak ya da sipariş olabilir; dört planlama görünümü aynı planı değiştirir.

### Malzeme planı
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 15/25</sub>

![Malzeme planı](mockups/m24e-0324-malzeme-plani.png)

- **8.3 (K-214):** bu slaytın yapısı standart bileşenlerle kuruldu: Stok haritası (Gantt), Malzeme durumu (pivot), Özet (tablo), alttaki detay ve Pegging zinciri. Proje kırılımı bekleyen konu (alokasyon dönem tablosu).

- **Malzeme listesi:** Eksiği olan malzemeler üstte; satın alma ve üretim aynı listede.
- **Malzeme × dönem:** Brüt ihtiyaç, açık arz, tedarik planı, stok projeksiyonu ve eksik.
- **Temin süresi:** Temin süresi içindeki eksik ayrıca işaretlenir; yeni sipariş yetişmez.
- **Proje kırılımı:** Projeye ayrılan stok ve ortak stok ayrı satırlarda izlenir.

### Öneriler
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 16/25</sub>

![Öneriler](mockups/m24e-0325-oneriler.png)

- **Yeniden ele alınacak (8.12; K-202):** mevcut arz önerilerinin tablosu (`SupplyRecommendation`) kalktı; planlı siparişin yerini Tedarik planı (`PlannedSupply`: Üretim planı · Satın alma planı) aldı. Bu ekranın metni ve mockup'ı eski yapıya göredir; 8.10'da yeniden yazılır.

- **Planlı siparişler:** Üretim, satın alma ve fason önerileri tek listede; proje bilgisiyle.
- **Yuvarlama görünür:** Modelin hesapladığı miktar ve parti, minimum, kutu kuralına göre yuvarlanmış miktar.
- **Mevcut arz önce:** Açık sipariş ve üretim siparişi için öne çek, ertele, iptal önerileri.
- **Karar:** Her satır onaylanır, reddedilir ya da bekletilir; yayında dikkate alınır.

### Pegging
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 17/25</sub>

![Pegging](mockups/m24e-0326-pegging.png)

- **İki yön:** Talepten aşağı: talebi hangi arz karşılıyor. Arzdan yukarı: arz hangi talebe gidiyor.
- **Proje bilgisi:** Ayrılmış proje stoğu ve ortak stok ağaçta ayrı görünür.
- **Eksikliğin nedeni:** Kapasite ve malzeme kısıtları ağaçta işaretlenir; sağda sade bir açıklama.
- **Aksiyona geçiş:** Nedenden ilgili ekrana (öneriler, kaynak bazlı) tek tıkla gidilir.

### Termin sorgusu ve olay senaryoları
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 18/25</sub>

![Termin sorgusu ve olay senaryoları](mockups/m24e-0327-termin-sorgusu-ve-olay-senaryolari.png)

- **Termin sorgusu:** Ürün, miktar ve tarih girilir; en erken tamamı ve bölerek teslim önerilir.
- **Kısıt açıklaması:** Termini kapasite mi malzeme mi kısıtlıyor, hafta ve etkiyle gösterilir.
- **Olay senaryosu:** Duruş, tedarikçi gecikmesi, sipariş iptali gibi olayların etkisi görülür.
- **Uygula ya da bırak:** Sorgu planı değiştirmez; istenirse çalışmaya eklenir.

### Yayın
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 19/25</sub>

![Yayın](mockups/m24e-0328-yayin.png)

- **Kontrol listesi:** Veri yaşı, yeni veri, bekleyen kararlar ve kritik uyarılar yayından önce kontrol edilir.
- **Çakışma uyarısı:** Çalışma açıldıktan sonra başka yayın yapıldıysa açıkça uyarılır.
- **Fark özeti:** Yayınlanacak planın mevcut onaylı plandan farkı görünür.
- **Varsayılan yap:** Yayınlanan plan istenirse varsayılan olur; raporlar ve End user onu görür.

### Uyarı iş listesi
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 20/25</sub>

![Uyarı iş listesi](mockups/m24e-0329-uyari-is-listesi.png)

- **Kategori filtresi:** Teslim, kapasite, malzeme, ana veri, işlem verisi, proje ve plan kalitesi.
- **Önem sırası:** Kritik uyarılar üstte; ilk görülme tarihi ve sorumlu görünür.
- **İş listesi:** Uyarıya not yazılır, kişiye atanır, izlenir ya da kapatılır.
- **Kaynağa git:** Uyarıdan ilgili kayda ya da planlama ekranına geçilir.

### Raporlar
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 21/25</sub>

![Raporlar](mockups/m24e-0330-raporlar.png)

- **Hazır raporlar:** Doluluk, malzeme, gecikme, satın alma, üretim, stok ve proje raporları.
- **Kaynak seçimi:** Rapor onaylı plandan ya da bir senaryodan alınır.
- **Excel’e aktarım:** Her rapor Excel’e indirilir; End user da indirebilir.
- **İz:** Kim hangi raporu hangi plandan aldı, listede görünür.

### Kullanıcılar
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 22/25</sub>

![Kullanıcılar](mockups/m24e-0331-kullanicilar.png)

- **Yerel kullanıcı:** Kullanıcılar uygulamada açılır; kapalı ağda dış dizine bağlanmaz.
- **Dört rol:** System owner, Admin, Key user ve End user; yetkiler role bağlı.
- **End user:** Fonksiyon çalıştıramaz, veriyi değiştiremez; raporlama tarafında serbesttir (K-99).
- **Yaşam döngüsü:** Kullanıcı açma, kapatma, rol değiştirme, şifre sıfırlama.
- **Uygulama (2.3, K-101):** Mockup'taki yan panel ve Roller tablosu yerine ana tablo ekranı doldurur (U-22); işlemler satırın "⋯" menüsünde ve pencerelerde, rol kapsamı pencerede yazar (docs/12).

### Entegrasyon ve zamanlanmış işler
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 23/25</sub>

![Entegrasyon ve zamanlanmış işler](mockups/m24e-0332-entegrasyon-ve-zamanlanmis-isler.png)

- **İki yöntem (K-130):** SQL view ve Excel; ikisi de aynı veri sözleşmesine yazar. API 11.5'te.
- **Tablolar:** Her tablo için yöntem, kaynak (view), kolon uyumu ve son durum.
- **Zamanlanmış işler:** Gece veri çekme, senaryolar, ham veri ve senaryo temizliği.
- **Servis hesapları:** Entegrasyon kullanıcıları ayrı tutulur; son kullanım görünür.
- **Uygulama (3.3, K-130, K-132):** Üst şerit (SQL kaynağı, Kaydet, Bağlantıyı test et, hesap; docs/12 · Üst şerit, K-139), ortak tablo, satır menüsünde Önizleme ve View sürümleri. Yöntem ve Kaynak tablo üzerinde System owner tarafından düzenlenir, Kaydet ile toplu kaydedilir. Mockup'tan farklar: API ve Excel kartı yok, alan eşleme yerine "Alan uyumu". Zamanlanmış işler kartı yok: zamanlanmış işler Sistem ayarları'nın "Zamanlanmış işler" sekmesindedir (5.6, K-164).
- **Uygulama (5.6, K-163, K-164):** Entegrasyon'da zamanlanmış iş düğmesi ve kartı yoktur; tanım, liste ve geçmiş Sistem ayarları → Zamanlanmış işler sekmesindedir.

### Sistem sağlığı
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 24/25</sub>

![Sistem sağlığı](mockups/m24e-0333-sistem-sagligi.png)

- **Anlık durum:** Kuyruk, aktif hesaplama sayısı, hata ve disk durumu tek bakışta.
- **İş kuyruğu:** Hangi kullanıcının hangi işi çalışıyor ya da bekliyor.
- **Hatalar ve çözüm:** Hata, bileşen ve sistemin nasıl toparladığı listelenir.
- **Destek paketi:** Kapalı ağda uzaktan erişim yok; log ve ayarlar paket olarak dışa alınır.
- **Ekran 26 · Denetim izi (2.6, K-108):** Bu ekran 25 ekranlık ilk listede yoktu; Yönetim'de Sistem sağlığı'ndan sonra. Mockup'ları docs/06 fonksiyon 98'de. Tasarım docs/12'de.
- **Uygulama (2.5, K-106, K-107):** Kartlar, servis şeridi ve ortak tablolu üç bölüm: İş kuyruğu, Son çalışmalar, Hatalar. Süre trendi 10.13'te, zamanlayıcı 5.6'da, destek paketi 11.1'de (docs/12).
- **Uygulama (5.6, K-163):** servis şeridinde zamanlayıcı satırı: son kontrol, sıradaki zamanlanmış iş, son zamanlanmış iş; saati gelen zamanlanmış iş 2 dakikada başlamadıysa "Gecikti".

### Sistem ayarları
<sub>24. Ekranlar ve fonksiyonlar · Mockup · 25/25</sub>

![Sistem ayarları](mockups/m24e-0334-sistem-sahibi-ayarlari.png)

- **Admin'in ötesinde:** Bu ekranı yalnız System owner (bizim hesabımız) görür.
- **Motor ayarları:** Çözücü, süre bütçesi, işçi sayısı, eş zamanlı çalışma sınırı.
- **Veri sözlüğü:** Alan sınıfı, kaynak önceliği, Manuel ve Senaryo.
- **Lisans ve sürüm:** Kurulum tipi, sürüm ve lisans bilgisi.
- **Uygulama (2.4, K-104, K-105):** Ekranda salt okunur sürüm satırı, veri sözlüğü ve şifre ve oturum ayarları vardır. Motor ayarları 10.13'te, lisans 11.3'te, sürüm güncelleme 11.2'de gelir. Yetki matrisi Kullanıcılar ekranından açılır (docs/12).
- **Uygulama (5.6, K-164):** dört sekme: Veri sözlüğü · Giriş ve oturum (Şifre, Oturum) · Sistem sağlığı (İzleme eşikleri, Excel yükleme, Ham veri temizliği) · Zamanlanmış işler. Birden çok bölümlü sekmede solda alt menü; formlar sıkı, her bölümün şeridinde Vazgeç ve Kaydet. Ekranı 96 ya da 92 okuma yetkisi olan görür; Admin yalnız Zamanlanmış işler sekmesini salt okunur görür (docs/12).
