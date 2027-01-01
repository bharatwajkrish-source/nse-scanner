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
from datetime import date, datetime, timedelta, timezone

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


# Popular gold / silver / index ETFs: they are not in the NSE equity list, so they are added here.
# A name that does not exist on Yahoo/NSE is simply skipped (it just never shows up).
ETF_SYMBOLS = ["GOLDBEES", "SILVERBEES", "TATAGOLD", "TATSILV", "GOLDCASE", "SILVERCASE", "GROWWGOLD", "GROWWSILV",
               "HDFCGOLD", "HDFCSILVER", "AXISGOLD", "SBIGETS", "KOTAKGOLD", "KOTAKSILVER", "ICICIGOLD", "ICICISILVER",
               "LICMFGOLD", "NIFTYBEES", "BANKBEES", "JUNIORBEES", "ITBEES", "PSUBNKBEES"]


def load_symbols(path=None):
    return sorted(set(_load_symbols(path)) | set(ETF_SYMBOLS))


def _load_symbols(path=None):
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


NIFTY50_URLS = ["https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv",
                "https://archives.nseindia.com/content/indices/ind_nifty50list.csv",
                "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv"]
NIFTY50_FALLBACK = """ADANIENT ADANIPORTS APOLLOHOSP ASIANPAINT AXISBANK BAJAJ-AUTO BAJFINANCE BAJAJFINSV BEL BHARTIARTL CIPLA COALINDIA
DRREDDY EICHERMOT ETERNAL GRASIM HCLTECH HDFCBANK HDFCLIFE HINDALCO HINDUNILVR ICICIBANK INDIGO INFY ITC JIOFIN JSWSTEEL
KOTAKBANK LT M&M MARUTI MAXHEALTH NESTLEIND NTPC ONGC POWERGRID RELIANCE SBILIFE SBIN SHRIRAMFIN SUNPHARMA TATACONSUMER
TATASTEEL TCS TECHM TITAN TRENT ULTRACEMCO WIPRO""".split()


def load_nifty50():
    """Nifty 50 symbols: NSE's list if reachable, else a built-in list (may be slightly out of date)."""
    for url in NIFTY50_URLS:
        try:
            r = requests.get(url, headers=HDR, timeout=30)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            col = [c for c in df.columns if c.strip().lower() == "symbol"][0]
            syms = [str(x).strip().upper() for x in df[col].dropna()]
            if len(syms) >= 40:
                return set(syms)
        except Exception:
            continue
    print("WARNING: Nifty 50 list not downloaded; using the built-in list (may be slightly out of date).")
    return set(NIFTY50_FALLBACK)


NIFTY500_URLS = ["https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
                 "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
                 "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"]


def load_mtf(path="mtf_stocks.csv"):
    """{symbol: leverage} from your broker's MTF list (a CSV you upload to the repository: Symbol like NSE:CIPLA-EQ, Leverage)."""
    if not os.path.exists(path):
        return None
    try:
        d = pd.read_csv(path, encoding="utf-8-sig")
        cs = {c.strip().lower(): c for c in d.columns}
        sc, lc = cs["symbol"], cs.get("leverage")
        out = {}
        for i in range(len(d)):
            v = d[sc].iloc[i]
            if v != v:
                continue
            sym = str(v).strip().upper().split(":")[-1]
            if "-" in sym and sym.rsplit("-", 1)[1] in ("EQ", "BE", "BZ", "SM", "ST"):
                sym = sym.rsplit("-", 1)[0]
            try:
                lev = float(d[lc].iloc[i]) if lc is not None else None
            except Exception:
                lev = None
            out[sym] = lev if lev == lev else None
        return out or None
    except Exception as e:
        print(f"WARNING: could not read {path} ({type(e).__name__}: {e})")
        return None


SECTOR = {}                 # symbol -> NSE industry (sector), filled from the Nifty 500 list


