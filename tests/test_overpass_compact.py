"""Overpass istemcisi (sahte HTTP) ve boyut sınırı testleri."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bot import config, overpass, compact
from bot.overpass import Overpass, OverpassError, QueryTooHeavy


class R:
    def __init__(self, code, js=None, headers=None, text=""):
        self.status_code, self._j, self.headers, self.text = code, js, headers or {}, text
    def json(self):
        if self._j is None: raise ValueError("html")
        return self._j


def make(seq):
    c = Overpass(offset=0)
    it = iter(seq); urls = []
    def post(url, **kw):
        urls.append(url); x = next(it)
        if isinstance(x, Exception): raise x
        return x
    c.s.post = post
    return c, urls


def reset(): overpass._ban.clear()
time.sleep = lambda s: None           # test hızlansın
ok = 0
def check(c, m):
    global ok
    assert c, "BAŞARISIZ: " + m; ok += 1; print("  ✓", m)

reset(); c, u = make([R(200, {"elements": [{"id": 1}]})])
check(c.query("q") == [{"id": 1}], "200 -> öğeler döner")

reset(); c, u = make([R(429, headers={"Retry-After": "30"}), R(200, {"elements": []})])
c.query("q"); check(u[0] != u[1], "429 -> sunucu yasaklanır, bekleme olmadan diğerine geçilir")

reset(); c, u = make([R(200, None), R(200, {"elements": []})])
check(c.query("q") == [], "bozuk (HTML) yanıt -> yeniden denenir")

reset(); c, u = make([R(504), R(504)])
try: c.query("q"); check(False, "x")
except QueryTooHeavy: check(True, "iki kez 504 -> QueryTooHeavy (bbox bölünür)")

reset(); c, u = make([R(200, {"remark": "runtime error: Query timed out", "elements": []})])
try: c.query("q"); check(False, "x")
except QueryTooHeavy: check(True, "remark'ta zaman aşımı -> QueryTooHeavy")

reset(); c, u = make([R(400, text="syntax")])
try: c.query("q"); check(False, "x")
except OverpassError as e: check(not isinstance(e, QueryTooHeavy) and len(u) == 1, "400 -> tekrar denenmeden hata")

import requests
reset(); c, u = make([requests.ConnectionError("x")] * 12)
try: c.query("q"); check(False, "x")
except OverpassError: check(len(u) <= 10, f"sürekli ağ hatası -> en çok {c.max_attempts} deneme sonra OverpassError")

reset(); c, u = make([R(200, {"elements": []})]); c.deadline = time.time() - 1
try: c.query("q"); check(False, "x")
except OverpassError as e: check("süre" in str(e) and not u, "süre dolmuşsa istek atılmaz")

# hepsi yasaklıysa boşuna bekleme: OverpassDown
reset()
for u in config.ENDPOINTS: overpass._ban_for(u, 600)
c, u = make([R(200, {"elements": []})])
try: c.query("q"); check(False, "x")
except overpass.OverpassDown: check(not u, "tüm sunucular yasaklıysa istek atmadan OverpassDown (bekleme yok)")
reset()

# bbox bölme
reset()
calls = []
class C2:
    def query(self, ql):
        calls.append(ql)
        if ql.startswith("BIG"): raise QueryTooHeavy("x")
        return [{"type": "node", "id": 7}, {"type": "node", "id": 8}]
r = overpass.fetch(C2(), lambda b: ("BIG" if b[2] - b[0] > .3 else "S") + str(b), (0, 0, .5, .5))
check(len(r) == 2 and len(calls) == 5, "ağır sorgu 4'e bölünür, tekilleştirilir")

# boyut sınırı
import gzip, json
d = tempfile.mkdtemp()
mk = lambda: [{"id": f"n{i}", "latitude": 1.0, "longitude": 2.0, "nearbyJson": "x" * 50,
               "notes": {"description_i18n": {"tr": "a" * 500}}, "notes_5lang": {"tr": "a" * 500, "en": "b" * 500}} for i in range(2000)]
config.MAX_FILE_MB = 2.2
p = d + "/AA.json"
size, mode = compact.write_country(p, mk(), notes_mode="both", log=lambda *a: None)
back = json.load(open(p))
check(os.path.getsize(p) <= 2.2 * 1048576 and not os.path.exists(p + ".gz") and "notes_5lang" not in back[0] and "nearbyJson" not in back[0], "sınır altında: .json yazılır, kopya alanlar silinir")
config.MAX_FILE_MB = 0.3
p = d + "/BB.json"; open(p, "w").write("ESKI")
compact.write_country(p, mk(), notes_mode="both", log=lambda *a: None)
check(open(p).read() == "ESKI" and len(json.loads(gzip.open(p + ".gz").read())) == 2000, "küçültme yetmezse eski .json'a dokunulmaz, sadece .gz yazılır")
check(not any(f.endswith(".tmp") for f in os.listdir(d)), "geçici dosya kalmadı")
print(f"\nTÜM KONTROLLER GEÇTİ ({ok})")
