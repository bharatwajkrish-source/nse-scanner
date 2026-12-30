"""Light job: refreshes only the chart candles (about once a minute) and writes livecharts.json.
The big scans keep running every ~3 minutes for signals and trades; the pages overlay these fresher candles on the charts only.
Reads which commodities to draw (and their contract symbols) from commodities.json. Needs FYERS_APP_ID and FYERS_TOKEN."""
import argparse
import json
import os
import re
from datetime import datetime

import options_scan as O
import commodities_scan as C

IST = O.IST
KEYS_MCX = ("GOLD", "GOLDM", "SILVER", "SILVERM")       # the commodities on the MCX options page


def cd(df, n):
    t = df.tail(n)
    return {"t": [x.strftime("%H:%M") for x in t.index], "o": [round(float(v), 2) for v in t["Open"]],
            "h": [round(float(v), 2) for v in t["High"]], "l": [round(float(v), 2) for v in t["Low"]],
            "c": [round(float(v), 2) for v in t["Close"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="livecharts.json")
    ap.add_argument("--commodities", default="commodities.json")
    ap.add_argument("--opt", default="", help="also write option candles for the option-chart dropdowns to this file")
    a = ap.parse_args()
    now = datetime.now(IST)
    clean = lambda k: re.sub(r"[^A-Za-z0-9._-]", "", os.environ.get(k, ""))
    app_id, token = clean("FYERS_APP_ID"), clean("FYERS_TOKEN")
    out = {"asof": now.isoformat(timespec="seconds"), "candles": {}}
    # 1) Nifty / Sensex: 3-minute candles of today, the forming candle updated with the live Fyers price
    for key, cfg in O.INDICES.items():
        try:
            d = O.index_candles(cfg["yf"])
            day = d[d.index.date == d.index[-1].date()].copy()
            if app_id and token and len(day) and day.index[-1].date() == now.date():
                lp = O.fy_quotes([cfg["fy_index"]], app_id, token).get(cfg["fy_index"], {}).get("lp")
                if lp:
                    lp = float(lp)
                    i = day.index[-1]
                    if (now - i).total_seconds() < O.CANDLE_MIN * 60 * 2:      # the last candle is the one still forming
                        day.loc[i, "Close"] = lp
                        day.loc[i, "High"] = max(float(day.loc[i, "High"]), lp)
                        day.loc[i, "Low"] = min(float(day.loc[i, "Low"]), lp)
            out["candles"][key] = cd(day, 80)
        except Exception as e:
            print(f"WARNING: live candles for {key}: {type(e).__name__}: {str(e)[:100]}")
    # 2) MCX commodities (Fyers candles, the last one is still forming)
    try:
        items = json.load(open(a.commodities)).get("items") or []
    except Exception as e:
        items = []
        print(f"NOTE: {a.commodities} not readable: {e}")
    if app_id and token:
        hdr = {"Authorization": f"{app_id}:{token}"}
        for it in items:
            if it.get("key") in KEYS_MCX and it.get("symbol"):
                try:
                    df = C.get_candles(it["symbol"], hdr, now)
                    if df is not None and len(df):
                        out["candles"][it["key"]] = cd(df, 90)
                except Exception as e:
                    print(f"WARNING: live candles for {it.get('key')}: {type(e).__name__}")
    with open(a.json, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    a.opt = a.opt or "/tmp/optlive.json"      # option charts every round (about every 45-60 s), agreed 15 Dec 2026
    if a.opt and app_id and token:
        try:
            option_charts(a.opt, app_id, token, now, items)
        except Exception as e:
            print(f"WARNING: option charts skipped: {type(e).__name__}: {str(e)[:120]}")
    print("live charts:", ", ".join(f"{k} {len(v['t'])}" for k, v in out["candles"].items()) or "none")


def opt_candles(sym, hdr, now, res="3", last=False):
    """Today's 3-minute candles of one option (the last one still forming), with volume.
    last=True: the most recent trading day's candles instead (used when the market is closed and there is no chart yet)."""
    import requests
    import pandas as pd
    from datetime import timedelta
    j = requests.get("https://api-t1.fyers.in/data/history", headers=hdr, timeout=20, params={
        "symbol": sym, "resolution": res, "date_format": "1", "cont_flag": "1",
        "range_from": (now - timedelta(days=7) if last else now).strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")}).json()
    c = j.get("candles") or []
    if j.get("s") != "ok" or not c:
        return None
    seen, c2 = set(), []
    for x in sorted(c, key=lambda x: x[0]):      # Fyers can repeat candles over a multi-day range: keep each time once
        if x[0] not in seen:
            seen.add(x[0])
            c2.append(x)
    c = c2
    t = pd.to_datetime([x[0] for x in c], unit="s", utc=True).tz_convert("Asia/Kolkata")
    if last:
        d0 = max(x.date() for x in t)
        keep = [i for i, x in enumerate(t) if x.date() == d0]
        c, t = [c[i] for i in keep], [t[i] for i in keep]
        if not c:
            return None
        out = opt_pack(c, t)
        out["d"] = d0.isoformat()
        return out
    return opt_pack(c, t)


def opt_pack(c, t):
    return {"t": [x.strftime("%H:%M") for x in t], "o": [round(float(x[1]), 2) for x in c], "h": [round(float(x[2]), 2) for x in c],
            "l": [round(float(x[3]), 2) for x in c], "c": [round(float(x[4]), 2) for x in c], "v": [int(x[5] or 0) for x in c]}


SW_FROM = {"NSE": "13:00", "MCX": "17:00"}    # A / B are looked for in the previous day's last part (user: A 14:30, B 15:00 on 17 Dec)
SW_PIV = 3         # a Peak / Base on 5-minute candles must stand above / below 3 candles (15 minutes) on each side
# Levels from A (Peak) and B (Base), R = A - B: matched to the user's AK chart on 18 Dec 2026 (A 279, B 227.25 -> SML 291.21,
# DSML 215.04, T1 324.33 ... T6 511.05, DT1 181.92 ... DT4 83.7). Up levels = A + k x R, down levels = B - k x R.
LV_UP = {"BLU": 0.146, "SMP": 0.236, "T1": 0.876, "T2": 1.46, "T3": 2.19, "T3A": 2.36, "T4": 2.774, "T5": 3.54, "T6": 4.484}
LV_DN = {"BLD": 0.146, "DSMP": 0.236, "DT1": 0.876, "DT2": 1.46, "DT3": 2.19, "DT3A": 2.36, "DT4": 2.774, "DT5": 3.54, "DT6": 4.484}


def smp_levels(A, B):
    R = A - B
    row = {"A": round(A, 2), "B": round(B, 2), "LSL": round(A - 0.236 * R, 2), "SSL": round(B + 0.236 * R, 2)}
    row.update({k: round(A + v * R, 2) for k, v in LV_UP.items()})
    row.update({k: round(B - v * R, 2) for k, v in LV_DN.items()})
    return row

def prev_candles(sym, hdr, now, res="3"):
    """The previous trading day's candles of a symbol (looks back up to 7 days). Returns (date, dict t/h/l) or (None, None)."""
    import requests
    import pandas as pd
    from datetime import timedelta
    j = requests.get("https://api-t1.fyers.in/data/history", headers=hdr, timeout=20, params={
        "symbol": sym, "resolution": res, "date_format": "1", "cont_flag": "1",
        "range_from": (now - timedelta(days=7)).strftime("%Y-%m-%d"), "range_to": (now - timedelta(days=1)).strftime("%Y-%m-%d")}).json()
    c = j.get("candles") or []
    if j.get("s") != "ok" or not c:
        return None, None
    t = pd.to_datetime([x[0] for x in c], unit="s", utc=True).tz_convert("Asia/Kolkata")
    last = max(x.date() for x in t)
    idx = [i for i, x in enumerate(t) if x.date() == last]
    return last.isoformat(), {"t": [t[i].strftime("%H:%M") for i in idx], "h": [float(c[i][2]) for i in idx], "l": [float(c[i][3]) for i in idx]}


def levels_from_candles(o, mkt="NSE", d=None):
    """Peak (A) / Base (B) and all levels from one option's 5-minute candle set (dict t/h/l), using the SW_FROM window.
    A = the highest Peak from SW_FROM, B = the lowest low after it. Returns the levels row or None."""
    if not o or not o.get("t"):
        return None
    h_, l_, n = o["h"], o["l"], len(o["t"])
    P = SW_PIV
    idx = [i for i, t in enumerate(o["t"]) if t >= SW_FROM.get(mkt, "00:00")]
    hs = [i for i in idx if h_[i] == max(h_[max(0, i - P):i + P + 1])]
    ls = [i for i in idx if l_[i] == min(l_[max(0, i - P):i + P + 1])]
    if not hs or not ls:
        return None
    ia = max(hs, key=lambda i: h_[i])
    after = [i for i in range(ia + 1, n)]
    ib = min(after, key=lambda i: l_[i]) if after else min(ls, key=lambda i: l_[i])
    A, B = h_[ia], l_[ib]
    if A - B <= 0:
        return None
    row = smp_levels(A, B)
    row.update({"d": d, "tA": o["t"][ia], "tB": o["t"][ib]})
    return row


def premarket_levels(out, now):
    """Before NSE opens, work out today's Peak/Base ranges for each strike from the LAST trading day's 5-minute candles
    (already loaded on the chart), so the ranges are known by ~9 am. Stored in out['premkt'], no extra API calls."""
    if now.weekday() > 4 or now.strftime("%H:%M") >= "09:15":
        return
    today = now.strftime("%Y-%m-%d")
    c5 = out.get("c5") or {}
    pk = out.setdefault("premkt", {})
    for key in O.INDICES:
        c5k = {k: v for k, v in c5.items() if k.startswith(key + "|") and v}
        if not c5k:
            continue
        from_day = (out.get("meta") or {}).get(key, {}).get("day")
        if from_day and from_day >= today:          # chart already has today's candles (market open) — not needed
            pk.pop(key, None)
            continue
        if pk.get(key, {}).get("for") == today and pk.get(key, {}).get("from") == from_day:
            continue                                 # already computed this morning
        lv = {}
        for k0, o in c5k.items():
            try:
                r = levels_from_candles(o, "NSE", from_day)
                if r:
                    lv[k0] = r
            except Exception:
                pass
        if lv:
            pk[key] = {"for": today, "from": from_day, "atm": (out.get("meta") or {}).get(key, {}).get("atm"), "lv": lv}


def swing_levels(out, key, und_sym, series, hdr, now, mkt="NSE"):
    """For every option series, on its OWN previous-day 5-minute chart: A = the highest Peak from SW_FROM, B = the lowest swing
    low from SW_FROM (a swing = a pivot with SW_PIV candles on each side, or the last candle's extreme if it never got one).
    SMP = A, DSMP = B, T1..T5 = A + k x (A - B). Computed once a day; new strikes are added as they appear. und_sym is unused (kept for calls)."""
    day = now.strftime("%Y-%m-%d")
    sw = out.setdefault("sw", {}).get(key)
    if not sw or sw.get("today") != day or sw.get("v") != 6:
        out["sw"][key] = {"today": day, "v": 6}
        for k0 in [k0 for k0 in out.setdefault("lv", {}) if k0.startswith(key + "|")]:
            del out["lv"][k0]
    lv = out.setdefault("lv", {})
    P = SW_PIV
    for name, sym in series:
        if name in lv:
            continue
        try:
            d, o = prev_candles(sym, hdr, now, "5")
            if not o:
                lv[name] = None
                continue
            row = levels_from_candles(o, mkt, d)
            lv[name] = row
            if row:
                out["sw"][key]["d"] = d
        except Exception as e:
            print("WARNING: swing levels", name, type(e).__name__)


SMP_WATCH = ("NIFTY", "SENSEX")       # Telegram line alerts: Strike 3 Call and Strike 3 Put (fixed at the first check of the day)
ZN = ["below DT2", "below DT1", "below DSMP", "between DSMP and SMP", "above SMP", "T1", "T2", "T3", "T4", "T5", "T6"]
Z_IN, Z_UP = 3, 4          # zone numbers of "between" and "above SMP"


def _zone(p, L):
    if p < L["DT2"]:
        return 0
    if p < L["DT1"]:
        return 1
    if p < L["DSMP"]:
        return 2
    if p < L["SMP"]:
        return 3
    z = 4
    for i, t in enumerate(("T1", "T2", "T3", "T4", "T5", "T6")):
        if p >= L[t]:
            z = 5 + i
    return z


def smp_alerts(out, now):
    """Telegram when the ATM Call / Put of Nifty and Sensex crosses DSMP or SMP, or reaches T1..T5 (on the close of the last
    COMPLETED 3-minute candle, so a passing wick does not count). The same line is not repeated within 15 minutes."""
    import notify
    hm = now.strftime("%H:%M")
    if not ("09:18" <= hm <= "15:30") or now.weekday() > 4:
        return
    st = out.setdefault("smpal", {})
    day = now.strftime("%Y-%m-%d")
    if st.get("d") != day:
        st.clear()
        st["d"] = day
    mn = lambda a: int(a[:2]) * 60 + int(a[3:5])
    fm = lambda v: "{:,.2f}".format(v).rstrip("0").rstrip(".")
    for key in SMP_WATCH:
        m = (out.get("meta") or {}).get(key) or {}
        if not m.get("spot"):
            continue
        import math
        # Strike 3 on each side, the app's numbering (Calls: price rounded DOWN to 100, then 2 lower; Puts: rounded UP, then 2 higher)
        # e.g. Nifty 25,770 -> 25,500 CE and 26,000 PE (user, 18 Dec 2026). Fixed at the first check of the day.
        pk = st.setdefault("atm", {}).setdefault(key, {"CE": int(math.floor(m["spot"] / 100) * 100 - 200), "PE": int(math.ceil(m["spot"] / 100) * 100 + 200)})
        if not isinstance(pk, dict):
            pk = st["atm"][key] = {"CE": int(math.floor(m["spot"] / 100) * 100 - 200), "PE": int(math.ceil(m["spot"] / 100) * 100 + 200)}
        for t, k in (("CE", pk["CE"]), ("PE", pk["PE"])):
            name = f"{key}|{t}|{k}"
            L, c = (out.get("lv") or {}).get(name), (out.get("c") or {}).get(name)
            if not L or not c or len(c.get("c") or []) < 2:
                continue
            p, tc = c["c"][-2], c["t"][-2]
            z = _zone(p, L)
            s0 = st.setdefault(name, {})
            z0 = s0.get("z")
            s0["z"] = z
            if z0 is None or z == z0:
                continue
            last = s0.get("at")
            if last and 0 <= mn(hm) - mn(last) < 15 and s0.get("lastz") == z:
                continue
            s0["at"], s0["lastz"] = hm, z
            title = "%s %s %s" % ("Nifty" if key == "NIFTY" else "Sensex", fm(k), t)
            nxt = [x for x in ("SMP", "T1", "T2", "T3", "T4", "T5", "T6") if L[x] > p]
            if z > z0:
                if z <= 2:
                    msg = "↗ %s climbed back above %s %s." % (title, "DT2" if z == 1 else "DT1", fm(L["DT2" if z == 1 else "DT1"]))
                elif z == Z_IN:
                    msg = "↗ %s crossed ABOVE DSMP %s → back in the range. Watch SMP %s for a trend." % (title, fm(L["DSMP"]), fm(L["SMP"]))
                elif z == Z_UP:
                    msg = "🚀 %s crossed ABOVE SMP %s → may turn trendy. Next T1 %s. If it falls back below SMP, it is returning to sideways." % (title, fm(L["SMP"]), fm(L["T1"]))
                else:
                    msg = "🎯 %s reached %s %s%s" % (title, ZN[z], fm(L[ZN[z]]), (" → next %s %s" % (nxt[0], fm(L[nxt[0]]))) if nxt else " → all targets done")
            else:
                if z == 2:
                    msg = "🔻 %s fell BELOW DSMP %s → weak, no buy. Next DT1 %s." % (title, fm(L["DSMP"]), fm(L["DT1"]))
                elif z in (0, 1):
                    msg = "🔻 %s fell to %s %s → %s" % (title, "DT1" if z == 1 else "DT2", fm(L["DT1" if z == 1 else "DT2"]), "next DT2 %s" % fm(L["DT2"]) if z == 1 else "very weak")
                elif z == Z_IN:
                    msg = "↘ %s fell back BELOW SMP %s → returning to sideways (between DSMP %s and SMP)." % (title, fm(L["SMP"]), fm(L["DSMP"]))
                else:
                    msg = "⚠ %s fell back below %s %s → now %s. Protect profit." % (title, ZN[z0], fm(L[ZN[z0]]), "above SMP" if z == Z_UP else "at " + ZN[z])
            notify.send(msg + "\nPrice %s (3-min close at %s) · DT1 %s · DSMP %s · SMP %s · T1 %s · T2 %s · T3 %s\n(paper trading info only)"
                        % (fm(p), tc, fm(L["DT1"]), fm(L["DSMP"]), fm(L["SMP"]), fm(L["T1"]), fm(L["T2"]), fm(L["T3"])))


LKH_WATCH = ("NIFTY", "SENSEX", "GOLDM", "SILVERM")   # LKH strategy entry/exit Telegram alerts, on the ATM Call & Put


def _ib(c, mkt):
    """Initial Balance = the first hour's high / low of the option's own candles."""
    a, b = ("09:00", "10:00") if mkt == "MCX" else ("09:15", "10:15")
    T, H, Lw = c.get("t") or [], c.get("h") or [], c.get("l") or []
    hi = lo = None
    for i in range(min(len(T), len(H), len(Lw))):
        if T[i] < a or T[i] >= b or H[i] is None or Lw[i] is None:
            continue
        hi = H[i] if hi is None else max(hi, H[i])
        lo = Lw[i] if lo is None else min(lo, Lw[i])
    return None if hi is None else {"h": hi, "l": lo}


def lkh_trades(c, L, mkt):
    """CPR pivot + opening-range breakout on an option's own candles (same rules as the LKH tab in the app)."""
    A, B = L.get("A"), L.get("B")
    if A is None or B is None:
        return []
    I = _ib(c, mkt)
    if not I:
        return []
    P, IH, IL = (A + B) / 2.0, I["h"], I["l"]
    ib_end = "10:00" if mkt == "MCX" else "10:15"
    last_entry = "22:45" if mkt == "MCX" else "14:45"
    close_t = "23:30" if mkt == "MCX" else "14:45"
    LAD = sorted([("Pivot", P), ("IB high", IH)] + [(nm, L[nm]) for nm in ("SMP", "T1", "T2", "T3", "T4", "T5", "T6") if L.get(nm) is not None], key=lambda x: x[1])
    # extend the ladder above the top target so a big run keeps ratcheting the stop up (retain profit on a reversal)
    _hh = [v for v in (c.get("h") or []) if v is not None]
    if _hh:
        _maxH = max(_hh)
        _top = LAD[-1][1] if LAD else P
        _step = (L["T6"] - L["T5"]) if (L.get("T6") is not None and L.get("T5") is not None and L["T6"] > L["T5"]) else max(0.5, (IH - (IL if IL is not None else _top * 0.98)) * 0.3)
        if _step > 0:
            _ex, _lab = _top + _step, 7
            while _ex <= _maxH + _step and _lab < 60:
                LAD.append(("T%d" % _lab, round(_ex, 2)))
                _ex += _step
                _lab += 1
    trig = max(P, IH)
    buf = (IH - IL) * 0.15 if (IL is not None and IH > IL) else max(0.5, trig * 0.0025)
    trig2 = trig + buf
    maxl = 2
    T, H, Lw, C = c.get("t") or [], c.get("h") or [], c.get("l") or [], c.get("c") or []
    n = min(len(T), len(H), len(Lw), len(C))
    trades, cur, consec = [], None, 0
    for i in range(1, n):
        t, h, l, cl, pc = T[i], H[i], Lw[i], C[i], C[i - 1]
        if cl is None or h is None or l is None or pc is None:
            continue
        if cur:
            if h > cur["hi"]:
                cur["hi"] = h
            for k in range(len(LAD) - 1, -1, -1):
                if cl >= LAD[k][1]:
                    if LAD[k][1] > cur["stop"]:
                        cur["stop"], cur["stopName"] = LAD[k][1], LAD[k][0]
                    break
            _f50 = (cur["entry"] + cur["hi"]) / 2.0
            if cur["hi"] >= cur["entry"] * 1.15 and _f50 > cur["stop"]:
                cur["stop"], cur["stopName"] = _f50, "50% lock"
            _sb = round(cur["stop"] * (1 - 0.005), 2)  # 0.5% stop breathing room (mirrors SMPsb in smp.js)
            if cl < _sb:
                cur["exit"], cur["xt"] = _sb, t
                consec = consec + 1 if cur["exit"] < cur["entry"] else 0
                trades.append(cur)
                cur = None
                continue
            if t >= close_t:
                cur["exit"], cur["xt"] = cl, t
                consec = consec + 1 if cur["exit"] < cur["entry"] else 0
                trades.append(cur)
                cur = None
                continue
            continue
        if t < ib_end or t > last_entry or consec >= maxl:
            continue
        if pc < trig2 and cl >= trig2:
            cur = {"t": t, "entry": round(cl, 2), "hi": h, "stop": round(P, 2), "stopName": "Pivot"}
    if cur:
        cur["open"] = True
        trades.append(cur)
    return trades


def lkh_alerts(out, now):
    """Telegram when the LKH strategy enters or exits on the ATM Call / Put of the watched contracts (paper info only)."""
    import notify
    hm = now.strftime("%H:%M")
    if now.weekday() > 4:
        return
    st = out.setdefault("lkhal", {})
    day = now.strftime("%Y-%m-%d")
    if st.get("d") != day:
        st.clear()
        st["d"] = day
    mn = lambda a: int(a[:2]) * 60 + int(a[3:5])
    recent = lambda t: 0 <= (mn(hm) - mn(t)) <= 8
    fm = lambda v: "{:,.2f}".format(v).rstrip("0").rstrip(".")
    nm_of = lambda k: {"NIFTY": "Nifty", "SENSEX": "Sensex", "GOLDM": "Gold mini", "SILVERM": "Silver mini", "GOLD": "Gold", "SILVER": "Silver"}.get(k, k)
    for key in LKH_WATCH:
        m = (out.get("meta") or {}).get(key) or {}
        atm = m.get("atm")
        if not atm:
            continue
        mkt = "MCX" if key in ("GOLD", "GOLDM", "SILVER", "SILVERM") else "NSE"
        if mkt == "NSE" and not ("09:20" <= hm <= "15:30"):
            continue
        if mkt == "MCX" and not ("09:05" <= hm <= "23:35"):
            continue
        for t in ("CE", "PE"):
            name = "%s|%s|%s" % (key, t, atm)
            L = (out.get("lv") or {}).get(name)
            c = (out.get("c5") or {}).get(name) or (out.get("c") or {}).get(name)
            if not L or not L.get("A") or not c or len(c.get("c") or []) < 3:
                continue
            trades = lkh_trades(c, L, mkt)
            if not trades:
                continue
            s0 = st.setdefault(name, {})
            last = trades[-1]
            etag = last["t"]
            if s0.get("ein") != etag:
                if recent(last["t"]):
                    dirn = "market UP \u2191 (Call buy)" if t == "CE" else "market DOWN \u2193 (Put buy)"
                    nxt = next((x for x in ("T1", "T2", "T3") if L.get(x) and L[x] > last["entry"]), None)
                    notify.send("\U0001F7E2 LKH ENTRY \u00b7 %s %s %s\nBuy @ %s \u2014 %s\nStop %s%s\n(paper info only, nothing ordered)" % (
                        nm_of(key), fm(atm), t, fm(last["entry"]), dirn, fm(last["stop"]),
                        " \u00b7 next " + nxt + " " + fm(L[nxt]) if nxt else ""), owner_only=True)
                s0["ein"] = etag
            closed = [g for g in trades if g.get("xt")]
            if closed:
                lc = closed[-1]
                xtag = lc["t"] + ">" + lc["xt"]
                if s0.get("eout") != xtag:
                    if recent(lc["xt"]):
                        pts = lc["exit"] - lc["entry"]
                        notify.send("\U0001F534 LKH EXIT \u00b7 %s %s %s\nExited @ %s (entered %s @ %s), %s%s pts\n(paper info only)" % (
                            nm_of(key), fm(atm), t, fm(lc["exit"]), lc["t"], fm(lc["entry"]),
                            "+" if pts >= 0 else "", fm(pts)), owner_only=True)
                    s0["eout"] = xtag


def c5_refresh(out, key, series, hdr, now, last=False):
    """5-minute candles of each option series (for SMPS, the AK-style trades), fetched again only after a new 5-minute candle
    has completed (or once, for a closed day). series: [(name, fyers symbol)]."""
    c5, at = out.setdefault("c5", {}), out.setdefault("c5at", {})
    stamp = now.strftime("%Y-%m-%d ") + "%02d:%02d" % (now.hour, now.minute - now.minute % 5)
    if at.get(key) == stamp or (last and at.get(key, "").startswith("last")):
        return
    new = {}
    for name, sym in series:
        try:
            x = opt_candles(sym, hdr, now, "5", last=last)
            if x:
                new[name] = x
        except Exception as e:
            print("WARNING: 5-minute candles", name, type(e).__name__)
    if new:
        for k0 in [k0 for k0 in c5 if k0.startswith(key + "|")]:
            del c5[k0]
        c5.update(new)
        at[key] = ("last " if last else "") + stamp


def token_alert(out, now, app_id, token):
    """Once a day, during market hours, if the Fyers token keeps getting rejected (so charts/alerts can't update),
       Telegram the owner so they can refresh it. Sent to TELEGRAM_CHAT_ID only (the owner)."""
    import notify
    hm = now.strftime("%H:%M")
    if now.weekday() > 4 or not (("09:15" <= hm <= "15:30") or ("09:00" <= hm <= "23:30")):
        return
    st = out.setdefault("tokal", {})
    day = now.strftime("%Y-%m-%d")
    if st.get("d") != day:
        st.clear()
        st["d"] = day
    if st.get("sent"):
        return
    sym = next((cfg["fy_index"] for cfg in O.INDICES.values()), None)
    if not sym:
        return
    err = None
    try:
        lp = O.fy_quotes([sym], app_id, token).get(sym, {}).get("lp")
        if lp is not None:
            st["fail"] = 0      # token is working
            return
        err = "no quote returned"
    except RuntimeError as e:   # fy_quotes raises when Fyers rejects the request (e.g. expired token)
        err = str(e)[:160]
    except Exception:
        return                  # network / transient: do not count as a token failure
    st["fail"] = st.get("fail", 0) + 1
    if st["fail"] >= 3:         # ~3 rounds (a couple of minutes) of no authenticated data
        notify.send(
            "\U0001F514 Fyers token looks expired \u2014 today's live charts and alerts are not updating.\n"
            "Fix: run fyers_token.py, paste the new token into the GitHub secret FYERS_TOKEN, then re-start the morning scans.\n"
            "(" + (err or "") + ")", owner_only=True)
        st["sent"] = True


def depth_alert(out, now, hdr):
    """Telegram alert when an ATM Call or Put order book is >=70% one-sided (Nifty / Sensex), reading total pending
    buy vs sell quantity. Fires when it flips into strong, then every 30 minutes while it stays strong, and resets
    when it falls back. Broadcasts to all recipients. Display info only; nothing is ordered."""
    import notify
    import requests
    hm = now.strftime("%H:%M")
    if not (now.weekday() < 5 and "09:15" <= hm <= "15:30"):
        return
    st = out.setdefault("depthal", {})
    for key, nm in (("NIFTY", "Nifty"), ("SENSEX", "Sensex")):
        atm = ((out.get("meta") or {}).get(key) or {}).get("atm")
        if not atm:
            continue
        for t, tn in (("CE", "CALL"), ("PE", "PUT")):
            sym = (out.get("sym") or {}).get(f"{key}|{t}|{atm}")
            if not sym:
                continue
            try:
                j = requests.get("https://api-t1.fyers.in/data/depth", headers=hdr, timeout=15,
                                 params={"symbol": sym, "ohlcv_flag": "1"}).json()
                q = ((j.get("d") or {}).get(sym)) or {}
                b, s = float(q.get("totalbuyqty") or 0), float(q.get("totalsellqty") or 0)
                ltp = q.get("ltp")
            except Exception as e:
                print(f"NOTE: depth alert {sym}: {str(e)[:70]}")
                continue
            tot = b + s
            if tot <= 0:
                continue
            bp = round(b / tot * 100)
            side = "Buyers" if bp >= 70 else "Sellers" if bp <= 30 else None
            sk = f"{key}|{t}"
            prev = st.get(sk)
            if not side:
                if prev:
                    st[sk] = None
                continue
            fire = not prev or prev.get("side") != side
            if not fire:
                try:
                    fire = (now - datetime.fromisoformat(prev["t"])).total_seconds() >= 1800
                except Exception:
                    fire = True
            if fire:
                pct = bp if side == "Buyers" else 100 - bp
                arrow = "UP \u2191" if side == "Buyers" else "DOWN \u2193"
                notify.send("\U0001F4CA Depth \u00b7 %s %s %s\n%s %d%% of the book \u2014 premium pressure %s%s\n(live snapshot, paper info only)" % (
                    nm, atm, tn, side, pct, arrow, ("\nLTP %s" % ltp) if ltp is not None else ""))
                st[sk] = {"side": side, "t": now.isoformat(timespec="seconds")}


def option_charts(path, app_id, token, now, items):
    """Option charts for the strike dropdowns: Nifty and Sensex, 15 strikes at 100-point steps around the money, Calls and
    Puts (nearest expiry); MCX Gold and Silver, ATM ± 5 strikes, both Calls and Puts, on their strike grid. Refreshed with the live charts (about every minute)."""
    hdr = {"Authorization": f"{app_id}:{token}"}
    out = {"asof": now.isoformat(timespec="seconds"), "meta": {}, "c": {}}
    try:      # keep the last charts of a market that is closed now (e.g. Nifty / Sensex in the evening)
        old = json.load(open(path))
        # always keep the last charts (and their levels) of each market until that market's first refresh of the new day,
        # so yesterday's option chart stays on screen before the open and over the weekend (19 Dec 2026)
        out["meta"], out["c"] = old.get("meta") or {}, old.get("c") or {}
        out["sw"], out["lv"] = old.get("sw") or {}, old.get("lv") or {}
        out["c5"], out["c5at"] = old.get("c5") or {}, old.get("c5at") or {}
        out["sym"] = old.get("sym") or {}      # Fyers symbol for each strike key (for the live-depth panel)
        out["depthal"] = old.get("depthal") or {}      # depth-alert state per ATM Call/Put (Telegram)
        if str(old.get("asof", ""))[:10] == now.strftime("%Y-%m-%d"):
            out["smpal"] = old.get("smpal") or {}
            out["lkhal"] = old.get("lkhal") or {}
        for k0, m0 in out["meta"].items():
            m0.setdefault("day", str(old.get("asof", ""))[:10])
    except Exception:
        pass
    hm = now.strftime("%H:%M")
    nse_open = now.weekday() < 5 and "09:10" <= hm <= "15:40"
    mcx_open = now.weekday() < 5 and "08:55" <= hm <= "23:59"
    has5 = lambda k: any(x.startswith(k + "|") for x in (out.get("c5") or {}))
    today = now.strftime("%Y-%m-%d")
    stale = lambda k: (out["meta"].get(k) or {}).get("day", "") < today      # carried-over chart is from a previous day -> roll the expiry + Peak/Base pre-market (23 Dec 2026)
    nse_fill = (not nse_open) and any(k not in out["meta"] or not has5(k) or stale(k) for k in O.INDICES)     # no chart, no 5-minute candles, or a stale day: fill from the last trading day of the current expiry
    if nse_open or nse_fill:
        for key, cfg in O.INDICES.items():
            if nse_fill and key in out["meta"] and has5(key) and not stale(key):
                continue
            try:
                rows, exps = O.fy_chain(cfg["fy_index"], app_id, token, count=25)
                spot = O.fy_quotes([cfg["fy_index"]], app_id, token).get(cfg["fy_index"], {}).get("lp")
                if not rows or not spot:
                    continue
                atm = int(round(float(spot) / 100.0) * 100)
                strikes = [atm + 100 * i for i in range(-10, 11)]      # 21 strikes: ATM and 10 on each side (30 Dec 2026, to match the live-depth picker)
                sym = {(r["type"], int(r["strike"])): r["symbol"] for r in rows if r.get("symbol")}
                got, newc = [], {}
                for k in strikes:
                    for t in ("CE", "PE"):
                        if (t, k) in sym:
                            cd3 = opt_candles(sym[(t, k)], hdr, now, last=nse_fill)
                            if cd3:
                                newc[f"{key}|{t}|{k}"] = cd3
                                got.append(k)
                if not newc:
                    continue          # nothing for today yet (before the open): keep the last day's charts on screen
                for k0 in [k0 for k0 in out["c"] if k0.startswith(key + "|")]:
                    del out["c"][k0]
                out["c"].update(newc)
                out.setdefault("sym", {})
                for k0 in [k0 for k0 in out["sym"] if k0.startswith(key + "|")]:
                    del out["sym"][k0]
                for k in [atm + 100 * i for i in range(-10, 11)]:      # publish ATM ± 10 strike symbols for the live-depth picker (not only the charted strikes)
                    for t in ("CE", "PE"):
                        if (t, k) in sym:
                            out["sym"][f"{key}|{t}|{k}"] = sym[(t, k)]
                out["meta"][key] = {"atm": atm, "strikes": sorted(set(got)), "spot": round(float(spot), 2), "expiry": exps[0] if exps else None,
                                    "day": (next(iter(newc.values())).get("d") if nse_fill else None) or now.strftime("%Y-%m-%d")}
                ref = now
                if nse_fill:      # the levels the filled day used come from the day before it
                    from datetime import datetime as _dt
                    ref = _dt.fromisoformat(out["meta"][key]["day"] + "T15:30:00").replace(tzinfo=now.tzinfo)
                swing_levels(out, key, cfg["fy_index"], [(f"{key}|{t}|{k}", sym[(t, k)]) for k in strikes for t in ("CE", "PE") if (t, k) in sym], hdr, ref)
                c5_refresh(out, key, [(f"{key}|{t}|{k}", sym[(t, k)]) for k in strikes for t in ("CE", "PE") if (t, k) in sym], hdr, now, last=nse_fill)
            except Exception as e:
                print(f"WARNING: option charts for {key}: {type(e).__name__}: {str(e)[:100]}")
    if mcx_open:
        try:
            opt = json.load(open(os.environ.get("COMJSON", "/tmp/commodities.json"))).get("opt") or {}
        except Exception:
            opt = {}
        for key in ("GOLD", "GOLDM", "SILVER", "SILVERM"):
            o = opt.get(key) or {}
            try:
                r0 = ((o.get("rows") or {}).get("CE") or [None])[0]
                grid, ref = o.get("grid"), o.get("ref")
                if not (r0 and r0.get("symbol") and grid and ref):
                    continue
                pre = r0["symbol"][: -len(str(int(r0["strike"]))) - 2]          # e.g. MCX:GOLD26DEC
                atm = int(round(float(ref) / grid) * grid)
                g = int(grid)
                # ATM ± 5 strikes (11 in all), each carrying both Call and Put, on the contract's strike grid (22 Dec 2026)
                strikes = [atm + g * i for i in range(-5, 6)]
                pairs = [(t, k) for k in strikes for t in ("CE", "PE")]
                got, newc = [], {}
                for t, k in pairs:
                    cd3 = opt_candles(f"{pre}{k}{t}", hdr, now)
                    if cd3:
                        newc[f"{key}|{t}|{k}"] = cd3
                        got.append(k)
                if not newc:
                    continue
                for k0 in [k0 for k0 in out["c"] if k0.startswith(key + "|")]:
                    del out["c"][k0]
                out["c"].update(newc)
                out.setdefault("sym", {})
                for k0 in [k0 for k0 in out["sym"] if k0.startswith(key + "|")]:
                    del out["sym"][k0]
                for k in [atm + g * i for i in range(-10, 11)]:      # ATM ± 10 strike symbols for the live-depth picker
                    for t in ("CE", "PE"):
                        out["sym"][f"{key}|{t}|{k}"] = f"{pre}{k}{t}"
                out["meta"][key] = {"atm": atm, "strikes": sorted(set(got)), "spot": ref, "expiry": o.get("expiry"), "day": now.strftime("%Y-%m-%d")}
                if o.get("fut"):
                    swing_levels(out, key, o["fut"], [(f"{key}|{t}|{k}", f"{pre}{k}{t}") for t, k in pairs], hdr, now, "MCX")
                c5_refresh(out, key, [(f"{key}|{t}|{k}", f"{pre}{k}{t}") for t, k in pairs], hdr, now)
            except Exception as e:
                print(f"WARNING: option charts for {key}: {type(e).__name__}: {str(e)[:100]}")
    try:
        premarket_levels(out, now)
    except Exception as e:
        print("WARNING: premarket levels:", type(e).__name__, str(e)[:100])
    try:
        token_alert(out, now, app_id, token)
        smp_alerts(out, now)
        lkh_alerts(out, now)
        depth_alert(out, now, hdr)
    except Exception as e:
        print("WARNING: SMP line alerts:", type(e).__name__, str(e)[:100])
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("option charts:", len(out["c"]), "series")


if __name__ == "__main__":
    main()
