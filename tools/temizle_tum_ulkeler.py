#!/usr/bin/env python3
"""
Trailo PRO - tum ulke dosyalarini tek seferde yedekleyip kucultur.

Akis:
  1) data/XX.json dosyalarinin her biri once yedek/ klasorune .json.gz olarak yedeklenir
     (gzip: GitHub'in 100 MB dosya siniri yuzunden buyuk ulke dosyalari ham halde yedeklenemez).
     Yedek zaten varsa ELLE DEGISTIRILMEZ (ilk, orijinal yedek korunur).
  2) Dosya temizlenir: uygulamanin hic okumadigi / tekrar eden alanlar silinir.
     Aciklama 5 dilde TEK kopya olarak kalir: notes = {"tr":..,"en":..,"de":..,"ru":..,"ar":..}
     (cevirisi Turkce ile ayni olan dil atilir). "Temel derleme (...): OSM, Open-Meteo. Dogrulanmali." gibi
     kopya uyari notlari silinir (uygulama dogrulanmamis uyarisini zaten kendisi gosterir).
  3) Dogrulama: kayit sayisi, id'ler, koordinatlar, ad, ucret, web, telefon, kategori, Turkce aciklama, her dilin
     cevirisi ve gercek notlar AYNI mi? Farkliysa dosya DEGISTIRILMEZ, hata listesine yazilir.
  4) Gecici dosyaya yazilip atomik olarak yerine konur (yarim dosya kalmaz).

Kullanim:
  python3 tools/temizle_tum_ulkeler.py                 # 5 dilli aciklama (onerilen)
  python3 tools/temizle_tum_ulkeler.py --tek-dil       # yalniz Turkce aciklama (en kucuk)
  python3 tools/temizle_tum_ulkeler.py --nearby-sil    # sahte "Market" yakin nokta satirlarini da sil
  python3 tools/temizle_tum_ulkeler.py --dry-run       # hicbir sey yazmaz, sadece rapor verir
"""
import argparse, copy, gzip, json, os, re, shutil, sys, tempfile, time

KEEP_CHECK = ("id", "country_code", "latitude", "longitude", "name_local", "fee", "website", "phone",
              "category_ids", "campType", "altitude", "province", "district")


BOILER = re.compile(r"^\s*Temel derleme \([^)]*\):[^\n]*Doğrulanmalı\.?\s*$")   # uygulama "dogrulanmadi" uyarisini zaten kendisi gosterir


def clean(r, tek_dil=False, nearby_sil=False):
    r.pop("notes_5lang", None)                       # 5 kopya ayni Turkce metin; uygulama okumaz
    n = r.get("notes")
    if isinstance(n, dict):
        d18 = n.pop("description_i18n", None)
        desc = n.pop("description", None)
        note = n.pop("note", None)
        n.pop("note_i18n", None)                     # note ile ayni
        langs = {}
        for k in ("tr", "en", "de", "ru", "ar"):
            v = (d18 or {}).get(k) or n.get(k) or (desc if k == "tr" else None)
            if v: langs[k] = v
        # Cevirisi Turkce ile ayni olan dil kopyalari atilir (uygulama secili dil -> en -> tr sirasiyla arar)
        tr = langs.get("tr")
        for k in ("en", "de", "ru", "ar"):
            if tek_dil or (tr and langs.get(k) == tr): langs.pop(k, None)
        for k in ("tr", "en", "de", "ru", "ar"): n.pop(k, None)
        n.update(langs)
        if note and not BOILER.match(note): n["note"] = note    # yalnizca gercek not kalir
        r["notes"] = n
    nm = r.get("name")
    if isinstance(nm, dict) and not any(nm.values()):
        r.pop("name")                                # bos ad nesnesi
    nj = r.get("nameJson")
    if isinstance(nj, dict):
        vals = {v for v in nj.values() if v}
        if len(vals) == 1 and r.get("name_local") in vals:
            r.pop("nameJson")                        # tum diller ayni ad
    det = r.get("details")
    if isinstance(det, dict):
        fac = det.get("nearbyFacilities") or []
        if nearby_sil or not fac:
            r.pop("details")
        else:
            r["details"] = {"nearbyFacilities": [{"tr": f.get("tr")} for f in fac if isinstance(f, dict) and f.get("tr")]}
    for k in [k for k, v in r.items() if v is None or v == "" or v == []]:
        r.pop(k)
    return r


def records(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("spots"), list):
        return data["spots"]
    return None


def is_country_file(recs):
    return bool(recs) and isinstance(recs[0], dict) and "latitude" in recs[0] and "longitude" in recs[0]


