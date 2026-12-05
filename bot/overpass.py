"""Overpass istemcisi: sunucu havuzu, geçici yasaklama (boş beklemeyi önler), ağır sorguyu bölme."""
import random
import threading
import time

import requests

from . import config

_lock = threading.Lock()
_ban = {}           # url -> bu zamana kadar kullanma


class OverpassError(Exception):
    pass


class QueryTooHeavy(OverpassError):
    pass


def _pick(offset):
    urls = config.ENDPOINTS
    now = time.time()
    with _lock:
        for k in range(len(urls)):
            u = urls[(offset + k) % len(urls)]
            if _ban.get(u, 0) <= now:
                return u, 0.0
        u = min(urls, key=lambda x: _ban.get(x, 0))
        return u, max(0.0, _ban[u] - now)


def _ban_for(url, secs):
    with _lock:
        _ban[url] = max(_ban.get(url, 0), time.time() + secs)


class Overpass:
    def __init__(self, offset=0, log=print, max_attempts=10):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = config.USER_AGENT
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
            if wait:                                   # tüm sunucular yasaklıysa en kısa olanı bekle
                time.sleep(min(wait, 120))
                self._check()
            try:
                r = self.s.post(url, data={"data": ql}, timeout=(15, config.QUERY_TIMEOUT_S + 90))
                if r.status_code == 200:
                    text = r.text.strip()
                    if not text:
                        last = "boş yanıt (200)"
                        _ban_for(url, 15 + random.random() * 10)
                        time.sleep(random.random() * 2)
                        continue
                    try:
                        j = r.json()
                    except ValueError as e:
                        last = f"geçersiz JSON: {r.text[:80]!r}" if r.text else repr(e)[:80]
                        _ban_for(url, 20 + random.random() * 10)
                        time.sleep(random.random() * 2)
                        continue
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
                    _ban_for(url, 30)
                elif r.status_code == 429:
                    _ban_for(url, max(float(r.headers.get("Retry-After", 0) or 0), 60))
                else:
                    _ban_for(url, 90)
            except OverpassError:
                raise
            except (requests.RequestException, ValueError) as e:
                last = repr(e)[:120]
                _ban_for(url, 120)
            time.sleep(random.random() * 2)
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
