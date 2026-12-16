"""Paper trades of the "Top 5 stocks triggered now" list.

Four lists a day (the fourth, "trig", takes the first five stocks to break their opening range, each one the moment it triggers, 09:30 to 14:00): the first scan after 09:30, after 11:00 and after 13:00 IST (each within an hour) pick the five best
triggered stocks and freeze them as paper trades. The rounds are tracked separately so they can be compared.
Each later scan walks the 3-minute candles since the entry and moves the trailing stop:
    BUY : T1 -> stop to entry, T2 -> stop to T1, T3 -> stop to T2, T4 closes the trade (SELL mirrored)
Targets use the intraday plan: risk R = trigger - stop; T1 = 1.5R, T2 = 2R, T3 = 2.5R, T4 = 3R from the trigger level
(the Fib pullback list has 5 targets).
Open trades are closed at 15:15. Paper trading only. The result is stored in top5.json (last 40 days).
"""
import pandas as pd
import json
import os
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
PICK_FROM, PICK_UNTIL, DAY_END = "09:30", "10:30", "15:15"
RENKO_PCT = 0.2          # Renko brick = 0.2% of the price (3-minute candles)
FIB_SW_FROM, FIB_SW_TO = "09:15", "10:15"   # the swing (high and low) is taken from the opening hour
FIB_FROM, FIB_UNTIL = "10:15", "14:00"     # a Fib pullback stock can join the list between these times
FIB_ZONE, FIB_STOP = (0.5, 0.618), 0.864   # levels counted down from the swing high
FIB_EXT = (0, 0.618, 1, 1.272, 1.618)      # targets: the swing high, then 0.618 / 1 / 1.272 / 1.618 of the swing above it
FIB_MIN_PCT, FIB_MAX_PCT = 0.6, 4.0        # the swing must be 0.6% to 4% of the price
TRIG_FROM, TRIG_UNTIL = "09:30", "14:00"   # the "Triggered 5" list can take in a stock until 2 pm
KEEP_DAYS = 40
MAX_STOP_PCT = 3.0       # intraday picks whose stop is more than this % away from the entry are skipped
MAX_PRICE = 1000         # shares dearer than this are skipped too (too few shares for a small fund)
MIN_PRICE = 50           # penny stocks are skipped: one price tick is a big move there and some barely trade


def _ok(v):
    return v is not None and v == v


def opat(r, tol=0.1):
    o, h, l = r.get("open"), r.get("high"), r.get("low")
    if not (_ok(o) and _ok(h) and _ok(l)) or not o or not h or not l:
        return ""
    if (o - l) / o * 100 <= tol and (h - l) / o * 100 > tol:
        return "Open=Low"
    if (h - o) / o * 100 <= tol and (h - l) / o * 100 > tol:
        return "Open=High"
    return ""


def plan(r):
    """Same opening-range plan as the web page, with T3 and T4 on the same formula (2.5R and 3R)."""
    H, L, vw, p = r.get("orh"), r.get("orl"), r.get("vwap"), r.get("close")
    if not (_ok(H) and _ok(L) and _ok(p)):
        return None
    eB, eS = round(H * 1.001, 2), round(L * 0.999, 2)
    c = [v for v in (L, vw) if _ok(v) and v < eB]
    sB = max(c) if c else L
    c = [v for v in (H, vw) if _ok(v) and v > eS]
    sS = min(c) if c else H
    if eB - sB < eB * 0.003:
        sB = round(eB * 0.997, 2)
    if sS - eS < eS * 0.003:
        sS = round(eS * 1.003, 2)
    rB, rS = eB - sB, sS - eS
    return dict(eB=eB, sB=sB, tB=[eB + m * rB for m in (1.5, 2, 2.5, 3)], rB=rB,
                eS=eS, sS=sS, tS=[eS - m * rS for m in (1.5, 2, 2.5, 3)], rS=rS)


def renko(closes, brick):
    if len(closes) < 2 or not brick or brick <= 0:
        return None
    last, d, n = closes[0], 0, 0
    for p in closes:
        mv = True
        while mv:
            mv = False
            if d == 0:
                if p - last >= brick:
                    d, n, last, mv = 1, 1, last + brick, True
                elif last - p >= brick:
                    d, n, last, mv = -1, 1, last - brick, True
            elif d == 1:
                if p - last >= brick:
                    last, n, mv = last + brick, n + 1, True
                elif last - p >= 2 * brick:
                    d, n, last, mv = -1, 1, last - 2 * brick, True
            else:
                if last - p >= brick:
                    last, n, mv = last - brick, n + 1, True
                elif p - last >= 2 * brick:
                    d, n, last, mv = 1, 1, last + 2 * brick, True
    return d, n


