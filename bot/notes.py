"""notes alanlarındaki YAKIN ÇEVRE satırını ve details.nearbyFacilities'i yeniler."""
from . import config
from .i18n import FACILITY, NEARBY_LABEL, nearby_line

LABELS = tuple(v + ":" for v in NEARBY_LABEL.values())
FAC_KM = {"MARKET": 5, "FUEL": 5, "PHARMACY": 5, "WATER": 5, "TOILET": 5, "WORSHIP": 5,
          "HOSPITAL": 25, "POLICE": 25}


LOC_LABELS = ("KONUM:", "LOCATION:", "LAGE:", "РАСПОЛОЖЕНИЕ:", "الموقع:")


def replace_line(text, new_line):
    """Eski bloklar üst üste birikmişse (iki KONUM satırı) ilk eski bloğu at; tüm eski
    YAKIN ÇEVRE satırlarını sil, yenisini ilk bulunan yere koy."""
    if not isinstance(text, str):
        return text
    lines = text.split("\n")
    locs = [i for i, l in enumerate(lines) if l.startswith(LOC_LABELS)]
    if len(locs) >= 2:
        del lines[locs[0]:locs[1]]
    idx = [i for i, l in enumerate(lines) if l.startswith(LABELS)]
    if not idx:
        if new_line:
            lines.insert(1 if lines and lines[0] else len(lines), new_line)
    else:
        for j in reversed(idx[1:]):
            del lines[j]
        if new_line:
            lines[idx[0]] = new_line
        else:
            del lines[idx[0]]
    return "\n".join(lines)


def update_notes(rec, nb):
    lines = {l: nearby_line(nb, l) for l in config.LANGS}
    notes = rec.get("notes") if isinstance(rec.get("notes"), dict) else None
    i18n = notes.get("description_i18n") if notes else None
    n5 = rec.get("notes_5lang") if isinstance(rec.get("notes_5lang"), dict) else None
    if notes and isinstance(notes.get("description"), str):
        notes["description"] = replace_line(notes["description"], lines["tr"])
    if isinstance(i18n, dict):
        for l in config.LANGS:
            if l in i18n:
                i18n[l] = replace_line(i18n[l], lines[l])
    if n5 is not None:
        tr_old = n5.get("tr")
        for l in config.LANGS:
            if l not in n5:
                continue
            # 5lang içindeki "tr metninin kopyası" olan diller, varsa gerçek çeviriden beslenir
            if l != "tr" and isinstance(i18n, dict) and i18n.get(l) and n5[l] == tr_old:
                n5[l] = i18n[l]
            else:
                n5[l] = replace_line(n5[l], lines[l])


def update_facilities(rec, nb):
    d = rec.get("details")
    if not isinstance(d, dict) or "nearbyFacilities" not in d:
        return
    keep = [f for f in d["nearbyFacilities"] if isinstance(f, dict) and f.get("en") == "Food/Restaurant"]
    got = []
    for cat, lim in FAC_KM.items():
        if any(i["type"] == cat and i["km"] <= lim for i in nb):
            got.append(dict(FACILITY[cat]))
    d["nearbyFacilities"] = got + keep
