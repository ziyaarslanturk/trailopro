# Trailopro veri botu

`data/XX.json` ülke dosyalarındaki kamp noktalarını OpenStreetMap verisiyle düzeltir.

## Kurulum
1. Bu klasörün içeriğini (`bot/`, `.github/`, `tests/`, `README.md`) depoya `main` dalına ekleyin.
2. GitHub → Settings → Actions → General → **Workflow permissions: Read and write**.
3. Depo **public** olmalı (private depoda aylık ücretsiz Actions dakikası 6 saatte biter).
4. İlk deneme: Actions → *fix-data* → Run workflow → `branch=data-fix`, `only=TR`.
   `data-fix` dalında `data/TR.json` ve `bot-state/STATUS.md` değişir; uygulamanız etkilenmez.
5. Sonuç iyiyse: Run workflow → `branch=main`, `only` boş. Bot bundan sonra kendini yeniden başlatır.

Bot çalışırken `data/*.json` dosyalarını elle düzenlemeyin (birleştirme çakışması olur).

## Ne yapar
- Boş / `1 tent` / `Camp 2` gibi isimleri siler. 100 m içinde adlı kamp/karavan tesisi varsa onun adı,
  yoksa en yakın en küçük yerleşim (mahalle/köy) adı + "Kamp Alanı" (5 dilde). Aynı yerleşimde
  birden çok varsa yakın tepe/plaj/burun adı, o da yetmezse yön, son çare sıra numarası eklenir.
