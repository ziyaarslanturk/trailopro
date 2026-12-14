"""Ağsız (çevrimdışı) temizlik: mevcut ülke dosyalarındaki yakın yer listesini yeni kurallara getirir.

- Cami WC (TOILET, alt tür mosque) kayıtları silinir; cami yalnız İBADETHANE/Cami olarak kalır.
- 'Cami/Mescit', 'Cami WC' gibi eski genel adlar 'Cami' olur; ham İngilizce tür adı (settlement, worship, sight, peak...)
  kalmaz, yerine Türkçe tür etiketi yazılır; her öğeye `label` (Türkçe tür etiketi) eklenir.
- Notlardaki YAKIN ÇEVRE satırı (5 dil) ve facility_dist yeniden yazılır.
Tam tarama (OSM) sırası gelince eksilen WC'ler yeniden doldurulur; bu adım onu beklemeden yanlışı hemen kaldırır.
"""
from . import poistore
from .i18n import is_generic_label, item_label, type_label

ENGLISH_RAW = {"settlement", "worship", "sight", "sights", "peak", "hill", "toilet", "toilets", "wc", "water", "center",
               "market", "fuel", "pharmacy", "hospital", "clinic", "police", "beach", "village", "town", "city",
               "hamlet", "neighbourhood", "suburb", "quarter", "mosque", "church", "viewpoint", "attraction"}


def clean_record(rec):
    """-> değişti mi"""
    nb = rec.get("nearby")
    if not isinstance(nb, list) or not nb:
        return False
    new, changed = [], False
    for it in nb:
        if not isinstance(it, dict) or "type" not in it:
            new.append(it)
            continue
        if it.get("type") == "TOILET" and (it.get("sub") == "mosque" or str(it.get("name", "")).lower() in ("cami wc", "camii wc")):
            changed = True
            continue
        name = it.get("name", "")
        raw = str(name or "").strip().lower()
        if is_generic_label(name) or raw in ENGLISH_RAW:
            want = item_label(dict(it, _n=""), "tr")
            if want != name:
                it["name"], changed = want, True
        lab = type_label(it, "tr")
        if it.get("label") != lab:
            it["label"], changed = lab, True
        new.append(it)
    if changed:
        poistore.refresh(rec, new)
    return changed


def clean_country(data):
    return sum(1 for r in data if isinstance(r, dict) and clean_record(r))
