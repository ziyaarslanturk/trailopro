"""Yeni kamp botu testi (ağ gerekmez): python tests/test_yenibot.py"""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tmp = tempfile.mkdtemp()
os.environ["REPO_DIR"] = tmp
from bot import config, gitsync, run, yenibot

DATA, KAMP = os.path.join(tmp, "data"), os.path.join(tmp, "yeni-kamp")
run.DATA = DATA; run.STATE = os.path.join(tmp, "bot-state"); os.makedirs(DATA)
json.dump([{"id": "a1", "latitude": 40.0, "longitude": 29.0, "name_local": "A"}], open(os.path.join(DATA, "TR.json"), "w"))


class Fake:
    """is_in -> koordinata göre ülke; diğer sorgular -> bir içme suyu noktası."""
    def __init__(self): self.deadline = None
    def query(self, ql):
        if "is_in(" in ql:
            if "is_in(40.1" in ql: return [{"type": "area", "tags": {"ISO3166-1": "TR"}}]
            if "is_in(48." in ql: return [{"type": "area", "tags": {"ISO3166-1": "FR"}}]   # FR.json yok
            return []                                                                      # deniz / sınır dışı
        return [{"type": "node", "id": 1, "lat": 40.1003, "lon": 29.1, "tags": {"amenity": "drinking_water"}}]

def put(fn, obj):
    os.makedirs(KAMP, exist_ok=True); json.dump(obj, open(os.path.join(KAMP, fn), "w"))

# Nominatim sahte: yalnız 41.0/28.0 (deniz kenarı) bulunamasın; 40.1 -> TR; 48.x -> FR
yenibot.nominatim_cc = lambda lat, lon: "TR" if str(lat).startswith("40.1") else ("FR" if str(lat).startswith("48") else None)

# 1) klasör yok / boş: hata yok, ilerleme 0
assert yenibot.run_once(Fake()) == 0
os.makedirs(KAMP); assert yenibot.run_once(Fake()) == 0

# 2) ülke sınırı esas: beyan DE olsa da koordinat TR sınırında -> TR; deniz (sınır yok) -> beyan TR; FR dosyası yok -> kalır
put("DE_usr-1.json", {"op": "upsert", "spot": {"id": "usr-1", "countryCode": "DE", "lat": 40.1, "lng": 29.1, "name": "Kamp", "note": "Guzel", "wc": "BASIC"}})
put("TR_usr-2.json", {"op": "upsert", "spot": {"id": "usr-2", "countryCode": "TR", "lat": 41.0, "lng": 28.0, "name": "Deniz Kenari"}})
put("FR_usr-3.json", {"op": "upsert", "spot": {"id": "usr-3", "countryCode": "FR", "lat": 48.5, "lng": 2.0, "name": "Fransa"}})
put("TR_usr-4.json", {"op": "delete", "id": "usr-9"})
n = yenibot.run_once(Fake())
res = json.load(open(os.path.join(DATA, "TR.json")))
ids = [r["id"] for r in res]
assert n == 2 and ids == ["a1", "usr-1", "usr-2"], (n, ids)
r1 = res[1]
assert r1["data_quality"]["v"] == config.VERSION and r1["nearby"] and r1["nearby"][0]["type"] == "WATER", r1
assert r1["country_code"] == "TR" and "latitude" in r1 and "lat" not in r1 and r1["category_ids"] == ["6"]
assert "YAKIN ÇEVRE" in r1["notes"]["description_i18n"]["tr"] and "NEARBY" in r1["notes"]["description_i18n"]["en"]
left = sorted(os.listdir(KAMP)); assert left == ["FR_usr-3.json", "TR_usr-4.json"], left
print("ülke sınırı + zenginleştirme + silme OK")
# Nominatim hiçbir şey bulamazsa Overpass is_in, o da 504 verirse beyan edilen kod
yenibot.nominatim_cc = lambda lat, lon: None
class Heavy(Fake):
    def query(self, ql):
        if "is_in(" in ql: raise yenibot.OverpassError("504 x2")
        return super().query(ql)
assert yenibot.locate(Heavy(), {"lat": 41.0, "lng": 28.0, "countryCode": "TR"}) == "TR"
assert yenibot.locate(Heavy(), {"lat": 41.0, "lng": 28.0, "countryCode": ""}) is None
assert yenibot.locate(Fake(), {"lat": 40.1, "lng": 29.1, "countryCode": ""}) == "TR"   # Overpass yedeği
print("ülke bulma yedekleri OK")

# 3) döngü: iş varken beklemeden tekrar, iş yokken bekler
seq, starts, sleeps = [3, 2, 0, 0, 0, 0], [], []
def fake_once(c): starts.append(len(sleeps)); return seq[min(len(starts) - 1, len(seq) - 1)]
yenibot.run_once = fake_once; yenibot.gitsync.sync = lambda *a, **k: None
yenibot.POLL_S = 0.2; config.RUN_BUDGET_MIN = 0.03
real = time.sleep
yenibot.time.sleep = lambda s: (sleeps.append(s), real(min(s, 0.05)))
run.set_output = lambda r: None
yenibot.main()
assert starts[:3] == [0, 0, 0] and starts[3] >= 1, starts      # 1. ve 2. turdan sonra bekleme yok; 3. turdan sonra bekleme var
print("döngü OK:", starts[:5])

# 4) iki bot aynı ülke dosyasını değiştirirse veri kaybı olmaz (gerçek git)
def sh(cwd, *a): return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True)
root = tempfile.mkdtemp(); bare = os.path.join(root, "o.git"); subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True)
A, B = os.path.join(root, "A"), os.path.join(root, "B")
sh(root, "clone", "-q", bare, A)
for c in (A,): sh(c, "config", "user.email", "t@t"); sh(c, "config", "user.name", "t")
os.makedirs(A + "/data"); open(A + "/data/TR.json", "w").write(json.dumps([{"id": "a1", "x": 1}, {"id": "a2"}]))
sh(A, "add", "-A"); sh(A, "commit", "-qm", "i"); sh(A, "push", "-q", "origin", "HEAD:main")
sh(root, "clone", "-q", bare, B); sh(B, "config", "user.email", "t@t"); sh(B, "config", "user.name", "t")
open(B + "/data/TR.json", "w").write(json.dumps([{"id": "a1", "x": 1}, {"id": "a2"}, {"id": "usr-1"}]))
sh(B, "add", "-A"); sh(B, "commit", "-qm", "yeni kamp"); sh(B, "push", "-q", "origin", "HEAD:main")
open(A + "/data/TR.json", "w").write(json.dumps([{"id": "a1", "x": 2}, {"id": "a2"}]))   # eski bot a1'i zenginleştirdi
sh(A, "add", "-A"); sh(A, "commit", "-qm", "eski bot")
g = lambda *a, check=True: subprocess.run(["git", *a], cwd=A, capture_output=True, text=True, check=check)
assert g("push", "origin", "HEAD:main", check=False).returncode != 0
gitsync.resolve(g, A, "main", lambda *a: None)
assert g("push", "origin", "HEAD:main", check=False).returncode == 0
final = json.loads(sh(root, "--git-dir", bare, "show", "main:data/TR.json").stdout)
assert [r["id"] for r in final] == ["a1", "a2", "usr-1"] and final[0]["x"] == 2, final
print("git çakışma çözümü OK")
