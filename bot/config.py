"""Tüm ayarlar burada. Ortam değişkeniyle ezilebilir."""
import os

VERSION = 1                      # Kural sürümü. Artarsa tüm kayıtlar yeniden işlenir.
REFRESH_DAYS = int(os.getenv("REFRESH_DAYS", "60"))        # Ülke bu kadar gün sonra yeniden taranır
RUN_BUDGET_MIN = float(os.getenv("RUN_BUDGET_MIN", "335")) # GitHub işi en çok 360 dk
WORKERS = int(os.getenv("WORKERS", "3"))                 # paralel Overpass isteği
MAX_FILE_MB = 95                 # GitHub 100 MB'ı reddeder
NOTES_MODE = os.getenv("NOTES_MODE", "i18n_only")  # i18n_only: notes.description_i18n kalır, notes_5lang silinir

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
USER_AGENT = "trailopro-data-bot/1.0 (+https://github.com/ziyaarslanturk/trailopro)"
QUERY_TIMEOUT_S = 120

LOCAL_MARGIN_DEG = 0.15          # ~16 km: WC, su, ibadethane, market, akaryakıt, eczane
WIDE_CELL_DEG = 0.5
WIDE_MARGIN_DEG = 0.5            # ~55 km: hastane, polis, klinik, yerleşimler

# Tekrar eden / türetilmiş alanlar (noktalı yol). nearby'den yeniden üretildiği için silinir.
DROP_FIELDS = ["nearbyJson", "zengin.cevre", "zengin.kritik_noktalar"]

LANGS = ["tr", "en", "de", "ru", "ar"]
LOCAL_LANG = {"TR": "tr", "DE": "de", "AT": "de", "RU": "ru", "BY": "ru", "KZ": "ru",
              "SA": "ar", "AE": "ar", "EG": "ar", "JO": "ar", "MA": "ar", "TN": "ar",
              "DZ": "ar", "IQ": "ar", "LB": "ar", "KW": "ar", "QA": "ar", "OM": "ar"}
