"""Buyers vs sellers: who is stronger right now (Nifty / Sensex and MCX gold / silver).

Five measures, each turned into a 0-100 number (50 = balanced, above 50 = buyers stronger):
  vol    - volume on rising candles vs falling candles in the futures, last 30 minutes (finished candles only)
  breadth- Nifty 50 stocks up vs down (NSE website)
  oi     - option writers: put-call ratio and whether puts or calls are being written today
  heavy  - the 10 biggest Nifty stocks up vs down
  book   - pending buy vs sell quantity in the futures order book (least reliable: orders can be pulled)
The score is their weighted average (only the measures that answered). Not a forecast: it shows who is pushing now.
Every function returns None on any problem, so a scan never fails because of this."""
import requests
from datetime import timedelta

FY = "https://api-t1.fyers.in/data"
HEAVY = ["RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "BHARTIARTL", "TCS", "LT", "ITC", "SBIN", "AXISBANK"]
WEIGHTS = {"vol": 30, "breadth": 25, "oi": 20, "heavy": 15, "book": 10}
NSE_HOME = "https://www.nseindia.com/"
NSE_HD = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
          "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": NSE_HOME}


def _clip(v):
    return max(0.0, min(100.0, float(v)))


def book(sym, hdr):
    """Futures order book: total pending buy vs sell quantity."""
    try:
        j = requests.get(f"{FY}/depth", headers=hdr, timeout=20, params={"symbol": sym, "ohlcv_flag": "1"}).json()
        d = j.get("d") or {}
        q = d.get(sym) or (next(iter(d.values())) if isinstance(d, dict) and d else None)
        b, s = float(q.get("totalbuyqty") or 0), float(q.get("totalsellqty") or 0)
        if b + s <= 0:
            return None
        return dict(buy=int(b), sell=int(s), pct=round(b / (b + s) * 100, 1))
    except Exception as e:
        print(f"NOTE: order book for {sym} not read ({str(e)[:80]})")
        return None


def _vol_from_rows(rows, now, minutes=30, step=3):
    """rows = [(time, open, close, volume)] of one session, oldest first. Only finished candles are used."""
    done = [r for r in rows if r[0] + timedelta(minutes=step) <= now] or rows[:-1]
    if not done:
        return None
    last = done[-1][0]
    win = [r for r in done if r[0] > last - timedelta(minutes=minutes)]

    def share(rs):
        up = sum(v for _, o, c, v in rs if c > o)
        dn = sum(v for _, o, c, v in rs if c < o)
        return (round(up / (up + dn) * 100, 1) if up + dn > 0 else None), up, dn
    p30, u30, d30 = share(win)
    pday, _, _ = share(done)
    if p30 is None:
        return None
    return dict(pct=p30, day=pday, up=int(u30), down=int(d30), n=len(win), last=last.strftime("%H:%M"))


