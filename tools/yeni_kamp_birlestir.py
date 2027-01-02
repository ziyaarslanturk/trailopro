#!/usr/bin/env python3
"""yeni-kamp/ klasorunu ulke dosyalarina isler (sunucu spot_review.js'in yazdigi kayitlar).
"""
import glob, gzip, json, os, sys

DATA = "data"
NEW = "yeni-kamp"
TOMB = os.path.join(DATA, "silinenler.json")

def pack_path(cc):
    for ext in (".json", ".json.gz"):
        p = os.path.join(DATA, cc.upper() + ext)
        if os.path.exists(p):
            return p
    return os.path.join(DATA, cc.upper() + ".json")

def load(p):
    if not os.path.exists(p):
        return [], [], False
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt", encoding="utf-8") as f:
        txt = f.read().strip()
    if not txt:
        return [], [], False
    d = json.loads(txt)
    if isinstance(d, list):
        return d, [], False
    
    spots_key = next((k for k in ("spots", "campsites", "data", "sites") if isinstance(d.get(k), list)), "spots")
    spots = d.get(spots_key, [])
    businesses = d.get("businesses", []) if isinstance(d.get("businesses"), list) else []
    return spots, businesses, d

def save(p, spots, businesses, wrapper):
    if wrapper is False and not businesses:
        out = spots
    else:
        out = wrapper if wrapper is not False else {}
        spots_key = next((k for k in ("spots", "campsites", "data", "sites") if isinstance(out.get(k), list)), "spots")
        out[spots_key] = spots
        if businesses or "businesses" in out:
            out["businesses"] = businesses
    os.makedirs(os.path.dirname(p), exist_ok=True)
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "wt", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)

def distance(lat1, lng1, lat2, lng2):
    return (lat1 - lat2)**2 + (lng1 - lng2)**2