def _va(hi, lo, vol=None, buckets=50, pct=0.70):
    """Value area of one day's candles: POC, VAH, VAL (time at price, volume-weighted when volume is given)."""
    if len(hi) < 6:
        return None
    top, bot = max(hi), min(lo)
    if top <= bot:
        return None
    step = (top - bot) / buckets
    cnt = [0.0] * (buckets + 1)
    for k, (h, l) in enumerate(zip(hi, lo)):
        w = float(vol[k]) if vol is not None and vol[k] and vol[k] > 0 else 1.0
        a, b = int((l - bot) / step), int((h - bot) / step)
        for i in range(a, b + 1):
            cnt[min(i, buckets)] += w / (b - a + 1)
    poc = max(range(len(cnt)), key=lambda i: cnt[i])
    lo_i = hi_i = poc
    got, need = cnt[poc], sum(cnt) * pct
    while got < need and (lo_i > 0 or hi_i < len(cnt) - 1):
        up = cnt[hi_i + 1] if hi_i < len(cnt) - 1 else -1
        dn = cnt[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1
            got += cnt[hi_i]
        else:
            lo_i -= 1
            got += cnt[lo_i]
    return dict(poc=round(bot + (poc + 0.5) * step, 2), vah=round(bot + (hi_i + 1) * step, 2), val=round(bot + lo_i * step, 2))


def load_nifty500():
    """Set of Nifty 500 symbols from NSE, or None if the download fails."""
    for url in NIFTY500_URLS:
        try:
            r = requests.get(url, headers=HDR, timeout=30)
            r.raise_for_status()
            d = pd.read_csv(io.StringIO(r.text))
            col = [c for c in d.columns if c.strip().lower() == "symbol"][0]
            syms = {str(x).strip().upper() for x in d[col].dropna()}
            if len(syms) >= 400:
                ic = [c for c in d.columns if c.strip().lower() == "industry"]
                if ic:      # sector of each stock (NSE's industry name), for the sector scanner
                    SECTOR.update({str(a).strip().upper(): str(b).strip() for a, b in zip(d[col], d[ic[0]]) if str(b).strip() and str(b) != "nan"})
                return syms
        except Exception as e:
            print(f"  Nifty 500 list: {url.split('/')[2]} failed ({type(e).__name__}: {str(e)[:80]})")
            continue
    for path in ("nifty500.csv", "nifty500.txt"):   # a copy you upload to the repository yourself
        if os.path.exists(path):
            try:
                txt = open(path, encoding="utf-8-sig").read()
                if "," in txt.splitlines()[0]:
                    d = pd.read_csv(io.StringIO(txt))
                    col = [c for c in d.columns if c.strip().lower() == "symbol"][0]
                    syms = {str(x).strip().upper() for x in d[col].dropna()}
                    ic = [c for c in d.columns if c.strip().lower() == "industry"]
                    if ic:
                        SECTOR.update({str(a).strip().upper(): str(b).strip() for a, b in zip(d[col], d[ic[0]]) if str(b).strip() and str(b) != "nan"})
                else:
                    syms = {x.split("#")[0].strip().upper() for x in txt.splitlines() if x.split("#")[0].strip()}
                if len(syms) >= 100:
                    print(f"Nifty 500 list taken from {path} ({len(syms)} symbols).")
                    return syms
            except Exception as e:
                print(f"WARNING: could not read {path} ({e})")
    print("WARNING: Nifty 500 list not downloaded; the Nifty 500 filter will be empty.")
    return None


def load_watchlist(path="watchlist.txt"):
    """Symbols you always want intraday data for (one per line, # for comments)."""
    try:
        with open(path) as f:
            return [x.split("#")[0].strip().upper() for x in f if x.split("#")[0].strip()]
    except Exception:
        return []


IST = timezone(timedelta(hours=5, minutes=30))


OHLC = {}   # daily candles per symbol (filled by fetch_chunk, written to ohlc.json)


def _bars(d, rule):
    """Resample 1-minute candles into larger candles (e.g. 3 minutes)."""
    return (d.resample(rule).agg({"Open": "first", "High": "max", "Low": "min",
                                  "Close": "last", "Volume": "sum"}).dropna(subset=["Close"]))


NSE_HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nseindia.com/"}


def nse_extras(old_json, today):
    """Free NSE files for swing trading: delivery % (last published day), F&O ban list, results due soon.
    Fetched once a day (reused from the previous scan's results.json); any failure just leaves the column empty.
    Returns ({symbol: {"deliv": %, "ban": bool, "res": "DD-Mon"}}, status_text)."""
    ex, key = {}, today.strftime("%Y-%m-%d")
    try:
        if old_json and os.path.exists(old_json):
            with open(old_json) as f:
                oj = json.load(f)
            if oj.get("nse_date") == key:
                for r in oj.get("rows", []):
                    ex[r["symbol"]] = {"deliv": r.get("deliv"), "ban": r.get("ban"), "res": r.get("res"), "oipx": r.get("oipx"),
                                       "oi": r.get("oi"), "oich": r.get("oich"), "oib": r.get("oib"), "oid": r.get("oid")}
                return ex, "reused"
    except Exception:
        pass
    ok = []
    days = [today - timedelta(days=n) for n in range(0, 8)]
    # 1) delivery % (file for the latest trading day, published after the close)
    for d in days[1:] if today.hour < 19 else days:
        if d.weekday() >= 5:
            continue
        try:
            r = requests.get("https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_%s.csv" % d.strftime("%d%m%Y"),
                             headers=NSE_HDR, timeout=20)
            if r.status_code != 200 or "DELIV_PER" not in r.text:
                continue
            df = pd.read_csv(io.StringIO(r.text), skipinitialspace=True)
            df.columns = [c.strip() for c in df.columns]
            df = df[df["SERIES"].astype(str).str.strip() == "EQ"]
            dv = pd.to_numeric(df["DELIV_PER"], errors="coerce")
            for s, v in zip(df["SYMBOL"].astype(str).str.strip(), dv):
                if v == v:
                    ex.setdefault(s, {})["deliv"] = round(float(v), 1)
            ok.append("delivery %s" % d.strftime("%d-%b"))
            break
        except Exception:
            continue
    # 2) F&O ban list
    for d in days:
        if d.weekday() >= 5:
            continue
        try:
            r = requests.get("https://nsearchives.nseindia.com/archives/fo/sec_ban/fo_secban_%s.csv" % d.strftime("%d%m%Y"),
                             headers=NSE_HDR, timeout=15)
            if r.status_code != 200:
                continue
            for line in r.text.splitlines()[1:]:
                parts = [x.strip() for x in line.split(",")]
                s = parts[-1].upper() if parts else ""
                if s and s.replace("&", "").replace("-", "").isalnum():
                    ex.setdefault(s, {})["ban"] = True
            ok.append("ban list %s" % d.strftime("%d-%b"))
            break
        except Exception:
            continue
    # 2b) open interest build-up from the F&O bhavcopy (stock futures, nearest expiry; published after the close)
    for d in days[1:] if today.hour < 19 else days:
        if d.weekday() >= 5:
            continue
        try:
            r = requests.get("https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_%s_F_0000.csv.zip" % d.strftime("%Y%m%d"),
                             headers=NSE_HDR, timeout=30)
            if r.status_code != 200 or len(r.content) < 100:
                continue
            import zipfile
            zf = zipfile.ZipFile(io.BytesIO(r.content))
            fo = pd.read_csv(zf.open(zf.namelist()[0]), skipinitialspace=True)
            fo.columns = [str(c).strip() for c in fo.columns]
            low = {c.lower(): c for c in fo.columns}
            pick = lambda *names: next((low[n.lower()] for n in names if n.lower() in low), None)
            cs, ci, cx = pick("TckrSymb", "SYMBOL"), pick("FinInstrmTp", "INSTRUMENT"), pick("XpryDt", "EXPIRY_DT")
            co, cc = pick("OpnIntrst", "OPEN_INT"), pick("ChngInOpnIntrst", "CHG_IN_OI")
            cl, cp = pick("ClsPric", "CLOSE"), pick("PrvsClsgPric", "PREV_CLOSE", "PrvsClsPric")
            if not (cs and ci and cx and co and cc and cl and cp):
                print("NOTE: F&O bhavcopy columns not as expected:", list(fo.columns)[:20])
                continue
            fo = fo[fo[ci].astype(str).str.strip().isin(["STF", "FUTSTK"])].copy()
            fo["_x"] = pd.to_datetime(fo[cx].astype(str).str.strip(), errors="coerce")
            fo = fo.sort_values("_x").drop_duplicates(cs, keep="first")          # nearest expiry only
            n = 0
            for _, rw in fo.iterrows():
                try:
                    oi, ch = float(rw[co]), float(rw[cc])
                    px, pv = float(rw[cl]), float(rw[cp])
                    if not (oi > 0 and px > 0 and pv > 0) or ch == 0 or px == pv:
                        continue
                    base = oi - ch
                    pchg = (px / pv - 1) * 100
                    lab = ("Long build-up" if pchg > 0 else "Short build-up") if ch > 0 else ("Short covering" if pchg > 0 else "Long unwinding")
                    e = ex.setdefault(str(rw[cs]).strip().upper(), {})
                    e.update(oi=int(oi), oich=round(ch / base * 100, 1) if base > 0 else None, oib=lab, oid=d.strftime("%Y-%m-%d"), oipx=round(pchg, 2))
                    n += 1
                except Exception:
                    continue
            if n:
                ok.append("open interest %s (%d stocks)" % (d.strftime("%d-%b"), n))
                break
        except Exception:
            continue
    # 3) results / board meetings in the next 7 days (NSE API; needs a cookie, often blocked from cloud servers)
    try:
        se = requests.Session()
        se.get("https://www.nseindia.com/", headers=NSE_HDR, timeout=15)
        r = se.get("https://www.nseindia.com/api/event-calendar", headers=NSE_HDR, timeout=15,
                   params={"index": "equities", "from_date": today.strftime("%d-%m-%Y"),
                           "to_date": (today + timedelta(days=7)).strftime("%d-%m-%Y")})
        n = 0
        for e in r.json():
            txt = (str(e.get("purpose", "")) + " " + str(e.get("bm_desc", ""))).lower()
            if "result" in txt and e.get("symbol"):
                ex.setdefault(str(e["symbol"]).strip().upper(), {})["res"] = str(e.get("date", ""))[:11]
                n += 1
        if n:
            ok.append("results dates (%d)" % n)
    except Exception:
        pass
    return ex, ("fetched: " + ", ".join(ok)) if ok else "no NSE file reachable (columns stay empty)"


FYERS_HIST_URL = "https://api-t1.fyers.in/data/history"


def fyers_minute(symbols, priority=None, max_n=None):
    """1-minute candles (about 6 days) from the free Fyers history API, as DataFrames shaped like Yahoo's.
    Only the first max_n symbols are asked for (watchlist first, then the list order = biggest gainers first) so the
    free request quota is never burned; the rest keep using Yahoo. Any rate-limit/auth error stops it at once."""
    import time
    app_id, token = __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_APP_ID", "")), __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_TOKEN", ""))
    if not (app_id and token) or os.environ.get("FYERS_HISTORY", "1") == "0":
        return {}
    max_n = max_n if max_n is not None else int(os.environ.get("FYERS_HIST_MAX", "60"))
    order = [s for s in dict.fromkeys(list(priority or []) + list(symbols)) if s in set(symbols)][:max_n]
    now = datetime.now(IST)
    hdr = {"Authorization": f"{app_id}:{token}"}
    out, bad, t0 = {}, 0, time.time()
    for s in order:
        if time.time() - t0 > 150:           # time budget per scan
            break
        try:
            r = requests.get(FYERS_HIST_URL, headers=hdr, timeout=20, params={
                "symbol": f"NSE:{s}-EQ", "resolution": "1", "date_format": "1", "cont_flag": "1",
                "range_from": (now - timedelta(days=6)).strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")})
            j = r.json()
        except Exception as e:
            print(f"WARNING: Fyers history request failed ({e}); using Yahoo candles for the rest.")
            break
        if j.get("s") != "ok":
            msg = str(j)[:160]
            if any(k in msg.lower() for k in ("limit", "token", "auth", "-15", "-16", "-300", "429")) and bad == 0 and not out:
                print(f"WARNING: Fyers history said: {msg} - using Yahoo candles.")
                break
            bad += 1
            if bad >= 5 and not out:
                print(f"WARNING: Fyers history gave no data ({msg}) - using Yahoo candles.")
                break
            time.sleep(1.3)
            continue
        try:
            c = j.get("candles") or []
            if len(c) < 3:
                continue
            df = pd.DataFrame(c, columns=["ts", "Open", "High", "Low", "Close", "Volume"])
            df.index = pd.to_datetime(df["ts"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
            out[s] = df[["Open", "High", "Low", "Close", "Volume"]].astype(float)
        except Exception:
            pass
        time.sleep(1.3)                       # stay well under the free per-minute limit
    print(f"Fyers minute candles: {len(out)} of {len(order)} requested stocks (the rest use Yahoo).")
    return out


def intraday_flow(symbols, store=None, store1=None, priority=None):
    """Order-flow PROXIES (not true bid/ask data).
    Scanner timeframe: 3-minute candles built from 1-minute data (falls back to 5-minute).
    Trend confirmation: 5-minute EMA9 / EMA20. Returns {symbol: {...}}."""
    import yfinance as yf
    out = {}
    try:
        fy = fyers_minute(symbols, priority)
    except Exception as e:
        print(f"WARNING: Fyers candles skipped ({e})")
        fy = {}
    for i in range(0, len(symbols), 50):
        part = symbols[i:i + 50]
        need = [s for s in part if s not in fy]         # Yahoo only for stocks Fyers did not supply
        tickers = [s + ".NS" for s in need]
        many = len(tickers) > 1
        data = {}
        for iv in (("1m", "5m") if tickers else ()):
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

        for s in part:
            t = s + ".NS"
            try:
                if s in fy:
                    b1 = fy[s]
                    b5 = _bars(b1, "5min")
                else:
                    b5, b1 = get("5m", t), get("1m", t)
                bars, tf = b5, 5
                if b1 is not None and len(b1):
                    b3 = _bars(b1, "3min")
                    if len(b3[b3.index.date == b3.index[-1].date()]) >= 3:
                        bars, tf = b3, 3
                if bars is None or not len(bars):
                    continue
                if store1 is not None and b1 is not None and len(b1):
                    store1[s] = b1[b1.index.date == b1.index[-1].date()]   # 1-minute candles for the chart page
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
                mins = day.index.hour * 60 + day.index.minute
                rng = day[mins < 570]   # opening range = 09:15-09:30 IST
                orh = round(float(rng["High"].max()), 2) if len(rng) else None
                orl = round(float(rng["Low"].min()), 2) if len(rng) else None
                ib = day[(mins >= 555) & (mins < 615)]          # Initial Balance: 09:15-10:15 IST
                ibh = round(float(ib["High"].max()), 2) if len(ib) else None
                ibl = round(float(ib["Low"].min()), 2) if len(ib) else None
                ibu = ibd = None
                if ibh is not None and (mins >= 615).any():
                    aft = day[mins >= 615]
                    up_ = aft[aft["Close"] > ibh]
                    dn_ = aft[aft["Close"] < ibl]
                    ibu = up_.index[0].strftime("%H:%M") if len(up_) else None
                    ibd = dn_.index[0].strftime("%H:%M") if len(dn_) else None
                yva = None
                try:      # yesterday's value area from the previous session's candles
                    src = b5 if b5 is not None and len(b5) else bars
                    dts = sorted(set(src.index.date))
                    if len(dts) >= 2:
                        yd = src[src.index.date == dts[-2]]
                        yva = _va([float(x) for x in yd["High"]], [float(x) for x in yd["Low"]], [float(x) for x in yd["Volume"]])
                except Exception:
                    yva = None
                out[s] = {"orh": orh, "orl": orl, "vwap": round(vwap, 2), "lastbar": day.index[-1].strftime("%H:%M"),
                          "ibh": ibh, "ibl": ibl, "ibu": ibu, "ibd": ibd,
                          "yvah": (yva or {}).get("vah"), "yval": (yva or {}).get("val"), "ypoc": (yva or {}).get("poc"),
                          "vwap_%": round((last / vwap - 1) * 100, 2), "delta_%": round(delta, 1),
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


def write_ohlc(folder):
    """ohlc/<first letter>.json: ~1 year of daily candles for EVERY stock (chart page loads only the file it needs).
    Rewritten once per trading day (and once more after the close) so the repository does not bloat."""
    if not OHLC:
        return
    os.makedirs(folder, exist_ok=True)
    cols = {f: pd.DataFrame({s: d[f] for s, d in OHLC.items()}).sort_index().tail(250)
            for f in ("Open", "High", "Low", "Close", "Volume")}
    idx = cols["Close"].index
    last = idx[-1].date().isoformat()
    now = datetime.now(IST)
    final = now.date().isoformat() == last and (now.hour, now.minute) >= (15, 35)
    meta = os.path.join(folder, "meta.json")
    try:
        with open(meta) as f:
            old = json.load(f)
        if old.get("last") == last and (old.get("final") or not final):
            print(f"ohlc already holds {last}; not rewritten.")
            return
    except Exception:
        pass

    def lst(df, c, ints=False):
        return [None if x != x else (int(x) if ints else round(float(x), 2)) for x in df[c].tolist()]
    groups = {}
    for sym in cols["Close"].columns:
        g = sym[0].upper() if sym[:1].isalpha() else "_"
        groups.setdefault(g, {})[sym] = {"o": lst(cols["Open"], sym), "h": lst(cols["High"], sym),
                                         "l": lst(cols["Low"], sym), "c": lst(cols["Close"], sym),
                                         "v": lst(cols["Volume"], sym, True)}
    dates = [x.date().isoformat() for x in idx]
    for g, body in groups.items():
        with open(os.path.join(folder, g + ".json"), "w") as f:
            json.dump({"dates": dates, "s": body}, f, separators=(",", ":"))
    with open(meta, "w") as f:
        json.dump({"last": last, "final": final, "files": sorted(groups)}, f)
    print(f"Wrote ohlc/: {sum(len(b) for b in groups.values())} stocks x {len(idx)} sessions in {len(groups)} files (last {last}, final={final})")


def write_charts(path, bars, daily, symbols, m1=None, extra=None, seen=None):
    """charts.json for the web app: daily candles (~100 sessions) + today's intraday candles + VWAP."""
    out = {"ts": datetime.now(IST).isoformat(), "d": {}, "i": {}, "m": {}}
    if seen is not None:                      # every stock that was in the intraday list today (kept until the close)
        out["seen_date"], out["seen"] = datetime.now(IST).strftime("%Y-%m-%d"), seen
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
        m = (m1 or {}).get(s)
        if m is not None and len(m):
            out["m"][s] = {"t": [x.strftime("%H:%M") for x in m.index],
                           "o": [_num(x) for x in m["Open"]], "h": [_num(x) for x in m["High"]],
                           "l": [_num(x) for x in m["Low"]], "c": [_num(x) for x in m["Close"]],
                           "v": [int(x) if x == x else 0 for x in m["Volume"]]}
    for s in (extra or []):   # most-traded stocks: minute candles only (daily candles come from ohlc/)
        m = (m1 or {}).get(s)
        if m is not None and len(m) and s not in out["m"]:
            out["m"][s] = {"t": [x.strftime("%H:%M") for x in m.index],
                           "o": [_num(x) for x in m["Open"]], "h": [_num(x) for x in m["High"]],
                           "l": [_num(x) for x in m["Low"]], "c": [_num(x) for x in m["Close"]],
                           "v": [int(x) if x == x else 0 for x in m["Volume"]]}
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote charts for {len(out['d'])} daily / {len(out['i'])} intraday stocks to {path}")


# ----------------------------------------------------------------- track record
HOLD_DAYS = 3


def signal_label(rvol, d, v, flow, rvol_min=1.5, near_zero=5.0, near_vwap=0.5):
    """Same rules as the web page's Signal column."""
    if str(flow or "").startswith("Locked"):
        return "Locked (n/a)"
    if any(x is None or x != x for x in (rvol, d, v)):
        return "No data"
    if rvol < rvol_min:
        return "Low RVOL"
    if abs(d) <= near_zero:
        return "Neutral / absorption watch"
    if abs(v) <= near_vwap:
        return "Wait for breakout"
    if d > 0 and v > 0:
        return "Strong bullish"
    if d < 0 and v < 0:
        return "Strong bearish"
    return "Mixed signals"


def journal_records(df, bars):
    """One 'seen' record per candidate (+ a 'pass' record when the swing plan passes)."""
    out, now = [], datetime.now(IST)
    for r in df.to_dict("records"):
        e, atr = r.get("close"), r.get("atr")
        if r.get("flow") is None or atr is None or atr != atr or not e or e <= 0:
            continue
        sl5, sh20 = r.get("sl5"), r.get("sh20")
        s2 = e - 1.5 * atr
        stop = max(sl5 - 0.1 * atr, s2) if sl5 is not None and sl5 == sl5 else s2
        if stop >= e:
            stop = s2
        target = sh20 if sh20 is not None and sh20 == sh20 and sh20 > e * 1.005 else e + 3 * atr
        if e - stop <= 0:
            continue
        rr = (target - e) / (e - stop)
        dl, vw, rv = r.get("delta_%"), r.get("vwap_%"), r.get("rvol")
        conf = (int(rv is not None and rv == rv and rv >= 1.5) + int(dl is not None and dl == dl and dl > 0)
                + int(vw is not None and vw == vw and vw > 0) + int(r.get("trend5") == "Up"))
        b = bars.get(r["symbol"])
        sess = b.index[-1].date().isoformat() if b is not None and len(b) else now.date().isoformat()
        rec = {"date": sess, "time": now.strftime("%H:%M"), "sym": r["symbol"], "entry": round(float(e), 2),
               "stop": round(float(stop), 2), "target": round(float(target), 2), "rr": round(float(rr), 2),
               "conf": conf, "signal": signal_label(rv, dl, vw, r.get("flow")), "flow": r.get("flow"),
               "rvol": rv if rv == rv else None, "delta": dl, "vwap": vw, "trend5": r.get("trend5"),
               "day": r.get("day_%")}
        out.append({**rec, "kind": "seen", "id": f"{sess}|{r['symbol']}|seen"})
        if conf >= 3 and rr + 1e-9 >= 2:
            out.append({**rec, "kind": "pass", "id": f"{sess}|{r['symbol']}|pass"})
    return out


def resolve_trade(r, d, hold=HOLD_DAYS):
    """Walk the next `hold` daily candles after the entry date.
    Gap through stop/target exits at the open; if a candle touches both, the stop is assumed first."""
    entry, stop, target = r["entry"], r["stop"], r["target"]
    risk = entry - stop
    if risk <= 0:
        return None
    start = date.fromisoformat(r["date"])
    d = d[[x > start for x in d.index.date]].head(hold)

    def done(status, px, n, idx):
        return {"status": status, "exit": round(float(px), 2), "R": round((float(px) - entry) / risk, 2),
                "days": n, "on": idx.date().isoformat()}

    n, last = 0, None
    for idx, row in d.iterrows():
        n += 1
        o, h, l, c = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])
        if o <= stop:
            return done("stop", o, n, idx)
        if o >= target:
            return done("target", o, n, idx)
        if l <= stop:
            return done("stop", stop, n, idx)
        if h >= target:
            return done("target", target, n, idx)
        last = (c, idx)
    if n >= hold and last:
        return done("time", last[0], n, last[1])
    return None


def evaluate_pending(recs, hold=HOLD_DAYS):
    pend = [r for r in recs if "res" not in r]
    if not pend:
        return
    syms = sorted({r["sym"] for r in pend})
    start = min(r["date"] for r in pend)
    ohlc = {}
    for i in range(0, len(syms), 100):
        part = syms[i:i + 100]
        tk = [x + ".NS" for x in part]
        try:
            data = yf.download(tk, start=start, interval="1d", group_by="ticker",
                               auto_adjust=False, threads=True, progress=False)
        except Exception:
            continue
        for x, t in zip(part, tk):
            try:
                ohlc[x] = (data[t] if len(tk) > 1 else data).dropna(subset=["Close"])
            except Exception:
                pass
    for r in pend:
        d = ohlc.get(r["sym"])
        res = resolve_trade(r, d, hold) if d is not None else None
        if res:
            r["res"] = res


def update_journal(path, df, bars):
    j = {"v": 1, "recs": []}
    if os.path.exists(path):
        try:
            j = json.load(open(path))
        except Exception:
            pass
    ids = {r["id"] for r in j["recs"]}
    new = [r for r in journal_records(df, bars) if r["id"] not in ids]
    j["recs"].extend(new)
    evaluate_pending(j["recs"])
    j["updated"] = datetime.now(IST).isoformat()
    with open(path, "w") as f:
        json.dump(j, f, separators=(",", ":"))
    scored = sum(1 for r in j["recs"] if "res" in r)
    print(f"Journal: +{len(new)} new records, {scored} scored, {len(j['recs']) - scored} pending")


FYERS_URL = "https://api-t1.fyers.in/data/quotes"


FY_ERR = ""          # why the live Fyers prices could not be used (shown on the Stocks page)


def fyers_quotes(symbols, app_id, token):
    """{symbol: {lp, prev, volume, date}} from the Fyers Quotes API (free plan: 50 symbols per request,
    50 requests per minute). Stops at the first rate-limit/auth error so the daily quota is never burned."""
    import time
    global FY_ERR
    out, hdr = {}, {"Authorization": f"{app_id}:{token}"}
    for i in range(0, len(symbols), 50):
        part = symbols[i:i + 50]
        try:
            r = requests.get(FYERS_URL, headers=hdr, timeout=30,
                             params={"symbols": ",".join(f"NSE:{x}-EQ" for x in part)})
            j = r.json()
        except Exception as e:
            print(f"WARNING: Fyers request failed ({e}); using Yahoo data only.")
            FY_ERR = "Fyers could not be reached"
            break
        if j.get("s") != "ok" or not isinstance(j.get("d"), list):
            print(f"WARNING: Fyers said: {str(j)[:200]} - using Yahoo data only (token expired? Generate a new one).")
            FY_ERR = "token" if any(k in str(j).lower() for k in ("token", "-15", "-16", "auth")) else "Fyers refused the request"
            break
        for q in j["d"]:
            try:
                v = q["v"]
                if q.get("s") != "ok" or not v.get("lp") or not float(v.get("tt") or 0):
                    continue
                sym = q["n"][4:-3]
                out[sym] = {"lp": float(v["lp"]), "prev": float(v.get("prev_close_price") or 0) or None,
                            "o": float(v.get("open_price") or 0) or None, "h": float(v.get("high_price") or 0) or None,
                            "l": float(v.get("low_price") or 0) or None,
                            "volume": int(v.get("volume") or 0),
                            "date": datetime.fromtimestamp(float(v["tt"]), IST).date()}
            except Exception:
                continue
        time.sleep(1.4)   # stay under 50 requests/minute
    return out


def futures_code(today):
    """Front-month code like '26DEC'. NSE stock futures expire on the last Tuesday of the month."""
    import calendar
    def last_tue(y, m):
        return date(y, m, max(w[1] for w in calendar.monthcalendar(y, m) if w[1]))
    y, m = today.year, today.month
    if today > last_tue(y, m):
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return f"{y % 100:02d}{calendar.month_abbr[m].upper()}"


def fyers_futures(symbols, app_id, token):
    """{symbol: {f_ltp, f_open, f_high, f_low}} for the front-month stock FUTURES, from the Fyers Quotes API.
    Stock futures that do not exist simply return nothing. Ignored before 9:16 IST (Fyers echoes yesterday)."""
    import time
    now = datetime.now(IST)
    if (now.hour, now.minute) < (9, 16):
        return {}
    hdr = {"Authorization": f"{app_id}:{token}"}
    codes = [futures_code(now.date())]
    nxt = futures_code(now.date().replace(day=28) + timedelta(days=8))
    if nxt != codes[0]:
        codes.append(nxt)
    for code in codes:
        out = {}
        for i in range(0, len(symbols), 50):
            part = symbols[i:i + 50]
            try:
                r = requests.get(FYERS_URL, headers=hdr, timeout=30,
                                 params={"symbols": ",".join(f"NSE:{x}{code}FUT" for x in part)})
                j = r.json()
            except Exception as e:
                print(f"WARNING: Fyers futures request failed ({e}).")
                return out
            if j.get("s") != "ok" or not isinstance(j.get("d"), list):
                print(f"WARNING: Fyers futures said: {str(j)[:160]}")
                return out
            for q in j["d"]:
                try:
                    v = q["v"]
                    if q.get("s") != "ok" or not v.get("lp") or not float(v.get("tt") or 0):
                        continue
                    if datetime.fromtimestamp(float(v["tt"]), IST).date() != now.date():
                        continue
                    sym = q["n"][4:-(3 + len(code))]
                    out[sym] = {"f_ltp": float(v["lp"]), "f_open": float(v.get("open_price") or 0) or None,
                                "f_high": float(v.get("high_price") or 0) or None,
                                "f_low": float(v.get("low_price") or 0) or None}
                except Exception:
                    continue
            time.sleep(1.4)
        if out:
            print(f"Fyers futures ({code}): {len(out)} stocks.")
            return out
    print("Fyers futures: no quotes returned (symbol format or token?). Futures columns stay empty.")
    return {}


def apply_quotes(df, hist, quotes):
    """Overwrite close / 1D / period % / volume with live Fyers prices for stocks that traded on a session
    newer than (or equal to) the one Yahoo has."""
    changed = 0
    now = datetime.now(IST)
    pre_open = (now.hour, now.minute) < (9, 16)   # before the session starts, Fyers echoes yesterday's prices
    if pre_open:
        print("Market has not opened yet - Fyers quotes dated today are ignored (they only repeat yesterday's data).")
    num = ["close", "day_%"] + list(PERIODS)
    df[num] = df[num].astype("float64")
    df["date"] = df["date"].astype(object)
    for k in ("open", "high", "low", "pdh", "pdl"):
        if k not in df:
            df[k] = float("nan")
        df[k] = df[k].astype("float64")
    for i, r in df.iterrows():
        q = quotes.get(r["symbol"])
        c = hist.get(r["symbol"])
        if q is None or c is None:
            continue
        c = c.dropna()
        if not len(c) or q["date"] < c.index[-1].date():
            continue
        if pre_open and q["date"] == now.date():
            continue
        prior = c[[x < q["date"] for x in c.index.date]]
        if len(prior) < 6:
            continue
        lp, prev = q["lp"], q["prev"] or float(prior.iloc[-1])
        df.at[i, "close"] = round(lp, 2)
        df.at[i, "day_%"] = round((lp / prev - 1) * 100, 2)
        for key, n in PERIODS.items():
            df.at[i, key] = round((lp / float(prior.iloc[-n]) - 1) * 100, 2) if len(prior) >= n else None
        df.at[i, "volume"] = q["volume"]
        for k in ("open", "high", "low"):
            if q.get(k[0]):
                df.at[i, k] = q[k[0]]
        df.at[i, "date"] = q["date"].isoformat()
        try:   # previous session = the last daily candle dated before the live quote's date
            o = OHLC.get(r["symbol"])
            if o is not None:
                pr = o[[x < q["date"] for x in o.index.date]].dropna(subset=["High", "Low"])
                if len(pr):
                    df.at[i, "pdh"] = round(float(pr["High"].iloc[-1]), 2)
                    df.at[i, "pdl"] = round(float(pr["Low"].iloc[-1]), 2)
        except Exception:
            pass
        changed += 1
    print(f"Fyers: refreshed {changed} stocks with live prices.")
    return df


def drop_stale(df):
    """Keep only stocks that have a candle for the market's latest session.
    A stock that did not trade on the latest day would otherwise show an old day's move as '1D'."""
    cnt = df["date"].value_counts()
    big = [d for d, c in cnt.items() if c >= 100]
    latest = max(big) if big else cnt.index[0]
    stale = df["date"] != latest
    if stale.any():
        print(f"Dropped {int(stale.sum())} stocks with no {latest} candle (suspended / no trades / data lag).")
    return df[~stale].reset_index(drop=True), latest


def indicators(close):
    """RSI(14, Wilder) and 20/50-day simple averages from daily closes (latest values)."""
    c = close.dropna()
    out = {"rsi": None, "sma20": None, "sma50": None}
    if len(c) >= 15:
        v = c.to_numpy(dtype=float)
        dlt = v[1:] - v[:-1]
        gain, loss = dlt.clip(min=0), (-dlt).clip(min=0)
        ag, al = gain[:14].mean(), loss[:14].mean()       # Wilder: seed with a simple average
        for g_, l_ in zip(gain[14:], loss[14:]):
            ag, al = (ag * 13 + g_) / 14, (al * 13 + l_) / 14
        out["rsi"] = 100.0 if al == 0 else round(float(100 - 100 / (1 + ag / al)), 1)
    if len(c) >= 20:
        out["sma20"] = round(float(c.tail(20).mean()), 2)
    if len(c) >= 50:
        out["sma50"] = round(float(c.tail(50).mean()), 2)
    return out


def fill_from_intraday(d, intra):
    """Yahoo sometimes returns the newest daily row with Volume but an empty Close.
    Rebuild that row from the same day's intraday candles."""
    d = d.copy()
    for idx in d.index[d["Close"].isna()]:
        day = intra[intra.index.date == idx.date()].dropna(subset=["Close"])
        if not len(day):
            continue
        d.loc[idx, "Open"] = float(day["Open"].iloc[0])
        d.loc[idx, "High"] = float(day["High"].max())
        d.loc[idx, "Low"] = float(day["Low"].min())
        d.loc[idx, "Close"] = float(day["Close"].iloc[-1])
        if not (d.loc[idx, "Volume"] > 0):
            d.loc[idx, "Volume"] = float(day["Volume"].sum())
    return d


def fetch_chunk(symbols):
    tickers = [s + ".NS" for s in symbols]
    data = yf.download(
        tickers, period="14mo", interval="1d", group_by="ticker",
        auto_adjust=False, threads=True, progress=False,
    )
    try:   # short window: Yahoo's long-range reply can miss the newest session
        recent = yf.download(tickers, period="5d", interval="1d", group_by="ticker",
                             auto_adjust=False, threads=True, progress=False)
    except Exception:
        recent = None
    many = len(tickers) > 1
    gap = []   # stocks whose newest daily row has no Close
    for t in tickers:
        try:
            dd = data[t] if many else data
            if len(dd) and dd["Close"].isna().iloc[-1]:
                gap.append(t)
        except Exception:
            pass
    intra = None
    if gap:
        try:
            intra = yf.download(gap, period="5d", interval="5m", group_by="ticker",
                                auto_adjust=False, threads=True, progress=False)
        except Exception:
            intra = None
    if "RELIANCE" in symbols:   # diagnostic: what does Yahoo really return?
        for nm, dd in (("14mo", data), ("5d", recent)):
            try:
                print(f"DIAG {nm} RELIANCE last rows:\n{dd['RELIANCE.NS'][['Close', 'Volume']].tail(4)}")
            except Exception as e:
                print(f"DIAG {nm} unavailable: {e}")
    out = []
    hist = {}
    for s, t in zip(symbols, tickers):
        try:
            d = data[t] if len(tickers) > 1 else data
            if recent is not None:
                try:
                    r = (recent[t] if len(tickers) > 1 else recent).dropna(subset=["Close"])
                    r = r[r.index > d["Close"].dropna().index[-1]]
                    if len(r):
                        d = pd.concat([d, r[[c for c in d.columns if c in r.columns]]])
                    d = d[~d.index.duplicated(keep="last")].sort_index()   # one row per date
                except Exception:
                    pass
            if intra is not None and t in gap:
                try:
                    d = fill_from_intraday(d, intra[t] if len(gap) > 1 else intra)
                except Exception:
                    pass
            close = d["Close"].dropna()
            if len(close) < 6:
                continue
            hist[s] = d["Close"]
            OHLC[s] = d[["Open", "High", "Low", "Close", "Volume"]].tail(252)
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
            row.update(indicators(close))
            try:   # 52-week high / low from daily candles (about 250 sessions)
                hh = d["High"].dropna().tail(250); ll = d["Low"].dropna().tail(250)
                row["hi52"] = round(float(max(hh.max(), close.tail(250).max())), 2) if len(hh) else None
                row["lo52"] = round(float(min(ll.min(), close.tail(250).min())), 2) if len(ll) else None
            except Exception:
                row["hi52"], row["lo52"] = None, None
            for k, col in (("open", "Open"), ("high", "High"), ("low", "Low")):
                try:
                    x = d[col].loc[close.index[-1]]
                    row[k] = round(float(x), 2) if x == x else None
                except Exception:
                    row[k] = None
            try:   # previous session's high / low (the candle before the latest one)
                dd = d.dropna(subset=["Close"])
                row["pdh"] = round(float(dd["High"].iloc[-2]), 2) if len(dd) >= 2 else None
                row["pdl"] = round(float(dd["Low"].iloc[-2]), 2) if len(dd) >= 2 else None
            except Exception:
                row["pdh"], row["pdl"] = None, None
            row["nr"], row["nrh"], row["nrl"], row["nrd"] = nr_info(d)
            out.append(row)
        except Exception:
            continue
    return out, hist


def nr_info(d):
    """Narrow-range pattern of the last COMPLETED daily candle: NR7 (narrowest range of 7 days) or NR4 (of 4 days).
    Returns (pattern, high, low, date). Today's unfinished candle is ignored while the market is open."""
    try:
        dd = d.dropna(subset=["Close", "High", "Low"])
        now = datetime.now(IST)
        if now.weekday() < 5 and (now.hour, now.minute) < (15, 45):
            dd = dd[dd.index.date < now.date()]
        rng = (dd["High"] - dd["Low"]).tail(7)
        if len(rng) < 7 or float(rng.iloc[-1]) <= 0:
            return "", None, None, None
        last = float(rng.iloc[-1])
        pat = "NR7" if last < float(rng.iloc[:-1].min()) else ("NR4" if last < float(rng.iloc[-4:-1].min()) else "")
        c = dd.iloc[-1]
        return pat, round(float(c["High"]), 2), round(float(c["Low"]), 2), dd.index[-1].date().isoformat()
    except Exception:
        return "", None, None, None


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
    ap.add_argument("--journal", default=None, help="track-record journal file (journal.json)")
    ap.add_argument("--swing", default="swing.json", help="swing paper trades (BUY, max 3 days)")
    ap.add_argument("--charts", default=None, help="write charts.json (candles + VWAP) for the web app")
    ap.add_argument("--ohlc", default=None, help="folder for ohlc/*.json (daily candles for every stock) for the chart page")
    ap.add_argument("--top5", default="top5.json", help="paper trades of the Top 5 triggered stocks (top5.json)")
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

    fy_id, fy_tok = __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_APP_ID", "")), __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_TOKEN", ""))
    global FY_ERR
    nq = 0
    if fy_id and fy_tok:
        print("Fyers token found - fetching live quotes...")
        try:
            q = fyers_quotes(list(df["symbol"]), fy_id, fy_tok)
            nq = len(q)
            df = apply_quotes(df, hist, q)
        except Exception as e:
            print(f"WARNING: Fyers step skipped ({e})")
            FY_ERR = FY_ERR or "Fyers step failed"
    else:
        FY_ERR = "no Fyers token in GitHub"
    feed = {"live": bool(nq) and not FY_ERR, "quotes": nq, "why": FY_ERR}
    df, asof = drop_stale(df)
    print(f"Latest session in the data: {asof} ({len(df)} stocks)")

    fo = load_fo(a.fo_file)
    df["fo"] = [s in fo for s in df["symbol"]] if fo else None
    for c in ("f_ltp", "f_open", "f_high", "f_low"):
        df[c] = None
    if fy_id and fy_tok and fo:
        try:
            fu = fyers_futures([x for x in df["symbol"] if x in fo], fy_id, fy_tok)
            for c in ("f_ltp", "f_open", "f_high", "f_low"):
                df[c] = df["symbol"].map(lambda x, c=c: fu.get(x, {}).get(c))
        except Exception as e:
            print(f"WARNING: futures step skipped ({e})")
    n50 = load_nifty50()
    df["n50"] = [s in n50 for s in df["symbol"]]
    print(f"Nifty 50 stocks found in the data: {int(df['n50'].sum())}")
    n500 = load_nifty500()
    df["n500"] = [s in n500 for s in df["symbol"]] if n500 else None
    df["sector"] = df["symbol"].map(lambda x: SECTOR.get(x)) if SECTOR else None
    if n500:
        print(f"Nifty 500 stocks found in the data: {int(df['n500'].sum())}")
    mtf = load_mtf()
    df["mtf"] = [(mtf[x] if mtf[x] is not None else 1.0) if x in mtf else None for x in df["symbol"]] if mtf else None
    if mtf:
        print(f"MTF stocks found in the data: {int(df['mtf'].notna().sum())} (list has {len(mtf)})")
    wl = [x for x in load_watchlist() if x in set(df["symbol"])]
    if wl:
        print(f"Watchlist: {len(wl)} stocks always get intraday data ({', '.join(wl[:12])}{'...' if len(wl) > 12 else ''})")
    if fo:
        print(f"{int(df['fo'].sum())} F&O stocks, {int((~df['fo']).sum())} non-F&O")

    df["rvol"] = (df["volume"] / pd.to_numeric(df["avgvol20"], errors="coerce")).replace(
        [float("inf")], float("nan")).round(2)
    avgvol = dict(zip(df["symbol"], pd.to_numeric(df["avgvol20"], errors="coerce")))
    df = df.drop(columns=["avgvol20"])
    bars, dly, m1, chart_syms, extra, seen_all = {}, {}, {}, [], [], []
    try:
        cand = df[df["day_%"] >= 3]
        if fo:
            cand = cand[cand["fo"] == False]  # noqa: E712
        cand = cand.sort_values("day_%", ascending=False).head(80)
        chart_syms = list(cand["symbol"])
        liq = df.assign(_t=pd.to_numeric(df["volume"], errors="coerce") * df["close"]).sort_values("_t", ascending=False).head(100)
        have = set(cand["symbol"])
        extra = [x for x in list(liq["symbol"]) + list(df.loc[df["n50"], "symbol"]) + wl if x not in have]   # most-traded + Nifty 50, any gain
        extra = list(dict.fromkeys(extra))
        seen_old = []                         # stocks that were in today's intraday list at earlier scans stay in it
        try:
            if a.charts and os.path.exists(a.charts):
                with open(a.charts) as f:
                    oc = json.load(f)
                if oc.get("seen_date") == datetime.now(IST).strftime("%Y-%m-%d"):
                    allsyms = set(df["symbol"])
                    seen_old = [s for s in oc.get("seen", []) if s in allsyms]
        except Exception as e:
            print(f"WARNING: could not read earlier stock list ({e})")
        base_extra = list(extra)
        extra = list(dict.fromkeys(base_extra + [x for x in seen_old if x not in have]))[:220]
        seen_all = list(dict.fromkeys(seen_old + list(cand["symbol"]) + base_extra))[:400]
        print(f"Fetching intraday data for {len(cand)} gainers + {len(extra)} most-traded stocks (order-flow proxies)...")
        sw_hold, sw_win = [], False
        try:
            from swing import open_symbols, PICK_FROM, PICK_UNTIL
            nw = datetime.now(IST)
            sw_win = nw.weekday() < 5 and PICK_FROM <= nw.strftime("%H:%M") <= PICK_UNTIL
            sw_hold = [x for x in open_symbols(a.swing) if x in set(df["symbol"])]
        except Exception as e:
            print(f"WARNING: swing symbol list skipped ({e})")
        extra = list(dict.fromkeys(extra + [x for x in sw_hold if x not in have]))
        fl = intraday_flow(list(cand["symbol"]) + extra, bars, m1, priority=wl)
        lv = daily_levels(list(dict.fromkeys(list(cand["symbol"]) + (extra if sw_win else []) + sw_hold)), dly)
    except Exception as e:
        print(f"WARNING: order-flow step skipped ({e})")
        fl, lv = {}, {}
    for col in ("vwap_%", "delta_%", "clv", "orb", "flow", "tf", "trend5", "orh", "orl", "vwap", "lastbar", "ibh", "ibl", "ibu", "ibd", "yvah", "yval", "ypoc"):
        df[col] = df["symbol"].map(lambda s, c=col: fl.get(s, {}).get(c))
    for col in ("atr", "sl5", "sh20"):
        df[col] = df["symbol"].map(lambda s, c=col: lv.get(s, {}).get(c))
    if a.journal:
        try:
            update_journal(a.journal, df, bars)
        except Exception as e:
            print(f"WARNING: journal not updated ({e})")
    if a.charts and (bars or dly):
        try:
            write_charts(a.charts, bars, dly, chart_syms, m1, extra, seen_all)
        except Exception as e:
            print(f"WARNING: charts.json not written ({e})")

    if a.top5 and bars:
        try:
            from top5 import update_top5
            update_top5(a.top5, df, bars, signal_label)
        except Exception as e:
            print(f"WARNING: Top 5 paper trades not updated ({type(e).__name__}: {e})")
        try:      # ₹50,000 intraday "best buy" fund: rides the Triggered-5 buys, depth-confirmed, with owner alerts
            import json as _json, intraday50, notify
            _t5 = _json.load(open(a.top5)) if os.path.exists(a.top5) else {}
            _hdr = {"Authorization": f"{fy_id}:{fy_tok}"} if (fy_id and fy_tok) else None
            _s50, _al50 = intraday50.update("intraday50.json", _t5, _hdr)
            try:
                intraday50.update_history("intraday50_hist.json", _s50)   # rolling 30-day record for the Excel download
            except Exception as _he:
                print(f"NOTE: Smart Fund history not updated ({_he})")
            for _m in _al50:
                try:
                    notify.send(_m, owner_only=True)
                except Exception:
                    pass
            if _al50:
                print(f"Rs50k fund: {len(_al50)} alert(s); equity {_s50.get('equity')}")
        except Exception as e:
            print(f"WARNING: Rs50k fund not updated ({type(e).__name__}: {e})")

    if a.swing:
        try:
            from swing import update_swing
            update_swing(a.swing, df, bars, dly)
        except Exception as e:
            print(f"WARNING: swing paper trades not updated ({type(e).__name__}: {e})")

    nse_date = None
    try:
        exd, why = nse_extras(a.json, datetime.now(IST))
        print(f"NSE extras (delivery %, F&O ban, results dates): {why}")
        for col, k in (("deliv", "deliv"), ("ban", "ban"), ("res", "res"), ("oi", "oi"), ("oich", "oich"), ("oib", "oib"), ("oid", "oid"), ("oipx", "oipx")):
            df[col] = df["symbol"].map(lambda s, k=k: (exd.get(s) or {}).get(k))
        df["ban"] = df["ban"].map(lambda v: True if v is True else None)
        if exd and not why.startswith("no NSE"):
            nse_date = datetime.now(IST).strftime("%Y-%m-%d")
    except Exception as e:
        print(f"WARNING: NSE extras skipped ({e})")
    spaper = None
    if a.json:
        try:      # paper trades of the three stock scanners (see stockpaper.py)
            import stockpaper
            try:
                with open(a.json) as f:
                    old_sp = json.load(f).get("spaper")
            except Exception:
                old_sp = None
            recs = df.astype(object).where(df.notna(), None).to_dict("records")
            spaper = stockpaper.update(old_sp, recs, datetime.now(IST)) if asof == datetime.now(IST).strftime("%Y-%m-%d") or old_sp is None else old_sp
        except Exception as e:
            print(f"WARNING: scanner paper trades not updated ({type(e).__name__}: {e})")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"updated": datetime.now(timezone.utc).isoformat(), "asof": asof, "nse_date": nse_date, "feed": feed, "spaper": spaper, "rows": df.astype(object).where(df.notna(), None).to_dict("records")}, f)
        print(f"Wrote {len(df)} rows to {a.json}")

    if a.history and hist:
        H = pd.DataFrame(hist).sort_index().tail(251).round(2)
        # base.json was only for the old Live mode (removed 14 Dec 2026): no longer built, the --base option is ignored
        H = H.astype(object).where(H.notna(), None)
        with open(a.history, "w") as f:
            json.dump({"dates": [d.date().isoformat() for d in H.index],
                       "closes": {c: H[c].tolist() for c in H.columns}}, f, separators=(",", ":"))
        print(f"Wrote history for {H.shape[1]} stocks to {a.history}")
        if a.ohlc:
            try:
                write_ohlc(a.ohlc)
            except Exception as e:
                print(f"WARNING: ohlc.json not written ({e})")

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
