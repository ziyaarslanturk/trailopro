"""Ana döngü: ülkeleri sırayla tarar, düzeltir, kaydeder, git'e yazar."""
import collections
import datetime as dt
import itertools
import json
import math
import os
import subprocess
import signal
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from . import config, gitsync, nearby as nb_mod, notes, poistore
from .compact import write_country
from .geo import valid_coord, deg_margin
from .naming import apply_name, final_names, is_generic
from .osmdata import local_ql, parse, wide_ql
from .overpass import Overpass, OverpassDown, OverpassError, fetch

REPO = os.path.abspath(os.getenv("REPO_DIR", "."))
DATA = os.path.join(REPO, os.getenv("DATA_SUBDIR", "data"))
STATE = os.path.join(REPO, "bot-state")
BRANCH = os.getenv("TARGET_BRANCH", "main")
ONLY = [x.strip().upper() for x in os.getenv("ONLY", "").split(",") if x.strip()]
TODAY = dt.date.today().isoformat()


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def jload(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jsave(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)


# ---------------------------------------------------------------- git
def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r


def commit_push(msg):
    if not os.path.isdir(os.path.join(REPO, ".git")):
        return
    git("config", "user.name", "trailopro-bot", check=False)
    git("config", "user.email", "trailopro-bot@users.noreply.github.com", check=False)
    git("add", "-A", "--", os.path.relpath(DATA, REPO), check=False)
    git("add", "-A", "--", "bot-state", check=False)
    git("add", "-A", "--", "yeni-kamp", check=False)            # yeni kamp botunun silinen/işlenen dosyaları
    git("add", "-A", "--", config.POI_DIR, check=False)         # bot onaylı yakın yerler (harita)
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        return
    git("commit", "-m", msg)
    for n in range(4):
        r = git("push", "origin", f"HEAD:{BRANCH}", check=False)
        if r.returncode == 0:
            log("  push tamam")
            return
        log("  push reddedildi, rebase deneniyor:", r.stderr.strip()[:120])
        if git("pull", "--rebase", "origin", BRANCH, check=False).returncode:
            git("rebase", "--abort", check=False)
            try:        # aynı ülke dosyasını başka bot da değiştirdiyse: bizim sürüm + uzaktaki yeni kayıtlar birleştirilir
                gitsync.resolve(git, REPO, BRANCH, log)
            except Exception as e:
                log("  ! birleştirme hatası:", str(e)[:200])
                time.sleep(20)
    log("  ! push başarısız; veri diskte, sonraki turda yeniden denenecek")


# ---------------------------------------------------------------- kayıt işleme
def _cur_generic(rec):
    names = [rec.get("name_local")]
    if isinstance(rec.get("name"), dict):
        names += list(rec["name"].values())
    return all(is_generic(n) for n in names)


def needs_work(rec, deferred):
    if not isinstance(rec, dict) or rec.get("id") in deferred:
        return False
    dq = rec.get("data_quality")
    if not isinstance(dq, dict) or dq.get("v") != config.VERSION:
        return True
    try:
        age = (dt.date.today() - dt.date.fromisoformat(dq.get("d", "1970-01-01"))).days
    except ValueError:
        return True
    return age >= config.REFRESH_DAYS


def set_facility_dist(rec, nb):
    """Uygulamanın okuduğu facility_dist alanı: en yakın WC ve içme suyu (metre). Metin ayrıştırmasından güvenilirdir."""
    fd = {}
    for cat, key in (("TOILET", "wc"), ("WATER", "drinkingWater")):
        km = [i["km"] for i in nb if i["type"] == cat]
        if km and 0 < min(km) * 1000 <= 50000:
            fd[key] = max(1, int(round(min(km) * 1000)))
    if fd:
        rec["facility_dist"] = fd
    else:
        rec.pop("facility_dist", None)


def fix_record(rec, pois, side, cc):
    lat, lon = rec.get("latitude"), rec.get("longitude")
    dq = {"v": config.VERSION, "d": TODAY, "src": "OSM"}
    if not valid_coord(lat, lon):
        dq["n"] = "badcoord"
        rec["data_quality"] = dq
        return
    rid = str(rec.get("id", ""))
    extra = poistore.approved_pois(cc)           # bot onaylı yakın yerler her taramada havuza katılır
    b = nb_mod.scan(lat, lon, pois + extra if extra else pois)
    nb = nb_mod.build_nearby(b)
    rec["nearby"] = nb
    notes.update_notes(rec, nb)
    set_facility_dist(rec, nb)
    for i in nb:
        for k in ("_n", "_nm", "_s"):             # geçici alanlar kayda yazılmaz
            i.pop(k, None)
    if rid in side["names"]:
        dq["n"] = "gen"
    elif _cur_generic(rec):
        meta = nb_mod.name_candidate(b, rid[1:])
        if meta:
            side["names"][rid] = meta
            apply_name(rec, meta, (False, None, 0), cc)
            dq["n"] = "gen"
        else:
            dq["n"] = "unres"
    else:
        dq["n"] = "orig"
    rec["data_quality"] = dq


def finalize_names(data, side, cc):
    pos = {r["id"]: (r["latitude"], r["longitude"]) for r in data
           if isinstance(r, dict) and r.get("id") in side["names"] and valid_coord(r.get("latitude"), r.get("longitude"))}
    metas = {i: side["names"][i] for i in pos}
    plan = final_names(metas, pos)
    for rec in data:                             # aynı id'li yinelenen kayıt olsa da hepsi güncellenir
        if isinstance(rec, dict) and rec.get("id") in plan:
            apply_name(rec, metas[rec["id"]], plan[rec["id"]], cc)


# ---------------------------------------------------------------- tarama
def bbox_of(recs, margin):
    lats = [r["latitude"] for r in recs]
    lons = [r["longitude"] for r in recs]
    mid = (min(lats) + max(lats)) / 2
    dlat, dlon = deg_margin(mid, margin * 111320.0)
    return (max(-90, min(lats) - dlat), max(-180, min(lons) - dlon),
            min(90, max(lats) + dlat), min(180, max(lons) + dlon))


_tl = threading.local()
_cnt = itertools.count()
DEADLINE = [0.0]


def get_client():
    """İş parçacığı başına bir istemci; her biri farklı sunucudan başlar."""
    if not hasattr(_tl, "c"):
        _tl.c = Overpass(offset=next(_cnt), log=log)
    _tl.c.deadline = DEADLINE[0]
    return _tl.c


def tile_task(wk, recs, wide_cache, wlocks, wide_recs):
    """Bir iş parçacığında: geniş (hastane/polis/yerleşim) + yerel (WC/su/...) verisini çek."""
    if time.time() > DEADLINE[0]:
        return ("skip", None)
    try:
        with wlocks[wk]:
            if wk not in wide_cache:
                wide_cache[wk] = parse(fetch(get_client(), wide_ql, bbox_of(wide_recs[wk], config.WIDE_MARGIN_DEG)))
        local = parse(fetch(get_client(), local_ql, bbox_of(recs, config.LOCAL_MARGIN_DEG)))
        return ("ok", local + wide_cache[wk])
    except OverpassDown as e:
        return ("net", str(e))
    except OverpassError as e:
        return ("err", str(e))
    except Exception as e:                       # ağ dışı beklenmeyen hata da kaydı bozmasın
        return ("err", repr(e))


def process_country(cc, deadline, stats):
    DEADLINE[0] = deadline
    stats["pending"] = 0
    path = os.path.join(DATA, f"{cc}.json")
    data = jload(path, None)
    if not isinstance(data, list) or not data or not all(isinstance(r, dict) for r in data[:50]):
        log(f"{cc}: kamp listesi değil, atlandı")
        return "skip"
    side = jload(os.path.join(STATE, f"{cc}.json"), {})
    side.setdefault("names", {})
    side.setdefault("fails", {})
    side.setdefault("deferred", [])
    deferred = set(side["deferred"])
    ok_coord = lambda r: valid_coord(r.get("latitude"), r.get("longitude"))
    for r in data:                               # geçersiz koordinatlılar işaretlensin
        if needs_work(r, deferred) and not ok_coord(r):
            fix_record(r, [], side, cc)
    todo = [r for r in data if needs_work(r, deferred) and ok_coord(r)]
    log(f"{cc}: {len(data)} kayıt, işlenecek {len(todo)}")

    wide_groups, wide_recs = {}, {}
    for r in todo:
        wk = (math.floor(r["latitude"] / config.WIDE_CELL_DEG), math.floor(r["longitude"] / config.WIDE_CELL_DEG))
        lk = (math.floor(r["latitude"] / 0.2), math.floor(r["longitude"] / 0.2))
        wide_groups.setdefault(wk, {}).setdefault(lk, []).append(r)
        wide_recs.setdefault(wk, []).append(r)
    tiles = []
    for wk in sorted(wide_groups):            # seyrek komşu karolar tek sorguda birleşir: daha az istek = daha hızlı
        cur = None
        for lk, recs in sorted(wide_groups[wk].items()):
            if cur:
                lats = [k[0] for k in cur["lks"]] + [lk[0]]
                lons = [k[1] for k in cur["lks"]] + [lk[1]]
                if ((max(lats) - min(lats) + 1) * 0.2 <= config.MERGE_SPAN_DEG
                        and (max(lons) - min(lons) + 1) * 0.2 <= config.MERGE_SPAN_DEG
                        and len(cur["recs"]) + len(recs) <= config.MERGE_MAX_RECS):
                    cur["lks"].append(lk)
                    cur["recs"] = cur["recs"] + recs
                    continue
                tiles.append((wk, cur["lks"][0], cur["recs"]))
            cur = {"lks": [lk], "recs": list(recs)}
        if cur:
            tiles.append((wk, cur["lks"][0], cur["recs"]))
    total = len(tiles)
    left = collections.Counter(wk for wk, _, _ in tiles)
    wide_cache, wlocks = {}, {wk: threading.Lock() for wk in wide_groups}
    prog = {"done": 0, "ckpt": time.time(), "log": time.time()}
    sidecar = os.path.join(STATE, f"{cc}.json")

    def checkpoint():
        """Belirli aralıkla diske yaz + commit/push: iş iptal olsa/çökse de ilerleme kaybolmaz."""
        if time.time() - prog["ckpt"] < config.CKPT_MIN * 60:
            return
        prog["ckpt"] = time.time()
        try:
            write_country(path, data, log=log)
            jsave(sidecar, side)
            write_status({"done": {}}, f"{cc} {prog['done']}/{total} karo", stats)
            commit_push(f"bot: {cc} ara kayıt ({prog['done']}/{total} karo)")
        except Exception:
            log("  ! ara kayıt hatası:\n" + traceback.format_exc(limit=3))

    def run_tiles(tile_list):
        """-> (ağ hatası alan karolar, süre doldu mu)"""
        net_failed, partial, consecutive_fail = [], False, 0
        ex = ThreadPoolExecutor(max_workers=max(1, config.WORKERS))
        try:
            it, pending = iter(tile_list), collections.deque()

            def fill():
                while len(pending) < config.WORKERS * 2:
                    t = next(it, None)
                    if t is None:
                        return
                    pending.append((t, ex.submit(tile_task, t[0], t[2], wide_cache, wlocks, wide_recs)))

            fill()
            while pending:
                tile, fut = pending.popleft()
                wk, lk, recs = tile
                status, payload = fut.result()
                fill()                           # sıradaki istekler, biz işlerken zaten ağda
                left[wk] -= 1
                if left[wk] <= 0:
                    wide_cache.pop(wk, None)
                if status == "skip":
                    partial = True
                    continue
                key = f"{lk[0]}_{lk[1]}"
                if status == "net":
                    stats["net_fail"] = stats.get("net_fail", 0) + 1
                    net_failed.append(tile)
                    continue
                if status == "err":
                    stats["tile_fail"] += 1
                    consecutive_fail += 1
                    n = side["fails"][key] = side["fails"].get(key, 0) + 1
                    log(f"  ! karo {key} başarısız ({n}): {payload}")
                    if n >= 3:
                        side["deferred"] += [r["id"] for r in recs if "id" in r]
                    continue
                consecutive_fail = 0
                for r in recs:
                    try:
                        fix_record(r, payload, side, cc)
                        stats["records"] += 1
                    except Exception:
                        stats["rec_fail"] += 1
                        log(f"  ! kayıt {r.get('id')} hata:\n" + traceback.format_exc(limit=3))
                prog["done"] += 1
                if time.time() - prog["log"] > 120:
                    prog["log"] = time.time()
                    log(f"  ilerleme: {prog['done']}/{total} karo, {stats['records']} kayıt, ağ hatası {len(net_failed)}, hata {stats['tile_fail']}")
                checkpoint()
        except KeyboardInterrupt:                # GitHub iptali: bekleyen istekleri durdur, finally yazsın
            DEADLINE[0] = 1.0
            raise
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
        return net_failed, partial

    partial = False
    try:
        pass_no, batch = 0, tiles
        while batch:
            net_failed, partial = run_tiles(batch)
            if partial or not net_failed:
                break
            pass_no += 1
            if pass_no > 4 or time.time() > deadline:
                stats["net_outage"] = True       # sunucular erişilemiyor: tur erken biter, cron 6 saat sonra yeniden dener
                log(f"  ! {len(net_failed)} karo Overpass erişilemediği için sonraki tura kaldı")
                break
            wait = min(config.NET_COOLDOWN_S * pass_no, max(0, deadline - time.time()))
            log(f"  ! {len(net_failed)} karo ağ hatası aldı; {int(wait)} sn sonra yeniden denenecek (deneme {pass_no}/4)")
            time.sleep(wait)
            batch = net_failed
    finally:
        remaining = [r for r in data if needs_work(r, set(side["deferred"])) and ok_coord(r)]
        complete = not partial and not remaining
        if complete:
            finalize_names(data, side, cc)
        size, mode = write_country(path, data, log=log)
        stats["pending"] = len(side["deferred"]) if complete else 0
        if complete:
            side["fails"], side["deferred"] = {}, []      # bir sonraki turda yeniden denensin
        jsave(sidecar, side)
        log(f"{cc}: yazıldı {size/1048576:.1f} MB, kalan {len(remaining)}, notes_modu={mode}")
    return "done" if complete else "partial"


def cleanup_all(files, g, gpath, deadline):
    """Ağsız temizlik (bot/cleanup.py): her ülkeye bir kez, TR önce. Tarama beklemeden yanlış etiketleri kaldırır."""
    from .cleanup import clean_country
    cl = g.setdefault("clean", {})
    order = sorted(files, key=lambda c: (config.PRIORITY.index(c) if c in config.PRIORITY else len(config.PRIORITY), c))
    todo = [c for c in order if cl.get(c) != config.CLEAN_V]
    if not todo:
        return
    log(f"temizlik: {len(todo)} ülke")
    last, since = time.time(), 0
    for cc in todo:
        if time.time() > deadline - 600:
            break
        path = os.path.join(DATA, f"{cc}.json")
        try:
            data = jload(path, None)
            if isinstance(data, list):
                n = clean_country(data)
                if n:
                    write_country(path, data, log=log)
                    log(f"{cc}: temizlik {n} kayıt")
                    since += 1
            cl[cc] = config.CLEAN_V
        except Exception:
            log(f"{cc}: temizlik HATA\n" + traceback.format_exc(limit=3))
            continue
        if since >= 15 or (since and time.time() - last > 900):
            jsave(gpath, g)
            commit_push(f"bot: temizlik (Cami WC, etiketler) {len(cl)}/{len(order)}")
            last, since = time.time(), 0
    jsave(gpath, g)
    commit_push(f"bot: temizlik tamam {len(cl)}/{len(order)}")


def write_status(g, cc, stats):
    done = len(g.get("done", {}))
    lines = ["# Bot durumu", "", f"- Güncelleme: {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC",
             f"- Biten ülke: {done}", f"- Şu an: {cc}",
             f"- Bu turda işlenen kayıt: {stats['records']}, karo hatası: {stats['tile_fail']}, kayıt hatası: {stats['rec_fail']}"]
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "STATUS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def set_output(restart):
    p = os.getenv("GITHUB_OUTPUT")
    if p:
        with open(p, "a") as f:
            f.write(f"restart={'true' if restart else 'false'}\n")


def _term(*_):
    raise KeyboardInterrupt()


def main():
    try:
        signal.signal(signal.SIGTERM, _term)
    except (ValueError, OSError):
        pass
    t0 = time.time()
    deadline = t0 + config.RUN_BUDGET_MIN * 60
    stats = {"records": 0, "tile_fail": 0, "rec_fail": 0}
    gpath = os.path.join(STATE, "global.json")
    g = jload(gpath, {"done": {}, "cycle": 1})
    try:
        files = sorted(f[:-5] for f in os.listdir(DATA)
                       if len(f) == 7 and f.endswith(".json") and f[:2].isalpha() and f[:2].isupper())
        if ONLY:
            files = [c for c in files if c in ONLY]
        def fresh(c):
            e = g["done"].get(c)
            if not e:
                return False
            if e.get("v") != config.VERSION:          # kural sürümü değiştiyse ülke yeniden işlenir
                return False
            age = (dt.date.today() - dt.date.fromisoformat(e["d"])).days
            return age < (3 if e.get("p") else config.REFRESH_DAYS)   # ertelenen kayıt varsa 3 gün sonra tekrar
        cleanup_all(files, g, gpath, deadline)
        queue = [c for c in files if not fresh(c)]
        queue.sort(key=lambda c: (config.PRIORITY.index(c) if c in config.PRIORITY else len(config.PRIORITY), c))   # önce TR
        log(f"{len(files)} ülke dosyası, sırada {len(queue)}")
        if not queue:
            set_output(False)
            return
        for cc in queue:
            if time.time() > deadline:
                break
            try:
                st = process_country(cc, deadline, stats)
            except Exception:
                log(f"{cc}: HATA\n" + traceback.format_exc(limit=5))
                continue
            if st in ("done", "skip"):
                g["done"][cc] = ({"d": TODAY, "p": stats.get("pending", 0), "v": config.VERSION} if st == "done"
                                 else {"d": TODAY, "v": config.VERSION})
                jsave(gpath, g)
                write_status(g, cc, stats)
                commit_push(f"bot: {cc} düzeltildi ({len(g['done'])}/{len(files)})")
        write_status(g, "-", stats)
        jsave(gpath, g)
        commit_push(f"bot: ara kayıt ({len(g['done'])}/{len(files)} ülke)")
        set_output(not stats.get("net_outage"))
    except KeyboardInterrupt:
        log("iptal sinyali: veri kaydediliyor")
        try:
            commit_push("bot: iptal sonrası kayıt")
        finally:
            set_output(False)
    except Exception:
        log("KRİTİK HATA\n" + traceback.format_exc())
        try:
            commit_push("bot: kritik hata sonrası kayıt")
        except Exception:
            pass
        set_output(time.time() - t0 > 600)


if __name__ == "__main__":
    main()
