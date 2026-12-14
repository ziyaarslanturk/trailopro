"""Overpass kesintisi, ara commit ve GitHub iptal sinyali (SIGTERM) testleri."""
import json, os, signal, subprocess, sys, tempfile, textwrap, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
SRC = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/TR.json"
all_ = json.load(open(SRC))
base = list({r["id"]: r for r in all_[::3][:600]}.values())

tmp = tempfile.mkdtemp(); os.environ["REPO_DIR"] = tmp
from bot import run, osmdata, config, overpass
from bot.overpass import OverpassDown
import test_offline_fake as fk
run.DATA = tmp + "/data"; run.STATE = tmp + "/bot-state"; os.makedirs(run.DATA)
config.NET_COOLDOWN_S = 0
run.get_client = lambda: None
st = lambda: {"records": 0, "tile_fail": 0, "rec_fail": 0}
ok = 0
def check(c, m):
    global ok
    assert c, "BAŞARISIZ: " + m; ok += 1; print("  ✓", m)

calls = {"n": 0, "down_until": 0, "always": False}
def fetch(client, make_ql, bbox, depth=0):
    calls["n"] += 1
    if calls["always"] or calls["n"] <= calls["down_until"]:
        raise OverpassDown("test: tüm sunucular erişilemiyor")
    return fk.fake_elements(bbox, make_ql is osmdata.wide_ql)
run.fetch = fetch

print("1) geçici kesinti: ilk 80 istek 'erişilemiyor', sonra düzelir")
json.dump(base, open(run.DATA + "/AA.json", "w"), ensure_ascii=False)
calls.update(n=0, down_until=80, always=False)
s = st(); r = run.process_country("AA", time.time() + 600, s)
out = json.load(open(run.DATA + "/AA.json"))
check(r == "done", "kesinti bitince ülke eksiksiz tamamlandı")
check(s.get("net_fail", 0) > 0 and s["tile_fail"] == 0, f"ağ hataları karo hatası/ertelenme sayılmadı (net_fail={s.get('net_fail')})")
check(all(x["data_quality"]["v"] == config.VERSION for x in out), "tüm kayıtlar işlendi")

print("2) kalıcı kesinti: tur erken biter, veri bozulmaz")
json.dump(base, open(run.DATA + "/BB.json", "w"), ensure_ascii=False)
calls.update(n=0, always=True)
t = time.time(); s = st(); r = run.process_country("BB", time.time() + 600, s)
check(r == "partial" and s.get("net_outage") is True, "partial döndü, net_outage işaretlendi")
check(time.time() - t < 20, f"boşuna beklemedi ({time.time()-t:.1f} sn)")
out = json.load(open(run.DATA + "/BB.json"))
check(len(out) == len(base) and not any(x.get("data_quality") for x in out), "dosya geçerli, kayıtlara dokunulmadı")
side = json.load(open(run.STATE + "/BB.json"))
check(side["deferred"] == [] , "kesinti yüzünden hiçbir kayıt ertelenmedi")

print("3) ara commit")
json.dump(base, open(run.DATA + "/CC.json", "w"), ensure_ascii=False)
calls.update(n=0, always=False, down_until=0)
config.CKPT_MIN = 0
commits = []
run.commit_push = lambda m: commits.append(m)
s = st(); r = run.process_country("CC", time.time() + 600, s)
check(r == "done" and len(commits) >= 3, f"işlem sürerken ara commit atıldı ({len(commits)} kez, örn: {commits[0]})")
config.CKPT_MIN = 45

print("4) SIGTERM (GitHub iptali) -> veri commit edilir")
def sh(*a, cwd=None): return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout
g = tempfile.mkdtemp()
sh("git", "init", "--bare", "-b", "main", g + "/remote.git"); sh("git", "clone", g + "/remote.git", g + "/work")
os.makedirs(g + "/work/data"); json.dump(base[:300], open(g + "/work/data/TR.json", "w"), ensure_ascii=False)
G = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
sh(*G, "add", "-A", cwd=g + "/work"); sh(*G, "commit", "-m", "init", cwd=g + "/work"); sh("git", "push", "origin", "main", cwd=g + "/work")
script = textwrap.dedent(f'''
    import sys, time, os
    sys.path.insert(0, {ROOT!r}); sys.path.insert(0, {HERE!r})
    os.environ["REPO_DIR"] = {g + "/work"!r}
    from bot import run, osmdata
    import test_offline_fake as fk
    def fetch(c, mk, b, depth=0):
        time.sleep(0.4); return fk.fake_elements(b, mk is osmdata.wide_ql)
    run.fetch = fetch; run.get_client = lambda: None
    run.DATA = {g + "/work/data"!r}; run.STATE = {g + "/work/bot-state"!r}; run.BRANCH = "main"
    print("READY", flush=True)
    run.main()
''')
p = subprocess.Popen([sys.executable, "-u", "-c", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
p.stdout.readline(); time.sleep(6)
p.send_signal(signal.SIGTERM)
try:
    outp, _ = p.communicate(timeout=60)
except subprocess.TimeoutExpired:
    p.kill(); raise AssertionError("BAŞARISIZ: SIGTERM sonrası süreç kapanmadı")
log = sh("git", "--git-dir", g + "/remote.git", "log", "--oneline", "main")
check("iptal sonrası kayıt" in log, "iptal sinyalinden sonra veri uzak depoya commit edildi")
data = json.loads(sh("git", "--git-dir", g + "/remote.git", "show", "main:data/TR.json"))
check(len(data) == 300, "commit edilen dosya geçerli ve eksiksiz")
check(sum(1 for r in data if r.get("data_quality")) > 0, "iptale kadar yapılan işler kaydedildi")
print(f"\nTÜM KONTROLLER GEÇTİ ({ok})")
