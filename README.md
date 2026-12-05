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
