"""MCX commodity futures helper: Fyers live prices + 3-minute candles -> BUY / SELL / WAIT with a trade plan.

Same idea as the option helper, for crude oil, natural gas, gold, silver, copper, zinc.
Five checks on the 3-minute chart: opening range (first 30 minutes of the session), VWAP, EMA9 vs EMA20, RSI(14),
previous close. BUY needs >=3 bullish checks and <=1 bearish (strong = 4 or more); SELL is the mirror.
Plan: stop = 0.60% of the entry price, T1 = 0.60%, T2 = 0.90%, T3 = 1.20% (1x, 1.5x, 2x the percentage).

Usage:  python commodities_scan.py --json commodities.json
Needs FYERS_APP_ID and FYERS_TOKEN (same as the other scans). Nothing is written if Fyers gives no data.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

IST = timezone(timedelta(hours=5, minutes=30))
QUOTES_URL = "https://api-t1.fyers.in/data/quotes"
HIST_URL = "https://api-t1.fyers.in/data/history"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# name, label, rupees per 1 price point per lot, lot description (check with your broker; lot sizes can change)
OPT_NAMES = {"GOLD": "Gold", "GOLDM": "Gold mini", "SILVER": "Silver", "SILVERM": "Silver mini"}
ITEMS = [
    ("CRUDEOIL", "Crude oil", 100, "100 barrels"),
    ("CRUDEOILM", "Crude oil mini", 10, "10 barrels"),
    ("NATURALGAS", "Natural gas", 1250, "1250 mmBtu"),
    ("NATGASMINI", "Natural gas mini", 250, "250 mmBtu"),
    ("GOLD", "Gold", 100, "1 kg"),
    ("GOLDM", "Gold mini", 10, "100 g"),
    ("GOLDTEN", "Gold 10 gram", 1, "10 g"),
    ("GOLDGUINEA", "Gold guinea", 1, "8 g"),
    ("GOLDPETAL", "Gold petal", 1, "1 g"),
    ("SILVER", "Silver", 30, "30 kg"),
    ("SILVERM", "Silver mini", 5, "5 kg"),
    ("SILVERMIC", "Silver micro", 1, "1 kg"),
    ("COPPER", "Copper", 2500, "2500 kg"),
    ("ZINC", "Zinc", 5000, "5000 kg"),
]
SESSION_OPEN = (9, 0)       # MCX day session starts 09:00
OR_END = (9, 15)            # opening range = first 15 minutes (MCX opens 9:00; was 30 minutes until 18 Dec 2026)
LAST_SIGNAL = (23, 15)      # no new signals in the last minutes of the session
MIN_CHECKS = 3
PLAN_PCT = 0.006            # default: stop 0.60% of the entry price
PLAN_MULT = (1.0, 1.5, 2.0)  # T1, T2, T3 = 0.60%, 0.90%, 1.20%
PLAN_PCT_BY = {}             # per-commodity override, e.g. {"CRUDEOIL": 0.005}; empty = every commodity uses PLAN_PCT


def candidate_symbols(now):
    """Current month and the next three: Fyers MCX futures are named like MCX:CRUDEOIL26DECFUT."""
    out = []
    for name, *_ in ITEMS:
        for k in range(4):
            m = (now.month - 1 + k) % 12
            y = now.year + (now.month - 1 + k) // 12
            out.append((name, f"MCX:{name}{str(y)[2:]}{MONTHS[m]}FUT"))
    return out


def get_quotes(symbols, hdr):
    """{symbol: dict} for every symbol Fyers knows. Unknown contracts simply come back as errors and are skipped."""
    out = {}
    for i in range(0, len(symbols), 50):
        part = symbols[i:i + 50]
        try:
            r = requests.get(QUOTES_URL, headers=hdr, timeout=30, params={"symbols": ",".join(part)})
            j = r.json()
        except Exception as e:
            print(f"WARNING: Fyers quotes request failed ({e}).")
            return out, str(e)
        if not isinstance(j.get("d"), list):
            msg = str(j)[:200]
            print(f"WARNING: Fyers said: {msg} (token expired? Generate a new one).")
            return out, msg
        for q in j["d"]:
            try:
                v = q["v"]
                if q.get("s") != "ok" or not v.get("lp"):
                    continue
                out[q["n"]] = {
                    "lp": float(v["lp"]), "prev": float(v.get("prev_close_price") or 0) or None,
                    "open": float(v.get("open_price") or 0) or None, "high": float(v.get("high_price") or 0) or None,
                    "low": float(v.get("low_price") or 0) or None, "volume": int(v.get("volume") or 0),
                    "tt": float(v.get("tt") or 0), "bid": float(v.get("bid") or 0) or None, "ask": float(v.get("ask") or 0) or None}
            except Exception:
                continue
        time.sleep(1.4)
    return out, None


CANDLE_MIN = 3             # candle size in minutes (Fyers supports 1, 2, 3, 5, 10 ...)


def get_candles(symbol, hdr, now, resolution=None):
    resolution = str(resolution or CANDLE_MIN)
    try:
        r = requests.get(HIST_URL, headers=hdr, timeout=25, params={
            "symbol": symbol, "resolution": resolution, "date_format": "1", "cont_flag": "1",
            "range_from": (now - timedelta(days=6)).strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")})
        j = r.json()
    except Exception as e:
        print(f"WARNING: candles for {symbol} failed ({e}).")
        return None
    if j.get("s") != "ok" or len(j.get("candles") or []) < 30:
        print(f"WARNING: no usable candles for {symbol}: {str(j)[:120]}")
        return None
    df = pd.DataFrame(j["candles"], columns=["ts", "Open", "High", "Low", "Close", "Volume"])
    df.index = pd.to_datetime(df["ts"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    return df[["Open", "High", "Low", "Close", "Volume"]].astype(float)


def rsi14(close):
    d = close.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    au, ad = up.ewm(alpha=1 / 14, adjust=False).mean(), dn.ewm(alpha=1 / 14, adjust=False).mean()
    rs = au / ad.replace(0, float("nan"))
    r = 100 - 100 / (1 + rs)
    return float(r.iloc[-1]) if len(r) and pd.notna(r.iloc[-1]) else None


def atr14(df):
    pc = df["Close"].shift(1)
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - pc).abs(), (df["Low"] - pc).abs()], axis=1).max(axis=1)
    a = tr.ewm(alpha=1 / 14, adjust=False).mean()
    return float(a.iloc[-1]) if len(a) and pd.notna(a.iloc[-1]) else None


def analyse(df, quote, now, pct=PLAN_PCT):
    """All the numbers and the five checks for one contract. df = short-interval candles (IST index)."""
    last_day = df.index[-1].date()
    today = df[[x == last_day for x in df.index.date]]
    before = df[[x < last_day for x in df.index.date]]
    lp = quote["lp"]
    prev = quote.get("prev") or (float(before["Close"].iloc[-1]) if len(before) else None)
    t = today.index.time
    orb = today[[(x.hour, x.minute) < OR_END for x in t]]
    orh, orl = (float(orb["High"].max()), float(orb["Low"].min())) if len(orb) else (None, None)
    tp = (today["High"] + today["Low"] + today["Close"]) / 3
    vol = today["Volume"]
    vwap = float((tp * vol).sum() / vol.sum()) if vol.sum() > 0 else float(tp.mean())
    ema9 = float(df["Close"].ewm(span=9, adjust=False).mean().iloc[-1])
    ema20 = float(df["Close"].ewm(span=20, adjust=False).mean().iloc[-1])
    rsi, atr = rsi14(df["Close"]), atr14(df)
    after_or = (now.hour, now.minute) >= OR_END and last_day == now.date()
    checks = []

    def add(name, state, text):
        checks.append({"name": name, "state": state, "text": text})
    if orh is not None and after_or:
        add("Opening range", "bull" if lp > orh else "bear" if lp < orl else "neutral",
            f"{'above the high' if lp > orh else 'below the low' if lp < orl else 'inside'} ({orl:g} to {orh:g})")
    else:
        add("Opening range", "neutral", "not ready (first 15 minutes of the session)")
    add("VWAP", "bull" if lp > vwap else "bear", f"{'above' if lp > vwap else 'below'} {vwap:.2f}")
    if ema20 and abs(ema9 - ema20) / ema20 < 0.0003:      # lines under 0.03% apart = flat market, not a trend (15 Dec 2026)
        add(f"{CANDLE_MIN}-min trend", "neutral", "EMA9 and EMA20 almost equal: flat")
    else:
        add(f"{CANDLE_MIN}-min trend", "bull" if ema9 > ema20 else "bear", f"EMA9 {'above' if ema9 > ema20 else 'below'} EMA20")
    if rsi is not None:
        add(f"RSI ({CANDLE_MIN}-min)", "bull" if rsi > 55 else "bear" if rsi < 45 else "neutral", f"{rsi:.0f}")
    else:
        add(f"RSI ({CANDLE_MIN}-min)", "neutral", "n/a")
    if prev:
        add("Previous close", "bull" if lp > prev else "bear", f"{'above' if lp > prev else 'below'} {prev:g}")
    else:
        add("Previous close", "neutral", "n/a")
    bull = sum(c["state"] == "bull" for c in checks)
    bear = sum(c["state"] == "bear" for c in checks)
    signal, strength = "WAIT", ""
    can_signal = after_or and (now.hour, now.minute) <= LAST_SIGNAL
    if can_signal:
        if bull >= MIN_CHECKS and bear <= 1:
            signal, strength = "BUY", "strong" if bull >= 4 else "weak"
        elif bear >= MIN_CHECKS and bull <= 1:
            signal, strength = "SELL", "strong" if bear >= 4 else "weak"
    try:      # Initial Balance check (first hour high/low): see ibcheck.py
        import ibcheck
        ibh, ibl = ibcheck.levels([(x.hour, x.minute) for x in today.index], [float(x) for x in today["High"]], [float(x) for x in today["Low"]], "MCX")
        sig2, str2, note = ibcheck.apply(signal, strength, lp, ibh, ibl, now, "MCX")
        if note:
            add("Initial balance (first hour)", "neutral", note.replace("IB: ", ""))
        signal, strength = sig2, str2
    except Exception as e:
        print(f"NOTE: IB check: {e}")
    plan = None
    if lp:
        u = round(max(lp * pct, 0.01), 2)
        s = 1 if signal != "SELL" else -1
        plan = {"side": "BUY" if s == 1 else "SELL", "entry": round(lp, 2), "unit": u, "pct": pct,
                "stop": round(lp - s * u, 2), "t1": round(lp + s * PLAN_MULT[0] * u, 2),
                "t2": round(lp + s * PLAN_MULT[1] * u, 2), "t3": round(lp + s * PLAN_MULT[2] * u, 2)}
    try:      # price action (completed candles of today only)
        dd = today.iloc[:-1] if len(today) > 4 else today
        py = before[[x == before.index[-1].date() for x in before.index.date]] if len(before) else None
        pdh = round(float(py["High"].max()), 2) if py is not None and len(py) else None
        pdl = round(float(py["Low"].min()), 2) if py is not None and len(py) else None
        pa = pa_info([float(x) for x in dd["Open"]], [float(x) for x in dd["High"]], [float(x) for x in dd["Low"]], [float(x) for x in dd["Close"]],
                     lp, orh, orl, pdh, pdl, vwap, ema9, ema20, 0.30, 1.0, 0.8,
                     mp=mp_info([float(x) for x in dd["High"]], [float(x) for x in dd["Low"]], max(1, 60 // CANDLE_MIN)))
        ymp = mp_info([float(x) for x in py["High"]], [float(x) for x in py["Low"]], max(1, 60 // CANDLE_MIN)) if py is not None and len(py) else None
        if pa.get("mp") and ymp:
            pa["mp"]["y_poc"], pa["mp"]["y_vah"], pa["mp"]["y_val"] = ymp["poc"], ymp["vah"], ymp["val"]
        try:      # market-profile strategy setups (yesterday's value area, completed candles): see mpstrat.py
            import mpstrat
            pa["mpc"] = mpstrat.candidates([float(x) for x in dd["Open"]], [float(x) for x in dd["High"]], [float(x) for x in dd["Low"]],
                                           [float(x) for x in dd["Close"]], (ymp or {}).get("vah"), (ymp or {}).get("val"), (ymp or {}).get("poc"),
                                           max(1, 30 // CANDLE_MIN))
        except Exception as e:
            print(f"NOTE: market-profile setups: {e}")
    except Exception as e:
        pa = None
        print(f"WARNING: price action: {e}")
    last_bar = df.index[-1]
    stale = last_day != now.date() or (now - last_bar).total_seconds() > 20 * 60
    return {"lp": round(lp, 2), "prev": prev, "chg": round(lp - prev, 2) if prev else None,
            "chg_pct": round((lp / prev - 1) * 100, 2) if prev else None,
            "open": quote.get("open"), "high": quote.get("high"), "low": quote.get("low"), "volume": quote.get("volume"),
            "vwap": round(vwap, 2), "orh": orh, "orl": orl, "ema9": round(ema9, 2), "ema20": round(ema20, 2),
            "rsi": round(rsi, 1) if rsi is not None else None, "atr": round(atr, 2) if atr else None,
            "checks": checks, "bull": bull, "bear": bear, "signal": signal, "strength": strength, "plan": plan,
            "last_bar": last_bar.strftime("%Y-%m-%d %H:%M"), "stale": bool(stale),
            "day_closed": last_day != now.date(), "pa": pa, "sideways": bool(pa and pa["sideways"]), "sw_why": (pa or {}).get("sw_why", "")}


# ---------------------------------------------------------------- price action (the same block is in options_scan.py and commodities_scan.py)
# or_max_pct: the 'inside the opening range' test is skipped when that range is wider than this % of the price (MCX uses 1.0)
PA_SW_BARS = 12            # sideways test: the last 12 completed candles ...
PA_SW_PCT = 0.25           # ... moved less than this % of the price (indices; commodities use 0.30)
PA_SWING_BARS = 20         # swing high / low = highest high and lowest low of the last 20 completed candles


MP_BUCKETS = 60            # Market profile: the day's range is cut into about 60 price levels
MP_VA_PCT = 0.70           # value area = the levels holding 70% of the time spent


def mp_info(hi, lo, ib_bars):
    """Market profile (time at price: every completed candle counts once at each price level it touched).
    Returns POC, value area high / low, initial balance high / low and a day type. None until there are 6 candles."""
    n = len(hi)
    if n < 6:
        return None
    top, bot = max(hi), min(lo)
    if top <= bot:
        return None
    step = (top - bot) / MP_BUCKETS
    cnt = [0] * (MP_BUCKETS + 1)
    for h, l in zip(hi, lo):
        for i in range(int((l - bot) / step), int((h - bot) / step) + 1):
            cnt[min(i, MP_BUCKETS)] += 1
    mid = (top + bot) / 2
    poc_i = max(range(len(cnt)), key=lambda i: (cnt[i], -abs(bot + (i + 0.5) * step - mid)))
    lo_i = hi_i = poc_i
    got, need = cnt[poc_i], sum(cnt) * MP_VA_PCT
    while got < need and (lo_i > 0 or hi_i < len(cnt) - 1):
        up = cnt[hi_i + 1] if hi_i < len(cnt) - 1 else -1
        dn = cnt[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1
            got += cnt[hi_i]
        else:
            lo_i -= 1
            got += cnt[lo_i]
    px = lambda i: round(bot + i * step, 2)
    out = dict(poc=round(bot + (poc_i + 0.5) * step, 2), vah=px(hi_i + 1), val=px(lo_i), ibh=None, ibl=None, day_type="building")
    if n >= ib_bars:
        out["ibh"], out["ibl"] = round(max(hi[:ib_bars]), 2), round(min(lo[:ib_bars]), 2)
    return out


def mp_day_type(mp, spot, hi, lo):
    """trend day / balanced day / developing, from the first-hour range (initial balance) and the value area."""
    if not mp or mp.get("ibh") is None:
        return "building"
    ibr = max(mp["ibh"] - mp["ibl"], 1e-9)
    up_ext, dn_ext = max(hi) - mp["ibh"], mp["ibl"] - min(lo)
    if up_ext > 0.5 * ibr and spot > mp["vah"]:
        return "trend (up)"
    if dn_ext > 0.5 * ibr and spot < mp["val"]:
        return "trend (down)"
    if mp["val"] <= spot <= mp["vah"] and up_ext <= 0.5 * ibr and dn_ext <= 0.5 * ibr:
        return "balanced"
    return "developing"


FIB_BARS = 60              # Fibonacci: the swing is looked for in the last 60 completed candles of today (about 3 hours)
FIB_LEVELS = (("38.2", 0.382), ("50", 0.5), ("61.8", 0.618), ("78.6", 0.786))


def fib_info(op, hi, lo, cl, min_pct, up_ok=True, down_ok=True):
    """Fibonacci pullback levels of the latest clear swing (lowest low to highest high of the last candles, or the reverse).
    Entry candidates: the last completed candle dipped into the 38.2 / 50 / 61.8 level and closed back beyond it in the swing direction,
    while the 78.6 level was never broken. The exit level is the 78.6 level."""
    out = dict(dir=None)
    n = min(len(cl), FIB_BARS)
    if n < 10:
        return out
    H, L = list(hi[-n:]), list(lo[-n:])
    h, l = max(H), min(L)
    ih, il = H.index(h), L.index(l)
    size = h - l
    if size <= 0 or size / cl[-1] * 100 < min_pct:
        return out
    up = il < ih
    if up:
        lv = {k: round(h - size * r, 2) for k, r in FIB_LEVELS}
        ext = {"127.2": round(h + size * 0.272, 2), "161.8": round(h + size * 0.618, 2)}
        broken = min(L[ih:]) <= lv["78.6"]
    else:
        lv = {k: round(l + size * r, 2) for k, r in FIB_LEVELS}
        ext = {"127.2": round(l - size * 0.272, 2), "161.8": round(l - size * 0.618, 2)}
        broken = max(H[il:]) >= lv["78.6"]
    out.update(dir="UP" if up else "DOWN", hi=round(h, 2), lo=round(l, 2), size_pct=round(size / cl[-1] * 100, 2), lv=lv, ext=ext, broken=bool(broken), cands=[])
    last_i = ih if up else il
    if broken or last_i >= n - 1:
        return out
    c, o1, h1, l1 = cl[-1], op[-1], hi[-1], lo[-1]
    for k in ("38.2", "50", "61.8"):
        v = lv[k]
        if up and up_ok and l1 <= v < h and c > v and c > o1:
            out["cands"].append(["Fib %s%% pullback (up move)" % k, "UP", lv["78.6"], "%s_%s" % (round(h), round(l))])      # one entry per swing
            break
        if not up and down_ok and h1 >= v > l and c < v and c < o1:
            out["cands"].append(["Fib %s%% pullback (down move)" % k, "DOWN", lv["78.6"], "%s_%s" % (round(h), round(l))])
            break
    return out


def pa_info(op, hi, lo, cl, spot, orh, orl, pdh, pdl, vwap, e9, e20, sw_pct=PA_SW_PCT, or_max_pct=None, fib_min_pct=0.6, mp=None):
    """Price-action numbers from today's COMPLETED candles (lists of open / high / low / close, oldest first).
    Returns swing high / low, a sideways flag with its reason, and the entry candidates of the last completed candle
    [(name, 'UP' or 'DOWN', exit level)]. Only the last completed candle is used, so nothing repaints."""
    out = dict(pdh=pdh, pdl=pdl, swh=None, swl=None, sideways=False, sw_why="", cands=[])
    if len(cl) < 3 or not spot:
        return out
    out["swh"], out["swl"] = round(max(hi[-PA_SWING_BARS:]), 2), round(min(lo[-PA_SWING_BARS:]), 2)
    if orh is not None and orl is not None and orl <= spot <= orh and (or_max_pct is None or (orh - orl) / spot * 100 <= or_max_pct):
        out["sideways"], out["sw_why"] = True, "price is still inside the opening range"
    elif len(cl) >= PA_SW_BARS:
        rng = (max(hi[-PA_SW_BARS:]) - min(lo[-PA_SW_BARS:])) / spot * 100
        if rng < sw_pct:
            out["sideways"], out["sw_why"] = True, "the last %d candles moved only %.2f%%" % (PA_SW_BARS, rng)
    c, pc, o1, h1, l1 = cl[-1], cl[-2], op[-1], hi[-1], lo[-1]
    cands = []
    if orh is not None and c > orh and pc <= orh:
        cands.append(("Opening range break up", "UP", orh))
    if orl is not None and c < orl and pc >= orl:
        cands.append(("Opening range break down", "DOWN", orl))
    if pdh is not None and c > pdh and pc <= pdh:
        cands.append(("Yesterday high break", "UP", pdh))
    if pdl is not None and c < pdl and pc >= pdl:
        cands.append(("Yesterday low break", "DOWN", pdl))
    if vwap and e9 is not None and e20 is not None:
        if e9 > e20 and c > vwap and c > o1 and l1 <= vwap * 1.0005:
            cands.append(("VWAP pullback (up trend)", "UP", min(l1, vwap)))
        if e9 < e20 and c < vwap and c < o1 and h1 >= vwap * 0.9995:
            cands.append(("VWAP pullback (down trend)", "DOWN", max(h1, vwap)))
    out["cands"] = [[n, d, round(x, 2)] for n, d, x in cands]
    try:
        mom_up = bool(not out["sideways"] and vwap and e9 is not None and e20 is not None and e9 > e20 and spot > vwap)       # momentum: with the trend, not sideways
        mom_dn = bool(not out["sideways"] and vwap and e9 is not None and e20 is not None and e9 < e20 and spot < vwap)
        out["fib"] = fib_info(op, hi, lo, cl, fib_min_pct, mom_up, mom_dn)
        if mp:      # market profile decides which Fibonacci entries are allowed: not on a balanced day, and only on the trend side of the POC
            out["mp"] = dict(mp, day_type=mp_day_type(mp, spot, hi, lo))
            fb = out["fib"]
            kept, why = [], ""
            for c in fb.get("cands") or []:
                lvl = fb["lv"].get(c[0].split()[1].rstrip("%"))
                if out["mp"]["day_type"] == "balanced":
                    why = "balanced day (price rotating inside the value area)"
                elif (c[1] == "UP" and spot <= mp["poc"]) or (c[1] == "DOWN" and spot >= mp["poc"]):
                    why = "price is on the wrong side of the point of control"
                else:
                    near = [n for n, v in (("POC", mp["poc"]), ("VAH", mp["vah"]), ("VAL", mp["val"]), ("IB high", mp["ibh"]), ("IB low", mp["ibl"])) if v and lvl and abs(lvl - v) / v <= 0.001]
                    kept.append([c[0] + (" + " + near[0] + " confluence" if near else "")] + list(c[1:]))
            fb["cands"], fb["mp_block"] = kept, ("" if kept else why)
    except Exception:
        out["fib"] = None
    return out


# ---------------------------------------------------------------- trackers (same rules as the Options page)
RENKO_PCT = 0.001          # Renko brick = 0.1% of the price, for any commodity not listed below
RENKO_BRICK = {"GOLD": 100, "GOLDM": 100, "GOLDPETAL": 10, "SILVER": 150, "SILVERM": 150}      # fixed brick in price points
COOLDOWN_MIN = 15          # Trend-break and Renko: no new entry within 15 minutes of the last one
LAST_ENTRY = "23:00"
OPT_TIME_EXIT = "23:15"      # commodity options: every open trade is closed at the premium of the first scan at or after 11:15 pm
FUT_TIME_EXIT = "23:30"      # commodity futures: every open trade is closed at the price of the first scan at or after 11:30 pm (MCX session end)
OPT_LAST_ENTRY = "23:00"     # commodity options: no new trade after 11 pm (any tracker)


OPT_BE_FRAC = 0.5          # option trades: after a gain of half the stop distance (7.5% of the premium) the stop moves to the entry price


def mk_leg(side, entry, pct, t4=False, tb=None):
    u, sg = entry * pct, (1 if side == "BUY" else -1)
    g = dict(entry=round(entry, 2), stop=round(entry - sg * u, 2), t1=round(entry + sg * PLAN_MULT[0] * u, 2), t2=round(entry + sg * PLAN_MULT[1] * u, 2),
             t3=round(entry + sg * PLAN_MULT[2] * u, 2), now=round(entry, 2), high=round(entry, 2), low=round(entry, 2), status="Active")
    if t4:      # option trades: a fourth target (3x the stop distance) that closes the trade
        g["t4"] = round(entry + sg * 3 * u, 2)
    if tb:      # Renko option tracker: after Tk the stop sits tb premium points back from Tk (not at the previous level)
        g["tb"] = round(entry * tb, 2)
    return g


def step_leg(g, side, p, hm):
    """Trailing stop. Futures legs: T1 -> stop to entry, T2 -> stop to T1, T3 closes. SELL is the mirror image.
    Option legs (they carry t4): T1 -> entry, T2 -> T1, T3 -> T2, T4 closes. With tb (Renko option tracker): after Tk the stop is Tk - tb."""
    sg = 1 if side == "BUY" else -1
    fav = lambda v: p * sg >= v * sg           # price has reached v in the profitable direction
    adv = lambda v: p * sg <= v * sg           # price has fallen back to v
    g["now"] = p
    g["high"], g["low"] = max(g.get("high", p), p), min(g.get("low", p), p)
    st = g["status"]
    if st not in ("Active", "T1 hit", "T2 hit", "T3 hit") or g.get("exit_price") is not None:
        return
    if "t4" not in g:
        if hm >= FUT_TIME_EXIT:        # session end: close any still-open futures trade at the current price
            g["status"], g["exit_at"], g["exit_price"] = "Day close (11:30pm)", hm, p
            return
        if st == "T3 hit":
            return
        if fav(g["t3"]):
            g["status"], g["t3_at"], g["exit_price"] = "T3 hit", hm, g["t3"]
        elif fav(g["t2"]) and st != "T2 hit":
            g["status"], g["t2_at"] = "T2 hit", hm
        elif fav(g["t1"]) and st == "Active":
            g["status"], g["t1_at"] = "T1 hit", hm
        elif adv(g["stop"]) and st == "Active":
            g["status"], g["stop_at"], g["exit_price"] = "Stop hit", hm, g["stop"]
        elif st == "T1 hit" and adv(g["entry"]):
            g["status"], g["exit_at"], g["exit_price"] = "Closed at entry", hm, g["entry"]
        elif st == "T2 hit" and adv(g["t1"]):
            g["status"], g["exit_at"], g["exit_price"] = "Closed at T1", hm, g["t1"]
        return
    if hm >= OPT_TIME_EXIT:
        g["status"], g["exit_at"], g["exit_price"] = "Exit at 11:15 pm", hm, p
        return
    if st == "Active" and not g.get("be_hit") and (p - g["entry"]) * sg >= abs(g["entry"] - g["stop"]) * OPT_BE_FRAC:
        g["be_hit"] = True      # gained half the stop distance: the stop moves up to the entry price
    tb = g.get("tb")
    lv = [g["entry"], g["t1"], g["t2"], g["t3"]]           # trailing stop after T1, T2, T3 (plain ladder)
    if fav(g["t4"]):
        g["status"], g["t4_at"], g["exit_price"] = "T4 hit", hm, g["t4"]
    elif fav(g["t3"]) and st != "T3 hit":
        g["status"], g["t3_at"] = "T3 hit", hm
    elif fav(g["t2"]) and st in ("Active", "T1 hit"):
        g["status"], g["t2_at"] = "T2 hit", hm
    elif fav(g["t1"]) and st == "Active":
        g["status"], g["t1_at"] = "T1 hit", hm
    elif st == "Active" and g.get("be_hit") and adv(g["entry"]):
        g["status"], g["exit_at"], g["exit_price"] = "Closed at entry", hm, g["entry"]
    elif st == "Active" and adv(g["stop"]):
        g["status"], g["stop_at"], g["exit_price"] = "Stop hit", hm, g["stop"]
    else:
        k = {"T1 hit": 1, "T2 hit": 2, "T3 hit": 3}.get(st)
        if k:
            lvl = g["t%d" % k] - sg * tb if tb else lv[k - 1]
            if adv(lvl):
                g["status"], g["exit_at"], g["exit_price"] = ("Closed at T%d-%g" % (k, tb) if tb else "Closed at " + ("entry" if k == 1 else "T%d" % (k - 1))), hm, round(lvl, 2)


def side_open(sigs, side, today):
    for s in sigs or []:
        if s.get("date") == today and s.get("side") == side and (s.get("leg") or {}).get("status") in ("Active", "T1 hit", "T2 hit"):
            return True
    return False


def renko(closes, brick):
    last, d, n = None, None, 0
    for c in closes:
        if last is None:
            last = c
            continue
        while True:
            if d in (None, "up") and c >= last + brick:
                last, d, n = last + brick, "up", n + 1
            elif d == "up" and c <= last - 2 * brick:
                last, d, n = last - 2 * brick, "down", n + 1
            elif d in (None, "down") and c <= last - brick:
                last, d, n = last - brick, "down", n + 1
            elif d == "down" and c >= last + 2 * brick:
                last, d, n = last + 2 * brick, "up", n + 1
            else:
                break
    return d, last, n


def mins(hm):
    return int(hm[:2]) * 60 + int(hm[3:])


def update_tracker(prev, r, now, ev, exit_lvl, strength, close_on_exit=False, extra=None):
    """Follow today's trades of one commodity; add a new one when ev is BUY/SELL and no trade of that side is still running."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    sigs = [x for x in (prev or []) if x.get("date") == today]
    p = r["lp"]
    for x in sigs:
        step_leg(x["leg"], x["side"], p, hm)
        e = x.get("exit")
        if e and not x.get("exit_hit") and ((x["side"] == "BUY" and p < e) or (x["side"] == "SELL" and p > e)):
            x["exit_hit"], x["exit_time"] = True, hm
            lg = x["leg"]
            if close_on_exit and lg.get("status") in ("Active", "T1 hit", "T2 hit"):
                lg["status"], lg["exit_at"], lg["exit_price"] = "Exit (bricks back)", hm, p      # the price fell back through the Renko exit line
    if ev in ("BUY", "SELL") and not r.get("stale") and not side_open(sigs, ev, today):
        sigs.append(dict(date=today, time=hm, side=ev, strength=strength, price=p, exit=round(exit_lvl, 2) if exit_lvl else None,
                         exit_hit=False, sw=bool(r.get("sideways")), leg=mk_leg(ev, p, (r.get("plan") or {}).get("pct") or PLAN_PCT), **(extra or {})))
    return sigs


