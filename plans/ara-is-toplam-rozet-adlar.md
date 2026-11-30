# Ara iş (8.1'den sonra) · Toplam satırı · Koşullu biçimde Hücre / Rozet · Arz → Tedarik · Kısa hareket türleri

> **Durum:** kapandı (30.11.2026; sürüm 0.69.0, geçiş 0088). Plan onaylandı, açık noktalar cevaplandı (Cavide, 30.11.2026); tek demoda 16/16 onaylandı.
> Numaralar: K-210 Toplam satırı, K-211 Hücre / Rozet, K-212 ad düzeltmeleri (Arz → Tedarik, kısa hareket türleri). Geçiş 0088 (yalnız 3 ve 4).
> Sürüm 0.69.0. Dört parça tek demoda; commit parça başına, her commit öncesi tam zincir. Kapanış ("uygulandı") demo onayından sonra.

## Bağlam

- **Toplam satırı:** tablolarda gruplamadan bağımsız bir genel toplam yok. Sunucu gruplu sorguda kök toplamı zaten hesaplıyor (`lists/groups.py`, `build_tree`) ama ekrana ve Excel'e taşınmıyor.
- **Rozet:** koşullu biçim bugün hücrenin tamamını boyuyor; yoğun tablolarda yalnız değeri boyamak (rozet) okunurluğu artırır.
- **Arz → Tedarik:** ürünün geri kalanı "Tedarik planı", "Tedarik türü" diyor; pegging ve Pegging parametreleri "Arz" diyor. Dil birliği.
- **Kısa hareket türleri:** "Üretim siparişi ihtiyacı" ve "Üretim planı ihtiyacı" uzun ve tekrarlı; ana hareket "Üretim ihtiyacı" zaten ihtiyaç olduğunu söylüyor.

---

## 1 · Toplam satırı (K-210)

### Ne olur

- Tablonun ⚙ menüsünde onay işaretli **"Toplam satırı göster"**: Çoklu seçim ve Pivot görünümü öğelerinin yanında. Açık olması görünümle saklanır (`view.totals`); "değişti" işareti çıkar.
- Satır tablonun altında yapışkan durur (`<tfoot>`, `position: sticky; bottom: 0`). Sabit kolonlar ve satır menüsü kolonu başlıktaki gibi yerinde kalır.
- **Yöntem (S-1 B):** kolonda seçilmiş ara toplam yöntemi varsa o, yoksa alan tanımındaki varsayılan; grup satırıyla aynı kural (`viewState.aggregateOf`).
  - Metin, tarih, evet/hayır alanları ve yöntemi "Yok" olan alanlar boş kalır.
  - Toplanamayan karışık birimde "—" yazar, ipucu gruplamadakiyle aynı.
- Toplam **süzgeçten geçen bütün satırları** kapsar; hesap sunucuda yapılır, yalnız ekrandaki satırlar değil. Grafik seçimi (K-179) varsa o da hesaba girer.
- Baştaki toplamsız kolonlarda etiket yazar: "Toplam · 1.234 satır" (grup satırının etiketiyle aynı düzen).
- **Gruplu görünümde (S-3 A)** görünür; değerler gruplu cevabın kökünden gelir, ek istek yok.
- **Hiç satır yokken (S-5 A)** gizli.
- Pivot değişmez (kendi toplamları var). Pivot ve Gantt açıkken tablo gizli olduğu için toplam satırı da görünmez.

### Sunucu

- **S-2 A:** yeni `POST /api/<liste>/totals`.
  - Gövde: `fields`, `aggregates`, `filters`, `chart_selection`, `scenario_id`.
  - Dönüş: `{count, aggregates, mixed_units, unit_decimals}`.
  - Yeniden kullanılanlar:
    - `services/lists._builder`: satır kapsamı, dönem tablosu, plan listesi, ilişkili alanlar;
    - `Builder.aggregate_specs` ve `groups_query`: gruplama alanı olmadan, birim kırılımı yalnız karışık birim için;
    - `lists/groups.build_tree` kök düğümü.
  - `/groups`'a dokunulmaz.
- **Görünüm:** `ViewDefinition.totals: bool | None`. `views._clean` anahtarı taşır (bugün bilinmeyen anahtarı atıyor); kayıtta yalnız açıksa yazılır.
- **Excel (S-4 A):** toplam satırı açıkken son veri satırından sonra kalın "Toplam" satırı yazılır (`writer` sırayla yazar); Bilgi sayfasında "Toplam satırı: Evet".

### Ön yüz

