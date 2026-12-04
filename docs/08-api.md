# API kuralları

Uygulama iskeletinin (adım 0.3) ve iş kuyruğunun (adım 0.4) kuralları. Yeni her uç nokta bunlara uyar.

## Katmanlar

| Katman | Klasör | Görev |
|---|---|---|
| Uç nokta | `app/api/routers/` | HTTP isteğini karşılar, girdiyi doğrular, servisi çağırır. İş kuralı içermez. |
| Servis | `app/api/services/` | İş kuralları. Veritabanına doğrudan değil, repository üzerinden erişir. |
| Repository | `app/api/repositories/` | Veritabanı sorguları. Yalnız `core`, `param`, `planning`, `adm` okunur ve yazılır; `stg` yalnız ETL'de (K-58). |
| İş kuyruğu | `app/jobs/` | `adm.Job` sorguları; API ile motor servisinin ortak kütüphanesi. İş kuyruğu servisi repository yerine bunu kullanır. |
| Motor | `app/engine/` | Motor arayüzü, sahte motor, motor servisi (`docs/09-motor-arayuzu.md`). API motoru çağırmaz; plan hesabını `submit_plan_run` ile kuyruğa koyar. |

## Veritabanı oturumu

- Her istek kendi oturumunu `get_session` bağımlılığından alır; oturum kapanınca bağlantı havuza döner (havuz 5 + 10).
- **Dosya ve akış yanıtı veren uç noktalarda** (dışa aktarım, indirme) oturum yanıt gönderilmeden kapanır:
  `Depends(get_session, scope="function")`. Dosya istemciye akarken bağlantı havuzdadır; yavaş ya da kopan istemci
  bağlantı tutamaz. Akış hâlinde okunan sorgu sonucu (stream_results) hata olsa da kapatılır.
- Test: arka arkaya 30 aktarım ve yarıda kopan indirmeden sonra havuzdan alınmış bağlantı sayısı başlangıçtaki gibi
  (`tests/test_export_connections.py`).

## Adresler

- Bütün uç noktalar `/api` ile başlar. Adlar İngilizce ve küçük harf (`/api/health`, ileride `/api/materials`).
- API belgesi `/api/docs` ve şeması `/api/openapi.json` yalnız geliştirmede açılır (`SMARTCHAIN_ENABLE_DOCS=true`); belge dışarıdan JavaScript yüklediği için (kapalı ağ kuralı), şema da oturumsuz okunabildiği için (2.2) kurulum paketinde kapalıdır.

## Hata cevabı

Her hata aynı biçimde döner; mesaj Türkçe ve kullanıcıya gösterilebilir:

```json
{"error": {"code": "material_not_found", "message": "Malzeme bulunamadı.", "trace_id": "445ecdbb3634", "details": []}}
```

- **İş kuralı hatası:** servis `AppError(code, message, status_code)` fırlatır.
- **Girdi hatası (422):** `code = "validation"`; `details` her hatalı alanı (`field`, `problem`) listeler.
- **Veritabanına ulaşılamıyor (503):** bağlantı kurulamaz ya da havuzda boş bağlantı kalmazsa (havuz zaman aşımı) her uç nokta `code = "database_unavailable"` döner; 500 değildir. Ön yüz bunu "Veriye ulaşılamıyor" diye gösterir.
- **Beklenmeyen hata (500):** kullanıcıya yalnız takip numarası gösterilir; ayrıntı ve yığın izi loga yazılır. Kapalı ağda destek bu numarayla verilir.

## Takip numarası ve log

- Her isteğe 12 karakterlik bir takip numarası verilir; cevapta `X-Trace-Id` başlığında ve hata gövdesinde yer alır.
- Log: konsol ve `logs/smartchain.log` (her gece döner, 30 gün saklanır). Her satırda takip numarası bulunur. Motor servisi kendi dosyasına yazar (`logs/engine.log`).

## Ayarlar

Ortam değişkenleri (`SMARTCHAIN_` önekiyle) ya da kök klasördeki `.env` dosyası (`.env.example` örnek):

| Ayar | Varsayılan |
|---|---|
| `SMARTCHAIN_DB_URL` | localhost, `Smartchain` veritabanı, Windows oturumu |
| `SMARTCHAIN_TEST_DB_URL` | boş · yalnız testler, yalnız ortam değişkeni; boşsa geliştirme bağlantısından türetilir (`Smartchain_test`, K-103) |
| `SMARTCHAIN_LOG_DIR` | `logs` |
| `SMARTCHAIN_LOG_LEVEL` | `INFO` |
| `SMARTCHAIN_ENABLE_DOCS` | `false` |
| `SMARTCHAIN_JOB_WATCH_SECONDS` | `1.0` · iş kuyruğunu izleme aralığı; `0` izlemeyi kapatır |
| `SMARTCHAIN_EXPORT_DIR` | `exports` · arka planda hazırlanan Excel dosyaları (K-93); süresi geçenleri motor servisi siler |
| `SMARTCHAIN_IMPORT_DIR` | `imports` · yüklenen Excel dosyaları (K-129); silme 5.4'te |
| `SMARTCHAIN_SESSION_COOKIE_SECURE` | `true` · oturum çerezi yalnız HTTPS'te gider (K-97). HTTPS'siz test kurulumunda ve testlerde `false`. Edge ve Chrome `http://localhost`'ta da kabul eder |
| `SMARTCHAIN_ALLOWED_ORIGINS` | boş · durum değiştiren isteklerde izin verilen `Origin`'ler, virgülle (ör. `http://localhost:5173`). Boşsa `Origin`'in host'u isteğin `Host`'u olmalı (K-97) |

## Oturum ve kimlik (K-97, K-98, fonksiyon 89)

Kullanıcı oturumdan gelir; uç noktalar kullanıcıyı parametre olarak almaz. Oturum `smartchain_session` çerezindedir (HttpOnly, SameSite=Strict, `Path=/api`, tarayıcı kapanınca biter). `/api/health` ve `POST /api/auth/login` dışındaki her uç nokta oturum ister.

| Adres | Ne |
|---|---|
| `POST /api/auth/login` | `{"user_name", "password"}` → 200 `{"user": …}` ve çerez (cevap `GET /api/auth/me` ile aynı) |
| `POST /api/auth/logout` | 204; oturum kapanır, çerez silinir, bu oturumun WebSocket'leri 4401 ile kapanır |
| `GET /api/auth/me` | `{"id", "user_name", "full_name", "role", "font_size", "permissions": {"10": "read", …}, "must_change_password", "password_change_reason", "idle_seconds_left", "session": {"idle_minutes", "warning_minutes"}, "policy": {"min_length", "require_letter_and_digit", "history_count", "lock_after", "lock_minutes"}}`. Etkinlik sayılmaz |
| `POST /api/auth/activity` | Hareketsizlik sayacını sıfırlar → `{"idle_seconds_left"}`. Arayüz yalnız kullanıcı girdisi olduysa, en çok dakikada bir çağırır |
| `POST /api/auth/password` | `{"current_password", "new_password"}` → 204 |
| `PUT /api/auth/preferences` | `{"font_size": 12, 13, 14 ya da 16}` → 204; kullanıcının yazı boyutu (U-23), denetim izine yazılmaz |

**Giriş hataları** (gövde hesabın varlığını sızdırmaz; bilinmeyen kullanıcı adı da aynı sayaçla işler, K-98):

| Durum | Kod | Mesaj ve `details` |
|---|---|---|
| Kullanıcı adı ya da şifre hatalı | 401 `login_failed` | "Kullanıcı adı ya da şifre hatalı." · `[{"remaining_attempts": 2, "lock_after": 5, "lock_minutes": 15}]` |
| Hesap kilitli | 403 `account_locked` | "Hesap kilitli. 12 dk sonra açılır; yöneticiniz de açabilir." · `[{"minutes_left": 12}]` |
| Hesap kapalı (yalnız şifre doğruysa) | 403 `account_inactive` | "Hesap kapalı. Yöneticiniz açabilir." |

**Oturum hataları:**

| Durum | Kod |
|---|---|
| Çerez yok ya da oturum kapanmış | 401 `not_authenticated` |
| Hareketsizlik sınırı geçti (oturum "Zaman aşımı" ile kapanır) | 401 `session_expired` |
| Şifre değişikliği bekliyor (ilk giriş, sıfırlama, süre doldu); yalnız `me`, `activity`, `password`, `logout` açık | 403 `password_change_required` |
| Durum değiştiren istekte izinsiz `Origin` | 403 `bad_origin` |

**Şifre değiştirme hataları:** mevcut şifre yanlışsa 401 `current_password_wrong` (kilit sayacına girmez, denetim izine "Başarısız şifre değişikliği"); politika sağlanmazsa 422 `password_policy`, `details` sağlanmayan kurallar: `[{"field": "new_password", "problem": "min_length" | "letter_and_digit" | "contains_user_name" | "history" | "same_as_current"}]`. Başarılı değişiklik kullanıcının diğer oturumlarını "Şifre değişti" ile kapatır.

**Etkinlik:** `UserSession.LastActivityAt` yalnız giriş, `activity` ve `password`'da güncellenir; liste sorguları, iş listesi, veri versiyonu ve WebSocket ping'i oturumu uzatmaz. Karşılaştırmalar veritabanı saatiyle (`SYSUTCDATETIME()`).

**Şifre** hiçbir cevapta, logda ve denetim izinde yer almaz; 422 cevabı girilen değeri geri döndürmez.

## Yetki (K-99, K-100, fonksiyon 90)

Matris kodda (`app/api/permissions.py`): 4 rol × 107 fonksiyon; grup tablosu docs/06 fonksiyon 90'da. Hücre düzeyleri `full` (tam), `owner` (hepsini okur, yalnız kendi nesnesini değiştirir), `self` (yalnız kendi kayıtları), `read` (salt okunur), `none`. `GET /api/auth/me` rolün düzeylerini `permissions`'ta verir; arayüz menüyü ve düğmeleri buna göre gösterir, güvenlik sunucudadır.

- **Her uç nokta bir fonksiyon ve erişime bağlıdır** (`deps.require(fn, access)`, `access`: `read` | `write`). Bağsız uç nokta testte yakalanır; açık olanlar yalnız `GET /api/health` ve `POST /api/auth/login`.
- **Yetkisiz istek 403 `forbidden`**; denetim izine "Yetkisiz istek" (ObjectType "Fonksiyon", ObjectKey fonksiyon numarası; NewValue rol, yöntem, adres, gereken rol):

  ```json
  {"error": {"code": "forbidden", "message": "Bu işlem için Admin yetkisi gerekir. Yetki için yöneticinize başvurun.",
             "trace_id": "…", "details": [{"function": 93, "function_name": "İş kuyruğu yönetimi", "access": "write",
                                          "required_role": "Admin"}]}}
  ```

  Gereken rol System owner ise mesajın sonu "Smartchain desteğine başvurun." olur.
- **Nesne bağlamı:** yalnız sahibi değiştirir, diğerleri salt okunur görür. Sahibi değilken değiştirme 403 (ör. `view_not_owner`: "Bu görünümü yalnız sahibi değiştirebilir."), denetim izine "Yetkisiz istek" (sebep "sahibi değil").
- **Rol değişikliği** bir sonraki istekte geçerlidir; oturum kapanmaz. Her yetkili cevapta `X-Smartchain-Role` başlığı oturumdaki rolü taşır; arayüz farklı görürse `me`'yi yeniler.
- **Tanınmayan rol** (bozuk kayıt): oturum "Kapatıldı" ile kapanır, denetim izine "Geçersiz rol", 401 `not_authenticated`.

| Uç nokta | Fonksiyon · erişim |
|---|---|
| `/api/auth/me` · `activity` · `password` · `preferences` · `logout` | 89 · yazma (herkes) |
| `GET /api/data-versions/current` | 82 · okuma (bağlam çubuğu; herkes) |
| `/api/<liste>/columns` · `query` · `groups` · `values` | listenin fonksiyonu · okuma (malzeme: 10) |
| `/api/<liste>/views…` | listenin fonksiyonu · okuma (K-99: görünüm kaydetmek okuma yetkisiyle); değiştirme ve silmede sahiplik |
| `POST /api/<liste>/export` · `GET /api/exports/{id}/file` | 86 · yazma ve listenin fonksiyonu · okuma; indirmede yalnız işi başlatan |
| `GET /api/jobs` | 48 · okuma (kendi işleri); `?scope=all` 93 · okuma (herkesin işleri) |
| `GET /api/jobs/{id}` | kendi işi 48 · okuma; başkasının işi 93 · okuma |
| `POST /api/jobs/{id}/cancel` | kendi işi 48 · yazma; başkasının işi 93 · yazma |
| `POST /api/jobs/{id}/prioritize` | 93 · yazma |
| `GET /api/system-health` · `GET /api/system-events/{id}` · ortak liste `system-events` | 94 · okuma (`detail` yalnız 96 · okuma) |
| Ortak listeler `job-queue`, `job-runs` | 93 · okuma |
| Ortak liste `transfer-history` · `GET /api/transfers/{job_id}` · `GET /api/transfers/{job_id}/excel` | 08 · okuma (K-156) |
| `GET /api/cleanup` | 09 · okuma (Admin ve Key user sonucu görür) · `GET /api/cleanup/plan` · `POST /api/cleanup` 09 · yazma (yalnız System owner; K-156) |
| `GET /api/settings/health` · `PUT /api/settings/health` | 96 · okuma · yazma |
| Ortak liste `audit-log` · `GET /api/audit-log/{id}` · `GET /api/audit-log/{id}/history` | 98 · okuma (Key user yalnız kendi kayıtları) |
| `WS /api/ws` | 48 · okuma (el sıkışmada) |
| `GET /api/users/{id}` | 88 · okuma |
| `POST /api/users` · `/api/users/{id}/…` | 88 · yazma; ek kurallar "Kullanıcılar" bölümünde |
| `GET /api/field-definitions/{tablo}/{alan}` · `GET /api/settings/login-policy` | 96 · okuma |
| `PUT /api/field-definitions/{tablo}/{alan}/label` · `PUT /api/settings/login-policy` | 96 · yazma |
| `GET /api/permissions/matrix` · `GET /api/permissions/matrix/export` | 90 · okuma (Admin ve System owner) |

## Kullanıcılar (K-101, fonksiyon 88)

Liste `users` adıyla ortak liste sözleşmesini kullanır (`/api/users/columns`, `query`, `groups`, `values`, `views…`, `export`; okuma 88). Alanlar `FullName`, `UserName`, `Role`, `Status` (hesaplı: Aktif, Pasif, Kilitli, İlk giriş bekliyor), `LastLoginAt`.

| Adres | Ne |
|---|---|
| `GET /api/users/{id}` | `{"user": {…, "status", "open_sessions"}, "actions": {"role", "name", "reset", "unlock", "close", "reopen": {"allowed", "reason", "required_role"}}, "assignable_roles": […]}`; satır menüsü bununla açılır. System owner hesabı Admin'e 404 |
| `POST /api/users` | `{"full_name", "user_name", "role"}` → 201 `{"user", "temporary_password"}` |
| `PUT /api/users/{id}/role` | `{"role"}` → `{"user"}` |
| `PUT /api/users/{id}/name` | `{"full_name"}` → `{"user"}` |
| `POST /api/users/{id}/reset-password` | → `{"user", "temporary_password"}`; oturumlar "Şifre değişti" ile kapanır, WebSocket'leri 4401 |
| `POST /api/users/{id}/unlock` | → `{"user"}` |
| `POST /api/users/{id}/close` | → `{"user"}`; oturumlar "Kapatıldı" ile kapanır, WebSocket'leri 4401 |
| `POST /api/users/{id}/reopen` | → `{"user"}`; kilit ve sayaçlar temizlenir, şifre değişmez |

- **System owner gizli:** System owner hesapları yalnız System owner'a görünür. Admin'de liste, sayılar, gruplar, değer listeleri ve Excel (arka plan işi dahil) bu satırları içermez; `/api/users/{id}` ve altındaki uçlar bilinmeyen hesapla aynı 404 `user_not_found` cevabını verir, deneme denetim izine "Yetkisiz istek" yazılır. Kullanıcı adı benzersiz olduğundan yalnız ekleme çakışması (409) adın dolu olduğunu gösterir. Liste tanımında `row_scope` (role göre satır koşulu); rol bilinmiyorsa en dar kapsam.
- Geçici şifre içeren cevaplarda `Cache-Control: no-store`; şifre yalnız commit başarılıysa döner, hiçbir yere yazılmaz.
- **Hatalar:** bilinmeyen hesap 404 `user_not_found`; biçim 422 `validation`; kullanıcı adı doluysa 409 `user_name_taken`, `details`: `[{"field": "user_name", "problem": "…", "suggestion": "burak2"}]`; koruma kuralı 409 `user_protected`, `details`: `[{"rule": "last_admin"}]` (`self`, `system_owner`, `last_admin`, `inactive`, `not_locked`, `already_active`, `already_inactive`); System owner yetkisi gereken işlem 403 `forbidden` (gereken rol System owner). Reddedilenler denetim izine "Yetkisiz istek".
- `GET /api/users/{id}`'nin `actions` alanı ile yazma uçları aynı kuraldan beslenir (`services/users.py`).
- **Denetim izi:** `UserId` işlemi yapan, `ObjectType` "Kullanıcı", `ObjectKey` hedefin kullanıcı adı; `OldValue` ve `NewValue` JSON, anahtar alan adı. Eylemler: Kullanıcı oluşturuldu, Rol değişikliği, Ad soyad değişikliği, Şifre sıfırlama, Kilit açıldı, Kullanıcı kapatıldı, Kullanıcı geri açıldı.

## Sistem ayarları ve yetki matrisi (K-100, K-104, K-105)

Veri sözlüğü listesi `field-definitions` adıyla ortak liste sözleşmesini kullanır (okuma 96). Alanlar `TableName`, `FieldName`, `DisplayLabel`, `Description` (varsayılan gizli), `FieldClass`, `FieldKind` (Veri · Sistem · Hesaplanan; K-221), `ValuePriority`, `ManualOverrides`, `EditableInWorkspace`, `IsRequired`, `DefaultValue`, `IsAdditional`. Liste tanımındaki `key_fields` satırda her zaman döner.

| Adres | Ne |
|---|---|
| `GET /api/field-definitions/{tablo}/{alan}` | Alan, `label`, `standard_label`, `description`, `is_additional`, öteki alanlar, `options` (`field_class` seçenekleri; Değer önceliği kalktı, K-172), `manual_reason`, `manual_count`, `used_in_views`, `used_in_rules`. Yoksa 404 `field_not_found` |
| `PUT /api/field-definitions/{tablo}/{alan}/label` | `{"label"}`, en çok 40 karakter; boşsa standart etiket. Aynı tabloda aynı etiket 409 `label_taken`. İz "Alan etiketi değişikliği" |
| `GET /api/settings/login-policy` | `{"values", "defaults", "limits"}` |
| `PUT /api/settings/login-policy` | Değişen anahtarlar; sınır dışı ya da uyarı süresi oturum süresinden kısa değilse 422, hiçbiri yazılmaz. İz "Ayar değişikliği", anahtar başına |
| `GET /api/permissions/matrix` | Roller, 22 grup satırı, 107 fonksiyon, istisnalar |
| `GET /api/permissions/matrix/export` | Excel: fonksiyon başına bir satır (103). İz "Dışa aktarım" |

