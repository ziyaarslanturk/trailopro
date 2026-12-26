"""Yeni kamp botu: yeni-kamp/ klasöründeki işleri işler: upsert (yeni/değişen kamp), delete (kamp silme),
poi (onaylı yakın yer: onayli-poi/ + çevredeki kampların nearby listesi), biz_upsert (işletme), biz_delete (işletme).

Kullanıcı kamplarını ve işletmelerini işler.
"""
import os
import signal
import time
import traceback
import requests
import json

from . import config, geoindex, gitsync, poistore, run, yenikamp
from .compact import write_country
from .geo import valid_coord
from .osmdata import local_ql, parse, wide_ql
from .overpass import Overpass, OverpassDown, OverpassError, fetch

POLL_S = float(os.getenv("POLL_S", "900"))          # iş yoksa bekleme: 15 dk
log = run.log


def read_jobs():
    """-> [(dosya_yolu, spot)]; klasör yoksa/boşsa []. Bozuk dosya ve upsert dışı işler olduğu gibi bırakılır."""
    d = os.path.join(run.REPO, yenikamp.DIR_NAME)
    if not os.path.isdir(d):
        return []
    out = []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(d, fn)
        job = run.jload(path, None)
        if not isinstance(job, dict) or job.get("op") != "upsert":
            continue
        spot = job.get("spot")
        if isinstance(spot, dict) and spot.get("id"):
            out.append((path, spot))
    return out


_last_nominatim = [0.0]


def nominatim_cc(lat, lon):
    """Ülke kodu için hafif sorgu (Nominatim reverse, zoom=3; OSM sınırları). Bulamazsa None. Politika: en fazla 1 istek/sn."""
    wait = 1.1 - (time.time() - _last_nominatim[0])
    if wait > 0:
        time.sleep(wait)
    _last_nominatim[0] = time.time()
    try:
        r = requests.get("https://nominatim.openstreetmap.org/reverse",
                         params={"lat": f"{float(lat):.6f}", "lon": f"{float(lon):.6f}", "zoom": 3, "format": "jsonv2", "addressdetails": 1},
                         headers={"User-Agent": config.USER_AGENT, "Accept-Language": "en"}, timeout=25)
        if r.status_code == 200:
            cc = str(((r.json() or {}).get("address") or {}).get("country_code", "")).upper()
            return cc if len(cc) == 2 and cc.isalpha() else None
        log("  Nominatim HTTP", r.status_code)
    except (requests.RequestException, ValueError) as e:
        log("  Nominatim hatası:", type(e).__name__)
    return None


def overpass_codes(client, lat, lon):
    """Yedek: Overpass is_in ile sınır kodları (ağır olabilir; 504 olursa boş döner)."""
    try:
        els = client.query(f'[out:json][timeout:30];is_in({float(lat):.6f},{float(lon):.6f});'
                           f'area._["boundary"="administrative"]["admin_level"="2"];out tags;')
        return [str((e.get("tags") or {}).get("ISO3166-1", "")).upper() for e in els]
    except OverpassDown:
        raise
    except OverpassError as e:
        log("  Overpass ülke sorgusu hatası:", str(e)[:100])
        return []


def locate(client, spot):
    """Kampın/İşletmenin bulunduğu ülkenin kodu (data/<KOD>.json olan); bulunamazsa None."""
    lat = spot.get("latitude", spot.get("lat"))
    lon = spot.get("longitude", spot.get("lng"))
    if not valid_coord(lat, lon):
        return None
    has = lambda c: len(c) == 2 and c.isalpha() and os.path.exists(os.path.join(run.DATA, c + ".json"))
    cc = nominatim_cc(lat, lon)
    if cc and has(cc):
        return cc
    if not cc:
        try:
            codes = [c for c in overpass_codes(client, lat, lon) if len(c) == 2 and c.isalpha()]
        except OverpassDown:
            codes = []
        found = next((c for c in codes if has(c)), None)
        if found:
            return found
        if codes:
            cc = codes[0]
    hint = str(spot.get("countryCode") or spot.get("country_code") or "").upper()
    if has(hint):
        return hint
    near = geoindex.nearest_file(float(lat), float(lon), cc or None)   # ağ sorguları başarısız / dosya adı ülke kodundan farklı (US_WEST)
    if near and os.path.exists(os.path.join(run.DATA, near + ".json")):
        log(f"  ülke ağdan bulunamadı, en yakın dosyadan: {near}")
        return near
    log(f"  ülke bulunamadı ({lat},{lon}); Nominatim={cc!r}, ipucu={hint!r}")
    return None


def enrich_payload(client, rec):
    wide = parse(fetch(client, wide_ql, run.bbox_of([rec], config.WIDE_MARGIN_DEG)))
    local = parse(fetch(client, local_ql, run.bbox_of([rec], config.LOCAL_MARGIN_DEG)))
    return local + wide


