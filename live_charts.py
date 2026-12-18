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


def opt_candles(sym, hdr, now, res="3"):
    """Today's 3-minute candles of one option (the last one still forming), with volume."""
    import requests
    import pandas as pd
    j = requests.get("https://api-t1.fyers.in/data/history", headers=hdr, timeout=20, params={
        "symbol": sym, "resolution": res, "date_format": "1", "cont_flag": "1",
        "range_from": now.strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")}).json()
    c = j.get("candles") or []
    if j.get("s") != "ok" or not c:
        return None
    t = pd.to_datetime([x[0] for x in c], unit="s", utc=True).tz_convert("Asia/Kolkata")
    return {"t": [x.strftime("%H:%M") for x in t], "o": [round(float(x[1]), 2) for x in c], "h": [round(float(x[2]), 2) for x in c],
            "l": [round(float(x[3]), 2) for x in c], "c": [round(float(x[4]), 2) for x in c], "v": [int(x[5] or 0) for x in c]}


SW_PIV = 3         # a swing high / low on 5-minute candles must stand above / below 3 candles (15 minutes) on each side
LV_K = {"DSMP": 0.5, "T1": 0.236, "T2": 0.382, "T3": 0.618, "T4": 1.0, "T5": 1.618}   # DSMP = B + 0.5 x (A - B); SMP = A; Tn = A + k x (A - B)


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


def swing_levels(out, key, und_sym, series, hdr, now):
    """A / B from the previous day's swing high and swing low of the underlying (index or futures), then for every option series
    A = its higher price and B = its lower price at those two moments. Computed once a day; new strikes are added as they appear."""
    day = now.strftime("%Y-%m-%d")
    sw = (out.setdefault("sw", {})).get(key)
    if not sw or sw.get("today") != day or sw.get("v") != 3:
        d, u = prev_candles(und_sym, hdr, now, "5")
        if not u or len(u["t"]) < 10:
            return
        # swing = a pivot: a candle whose high (low) is the highest (lowest) of SW_PIV candles on each side, so a last-minute
        # spike at the close is not taken (18 Dec 2026). A = the last swing high, B = the last swing low of the previous day.
        h_, l_, n = u["h"], u["l"], len(u["t"])
        P = SW_PIV
        hs = [i for i in range(P, n - P) if h_[i] == max(h_[i - P:i + P + 1])]
        ls = [i for i in range(P, n - P) if l_[i] == min(l_[i - P:i + P + 1])]
        if not hs or not ls:
            return
        ih, il = hs[-1], ls[-1]
        sw = {"today": day, "v": 3, "d": d, "tA": u["t"][ih], "tB": u["t"][il], "hi": round(h_[ih], 2), "lo": round(l_[il], 2)}
        out["sw"][key] = sw
        for k0 in [k0 for k0 in out.setdefault("lv", {}) if k0.startswith(key + "|")]:
            del out["lv"][k0]
    lv = out.setdefault("lv", {})
    for name, sym in series:
        if name in lv:
            continue
        try:
            d, o = prev_candles(sym, hdr, now, "5")
            if not o or d != sw["d"]:
                lv[name] = None
                continue
            def at(t, arr):
                return arr[o["t"].index(t)] if t in o["t"] else None
            ha, la, hb, lb = at(sw["tA"], o["h"]), at(sw["tA"], o["l"]), at(sw["tB"], o["h"]), at(sw["tB"], o["l"])
            hs = [x for x in (ha, hb) if x is not None]
            ls = [x for x in (la, lb) if x is not None]
            if not hs or not ls:
                lv[name] = None
                continue
            A, B = max(hs), min(ls)
            R = A - B
            if R <= 0:
                lv[name] = None
                continue
            row = {"A": round(A, 2), "B": round(B, 2), "SMP": round(A, 2), "DSMP": round(B + LV_K["DSMP"] * R, 2)}
            for t in ("T1", "T2", "T3", "T4", "T5"):
                row[t] = round(A + LV_K[t] * R, 2)
            lv[name] = row
        except Exception as e:
            print("WARNING: swing levels", name, type(e).__name__)


def option_charts(path, app_id, token, now, items):
    """Option charts for the strike dropdowns: Nifty and Sensex, 15 strikes at 100-point steps around the money, Calls and
    Puts (nearest expiry); MCX Gold and Silver, 10 strikes on their own strike grid. Refreshed with the live charts (about every minute)."""
    hdr = {"Authorization": f"{app_id}:{token}"}
    out = {"asof": now.isoformat(timespec="seconds"), "meta": {}, "c": {}}
    try:      # keep the last charts of a market that is closed now (e.g. Nifty / Sensex in the evening)
        old = json.load(open(path))
        if str(old.get("asof", ""))[:10] == now.strftime("%Y-%m-%d"):
            out["meta"], out["c"] = old.get("meta") or {}, old.get("c") or {}
            out["sw"], out["lv"] = old.get("sw") or {}, old.get("lv") or {}
    except Exception:
        pass
    hm = now.strftime("%H:%M")
    nse_open = now.weekday() < 5 and "09:10" <= hm <= "15:40"
    mcx_open = now.weekday() < 5 and "08:55" <= hm <= "23:59"
    if nse_open:
        for key, cfg in O.INDICES.items():
            try:
                rows, exps = O.fy_chain(cfg["fy_index"], app_id, token, count=20)
                for k0 in [k0 for k0 in out["c"] if k0.startswith(key + "|")]:
                    del out["c"][k0]
                spot = O.fy_quotes([cfg["fy_index"]], app_id, token).get(cfg["fy_index"], {}).get("lp")
                if not rows or not spot:
                    continue
                atm = int(round(float(spot) / 100.0) * 100)
                strikes = [atm + 100 * i for i in range(-7, 8)]      # 15 strikes: ATM and 7 on each side (16 Dec 2026)
                sym = {(r["type"], int(r["strike"])): r["symbol"] for r in rows if r.get("symbol")}
                got = []
                for k in strikes:
                    for t in ("CE", "PE"):
                        if (t, k) in sym:
                            cd3 = opt_candles(sym[(t, k)], hdr, now)
                            if cd3:
                                out["c"][f"{key}|{t}|{k}"] = cd3
                                got.append(k)
                out["meta"][key] = {"atm": atm, "strikes": sorted(set(got)), "spot": round(float(spot), 2), "expiry": exps[0] if exps else None}
                swing_levels(out, key, cfg["fy_index"], [(f"{key}|{t}|{k}", sym[(t, k)]) for k in strikes for t in ("CE", "PE") if (t, k) in sym], hdr, now)
            except Exception as e:
                print(f"WARNING: option charts for {key}: {type(e).__name__}: {str(e)[:100]}")
    if mcx_open:
        try:
            opt = json.load(open(os.environ.get("COMJSON", "/tmp/commodities.json"))).get("opt") or {}
        except Exception:
            opt = {}
        for key in ("GOLD", "SILVER"):
            o = opt.get(key) or {}
            try:
                r0 = ((o.get("rows") or {}).get("CE") or [None])[0]
                grid, ref = o.get("grid"), o.get("ref")
                if not (r0 and r0.get("symbol") and grid and ref):
                    continue
                pre = r0["symbol"][: -len(str(int(r0["strike"]))) - 2]          # e.g. MCX:GOLD26DEC
                for k0 in [k0 for k0 in out["c"] if k0.startswith(key + "|")]:
                    del out["c"][k0]
                atm = int(round(float(ref) / grid) * grid)
                strikes = [atm + int(grid) * i for i in range(-5, 5)]
                got = []
                for k in strikes:
                    for t in ("CE", "PE"):
                        cd3 = opt_candles(f"{pre}{k}{t}", hdr, now)
                        if cd3:
                            out["c"][f"{key}|{t}|{k}"] = cd3
                            got.append(k)
                out["meta"][key] = {"atm": atm, "strikes": sorted(set(got)), "spot": ref, "expiry": o.get("expiry")}
                if o.get("fut"):
                    swing_levels(out, key, o["fut"], [(f"{key}|{t}|{k}", f"{pre}{k}{t}") for k in strikes for t in ("CE", "PE")], hdr, now)
            except Exception as e:
                print(f"WARNING: option charts for {key}: {type(e).__name__}: {str(e)[:100]}")
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("option charts:", len(out["c"]), "series")


if __name__ == "__main__":
    main()