def vol_futures(sym, hdr, now, step=3):
    """Buying vs selling volume from today's futures candles (Fyers history)."""
    try:
        import pandas as pd
        j = requests.get(f"{FY}/history", headers=hdr, timeout=25, params={
            "symbol": sym, "resolution": str(step), "date_format": "1", "cont_flag": "1",
            "range_from": (now - timedelta(days=5)).strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")}).json()
        c = j.get("candles") or []
        if j.get("s") != "ok" or len(c) < 3:
            print(f"NOTE: futures candles for {sym}: {str(j)[:120]}")
            return None
        t = pd.to_datetime([x[0] for x in c], unit="s", utc=True).tz_convert("Asia/Kolkata")
        day = t[-1].date()
        rows = [(t[i].to_pydatetime(), float(x[1]), float(x[4]), float(x[5] or 0)) for i, x in enumerate(c) if t[i].date() == day]
        return _vol_from_rows(rows, now, step=step)
    except Exception as e:
        print(f"NOTE: futures volume for {sym} not read ({str(e)[:80]})")
        return None


def vol_df(df, now, step=3):
    """Same, from a candle table (Open / Close / Volume, IST index) the scan already has (MCX)."""
    try:
        day = df[df.index.date == df.index[-1].date()]
        rows = [(i.to_pydatetime(), float(r["Open"]), float(r["Close"]), float(r["Volume"] or 0)) for i, r in day.iterrows()]
        return _vol_from_rows(rows, now, step=step)
    except Exception as e:
        print(f"NOTE: volume read failed ({str(e)[:80]})")
        return None


def oi_read(rows, spot):
    """Option writers from the option chain the scan already has: put-call ratio, today's OI change, biggest OI strikes."""
    try:
        ce = [r for r in rows if r.get("type") == "CE" and r.get("oi")]
        pe = [r for r in rows if r.get("type") == "PE" and r.get("oi")]
        if not ce or not pe:
            return None
        coi, poi = sum(float(r["oi"]) for r in ce), sum(float(r["oi"]) for r in pe)
        cch = sum(float(r.get("oich") or 0) for r in ce)
        pch = sum(float(r.get("oich") or 0) for r in pe)
        pcr = poi / coi if coi else None
        sup = max(pe, key=lambda r: float(r["oi"]))["strike"]
        res = max(ce, key=lambda r: float(r["oi"]))["strike"]
        s_pcr = _clip((pcr - 0.7) / 0.6 * 100) if pcr else 50
        s_ch = 50 + 50 * (pch - cch) / (abs(pch) + abs(cch)) if (abs(pch) + abs(cch)) > 0 else 50
        return dict(pcr=round(pcr, 2) if pcr else None, put_add=int(pch), call_add=int(cch), support=sup, resist=res,
                    pct=round((s_pcr + s_ch) / 2, 1))
    except Exception as e:
        print(f"NOTE: option OI read failed ({str(e)[:80]})")
        return None


def _breadth_fallback(ss, hdr):
    """When NSE's stock list is refused: advances / declines from NSE's index list, heavyweights from Fyers quotes."""
    out = {}
    try:
        j = ss.get("https://www.nseindia.com/api/allIndices", headers=NSE_HD, timeout=20).json()
        r = next((x for x in (j.get("data") or []) if str(x.get("index", "")).upper() == "NIFTY 50"), None)
        if r and r.get("advances") not in (None, "") and r.get("declines") not in (None, ""):
            up, dn = int(float(r["advances"])), int(float(r["declines"]))
            if up + dn:
                out.update(up=up, down=dn, pct=round(up / (up + dn) * 100, 1))
    except Exception as e:
        print(f"NOTE: NSE index list not read ({str(e)[:80]})")
    if hdr:
        try:
            q = requests.get(f"{FY}/quotes", headers=hdr, timeout=20,
                             params={"symbols": ",".join(f"NSE:{s}-EQ" for s in HEAVY)}).json()
            hv = []
            for d in q.get("d") or []:
                v = d.get("v") or {}
                sym = str(d.get("n", "")).replace("NSE:", "").replace("-EQ", "")
                if v.get("chp") is not None:
                    hv.append((sym, round(float(v["chp"]), 2)))
            if hv:
                hu = sum(1 for _, v in hv if v > 0)
                out["heavy"] = dict(up=hu, down=sum(1 for _, v in hv if v < 0), n=len(hv), list=hv,
                                    pct=round(hu / len(hv) * 100, 1), avg=round(sum(v for _, v in hv) / len(hv), 2))
        except Exception as e:
            print(f"NOTE: heavyweight quotes not read ({str(e)[:80]})")
    return out or None


def nse_breadth(hdr=None):
    """Nifty 50 advances / declines and the 10 heavyweights, from NSE's public website (Fyers quotes as a fallback)."""
    ss = None
    try:
        ss = requests.Session()
        ss.get(NSE_HOME, headers=NSE_HD, timeout=20)
        j = ss.get("https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%2050", headers=NSE_HD, timeout=20).json()
        data = [x for x in (j.get("data") or []) if str(x.get("symbol", "")).upper() not in ("NIFTY 50", "")]
        ch = {str(x.get("symbol")).upper(): float(x.get("pChange")) for x in data if x.get("pChange") not in (None, "")}
        adv = j.get("advance") or {}
        up = int(float(adv.get("advances"))) if adv.get("advances") not in (None, "") else sum(1 for v in ch.values() if v > 0)
        dn = int(float(adv.get("declines"))) if adv.get("declines") not in (None, "") else sum(1 for v in ch.values() if v < 0)
        hv = [(s, round(ch[s], 2)) for s in HEAVY if s in ch]
        out = dict(up=up, down=dn, pct=round(up / (up + dn) * 100, 1) if up + dn else None)
        if hv:
            hu = sum(1 for _, v in hv if v > 0)
            out["heavy"] = dict(up=hu, down=sum(1 for _, v in hv if v < 0), n=len(hv), list=hv,
                                pct=round(hu / len(hv) * 100, 1), avg=round(sum(v for _, v in hv) / len(hv), 2))
        if out["pct"] is not None:
            return out
    except Exception as e:
        print(f"NOTE: Nifty breadth not read from NSE stock list ({str(e)[:80]})")
    try:
        if ss is None:
            ss = requests.Session()
            ss.get(NSE_HOME, headers=NSE_HD, timeout=20)
        return _breadth_fallback(ss, hdr)
    except Exception as e:
        print(f"NOTE: breadth fallback failed ({str(e)[:80]})")
        return _breadth_fallback(requests.Session(), hdr) if hdr else None


def score(parts):
    """Weighted average of the measures that answered, 0-100."""
    num = den = 0.0
    for k, w in WEIGHTS.items():
        v = (parts.get(k) or {}).get("pct")
        if v is not None:
            num += w * v
            den += w
    return round(num / den) if den else None


def label(s):
    if s is None:
        return ""
    return ("Buyers in control" if s >= 65 else "Buyers slightly stronger" if s >= 55 else "Balanced" if s > 45
            else "Sellers slightly stronger" if s > 35 else "Sellers in control")


def build(parts, hist_old, now):
    """Final block saved in the json: the parts, the score, its label and today's score history (every scan)."""
    s = score(parts)
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    h = hist_old if isinstance(hist_old, dict) and hist_old.get("date") == today else {"date": today, "pts": []}
    if s is not None and (not h["pts"] or h["pts"][-1][0] != hm):
        h["pts"].append([hm, s])
        del h["pts"][:-400]
    return dict(score=s, label=label(s), time=hm, **{k: v for k, v in parts.items() if v}), h


def opt_bars(sym, hdr, now, days=7, res="5"):
    """5-minute candles of one option contract over the last few days (Fyers history, with open interest), for the
    Premium strength label: EMA 89 / 233 need more than one day of 5-minute bars. Returns {t, c, v, oi} or None."""
    try:
        j = requests.get(f"{FY}/history", headers=hdr, timeout=25, params={
            "symbol": sym, "resolution": res, "date_format": "1", "cont_flag": "1", "oi_flag": "1",
            "range_from": (now - timedelta(days=days)).strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")}).json()
        c = j.get("candles") or []
        if j.get("s") != "ok" or len(c) < 5:
            return None
        import pandas as pd
        t = pd.to_datetime([x[0] for x in c], unit="s", utc=True).tz_convert("Asia/Kolkata")
        step = timedelta(minutes=int(res))
        keep = [i for i in range(len(c)) if t[i].to_pydatetime() + step <= now] or list(range(len(c) - 1))   # finished bars only
        keep = keep[-320:]
        return dict(t=[t[i].strftime("%d %H:%M") for i in keep], c=[round(float(c[i][4]), 2) for i in keep],
                    v=[int(c[i][5] or 0) for i in keep], oi=[int(c[i][6]) if len(c[i]) > 6 and c[i][6] is not None else None for i in keep])
    except Exception as e:
        print(f"NOTE: option candles for {sym} not read ({str(e)[:80]})")
        return None
