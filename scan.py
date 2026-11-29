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
# trading days back for each period
PERIODS = {"week_%": 5, "month_%": 21, "m3_%": 63, "m6_%": 126, "year_%": 250}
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


FO_URL = "https://archives.nseindia.com/content/fo/fo_mktlots.csv"


def parse_fo(text):
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if "SYMBOL" in l.upper())
    df = pd.read_csv(io.StringIO("\n".join(lines[i:])))
    col = next(c for c in df.columns if "SYMBOL" in c.upper())
    return {str(x).strip().upper() for x in df[col].dropna()}


def load_fo(path=None):
    """Set of F&O stock symbols, or None if it can't be loaded."""
    try:
        if path:
            with open(path) as f:
                return {l.strip().upper() for l in f if l.strip()}
        r = requests.get(FO_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        r.raise_for_status()
        return parse_fo(r.text)
    except Exception as e:
        print(f"WARNING: could not load F&O list ({e}); F&O filter will be unavailable.")
        return None


def intraday_flow(symbols):
    """Order-flow PROXIES from the latest session's 5-minute candles (not true bid/ask data).
    Returns {symbol: {vwap_%, delta_%, clv, orb, flow}}."""
    import yfinance as yf
    out = {}
    for i in range(0, len(symbols), 50):
        part = symbols[i:i + 50]
        tickers = [s + ".NS" for s in part]
        try:
            data = yf.download(tickers, period="5d", interval="5m", group_by="ticker",
                               auto_adjust=False, threads=True, progress=False)
        except Exception:
            continue
        for s, t in zip(part, tickers):
            try:
                d = (data[t] if len(tickers) > 1 else data).dropna(subset=["Close"])
                day = d[d.index.date == d.index[-1].date()]
                if len(day) < 3:
                    continue
                h, l, c, v = day["High"], day["Low"], day["Close"], day["Volume"]
                tot = float(v.sum())
                if tot <= 0:
                    continue
                vwap = float((((h + l + c) / 3) * v).sum() / tot)
                buy = (v * ((c - l) / (h - l).replace(0, float("nan")))).fillna(v * 0.5)
                delta = float((2 * buy - v).sum() / tot * 100)   # est. (buy - sell) / total volume
                last, hi, lo = float(c.iloc[-1]), float(h.max()), float(l.min())
                flow = ("Buying" if delta > 10 and last > vwap
                        else "Selling" if delta < -10 and last < vwap else "Mixed")
                out[s] = {"vwap_%": round((last / vwap - 1) * 100, 2), "delta_%": round(delta, 1),
                          "clv": round((last - lo) / (hi - lo), 2) if hi > lo else 0.5,
                          "orb": bool(last > float(h.iloc[:3].max())), "flow": flow}
            except Exception:
                continue
    return out


def fetch_chunk(symbols):
    tickers = [s + ".NS" for s in symbols]
    data = yf.download(
        tickers, period="14mo", interval="1d", group_by="ticker",
        auto_adjust=False, threads=True, progress=False,
    )
    out = []
    hist = {}
    for s, t in zip(symbols, tickers):
        try:
            d = data[t] if len(tickers) > 1 else data
            close = d["Close"].dropna()
            if len(close) < 6:
                continue
            hist[s] = d["Close"]
            last = close.iloc[-1]
            vol = d["Volume"].dropna()
            row = {
                "symbol": s,
                "close": round(float(last), 2),
                "day_%": round((last / close.iloc[-2] - 1) * 100, 2),
            }
            for key, n in PERIODS.items():
                row[key] = round((last / close.iloc[-1 - n] - 1) * 100, 2) if len(close) > n else None
            row["volume"] = int(vol.iloc[-1]) if len(vol) else 0
            row["avgvol20"] = float(vol.iloc[-21:-1].mean()) if len(vol) > 21 else None
            row["date"] = close.index[-1].date().isoformat()
            out.append(row)
        except Exception:
            continue
    return out, hist


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=float, default=10, help="min 1-day gain %%")
    ap.add_argument("--week", type=float, default=10, help="min 1-week gain %%")
    ap.add_argument("--mode", choices=["or", "and", "day", "week"], default="or")
    ap.add_argument("--min-volume", type=int, default=0)
    ap.add_argument("--out", default="gainers.csv")
    ap.add_argument("--symbols", default=None)
    ap.add_argument("--history", default=None, help="write day-by-day closes (last ~1 year) to this JSON file")
    ap.add_argument("--fo-file", default=None, help="text file of F&O symbols (one per line) if NSE download fails")
    ap.add_argument("--json", default=None, help="write ALL rows to this JSON file (for the web app)")
    a = ap.parse_args()

    try:
        symbols = load_symbols(a.symbols)
    except Exception as e:
        sys.exit(f"Could not get NSE symbol list ({e}). Use --symbols my_list.txt instead.")
    print(f"Scanning {len(symbols)} NSE stocks...")

    rows, hist = [], {}
    for i in range(0, len(symbols), CHUNK):
        r, h = fetch_chunk(symbols[i:i + CHUNK])
        rows += r
        hist.update(h)
        print(f"  {min(i + CHUNK, len(symbols))}/{len(symbols)}", end="\r")
    print()

    df = pd.DataFrame(rows)
    if df.empty:
        sys.exit("No data returned. Check your internet connection.")

    fo = load_fo(a.fo_file)
    df["fo"] = [s in fo for s in df["symbol"]] if fo else None
    if fo:
        print(f"{int(df['fo'].sum())} F&O stocks, {int((~df['fo']).sum())} non-F&O")

    df["rvol"] = (df["volume"] / pd.to_numeric(df["avgvol20"], errors="coerce")).replace(
        [float("inf")], float("nan")).round(2)
    df = df.drop(columns=["avgvol20"])
    try:
        cand = df[df["day_%"] >= 3]
        if fo:
            cand = cand[cand["fo"] == False]  # noqa: E712
        cand = cand.sort_values("day_%", ascending=False).head(80)
        print(f"Fetching 5-minute data for {len(cand)} candidates (order-flow proxies)...")
        fl = intraday_flow(list(cand["symbol"]))
    except Exception as e:
        print(f"WARNING: order-flow step skipped ({e})")
        fl = {}
    for col in ("vwap_%", "delta_%", "clv", "orb", "flow"):
        df[col] = df["symbol"].map(lambda s, c=col: fl.get(s, {}).get(c))

    if a.json:
        with open(a.json, "w") as f:
            json.dump({"updated": datetime.now(timezone.utc).isoformat(), "rows": df.astype(object).where(df.notna(), None).to_dict("records")}, f)
        print(f"Wrote {len(df)} rows to {a.json}")

    if a.history and hist:
        H = pd.DataFrame(hist).sort_index().tail(251).round(2)
        H = H.astype(object).where(H.notna(), None)
        with open(a.history, "w") as f:
            json.dump({"dates": [d.date().isoformat() for d in H.index],
                       "closes": {c: H[c].tolist() for c in H.columns}}, f, separators=(",", ":"))
        print(f"Wrote history for {H.shape[1]} stocks to {a.history}")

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
