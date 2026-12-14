"""Swing paper trades: BUY only, held for at most 3 trading days. Paper trading only, stored in swing.json.

Picking   : at the first scan between 15:00 and 15:45 IST the best 5 stocks (daily breakout, strong close, volume) are picked.
Entry     : at the first scan between 09:30 and 11:00 on the NEXT trading day, at that price, if the gap from the pick-day
            close is within 2% (otherwise the pick is skipped and listed as skipped).
Stop      : 1.5 x ATR(14) below the entry (or just under the 5-day swing low when that is closer), never closer than 1%.
Targets   : T1 1.5R, T2 2.5R, T3 3.5R, with R = entry - stop. T1 -> stop to entry, T2 -> stop to T1, T3 closes the trade.
Time exit : the third trading day (entry day = day 1) at 15:15 IST, at the latest price.
Tracking  : today's 3-minute candles after the last scan (stop is checked first when a candle touches both), and the daily
            candle of any earlier day the scan did not see live.
"""
import pandas as pd
import json
import os
from datetime import datetime, timezone, timedelta, date

IST = timezone(timedelta(hours=5, minutes=30))
PICK_FROM, PICK_UNTIL = "15:00", "15:45"
ENTRY_FROM, ENTRY_UNTIL = "09:30", "11:00"
DAY_CLOSE = "15:15"
MIN_PRICE, MAX_PRICE, MIN_TURNOVER = 50, 1000, 1e7        # price in rupees; day turnover (volume x price) in rupees
MAX_DAYS, MAX_GAP, N_PICKS = 3, 2.0, 5
MAX_STOP_PCT = 6.0       # swing picks whose stop would be more than this % under the entry are skipped
TMULT = (1.5, 2.5, 3.5)
KEEP_DAYS = 90


def _ok(v):
    return v is not None and v == v


def open_symbols(path):
    """Symbols the scan must keep fetching candles for: pending picks and open swing trades."""
    try:
        j = json.load(open(path))
    except Exception:
        return []
    out = [p["symbol"] for p in (j.get("pending") or {}).get("picks", [])]
    out += [t["symbol"] for t in j.get("trades", []) if t.get("exit") is None]
    return list(dict.fromkeys(out))


def pick_swing(df):
    """Daily breakout with a strong close: above the 20-day average, at / through the 20-day high, strong volume."""
    out = []
    for r in df.to_dict("records"):
        p, atr, sm20, sh20 = r.get("close"), r.get("atr"), r.get("sma20"), r.get("sh20")
        hi, lo, rv = r.get("high"), r.get("low"), r.get("rvol")
        if not (_ok(p) and _ok(atr) and _ok(sm20) and _ok(sh20) and _ok(hi) and _ok(lo) and _ok(rv)):
            continue
        if p < MIN_PRICE or p > MAX_PRICE or atr <= 0 or hi <= lo:
            continue
        vol = r.get("volume")
        if _ok(vol) and vol * p < MIN_TURNOVER:
            continue
        if (p - calc_stop(p, atr, r.get("sl5") if _ok(r.get("sl5")) else None)) / p * 100 > MAX_STOP_PCT:
            continue
        pos = (p - lo) / (hi - lo)                       # where the stock closes inside today's range
        if not (p > sm20 and p >= 0.995 * sh20 and rv >= 1.5 and pos >= 0.7 and p <= sm20 * 1.10):
            continue
        if _ok(r.get("rsi")) and r["rsi"] > 80:
            continue
        if _ok(r.get("day_%")) and r["day_%"] <= 0:
            continue
        if r.get("flow") == "Selling":
            continue
        sm50 = r.get("sma50")
        score = (int(rv >= 2) + int(r.get("trend5") == "Up") + int(r.get("flow") == "Buying") + int(_ok(r.get("delta_%")) and r["delta_%"] > 0)
                 + int(_ok(r.get("vwap_%")) and r["vwap_%"] > 0) + int(_ok(sm50) and p > sm50) + int(pos >= 0.85) + int(p >= sh20))
        out.append(dict(symbol=r["symbol"], ref=round(float(p), 2), atr=round(float(atr), 2),
                        sl5=r.get("sl5") if _ok(r.get("sl5")) else None, rvol=round(float(rv), 2), score=score,
                        mtf=r.get("mtf") if _ok(r.get("mtf")) else None, day=r.get("day_%")))
    out.sort(key=lambda o: (-o["score"], -o["rvol"]))
    return out[:N_PICKS]


