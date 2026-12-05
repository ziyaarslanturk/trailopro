fill()
        done_tiles = 0
        total_tiles = len(tiles)
        last_hb = time.monotonic()
        while pending:
            (wk, lk, recs), fut = pending.popleft()
            key = f"{lk[0]}_{lk[1]}"
            while not fut.done():
                if fut.result.__qualname__:
                    pass
                try:
                    status, payload = fut.result(timeout=30)
                    break
                except TimeoutError:
                    now = time.monotonic()
                    if now - last_hb >= 30:
                        log(f"  .. bekleniyor: karo {key} ({done_tiles}/{total_tiles} bitti)")
                        last_hb = now
            fill()                               # sıradaki istekler, biz işlerken zaten ağda
            left[wk] -= 1
            if left[wk] <= 0:
                wide_cache.pop(wk, None)
            if status == "skip":
                partial = True
                continue
            if status == "err":
                stats["tile_fail"] += 1
                consecutive_fail += 1
                n = side["fails"][key] = side["fails"].get(key, 0) + 1
                log(f"  ! karo {key} başarısız ({n}): {payload}")
                if n >= 3:
                    side["deferred"] += [r["id"] for r in recs if "id" in r]
                if consecutive_fail >= 10 and time.time() < deadline:
                    log("  ! art arda 10 hata; 10 dk bekleniyor")
                    time.sleep(min(600, max(0, deadline - time.time())))
                    consecutive_fail = 0
                continue
            consecutive_fail = 0
            for r in recs:
                try:
                    fix_record(r, payload, side, cc)
                    stats["records"] += 1
                except Exception:
                    stats["rec_fail"] += 1
                    log(f"  ! kayıt {r.get('id')} hata:\n" + traceback.format_exc(limit=3))
            done_tiles += 1
            if done_tiles % 25 == 0 or done_tiles == total_tiles:
                log(f"  {cc}: {done_tiles}/{total_tiles} karo tamamlandı (kayıt: {stats['records']})")