def cooled(sigs, now):
    if not sigs or sigs[-1].get("date") != now.strftime("%Y-%m-%d"):
        return False
    return mins(now.strftime("%H:%M")) - mins(sigs[-1]["time"]) < COOLDOWN_MIN


def run_trackers(out, tbs, key, r, df, now):
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    p1, p2, p3, p4 = (out[k].get(key) or [] for k in ("track", "track2", "track3", "track4"))
    live = not r.get("stale") and "09:15" <= hm <= LAST_ENTRY
    # 1) signal tracker: the BUY/SELL call of the page
    sg = r["signal"] if r["signal"] in ("BUY", "SELL") else None
    p1s = [x for x in p1 if x.get("date") == today]
    ev1 = sg if sg and (not p1s or p1s[-1]["side"] != sg) else None
    evs = {"1": (ev1, None)}
    out["track"][key] = update_tracker(p1, r, now, ev1, None, r.get("strength"))
    # 2) trend-break tracker: price turns through EMA20 and VWAP
    st = "bull" if r["lp"] > r["ema20"] * 1.0005 and r["lp"] > r["vwap"] else "bear" if r["lp"] < r["ema20"] * 0.9995 and r["lp"] < r["vwap"] else "flat"
    ev, last = None, tbs.get(key)
    cool = cooled(p2, now)
    if live and st in ("bull", "bear"):
        want = "BUY" if st == "bull" else "SELL"
        if last is None:
            ev = want
        elif last != st and not cool:
            ev = want
    if live and not (last is not None and last != st and cool):
        tbs[key] = st
    evs["2"] = (ev, r["ema20"])
    out["track2"][key] = update_tracker(p2, r, now, ev, r["ema20"], "trend")
    # 3) Renko tracker: the last brick changes colour (completed candles only, so it does not repaint)
    ev, rk = None, None
    try:
        day = df[[x == now.date() for x in df.index.date]]
        cl = [float(x) for x in (day["Close"].iloc[:-1] if len(day) > 10 else day["Close"])]
        brick = RENKO_BRICK.get(key) or round(max(r["lp"] * RENKO_PCT, 0.01), 2)
        rd, rl, rn = renko(cl, brick)
        rk = dict(dir=rd, brick=brick, n=rn, last=rl, exit=(rl - 2 * brick if rd == "up" else rl + 2 * brick) if rd else None)
    except Exception:
        pass
    if rk and rk["dir"] and live:
        last, cool = tbs.get(key + "_rk"), cooled(p3, now)
        want = "BUY" if rk["dir"] == "up" else "SELL"
        if last is None:
            ev = want
        elif last != rk["dir"] and not cool:
            ev = want
        if not (last is not None and last != rk["dir"] and cool):
            tbs[key + "_rk"] = rk["dir"]
    evs["3"] = (ev, (rk or {}).get("exit"))
    out["track3"][key] = update_tracker(p3, r, now, ev, (rk or {}).get("exit"), "renko")
    # 4) Renko, exit 3 bricks back (experimental): enter on a colour change, or on a new brick in the same direction once flat;
    #    the trade is closed when the price falls 3 bricks back from the last brick; no cooldown
    ev4, rk3 = None, None
    if rk and rk["dir"] and rk.get("last") is not None:
        b, last = rk["brick"], rk["last"]
        rk3 = last - 3 * b if rk["dir"] == "up" else last + 3 * b
        want = "BUY" if rk["dir"] == "up" else "SELL"
        prev4 = tbs.get(key + "_rk4")
        if live:
            if prev4 is None:
                ev4 = want
            elif prev4["d"] != rk["dir"]:
                ev4 = want
            elif rk["n"] > prev4["n"]:
                ev4 = want               # a new brick in the same direction; it is taken only if no trade of this side is running
            tbs[key + "_rk4"] = {"d": rk["dir"], "n": rk["n"]}
    out["track4"][key] = update_tracker(p4, r, now, ev4, rk3, "renko3", close_on_exit=True)
    evs["4"] = (ev4, rk3)
    # 5) weak-signal tracker (options only): 2 of the 5 checks (the Signal tracker needs 3); one entry per change of side, 15-minute wait
    ev5, bu, be = None, r.get("bull") or 0, r.get("bear") or 0
    wd = "BUY" if (bu >= 2 and be <= 1 and bu > be) else "SELL" if (be >= 2 and bu <= 1 and be > bu) else None
    if wd and live:
        last, lt = tbs.get(key + "_wk"), tbs.get(key + "_wkt")
        cool5 = lt is not None and mins(hm) - mins(lt) < COOLDOWN_MIN
        if last != wd and not cool5:
            ev5 = wd
        if not (last is not None and last != wd and cool5):
            tbs[key + "_wk"] = wd
        if ev5:
            tbs[key + "_wkt"] = hm
    evs["5"] = (ev5, r["ema20"])
    # 6) price-action tracker (options only): opening range break, yesterday high / low break, VWAP pullback in a trend; last completed candle only,
    #    each event once a day, 15-minute wait between entries
    ev6, ex6, nm6, pa = None, None, None, r.get("pa") or {}
    fired = list(tbs.get(key + "_pa") or [])
    if pa.get("cands") and live:
        lt6 = tbs.get(key + "_pat")
        cool6 = lt6 is not None and mins(hm) - mins(lt6) < COOLDOWN_MIN
        for n_, d_, x_ in pa["cands"]:
            if n_ in fired:
                continue
            if cool6:
                break
            fired.append(n_)
            ev6, ex6, nm6 = ("BUY" if d_ == "UP" else "SELL"), x_, n_
            tbs[key + "_pat"] = hm
            break
    tbs[key + "_pa"] = fired
    evs["6"] = (ev6, ex6, nm6)
    # 7) Fibonacci tracker (options only): pullback to the 38.2 / 50 / 61.8 level of the latest swing, last completed candle only,
    #    each level once per swing, 15-minute wait between entries, exit when the 78.6 level is lost
    ev7, ex7, nm7, fb = None, None, None, (r.get("pa") or {}).get("fib") or {}
    fired7 = list(tbs.get(key + "_fib") or [])
    if fb.get("cands") and live:
        lt7 = tbs.get(key + "_fibt")
        cool7 = lt7 is not None and mins(hm) - mins(lt7) < COOLDOWN_MIN
        for n_, d_, x_, k_ in fb["cands"]:
            if k_ in fired7:
                continue
            if cool7:
                break
            fired7.append(k_)
            ev7, ex7, nm7 = ("BUY" if d_ == "UP" else "SELL"), x_, n_
            tbs[key + "_fibt"] = hm
            break
    tbs[key + "_fib"] = fired7
    evs["7"] = (ev7, ex7, nm7)
    # 8) market-profile tracker (options only): 80% rule, value-area edge rejection, acceptance outside value (see mpstrat.py);
    #    each setup once a day; one trade at a time, at most 3 a day and the 15-minute wait are applied in run_options
    ev8, ex8, nm8, tg8 = None, None, None, None
    fired8 = list(tbs.get(key + "_mp") or [])
    tbs[key + "_mp"] = fired8          # run_options adds a setup here once it is traded
    if (r.get("pa") or {}).get("mpc") and live:
        for n_, d_, x_, t_, k_ in r["pa"]["mpc"]:
            if k_ in fired8:
                continue
            ev8, ex8, nm8, tg8 = ("BUY" if d_ == "UP" else "SELL"), x_, n_, t_
            break
    evs["8"] = (ev8, ex8, nm8, tg8, fired8)
    # 9) strong-only tracker (options only): a STRONG BUY/SELL signal that is not sideways; exit when the futures go back through VWAP
    sg9 = r["signal"] if r["signal"] in ("BUY", "SELL") and r.get("strength") == "strong" and not r.get("sideways") and live else None
    evs["9"] = (sg9, r.get("vwap") if sg9 else None, "strong only")
    return evs


