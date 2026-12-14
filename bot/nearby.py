"""Bir kamp noktası için gerçek koordinattan mesafe hesabı ve yakın çevre listesi."""
from .geo import haversine_m, deg_margin
from .i18n import item_label, pick, type_label

# kategori: (yarıçap m, en fazla öğe)
RULES = {
    "TOILET": (15000, 3), "WATER": (15000, 3), "WORSHIP": (10000, 3), "MARKET": (15000, 2),
    "FUEL": (15000, 2), "PHARMACY": (15000, 1), "HOSPITAL": (50000, 1), "CLINIC": (30000, 1),
    "POLICE": (50000, 1), "PEAK": (8000, 2), "BEACH": (10000, 2), "SIGHT": (10000, 3),
}
SCAN_RADIUS = dict((k, v[0]) for k, v in RULES.items())
SCAN_RADIUS.update({"CAMP": 150, "COAST": 3000, "PLACE": 60000})
SMALL = {"neighbourhood", "quarter", "hamlet", "village", "suburb", "borough"}
BIG = {"town", "city"}
MERGE_M = 60                      # bu kadar yakın aynı kategori öğeler tek sayılır (bina + nokta çifti)
NAME_DUP_M = 1500                 # aynı adlı öğe bu mesafe içindeyse tekrar sayılır
PLACE_DUP_M = 4000                # aynı adlı yerleşim için
CROSS_GROUPS = ({"PEAK", "BEACH", "SIGHT"}, {"SETTLEMENT", "CENTER"})
CROSS_DUP_M = 500
NEED_TAG = {"TOILET", "WATER"}


def scan(lat, lon, pois):
    """Yarıçap içindeki tüm adayları kategoriye göre topla: {cat: [(mesafe_m, poi)]}"""
    maxr = max(SCAN_RADIUS.values())
    dlat, dlon = deg_margin(lat, maxr)
    out = {}
    for p in pois:
        if abs(p["la"] - lat) > dlat or abs(p["lo"] - lon) > dlon:
            continue
        r = SCAN_RADIUS.get(p["c"])
        if r is None:
            continue
        d = haversine_m(lat, lon, p["la"], p["lo"])
        if d <= r:
            out.setdefault(p["c"], []).append((d, p))
    for v in out.values():
        v.sort(key=lambda x: x[0])
    return out


def _nk(name):
    """Karşılaştırma anahtarı: Türkçe büyük/küçük harf, boşluk, noktalama duyarsız."""
    import re
    s = str(name or "").replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[\W_]+", " ", s, flags=re.U).strip()


def _same(p, q, name_m):
    d = haversine_m(p["la"], p["lo"], q["la"], q["lo"])
    if d <= MERGE_M:
        return True
    k = _nk(p["n"])
    return bool(k) and k == _nk(q["n"]) and d <= name_m


def _select(cands, limit, need_tag, name_m=NAME_DUP_M):
    chosen = []
    for d, p in cands:
        if len(chosen) >= limit:
            break
        dup = next((i for i, (_, q) in enumerate(chosen) if _same(p, q, name_m)), None)
        if dup is None:
            chosen.append((d, p))
        elif p["f"] == "tag" and chosen[dup][1]["f"] != "tag":
            chosen[dup] = (d, p)
    if need_tag and chosen and all(p["f"] != "tag" for _, p in chosen):
        t = next(((d, p) for d, p in cands if p["f"] == "tag"), None)
        if t:
            chosen = [c for c in chosen if not _same(t[1], c[1], name_m)]
            if len(chosen) >= limit:
                chosen = chosen[:limit - 1]
            chosen.append(t)
            chosen.sort(key=lambda x: x[0])
    return chosen


def _item(d, p, cat):
    it = {"type": cat, "name": p["n"] or "", "lat": round(p["la"], 6), "lng": round(p["lo"], 6),
          "km": round(d / 1000, 2)}
    if cat in ("TOILET", "WATER", "WORSHIP", "SETTLEMENT", "CENTER"):
        it["sub"] = p["s"]
    if p["f"] == "assumed":
        it["conf"] = "assumed"
    it["_n"] = p["n"] or ""                      # ham OSM adı (notlar için; kayıttan önce silinir)
    it["_nm"] = p.get("nm") or {}                # dil -> ad (name:tr, name:en ...); kayıttan önce silinir
    it["_s"] = p["s"]                            # alt tür (adı yoksa Türkçe tür etiketi için); kayıttan önce silinir
    it["name"] = item_label(it, "tr")
    it["label"] = type_label(it, "tr")           # Türkçe tür etiketi (Cami, Yerleşim, Görülecek yer...)
    return it


