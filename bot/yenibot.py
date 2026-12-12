"""Yeni kamp botu: yeni-kamp/ klasöründeki kullanıcı kamplarını işler.

Her kayıt için: (1) hangi ülke sınırları içinde olduğu OSM sınırlarından (Overpass is_in, ISO3166-1) bulunur,
(2) onaylı ülke dosyasına (data/XX.json) standart biçimde eklenir, (3) eski veri botuyla AYNI zenginleştirmeden geçer
(yakın yerler, YAKIN ÇEVRE notu 5 dilde, facility_dist, data_quality, genel adlara yerleşim adı), (4) dosya klasörden silinir.

Döngü: dosya varsa işler ve HEMEN tekrar bakar; yoksa (klasör olmasa ya da boş olsa bile hata vermez) 15 dk bekler.
Çalıştırma: python -m bot.yenibot     Süre dolunca (RUN_BUDGET_MIN) iş akışı kendini yeniden başlatır.
"""
import os
import signal
import time
import traceback

import requests

from . import config, gitsync, run, yenikamp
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
    """Kampın bulunduğu ülkenin kodu (data/<KOD>.json olan); bulunamazsa None.
    Sıra: Nominatim sınırı -> Overpass is_in sınırı -> beyan edilen countryCode (yalnız sınır hiç bulunamazsa)."""
    lat = spot.get("latitude", spot.get("lat"))
    lon = spot.get("longitude", spot.get("lng"))
    if not valid_coord(lat, lon):
        return None
    has = lambda c: len(c) == 2 and c.isalpha() and os.path.exists(os.path.join(run.DATA, c + ".json"))
    cc = nominatim_cc(lat, lon)
    if cc:
        return cc if has(cc) else None
    codes = [c for c in overpass_codes(client, lat, lon) if len(c) == 2 and c.isalpha()]
    if codes:
        return next((c for c in codes if has(c)), None)
    hint = str(spot.get("countryCode") or spot.get("country_code") or "").upper()
    return hint if has(hint) else None


def enrich_payload(client, rec):
    wide = parse(fetch(client, wide_ql, run.bbox_of([rec], config.WIDE_MARGIN_DEG)))
    local = parse(fetch(client, local_ql, run.bbox_of([rec], config.LOCAL_MARGIN_DEG)))
    return local + wide


def run_once(client):
    """Bir tur. -> ilerleme (işlenip klasörden silinen dosya sayısı)."""
    jobs = read_jobs()
    if not jobs:
        return 0
    by_cc = {}
    for path, spot in jobs:
        try:
            cc = locate(client, spot)
        except OverpassDown as e:
            log("  Overpass erişilemiyor, sonra denenecek:", str(e)[:120])
            break
        if not cc:
            log(f"  ülke dosyası bulunamadı, dosya kaldı: {os.path.basename(path)}")
            continue
        by_cc.setdefault(cc, []).append((path, spot))
    progress = 0
    for cc, items in sorted(by_cc.items()):
        file = os.path.join(run.DATA, f"{cc}.json")
        data = run.jload(file, None)
        if not isinstance(data, list):
            log(f"{cc}: kamp listesi değil, atlandı")
            continue
        sidecar = os.path.join(run.STATE, f"{cc}.json")
        side = run.jload(sidecar, {})
        for k, v in (("names", {}), ("fails", {}), ("deferred", [])):
            side.setdefault(k, v)
        idx = {r.get("id"): i for i, r in enumerate(data) if isinstance(r, dict)}
        done = []
        for path, spot in items:
            rec = yenikamp.to_record(spot)
            rec["country_code"] = cc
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
            done.append(path)
        if not done:
            continue
        run.finalize_names(data, side, cc)
        write_country(file, data, log=log)
        run.jsave(sidecar, side)
        for p in done:
            os.remove(p)
        progress += len(done)
        log(f"{cc}: {len(done)} kamp eklendi ve zenginleştirildi")
        run.commit_push(f"yeni-kamp: {cc} +{len(done)} kamp")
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
