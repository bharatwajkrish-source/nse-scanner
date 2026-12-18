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
    ("KOSPI (Korea)", "^KS11", "Asian markets", ["opt"]),
    ("Taiwan", "^TWII", "Asian markets", ["opt"]),
    ("Shanghai (China)", "000001.SS", "Asian markets", ["opt"]),
    ("ASX 200 (Australia)", "^AXJO", "Asian markets", ["opt"]),
    ("Singapore STI", "^STI", "Asian markets", ["opt"]),
    ("S&P 500 futures", "ES=F", "US futures (live)", ["opt"]),          # trade almost all night: the freshest US mood before 9:15
    ("Nasdaq futures", "NQ=F", "US futures (live)", ["opt"]),
    ("US 10-yr yield", "^TNX", "Risk gauges", ["opt", "com"]),        # rising US yields pull foreign money out of India; weigh on gold
    ("US VIX (fear)", "^VIX", "Risk gauges", ["opt"]),
    ("Brent crude", "BZ=F", "Commodities (international)", ["opt", "com"]),
    ("WTI crude", "CL=F", "Commodities (international)", ["com"]),
    ("Gold (COMEX)", "GC=F", "Commodities (international)", ["opt", "com"]),
    ("Silver (COMEX)", "SI=F", "Commodities (international)", ["opt", "com"]),
    ("Natural gas", "NG=F", "Commodities (international)", ["com"]),
    ("Copper", "HG=F", "Commodities (international)", ["com"]),
    ("Dollar index", "DX-Y.NYB", "Currency", ["opt", "com"]),
    ("USD / INR", "INR=X", "Currency", ["opt", "com"]),
    ("USD / JPY", "JPY=X", "Currency", ["opt", "com"]),                # a sudden yen jump (USD/JPY falling) has caused global sell-offs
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
            row = dict(label=label, group=grp, use=use, price=round(price, 2), prev=round(prev, 2),
                       chg=round((price / prev - 1) * 100, 2), time=when.strftime("%d %b %H:%M"))
            if sym == "^TNX":
                if price > 20:                     # quoted as yield x 10
                    price, prev = price / 10, prev / 10
                row.update(price=round(price, 3), prev=round(prev, 3), bp=round((price - prev) * 100, 1))
            out.append(row)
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


NSE_HD = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
          "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": NSE_HOME}
_NSS = None


def nse_get(url):
    """JSON from NSE's public website; the first call loads the home page for the cookies the API needs."""
    global _NSS
    if _NSS is None:
        _NSS = requests.Session()
        _NSS.get(NSE_HOME, headers=NSE_HD, timeout=20)
    return _NSS.get(url, headers=NSE_HD, timeout=20).json()


def nse_gift(warn):
    """GIFT Nifty from NSE's own public website (no login). The quote can lag by 5-10 minutes."""
    try:
        j = nse_get(NSE_GIFT)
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


def nse_indices(warn, now):
    """Nifty 50 and Bank Nifty from NSE (from 9:08 this is the pre-open price, then live; after 3:30 the close)."""
    out = []
    try:
        j = nse_get("https://www.nseindia.com/api/allIndices")
        rows = {str(r.get("index") or r.get("indexSymbol") or "").upper(): r for r in (j.get("data") or [])}
        pre = now.weekday() < 5 and "09:00" <= now.strftime("%H:%M") < "09:15"
        for key, label in (("NIFTY 50", "Nifty 50"), ("NIFTY BANK", "Bank Nifty")):
            r = rows.get(key)
            if not r:
                continue
            last, pc, prev = _num(r.get("last")), _num(r.get("percentChange")), _num(r.get("previousClose"))
            if not last:
                continue
            if pc is None and prev:
                pc = (last / prev - 1) * 100
            out.append(dict(label=label + (" pre-open" if pre else ""), group="India", use=["opt"], price=round(last, 2),
                            prev=round(prev, 2) if prev else None, chg=round(pc, 2) if pc is not None else None,
                            time=now.strftime("%d %b %H:%M"), symbol="NSE website"))
    except Exception as e:
        warn.append(f"Nifty / Bank Nifty (NSE site): {str(e)[:80]}")
    return out


def nse_preopen(warn, now, old):
    """Pre-open (9:00-9:08): how many Nifty 50 stocks are indicated up / down. Kept for the rest of the day."""
    today = now.strftime("%Y-%m-%d")
    keep = old if isinstance(old, dict) and old.get("date") == today else None
    if not (now.weekday() < 5 and "09:00" <= now.strftime("%H:%M") < "09:20"):
        return keep
    try:
        j = nse_get("https://www.nseindia.com/api/market-data-pre-open?key=NIFTY")
        adv, dec = j.get("advances"), j.get("declines")
        if adv is None or dec is None:
            ch = [_num((x.get("metadata") or {}).get("pChange")) for x in (j.get("data") or [])]
            ch = [c for c in ch if c is not None]
            adv, dec = sum(1 for c in ch if c > 0), sum(1 for c in ch if c < 0)
        return dict(date=today, time=now.strftime("%H:%M"), up=int(adv), down=int(dec), unch=int(_num(j.get("unchanged")) or 0))
    except Exception as e:
        warn.append(f"Pre-open (NSE site): {str(e)[:80]}")
        return keep