def _dedupe_cross(items):
    """Aynı adlı tepe/plaj/görülecek yer ya da yerleşim/şehir birbirinin tekrarıdır; en yakın olan kalır."""
    kept = []
    for it in items:                              # items km'ye göre sıralı gelir
        k = _nk(it.get("_n"))
        grp = next((g for g in CROSS_GROUPS if it["type"] in g), None)
        if k and grp and any(q["type"] in grp and _nk(q.get("_n")) == k
                             and haversine_m(it["lat"], it["lng"], q["lat"], q["lng"]) <= CROSS_DUP_M * (8 if grp is CROSS_GROUPS[1] else 1)
                             for q in kept):
            continue
        kept.append(it)
    return kept


def build_nearby(b, exclude_num=None):
    out = []
    for cat, (r, lim) in RULES.items():
        c = [x for x in b.get(cat, []) if x[0] <= r]
        out += [_item(d, p, cat) for d, p in _select(c, lim, cat in NEED_TAG)]
    places = b.get("PLACE", [])
    ctr = [x for x in places if x[1]["s"] in BIG]
    ctr_sel = _select(ctr, 1, False, PLACE_DUP_M)
    out += [_item(d, p, "CENTER") for d, p in ctr_sel]
    taken = {p["id"] for _, p in ctr_sel}
    taken_names = {_nk(p["n"]) for _, p in ctr_sel if p["n"]}
    sett = [x for x in places if x[1]["s"] in SMALL | {"town"} and x[0] <= 30000
            and x[1]["id"] not in taken and _nk(x[1]["n"]) not in taken_names]
    out += [_item(d, p, "SETTLEMENT") for d, p in _select(sett, 2, False, PLACE_DUP_M)]
    out.sort(key=lambda i: (i["km"], i["type"]))   # mesafeye göre: yakından uzağa
    return _dedupe_cross(out)


def name_candidate(b, exclude_num=None):
    """Genel isimli kamp için: 100 m içinde adlı kamp tesisi -> yoksa en küçük yerleşim birimi."""
    from .naming import is_generic
    fac = [(d, p) for d, p in b.get("CAMP", [])
           if d <= 100 and p["n"] and not is_generic(p["n"]) and p["id"][1:] != exclude_num]
    meta = None
    if fac:
        d, p = fac[0]
        meta = {"k": "fac", "base": p["nm"], "pos": [p["la"], p["lo"]]}
    else:
        places = b.get("PLACE", [])
        small = [x for x in places if x[1]["s"] in SMALL and x[0] <= 10000]
        big = [x for x in places if x[1]["s"] in BIG and x[0] <= 30000]
        pool = small or big
        if pool:
            d, p = pool[0]
            meta = {"k": "place", "base": p["nm"], "pos": [p["la"], p["lo"]]}
    if not meta:
        return None
    q = [x for c in ("PEAK", "BEACH", "COAST") for x in b.get(c, []) if x[0] <= 3000 and x[1]["n"]]
    q.sort(key=lambda x: x[0])
    if q:
        meta["q"] = q[0][1]["nm"]
        meta["qpos"] = [q[0][1]["la"], q[0][1]["lo"]]
    return meta


def add_item(nb, new):
    """Var olan nearby listesine tek öğe ekler (onaylı POI). Kural aynı: tür başına en yakın RULES sınırı kadar,
    aynı yer (60 m içinde ya da aynı ad 1,5 km içinde) tekrar sayılmaz. Değişirse yeni liste, değişmezse None döner."""
    cat = new["type"]
    rule = RULES.get(cat)
    if not rule:
        return None
    r, lim = rule
    if new["km"] * 1000 > r:
        return None
    same = [i for i in nb if i["type"] == cat]
    for i in same:
        if haversine_m(i["lat"], i["lng"], new["lat"], new["lng"]) <= MERGE_M or \
                (_nk(i.get("name")) and _nk(i.get("name")) == _nk(new.get("name")) and
                 haversine_m(i["lat"], i["lng"], new["lat"], new["lng"]) <= NAME_DUP_M):
            return None
    keep = sorted(same + [new], key=lambda i: i["km"])[:lim]
    if new not in keep:
        return None
    out = [i for i in nb if i["type"] != cat] + keep
    out.sort(key=lambda i: (i["km"], i["type"]))
    return out
