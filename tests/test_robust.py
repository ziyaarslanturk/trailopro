"""Dayanıklılık testleri: hata enjeksiyonu, bozuk girdi, süre dolumu, git + main() uçtan uca."""
import copy, json, os, random, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/TR.json"
_all = json.load(open(SRC))
_s = _all[::4][:500] + [r for r in _all if not (r.get("name_local") or "").strip()][:200]
base = list({r["id"]: r for r in _s}.values())          # id'ler tekil

tmp = tempfile.mkdtemp()
os.environ["REPO_DIR"] = tmp
from bot import run, osmdata, config
from bot.overpass import OverpassError
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_offline_fake as fk

run.DATA = tmp + "/data"; run.STATE = tmp + "/bot-state"
os.makedirs(run.DATA)
fail_rate = {"p": 0.0}
inflight = {"max": 0, "cur": 0}
import threading
lk = threading.Lock()


def fetch(client, make_ql, bbox, depth=0):
    with lk:
        inflight["cur"] += 1; inflight["max"] = max(inflight["max"], inflight["cur"])
    try:
        time.sleep(0.02)
        if random.random() < fail_rate["p"]:
            raise OverpassError("enjekte hata")
        return fk.fake_elements(bbox, make_ql is osmdata.wide_ql)
    finally:
        with lk:
            inflight["cur"] -= 1


run.fetch = fetch
run.get_client = lambda: None
stats = lambda: {"records": 0, "tile_fail": 0, "rec_fail": 0}
ok = 0


def check(cond, msg):
    global ok
    assert cond, "BAŞARISIZ: " + msg
    ok += 1
    print("  ✓", msg)


# 1) bozuk / tuhaf girdiler
weird = copy.deepcopy(base[:30])
weird[0]["latitude"] = "abc"; weird[1]["latitude"] = 0; weird[1]["longitude"] = 0
weird[2]["notes"] = None; weird[3]["details"] = None; weird[4]["name"] = None; weird[5]["name_local"] = None
weird[6].pop("nearby", None); weird[7]["zengin"] = {"konum": None}; weird[8]["notes_5lang"] = None
json.dump(weird, open(run.DATA + "/AA.json", "w"), ensure_ascii=False)
json.dump({"not": "a list"}, open(run.DATA + "/BB.json", "w"))
json.dump([], open(run.DATA + "/CC.json", "w"))
json.dump(["x", "y"], open(run.DATA + "/DD.json", "w"))
open(run.DATA + "/EE.json", "w").write("{bozuk json")
print("1) bozuk girdiler")
for cc in ("AA", "BB", "CC", "DD", "EE"):
    st = stats(); r = run.process_country(cc, time.time() + 600, st)
    print("   ", cc, r, st)
out = json.load(open(run.DATA + "/AA.json"))
check(len(out) == 30, "AA: kayıt sayısı korundu")
check(out[0]["data_quality"]["n"] == "badcoord" and out[1]["data_quality"]["n"] == "badcoord", "geçersiz koordinat 'badcoord' işaretlendi, dokunulmadı")
check(open(run.DATA + "/EE.json").read() == "{bozuk json", "bozuk JSON dosyasına dokunulmadı")
check(json.load(open(run.DATA + "/BB.json")) == {"not": "a list"}, "liste olmayan dosyaya dokunulmadı")

# 2) hata enjeksiyonu: %35 karo hatası, tur tur tamamlanmalı
print("2) hata enjeksiyonu (%35 karo hatası)")
json.dump(copy.deepcopy(base), open(run.DATA + "/FF.json", "w"), ensure_ascii=False)
fail_rate["p"] = 0.35
for rnd in range(1, 12):
    st = stats(); r = run.process_country("FF", time.time() + 600, st)
    print(f"   tur {rnd}: {r} {st}")
    if r == "done":
        break
fail_rate["p"] = 0.0
check(r == "done", "hatalara rağmen ülke sonunda tamamlandı")
out = json.load(open(run.DATA + "/FF.json"))
check(len(out) == len(base) and [x["id"] for x in out] == [x["id"] for x in base], "kayıt sayısı ve sırası aynı")
print("   ertelenen kayıt:", st["pending"], "| işlenmemiş:", sum(1 for x in out if x.get("data_quality", {}).get("v") != 1))
st = stats(); r = run.process_country("FF", time.time() + 600, st)      # yeni geçiş (hatasız)
out = json.load(open(run.DATA + "/FF.json"))
check(r == "done" and all(x.get("data_quality", {}).get("v") == config.VERSION for x in out), "ertelenen kayıtlar bir sonraki geçişte eksiksiz işlendi")

