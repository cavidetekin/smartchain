# Smartchain

Tedarik zincirindeki orta ölçekli, sipariş odaklı üreticiler için ERP'den bağımsız üretim planlama aracı. ERP'deki siparişi, stoğu, ürün ağacını ve kaynak kapasitesini alır; kapasite ve malzeme kısıtları altında teslimi en iyileyen planı optimizasyonla (LP / MILP) hesaplar; planlamacıya karşılaştırılabilir senaryolar, düzenlenebilir bir plan ve nedenleriyle uyarılar verir.

## Çalışma kuralları

- **Tek kaynak `docs/`.** Değişiklik önce docs'ta (karar, sözleşme, prensip), sonra kodda (K-54). Docs ile kod çelişirse dur ve sor.
- **Sıra `GELISTIRME_ADIMLARI.md`.** Adımlar sırayla, ekran ekran ve fonksiyon fonksiyon ilerler. Sıradaki adım dışında iş yapma; kapsam büyütme.
- **Motor en son.** Optimizasyon, çözüm motoru ve simülasyonlar Aşama 10'da. O zamana kadar ekranlar plan fikstürüyle ve sahte motorla çalışır; motor arayüzü baştan sabittir.
- **Commit kuralı:** testler geçmeden commit ve push yapılmaz. Sıra: `npm run build` → `SMARTCHAIN_SKIP_WEB_TESTS=1 python -m pytest -n 4 --dist worksteal` → `npm test` → `tsc` (build önce: internetsizlik testi taze derlemeyi tarar; değişkenle pytest arayüz testlerini atlar, onlar `npm test`te bir kez koşar; pytest dört işçiyle paralel, her işçinin kendi test veritabanı `Smartchain_gwN_test`, K-217). Komut zincirinde biri başarısız olursa zincir durur (`&&`, `set -e`); başarısızlık incelenmeden devam edilmez.
  - Geliştirme ve düzeltme sırasında tam zincir koşulmaz: yalnız değişen yerlerin testleri (ilgili pytest dosyaları, ilgili arayüz testleri) ve `tsc` koşulur.
  - Tam zincir (build → pytest → npm test → tsc) yalnız adımın kapanışında, commit'ten önce bir kez koşar.
  - Kapanış zincirinde test düşerse zincir baştan koşmaz: düşen testler düzeltilir, yalnız onlar (ve aynı dosyalar) yeniden koşturulur; geçince commit ve push.