def main():
    files = sorted(glob.glob(os.path.join(NEW, "*.json")))
    if not files:
        print("yeni-kamp bos")
        return
    tomb = []
    if os.path.exists(TOMB):
        try:
            tomb = json.load(open(TOMB, encoding="utf-8"))
        except Exception:
            tomb = []
    tomb_ids = {t.get("id") for t in tomb}
    cache = {}  # yol -> (spots, businesses, wrapper)

    def get(p):
        if p not in cache:
            cache[p] = load(p)
        return cache[p]

    def resolve_pack_path(cc, lat=None, lng=None):
        p = pack_path(cc)
        if not os.path.exists(p):
            regions = sorted(glob.glob(os.path.join(DATA, f"{cc.upper()}_*.json")) + glob.glob(os.path.join(DATA, f"{cc.upper()}_*.json.gz")))
            if regions and lat is not None and lng is not None:
                best_p = None
                min_d = float('inf')
                for rp in regions:
                    rspots, rbiz, rw = get(rp)
                    for s in rspots:
                        slat, slng = s.get("lat"), s.get("lng")
                        if slat is not None and slng is not None:
                            d = distance(lat, lng, slat, slng)
                            if d < min_d:
                                min_d = d
                                best_p = rp
                if best_p:
                    return best_p
                return regions[0]
        return p

    def remove_biz_from_others(biz_id, keep_path=None):
        all_paths = sorted(glob.glob(os.path.join(DATA, "*.json")) + glob.glob(os.path.join(DATA, "*.json.gz")))
        for p in all_paths:
            if os.path.basename(p).startswith("silinenler"):
                continue
            if keep_path and p == keep_path:
                continue
            spots, biz, w = get(p)
            keep = [x for x in biz if x.get("id") != biz_id]
            if len(keep) != len(biz):
                cache[p] = (spots, keep, w)
                print("eski islem/kayit silindi", biz_id, "<-", p)

    done = []
    for f in files:
        try:
            rec = json.load(open(f, encoding="utf-8"))
            op = rec.get("op", "upsert")
            if op == "upsert":
                s = rec["spot"]
                cc = (s.get("countryCode") or os.path.basename(f).split("_")[0] or "XX").upper()
                p = pack_path(cc)
                spots, biz, w = get(p)
                i = next((k for k, x in enumerate(spots) if x.get("id") == s.get("id")), None)
                if i is None:
                    spots.append(s)
                else:
                    spots[i] = s
                cache[p] = (spots, biz, w)
            elif op == "move":
                sid = rec["id"]
                cc = (rec.get("countryCode") or "").upper()
                # Once ulke dosyasi ve bolge parcalari (CC_*.json), bulunamazsa tum dosyalar
                own = [x for x in [pack_path(cc)] + sorted(glob.glob(os.path.join(DATA, cc + "_*.json")) + glob.glob(os.path.join(DATA, cc + "_*.json.gz"))) if cc and os.path.exists(x)]
                every = sorted(glob.glob(os.path.join(DATA, "*.json")) + glob.glob(os.path.join(DATA, "*.json.gz")))
                found = False
                for paths in (own, every):
                    for p in paths:
                        if os.path.basename(p).startswith(("silinenler", "index")):
                            continue
                        spots, biz, w = cache[p] if p in cache else load(p)
                        for x in spots:
                            if x.get("id") == sid:
                                x["lat"], x["lng"] = rec["lat"], rec["lng"]
                                cache[p] = (spots, biz, w)
                                found = True
                                print("tasindi", sid, "->", p)
                    if found:
                        break
                if not found:
                    print("hata", f, "kamp yeri bulunamadi", file=sys.stderr)
                    continue
            elif op == "delete":
                sid = rec["id"]
                cc = (rec.get("countryCode") or "").upper()
                paths = [pack_path(cc)] if cc and os.path.exists(pack_path(cc)) else sorted(glob.glob(os.path.join(DATA, "*.json")) + glob.glob(os.path.join(DATA, "*.json.gz")))
                for p in paths:
                    if os.path.basename(p).startswith("silinenler"):
                        continue
                    spots, biz, w = get(p)
                    keep = [x for x in spots if x.get("id") != sid]
                    if len(keep) != len(spots):
                        cache[p] = (keep, biz, w)
                        print("silindi", sid, "<-", p)
                if sid not in tomb_ids:
                    tomb.append({"id": sid, "lat": rec.get("lat"), "lng": rec.get("lng"), "countryCode": cc})
                    tomb_ids.add(sid)
            elif op == "poi":
                poi = rec["poi"]
                cc = (poi.get("countryCode") or "").upper()
                p = pack_path(cc) if cc else None
                if p and os.path.exists(p):
                    spots, biz, w = get(p)
                    c = next((x for x in spots if x.get("id") == poi.get("campId")), None)
                    if c is not None:
                        near = c.get("nearbyPoints") if isinstance(c.get("nearbyPoints"), list) else []
                        near = [n for n in near if n.get("id") != poi["id"]] + [{**poi, "suspect": True}]
                        c["nearbyPoints"] = near
                        cache[p] = (spots, biz, w)
            elif op == "biz_upsert":
                b = rec.get("business")
                if not b:
                    print("hata", f, "business objesi yok", file=sys.stderr)
                    continue
                cc = (b.get("countryCode") or os.path.basename(f).split("_")[0] or "XX").upper()
                p = resolve_pack_path(cc, b.get("lat"), b.get("lng"))
                spots, biz, w = get(p)
                i = next((k for k, x in enumerate(biz) if x.get("id") == b.get("id")), None)
                if i is None:
                    biz.append(b)
                else:
                    biz[i] = b
                cache[p] = (spots, biz, w)
                remove_biz_from_others(b.get("id"), keep_path=p)
            elif op == "biz_delete":
                sid = rec["id"]
                cc = (rec.get("countryCode") or "").upper()
                paths = [pack_path(cc)] if cc and os.path.exists(pack_path(cc)) else sorted(glob.glob(os.path.join(DATA, "*.json")) + glob.glob(os.path.join(DATA, "*.json.gz")))
                for p in paths:
                    if os.path.basename(p).startswith("silinenler"):
                        continue
                    spots, biz, w = get(p)
                    keep = [x for x in biz if x.get("id") != sid]
                    if len(keep) != len(biz):
                        cache[p] = (spots, keep, w)
                        print("isletme silindi", sid, "<-", p)
            else:
                print("taninmayan op", op, "dosyasinda", f, file=sys.stderr)
                continue
            
            done.append(f)
        except Exception as e:
            print("hata", f, e, file=sys.stderr)
            
    for p, (spots, biz, w) in cache.items():
        save(p, spots, biz, w)
        print("yazildi", p, len(spots), "spots", len(biz), "businesses")
    json.dump(tomb, open(TOMB, "w", encoding="utf-8"), ensure_ascii=False)
    if done:
        idx_path = os.path.join(DATA, "index.json")
        if os.path.exists(idx_path):
            try:
                with open(idx_path, "r", encoding="utf-8") as f:
                    idx_data = json.load(f)
                if "version" in idx_data and isinstance(idx_data["version"], int):
                    idx_data["version"] += 1
                    with open(idx_path, "w", encoding="utf-8") as f:
                        json.dump(idx_data, f, ensure_ascii=False)
            except Exception as e:
                print("index.json hatasi", e, file=sys.stderr)
    for f in done:
        os.remove(f)

if __name__ == "__main__":
    main()