- `viewState.ts`: `TableState.totals`; `fromDefinition`, `toDefinition` ve `normalize` güncellenir.
- `ViewBar.tsx`: `totals?: {on, toggle}`, pivot öğesinin kalıbıyla.
- `DataTable.tsx`:
  - Düz görünümde toplam isteği `useListQuery`'nin veri anahtarına (`dataKeyOf`) ve `requestAggregates`'e bağlıdır. Süzgeç, alan ya da seçim değişince yenilenir; kural değişince yenilenmez.
  - Gruplu görünümde değerler kökten okunur.
  - Hücreler grup satırındaki `aggCell` ve `formatAggregate` ile çizilir.
  - Çoklu seçimde baştaki seçim kolonu için boş hücre konur.
- **CSS (S-6 A):** `tfoot` yapışkanlığı ve z-index'ler eklenir. `components.css`'teki kopya blok (HEAD'den beri aynı kural takımı iki kez) bu işte temizlenir.

### Testler

- **Sunucu:**
  - toplam ucu her yöntemde veritabanıyla aynı (`test_lists_groups` kalıbı);
  - süzgeç ve satır kapsamı, karışık birim;
  - dönem tablosu (İlk · Son → boş), plan listesi;
  - görünümle saklanma; Excel'de toplam satırı.
- **Ön yüz:** ⚙ menüsü, yapışkan satır, düz ve gruplu görünüm, "değişti" işareti, Excel isteği.

---

## 2 · Koşullu biçimde boyama: Hücre · Rozet (K-211)

### Ne olur

- Kural penceresinin biçim bölümünde **"Boyama: Hücre · Rozet"** seçimi; varsayılan Hücre.
  - **Hücre:** bugünkü gibi hücrenin tamamı boyanır.
  - **Rozet:** yalnız değer, yuvarlak köşeli küçük etiket olarak boyanır.
    - Zemin rozetin zeminidir; yazı rengi seçilmediyse zemine göre okunur renk kullanılır.
    - Kalın rozetin içindedir; ikon rozetin dışında, değerin yanında durur.
- **S-7 A:** Rozet yalnız Zemin seçiliyken seçilebilir.
- Rozet tablo, dönem tablosu ve pivot kurallarında; kural listesindeki örnekte ve penceredeki önizlemede de görünür.
- **Pivot satır biçimi (S-9 A):** yalnız Hücre; rozet yalnız koşullu kurallarda.
- Gantt'ın renk kuralları kutuyu boyar; bu seçenek orada yok.

### Model ve yerler

- `RuleFormat.paint: "badge" | null`. Boş Hücre demektir; eski kurallar değişmeden okunur. "En az bir biçim" kuralına sayılmaz.
- Pydantic bilinmeyen alanı sessizce attığı için alan sunucu modeline de eklenir.
- **Ön yüz:**
  - `table/types.ts`;
  - `rules.ts`: `PROPS`'a eklenir (üstteki kural kazanır); `formatStyle` hücre ve rozet parçasına ayrılır;
  - `RuleIcon.tsx` `RuledValue`: rozet sarmalayıcısı;
  - `DataTable` `DataRow`;
  - `PivotGrid.cell`: değer bugün çıplak metin, sarmalanır;
  - `RuleDialog`: seçim ve önizleme; `save()` alanı taşımalı;
  - `RulesPanel` ve `PivotPanel` örnekleri.
- **CSS:** `.sc-tag`'in kalıbından `.sc-rule-badge`. Renk satır içi stilden gelir, renk sabiti yok; `max-width: 100%`, sığmazsa kesilir.
- **Excel (S-8 A):** rozet hücre olarak boyanır (`export/formats.rule_format`); Bilgi satırında "rozet → hücre" yazar (`export/describe.py`).

### Testler

- Ön yüz: `rules.test.ts`, `Rules.test.tsx`, `Pivot.test.tsx`.
- Sunucu: `test_rules_api.py` (görünümle saklanma, Excel), `test_pivot_calc_api.py`.

---

## 3 · Arz → Tedarik (K-212)

### Ne değişir

**Kapsam (S-10 B).**
- **Pegging alan etiketleri** (docs/02 Pegging, 9 alan):

  | Eski | Yeni |
  |---|---|
  | Arz | Tedarik |
  | Arz ana hareketi | Tedarik ana hareketi |
  | Arz hareket türü | Tedarik hareket türü |
  | Arz no | Tedarik no |
  | Arz başlangıcı | Tedarik başlangıcı |
  | Arz bitişi | Tedarik bitişi |
  | Arz hareket tarihi | Tedarik hareket tarihi |
  | Arz alokasyon seviyesi | Tedarik alokasyon seviyesi |
  | Arz alokasyon anahtarı | Tedarik alokasyon anahtarı |

  Açıklamalar da değişir ("Arz hareketinin …" → "Tedarik hareketinin …").
- **Parametreler › Pegging:** liste adı "Arz sırası" → "Tedarik sırası"; ölçüt "Arz tarihi" → "Tedarik tarihi".
- **Ekranda görünen öteki "arz" etiketleri:**
  - Parametreler'de "Açık arzın tarihi" ve "Tarihi geçmiş açık arz";
  - Stok, Üretim siparişi ve Satın alma siparişi satırlarında Alokasyon anahtarı açıklaması ("Arzın …").
- **Sentetik özet ve denetim:** başlıklar "Arz türü / Arz anahtarı" (`data/synthetic/plan.py`); tutarlılık denetiminin adı "Arz" (`planning/checks.py`); OpenAPI özeti.
- **İhtiyaç tarafı aynı kalır.**
- **Saklanan değerler** (`param.PeggingCriterion`): `Side` 'Arz' → 'Tedarik' ve `Criterion` 'Arz tarihi' → 'Tedarik tarihi'.
  - Bunlar veri olduğu için geçişle güncellenir (0082 örneği).
  - Yapılmazsa `pegging._complete` eski adı tanımaz ve kullanıcının sırası sessizce varsayılana döner.
  - `app/params/pegging.py`: `SUPPLY = "Tedarik"` ve ölçüt adı.
- **Değişmeyenler:** docs'taki düz anlatım ("arz–talep bağı", "Arz ve stok" bölüm başlıkları) kendi adımında ele alınır. Eski karar satırları, eski geçişler ve denetim izindeki eski "Arz sırası" kayıtları geçmiştir.
- **İngilizce alan adları değişmez (S-11 A):** `SupplyMainMovement`, `SupplyMovementType` … üründe "Supply" zaten Tedarik demek (`PlannedSupply` = Tedarik planı, `DefaultSupplyType` = Tedarik türü).

---

## 4 · Kısa hareket türleri (K-212)

### Ne değişir

- Hareket türü değerleri:
  - "Üretim siparişi ihtiyacı" → **"Üretim siparişi"**;
  - "Üretim planı ihtiyacı" → **"Üretim planı"**.
- Ana hareket "Üretim ihtiyacı" aynı kalır.
- Kapsam: Malzeme hareketleri (`MaterialTransaction.MovementType`), Pegging (`DemandMovementType`, `SupplyMovementType`) ve Pegging parametrelerindeki ihtiyaç ölçütleri.

### Tür adı tek başına tekil değil

"Üretim siparişi" ve "Üretim planı" hem Üretim (+) hem Üretim ihtiyacı (−) altında yer alır. Giriş ile ihtiyaç Ana hareketten ve miktarın işaretinden (Yön) ayrılır.

- **`app/planning/movements.py`:** `MAIN_OF` tür adından ana harekete gidiyor ve `assert len(MAIN_OF) == len(TYPES)` içe aktarmada düşer. Anahtar (ana hareket, tür) olur.
- **Türü sabit yazan yerler:** `data/synthetic/plan.py` (`kind = "Üretim planı ihtiyacı"` …) ve `planning/derive.py` (sayım anahtarları ve açıklamalar).
- **Testler:**
  - `tests/test_plan_derive.py` hareketleri yalnız türe göre eşliyor; yön ya da ana hareket eklenir.
  - `tests/test_plan_tables.py` değer listesini katalogla karşılaştırıyor; karşılaştırma (ana hareket, tür) çiftine geçer.
- **Değişmesi gerekmeyenler:** `engine/writer.py` yöne göre eşliyor; `planning/checks.py` yön ve ana hareketi kullanıyor; ön yüzde tür mantığı yok.
- **docs/02 "No:" kuralı** tür adıyla yazılmış ("Üretim planı ve Satın alma planı: tedarik planı no"); ana hareketle yeniden yazılır. docs/02, 06, 09 ve `db/models.py`'deki değer listeleri de güncellenir.
- **Parametreler › Pegging:** İhtiyaç sırasında "Üretim siparişi" ve "Üretim planı" görünür; aynı adlar Tedarik sırasında da var. Listeler ayrı olduğu için karışmaz; kod tarafa göre çalışıyor.

### Mevcut veri (S-12 A)

- Geçiş 0088 şunları günceller (ana hareketiyle süzülerek):
  - `PeggingCriterion`'daki ihtiyaç ölçütleri;
  - plan çıktıları: `MaterialTransaction.MovementType`, `Pegging.DemandMovementType` / `SupplyMovementType`.
- Ad değişikliği anlamı değiştirmez; K-70 (yayınlanmış planın değişmezliği) içeriği korur.
- Fikstür dosyası (`plan_fixture.json`) aynı değişiklikle düzenlenir; `generated_on` korunur, bayatlık testi geçer.

### Geçiş 0088 (3 ve 4)

- Kolon açıklamaları (`alter_column comment`) ve tablo açıklamaları (`sp_updateextendedproperty`); 0082 kalıbı.
- Veri sözlüğü eşitlemesi (`dictionary.sync`).
- `PeggingCriterion` ve plan çıktısı güncellemeleri.
- Geri alış eski hâle döner.
- `tests/test_migrations.py`'ye 0088 testi eklenir.

---

## Açık noktaların cevapları (Cavide, 30.11.2026)

| No | Soru | Cevap |
|---|---|---|
| S-1 | Toplam satırının yöntemi | **B:** kolonda seçilmiş ara toplam yöntemi varsa o, yoksa alan tanımındaki varsayılan (grup satırıyla aynı kural) |
| S-2 | Sunucu yolu | **A:** yeni `POST /<liste>/totals`; `/groups`'a dokunulmaz |
| S-3 | Gruplu görünümde | **A:** görünür, gruplu cevabın kökünden |
| S-4 | Excel | **A:** açıkken son veri satırından sonra kalın "Toplam" satırı; Bilgi sayfasında "Toplam satırı: Evet" |
| S-5 | Hiç satır yokken | **A:** gizli |
| S-6 | `components.css`'teki kopya blok | **A:** bu işte temizlenir |
| S-7 | Rozet ve zemin | **A:** Rozet yalnız Zemin seçiliyken seçilebilir |
| S-8 | Rozet Excel'de | **A:** hücre olarak boyanır; Bilgi satırında "rozet → hücre" |
| S-9 | Pivot satır biçimi | **A:** yalnız Hücre |
| S-10 | Arz → Tedarik kapsamı | **B:** pegging alanları ve Parametreler › Pegging + ekranda görünen öteki "arz" etiketleri; docs'taki düz anlatım kendi adımında |
| S-11 | İngilizce alan adları | **A:** değişmez |
| S-12 | Mevcut plan verisi | **A:** geçiş 0088 plan çıktılarındaki hareket türlerini de günceller (ana hareketiyle süzülerek); fikstür dosyası aynı değişiklikle düzenlenir |
| S-13 | Parça sırası ve commit | **A:** dört parça tek demo, parça başına commit, her biri tam zincirle |

## Demo adımları

| # | Ne yapılır | Ne görülmeli |
|---|---|---|
| 1 | Bir tabloda ⚙ › Toplam satırı göster | Altta yapışkan satır; sayı alanları kendi yöntemiyle; metin boş; "Toplam · N satır"; "değişti" |
| 2 | Süzgeç ekleyin, kaydırın | Toplam süzülen bütün satırları kapsar; kaydırmayla değişmez |
| 3 | Bir kolonda ara toplamı Ortalama yapın; gruplayın | Toplam satırı o kolonda ortalama; gruplu görünümde toplam satırı kalır |
| 4 | Kaydet → yeniden aç; Excel'e aktar | Toplam satırı geri gelir; Excel'de son satır "Toplam", Bilgi'de "Toplam satırı: Evet" |
| 5 | Kural penceresi › Boyama: Rozet (önce Zemin seçin) | Önizleme ve hücrede rozet; ikon rozetin dışında; zemin yokken Rozet seçilemez |
| 6 | Pivot değerinde rozet kuralı | Pivot hücresinde rozet; satır biçiminde Rozet seçeneği yok |
| 7 | Parametreler › Pegging | "Tedarik sırası"; ölçüt "Tedarik tarihi"; kayıtlı sıra korunmuş |
| 8 | Malzeme hareketleri ve Pegging alanları | "Tedarik …" etiketleri; tür "Üretim siparişi" ve "Üretim planı"; ihtiyaç satırı Ana hareket "Üretim ihtiyacı" ve eksi miktarla |

## Etkilenen docs

- docs/00: K-210, K-211, K-212.
- docs/02: Pegging, PeggingCriterion, Stok / Üretim siparişi / Satın alma siparişi Alokasyon anahtarı açıklaması, MaterialTransaction değerleri ve "No:" kuralı. Ardından `db/generate.py` ile docs/07 ve `db/models.py` üretilir.
- docs/04: U-24 (rozet).
- docs/08: toplam ucu, `view.totals`, `RuleFormat.paint`, Excel.
- docs/12: tablo standardı (toplam satırı), koşullu biçim (rozet).
- docs/05, docs/06 (K-201 ölçüt listesi), docs/09 (hareket türleri).
- GELISTIRME: ara iş satırı.

## Doğrulama

- Her commit öncesi tam zincir: build → pytest → npm test → tsc.
- Geçiş testi (0088); fikstür bayatlık testi; tutarlılık denetimleri.
- Görsel kontrol (Smartchain_test):
  - toplam satırı: düz, gruplu, sabit kolon, çoklu seçim;
  - rozet: tablo, pivot, pencere;
  - Pegging parametreleri ve alan etiketleri.
- Geliştirme veritabanında `alembic -c db/alembic.ini upgrade head` sizde.