def read_ops():
    """-> [(dosya_yolu, iş)] : upsert / delete / poi / biz_upsert / biz_delete. Bozuk dosya ve tanınmayan işler olduğu gibi bırakılır."""
    d = os.path.join(run.REPO, yenikamp.DIR_NAME)
    if not os.path.isdir(d):
        return []
    out = []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(d, fn)
        job = run.jload(path, None)
        if isinstance(job, dict) and job.get("op") in ("upsert", "delete", "poi", "biz_upsert", "biz_delete"):
            out.append((path, job))
    return out


def _cc_ok(cc):
    cc = str(cc or "").strip().upper()
    return cc if len(cc) == 2 and cc.isalpha() and os.path.exists(os.path.join(run.DATA, cc + ".json")) else None


def _prefix_cc(rid):
    """'TR:n648...' -> ('TR', 'n648...') ; önek yoksa (None, rid)"""
    rid = str(rid or "")
    if ":" in rid:
        a, b = rid.split(":", 1)
        return (a.upper() if len(a) == 2 and a.isalpha() else None), b
    return None, rid


class _State:
    """Bir turda ülke başına bir kez yüklenir, değiştiyse bir kez yazılır."""

    def __init__(self):
        self.c = {}

    def get(self, cc):
        if cc not in self.c:
            data = run.jload(os.path.join(run.DATA, f"{cc}.json"), None)

            # İşletmelerin de eklenebileceği yapı (liste veya dict)
            is_flat = isinstance(data, list)
            if not is_flat and not isinstance(data, dict):
                log(f"{cc}: kamp listesi veya obje değil, atlandı")
                self.c[cc] = None
            else:
                spots = []
                businesses = []
                wrapper = False

                if is_flat:
                    spots = data
                else:
                    spots_key = next((k for k in ("spots", "campsites", "data", "sites") if isinstance(data.get(k), list)), "spots")
                    spots = data.get(spots_key, [])
                    businesses = data.get("businesses", []) if isinstance(data.get("businesses"), list) else []
                    wrapper = data

                side = run.jload(os.path.join(run.STATE, f"{cc}.json"), {})
                for k, v in (("names", {}), ("fails", {}), ("deferred", [])):
                    side.setdefault(k, v)
                self.c[cc] = {"data": spots, "biz": businesses, "wrapper": wrapper, "side": side, "dirty": False, "names": False, "paths": []}
        return self.c[cc]


def _find_cc(client, job, rid_cc, lat, lon):
    """İş hangi ülke dosyasında? Sıra: iş içindeki kod / kimlik öneki -> koordinattan sınır."""
    for c in (job.get("countryCode"), job.get("country_code"), rid_cc):
        if _cc_ok(c):
            return _cc_ok(c)
    if valid_coord(lat, lon):
        return locate(client, {"lat": lat, "lng": lon})
    return None


def do_delete(client, job, states, free):
    rid_cc, bare = _prefix_cc(job.get("id"))
    if not bare:
        return True
    cand = [c for c in (_cc_ok(job.get("countryCode")), _cc_ok(rid_cc)) if c]
    lat, lon = job.get("lat", job.get("latitude")), job.get("lng", job.get("longitude"))
    tried = []
    for step in range(2):
        for cc in cand:
            if cc in tried:
                continue
            tried.append(cc)
            st = states.get(cc)
            if not st:
                continue
            keep = [r for r in st["data"] if not (isinstance(r, dict) and r.get("id") in (bare, job.get("id")))]
            if len(keep) != len(st["data"]):
                st["data"][:] = keep
                st["dirty"] = True
                dl = st["side"].setdefault("deleted", [])
                for i in (bare, job.get("id")):
                    if i and i not in dl:
                        dl.append(i)
                del dl[:-5000]
                for k in ("names", "fails"):
                    st["side"].get(k, {}).pop(bare, None)
                st["paths"].append(job["_path"])
                log(f"  {cc}: {bare} silindi")
                return True
        if step == 0:                                   # önekle bulunamadıysa koordinattan ülkeyi bul
            if not valid_coord(lat, lon):
                break
            cc = locate(client, {"lat": lat, "lng": lon})
            if not cc:
                return False                            # ülke bulunamadı: dosya kalsın, sonra denenir
            cand = [cc]
    free.append(job["_path"])                           # hiçbir ülkede yok: zaten silinmiş, iş tamam
    log(f"  {bare} zaten yok, silme işi kapatıldı")
    return True


