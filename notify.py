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


def send(text, owner_only=False):
    """TELEGRAM_CHAT_ID can hold one number or several separated by commas (you, family members...).
       owner_only=True sends to just the owner — TELEGRAM_OWNER_ID if that secret is set, otherwise the first id
       in TELEGRAM_CHAT_ID (you) — for private maintenance notes like an expired Fyers token."""
    tok, chats = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    ids = [c.strip() for c in chats.replace(";", ",").split(",") if c.strip()]
    if owner_only:
        own = os.environ.get("TELEGRAM_OWNER_ID", "").strip()
        ids = [own] if own else ids[:1]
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


MUTED = {"GOLD", "SILVER"}      # no Telegram messages for these; alerts go to Nifty, Sensex, Gold mini, Silver mini (user, 17 Dec 2026)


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
            ex3 = it[6] if len(it) > 6 and it[6] else ""
            ex4 = it[7] if len(it) > 7 and it[7] else ""
            send("%s %s: %s\n%s  %s → %s %s" % (ICON.get(s, ""), n, s, hm, p, s, ICON.get(s, "")) + ("\n" + extra if extra else "") + ("\n" + ex2 if ex2 else "") + ("\n" + ex3 if ex3 else "") + ("\n" + ex4 if ex4 else "") + "\n(" + tag + ", paper trading info only)")
            prev[k] = s
            pend.pop(k, None)
    return {"prev": prev, "pend": pend, "hello_n": hello, "gm": gm}


# ---------------------------------------------------------------- spike / stretched-from-VWAP alerts (17 Dec 2026)
SPIKE_PCT = 0.30      # a move of this % of the price inside the last 15 minutes (5 three-minute candles) = spike
GAP_PCT = 0.35        # price this % or more away from VWAP = stretched (alert once when it crosses, again only after it comes back under 0.2%)
SPIKE_GAP_MIN = 30    # minutes before the same name can get another spike alert


def _f(v):
    """Indian grouping: 125312 -> 1,25,312; small numbers keep one decimal (Nifty points)."""
    v = float(v)
    if abs(v) < 10:
        return "%.1f" % v
    if abs(v) < 100:
        return "%.0f" % v
    n, sgn = str(int(round(abs(v)))), "-" if v < 0 else ""
    if len(n) > 3:
        head, tail = n[:-3], n[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        n = ",".join(([head] if head else []) + parts) + "," + tail
    return sgn + n


def gap_line(lp, vwap):
    """One line for the signal-change message: how far the price is from VWAP."""
    try:
        g = float(lp) - float(vwap)
        pc = abs(g) / float(lp) * 100
        return "VWAP gap %+.0f pts (%.2f%%)%s" % (g, pc, " ⚠ stretched, often a late entry" if pc >= GAP_PCT else "")
    except Exception:
        return ""


def spike(old, items, tag, hm):
    """items: [(key, name, live, candles {t,o,h,l,c}, vwap, last price)]. Returns the memory to save."""
    st = dict(old or {})
    mn = lambda a: int(a[:2]) * 60 + int(a[3:5])
    for key, name, live, c, vwap, lp in items:
        try:
            if not live or not c or not c.get("c") or lp is None:
                continue
            lp = float(lp)
            m = dict(st.get(key) or {})
            H, L, T = c["h"][-5:], c["l"][-5:], c["t"][-5:]
            lo, hi = min(L), max(H)
            up, dn = lp - lo, hi - lp
            lines = []
            sdir = None
            last = m.get("t")
            cool = last is not None and 0 <= mn(hm) - mn(last) < SPIKE_GAP_MIN
            if not cool and max(up, dn) / lp * 100 >= SPIKE_PCT:
                if up >= dn:
                    sdir = "up"
                    lines.append("🚨 %s: UP %s pts in 15 min (%s → %s, from %s to %s)" % (name, _f(up), T[L.index(lo)], hm, _f(lo), _f(lp)))
                else:
                    sdir = "dn"
                    lines.append("🚨 %s: DOWN %s pts in 15 min (%s → %s, from %s to %s)" % (name, _f(dn), T[H.index(hi)], hm, _f(hi), _f(lp)))
                m["t"] = hm
            g = (lp - float(vwap)) if vwap else None
            if g is not None:
                pc = abs(g) / lp * 100
                if pc >= GAP_PCT and not m.get("far"):
                    m["far"] = 1
                    if not lines:
                        lines.append("⚠ %s: price stretched from VWAP" % name)
                    lines.append("Price %s · VWAP %s · %s pts %s VWAP (%.2f%%)" % (_f(lp), _f(float(vwap)), _f(abs(g)), "above" if g > 0 else "below", pc))
                elif pc < 0.2:
                    m["far"] = 0
                elif lines:
                    lines.append("Price %s · VWAP %s · %s pts %s VWAP (%.2f%%)" % (_f(lp), _f(float(vwap)), _f(abs(g)), "above" if g > 0 else "below", pc))
            if lines:
                side = "BUY / Call" if (sdir == "up" if sdir else (g or 0) > 0) else "SELL / Put"
                send("\n".join(lines) + "\nFast or stretched move: don't chase a %s here, wait for a pullback toward VWAP.\n(%s, %s, paper trading info only)" % (side, tag, hm))
            st[key] = m
        except Exception as e:
            print("WARNING: spike check", key, type(e).__name__)
    return st


# ---------------------------------------------------------------- big US news (economic calendar), 17 Dec 2026
NEWS_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"     # free weekly calendar (Forex Factory)
NEWS_BEFORE = 15      # warn this many minutes before each event
REGION = {"USD": "🇺🇸 US", "EUR": "🇪🇺 Europe", "GBP": "🇬🇧 UK", "JPY": "🇯🇵 Japan", "CNY": "🇨🇳 China", "INR": "🇮🇳 India", "AUD": "🇦🇺 Australia"}


def _ist(s):
    from datetime import datetime, timedelta, timezone
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone(timedelta(hours=5, minutes=30)))


