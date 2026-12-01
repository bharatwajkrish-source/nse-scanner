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
import os
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import yfinance as yf

NSE_LIST_URLS = ["https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
                 "https://archives.nseindia.com/content/equities/EQUITY_L.csv"]
FO_URLS = ["https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv",
           "https://archives.nseindia.com/content/fo/fo_mktlots.csv"]
LOCAL_FO_FILES = ["fo_mktlots.csv", "fo.txt"]   # optional fallback files placed next to the script
HDR = {"User-Agent": "Mozilla/5.0"}
# trading days back for each period
PERIODS = {"week_%": 5, "month_%": 21, "m3_%": 63, "m6_%": 126, "year_%": 250}
CHUNK = 200


def load_symbols(path=None):
    if path:
        return sorted({l.strip().upper() for l in open(path) if l.strip()})
    last = None
    for url in NSE_LIST_URLS:
        try:
            r = requests.get(url, headers=HDR, timeout=30)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            df.columns = [c.strip() for c in df.columns]
            df = df[df["SERIES"].str.strip() == "EQ"]
            if len(df) > 500:
                return sorted(df["SYMBOL"].str.strip().unique())
        except Exception as e:
            last = e
    raise RuntimeError(f"NSE symbol list unavailable ({last})")


def parse_fo(text):
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if "SYMBOL" in l.upper())
    df = pd.read_csv(io.StringIO("\n".join(lines[i:])))
    col = next(c for c in df.columns if "SYMBOL" in c.upper())
    syms = {str(x).strip().upper() for x in df[col].dropna()}
    if len(syms) < 50:
        raise ValueError("F&O list looks wrong")
    return syms


def _fo_from_file(p):
    txt = open(p).read()
    if p.lower().endswith(".csv"):
        return parse_fo(txt)
    return {l.strip().upper() for l in txt.splitlines() if l.strip()}


def load_fo(path=None):
    """Set of F&O stock symbols, or None if unavailable."""
    if path:
        try:
            return _fo_from_file(path)
        except Exception as e:
            print(f"WARNING: could not read {path} ({e})")
            return None
    err = None
    for url in FO_URLS:
        try:
            r = requests.get(url, headers=HDR, timeout=30)
            r.raise_for_status()
            return parse_fo(r.text)
        except Exception as e:
            err = e
    for p in LOCAL_FO_FILES:
        if os.path.exists(p):
            try:
                print(f"NSE download failed; using local {p}")
                return _fo_from_file(p)
            except Exception as e:
                err = e
    print(f"WARNING: could not load F&O list ({type(err).__name__}: {err}). F&O filter will be unavailable.")
    return None


IST = timezone(timedelta(hours=5, minutes=30))


def _bars(d, rule):
    """Resample 1-minute candles into larger candles (e.g. 3 minutes)."""
    return (d.resample(rule).agg({"Open": "first", "High": "max", "Low": "min",
                                  "Close": "last", "Volume": "sum"}).dropna(subset=["Close"]))


def intraday_flow(symbols, store=None):
    """Order-flow PROXIES (not true bid/ask data).
    Scanner timeframe: 3-minute candles built from 1-minute data (falls back to 5-minute).
    Trend confirmation: 5-minute EMA9 / EMA20. Returns {symbol: {...}}."""
    import yfinance as yf
    out = {}
    for i in range(0, len(symbols), 50):
        part = symbols[i:i + 50]
        tickers = [s + ".NS" for s in part]
        many = len(tickers) > 1
        data = {}
        for iv in ("1m", "5m"):
            try:
                data[iv] = yf.download(tickers, period="5d", interval=iv, group_by="ticker",
                                       auto_adjust=False, threads=True, progress=False)
            except Exception:
                data[iv] = None

        def get(iv, t):
            try:
                d = data[iv][t] if many else data[iv]
                return d.dropna(subset=["Close"])
            except Exception:
                return None

        for s, t in zip(part, tickers):
            try:
                b5, b1 = get("5m", t), get("1m", t)
                bars, tf = b5, 5
                if b1 is not None and len(b1):
                    b3 = _bars(b1, "3min")
                    if len(b3[b3.index.date == b3.index[-1].date()]) >= 3:
                        bars, tf = b3, 3
                if bars is None or not len(bars):
                    continue
                day = bars[bars.index.date == bars.index[-1].date()]
                if len(day) < 3:
                    continue
                if store is not None:
                    store[s] = day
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
                trend = None
                if b5 is not None and len(b5) >= 25:
                    cc = b5["Close"]
                    e9, e20 = cc.ewm(span=9, adjust=False).mean().iloc[-1], cc.ewm(span=20, adjust=False).mean().iloc[-1]
                    trend = ("Up" if cc.iloc[-1] > e20 and e9 > e20
                             else "Down" if cc.iloc[-1] < e20 and e9 < e20 else "Flat")
                out[s] = {"vwap_%": round((last / vwap - 1) * 100, 2), "delta_%": round(delta, 1),
                          "clv": round((last - lo) / (hi - lo), 2) if hi > lo else 0.5,
                          "orb": bool(last > float(h.iloc[:5 if tf == 3 else 3].max())),
                          "flow": flow, "tf": tf, "trend5": trend}
            except Exception:
                continue
    return out


