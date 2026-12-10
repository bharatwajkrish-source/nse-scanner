"""Paper portfolio: the best large-cap and mid-cap stocks of the last month, bought on a start date and followed for 30 days.

First run (or --rebuild): ranks Nifty 100 (large cap) and Nifty Midcap 150 (mid cap) stocks by their 1-month return up to the
start date (default 2026-12-01), takes the top 5 of each, shares Rs 1,00,000 between the 10 by performance (bigger 1-month
return = bigger share, no stock above 20%), and writes portfolio.json.
Every later run keeps those picks and only adds the latest daily closes (and the Nifty 50 for comparison).

  python portfolio_scan.py --out portfolio.json [--asof 2026-12-01] [--capital 100000] [--rebuild]
"""
import argparse
import io
import json
import math
import os
from datetime import date, datetime, timedelta

import pandas as pd
import requests

HDR = {"User-Agent": "Mozilla/5.0"}
BASE = ["https://nsearchives.nseindia.com/content/indices/", "https://archives.nseindia.com/content/indices/",
        "https://www.niftyindices.com/IndexConstituent/"]
LARGE_FILE, MID_FILE = "ind_nifty100list.csv", "ind_niftymidcap150list.csv"
N500_FILE = "ind_nifty500list.csv"
HOLD_DAYS = 30            # the paper test runs for 30 calendar days from the start date
PER_SIDE = 5              # top 5 large cap + top 5 mid cap
MAX_WEIGHT = 0.20         # no stock gets more than 20% of the money
MIN_PRICE = 50.0          # only stocks priced Rs 50 to Rs 1500 on the start date
MAX_PRICE = 1500.0


def load_list(fname, local=None, min_n=20):
    """[(symbol, company name)] from NSE's index file, else from a copy placed in the repository."""
    for b in BASE:
        try:
            r = requests.get(b + fname, headers=HDR, timeout=30)
            r.raise_for_status()
            return parse_list(r.text, min_n)
        except Exception as e:
            print(f"  {fname}: {b.split('/')[2]} failed ({type(e).__name__})")
    for p in ([local] if local else []):
        if p and os.path.exists(p):
            try:
                return parse_list(open(p, encoding="utf-8-sig").read(), min_n)
            except Exception as e:
                print(f"  could not read {p} ({e})")
    return []


def parse_list(text, min_n=20):
    d = pd.read_csv(io.StringIO(text))
    cs = {c.strip().lower(): c for c in d.columns}
    sc, nc = cs["symbol"], cs.get("company name")
    out = []
    for i in range(len(d)):
        s = str(d[sc].iloc[i]).strip().upper()
        if s and s != "NAN":
            out.append((s, str(d[nc].iloc[i]).strip() if nc else s))
    if len(out) < min_n:
        raise ValueError("list too short")
    return out


def universe():
    large = load_list(LARGE_FILE, "nifty100.csv", 90)
    mid = load_list(MID_FILE, "niftymidcap150.csv", 100)
    if not large:
        raise SystemExit("Nifty 100 list not available: put nifty100.csv (Symbol, Company Name) in the repository.")
    if not mid:      # fallback: the rest of the Nifty 500 after the top 100 is mostly mid/small cap
        n5 = load_list(N500_FILE, "nifty500.csv", 300)
        ls = {s for s, _ in large}
        mid = [x for x in n5 if x[0] not in ls][:150]
        print("WARNING: Nifty Midcap 150 list not available; using the stocks ranked 101-250 of the Nifty 500 instead.")
    ls = {s for s, _ in large}
    mid = [x for x in mid if x[0] not in ls]
    return large, mid


def close_of(data, t):
    """The Close column of one ticker, whether Yahoo returned one table per ticker or a single one."""
    if isinstance(data.columns, pd.MultiIndex):
        lv0 = data.columns.get_level_values(0)
        if t in lv0:
            return data[t]["Close"]
        cl = data["Close"]
        return cl[t] if t in cl.columns else cl.iloc[:, 0]
    return data["Close"]


