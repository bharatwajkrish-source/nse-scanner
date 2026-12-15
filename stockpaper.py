"""Paper trades for the three stock scanners (added 15 Dec 2026), to see which one works. Paper only, intraday.
Strategies (one trade per stock per strategy per day, at most 5 new trades per strategy per day, entries 10:15 to 14:30,
everything still open is closed at the 15:15 scan; checked at every stock scan on the latest price):
  sector - Sector leaders (buy) / laggards (sell): stocks beating / trailing the market by 1%+ in the 3 strongest / weakest sectors,
           RVOL >= 1. Stop 1%, target 2%.
  ib     - IB breakout: close outside the 9:15-10:15 range, RVOL >= 1.5, VWAP agreeing. Stop = a quarter of the IB back inside
           the broken edge; target = 2x IB (one IB size beyond the edge).
  gap    - Gap + profile: (a) gap of 1%+ still holding, price beyond the open and outside yesterday's value area (gap and go):
           stop = the day's open, target = twice that distance (at least 1%); (b) 80% rule: opened outside yesterday's value area
           and back inside: target the other side of the value area, stop the edge it came back through."""
NAMES = {"sector": "Sector leaders / laggards", "ib": "IB breakout", "gap": "Gap + profile"}
MAX_NEW = 5
KEEP_DAYS = 30


def _f(v):
    try:
        v = float(v)
        return v if v == v else None
    except Exception:
        return None


def _cands(rows, hm):
    out = {"sector": [], "ib": [], "gap": []}
    n50 = [r for r in rows if r.get("n50") and _f(r.get("day_%")) is not None]
    bm = sum(_f(r["day_%"]) for r in n50) / len(n50) if n50 else 0.0
    sec = {}
    for r in rows:
        if r.get("sector") and _f(r.get("day_%")) is not None:
            sec.setdefault(r["sector"], []).append(r)
    st = sorted([(sum(_f(x["day_%"]) for x in v) / len(v), k) for k, v in sec.items() if len(v) >= 3])
    weak, strong = [k for _, k in st[:3]], [k for _, k in st[-3:]]
    for r in rows:
        c, d, rv = _f(r.get("close")), _f(r.get("day_%")), _f(r.get("rvol")) or 0
        if not c or d is None:
            continue
        if r.get("sector") in strong and d - bm >= 1 and rv >= 1:
            out["sector"].append((d - bm, r["symbol"], "BUY", c, round(c * 0.99, 2), round(c * 1.02, 2), f"{r['sector']}: {d - bm:+.2f}% vs market"))
        if r.get("sector") in weak and bm - d >= 1 and rv >= 1:
            out["sector"].append((bm - d, r["symbol"], "SELL", c, round(c * 1.01, 2), round(c * 0.98, 2), f"{r['sector']}: {d - bm:+.2f}% vs market"))
        ih, il, vw = _f(r.get("ibh")), _f(r.get("ibl")), _f(r.get("vwap"))
        if ih and il and ih > il and rv >= 1.5 and hm >= "10:15":
            g = ih - il
            if c > ih and (vw is None or c >= vw):
                out["ib"].append((rv, r["symbol"], "BUY", c, round(ih - g * 0.25, 2), round(ih + g, 2), f"broke IB high {ih:g} at {r.get('ibu') or '-'}"))
            elif c < il and (vw is None or c <= vw):
                out["ib"].append((rv, r["symbol"], "SELL", c, round(il + g * 0.25, 2), round(il - g, 2), f"broke IB low {il:g} at {r.get('ibd') or '-'}"))
        o, lo, hi = _f(r.get("open")), _f(r.get("low")), _f(r.get("high"))
        if not (o and lo and hi) or not (r.get("n500") or r.get("fo")):
            continue
        pc = c / (1 + d / 100)
        gp = (o / pc - 1) * 100
        vh, vl = _f(r.get("yvah")), _f(r.get("yval"))
        if abs(gp) >= 1:
            if gp > 0 and lo > pc and c > o and (vh is None or c > vh):
                dist = max(c - o, c * 0.005)
                out["gap"].append((abs(gp), r["symbol"], "BUY", c, round(c - dist, 2), round(c + max(2 * dist, c * 0.01), 2), f"gap up {gp:+.2f}% holding"))
            elif gp < 0 and hi < pc and c < o and (vl is None or c < vl):
                dist = max(o - c, c * 0.005)
                out["gap"].append((abs(gp), r["symbol"], "SELL", c, round(c + dist, 2), round(c - max(2 * dist, c * 0.01), 2), f"gap down {gp:+.2f}% holding"))
        if vh and vl and vh > vl:
            if o > vh and vl < c < vh:
                out["gap"].append((abs(gp) + 0.5, r["symbol"], "SELL", c, round(vh * 1.002, 2), round(vl, 2), "opened above yesterday's value, back inside (80% rule)"))
            elif o < vl and vl < c < vh:
                out["gap"].append((abs(gp) + 0.5, r["symbol"], "BUY", c, round(vl * 0.998, 2), round(vh, 2), "opened below yesterday's value, back inside (80% rule)"))
    for k in out:
        out[k].sort(key=lambda x: -x[0])
    return out


def update(old, rows, now):
    """old: {"trades": [...]} from the last results.json. Returns the new state."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    tr = [t for t in (old or {}).get("trades", []) if t.get("date", "") >= (now.date().fromordinal(now.date().toordinal() - KEEP_DAYS)).isoformat()]
    px = {r["symbol"]: _f(r.get("close")) for r in rows if r.get("symbol")}
    # follow the open trades
    for t in tr:
        if t.get("exit") is not None or t["date"] != today:
            if t.get("exit") is None and t["date"] != today:      # left open from an earlier day (no 15:15 scan): close at the last price seen
                t["exit"], t["status"], t["exit_at"] = t.get("now", t["entry"]), "Closed (day ended)", t.get("seen", "")
            continue
        p = px.get(t["sym"])
        if p is None:
            continue
        t["now"], t["seen"] = p, hm
        buy = t["side"] == "BUY"
        t["best"] = max(t.get("best", p), p) if buy else min(t.get("best", p), p)
        if (buy and p <= t["stop"]) or (not buy and p >= t["stop"]):
            t["exit"], t["status"], t["exit_at"] = p, "Stop hit", hm
        elif (buy and p >= t["tgt"]) or (not buy and p <= t["tgt"]):
            t["exit"], t["status"], t["exit_at"] = p, "Target hit", hm
        elif hm >= "15:15":
            t["exit"], t["status"], t["exit_at"] = p, "Closed at 3:15 pm", hm
    # new entries
    if now.weekday() < 5 and "10:15" <= hm <= "14:30":
        C = _cands(rows, hm)
        for k, lst in C.items():
            have = {t["sym"] for t in tr if t["date"] == today and t["st"] == k}
            n = len(have)
            for _, sym, side, c, sl, tg, why in lst:
                if n >= MAX_NEW:
                    break
                if sym in have:
                    continue
                tr.append(dict(date=today, time=hm, st=k, sym=sym, side=side, entry=c, stop=sl, tgt=tg, why=why, now=c, best=c, seen=hm, status="Open"))
                have.add(sym)
                n += 1
    for t in tr:
        e, p = t["entry"], t.get("exit", t.get("now"))
        if e and p is not None:
            t["pct"] = round(((p / e - 1) if t["side"] == "BUY" else (1 - p / e)) * 100, 2)
    return {"trades": tr, "names": NAMES}
