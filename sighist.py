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


def update(old, state, now):
    """old: {"date", "pts": [[start "HH:MM", state], ...], "last": "HH:MM"} or None. Returns the updated history."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    h = old if isinstance(old, dict) and old.get("date") == day else {"date": day, "pts": []}
    h.setdefault("pts", [])
    if not h["pts"] or h["pts"][-1][1] != state:
        h["pts"].append([hm, state])
    h["last"] = hm
    return h


def market_open(now, mkt="NSE"):
    if now.weekday() > 4:
        return False
    t = now.hour * 60 + now.minute
    if mkt == "MCX":
        return 540 <= t <= (1435 if now.month in (11, 12, 1, 2, 3) else 1410)
    return 555 <= t <= 930