def pick_top5(df, bars, signal_label, stats=None, need_renko=True):
    """need_renko=False (the 09:30 round, agreed 15 Dec 2026): Renko is not required, too few candles exist at 09:30;
    it still adds to the score when it agrees."""
    out = []
    st = stats if stats is not None else {}
    st.update(scanned=0, triggered=0, renko=0)
    for r in df.to_dict("records"):
        sym, p = r["symbol"], r.get("close")
        b = bars.get(sym)
        if b is None or not len(b) or not _ok(p) or p < MIN_PRICE or p > MAX_PRICE:
            continue
        st["scanned"] += 1
        pl = plan(r)
        if not pl:
            continue
        if p >= pl["eB"]:
            side, ent, sl, tg, R = "BUY", pl["eB"], pl["sB"], pl["tB"], pl["rB"]
            if p >= tg[0]:
                continue
            fresh = p <= ent + R * 0.5
        elif p <= pl["eS"]:
            side, ent, sl, tg, R = "SELL", pl["eS"], pl["sS"], pl["tS"], pl["rS"]
            if p <= tg[0]:
                continue
            fresh = p >= ent - R * 0.5
        else:
            continue
        st["triggered"] += 1
        if abs(ent - sl) / ent * 100 > MAX_STOP_PCT:
            continue
        cl = [float(x) for x in b["Close"].tolist() if x == x]
        rk = renko(cl, cl[-1] * RENKO_PCT / 100) if len(cl) > 3 else None
        buy = side == "BUY"
        rk_ok = bool(rk and rk[0] == (1 if buy else -1) and rk[1] >= 2)
        if need_renko and not rk_ok:
            continue                                   # Renko bricks must run the same way for at least 2 bricks
        if not rk_ok:
            rk = (0, 0)                                # not required (09:30 round): counts as no Renko bricks in the score
        st["renko"] += 1
        sg = signal_label(r.get("rvol"), r.get("delta_%"), r.get("vwap_%"), r.get("flow"))
        vw = r.get("vwap")
        chk = ([sg == "Strong bullish", opat(r) == "Open=Low", r.get("flow") == "Buying", _ok(vw) and p > vw] if buy else
               [sg == "Strong bearish", opat(r) == "Open=High", r.get("flow") == "Selling", _ok(vw) and p < vw])
        rv = r.get("rvol") if _ok(r.get("rvol")) else 0
        score = sum(chk) + (1 if rv >= 2 else 0) + (1 if fresh else 0) + min(rk[1], 4)
        out.append(dict(sym=sym, side=side, score=score, rvol=rv, price=float(p), trig=round(ent, 2), stop=round(sl, 2),
                        t=[round(x, 2) for x in tg], mtf=r.get("mtf") if _ok(r.get("mtf")) else None,
                        renko=rk[1], fresh=bool(fresh), checks=sum(chk), last=b.index[-1].strftime("%H:%M")))
    out.sort(key=lambda o: (-o["score"], -o["rvol"]))
    return out[:5]