def calc_stop(entry, atr, sl5):
    stop = entry - 1.5 * atr
    if sl5 is not None:
        alt = sl5 - 0.1 * atr
        if stop < alt < entry - 0.5 * atr:
            stop = alt
    if entry - stop < entry * 0.01:
        stop = entry * 0.99
    return round(stop, 2)


def make_trade(p, entry, now):
    atr = p["atr"]
    stop = calc_stop(entry, atr, p.get("sl5"))
    R = entry - stop
    t = [round(entry + m * R, 2) for m in TMULT]
    d, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    return dict(symbol=p["symbol"], side="BUY", pick_date=p.get("pick_date"), ref=p["ref"], entry_date=d, time=hm,
                entry=round(float(entry), 2), stop=stop, t1=t[0], t2=t[1], t3=t[2], t=t, atr=atr, status="Active", rank=0,
                now=round(float(entry), 2), exit=None, exit_time=None, days=1, seen=[d], last=f"{d} {hm}",
                mtf=p.get("mtf"), score=p["score"], rvol=p["rvol"])


def _close(tr, px, status, when):
    tr["exit"], tr["status"], tr["exit_time"] = round(float(px), 2), status, when


def _candle(tr, o, h, l, c, when):
    """One candle (a 3-minute bar or a whole day). Stop is checked before the targets."""
    tr["now"] = round(c, 2)
    rk = tr["rank"]
    lvl = tr["stop"] if rk == 0 else tr["entry"] if rk == 1 else tr["t"][rk - 2]
    if l <= lvl:
        px = o if o <= lvl else lvl
        _close(tr, px, "Stop hit" if rk == 0 else "Closed at entry" if rk == 1 else "Closed at T%d" % (rk - 1), when)
        return
    lv = 0
    for k, t in enumerate(tr["t"], 1):
        if h >= t:
            lv = k
    if lv > rk:
        tr["rank"] = lv
        tr["status"] = "T%d hit" % lv
        tr["t%d_time" % lv] = when
        if lv >= len(tr["t"]):
            _close(tr, tr["t"][-1], "T%d hit" % lv, when)



def finished(b, now):
    """Only the candles that have closed by `now` (the newest candle is usually still forming when a scan runs;
    judging it early and then skipping it later could miss a stop or target touched in its last minute)."""
    if b is None or len(b) < 2:
        return b
    try:
        step = b.index.to_series().diff().dropna().min()
        tz = b.index.tz
        nn = pd.Timestamp(now).tz_convert(tz) if tz is not None else pd.Timestamp(now).tz_localize(None)
        return b[b.index + step <= nn]
    except Exception:
        return b

