"""İki bot (eski veri botu + yeni kamp botu) aynı ülke dosyasını değiştirirse veri kaybını önler.

Ülke dosyaları tek satırlık (minified) JSON olduğu için git aynı dosyadaki iki değişikliği birleştiremez.
resolve(): bizim commit'lerimizdeki değişiklikleri alır, uzak dalı esas alır ve dosyaları şöyle birleştirir:
  data/XX.json  -> bizim kayıt listesi + uzakta olup bizde bulunmayan kayıtlar (id'ye göre)
  diğer dosyalar -> bizim sürüm
sonra tek bir birleştirme commit'i atar (push'u çağıran yapar).
"""
import json
import os


def _changes(git, a, b):
    r = git("diff", "--name-status", a, b, "--", "data", "bot-state", "yeni-kamp", "onayli-poi", check=False)
    out = {}
    for line in r.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            out[parts[-1]] = parts[0][:1]
    return out


def merge_lists(ours_text, remote_text, deleted=()):
    """İki kamp listesini birleştirir: bizimki + uzakta olup bizde olmayan id'ler (silinenler hariç)."""
    try:
        ours, remote = json.loads(ours_text), json.loads(remote_text)
    except ValueError:
        return ours_text
    if not isinstance(ours, list) or not isinstance(remote, list):
        return ours_text
    have = {r.get("id") for r in ours if isinstance(r, dict)}
    gone = set(deleted)
    extra = [r for r in remote if isinstance(r, dict) and r.get("id") not in have and r.get("id") not in gone]
    return json.dumps(ours + extra, ensure_ascii=False, separators=(",", ":"))


def resolve(git, repo, branch, log=print):
    git("rebase", "--abort", check=False)
    git("fetch", "origin", branch)
    remote = "origin/" + branch
    base = git("merge-base", "HEAD", remote).stdout.strip()
    ours = _changes(git, base, "HEAD")
    theirs = _changes(git, base, remote)
    saved = {}
    for p, st in ours.items():
        saved[p] = None if st == "D" else git("show", "HEAD:" + p).stdout
    git("reset", "--hard", remote)
    for p, content in saved.items():
        full = os.path.join(repo, p)
        if content is None:
            if os.path.exists(full):
                os.remove(full)
            continue
        if p in theirs and p.startswith(("data/", "onayli-poi/")) and p.endswith(".json") and os.path.exists(full):
            gone = ()
            if p.startswith("data/"):             # yeni kamp botunun sildiği kamplar uzaktaki kopyadan geri gelmesin
                try:
                    side = json.loads(saved.get("bot-state/" + os.path.basename(p)) or "{}")
                    gone = side.get("deleted") or ()
                except ValueError:
                    pass
            with open(full, encoding="utf-8") as f:
                content = merge_lists(content, f.read(), gone)
            log(f"  birleştirildi (bizim + uzaktaki yeni kayıtlar): {p}")
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    for d in ("data", "bot-state", "yeni-kamp", "onayli-poi"):          # her klasör ayrı: olmayan klasör diğerlerinin eklenmesini engellemesin
        git("add", "-A", "--", d, check=False)
    if git("diff", "--cached", "--quiet", check=False).returncode:
        git("commit", "-m", "bot: uzak değişiklikler birleştirildi")


def sync(git, repo, branch, log=print):
    """Döngü başında: gönderilmemiş commit varsa gönder, uzaktaki yeni dosyaları (yeni-kamp) al."""
    git("fetch", "origin", branch, check=False)
    remote = "origin/" + branch
    ahead = git("rev-list", "--count", f"{remote}..HEAD", check=False).stdout.strip() or "0"
    if ahead != "0":
        if git("push", "origin", f"HEAD:{branch}", check=False).returncode:
            if git("pull", "--rebase", "origin", branch, check=False).returncode:
                resolve(git, repo, branch, log)
            git("push", "origin", f"HEAD:{branch}", check=False)
        return
    if git("pull", "--rebase", "origin", branch, check=False).returncode:
        git("rebase", "--abort", check=False)
        git("reset", "--hard", remote, check=False)