def daily_levels(symbols, store=None):
    """ATR(14), 5-day swing low and 20-day swing high from completed daily candles."""
    import yfinance as yf
    out = {}
    now = datetime.now(IST)
    include_today = now.weekday() < 5 and (now.hour, now.minute) >= (15, 45)
    for i in range(0, len(symbols), 100):
        part = symbols[i:i + 100]
        tickers = [s + ".NS" for s in part]
        try:
            data = yf.download(tickers, period="6mo", interval="1d", group_by="ticker",
                               auto_adjust=False, threads=True, progress=False)
        except Exception:
            continue
        for s, t in zip(part, tickers):
            try:
                d = (data[t] if len(tickers) > 1 else data).dropna(subset=["Close"])
                d = d[[x <= now.date() if include_today else x < now.date() for x in d.index.date]]
                if len(d) < 21:
                    continue
                if store is not None:
                    store[s] = d
                h, l, c = d["High"], d["Low"], d["Close"]
                tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
                out[s] = {"atr": round(float(tr.tail(14).mean()), 2),
                          "sl5": round(float(l.tail(5).min()), 2),
                          "sh20": round(float(h.tail(20).max()), 2)}
            except Exception:
                continue
    return out


DHAN_MASTER_URLS = ["https://images.dhan.co/api-data/api-scrip-master.csv",
                    "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"]


def dhan_ids():
    """{NSE symbol: Dhan security id} for NSE equities, or {} if unavailable.
    (Optional: put Dhan's instrument list next to this script as dhan_master.csv.)"""
    texts = []
    if os.path.exists("dhan_master.csv"):
        texts.append(open("dhan_master.csv", encoding="utf-8").read())
    for u in DHAN_MASTER_URLS:
        try:
            r = requests.get(u, timeout=90)
            r.raise_for_status()
            texts.append(r.text)
        except Exception as e:
            print(f"WARNING: Dhan instrument list: {e}")
    for txt in texts:
        try:
            df = pd.read_csv(io.StringIO(txt), low_memory=False)
            cols = {c.strip().upper(): c for c in df.columns}
            pick = lambda *n: next((cols[x] for x in n if x in cols), None)
            exch, seg = pick("SEM_EXM_EXCH_ID", "EXCH_ID"), pick("SEM_SEGMENT", "SEGMENT")
            sid = pick("SEM_SMST_SECURITY_ID", "SECURITY_ID")
            sym = pick("SEM_TRADING_SYMBOL", "UNDERLYING_SYMBOL", "SYMBOL_NAME")
            inst, ser = pick("SEM_INSTRUMENT_NAME", "INSTRUMENT"), pick("SEM_SERIES", "SERIES")
            m = df[(df[exch].astype(str).str.upper() == "NSE") & (df[seg].astype(str).str.upper() == "E")]
            if inst:
                m = m[m[inst].astype(str).str.upper() == "EQUITY"]
            if ser:
                m = m[m[ser].astype(str).str.strip().str.upper() == "EQ"]
            out = {}
            for s_, i in zip(m[sym].astype(str).str.strip().str.upper(), m[sid]):
                out.setdefault(s_, int(i))
            if len(out) > 500:
                return out
        except Exception as e:
            print(f"WARNING: could not parse Dhan instrument list: {e}")
    return {}


