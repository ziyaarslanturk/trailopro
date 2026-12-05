"""Tekrar eden alanları sil, küçült, doğrula, atomik yaz (+ isteğe bağlı .gz)."""
import gzip
import json
import os

from . import config


def _drop(rec, path):
    keys = path.split(".")
    cur = rec
    for k in keys[:-1]:
        cur = cur.get(k) if isinstance(cur, dict) else None
        if cur is None:
            return
    if isinstance(cur, dict):
        cur.pop(keys[-1], None)


def compact_record(rec, notes_mode):
    for path in config.DROP_FIELDS:
        _drop(rec, path)
    for k in ("latitude", "longitude"):
        if isinstance(rec.get(k), float):
            rec[k] = round(rec[k], 6)
    if notes_mode == "notes_5lang_only":
        _drop(rec, "notes.description_i18n")
    elif notes_mode == "i18n_only":
        n5 = rec.pop("notes_5lang", None)
        notes = rec.get("notes")
        if isinstance(notes, dict) and not isinstance(notes.get("description_i18n"), dict) \
                and isinstance(n5, dict) and n5.get("tr"):
            notes["description_i18n"] = {"tr": n5["tr"]}   # metin kaybolmasın


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def write_country(path, data, notes_mode=None, write_gz=False, log=print):
    """-> (yazılan_bayt, kullanılan_notes_modu). Doğrulama başarısızsa dosyaya DOKUNMAZ."""
    mode = notes_mode or config.NOTES_MODE
    for rec in data:
        if isinstance(rec, dict):
            compact_record(rec, mode)
    s = dumps(data)
    limit = config.MAX_FILE_MB * 1024 * 1024
    for esc in ("i18n_only",):                   # uygulama description_i18n okuyor: en küçük güvenli mod
        if len(s.encode("utf-8")) <= limit or mode == esc:
            break
        log(f"  ! {os.path.basename(path)} {len(s)//1048576} MB > sınır; notes modu {esc} yapılıyor")
        mode = esc
        for rec in data:
            if isinstance(rec, dict):
                compact_record(rec, mode)
        s = dumps(data)
    raw = s.encode("utf-8")
    back = json.loads(s)
    if not isinstance(back, list) or len(back) != len(data):
        raise RuntimeError("doğrulama başarısız: kayıt sayısı tutmuyor")
    if len(raw) > limit:
        gz = path + ".gz"
        with gzip.open(gz + ".tmp", "wb", compresslevel=9) as f:
            f.write(raw)
        os.replace(gz + ".tmp", gz)
        log(f"  ! {path} hâlâ >{config.MAX_FILE_MB} MB: sadece .gz yazıldı, .json'a dokunulmadı")
        return len(raw), mode
    with open(path + ".tmp", "wb") as f:
        f.write(raw)
    os.replace(path + ".tmp", path)
    if write_gz:
        with gzip.open(path + ".gz.tmp", "wb", compresslevel=9) as f:
            f.write(raw)
        os.replace(path + ".gz.tmp", path + ".gz")
    return len(raw), mode
