"""Bot onaylı yakın yerler (POI) deposu: onayli-poi/<ÜLKE>.json.

Uygulamadan gelen `poi` işleri (yeni-kamp/poi_*.json) burada onaylanır ve saklanır; hem haritada okunabilir
(onayli-poi/XX.json düz liste) hem de çevresindeki TÜM kamp noktalarının `nearby` listesine (yarıçap + tür sınırı
kurallarıyla) yerleştirilir. Böylece bir kampın eklediği WC/su/cami, yakındaki diğer kamplarda da görünür.
Sonraki OSM taramalarında da havuza katılır (run.fix_record), bu yüzden taramada silinmez.
"""
import datetime as dt
import os

from . import config, nearby as nb_mod, notes
from .geo import deg_margin, haversine_m, valid_coord
from .i18n import is_generic_label, item_label, type_label

ALIASES = {"WC": ("TOILET", "toilet"), "MOSQUE": ("WORSHIP", "mosque"), "CAMI": ("WORSHIP", "mosque"),
           "CHURCH": ("WORSHIP", "church"), "VIEWPOINT": ("SIGHT", "viewpoint"), "SHOP": ("MARKET", None),
           "DRINKING_WATER": ("WATER", "drinking_water"), "SPRING": ("WATER", "spring")}
DEFAULT_SUB = {"TOILET": "toilet", "WATER": "drinking_water", "WORSHIP": "worship"}
SUB_CATS = ("TOILET", "WATER", "WORSHIP", "SETTLEMENT", "CENTER")


def norm_type(t):
    """Uygulamadan gelen tür -> (KATEGORİ, alt_tür) ; tanınmıyorsa None."""
    t = str(t or "").strip().upper()
    if t in ALIASES:
        return ALIASES[t]
    if t in nb_mod.RULES:
        return t, DEFAULT_SUB.get(t)
    return None


def _path(cc):
    from . import run
    return os.path.join(run.REPO, config.POI_DIR, f"{cc}.json")


def load(cc):
    from . import run
    d = run.jload(_path(cc), [])
    return d if isinstance(d, list) else []


def add(cc, poi, cat, sub):
    """Onaylı depoya yazar (id'ye göre tekrar eklenmez). -> kayıt"""
    from . import run
    rec = {"id": str(poi.get("id")), "type": cat, "name": str(poi.get("name") or "").strip(),
           "lat": round(float(poi["lat"]), 6), "lng": round(float(poi["lng"]), 6), "d": dt.date.today().isoformat()}
    if sub:
        rec["sub"] = sub
    if poi.get("campId"):
        rec["campId"] = str(poi["campId"])
    lst = load(cc)
    for i, x in enumerate(lst):
        if isinstance(x, dict) and x.get("id") == rec["id"]:
            lst[i] = rec
            break
    else:
        lst.append(rec)
    run.jsave(_path(cc), lst)
    _cache.pop(cc, None)
    return rec


_cache = {}


def approved_pois(cc):
    """Tarama havuzuna katılacak biçimde onaylı POI'ler."""
    if cc in _cache:
        return _cache[cc]
    out = []
    for x in load(cc):
        try:
            if valid_coord(x["lat"], x["lng"]) and x.get("type") in nb_mod.RULES:
                out.append({"c": x["type"], "s": x.get("sub") or DEFAULT_SUB.get(x["type"], ""), "f": "tag",
                            "n": x.get("name", ""), "nm": {}, "la": x["lat"], "lo": x["lng"], "id": "p" + x["id"]})
        except (KeyError, TypeError):
            continue
    _cache[cc] = out
    return out


def refresh(rec, nb):
    """nearby değişince notlar + facility_dist yenilenir; geçici alanlar kayda yazılmaz."""
    from . import run
    for i in nb:
        i["_n"] = "" if is_generic_label(i.get("name")) else i.get("name", "")
        i["_s"] = i.get("sub")
        i["_nm"] = {}
    rec["nearby"] = nb
    notes.update_notes(rec, nb)
    run.set_facility_dist(rec, nb)
    for i in nb:
        for k in ("_n", "_nm", "_s"):
            i.pop(k, None)


def apply_to_data(data, rec):
    """Onaylı POI'yi ülkedeki yakın kampların nearby listesine ekler. -> değişen kamp sayısı"""
    cat, sub, lat, lng = rec["type"], rec.get("sub"), rec["lat"], rec["lng"]
    radius = nb_mod.RULES[cat][0]
    dlat, dlon = deg_margin(lat, radius)
    base = {"type": cat, "lat": lat, "lng": lng}
    if sub and cat in SUB_CATS:
        base["sub"] = sub
    changed = 0
    for r in data:
        if not isinstance(r, dict) or not valid_coord(r.get("latitude"), r.get("longitude")):
            continue
        if abs(r["latitude"] - lat) > dlat or abs(r["longitude"] - lng) > dlon:
            continue
        d = haversine_m(r["latitude"], r["longitude"], lat, lng)
        if d > radius:
            continue
        it = dict(base, km=round(d / 1000, 2))
        it["_n"], it["_s"] = rec.get("name", ""), sub
        it["name"] = item_label(it, "tr")
        it["label"] = type_label(it, "tr")
        for k in ("_n", "_s"):
            it.pop(k)
        cur = r.get("nearby") if isinstance(r.get("nearby"), list) else []
        new = nb_mod.add_item(cur, it)
        if new is None:
            continue
        refresh(r, new)
        changed += 1
    return changed