- **Dosya kodlaması:** dosyalar her zaman UTF-8 (BOM'suz) yazılır. PowerShell'de dosya yazarken ve okurken kodlama açıkça belirtilir (Windows PowerShell 5.1 varsayılanı ANSI'dir, `-Encoding utf8` ise BOM ekler; yazmada `[IO.File]::WriteAllText(yol, metin, (New-Object Text.UTF8Encoding $false))`, okumada `[IO.File]::ReadAllText(yol, [Text.Encoding]::UTF8)`). Mümkünse dosya düzenlemesi Python ya da düzenleme aracıyla yapılır.
- **Bitti tanımı:** prensip slaytı ve mockup okundu → API, ekran ve test yazıldı → sentetik veriyle çalışıyor → docs'ta "uygulandı" işlendi → demo yapıldı. Biri eksikse adım kapanmaz (K-55).
- **Görsel kontrol (arayüz değişikliğinden sonra, kullanıcıya vermeden önce):** etkilenen her ekranı ve durumu (boş, dolu, değişmiş, hata, pencerenin hâlleri) tarayıcıda Playwright ile açıp ekran görüntüsü al; mockup ve docs/12 standardıyla karşılaştır, hizalama ve tutarlılık hatalarını kendin düzelt. Raporda neleri açıp kontrol ettiğini listele. Görsel kontrolde geliştirme veritabanına sahte veri yazılmaz; sahte durumlar (ör. "alttaki değer değişti") test veritabanında (`Smartchain_test`) ya da ayrı bir görsel kontrol veritabanında kurulur (K-172). Playwright yalnız geliştirme ortamındadır (`.venv`), ürün paketine girmez.
- **Testler geliştirme veritabanına yıkıcı işlem yapamaz.** Bütün veritabanı testleri `Smartchain_test`'te koşar (K-103); ad `_test` ile bitmiyorsa hiçbir test çalışmadan durur. Zincir arayüz, API ve motor açıkken de çalışır, pencere kapatmak gerekmez. Silen, açan ya da geçiş çalıştıran kod test sırasında adı `_test` ile bitmeyen veritabanını reddeder (`installer/setup_db.py`). Veritabanı testleri atlanırsa koşu başarısız olur.
- **Geliştirme veritabanında geri alma, silme ve sıfırlama kullanıcının açık onayı olmadan çalıştırılmaz** (K-165): `alembic downgrade`, sentetik `reset` ve `unload` gibi. Önce mevcut geçiş durumu kontrol edilir (`alembic -c db/alembic.ini current`). Kod da bunları adı `_test` ile bitmeyen veritabanında yalnız etkileşimli terminalde, veritabanının adı yazılınca çalıştırır (`db/guard.py`); komut zincirinde ve yönlendirilmiş girdiyle çalışmazlar.
- **Açık süreç bırakma:** kendi başlattığın sunucu ve süreçleri (vite, uvicorn, test örnekleri) iş bitince kapat; kapatamadıysan raporda yaz.
- **Kararlar numaralı.** Karar K-n, açık konu A-n (`docs/00-kararlar.md`). Kodda ve commit mesajında bu numaralara atıf yap.

## Mimari (özet)

- Kurulum müşterinin sunucusunda, internete kapalı ağda; uzaktan erişim yok. Kodda ve pakette internet bağımlılığı olmaz (CDN, çevrimiçi lisans, dış servis yok).
- Yalnız Windows Server. Python; API FastAPI, IIS arkasında Windows servisi. Motor ayrı Windows servisi, her iş kendi sürecinde.
- Ürüne ayrılmış ayrı MS SQL Server instance'ı. İş kuyruğu SQL Server'daki Job tablosu; ek bileşen yok.
- Modelleme katmanı çözücüden bağımsız (aday HiGHS). LLM Faz 1'de kapalı.
- Roller (K-99): System owner, Admin, Key user, End user; adlar her yerde böyle (arayüz, docs, kod, veri). End user fonksiyon çalıştıramaz ve veriyi elle değiştiremez; raporlama tarafında serbesttir (görünüm, alan, koşullu biçim, Excel). Yetki matrisi kodda (`app/api/permissions.py`, K-100).

## Veri

- **İki katman (K-58).** Entegrasyon tabloları (`stg.*`) ERP'nin dilidir: Id yok, ilişkiler kodla (MaterialCode, LocationCode…). Ana tablolar Id + Code taşır; motor, ekranlar ve raporlar yalnız ana tabloları okur.
- **ETL sırası:** Staging'e çekme (SQL view, Excel; API Faz 2) → yapısal doğrulama → veri kuralları (işlenmiş katmanda, `prc`; ham `stg` değişmez, K-140) → referans kontrolü ve kod→Id → değer önceliği (ERP, kural, elle; varsayılan yok, K-138; ERP değeri her zaman saklanır) → versiyonlu yazma (VersionFrom / VersionTo).
- **Ek alanlar (K-59):** ana veride AdditionalText1–7 ve AdditionalNumber1–3, yapı ve işlem verisinde AdditionalText1–3 ve AdditionalNumber1–2; etiketleri FieldDefinition'da.
- Tablo ve alan adları `docs/02-veri-modeli.md` ve `docs/03-entegrasyon.md` ile birebir; sözleşme alan adlarını değiştirme.
- **Şemalar (K-62, K-140, K-184):** `stg` entegrasyon (ham), `prc` işlenmiş staging, `core` ana veri ve işlem verisi, `param` parametreler, `planning` plan çıktıları, `adm` veri yönetimi ve sistem, `cache` önbellek (girişlerden hesaplanan ara sonuçlar; veri değildir, silinirse yeniden üretilir). Aynı ad katmanlarda: `stg.Material` → `prc.Material` → `core.Material`.
- **Versiyonlu tablolar (K-63):** birincil anahtar `Id + VersionFrom`; `Id` kaydın bütün versiyonlarında aynı. Versiyonlu tabloya fiziksel FK yok, bütünlüğü aktarım sağlar; tekillik yalnız güncel kayıtta (`VersionTo IS NULL`).
- **Şema docs'tan üretilir (K-64):** `db/models.py` ve `docs/07-veritabani.md` elle değiştirilmez. Sıra: docs → `python db/generate.py` → `alembic -c db/alembic.ini revision --autogenerate -m "..."` → geçişi gözden geçir.

## Arayüz

- U-1…U-24 bağlayıcıdır (`docs/04-arayuz-prensipleri.md`). Ekran ağırlıkla nötr, indigo ana aksiyon, mor ikincil aksiyon, durum renkleri yalnız durum için; her tablo sıralanır, filtrelenir, alanları açılıp kapanır; ana tablo ekrana sığar, kenar menü daraltılır; varsayılan yazı sıkıdır, kullanıcı dört boyuttan birini seçer.
- Yazı tipleri Instrument Sans (metin) ve Inter (sayı, tarih, kod; eşit genişlikte rakamlar), pakete gömülü (K-86). Sayı ve tarih Türkçe biçimde.
- Ön yüz React (TypeScript), internetsiz; tablolar kendi bileşenimiz (TanStack Table üzerine). Ekranlar kenar menüde gruplu, en çok iki seviye; üst sekmeyle ekran geçişi yok (K-81, K-82, `docs/12-on-yuz.md`).

## Dil ve adlandırma

- Kod, tablo ve alan adları İngilizce; arayüz metinleri ve docs Türkçe.
- Ürün ERP bağımsızdır: kodda, arayüzde ve docs'ta ERP marka adı geçmez.
- Ekran, fonksiyon ve rapor numaraları docs'taki sade numaralardır (ör. ekran 02, fonksiyon 16); "P-KAY-03" gibi kod üretme.

## Faz 1 dışı (dokunma)

Set-up, kalıp, fırın, faz bazlı işçi tüketimi, raf ömrü kuralları (yalnız uyarı var), LLM, çoklu lokasyon, ERP'ye geri yazma, AD / SSO, bulut, verim önerisi (K-128), alokasyon (talep sınıfına kaynak grubu ve dönem bazında kapasite payı; K-192).

## Docs haritası

| Dosya | İçerik |
|---|---|
| `docs/00-kararlar.md` | Bütün kararlar (K-n) ve açık konular (A-n) |
| `docs/01-mimari.md` | Mimari kararlar (MDD 19) |
| `docs/02-veri-modeli.md` | Ana tablolar ve alanlar (MDD 21) |
| `docs/03-entegrasyon.md` | Entegrasyon tasarımı ve `stg.*` tabloları (MDD 26) |
| `docs/04-arayuz-prensipleri.md` | U-1…U-24 (MDD 23) |
| `docs/05-ekranlar.md` | 32 ekran ve ekran mockupları (MDD 24) |
| `docs/06-fonksiyonlar.md` | 107 fonksiyonun çalışma prensipleri ve mockupları (MDD 24) |
| `docs/07-veritabani.md` | Veritabanı haritası: şemalar ve tablolar (üretilmiş) |
| `docs/08-api.md` | API kuralları: katmanlar, adresler, hata cevabı, log, ayarlar |
| `docs/09-motor-arayuzu.md` | Motor arayüzü, sahte motor, motor servisi (geliştirme 0.5) |
| `docs/10-kurulum.md` | Kurulum iskeleti: paket, Windows servisleri, IIS, SQL Server, temiz makine testi (geliştirme 0.6) |
| `docs/11-sentetik-veri.md` | Sentetik veri seti: hayali şirket, boyut, bilerek konmuş durumlar, temiz ve kirli hâl (MDD 22) |
| `docs/12-on-yuz.md` | Ön yüz teknolojisi ve kabuk: menü, bağlam çubuğu, daraltma (geliştirme 1.1) |
| `docs/mockups/` | Mockup görselleri |

Motorun iç tasarımı (MDD 18), raporlar (25), kurulum paketinin tamamı (27) ve fazlama (28) ilgili aşamaya gelince eklenir.

## Komutlar

```
pip install -r requirements.txt
python db/generate.py                              # docs → db/models.py, docs/07-veritabani.md
alembic -c db/alembic.ini upgrade head             # veritabanını güncelle (SMARTCHAIN_DB_URL)
alembic -c db/alembic.ini upgrade head --sql       # bağlantısız: SQL betiğini yazdır
alembic -c db/alembic.ini downgrade -1             # son geçişi geri al
uvicorn app.api.main:app --reload --port 8000      # API'yi başlat (geliştirme)
python -m app.engine.service                       # motor servisini başlat (geliştirme; sahte motor)
python -m app.data.synthetic load                  # sentetik veri v0'ı ana tablolara yükle (docs/11, K-79)
python -m app.data.synthetic excel                 # sentetik verinin kirli hâli (entegrasyon Excel'i)
python -m app.data.synthetic sql                   # kirli hâl: entegrasyon veritabanına ham tablolar ve view'lar (K-130)
python -m app.data.synthetic rules                 # demo veri kuralları (docs/11, K-141; kurulumda varsayılan kural yok)
python -m app.data.synthetic plan                  # plan fikstürü: üç plan (docs/11, K-205); --summary özet, --regenerate dosyayı üretir
python -m app.data.synthetic reset   # aktarımları geri alıp temiz sentetik hâle döner (onay ister)
python -m app.periods status                       # dönem tablosu önbelleği (K-184): senaryo, gün aralığı, satır sayısı
python -m app.periods rebuild [--scenario <id>]    # önbelleği düşürüp girişlerden yeniden kurar
python -m app.periods drop [--scenario <id>]       # önbelleği boşaltır; ilk kullanımda yeniden kurulur
python -m pytest                                   # testler sıralı (performans testleri hariç); Smartchain_test'te, başka veritabanı için SMARTCHAIN_TEST_DB_URL
python -m pytest -n 4 --dist worksteal             # paralel (K-217; zincirdeki hâl): işçi başına Smartchain_gwN_test
python -m pytest -m "not slow" tests/test_x.py    # geliştirmede ilgili testler, yavaşlar hariç
python -m pytest -m perf                           # performans testleri (ayrıca, sıralı; ortanca ölçüm, docs/08)
powershell -File installer\build.ps1               # internetsiz kurulum paketi (dist\), yalnız geliştirmede
cd app/web; npm ci; npm run dev                    # arayüz (http://localhost:5173; API 8000'de açık olmalı)
cd app/web; npm test; npm run build                # arayüz testleri ve derleme (docs/12)
```