def pick_triggered(df, bars, today, stats=None, n=5):
    """The first five stocks to break their opening range today (the intraday plan trigger, same rule as the Day P&L table).
    Trigger = the first 3-minute candle from 09:30 whose close is at or above the range high +0.1% (BUY) or at or below the
    range low -0.1% (SELL). Entry = that candle's close, stop = the plan's stop, targets 1.5R / 2R / 2.5R / 3R from the entry.
    Earliest trigger first; same minute: higher relative volume first."""
    st = stats if stats is not None else {}
    st.update(scanned=0, triggered=0)
    out = []
    for r in df.to_dict("records"):
        sym, p = r["symbol"], r.get("close")
        b = bars.get(sym)
        if b is None or not len(b) or not _ok(p) or p < MIN_PRICE or p > MAX_PRICE:
            continue
        pl = plan(r)
        if not pl:
            continue
        st["scanned"] += 1
        day = b[b.index.strftime("%Y-%m-%d") == today]
        hit = None
        for idx, row in day.iterrows():
            hm = idx.strftime("%H:%M")
            if hm < "09:30":
                continue
            c = float(row["Close"])
            if c >= pl["eB"]:
                hit = ("BUY", hm, c, pl["sB"])
                break
            if c <= pl["eS"]:
                hit = ("SELL", hm, c, pl["sS"])
                break
        if not hit:
            continue
        side, hm, ent, sl = hit
        R = abs(ent - sl)
        if not R or R / ent * 100 > MAX_STOP_PCT:
            continue
        st["triggered"] += 1
        sg = 1 if side == "BUY" else -1
        tg = [ent + sg * m * R for m in (1.5, 2, 2.5, 3)]
        rv = r.get("rvol") if _ok(r.get("rvol")) else 0
        out.append(dict(sym=sym, side=side, score=0, rvol=rv, price=ent, trig=round(ent, 2), stop=round(sl, 2),
                        t=[round(x, 2) for x in tg], mtf=r.get("mtf") if _ok(r.get("mtf")) else None,
                        renko=None, fresh=True, checks=0, last=hm, orl=r.get("orl"), orh=r.get("orh")))
    out.sort(key=lambda o: (o["last"], -o["rvol"]))
    return out[:n] if n else out


def pick_fib(df, bars, today, stats=None, n=None):
    """Fibonacci pullback (long only). Swing = the high H and low L of the opening hour (09:15-10:15), R = H - L.
    Levels are counted down from H: entry zone 0.5 to 0.618, stop 0.864, targets H, H+0.618R, H+R, H+1.272R, H+1.618R.
    Entry = the first 3-minute candle after 10:15 that CLOSES inside the zone. The setup is dropped if a candle closes
    below the stop or back at/above H before that."""
    st = stats if stats is not None else {}
    st.update(scanned=0, swing=0, entered=0)
    out = []
    for r in df.to_dict("records"):
        sym, p = r["symbol"], r.get("close")
        b = bars.get(sym)
        if b is None or not len(b) or not _ok(p) or p < MIN_PRICE or p > MAX_PRICE:
            continue
        day = b[b.index.strftime("%Y-%m-%d") == today]
        if len(day) < 10:
            continue
        hms = day.index.strftime("%H:%M")
        sw = day[(hms >= FIB_SW_FROM) & (hms <= FIB_SW_TO)]
        if len(sw) < 5:
            continue
        st["scanned"] += 1
        H, L = float(sw["High"].max()), float(sw["Low"].min())
        R = H - L
        if R <= 0 or not (FIB_MIN_PCT <= R / H * 100 <= FIB_MAX_PCT):
            continue
        st["swing"] += 1
        zhi, zlo, stop = H - FIB_ZONE[0] * R, H - FIB_ZONE[1] * R, H - FIB_STOP * R
        hit = None
        for idx, row in day[hms > FIB_SW_TO].iterrows():
            c = float(row["Close"])
            if c < stop or c >= H:
                break
            if zlo <= c <= zhi:
                hit = (idx.strftime("%H:%M"), c)
                break
        if not hit:
            continue
        ent = hit[1]
        if (ent - stop) / ent * 100 > MAX_STOP_PCT:
            continue
        st["entered"] += 1
        rv = r.get("rvol") if _ok(r.get("rvol")) else 0
        out.append(dict(sym=sym, side="BUY", score=0, rvol=rv, price=ent, trig=round(ent, 2), stop=round(stop, 2),
                        t=[round(H + m * R, 2) for m in FIB_EXT], mtf=r.get("mtf") if _ok(r.get("mtf")) else None,
                        renko=None, fresh=True, checks=0, last=hit[0],
                        fib=dict(H=round(H, 2), L=round(L, 2), zhi=round(zhi, 2), zlo=round(zlo, 2),
                                 hi_t=sw["High"].idxmax().strftime("%H:%M"), lo_t=sw["Low"].idxmin().strftime("%H:%M"), sw_end=FIB_SW_TO)))
    out.sort(key=lambda o: (o["last"], -o["rvol"]))
    return out[:n] if n else out


