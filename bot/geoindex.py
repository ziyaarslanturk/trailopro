"""Ağsız ülke tahmini: data/*.json içindeki kamp koordinatlarından örnek nokta dizini; en yakın kampın dosyası seçilir."""
import json
import os

from . import run
from .geo import haversine_m

MAX_KM = float(os.getenv("GEOINDEX_MAX_KM", "150"))
SAMPLE = 300
_cache = {}


def _path():
    return os.path.join(run.STATE, "geoindex.json")


def _sample(path):
    data = run.jload(path, None)
    if not isinstance(data, list):
        return []
    pts = [(r["latitude"], r["longitude"]) for r in data
           if isinstance(r, dict) and isinstance(r.get("latitude"), (int, float)) and isinstance(r.get("longitude"), (int, float))]
    step = max(1, len(pts) // SAMPLE)
    return [[round(a, 3), round(b, 3)] for a, b in pts[::step]]


def load():
    if _cache:
        return _cache
    idx = run.jload(_path(), {})
    changed = False
    for fn in sorted(os.listdir(run.DATA)):
        if not fn.endswith(".json"):
            continue
        stem, p = fn[:-5], os.path.join(run.DATA, fn)
        size = os.path.getsize(p)
        e = idx.get(stem)
        if not e or e.get("size") != size:
            idx[stem] = {"size": size, "pts": _sample(p)}
            changed = True
    if changed:
        run.jsave(_path(), idx)
    _cache.update(idx)
    return _cache


def nearest_file(lat, lon, prefix=None):
    """En yakın kampın ülke dosyası kodu (MAX_KM içinde); yoksa None. prefix verilirse yalnız o koda ait dosyalar (TR, US_*)."""
    best, bd = None, MAX_KM * 1000
    for stem, e in load().items():
        if prefix and not (stem == prefix or stem.startswith(prefix + "_")):
            continue
        for a, b in e.get("pts", []):
            d = haversine_m(lat, lon, a, b)
            if d < bd:
                best, bd = stem, d
    return best
