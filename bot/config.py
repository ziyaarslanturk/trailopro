"""Tüm ayarlar burada. Ortam değişkeniyle ezilebilir."""
import os

VERSION = 3                      # Kural sürümü. Artarsa tüm kayıtlar yeniden işlenir.
REFRESH_DAYS = int(os.getenv("REFRESH_DAYS", "60"))        # Ülke bu kadar gün sonra yeniden taranır
RUN_BUDGET_MIN = float(os.getenv("RUN_BUDGET_MIN", "335")) # GitHub işi en çok 360 dk
CKPT_MIN = float(os.getenv("CKPT_MIN", "45"))          # bu kadar dakikada bir ara kayıt + commit
NET_COOLDOWN_S = float(os.getenv("NET_COOLDOWN_S", "300"))  # sunucular erişilemezse bekleme
WORKERS = int(os.getenv("WORKERS", "10"))                # paralel Overpass isteği (sunucu başına en çok ENDPOINT_SLOTS)
ENDPOINT_SLOTS = int(os.getenv("ENDPOINT_SLOTS", "2"))   # bir Overpass sunucusuna aynı anda en çok bu kadar istek (429 yememek için)
PRIORITY = [x for x in os.getenv("PRIORITY", "TR").split(",") if x]   # önce bu ülkeler işlenir
CLEAN_V = 1                      # çevrimdışı temizlik sürümü (artarsa tüm ülkelere yeniden uygulanır)
MERGE_SPAN_DEG = float(os.getenv("MERGE_SPAN_DEG", "0.4"))   # seyrek komşu karolar bu genişliğe kadar tek sorguda birleşir
MERGE_MAX_RECS = int(os.getenv("MERGE_MAX_RECS", "200"))     # birleşen karoda en çok kayıt
POI_DIR = "onayli-poi"            # bot onaylı yakın yerler (harita): onayli-poi/<ÜLKE>.json
MAX_FILE_MB = 95                 # GitHub 100 MB'ı reddeder
NOTES_MODE = os.getenv("NOTES_MODE", "i18n_only")  # i18n_only: notes.description_i18n kalır, notes_5lang silinir

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]
USER_AGENT = "trailopro-data-bot/1.0 (+https://github.com/ziyaarslanturk/trailopro)"
QUERY_TIMEOUT_S = 90                 # sunucu bunu aşarsa sorgu bölünür (takılı kalmaz)

LOCAL_MARGIN_DEG = 0.15          # ~16 km: WC, su, ibadethane, market, akaryakıt, eczane
WIDE_CELL_DEG = 0.5
WIDE_MARGIN_DEG = 0.5            # ~55 km: hastane, polis, klinik, yerleşimler

# Tekrar eden / türetilmiş alanlar (noktalı yol). nearby'den yeniden üretildiği için silinir.
# Uygulama (CountryDataFetcher.parseSpot) bu alanları OKUMAZ ya da zararlı işler:
#  details      -> yalnızca details.nearbyFacilities okunur ve her öğe lat=0,lng=0,km=0 SAHTE yakın yer olarak eklenir
#  zengin, notes_5lang, notes.note_i18n -> hiç okunmaz;  nearbyJson -> nearby'in kopyası
DROP_FIELDS = ["nearbyJson", "details", "zengin", "notes_5lang", "notes.note_i18n"]

LANGS = ["tr", "en", "de", "ru", "ar"]
LOCAL_LANG = {"TR": "tr", "DE": "de", "AT": "de", "RU": "ru", "BY": "ru", "KZ": "ru",
              "SA": "ar", "AE": "ar", "EG": "ar", "JO": "ar", "MA": "ar", "TN": "ar",
              "DZ": "ar", "IQ": "ar", "LB": "ar", "KW": "ar", "QA": "ar", "OM": "ar"}
