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
    print("live charts:", ", ".join(f"{k} {len(v['t'])}" for k, v in out["candles"].items()) or "none")


if __name__ == "__main__":
    main()
