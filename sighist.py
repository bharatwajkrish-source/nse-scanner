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


def update(old, state, now, price=None):
    """old: {"date", "pts": [[start "HH:MM", state, start price, high, low], ...], "last": "HH:MM", "lp": last price} or None.
    price = the index / futures price now, so the page can say from which point to which point it moved in each state."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    h = old if isinstance(old, dict) and old.get("date") == day else {"date": day, "pts": []}
    h.setdefault("pts", [])
    try:
        px = round(float(price), 2) if price is not None else None
    except Exception:
        px = None
    if not h["pts"] or h["pts"][-1][1] != state:
        h["pts"].append([hm, state, px, px, px])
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
