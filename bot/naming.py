"""Genel isim tespiti, 5 dilde isim kurma ve aynı yerleşimdeki çakışmaları çözme."""
import re
from collections import defaultdict

from . import config
from .geo import bearing_deg, dir_index, haversine_m
from .i18n import DIRS, WRAP, pick

GENERIC = {
    "tent", "tents", "camp", "camping", "campsite", "camp site", "wild camping", "wild camp",
    "wildcamping", "wildcamp", "place for tent", "place for tents", "tent place", "tent site",
    "tent spot", "tent pitch", "camp spot", "camping spot", "camping place", "camping area",
    "camp area", "campground", "camp ground", "free camping", "freecamping", "stealth camping",
    "wild camping spot", "spot", "pitch", "parking", "bivouac", "bivak", "backcountry", "nice",
    "nice place", "good place", "çadır", "cadir", "çadırlar", "çadır alanı", "çadır yeri", "kamp",
    "kamp yeri", "kampyeri", "kamp alanı", "kamp alani", "kamp noktası", "kamp yerı", "none", "null",
    "unnamed", "noname", "no name", "tent area", "camping spot",
}
_PERSON = re.compile(r"^\d+\s*(person|people|persons|pax|kişi|kisi)\b", re.I)


def is_generic(name):
    if name is None:
        return True
    s = str(name).strip().lower()
    if not s:
        return True
    if _PERSON.match(s):
        return True
    letters = re.sub(r"[\d\W_]+", " ", s, flags=re.U).strip()
    if not letters:
        return True                       # sadece rakam/işaret
    if letters in GENERIC:
        return True
    return len(letters.replace(" ", "")) <= 2


def compose(lang, meta, use_qual=False, dirw=None, ordn=0):
    core = pick(meta["base"], lang)
    if use_qual and meta.get("q"):
        core = f"{core} – {pick(meta['q'], lang)}"
    name = WRAP[lang].format(core) if meta["k"] == "place" else core
    if dirw is not None:
        name += f" ({DIRS[lang][dirw]})"
    if ordn:
        name += f" {ordn}"
    return name


def final_names(meta_by_id, pos_by_id):
    """{id: meta} -> {id: (use_qual, dirw, ordn)}; aynı tr adı taşıyanları ayırır."""
    plan = {}
    groups = defaultdict(list)
    for i, m in meta_by_id.items():
        groups[(m["k"], pick(m["base"], "tr").lower())].append(i)
    for ids in groups.values():
        if len(ids) == 1:
            plan[ids[0]] = (False, None, 0)
            continue
        st = {i: [bool(meta_by_id[i].get("q")), None, 0] for i in ids}

        def label(i):
            return compose("tr", meta_by_id[i], st[i][0], st[i][1], st[i][2]).lower()

        def collide():
            c = defaultdict(list)
            for i in ids:
                c[label(i)].append(i)
            return [v for v in c.values() if len(v) > 1]

        for grp in collide():                      # 2. adım: yön
            for i in grp:
                m = meta_by_id[i]
                anchor = m["qpos"] if st[i][0] else m["pos"]
                la, lo = pos_by_id[i]
                if haversine_m(la, lo, anchor[0], anchor[1]) > 50:
                    st[i][1] = dir_index(bearing_deg(anchor[0], anchor[1], la, lo))
        for grp in collide():                      # 3. adım: sıra numarası
            for n, i in enumerate(sorted(grp, key=lambda k: pos_by_id[k])):
                st[i][2] = n + 1 if n else 0
        for i in ids:
            plan[i] = tuple(st[i])
    return plan


def apply_name(rec, meta, plan_item, cc):
    use_q, dirw, ordn = plan_item
    nm = {l: compose(l, meta, use_q, dirw, ordn) for l in config.LANGS}
    loc = nm[config.LOCAL_LANG.get(cc, "en")]
    rec["name"] = dict(nm)
    rec["name_local"] = loc
    rec["nameJson"] = {"en": nm["en"], "tr": nm["tr"], "local": loc, "de": nm["de"], "ru": nm["ru"], "ar": nm["ar"]}
