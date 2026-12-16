"""Phone alerts (Telegram) when the market state changes: Call strong / Put strong / Sideways / weak / Wait.

Runs inside the scans on GitHub, so it works with your phone screen off and your PC shut down.
Needs two GitHub secrets: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. Without them nothing is sent and nothing breaks.
A change must be seen on 2 scans in a row before a message goes out (same rule as the sound alarm on the pages).
"""
import json
import os
import urllib.parse
import urllib.request

ICON = {"Call strong": "🟢", "Put strong": "🔴", "Sideways": "🟡", "Call (weak)": "🟩", "Put (weak)": "🟥", "Wait": "⚪"}


def state_of(strength, side, sideways):
    """side: 'CE'/'BUY' = call, 'PE'/'SELL' = put."""
    call, put = side in ("CE", "BUY"), side in ("PE", "SELL")
    if strength == "strong" and call:
        return "Call strong"
    if strength == "strong" and put:
        return "Put strong"
    if sideways:
        return "Sideways"
    return "Call (weak)" if call else "Put (weak)" if put else "Wait"


def send(text):
    """TELEGRAM_CHAT_ID can hold one number or several separated by commas (you, family members...)."""
    tok, chats = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    ids = [c.strip() for c in chats.replace(";", ",").split(",") if c.strip()]
    if not (tok and ids):
        return False
    ok = False
    for chat in ids:
        try:
            data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
            urllib.request.urlopen(urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % tok, data=data), timeout=15).read()
            ok = True
        except Exception as e:
            print("WARNING: alert not sent to one chat:", type(e).__name__)      # never print the token
    return ok


def greeting(now):
    h = now.hour
    g = "Good morning" if h < 12 else "Good afternoon" if h < 17 else "Good evening"
    wk = now.weekday() >= 5
    return ("%s ☀️  %s\n" % (g, now.strftime("%a %d %b %Y"))
            + ("Weekend: the markets are closed today.\n" if wk else "NSE index options 9:15 am to 3:30 pm, MCX options 9:00 am to 11:30 pm.\n")
            + "I will message you here whenever a market changes (Call strong / Put strong / Sideways).\nPaper trading information only.")


MUTED = {"SENSEX", "GOLD", "SILVER", "SILVERM"}      # no Telegram messages for these (user, 16 Dec 2026); remove a name here to get its alerts back


def buyers_line(b):
    """One line: who is in control, and the buying share of volume in the last 30 minutes."""
    try:
        if not b or b.get("score") is None:
            return ""
        sc = b["score"]
        who = b.get("label") or ("Buyers in control" if sc >= 60 else "Sellers in control" if sc <= 40 else "Balanced, no side in control")
        v = (b.get("vol") or {}).get("pct")
        return "Buyers vs sellers %s/100: %s%s" % (round(sc), who, (" · last 30 min %.0f%% buying / %.0f%% selling" % (v, 100 - v)) if v is not None else "")
    except Exception:
        return ""


def log_line(h):
    """Today's signal log in one line: strong signals so far (how many, points in their direction) and the state now."""
    try:
        P = (h or {}).get("pts") or []
        if not P:
            return ""
        mn = lambda a: int(a[:2]) * 60 + int(a[3:5])
        tot = {}
        for i, p in enumerate(P):
            if not str(p[1]).endswith("strong"):
                continue
            a = p[2] if len(p) > 2 else None
            b = P[i + 1][2] if i + 1 < len(P) and len(P[i + 1]) > 2 else h.get("lp")
            d = (b - a) if a is not None and b is not None else 0
            if str(p[1]).startswith(("PUT", "SELL")):
                d = -d
            t = tot.setdefault(p[1], [0, 0.0])
            t[0] += 1
            t[1] += d
        parts = ["%s %dx (%+.0f pts)" % (k, v[0], v[1]) for k, v in tot.items()]
        L = P[-1]
        d = (h.get("lp") - L[2]) if len(L) > 2 and L[2] is not None and h.get("lp") is not None else None
        now = "now %s since %s%s" % (L[1], L[0], (" (%+.0f pts)" % d) if d is not None else "")
        return "Signal log today: " + (" · ".join(parts) if parts else "no strong signal yet") + " · " + now
    except Exception:
        return ""


def check(old, items, tag, hm, now=None, greet=False):
    """items: [(key, name, live, state)]. Returns the new alert memory to save in the json."""
    st = dict(old or {})
    n_ids = len([c for c in os.environ.get("TELEGRAM_CHAT_ID", "").replace(";", ",").split(",") if c.strip()])
    hello = st.get("hello_n", 0)
    if n_ids and os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() and hello != n_ids:      # sent once, and again when someone is added
        if send("✅ SMP alerts are connected.\nYou will get a message here when the market changes (Call strong / Put strong / Sideways)."):
            hello = n_ids
    gm = st.get("gm", "")
    if greet and now is not None and n_ids and os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() and gm != now.strftime("%Y-%m-%d"):      # first message of every day
        if send(greeting(now)):
            gm = now.strftime("%Y-%m-%d")
    prev, pend = dict(st.get("prev") or {}), dict(st.get("pend") or {})
    for it in items:
        k, n, live, s = it[:4]
        extra = it[4] if len(it) > 4 and it[4] else ""
        if not live or not s:
            continue
        p = prev.get(k)
        if p is None:
            prev[k] = s
            continue
        if s == p:
            pend.pop(k, None)
            continue
        q = pend.get(k)
        c = q["c"] + 1 if q and q["s"] == s else 1
        pend[k] = {"s": s, "c": c}
        if c >= 2:
            ex2 = it[5] if len(it) > 5 and it[5] else ""
            send("%s %s: %s\n%s  %s → %s %s" % (ICON.get(s, ""), n, s, hm, p, s, ICON.get(s, "")) + ("\n" + extra if extra else "") + ("\n" + ex2 if ex2 else "") + "\n(" + tag + ", paper trading info only)")
            prev[k] = s
            pend.pop(k, None)
    return {"prev": prev, "pend": pend, "hello_n": hello, "gm": gm}
