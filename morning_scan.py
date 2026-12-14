"""Morning view: overnight global cues (Yahoo) + GIFT Nifty / India VIX (Fyers, if the symbol is found).
Writes morning.json. Safe to run any time: a source that fails is skipped and listed in "warnings"."""
import argparse, json, os
from datetime import datetime, timedelta, timezone
import requests

IST = timezone(timedelta(hours=5, minutes=30))
QUOTES_URL = "https://api-t1.fyers.in/data/quotes"

# (label, yahoo symbol, group, used on pages)
YAHOO = [
    ("S&P 500", "^GSPC", "US markets", ["opt"]),
    ("Nasdaq", "^IXIC", "US markets", ["opt"]),
    ("Dow Jones", "^DJI", "US markets", ["opt"]),
    ("FTSE 100 (UK)", "^FTSE", "European markets", ["opt"]),
    ("DAX (Germany)", "^GDAXI", "European markets", ["opt"]),
    ("CAC 40 (France)", "^FCHI", "European markets", ["opt"]),
    ("Euro Stoxx 50", "^STOXX50E", "European markets", ["opt"]),
    ("Nikkei (Japan)", "^N225", "Asian markets", ["opt"]),
    ("Hang Seng (HK)", "^HSI", "Asian markets", ["opt"]),
    ("Brent crude", "BZ=F", "Commodities (international)", ["opt", "com"]),
    ("WTI crude", "CL=F", "Commodities (international)", ["com"]),
    ("Gold (COMEX)", "GC=F", "Commodities (international)", ["opt", "com"]),
    ("Silver (COMEX)", "SI=F", "Commodities (international)", ["opt", "com"]),
    ("Natural gas", "NG=F", "Commodities (international)", ["com"]),
    ("Copper", "HG=F", "Commodities (international)", ["com"]),
    ("Dollar index", "DX-Y.NYB", "Currency", ["opt", "com"]),
    ("USD / INR", "INR=X", "Currency", ["opt", "com"]),
]
# GIFT Nifty is not listed in Fyers' symbol docs, so these guesses are tried in order; the first that answers is used.
GIFT_CANDIDATES = ["NSEIX:GIFTNIFTY", "NSEIX:NIFTY", "NSEIX:GIFTNIFTY-INDEX", "NSEIX:NIFTY50-INDEX", "NSEIX:NIFTY1!"]
EXTRA_GIFT = os.environ.get("GIFT_SYMBOL", "").strip()          # optional: put the exact Fyers symbol here
FYERS = [("India VIX", "NSE:INDIAVIX-INDEX", "India", ["opt"])]


def yahoo_items(warn, rows=None):
    import yfinance as yf
    out = []
    for label, sym, grp, use in (rows or YAHOO):
        try:
            dd = yf.download(sym, period="10d", interval="1d", progress=False, auto_adjust=False)
            if hasattr(dd.columns, "get_level_values") and dd.columns.nlevels > 1:
                dd.columns = dd.columns.get_level_values(0)
            dd = dd.dropna(subset=["Close"])
            ii = yf.download(sym, period="2d", interval="5m", progress=False, auto_adjust=False)
            if hasattr(ii.columns, "get_level_values") and ii.columns.nlevels > 1:
                ii.columns = ii.columns.get_level_values(0)
            ii = ii.dropna(subset=["Close"])
            if len(dd) < 2:
                raise ValueError("no daily data")
            price, when = float(dd["Close"].iloc[-1]), dd.index[-1]
            prev = float(dd["Close"].iloc[-2])
            if len(ii):
                lt = ii.index[-1]
                if getattr(lt, "tzinfo", None) is None:
                    lt = lt.tz_localize("UTC")
                last_day = lt.tz_convert("UTC").date()
                price, when = float(ii["Close"].iloc[-1]), lt
                prev = float(dd["Close"].iloc[-2] if dd.index[-1].date() >= last_day else dd["Close"].iloc[-1])
            if abs(price / prev - 1) < 0.0004 and len(dd) >= 2:
                # daily bar is still live (futures/dollar index trade almost 24h): compare with the day before
                prev = float(dd["Close"].iloc[-2])
                if abs(price / prev - 1) < 0.0004 and len(dd) >= 3:
                    prev = float(dd["Close"].iloc[-3])
            when = when.tz_convert(IST) if getattr(when, "tzinfo", None) else when.tz_localize("UTC").tz_convert(IST)
            out.append(dict(label=label, group=grp, use=use, price=round(price, 2), prev=round(prev, 2),
                            chg=round((price / prev - 1) * 100, 2), time=when.strftime("%d %b %H:%M")))
        except Exception as e:
            warn.append(f"{label}: {str(e)[:80]}")
    return out


