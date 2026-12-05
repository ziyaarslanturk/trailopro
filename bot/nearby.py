"""Bir kamp noktası için gerçek koordinattan mesafe hesabı ve yakın çevre listesi."""
from .geo import haversine_m, deg_margin
from .i18n import item_label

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
MERGE_M = 30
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


def _select(cands, limit, need_tag):
    chosen = []
    for d, p in cands:
        if len(chosen) >= limit:
            break
        dup = next((i for i, (_, q) in enumerate(chosen)
                    if haversine_m(p["la"], p["lo"], q["la"], q["lo"]) <= MERGE_M), None)
        if dup is None:
            chosen.append((d, p))
        elif p["f"] == "tag" and chosen[dup][1]["f"] != "tag":
            chosen[dup] = (d, p)
    if need_tag and chosen and all(p["f"] != "tag" for _, p in chosen):
        t = next(((d, p) for d, p in cands if p["f"] == "tag"), None)
        if t:
            chosen[-1] = t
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
    it["name"] = item_label(it, "tr")
    return it


def build_nearby(b, exclude_num=None):
    out = []
    for cat, (r, lim) in RULES.items():
        c = [x for x in b.get(cat, []) if x[0] <= r]
        out += [_item(d, p, cat) for d, p in _select(c, lim, cat in NEED_TAG)]
    places = b.get("PLACE", [])
    sett = [x for x in places if x[1]["s"] in SMALL | {"town"} and x[0] <= 30000]
    out += [_item(d, p, "SETTLEMENT") for d, p in _select(sett, 2, False)]
    ctr = [x for x in places if x[1]["s"] in BIG]
    out += [_item(d, p, "CENTER") for d, p in _select(ctr, 1, False)]
    out.sort(key=lambda i: (i["type"], i["km"]))
    return out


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