def nse_fii(warn, old):
    """FII and DII net buying in the cash market, in Rs crore (NSE publishes it in the evening for that day)."""
    try:
        j = nse_get("https://www.nseindia.com/api/fiidiiTradeReact")
        rows = j if isinstance(j, list) else (j.get("data") or [])
        out = {}
        for r in rows:
            cat = str(r.get("category") or "").upper()
            net = _num(r.get("netValue"))
            if net is None:
                continue
            if "FII" in cat or "FPI" in cat:
                out["fii"], out["date"] = round(net, 2), r.get("date") or out.get("date")
            elif "DII" in cat:
                out["dii"], out["date"] = round(net, 2), r.get("date") or out.get("date")
        if "fii" in out:
            return out
        warn.append("FII/DII (NSE site): figures not found")
    except Exception as e:
        warn.append(f"FII/DII (NSE site): {str(e)[:80]}")
    return old if isinstance(old, dict) else None


# Big scheduled events (official calendars). Fed decisions come out at night India time, so they move India the next morning.
FED_DECISIONS = ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15", "2027-11-17", "2028-01-26"]
RBI_DECISIONS = ["2026-12-04", "2027-02-05"]
BUDGET = ["2027-02-01"]


def events(now):
    """Today's events for the Indian market (and the next 3 days for Fed / RBI). Expiries use the weekday rule
    (Nifty Tuesday, Sensex Thursday, monthly = last one of the month); a holiday moves an expiry to the day before."""
    from datetime import date as _d
    t = now.date()
    out = []
    nxt = t + timedelta(days=7)
    if t.weekday() == 1:
        out.append("Nifty " + ("monthly" if nxt.month != t.month else "weekly") + " expiry today")
    if t.weekday() == 3:
        out.append("Sensex " + ("monthly" if nxt.month != t.month else "weekly") + " expiry today")
    for d in FED_DECISIONS:
        dd = _d.fromisoformat(d) + timedelta(days=1)
        if dd == t:
            out.append("US Fed rate decision came out overnight")
        elif t < dd <= t + timedelta(days=3):
            out.append(f"US Fed rate decision on {dd.strftime('%a %d %b')} morning (India time)")
    for d in RBI_DECISIONS:
        dd = _d.fromisoformat(d)
        if dd == t:
            out.append("RBI policy decision today at 10 am")
        elif t < dd <= t + timedelta(days=3):
            out.append(f"RBI policy decision on {dd.strftime('%a %d %b')}")
    for d in BUDGET:
        if _d.fromisoformat(d) == t:
            out.append("Union Budget today")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="morning.json")
    ap.add_argument("--quick", action="store_true",
                    help="refresh only the fast sources (GIFT Nifty, NSE, Fyers); keep the overseas Yahoo prices from the last full run")
    a = ap.parse_args()
    warn = []
    try:
        items = fyers_items(warn)
    except Exception as e:
        warn.append(f"Fyers items failed: {str(e)[:80]}")
        items = []
    try:
        oldj = json.load(open(a.json))
    except Exception:
        oldj = {}
    if not any(i.get("label") == "GIFT Nifty" for i in items):      # Fyers never carries GIFT Nifty: read it from NSE's website
        g = nse_gift(warn)
        if not g:
            # between GIFT Nifty's two sessions (about 3:40-4:35 pm) and at other quiet times NSE's site gives no price:
            # keep the last price we had, which the page shows as "closed · last <time>"
            g = next((dict(i) for i in (oldj.get("items") or []) if i.get("label") == "GIFT Nifty"), None) or oldj.get("gift_last")
            if g:
                warn[:] = [w for w in warn if not w.startswith("GIFT Nifty (NSE site): price not found")]
        if g:
            items.append(g)
            warn[:] = [w for w in warn if not w.startswith("GIFT Nifty: none")]
    now0 = datetime.now(IST)
    items += nse_indices(warn, now0)
    fii = nse_fii(warn, oldj.get("fii"))
    pre = nse_preopen(warn, now0, oldj.get("preopen"))
    have = {i.get("label") for i in items}
    if a.quick and oldj.get("items"):          # every minute: keep the slower overseas prices (refreshed every 5 minutes)
        items += [i for i in oldj["items"] if i.get("label") not in have and i.get("symbol") not in ("NSE website",) and not str(i.get("symbol", "")).startswith("NSE website")]
        warn += [w for w in (oldj.get("warnings") or []) if not w.startswith(("Fyers", "GIFT", "Nifty", "Pre-open", "FII"))]
    else:
        rows = list(YAHOO)
        if "India VIX" not in have:      # Fyers token expired or symbol missing: Yahoo's India VIX instead
            rows.append(("India VIX", "^INDIAVIX", "India", ["opt"]))
        items += yahoo_items(warn, rows)
    now = datetime.now(IST)
    if not items:
        print("ERROR: nothing received - nothing saved")
        raise SystemExit(1)
    json.dump(dict(updated=now.isoformat(timespec="seconds"), now_ist=now.strftime("%d/%m/%Y, %H:%M:%S"), items=items, warnings=warn,
                   fii=fii, preopen=pre, events=events(now),
                   gift_last=next((i for i in items if i.get("label") == "GIFT Nifty"), oldj.get("gift_last"))),
              open(a.json, "w"), indent=1)
    try:      # Telegram: "before market" message (8:40-9:10), big-news calendar warnings and big world-market moves, day and night
        import notify
        mj = json.load(open(a.json))
        mj["prestate"] = notify.premarket(oldj.get("prestate"), mj, now)
        mj["newsstate"] = notify.news(oldj.get("newsstate"), now)
        mj["worldstate"] = notify.world(oldj.get("worldstate"), mj.get("items"), now)
        json.dump(mj, open(a.json, "w"), indent=1)
    except Exception as e:
        print("WARNING: premarket alert:", type(e).__name__)
    print(f"Morning view: {len(items)} items saved. " + ("; ".join(warn) if warn else ""))


if __name__ == "__main__":
    main()