# ---------------------------------------------------------------- commodity OPTIONS (gold, gold mini, silver, silver mini)
OPT_ITEMS = {"GOLD": 1000, "GOLDM": 1000, "SILVER": 1000, "SILVERM": 1000}      # strike gap used here (Gold: 1000 from 17 Dec 2026, the busier round strikes; MCX also lists 500s)
OPT_PCT = 0.15             # option premium: stop 15%, T1 15%, T2 22.5%, T3 30% (1x, 1.5x, 2x), a long trade; a sold option is the mirror image
OPT_TRAIL_BACK = 0.0625    # Renko option tracker: after Tk the stop is Tk minus 6.25% of the entry premium (the Nifty rule: 15 points on a 36-point stop)
OPT_LEVELS = 10            # ATM 1 .. ATM 10 (was 4 until 17 Dec 2026)
CHAIN_URL = "https://api-t1.fyers.in/data/options-chain-v3"


def opt_chain_info(fut_sym, hdr):
    """Expiry dates (nearest first) and the price of the futures the options sit on, from the Fyers option chain."""
    j = requests.get(CHAIN_URL, headers=hdr, params={"symbol": fut_sym, "strikecount": 1}, timeout=30).json()
    d = j.get("data") or {}
    exps = []
    for e in d.get("expiryData") or []:
        try:
            exps.append(datetime.strptime(e["date"], "%d-%m-%Y").date())
        except Exception:
            pass
    ref = None
    for o in d.get("optionsChain") or []:
        if not o.get("option_type") and o.get("ltp"):
            ref = float(o["ltp"])
            break
    return exps, ref