def _compact(b, today):
    """Today's candles as [hh:mm, open, high, low, close] for the chart."""
    d = b[b.index.strftime("%Y-%m-%d") == today]
    return [[i.strftime("%H:%M"), round(float(r["Open"]), 2), round(float(r["High"]), 2), round(float(r["Low"]), 2), round(float(r["Close"]), 2)]
            for i, r in d.iterrows()]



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

def step(tr, bars):
    """Walk the candles after tr['last']; conservative: when a candle touches the stop and a target, the stop counts first."""
    if tr.get("exit") is not None:
        return
    buy = tr["side"] == "BUY"
    sg = 1 if buy else -1
    for idx, row in bars.iterrows():
        hm = idx.strftime("%H:%M")
        if hm <= tr["last"]:
            continue
        tr["last"] = hm
        o, h, l, c = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])
        tr["now"] = round(c, 2)
        rk = tr["rank"]
        lvl = tr["stop"] if rk == 0 else tr["entry"] if rk == 1 else tr["t"][rk - 2]
        worst, best = (l, h) if buy else (h, l)
        if sg * (worst - lvl) <= 0:
            px = o if sg * (o - lvl) <= 0 else lvl
            tr["exit"], tr["exit_time"] = round(px, 2), hm
            tr["status"] = "Stop hit" if rk == 0 else "Closed at entry" if rk == 1 else "Closed at T%d" % (rk - 1)
            return
        lv = 0
        for k, t in enumerate(tr["t"], 1):
            if sg * (best - t) >= 0:
                lv = k
        if lv > rk:
            tr["rank"] = lv
            tr["status"] = "T%d hit" % lv
            tr["t%d_time" % lv] = hm
            if lv >= len(tr["t"]):
                tr["exit"], tr["exit_time"] = tr["t"][-1], hm
                return
        if hm >= DAY_END:
            tr["exit"], tr["exit_time"], tr["status"] = round(c, 2), hm, "Closed at day end"
            return


ROUNDS = (("0930", "09:30", "10:30"), ("1100", "11:00", "12:00"), ("1300", "13:00", "14:00"))   # (id, pick from, pick until)


def _trades(picks, hm):
    return [dict(pos=i, symbol=p["sym"], side=p["side"], time=hm, entry=round(p["price"], 2), trig=p["trig"], stop=p["stop"],
                 t1=p["t"][0], t2=p["t"][1], t3=p["t"][2], t4=p["t"][3], t5=p["t"][4] if len(p["t"]) > 4 else None, fib=p.get("fib"), t=p["t"], status="Active", rank=0,
                 now=round(p["price"], 2), last=p["last"], exit=None, exit_time=None, mtf=p["mtf"],
                 renko=p["renko"], score=p["score"], checks=p["checks"], fresh=p["fresh"]) for i, p in enumerate(picks)]