- `nearby` listesini kampın gerçek koordinatından yeniden hesaplar: WC, içme suyu, ibadethane,
  market, akaryakıt, eczane, hastane, klinik, polis/jandarma, en yakın yerleşim, kasaba/şehir, plaj, tepe,
  görülecek yerler (viewpoint, attraction, müze, ören/kale/anıt; sadece adı OSM'de olanlar).
  Her öğede gerçek `lat/lng` vardır; koordinatsız (0,0) öğe yazılmaz.
- Cami/mescit ve akaryakıt istasyonları WC olarak listelenir. OSM'de `toilets=yes` yazıyorsa
  `conf` alanı yoktur, yazmıyorsa `"conf":"assumed"` eklenir (uygulama isterse ayırt edebilir).
  `toilets=no` olanlar listelenmez.
- Mesafe kuş uçuşudur (`km`), yol mesafesi değildir.
- `notes` içindeki YAKIN ÇEVRE satırı 5 dilde yeniden yazılır; üst üste birikmiş eski bloklar temizlenir;
  `details.nearbyFacilities` yeniden üretilir.
- Uygulamanın okumadığı alanlar silinir: `details` (içindeki `nearbyFacilities` uygulamada lat=0,lng=0,km=0 SAHTE yakın yer üretiyordu),
  `zengin`, `notes_5lang`, `notes.note_i18n`, `nearbyJson`; `description_i18n.tr` varsa `notes.description` kopyası da silinir.
  `facility_dist` alanı (en yakın WC / içme suyu, metre) eklenir; uygulama bunu metin ayrıştırmasına tercih eder.
  Dosya sıkıştırılmış (minified) yazılır; 95 MB'ı aşarsa sadece `.gz` yazılır (uygulama `.gz`'yi `.json`'a tercih eder).

## Ayarlar (bot/config.py veya ortam değişkeni)
| Ayar | Anlamı |
|---|---|
| `NOTES_MODE` | `i18n_only` (varsayılan: `notes.description_i18n` kalır, `notes_5lang` silinir) / `notes_5lang_only` / `both`. |
| `REFRESH_DAYS` | Biten ülke kaç gün sonra yeniden taransın (60) |
| `RUN_BUDGET_MIN` | Bir turun süresi (340 dk; GitHub sınırı 360) |

## Dayanıklılık (v2)
- **Ara commit:** İşlem sürerken `CKPT_MIN` (45 dk) aralıkla veri + durum commit edilir; iş iptal olsa/çökse ilerleme kaybolmaz.
- **İptal sinyali:** GitHub'da "Cancel workflow" denirse bot veriyi kaydedip commit eder.
- **Overpass kesintisi:** Tüm sunucular erişilemezse bot karoyu hatalı saymaz, bekleyip (5/10/15/20 dk) yeniden dener; düzelmezse turu erken bitirir, cron 6 saat sonra devam eder.
- **Takılma yok:** Sorgu zaman aşımı 90 sn; aşılırsa bölge 4'e bölünür. 6 Overpass sunucusu kullanılır.
- Hata mesajı artık kesilmeden, hangi sunucunun hangi hatayı verdiğiyle yazılır.

## Hız
- 3 paralel Overpass isteği (3 farklı sunucu); biri yanıt vermezse/yavaşsa otomatik bırakılır, diğerine geçilir.
- İstekler, kayıtlar işlenirken arka planda sürer; bekleme yok.
- Bir tur 335 dk sürer, bitince kendini hemen yeniden başlatır; iş kalmadıysa durur, 6 saatte bir uyanır.
- Bir bölge 3 kez hata verirse ertelenir, ülke bitirilir, o kayıtlar 3 gün sonra yeniden denenir.

## Testler (ağ gerekmez)
```
python tests/test_offline.py /yol/TR.json 2104
python tests/test_robust.py  /yol/TR.json
python tests/test_overpass_compact.py
```
Gerçek Overpass ile ilk doğrulama için Actions'ta `branch=data-fix`, `only=TR` çalıştırın.

## Yeni kamp botu (yeni-kamp-bot)
Sunucu, yönetici onayından sonra `yeni-kamp/<ÜLKE>_<id>.json` yazar (`{"op":"upsert","spot":{...}}`). Bu klasörü **ayrı bir bot** işler (`python -m bot.yenibot`,
iş akışı `.github/workflows/yeni-kamp-bot.yml`). Eski veri botuyla aynı zenginleştirmeyi yapar, farkı yalnız kullanıcı kamplarında çalışmasıdır:
1. Kampın hangi **ülke sınırı** içinde olduğu OSM sınırlarından bulunur: önce Nominatim reverse (hafif, 1 istek/sn), olmazsa Overpass `is_in` (ISO3166-1). Beyan edilen `countryCode` yalnız sınır hiç bulunamazsa (deniz kıyısı) kullanılır.
2. Kayıt ülke dosyasındaki standart biçime çevrilip `data/XX.json` içine eklenir (aynı id varsa güncellenir): `latitude/longitude`, 5 dilli `name` + `name_local` + `nameJson`,
   `notes.description_i18n`, `category_ids`, `country_code`.
3. Eski botla aynı zenginleştirme: `nearby` (yakın yerler), YAKIN ÇEVRE notu (5 dil), `facility_dist`, `data_quality`; adı genelse yerleşim adından yeni ad.
4. İşlenen dosya `yeni-kamp/` klasöründen silinir, commit edilir.

Döngü: dosya varsa işler ve **hemen** tekrar bakar; yoksa 15 dk (`POLL_S`) bekler. Klasör yok ya da boşsa hata vermez. Süre dolunca (335 dk) iş akışı kendini yeniden başlatır.
Ülke dosyası bulunmayan, koordinatı geçersiz ya da `upsert` dışındaki dosyalar klasörde kalır. Overpass erişilemezse dosya kalır, 15 dk sonra yeniden denenir.
Kullanıcının yazdığı ad/not çevrilmez, 5 dile de aynen yazılır.

**İki bot aynı ülke dosyasını değiştirirse:** ülke dosyaları tek satır JSON olduğu için git bunları birleştiremez. `bot/gitsync.py` push reddedilince devreye girer:
kendi sürümünü esas alır, uzaktaki yeni kayıtları (id'ye göre) ekler ve tek commit atar. Eski botun `commit_push`'u bu yüzden güncellendi.
Testler: `python tests/test_yenibot.py`


## Sürüm 3 değişiklikleri
- **Yeni kamp botu üç iş türünü işler** (`yeni-kamp/`): `upsert` (yeni/değişen kamp, OSM ile zenginleştirilir), `delete` (kamp ülke
  dosyasından silinir; kimlikteki `TR:` öneki ya da koordinattan ülke bulunur; zaten yoksa iş kapanır) ve `poi` (onaylı yakın yer).
  Önceden yalnız `upsert` işleniyordu, `delete`/`poi` dosyaları sessizce birikiyordu. Tanınmayan/bozuk dosya klasörde kalır.
- **Onaylı yakın yerler**: `poi` işi `onayli-poi/<ÜLKE>.json` dosyasına yazılır (haritada okunacak düz liste: id, type, sub, name,
  lat, lng, campId) ve yarıçap içindeki TÜM kampların `nearby` listesine eklenir (tür başına en çok 3, aynı yer tekrar edilmez).
  Sonraki OSM taramalarında da havuza katılır, silinmez.
- **Cami asla WC değildir**: OSM sınıflandırmasında cami artık TOILET üretmez; "Cami WC" kayıtları silinir, "Cami/Mescit" adı "Cami" olur.
- **Türkçe etiket**: ad yoksa ya da ham tür sözcüğüyse (settlement, worship, sight, peak...) Türkçe tür etiketi yazılır;
  her `nearby` öğesine `label` (Türkçe tür etiketi) eklendi.
- **Çevrimdışı temizlik** (`bot/cleanup.py`): fix-data her ülkeye bir kez, ağ kullanmadan uygular (TR önce); `bot-state/global.json`
  içinde `clean` ile izlenir. `CLEAN_V` artarsa yeniden uygulanır.
- **Hız**: kural sürümü 3 → tarama TR'den başlar (`PRIORITY`). Overpass istekleri sunucular arasında eşit dağıtılır
  (sunucu başına en çok `ENDPOINT_SLOTS=2`), `WORKERS=10`, 429/504 yasakları kısa tutuldu, seyrek komşu karolar tek sorguda birleşir
  (`MERGE_SPAN_DEG`, `MERGE_MAX_RECS`).

## IPv4 zorlaması ve ağsız ülke yedeği
- `bot/__init__.py`: GitHub Actions'ta IPv6 çıkışı olmadığı için ("Network is unreachable") tüm istekler IPv4'e zorlanır.
- `bot/geoindex.py`: Nominatim/Overpass ülkeyi bulamazsa `data/*.json` içindeki en yakın kampın (≤150 km, `GEOINDEX_MAX_KM`) dosyası kullanılır; dizin `bot-state/geoindex.json`'da önbelleklenir. Ülke bulunamazsa log'a nedeni yazılır.