def opt_sym(name, exp, strike, ot):
    return f"MCX:{name}{exp.year % 100:02d}{MONTHS[exp.month - 1]}{int(strike)}{ot}"


def opt_strikes(ref, grid, side):
    import math
    if side == "CE":
        base = math.floor(ref / grid) * grid
        return [base - n * grid for n in range(OPT_LEVELS)]
    base = math.ceil(ref / grid) * grid
    return [base + n * grid for n in range(OPT_LEVELS)]


def oside_open(sigs, side, today):
    for s in sigs or []:
        if s.get("date") == today and s.get("side") == side and any(g.get("status") in ("Active", "T1 hit", "T2 hit", "T3 hit") and g.get("exit_price") is None for g in s.get("legs", [])):
            return True
    return False


def run_options(oc, name, r, evs, hdr, now):
    """One underlying: ATM 1-4 rows for calls and puts, and the three option trackers (buy, sell same side, sell opposite side)."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    grid = OPT_ITEMS[name]
    exps, ref = [], None
    try:
        exps, ref = opt_chain_info(r["symbol"], hdr)
    except Exception as e:
        print(f"WARNING: option chain for {name}: {e}")
    exp = next((d for d in exps if d >= now.date()), None)
    if exp is None:
        prev = (oc["rows"].get(name) or {}).get("expiry_iso")
        exp = datetime.strptime(prev, "%Y-%m-%d").date() if prev else None
    if exp is None:
        raise RuntimeError("no option expiry found")
    ref = ref or r["lp"]
    picks = {side: opt_strikes(ref, grid, side) for side in ("CE", "PE")}
    tracked = {}
    for t in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
        for sg in oc["tr"][t].get(name) or []:
            if sg.get("date") != today:
                continue
            for g in sg.get("legs", []):
                tracked[g["symbol"]] = (sg["side"], g["strike"])
            for g in sg.get("opp") or []:
                tracked[g["symbol"]] = ("PE" if sg["side"] == "CE" else "CE", g["strike"])
    want = {opt_sym(name, exp, k, side): (side, k) for side in picks for k in picks[side]}
    want.update(tracked)
    q, _ = get_quotes(list(want), hdr)
    rows = {}
    for side in ("CE", "PE"):
        rows[side] = []
        for n, k in enumerate(picks[side], 1):
            sym = opt_sym(name, exp, k, side)
            v = (q.get(sym) or {}).get("lp")
            row = {"level": f"ATM {n}", "strike": k, "symbol": sym, "ltp": v}
            if v:
                row["plan"] = mk_leg("BUY", v, OPT_PCT)
            rows[side].append(row)
    oc["rows"][name] = dict(key=name, label=OPT_NAMES[name], fut=r["symbol"], ref=round(ref, 2), expiry=exp.strftime("%d-%m-%Y"), expiry_iso=exp.isoformat(),
                           grid=grid, signal=r["signal"], strength=r.get("strength"), mult=r["mult"], rows=rows)
    if name == "GOLDM":
        try:      # SMP strategy: Gold Mini option buying (see smpmcx.py)
            import smpmcx
            oc["smp"] = smpmcx.update(oc.get("smp"), now, r.get("_smp"), rows, lambda syms: get_quotes(syms, hdr)[0], r.get("mult") or 10,
                                      lambda sym: get_candles(sym, hdr, now, "1"))
        except Exception as e:
            print(f"WARNING: SMP strategy: {e}")
    # premium history (for the charts and for re-running trades with your own percentages)
    for sym, (side, k) in want.items():
        v = (q.get(sym) or {}).get("lp")
        if v:
            ser = oc["prem"]["s"].setdefault(f"{name}|{side}|{int(k)}", [])
            if not ser or ser[-1][0] != hm:
                ser.append([hm, round(float(v), 2)])
            del ser[:-700]
    # trackers
    LBL = None
    for t in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
        LBL = "Exit (level lost)" if t in ("6", "7", "8", "9") else "Exit (bricks back)"
        sigs = [x for x in (oc["tr"][t].get(name) or []) if x.get("date") == today]
        for sg in sigs:
            for g in sg["legs"]:
                p = (q.get(g["symbol"]) or {}).get("lp")
                if p:
                    step_leg(g, "BUY", p, hm)
                    if g.get("sh"):
                        step_leg(g["sh"], "SELL", p, hm)
            for g in sg.get("opp") or []:
                p = (q.get(g["symbol"]) or {}).get("lp")
                if p:
                    step_leg(g["sh"], "SELL", p, hm)
            e = sg.get("exit")
            if e and not sg.get("exit_hit") and ((sg["side"] == "CE" and ref < e) or (sg["side"] == "PE" and ref > e)):
                sg["exit_hit"], sg["exit_time"] = True, hm
                if t in ("4", "6", "7", "8", "9"):
                    sg["exit_close"] = True
            if sg.get("tgt") is not None and not sg.get("exit_close") and ((sg["side"] == "CE" and ref >= sg["tgt"]) or (sg["side"] == "PE" and ref <= sg["tgt"])):
                sg["exit_close"], sg["tgt_hit"] = True, hm      # market-profile tracker: the futures reached the profile target
            if sg.get("exit_close"):      # 3-bricks-back tracker: the futures price fell back through the exit line, so close everything still open at the latest premium
                for g in sg["legs"]:
                    p = (q.get(g["symbol"]) or {}).get("lp")
                    for h in (g, g.get("sh")):
                        if h and p and h.get("status") in ("Active", "T1 hit", "T2 hit", "T3 hit") and h.get("exit_price") is None:
                            h["status"], h["exit_at"], h["exit_price"] = ("Target (profile)" if sg.get("tgt_hit") else LBL), hm, float(p)
                for g in sg.get("opp") or []:
                    p = (q.get(g["symbol"]) or {}).get("lp")
                    if p and g["sh"].get("status") in ("Active", "T1 hit", "T2 hit", "T3 hit") and g["sh"].get("exit_price") is None:
                        g["sh"]["status"], g["sh"]["exit_at"], g["sh"]["exit_price"] = ("Target (profile)" if sg.get("tgt_hit") else LBL), hm, float(p)
        ev, ex, *pn = (tuple(evs.get(t, (None, None))) + (None,))[:3]
        tg8 = evs["8"][3] if t == "8" and evs.get("8") else None
        side = "CE" if ev == "BUY" else "PE" if ev == "SELL" else None
        if t == "8" and side and (oside_open(sigs, "CE", today) or oside_open(sigs, "PE", today) or len(sigs) >= 3):
            side = None          # market profile: one trade at a time, at most 3 a day (the setup stays unused and can still fire later)
        if t == "8" and side and not r.get("stale") and hm <= OPT_LAST_ENTRY and not cooled(sigs, now):
            evs["8"][4].append(next(x[4] for x in r["pa"]["mpc"] if x[0] == pn[0]))      # the setup is used up once a trade is taken
        if side and not r.get("stale") and hm <= OPT_LAST_ENTRY and not oside_open(sigs, side, today) and not (t in ("2", "3", "5", "6", "7", "8", "9") and cooled(sigs, now)) and not (t == "7" and len(sigs) >= 2):
            other = "PE" if side == "CE" else "CE"
            tbp = OPT_TRAIL_BACK if t in ("3", "4") else None
            legs = [dict(strike=x["strike"], symbol=x["symbol"], sh=mk_leg("SELL", x["ltp"], OPT_PCT, True, tbp), **mk_leg("BUY", x["ltp"], OPT_PCT, True, tbp)) for x in rows[side] if x.get("ltp")]
            opp = [dict(strike=x["strike"], symbol=x["symbol"], sh=mk_leg("SELL", x["ltp"], OPT_PCT, True, tbp)) for x in rows[other] if x.get("ltp")]
            if legs:
                sigs.append(dict(date=today, time=hm, side=side, ref=round(ref, 2), exit=round(ex, 2) if ex else None, exit_hit=False, sw=bool(r.get("sideways")), legs=legs, opp=opp, **({"pa": pn[0]} if t in ("6", "7", "8") and pn and pn[0] else {}), **({"strength": "strong only"} if t == "9" else {}), **({"tgt": tg8} if tg8 is not None else {})))
        oc["tr"][t][name] = sigs


def _opt_px(o):
    """the at-the-money strike of an MCX option card and {strike: (CE ltp, PE ltp)} from its rows"""
    d = {}
    for t in ("CE", "PE"):
        for x in (o.get("rows") or {}).get(t) or []:
            try:
                d.setdefault(int(float(x["strike"])), [None, None])[0 if t == "CE" else 1] = x.get("ltp")
            except Exception:
                pass
    ce = ((o.get("rows") or {}).get("CE") or [{}])[0].get("strike")
    return {"atm": int(float(ce)) if ce is not None else None, "px": {k: tuple(v) for k, v in d.items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="commodities.json")
    a = ap.parse_args()
    app_id, token = __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_APP_ID", "")), __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_TOKEN", ""))
    if not (app_id and token):
        print("ERROR: FYERS_APP_ID / FYERS_TOKEN are not set.")
        sys.exit(1)
    hdr = {"Authorization": f"{app_id}:{token}"}
    now = datetime.now(IST)
    cands = candidate_symbols(now)
    quotes, err = get_quotes([s for _, s in cands], hdr)
    if not quotes:
        print("ERROR: no commodity prices received - nothing saved.")
        sys.exit(1)
    try:
        old_all = json.load(open(a.json))
    except Exception:
        old_all = {}
    old = {i["key"]: i for i in old_all.get("items", [])}
    tbs = old_all.get("tbstate") or {}
    if tbs.get("date") != now.strftime("%Y-%m-%d"):
        tbs = {"date": now.strftime("%Y-%m-%d")}
    trk = {k: dict(old_all.get(k) or {}) for k in ("track", "track2", "track3", "track4")}
    pxs = old_all.get("px") or {}
    if pxs.get("date") != now.strftime("%Y-%m-%d"):
        pxs = {"date": now.strftime("%Y-%m-%d"), "s": {}}      # price of every commodity at each scan today (the page re-runs trades with your own stop / targets on it)
    pxs.setdefault("s", {})
    oc = {"smp": old_all.get("smp"), "rows": {}, "tr": {t: dict(old_all.get("otrack" + ("" if t == "1" else t)) or {}) for t in ("1", "2", "3", "4", "5", "6", "7", "8", "9")},
          "prem": old_all.get("oprem") or {}}
    if oc["prem"].get("date") != now.strftime("%Y-%m-%d"):
        oc["prem"] = {"date": now.strftime("%Y-%m-%d"), "s": {}}
    oc["prem"].setdefault("s", {})
    oc["rows"] = {k: v for k, v in (old_all.get("opt") or {}).items()}
    items, warn = [], []
    sth_old, sth = old_all.get("buyers_hist") or {}, {}

    def keep_old(name, why):
        """This commodity could not be refreshed this round: show its last card (same day) marked as old, instead of dropping it."""
        o = old.get(name)
        if o and str(o.get("last_bar", ""))[:10] == now.strftime("%Y-%m-%d"):
            o = dict(o, stale=True, old_card=True, stale_why=why)
            items.append(o)

    for name, label, mult, lot in ITEMS:
        found = [(s, quotes[s]) for n, s in cands if n == name and s in quotes]
        if not found:
            warn.append(f"{label}: no active contract found")
            continue
        sym, q = max(found, key=lambda x: x[1]["volume"])   # most traded month = the active contract
        df = get_candles(sym, hdr, now)
        time.sleep(1.3)
        if df is None:
            warn.append(f"{label}: no {CANDLE_MIN}-minute candles")
            keep_old(name, "candles could not be downloaded")
            continue
        try:
            r = analyse(df, q, now, PLAN_PCT_BY.get(name, PLAN_PCT))
        except Exception as e:
            warn.append(f"{label}: could not analyse ({e})")
            keep_old(name, "could not be analysed")
            continue
        r.update({"key": name, "label": label, "symbol": sym, "mult": mult, "lot": lot})
        try:      # the whole latest session (9:00 am to 11:30 pm), for the day chart on the page
            tail = df[df.index.date == df.index[-1].date()].tail(300)
            r["candles"] = {"t": [x.strftime("%H:%M") for x in tail.index], "o": [round(float(v), 2) for v in tail["Open"]],
                            "h": [round(float(v), 2) for v in tail["High"]], "l": [round(float(v), 2) for v in tail["Low"]],
                            "c": [round(float(v), 2) for v in tail["Close"]]}
        except Exception:
            pass
        try:
            ser = pxs["s"].setdefault(name, [])
            hm0 = now.strftime("%H:%M")
            if not ser or ser[-1][0] != hm0:
                ser.append([hm0, r["lp"]])
            del ser[:-700]
        except Exception:
            pass
        evs = {}
        try:
            evs = run_trackers(trk, tbs, name, r, df, now) or {}
        except Exception as e:
            print(f"WARNING: trackers for {label}: {e}")
        if name in OPT_ITEMS:
            try:      # buyers vs sellers for gold / silver: futures volume and order book (optional, never stops the scan)
                import strength
                parts = dict(vol=strength.vol_df(df, now, CANDLE_MIN), book=strength.book(sym, hdr))
                r["buyers"], sth[name] = strength.build(parts, sth_old.get(name), now)
            except Exception as e:
                print(f"NOTE: buyers vs sellers for {label}: {e}")
            if name == "GOLDM":
                try:      # SMP signal from the completed 3-minute Gold Mini futures candles
                    import smpmcx
                    r["_smp"] = smpmcx.signal(df.iloc[:-1])
                except Exception as e:
                    print(f"NOTE: SMP signal: {e}")
            try:
                run_options(oc, name, r, evs, hdr, now)
                time.sleep(1.3)
            except Exception as e:
                print(f"WARNING: options for {label}: {e}")
        o = old.get(name)
        same = o and o.get("signal") == r["signal"] and o.get("last_bar", "")[:10] == r["last_bar"][:10]
        r["since"] = o.get("since") if same and o.get("since") else now.strftime("%H:%M")
        items.append(r)
    if not items:
        print("ERROR: no commodity could be analysed - nothing saved.")
        sys.exit(1)
    for w in warn:
        print("WARNING:", w)
    sgh = dict(old_all.get("sig_hist") or {})
    try:      # signal history for the day of the MCX option boxes (same state the top box shows)
        import sighist
        if sighist.market_open(now, "MCX"):
            for k, o in (oc["rows"] or {}).items():
                it = next((x for x in items if x.get("key") == k), {})
                sgh[k] = sighist.update(sgh.get(k), sighist.cat(o.get("signal"), o.get("strength") or it.get("strength"), "BUY", "SELL"), now, o.get("ref") or it.get("lp"), _opt_px(o), it.get("vwap"))
    except Exception as e:
        print(f"NOTE: signal history: {e}")
    sig = ", ".join(f"{i['label']} {i['signal']}" for i in items if i["signal"] != "WAIT") or "none"
    print(f"Commodities: {len(items)} of {len(ITEMS)} analysed; signals: {sig}")
    out = {"updated": datetime.now(timezone.utc).isoformat(), "now_ist": now.strftime("%Y-%m-%d %H:%M"),
           "items": items, "warnings": warn, "track": trk["track"], "track2": trk["track2"], "track3": trk["track3"], "track4": trk["track4"], "tbstate": tbs, "px": pxs,
           "opt": oc["rows"], "otrack": oc["tr"]["1"], "otrack2": oc["tr"]["2"], "otrack3": oc["tr"]["3"], "otrack4": oc["tr"]["4"], "otrack5": oc["tr"]["5"], "otrack6": oc["tr"]["6"], "otrack7": oc["tr"]["7"], "otrack8": oc["tr"]["8"], "otrack9": oc["tr"]["9"], "smp": oc.get("smp"), "oprem": oc["prem"],
           "buyers_hist": sth, "sig_hist": sgh}
    try:      # phone alert when the market state changes (needs the Telegram secrets; otherwise does nothing)
        import notify
        out["alertstate"] = notify.check(old_all.get("alertstate"), [(i["key"], i["label"], not i.get("stale") and not i.get("day_closed"), notify.state_of(i.get("strength"), i.get("signal"), i.get("sideways")), notify.buyers_line(i.get("buyers")), notify.log_line(sgh.get(i["key"])), notify.gap_line(i.get("lp"), i.get("vwap"))) for i in items if i["key"] in OPT_ITEMS and i["key"] not in notify.MUTED], "MCX", now.strftime("%H:%M"))
        out["spikestate"] = notify.spike(old_all.get("spikestate"), [(i["key"], i["label"], not i.get("stale") and not i.get("day_closed") and now.strftime("%H:%M") >= "09:15", i.get("candles"), i.get("vwap"), i.get("lp")) for i in items if i["key"] in OPT_ITEMS and i["key"] not in notify.MUTED], "MCX", now.strftime("%H:%M"))
        out["anstate"] = notify.analysis(old_all.get("anstate"), [dict(name=i["label"], price=i.get("lp"), chg_pct=i.get("chg_pct"), state=notify.state_of(i.get("strength"), i.get("signal"), i.get("sideways")), buyers=i.get("buyers"), candles=i.get("candles"), vwap=i.get("vwap"), log=sgh.get(i["key"])) for i in items if i["key"] in OPT_ITEMS and i["key"] not in notify.MUTED and not i.get("stale") and not i.get("day_closed")], "MCX", now)
    except Exception as e:
        print("WARNING: alert:", type(e).__name__)
        out["alertstate"] = old_all.get("alertstate") or {}
        out.setdefault("spikestate", old_all.get("spikestate") or {})
        out.setdefault("anstate", old_all.get("anstate") or {})
    oldat = old_all.get("autotrade") or {}
    try:
        import autotrade_dry
        out["autotrade"] = autotrade_dry.update_mcx(out, oldat, now)       # dry run only: no order is ever sent
    except Exception as e:
        print("WARNING: auto-trade dry run:", e)
        out["autotrade"] = oldat
    try:      # count every option exit 0.5% worse (realistic fills); see slippage.py
        import slippage
        slippage.apply(out, ("otrack",))
    except Exception as e:
        print(f"WARNING: slippage not applied ({e})")
    with open(a.json, "w") as f:
        json.dump(out, f)


if __name__ == "__main__":
    main()