def do_poi(client, job, states, free):
    poi = job.get("poi") if isinstance(job.get("poi"), dict) else None
    if not poi or not valid_coord(poi.get("lat"), poi.get("lng")) or not poi.get("id"):
        log(f"  geçersiz poi, dosya kaldı: {os.path.basename(job['_path'])}")
        return False
    nt = poistore.norm_type(poi.get("type"))
    if not nt:
        log(f"  tanınmayan poi türü {poi.get('type')!r}, dosya kaldı: {os.path.basename(job['_path'])}")
        return False
    rid_cc, _ = _prefix_cc(poi.get("campId"))
    cc = _find_cc(client, poi, rid_cc, poi["lat"], poi["lng"])
    if not cc:
        log(f"  poi için ülke dosyası bulunamadı, dosya kaldı: {os.path.basename(job['_path'])}")
        return False
    st = states.get(cc)
    if not st:
        return False
    rec = poistore.add(cc, poi, *nt)
    n = poistore.apply_to_data(st["data"], rec)
    st["dirty"] = st["dirty"] or n > 0
    st["paths"].append(job["_path"])
    log(f"  {cc}: poi {rec['id']} ({rec['type']}) onaylandı, {n} kampın yakın yerlerine eklendi")
    return True


def _save_state(cc, st):
    """Dosyayı kaydeder. İşletmeler varsa uygun formata dönüştürür."""
    wrapper = st["wrapper"]
    spots = st["data"]
    businesses = st["biz"]

    if wrapper is False and not businesses:
        out = spots
    else:
        out = wrapper if wrapper is not False else {}
        spots_key = next((k for k in ("spots", "campsites", "data", "sites") if isinstance(out.get(k), list)), "spots")
        out[spots_key] = spots
        if businesses or "businesses" in out:
            out["businesses"] = businesses

    p = os.path.join(run.DATA, f"{cc}.json")
    if not os.path.exists(p) and os.path.exists(os.path.join(run.DATA, f"{cc}.json.gz")):
        p = os.path.join(run.DATA, f"{cc}.json.gz")
        import gzip
        op = gzip.open
    else:
        op = open

    os.makedirs(os.path.dirname(p), exist_ok=True)
    with op(p, "wt", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)


