#!/usr/bin/env python3
"""Index option helper for Nifty and Sensex (option BUYING ideas, indicative only).

For each index it works out a direction (Call / Put / Wait) from the index's own movement, then lists the
5 strikes on a 100-point grid on the matching side with live premiums from Fyers.
Needs FYERS_APP_ID and FYERS_TOKEN (same as the stock scan). Writes options.json for options.html.
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

IST = timezone(timedelta(hours=5, minutes=30))
FY = "https://api-t1.fyers.in/data"
INDICES = {
    "NIFTY": dict(name="Nifty 50", fy_index="NSE:NIFTY50-INDEX", yf="^NSEI", step=50, exch="NSE",
                  prefix="NIFTY", expiry_weekday=1),      # weekly expiry: Tuesday
    "SENSEX": dict(name="Sensex", fy_index="BSE:SENSEX-INDEX", yf="^BSESN", step=100, exch="BSE",
                   prefix="SENSEX", expiry_weekday=3),    # weekly expiry: Thursday
}
LEVELS = [("Strike %d" % (n + 1), n) for n in range(10)]   # 10 strikes per side (was 5 until 17 Dec 2026)
GRID = 100   # strikes are picked on a 100-point grid
SL_PTS, T1_PTS, T2_PTS, T3_PTS, T4_PTS, T5_PTS = 36, 36, 54, 72, 108, 144   # option premium points (stop-loss, targets 1-5)
MIN_CHECKS = 3                                    # checks (of 5) needed for a signal; 4+ = strong, 3 = weak
DIP_PCT = 10                                       # 'wait for a dip' limit price = entry minus this %


# ---------------------------------------------------------------- Fyers helpers
def fy_get(path, params, app_id, token):
    r = requests.get(f"{FY}/{path}", headers={"Authorization": f"{app_id}:{token}"}, params=params, timeout=30)
    return r.json()


def fy_quotes(symbols, app_id, token):
    """{symbol: quote dict} from the Fyers quotes API (max 50 symbols per call)."""
    out = {}
    for i in range(0, len(symbols), 50):
        j = fy_get("quotes", {"symbols": ",".join(symbols[i:i + 50])}, app_id, token)
        if j.get("s") != "ok" or not isinstance(j.get("d"), list):
            raise RuntimeError(f"Fyers quotes said: {str(j)[:200]}")
        for q in j["d"]:
            if q.get("s") == "ok" and isinstance(q.get("v"), dict):
                out[q.get("n")] = q["v"]
    return out


def parse_chain(j):
    """Rows from Fyers' option-chain reply. Tolerant about missing fields."""
    d = j.get("data") or {}
    rows = []
    for o in d.get("optionsChain") or []:
        ot, k = o.get("option_type"), o.get("strike_price")
        if ot in ("CE", "PE") and k and float(k) > 0:
            rows.append(dict(type=ot, strike=float(k), symbol=o.get("symbol"), ltp=o.get("ltp"), bid=o.get("bid"),
                             ask=o.get("ask"), oi=o.get("oi"), oich=o.get("oich"), vol=o.get("volume")))
    exp = [e.get("date") for e in d.get("expiryData") or [] if e.get("date")]
    return rows, exp


def fy_chain(index_symbol, app_id, token, count=10):
    j = fy_get("options-chain-v3", {"symbol": index_symbol, "strikecount": count}, app_id, token)
    if j.get("s") != "ok" and j.get("code") != 200:
        raise RuntimeError(f"Fyers option chain said: {str(j)[:200]}")
    return parse_chain(j)


# ---------------------------------------------------------------- symbol building (fallback)
def next_expiry(weekday, now):
    d = now.date()
    while d.weekday() != weekday:
        d += timedelta(1)
    if d == now.date() and (now.hour, now.minute) >= (15, 30):
        d += timedelta(7)
    return d


def is_last_of_month(d):
    return (d + timedelta(7)).month != d.month


def opt_symbol(cfg, exp, strike, ot):
    yy = exp.year % 100
    if is_last_of_month(exp):
        mid = f"{yy:02d}{exp.strftime('%b').upper()}"
    else:
        m = str(exp.month) if exp.month <= 9 else {10: "O", 11: "N", 12: "D"}[exp.month]
        mid = f"{yy:02d}{m}{exp.day:02d}"
    return f"{cfg['exch']}:{cfg['prefix']}{mid}{int(strike)}{ot}"


def front_future(cfg, now):
    """Front-month futures symbol, e.g. NSE:NIFTY26DECFUT (expiry = last weekday of the month)."""
    y, m = now.year, now.month
    last = max(d for d in (date(y, m, 1) + timedelta(i) for i in range(31)) if d.month == m and d.weekday() == cfg["expiry_weekday"])
    if now.date() > last:
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return f"{cfg['exch']}:{cfg['prefix']}{y % 100:02d}{date(y, m, 1).strftime('%b').upper()}FUT"


# ---------------------------------------------------------------- indicators
def ema(v, n):
    return float(pd.Series(v).ewm(span=n, adjust=False).mean().iloc[-1])


def rsi14(v):
    v = list(map(float, v))
    if len(v) < 15:
        return None
    dl = [b - a for a, b in zip(v, v[1:])]
    g, l = [max(x, 0) for x in dl], [max(-x, 0) for x in dl]
    ag, al = sum(g[:14]) / 14, sum(l[:14]) / 14
    for x, y in zip(g[14:], l[14:]):
        ag, al = (ag * 13 + x) / 14, (al * 13 + y) / 14
    return 100.0 if al == 0 else round(100 - 100 / (1 + ag / al), 1)