def fyers_items(warn):
    app, tok = __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_APP_ID", "")), __import__("re").sub(r"[^A-Za-z0-9._-]", "", os.environ.get("FYERS_TOKEN", ""))
    _raw = os.environ.get("FYERS_TOKEN", "")
    if len(_raw) != len(tok):
        print(f"NOTE: the FYERS_TOKEN secret had {len(_raw) - len(tok)} stray character(s) (spaces, line breaks or quotes); they were ignored.")
    if not (app and tok):
        warn.append("Fyers token not set: GIFT Nifty and India VIX skipped")
        return []
    hdr = {"Authorization": f"{app}:{tok}"}
    cands = ([EXTRA_GIFT] if EXTRA_GIFT else []) + GIFT_CANDIDATES
    syms = [s for _, s, _, _ in FYERS] + cands
    try:
        j = requests.get(QUOTES_URL, headers=hdr, timeout=30, params={"symbols": ",".join(syms)}).json()
    except Exception as e:
        warn.append(f"Fyers: {str(e)[:80]}")
        return []
    if not isinstance(j.get("d"), list):
        warn.append(f"Fyers said: {str(j)[:100]} (token expired?)")
        return []
    got = {x.get("n"): x.get("v") for x in j["d"] if isinstance(x.get("v"), dict) and x["v"].get("lp")}
    out = []
    def add(label, sym, grp, use):
        v = got[sym]
        prev = v.get("prev_close_price") or v.get("lp")
        try:
            tdt = datetime.fromtimestamp(int(float(v.get("tt"))), IST)
            when = tdt.strftime("%d %b %H:%M")
            if tdt.strftime("%H:%M") == "05:30":          # index quotes carry only the date: show when the scan read it
                nw = datetime.now(IST)
                when = nw.strftime("%d %b %H:%M") if nw.weekday() < 5 and "09:15" <= nw.strftime("%H:%M") <= "15:30" else tdt.strftime("%d %b") + " close"
        except Exception:
            when = ""
        out.append(dict(label=label, group=grp, use=use, price=round(float(v["lp"]), 2), prev=round(float(prev), 2),
                        chg=round((float(v["lp"]) / float(prev) - 1) * 100, 2) if prev else None, time=when, symbol=sym))
    for label, sym, grp, use in FYERS:
        if sym in got:
            add(label, sym, grp, use)
        else:
            warn.append(f"{label}: {sym} not found in Fyers")
    hit = next((s for s in cands if s in got), None)
    if hit:
        add("GIFT Nifty", hit, "India", ["opt"])
    else:
        warn.append("GIFT Nifty: none of the guessed Fyers symbols answered. Send the exact symbol shown in the Fyers app.")
    return out


NSE_HOME = "https://www.nseindia.com/"
NSE_GIFT = "https://www.nseindia.com/api/NextApi/apiClient?functionName=getGiftNifty"


def _num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except Exception:
        return None


def nse_gift(warn):
    """GIFT Nifty from NSE's own public website (no login). The quote can lag by 5-10 minutes."""
    hd = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
          "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": NSE_HOME}
    try:
        ss = requests.Session()
        ss.get(NSE_HOME, headers=hd, timeout=20)                      # the API needs the cookies of the home page
        j = ss.get(NSE_GIFT, headers=hd, timeout=20).json()
    except Exception as e:
        warn.append(f"GIFT Nifty (NSE site): {str(e)[:80]}")
        return None
    g = (j.get("data") or {}).get("giftNifty") if isinstance(j, dict) else None
    if not isinstance(g, dict):
        warn.append(f"GIFT Nifty (NSE site): unexpected reply {str(j)[:150]}")
        return None
    low = {k.lower(): v for k, v in g.items()}
    pick = lambda *ks: next((_num(low[k]) for k in ks if k in low and _num(low[k]) is not None), None)
    price = pick("lastprice", "last_price", "ltp", "lastpr", "lasttradedprice")
    pct = pick("perchange", "pchange", "per_change", "percentchange", "pctchange")
    chg = pick("daychange", "change", "netchange", "day_change")
    if not price:
        warn.append("GIFT Nifty (NSE site): price not found in " + ", ".join(list(g)[:15]))
        return None
    prev = price - chg if chg is not None else price / (1 + pct / 100) if pct is not None else None
    if pct is None and prev:
        pct = (price / prev - 1) * 100
    tm = next((str(low[k]) for k in ("timestmp", "timestamp", "updated_time", "time", "lastupdatetime") if low.get(k)), "")
    when = datetime.now(IST).strftime("%d %b %H:%M")
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M"):
        try:
            when = datetime.strptime(tm.strip(), fmt).strftime("%d %b %H:%M")
            break
        except Exception:
            pass
    return dict(label="GIFT Nifty", group="India", use=["opt"], price=round(price, 2), prev=round(prev, 2) if prev else None,
                chg=round(pct, 2) if pct is not None else None, time=when, symbol="NSE website" + (" " + str(low.get("expirydate") or low.get("expiry_dt") or "")).rstrip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="morning.json")
    a = ap.parse_args()
    warn = []
    try:
        items = fyers_items(warn)
    except Exception as e:
        warn.append(f"Fyers items failed: {str(e)[:80]}")
        items = []
    if not any(i.get("label") == "GIFT Nifty" for i in items):      # Fyers never carries GIFT Nifty: read it from NSE's website
        g = nse_gift(warn)
        if g:
            items.append(g)
            warn[:] = [w for w in warn if not w.startswith("GIFT Nifty: none")]
    rows = list(YAHOO)
    if not any(i.get("label") == "India VIX" for i in items):      # Fyers token expired or symbol missing: Yahoo's India VIX instead
        rows.append(("India VIX", "^INDIAVIX", "India", ["opt"]))
    items += yahoo_items(warn, rows)
    now = datetime.now(IST)
    if not items:
        print("ERROR: nothing received - nothing saved")
        raise SystemExit(1)
    json.dump(dict(updated=now.isoformat(timespec="seconds"), now_ist=now.strftime("%d/%m/%Y, %H:%M:%S"), items=items, warnings=warn),
              open(a.json, "w"), indent=1)
    print(f"Morning view: {len(items)} items saved. " + ("; ".join(warn) if warn else ""))


if __name__ == "__main__":
    main()
