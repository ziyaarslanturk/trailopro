"""OSM sorguları ve öğe sınıflandırma. Sadece OSM'de etiketli olan şeyler POI olur."""
from . import config

WORSHIP_B = "mosque|church|cathedral|chapel|synagogue|temple|shrine|monastery"
MARKET_SHOPS = {"supermarket", "convenience", "general", "grocery", "greengrocer", "farm"}
PLACES = "city|town|village|hamlet|suburb|neighbourhood|quarter|borough"


def _b(b):
    return "({:.5f},{:.5f},{:.5f},{:.5f})".format(*b)


def local_ql(b):
    bb = _b(b)
    return f"""[out:json][timeout:{config.QUERY_TIMEOUT_S}];(
nwr["amenity"~"^(toilets|drinking_water|fuel|pharmacy|place_of_worship|water_point)$"]{bb};
nwr["building"~"^({WORSHIP_B})$"]{bb};
nwr["man_made"="water_tap"]{bb};
nwr["amenity"="fountain"]["drinking_water"="yes"]{bb};
nwr["natural"="spring"]["drinking_water"!="no"]{bb};
nwr["shop"~"^(supermarket|convenience|general|grocery|greengrocer|farm)$"]{bb};
nwr["tourism"~"^(camp_site|caravan_site)$"]{bb};
nwr["natural"~"^(peak|hill|beach|bay|cape)$"]["name"]{bb};
nwr["tourism"~"^(viewpoint|attraction|museum)$"]["name"]{bb};
nwr["historic"~"^(ruins|castle|archaeological_site|monument|fort|tomb|monastery|citywalls|city_gate|aqueduct|ship)$"]["name"]{bb};
);out center tags qt;"""


def wide_ql(b):
    bb = _b(b)
    return f"""[out:json][timeout:{config.QUERY_TIMEOUT_S}];(
nwr["place"~"^({PLACES})$"]["name"]{bb};
nwr["amenity"~"^(hospital|clinic|doctors|police)$"]{bb};
);out center tags qt;"""


def names(tags):
    d = {}
    if tags.get("name"):
        d["n"] = tags["name"]
    for l in config.LANGS:
        v = tags.get("name:" + l)
        if v:
            d[l] = v
    return d


def classify(tags):
    """-> [(cat, sub, conf)] ; conf: 'tag' = OSM'de açıkça etiketli, 'assumed' = tür gereği beklenen."""
    out = []
    a, b, n = tags.get("amenity"), tags.get("building"), tags.get("natural")
    tl, dw = tags.get("toilets"), tags.get("drinking_water")
    private = tags.get("access") in ("private", "no")
    if a == "toilets" and not private:
        out.append(("TOILET", "toilet", "tag"))
    if a == "place_of_worship" or b in WORSHIP_B.split("|"):
        rel = tags.get("religion") or {"mosque": "muslim", "church": "christian", "cathedral": "christian",
                                       "chapel": "christian", "synagogue": "jewish"}.get(b, "")
        sub = {"muslim": "mosque", "christian": "church", "jewish": "synagogue", "buddhist": "temple",
               "hindu": "temple", "shinto": "temple", "sikh": "temple", "taoist": "temple"}.get(rel, "worship")
        out.append(("WORSHIP", sub, "tag"))
        if sub == "mosque" and tl != "no":
            out.append(("TOILET", "mosque", "tag" if tl == "yes" else "assumed"))
    if a == "fuel":
        out.append(("FUEL", "fuel", "tag"))
        if tl != "no":
            out.append(("TOILET", "fuel", "tag" if tl == "yes" else "assumed"))
    if a == "drinking_water" and dw != "no":
        out.append(("WATER", "drinking_water", "tag"))
    if tags.get("man_made") == "water_tap" and dw != "no":
        out.append(("WATER", "tap", "tag" if dw == "yes" else "assumed"))
    if a == "water_point" and dw != "no":
        out.append(("WATER", "drinking_water", "tag" if dw == "yes" else "assumed"))
    if a == "fountain" and dw == "yes":
        out.append(("WATER", "drinking_water", "tag"))
    if n == "spring" and dw != "no":
        out.append(("WATER", "spring", "tag" if dw == "yes" else "assumed"))
    if tags.get("shop") in MARKET_SHOPS:
        out.append(("MARKET", "shop", "tag"))
    if a == "pharmacy":
        out.append(("PHARMACY", "pharmacy", "tag"))
    if a == "hospital":
        out.append(("HOSPITAL", "hospital", "tag"))
    if a in ("clinic", "doctors"):
        out.append(("CLINIC", a, "tag"))
    if a == "police":
        out.append(("POLICE", "police", "tag"))
    if n in ("peak", "hill") and tags.get("name"):
        out.append(("PEAK", n, "tag"))
    if n == "beach" and tags.get("name"):
        out.append(("BEACH", "beach", "tag"))
    if n in ("bay", "cape") and tags.get("name"):
        out.append(("COAST", n, "tag"))
    sight = tags.get("tourism") if tags.get("tourism") in ("viewpoint", "attraction", "museum") else tags.get("historic")
    if sight and tags.get("name") and not tags.get("tourism") in ("camp_site", "caravan_site"):
        out.append(("SIGHT", sight, "tag"))
    if tags.get("tourism") in ("camp_site", "caravan_site"):
        out.append(("CAMP", tags["tourism"], "tag"))
    if tags.get("place") and tags.get("name"):
        out.append(("PLACE", tags["place"], "tag"))
    return out


def parse(elements):
    pois = []
    for el in elements:
        tags = el.get("tags") or {}
        if el.get("type") == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            c = el.get("center") or {}
            lat, lon = c.get("lat"), c.get("lon")
        if lat is None or lon is None or not tags:
            continue
        nm = names(tags)
        for cat, sub, conf in classify(tags):
            pois.append({"c": cat, "s": sub, "f": conf, "n": tags.get("name", ""), "nm": nm,
                         "la": lat, "lo": lon, "id": f"{el['type'][0]}{el['id']}"})
    return pois