**Sözlüğün kapsamı (K-221):** `db/dictionary.py` core, param, planning (plan çıktıları) ve cache tablolarını okur (önbellek durum tabloları `*CacheState` hariç). Kaynağı "Sistem" olan kolonlar `FieldKind` Sistem ile girer; teknik kolonlar girmez: `Id`, `VersionFrom`, `VersionTo`, `ImportBatchId`, `BusinessKey`, `BaseRowId`, `OverriddenFields` ve `…Id` ile biten ilişki ve anahtar kolonları (listeler bunların yerine kod gösterir). Plan listelerinin (K-208) ve önbellek tablosundan okunan listelerin (K-184) tabloda olmayan kolonları liste adıyla satırdır (`TableName` = liste adı, `FieldKind` Sistem, `FieldClass` Önbellek ya da Plan; standart etiket listenin `labels`'ından, açıklama `notes`'tan). Geçişler tablo satırlarını yazar; liste satırları ve `FieldKind` API başlarken tamamlanır (`services/field_definitions.sync_dictionary`; tekrar çalıştırmak güvenlidir, System owner'ın etiketi ezilmez). Kolon etiketi: liste satırının Label'ı, yoksa tablo satırının Label'ı, yoksa liste tanımının etiketi (`repositories/lists.list_labels`). Etiket değişikliği (`PUT …/label`) liste satırında da aynı uçtur.

## Hesaplanan alan (K-221, fonksiyon 106)

Okuma oturumu olan herkes (106 okuma; formülü görür), yazma ve `check` Admin ve System owner (106 yazma; Key user ve End user 403). Alan `adm.CalculatedField`'da, etiketi ve sözlük satırı `adm.FieldDefinition`'da (`FieldKind` Hesaplanan; sınıf tablonun sınıfı, liste adında Plan ya da Önbellek). `FieldName` sistem kimlikten verir: `Calculated_<nn>`, en az iki hane (`Calculated_01` … `Calculated_99`, `Calculated_100`); silinen alanın adı yeniden verilmez. Eski `Calc_<n>` adları geçiş 0093'le yeni ada, onları taşıyan görünüm, sekme filtresi, pano parçası ve formüllere taşındı.

| Adres | Ne |
|---|---|
| `GET /api/calculated-fields` | `?table=` ile süzülebilir. `[{"id", "table", "field", "label", "description", "formula", "result_kind", "decimals", "is_percent", "default_aggregate", "weight_field", "is_active", "updated_at"}]`; `formula` güncel etiketlerle |
| `GET /api/calculated-fields/targets` | Bağlanabilecek yerler: listesi olan sözlük tabloları ve plan / önbellek listeleri: `[{"name", "title", "kind": "table" \| "list", "list"}]`; `list` denetim ve alan seçici için kullanılan liste |
| `POST /api/calculated-fields/check` | `{"table", "formula", "list"?, "id"?}` → `{"ok", "result_kind", "formula", "references", "error": {"message", "position"} \| null}`. Ayrıştırma, tip ve döngü (`id`: düzenlenen alan; döngü metninde kendi etiketi). Veri okunmaz, önizleme yok (K-221 demo düzeltmesi) |
| `POST /api/calculated-fields` | `{"table", "label", "formula", "result_kind", "decimals"?, "is_percent"?, "default_aggregate"?, "weight_field"?, "description"?, "list"?}` → 201, alan. Hatalı formül 422 `formula_invalid` (`details`: `[{"field": "formula", "problem", "position"}]`), döngü 422 `formula_cycle`, sonuç türü uyuşmazlığı 422, aynı tabloda aynı etiket 409 `label_taken`. İz "Hesaplanan alan ekleme" |
| `PUT /api/calculated-fields/{id}` | Aynı gövde; tablo değişmez. İz "Hesaplanan alan değişikliği" |
| `DELETE /api/calculated-fields/{id}` | 204; sözlük satırı da silinir. Başka bir hesaplanan alan kullanıyorsa 409 `in_use`. Görünüm ve kurallardaki kullanımı görünüm açılırken ayıklanır. İz "Hesaplanan alan silme" |

**Formül dili (`app/calc/formula.py`; eval yok, kendi ayrıştırıcımız; SQL'e parametreli ifade olarak derlenir):**

- **Alan:** `[Etiket]` ya da `[AlanAdı]`; ilişkili alan `[Malzeme · Malzeme grubu]` ya da `[MaterialId/MaterialGroup]`; aynı tablonun öteki hesaplanan alanı da (`[Zamanında %]`). Kaydedilirken alan adına çevrilir (`[OnTimeQuantity]`), okurken güncel etiketle gösterilir. İlişkili alan ilişki sınırına sayılır (K-182).
- **Değerler:** sayı `100`, `0,5` ya da `0.5` (binlik ayıracı yazılmaz); metin çift tırnakta `"Geciken"` (içinde `""`); `boş` (değersiz).
- **İşlemler:** `+ − × ÷` (`- * /` de), parantez, tekli eksi. Karşılaştırma `= ≠ < > ≤ ≥` (`<> <= >=` de); `= boş` ve `≠ boş` boşluk sınar. Öncelik: karşılaştırma < toplama, çıkarma < çarpma, bölme < tekli eksi.
- **Fonksiyonlar** (ad büyük/küçük harf ve boşluk duyarsız, Türkçe harfsiz de yazılır; ayıraç `;`): `Eğer(koşul; doğruysa; yanlışsa)`, `En küçük(a; b; …)` ve `En büyük(a; b; …)` (boşları atlar), `Yuvarla(x; basamak)` (basamak 0–10 sabit sayı), `Tarih farkı(başlangıç; bitiş)` (gün: bitiş − başlangıç).
- **Tipler ve sonuç türü:** sayı işlemleri sayıda; tarih − tarih gün sayısıdır; karşılaştırmanın iki yanı aynı tipte; Eğer'in koşulu Evet/Hayır, dalları aynı tipte (biri `boş` olabilir). Sonuç türü formülden bulunur: Sayı · Tarih · Metin · Evet/Hayır (karşılaştırma tek başına Evet/Hayır). Boş değerle işlem boştur; bölende 0 ya da boş varsa sonuç boştur.
- **Döngü:** hesaplanan alan aynı tablonun ya da listenin başka bir hesaplanan alanını kullanabilir; döngü kaydedilmez (`formula_cycle`, ör. "Döngü: Oran → Zamanında % → Oran"). En çok 4000 karakter, iç içe en çok 20 düzey.
- **Hata metinleri** Türkçe ve konumludur (`position`, 1'den başlayan karakter sırası): "Bilinmeyen alan [X]", "Kapanmamış parantez", "Beklenmeyen ';'", "Eğer üç değer alır", "Sayı ile metin toplanamaz", "Bilinmeyen fonksiyon Topla".
- **Listede:** alan, listenin formüldeki bütün alanları taşıdığı her listede kolondur (`/columns`'ta `calculated: true`, `formula`, tipi sonuç türünden, `decimals` (verilmezse 2), `percent`, `aggregate` ve `aggregate_weight` ara toplam yönteminden, `note` açıklamadan). İstekte geçen hesaplanan alan liste kaynağına satır düzeyinde ifade olarak eklenir; filtre, sıralama, gruplama ve ara toplam, toplam satırı, pivot, grafik, Gantt, koşullu biçim ve Excel öteki kolonlar gibi çalışır.

## Sekme yönetimi (K-223, fonksiyon 104)

Ekran ve detay sekmeleri (docs/12 "Sekme yönetimi"). Ürün sekmeleri `app/shared/screen-tabs.json`'dadır (ekran no → `function`, `screen: [{key, label}]`, detay paneli olan ekranlarda `detail: [{key, label}]` ve yeni detay sekmesinin varsayılan üst kaydı `master: {table, list}`); System owner'ın değişiklikleri ve eklenen sekmeler `adm.ScreenTab`'ta. Ürün sekmesinin satırı yalnız o bölüm (Ekran ya da Detay) ürün hâlinden farklıyken vardır; bölüm ürün hâlinde gönderilince (`PUT`) ya da `reset` ile ürün satırları silinir, eklenen sekmelere dokunulmaz. Panel (8.4A demo düzeltmesi) değişiklikleri taslakta tutar ve Kaydet'te tek `PUT` gönderir; "Ürün varsayılanına dön" de taslağa uygulanır ve aynı `PUT`'la yazılır (bölümün ürün sekmeleri ürün sırasıyla, gizli ve kaldırılmış değil, adsız). Bilinmeyen ekran 404 `not_found`.

| Adres | Yetki | Ne |
|---|---|---|
| `GET /api/screens/{no}/tabs` | ekranın okuma fonksiyonu (03: 10, 29: 102, 05: 20, 10 · 15 · 33: 43, 30: 24, 31: 103, 32: 25) | `{"screen", "can_manage", "tabs": [sekme]}`; sekme: `{"id", "key", "area": "Ekran" \| "Detay", "origin": "Ürün" \| "Eklenen", "product_key", "product_name", "type": "Tablo" \| "Pano", "name", "list", "list_title", "table", "hidden", "removed", "roles": [rol], "fixed_filter": [[koşul]], "detail_path": {"from", "steps"} \| null}`; bölüm içinde sırayla. `key` ürün sekmesinde ürün kodu, eklenen sekmede `sekme-<id>`. System owner bütün sekmeleri (gizli ve kaldırılan işaretli) alır; öteki roller yalnız gizli ve kaldırılmamış, rolüne açık (`roles` boşsa herkes), tablosunu okuyabildiği ve (detay Tablo sekmesinde) yolu olan sekmeleri. Eski kayıtların değer eşlemesi (`match`) cevapta yoktur (A-52) |
| `PUT /api/screens/{no}/tabs` | 104 yazma | Bütün liste: `{"screen": [sekme girdisi], "detail": [sekme girdisi]}`; sıra listedeki sıradır. Girdi: ürün sekmesinde `{"key", "name"?, "hidden", "removed"}`; eklenen sekmede `{"id"? (yeni sekmede yok), "client_key"? , "type", "name", "list"? (Tablo'da zorunlu), "hidden", "roles", "fixed_filter", "detail_path"?}`. Listede olmayan eklenen sekme silinir (hazır görünümü `sekme-<id>` ve pano parçalarıyla). Ürün sekmelerinin hepsi her bölümde bir kez yer almalı. Cevap GET ile aynı; yeni sekmelerde `client_key` geri döner. İz "Sekmeler değiştirildi" (`ScreenTab`, ekran no; eklenen, silinen ve değişen sekmelerin adları) |
| `POST /api/screens/{no}/tabs/reset` | 104 yazma | Ekranın bütün ürün satırlarını (iki bölüm) hemen siler; cevap GET ile aynı. İz "Sekmeler ürün hâline döndü". Panel bunu kullanmaz (taslak `PUT`'la yazılır) |
| `GET /api/screen-tabs/tables` | 105 yazma (Sekme yönetimi'nde System owner, Pano düzenlemede Admin ve System owner) | Seçilebilir tablolar (S-10): `[{"group": "Ana veri" \| "İşlem verisi" \| "Parametre" \| "Plan" \| "Önbellek", "lists": [{"name", "title", "table", "gantt"}]}]`: tablosu veri sözlüğünde olan listeler (plan listesi Plan, önbellek tablosundan okuyan liste Önbellek, öteki tablonun sözlük sınıfı); `gantt`: liste Gantt'ın satır tablosu olabilir (pano Gantt parçası). Parametre tablolarının listelerinden yalnız Kapasite yönetimi'ninkiler (ekran 30'un okuma fonksiyonu 24) seçilir (8.4A demo düzeltmesi; sekme ve pano) |
| `GET /api/<liste>/paths?to=<liste>` | listenin okuma fonksiyonu | Detay sekmesinin aday yolları: `{"from", "from_title", "to", "paths": [{"steps": [{"column", "dir": "ref" \| "child", "to", "label"}], "label"}]}`; en çok 3 adım, kısa yol önce, en çok 50 yol. Boş `steps`: kaydın kendisi (iki liste aynı tablodaysa; `label` "Kaydın kendisi"). `ref`: satırın ilişki alanının hedefi; `child`: hedef tablonun ilişki alanı bu tabloyu gösterir (ters dizin). İlişkiler `relations.REFS` ve plan tablolarında `relations.PLAN_REFS` (plan tablolarının birbirine ve ana tablolara bağları). Ara adımlar `core` ve `planning` tablolarından (8.4A demo düzeltmesi); Lokasyon ilişkisi kullanılmaz; son adımın alanı hedef listenin kaynağında olmalı. `label` okunur cümle: tabloların adları " → " ile ("Malzeme → Ürün ağacı (Bileşen) → Tedarik planı"); adımın `label`'ı vardığı tablonun adı, aynı iki tabloyu birden çok alan bağlayabiliyorsa alanın etiketi (veri sözlüğünden) parantezde. `from_title` üst kaydın tablosunun adı (formdaki "Üst kayıt: …") |

- **Doğrulama:** Tablo sekmesinin `list`'i `LISTS`'te ve tablosu veri sözlüğünde olmalı (422 "Bu tablo sekmede kullanılamaz"); Pano'da `list` boş. Ad en çok 60 karakter. `roles` yalnız dört rol; System owner her zaman görür (saklanmaz). `fixed_filter` koşul grupları (her koşul `{"field", "operator", "value", "compare_field"}`; işlemler `=, ≠, >, <, ≥, ≤, İçerir, İle başlar, Listede, Boş, Boş değil`), alanlar listenin alanları; geçersiz koşul 422 (`details`: `fixed_filter.<grup>.<koşul>`). `detail_path` yalnız detay sekmesinde ve zorunlu: `{"from": "<şema.tablo>", "steps": [adım]}`; adımlar `paths` ucunun verdiği yollardan biri olmalı (yolsuz bağ 422 "Detay sekmesinin bağı seçilmeli"). Eski istemcilerin `match` alanı kabul edilir ama saklanmaz (değer eşlemesi kalktı, A-52).
- **Hazır görünüm:** eklenen Tablo sekmesinin görünümleri `?scope=sekme-<id>` kapsamındadır (yalnız sekmenin listesinde; başka listede 422). Kapsamın hazır görünümü `sekme-<id>` ("Standart"; ürün varsayılanı listenin ürün Standart'ı), `PUT …/views/presets/sekme-<id>?scope=sekme-<id>` ile System owner yazar (`adm.ViewPreset`, kapsam `<liste>#sekme-<id>`).

## Pano (K-224, fonksiyon 105)

Pano türündeki eklenen sekmenin parçaları ve ortak filtre alanları (docs/12 "Pano"). Parçalar `adm.DashboardPart`'ta (tür, liste, başlık, ızgaradaki yer, parçanın kendi görünüm içeriği; S-16 A), ortak filtre alanları `adm.DashboardFilter`'da. Parçanın pano bilgisi (`board`; demo düzeltmesi, şema değişmedi) görünüm içeriğiyle aynı JSON'da (`Definition`) "board" anahtarında saklanır: `{"key", "targets": [anahtar], "paths": {"<tablo>|<alan>": {"field", "path"?}}}`: `key` panoda tekil istemci anahtarı, `targets` seçimiyle filtrelediği parçaların anahtarları (çapraz süzme), `paths` ortak filtre alanının parçaya seçilen yolu. Görünüm doğrulaması ve açılıştaki uydurma bu anahtar ayrılarak yapılır; pano bilgisi olmayan eski parçada anahtar `p<id>`. Ortak filtrenin değerleri kullanıcının tarayıcısında saklanır (Ö-4); sunucuda yoktur. Sekme silinince (sekmeler `PUT`'unda listede olmayan eklenen sekme) parçaları ve filtre alanları da silinir (servis siler; fiziksel cascade yok).

| Adres | Yetki | Ne |
|---|---|---|
| `GET /api/dashboards/{tabId}` | 105 okuma; ayrıca ekranın okuma fonksiyonu (sekmelerdeki gibi) ve sekmenin gören rolleri | `{"tab": {"id", "name", "screen"}, "can_edit", "parts": [parça], "filters": [alan]}`. Parça: `{"id", "type": "Özet kartlar" \| "Tablo" \| "Pivot" \| "Gantt" \| "Grafik", "list", "list_title", "title", "x", "y", "w", "h", "readable", "definition", "warnings", "related_columns", "board"}`; içerik görünümler gibi açılışta bugünkü listeye uydurulur (`warnings`), `related_columns` içeriğin ilişkili alanlarının kolon bilgisi. Parçanın listesini okuma yetkisi olmayan kullanıcıda `readable: false`, içerik yok. Alan: `{"seq", "table", "field", "list", "label", "column"}`; `list` değerlerin okunduğu liste (tablonun kendi listesi önce, alanı taşıyan ilk liste), `label` veri sözlüğündeki etiket (K-218), `column` kolon bilgisi. Pano sekmesi değilse, gizliyse ya da kullanıcının rolüne kapalıysa 404; ekranı okuyamayan 403 |
| `PUT /api/dashboards/{tabId}` | 105 yazma | Bütün düzen: `{"parts": [{"type", "list", "title", "x", "y", "w", "h", "definition", "board"?}], "filters": [{"list"?, "table"?, "field"}]}`; cevap GET ile aynı. İz "Pano değiştirildi" (`Dashboard`, sekme adı; parçaların türü ve başlığı, filtre alanları) |
| `POST /api/dashboards/{tabId}/filter-map` | GET ile aynı | Düzenleme kipinde kaydedilmemiş düzen de sorulur: `{"parts": [{"key", "list"}], "filters": [{"table", "field"}], "selects"?: [{"list", "field"}]}` → `{"parts": [{"key", "filters": [eşleme]}], "selects": [{"list", "field", "parts": {anahtar: eşleme}}]}` (filtre sırasıyla). `selects` çapraz süzmenin seçim alanlarıdır: seçimin yapıldığı liste ve alan; `Id` satırın kendisi (tablo satırı, Gantt kutusu). Eşleme: `{"status": "doğrudan", "field", "text": "doğrudan"}` (alan parçanın listesinde; ilişkili alan seçildiyse vardığı tablo parçanın tablosuysa o tablonun alanı; listedeki ilişki kodu, ör. `CustomerCode`, ilişkinin tablosunun kodudur: core.Customer `Code`), `{"status": "ilişkili", "field", "path"?, "text", "choices": [{"field", "path"?, "text"}]}` (bütün yollar, en çok 20: önce parçanın ilişkili alan kataloğundan, en çok iki seviye, K-182; sonra sözlük ilişkileriyle en çok 3 adımlı yollar, `paths` ucunun kuralları, `field` yolun başındaki tablonun alanı; ilki varsayılan, kökteki alanlar ilkinin; `text` parçadan başlayan okunur yol: "Tedarik planı → Pegging → Müşteri", bir adım iki tablo arasında birden çok alanla kurulabiliyorsa alanı taşıyan tablonun yanında alan parantezde) ya da `{"status": "uygulanmaz", "reason"}` |
| `POST /api/dashboards/{tabId}/values` | GET ile aynı | Ortak filtre alanının değer listesi (demo düzeltmesi; listenin değer ucu yalnız liste filtreli alanda çalıştığı için metin alanında boş geliyordu): `{"search", "parts": [{"list", "field", "path"?, "filters"}]}`: alanı taşıyan parçalar (eşlemenin geçerli yolu ve parçanın kendi filtreleri) → `{"values": [{"value", "count"}], "reason"?}`. Değerler parçaların satırlarındaki değerlerin birleşimi (sayılar toplanır; yol eşlemesinde yolun başındaki tablonun alanı, parçanın satırlarına bağlı kayıtlarda); senaryo ve plan kullanıcının seçimi (plan listesinde senaryonun en son biten planı). Boş (U-13) başta, sonra Türkçe sırayla ilk 100 değer (+1: fazlası var). Liste boşsa `reason`: alan hiçbir parçaya uygulanmıyor, parçaları görme yetkisi yok, parçalarda satır yok ya da seçilen yoldan bağlı kayıt yok. Okunamayan parça atlanır |

- **Doğrulama:** en çok 24 parça ve 8 filtre alanı. `type` beş türden biri; `list` sekmede seçilebilen liste (422 "Bu tablo sekmede kullanılamaz"); Gantt yalnız Gantt'ın satır tablosu olabilen listede ("Bu tabloda Gantt yok"). Yer 12 kolonlu ızgarada: `0 ≤ x`, `x + w ≤ 12`, `w ≥ 2`, `2 ≤ h ≤ 40`, `0 ≤ y ≤ 500`; parçalar üst üste binemez ("Parçalar üst üste binemez"). `title` 1–100 karakter. `definition` görünüm içeriğidir ve görünümlerle aynı doğrulamadan geçer (`details`: `parts.<i>.definition.…`); saklanırken görünüm gibi yazılır. Filtre alanı: `list` verilirse tablosu listenin tablosudur; alan o tablonun seçilebilir listelerinden birinde (kendi kolonu, hesaplanan ya da ilişkili alan) olmalı; aynı alan iki kez seçilemez.
- **Doğrulama (pano bilgisi):** `board.key` panoda tekil; `targets` panodaki öteki parçaların anahtarları; `paths`'teki yol parçanın listesine geçerli olmalı (`paths` ucunun kuralları; `details`: `parts.<i>.board.…`).
- **Çapraz süzmenin isteğe çevrilmesi (ön yüz):** bir parçadaki seçim koşullara çevrilir: tablo satırı ve Gantt kutusu `{"list", "field": "Id", "values": [kimlik]}`, grafik çubuğu yatay eksenin (dönemsiz) ve kırılımın değerleri, pivot hücresi dönemsiz satır ve sütun alanlarının değerleri. Seçimin hedeflediği (`targets`) her parçanın isteklerine, koşulun seçim alanı eşlemesi uygulanıyorsa `{"field", "op": "via", "values", "empty"?, "path"?}` VE ile eklenir; uygulanmayan koşul eklenmez.
- **Ortak filtrenin isteğe çevrilmesi (ön yüz):** seçilen değerler parçanın her isteğine (sorgu, gruplama, toplam ve kart, pivot, grafik, Gantt) parçanın kendi filtrelerine VE ile eklenir; alanlar arası VE, alan içinde değerlerden biri (VEYA). Eşlemenin yolu parçada seçilen yol (`board.paths`; seçeneklerde yoksa ilk yol). Doğrudan ve katalog eşlemesinde `{"field", "op": "via", "values", "empty"?}`, yol eşlemesinde `{"field", "op": "via", "path", "values", "empty"?}` (aşağıda "Sorgu"). Uygulanmayan alan parçaya eklenmez.

## Liste sorgusu (K-87)

Bütün tablolar (ana veri, plan, rapor) aynı sözleşmeyle okunur. Filtre, sıralama ve parça parça yükleme sunucuda yapılır (U-21); ön yüzdeki ortak tablo bileşeni (docs/12) bu sözleşmeyi kullanır. Her liste sunucuda bir liste tanımıdır (`app/api/lists/`): tablo, alanlar ve sırası, varsayılan görünür alanlar, varsayılan sıralama.

**Sürümsüz ve hesaplı liste (2.3):** liste tanımı `versioned=False` ise sürüm koşulu ve veri versiyonu aranmaz (kullanıcı listesi temiz kurulumda da açılır); Excel dosya adında versiyon yoktur, Bilgi sayfasında Kaynak "Güncel kayıtlar" yazar. `source` tablo yerine alt sorgu verir, hesaplı alanlar sıralama, filtre, gruplama ve Excel'de kolon gibi çalışır.

### Kolonlar · `GET /api/<liste>/columns`

```json
{"chunk_size": 100,
 "columns": [{"field": "MaterialLevel", "label": "Malzeme seviyesi", "type": "text", "filter": "list",
              "values": ["Hammadde", "Yarı mamul", "Nihai ürün"], "values_from_server": false, "decimals": null,
              "default_visible": true}],
 "export": {"title": "Malzeme listesi", "file_slug": "malzeme", "sync_max_rows": 10000, "max_rows": 500000,
            "file_hours": 24}}
```

- **Dışa aktarım** (`export`, K-91): kapsam penceresi listenin adını, dosya adındaki kısa adı eşikleri (`ExportSyncMaxRows`, `ExportMaxRows`) ve arka plan dosyasının saklama süresini (`ExportFileHours`) buradan okur; anlık mı arka planda mı olacağını ve sınır aşımını önceden söyler.
- **Ağaç çiftleri** (`trees`, K-214): listede tanımlıysa ağaç kipinin seçenekleri: `[{"id": "ust-bag", "label": "Üst bağa göre", "key": "PeggingId", "parent": "ParentPeggingId"}]`. `key` ve `parent` listenin alanlarıdır (sorguda istenebilir, `key` liste filtresiyle `in` süzülebilir: ağaç kipi filtreye uymayan ataları bu yolla okur). Çifti olmayan listede alan yoktur.
- **Parça büyüklüğü** (`chunk_size`): SystemSetting `ListChunkSize` (varsayılan 100, en çok 500; docs/02). Tablo bir istekte hiçbir zaman bundan fazla satır istemez; sunucu da fazlasını reddeder.

- **Etiket:** docs/02 AÇIKLAMA'sından üretilir; FieldDefinition.Label varsa onu kullanır. Ek alan (K-59) yalnız Label'ı varsa listelenir (K-88).
- **Tip** (`type`) veritabanı tipinden gelir: `text`, `integer`, `number`, `bool`, `date`, `datetime`.
- **Ondalık** (`decimals`): gösterilecek ondalık sayısı liste tanımından gelir, veritabanı ölçeğinden değil (gün ve adet gibi tam sayı anlamındaki alanlar 0). `integer` için 0; sayı dışı alanlarda `null`.
- **Ondalık birimden** (`decimals_from_unit: true`, `decimals: null`): miktar kolonları; her satırda temel birimin ondalığı (UnitOfMeasure.Decimals, K-88) kullanılır. Sorgu cevabında her satır bunu `_unit_decimals` alanında taşır (birim bilinmiyorsa 2).
- **Yüzde gösterim** (`percent: true`): değer veride oran (0,05), `decimals` yüzde değerinin ondalığı; ekran ve Excel `%5,00` gösterir (K-113). Sorgu cevabı, filtre ve koşullu biçim oranla çalışır, Excel hücresinde de oran durur.
- Liste tanımında her `number` alanı ya sabit ondalıkla ya da "ondalık birimden" işaretlenir; ikisi birden ya da hiçbiri hatadır (testte).
- **Hesaplanan alan** (`calculated: true`, K-221): Admin ve System owner'ın tanımladığı alan; `formula` güncel etiketlerle. Cevaptaki `calc_target` (`{"table", "list"}`) bu listeden eklenen hesaplanan alanın yeridir: plan ve önbellek listesinde liste adı, öteki listede tablosu; hesaplanan alan alamayan listede yoktur. Bkz. "Hesaplanan alan".
- **Pivot** (`pivot`): alan pivot seçicilerinde sunulur mu (K-183). "Manuel değer" kolonunda ve çekirdek tabloların sistem alanlarında (kaynağı "Sistem": son değişiklik zamanı) `false`; ötekilerde `true`.
- **Filtre tipi** (`filter`) tipten gelir: metin → `text`; değer listeli metin (K-80) ve `bool` → `list` (değerler `values`'ta; bool için Evet / Hayır = `true` / `false`); liste tanımında işaretli kodlu alanlar → `list`, değerler `values` uç noktasından (`values_from_server: true`); sayı → `number`; tarih → `date`. Tam sayı kolonu liste tanımında işaretliyse (`server_values`; ör. `plan-pegging`'de `PeggingId`, K-214) liste filtresi tam sayı ya da sayı metni kabul eder, başka değer 422 ("Değerler tam sayı olmalı").

### Sorgu · `POST /api/<liste>/query`

```json
{"fields": ["Code", "Name", "MaterialLevel"],
 "sort": [{"field": "MaterialLevel", "dir": "asc"}, {"field": "Code", "dir": "desc"}],
 "filters": [{"field": "Name", "op": "contains", "value": "mil"},
             {"field": "MaterialLevel", "op": "in", "values": ["Hammadde"]},
             {"field": "SafetyStock", "op": "between", "min": 10, "max": 100},
             {"field": "UpdatedAt", "op": "relative", "value": "this_week"}],
 "offset": 0, "limit": 100}
```

Cevap: `{"rows": [{"Id": 7, "Code": "…", …, "_unit_decimals": 3}], "offset": 0, "filtered": 120, "total": 840}`. `Id` her satırda vardır; `_unit_decimals` listenin birim alanı varsa (malzemede `BaseUom`) bulunur. `filtered` filtreli sayı, `total` filtresiz sayıdır; arayüzdeki "120 / 840" sayacı bunlardır (U-12). Sayılar JSON sayısı, tarihler ISO döner (`2026-10-27`); zamanlı alanlar veritabanında UTC tutulur ve saat dilimiyle döner (`2026-10-27T09:20:00+00:00`), tarih filtresinin gün sınırı yerel gece yarısıdır.

| Filtre tipi | `op` | Alanlar |
|---|---|---|
| Metin | `contains`, `not_contains`, `equals`, `starts_with` | `value` |
| Liste | `in` | `values` (en az bir değer) |
| Sayı | `between` (`min`, `max`; biri boş olabilir), `eq`, `gt`, `lt` | `min`/`max` ya da `value` |
| Tarih | `between` (`from`, `to`; ISO tarih, biri boş olabilir), `relative` | `value`: `this_week` (bu hafta), `next_4_weeks` (bu haftanın başından dört hafta) |

- Birden fazla filtre birlikte (VE) uygulanır. `empty` (boş değer, U-13) 1.4'te eklenir.
- **Sabit filtre (`groups`, K-223):** `{"field": "*", "op": "groups", "groups": [[koşul, …], …]}`: koşul grupları, grup içi VE, gruplar arası VEYA (sekmenin sabit filtresi). Koşul koşul editörünün biçimindedir (`{"field", "operator", "value", "compare_field"}`; docs/08 "Sekme yönetimi"); metin karşılaştırması Türkçe ve harf duyarsız, `≠` boşu da kapsar, `Listede` virgülle ayrılmış değerler. Öteki filtrelere VE ile eklenir.
- **Bağ (`via`, K-223; detay sekmesi):** iki biçim. Yol biçimi `{"field": "Id", "op": "via", "path": {"from": "<şema.tablo>", "steps": [{"column", "dir", "to"}]}, "values": [üst kayıt kimlikleri]}`: satır, seçili üst kayıtlardan birine yolla bağlıysa tutar (adımlar iç içe `IN` alt sorgusu; ara tablolar listenin veri versiyonunda geçerli satırla; ara plan tablosu isteğin senaryosunun en son biten planının satırlarıyla, biten plan yoksa satır yok). Değer biçimi `{"field": "<alan>", "op": "via", "values": [...], "empty"?}`: alanın değeri değerlerden biriyse (tipten bağımsız "içinde"; üst kayıttan değer eşlemesi). Başlangıç alanlı yol biçimi (panonun ortak filtresi, K-224) `{"field": "<başlangıç tablosunun alanı>", "op": "via", "path": {...}, "values": [...], "empty"?}`: yolun başındaki tablonun o alanı değerlerden biri (ya da `empty` ise boş) olan geçerli satırları başlangıçtır, yol bu listenin satırlarına bağlar. En çok 500 değer (422).
- **Hafta:** ISO hafta, Pazartesi başlar; "bugün" API sunucusunun yerel tarihidir (kurulum müşterinin sunucusunda, yerel saat diliminde).
- **Türkçe:** metin karşılaştırma ve sıralama `Turkish_100_CI_AS` ile; büyük/küçük harf duyarsız, "İ/i" ve "I/ı" doğru.
- **Güvenlik:** alan ve operatör liste tanımındaki beyaz listeden; değerler parametreyle gider; `LIKE` içinde `%`, `_`, `[` düz karakterdir.
- **Kararlı parçalar:** sıralamanın sonuna her zaman `Id` eklenir; parçalar örtüşmez. Sıralama verilmezse liste tanımındaki varsayılan kullanılır.
- **Sınırlar:** `limit` varsayılan ve en çok `ListChunkSize` (kolonlar cevabındaki `chunk_size`); `offset` ≥ 0. Liste filtresinin değer sayısı sınırsızdır (çok değerde parametre yerine metin olarak gömülür; SQL Server'ın 2.100 parametre sınırı).

### Kimlikler · `POST /api/<liste>/ids` (K-171)

Çoklu seçimde Ctrl + A ve başlıktaki kutu: gövde `{"filters": [...]}` (sorgudaki gibi), cevap `{"ids": ["7", "9"], "truncated": false}`; sıra listenin varsayılan sıralaması, en çok 10.000 kimlik (`truncated`: fazlası var). Yetki listenin okuma yetkisi.
- **Hatalar:** bilinmeyen alan, operatör, eksik değer ya da sınır dışı `limit` → 422 `validation` (`details`: `field`, `problem`); veritabanı yoksa 503 `database_unavailable`; veri versiyonu yoksa 404 `no_data_version`.
- **Versiyon:** liste güncel veri versiyonunu okur (`VersionFrom ≤ v` ve `VersionTo` boş ya da `≥ v`; motorun okuduğu koşulla aynı).

### Boş değer (U-13)

- Her filtre tipinde `{"field": …, "op": "empty"}`: değeri boş olanlar. Metinde boş metin de boş sayılır.
- Liste filtresinde `{"op": "in", "values": [...], "empty": true}`: değerlerden biri ya da boş. Yalnız boş için `values` boş bırakılabilir.
- `values` cevabında boş satırlar varsa başta `{"value": null, "count": n}` döner.

### Gruplama · `POST /api/<liste>/groups` (K-90)

İstek: `{"group_by": ["MaterialLevel", "MaterialGroup"], "fields": ["SafetyStock", …], "aggregates": {"SafetyStock": {"fn": "sum"}, "StockCoverageDays": {"fn": "wavg", "weight": "SafetyStock"}}, "filters": [...], "sort": [...]}`. `aggregates` verilmezse görünen kolonlarda (`fields`) liste tanımının varsayılanı kullanılır. Cevap:

```json
{"groups": [{"key": ["Hammadde"], "count": 80, "aggregates": {"SafetyStock": 120.0}, "mixed_units": ["SafetyStock"],
             "children": [{"key": ["Hammadde", "Çubuk"], "count": 20, "aggregates": {"SafetyStock": null}, "mixed_units": []}]}],
 "aggregates": {"SafetyStock": 120.0}, "leaf_groups": 12, "filtered": 200, "total": 200}
```

- `key` kökten o gruba kadar değerlerdir; `null` boş gruptur ("(Boş)", sırada en sonda). Grup sırası: grup alanı sıralamadaysa onun yönü, değilse artan, Türkçe.
- **Ara toplam türleri** (`fn`, yalnız sayı alanları; K-90):

  | `fn` | Arayüzde | Hesap |
  |---|---|---|
  | `sum` | Toplam | dolu değerlerin toplamı |
  | `avg` | Ortalama (boşlar hariç) | toplam / dolu değer sayısı |
  | `avg_nonzero` | Ortalama (sıfırlar hariç) | toplam / sıfırdan farklı dolu değer sayısı |
  | `wavg` | Ağırlıklı ortalama | Σ(değer × ağırlık) / Σ ağırlık; değeri ya da ağırlığı (`weight`, bir sayı alanı) boş satır girmez; Σ ağırlık 0 ise `null` |
  | `min` / `max` | En düşük / En yüksek | dolu değerlerin en küçüğü / en büyüğü |
  | `count` | Sayı (dolu satır) | değeri dolu satır sayısı; birimden bağımsız |
  | `none` | Yok | hesaplanmaz |

  Üst gruplar alt gruplardan tam türetilir (ortalamalar ağırlıklı birleşir). En dıştaki `aggregates` bütün filtreli satırlarındır. Bilinmeyen alan, sayı olmayan alan, bilinmeyen tür ya da `wavg`'de eksik ve geçersiz ağırlık 422.
- `mixed_units`: birimden ondalıklı (miktar) kolonlarda (ya da ağırlık miktar alanıysa) katkı veren satırlarda birden çok birim varsa kolon burada listelenir ve değeri `null` döner; `count` bu kurala girmez (K-88, K-90). Tek birimliyse `unit_decimals` o birimin ondalığını verir (`{"SafetyStock": 0}`).
- `filtered` / `total`: "120 / 840" sayacı (U-12).
- Arayüzde ortalamalar kolonun ondalığından bir fazla ondalıkla, sayı ondalıksız yazılır.
- Yaprak grup sayısı `ListMaxGroups`'u (SystemSetting, 1.000) aşarsa 422 `too_many_groups`.
- **Performans:** gruplama sorgusu SQL Server'a paralel plan tercihini bildirir (`OPTION (USE HINT('ENABLE_PARALLEL_PLAN_PREFERENCE'))`); 50.000 satırda iki alanla gruplama ortanca ~110 ms (hedef 300 ms). Birim karışıklığı, birim gizli son grup düzeyi yapılarak bulunur; ara toplam yalnız görünen kolonlar (`fields`) için hesaplanır.
### Toplam satırı · `POST /api/<liste>/totals` (K-210)

İstek: `{"fields": [...], "aggregates": {...}, "filters": [...], "chart_selection": {...}}` (gruplamanın isteği, `group_by` ve `sort` olmadan). Cevap: `{"count": 1234, "aggregates": {"SafetyStock": 120.0}, "mixed_units": [], "unit_decimals": {"SafetyStock": 0}, "aggregate_specs": {...}}`.

- Filtreden geçen bütün satırların toplamı; türler, birim kuralı ve 422 kuralları gruplamayla aynıdır (`aggregates` verilmezse görünen kolonlarda liste tanımının varsayılanı; İlk · Son dönem değeri boş). Sorgu gruplamanın sorgusudur, gruplama alanı olmadan; birim karışıklığı birim gizli düzey yapılarak bulunur.
- Satır kapsamı, dönem tablosu senaryosu, plan listesi ve ilişkili alanlar `query` ile aynı; `scenario_id` dönem tablosunda.
- Gruplu görünümde istemci bu ucu çağırmaz: gruplama cevabının en dıştaki `aggregates`, `mixed_units` ve `unit_decimals` alanları aynı değerlerdir.
- **Özet kart değerleri (8.4A, K-222):** gövdede isteğe bağlı `"measures": [{"id": "c1", "field": "LateQty", "fn": "sum" | "avg" | "wavg" | "min" | "max" | "count", "weight": "DemandQty"?}]` (en çok 12: kart başına değer ve ikinci değer; kimlikler tekil, en çok 24 karakter; kartın ikinci değeri (alt bilgi) "<kartın kimliği>~2" kimliğiyle, demo düzeltmesi). Değerler toplamlarla aynı sorguda, filtreden geçen bütün satırlardan (grafik seçimi dahil) hesaplanır. Cevaba `"measures": {"c1": 12.0}`, `"measure_mixed": ["c1"]` (birimi karışık, değer `null`; istemci "—" ve ipucunda "Birimler farklı; toplam yok" yazar), `"measure_decimals": {"c1": 0}` (tek birimli miktarın ondalığı) ve `"measure_units": {"c1": "ADET"}` (tek birimli miktarın birimi; demo düzeltmesi) eklenir; `measures` verilmezse bu anahtarlar yoktur. Alan listenin herhangi bir kolonu olabilir (hesaplanan ve ilişkili alan dahil); `count` dolu satır sayısıdır ve her tipte alanda çalışır, öteki yöntemler yalnız sayı alanında. `wavg`'de `weight` verilmezse alanın tanımındaki ağırlık (liste tanımı ya da hesaplanan alan); ağırlık yoksa ya da alanın kendisiyse 422 (`measures.<sıra>.weight`). Birim kuralı toplam satırınınkiyle aynı. Yalnız kart istendiğinde istemci `fields: []`, `aggregates: {}` gönderir. Cevap biçimi kimlik → değer eşlemidir; karşılaştırma kipi (K-225) A ve B değerlerini bu eşlemin yanına ekler.

- **Grubun satırları:** `query` isteğine `"group_key": [{"field": "MaterialLevel", "value": "Hammadde"}, …]` eklenir (değer `null` ise boş); parça kuralı aynıdır (K-87).
- Kolonlar cevabında her kolon varsayılan türü taşır: `aggregate: "sum" | "avg" | … | null`.

### Grafik · `POST /api/<liste>/chart` (K-178)

Tablonun grafiği için toplama. Listeyi okuma yetkisiyle çalışır (`query` ile aynı); filtre, veri versiyonu ve satır kapsamı `query` ile birebir aynıdır (aynı filtreyle `rows` = `query`'nin `filtered` değeri).

```json
{"filters": [], "x": {"field": "RequestedDate", "bucket": "week"}, "split": "CustomerCode", "order": "value",
 "series": [{"id": "s1", "field": "OpenQuantity", "fn": "sum"}, {"id": "s2", "fn": "count"}],
 "limit": 30, "scenario_id": 1}
```

- `x.field`: tarih ya da tarih-saat alanı (`bucket` zorunlu: `day | week | month | quarter | year`) ya da metin, liste, Evet/Hayır, tam sayı alanı (kategori; `bucket` yok). Saat kırılımı yoktur. Tarih-saat alanı (UTC) API sunucusunun yerel gününe indirgenir: gün sınırı tarih filtresindekiyle aynıdır (bir günün çubuğu, o günün filtresindeki satırlardır); gece yarısına yakın kayıt, sunucuyla aynı saat dilimindeki arayüzde göründüğü güne düşer.
- `week`: hafta, senaryonun `WeekStart` parametresindeki günle başlar (`scenario_id` verilmezse kullanıcının seçili senaryosu, K-177). Cevapta `week_start`.
- `split`: isteğe bağlı kırılım alanı (kategori). `order`: kategori ekseninde `value` (ilk serinin değeri, azalan) ya da `name`; tarih ekseni her zaman eskiden yeniye.
- `series`: 1–8 seri; `fn`: `sum | avg | min | max` (sayısal `field` ister), `count` (satır sayısı; `field` yok; arayüzde "Say") ya da `distinct` ("Benzersiz say", K-179: `field`'daki farklı değer sayısı; listenin bütün alanları; boş değer sayılmaz; metinde Türkçe ve büyük/küçük harf duyarsız; en çok 3 seri). `distinct` ayrı sorguyla sayılır: "Diğer" kalan satırlardaki farklı değer sayısıdır; birim karışıklığı kuralına girmez.
- `facet` (isteğe bağlı, K-179 küçük çoğullar): kategori alanı (yatay eksen ve kırılımdan farklı). Cevapta `facets: {"field", "values", "other"}` (en büyük 12 değer + "Diğer", ilk serinin değerine göre) ve `series[].data` küçük grafik × kırılım × yatay eksen olur; `facet` yoksa `facets` `null`, `data` kırılım × yatay eksen kalır. Yatay eksen ve kırılım değerleri bütün küçük grafiklerde ortaktır.
- `within` (isteğe bağlı, K-179 iniş): `[{"bucket": "month", "keys": ["2026-11-01", "2027-01-01"]}]`; her adım bir düzey ve o düzeyde inilen dönem(ler)dir (en çok 200). Grafik yalnız bu dönemlerin (iç içe adımlarda hepsini sağlayan) satırlarını toplar; boşluk doldurma yalnız inilen dönemlerin içinde yapılır (bitişik olmayan dönemlerin arası çizilmez). Dönem, toplamadaki ifadeyle bulunur (hafta başlangıcı ve gün sınırı aynı).

```json
{"x": {"kind": "date", "bucket": "week", "values": [{"key": "2026-11-16", "label": null}], "other": false},
 "split": {"field": "CustomerCode", "values": [{"key": "MUS-004", "label": "MUS-004"}, {"key": null, "label": null}], "other": true},
 "series": [{"id": "s1", "data": [[1200.0, null], [300.0, 80.0]], "mixed_units": false}],
 "rows": 840, "week_start": "Pazartesi"}
```

- `series[].data`: kırılım × yatay eksen matrisi (kırılım yoksa tek satır). Tarih ekseninde `key` dönemin ilk günüdür ve aradaki boş dönemler de gelir (`sum` ve `count` 0, ötekiler `null`). Kategori `key`'i değerin kendisidir; `null` boş değerdir. Evet/Hayır alanında `label` "Evet" / "Hayır".
- **Sınırlar:** kategori ekseninde en büyük `limit` değer (1–30; verilmezse 30; panelde "Gösterilecek değer sayısı"), kırılımda en büyük 11; kalanı son sırada "Diğer" olur (`other: true`) ve kalan satırlardan yeniden hesaplanır. Büyüklük ilk serinin değerine göredir. Dönem sayısı 400'ü aşarsa 422 `too_many_periods`; seri × kırılım 24'ü aşarsa kırılım değerleri 24'e sığacak kadar kısaltılır.
- `mixed_units`: birimden ondalıklı alanda katkı veren satırlarda birden çok birim varsa seri `mixed_units: true` ve verisi `null` döner; `count` bu kurala girmez (gruplamayla aynı kural, K-88, K-90).
- Hatalar: alan yoksa ya da tipe uymuyorsa 422 `validation`; veri versiyonu yoksa 404 `no_data_version`.
- **Performans hedefi:** 50.000 satırda ortanca 300 ms altında (kategori + kırılım; haftalık dönem + iki seri; filtreli ve çok kategorili). Ölçümler `tests/test_lists_perf.py`'de; koşusu Aşama 7 sonundaki performans işinde.

### Dağılım noktaları · `POST /api/<liste>/chart/points` (K-179)

Dağılım grafiğinin noktaları: satır başına bir nokta. Yetki, filtre, veri versiyonu ve satır kapsamı `chart` ucuyla aynıdır.

```json
{"filters": [], "x": "OrderedQuantity", "y": "OpenQuantity", "color": "CustomerCode", "limit": 2000}
```

```json
{"points": [[120.0, 40.0, 0, "SO-1001"]], "colors": {"field": "CustomerCode", "values": [{"key": "MUS-A", "label": "MUS-A"}], "other": false},
 "rows": 8450, "shown": 2000, "mixed_units": {"x": false, "y": false}, "label_field": "OrderNo"}
```

- `x`, `y`: sayısal alanlar; ikisinden biri boş olan satır nokta olmaz. `color`: isteğe bağlı kategori alanı; en büyük 11 değer + "Diğer" (satır sayısına göre); noktanın üçüncü öğesi `colors.values` içindeki sırasıdır (renk yoksa 0). Dördüncü öğe kaydın adıdır (`label_field`: listenin varsayılan sırasındaki ilk metin alanı; yoksa görünür ilk metin alanı).
- `limit` (1–2.000; verilmezse 2.000): `rows` bunu aşarsa satırlar listenin varsayılan sırasıyla **eşit aralıkla** örneklenir (ilk N değil) ve tam `limit` nokta döner; `shown` gösterilen nokta sayısıdır.
- `mixed_units`: bir eksendeki alan birimden ondalıklıysa ve satırlarda birden çok birim varsa o eksen `true` olur ve nokta dönmez (`points` boş).
- Hatalar: alan yoksa ya da tipe uymuyorsa 422 `validation`.

### Grafiğin dışa aktarımı · `POST /api/<liste>/chart/export` ve `chart/export-log` (K-179)

Excel'e aktarma yetkisiyle (fonksiyon 86; End user dahil).

- `POST /api/<liste>/chart/export`: `{"kind": "xy" | "pie" | "donut" | "scatter", "chart": <chart isteği>, "points": <points isteği>, "image": "<PNG, base64>", "title": "…"}` (`scatter` için `points`, ötekiler için `chart` zorunlu). Cevap Excel dosyası (200; adı `Content-Disposition`'da: `smartchain_<liste>_grafik_veri-v35_<zaman>.xlsx`). Sayfalar: **Veri** (toplanmış veri: satırlar yatay eksen, kolonlar seriler ve parçalar; küçük grafik varsa başta onun kolonu; birimi karışık seri yazılmaz; dağılımda gösterilen noktalar: kayıt adı, iki değer, renk değeri), **Bilgi** (liste, kaynak, grafik türü, eksenler, seriler, filtreler, kim, ne zaman, sürüm) ve `image` verildiyse **Grafik** (görsel; düzenlenebilir Excel grafiği yok). Toplanmış veri küçüktür; her zaman anlık döner.
- `POST /api/<liste>/chart/export-log`: `{"kind": "xy"}` → `{"file_name": "smartchain_<liste>_grafik_veri-v35_<zaman>.png"}`. Görsel tarayıcıda üretilir; bu uç yalnız izi yazar ve dosya adını verir. Arayüz dosyayı ancak bu cevap gelince indirir (iz yazılamazsa dosya inmez).
- `image` ve tablonun dışa aktarımındaki `chart_image`: PNG, base64 (`data:` öneki olabilir), en çok 1,5 MB. PNG değilse ya da okunamıyorsa 422 `chart_image_invalid`; büyükse 422 `chart_image_too_large`.
- İz: ikisi de `adm.AuditLog`'a "Dışa aktarım" olarak yazılır (ObjectType liste adı, ObjectKey dosya adı, NewValue JSON: `chart` (türün adı: Çubuk ve çizgi, Pasta, Halka, Dağılım), `format` (`xlsx` | `png`), veri versiyonu; Excel'de ayrıca filtreler, satır sayısı, boyut, süre).

### Grafik seçimi · `chart_selection` (K-179)

Grafikte seçilen çubukların (ve inilen dönemin) kayıtları. `POST /api/<liste>/query`, `/groups`, `/ids` ve `/export` isteklerine isteğe bağlı eklenir; `/values`'a (filtre menüsünün değer listesi) eklenmez.

```json
{"chart_selection": {"x": {"field": "RequestedDate", "bucket": "week"}, "split": "CustomerCode",
                     "items": [{"x": "2026-11-16", "p": "MUS-A"}, {"x": null, "p": null}],
                     "within": [{"bucket": "month", "keys": ["2026-11-01"]}], "scenario_id": 1}}
```

- `facet` (isteğe bağlı): küçük grafiklere bölen alan; verilirse her öğe küçük grafiğin değerini de taşır (`f`; "Diğer" seçilemez).
- `x`, `split`: grafiğin yatay ekseni ve kırılımı (`chart` isteğindeki gibi). `items`: seçilen öğeler; `x` dönemin ilk günü ya da kategori değeri, `p` kırılım değeri (kırılım yoksa verilmez); `null` boş değerdir. Öğeler "ya da" ile birleşir; kırılımda her öğe dönem **ve** parçadır. En çok 200 öğe.
- `within`: inilen dönem(ler); `items` boşsa yalnız bu dönem süzülür. `items` ve `within` birlikte boş olamaz (422).
- Koşul, `chart` ucunun toplama sorgusuyla aynı ifadelerle kurulur (dönem hesabı, hafta başlangıcı, gün sınırı, boş değer): bir çubuğun değeri ile bu seçimle dönen satır sayısı birebir tutar. "Diğer" seçilemez (anahtarı kabul edilmez, 422).
- `query` ve `groups` cevabındaki `filtered` seçimi de sayar; `export`'ta yalnız "ekrandaki filtrelerle" kapsamında uygulanır ve Bilgi sayfasına "Grafik seçimi" satırı yazılır.

### İlişkili alanlar (K-182)

Uygulandı (7.6, K-182).

Satırın bağlı olduğu **tek** kaydın alanları listeye kolon olarak eklenebilir; veri kopyalanmaz, sorguda `LEFT JOIN` ile okunur. İlişkiler tek yerde tanımlıdır (`app/api/lists/relations.py`: ilişki alanı → hedef tablo); kod kolonları (`MaterialCode`, `ResourceGroupCode`…) da aynı tablodan üretilir. İlişkisi tanımlı listeler: Ana veri ve İşlem verisi listeleri (aşağıda).

- **Alan adı:** ilişki yolu + alan, `/` ile: `ResourceGroupId/IsCritical`; iki seviyede `WorkOrderId/MaterialId/Name`. Yol ilişki alanıyla yazılır (aynı tabloya iki ilişki olabilir: `MaterialId`, `ComponentMaterialId`). En çok iki seviye.
- **Katalog:** `GET /api/<liste>/columns` cevabında `relations`: `[{ path, label }]` (birinci seviye başlıklar; ilişkisi olmayan listede boş). `GET /api/<liste>/related?path=<yol>` → `{ path, label, fields: [kolon], relations: [{ path, label }] }`: ilişkinin alanları (kolon biçimi `columns` ile aynı; `field` tam alan adı, `label` "Kaynak grubu · Kritik" (tam yol), iki seviyede ayrıca `short_label` "Üretilen malzeme · Malzeme adı" (son ilişki ve alan; tablo başlığında kullanılır), `related: true`, `default_visible: false`) ve alt ilişkileri. Bilinmeyen yol 404 (`not_found`).
- **Alanlar:** hedef tablonun kendi listesindeki alanlar (etiket, tip, ondalık, yüzde, değer listesi oradan). Dışarıda: "Manuel değer" kolonu, sistem alanları (son değişiklik zamanı), hedefin ilişki kodları (ikinci seviyenin konusu), birinci seviyede hedefin tabloda zaten kolon olan kodu. İlişkinin adı ilişki alanının etiketidir (`FieldDefinition.Label`, yoksa standart etiket).
- **İstek:** ilişkili alan `fields`, `sort`, `filters`, `group_by`, `group_key`, `aggregates`, `rules`, grafik alanları ve `values` içinde tablonun kendi alanı gibi yazılır. Tanımsız yol ya da alan 422 "Bilinmeyen alan". Çok karşılıklı ilişki tanımlı olmadığı için yazılamaz.
- **Birleştirme:** yalnız istekte geçen ilişkiler birleştirilir; koşul `hedef.Id = satır.<ilişki alanı>` ve hedef satır listenin okuduğu veri versiyonunda geçerli (`VersionFrom ≤ v` ve `VersionTo` boş ya da `≥ v`; versiyonsuz hedefte yalnız Id). Karşılık yoksa alan boş gelir; satır sayısı değişmez (tekillik güncel satırda, K-63). Toplam satır sayısı birleştirmesiz sayılır.
- **Sınır:** bir istekte en çok 20 ilişkili alan ve 8 birleştirme; aşılırsa 422 ("En çok 20 ilişkili alan seçilebilir", "En çok 8 ilişki birleştirilebilir").
- **Ondalık:** hedef listede "ondalık birimden" olan alan ilişkili alanda da öyledir: satırda `_field_decimals: { "<alan>": n }` döner (hedef kaydın biriminin ondalığı; birim bilinmiyorsa 2). Tablo, alanın ondalığını önce buradan, yoksa `_unit_decimals`'tan okur. Ara toplamda (gruplama) alanın birimi grupta tek değilse alan `mixed_units`'e girer. Grafikte ilişkili miktar alanında birim karışıklığı denetlenmez.
- **Salt okunur:** ilişkili alan `manual` değildir; manuel değer uçları ilişkili alanı kabul etmez.
- **Görünüm:** ilişkili alan görünüm tanımında alan adıyla saklanır; şema sürümü `v: 1` kalır. `GET /views` cevabında `related_columns`: dönen görünümlerin ve Standart'ın kullandığı ilişkili alanların kolon bilgisi (tablo açılırken ek istek gerekmez). İlişki ya da alan kalkarsa görünümden atılır, `warnings`'te yazar.
- **Dışa aktarım:** "bütün alanlar" kapsamı tablonun kendi alanları ve istekte (`fields`) açık ilişkili alanlardır.
- **Performans hedefi:** 50.000 satırlık tabloda iki seviyeli ilişkili alan açıkken ilk parça, o alanda süzme ve o alanda sıralama ortanca 300 ms altında (`tests/test_lists_perf.py`; -m perf).

### Pivot (K-183)

Uygulandı (7.7a ve 7.7b, K-183).

`POST /api/<liste>/pivot` (listenin okuma yetkisi): tablonun satırlarından çapraz özet. Filtre, satır kapsamı, veri versiyonu ve ilişkili alan birleştirmeleri liste sorgusuyla aynıdır; `chart_selection` verilirse o da uygulanır.

- **İstek:** `{ filters, chart_selection?, rows: [{ field, bucket? }], columns: [{ field, bucket? }], values: [{ id, field?, fn, weight? }], totals: { rows, columns, subtotals }, sort: { by, dir }, scenario_id?, offset, limit }`.
  - `rows` 1–3, `columns` 0–3 alan; tarih alanında `bucket` zorunludur (`day · week · month · quarter · year`; hafta başlangıcı grafikteki gibi senaryodan), başka alanda verilmez. Aynı alan iki eksende birden olamaz; eksende kullanılan alan değer olarak da kullanılabilir.
  - `values_on` (isteğe bağlı, `rows`): değerler satırdaysa çizilen değer sütunu sınırı yalnız sütunları sayar (K-214).
  - `values` 1–40 (K-214; K-183'te 8); `fn`: `sum · avg · min · max · count · distinct · wavg`. `count` alansızdır; `distinct` her alanda (en çok 3); ötekiler sayı alanında; `wavg`'de `weight` başka bir sayı alanıdır. Tarih alanında yalnız `min` ve `max` (En erken · En geç), `count` ve `distinct`: sonuç tarihtir (hücre ISO metin; `values[].type` `date` ya da `datetime`). Metin alanında yalnız `count` ve `distinct`.
  - `totals.rows`: genel toplam satırı; `totals.columns`: "Toplam" sütun grubu; `totals.subtotals`: satır ve sütun ara toplamları.
  - `sort.by`: `"name"` ya da bir değerin `id`'si; `dir`: `asc · desc`.
  - `offset`, `limit`: görüntü satırlarının parçası (`limit` en çok `ListChunkSize`).
  - `header_rules?` (8.4A, K-220): satır başlığı kuralları `[{ id, enabled, on: "value" | "field", value?, field?, targets?, condition, format }]` (en çok 5; istemci yalnız etkinleri gönderir). `on: "value"`: `value` pivotun bir değerinin `id`'si; koşul satırın o değerinin toplam sütunundaki sonucuna bakar (yalnız sayı koşulları: `gt · lt · between · eq · empty · always`; toplam sütunu istenmese de hesaplanır) ve en içteki satır alanının hücresini boyar. `on: "field"`: `field` satır alanlarından biri; koşul satırın o alandaki anahtarına bakar (işlemler alanın tipine göre, tablodaki koşullu biçimdeki gibi; tarih alanında dönemin ilk günü) ve o alanın hücresini boyar. `targets?` (demo düzeltmesi): boyanacak satır alanları (satır alanlarının adları, tekil, en az bir; boş ya da yoksa varsayılan: değer kuralında en içteki satır alanı, satır alanı kuralında alanın kendisi; eski kayıtlar aynen çalışır); satır alanı olmayan ad 422 (`header_rules.<j>.targets`). Koşul satırda bir kez değerlendirilir, tutarsa seçilen her alanın hücresi boyanır (o alanda üstteki kural kazanır). `field_ref` yok. `format`'ta yalnız `fill`, `color`, `bold` kullanılır (öteki anahtarlar atılır). Toplam satırları değerlendirilmez.
- **Cevap:** `{ row_fields, column_fields, columns, values, rows, offset, row_count, week_start }`. `row_fields` ve `column_fields`: `{ field, type, bucket }` (anahtarların etiketi ekranda kurulur: dönem, Evet / Hayır, boşta "(Boş)").
  - `columns`: sütun başlıkları, soldan sağa: `{ key: [...], level, total, empty? }` (`empty`: verisiz dönem). `level`: anahtarın kaç sütun alanını taşıdığı (ara toplamda daha az; genel toplamda 0); `total`: toplam sütunu mu. Sütun alanı yoksa tek sütun.
  - `values`: `{ id, fn, field, weight, decimals, percent, from_unit, type }` (`type`: `number`; tarihte En erken · En geç için `date` / `datetime`).
  - `rows`: istenen parçanın görüntü satırları: `{ key: [...], level, total, cells, header? }` (`header`: satır başlığı kuralı tutan satırda, satır alanı sırasına göre o alanı boyayan ve tutan ilk kuralın `header_rules` içindeki sırası ya da `null`; K-220. Dış düzeyin birleşik hücresi grubundaki satırların en küçük sırasıyla boyanır: ekranda ve Excel'de). `cells[d][s]`: `d` değer sırası, `s` sütun sırası; hücre sayı, boş (`null`) ya da `{ mixed: true }`. Birimden ondalıklı değerde hücre `{ v, d }` (`d`: birimin ondalığı).
  - `row_count`: görüntü satırı sayısı (toplam satırları dahil).
- **Toplamlar kayıtlardan:** satır alanları `ROLLUP`, sütun alanları `GROUPING SETS` ile veritabanında toplanır; her ara toplam ve genel toplam, grubunun bütün kayıtlarından aynı hesaplamayla hesaplanır (ortalama pay ve paydadan; benzersiz say kayıtlardan). Sayfa yalnız hangi satırların döndüğünü belirler.
- **Sıra:** satırlar hiyerarşik: her düzey kendi içinde ada (Türkçe; boş sonda) ya da seçilen değerin satır toplamına göre; ara toplam grubunun sonunda, genel toplam en sonda. Sütunlar tarihte artan, metinde Türkçe; boş sonda. Dıştaki tarih sütununda veri aralığındaki verisiz dönemler de sütundur.
- **Birim:** listenin kendi miktar alanında (`decimals_from_unit`) hücreye katkı veren kayıtların birimi tek değilse hücre `{ mixed: true }`; `count` ve `distinct` etkilenmez. İlişkili miktar alanında denetlenmez.
- **Sınırlar:** yaprak sütun 200; çizilen değer sütunu (sütun × değer, toplam sütunları dahil; değerler satırdaysa sütun sayısı, K-214) 400; dönem 400. Aşılırsa 422 `pivot_too_large` (mesaj nedeni ve sayıyı söyler) ya da `too_many_periods`. Satır sayısına sınır yoktur.
- **Hatalar:** bilinmeyen alan, tipe uymayan hesaplama, eksik dönem tipi 422 `validation`.
- **Görünüm:** görünüm tanımında `pivot`: `{ v: 1, open, rows, columns, values, values_on: "columns" | "rows", totals, sort }` (değerlerde ayrıca `decimals?`, `name?`: kullanıcının verdiği ad, en çok 60 karakter; hesaplanan değerde `kind`, `a`, `op`, `b`, `percent`; kurallar `rules`, `rules_on_totals`). Kaydederken bu uçla aynı doğrulama (422). Açılırken artık olmayan alan pivot tanımından atılır (`warnings`); satır alanı ya da değer kalmazsa pivot kaldırılır. `related_columns` pivotun kullandığı ilişkili alanları da kapsar.
- **Başlıklar ve satır başlığı kuralları (8.4A, K-220):** görünümdeki `pivot` ayrıca `bold: { rows, columns, values }` (satır, sütun ve değer başlıkları kalın; varsayılan hepsi `false`, varsayılansa saklanmaz; yalnız gösterim, pivot isteğine gönderilmez) ve `header_rules` (yukarıdaki biçim; boşsa saklanmaz) taşır. Kaydederken `header_rules` pivot isteğiyle aynı denetimden geçer; açılırken değeri ya da satır alanı pivottan çıkmış kural atılır; `targets`'tan pivottan çıkan satır alanları düşer (hiçbiri kalmazsa anahtar saklanmaz, varsayılan geçerli). Excel isteği (`pivot/export`) `bold` ve `header_rules` taşır: satır başlıkları ve değer adları `bold`'a göre kalın, kuralı tutan satır başlığı hücreleri kuralın zemin, yazı rengi ve kalınıyla.
- **Gösterim ayarları (K-186):** görünümdeki `pivot` ayrıca `widths: { "<satır alanı>" | "__value": rem }` (satır başlığı kolonlarının genişliği; `__value` "Değer" kolonu; 4–60 rem, tablodaki kolon genişliği sınırları) ve değerlerde `format: { fill?, color?, bold? }` (değerin satır biçimi; renkler koşullu biçimdeki gibi `#rrggbb`) taşır. İkisi de yalnız gösterimdir: pivot isteğine (`/pivot`) gönderilmez, hesabı değiştirmez. Alanı kalkan kolonun genişliği görünüm okunurken atılır.
- **Performans hedefi:** 50.000 satırda iki satır alanı × aylık sütun × iki değer, toplamlar açık, ilk parça ortanca 500 ms altında (`tests/test_lists_perf.py`; 7.7b'de yazılır).
- **Hesaplanan değer (7.7b):** `values` içinde `{ id, kind: "calc", a, op, b, percent? }`: `a` ve `b` aynı isteğin alan değerlerinin `id`'leridir (hesaplanan ya da tarih sonuçlu değer olamaz); `op`: `div · mul · add · sub`. Sonuç her hücrede, ara toplamda ve genel toplamda o hücrenin `a` ve `b` sonuçlarından hesaplanır (toplamlardan; kayıtların oranlarının ortalaması değildir); bölen 0 ya da iki sonuçtan biri boşsa hücre boştur; iki sonuçtan biri karışık birimliyse hücre boştur. `percent: true` ise yüzde gösterilir. Hesaplanan değere göre sıralanabilir (`sort.by`). `values[].fn` cevapta `calc`.
- **Değerin kuralları (7.7b):** değerde `rules: [{ id, enabled, condition, format }]` (en çok 5; `condition.op`: `gt · lt · between · eq · empty · always`; yalnız sayı koşulları, başka alanla karşılaştırma yok; yüzde değerde eşik oran olarak yazılır) ve `rules_on_totals` (varsayılan `false`). Kurallar sunucuda hesaplanmış hücre değerinde değerlendirilir; ilk tutan (etkin) kural kazanır. Satırda `formats`: `{ "<değer sırası>": [sütun sırasına göre kuralın sırası ya da null] }` (yalnız kuralı tutan hücresi olan değerler). Toplam satırı ve toplam sütunu hücreleri yalnız `rules_on_totals` açıksa değerlendirilir. Tarih sonuçlu ve karışık birimli hücrelere kural uygulanmaz.
- **Excel (7.7b):** `POST /api/<liste>/pivot/export` (fonksiyon 86): gövde pivot isteği (parçasız) ve `values_on`, `names: { "<değer id>": "ad" }`, `title?`. Cevap dosya (`.xlsx`); her zaman anlıktır. Sayfalar: **Pivot** (katlı başlıklar birleştirilmiş hücrelerle; değer başlığı tek satır "Alan · Hesaplama" ya da özel ad; satır başlıkları ve başlık satırları dondurulmuş; toplam satır ve sütunları kalın; en dıştaki sütun gruplarının solunda dikey çizgi (ekrandaki gibi ikinci gruptan başlayarak; başlıkta da); değerler satırlardaysa değer adı "Değer" sütununda, dönemler yan yana; kural dolgusu ve yazı rengi; sayı, yüzde ve tarih biçimleri ekrandaki gibi; boş hücre boş, karışık birim "—") ve **Bilgi** (liste, veri versiyonu, filtreler, satır · sütun · değer tanımları, toplamlar, sıralama, dışa aktaran, zaman). Hücre sayısı (görüntü satırı × değer sütunu) 1.000.000'u aşarsa 422 `export_too_large`. Denetim izi grafik dışa aktarımı gibi (`pivot`, `format: xlsx`, satır, boyut, süre); iz yazılamazsa dosya verilmez. Görünümde saklanan hesaplanan değer `fn` taşımaz; kuralın biçiminde yalnız dolu özellikler saklanır.
  - K-186: istek ayrıca `widths` ve değerlerde `format` taşır. Satır alanı hücreleri (ve değerler satırlardayken en içteki alan) birleştirilir, üstte hizalıdır; üst ve alt başlığı aynı yazı olan sütun tek hücrede birleşir; değerin satır biçimi o değerin satırına ya da sütunlarına uygulanır (kural tutan hücrede kural kazanır); satır başlığı kolonları ekrandaki genişlikte.
- **Varsayılan hesaplama (7.7b):** liste tanımı alanın varsayılan hesaplamasını taşır (`ListDefinition.aggregates`; ağırlıklı ortalamada ağırlık alanı `aggregate_weights`); kolonlar cevabında `aggregate` ve `aggregate_weight`. Pivota eklenen değer bu hesaplamayla gelir; kullanıcı değiştirebilir. Tablodaki gruplamanın varsayılan ara toplamı da aynı tanımdan.

### Karşılaştırma kipi · `compare` (8.4A, K-225)

Plan ve önbellek listelerinde iki planın yan yana okunması (görünüş docs/12 "Karşılaştırma kipi ve görselleri"). A isteğin senaryosunun (`scenario_id`, yoksa kullanıcının seçili senaryosu) en son biten planıdır; B gövdedeki `compare`'den çözülür.

- **Gövde:** `query`, `ids`, `values`, `groups`, `totals`, `chart`, `chart/export`, `pivot`, `pivot/export` ve `export` isteğe bağlı `"compare": {"kind": "scenario" | "previous", "scenario_id": 3, "good": {"LateQuantity": "down"}}` alır. `scenario_id` yalnız `scenario`'da ve zorunlu; `good` (alan → `up` · `down`) yalnız gösterimdir, sunucu hesapta kullanmaz. `compare` yoksa ya da `null`'sa istek bugünkü gibi çalışır (ek iş yok). Dağılım noktaları (`chart/points`) ve Gantt karşılaştırmaz.
- **Hangi liste:** kolonlar cevabında `"compare": {"rows": true | false, "previous": true | false}` olan liste: bütün plan listeleri (`plan=True`) ve iş anahtarı tanımlı dönem tablosu. `rows`: satır düzeyinde eşleme (liste tanımında `compare_key` var); `previous`: "Önceki plan" kullanılabilir: yalnız plan listesi (`plan=True`), planın dönem listeleri dahil (Malzeme × dönem, Kaynak grubu × dönem (plan); kaynağı `SourceContext.plan_run` ile önceki koşunun önbelleğinden kurulur). Başka listede `compare` 422 (`compare`: "Bu liste karşılaştırılamaz"). Kapasite yönetiminin dönem tablosu (`period-resource-group`) plana bağlı değildir (iki koşuda aynı değer): orada `previous` 422 (`compare`: "Önceki plan yalnız plan listelerinde; bu liste plana bağlı değil"; `compare.PREVIOUS_PLAN_ONLY`).
- **B tarafı:** `scenario` → B senaryosu `scenario_id` (yoksa 404 `not_found`), plan hesabı o senaryonun en son biten planı (`app/planning/runs.py` `latest`). `previous` → A'nın senaryosu, plan hesabı en son biten plandan bir önceki biten koşu (`runs.previous`). Çözüm her istekte yeniden yapılır: "önceki plan" görünümde göreli durur, yeni koşu bitince kayar (9.8). B'nin biten planı yoksa B boştur.
- **Kaynak:** A ve B kaynakları aynı liste tanımından ayrı kurulur (`SourceContext` senaryo ve plan hesabıyla; `plan_run` verilince o koşu okunur). Önbellekli listede (malzeme × dönem) B koşusunun önbelleği ilk kullanımda kurulur. İki kaynak tek sorguda birleşir:
  - **Anahtarlı liste** (`compare_key`): anahtar alanlarında `FULL OUTER JOIN`. Anahtar alanları ve sayısal olmayan alanlar B'nin değeri, B'de yoksa A'nınki; `Id` B'nin Id'si, yalnız A'da olan satırda A'nın Id'sinin eksisi.
  - **Anahtarsız liste:** `UNION ALL`; her satır kendi tarafında, `CompareSide` kolonu "A" ya da "B" (etiket "Taraf"); `Id` A satırında eksi. Satır sayıları (`total`, `filtered`, grup `count`) iki tarafın satırlarıdır.
- **Anahtarlar (`ListDefinition.compare_key`):** `plan-resource-group-period`, `plan-overtime`, `period-resource-group`: kaynak grubu + dönem başı (`ResourceGroupId`, `PeriodStart`); `plan-resource-group-summary`: `ResourceGroupId`; `plan-material-period`: `MaterialId`, `PeriodStart`; `plan-material-summary` ve `plan-demand-material`: `MaterialId`; `plan-planned-demand`: talep anahtarı `DemandKey` (sipariş satırının ya da tahminin kaydı; ikisi de yoksa tür, sipariş no, satır, alt satır); `plan-demand-customer`: `CustomerId`; `plan-demand-project`: `ProjectId`. Anahtarsız plan listeleri: kapasite yükleri, plan uyarıları, malzeme hareketleri, tedarik planı, pegging, karşılama detayı (bir talebin bir dönemde birden çok karşılaması olabilir).
- **Sanal alanlar:** her karşılaştırma alanı `F` (listenin `number` alanları ve varsayılan hesaplaması olan `integer` alanları; anahtar alanları hariç) için `F__a` (A), `F__b` (B), `F__d` (Fark: B − A; boş taraf 0 sayılır, iki taraf da boşsa boş) ve `F__p` (Fark %: (B − A) ÷ A; veride oran, yüzde gösterilir, K-113; A boş ya da 0 ise boş). `F`'nin kendisi anahtarlı listede B'nin değeri (B'de yoksa A'nınki), anahtarsız listede satırın kendi değeri. Anahtarsız listede satırlar eşlenmez, her satır öteki tarafta karşılığı yokmuş gibidir: yalnız kendi tarafının alt alanı dolu, `F__d` A satırında −A, B satırında B; `F__p` A satırında −1 (−%100), B satırında boş. Böylece grup düzeyindeki Fark iki tarafta da aynı kuralla çıkar. **Hesaplanan alan (K-221):** sayı sonuçlu hesaplanan alan `C` de karşılaştırma alanıdır: `C__a` formülün A tarafında, formüldeki karşılaştırma alanlarının `F__a`'larıyla (öteki alanlar ve sayı olmayan hesaplanan alanlar birleşik değerle) hesaplanır; `C__b` B tarafında aynı kuralla; `C__d` ve `C__p` bu ikisinden. Kolon, toplam, kart, pivot, grafik ve Excel öteki karşılaştırma alanları gibi açılır. İçeride ayrıca `CompareRowA`, `CompareRowB` (tarafta satır varsa 1) ve `CompareRowD` (B − A) durur: "Say" her tarafın satır sayısını ve farkını bunlardan sayar; kolon listesinde yoktur.
- **Adlar (demo düzeltmesi, 04.12.2026):** kullanıcıya A / B yazılmaz; sanal alanın etiketi planın adıyla (`compare.part_label`; ön yüzde aynı kural `table/compareNames.ts`): senaryoda "Geciken (Baz)", "Geciken (Fazla mesaili)", önceki planla "Geciken (Güncel plan)", "Geciken (Önceki plan)"; Fark ve Fark % "Geciken · Fark", "Geciken · Fark %". Adlar istekteki `compare`'den çözülür (`services/lists.compare_names`; senaryo adları, aynı adda genel ad) ve birleşik liste tanımında `compare_names` olarak durur; satır, grup, pivot, grafik ve Excel istekleri bu etiketleri kullanır. Kolonlar cevabı `compare`'yi bilmez: orada genel adlar "Geciken (Kendi plan)", "Geciken (Karşılaştırılan)"; ön yüz kendi kipinin adlarıyla yeniden yazar.
- **Kolonlar · `GET /api/<liste>/columns?compare=1`:** sanal kolonlar eklenir: etiket veri sözlüğündeki etiketten, genel adlarla "Geciken (Kendi plan)", "Geciken (Karşılaştırılan)", "Geciken · Fark", "Geciken · Fark %" (K-218: aynı alan aynı etiket); tip, ondalık, birimden ondalık ve yüzde alanınki (Fark %: yüzde, 1 ondalık); varsayılan hesaplama alanınki (`F__d` yalnız toplamda; `F__p`'nin yok; ağırlık kendi tarafının ağırlığı); `default_visible: false`, `pivot: false`; `compare: {"field": "F", "part": "a" | "b" | "d" | "p"}`. Anahtarsız listede ayrıca `CompareSide` (`compare: {"part": "side"}`). Sanal alanlar filtre, sıralama, gruplama, koşullu biçim (koşul alanı dahil, K-219), hesaplanan alanın formülü (K-221) ve Excel'de öteki alanlar gibi çalışır; kip kapalıyken listede yoktur (formülü sanal alana bakan hesaplanan alan o zaman kullanılamaz).
- **Sorgu (`query`):** `fields`'taki her karşılaştırma alanı için satır dört sanal alanı da taşır; istemci yalnız ana alanı ister.
- **Grup düzeyi** (`groups`, `totals`, `measures`, `pivot`, `chart`): her taraf kendi değerleriyle toplanır (A için `F__a`, B için `F__b`; ağırlıklı ortalamada ağırlık da kendi tarafının); Fark ve Fark % toplamlardan hesaplanır (ortalamaların farkı, oranların oranı). Anahtarı olmayan listede de çalışır.
  - **`groups` · `totals`:** istenen her karşılaştırma alanı için `aggregates`'e `F__a`, `F__b`, `F__d`, `F__p` eklenir (`F` = `F__b`); `mixed_units` ve `unit_decimals` sanal anahtarları da taşır (Fark % birimsiz).
  - **`measures`:** `measures` kimlik → B değeri; ayrıca `"compare_measures": {"c1": {"a": 120.0, "b": 85.0, "d": -35.0, "p": -0.2917}}`. `measure_mixed`, `measure_decimals` ve `measure_units` B'ninkidir (birim yalnız A'da varsa A'nın); birimi karışık tarafın değeri ve farkı `null`.
  - **`pivot`:** her değer `v` dört değere açılır, sırası korunarak: `v__a` ve `v__b` (alan değeri; `count` tarafın satır sayısı), `v__d` (B − A) ve `v__p` (Fark ÷ A; yüzde). Hesaplanan değer (`kind: "calc"`) iki tarafta ayrı hesaplanır, Fark ve Fark % onlardan. Cevabın `values`'unda her birine `compare: {"value": "v", "part"}` eklenir. `sort.by` ve satır başlığı kuralının `value`'su `v`'yi gösteriyorsa `v__b`'ye bakar; değerin kuralları `v__b`'ye uygulanır. `distinct` açılmaz. Doğrulama açılmamış istekle yapılır.
  - **`chart`:** her seri `s` iki seriye açılır: `s__a`, `s__b` (`count` tarafın satır sayısı; `distinct` açılmaz); cevabın `series`'inde her birine `compare: {"series": "s", "part": "a" | "b"}`. Kategori sırası ve "en büyük N + Diğer" B serisine göredir. Fark çubuğu, şelale ve halter bu iki seriden ön yüzde çizilir.
- **Dışa aktarım (`export`):** `fields`'taki her karşılaştırma alanı dört kolona açılır (sanal alanlar); ara toplam ve toplam satırı sanal alanların varsayılan hesaplamasıyla; kolon başlıkları planın adıyla ("Geciken (Baz)" …); Bilgi sayfasına "Karşılaştırma" satırı ("Baz ↔ Fazla mesai +" ya da "Baz ↔ Önceki plan (01.12.2026 22:05)"). Pivot Excel'inde değer adı "Ekrandaki ad (Baz)" · "… · Fark"; grafik Excel'inde seri kolonu "Alan · Yöntem (Baz)".
- **Plan koşuları · `GET /api/plan-runs?scenario_id=`** (fonksiyon 43 okuma; End user dahil, docs/06 istisnası): senaryonun biten koşuları, yeniden eskiye, en çok 20: `{"runs": [{"id", "started_at", "ended_at", "data_version_id"}]}`. Karşılaştır penceresi karşılaştırılan senaryonun planını ("Plan: …") ve önceki planı bundan gösterir. Senaryo yoksa 404.
- **Performans:** kip kapalıyken hiçbir ek iş yoktur (gövdede `compare` yoksa kaynak ve sorgu değişmez). Kipte iki kaynak okunur; hedef tek tarafın iki katını aşmamak (önbellekli listede ilk kullanımda B'nin önbelleği de kurulur).

### Dönem tablosu (K-184)

Dönem tablosu bir listedir (`/api/<liste>/…` uçlarının tamamı); kaynağı her istekte senaryoya göre kurulur.

- **Senaryo:** `scenario_id?` bütün liste isteklerinde vardır (`query`, `groups`, `ids`, `values`, `chart`, `chart/points`, `pivot`, `pivot/export`, `export`; arka plan dışa aktarımının yükünde de). Verilmezse kullanıcının seçili senaryosu, o da yoksa Baz. Dönem tablosu olmayan listelerde yalnız haftalık dönemin hafta başlangıcı için kullanılır (bugünkü gibi).
- **Kolonlar cevabı:** `period_table: true`; `scenario_list: true` (kaynağı senaryoya göre kurulan her listede, K-185: arayüz isteklere seçili senaryoyu ekler); kolonda `order_by` (sıralamanın yapıldığı alan; dönem alanlarında `PeriodStart`); `standard_pivot` (ürünün Standart görünümündeki pivot tanımı; görünüm içeriğindeki `pivot` biçiminde); `calculated_values: [{ name, a: { field, fn }, op, b: { field, fn }, percent, decimals }]` (hazır hesaplanan değerler). `chart_value` (K-186; her listede olabilir): grafik ilk açıldığında serinin alanı (yoksa görünür ilk sayı alanı).
- **Alanlar:** ana kaydın kimliği ve gösterilen alanları; `PeriodType`, `Period`, `PeriodStart`, `PeriodEnd`, `Week`, `Month`, `Quarter`, `Year`, `PeriodDays`; değerler. `Id` = ana kayıt kimliği × 1000 + dönem sırası (istek içinde tekil). Verisi olmayan dönem de satırdır.
- **Sıralama (`order_by`):** listenin tanımında alan → sıra alanı. Uygulandığı yerler: `sort`, grupların sırası, `values` cevabının sırası, pivot satır ve sütun başlıkları ("ada göre" sıra), grafiğin kategori ekseni (kategori sırası değere göre değil sıra alanına göre; sınır aşılırsa sıradaki ilk değerler kalır, gerisi "Diğer"). `sort`'ta iki alan aynı sıra alanına bağlıysa (Ay ve Dönem) ilki geçerlidir. Genel kancadır; dönem tablosu dışındaki liste de kullanabilir. Dönem etiketleri sunucuda tek işlevden üretilir (`app/periods/periods.py`); pivotun Excel'indeki dönem etiketleri de aynı işlevi kullanır.
- **İlk · Son dönem değeri:** pivot değerinde `fn: "first" | "last"`; yalnız `period_table` listede (başka listede 422). Hücrenin kayıtlarında her ana kayıt için Dönem başı en küçük (ya da en büyük) dönemin değeri alınır, ana kayıtlar arasında toplanır; ara toplam ve genel toplam kendi kayıtlarından aynı kuralla. Liste tanımında varsayılan hesaplama olabilir (`aggregate: "first" | "last"`); gruplama (`groups`) bu varsayılanı atlar.
- **İlişkili alanlar:** satırdaki ana kayıt kimliği üzerinden (ör. `ResourceGroupId/CapacityUnit`); sınırlar aynı.
- **Excel:** tablo ve pivot dışa aktarımında Bilgi sayfasına "Senaryo" satırı eklenir (dosyanın hangi senaryonun dönemleriyle hazırlandığı).
- **Önbellek:** günlük ara sonuç `cache` şemasındaki tabloda durur (docs/02 "Önbellek"); istek önbellekten okur.
  - İstekten önce durum denetlenir (`cache.PeriodCacheState`): satır yoksa, hesap kodunun sürümü ya da veri versiyonu farklıysa senaryonun önbelleği kurulur (ilk kullanımda bir kez); ufuk ilerlediyse geçmiş günler silinir ve yalnız eksik günler hesaplanır. Aynı anda gelen istekler aynı önbelleği bir kez kurar (uygulama kilidi).
  - Yenileme: `app/periods/cache.py` `invalidate(session, ad, senaryo, ana kayıtlar | hepsi, gün aralığı | hepsi)`: yalnız o ana kayıt ve günler silinip girişlerden yeniden hesaplanır; Baz'da çağrılırsa Baz'ı izleyen senaryolarda da aynı ana kayıt ve günler yenilenir. Giriş tablolarını kaydeden kod bunu çağırır (kapasitenin tetikleyicileri: "Kapasite yönetimi" bölümü).
  - Baz'ı izleyen senaryo yalnız sonucu Baz'ınkinden farklı çıkan ana kayıt ve günleri tutar (kendi girişi yoksa hiç satır tutmaz); okuma, senaryonun satırı varsa onu, yoksa Baz'ın satırını alır. Baz baştan kurulursa izleyen senaryo da baştan kurulur.
  - Senaryo silinince ya da pasif yapılınca önbelleği düşer.
  - Yönetim komutu: `python -m app.periods status` (önbellek, senaryo, gün aralığı, satır sayısı), `python -m app.periods rebuild [--scenario <id>]` (düşürüp yeniden kurar), `python -m app.periods drop` (boşaltır; ilk kullanımda yeniden kurulur).
- **Gruplama:** `groups` isteğinde ağırlıklı ortalama ağırlıksız gelirse (`{ fn: "wavg" }`) liste tanımının ağırlık alanı kullanılır (`aggregate_weights`); tanımda da yoksa 422. Arayüz, varsayılanı ağırlıklı ortalama olan alanı ağırlık alanıyla birlikte gönderir.
- **Hata nedeni ekranda:** sunucu bir liste isteğini reddettiğinde (422) tablo "Liste okunamadı" başlığının altında sunucunun nedenini yazar (`details[].problem`; yoksa `message`). Bütün listelerde geçerlidir.
- **Tek hesap:** hesap işlevi kendi modülündedir (kapasite: `app/capacity/compute.py`) ve `app/periods`'a kaydolur; önbellek onunla kurulur, motor aynı işlevi doğrudan çağırır (`app.periods.values(...)`, docs/09).
- **Performans hedefi:** 2.000 kaynak × 400 gün × 10 senaryoda: önbellekten okuma pivotun ilk parçasında ortanca 500 ms, tablonun ilk parçasında 300 ms, tek gruba süzülmüş istekte 150 ms; tek kaynağın yenilenmesi 100 ms; ilk kurulum ve tablo boyutu ölçülür (hedefsiz). Ölçüm `tests/test_capacity_perf.py` (-m perf).

### Gantt (K-208)

Gantt'ın sunucu tarafı satır ve kutu uçları, pegging bağları, PNG izi ve hazır ayar uçlarıdır; yetki, satır kapsamı ve filtre liste sorgusuyla aynıdır. Kutu kaynakları otomatiktir (`app/api/lists/gantt.py`, `links`): satır tablosuna doğrudan bağı (hedefi satır tablosu olan ilişki alanı) ve en az bir tarih alanı olan her liste; elle kayıtlı çiftler (`SPECIAL_LINKS`) yalnız doğrudan bağı olmayan özel ilişkiler için. Satır listeleri `ROW_LISTS`.

| Adres | Ne |
|---|---|
| `GET /api/<satır listesi>/gantt` | `{"sources": [{"list", "title", "link", "dates": [{"field", "label"}], "focus": {seçenek: alan}, "pegging", "pegging_label", "fixed"}], "standard": <ayar> \| null, "preset": {"name", "title", "config", "edited", "updated_by_name", "updated_at", "warnings"} \| null, "can_edit_preset"}`: satıra bağlanabilen kutu kaynakları, Standart'ın hazır ayarı (geçerli hâli: System owner'ın düzenlediği ya da ürün varsayılanı; Kaynak grubu satırında ısı haritası) ve düzenleme hakkı (yalnız System owner). Hazır ayarlar (`PRESETS`) 8.2'de Kaynak doluluk sekmelerinin içeriğidir |
| `POST /api/<satır listesi>/gantt/rows` | `{"scenario_id", "fields", "sort", "filters"}` → `{"rows": [{"Id", …}], "truncated"}`: Gantt'ın satırları, tablonun filtresi ve sıralamasıyla, tek istekte (en çok 5.000) |
| `POST /api/<kutu kaynağı>/gantt` | `{"scenario_id", "row_list", "start_field", "end_field", "fields", "rows", "filters"}` → `{"boxes": [{"id", "row", "period", "end", "dates": {"start", "end"}, "values"}], "periods", "today", "outside", "truncated", "no_plan", "related_columns"}` (istenen ilişkili alanların kolon bilgisi) |
| `POST /api/<satır listesi>/gantt/related` | `{"scenario_id", "source", "id"}` → `{"related": [{"source", "id", "direction": "up" \| "down"}]}`: seçilen kaydın pegging ile doğrudan bağlı olduğu kayıtlar (Pegging tablosu, en son biten plan): `up` ihtiyacın sahibi, `down` ihtiyacı karşılayan. Yalnız pegging bağı kurulabilen kaynaklarda (`PEGGING_KEYS`; bugün Kapasite yükleri), başkasında boş |
| `POST /api/<satır listesi>/gantt/export-log` | `{"partial": bool}` → PNG indirmesinin izi ve dosya adı (Excel'e aktarma yetkisi, fonksiyon 86); görsel tarayıcıda çizilir; iz yazılamazsa 503, dosya inmez. `partial`: görsel sınırına sığmayıp kısmi indi (K-213); dosya adında `_kismi`, izde `partial: true` |

- **Kutu ucu:** `row_list` satır listesidir; bağ alanını sunucu bilir (kaynak değilse 422). `start_field` (zorunlu) ve `end_field` (isteğe bağlı) kaynağın tarih alanlarıdır (tarih ya da tarih-saat; ilişkili alan olabilir). `fields` kutu bilgisi, ipucu, renk ve ikon alanlarıdır (ilişkili alanlar dahil, en çok 40). `rows` verilirse yalnız o satırların kutuları döner (satır tablosu süzülmüşse; en çok 5.000).
- **Dönem ataması sunucudadır:** kutu Başlangıç'ın dönemi (`period`) ile Bitiş'in dönemi (`end`) arasında uzanır (dönem başları); Bitiş boşsa ya da Başlangıç'ın döneminde bitiyorsa `end` = `period`. Plan başlangıcından önceki tarih ilk döneme oturur, ufuktan sonra başlayan kutu dönmez (`outside` sayısı), ufkun dışına taşan kutunun `end`'i son dönem; `dates` gerçek tarihlerdir. `periods` senaryonun plan dönemleridir (`no`, `type`, `label`, `start`, `end`, `month`, `days`); `today` sunucunun günü.
- **Sınır:** eksen başına 20.000 kutu (`truncated`).
- **Plan listeleri (`plan-resource-group-period`, `plan-capacity-load`):** seçili senaryonun en son biten plan hesabından okunur (`app/planning/runs.py`; K-177 b); ilişkili alanlar o plan hesabının veri versiyonuyla çözülür (K-202). Biten plan yoksa liste boştur (`no_plan`). Liste tanımında `plan=True`. `plan-capacity-load`'da yalnız süzmede kullanılan alanlar: `ResourceGroupId` (eşittir) ve `PeriodKey` (Dönem anahtarı: dönem başının ISO tarihi, liste filtresi `in`; Kaynak doluluk detayında birden çok dönem tek filtrede, K-213 madde 12).
- **Ayarın biçimi (`view.gantt`, görünümle saklanır; hazır ayar aynı biçimde):** `{"v": 1, "open", "row": {"columns": [{"field", "sub", "width"}]} (1–4 sütun; genişlik rem), "panes": "stacked" | "side", "focus": ["material" | "pegging" | "customer" | "order" | "allocation"], "axes": [{"source", "start", "end", "look": "box" | "fill", "fill": {"field", "direction": "horizontal" | "vertical"} | null, "height" (12–80), "stack": "below" | "beside", "info": [], "weights": {alan: "bold" | "light"}, "separator": "dot" | "slash" (kutu bilgisi ayracı · ya da /; varsayılan dot; K-216), "empty": "show" | "hide" (hide: kutu bilgisi alanlarının hepsi boş ya da 0 olan kutu çizilmez; varsayılan show), "tip": [], "color", "icons": [{"icon", "field", "condition", "color"}], "drag", "pane" (1–4), "width" (1–6)}] (1–4 eksen), "period": {"from", "to"} | null}`. `color`: `{"type": "single", "color"}` · `{"type": "field", "field", "map": {değer: renk}}` · `{"type": "rules", "color", "rules": [{"field", "condition", "color"}]}`. `condition` koşullu biçim kuralının koşuludur (`op`, `value`…). `open`: Gantt kipi açık mı. Eski biçim okunur ve çevrilir: `row: {"title", "sub"}` → tek sütun; `date` → `start`; eksen düzeyindeki `weight` → kutu bilgisinin alanlarına. `period`: dönem filtresi, plan dönemlerinin sıra numaraları (1 = ilk dönem; ufuk bugünle kaydığı için tarih değil). Alan filtresi (huni) tablonun `filters`'ıdır.
- **Doğrulama ve temizlik:** kaydederken satır alanları satır listesinde, eksenin kaynağı kayıtlı çiftlerde, eksenin alanları ve koşulları kaynakta (ilişkili alanlar dahil) aranır; tarih alanı tarih, dolgu alanı sayı olmalı; `period.from` ≤ `period.to`. Hatalar `definition.gantt.…` yoluyla 422. Açılışta kalkmış alanlar temizlenir: kutu bilgisi ve ipucundan, kural ve ikondan atılır; dolgu alanı giderse düz kutu, renk alanı giderse tek renk; kaynağı ya da tarihi kalkan eksen düşer; satır başlığı ya da bütün eksenler giderse `gantt` atılır; `warnings`'te yazar.

### Görünümler (K-89)

Kullanıcı oturumdan gelir (K-97).

| Adres | Ne |
|---|---|
| `GET /api/<liste>/views` | `{"views": [...], "default_view_id": 4 \| null}`; kendi görünümleri ve başkalarının paylaşılanları. Her görünüm: `id`, `name`, `owner_user_id`, `owner_name`, `is_shared`, `is_owner`, `updated_at`, `definition`, `warnings` |
| `POST /api/<liste>/views` | Yeni görünüm: `{"name", "is_shared", "definition"}` → 201 ve görünüm |
| `PUT /api/<liste>/views/{id}` | Ad, paylaşım ya da içerik değişir; yalnız sahibi |
| `DELETE /api/<liste>/views/{id}` | Siler (varsayılan yapılmışsa o seçimler de kalkar); yalnız sahibi |
| `PUT /api/<liste>/views/default` | `{"view_id": 4}` ya da `{"view_id": null}` (Standart) |
| `PUT /api/<liste>/views/standard` | Şirket Standart'ı: `{"definition"}`; yalnız System owner ve Admin, öteki rollere 403 `view_standard_forbidden`. İz "Standart görünüm değiştirildi" (K-162) |
| `DELETE /api/<liste>/views/standard` | Ürün Standart'ına döndür: şirket Standart'ı silinir; yalnız System owner ve Admin. İz "Standart görünüm ürün hâline döndü" |

**Kapsam (K-208):** bütün görünüm uçları `?scope=gantt` alır (yalnız Gantt'ı olan listede; başka listede ya da bilinmeyen kapsamda 422): görünümler, varsayılan seçimi ve şirket Standart'ı `<liste>#gantt` anahtarında saklanır, tablonun kendi ekranındakilerden ayrıdır. Kapsamsız istek kapsamlı görünümü bulmaz (404).

**Sekme kapsamı (K-223):** eklenen Tablo sekmesinin görünümleri `?scope=sekme-<id>` ile (sekme `adm.ScreenTab`'ta olmalı ve listesi bu liste; değilse 422). Kapsamın tek hazır görünümü `sekme-<id>` (docs/08 "Sekme yönetimi").

`GET /api/<liste>/views` cevabında `standard`: şirket Standart'ı (`definition`, `updated_at`, `updated_by_name`, `warnings`) ya da `null`; `can_edit_standard`. Kaydedildikten sonra listeye eklenen alan ürünün varsayılanına göre eklenir (`KnownFields`).

**İçerik** (`definition`, sürüm 1):

```json
{"v": 1, "columns": [{"field": "Code", "width": 7.5}, {"field": "Name", "width": null}], "pinned": 1,
 "sort": [{"field": "Code", "dir": "asc"}], "filters": [{"field": "UpdatedAt", "op": "relative", "value": "this_week"}],
 "group_by": ["MaterialLevel"], "aggregates": {"StockCoverageDays": {"fn": "wavg", "weight": "SafetyStock"}}}
```

- `columns` görünen alanlar, görünen sırada; `width` rem (boşsa tipin varsayılanı). `pinned` soldan sabit kolon sayısı. `aggregates` kullanıcının varsayılandan farklı seçtiği ara toplam türleri (K-90).
- `totals` (isteğe bağlı, K-210): `true` ise toplam satırı açık; kapalıyken anahtar yazılmaz.
- `cards` (isteğe bağlı, 8.4A, K-222 ve demo düzeltmesi): özet kartları, en çok 6, sırayla: `[{"id", "title", "field", "fn", "weight"?, "target"?, "good"?: "up" | "down", "fill"?, "text"?, "footer"?: {"kind": "none" | "target" | "second" | "text", "field"?, "fn"?, "weight"?, "text"?}, "rules": [{"op": "gt" | "ge" | "lt" | "le" | "eq" | "ne", "against": "value" | "target", "value"?, "fill"?, "text"?}]}]`. `title` en çok 40 karakter (boşsa alanın etiketi gösterilir); `fn` ve `weight` `totals`'taki `measures` ile aynı kurallarla doğrulanır (422); `good` hedef yön (Üstü iyi · Altı iyi; boşsa Üstü iyi); `fill` ve `text` koşulsuz zemin ve yazı rengi (`#rrggbb`, küçük harfe çevrilir). `footer`: alt bilgi; `second`'da `field` ve `fn` zorunlu, değerle aynı kurallarla doğrulanır (422 `definition.cards.<sıra>.footer.field` · `.fn` · `.weight`); `text`'te `text` en çok 60 karakter; öteki türlerde ilgisiz anahtarlar atılır. Kart başına en çok 5 kural; `against: "value"` kuralında `value` zorunlu; kuralın `fill` ve `text`'i isteğe bağlı. Eski biçimdeki kural rengi `"color": "red" | "orange" | "green"` okunur ve saklanır (istemci durum renkleriyle gösterir); `fill` ya da `text` verilince `color` atılır. Yüzde alanda `target` ve kural değeri oran olarak saklanır. Kartsız görünümde anahtar yazılmaz. Açılırken alanı, ağırlığı ya da ikinci değerin alanı listeden kalkan kart atılır (`warnings`).
- `compare` (isteğe bağlı, 8.4A, K-225): karşılaştırma kipi, `{"kind": "scenario" | "previous", "scenario_id"?, "good": {"<alan>": "up" | "down"}}` (bkz. "Karşılaştırma kipi"). Kapalıyken anahtar yazılmaz; "önceki plan" göreli saklanır. Kaydederken senaryo ve kip listeye göre doğrulanır (karşılaştırılamayan listede 422); açılırken `good`'da artık olmayan alan atılır. Grafikte `chart.good` (`up` · `down` · yok) ve `chart.kind`'a kipte `compare_card` · `diff` · `waterfall` · `dumbbell` (karşılaştırmalı kart, fark çubuğu, şelale, halter) eklenir; kip kapalı açılan görünümde bu türler çubuk ve çizgi çizilir.
- **Kartlar yalnız şirket görünümünde değişir (S-8 A):** Standart (Admin, System owner) ve hazır görünüm (System owner) kartları içerikleriyle kaydedilir. Kayıtlı görünümde kartları yalnız fonksiyon 107 yazma yetkisi olan sahip, görünüm paylaşılanken değiştirir; öteki durumda (kişisel görünüm ya da 107 yazma yetkisi yok) `PUT …/views/{id}` gövdedeki `cards`'ı yok sayar, saklı kartlar kalır. Yeni görünümde (`POST …/views`) kişisel görünüm (`is_shared: false`; Admin ve System owner dahil, demo düzeltmesi) ve 107 yazma yetkisi olmayan kullanıcı yalnız görebildiği bir görünümün (Standart, hazır, kendi ya da paylaşılan görünümler; açılıştaki temizlenmiş hâliyle) kartlarını aynen taşıyabilir (kopya; canlı bağ yok); başka kartlar 403 `view_cards_forbidden` ("Özet kartlarını yalnız Admin ve System owner şirket görünümlerinde değiştirebilir."). Paylaşılan yeni görünümde 107 yazma yetkisi kartları tanımlamaya yeter. Kartı olmayan görünüm her zaman kaydedilir.

**Hazır görünüm (K-213):** ürünle gelen, adı olan görünüm; ürün varsayılanı kodda (`app/api/lists/presets.py`: ad, başlık, liste, kapsam, kurucu), System owner'ın düzenlediği hâli `adm.ViewPreset`'te (bütün görünüm içeriği). Ürün varsayılanı istek anında kurulur ve kullanıcının seçili senaryosunun parametrelerini okuyabilir (ör. Isı haritasının renk eşikleri).
- Görünüm listesi (`GET …/views?scope=`) hazır görünümü olan kapsamda ayrıca `"presets": [{"name", "title", "definition", "edited", "updated_by_name", "updated_at", "warnings"}]` ve `"can_edit_presets"` (System owner) döner. Hazır görünümler sırayla gelir; kullanıcının varsayılanı yoksa istemci ilkini açar. Düzenlenmiş hâl bugünkü listeye uydurulur (kalkan alan atılır, uyarı).
- `PUT /api/<liste>/views/presets/{ad}?scope=` `{"definition": <görünüm içeriği>}` → hazır görünüm: yalnız System owner, öteki rollere 403 `view_preset_forbidden` (yetkisiz istek izi); ad o kapsamın hazır görünümü değilse 404. İçerik görünüm gibi doğrulanır. İz "Hazır görünüm değiştirildi".
- `DELETE /api/<liste>/views/presets/{ad}?scope=` → ürün varsayılanına dön (düzenlenmiş hâl silinir; yalnız System owner); iz "Hazır görünüm ürün hâline döndü"; dönüş ürün varsayılanı.
- 8.1'in `…/gantt/presets/{ad}` uçları kalktı. Gantt bilgisi (`GET /api/<satır listesi>/gantt`) `standard` (Planlama › Gantt'ın Standart'ındaki Gantt, "Isı haritası" hazır görünümünden) döner; `preset` ve `can_edit_preset` alanları kalktı.
- **Kapsamlar:** `gantt` (Gantt'ı olan satır listeleri; Planlama › Gantt ekranı K-213 ile kalktı, kapsam eski görünümler ve Standart'ın Gantt'ı için kalır), `kaynak-doluluk` (Kaynak doluluk › Isı haritası; `master-resource-group`), `kapasite-doluluk` (Kapasite doluluk; `plan-resource-group-period`; hazır görünümler Standart · Detaylı · Darboğazlar), `doluluk-ozet` (Özet; `plan-resource-group-summary`; hazır görünüm yok), `doluluk-grafik` ve `doluluk-donem` (detayın Grafik ve Dönem özeti; `plan-resource-group-period`; hazır görünümler Saat ve Dönem özeti). Malzeme planı (K-214): `stok-haritasi` (`plan-material-summary`; hazır görünüm Stok), `malzeme-durumu` (`plan-material-period`; Standart · Detaylı · Eksikler), `malzeme-ozet` (`plan-material-summary`), `malzeme-grafik` ve `malzeme-donem` (detayın Grafik ve Dönem özeti; `plan-material-period`; Stok ve Dönem özeti), `malzeme-pegging` (detayın Pegging'i; `plan-pegging`; Tek seviye · Ağaç).
- **Malzeme planı listeleri (K-214):** `plan-material-period` (malzeme × dönem; önbellek `cache.MaterialPeriod`, plan hesabı başına; `app/planning/material_periods.py`): dönem alanları, `ScenarioName`, `PlanVersion`, `LocationCode`, `MaterialCode`, `MaterialName`, `Uom` ve `cache.MaterialPeriod`'un değer alanları (ad ve sıra docs/02), ayrıca okurken hesaplanan `LeadTimeDays` (Temin süresi, gün) ve `WithinLeadTime` (Temin süresi içinde: dönem başı ≤ bugün + temin süresi). Varsayılan hesaplamalar: `OpeningStock`, `Stock`, `QualityStock` ilk dönem değeri; `ClosingStock`, `SafetyStock`, `SafetyStockShortfall`, `CumulativeLateDemand` son dönem değeri; `LeadTimeDays` en yüksek; ötekiler toplam. Yalnız süzmede: `MaterialId`. `plan-material-summary` (malzeme başına satır; `Id` = `MaterialId`; Gantt'ın satır tablosu olabilir, kutu kaynakları `plan-material-period`, `plan-material-transaction`, `plan-planned-supply`): `MaterialCode`, `MaterialName`, `MaterialLevel`, `Uom`, `SafetyStock`, `OnHandStock`, `MinClosingStock`, `FirstShortagePeriod`, `FirstShortagePeriodStart`, `ShortagePeriods`, `HasShortage`, `TotalSupply`, `TotalRequirement`, `RemainingRequirement`, `LateDemand`, `PlannedSupplyCount`, `LeadTimeDays`, `ShortageWithinLeadTime`. `plan-material-transaction` (malzeme hareketleri; yalnız süzmede `MaterialId`, `PeriodKey`), `plan-planned-supply` (tedarik planı; yalnız süzmede `MaterialId`, `PeriodKey`), `plan-pegging` (pegging; iki tarafın alanları satırda; ağaç çiftleri Üst bağa göre (`PeggingId` · `ParentPeggingId`) ve Kök talebe göre (`PeggingId` · `RootPeggingId`); yalnız süzmede `MaterialId`, `ConsumingMaterialId` ve `SideKeys`: `|<malzeme kimliği>@<dönem anahtarı>|` biçiminde iki parça (tedarik tarafı: malzeme + tedarik dönemi; ihtiyaç tarafı: kullanan malzeme + ihtiyaç dönemi), metin filtresi `contains` ve `values` ile herhangi biri (K-187): malzemenin bütün satırları `|12@`, seçilen dönemler `|12@2026-11-30|`; ayrıca `PlannedDemandId`: kök talep, K-216).
- **Talep karşılama listeleri (K-216; ekran 33):** seçili senaryonun en son biten planından. `plan-material-period`'a üç değer: `OnTimeFulfilled` (Zamanında karşılanan), `LateFulfilled` (Geciken karşılanan), `DueDemand` (Vadesi gelen talep); varsayılan hesaplama toplam. `plan-demand-material` (talep özeti, malzeme başına; `Id` = `MaterialId`; yalnız plana dahil talepler; Gantt'ın satır tablosu, kutu kaynakları `plan-material-period` ve `plan-demand-fulfillment`): `LocationCode`, `MaterialCode`, `MaterialName`, `Uom`, `DemandQuantity`, `FulfilledQuantity`, `OnTimeQuantity`, `LateQuantity`, `UnmetQuantity`, `OnTimePct`, `FulfillmentPct` (oran; yüzde gösterilir), `DemandCount`, `LateCount`, `UnmetCount`, `FirstDueDate`, `LastFulfillmentPeriod` (dönem başı). `plan-planned-demand` (Talep karşılama satırları; plana dahil olmayanlar dahil): sipariş, müşteri, proje, malzeme alanları, `DemandType`, `DemandQuantity`, `DueDate`, `DuePeriod`, `PriorityGroup`, `IsIncluded`, özet alanları, `OnTimePct`, `DelayPeriods` (vade dönemi ile son karşılama dönemi arasındaki plan dönemi sayısı), `Status` (Plana dahil değil · Karşılanmayan · Kısmen karşılanmayan · Geciken · Zamanında); yalnız süzmede `MaterialId`, `CustomerId`, `ProjectId`. `plan-demand-customer` · `plan-demand-project` (müşteri · proje başına toplam; yalnız plana dahil ve müşterisi · projesi olan talepler; `Id` = müşteri · proje kimliği): kod, ad, `Uom` (talepler tek birimdeyse), `OrderQuantity`, `ForecastQuantity`, `DemandQuantity`, özet toplamları, oranlar ve sayılar. `plan-demand-fulfillment` (`DemandFulfillment` satırları, talebin alanlarıyla): `Period` (karşılama dönemi, dönem başı), `DuePeriod`, `DueDate`, `Quantity`, `Status` (Zamanında · Geciken), `DelayPeriods`; yalnız süzmede `MaterialId`, `PlannedDemandId`, `PeriodKey`.
- **Kaynak doluluk listeleri (K-213):** `plan-resource-group-period`'a Kapasite yönetiminin dönem alanları (`ResourceCount`, `WorkingDays`, `Downtime`, `WorkableDays`, `AvgDailyCapacity`, `TotalDailyCapacity`, `Efficiency`, `TotalCapacity`, `RemainingOvertimeMonth`, `RemainingOvertimeYear`; varsayılan hesaplamalar Kapasite yönetimindekiyle aynı), `CapacityWithOvertime` (Kapasite + ek mesai), `UtilizationThreshold` (Doluluk eşiği) ve `IsBottleneck` (Darboğaz: Doluluk ≥ Doluluk eşiği ya da Ek mesai > 0) eklendi. Yeni `plan-resource-group-summary`: kaynak grubu başına bir satır (planın bütün dönemleri): `Capacity`, `Overtime`, `Load`, `Utilization`, `UtilizationWithOvertime` (toplamlardan), `FreeCapacity`, `Overload` (dönemlerin toplamı), `PeakPeriod`, `PeakUtilization`, `OverPeriods` (doluluğu %100'ü aşan dönem sayısı), `BottleneckPeriods`.
- Göreli tarih filtresi göreli saklanır; görünüm açıldığı günün haftasına göre çalışır.
- `chart` (isteğe bağlı, K-178): tablonun grafiği. Anahtar yoksa grafik kapalıdır (eski görünümler değişmeden çalışır; geçiş yok).
  `{"v": 1, "open": true, "kind": "xy" | "pie" | "donut" | "scatter", "layout": "split" | "full", "height": 0.45, "x": {"field", "bucket"}, "split": null, "order": "value" | "name",
  "limit": 30, "series": [{"id", "field", "fn", "type": "bar" | "line" | "smooth" | "step" | "area", "line": "solid" | "dashed", "axis": "primary" | "secondary",
  "color": "#4F5BD5" | null, "labels": {"show", "decimals", "zero"}, "threshold": {"value", "color", "line"} | null}],
  "bars": {"mode": "group" | "stack" | "percent", "horizontal", "totals", "width": "thin" | "medium" | "thick"},
  "axes": {"x": {"title", "zoom"}, "primary": {"title", "min", "max", "unit", "grid"}, "secondary": {…}},
  "ref_lines": [{"id", "kind": "value" | "avg" | "min" | "max", "value", "series", "name", "color", "show_name", "show_value"}],
  "legend": {"show", "position": "top" | "bottom" | "right"}, "title", "title_align": "left" | "center" | "right",
  "title_size": "small" | "medium" | "large"}`. Varsayılanlar: `labels.zero` Hayır (0 değerinin etiketi çıkmaz), `threshold.line` Hayır (eşik çizgisi
  çizilmez), `bars.totals` Hayır, `bars.width` medium (çubuk genişliği: İnce · Orta · Kalın; bütün çubuk serileri için ortak), `show_name` ve `show_value` Evet, `title_align` left, `title_size` medium, `limit` 30. Ayar panelinin açık ya da
  kapalı olması saklanmaz. K-179: `series[].fn` `distinct` olabilir; `series[].line` (varsayılan solid) ve `axes.x.zoom` (yakınlaştırma kaydırıcısı; varsayılan Hayır)
  eklendi. Grafik seçimi, iniş ve kaydırıcının konumu saklanmaz.
  Kaydederken alanlar, toplama ve tip adları, renk kodları (`#RRGGBB`) ve sınırlar doğrulanır (422). Açılırken artık olmayan alana bağlı seri atılır
  (`warnings`); yatay eksenin alanı ya da bütün seriler gitmişse grafik atılır.
- `rules`: koşullu biçim kuralları, sıralı (aşağıda "Koşullu biçim kuralları"). Açılırken artık olmayan alana ya da karşılaştırılan alana bakan kural atılır, `warnings`'te yazar.
- Kaydederken alanlar ve filtreler liste tanımına göre doğrulanır (422). Açılırken artık olmayan alanlar atılır, `warnings`'te yazar.
- Hatalar: sahibi değilse 403 `view_not_owner`; aynı adda görünüm varsa 409 `view_name_taken`; görünüm yoksa 404 `view_not_found`; kullanıcı yoksa 404 `user_not_found`.
- "Standart" görünüm veritabanında değildir: liste tanımındaki varsayılan alanlar ve sıralamadır, silinemez.

### Koşullu biçim kuralları (U-24, K-95, K-96)

Kural görünüm içeriğindedir (`definition.rules`, en çok 20; alan yoksa boş liste):

```json
{"id": "k1", "field": "SafetyStock", "enabled": true,
 "condition": {"op": "gt", "value": 100},
 "format": {"fill": "#f4cfc4", "color": "#7a2a14", "bold": true, "icon": "arrow_up", "icon_color": "#4f5bd5"}}
```

| Kolon tipi | Koşul operatörleri |
|---|---|
| Sayı (tam sayı dahil) | `gt`, `lt`, `between` (`min`, `max`), `eq`, `empty`, `always` |
| Tarih, tarih-zaman | `gt`, `lt`, `between` (`from`, `to`), `eq`, `relative` (`this_week`, `next_4_weeks`), `empty`, `always` |
| Metin (liste filtreli metin alanları dahil) | `equals`, `contains`, `starts_with`, `in` (`values`), `empty`, `always` |
| Evet/hayır | `in` (`values`: `true`, `false`), `empty`, `always` |

`always` ("Her zaman"): koşulsuz kolon biçimi; değer almaz, kolonun bütün hücrelerinde (boşlar dahil) tutar.

- Sayı ve tarihte `gt`, `lt`, `eq` için sabit değer (`value`) yerine aynı tipte başka bir alan verilebilir: `{"op": "lt", "field_ref": "SafetyStock"}`. Tarih ve tarih-zaman gün olarak karşılaştırılır. Boş değer: sayıda `empty_as_zero` (varsayılan `true`, "Boşları 0 say") kolon ya da karşılaştırılan alan boşsa 0 sayar; `false`'ta ve tarihte boşsa kural tutmaz. `empty_as_zero` yalnız sayı alanı karşılaştırmasında verilir.
- `format`: `fill`, `color` ve `icon_color` `#rrggbb`; `bold`; `icon` şunlardan biri: `arrow_up`, `arrow_down`, `dot`, `warning`, `check`, `cross`, `flag`, `star`; `paint: "badge"` (K-211: rozet, yalnız `fill` doluyken; boşsa hücre). En az biri (`icon_color` ve `paint` hariç) dolu olmalı. Excel'de rozet hücre olarak boyanır, Bilgi sayfasında kuralın özetine "rozet → hücre" eklenir. `color` yoksa okunur yazı rengi zemine göre hesaplanır (K-96); `icon_color` yoksa ikonun varsayılan rengi; Excel'de ikon hücrenin yazı rengiyle yazılır.
- Metin karşılaştırması filtredeki gibi büyük/küçük harf duyarsız (Türkçe); metinde boş metin boş sayılır.
- **Koşul alanı (8.4A, K-219):** `condition_field?`: koşul bu alanda değerlendirilir (listenin alanı ya da ilişkili alan, K-182; ilişkili alan istekte geçtiği için sorgu o ilişkiyle birleştirilir). Boşsa koşul `field`'ın kendisinde (eski kurallar). İşlemler ve değer tipi koşul alanının tipine göredir; `field_ref` koşul alanıyla karşılaştırılır (kendisi olamaz). `field` boyanan kolondur ve listede olmalıdır. Sorgu kuralında (`query`, `groups` satırları, `export`) da aynı anahtar.
- **Boyanan (8.4A, K-219):** görünümdeki ve Excel'e giden kuralda `target: "cell" | "row"` (varsayılan `cell`, saklanmaz). `row`: kural satırın görünen bütün hücrelerini boyar; `format`'ta yalnız `fill`, `color`, `bold` (`icon` verilirse 422; `paint` yok sayılır). Öncelik hücrede: önce o kolonun tutan hücre kuralları, sonra tutan satır kuralları; her özellikte ilk dolu olan kazanır. Sorgu cevabı değişmez (`_rules` tutan bütün kuralların sırası); boyamayı istemci ve Excel yazıcısı yapar.
- **Sorguda:** `POST /query` gövdesine `"rules": [{"field": "SafetyStock", "condition": {...}}]` (istemci yalnız aktif ve görünen kolonların kurallarını gönderir); her satır `"_rules": [0, 2]` taşır: tutan kuralların bu listedeki sırası. Gruplu okuma (`group_key`) için de aynı.
- **Excel'e aktarım:** `POST /export` gövdesine `rules` (biçimleriyle, sıralı; pasifler ve gizli kolonlarınkiler gönderilmez). Hücreye zemin, yazı rengi, kalın ve ikon (biçim kodu öneki) yazılır; aynı özellikte üstteki kural kazanır. Bilgi sayfasında "Koşullu biçim" satırı.
- **Hatalar (422 `validation`):** bilinmeyen alan; tipe uymayan operatör ya da değer; geçersiz renk ya da ikon; biçimsiz kural; `field_ref` bilinmiyor, tipi uymuyor, kendisi ya da `value` ile birlikte verilmiş; 20'den fazla kural.

### Değerler · `POST /api/<liste>/values`

Liste filtresinin seçenekleri: `{"field": "MaterialGroup", "search": "döv", "filters": [...]}` → `[{"value": "Dövme", "count": 12}, …]`. Diğer filtreler uygulanmış hâldeki ilk 100 farklı değer, değere göre sıralı; `search` içerir araması yapar. Yalnız `filter: "list"` alanlarda çalışır.

## Dışa aktarım (K-91, fonksiyon 86)

`POST /api/<liste>/export` (kullanıcı oturumdan). İstek, ekrandaki görünüm durumu ve kapsam:

```json
{"fields": ["Code", "Name", "SafetyStock"], "widths": {"Code": 7.5}, "sort": [{"field": "Code", "dir": "asc"}],
 "filters": [...], "group_by": ["MaterialLevel"], "aggregates": {"SafetyStock": {"fn": "sum"}},
 "scope": {"rows": "filtered", "columns": "visible"}}
```

- `chart_image` (isteğe bağlı, K-179 "Grafiği ekle"): grafiğin görseli (PNG, base64; en çok 1,5 MB); dosyaya "Grafik" sayfası eklenir. Arka planda hazırlanan dosyada görsel işin içinde taşınır. İzde `chart_image: true`.
- `scope.rows`: `filtered` (ekrandaki filtrelerle) ya da `all` (filtresiz); `scope.columns`: `visible` (`fields`, ekrandaki sırayla) ya da `all` (listenin bütün alanları: önce görünenler, sonra diğerleri). Gruplama ve ara toplamlar istekteki gibi (ekrandaki gibi) her zaman yazılır; Bilgi sayfası her dosyada vardır (K-91). `totals: true` (K-210): son veri satırından sonra kalın "Toplam" satırı (ara toplam türleri ekrandaki gibi, satır sayısı ilk kolonda); Bilgi sayfasında "Toplam satırı: Evet".
- `cards` (isteğe bağlı, 8.4A, K-222): ekrandaki özet kartları (görünümdeki biçimde). Değerleri dosyanın satırlarıyla aynı filtreden hesaplanır; Bilgi sayfasında her kart bir satır: "Özet kartı · <başlık>" — "<yöntem> · <değer>" (hedef varsa "· Hedef <hedef>").
- Satır sayısı `ExportSyncMaxRows` (10.000) ve altıysa **200**: dosya gövdede (`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`), adı `Content-Disposition`'da.
- Üstüyse **202** `{"job_id": 81, "file_name": "…", "rows": 142000}`: iş "Excel" kanalında (K-93, K-129). İlerleme ve bitiş WebSocket iş mesajlarıyla gelir; iş sonucu `{"file_name", "size", "rows"}`.
- `ExportMaxRows`'u (500.000) aşarsa 422 `export_too_large` ("filtreyi daraltın").
- İz: her aktarım `adm.AuditLog`'a yazılır (Action "Dışa aktarım", ObjectType liste adı, ObjectKey dosya adı, NewValue JSON: kapsam, filtreler, kolonlar, satır sayısı, boyut, süre, veri versiyonu); arka planda iz, dosya hazır olunca iş bitişiyle aynı işlemde yazılır. İz yazılamazsa dosya verilmez (anlıkta 503, arka planda iş Hata).

`GET /api/exports/{job_id}/file`: arka planda hazırlanan dosya. Yalnız işi başlatan indirir (başkası 403 `export_not_owner`); iş bitmediyse 409 `export_not_ready`; süresi (`ExportFileHours`, 24 saat) geçtiyse ya da dosya silindiyse 410 `export_expired`.

Dosya: veri sayfası (başlık dondurulur, otomatik filtre; kolon genişlikleri ekrandan; başlık ve grup satırları ekrandaki tonlarla; grup başlığında ad, satır sayısı ve ara toplamlar değer olarak) ve Bilgi sayfası. Sayılar sayı, tarihler tarih, Türkçe biçim (K-92).

## Testler

- **Sıra (commit zinciri):** `npm run build` → `SMARTCHAIN_SKIP_WEB_TESTS=1 python -m pytest -n 4 --dist worksteal` → `npm test` → `npx tsc --noEmit` (K-217: pytest dört işçiyle paralel). Build önce: internetsizlik testi (`tests/test_offline.py`) taze derlemeyi tarar. Zincirde pytest değişkenle çalışır: arayüz testleri pytest içinden (`tests/test_web.py`) koşmaz, yalnız `npm test` adımında koşar; aynı testler iki kez koşmaz, zincir kısalır. Değişken yokken `python -m pytest` tek başına arayüz testlerini de kapsar.
- `python -m pytest`: bütün testler sıralı, **performans testleri hariç** (`pyproject.toml`: `-m 'not perf'`). `db_engine` kullanan test "db" işaretini kendiliğinden alır (K-217). Veritabanı testleri (`db` işareti) atlanırsa (SQL Server'a bağlanılamadı, yetki yok, sentetik veri yok) koşu başarısız olur; zincir yanlışlıkla geçmiş görünmez. SQL Server olmadan bilerek çalıştırmak için `python -m pytest -m "not db"`.
- **Paralel koşu (K-217; pytest-xdist, yalnız geliştirme ortamı):** `python -m pytest -n 4 --dist worksteal`. Her işçinin kendi test veritabanı vardır: ad `_test` ekinin önüne işçi adı girer (`Smartchain_gw0_test` … `Smartchain_gw3_test`), sabit adlı deneme veritabanlarına da işçi eki gelir (`Smartchain_migration_gw0_test`, `SmartchainIntegration_gw0_test`, `Smartchain_install_gw0_test`); adlar `_test` ile biter, korumalar değişmez. İşçi veritabanları kalıcıdır (ilk paralel koşu açar ve kurar, sonrakiler yalnız yeni geçişleri uygular); bozulursa elle silinir. Kendi içinde pytest açan testler xdist değişkenlerini çocuk sürece aktarmaz (`testdb.child_env`). Veritabanısız testler hızlı koşu için: `python -m pytest -m "not db" -n 8 --dist worksteal`. Geliştirme sırasında yalnız ilgili testler sıralı koşar (CLAUDE.md); `-m "not slow"` tek başına 10 sn'yi aşan testleri ve yavaş hazırlıklı modülleri atlar.
- `python -m pytest -m perf`: performans testleri ayrıca ve **sıralı** çalıştırılır (`-n` ile birlikte verilirse koşu başlamaz, K-217). Büyük veriyi bir işlem içinde üretir, ölçer ve geri alır; her ölçüm birkaç denemenin ortancasıdır (makine yükündeki tek seferlik sıçramalar sonucu bozmasın).
- Ön yüz: `cd app/web; npm run build; npm test; npx tsc --noEmit`. Test süresi sınırı 15 sn (`vite.config.ts`): dosyalar paralel çalıştığı için yük altında jsdom testleri varsayılan 5 sn'yi aşabilir; tek başına bir test 2 sn'nin altındadır. `findBy` / `waitFor` beklemesi 5 sn (`src/test/setup.ts`; varsayılan 1 sn yük altında girişten sonra ekran açılışını yakalayamıyordu, 4.4). Dosyalar mantıksal çekirdeklerin yarısıyla paralel koşar (`maxWorkers: "50%"`, K-164): bütün çekirdekleri kullanan koşu (16 çekirdekte 15 süreç) yük altında ilk ekran açılışında 5 sn'yi aşıyordu; iki koşu aynı anda başlatılınca 15–16 dosya düşüyor, koşu 204 sn sürüyordu. Yarı çekirdekle aynı yükte hepsi geçer (57 sn), tek başına koşu da kısalır (37 → 33 sn).
- **Testler ayrı veritabanında (K-103):** bütün veritabanı testleri `Smartchain_test`'te koşar. Bağlantı `SMARTCHAIN_TEST_DB_URL` ortam değişkeninden gelir; yoksa geliştirme bağlantısından türetilir (`tests/testdb.py`). Ad `_test` ile bitmiyorsa hiçbir test çalışmadan durur (çıkış kodu 2). Oturum başında veritabanı yoksa açılır, şema güncellenir, önceki koşunun artıkları silinir, sentetik veri yoksa yüklenir. Bozulursa `Smartchain_test` elle silinir, sonraki koşu yeniden kurar. **Aynı anda tek koşu:** oturum başlangıcı deneme hesaplarını ve artıkları sildiği için aynı test veritabanında iki koşu birbirinin verisini bozar (401 ve eksik satır hataları); koşu oturum boyu bir uygulama kilidi tutar (`testdb.acquire_run_lock`), ikinci koşu hiçbir test çalışmadan durur (çıkış kodu 2).
- **Geçiş testi (K-186):** `tests/test_migrations.py` son geçişi ileri – geri – ileri dener: boş bir deneme veritabanında (`Smartchain_migration_test`; modül açar, sonunda düşürür) bütün geçişler uygulanır (K-217: modülde bir kez boştan 0076'ya kurulur ve anlık görüntüsü alınır; her test görüntüye döner, kendi başlangıcına ileri gider), son geçiş geri alınıp yeniden uygulanır ve şemanın modellerle aynı olduğu denetlenir (`alembic check`). Ortak test veritabanında geri alış yapılmaz (sentetik veriyi silerdi). Yeni geçiş eklendiğinde aynı test onu dener.
- **Zincir arayüz, API ve motor açıkken de çalışır;** pencereleri kapatmak gerekmez. Aynı anda iki test koşusu desteklenmez. Performans testleri süre ölçtüğü için pencereler kapalıyken daha sağlıklıdır; zorunlu değil, aşım makine durumuyla birlikte değerlendirilir.
- **Geliştirme veritabanında yıkıcı komutlar onay ister** (K-165, CLAUDE.md): adı `_test` ile bitmeyen veritabanında alembic `downgrade` (`db/migrations/env.py`), sentetik `reset`, `unload` ve `load` (K-166) mevcut durumu gösterir, yalnız etkileşimli terminalde veritabanının adı yazılınca çalışır (`db/guard.py`); komut zincirinde ve yönlendirilmiş girdiyle hiçbir şey değiştirmeden durur. Terminal Windows konsolu olmalıdır (PowerShell, komut istemi): boş aygıt (`< NUL`) terminal sayılmaz (GetConsoleMode); Git Bash penceresi konsol değildir. `tests/test_db_guard.py` bunu bağlantısız ve var olmayan bir veritabanı adıyla doğrular. Uygulandı (5.6, K-165, K-166). Konsolda insanın onayı (adın yazılması) demoda gösterilmedi; testle doğrulandı. Kurulumdaki `setup_db.py drop` bu korumaya girmez (kaldırma sırasında kendiliğinden çağrılır).
- **Testler geliştirme veritabanına yıkıcı işlem yapamaz** (CLAUDE.md): ayrıca `installer/setup_db.py`'de silen, açan ya da geçiş çalıştıran işlevler test sırasında (`PYTEST_CURRENT_TEST`) adı `_test` ile bitmeyen veritabanını bağlanmadan reddeder. Kurulum ve kaldırma etkilenmez.
- Bunların hepsi geçmeden commit ve push yapılmaz (CLAUDE.md).

## Uç noktalar

| Adres | Ne | Durum |
|---|---|---|
| `GET /api/health` | Uygulama sürümü, veritabanı bağlantısı, şema sürümü (beklenen ile karşılaştırma). Sorun varsa 503 ve Türkçe açıklama. Sistem sağlığı ekranının (24) çekirdeği. | uygulandı (0.3) |
| `GET /api/jobs` | Oturumdaki kullanıcının çalışan, sıradaki ve son 24 saatte biten işleri (önce çalışan, sonra sıra); kanal sayaçları (çalışan, sırada, sınır). `?scope=all` herkesin işleri (Admin ve System owner, 93). Her işte `requested_by` ve `requested_by_name`. Bağlantı kopunca istemcinin son durumu sorguladığı yer (fonksiyon 48). | uygulandı (0.4; yetki 2.2) |
| `GET /api/jobs/{id}` | İşin durumu, ilerlemesi, sıra numarası, süresi, `is_stale` (kalp atışı eşiği aşıldı). Yoksa 404 `job_not_found`. Başkasının işi 93 ister. | uygulandı (0.4; yetki 2.2) |
| `POST /api/jobs/{id}/cancel` | Sıradaki işi iptal eder; gövde `{"reason"}`, başkasının işinde zorunlu (422 `reason_required`). Çalışan iş ve Yükleme işi 409 `job_not_cancellable`. Kendi işi herkes, başkasının işi Admin ve System owner (93); System owner'ın işine Admin dokunamaz (403). İz "İş iptali". | uygulandı (0.4; yetki 2.2; neden 2.5) |
| `POST /api/jobs/{id}/dismiss` | Kendi işinin bildirimini kapatır (`Job.DismissedAt`, K-132); kapatılan bildirim yeniden çıkmaz. Başkasının işi 403. | uygulandı (3.3) |
| `POST /api/jobs/{id}/prioritize` | Sıradaki işi kanalında öne alır. Çalışan iş ve Gece kanalı 409 `job_not_prioritizable`. İz "İş öne alma". | uygulandı (2.5) |
| `GET /api/data-versions/current` | En son veri versiyonu: Id, lokasyon kodu, oluşma zamanı, tam/kısmi, sentetik mi. Yoksa 404 `no_data_version`; veritabanına bağlanılamazsa 503 `database_unavailable`. Bağlam çubuğunun veri versiyonu (docs/12). | uygulandı (1.1) |
| `GET /api/materials/columns` · `POST /api/materials/query` · `POST /api/materials/values` | Malzeme listesi, liste sorgu sözleşmesiyle (K-87): Ana veri ekranının Malzeme tablosu (6.1) ve tablo bileşeni denemesi (`/tablo`). | uygulandı (1.3) |
| `POST /api/materials/groups` · `/api/materials/views…` | Gruplama ve ara toplam (K-90), kayıtlı görünümler (K-89) | uygulandı (1.4) |
| `POST /api/<liste>/chart` · görünümde `chart` | Tablonun grafiği için toplama; grafik ayarları görünümle saklanır (K-178) | uygulandı (7.4a) |
| `POST /api/<liste>/chart/points` | Dağılım grafiğinin noktaları; en çok 2.000, aşımda eşit aralıklı örnekleme (K-179) | uygulandı (7.4c) |
| `POST /api/<liste>/chart/export` · `chart/export-log` | Grafiğin verisi Excel'e (Veri, Bilgi, Grafik sayfaları); görsel (PNG) indirmesinin izi ve dosya adı (K-179) | uygulandı (7.4c) |
| `GET /api/<satır listesi>/gantt` · `POST …/gantt/rows` · `POST /api/<kutu kaynağı>/gantt` | Gantt'ın Standart ayarı ve kutu kaynakları, satırları ve kutuları; plan listeleri seçili senaryonun en son biten planından (K-208) | uygulandı (8.1a) |
| `PUT` · `DELETE /api/<satır listesi>/gantt/presets/{ad}` · `…/views?scope=gantt` · `view.gantt` | Hazır ayarı System owner'ın düzenlemesi ve ürün varsayılanına dönmesi; Gantt ekranının görünüm kapsamı; görünümle saklanan Gantt ayarı (K-208) | uygulandı (8.1b) |
| `POST /api/<satır listesi>/gantt/related` · `…/gantt/export-log` · `plan-overtime` · `plan-warning` | Pegging bağları (İlişkili odağı), PNG izi; Ek mesai planı ve Plan uyarıları listeleri; otomatik kutu kaynakları, Başlangıç ve Bitiş (K-208) | uygulandı (8.1c) |
| `POST /api/<liste>/totals` · `view.totals` | Toplam satırı: filtreden geçen bütün satırların ara toplamları; görünümle saklanır; Excel'de "Toplam" satırı (K-210) | uygulandı (ara iş) |
| `POST /api/<liste>/totals` `measures` · `view.cards` · `export.cards` | Özet kartları: kart değerleri toplam satırının yoluyla; kartlar görünümle (yalnız şirket görünümünde değişir); Excel'in Bilgi sayfasında (K-222; fonksiyon 107) | uygulandı (8.4A) |
| `POST /api/materials/export` · `GET /api/exports/{job_id}/file` | Excel'e aktarım: anlık ya da arka planda (K-91, K-93) | uygulandı (1.5) |
| `query`'de `rules` | Koşullu biçim kuralları: satır başına tutan kurallar (K-95) | uygulandı (1.6) |
| `WS /api/ws` | Anlık bildirim kanalı (fonksiyon 48). Oturumla açılır; oturum yoksa el sıkışma reddedilir (403). | uygulandı (0.4; oturum 2.1) |
| `/api/auth/login` · `logout` · `me` · `activity` · `password` | Giriş, çıkış, oturumdaki kullanıcı, etkinlik, şifre değiştirme (K-97, K-98; fonksiyon 89) | uygulandı (2.1) |
| `PUT /api/auth/preferences` | Yazı boyutu (U-23) | uygulandı (2.3) |
| `/api/users…` | Kullanıcı listesi ve yönetimi (K-101; fonksiyon 88) | uygulandı (2.3) |
| Liste gövdelerinde `compare` · `GET /api/<liste>/columns?compare=1` · `GET /api/plan-runs` · `view.compare` · `chart.good` | Karşılaştırma kipi: iki planın satır düzeyinde (iş anahtarıyla) ve grup düzeyinde karşılaştırması, sanal A · B · Fark · Fark % alanları, biten plan koşuları (K-225) | uygulandı (8.4A) |
| `/api/calculated-fields…` | Hesaplanan alan: liste, yerler, denetim, ekleme, değişiklik, silme (K-221; fonksiyon 106) | uygulandı (8.4A) |

İş eklemek için uç nokta yoktur: işi ilgili fonksiyon (yeniden hesap 46, yükleme…) kendi servisinden `app.jobs.queue.enqueue` ile ekler.

## İş kuyruğu (fonksiyon 47, 93)

- Durumlar: Sırada → Çalışıyor → Bitti | Hata; Sırada → İptal (K-67).
- Kanal sınırı: hesaplama 3, gece 2, Veri çekme 1, Veri işleme 4 (K-134, ölçüm aşağıda) (`adm.SystemSetting`: `JobLimitInteractive`, `JobLimitNight`, `JobLimitPull`, `JobLimitProcessing`). İş alma uygulama kilidiyle sıraya konur; sıra önce öncelik, sonra istek sırası (K-68).
- Çalışan iş kalp atışı yazar. `JobHeartbeatTimeoutSeconds` (120) boyunca gelmezse takılmış sayılır; `JobMaxAttempts` (2) dolana kadar yeniden sıraya döner, sonra Hata. Eski deneme işi artık yazamaz (her yazma deneme numarasıyla).

## Sistem sağlığı (ekran 24, K-106)

| Uç nokta | Cevap |
|---|---|
| `GET /api/system-health` | `server_time`; `cards`: `queue` (`queued`, `oldest_wait_minutes`, `threshold`, `warn`), `interactive` (`running`, `limit`), `errors` (`last_7_days`, `resolved`), `disk` (`percent`, `free_bytes`, `threshold`, `warn`, `database_bytes`, `data_versions`); `services`: `app`, `engine`, `database`, `notifications` (`status`, `heartbeat_at` ve servise göre `version`, `busy`, `ms`, `pool_in_use`, `pool_size`, `connections`) |
| Ortak liste `job-queue` | Çalışan, sırada, son 24 saatte biten; satırda her zaman `Status`, `JobType`, `Channel`, `RequestedBy`, `IsProtected`, `Summary`, `RequesterName`, `QueuePosition` |
| Ortak liste `job-runs` | Son 7 günde biten işler |
| Ortak liste `system-events` | Hatalar; `Detail` listede yok |
| `GET /api/system-events/{id}` | Olay; `detail` yalnız System owner'a dolu. Yoksa 404 `event_not_found` |
| `GET` · `PUT /api/settings/health` | `DiskWarnPercent` 1–99, `QueueWaitWarnMinutes` 1–1440, `SystemEventRetentionDays` 7–3650; Excel yükleme `ImportSyncMaxMb`, `ImportMaxMb`, `ImportMaxRows` (K-129, K-157); `RawDataRetentionDays` 1–30 ya da boş (K-156); cevap login-policy gibi `values`, `defaults`, `limits`. Yalnız değişen yazılır, iz "Ayar değişikliği" |

`GET /api/jobs`'ta `requested_by_name` System owner'ın işinde "Smartchain"tir; `summary`, `is_protected`, `cancel_reason`, `cancelled_by_name` eklendi.

`{"type": "health"}` içerik taşımaz: iş ya da olay değişti, motor açıldı ya da kapandı; yalnız 93 okuma yetkili bağlantılara gider, ekran yeniler.

## Denetim izi (ekran 26, K-108)

| Uç nokta | Cevap |
|---|---|
| Ortak liste `audit-log` | `At`, `ActorName`, `Action`, `ObjectTypeLabel`, `ObjectShown`, `OldText`, `NewText` (okunur), `OldValue`, `NewValue` (ham, varsayılan gizli). Kapsam `row_scope(role, user_id)` |
| `GET /api/audit-log/{id}` | `id`, `at`, `actor`, `action`, `object_type`, `object`, `has_object`, `changes`: `[{"field", "old", "new"}]`. Kapsam dışıysa 404 `audit_not_found`. Nesnesi veri kaydı olan satırda `target` (`list`, `id`; "Kayda git", K-173) ya da bulunamazsa `target_reason`. Gerçek ad, nesne ve değerler yalnız System owner'a |
| `GET /api/audit-log/{id}/history` | Aynı nesne tipi ve anahtarın kayıtları zaman sırasıyla: `rows`, `truncated` (en çok 200; en yeniler). Kapsam ve maske listeyle aynı |

**Okunur biçim:** `app/api/audit_format.py` tek yer: `FIELD_LABELS` her anahtar, `VALUE_LABELS` kodlu değerler, `SETTING_LABELS` ayar anahtarları (Sistem ayarları formuyla aynı adlar, testle denetlenir; `ObjectShown` sorguda üretilir, süzme bu adda); kolon ve sıralama alanları listenin etiketiyle. Yeni iz anahtarı ya da kodlu değer eklenirse çevirisi de eklenir: yazma noktaları taranır (`tests/test_audit_format.py`), test sırasında yazılan her iz denetlenir (`tests/audit_guard.py`). Bilinmeyen anahtar üretimde olduğu gibi görünür, bilgi kaybolmaz.

**İz yazılamazsa:** işlem geri alınır, `SystemEvent` (bileşen "Denetim izi"), 503 `audit_failed`. Excel'de dosya verilmez (`export_trace_failed` kalktı).

## Excel yükleme (ekran 02, fonksiyon 03, K-129)

Fonksiyon 03: System owner, Admin, Key user; End user 403. Devam ve vazgeç yalnız yükleyen (403 `import_not_owner`). Dosya ham gövdeyle gelir (`python-multipart` yok), akışla diske yazılır.

| Uç nokta | Cevap |
|---|---|
| `POST /api/imports/{entity}?mode=Değişen\|Tam` · gövde xlsx, başlık `X-File-Name` (URL kodlu) | `ImportSyncMaxMb` ve altı **200** özet; üstü **202** `{batch_id, job_id}`. 404 `entity_not_found`, 413 `import_too_large`, 422 `import_bad_file`, `import_wrong_entity`, `import_missing_columns`; bunlarda parti oluşmaz (büyük dosyada son ikisi işte: parti Hatalı) |
| `POST /api/imports?mode=Değişen\|Tam&skip=Material,Customer` · gövde xlsx, başlık `X-File-Name` | Veri yükle, birden çok dosya (K-158): tablo dosyanın şablon bilgisinden, dosya açılmadan okunur; cevap tek tablolu yüklemeyle aynı, ayrıca `entity` ve `name`. Parti açmadan ret: 422 `import_unknown_template` (şablon bilgisi yok), 422 `import_old_template` (eski sürüm), 409 `import_duplicate` (`skip`'teki tabloya ikinci dosya; arayüz kabul edilen tabloları sırayla gönderir), 422 `import_bad_file` |
| `GET /api/imports/{id}` | Özet: tablo, dosya, sürüm durumu, mod, durum, okunan, geçerli, hatalı, uyarı ve bilgi, dosya düzeyi bulgular, iş |
| `GET /api/imports/pending/{entity}` | Kullanıcının bu tablodaki açık ön kontrolü ya da `null` |
| Ortak liste `import-findings` | Satır, kod, alan, değer, sorun, önem; arayüz partiyi sabit filtreyle verir |
| `POST /api/imports/{id}/continue` · isteğe bağlı `{mode}` | Parti "Alındı" ve staging'in güncel hâline işlenir (K-133); `mode` verilirse partinin modu bununla yazılır (birden çok dosyada dosya başına mod, K-158); iz "Excel yükleme" ve "Validasyon" işi aynı işlemde; 409 `import_not_pending` |
| `POST /api/imports/{id}/cancel` | Satırlar ve dosya silinir, "Vazgeçildi"; sıradaki iş iptal edilir, çalışan iş sonraki parçada durur |
| `GET /api/imports/{id}/error-report` | Hatalı satırlar, özgün değerler, sonda "Hata" kolonu; iz "Hata raporu indirme". 410 `import_file_gone` |

**Ölçüm (Malzeme, 33 alan; `python -m pytest -m perf`):** 40.000 satır (5,0 MB) API dahil ortanca 12,1 sn, hedef 15 sn; 200.000 satır (25,2 MB) işte ortanca 52,6 sn. Geliştirme dizüstüsü hibrit işlemcili: süreç verimlilik çekirdeğine düşerse eşikteki dosya 26–28 sn sürer, performans çekirdeğine bağlıyken 16–17 sn ölçüldü; sunucuda ilk kurulumda ölçülür, gerekirse `ImportSyncMaxMb` düşürülür. Bu yüzden eşik 5 MB. Dosyayı açmak metin tablosunu belleğe okur: küçük dosya tek açılışla işlenir, büyük dosya istekte açılmaz (yalnız paket denetimi); yanlış tablo ve eksik kolon büyük dosyada işte anlaşılır, parti "Hatalı" olur, nedeni özette yazar. Liste dışı değer bilgisi alan ve değer başına tektir (en çok 1000): ERP'nin kendi değerleri her satırda bilgi yazdırmaz.

**Liste ek alanı:** kolon tanımında `note` başlığın ipucudur: liste tanımının notu, yoksa alanın veri sözlüğündeki açıklaması; etiketle aynıysa ya da yoksa boş. **İş cevabı:** "Excel ön kontrol" işinde `import_batch_id` ("Sonucu aç"). **İz:** `mode` pencerede görünen adla: "Ekle / güncelle", "Tam".

## SQL çekimi ve entegrasyon tanımı (ekran 02 ve 23, fonksiyon 01 ve 91, K-130)

Excel yükleme yöntemden bağımsızdır: yöntem ne olursa olsun, çekim açık ya da kapalı, `POST /api/imports/{entity}` çalışır.

| Uç nokta | Yetki | Cevap |
|---|---|---|
| `PUT /api/integration/entities` · `{changes: [{entity, method?, view?, pull_enabled?, reason?}]}` | Admin ve üstü; `method` ve `view` System owner | Tablo içi düzenlemelerin toplu kaydı (K-132), tek işlem: biri geçersizse hiçbiri yazılmaz. 422 `integration_bad_method`, `integration_reason_required`, `integration_view_not_found`. Açık ön kontrol etkilenmez. İz "Yöntem değişikliği", "Çekim kapatma", "Çekim açma", "Entegrasyon tanımı" |
| `GET /api/integration/connection` | Admin ve üstü | Veritabanı adı, hesap, son kullanım, kart sayıları |
| `PUT /api/integration/connection` · `{database}` | System owner | Ad kuralı: harf, rakam, alt çizgi. İz "Entegrasyon tanımı" |
| `POST /api/integration/test` | Admin ve üstü | Adım adım sonuç: erişim, kimlik, sinyal tablosu, view'lar. Yalnız okur |
| `POST /api/integration/entities/{entity}/preview` | Admin ve üstü | 20 satır ve her satırın bulguları; 409 `integration_view_missing` |
| `GET /api/integration/entities/{entity}/view-versions` | Admin ve üstü | View sürümleri, en yenisi önce |
| `GET /api/pulls/plan` | Key user ve üstü | Tablo, yöntem, kaynak, durum, neden; son çekim |
| `POST /api/pulls` · `{entities, read_anyway: [tablo]}` | Key user ve üstü | **202** `{job_id}`; 409 `pull_running`; 409 `integration_not_configured`. İz "Veri çekme" |
| `GET /api/pulls/{job}` | Key user ve üstü | İş durumu; tablo, yöntem, kaynak, durum, okunan, geçerli, hatalı, parti, denemeler, hata |

**Ölçüm (Malzeme, 33 alan; `python -m pytest -m perf`):** 200.000 satırlık view işte ortanca 34,5 sn; aynı satır Excel'den 52,6 sn.

**Tablo durumları:** Alındı, Hatalı, Tamamlanmadı (partisi vardır); Yeni veri yok, Veri güncellemesi devam ediyor, Atlandı, Hata (parti yok, önceki ham veri korunur).

**Liste:** `data-entities`'e Yöntem, Çekim, uyarı (satır alanı); `integration-entities`: Yöntem, Kaynak, Alan uyumu, Son durum, Son okuma; `import-findings` SQL partilerini de gösterir.

## Validasyon ve validasyon kuralları (ekran 02 ve 27, fonksiyon 04 ve 100, K-133…K-139)

Validasyon tablonun staging'deki işlenmiş katmanına aittir (ham katmanın güncel hâli, veri kuralları uygulanmış; K-140), partiye değil. Kuyruğa yazan uç nokta yoktur: Excel'de "Devam" (`POST /api/imports/{id}/continue`) ve çekimde tablonun okunması işi kendisi ekler; elle yol "Yeniden valide et"tir.

| Uç nokta | Yetki | Cevap |
|---|---|---|
| `GET /api/validation/{entity}` | Key user ve üstü (04 okuma) | Çekmece özeti: `state` (Sırada, Kurallar çalışıyor, Valide ediliyor, Bitti, Valide edilemedi), `outcome` (Geçti, Uyarılı, Hatalı), son parti (`received_at`, `method`, `uploaded_by_name`), `current_rows`, `error_rows`, `warning_rows`, `info_rows`, `error_rate`, `threshold` (boşsa `null`), `rules` (Bulgular görünümü, K-139: `[{id, name, severity, rows, message}]`; ağırdan hafife, çoktan aza; `message` yalnız tablo düzeyi bulguda, ör. "Karşılaştırılacak veri yok"). 404 `entity_not_found` |
| `POST /api/validation/{entity}/revalidate` | Key user ve üstü (04 yazma) | **202** `{job_id}`; tablonun zinciri sıraya girer (işlenmiş katman ham veriden kurulur, kurallar baştan uygulanır; K-142). Aynı tabloda sırada ya da çalışan validasyon varsa 409 `validation_running`. Güncel verisi yoksa 409 `validation_no_data`. İz "Yeniden validasyon" |
| Ortak liste `validation-data-<entity>` | Key user ve üstü | Aynı satırlar, Kuralla değişenler ve Tüm satırlar için: Satır, kaydın alanları, "Değiştiren kural" (`RuleNames`), en sonda Sorun ve Sınıf (K-144) |
| Ortak liste `validation-records-<entity>` | Key user ve üstü | İşlenmiş katmanın bütün satırları (K-140, K-143): ilk kolonlar Sorun (satırın bulguları) ve Sınıf (en ağır; bulgusuz satırda boş), sonra Satır ve sözleşmedeki bütün alanlar (etiketli ek alanlar dahil). Yalnız süzmede kullanılan (`filter_only`, kolon listesinde yok, K-144) `HasFindings`, `HasEffects` ve `RuleIds` üç seçeneğin ve kurala göre süzmenin sabit filtresidir: Bulgulu satırlar `HasFindings = 1`, Kuralla değişenler `HasEffects = 1`, Tüm satırlar filtresiz. Gizli `RuleIds` (",12,15,") kurala göre süzmek içindir: `contains` ",12," (Bulgular'da kurala tıklayınca, K-139). Excel'e aktarımı "Hatalı kayıtları indir"dir (K-91, K-93) |
| Ortak liste `validation-rules` | Admin ve üstü yazar, Key user okur (100) | Tablo, Kural (kullanıcı dilinde ad), Koşul (`ConditionText`), Sınıf, Mesaj, Tür, Aktif; gizli Kod. Yapısal kontroller listede yoktur (K-139). Satırda `Editable` (pencerede düzenlenir) ve `IsCustomized` |
| `GET /api/validation-rules/{id}` | Key user ve üstü (100 okuma) | Kural ve koşulları (`groups: [[{field, operator, value, compare_field}]]`); `editable`, `customized` (düzenlenmiş hazır kural) |
| `GET /api/validation-rules/fields/{entity}` | Key user ve üstü (100 okuma) | Koşul editörünün alanları: ad, etiket, tip, değer listesi |
| `PUT /api/validation-rules` · `{changes: [{id?, entity, name?, severity?, message?, active?, groups?, delete?, reset?}], thresholds: [{entity, value}]}` | Admin ve üstü (100 yazma) | Toplu kayıt (K-132), tek işlem: biri geçersizse hiçbiri yazılmaz. Düzenlenebilir hazır kuralda ad, mesaj ve koşul değişir (ilk düzenlemede katalog koşulu veritabanına kopyalanır, `IsCustomized`); `reset` "İlk hâline döndür"dür (K-139). Düzenlenemeyen hazır kuralda ad, mesaj ya da koşul 422 `validation`. 422 `validation_rule_locked` (yapısal kural), `validation_rule_builtin_delete` (hazır kural silinemez), `validation_rule_bad_condition`, `validation_rule_name_taken`, `validation_threshold_range` (0–100). Cevapta değişen tablolar (`changed_entities`, "Yeniden valide et" önerisi için). İz "Validasyon kuralı", "Hata eşiği" |

**İş:** tip "Validasyon", kanal "Veri işleme" (sınır `JobLimitProcessing`), yükü `{entity, scope, trigger, batch_id, group}`; `scope` "Tablo içi" ya da "Tablolar arası"; `group` toplu çekimde çekim işinin Id'si. İş düşerse çalışma "Valide edilemedi", önceki bulgular kalır. İş cevabında `validation: {entity, name, trigger, group, scope, outcome, error_rows, warning_rows}` ve `created_at`: iş panelinin kartları (K-139) ve "Sonucu aç" (çekmece).

**Kural kataloğu:** `app/validation/catalog.py`, docs/06 fonksiyon 04 tablosuyla birebir (test); veritabanıyla çalışma anında eşitlenir (validasyon işi, kural listesi, kayıt); düzenlenmiş hazır kuralın adı, mesajı ve koşulu ezilmez (K-139).

**Ölçüm (`python -m pytest -m perf`, `tests/test_validation_perf.py`; satırların yarısı bulgulu, zor durum):** 200.000 satırlık Malzeme'nin tablo içi doğrulaması ortanca 39,4 sn (33,7–44,8). Sekiz tablo × 50.000 satır, paralel iş sayısına göre ortanca: 1 → 70,2 sn, 2 → 60,5 sn, 4 → 58,3 sn, 8 → 55,5 sn. Darboğaz SQL Server: 4'ten sonra kazanç %5 ve ölçümün kendi dağılımından küçük; `JobLimitProcessing` varsayılanı 4. Tablolar arası adım (referans, pasif ebeveyn ve bütünlük kuralları dahil 109 kural, K-146), 25 tablo × 50.000 satır, her 97. satırın kodu tanımsız: ortanca 56,5 sn (55,2–85,5; ilk koşu soğuk), 450.000 bulgu. Sunucuda ilk kurulumda yeniden ölçülür. Değerlendirme kümesel SQL'dir (`INSERT … SELECT`, kural başına); döngü kuralları Python'da, kenarlar tek sorguyla okunur. Geçiş ve kurulum eksik kuralı ekler; sınıfı ve aktifliği kullanıcıda kalır. Koşuldan SQL üretilir: alan adı sözleşmeden doğrulanır, değer parametreyle geçer.

## Veri kuralları (ekran 04, fonksiyon 16, 18, 19, K-140…K-142)

Kurallar staging'in işlenmiş katmanında çalışır (K-140); uygulama validasyon işinin ilk adımıdır (K-134), ayrı iş tipi yoktur. Kural kaydı kendiliğinden uygulanmaz; elle yol "Kuralları yeniden uygula"dır.

| Uç nokta | Yetki | Cevap |
|---|---|---|
| Ortak liste `data-rules` | Admin ve üstü yazar, Key user okur (16) | Tablo (ilk kolon), Sıra (tablo içinde satır numarası, 1'den boşluksuz; K-144), Kural, Koşul (`ConditionText`), Sonuç (`ResultText`), Seçenek, Aktif, Durum (`RunState`: Pasif, Uygulanmadı, Çalıştı, Çalışmadı; neden `LastRunMessage`, zaman `LastRunAt`; K-145), Tablo; varsayılan sıralama Tablo, Sıra |
| `GET /api/data-rules/{id}` | Key user ve üstü (16 okuma) | Kural: `entity`, `name`, `target`, `result: {kind, value, source_field, operator, operand_value, operand_field}`, `mode`, `active`, `groups: [[{field, operator, value, compare_field}]]` |
| `GET /api/data-rules/fields/{entity}` | Key user ve üstü (16 okuma) | Alanlar: ad, güncel etiket (veri sözlüğü), tip, değer listesi, `target` (hedef olabilir mi) ve olamıyorsa `reason` (anahtar alan); etiketsiz ek alan yok (K-144) |
| `PUT /api/data-rules` · `{changes: [{id?, entity, name?, target?, result?, mode?, active?, groups?, delete?}], orders: [{entity, ids}]}` | Admin ve üstü (16 yazma; sıra 18) | Toplu kayıt (K-132), tek işlem: biri geçersizse hiçbiri yazılmaz. Yeni kural tablonun sonuna eklenir; `orders` tablonun bütün kural Id'lerini yeni sırayla taşır, eksik ya da fazlaysa 409 `data_rule_order_stale`. Ad tabloda tekil (422 `data_rule_name_taken`); hedef anahtar ya da sistem alanıysa 422 `data_rule_bad_target`; sonuç tipe uymuyorsa 422 `data_rule_bad_result`; koşul geçersizse 422 `data_rule_bad_condition`. Cevap `{saved, changed_entities}`. İz "Veri kuralı" (kural başına eski ve yeni değer) ve "Kural sırası" |
| `POST /api/data-rules/apply` · `{entity?}` | Admin ve üstü (19 yazma) | **202** `{job_ids}`; `entity` doluysa o tablonun zinciri (tetik "Kural değişikliği"), boşsa kuralı olan bütün tabloların toplu yolu, tablolar arası validasyon sonda. Aynı tabloda sırada ya da çalışan validasyon varsa 409 `validation_running`. İz "Kuralları yeniden uygula" |

**Uygulama** (`app/validation/rules_step.py`): işlenmiş katman tek işlemde kurulur (`prc.<Tablo>` boşaltılır, `stg.<Tablo>`'nun güncel satırları kopyalanır, kural izi silinir); kurallar `Seq` sırasıyla, her biri kendi savepoint'inde çalışır. Koşul `conditions.where` ile SQL'e çevrilir, değerler parametreli gider; bölen `NULLIF(bölen, 0)`. Kuralın tamamını etkileyen veritabanı hatasında savepoint geri alınır, `LastRunStatus` "Çalışmadı". İş düşerse işlem geri alınır, işlenmiş katman önceki hâlinde kalır.

**Kayıtlar listesi** (`validation-records-<entity>`) işlenmiş katmanı okur; gizli `RuleEffects` alanı (`key_fields`, kolon değil) satırın kuralla değişen hücrelerini taşır: hücre başına alan, kural sırası, kural adı, ham değer (ayraç U+001F), hücreler arası U+001E; hücre izinin ipucu buradan gelir.

**Ölçüm (`python -m pytest -m perf`, `tests/test_data_rules_perf.py`):** 200.000 satırlık Malzeme'de işlenmiş katmanın kopyası ortanca 15,3 sn (dolu tabloda; ilk kopya 4,8 sn), kopya ve beş kural (sabit, alan kopyası, iki formül, koşullu bayrak) ortanca 32,2 sn (31,8–32,5). Süreyi çoğunlukla eski satırların silinmesi alır; uygulama hesabı `db_datareader` / `db_datawriter` olduğu için `TRUNCATE` kullanılmaz (K-109).

## Tam ve kısmi aktarım (ekran 02, fonksiyon 05, 06 ve 07, K-149…K-155)

Staging'in işlenmiş katmanını core'a yeni bir veri versiyonunda yazar; iş tipi "Aktarım", kanal "Veri işleme", aynı anda tek aktarım. Kural ve kimlik ayrıntısı K-153'te, kısmi aktarım K-155'te (yalnız seçilen grupların tabloları; veri versiyonu "Kısmi").

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `GET /api/transfers/plan` | Key user ve üstü (05 okuma) | Onay penceresi: tablo başına güncel satır, Hatalı, durum (Aktarılır / Eşik aşıldı / Staging'de veri yok), hata oranı ve eşik; `blocked` (başlatılamıyorsa nedeni ve tablolar) |
| `POST /api/transfers` | Key user ve üstü (05 yazma) | **202** `{job_id}`. 409 `transfer_blocked` (çekim, ön kontrol, validasyon ya da aktarım sırada ya da sürüyor; validasyonu bitmemiş tablo). İz "Tam aktarım" |
| `GET /api/transfers/partial/plan` | Key user ve üstü (06 okuma) | Kısmi aktarım penceresi (K-155): gruplar ve tabloları, tablo başına güncel satır, Hatalı, durum ve not; süren iş (`busy`), validasyonu bitmemiş tablolar (`pending`) |
| `POST /api/transfers/partial` · `{groups}` | Key user ve üstü (06 yazma) | **202** `{job_id}`. 422 `transfer_groups` (grup yok ya da bilinmiyor); 409 `transfer_blocked` (süren iş, seçilen gruplarda validasyonu bitmemiş tablo). İz "Kısmi aktarım" |
| `GET /api/transfers/{job_id}` | Key user ve üstü (08 okuma) | Veri aktarım raporu (K-156): iş durumu, tür (`transfer_type`) ve gruplar, başlatan, başlama, süre (`duration_seconds`), veri versiyonu; tablo başına yeni, değişen, kapatılan, aktarılmayan, not. Tablo satırları `DataVersionEntity`'den (iş sonucuna bağlı değil), iş `DataVersion.JobId` ile |
| `GET /api/transfers/{job_id}/excel` | Key user ve üstü (08 okuma) | Raporun Excel'i: Veri sayfasında tablo satırları, Bilgi sayfasında tür, gruplar, başlatan, başlama, süre, veri versiyonu, durum; iz "Dışa aktarım" (liste adı `transfer-report`) |
| Ortak liste `transfer-history` | Key user ve üstü (08 okuma) | Veri aktarım geçmişi (K-156): aktarım işleri, en yeni üstte; Tarih, Tür, Gruplar, Başlatan, Veri, Süre (sn), Durum, Yeni, Güncellenen, Silinen, Aktarılmayan (toplam), Hata, İş no. Versiyonu geri alınmış biten iş (sentetik sıfırlama) görünmez |

**İş:** yükü `{}` (tam) ya da `{mode: "Kısmi", groups}` (özet "Tam veri aktarımı" ya da "Kısmi veri aktarımı · Talep, Stok", K-157); ilerleme tablo adıyla ("Malzeme · 3 / 25"). İş cevabında `transfer: {data_version, tables}`; bildirimde "Tam veri aktarımı bitti · v12" (ya da "Kısmi veri aktarımı bitti · v13") ve "Sonucu aç"; iz işlem adı "Tam aktarım" / "Kısmi aktarım" kalır. İş düşerse işlem geri alınır, önceki versiyon geçerli kalır. Özet denetim kaydı (K-108): veri versiyonu ve tablo başına sayılar; kısmide gruplar.

**Ölçüm (`python -m pytest -m perf -k transfer`, `tests/test_transfer_perf.py`):** 25 tablo × 50.000 satır, her 97. satırın kodu tanımsız: ilk aktarım (hepsi yeni) ortanca 270,5 sn (241,0–283,6), ardından ikinci aktarım (hepsi değişmeyen) ortanca 220,4 sn (217,0–223,1). Kısmi aktarım (`-k partial`, K-155), Talep ve Stok grupları (6 tablo × 50.000 satır, tam aktarımın ardından, hepsi değişmeyen): ortanca 63,2 sn (62,9–79,3). Sürenin çoğu kod→Id çözümlemesi ve karşılaştırmadır; sınır 30 dk. Sunucuda ilk kurulumda yeniden ölçülür.

**Alokasyon kuralı (K-199; `app/allocation/rules.py`; uygulandı, sürüm 0.58.0).** Her aktarımın sonunda (tam ve kısmi) ve sentetik yüklemede tam hesaplanır, sonra fark alınır. Hesap veritabanında küme SQL'iyle ve geçici tablolarla yapılır: kenarlar → arz ve talep anahtarları (anahtar tam sayı kimlikle taşınır) → arzdan yukarı kapanış → talepten aşağı kapanış (yalnız yukarı kapanışın içinde) → sonuç ve fark. Önce aşağı yürümek her sahip için bütün ağacı dolaşır (ölçümde 28 sn); sıra bu yüzden yukarı–aşağıdır.

**Ölçüm (`python -m pytest -m perf -k allocation_rules`, `tests/test_allocation_rules_perf.py`; 25.11.2026):** 10.010 malzeme, 16 seviye, 29.920 ağaç satırı, 5.000 açık sipariş satırı, 30 proje, 200 müşteri, 300 ayrılmış arz; sonuç 13.004 kural. Hesap ortanca **6,7 sn** (kenarlar 0,8 · anahtarlar 0,1 · yukarı 3,4 · aşağı 1,8 · sonuç 0,7); kaynak malzemesiz 6,3 sn (kaynak malzeme kolonunun maliyeti 0,4 sn). Fark ve ilk yazma dahil tam çağrı 9,3 sn (yazma 2,2 sn; sonraki aktarımlarda yalnız değişen satırlar yazılır). Hedef: hesap ortanca ≤ 10 sn.

## Ham veri temizliği (ekran 02, fonksiyon 09, K-156)

Saklama süresini (`RawDataRetentionDays`, 1–30 gün; varsayılan yok) geçen partilerde güncel olmayan ham satırları, ön kontrol bulgularını ve yüklenen
Excel dosyalarını siler; terk edilen ön kontrol partisi "Vazgeçildi" olur. İş tipi "Temizlik", kanal "Veri işleme"; veritabanı değişiklikleri tek işlemde,
dosyalar commit'ten sonra silinir.

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `GET /api/cleanup` | 09 okuma (Key user ve üstü) | `retention_days` (boşsa `null`) ve `last` (son temizlik işi: durum, zaman, başlatan, sonuç) |
| `GET /api/cleanup/plan` | 09 yazma (System owner) | Onay penceresi: `preview` (parti, terk edilen ön kontrol, satır, dosya, boyut, tablo başına satır) ve `blocked` (süre yok ya da süren iş) |
| `POST /api/cleanup` | 09 yazma (System owner) | **202** `{job_id}`. 409 `cleanup_no_retention` ("Saklama süresi tanımlı değil; temizlik çalışmaz."), 409 `cleanup_blocked` (çekim, ön kontrol, validasyon, aktarım ya da temizlik sırada veya sürüyor). İz "Ham veri temizliği" |

**İş:** ilerleme tablo adıyla; sonuç `{retention_days, cutoff, batches, abandoned, rows, files, size, tables}`, süre boşsa `{note}`; bildirimde "Ham veri
temizliği bitti · 12 yükleme · 3.400 eski satır · 2 dosya" (K-157) ve "Sonucu aç" (Veri aktarım geçmişi çekmecesi). Özet iz: süre, parti, terk edilen, satır, dosya.
Temizlik sıradayken ya da sürerken aktarım da başlamaz.

**Ayar:** `GET` · `PUT /api/settings/health` `RawDataRetentionDays` taşır; `optional` listesinde, `null` gönderilirse ayar silinir (temizlik çalışmaz).
Öteki ayarlarda `null` 422.

**Ölçüm (`python -m pytest -m perf -k cleanup`, `tests/test_cleanup_perf.py`):** 25 tablo × 50.000 güncel olmayan satır (1.250.000 satır), partiler süreden eski: ortanca 40,3 sn (39,3–40,5); sınır 30 dk. Sunucuda ilk kurulumda yeniden ölçülür.

## Dünden bugüne (ekran 28, fonksiyon 101, K-159, K-160)

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| Ortak liste `raw-compare` | 101 okuma (End user dahil) | Tablo başına: Dünkü veri, Bugünkü veri, Bugünkü yükleme, Dünkü satır, Bugünkü satır, Değişim %, Yeni gelen, Gelmeyen, Güncellenen, Durum (Hazır / Önceki veri yok / Hesaplanamadı / Veri yok) |
| Ortak liste `raw-compare-changes` | 101 okuma | Güncellenenler: Kayıt, Alan, Dünkü değer, Bugünkü değer; arayüz tabloyu sabit filtreyle verir |
| Ortak listeler `raw-compare-new-<tablo>`, `raw-compare-missing-<tablo>` | 101 okuma | Yeni gelenler ve Gelmeyenler: tablonun bütün alanları; Kayıt varsayılan gizli, Alanlar panelinden açılır (K-161) |
| `GET /api/raw-compare/summary` | 101 okuma | Ana sayfa için toplamlar: karşılaştırılan tablo, yeni gelen, gelmeyen, güncellenen, son veri zamanı |

Hesap tablo validasyon işinin başında yapılır; sonuç güncelse atlanır, düşerse `State` "Hesaplanamadı" olur ve validasyon sürer. Temizlik "dün" satırlarını silmez (K-160).

**Ölçüm (`python -m pytest -m perf -k raw_compare`, `tests/test_raw_compare_perf.py`):** 25 tablo × 50.000 satır, iki günlük hâl, satırların %10'unda bir alan değişik: 25 tablonun toplamı ortanca 29,6 sn (28,5–91,0; ilk koşu soğuk önbellekle), en yavaş tablo 5,8 sn. Hesap tablo başına validasyon işinin başındadır; tek tablo yüklemesine eklenen süre tablo başınadır. Sunucuda ilk kurulumda yeniden ölçülür.

## Ana veri ve işlem verisi (ekran 03 ve 29, fonksiyon 10 ve 102, K-168, K-169)

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| Ortak listeler `materials`, `master-…` | 10 okuma | Ana veri: 15 tablo (Alokasyon kuralı dahil: sistem üretir, K-199), salt okunur; ilişkiler kodla; miktar ondalığı satırın biriminden |
| Ortak listeler `transaction-…` | 102 okuma | İşlem verisi: 11 tablo (Proje dahil), salt okunur |
| `GET /api/master-data/counts` · `GET /api/transaction-data/counts` | 10 / 102 okuma | Sekmeler, tablolar ve güncel veri versiyonundaki kayıt sayıları (tablo seçimi için); veri yoksa sayı boş |

Uygulandı (6.1, K-168, K-169). Satırlar ortak liste sözleşmesiyle (K-87); yazma ucu yok, manuel değer 6.2'de.

## Kayıt, geçmiş ve ilişkili kayıtlar (ekran 03 ve 29, fonksiyon 14; K-171, K-173)

Uygulandı (6.3, K-171, K-173).

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `GET /api/records/{liste}/{id}` | listenin fonksiyonu (10 / 102) okuma | Kaydın kartı: `code`, `name`, `label` (kod · ad), `current` (güncel veride mi), `closed_version` (kapandığı versiyon), `relations` (İlişkili kayıtlar: `key`, `label`, `list`, `filters`, `count`; yalnız Ana veri, okuma yetkisi olan ilişkiler). Liste ya da kayıt yoksa 404 |
| `POST /api/records/{liste}/many` | listenin fonksiyonu (10 / 102) okuma | Çoklu seçimde kart (K-171): gövde `{"ids": [...]}` (en çok 10.000); cevap `table`, `ids`, `relations` (seçili kayıtların ilişkilerinin birleşimi, `GET` ile aynı biçimde). Liste yoksa 404 |
| `record-history-many` listesi | 14 okuma | Çoklu seçimde Geçmiş: `record-history` ile aynı, başta "Kayıt" kolonu (`RecordLabel`, kaydın kodu) |
| `record-history` listesi (`/api/record-history/columns · query · values`) | 14 okuma | Geçmiş (`adm.FieldChange`), liste sözleşmesiyle; filtre `TableName` ve `RecordKey` (yalnız süzmede). Kolonlar Tarih, Veri, Alan, Eski değer, Yeni değer, Kaynak; değerler alanın tipine göre biçimli; en yeni üstte |
| `GET /api/audit-log/{id}` | 98 okuma | Detayda `target` (`list`, `id`): "Kayda git" hedefi; bulunamazsa `target_reason` |

## Üretim akışı (ekran 03, fonksiyon 10; K-200)

Uygulandı (7.16, sürüm 0.59.0).

Bir malzemenin yapısını seviye seviye verir (`app/api/services/production_flow.py`); pencere açtıkça ister, ağacın tamamı yüklenmez. Kenar tanımı K-200 madde 5 (`app/structure.py`). `{id}` malzemenin güncel kaydının kimliğidir (lokasyona özgü); bulunamazsa 404.

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `GET /api/production-flow/{id}` | 10 okuma | Seçili malzemenin kutusu: `material` (`id`, `code`, `name`, `level`, `phantom`, `has_parents`, `has_components`), `location` (lokasyon kodu) ve `reference` (malzeme benzetilen ürünse ağacını kullandığı ürün `{"code"}`, değilse `null`; başlığın altındaki not) |
| `GET /api/production-flow/{id}/components` | 10 okuma | Malzemenin kullandıkları: `reference` (benzetilen ürünün ağacı açıldıysa `{"code"}`, yoksa `null`) ve `alternatives`: her farklı ürün ağacı için `no`, `versions` (üretim versiyonu kodları), `bom_code`, `items` (`material`, `quantity`: bir üst malzeme için, `uom`, `group`, `group_priority`). Aynı bileşenin satırları toplanır. Sıra: alternatifler önceliğe ve versiyon koduna, bileşenler ağaçtaki sıraya göre |
| `POST /api/production-flow/{id}/export-log` | 10 okuma | Çizimin PNG olarak indirilmesinin izi ve dosya adı (`file_name`: `uretim-akisi-<malzeme kodu>.png`). Görsel tarayıcıda üretilir; iz ("Dışa aktarım", K-108) yazılamazsa ad dönmez, dosya inmez |
| `GET /api/production-flow/{id}/parents?offset=0&limit=20` | 10 okuma | Malzemeyi kullananlar, koda göre sıralı ve sayfalı (`limit` en çok 200): `total` ve `items` (`material`, `alternatives`: üst malzemenin alternatif sayısı, `uses`: `alternative`, `quantity`, `uom`, `group`) |

Her `material` kendi `has_parents` ve `has_components` bilgisini taşır (+ işaretinin olup olmadığı açmadan bilinir). **Ölçüm (25.11.2026; `tests/test_production_flow_perf.py`, `-m perf`; hedef bir + basışında sunucuda ortanca ≤ 200 ms):** 10.010 malzeme, 16 seviye ve 31.920 ağaç satırında kutu 4–7 ms · kullandıkları 34–57 ms · kullananlar (ilk 20) 12–23 ms (dört koşunun aralığı). 2.000 ağaçta kullanılan malzemede (cıvata örneği) kullananların ilk 20'si 92–190 ms; aynı malzemede "+N malzeme" adımı (sonraki 200 kutu) 265–470 ms ile hedefin üstündedir; olduğu gibi kabul edildi (K-200): indeks eklenmedi, gerçek müşteri verisiyle ölçülecek. Kullananlar sorgusu ağaç satırlarını bileşene göre tarar (bileşene göre indeks yok). Kimlik listesi kısa ise parametreyle (sabit boylara tamamlanır), uzunsa geçici tabloyla geçer: 200 kimlik parametre olarak geçince süre birkaç katına çıkıyordu.

## Pegging zinciri (ekran 15, fonksiyon 43; K-214)

Plan ekranlarının ortak okuma yetkisi fonksiyon 43 okumadır; End user da okur (docs/06 fonksiyon istisnası, 8.4A demo düzeltmesi): plan listeleri, sekmeler (`GET /api/screens/{no}/tabs`), plan koşuları ve pegging zinciri End user'a 403 vermez.

Kayıttan açılan zincir çizimi (docs/12 "Akış çizimi standardı"): seçili senaryonun en son biten planının pegging bağlarıyla yürür (`app/planning/chain.py`). Kutu belgedir: aynı ana hareket, tür, no ve malzemenin hareketleri tek belgedir (döneme bölünmüş sipariş tek kutu; stok ve tahminde no yok). Sol (kullananlar): tedarik belgesine peg edilen ihtiyaçların sahibi (talep belgesi ya da üretim ihtiyacını doğuran üretim belgesi), oradan yukarı kök talebe kadar. Sağ (tedarikler): talep belgesine peg edilen tedarikler; üretim belgesinde bileşen ihtiyaçlarına peg edilen tedarikler. Okun etiketi pegging miktarı ve birimi.

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `POST /api/plan-flow` | 43 okuma | `{"scenario_id", "start": {"kind": "transaction" \| "supply" \| "pegging" \| "demand", "id"}, "depth": 1}` (1–6; varsayılan 1, K-215). Başlangıç: hareket; tedarik planı kaydı (girişi); pegging satırı (tedarik tarafı); Talep karşılama satırı (`demand`, K-216: talebin karşılama hareketleri; karşılaması yoksa 404). Cevap: `root` ve iki yönde `depth` seviye açılmış dallar. Düğüm: `ref` (açma anahtarı), `role` (`supply` \| `demand`), `main`, `type`, `no`, `material` (`id`, `code`, `name`, `level`), `quantity`, `uom`, `periods` (dönem etiketleri), `edge` (`quantity`, `uom`; kökte yok), `details` (ipucu satırları, sırayla: `{"key", "label", "value", "type": "text" \| "number" \| "date" \| "bool", "uom"}`; tarih ISO metni ya da metin listesi (döneme bölünmüş belge); boş değer gönderilmez; alanlar kaydın türüne göre, K-214 madde 14 c), `has_left`, `has_right`, açıldıysa `left` ya da `right` (çocuklar). Kayıt yoksa ya da biten plan yoksa 404. Çift tıkta (yeniden kurma) başlangıç `{"kind": "transaction", "id"}`: düğümün belgesinin bir hareketi |
| `POST /api/plan-flow/expand` | 43 okuma | `{"scenario_id", "ref", "role", "side": "left" \| "right"}`: düğümün o yöndeki çocukları (bir seviye; her biri `has_left`, `has_right` ile) |
| `POST /api/plan-flow/export-log` | 43 okuma | `{"no"}`: PNG indirmesinin izi ve dosya adı (`pegging-zinciri-<no>.png`; no yoksa malzeme kodu). Görsel tarayıcıda üretilir; iz ("Dışa aktarım", K-108) yazılamazsa ad dönmez |

## Manuel değer (ekran 03 ve 29, fonksiyon 11, 12, 13; K-170)

Uygulandı (6.2, K-170, K-172).

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `POST /api/manual-values` | 12 yazma | Gövde `{list, changes: [{id, field, value}]}`. Alan veri sözlüğünde Manuel olmalı; değer tipe, uzunluğa, değer listesine ve zorunluluğa uymalı. Biri uymazsa 422 ("Kaydedilmedi.") ve `details: [{id, field, problem, record}]` (`record` kaydın okunur adı; ipucu kalıbı "Sayı girilmeli.", K-172), hiçbiri yazılmaz. Kaydedince core'un güncel satırı yerinde güncellenir (yeni veri versiyonu yok), alttaki değer `ManualValue`'da saklanır, denetim izine "Manuel değer girildi". Zamanlanmış iş ya da aktarım sürerken 409 |
| `POST /api/manual-values/remove` | 13 yazma | Gövde `{list, items: [{id, field?}]}` (alan yoksa kaydın bütün manuel değerleri). Hücreye son alttaki değer döner; denetim izine "Manuel değer kaldırıldı" |
| `PUT /api/field-definitions/{tablo}/{alan}/manual` | 96 yazma | Gövde `{on, confirm}`. Anahtar, ilişki, sistem alanında açılmaz (422). Kapatırken manuel değer varsa 409 `manual_values` ("n kayıtta manuel değer kaldırılacak."); `confirm` ile manuel değerler kalkar |
| Ortak listeler (`materials`, `master-…`, `transaction-…`) | 10 / 102 okuma | Kolon bilgisinde `manual`; ilk kolon "Manuel değer" (`ManualState`: boş, "Var", "Var / ERP Güncellendi", "Var / Kural Güncellendi"); satırlarda `_sources` (manuel: kişi, zaman, güncellendi mi, girildiğindeki ve son alttaki değer, kaynağı ve kuralın adı; kural: numara ve ad; ERP'den olduğu gibi gelen hücre yok) |

Aktarım (tam ve kısmi) eşleşen satırda gelen değeri alttaki değer olarak saklar, yerine manuel değeri koyar; yalnız manuel değer farkı yeni versiyon açmaz. Uygulanıyor (6.2).

## Veri kalitesi (ekran 05, fonksiyon 20, 21; K-174)

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `data-quality-warnings` listesi (`/api/data-quality-warnings/columns · query · values · ids`) | 20 okuma | Uyarılar, liste sözleşmesiyle; sekmeler `Importance` ve `State` filtresiyle (yalnız süzmede). Kolonlar Durum, Tablo, Kayıt, Mesaj, Tespit tarihi; gizli Kontrol (`RuleName`) ve Gerekçe; satırda Kayda git hedefi (`TargetList`: kaydın listesi, Id filtresiyle; `RecordKey`) ve `FixField` |
| `data-quality-ignored` listesi | 20 okuma | Yok sayılan sekmesi: `data-quality-warnings` ile aynı kaynak ve filtreler; Standart görünümde Gerekçe açık, görünümleri ayrı |
| `POST /api/data-quality/ignore` | 21 yazma | Yok say: `{"ids": [..], "reason": ".."}`; gerekçe zorunlu (boşsa 422); denetim izine |
| `POST /api/data-quality/unignore` | 21 yazma | Yok saymayı kaldır: `{"ids": [..]}` → Açık; denetim izine |
| `POST /api/data-quality/{id}/demand-chain` | 20 okuma | Talep zincirini hesaplar ve `DemandChainPath`'e yazar (önbellek): `{"count", "truncated"}`; en çok 1.000 yol |
| `data-quality-demand-chain` listesi | 20 okuma | Talep zinciri: filtre `WarningId`; Talep, Talep tipi, Malzeme yolu, Talep tarihi, Açık miktar |
| `GET /api/data-quality/summary` | 20 okuma | Ana sayfa özeti: `{"high", "high_new"}` (yok sayılan hariç) |

- **İş:** "Veri kalitesi" (Veri işleme kanalı). Aktarım işinin sonunda (aktarılan tablolar), manuel değer girme ve kaldırmadan sonra (o tablo) ve engine servisinde gün dönümünde (hepsi) kuyruğa girer; kuyrukta bekleyen varsa yenisi eklenmez, kapsamı birleşir. Öncelik −1: aynı kanalda bekleyen aktarım ve validasyon işlerinden sonra alınır. Geliştirme aracı: `python -m app.quality run [--gun YYYY-MM-DD]` (verilen günle tam kontrol; ürün işlevi değildir).
- **Validasyon kuralları:** `PUT /api/validation-rules` değişikliğinde `track` (Evet/Hayır; yalnız Uyarı'da yazılır), `reset` takibi katalogdaki hâline getirir; `validation-rules` listesinde `TrackQuality` (Takip).

## Parametreler (ekran 06, fonksiyon 22, 23; K-175)

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `GET /api/parameters` | 22 okuma | `scenario`, `sections` (başlık, alt başlıklar, parametreler: `key`, `label`, `kind` bool \| choice \| int \| number, `options`, `min`, `max`, `nullable`, `enabled_when`, `hint`; tablo başlıklarında `table`), `unit_key`; `values` (anahtar → metin; Evet/Hayır "1"/"0"); `computed.fix_period_end` (kayıtlı sabit dönemin son günü, yoksa null) |
| `PUT /api/parameters` | 22 yazma | `{"changes": {anahtar: değer}}`; yalnız değişenler yazılır, her biri denetim izine ("Parametre değişikliği"); biri geçersizse hiçbiri yazılmaz (422, `details` anahtar bazında) |
| `GET /api/parameters/objectives` | 22 okuma | Hedef satırları sırasıyla (kapalılar sonda; K-196): `id`, `code`, `label`, `family` (talep · malzeme · kaynak · diger), `group` (grubun adı), `scope` (eksen → seçilen değerler), `scope_parts` (`[{label, values}]`; kapsam yazısı), `scope_text`, `description`, `seq`, `seconds`, `tolerance`, `active`; `total_seconds`; `catalog` (bütün hedefler: `code`, `label`, `family`, `group`, `axes: [{key, label, values, open}]`; kapsam almayan hedefte `axes` boş; açık eksenin değerleri verideki malzeme gruplarıdır) |
| `PUT /api/parameters/objectives` | 22 yazma | `{"rows": [{"id", "active", "seconds", "tolerance"}]}`: satırların tamamı, listedeki sırasıyla; sıra 1'den yazılır, kapalı satırın değerleri boşalır; denetim izine ("Hedef değişikliği"; kayıt adı "senaryo · hedef · kapsam") |
| `POST /api/parameters/objectives` · `{code, scope, description?, seconds, tolerance}` | 22 yazma | "Yeni hedef tanımla" (K-196): satır listenin sonuna, aktif olarak eklenir. Kapsam başka satırlarla örtüşebilir; başka satır değişmez. Bir eksende değerlerin hepsi gelirse o eksen yazılmaz ("tümü"). 422: bilinmeyen hedef, eksen dışı değer, kapsam almayan hedefte kapsam, süre ya da ödün payı eksik ya da geçersiz |
| `PUT /api/parameters/objectives/{id}` · `{code, scope, description?, seconds?, tolerance?}` | 22 yazma | "Düzenle": satırın hedefi, kapsamı, açıklaması; aktif satırda süre ve ödün payı (zorunlu), kapalı satırda yazılmaz. Sıra ve aktiflik değişmez |
| `DELETE /api/parameters/objectives/{id}` | 22 yazma | "Hedefi sil": her satır silinebilir |
| `POST /api/parameters/objectives/reset` | 22 yazma | "Başlangıç düzenine getir": satırlar senaryonun Talep ayarlarına göre baştan yazılır |
| `GET /api/parameters/warning-thresholds` | 26 okuma | Uyarı eşikleri (7.11, K-190), katalog sırasıyla: `rows: [{code, label, category, unit ("gün" \| "%" \| null), direction ("above" \| "below" \| null), low, medium, high, critical, severity, active}]`, `categories`, `severities`. Eşiksiz uyarıda `unit` ve `direction` boş, önem `severity`'de |
| `PUT /api/parameters/warning-thresholds` | 26 yazma | `{"rows": [{"code", "low", "medium", "high", "critical", "severity", "active"}]}`: tablonun tamamı, katalog sırasıyla; hepsi ya da hiçbiri, yalnız değişen satır yazılır, denetim izine ("Uyarı eşiği değişti"). Cevap `{"saved"}`. 422 (`rows.<n>.<alan>`): sayı değil; gün tam sayı değil; yüzde ikiden çok ondalıklı; negatif; kademe sırası bozuk (aşınca: Düşük < Orta < Yüksek < Kritik; altında tersi; boş kademe atlanır); aktif eşikli uyarıda hiç kademe yok; aktif eşiksiz uyarıda önem yok; eşiksiz uyarıya eşik ya da eşikli uyarıya önem. Kapatılan uyarının değerleri durur. Eşikler senaryoya bağlı ayardır (tam kopya; Baz'dan akmaz). Durum: uygulandı (7.11; sürüm 0.51.0, geçiş 0069, K-190; iki demo) |
| `GET /api/parameters/pegging` | 22 okuma | Pegging ayarları (7.17, K-201; uygulandı): `method` (`value`, `options`), `need` ve `supply`: sıralı ölçütler `[{criterion, direction, directions: [{value, hint}]}]` (yönsüz ölçütte `direction` boş, `directions` boş liste). Senaryoda satır yoksa başlangıç sırası döner |
| `PUT /api/parameters/pegging` | 22 yazma | `{"method", "need": [{criterion, direction}], "supply": [...]}`: yöntem ve iki liste tek işlemde. Her liste tanımdaki ölçütlerin tamamını birer kez içermelidir; eksik, fazla, yinelenen ölçüt, tanımsız yön ya da yönsüz ölçüte yön 422 (`details`: `field` = `need` / `supply` / `method`). Yalnız değişen yazılır; liste değişikliği "Pegging sırası değişikliği", yöntem "Parametre değişikliği" olarak denetim izine düşer |
| `GET /api/parameters/time-buckets/{plan\|rapor}` | 23 okuma | Eksenin dizisi: `rows` (`bucket_type`, `count`, `span_unit`, hesaplanmış `start`, `end`, `buckets`, `days`), `periods` (dönem listesi: `no`, `start`, `end`, `bucket_type`, `days`), `start`, `end`, `bucket_types`, `span_units` |
| `POST /api/parameters/time-buckets/{eksen}/preview` | 23 okuma | Kaydedilmemiş dizinin tarihleri ve dönem listesi: `{"rows", "week_start"?, "plan_start"?}`; yazmaz; geçersiz dizide 422 |
| `PUT /api/parameters/time-buckets/{eksen}` | 23 yazma | Dizi baştan yazılır: `{"rows": [{"bucket_type", "count", "span_unit"}]}`; denetim izine ("Dönem dizisi değişikliği": eski dizi → yeni dizi) |

- **Senaryo:** bütün uçlar `scenario_id` sorgu parametresiyle çalışır (K-177); verilmezse kullanıcının senaryosu (hatırlanan, o da geçersizse Baz).
- **Plan hesabı:** `submit_plan_run(…, scenario_definition_id=…)`; `planning.PlanRun.ScenarioDefinitionId` hesabın parametrelerini taşıyan senaryo tanımıdır (docs/09).

## Kapasite yönetimi (ekran 30, fonksiyon 24; K-185)

7.9a: tablolar, çözümleme, hesap, önbellek ve Kapasite özeti. 7.9b: giriş listeleri ve giriş uçları (kayıt ekleme, düzenleme, silme, geçersiz yapma, senaryo farkını kaldırma).

- **Kapasite özeti:** `period-resource-group` listesi (dönem tablosu, K-184; `/api/period-resource-group/columns · query · groups · pivot · chart · export …`). Satır = kaynak grubu × senaryonun dönemi; bütün gruplar. Alanlar: `ResourceGroupCode`, `ResourceGroupName`, `CapacityUnit`; dokuz dönem alanı; değerler `ResourceCount` (Kaynak sayısı; Son dönem değeri), `WorkingDays`, `Downtime`, `WorkableDays` (Çalışılabilir gün; Toplam), `AvgDailyCapacity`, `TotalDailyCapacity` (Ortalama; pivotta toplanmaz), `Efficiency` (Toplam kapasiteyle ağırlıklı ortalama; yüzde), `TotalCapacity`, `AvailableCapacity`, `OvertimeLimit` (Toplam; birim grubun kapasite birimi), `RemainingOvertimeMonth`, `RemainingOvertimeYear` (ERP'den, grubun kaynaklarının toplamı; her dönemde aynı; Son dönem değeri). Standart pivot: satırda kaynak grubu, sütunda Dönem, değerler Toplam kapasite · Kullanılabilir kapasite · Duruş. Hazır hesaplanan değerler: "Duruş oranı", "Kullanılabilirlik".
  - Ortalama günlük kapasite = dönemde çalışılan kaynak-günlerin günlük kapasite ortalaması (çalışma günüyle ağırlıklı); Toplam günlük kapasite = grubun çalışılan günlerdeki toplam günlük kapasitesinin ortalaması.
- **Yetki:** fonksiyon 24. Okuma bütün roller (End user için yetki matrisinde istisna: salt okunur); yazma Key user ve üstü (7.9b).
- **Çözümleme katmanı (`app/params/resolve.py`, K-176):** `sql(tablo)` senaryonun geçerli satırlarını verir: izlediği Baz'ın satırları (fark satırı varsa `OverriddenFields`'ta adı geçen alanlar senaryodan, ötekiler Baz'dan; `IsValid` de böyle ezilir) ve senaryonun kendi satırları. Kolonlar `RowId`, `StoredId`, `Origin` (Baz · Senaryo farkı · Senaryo), `IsValid` ve tablonun alanları. Baz'da ve Baz'ı izlemeyen senaryoda yalnız kendi satırları. `materializer(tablo)`: Baz'dan ayırmada o anki geçerli değerleri (geçersiz yapılanlar geçersiz olarak) tam kopyalar, fark satırlarını siler. Hesap, ekranlar ve motor giriş tablolarını yalnız bu katmandan okur.
- **Hesap (`app/capacity/compute.py`):** kaynak grubu × kaynak × gün; geçerlilik kuralı tek işlevde (`effective_sql`): önce seviye (kaynağın kaydı grubunkinden önce), sonra başlangıcı en ileri olan. Küme tabanlıdır: çözümlenmiş girişler, üyelikler ve günler oturumun geçici tablolarına alınır. `values(session, senaryo, gün aralığı, kaynaklar?)` önbelleksiz sonuçtur (motorun yolu); önbellek aynı sorguyla kurulur.
- **Önbellek:** `cache.ResourceCapacityDay` (docs/02). Baz'ı izleyen senaryo yalnız sonucu Baz'ınkinden farklı çıkan satırları tutar (kendi girişi yoksa hiç satır tutmaz); Baz'dan ayrılınca önbelleği düşer ve tamamını kendisi tutacak biçimde baştan kurulur.
- **Tetikleyiciler (`app/capacity/triggers.py`):** girişi kaydeden işlemle aynı işlemde çağrılır; yalnız etkilenen kaynak ve günler silinip yeniden hesaplanır.

| Tetikleyici | Yenilenen |
|---|---|
| `entry_changed` · giriş kaydı eklendi, değişti, silindi, geçersiz yapıldı (çalışma düzeni, verimlilik, ek mesai limiti, bakım ve duruş) | Kaynağa girildiyse o kaynak, gruba girildiyse grubun kaynakları; kaydın eski ve yeni tarih aralığı (bitiş boşsa önbelleğin sonuna kadar) |
| `factory_calendar_changed` · fabrika takvimi | Bütün kaynaklar, o günler |
| `transfer_changed` · aktarım (grup eşleşmesi, çalışan izni) | O kaynaklar; izinde o günler, eşleşmede bütün günler; Baz'da (izleyenleriyle) ve Baz'ı izlemeyen senaryolarda |
| Baz'daki değişiklik | Baz ve Baz'ı izleyen senaryolarda aynı kaynak ve günler |
| Yeni senaryo · Baz'dan ayırma · pasif · silme | Senaryonun önbelleği ilk kullanımda kurulur; ayrılınca, pasif yapılınca ve silinince düşer |

  - Çağıranlar: giriş uçları (7.9b) `entry_changed` ve `factory_calendar_changed`'i kaydı yazan işlemde çağırır; aktarım (7.9c, K-188) işleminin sonunda `after_transfer`'i çağırır: grup eşleşmesi değişen, eklenen ya da kapanan kaynaklar ve grubu eklenen ya da kapanan kaynaklar bütün günlerde, çalışan izni değişen kaynaklar iznin eski ve yeni aralığında yenilenir; güncel olan önbelleklerin veri versiyonu yeni versiyona çekilir (tam kurulum yok; `python -m app.periods status`'ta "Kuruldu" değişmez). Önbellek zaten bayatsa ya da veri versiyonunu aktarım dışı bir işlem açtıysa ilk kullanımda baştan kurulur (K-184).
- **Geçerlilik listeleri (7.9c, K-188; fonksiyon 24, okuma bütün roller):** `capacity-work-patterns-validity`, `capacity-efficiency-validity`, `capacity-overtime-limits-validity`; liste sorgu sözleşmesiyle, kaynağı istek başına senaryoya göre kurulur. Satır: kaynak grubu × kaynak × aralık (`GroupCode`, `Code`, `ValidFrom`, `ValidTo`, girişin değer alanları, `CapacityUnit`, `SourceRecord`); anahtar alanlar `SourceRowId` (geçerli kaydın kimliği), `SourceSpan` (kaydın açıklaması), `SourceLevel` (Grup · Kaynak), `SourceOrigin` (Baz · Senaryo farkı · Senaryo), `ResourceGroupId`, `ResourceId`; yalnız filtre alanı `OwnerKeys` (",g12,r5,"). Aralıklar `app/capacity/validity.py`'den: kayıtların başlangıç ve bitiş + 1 günleri kırılma noktasıdır, her noktada geçerlilik kuralı uygulanır, aynı kaydın ardışık parçaları birleşir. `GET /api/capacity/horizon?scenario_id=` → `{start, end}` (senaryonun planlama ufku; zaman çubuğu). Görünüm tanımında `above` (`{height, zoom}`: tablonun üstündeki bölmenin yükseklik oranı 0,15–0,85 ve yakınlaştırması 1–12; yoksa varsayılan). Bakım ve duruşlar listesinde `LostDays` ("Gün").
- **Yetim kayıt:** `SC.CAP_ORPHAN` "Kapanan kaynağa girilmiş kapasite kaydı": güncel veride olmayan kaynağa ya da kaynak grubuna Baz'da girilmiş, geçerli ve bitmemiş kayıt (beş giriş tablosundan dördü; fabrika takvimi sahipsizdir). Uyarı kapanan kaydın üzerindedir (`Resource` ya da `ResourceGroup`), önem Normal.
- **Veri kalitesi (yalnız Baz'a bakar):** `SC.RES_NO_CAPACITY` "Kapasitesi tanımsız kaynak": ne kendisinde ne gruplarından birinde geçerli ve bitmemiş çalışma düzeni olan kaynak; bütün gruplar için çıkar; önem Yüksek = kaynak kritik bir gruba üye ve açık bir talebin zincirinde, gerisi Normal. `SC.RES_GROUP_CONFLICT` "Grupları çelişen kaynak": kendi çalışma düzeni olmayan ve grupları farklı günlük kapasite veren kaynak.
- **Alanlar ve ilişkili alanlar (7.10, K-189):** `capacity-resource-groups` ve `capacity-resources` ana verinin Kaynak grubu ve Kaynak listelerinden türetilir: ana verideki bütün alanlar sunulur (Standart'ta 7.9'daki alanlar açık), kapasiteye özgü hesaplanan alanlar eklenir (Kaynak sayısı; Kaynak grupları, Kapasite birimi) ve İlişkili alanlar çalışır (Lokasyon). Giriş listeleri (fabrika takvimi dışında) ve geçerlilik listeleri `ResourceGroupId`, `ResourceId` ve sahibinin lokasyonunu (`LocationId`: kaynağın, yoksa grubun) taşır; üçü de birinci seviye ilişkidir (Kaynak grubu, Kaynak, Lokasyon; K-182). **Lokasyon alanı (K-189):** kaynağın ya da kaynak grubunun kodunu gösteren her listede `LocationCode` listenin kendi alanıdır, Standart'ta açık ve kodun solunda: `capacity-resource-groups`, `capacity-resources`, dört giriş listesi, üç geçerlilik listesi, `period-resource-group` (Standart pivotun satır alanı değildir) ve `model-constraints-resource-groups`. Fabrika takviminde yoktur.
- **Lokasyon (K-194):** `capacity-factory-calendar` listesinde `LocationCode` (ilk alan), `LocationId` (anahtar alan) ve Lokasyon ilişkisi. Fabrika takvimi kaydı `LocationId` ister ("Lokasyon seçilmeli.", "Geçersiz lokasyon."); lokasyon kayıttan sonra değişmez. `GET /api/capacity/locations` → `{locations: [{id, code, name}]}` (`core.Location`; fonksiyon 24 okuma): yedi giriş penceresinin lokasyon listesi (verideki bütün lokasyonlar; demo bulgusu). Kapasite hesabında fabrika takvimi yalnız kaydın lokasyonundaki kaynaklara uygulanır; kayıt değişince yalnız o lokasyonun kaynakları yenilenir (önbellek hesap sürümü 3). Durum: uygulandı (lokasyon revizyonu; sürüm 0.54.0, K-194, geçiş 0073).
- **Giriş listeleri (7.9b; fonksiyon 24, okuma bütün roller):** liste sorgu sözleşmesiyle (`/api/<liste>/columns · query · …`); kaynakları istek başına senaryoya göre kurulur (`scenario_id`; verilmezse kullanıcının senaryosu).
  - `capacity-resource-groups` (kaynak grubu, tip, kritik, kapasite birimi, kaynak sayısı) ve `capacity-resources` (kaynak, grupları, üretim yeri, aktif, kalan fazla mesai): aktarılan veri, salt okunur.
  - `capacity-work-patterns`, `capacity-efficiency`, `capacity-overtime-limits`, `capacity-downtime`, `capacity-factory-calendar`: senaryonun çözümlenmiş satırları (geçersiz yapılanlar dahil; `IsValid`). Ortak alanlar: `Id` (satırın kimliği: Baz satırında Baz'ın, kendi satırında kendi kimliği), `Level` (Grup · Kaynak), `Code`, `Origin` (Baz · Senaryo farkı · Senaryo · ERP), `IsValid`; her satırda ayrıca `StoredId`, `OverriddenFields` ve `BaseValues` (farkı olan satırda Baz'daki değerler, JSON) döner. `capacity-downtime` çalışan izinlerini de içerir (`Origin` = ERP, `Id` negatif, salt okunur).
  - Kartta süzme alanı (yalnız filtre): `OwnerKeys`: satırın sahibi ve ait olduğu gruplar, `,g12,` (grup kaydı) ya da `,r5,g12,g15,` (kaynak kaydı ve kaynağın grupları) biçiminde. Grup kartı `contains` ile `,g12,` arar, kaynak kartı `,r5,`; çoklu seçimde `values` ile birden çok anahtar (aşağıdaki "herhangi biri"). `capacity-resources` listesinde `GroupKeys` (`,12,15,`) aynı işi görür.
  - **Metin filtresinde "herhangi biri" (K-187; bütün listelerde):** `{ field, op: "contains", values: ["a", "b"] }` değerlerden herhangi birini içeren satırları verir (`value` tek değerdir; ikisi birlikte verilmez).
- **Giriş uçları (7.9b; yazma Key user ve üstü, fonksiyon 24):** `<giriş>`: `work-patterns · efficiency · overtime-limits · downtime · factory-calendar`. Senaryo `scenario_id` sorgu parametresiyle.

| Uç | İş |
|---|---|
| `POST /api/capacity/<giriş>` | Yeni kayıt: `{ values: { ResourceGroupId \| ResourceId, ValidFrom, ValidTo?, … } }` → 201 `{ id, warnings }` |
| `PUT /api/capacity/<giriş>` | Hücre değişiklikleri: `{ changes: [{ id, field, value }] }` → `{ saved, warnings }`; hepsi ya da hiçbiri |
| `DELETE /api/capacity/<giriş>/{id}` | Senaryonun kendi satırını siler |
| `POST /api/capacity/<giriş>/{id}/invalidate` · `/validate` | İzleyen senaryoda Baz satırını o senaryo için geçersiz · yeniden geçerli yapar |
| `POST /api/capacity/<giriş>/{id}/restore` | Senaryo farkını kaldırır (fark satırı silinir; değerler Baz'a döner) |

  - **Değerler:** tarih `gg.aa.yyyy` ya da ISO; sayı Türkçe yazımla da (`16,5`); gün `Tam · Yarım · Çalışılmıyor` (ya da `—`, 1 · 0,5 · 0); fabrika takviminde çalışma `Çalışılmıyor · Yarım gün`.
  - **Doğrulamalar (422 `validation`; `details: [{ field, problem, id?, record? }]`):** kaynak grubu ya da kaynaktan tam biri ve güncel veride var; başlangıç zorunlu, bitiş başlangıçtan önce olamaz; duruşta bitiş zorunlu, fabrika takviminde boşsa başlangıca eşit; aynı seviyede aynı kaynak ya da grup için aynı başlangıç tarihli ikinci geçerli kayıt reddedilir (çalışma düzeni, verimlilik, ek mesai limiti); günlük kapasite > 0 ve en az bir gün Tam ya da Yarım; verimlilik > 0 ve ≤ 999,99; günlük limit ≥ 0; tip sabit listeden; sebep en çok 255, ad zorunlu ve en çok 100 karakter. Seviye ve kod kayıttan sonra değişmez. Uyarı (engel değil; cevapta `warnings`): bitişi geçmişte kalan kayıt.
  - **Senaryo (K-176):** Baz'da ve Baz'ı izlemeyen senaryoda satır yerinde değişir. İzleyen senaryoda Baz satırındaki değişiklik fark satırına yazılır (yalnız değişen alanlar `OverriddenFields`'ta; değer Baz'dakine dönerse alan farktan çıkar, fark kalmazsa satır silinir). Baz satırı izleyen senaryodan silinemez (409 `base_row`): geçersiz yapılır.
  - **Aynı işlemde:** alan değişikliği geçmişi (`adm.FieldChange`; `TableName` giriş tablosu, `RecordKey` satırın kimliği, izleyen senaryonun Baz satırındaki değişikliğinde `<kimlik>@<senaryo>`; `Source` "Kapasite yönetimi", Baz dışındaki senaryoda not olarak senaryo adı), denetim izi (senaryo kolonuyla) ve kapasite önbelleğinin yenilenmesi (aşağıdaki tetikleyiciler: kaydın eski ve yeni tarih aralığı).
  - ERP satırı (çalışan izni) ve bilinmeyen kimlik 404 `not_found`.
- **Geçmiş listesi:** `record-history` ve `record-history-many` listelerine `ChangedBy` (Değiştiren) alanı eklendi; kapasite girişlerinin geçmişi aynı listelerden okunur (`TableName in [WorkPattern …]`, `RecordKey in ["<Id>", "<Id>@<senaryo>"]`).
- **Durum:** 7.9a uygulandı (sürüm 0.47.0, geçiş 0067, K-185, K-186); 7.9b uygulandı (sürüm 0.48.0, K-187); 7.9c uygulandı (sürüm 0.49.0, K-188).

## Model kısıtları (ekran 31, fonksiyon 103; K-189)

- **Yetki:** fonksiyon 103. Okuma bütün roller (End user salt okunur); yazma Key user ve üstü.
- **Liste** `model-constraints-resource-groups` (liste sorgu sözleşmesiyle; kaynağı istek başına senaryoya göre kurulur, `scenario_id`): güncel bütün kaynak grupları, senaryonun çözümlenmiş değerleriyle (K-176). Satırın kimliği kaynak grubunun kimliğidir (kaydı olmayan grup da satırdır). Alanlar ana verinin Kaynak grubu listesindekiler (Standart'ta Kaynak grubu · Ad · Kritik · Kapasite birimi açık) ve `UnconstrainedCapacityFactor`, `TargetUtilizationPct`, `Origin` ("Kaynağı": değer yoksa boş; Baz · Senaryo farkı · Senaryo). Standart'ta Lokasyon başta. Anahtar alanlar: `StoredId`, `OverriddenFields`, `BaseValues` (fark işareti ve Baz değeri), `CanRestore` ("Senaryo farkını kaldır" çıkar mı). Her senaryoda her grup tek satırdır: Baz'ı izleyen senaryoda grubun hem kendi kaydı hem Baz kaydı varsa okuma birleştirir (senaryonun değeri geçerli, `Origin` Senaryo farkı, `OverriddenFields` Baz'dan farklı alanlar). İlişkili alanlar: Lokasyon.
- **Yazma:**
  - `PUT /api/model-constraints/resource-groups?scenario_id=` · `{"changes": [{"id": <kaynak grubu>, "field", "value"}]}` · hepsi ya da hiçbiri; boş değer alanı kaldırır. Cevap `{"saved"}`. İki değeri de boş kalan satır silinir; izleyen senaryoda Baz'da değer varken boşaltmak farktır.
  - `POST /api/model-constraints/resource-groups/{id}/restore?scenario_id=` · senaryonun değerini kaldırır: Baz'ı izleyen senaryoda grubun fark satırı ve kendi kaydı silinir, değerler Baz'a döner (Baz'da değer yoksa boşalır). Senaryodan gelen değeri olmayan satırda, Baz'da ve Baz'ı izlemeyen senaryoda 409.
  - Veride birleştirme: Baz'a değer yazılırken izleyen senaryoların o gruptaki kendi kayıtları fark satırına çevrilir; Baz kaydı silinince (iki değer de boş) izleyen senaryoların farkları kendi kayıtlarına döner (yalnız değiştirdikleri alanlarla). Her yazma, senaryodaki eski çift kayıtları da birleştirir. `python -m app.modelconstraints normalize` bütün senaryolarda birleştirir (kaç grubun düzeltildiğini yazar; geçerli değerler değişmez). Baz sonradan senaryonun değerine gelirse fark görünmez (`Origin` Baz, `CanRestore` false), senaryonun satırı durur: Baz yeniden değişirse senaryonun değeri yine farktır. Veritabanında tekillik kısıtı yoktur; kural serviste ve okumada sağlanır (yeni geçiş yok).
- **Doğrulamalar (422; hücre başına `details`: `field` = `<kaynak grubu>.<alan>`):** kaynak grubu güncel veride olmalı; kritik olmayan gruba da değer girilebilir (motor yalnız kritik grupların değerini okur); çarpan sayı ve en az 1 ("En az 1 olmalı."); hedef doluluk sayı, 0'dan büyük ve en çok 100 ("0'dan büyük, en çok 100 olmalı."); bilinmeyen alan.
- **İz:** her değişiklik aynı işlemde `adm.FieldChange` (tablo `ResourceGroupConstraint`; kayıt anahtarı kaynak grubu kimliği, izleyen senaryoda `<kimlik>@<senaryo>`; kaynak "Model kısıtları", senaryo adıyla) ve denetim izi ("Model kısıtı değişti", "Senaryo farkı kaldırıldı").
- **Motor:** `PlanningData.model_constraints()` (docs/09). Önbellek yok; değerler kapasite hesabına girmez.
- **Durum:** uygulandı (7.10; sürüm 0.50.0, geçiş 0068, K-189; iki demo).

### Tedarikçi limiti (7.12, K-191; ekran 31 ikinci sekme, fonksiyon 103)

Kurallar `app/supplierlimits/` ve ortak giriş altyapısındadır (`app/capacity/entries.py`; sahip tanımı parametreli: kaynak grubu ya da kaynak · lokasyon, tedarikçi, malzeme). Çözümleme `app/params/resolve.py`.

- **Listeler** (liste sorgu sözleşmesiyle; `scenario_id`): `supplier-limits` (Kayıtlar: senaryonun çözümlenmiş kayıtları, iki tür birlikte; alanlar Tür · Lokasyon · Tedarikçi · Tedarikçi adı · Malzeme · Malzeme adı · Başlangıç · Bitiş · Limit · Limitin dönemi · Birim · Sebep · Kaynağı · Geçerli; anahtar alanlar `StoredId`, `OverriddenFields`, `BaseValues`, `LocationId`, `SupplierId`, `MaterialId`) ve `supplier-limits-validity` (Geçerlilik: tedarikçi ve malzeme başına uygulanan aralıklar; Durum "Üst limit" ya da "Kapalı"; `DailyAverage` aralığın ilk gününün günlük ortalaması; kapanışlar birleşmiş, bütün malzemeleri kapsayan kapanış tedarikçinin limiti ya da kapanışı olan her malzemesinde ve "Tümü" satırında). Lokasyon kendi alanıdır, kodun solunda; İlişkili alanlar: Tedarikçi, Malzeme, Lokasyon.
- **Seçenekler:** `GET /api/model-constraints/supplier-limits/options?scenario_id=` → `{suppliers: [{location_id, location, supplier_id, code, name, materials: [{id, code, name, unit}]}]}`: yalnız aktif ve güncel malzeme tedarikçisi kayıtları.
- **Yazma:** `POST /api/model-constraints/supplier-limits` · `{"values": {LimitType, LocationId, SupplierId, MaterialId | MaterialIds, ValidFrom, ValidTo, UpperLimit, LimitPeriod, Reason}}` → 201 `{ids, warnings}` (kapanışta `MaterialIds` ile birden fazla malzeme: her biri ayrı kayıt, hepsi ya da hiçbiri); `PUT …` · `{"changes": [{id, field, value}]}`; `DELETE …/{id}`; `POST …/{id}/invalidate` · `/validate` · `/restore` (Kapasite yönetimi'ndeki uçlarla aynı anlam).
- **Doğrulamalar (422, alan bazında):** tür; tedarikçi ve malzeme güncel ve aktif malzeme tedarikçisi kaydı olmalı ("Bu tedarikçinin bu malzeme için tanımlı kaydı yok."); üst limitte malzeme, limit (sıfırdan büyük) ve dönem zorunlu, sebep isteğe bağlı (iki türde de); kapanışta bitiş zorunlu; bitiş başlangıçtan önce olamaz; aynı tedarikçi, malzeme ve başlangıçla ikinci geçerli üst limit olamaz. Tür, tedarikçi ve malzeme kayıttan sonra değişmez.
- **Senaryo çakışması (K-191 madde 10; genel):** çözümleme, izleyen senaryonun kendi kaydı ile aynı sahip ve başlangıçlı Baz kaydını tek satır verir: senaryonun değeri, `Origin` Senaryo farkı, `BaseValues` Baz kaydının değerleri, `OverriddenFields` farklı alanlar; `restore` senaryonun kaydını siler (Baz'a döner). Kapasite yönetimi'nin Çalışma düzeni, Verimlilik ve Ek mesai limiti listelerinde de aynıdır.

### Malzeme blokajı (7.13, K-193; ekran 31 üçüncü sekme, fonksiyon 99)

Kurallar `app/materialholds/` ve ortak giriş altyapısındadır (`app/capacity/entries.py`; sahip: lokasyon ve malzeme). Çözümleme `app/params/resolve.py` (çakışma anahtarı yok: blokajlar birleşir).

- **Listeler** (liste sorgu sözleşmesiyle; `scenario_id`): `material-holds` (Kayıtlar: senaryonun çözümlenmiş kayıtları; alanlar Lokasyon · Malzeme · Malzeme adı · Tür · Başlangıç · Bitiş · Dönemi kapatma oranı (%) · Sebep · Kaynağı · Geçerli; anahtar alanlar `StoredId`, `OverriddenFields`, `BaseValues`, `LocationId`, `MaterialId`) ve `material-holds-validity` (Geçerlilik: malzeme × tedarik biçimi × plan dönemi; yalnız blokajlı günü olan dönemler; alanlar Lokasyon · Malzeme · Tedarik · Dönem · Dönem başı · Dönem sonu · Dönem takvim günü · Blokajlı gün · Oran (%) · Eşik (%) · Durum "Açık" ya da "Kapalı"; `SourceRowId` dönemi kapsayan ilk kayıt). Lokasyon kendi alanıdır, kodun solunda; İlişkili alanlar: Malzeme, Lokasyon.
- **Seçenekler:** `GET /api/model-constraints/material-holds/options` → `{materials: [{location_id, location, material_id, code, name, producible, purchasable}], types}`: güncel malzemeler; `producible` ve `purchasable` boş olabilir (bilinmiyor).
- **Yazma:** `POST /api/model-constraints/material-holds` · `{"values": {LocationId, MaterialId, HoldType, StartDate, EndDate, ClosePct, Reason}}` → 201 `{id, warnings}`; `PUT …` · `{"changes": [{id, field, value}]}`; `DELETE …/{id}`; `POST …/{id}/invalidate` · `/validate` · `/restore` (Kapasite yönetimi'ndeki uçlarla aynı anlam). Yetki fonksiyon 99.
- **Doğrulamalar (422, alan bazında):** malzeme güncel veride olmalı; tür üç değerden biri ve malzemenin tedarik biçimine uygun ("Bu malzeme üretilmiyor." / "Bu malzeme satın alınmıyor."; alan boşsa izin verilir); başlangıç ve oran zorunlu; oran 0'dan büyük, en çok 100; bitiş başlangıçtan önce olamaz. Lokasyon ve malzeme kayıttan sonra değişmez. Aynı malzeme ve başlangıçla ikinci kayıt serbesttir.
- **Dönem hesabı:** bir gün, türü o tedarik biçimini kapsayan geçerli kayıtlardan herhangi biri kapsıyorsa blokajlıdır; `Oran = blokajlı gün ÷ dönemin takvim günü`; `Eşik` döneme dokunan kayıtların en düşük oranı; `Oran ≥ Eşik` ise Kapalı. Motor arayüzü aynı hesabı okur (docs/09).
- **Durum:** uygulandı (7.13; sürüm 0.53.0, geçiş 0072, K-193; AllocationRule kaldırıldı).
- **İz:** `adm.FieldChange` (tablo `SupplierLimit`; kaynak "Model kısıtları") ve denetim izi.
- **Durum:** uygulandı (7.12; sürüm 0.52.0, geçiş 0070 ve 0071, K-191; A-47 kapandı).

### Öncelik yönetimi (7.14a, K-195; ekran 32, fonksiyon 25)

Kurallar `app/priorities/`'tedir: giriş, Baz + fark ve geçerli öncelik hesabı (tek SQL ifadesi; önbellek yok). Çözümleme `app/params/resolve.py` (`KEYS`: `Level`, `RecordId`; kayıt başına tek satır).

- **Listeler** (liste sorgu sözleşmesiyle; `scenario_id`): `priority-customers` ve `priority-projects` (ana verinin Müşteri ve Proje listelerinden türetilir: bütün alanlar ve İlişkili alanlar; ek alanlar Öncelik grubu · Kaynağı; `Priority` "ERP önceliği"), `priority-orders` (Satış siparişi listesinden; yalnız açık satırlar: `OpenQuantity > 0`; ek alanlar Öncelik grubu · Geçerli öncelik grubu · Öncelik kaynağı · Kaynağı), `priority-forecasts` (Tahmin listesinden; Geçerli öncelik grubu · Öncelik kaynağı; kartlarda, salt okunur). Anahtar alanlar `StoredId`, `OverriddenFields`, `BaseValues`, `CanRestore`. İşlem verisi'nin `transaction-sales-order` ve `transaction-forecast` listelerinde de `EffectivePriorityGroup` ve `PrioritySource` (kapalı gelir; seçili senaryoya göre: bu iki liste artık senaryo listesidir).
- **Yazma:** `PUT /api/priorities/{level}` (`customers` · `projects` · `orders`) · `{"changes": [{id, field: "PriorityGroup", value}]}` → `{saved}` (hepsi ya da hiçbiri; değer 1–5 ya da boş); `POST /api/priorities/{level}/{id}/restore` (senaryo farkını kaldır).
- **Doğrulamalar (422, hücre bazında):** "1 ile 5 arasında tam sayı olmalı."; kayıt güncel veride olmalı; yalnız Öncelik grubu düzenlenir.
- **Geçmiş:** `adm.FieldChange` (`TableName` DemandPriority; kayıt anahtarı "<düzey>:<kimlik>", Baz dışındaki senaryoda "<düzey>:<kimlik>@<senaryo>"; kaynak "Öncelik yönetimi").
- **Veri kalitesi:** `SC.PRIORITY_RANGE` (Müşteri, Proje, Sipariş satırı): ERP önceliği 1–5 dışında.
- **Durum:** uygulandı (7.14a; sürüm 0.56.0, geçiş 0074; K-195).

## Senaryolar (ekran 07, fonksiyon 27, 28; K-177)

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `scenarios` listesi (`/api/scenarios/columns · query · …`) | 27 okuma | Gece sırası, Senaryo, Model, Baz'ı izler, Gece çalışsın, Süre bütçesi (sn), Son çalışma, Aktif; satırda `IsBase`, `IsActive`, `LastRunStatus` |
| `GET /api/scenarios/options` | 82 okuma | Bağlam çubuğunun listesi: aktif senaryolar (`id`, `name`, `is_base`), Baz başta |
| `GET /api/scenarios/current` | 82 okuma | Kullanıcının senaryosu (`id`, `name`, `is_base`, `is_active`): `scenario_id` verilirse o (pasif de olabilir), yoksa hatırlanan, o da geçersizse Baz |
| `PUT /api/scenarios/current` | 82 okuma | `{"id"}`: seçim kullanıcı bazında hatırlanır; denetim izine yazılmaz |
| `PUT /api/scenarios/nightly` | 28 yazma | `{"rows": [{"id", "runs_nightly"}]}` listedeki sırasıyla: gece çalışanların sırası 1'den yazılır; pasif senaryo gece çalıştırılamaz (422) |
| `POST /api/scenarios` | 27 yazma, Admin ve üstü | `{"name", "source_id", "follows_base"}`: var olan senaryodan kopya |
| `PUT /api/scenarios/{id}` | 27 yazma, Admin ve üstü | `{"name"}`: yeniden adlandır |
| `POST /api/scenarios/{id}/deactivate · activate · detach` | 27 yazma, Admin ve üstü | Pasif yap, aktif yap, Baz'dan ayır (geri alınamaz) |
| `GET /api/scenarios/{id}/delete-info` | 27 yazma, Admin ve üstü | Silme onayının bilgisi: `plan_versions`, `deletable`, `reason` |
| `DELETE /api/scenarios/{id}` | 27 yazma, Admin ve üstü | Parametreleri ve plan versiyonlarıyla siler; yayınlanmış planı varsa 422 `scenario_published` |

- **İşlem bazında yetki:** yönetim işlemleri fonksiyon 27 yazma yetkisine ek olarak serviste Admin ve üstüne sınırlıdır (Key user 403; yeni fonksiyon numarası yok).
- **Senaryoya bağlı uçlar** (`/api/parameters…`) senaryoyu `scenario_id` sorgu parametresiyle alır; verilmezse kullanıcının senaryosu. Baz'da yasak işlem 422 `base_scenario`, olmayan senaryo 404 `scenario_not_found`.
- **Denetim izi ve iş listeleri:** `audit-log` listesinde `ScenarioName` ("Senaryo"); `job-queue` ve `job-runs` listelerinde `ScenarioName`, `/api/jobs` ve WebSocket iş mesajında `scenario_name` (plan hesabı işlerinde dolu).

## Zamanlanmış işler (ekran 25, fonksiyon 92, K-163, K-164)

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| Ortak liste `flows` | 92 okuma (System owner, Admin) | Liste: Zamanlanmış iş, Zaman, Veri çekimi, Veri aktarımı, Temizlik, Sıradaki (`NextRunAt`), Son çalışma (durum, zaman, neden), Aktif |
| `GET /api/flows` | 92 okuma | Tanımlar (pencere için), `options` (tablolar ve yöntemleri, aktarım grupları; Ana veri kümesi dahil), `settings` ve `limits` (iki bekleme süresi), `running`, `can_edit` |
| `PUT /api/flows/settings` | 92 yazma (System owner) | `FlowWaitMinutes`, `FlowRefreshWaitMinutes` (5–720); yalnız değişenler, iz Sistem ayarlarıyla aynı |
| `POST /api/flows` · `PUT /api/flows/{id}` | 92 yazma (System owner) | Tanım. 422 doğrulama (ad, saat SS:DD, en az bir gün, Kısmi'de en az bir grup, Seçili'de en az bir SQL tablosu); 409 `flow_conflict` (aynı gün ve saatte başka aktif zamanlanmış iş, adıyla). İz "Zamanlanmış iş tanımlandı" / "Zamanlanmış iş değiştirildi" |
| `POST /api/flows/{id}/run` | 92 yazma (System owner) | Şimdi çalıştır: çalıştırma "Bekliyor" olarak yazılır, zamanlayıcı aynı kurallarla başlatır; 409 `flow_running`. İz "Zamanlanmış iş elle başlatıldı" |
| Ortak liste `flow-runs` | 92 okuma | Geçmiş: Başlama, Bitiş, Tetik (elle başlatanın adıyla), Durum, Adım, Neden, Veri; arayüz seçilen işi sabit filtreyle verir |
| `GET /api/flows/status` | 01 okuma (Key user ve üstü) | `running` (ad, başlama, ipucu metni) ve `alerts` (zamanlanmış iş başına son çalıştırma Durdu ya da Başlamadı ve kullanıcı kapatmadıysa); bağlam çubuğu ve ana sayfa okur |
| `POST /api/flows/runs/{id}/dismiss` | 01 okuma | Kullanıcı çipi kapatır |

Zamanlanmış iş sürerken çekim, Excel yükleme ve devam, tam ve kısmi aktarım, ham veri temizliği, veri kuralı kaydetme ve yeniden uygulama, validasyon kuralı ve eşik kaydetme, Entegrasyon tablo ayarları 409 `flow_running` ("Zamanlanmış iş sürüyor: <ad> (başlama 02:00)"). Tam ve kısmi aktarımın plan cevabında tablo başına `failed_rules` (çalışmayan veri kuralı sayısı).

## Excel şablonu (ekran 02, fonksiyon 02, K-110)

| Uç nokta | Cevap |
|---|---|
| Ortak liste `data-entities` | `Name`, `EntityClass`, `Description`, `Version`, `FieldCount`, `RequiredCount`, `LastLoadAt` (Alındı, Doğrulandı ya da Yüklendi partinin en yeni zamanı), `CatalogOrder`, `Entity` (varsayılan gizli); `LastTransferAt` ve `LastTransferType` (tablonun yazıldığı son aktarım; yazılmadığı aktarım ve sentetik yükleme sayılmaz), `HasNewData` (son aktarımdan sonra veriye alınmış yükleme; K-158). Şablon bilgisi alanları varsayılan gizli. 25 tablo; kaynak docs/03 kataloğu, etiketli ek alanlar `FieldDefinition`'dan sayılır |
| `GET /api/templates/{entity}/info` | `entity`, `name`, `version`, `file_name`, `field_count`, `required` (etiketler). Bilinmiyorsa 404 `entity_not_found` |
| `GET /api/templates/{entity}` | xlsx; `smartchain_<kısa ad>_v<sürüm>.xlsx`. İz "Şablon indirme" aynı işlemde; yazılamazsa dosya yok, 503 `audit_failed` |

Hepsi fonksiyon 02 okuma: System owner, Admin, Key user; End user 403. Üretici `app/integration/template.py` veritabanı bilmez; etiketleri servis verir, kirli Excel (docs/11) veri setinden alır.

## WebSocket mesajları (fonksiyon 48)

API, `adm.Job`'u `UpdatedAt` ile izler ve değişen işi sahibinin bağlantılarına iter (K-69). Sıradaki işlerin sırası değişince onlara da mesaj gider. Ara durumlar izleme aralığında birleşebilir; istemci her mesajı işin son hali olarak alır.

```json
{"type": "hello", "user_id": 3}
{"type": "job", "job": {"id": 61, "job_type": "Çalışma", "channel": "Hesaplama", "status": "Çalışıyor",
 "progress": "Çözülüyor", "queue_position": null, "attempt": 1, "is_stale": false, "...": "GET /api/jobs/{id} ile aynı alanlar"}}
{"type": "pong"}
{"type": "health"}
```

İstemci `ping` metni gönderirse `pong` döner (bağlantı denetimi; oturumu uzatmaz).

Bağlantı oturumla açılır (çerez; `Origin` denetimi K-97). Oturum biterse (çıkış, zaman aşımı, şifre değişince diğer oturumlar) API soketi 4401 koduyla kapatır; arayüz yeniden bağlanmaz, oturumu denetler. Zaman aşımı API'nin iş izleyicisinde 30 sn'de bir taranır.

Geliştirme demosu: API açıkken `python scripts/job_demo.py --url ws://127.0.0.1:8000/api/ws`; demo kullanıcısı adına iş ekler, sahte işçi gibi çalıştırır ve gelen bildirimleri yazdırır. Demo kullanıcısının şifresi yoktur (arayüzden giremez); script WebSocket için oturumu veritabanında kendisi açar.
