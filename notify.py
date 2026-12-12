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


def check(old, items, tag, hm):
    """items: [(key, name, live, state)]. Returns the new alert memory to save in the json."""
    st = dict(old or {})
    n_ids = len([c for c in os.environ.get("TELEGRAM_CHAT_ID", "").replace(";", ",").split(",") if c.strip()])
    hello = st.get("hello_n", 0)
    if n_ids and os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() and hello != n_ids:      # sent once, and again when someone is added
        if send("✅ SMP alerts are connected.\nYou will get a message here when the market changes (Call strong / Put strong / Sideways)."):
            hello = n_ids
    prev, pend = dict(st.get("prev") or {}), dict(st.get("pend") or {})
    for k, n, live, s in items:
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
            send("%s %s: %s\n%s  %s → %s %s" % (ICON.get(s, ""), n, s, hm, p, s, ICON.get(s, "")) + "\n(" + tag + ", paper trading info only)")
            prev[k] = s
            pend.pop(k, None)
    return {"prev": prev, "pend": pend, "hello_n": hello}
