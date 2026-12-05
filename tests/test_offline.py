"""Ağ gerektirmeyen uçtan uca test: sahte Overpass + gerçek TR.json."""
import json, os, random, shutil, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/TR.json"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 400

tmp = tempfile.mkdtemp()
os.makedirs(tmp + "/data")
data = json.load(open(SRC))[:N]
orig_size = len(json.dumps(data, ensure_ascii=False))
json.dump(data, open(tmp + "/data/TR.json", "w"), ensure_ascii=False, indent=2)
os.environ["REPO_DIR"] = tmp

from bot import run, overpass, osmdata
from bot.overpass import QueryTooHeavy

calls = {"n": 0, "heavy": 0}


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


class FakeClient:
    deadline = None
    def query(self, ql):
        calls["n"] += 1
        raise AssertionError("fetch patched")

def fake_fetch(client, make_ql, bbox, depth=0):
    calls["n"] += 1
    return fake_elements(bbox, make_ql is osmdata.wide_ql)

run.fetch = fake_fetch
run.DATA = tmp + "/data"; run.STATE = tmp + "/bot-state"
t = time.time()
st = {"records": 0, "tile_fail": 0, "rec_fail": 0}
run.get_client = lambda: FakeClient()
res = run.process_country("TR", time.time() + 3600, st)
print("sonuç:", res, st, f"{time.time()-t:.1f}s, sorgu {calls['n']}")

out = json.load(open(tmp + "/data/TR.json"))
assert len(out) == len(data), "kayıt sayısı değişti"
assert all(r["id"] == o["id"] and r["latitude"] == o["latitude"] for r, o in zip(out, data))
bad0 = sum(1 for r in out for x in r["nearby"] if x["lat"] == 0 or x["lng"] == 0)
print("lat/lng=0 nearby sayısı:", bad0)
gen = [r for r in out if r["data_quality"]["n"] == "gen"]
unres = [r for r in out if r["data_quality"]["n"] == "unres"]
print("yeni isim verilen:", len(gen), " çözülemeyen:", len(unres), " dokunulmayan:", sum(r["data_quality"]["n"] == "orig" for r in out))
from collections import Counter
dup = [k for k, v in Counter(r["name"]["tr"] for r in gen).items() if v > 1]
print("tekrar eden üretilmiş tr isim:", len(dup), dup[:3])
for r in gen[:4]:
    print(" ", r["name"]["tr"], "|", r["name"]["en"], "|", r["name"]["ar"])
r = next(r for r in out if any(x.get("conf") == "assumed" for x in r["nearby"]))
print(json.dumps([x for x in r["nearby"] if x["type"] in ("TOILET", "WORSHIP")], ensure_ascii=False)[:600])
print((r["notes"].get("description_i18n") or {"tr": r["notes"].get("description", "")})["tr"][:700])
print((r["notes"].get("description_i18n") or {}).get("en","(en yok)")[:700])
print("notes_5lang kaldı mı:", any("notes_5lang" in r for r in out), "| i18n'siz kayıt:", sum(not isinstance(r["notes"].get("description_i18n"), dict) and not r["notes"].get("description") for r in out))
print("anahtarlar kaldı mı:", any("nearbyJson" in r for r in out), any("cevre" in (r.get("zengin") or {}) for r in out))
new_size = os.path.getsize(tmp + "/data/TR.json")
print(f"boyut: orijinal(indent) {orig_size/1e6:.1f} MB -> {new_size/1e6:.1f} MB")
# ikinci tur: hiçbir şey yapılmamalı
st2 = {"records": 0, "tile_fail": 0, "rec_fail": 0}
print("2. tur:", run.process_country("TR", time.time() + 3600, st2), st2)
json.dump(out[:1500], open("/tmp/out_sample.json","w"), ensure_ascii=False)
shutil.rmtree(tmp)
