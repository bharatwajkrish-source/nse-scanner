"""Signal history for the day: each time the top box changes (CALL strong / CALL weak / PUT strong / PUT weak / WAIT),
the time and the new state are kept, so the page can show how many times each state came and when."""


def cat(sig, strength, up="CALL", dn="PUT"):
    s = str(sig or "WAIT").upper()
    if s in ("CE", "BUY", "CALL"):
        d = up
    elif s in ("PE", "SELL", "PUT"):
        d = dn
    else:
        return "WAIT"
    return d + (" strong" if "strong" in str(strength or "").lower() else " weak")


def update(old, state, now, price=None, opt=None, vwap=None):
    """old: {"date", "pts": [[start "HH:MM", state, start price, high, low], ...], "last": "HH:MM", "lp": last price} or None.
    price = the index / futures price now, so the page can say from which point to which point it moved in each state."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    h = old if isinstance(old, dict) and old.get("date") == day else {"date": day, "pts": []}
    h.setdefault("pts", [])
    try:
        px = round(float(price), 2) if price is not None else None
    except Exception:
        px = None
    # option premiums: each state follows the strike that was at the money when it started (CE and PE of that strike)
    def opx(k):
        try:
            c, p_ = (opt or {}).get("px", {}).get(k) or (None, None)
            return (round(float(c), 2) if c is not None else None), (round(float(p_), 2) if p_ is not None else None)
        except Exception:
            return None, None

    def touch(seg):
        o = seg[5] if len(seg) > 5 and isinstance(seg[5], dict) else None
        if not o:
            return
        c, p_ = opx(o.get("k"))
        for nm, v in (("c", c), ("p", p_)):
            if v is None:
                continue
            if o.get(nm + "0") is None:
                o[nm + "0"] = v
            o[nm + "1"] = v
            o[nm + "h"] = v if o.get(nm + "h") is None else max(o[nm + "h"], v)
            o[nm + "l"] = v if o.get(nm + "l") is None else min(o[nm + "l"], v)

    if h["pts"] and opt and opt.get("atm") is not None:
        last = h["pts"][-1]
        while len(last) < 5:
            last.append(None)
        if not (len(last) > 5 and isinstance(last[5], dict)):
            last[5:] = [{"k": opt["atm"], "from": hm}]      # a state that began before option prices were kept: follow it from now
    if h["pts"]:
        touch(h["pts"][-1])          # the state that is ending (or going on): its option prices up to now
    if not h["pts"] or h["pts"][-1][1] != state:
        seg = [hm, state, px, px, px]
        if opt and opt.get("atm") is not None:
            seg.append({"k": opt["atm"]})
            touch(seg)
        h["pts"].append(seg)
        try:
            if px is not None and vwap:
                h.setdefault("vg", {})[hm] = round(px - float(vwap), 1)      # price minus VWAP when this state started
        except Exception:
            pass
    elif px is not None:
        p = h["pts"][-1]
        while len(p) < 5:
            p.append(None)
        if p[2] is None:
            p[2] = px
        p[3] = px if p[3] is None else max(p[3], px)
        p[4] = px if p[4] is None else min(p[4], px)
    h["last"] = hm
    if px is not None:
        h["lp"] = px
    return h


def market_open(now, mkt="NSE"):
    if now.weekday() > 4:
        return False
    t = now.hour * 60 + now.minute
    if mkt == "MCX":
        return 540 <= t <= (1435 if now.month in (11, 12, 1, 2, 3) else 1410)
    return 555 <= t <= 930