def fetch_closes(symbols, start, end, chunk=100):
    """{symbol: pandas Series of daily closes} from Yahoo (.NS). Symbols that fail are left out."""
    import yfinance as yf
    out = {}
    for i in range(0, len(symbols), chunk):
        part = symbols[i:i + chunk]
        tk = [s + ".NS" if not s.startswith("^") else s for s in part]
        try:
            data = yf.download(tk, start=start, end=end, interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
        except Exception as e:
            print("  download failed:", type(e).__name__, str(e)[:80])
            continue
        for s, t in zip(part, tk):
            try:
                c = close_of(data, t).dropna()
                if len(c):
                    out[s] = c
            except Exception:
                pass
    return out


def one_month_return(c, asof):
    """Return (close on/before asof, close ~1 month before, % change) or None."""
    a = c[c.index <= pd.Timestamp(asof)]
    if len(a) < 10:
        return None
    last = a.iloc[-1]
    ref_day = pd.Timestamp(asof) - pd.DateOffset(months=1)
    b = a[a.index <= ref_day]
    if not len(b) or not b.iloc[-1]:
        return None
    return float(last), float(b.iloc[-1]), (float(last) / float(b.iloc[-1]) - 1) * 100


def pick_top(closes, names, asof, n=PER_SIDE):
    rows = []
    for s, nm in names:
        c = closes.get(s)
        if c is None:
            continue
        r = one_month_return(c, asof)
        if r and MIN_PRICE <= r[0] <= MAX_PRICE:
            rows.append((r[2], s, nm, r[0]))
    rows.sort(reverse=True)
    return rows[:n]


def weights(rets, cap=MAX_WEIGHT):
    """Shares proportional to the 1-month return, no share above cap (the excess goes to the others)."""
    w = [max(r, 0.01) for r in rets]
    tot = sum(w)
    w = [x / tot for x in w]
    for _ in range(20):
        over = [i for i, x in enumerate(w) if x > cap + 1e-9]
        if not over:
            break
        free = [i for i, x in enumerate(w) if x < cap - 1e-9]
        extra = sum(w[i] - cap for i in over)
        for i in over:
            w[i] = cap
        fs = sum(w[i] for i in free) or 1
        for i in free:
            w[i] += extra * w[i] / fs
    return w


def build(closes, large, mid, asof, capital):
    tl, tm = pick_top(closes, large, asof), pick_top(closes, mid, asof)
    ranked = [(r, "Large", s, nm, px) for r, s, nm, px in tl] + [(r, "Mid", s, nm, px) for r, s, nm, px in tm]
    ranked.sort(key=lambda x: -x[0])
    w = weights([x[0] for x in ranked])
    picks = []
    for k, ((r, cap, s, nm, px), wt) in enumerate(zip(ranked, w), 1):
        qty = int(math.floor(capital * wt / px))
        picks.append(dict(rank=k, symbol=s, name=nm, cap=cap, ret1m=round(r, 2), buy=round(px, 2), weight=round(wt * 100, 2),
                          alloc=round(capital * wt, 2), qty=qty, invested=round(qty * px, 2)))
    # Whole shares leave some cash over (and a very dear share can get 0 qty). Use it: buy one more share of the
    # pick that is furthest below its target, as long as it fits and the pick stays within the 20% cap.
    cash = capital - sum(p["qty"] * p["buy"] for p in picks)
    while True:
        ok = [p for p in picks if p["buy"] <= cash + 1e-9 and (p["qty"] + 1) * p["buy"] <= capital * MAX_WEIGHT + 1e-9]
        if not ok:
            break
        p = min(ok, key=lambda q: q["qty"] * q["buy"] / max(q["alloc"], 1))
        p["qty"] += 1
        cash -= p["buy"]
    for p in picks:
        p["invested"] = round(p["qty"] * p["buy"], 2)
        p["weight"] = round(p["invested"] / capital * 100, 2)
    return picks


def attach_prices(pf, closes, bench, asof):
    a = pd.Timestamp(asof)
    print(f"Picks: {len(pf['picks'])} (large {sum(p['cap'] == 'Large' for p in pf['picks'])}, mid {sum(p['cap'] == 'Mid' for p in pf['picks'])}), invested Rs {sum(p['invested'] for p in pf['picks']):,.0f}; Nifty 50 prices: {'yes' if bench is not None else 'NO'}")
    for p in pf["picks"]:
        c = closes.get(p["symbol"])
        if c is None:
            continue
        c = c[c.index >= a]
        p["closes"] = [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in c.items()]
        if len(c):
            p["close"], p["close_date"] = round(float(c.iloc[-1]), 2), c.index[-1].strftime("%Y-%m-%d")
    if bench is not None:
        b = bench[bench.index >= a]
        pf["bench"] = {"name": "Nifty 50", "closes": [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in b.items()]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="portfolio.json")
    ap.add_argument("--asof", default="2026-12-01")
    ap.add_argument("--capital", type=float, default=100000)
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()
    today = date.today()
    old = None
    if os.path.exists(a.out) and not a.rebuild:
        try:
            old = json.load(open(a.out))
        except Exception:
            old = None
    if old and old.get("picks"):
        pf = old
        syms = [p["symbol"] for p in pf["picks"]]
        print(f"Keeping the {len(syms)} picks from {pf['asof']}; adding the latest prices.")
    else:
        large, mid = universe()
        names = large + mid
        syms = [s for s, _ in names]
        start = (datetime.strptime(a.asof, "%Y-%m-%d") - timedelta(days=75)).strftime("%Y-%m-%d")
        end = (datetime.strptime(a.asof, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        print(f"Ranking {len(syms)} stocks on 1-month return up to {a.asof} ...")
        cl = fetch_closes(syms, start, end)
        print(f"  prices for {len(cl)} stocks")
        picks = build(cl, large, mid, a.asof, a.capital)
        if len(picks) < 4:
            raise SystemExit("Too few prices downloaded; not writing portfolio.json")
        pf = dict(asof=a.asof, end=(datetime.strptime(a.asof, "%Y-%m-%d") + timedelta(days=HOLD_DAYS)).strftime("%Y-%m-%d"),
                  capital=a.capital, hold_days=HOLD_DAYS, picks=picks)
        for p in picks:
            print(f"  #{p['rank']:2d} {p['cap']:5s} {p['symbol']:12s} 1M {p['ret1m']:+6.1f}%  buy {p['buy']:>9.2f}  share {p['weight']:5.1f}%  qty {p['qty']}")
        syms = [p["symbol"] for p in picks]
    start = pf["asof"]
    end = (min(today, datetime.strptime(pf["end"], "%Y-%m-%d").date()) + timedelta(days=1)).strftime("%Y-%m-%d")
    cl = fetch_closes(syms, start, end)
    bench = fetch_closes(["^NSEI"], start, end).get("^NSEI")
    attach_prices(pf, cl, bench, pf["asof"])
    pf["updated"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    json.dump(pf, open(a.out, "w"), separators=(",", ":"))
    print("Wrote", a.out)


if __name__ == "__main__":
    main()
