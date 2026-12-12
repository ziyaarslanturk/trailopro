"""Sunucunun yeni-kamp/ dosyasına yazdığı düz kamp kaydını ülke dosyasındaki standart kayıt biçimine çevirir (yeni kamp botu kullanır)."""
import json

from . import config

DIR_NAME = "yeni-kamp"


# Uygulamanın ülke paketinde okuduğu category_ids numaraları (CountryDataFetcher.parseSpot)
_FLAG_CATS = (("caravanOk", "2"), ("drinkingWater", "3"), ("electric", "4"), ("shower", "7"), ("wifi", "10"), ("parking", "11"), ("pets", "12"), ("guard", "16"))
_PASS = ("campType", "altitude", "province", "district", "region", "street", "capacity", "ground", "slope", "hazards", "fee", "website", "phone")


def _txt(v):
    return v.strip() if isinstance(v, str) else ""


def _blank(v):
    if isinstance(v, dict):
        return all(_blank(x) for x in v.values())
    return v in (None, "", [])


def to_record(spot):
    """Sunucudan gelen düz kamp kaydını, ülke dosyasındaki standart kayıt biçimine çevirir:
    latitude/longitude, 5 dilli name + name_local + nameJson, notes.description_i18n, category_ids, country_code.
    Yakın yerler (nearby), notlardaki YAKIN ÇEVRE satırı, facility_dist ve data_quality botun zenginleştirmesiyle eklenir."""
    cc = _txt(spot.get("countryCode") or spot.get("country_code")).upper()
    rec = {"id": spot["id"], "latitude": spot.get("latitude", spot.get("lat")), "longitude": spot.get("longitude", spot.get("lng"))}
    if cc:
        rec["country_code"] = cc
    name = _txt(spot.get("name"))
    given = {}
    try:
        nj = json.loads(spot.get("nameJson") or "{}") if isinstance(spot.get("nameJson"), str) else (spot.get("nameJson") or {})
        if isinstance(nj, dict):
            given = {k: _txt(v) for k, v in nj.items() if _txt(v)}
    except ValueError:
        pass
    names = {l: given.get(l) or name for l in config.LANGS}
    loc = name or given.get("local") or names["en"]
    rec["name"] = names
    rec["name_local"] = loc
    rec["nameJson"] = {"en": names["en"], "tr": names["tr"], "local": loc, "de": names["de"], "ru": names["ru"], "ar": names["ar"]}
    note = _txt(spot.get("note"))
    rec["notes"] = {"description_i18n": {l: note for l in config.LANGS}}   # çeviri yoksa özgün metin 5 dile de yazılır
    for k in _PASS:
        v = spot.get(k)
        if v not in (None, "", "UNKNOWN"):
            rec[k] = v
    if _txt(spot.get("village")) or _txt(spot.get("neighborhood")):
        rec["neighborhood"] = _txt(spot.get("neighborhood")) or _txt(spot.get("village"))
    cats = [c for k, c in _FLAG_CATS if spot.get(k) is True]
    if _txt(spot.get("wc")) not in ("", "NONE", "UNKNOWN"):
        cats.append("6")
    if _txt(spot.get("fire")) in ("FREE", "ALLOWED"):
        cats.append("5")
    if _txt(spot.get("fishing")) == "ALLOWED":
        cats.append("15")
    if _txt(spot.get("road")) == "FOUR_X_FOUR":
        cats.append("23")
    w = _txt(spot.get("waterside"))
    if w == "SEA":
        cats.append("17")
    elif w == "LAKE":
        cats.append("24")
    if cats:
        rec["category_ids"] = sorted(set(cats), key=int)
    return rec
