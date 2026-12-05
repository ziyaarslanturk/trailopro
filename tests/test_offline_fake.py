import random


def fake_elements(b, wide):
    s, w, n, e = b
    rnd = random.Random(int(s * 1000) * 7 + int(w * 1000))
    els, i = [], 1
    def node(lat, lon, tags):
        nonlocal i
        i += 1
        return {"type": "node", "id": rnd.randint(1, 10**9) + i, "lat": lat, "lon": lon, "tags": tags}
    def rp(): return rnd.uniform(s, n), rnd.uniform(w, e)
    if wide:
        for k in range(25):
            la, lo = rp(); els.append(node(la, lo, {"place": rnd.choice(["village", "hamlet", "neighbourhood", "town"]), "name": f"Köy{k}", "name:en": f"Village{k}"}))
        for t in ("hospital", "police", "clinic"):
            for _ in range(3):
                la, lo = rp(); els.append(node(la, lo, {"amenity": t, "name": t.title()}))
    else:
        for _ in range(60):
            la, lo = rp(); els.append(node(la, lo, rnd.choice([
                {"amenity": "toilets"}, {"amenity": "place_of_worship", "religion": "muslim", "name": "Köy Camii"},
                {"amenity": "place_of_worship", "religion": "christian"}, {"amenity": "fuel", "name": "Opet", "toilets": "yes"},
                {"amenity": "fuel", "name": "Shell"}, {"natural": "spring", "name": "Pınar"}, {"amenity": "drinking_water"},
                {"shop": "convenience", "name": "Bim"}, {"amenity": "pharmacy", "name": "Eczane"},
                {"natural": "peak", "name": rnd.choice(["Kartal Tepe", "Kızıl Tepe"])}, {"natural": "beach", "name": "Uzun Plaj"},
                {"tourism": "camp_site", "name": "Orman Kamp"}, {"historic": "ruins", "name": "Antik Kent"}, {"tourism": "viewpoint", "name": "Manzara Tepesi"}])))
    return els