def index_candles(yf_symbol):
    """CANDLE_MIN-minute candles (IST) for the last few sessions from Yahoo (3-minute = 1-minute candles joined in threes)."""
    import yfinance as yf
    global CANDLE_MIN

    def get(interval):
        d = yf.download(yf_symbol, period="5d", interval=interval, progress=False, auto_adjust=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        d = d.dropna(subset=["Close"])
        idx = d.index.tz_localize("UTC") if d.index.tz is None else d.index
        d.index = idx.tz_convert(IST)
        return d

    if CANDLE_MIN != 5:
        try:
            m = get("1m")
            if len(m) > 60:
                r = m.resample(f"{CANDLE_MIN}min", origin="start_day").agg(
                    {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
                r = r.dropna(subset=["Close"])
                if len(r) > 30:
                    return r
        except Exception as e:
            print(f"NOTE: 1-minute candles not available ({str(e)[:80]}); using 5-minute candles")
    CANDLE_MIN = 5
    return get("5m")


# ---------------------------------------------------------------- signal
def decide(spot, prev, orh, orl, vwap, e9, e20, rsi, now):
    bull = bear = 0
    why = []

    def add(cond_up, cond_dn, up_txt, dn_txt):
        nonlocal bull, bear
        if cond_up:
            bull += 1
            why.append(("+", up_txt))
        elif cond_dn:
            bear += 1
            why.append(("-", dn_txt))
        else:
            why.append(("0", "neutral: " + up_txt.split(" (")[0].lower() + " not decisive"))

    add(orh is not None and spot > orh, orl is not None and spot < orl,
        f"Above the opening-range high ({orh})", f"Below the opening-range low ({orl})")
    add(vwap is not None and spot > vwap, vwap is not None and spot < vwap,
        f"Above VWAP ({vwap})", f"Below VWAP ({vwap})")
    flat = e9 is not None and e20 and abs(e9 - e20) / e20 < 0.0003      # lines under 0.03% apart = flat market, not a trend (15 Dec 2026)
    add(e9 is not None and e9 > e20 and not flat, e9 is not None and e9 < e20 and not flat,
        f"{CANDLE_MIN}-minute trend up (EMA9 above EMA20)", f"{CANDLE_MIN}-minute trend down (EMA9 below EMA20)")
    add(rsi is not None and rsi >= 55, rsi is not None and rsi <= 45,
        f"RSI strong ({rsi})", f"RSI weak ({rsi})")
    add(prev is not None and spot > prev, prev is not None and spot < prev,
        "Above previous close", "Below previous close")
    hm = (now.hour, now.minute)
    if hm < (9, 15):      # signals from the open (9:15) since 18 Dec 2026 (was 9:30); the first 15 minutes are the noisiest
        return "WAIT", "Market not open yet", bull, bear, why
    if hm >= (14, 45):
        return "WAIT", "Too late for new buys (option premiums decay fast near the close)", bull, bear, why
    if bull >= MIN_CHECKS and bear <= 1:
        return "CE", ("Call (CE) bias: buyers in control" if bull >= 4 else
                      f"Call (CE) bias, WEAK ({bull} of 5 checks): smaller size, expect more false signals"), bull, bear, why
    if bear >= MIN_CHECKS and bull <= 1:
        return "PE", ("Put (PE) bias: sellers in control" if bear >= 4 else
                      f"Put (PE) bias, WEAK ({bear} of 5 checks): smaller size, expect more false signals"), bull, bear, why
    return "WAIT", "Mixed signals - no clear direction", bull, bear, why


def side_strikes(spot, side):
    """Calls: spot rounded DOWN to 100, then 4 lower (25650 -> 25600, 25500 ... 25200).
    Puts: spot rounded UP to 100, then 4 higher (25650 -> 25700, 25800 ... 26100)."""
    import math
    if side == "CE":
        base = math.floor(spot / GRID) * GRID
        return [base - n * GRID for _, n in LEVELS]
    base = math.ceil(spot / GRID) * GRID
    return [base + n * GRID for _, n in LEVELS]


def cheaper(rows, side, row, entry, pct=DIP_PCT):
    """The further-out strike whose ask is closest to (entry - pct%): a cheaper alternative to buy."""
    if not entry:
        return None
    goal, best = entry * (1 - pct / 100), None
    for x in rows:
        if x["type"] != side or not x.get("strike"):
            continue
        if (side == "CE" and x["strike"] <= row["strike"]) or (side == "PE" and x["strike"] >= row["strike"]):
            continue
        a = x.get("ask") or x.get("ltp")
        if not a:
            continue
        d = abs(a - goal)
        if best is None or d < best[0]:
            best = (d, x, a)
    if not best or best[0] > goal * 0.06:
        return None
    return dict(strike=best[1]["strike"], ask=round(best[2], 2))


def pick_rows(rows, spot, side):
    out = []
    for (label, n), strike in zip(LEVELS, side_strikes(spot, side)):
        m = [r for r in rows if r["type"] == side and abs(r["strike"] - strike) < 1e-6]
        row = dict(m[0]) if m else {"symbol": None}
        row.update(level=label, strike=strike)
        out.append(row)
    return out




def plan(r, side, spot, orh, orl, vwap):
    ask = r.get("ask") or 0
    ltp = r.get("ltp") or 0
    entry = ask if ask else ltp
    if not entry:
        return {}
    if side == "CE":
        below = [x for x in (orl, vwap) if x is not None and x < spot]
        inval = max(below) if below else orl
    else:
        above = [x for x in (orh, vwap) if x is not None and x > spot]
        inval = min(above) if above else orh
    bid = r.get("bid") or 0
    return dict(entry=round(entry, 2), stop=round(max(entry - SL_PTS, 0.05), 2), t1=round(entry + T1_PTS, 2), t2=round(entry + T2_PTS, 2), t3=round(entry + T3_PTS, 2), t4=round(entry + T4_PTS, 2), t5=round(entry + T5_PTS, 2),
                dip=round(entry * (1 - DIP_PCT / 100), 2),
                spot_exit=inval, spread_pct=round((ask - bid) / ask * 100, 1) if ask and bid else None)


# ---------------------------------------------------------------- Renko (experimental)
def renko(closes, brick):
    """Renko bricks from a list of closes. Returns (direction of last brick 'up'/'down'/None, last brick close, number of bricks).
    A new brick needs a move of one brick in the same direction, or two bricks to reverse."""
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


# ---------------------------------------------------------------- signal tracker
CANDLE_MIN = 3     # candle size in minutes for the index signal (3 or 5)
ALL_ROWS = {}   # key -> full option-chain rows of this cycle (not written to the json)


def mk_short(e):
    """Paper option-writing plan: sell at e; stop e+36; targets e-36 / e-54 / e-72 (premium falling)."""
    e = round(float(e), 2)
    return dict(entry=e, stop=round(e + SL_PTS, 2), t1=round(max(e - T1_PTS, 0.05), 2), t2=round(max(e - T2_PTS, 0.05), 2),
                t3=round(max(e - T3_PTS, 0.05), 2), t4=round(max(e - T4_PTS, 0.05), 2), t5=round(max(e - T5_PTS, 0.05), 2), status="Active", now=e, low=e)


RENKO_TRAIL_BACK = 15    # plain Renko tracker and Renko exit 3 bricks back: after target Tk is hit the stop sits 15 premium points under Tk (stop loss before T1 stays 36)
RENKO_BRICK = {"NIFTY": 25, "SENSEX": 80}      # fixed Renko brick in index points

BE_FRAC = 0.5     # once a trade gains half the stop distance (18 of 36 points) the stop moves up to the entry price

TIME_EXIT = "14:45"      # every open options trade is closed at the premium of the first scan at or after this time
LADDER = ("Active", "T1 hit", "T2 hit", "T3 hit", "T4 hit", "T5 hit", "T6 hit")
T6_PTS, RUNNER_TRAIL = 198, 54      # Fibonacci tracker only: T6 is T5 + 54 points; after T5 the trade runs on with a stop 54 points under the highest premium


def is_open(g):
    """A leg is still running while it is Active/T1/T2, or (new 5-target legs) T3/T4. Old legs without T5 end at T3."""
    st = g.get("status")
    return st in ("Active", "T1 hit", "T2 hit") or (st in ("T3 hit", "T4 hit") and g.get("t5") is not None) or (st in ("T5 hit", "T6 hit") and bool(g.get("rn")))


def step_ladder(g, p, hm, sell):
    """Trailing stop. Buy: premium rising is profit. Sell: premium falling is profit.
    T1 -> stop to entry, T2 -> stop to T1, T3 -> stop to T2, T4 -> stop to T3, T5 closes. Old legs (no T5) close at T3.
    Legs with "tb" (Renko tracker) instead trail Tk - tb: after T1 the stop is T1-15, after T2 T2-15 and so on."""
    sg = -1 if sell else 1
    g["now"] = p
    if sell:
        g["low"] = min(g.get("low") or p, p)
    else:
        g["high"] = max(g.get("high") or p, p)
    if not is_open(g):
        return
    if hm >= TIME_EXIT:
        g["status"], g["exit_at"], g["exit_price"] = "Exit at 2:45 pm", hm, p
        return
    if g["status"] == "Active" and not g.get("be_hit"):
        risk = abs(g["entry"] - g["stop"])
        if risk and (p - g["entry"]) * sg >= risk * BE_FRAC:
            g["be_hit"] = True
    last = 6 if g.get("rn") and g.get("t6") is not None else 5 if g.get("t5") is not None else 3
    ts = [g.get("t%d" % k) for k in range(1, last + 1)]
    rank = LADDER.index(g["status"])
    lv = 0
    for k, t in enumerate(ts, 1):
        if p * sg >= t * sg:
            lv = k
    if g.get("rn"):      # runner (Fibonacci tracker): T5 and T6 do not close the trade, the trailing stop or the time exit does
        if lv > rank:
            g["status"], g["t%d_at" % lv] = "T%d hit" % lv, hm
            rank = lv
        if rank >= 5:
            tr = max(ts[4] - (g.get("tb") or 0), g["high"] - g["rn"])
            if p <= tr:
                g["status"], g["exit_at"], g["exit_price"] = "Closed at T5-%d" % g["tb"] if tr == ts[4] - (g.get("tb") or 0) else "Closed (%d-pt trail)" % g["rn"], hm, round(tr, 2)
            return
    if lv >= last:
        g["status"], g["t%d_at" % last], g["exit_price"] = "T%d hit" % last, hm, ts[-1]
    elif lv > rank:
        g["status"], g["t%d_at" % lv] = "T%d hit" % lv, hm
    elif rank == 0 and g.get("be_hit") and p * sg <= g["entry"] * sg:
        g["status"], g["exit_at"], g["exit_price"] = "Closed at entry", hm, g["entry"]
    elif rank == 0 and p * sg <= g["stop"] * sg:
        g["status"], g["stop_at"], g["exit_price"] = "Stop hit", hm, g["stop"]
    elif rank >= 1:
        tb = g.get("tb")
        if tb:          # Renko tracker: after Tk the stop sits tb premium points under Tk (T1 136 -> 121, T2 154 -> 139 ...)
            tr = ts[rank - 1] - tb * sg
            nm = "Closed at T%d-%d" % (rank, tb)
        else:
            tr = g["entry"] if rank == 1 else ts[rank - 2]
            nm = "Closed at entry" if rank == 1 else "Closed at T%d" % (rank - 1)
        if p * sg <= tr * sg:
            g["status"], g["exit_at"], g["exit_price"] = nm, hm, round(tr, 2)


def step_short(sh, p, hm):
    step_ladder(sh, p, hm, True)


def side_open(sigs, side, today):
    """True while an earlier trade of this side today is still running (a leg not yet at stop/T3/closed; crossing the exit level does not end it)."""
    for s in sigs or []:
        if s.get("date") == today and s.get("side") == side and \
           any(is_open(g) for g in s.get("legs", [])):
            return True
    return False


def update_track(prev, res, now, tb=False, ev=None, exit_lvl=None, close_exit=False, exit_label="Exit (bricks back)", trail_back=None, label=None, checks=None, extra=None, runner=False):
    """Freeze entry/stop/T1/T2 when a Call/Put signal appears, then follow the premium every cycle."""
    key, today = res["key"], now.strftime("%Y-%m-%d")
    sigs = [s for s in (prev or []) if s.get("date") == today]
    rows = ALL_ROWS.get(key) or []
    hm = now.strftime("%H:%M")

    def quote(side, strike):
        for x in rows:
            if x["type"] == side and abs(x["strike"] - strike) < 1e-6 and x.get("ltp"):
                return x
        return None

    d = ev if tb else res.get("direction")
    if d in ("CE", "PE") and not res.get("stale") and hm <= "14:45" and (tb or not sigs or sigs[-1]["side"] != d) and not side_open(sigs, d, today):
        legs = []
        for row in res["rows"][d]:
            pl = row.get("plan") or {}
            if pl.get("entry"):
                legs.append(dict(strike=row["strike"], entry=pl["entry"], stop=pl["stop"], t1=pl["t1"], t2=pl["t2"], t3=pl.get("t3"), t4=pl.get("t4"), t5=pl.get("t5"), tb=trail_back or None, **(dict(t6=round(pl["entry"] + T6_PTS, 2), rn=RUNNER_TRAIL) if runner and pl.get("t5") else {}),
                                 now=row.get("ltp"), high=row.get("ltp"), status="Active", sh=mk_short(pl["entry"])))
        opp = []
        for row in res["rows"]["PE" if d == "CE" else "CE"]:      # option writing on the other side, same strike numbers
            if row.get("ltp") and row.get("strike") is not None:
                opp.append(dict(strike=row["strike"], sh=mk_short(row["ltp"])))
        if legs:
            sigs.append(dict(date=today, time=hm, side=d, strength=label or ("trend" if tb else res.get("strength")), chk=checks, spot=res["spot"],
                             exit=exit_lvl if tb else (res["rows"][d][0].get("plan") or {}).get("spot_exit"),
                             legs=legs, opp=opp, exit_hit=False, sw=bool(res.get("sideways")), **(extra or {})))
    for s in sigs:
        if s["side"] == d and res.get("strength") == "strong" and s.get("strength") == "weak":
            s["strength"], s["strong_at"] = "strong", hm            # weak signal later confirmed by a 4th check
        if (s["side"] == "CE" and res.get("spot") is not None and s.get("exit") and res["spot"] < s["exit"]) or \
           (s["side"] == "PE" and res.get("spot") is not None and s.get("exit") and res["spot"] > s["exit"]):
            if not s.get("exit_hit"):
                s["exit_hit"], s["exit_time"] = True, hm
                if close_exit:
                    s["exit_close"] = True
        for g in s.get("opp") or []:      # sold option on the opposite side (paper only)
            qo = quote("PE" if s["side"] == "CE" else "CE", g["strike"])
            if qo:
                step_short(g["sh"], float(qo["ltp"]), hm)
        for g in s["legs"]:
            q = quote(s["side"], g["strike"])
            if not q:
                continue
            p = float(q["ltp"])
            if g.get("sh"):
                step_short(g["sh"], p, hm)
            g["now"] = p
            g["high"] = max(g.get("high") or p, p)
            step_ladder(g, p, hm, False)
        if s.get("tgt") is not None and not s.get("exit_close") and res.get("spot") is not None and \
           ((s["side"] == "CE" and res["spot"] >= s["tgt"]) or (s["side"] == "PE" and res["spot"] <= s["tgt"])):
            s["exit_close"], s["tgt_hit"] = True, hm      # market-profile tracker: the index reached the profile target, close the trade
        if s.get("exit_close"):      # 3-bricks-back tracker: the index fell back through the exit line, so close everything still open at the latest premium
            for g in s["legs"]:
                q = quote(s["side"], g["strike"])
                for h in (g, g.get("sh")):
                    if h and q and is_open(h) and not h.get("exit_price"):
                        h["status"], h["exit_at"], h["exit_price"] = ("Target (profile)" if s.get("tgt_hit") else exit_label), hm, float(q["ltp"])
            for g in s.get("opp") or []:
                q = quote("PE" if s["side"] == "CE" else "CE", g["strike"])
                h = g["sh"]
                if q and is_open(h) and not h.get("exit_price"):
                    h["status"], h["exit_at"], h["exit_price"] = ("Target (profile)" if s.get("tgt_hit") else exit_label), hm, float(q["ltp"])
    return sigs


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


# ---------------------------------------------------------------- one index
def run_index(key, cfg, app_id, token, now):
    res = dict(key=key, name=cfg["name"], step=cfg["step"])
    d = index_candles(cfg["yf"])
    day = d[d.index.date == d.index[-1].date()]
    if not len(day):
        raise RuntimeError("no candles")
    res["session"] = day.index[-1].date().isoformat()
    res["lastbar"] = day.index[-1].strftime("%H:%M")
    res["stale"] = res["session"] != now.date().isoformat()
    first = day[(day.index.hour * 60 + day.index.minute) < 570]
    orh = round(float(first["High"].max()), 2) if len(first) else None
    orl = round(float(first["Low"].min()), 2) if len(first) else None
    closes = d["Close"].astype(float).tolist()
    e9, e20, rsi = ema(closes, 9), ema(closes, 20), rsi14(closes)
    prev_days = d[d.index.date < day.index[-1].date()]
    prev = round(float(prev_days["Close"].iloc[-1]), 2) if len(prev_days) else None

    qs = {}
    fut = front_future(cfg, now)
    try:
        qs = fy_quotes([cfg["fy_index"], fut], app_id, token)
    except Exception as e:
        res["warning"] = f"Fyers index quote failed ({str(e)[:90]}); using Yahoo prices"
    iq, fq = qs.get(cfg["fy_index"], {}), qs.get(fut, {})
    spot = float(iq.get("lp") or day["Close"].iloc[-1])
    if iq.get("prev_close_price"):
        prev = round(float(iq["prev_close_price"]), 2)
    vwap, vsrc = None, ""
    if fq.get("atp"):
        # the futures trade above the index (the premium); compare like with like: futures VWAP minus that premium (fixed 15 Dec 2026)
        fp = float(fq["lp"]) - spot if fq.get("lp") else None
        if fp is not None and abs(fp) < spot * 0.03:
            vwap, vsrc = round(float(fq["atp"]) - fp, 2), f"futures average price at index level (premium {fp:+.0f})"
        else:
            vwap, vsrc = round(float(fq["atp"]), 2), "futures average price"
    else:
        tp = (day["High"] + day["Low"] + day["Close"]) / 3
        vwap, vsrc = round(float(tp.mean()), 2), "average of candle prices (no volume for indices)"
    res.update(spot=round(spot, 2), prev=prev, orh=orh, orl=orl, vwap=vwap, vwap_src=vsrc,
               ema9=round(e9, 2), ema20=round(e20, 2), rsi=rsi,
               change_pct=round((spot / prev - 1) * 100, 2) if prev else None)
    # trend-break state: index above/below its short-candle EMA20 (0.05% buffer) AND on the same side of VWAP
    res["tb_state"] = ("bull" if spot > e20 * 1.0005 and spot > vwap else "bear" if spot < e20 * 0.9995 and spot < vwap else "flat")
    direction, headline, bull, bear, why = decide(spot, prev, orh, orl, vwap, e9, e20, rsi, now)
    strg = ("strong" if max(bull, bear) >= 4 else "weak") if direction in ("CE", "PE") else None
    try:      # Initial Balance check (first hour high/low): see ibcheck.py
        import ibcheck
        tms = [(x.hour, x.minute) for x in day.index]
        ibh, ibl = ibcheck.levels(tms, [float(x) for x in day["High"]], [float(x) for x in day["Low"]], "NSE")
        d2, s2, note = ibcheck.apply(direction, strg, spot, ibh, ibl, now, "NSE")
        if note:
            why.append(("+" if (d2 == "CE" and spot > (ibh or 0)) or (d2 == "PE" and spot < (ibl or 0)) else "0", note))
        if d2 != direction:
            headline = "No trade: " + note
        elif s2 == "weak" and strg == "strong":
            headline = headline.split(":")[0] + ", WEAK: price still inside the first-hour range (IB)"
        direction, strg = d2, (s2 if d2 in ("CE", "PE") else None)
        res.update(ibh=ibh, ibl=ibl)
    except Exception as e:
        print(f"NOTE: IB check {key}: {e}")
    res.update(direction=direction, headline=headline, bull=bull, bear=bear, why=why, strength=strg)
    try:      # Renko: brick = 0.10% of the index (rounded to 5 points), built from today's closes
        brick = RENKO_BRICK.get(key) or max(5, round(spot * 0.001 / 5) * 5)
        cl_done = day["Close"].iloc[:-1] if len(day) > 10 else day["Close"]      # the last candle is still forming: leave it out, or the bricks repaint at every scan
        rd, rl, rn = renko([float(x) for x in cl_done], brick)
        res["rk"] = dict(dir=rd, brick=brick, n=rn, last=rl, exit=(rl - 2 * brick if rd == "up" else rl + 2 * brick) if rd else None,
                         exit3=(rl - 3 * brick if rd == "up" else rl + 3 * brick) if rd else None)
    except Exception:
        res["rk"] = None
    try:      # low-risk option buying strategy signal (lrstrat.py): last completed candle, several days of candles for the indicators
        import lrstrat
        dc = d.iloc[:-1]
        res["lrsig"] = lrstrat.signal([float(x) for x in dc["Open"]], [float(x) for x in dc["High"]], [float(x) for x in dc["Low"]],
                                      [float(x) for x in dc["Close"]], vwap) if len(dc) and dc.index[-1].date() == day.index[-1].date() else None
        res["lrbar"] = dc.index[-1].strftime("%H:%M") if len(dc) else None
    except Exception as e:
        res["lrsig"] = None
        print(f"NOTE: low-risk strategy signal for {key}: {e}")
    try:      # price action: yesterday's high / low, swing levels, sideways flag and the entry candidates of the last completed candle
        dd = day.iloc[:-1] if len(day) > 4 else day
        py = prev_days[prev_days.index.date == prev_days.index[-1].date()] if len(prev_days) else None
        pdh = round(float(py["High"].max()), 2) if py is not None and len(py) else None
        pdl = round(float(py["Low"].min()), 2) if py is not None and len(py) else None
        mp = mp_info([float(x) for x in dd["High"]], [float(x) for x in dd["Low"]], max(1, 60 // CANDLE_MIN))
        ymp = mp_info([float(x) for x in py["High"]], [float(x) for x in py["Low"]], max(1, 60 // CANDLE_MIN)) if py is not None and len(py) else None
        pa = pa_info([float(x) for x in dd["Open"]], [float(x) for x in dd["High"]], [float(x) for x in dd["Low"]], [float(x) for x in dd["Close"]],
                     spot, orh, orl, pdh, pdl, vwap, e9, e20, mp=mp)
        if pa.get("mp") and ymp:
            pa["mp"]["y_poc"], pa["mp"]["y_vah"], pa["mp"]["y_val"] = ymp["poc"], ymp["vah"], ymp["val"]
        try:      # market-profile strategy setups (yesterday's value area, completed candles): see mpstrat.py
            import mpstrat
            res["mpc"] = mpstrat.candidates([float(x) for x in dd["Open"]], [float(x) for x in dd["High"]], [float(x) for x in dd["Low"]],
                                            [float(x) for x in dd["Close"]], (ymp or {}).get("vah"), (ymp or {}).get("val"), (ymp or {}).get("poc"),
                                            max(1, 30 // CANDLE_MIN))
        except Exception as e:
            res["mpc"] = []
            print(f"NOTE: market-profile setups for {key}: {e}")
        res["pa"], res["sideways"], res["sw_why"] = pa, pa["sideways"], pa["sw_why"]
    except Exception as e:
        res["pa"], res["sideways"], res["sw_why"] = None, False, ""
        print(f"WARNING: price action for {key}: {e}")
    exp_day = next_expiry(cfg["expiry_weekday"], now)
    res["expiry_today"] = exp_day == now.date()

    atm = round(spot / cfg["step"]) * cfg["step"]
    res["atm"] = atm
    rows, exps = [], []
    try:
        rows, exps = fy_chain(cfg["fy_index"], app_id, token)
        res["source"] = "Fyers option chain"
    except Exception as e:
        res["warning"] = (res.get("warning", "") + f" Option chain failed ({str(e)[:90]}); built the symbols myself.").strip()
    if not rows:     # fallback: build the nearest-expiry symbols and ask for quotes
        want = [(s, side) for side in ("CE", "PE") for s in
                side_strikes(spot, side)]
        syms = {opt_symbol(cfg, exp_day, s, side): (s, side) for s, side in want}
        try:
            q2 = fy_quotes(list(syms), app_id, token)
            for sym, (s, side) in syms.items():
                v = q2.get(sym)
                if v and v.get("lp") is not None:
                    rows.append(dict(type=side, strike=float(s), symbol=sym, ltp=v.get("lp"), bid=v.get("bid"),
                                     ask=v.get("ask"), oi=None, oich=None, vol=v.get("volume")))
            res["source"] = "Fyers quotes (symbols built by the scan)"
        except Exception as e:
            res["warning"] = (res.get("warning", "") + f" Option quotes failed ({str(e)[:90]}).").strip()
    res["expiry"] = exps[0] if exps else exp_day.strftime("%d-%m-%Y") + " (estimated)"
    side_rows = {}
    for side in ("CE", "PE"):
        pr = pick_rows(rows, spot, side)
        for r in pr:
            r["plan"] = plan(r, side, spot, orh, orl, vwap) if r.get("ltp") else {}
            r["alt"] = cheaper(rows, side, r, r["plan"].get("entry"))
        side_rows[side] = pr
    res["rows"] = side_rows
    ALL_ROWS[key] = rows
    res["chain"] = [[x["type"], x["strike"], x.get("ltp"), x.get("bid"), x.get("ask"), x.get("oi"), x.get("vol")]
                    for x in rows if x.get("ltp")]      # whole chain, for the "My trade" box on the page
    t = day.tail(130)          # the whole session (9:15 to 3:30 = 125 three-minute candles) for the day chart
    res["candles"] = dict(t=[x.strftime("%H:%M") for x in t.index], o=[round(float(x), 2) for x in t["Open"]],
                          h=[round(float(x), 2) for x in t["High"]], l=[round(float(x), 2) for x in t["Low"]],
                          c=[round(float(x), 2) for x in t["Close"]])
    return res


def _chain_px(r):
    """{strike: {"CE": ltp, "PE": ltp}} from the scan's option chain rows ([type, strike, ltp, ...])."""
    d = {}
    for x in r.get("chain") or []:
        try:
            d.setdefault(int(float(x[1])), {})[str(x[0])] = x[2]
        except Exception:
            pass
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="options.json")
    a = ap.parse_args()
    app_id, token = __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_APP_ID", "")), __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_TOKEN", ""))
    if not (app_id and token):
        sys.exit("FYERS_APP_ID / FYERS_TOKEN not set - the options page needs the Fyers token.")
    now = datetime.now(IST)
    out = dict(ts=now.isoformat(), indices=[], track={}, history={})
    today0 = now.strftime("%Y-%m-%d")
    try:
        with open(a.json) as f:
            oj = json.load(f)
        old, out["history"] = oj.get("track") or {}, oj.get("history") or {}
        dopen = oj.get("dayopen") or {}
        old2, out["history2"], tbs = oj.get("track2") or {}, oj.get("history2") or {}, oj.get("tbstate") or {}
        old3 = oj.get("track3") or {}
        old4 = oj.get("track4") or {}
        old5 = oj.get("track5") or {}
        old6 = oj.get("track6") or {}
        old7 = oj.get("track7") or {}
        old8 = oj.get("track8") or {}
        old9 = oj.get("track9") or {}
        oldlr = oj.get("lrtrade") or {}
        oldat = oj.get("autotrade") or {}
        oldal = oj.get("alertstate") or {}
        oldsp = oj.get("spikestate") or {}
        oldan = oj.get("anstate") or {}
        prem = oj.get("prem") or {}
        sth_old = oj.get("buyers_hist") or {}
        sgh_old = oj.get("sig_hist") or {}
    except Exception:
        sth_old, sgh_old = {}, {}
        old, dopen, old2, old3, old4, old5, old6, old7, old8, old9, tbs, prem = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
        oldlr = {}
        oldat, oldal = {}, {}
        oldsp, oldan = {}, {}
        out["history2"] = {}
    if tbs.get("date") != today0:
        tbs = {"date": today0}
    out["tbstate"], out["track2"], out["track3"], out["track4"], out["track5"], out["track6"], out["track7"], out["track8"], out["track9"] = tbs, {}, {}, {}, {}, {}, {}, {}, {}
    if dopen.get("date") != today0:
        dopen = {"date": today0}          # premiums seen first today, per strike (reset every day)
    out["dayopen"] = dopen
    if prem.get("date") != today0:
        prem = {"date": today0, "s": {}}          # premium history of today, per contract (for the trade charts)
    prem.setdefault("s", {})
    out["prem"] = prem
    out["buyers_hist"] = {}
    try:      # buyers vs sellers: Nifty 50 breadth and heavyweights, read once for both indices
        import strength
        brd = strength.nse_breadth({"Authorization": f"{app_id}:{token}"} if app_id and token else None)
    except Exception as e:
        print(f"NOTE: buyers vs sellers skipped ({e})")
        strength, brd = None, None
    out["sig_hist"] = dict(sgh_old)
    for key, cfg in INDICES.items():
        try:
            out["indices"].append(run_index(key, cfg, app_id, token, now))
            try:      # signal history for the day (top box state), market hours only
                import sighist
                r0 = out["indices"][-1]
                if sighist.market_open(now, "NSE"):
                    bad = r0.get("error") or r0.get("stale")
                    out["sig_hist"][key] = sighist.update(sgh_old.get(key), sighist.cat("WAIT" if bad else r0.get("direction"), "" if bad else r0.get("strength")), now, r0.get("spot"),
                        {"atm": r0.get("atm"), "px": {k: (v.get("CE"), v.get("PE")) for k, v in _chain_px(r0).items()}}, r0.get("vwap"))
            except Exception as e:
                print(f"NOTE: signal history for {key}: {e}")
            r = out["indices"][-1]
            if strength:
                try:      # buyers vs sellers for this index (each measure is optional)
                    hdr, fut = {"Authorization": f"{app_id}:{token}"}, front_future(cfg, now)
                    parts = dict(vol=strength.vol_futures(fut, hdr, now), oi=strength.oi_read(ALL_ROWS.get(key) or [], r.get("spot")),
                                 book=strength.book(fut, hdr), breadth=brd and brd.get("pct") is not None and {k: brd[k] for k in ("up", "down", "pct")} or None,
                                 heavy=brd and brd.get("heavy"))
                    r["buyers"], out["buyers_hist"][key] = strength.build(parts, sth_old.get(key), now)
                    print(f"{key}: buyer strength {r['buyers'].get('score')} ({r['buyers'].get('label')})")
                except Exception as e:
                    print(f"NOTE: buyers vs sellers for {key}: {e}")
                try:      # 6th factor (show only): ATM Call vs Put order-book demand + the signalled side's own book
                    if r.get("atm") and not r.get("stale"):
                        hdr2, atm0 = {"Authorization": f"{app_id}:{token}"}, r["atm"]
                        allr = ALL_ROWS.get(key) or []

                        def _atm_sym(tp):
                            m = [x for x in allr if x.get("type") == tp and x.get("strike") and abs(x["strike"] - atm0) < 1e-6 and x.get("symbol")]
                            return m[0]["symbol"] if m else None
                        cb = strength.book(_atm_sym("CE"), hdr2) if _atm_sym("CE") else None
                        pb = strength.book(_atm_sym("PE"), hdr2) if _atm_sym("PE") else None
                        cp = cb.get("pct") if cb else None
                        pp = pb.get("pct") if pb else None
                        if cp is not None or pp is not None:
                            bias = None
                            if cp is not None and pp is not None:
                                bias = "bullish" if cp - pp >= 10 else "bearish" if pp - cp >= 10 else "balanced"
                            if cp is not None and pp is not None:
                                body = "Call book %.0f%% buy vs Put %.0f%% buy" % (cp, pp)
                            else:
                                body = "Call book %.0f%% buy" % cp if cp is not None else "Put book %.0f%% buy" % pp
                            tail = (" \u2192 %s lean" % bias) if bias in ("bullish", "bearish") else (" \u2192 balanced" if bias else "")
                            line = "Option depth (ATM %s): %s%s" % (int(atm0), body, tail)
                            r["depth6"] = {"call": cp, "put": pp, "atm": atm0, "bias": bias, "line": line}
                            sign = "+" if bias == "bullish" else "-" if bias == "bearish" else "0"
                            r.setdefault("why", []).insert(0, (sign, line))      # shown at the top of the checks; does not change the vote
                except Exception as e:
                    print(f"NOTE: option depth factor for {key}: {e}")
            do = dopen.setdefault(key, {})
            for x in ALL_ROWS.get(key) or []:      # remember the first premium seen today for every strike
                if x.get("ltp"):
                    do.setdefault(f"{x['type']}{int(x['strike'])}", [x["ltp"], now.strftime("%H:%M")])
            for side in ("CE", "PE"):
                for row in (r.get("rows") or {}).get(side, []):
                    v = do.get(f"{side}{int(row['strike'])}") if row.get("strike") else None
                    if v:
                        row["dopen"], row["dtime"] = v
            # no option premiums this round (e.g. the Fyers token was refused): the trackers can see a setup but cannot open a
            # trade, so their 'already used' memory is put back afterwards and the setup still counts once premiums return
            nopx = not any((row.get("plan") or {}).get("entry") for sd in ("CE", "PE") for row in (r.get("rows") or {}).get(sd, []))
            snap = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in tbs.items() if k == key or k.startswith(key + "_")} if nopx else None
            try:
                out["track"][key] = update_track(old.get(key), r, now)
            except Exception as e:
                print(f"WARNING: tracker for {key}: {e}")
                out["track"][key] = old.get(key) or []
            try:      # trend-break tracker: a new entry each time the index turns through EMA20 + VWAP
                st, hm, ev = r.get("tb_state"), now.strftime("%H:%M"), None
                if not r.get("stale") and "09:15" <= hm:
                    last = tbs.get(key)
                    prev_t = ((old2.get(key) or [{}])[-1] or {}).get("time") if old2.get(key) and old2[key][-1].get("date") == today0 else None
                    cool = prev_t is not None and (int(hm[:2]) * 60 + int(hm[3:])) - (int(prev_t[:2]) * 60 + int(prev_t[3:])) < 15   # no new entry within 15 minutes of the last one
                    if "09:15" <= hm <= "14:45" and st in ("bull", "bear"):
                        if last is None:
                            ev = ("CE" if st == "bull" else "PE") if hm <= "10:00" else None
                        elif last != st and not cool:
                            ev = "CE" if st == "bull" else "PE"
                    if not (last is not None and last != st and cool):      # during the cooldown the old state is kept, so a real turn is still taken after it
                        tbs[key] = st
                if ev and side_open(old2.get(key), ev, today0):
                    ev = None          # an earlier trade on this side is still running: no second entry
                out["track2"][key] = update_track(old2.get(key), r, now, tb=True, ev=ev, exit_lvl=r.get("ema20"))
            except Exception as e:
                print(f"WARNING: trend-break tracker for {key}: {e}")
                out["track2"][key] = old2.get(key) or []
            try:      # Renko tracker (experimental): a new entry each time the last Renko brick changes colour
                rk, hm, ev = r.get("rk"), now.strftime("%H:%M"), None
                if rk and rk.get("dir") and not r.get("stale") and "09:15" <= hm:
                    last = tbs.get(key + "_rk")
                    prev_t = ((old3.get(key) or [{}])[-1] or {}).get("time") if old3.get(key) and old3[key][-1].get("date") == today0 else None
                    cool = prev_t is not None and (int(hm[:2]) * 60 + int(hm[3:])) - (int(prev_t[:2]) * 60 + int(prev_t[3:])) < 15   # no new entry within 15 minutes of the last one
                    if "09:15" <= hm <= "14:45":
                        if last is None:
                            ev = ("CE" if rk["dir"] == "up" else "PE") if hm <= "10:00" else None
                        elif last != rk["dir"] and not cool:
                            ev = "CE" if rk["dir"] == "up" else "PE"
                    if not (last is not None and last != rk["dir"] and cool):      # during the cooldown the old direction is kept, so a real turn is still taken after it
                        tbs[key + "_rk"] = rk["dir"]
                if ev and side_open(old3.get(key), ev, today0):
                    ev = None
                out["track3"][key] = update_track(old3.get(key), r, now, tb=True, ev=ev, exit_lvl=(rk or {}).get("exit"), trail_back=RENKO_TRAIL_BACK)
            except Exception as e:
                print(f"WARNING: Renko tracker for {key}: {e}")
                out["track3"][key] = old3.get(key) or []
            try:      # Renko, exit 3 bricks back (experimental): enter on a colour change or a new same-direction brick; close when the index falls 3 bricks back; no cooldown
                rk, hm, ev = r.get("rk"), now.strftime("%H:%M"), None
                if rk and rk.get("dir") and rk.get("exit3") is not None and not r.get("stale") and "09:15" <= hm <= "14:45":
                    prev4 = tbs.get(key + "_rk4")
                    want = "CE" if rk["dir"] == "up" else "PE"
                    if prev4 is None:
                        ev = want if hm <= "10:00" else None
                    elif prev4["d"] != rk["dir"] or rk["n"] > prev4["n"]:
                        ev = want
                    tbs[key + "_rk4"] = {"d": rk["dir"], "n": rk["n"]}
                if ev and side_open(old4.get(key), ev, today0):
                    ev = None
                out["track4"][key] = update_track(old4.get(key), r, now, tb=True, ev=ev, exit_lvl=(rk or {}).get("exit3"), close_exit=True, trail_back=RENKO_TRAIL_BACK)
            except Exception as e:
                print(f"WARNING: Renko 3-bricks-back tracker for {key}: {e}")
                out["track4"][key] = old4.get(key) or []
            try:      # weak-signal tracker: also takes 2-of-5 check signals (the Signal tracker needs 3); one entry per change of side, 15-minute wait
                hm, ev = now.strftime("%H:%M"), None
                bu, be = r.get("bull") or 0, r.get("bear") or 0
                wd = "CE" if (bu >= 2 and be <= 1 and bu > be) else "PE" if (be >= 2 and bu <= 1 and be > bu) else None
                if wd and not r.get("stale") and "09:15" <= hm <= "14:45":
                    last = tbs.get(key + "_wk")
                    prev_t = ((old5.get(key) or [{}])[-1] or {}).get("time") if old5.get(key) and old5[key][-1].get("date") == today0 else None
                    cool = prev_t is not None and (int(hm[:2]) * 60 + int(hm[3:])) - (int(prev_t[:2]) * 60 + int(prev_t[3:])) < 15
                    if last != wd and not cool:
                        ev = wd
                    if not (last is not None and last != wd and cool):
                        tbs[key + "_wk"] = wd
                if ev and side_open(old5.get(key), ev, today0):
                    ev = None
                out["track5"][key] = update_track(old5.get(key), r, now, tb=True, ev=ev, exit_lvl=r.get("ema20"), label="weak2", checks=max(bu, be))
            except Exception as e:
                print(f"WARNING: weak-signal tracker for {key}: {e}")
                out["track5"][key] = old5.get(key) or []
            try:      # price-action tracker: opening range break, yesterday high / low break, VWAP pullback in a trend (last completed candle only, each event once a day, 15-minute wait)
                hm, ev, ex, nm = now.strftime("%H:%M"), None, None, None
                pa = r.get("pa") or {}
                fired = list(tbs.get(key + "_pa") or [])
                if pa.get("cands") and not r.get("stale") and "09:15" <= hm <= "14:45":
                    prev_t = ((old6.get(key) or [{}])[-1] or {}).get("time") if old6.get(key) and old6[key][-1].get("date") == today0 else None
                    cool = prev_t is not None and (int(hm[:2]) * 60 + int(hm[3:])) - (int(prev_t[:2]) * 60 + int(prev_t[3:])) < 15
                    for n_, d_, x_ in pa["cands"]:
                        if n_ in fired:
                            continue
                        if cool:
                            break
                        side_ = "CE" if d_ == "UP" else "PE"
                        fired.append(n_)
                        if side_open(old6.get(key), side_, today0):
                            continue
                        ev, ex, nm = side_, x_, n_
                        break
                tbs[key + "_pa"] = fired
                out["track6"][key] = update_track(old6.get(key), r, now, tb=True, ev=ev, exit_lvl=ex, close_exit=True, exit_label="Exit (level lost)",
                                                  label="price action", extra=dict(pa=nm) if nm else None)
            except Exception as e:
                print(f"WARNING: price-action tracker for {key}: {e}")
                out["track6"][key] = old6.get(key) or []
            try:      # Fibonacci tracker: pullback to the 38.2 / 50 / 61.8 level of the latest swing, last completed candle only, each level once per swing, 15-minute wait
                hm, ev, ex, nm = now.strftime("%H:%M"), None, None, None
                fb = (r.get("pa") or {}).get("fib") or {}
                fired = list(tbs.get(key + "_fib") or [])
                if fb.get("cands") and not r.get("stale") and "09:15" <= hm <= "14:45" and len([x for x in (old7.get(key) or []) if x.get("date") == today0]) < 2:      # at most 2 Fibonacci trades a day
                    prev_t = ((old7.get(key) or [{}])[-1] or {}).get("time") if old7.get(key) and old7[key][-1].get("date") == today0 else None
                    cool = prev_t is not None and (int(hm[:2]) * 60 + int(hm[3:])) - (int(prev_t[:2]) * 60 + int(prev_t[3:])) < 15
                    for n_, d_, x_, k_ in fb["cands"]:
                        if k_ in fired:
                            continue
                        if cool:
                            break
                        side_ = "CE" if d_ == "UP" else "PE"
                        fired.append(k_)
                        if side_open(old7.get(key), side_, today0):
                            continue
                        ev, ex, nm = side_, x_, n_
                        break
                tbs[key + "_fib"] = fired
                out["track7"][key] = update_track(old7.get(key), r, now, tb=True, ev=ev, exit_lvl=ex, close_exit=True, exit_label="Exit (level lost)",
                                                  label="fibonacci", extra=dict(pa=nm) if nm else None, trail_back=RENKO_TRAIL_BACK, runner=True)
            except Exception as e:
                print(f"WARNING: Fibonacci tracker for {key}: {e}")
                out["track7"][key] = old7.get(key) or []
            try:      # low-risk option buying strategy (lrstrat.py): Rs 1,500 risk a trade, Rs 3,000 a day, T1/T2/T3 with trailing stop
                import lrstrat
                rows_ = ALL_ROWS.get(key) or []

                def prem_of(side, k, rows_=rows_):
                    for x in rows_:
                        if x["type"] == side and abs(x["strike"] - k) < 1e-6 and x.get("ltp"):
                            return float(x["ltp"])
                    return None
                out.setdefault("lrtrade", {})[key] = lrstrat.update(oldlr.get(key), key, r.get("spot"), r.get("atm"), prem_of,
                                                                     {"NIFTY": 65, "SENSEX": 20}.get(key, 1), now, None if r.get("sideways") else r.get("lrsig"), r.get("lrbar"), bool(r.get("stale")))
            except Exception as e:
                print(f"WARNING: low-risk strategy for {key}: {e}")
                out.setdefault("lrtrade", {})[key] = oldlr.get(key) or []
            try:      # strong-only tracker: trades only a STRONG Call/Put signal that is not sideways (no weak, no sideways);
                      # exits at the signal's index exit level (same as the signal tracker) or the premium ladder
                ev9 = r.get("direction") if r.get("direction") in ("CE", "PE") and r.get("strength") == "strong" and not r.get("sideways") and not r.get("stale") else None
                ex9 = ((r.get("rows") or {}).get(ev9) or [{}])[0].get("plan", {}).get("spot_exit") if ev9 else None
                out["track9"][key] = update_track(old9.get(key), r, now, tb=True, ev=ev9, exit_lvl=ex9, close_exit=True, exit_label="Exit (level lost)",
                                                  label="strong only")
            except Exception as e:
                print(f"WARNING: strong-only tracker for {key}: {e}")
                out["track9"][key] = old9.get(key) or []
            try:      # market-profile tracker: 80% rule, value-area edge rejection, acceptance outside value (see mpstrat.py);
                      # one trade at a time, at most 3 a day, 15-minute wait, 9:15 to 2:45; closed at the profile target or when the stop level is lost
                hm, ev, ex, nm, tg = now.strftime("%H:%M"), None, None, None, None
                fired = list(tbs.get(key + "_mp") or [])
                todays = [x for x in (old8.get(key) or []) if x.get("date") == today0]
                if r.get("mpc") and not r.get("stale") and "09:15" <= hm <= "14:45" and len(todays) < 3 and \
                   not side_open(old8.get(key), "CE", today0) and not side_open(old8.get(key), "PE", today0):
                    prev_t = todays[-1].get("time") if todays else None
                    cool = prev_t is not None and (int(hm[:2]) * 60 + int(hm[3:])) - (int(prev_t[:2]) * 60 + int(prev_t[3:])) < 15
                    for n_, d_, x_, t_, k_ in r["mpc"]:
                        if k_ in fired or cool:
                            continue
                        fired.append(k_)
                        ev, ex, nm, tg = ("CE" if d_ == "UP" else "PE"), x_, n_, t_
                        break
                tbs[key + "_mp"] = fired
                out["track8"][key] = update_track(old8.get(key), r, now, tb=True, ev=ev, exit_lvl=ex, close_exit=True, exit_label="Exit (level lost)",
                                                  label="market profile", extra=dict(pa=nm, tgt=tg) if nm else None)
            except Exception as e:
                print(f"WARNING: market-profile tracker for {key}: {e}")
                out["track8"][key] = old8.get(key) or []
            if nopx:
                for k in [k for k in tbs if k == key or k.startswith(key + "_")]:
                    del tbs[k]
                tbs.update(snap)
                print(f"NOTE: {key}: no option premiums this round, tracker entries not used up")
            print(f"{key}: spot {r['spot']}  direction {r['direction']}  ({r['bull']} up / {r['bear']} down)  {r.get('warning', '')}")
        except Exception as e:
            print(f"WARNING: {key} failed: {e}")
            out["indices"].append(dict(key=key, name=cfg["name"], error=str(e)[:200]))
            # keep this index's trades from the last good scan, so one failed scan does not wipe them for the day
            for tk, ov in (("track", old), ("track2", old2), ("track3", old3), ("track4", old4), ("track5", old5), ("track6", old6), ("track7", old7), ("track8", old8), ("track9", old9)):
                if key not in out[tk] and ov.get(key):
                    out[tk][key] = ov[key]
    try:      # remember each shown contract's premium at every scan: the page draws it as the trade chart
        hm = now.strftime("%H:%M")
        for r in out["indices"]:
            if r.get("error") or r.get("stale") or not r.get("chain"):
                continue
            ltp = {(t, int(k)): v for t, k, v, *_ in r["chain"] if v}
            want = {(side, int(x["strike"])) for side in ("CE", "PE") for x in (r.get("rows") or {}).get(side, []) if x.get("strike") is not None}
            for tr in ("track", "track2", "track3", "track4", "track5", "track6", "track7", "track8", "track9"):
                for sg in out[tr].get(r["key"]) or []:
                    for g in sg.get("legs", []):
                        want.add((sg["side"], int(g["strike"])))
                    for g in sg.get("opp") or []:
                        want.add(("PE" if sg["side"] == "CE" else "CE", int(g["strike"])))
            for t, k in want:
                v = ltp.get((t, k))
                if v is None:
                    continue
                ser = prem["s"].setdefault(f'{r["key"]}|{t}|{k}', [])
                if not ser or ser[-1][0] != hm:
                    ser.append([hm, round(float(v), 2)])
                del ser[:-400]
    except Exception as e:
        print(f"WARNING: premium history not saved ({e})")
    try:      # 5-minute candles (several days, with OI) of today's traded strikes and the nearest strikes: Premium strength label
        import strength
        hdr5, oc5 = {"Authorization": f"{app_id}:{token}"}, {}
        for r in out["indices"]:
            if r.get("error") or not r.get("key"):
                continue
            sym = {(x.get("type"), int(x["strike"])): x.get("symbol") for x in (ALL_ROWS.get(r["key"]) or []) if x.get("symbol") and x.get("strike") is not None}
            want = []
            for tr in ("track", "track2", "track3", "track4", "track5", "track6", "track7", "track8", "track9"):
                for sg in out[tr].get(r["key"]) or []:
                    if sg.get("date") == now.strftime("%Y-%m-%d"):
                        want += [(sg["side"], int(g["strike"])) for g in sg.get("legs", [])[:1]]
            for side in ("CE", "PE"):
                want += [(side, int(x["strike"])) for x in ((r.get("rows") or {}).get(side) or [])[:2] if x.get("strike") is not None]
            for t, k in list(dict.fromkeys(want))[:10]:
                if (t, k) in sym:
                    b = strength.opt_bars(sym[(t, k)], hdr5, now)
                    if b:
                        oc5[f'{r["key"]}|{t}|{k}'] = b
        out["oc5"] = oc5
        print(f"Premium 5-minute candles saved for {len(oc5)} strikes")
    except Exception as e:
        print(f"NOTE: premium 5-minute candles skipped ({e})")
    today = now.strftime("%Y-%m-%d")
    if any(out["track"].values()):
        out["history"][today] = {k: v for k, v in out["track"].items() if v}     # kept, one entry per day
    if any(out["track2"].values()):
        out["history2"][today] = {k: v for k, v in out["track2"].items() if v}
    for h in ("history", "history2"):
        for d in sorted(out[h])[:-30]:                                            # keep the last 30 days
            del out[h][d]
    try:      # phone alert when the market state changes (needs the Telegram secrets; otherwise does nothing)
        import notify
        out["alertstate"] = notify.check(oldal, [(r["key"], r.get("name") or r["key"], not r.get("stale"), notify.state_of(r.get("strength"), r.get("direction"), r.get("sideways")), notify.buyers_line(r.get("buyers")), notify.log_line((out.get("sig_hist") or {}).get(r["key"])), notify.gap_line(r.get("spot"), r.get("vwap")), (r.get("depth6") or {}).get("line") or "") for r in out["indices"] if r["key"] not in notify.MUTED], "Options", now.strftime("%H:%M"), now, True)
        out["spikestate"] = notify.spike(oldsp, [(r["key"], r.get("name") or r["key"], not r.get("stale") and "09:15" <= now.strftime("%H:%M") <= "15:30", r.get("candles"), r.get("vwap"), r.get("spot")) for r in out["indices"] if r["key"] not in notify.MUTED], "Options", now.strftime("%H:%M"))
        out["anstate"] = notify.analysis(oldan, [dict(name=r.get("name") or r["key"], price=r.get("spot"), chg_pct=r.get("change_pct"), state=notify.state_of(r.get("strength"), r.get("direction"), r.get("sideways")), buyers=r.get("buyers"), candles=r.get("candles"), vwap=r.get("vwap"), log=(out.get("sig_hist") or {}).get(r["key"])) for r in out["indices"] if r["key"] not in notify.MUTED and not r.get("stale")], "Options", now)
    except Exception as e:
        print("WARNING: alert:", type(e).__name__)
        out["alertstate"] = {}
        out.setdefault("spikestate", oldsp)
        out.setdefault("anstate", oldan)
    try:      # auto-trade DRY RUN (sends no orders): what an automated account would have done with the Renko exit-3-bricks trades
        import autotrade_dry
        out["autotrade"] = autotrade_dry.update(out, oldat, now)
    except ImportError:
        out["autotrade"] = oldat
    except Exception as e:
        print(f"WARNING: auto-trade dry run: {e}")
        out["autotrade"] = oldat
    try:      # count every option exit 0.5% worse (realistic fills); see slippage.py
        import slippage
        slippage.apply(out, ("track", "history"))
    except Exception as e:
        print(f"WARNING: slippage not applied ({e})")
    with open(a.json, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote {a.json}")


if __name__ == "__main__":
    main()