def news(old, now):
    """Round the clock (called from morning_scan.py, which runs all day and night):
    - at 6:30 am a list of the big events from now until 6:30 am tomorrow (so night-time US events such as the Fed are included)
    - a warning about NEWS_BEFORE minutes before each event, day or night.
    The weekly calendar is re-read every 6 hours. Returns the memory to save."""
    from datetime import timedelta
    st = dict(old or {})
    mn = lambda a: int(a[:2]) * 60 + int(a[3:5])
    stamp = now.strftime("%Y-%m-%d %H:%M")
    need = not st.get("ev_at") or (now - _ist(st["ev_at"])).total_seconds() > 6 * 3600
    if need and not (st.get("try") and (now - _ist(st["try"])).total_seconds() < 1800):
        st["try"] = now.isoformat(timespec="seconds")
        try:
            req = urllib.request.Request(NEWS_URL, headers={"User-Agent": "Mozilla/5.0 (smp-scanners)"})
            feed = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore"))
            ev = []
            for e in feed or []:
                try:
                    c = str(e.get("country")).upper()
                    if c in REGION and str(e.get("impact")).lower() == "high":
                        ev.append([_ist(e["date"]).isoformat(timespec="minutes"), REGION[c] + ": " + str(e.get("title") or "news")])
                except Exception:
                    continue
            ev.sort()
            st["ev"], st["ev_at"] = ev, now.isoformat(timespec="seconds")
        except Exception as e:
            print("WARNING: news calendar not read:", type(e).__name__)
    ev = [(_ist(a), b) for a, b in (st.get("ev") or [])]
    sent = [k for k in (st.get("sent") or []) if k[:10] >= (now - timedelta(days=2)).strftime("%Y-%m-%d")]
    def ampm(t):
        return "%s%d:%02d %s" % ("" if t.date() == now.date() else t.strftime("%a ") , t.hour % 12 or 12, t.minute, "am" if t.hour < 12 else "pm")
    day = now.strftime("%Y-%m-%d")
    if st.get("list_d") != day and now.strftime("%H:%M") >= "06:30" and now.weekday() < 5 and st.get("ev_at"):
        st["list_d"] = day
        upto = now.replace(hour=6, minute=30, second=0, microsecond=0) + timedelta(days=1)
        lst = [(t, b) for t, b in ev if now <= t < upto]
        send("📅 Big news in the next 24 hours (India time) — US, Europe, UK, Japan, China, India:\n"
             + ("\n".join("• %s  %s" % (ampm(t), b) for t, b in lst) if lst else "• none scheduled")
             + "\nGold, Silver and Nifty can jump either way around these times. Avoid new trades 15 minutes before and after.\n(paper trading info only)")
    for t, b in ev:
        k = t.isoformat(timespec="minutes") + " " + b
        left = (t - now).total_seconds() / 60
        if k not in sent and -2 <= left <= NEWS_BEFORE + 5:
            sent.append(k)
            send("⚠️ %s (%s): %s — high-impact news.\nGold / Silver / Nifty may jump either way. Avoid new trades until about 15 minutes after.\n(paper trading info only)"
                 % ("In %d min" % max(0, round(left)) if left > 0 else "Now", ampm(t), b))
    st["sent"] = sent
    return st


