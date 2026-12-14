"""Overpass istemcisi: sunucu havuzu, geçici yasaklama (boş beklemeyi önler), ağır sorguyu bölme."""
import random
import threading
import time

import requests

from . import config

_lock = threading.Lock()
_ban = {}           # url -> bu zamana kadar kullanma
_inflight = {}      # url -> şu an süren istek sayısı
_slots = {}         # url -> eşzamanlı istek kapısı (sunucu başına config.ENDPOINT_SLOTS): 429 yememek için


class OverpassError(Exception):
    pass


class QueryTooHeavy(OverpassError):
    pass


class OverpassDown(OverpassError):
    """Tüm sunucular erişilemiyor: karo hatası sayılmaz, sonra yeniden denenir."""


def _pick(offset):
    """Yasaklı olmayan sunucular arasında en az meşgul olanı seçer (hepsi eşit yüklenir = en yüksek hız)."""
    urls = config.ENDPOINTS
    now = time.time()
    with _lock:
        ok = [(_inflight.get(u, 0), (k - offset) % len(urls), u) for k, u in enumerate(urls) if _ban.get(u, 0) <= now]
        if ok:
            return min(ok)[2], 0.0
        u = min(urls, key=lambda x: _ban.get(x, 0))
        return u, max(0.0, _ban[u] - now)


def _slot(url):
    with _lock:
        sem = _slots.get(url)
        if sem is None:
            sem = _slots[url] = threading.BoundedSemaphore(max(1, config.ENDPOINT_SLOTS))
    return sem


def _ban_for(url, secs):
    with _lock:
        _ban[url] = max(_ban.get(url, 0), time.time() + secs)


class Overpass:
    def __init__(self, offset=0, log=print, max_attempts=10):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = config.USER_AGENT
        self.s.headers["Accept-Encoding"] = "gzip"
        self.offset = offset
        self.log = log
        self.max_attempts = max_attempts
        self.deadline = None

    def _check(self):
        if self.deadline and time.time() > self.deadline:
            raise OverpassError("süre doldu")

    def query(self, ql):
        last, n504 = None, 0
        for n in range(self.max_attempts):
            self._check()
            url, wait = _pick(self.offset)
            if wait > 45:                              # hepsi uzun süre yasaklı: boşuna bekleme
                raise OverpassDown(f"tüm sunucular erişilemiyor ({int(wait)} sn yasak): {last}")
            if wait:
                time.sleep(wait)
                self._check()
            sem = _slot(url)
            with _lock:
                _inflight[url] = _inflight.get(url, 0) + 1
            try:
                with sem:
                    r = self.s.post(url, data={"data": ql}, timeout=(15, config.QUERY_TIMEOUT_S + 15))
                if r.status_code == 200:
                    j = r.json()
                    remark = (j.get("remark") or "").lower()
                    if "runtime error" in remark or "out of memory" in remark or "timed out" in remark:
                        raise QueryTooHeavy(remark)
                    return j.get("elements", [])
                last = f"HTTP {r.status_code}"
                if r.status_code == 400:
                    raise OverpassError("400 " + r.text[:200])
                if r.status_code == 504:
                    n504 += 1
                    if n504 >= 2:                      # sunucu iki kez zaman aşımına uğradı: sorgu büyük
                        raise QueryTooHeavy("504 x2")
                    _ban_for(url, 10)
                elif r.status_code == 429:
                    _ban_for(url, min(max(float(r.headers.get("Retry-After", 0) or 0), 20), 120))   # kısa ban: sınır açılınca hemen devam
                else:
                    _ban_for(url, 90)
            except OverpassError:
                raise
            except (requests.RequestException, ValueError) as e:
                host = url.split("/")[2]
                last = f"{host}: {type(e).__name__}: {str(getattr(e, 'args', [''])[0])[-260:]}"
                self.log("  . bağlantı hatası", last)
                _ban_for(url, 1800)
            finally:
                with _lock:
                    _inflight[url] = max(0, _inflight.get(url, 1) - 1)
            time.sleep(random.random() * 0.5)
        raise OverpassError(f"başarısız: {last}")


def split_bbox(b):
    s, w, n, e = b
    ms, mw = (s + n) / 2, (w + e) / 2
    return [(s, w, ms, mw), (s, mw, ms, e), (ms, w, n, mw), (ms, mw, n, e)]


def fetch(client, make_ql, bbox, depth=0):
    """Ağır sorguda bbox'ı 4'e bölerek dener; öğeleri tekilleştirir."""
    try:
        return client.query(make_ql(bbox))
    except QueryTooHeavy:
        if depth >= 3:
            raise
        seen, out = set(), []
        for part in split_bbox(bbox):
            for el in fetch(client, make_ql, part, depth + 1):
                k = (el.get("type"), el.get("id"))
                if k not in seen:
                    seen.add(k)
                    out.append(el)
        return out