def step_trade(tr, bars, daily, now):
    if tr.get("exit") is not None:
        return
    today = now.strftime("%Y-%m-%d")
    # earlier sessions the scan did not follow live: use their daily candle
    if daily is not None:
        for idx, row in daily.iterrows():
            d = idx.date().isoformat()
            if d <= tr["entry_date"] or d >= today or d in tr["seen"]:
                continue
            tr["seen"].append(d)
            tr["days"] = len(tr["seen"])
            tr["last"] = d + " 15:30"
            _candle(tr, float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"]), d + " 15:30")
            if tr.get("exit") is not None:
                return
            if tr["days"] >= MAX_DAYS:
                _close(tr, row["Close"], "3-day exit", d + " 15:30")
                return
    # today's 3-minute candles after the last one handled
    if bars is not None and len(bars) and today >= tr["entry_date"]:
        for idx, row in bars[bars.index.strftime("%Y-%m-%d") == today].iterrows():
            key = idx.strftime("%Y-%m-%d %H:%M")
            if key <= tr["last"]:
                continue
            if today not in tr["seen"]:
                tr["seen"].append(today)
                tr["days"] = len(tr["seen"])
            tr["last"] = key
            _candle(tr, float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"]), key)
            if tr.get("exit") is not None:
                return
            if tr["days"] >= MAX_DAYS and idx.strftime("%H:%M") >= DAY_CLOSE:
                _close(tr, row["Close"], "3-day exit", key)
                return
    # a third session that ended without the scan seeing its close, or a trade left far too long
    if tr["days"] >= MAX_DAYS and tr["seen"] and tr["seen"][-1] < today:
        _close(tr, tr.get("now", tr["entry"]), "3-day exit", today + " " + now.strftime("%H:%M"))
    elif (date.fromisoformat(today) - date.fromisoformat(tr["entry_date"])).days > 8:
        _close(tr, tr.get("now", tr["entry"]), "Expired", today + " " + now.strftime("%H:%M"))


def update_swing(path, df, bars, dly, now=None):
    now = now or datetime.now(IST)
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    j = {"v": 1, "pending": None, "trades": [], "skipped": []}
    if path and os.path.exists(path):
        try:
            j = json.load(open(path))
        except Exception:
            pass
    j.setdefault("trades", [])
    j.setdefault("skipped", [])
    wk = now.weekday() < 5
    pend = j.get("pending")
    if pend and pend.get("date") and (date.fromisoformat(today) - date.fromisoformat(pend["date"])).days > 5:
        j["pending"] = pend = None                      # stale pick list
    # 1) entry for the picks of an earlier day
    if pend and pend["date"] < today and wk and ENTRY_FROM <= hm <= ENTRY_UNTIL:
        rows = {r["symbol"]: r for r in df.to_dict("records")}
        for pos, p in enumerate(pend["picks"]):
            px = (rows.get(p["symbol"]) or {}).get("close")
            if not _ok(px) or px <= 0:
                j["skipped"].append(dict(symbol=p["symbol"], pick_date=pend["date"], date=today, why="no price"))
                continue
            if (float(px) - calc_stop(float(px), p["atr"], p.get("sl5"))) / float(px) * 100 > MAX_STOP_PCT:
                j["skipped"].append(dict(symbol=p["symbol"], pick_date=pend["date"], date=today, why="stop wider than %g%%" % MAX_STOP_PCT))
                continue
            if any(t["symbol"] == p["symbol"] and t.get("exit") is None for t in j["trades"]):
                j["skipped"].append(dict(symbol=p["symbol"], pick_date=pend["date"], date=today, why="already held"))
                continue
            gap = (px / p["ref"] - 1) * 100
            if abs(gap) > MAX_GAP:
                j["skipped"].append(dict(symbol=p["symbol"], pick_date=pend["date"], date=today, ref=p["ref"], price=round(float(px), 2),
                                         why="gap %+.1f%%" % gap))
                continue
            p = dict(p, pick_date=pend["date"])
            tr = make_trade(p, float(px), now)
            tr["pos"] = pos
            j["trades"].append(tr)
        print(f"Swing paper trades entered at {hm}: {', '.join(p['symbol'] for p in pend['picks'])}")
        j["pending"] = pend = None
    # 2) pick for the next day
    if wk and PICK_FROM <= hm <= PICK_UNTIL and j.get("picked") != today:
        picks = pick_swing(df)
        j["pending"] = dict(date=today, time=hm, picks=picks)
        j["picked"] = today
        print(f"Swing picks at {hm} (entry next trading day): {', '.join(p['symbol'] for p in picks) or 'none passed'}")
    # 3) follow the open trades
    for tr in j["trades"]:
        step_trade(tr, finished(bars.get(tr["symbol"]), now), dly.get(tr["symbol"]) if dly else None, now)
    cut = (date.fromisoformat(today) - timedelta(days=KEEP_DAYS)).isoformat()
    j["trades"] = [t for t in j["trades"] if t["entry_date"] >= cut]
    j["skipped"] = [s for s in j["skipped"] if s["date"] >= cut]
    j["updated"] = now.isoformat()
    if path:
        with open(path, "w") as f:
            json.dump(j, f, separators=(",", ":"))
    return j