# ---------------------------------------------------------------- big moves in world markets, day and night (morning view data)
WORLD = [("GIFT Nifty", 0.7), ("S&P 500 futures", 1.0), ("Nasdaq futures", 1.25), ("S&P 500", 1.0), ("Nasdaq", 1.25),
         ("Nikkei (Japan)", 1.5), ("Hang Seng (HK)", 1.5), ("DAX (Germany)", 1.25), ("Gold (COMEX)", 1.0), ("Silver (COMEX)", 2.0),
         ("Brent crude", 2.0), ("US VIX (fear)", 12.0), ("Dollar index", 0.6), ("USD / INR", 0.4)]


def world(old, items, now):
    """A message when a world market's day change passes its level (then 2x, 3x the level). Resets each day at 6:30 am. Returns the memory."""
    st = dict(old or {})
    from datetime import timedelta
    day = (now - timedelta(hours=6, minutes=30)).strftime("%Y-%m-%d")
    if st.get("d") != day:
        st = {"d": day}
    I = {i.get("label"): i for i in items or []}
    lines = []
    for lab, lv in WORLD:
        x = I.get(lab) or {}
        try:
            c = float(x.get("chg"))
            p = float(x.get("price"))
        except Exception:
            continue
        n = int(abs(c) // lv)
        k = lab + ("+" if c > 0 else "-")
        if n >= 1 and n > st.get(k, 0):
            st[k] = n
            lines.append("• %s %+.2f%% (now %s)" % (lab, c, _f(p) if p >= 1000 else "%.2f" % p))
    if lines:
        send("🌎 Big move in world markets · %s\n%s\nThis can move Nifty, Gold and Silver at the next open or right away (MCX).\n(paper trading info only)"
             % (now.strftime("%d %b %I:%M %p"), "\n".join(lines)))
    return st


# ---------------------------------------------------------------- top-5-points analysis, sent 3 times a day (17 Dec 2026)
AN_SLOTS = {"Options": ["09:40", "12:00"], "MCX": ["09:30", "12:00", "18:30"]}      # + one before the market from morning_scan.py (premarket)
IB_END = {"Options": "10:15", "MCX": "10:00"}          # the first hour (Initial Balance): NSE 9:15-10:15, MCX 9:00-10:00


def _block(b, tag, hm="23:59"):
    """b: dict(name, price, chg_pct, state, buyers, candles, vwap, log). Five numbered points."""
    c = b.get("candles") or {}
    T, Hh, Ll = c.get("t") or [], c.get("h") or [], c.get("l") or []
    lp = b.get("price")
    ib = [(h, l) for t, h, l in zip(T, Hh, Ll) if t < IB_END[tag]]
    pts = []
    s = b.get("state") or "Wait"
    ch = b.get("chg_pct")
    pts.append("Signal: %s %s · price %s%s" % (ICON.get(s, ""), s, _f(lp) if lp else "-", (" (%+.2f%%)" % ch) if ch is not None else ""))
    bl = buyers_line(b.get("buyers"))
    pts.append(bl or "Buyers vs sellers: no reading yet")
    if ib and lp:
        ih, il = max(h for h, _ in ib), min(l for _, l in ib)
        pos = ("ABOVE the IB high → buyers broke out" if lp > ih else "BELOW the IB low → sellers broke down" if lp < il
               else "inside the IB → no breakout yet, range day so far")
        if hm < IB_END[tag]:
            pts.append("First hour so far (till %s): %s – %s (%s pts) · price %s" % (IB_END[tag], _f(il), _f(ih), _f(ih - il),
                       "at the high" if lp >= ih else "at the low" if lp <= il else "in the middle"))
        else:
            pts.append("IB first hour: %s – %s (%s pts) · price %s" % (_f(il), _f(ih), _f(ih - il), pos))
    else:
        pts.append("IB first hour: not complete yet")
    v = b.get("vwap")
    if v and lp:
        g = lp - float(v)
        pc = abs(g) / lp * 100
        pts.append("VWAP %s · price %s pts %s (%.2f%%)%s" % (_f(float(v)), _f(abs(g)), "above" if g >= 0 else "below", pc,
                   " ⚠ stretched, don't chase" if pc >= GAP_PCT else " · buyers' side" if g > 0 else " · sellers' side"))
    else:
        pts.append("VWAP: -")
    if Hh and Ll:
        lg = log_line(b.get("log"))
        pts.append("Day range %s – %s%s" % (_f(min(Ll)), _f(max(Hh)), (" · " + lg.replace("Signal log today: ", "signals: ")) if lg else ""))
    else:
        pts.append(log_line(b.get("log")) or "No signals yet")
    pts.append(plan_line(s, lp, v, b.get("buyers"), ib, hm < IB_END[tag]))
    return "%s\n" % b["name"] + "\n".join("%d. %s" % (i + 1, p) for i, p in enumerate(pts))


def plan_line(s, lp, v, buyers, ib, early):
    """One-line option plan from the live signal, VWAP side, buyers vs sellers and the first hour."""
    try:
        by = float((buyers or {}).get("score")) if (buyers or {}).get("score") is not None else None
    except Exception:
        by = None
    g = (lp - float(v)) if (v and lp) else None
    far = g is not None and abs(g) / lp * 100 >= GAP_PCT
    ih = max(h for h, _ in ib) if ib else None
    il = min(l for _, l in ib) if ib else None
    up = s.startswith("Call")
    dn = s.startswith("Put")
    if up or dn:
        side, word = ("Calls (buy CE)", "dips toward VWAP") if up else ("Puts (buy PE)", "bounces toward VWAP")
        agree = (g is None or (g > 0) == up) and (by is None or (by >= 50) == up)
        if far:
            txt = "%s side, but price is stretched from VWAP → don't chase, wait for a pullback" % side
        elif "weak" in s:
            txt = "%s only on %s, small size, %s" % (side, word, "VWAP and buyers agree" if agree else "VWAP / buyers don't fully agree, be careful")
        else:
            txt = "%s favoured on %s%s" % (side, word, "" if agree else " (buyers vs sellers not agreeing yet, be careful)")
    else:
        if ih and il and not early and lp > ih:
            txt = "no trade now · price is above the IB high %s but no signal yet → Calls only if a BUY signal comes" % _f(ih)
        elif ih and il and not early and lp < il:
            txt = "no trade now · price is below the IB low %s but no signal yet → Puts only if a SELL signal comes" % _f(il)
        elif ih and il and not early:
            txt = "no trade now · Calls only above the IB high %s, Puts only below the IB low %s" % (_f(ih), _f(il))
        else:
            txt = "no trade now · wait for a clear signal" + (" after the first hour" if early else "")
    return "Option plan: " + txt


def analysis(old, blocks, tag, now):
    """Sends the analysis at each slot of AN_SLOTS[tag] (once, within an hour of the slot). Returns the memory to save."""
    st = dict(old or {})
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if st.get("d") != day:
        st = {"d": day, "sent": []}
    if now.weekday() > 4 or not blocks:
        return st
    mn = lambda a: int(a[:2]) * 60 + int(a[3:5])
    for slot in AN_SLOTS.get(tag, []):
        if slot in st["sent"] or not (0 <= mn(hm) - mn(slot) < 60):
            continue
        st["sent"].append(slot)
        try:
            body = "\n\n".join(_block(b, tag, hm) for b in blocks)
            send("📊 %s analysis · %s · top points\n\n%s\n\n(paper trading info only)" % ("Nifty & Sensex" if tag == "Options" else "MCX", hm, body))
        except Exception as e:
            print("WARNING: analysis", type(e).__name__)
    return st


def _pc(it):
    try:
        c = it.get("chg")
        if c is None and it.get("prev"):
            c = (float(it["price"]) / float(it["prev"]) - 1) * 100
        return "%+.2f%%" % float(c) if c is not None else ""
    except Exception:
        return ""


def premarket(old, mj, now, at=("08:40", "09:10")):
    """Before the market: one message from the morning view (morning.json dict mj). Returns the memory to save."""
    st = dict(old or {})
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if now.weekday() > 4 or st.get("d") == day or not (at[0] <= hm <= at[1]):
        return st
    I = {i.get("label"): i for i in (mj.get("items") or [])}
    g = lambda n: I.get(n) or {}
    def one(n, short=None):
        x = g(n)
        return ("%s %s" % (short or n, _pc(x))) if x.get("price") is not None else None
    pts = []
    gf, nf = g("GIFT Nifty"), g("Nifty 50")
    if gf.get("price") and nf.get("price"):
        gap = float(gf["price"]) - float(nf["price"])
        pts.append("GIFT Nifty %s → Nifty may open %s about %s pts (close %s)" % (_f(float(gf["price"])), "UP" if gap > 30 else "DOWN" if gap < -30 else "flat,", _f(abs(gap)), _f(float(nf["price"]))))
    else:
        pts.append("GIFT Nifty: no price yet")
    us = [x for x in (one("S&P 500"), one("Nasdaq"), one("Dow Jones", "Dow")) if x]
    fu = [x for x in (one("S&P 500 futures", "S&P fut"), one("Nasdaq futures", "Nasdaq fut")) if x]
    pts.append("US overnight: " + (", ".join(us) or "-") + ((" · now " + ", ".join(fu)) if fu else ""))
    asia = [x for x in (one("Nikkei (Japan)", "Nikkei"), one("Hang Seng (HK)", "Hang Seng"), one("Shanghai (China)", "Shanghai"), one("KOSPI (Korea)", "KOSPI")) if x]
    eu = [x for x in (one("DAX (Germany)", "DAX"), one("FTSE 100 (UK)", "FTSE")) if x]
    pts.append("Asia now: " + (", ".join(asia) or "-") + ((" · Europe yesterday: " + ", ".join(eu)) if eu else ""))
    rk = []
    for n, sh in (("India VIX", "India VIX"), ("US VIX (fear)", "US VIX"), ("Dollar index", "Dollar"), ("USD / INR", "USD/INR"), ("Brent crude", "Brent")):
        x = g(n)
        if x.get("price") is not None:
            rk.append("%s %s %s" % (sh, _f(float(x["price"])) if float(x["price"]) >= 1000 else "%.2f" % float(x["price"]), _pc(x)))
    f = mj.get("fii") or {}
    pts.append("Risk: " + (", ".join(rk) or "-") + ((" · FII %+.0f cr, DII %+.0f cr (%s)" % (f["fii"], f["dii"], f.get("date", ""))) if f.get("fii") is not None and f.get("dii") is not None else ""))
    gd, sv = g("Gold (COMEX)"), g("Silver (COMEX)")
    pts.append("For MCX (opens 9:00): Gold COMEX %s, Silver COMEX %s" % (_pc(gd) or "-", _pc(sv) or "-")
               + ("" if not mj.get("events") else " · Today: " + "; ".join(mj["events"])))
    # 6. Options plan, same rule as the app's Analysis box (morning.js): world markets + GIFT Nifty + crude
    wl = [float(i["chg"]) for i in (mj.get("items") or []) if i.get("group") in ("US markets", "European markets", "Asian markets") and i.get("chg") is not None]
    allc = sum(wl) / len(wl) if wl else None
    bias = 0
    if allc is not None:
        bias += 1 if allc > 0.3 else -1 if allc < -0.3 else 0
    try:
        gc = float(gf.get("chg")) if gf.get("chg") is not None else None
    except Exception:
        gc = None
    if gc is not None:
        bias += 1 if gc > 0.2 else -1 if gc < -0.2 else 0
    try:
        bc = float(g("Brent crude").get("chg"))
        bias += -1 if bc > 1.5 else 1 if bc < -1.5 else 0
    except Exception:
        pass
    big = (allc is not None and abs(allc) > 1.5) or (gc is not None and abs(gc) > 0.7)
    pts.append("Options plan: " + ("bias is UP → Calls (buy) favoured on dips" if bias >= 1 else "bias is DOWN → Puts (buy) favoured on bounces" if bias <= -1
               else "no clear bias → let the signals decide, avoid early entries")
               + (". Big overnight move: first 15 minutes will be wild, wait for the trend (9:30+)" if big else ". Wait for the first 15 minutes"))
    if send("🌅 Before market · %s · top points\n\n" % hm + "\n".join("%d. %s" % (i + 1, p) for i, p in enumerate(pts))
            + "\n\n⏰ Reminder: enter today's A/B (Peak / Base) in the 'Buy at open' tab before 9:15, so SMPS-KS and the open-buy report use your levels."
            + "\n\n(paper trading info only)"):
        st["d"] = day
    return st