def write_base(H, avgvol, ids, path):
    """base.json for the live Netlify function: previous close + period base prices + avg volume.
    Uses completed sessions only (drops today's row until the market has closed)."""
    now = datetime.now(IST)
    done = H
    if now.weekday() < 5 and (now.hour, now.minute) < (15, 45):
        done = H[[d < now.date() for d in H.index.date]]
    out = {}
    for sym in done.columns:
        c = done[sym].dropna()
        if sym not in ids or len(c) < 6:
            continue
        g = lambda n: round(float(c.iloc[-n]), 2) if len(c) >= n else None
        av = avgvol.get(sym)
        out[sym] = [ids[sym], g(1), g(5), g(21), g(63), g(126), g(250),
                    None if av is None or av != av else round(float(av))]
    top = sorted(out.items(), key=lambda kv: -(kv[1][7] or 0))[:2000]   # 2 quote calls max
    with open(path, "w") as f:
        json.dump({"asof": str(done.index[-1].date()), "s": dict(top)}, f, separators=(",", ":"))
    print(f"Wrote {len(top)} stocks to {path} (base date {done.index[-1].date()})")


def _num(x, nd=2):
    return None if pd.isna(x) else round(float(x), nd)


def write_charts(path, bars, daily, symbols):
    """charts.json for the web app: daily candles (~100 sessions) + today's intraday candles + VWAP."""
    out = {"ts": datetime.now(IST).isoformat(), "d": {}, "i": {}}
    for s in symbols:
        d = daily.get(s)
        if d is not None and len(d):
            d = d.tail(100)
            out["d"][s] = {"t": [x.strftime("%Y-%m-%d") for x in d.index],
                           "o": [_num(x) for x in d["Open"]], "h": [_num(x) for x in d["High"]],
                           "l": [_num(x) for x in d["Low"]], "c": [_num(x) for x in d["Close"]],
                           "v": [int(x) if x == x else 0 for x in d["Volume"]]}
        b = bars.get(s)
        if b is not None and len(b):
            typ = (b["High"] + b["Low"] + b["Close"]) / 3
            vw = (typ * b["Volume"]).cumsum() / b["Volume"].cumsum().replace(0, float("nan"))
            out["i"][s] = {"t": [x.strftime("%H:%M") for x in b.index],
                           "o": [_num(x) for x in b["Open"]], "h": [_num(x) for x in b["High"]],
                           "l": [_num(x) for x in b["Low"]], "c": [_num(x) for x in b["Close"]],
                           "v": [int(x) if x == x else 0 for x in b["Volume"]], "w": [_num(x) for x in vw]}
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote charts for {len(out['d'])} daily / {len(out['i'])} intraday stocks to {path}")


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
    ap.add_argument("--charts", default=None, help="write charts.json (candles + VWAP) for the web app")
    ap.add_argument("--base", default=None, help="write base.json for the live Netlify function")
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
    avgvol = dict(zip(df["symbol"], pd.to_numeric(df["avgvol20"], errors="coerce")))
    df = df.drop(columns=["avgvol20"])
    bars, dly, chart_syms = {}, {}, []
    try:
        cand = df[df["day_%"] >= 3]
        if fo:
            cand = cand[cand["fo"] == False]  # noqa: E712
        cand = cand.sort_values("day_%", ascending=False).head(80)
        chart_syms = list(cand["symbol"])[:40]
        print(f"Fetching 5-minute data for {len(cand)} candidates (order-flow proxies)...")
        fl = intraday_flow(list(cand["symbol"]), bars)
        lv = daily_levels(list(cand["symbol"]), dly)
    except Exception as e:
        print(f"WARNING: order-flow step skipped ({e})")
        fl, lv = {}, {}
    for col in ("vwap_%", "delta_%", "clv", "orb", "flow", "tf", "trend5"):
        df[col] = df["symbol"].map(lambda s, c=col: fl.get(s, {}).get(c))
    for col in ("atr", "sl5", "sh20"):
        df[col] = df["symbol"].map(lambda s, c=col: lv.get(s, {}).get(c))
    if a.charts and (bars or dly):
        try:
            write_charts(a.charts, bars, dly, chart_syms)
        except Exception as e:
            print(f"WARNING: charts.json not written ({e})")

    if a.json:
        with open(a.json, "w") as f:
            json.dump({"updated": datetime.now(timezone.utc).isoformat(), "rows": df.astype(object).where(df.notna(), None).to_dict("records")}, f)
        print(f"Wrote {len(df)} rows to {a.json}")

    if a.history and hist:
        H = pd.DataFrame(hist).sort_index().tail(251).round(2)
        if a.base:
            ids = dhan_ids()
            if ids:
                write_base(H, avgvol, ids, a.base)
            else:
                print("WARNING: Dhan instrument list unavailable - base.json not written (live mode needs it).")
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
