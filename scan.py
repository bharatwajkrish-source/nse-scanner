#!/usr/bin/env python3
"""
NSE gainer scanner: finds stocks with big 1-day and/or 1-week gains.

Setup:   pip install yfinance pandas requests
Run:     python nse_scanner.py
         python nse_scanner.py --day 10 --week 15 --mode and --min-volume 100000
Options: --mode  or | and | day | week   (default: or)
         --out   results.csv             (default: gainers.csv)
         --symbols my_list.txt           (one NSE symbol per line; skips downloading the NSE list)
"""
import argparse
import io
import json
import sys
from datetime import datetime, timezone

import pandas as pd
import requests
import yfinance as yf

NSE_LIST_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
WEEK_DAYS = 5  # trading days back for "week" gain
CHUNK = 200


def load_symbols(path=None):
    if path:
        with open(path) as f:
            return sorted({l.strip().upper() for l in f if l.strip()})
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(NSE_LIST_URL, headers=headers, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip() for c in df.columns]
    df = df[df["SERIES"].str.strip() == "EQ"]
    return sorted(df["SYMBOL"].str.strip().unique())


def fetch_chunk(symbols):
    tickers = [s + ".NS" for s in symbols]
    data = yf.download(
        tickers, period="1mo", interval="1d", group_by="ticker",
        auto_adjust=False, threads=True, progress=False,
    )
    out = []
    for s, t in zip(symbols, tickers):
        try:
            d = data[t] if len(tickers) > 1 else data
            close = d["Close"].dropna()
            if len(close) < WEEK_DAYS + 1:
                continue
            last, prev, wk = close.iloc[-1], close.iloc[-2], close.iloc[-1 - WEEK_DAYS]
            vol = d["Volume"].dropna().iloc[-1] if len(d["Volume"].dropna()) else 0
            out.append({
                "symbol": s,
                "close": round(float(last), 2),
                "day_%": round((last / prev - 1) * 100, 2),
                "week_%": round((last / wk - 1) * 100, 2),
                "volume": int(vol),
                "date": close.index[-1].date().isoformat(),
            })
        except Exception:
            continue
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=float, default=10, help="min 1-day gain %%")
    ap.add_argument("--week", type=float, default=10, help="min 1-week gain %%")
    ap.add_argument("--mode", choices=["or", "and", "day", "week"], default="or")
    ap.add_argument("--min-volume", type=int, default=0)
    ap.add_argument("--out", default="gainers.csv")
    ap.add_argument("--symbols", default=None)
    ap.add_argument("--json", default=None, help="write ALL rows to this JSON file (for the web app)")
    a = ap.parse_args()

    try:
        symbols = load_symbols(a.symbols)
    except Exception as e:
        sys.exit(f"Could not get NSE symbol list ({e}). Use --symbols my_list.txt instead.")
    print(f"Scanning {len(symbols)} NSE stocks...")

    rows = []
    for i in range(0, len(symbols), CHUNK):
        rows += fetch_chunk(symbols[i:i + CHUNK])
        print(f"  {min(i + CHUNK, len(symbols))}/{len(symbols)}", end="\r")
    print()

    df = pd.DataFrame(rows)
    if df.empty:
        sys.exit("No data returned. Check your internet connection.")

    if a.json:
        with open(a.json, "w") as f:
            json.dump({"updated": datetime.now(timezone.utc).isoformat(), "rows": df.to_dict("records")}, f)
        print(f"Wrote {len(df)} rows to {a.json}")

    d_ok, w_ok = df["day_%"] >= a.day, df["week_%"] >= a.week
    mask = {"or": d_ok | w_ok, "and": d_ok & w_ok, "day": d_ok, "week": w_ok}[a.mode]
    res = df[mask & (df["volume"] >= a.min_volume)]
    res = res.sort_values("day_%" if a.mode == "day" else "week_%" if a.mode == "week" else "day_%",
                          ascending=False)

    if res.empty:
        print("No stocks matched.")
    else:
        print(res.to_string(index=False))
        res.to_csv(a.out, index=False)
        print(f"\n{len(res)} match(es) saved to {a.out}")


if __name__ == "__main__":
    main()