def update_top5(path, df, bars, signal_label, now=None):
    """Rounds per day: 09:30, 11:00 and 13:00 freeze five stocks at once; "trig" (Triggered 5) adds stocks as they trigger until it holds five. Each is tracked on its own."""
    now = now or datetime.now(IST)
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    j = {"v": 2, "days": {}}
    if path and os.path.exists(path):
        try:
            j = json.load(open(path))
        except Exception:
            pass
    j["v"] = 2
    days = j.setdefault("days", {})
    for d, v in list(days.items()):                    # old files held one list per day: it becomes the 09:30 round
        if "rounds" not in v:
            days[d] = {"rounds": {"0930": {"time": v.get("time"), "trades": v.get("trades", [])}}}
    day = days.setdefault(today, {"rounds": {}})
    rounds = day["rounds"]
    if now.weekday() < 5:
        for rid, a, b in ROUNDS:
            if (rid not in rounds or not rounds[rid].get("trades")) and a <= hm <= b:     # nothing picked yet: try again on every scan until the window closes
                stats = {}
                picks = pick_top5(df, bars, signal_label, stats, need_renko=(rid != "0930"))
                rounds[rid] = {"time": hm, "trades": _trades(picks, hm), **stats}
                print(f"Top 5 paper trades round {rid} picked at {hm}: "
                      f"{', '.join(p['sym'] + ' ' + p['side'] for p in picks) or 'none passed'}")
        if TRIG_FROM <= hm <= TRIG_UNTIL:                  # "Triggered 5": stocks join the list the moment they trigger, until 5 are in
            tr = rounds.setdefault("trig", {"time": hm, "trades": []})
            if len(tr["trades"]) < 5:
                stats = {}
                allp = pick_triggered(df, bars, today, stats, n=None)
                have = {x["symbol"] for x in tr["trades"]}
                new = [p for p in allp if p["sym"] not in have][:5 - len(tr["trades"])]
                for p in new:
                    tr["trades"] += _trades([p], p["last"])
                    tr["trades"][-1]["pos"] = len(tr["trades"]) - 1
                tr.update(stats)
                if new:
                    print(f"Triggered 5: added {', '.join(p['sym'] + ' ' + p['side'] + ' ' + p['last'] for p in new)}")

        # "Triggered 5 (wide stop)": the same five stocks, but the stop is the opening-range low / high (VWAP not used),
        # T1 = 1.5R moves the stop to the entry, T2 = 2R closes the trade, otherwise held to the day end (added 16 Dec 2026)
        tw = rounds.setdefault("trigw", {"time": hm, "trades": []})
        ormap = {r_["symbol"]: r_ for r_ in df[["symbol", "orl", "orh"]].to_dict("records")} if "orl" in df.columns else {}
        haw = {x["symbol"] for x in tw["trades"]}
        for x in rounds.get("trig", {}).get("trades", []):
            if x["symbol"] in haw or len(tw["trades"]) >= 5:
                continue
            src = ormap.get(x["symbol"]) or {}
            lo, hi = src.get("orl"), src.get("orh")
            buy, ent = x["side"] == "BUY", x["entry"]
            sl = lo if buy else hi
            if not _ok(sl) or (buy and sl >= ent) or (not buy and sl <= ent):
                sl = x["stop"]
            if abs(ent - sl) < ent * 0.003:
                sl = ent * (0.997 if buy else 1.003)
            R, sg = abs(ent - sl), (1 if buy else -1)
            y = dict(x, stop=round(sl, 2), t=[round(ent + sg * 1.5 * R, 2), round(ent + sg * 2 * R, 2)], status="Active", rank=0,
                     exit=None, exit_time=None, now=ent, pos=len(tw["trades"]))
            y["last"] = x["time"]
            y.update(t1=y["t"][0], t2=y["t"][1], t3=None, t4=None, t5=None)
            for k_ in [k_ for k_ in y if k_.endswith("_time") and k_[:1] == "t" and k_ != "exit_time"]:
                y.pop(k_)
            tw["trades"].append(y)
        if FIB_FROM <= hm <= FIB_UNTIL:                    # "Fib pullback 5": stocks join when they close inside the entry zone, until 5 are in
            fr = rounds.setdefault("fib", {"time": hm, "trades": []})
            if len(fr["trades"]) < 5:
                stats = {}
                allp = pick_fib(df, bars, today, stats)
                have = {x["symbol"] for x in fr["trades"]}
                new = [p for p in allp if p["sym"] not in have][:5 - len(fr["trades"])]
                for p in new:
                    fr["trades"] += _trades([p], p["last"])
                    fr["trades"][-1]["pos"] = len(fr["trades"]) - 1
                fr.update(stats)
                if new:
                    print(f"Fib pullback 5: added {', '.join(p['sym'] + ' ' + p['last'] for p in new)}")
    for rd in rounds.values():
        for tr in rd["trades"]:
            b = bars.get(tr["symbol"])
            if b is not None and len(b):
                step(tr, finished(b[b.index.strftime("%Y-%m-%d") == today], now))
                if tr.get("fib") is not None:
                    tr["bars"] = _compact(b, today)
        if hm >= "15:25":
            for tr in rd["trades"]:
                if tr.get("exit") is None:
                    tr["exit"], tr["exit_time"], tr["status"] = tr.get("now", tr["entry"]), hm, "Closed at day end"
    for k in sorted(days)[:-KEEP_DAYS]:
        del days[k]
    for k in sorted(days)[:-5]:                        # candles for the Fib charts are kept for the last 5 days only
        for rd in days[k].get("rounds", {}).values():
            for tr in rd.get("trades", []):
                tr.pop("bars", None)
    if not rounds and not day.get("trades"):
        days.pop(today, None)
    j["updated"] = now.isoformat()
    if path:
        with open(path, "w") as f:
            json.dump(j, f, separators=(",", ":"))
    return j