# 3) süre dolumu: hiçbir şey bozulmadan 'partial'
print("3) süre dolumu")
json.dump(copy.deepcopy(base), open(run.DATA + "/GG.json", "w"), ensure_ascii=False)
st = stats(); r = run.process_country("GG", time.time() - 1, st)
check(r == "partial" and st["records"] == 0, "süre dolmuşsa partial döner, kayıt işlemez")
out = json.load(open(run.DATA + "/GG.json"))
check(len(out) == len(base), "partial sonrası dosya geçerli ve eksiksiz")

# 4) içerik doğruluğu
print("4) içerik doğruluğu")
out = json.load(open(run.DATA + "/FF.json"))
items = [i for r in out for i in r["nearby"]]
check(items and all(i["lat"] != 0 and i["lng"] != 0 for i in items), "hiçbir nearby öğesinde lat/lng=0 yok")
check(all(i["name"] for i in items), "hiçbir nearby öğesinin adı boş değil")
check(all("_n" not in i for i in items), "geçici '_n' alanı kayıtta kalmadı")
check(all(i["km"] >= 0 for i in items), "mesafeler negatif değil")
r0 = next(r for r in out if r["nearby"])
for i in r0["nearby"]:
    d = run.nb_mod.haversine_m(r0["latitude"], r0["longitude"], i["lat"], i["lng"]) / 1000
    assert abs(d - i["km"]) < 0.011, (i, d)
check(True, "km değeri koordinattan yeniden hesapla tutuyor (±10 m)")
check(all(i.get("conf") == "assumed" for i in items if i["type"] == "TOILET" and i.get("conf")), "sadece 'assumed' işareti var")
check(all(i["sub"] in ("mosque", "fuel", "toilet") for i in items if i["type"] == "TOILET"), "WC türleri: tuvalet/cami/akaryakıt")
check(not any("nearbyJson" in r for r in out), "nearbyJson silindi")
check(not any(run.is_generic(r["name_local"]) for r in out if r["data_quality"]["n"] == "gen"), "üretilen adlar genel isim değil")
names = [r["name"]["tr"] for r in out if r["data_quality"]["n"] == "gen"]
check(len(names) == len(set(names)), "üretilen adlarda çakışma yok")
check(all(set(r["name"]) >= {"tr", "en", "de", "ru", "ar"} for r in out if r["data_quality"]["n"] == "gen"), "5 dilin hepsinde ad var")
before = {r["id"]: r for r in base}
kept = [r for r in out if r["data_quality"]["n"] == "orig"]
check(all(r["name_local"] == before[r["id"]]["name_local"] for r in kept), "gerçek adlı kayıtların adına dokunulmadı")

# 5) paralellik
check(inflight["max"] >= 2, f"istekler paralel çalıştı (en çok {inflight['max']} eşzamanlı)")

# 6) git + main() uçtan uca
print("5) git + main() uçtan uca")
def sh(*a, cwd=None): return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout
g = tempfile.mkdtemp()
sh("git", "init", "--bare", "-b", "main", g + "/remote.git")
sh("git", "clone", g + "/remote.git", g + "/work")
os.makedirs(g + "/work/data")
json.dump(copy.deepcopy(base[:150]), open(g + "/work/data/TR.json", "w"), ensure_ascii=False, indent=2)
json.dump(copy.deepcopy(base[150:300]), open(g + "/work/data/DE.json", "w"), ensure_ascii=False, indent=2)
sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A", cwd=g + "/work")
sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init", cwd=g + "/work")
sh("git", "push", "origin", "main", cwd=g + "/work")
for target in ("data-fix",):
    gh_out = g + "/gh_output"; open(gh_out, "w").close()
    run.REPO = g + "/work"; run.DATA = g + "/work/data"; run.STATE = g + "/work/bot-state"; run.BRANCH = target
    os.environ["GITHUB_OUTPUT"] = gh_out
    run.main()
    out_txt = open(gh_out).read()
    check("restart=true" in out_txt, "1. tur: restart=true yazıldı")
    log = sh("git", "log", "--oneline", f"origin/{target}", cwd=g + "/work") if False else sh("git", "--git-dir", g + "/remote.git", "log", "--oneline", target)
    check("TR düzeltildi" in log and "DE düzeltildi" in log, "ülke başına commit uzak dalda")
    check("bot-state/global.json" in sh("git", "--git-dir", g + "/remote.git", "ls-tree", "-r", "--name-only", target), "durum dosyası uzak dalda")
    open(gh_out, "w").close()
    run.main()
    check("restart=false" in open(gh_out).read(), "2. tur: yapılacak iş yok -> restart=false (boşa dönmez)")
check("main" in sh("git", "--git-dir", g + "/remote.git", "branch"), "main dalına dokunulmadı")
check("düzeltildi" not in sh("git", "--git-dir", g + "/remote.git", "log", "--oneline", "main"), "main dalında bot commit'i yok")
print(f"\nTÜM KONTROLLER GEÇTİ ({ok})")