def check(orig, new, tek_dil):
    """Uygulamanin okudugu alanlar ayni mi? Hata varsa aciklama dondurur, yoksa None."""
    if len(orig) != len(new):
        return f"kayit sayisi farkli ({len(orig)} -> {len(new)})"
    for i, (a, b) in enumerate(zip(orig, new)):
        for k in KEEP_CHECK:
            if a.get(k) in (None, "", []) and b.get(k) in (None, "", []):
                continue
            if a.get(k) != b.get(k):
                return f"kayit {i} ({a.get('id')}) alan '{k}' degisti"
        na, nb = a.get("notes") or {}, b.get("notes") or {}
        if not isinstance(na, dict):
            continue
        old_tr = (na.get("description_i18n") or {}).get("tr") or na.get("tr") or na.get("description") or ""
        if (nb.get("tr") or "") != old_tr:
            return f"kayit {i} ({a.get('id')}) Turkce aciklama degisti"
        if not tek_dil:
            for lg in ("en", "de", "ru", "ar"):
                ov = (na.get("description_i18n") or {}).get(lg) or na.get(lg)
                if ov and ov != old_tr and nb.get(lg) != ov:
                    return f"kayit {i} ({a.get('id')}) '{lg}' ceviri kayboldu"
        on = na.get("note") or ""
        if on and not BOILER.match(on) and nb.get("note") != on:
            return f"kayit {i} ({a.get('id')}) gercek not kayboldu"
    return None


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.1f} {u}" if u != "B" else f"{n} B"
        n /= 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--yedek", default="yedek")
    ap.add_argument("--tek-dil", action="store_true", help="aciklamayi yalniz Turkce sakla (varsayilan: 5 dil)")
    ap.add_argument("--nearby-sil", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not os.path.isdir(a.data):
        sys.exit(f"HATA: '{a.data}' klasoru yok")
    files = sorted(f for f in os.listdir(a.data) if f.lower().endswith(".json"))
    if not a.dry_run:
        os.makedirs(a.yedek, exist_ok=True)

    tot_before = tot_after = 0
    done, skipped, failed = [], [], []
    t0 = time.time()
    for fn in files:
        src = os.path.join(a.data, fn)
        size = os.path.getsize(src)
        try:
            with open(src, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            failed.append((fn, f"JSON okunamadi: {e}")); continue
        recs = records(data)
        if not is_country_file(recs):
            skipped.append((fn, "ulke kamp dosyasi degil, dokunulmadi")); continue

        # 1) YEDEK (varsa ezme)
        bak = os.path.join(a.yedek, fn + ".gz")
        if not a.dry_run and not os.path.exists(bak):
            tmp = bak + ".tmp"
            with open(src, "rb") as fi, gzip.open(tmp, "wb", compresslevel=9) as fo:
                shutil.copyfileobj(fi, fo)
            os.replace(tmp, bak)

        # 2) TEMIZLE (kopya uzerinde; orijinal liste dogrulama icin korunur)
        orig_view = [{k: r.get(k) for k in list(KEEP_CHECK) + ["notes"]} for r in recs]
        for v in orig_view:                          # notes'u derin kopyala (clean notes'u degistirir)
            v["notes"] = copy.deepcopy(v["notes"])
        new_recs = [clean(r, a.tek_dil, a.nearby_sil) for r in recs]

        # 3) DOGRULA
        err = check(orig_view, new_recs, a.tek_dil)
        if err:
            failed.append((fn, "dogrulama basarisiz, dosya degistirilmedi: " + err)); continue

        out = new_recs if isinstance(data, list) else {**data, "spots": new_recs}
        text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
        after = len(text.encode("utf-8"))
        tot_before += size; tot_after += after
        if not a.dry_run:
            fd, tmp = tempfile.mkstemp(dir=a.data, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, src)                     # atomik
        done.append((fn, size, after))
        print(f"{fn:14s} {human(size):>10s} -> {human(after):>10s}  (%{100*(size-after)/max(size,1):.0f})", flush=True)
        del data, recs, new_recs, out, text

    print("\n==== OZET ====")
    print(f"Temizlenen: {len(done)} dosya | Atlanan: {len(skipped)} | Hatali: {len(failed)}  ({time.time()-t0:.0f} sn)")
    if tot_before:
        print(f"Toplam: {human(tot_before)} -> {human(tot_after)}  (%{100*(tot_before-tot_after)/tot_before:.0f} kuculdu)")
    for fn, why in skipped: print("  ATLANDI:", fn, "-", why)
    for fn, why in failed: print("  HATA   :", fn, "-", why)
    if a.dry_run: print("(dry-run: hicbir dosya yazilmadi)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