def run_once(client):
    """Bir tur. -> ilerleme (işlenip klasörden silinen dosya sayısı). Sıra: upsert -> poi -> delete -> biz_*."""
    ops = read_ops()
    if not ops:
        return 0
    states, free, progress = _State(), [], 0
    for path, job in ops:
        job["_path"] = path
    by_cc, down = {}, False
    for path, job in [o for o in ops if o[1]["op"] == "upsert"]:
        spot = job.get("spot")
        if not (isinstance(spot, dict) and spot.get("id")) or down:
            continue
        try:
            cc = locate(client, spot)
        except OverpassDown as e:
            log("  Overpass erişilemiyor, sonra denenecek:", str(e)[:120])
            down = True
            continue
        if not cc:
            log(f"  ülke dosyası bulunamadı, dosya kaldı: {os.path.basename(path)}")
            continue
        by_cc.setdefault(cc, []).append((path, spot))

    for cc, items in sorted(by_cc.items()):
        st = states.get(cc)
        if not st:
            continue
        data, side = st["data"], st["side"]
        idx = {r.get("id"): i for i, r in enumerate(data) if isinstance(r, dict)}
        for path, spot in items:
            rec = yenikamp.to_record(spot)
            rec["country_code"] = cc[:2]
            if not valid_coord(rec.get("latitude"), rec.get("longitude")):
                log(f"  geçersiz koordinat, dosya kaldı: {os.path.basename(path)}")
                continue
            try:
                payload = enrich_payload(client, rec)
            except OverpassDown as e:
                log("  Overpass erişilemiyor, dosya kaldı:", str(e)[:120])
                continue
            except OverpassError as e:                  # zenginleştirme olmadan ekle; eski veri botu ilk taramada tamamlar
                log("  zenginleştirme başarısız, kayıt yine de eklendi:", str(e)[:150])
                payload = None
            i = idx.get(rec["id"])
            if i is None:
                data.append(rec)
                idx[rec["id"]] = len(data) - 1
                target = rec
            else:
                target = dict(data[i])
                target.update({k: v for k, v in rec.items() if not yenikamp._blank(v)})
                data[i] = target
            if payload is not None:
                try:
                    run.fix_record(target, payload, side, cc)
                except Exception:
                    log(f"  ! kayıt {rec['id']} zenginleştirme hatası:\n" + traceback.format_exc(limit=3))
            st["paths"].append(path)
            st["dirty"] = st["names"] = True

    try:
        for path, job in [o for o in ops if o[1]["op"] == "poi"]:
            do_poi(client, job, states, free)
    except OverpassDown as e:
        log("  Overpass erişilemiyor, poi işleri sonra denenecek:", str(e)[:120])

    try:
        for path, job in [o for o in ops if o[1]["op"] == "delete"]:
            do_delete(client, job, states, free)
    except OverpassDown as e:
        log("  Overpass erişilemiyor, silme işleri sonra denenecek:", str(e)[:120])

    # --- İŞLETMELER (biz_upsert, biz_delete) ---
    def remove_biz_from_others(biz_id, keep_cc=None):
        for acc, ast in states.c.items():
            if not ast or (keep_cc and acc == keep_cc):
                continue
            keep = [x for x in ast["biz"] if x.get("id") != biz_id]
            if len(keep) != len(ast["biz"]):
                ast["biz"][:] = keep
                ast["dirty"] = True
                log(f"  eski işletme kaydı silindi {biz_id} <- {acc}")

    for path, job in [o for o in ops if o[1]["op"] == "biz_upsert"]:
        b = job.get("business")
        if not b or not b.get("id"):
            continue
        try:
            cc = locate(client, b)
        except OverpassDown as e:
            log("  Overpass erişilemiyor (işletme), sonra denenecek:", str(e)[:120])
            continue
        if not cc:
            log(f"  ülke dosyası bulunamadı (işletme), dosya kaldı: {os.path.basename(path)}")
            continue
        st = states.get(cc)
        if not st:
            continue
        biz = st["biz"]
        i = next((k for k, x in enumerate(biz) if x.get("id") == b.get("id")), None)
        if i is None:
            biz.append(b)
        else:
            biz[i] = b
        remove_biz_from_others(b.get("id"), keep_cc=cc)
        st["paths"].append(path)
        st["dirty"] = True

    for path, job in [o for o in ops if o[1]["op"] == "biz_delete"]:
        bid = job.get("id")
        cc = job.get("countryCode")
        found = False
        if cc and _cc_ok(cc):
            st = states.get(_cc_ok(cc))
            if st:
                keep = [x for x in st["biz"] if x.get("id") != bid]
                if len(keep) != len(st["biz"]):
                    st["biz"][:] = keep
                    st["dirty"] = True
                    found = True
        if not found:
            for acc, ast in states.c.items():
                if not ast: continue
                keep = [x for x in ast["biz"] if x.get("id") != bid]
                if len(keep) != len(ast["biz"]):
                    ast["biz"][:] = keep
                    ast["dirty"] = True
                    found = True
        free.append(path)  # Bulunsa da bulunmasa da sil (zaten yoksa isimsiz silme başarılıdır)

    msgs = []
    index_updated = False
    for cc, st in sorted(states.c.items()):
        if not st:
            continue
        if st["dirty"]:
            if st["names"]:
                run.finalize_names(st["data"], st["side"], cc)
            _save_state(cc, st)
            index_updated = True
            run.jsave(os.path.join(run.STATE, f"{cc}.json"), st["side"])
        for p in st["paths"]:
            os.remove(p)
        progress += len(st["paths"])
        if st["paths"]:
            msgs.append(f"{cc} {len(st['paths'])}")

    for p in free:
        if os.path.exists(p):
            os.remove(p)
            progress += 1

    if index_updated:
        idx_path = os.path.join(run.DATA, "index.json")
        if os.path.exists(idx_path):
            try:
                with open(idx_path, "r", encoding="utf-8") as f:
                    idx_data = json.load(f)
                if "version" in idx_data and isinstance(idx_data["version"], int):
                    idx_data["version"] += 1
                    with open(idx_path, "w", encoding="utf-8") as f:
                        json.dump(idx_data, f, ensure_ascii=False)
            except Exception as e:
                log("index.json hatasi:", str(e))

    if progress:
        log("işlendi:", ", ".join(msgs) or "-")
        run.commit_push(f"yeni-kamp: {progress} iş işlendi ({', '.join(msgs)})")
    return progress


def main():
    stop = {"v": False}

    def _term(*_):
        stop["v"] = True
    try:
        signal.signal(signal.SIGTERM, _term)
    except (ValueError, OSError):
        pass
    deadline = time.time() + config.RUN_BUDGET_MIN * 60
    client = Overpass(offset=3, log=log)
    log(f"yeni kamp botu başladı (bekleme {int(POLL_S)} sn)")
    while time.time() < deadline and not stop["v"]:
        n = 0
        try:
            gitsync.sync(run.git, run.REPO, run.BRANCH, log)
            client.deadline = deadline
            n = run_once(client)
        except KeyboardInterrupt:
            break
        except Exception:
            log("tur hatası:\n" + traceback.format_exc(limit=4))
        if n > 0:
            continue                                   # iş vardı: beklemeden hemen tekrar bak
        wait = min(POLL_S, deadline - time.time())
        if wait <= 0:
            break
        log(f"iş yok, {int(wait)} sn bekleniyor")
        end = time.time() + wait
        while time.time() < end and not stop["v"]:
            time.sleep(min(5, max(0, end - time.time())))
    run.set_output(not stop["v"])                      # süre doldu: iş akışı kendini yeniden başlatır


if __name__ == "__main__":
    main()
