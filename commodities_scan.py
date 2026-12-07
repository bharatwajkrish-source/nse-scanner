"""MCX commodity futures helper: Fyers live prices + 3-minute candles -> BUY / SELL / WAIT with a trade plan.

Same idea as the option helper, for crude oil, natural gas, gold, silver, copper, zinc.
Five checks on the 3-minute chart: opening range (first 30 minutes of the session), VWAP, EMA9 vs EMA20, RSI(14),
previous close. BUY needs >=3 bullish checks and <=1 bearish (strong = 4 or more); SELL is the mirror.
Plan: stop = 1% of the entry price (crude 1.5%, natural gas 2%), T1 = 1x, T2 = 2x, T3 = 3x that percentage.

Usage:  python commodities_scan.py --json commodities.json
Needs FYERS_APP_ID and FYERS_TOKEN (same as the other scans). Nothing is written if Fyers gives no data.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

IST = timezone(timedelta(hours=5, minutes=30))
QUOTES_URL = "https://api-t1.fyers.in/data/quotes"
HIST_URL = "https://api-t1.fyers.in/data/history"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# name, label, rupees per 1 price point per lot, lot description (check with your broker; lot sizes can change)
ITEMS = [
    ("CRUDEOIL", "Crude oil", 100, "100 barrels"),
    ("CRUDEOILM", "Crude oil mini", 10, "10 barrels"),
    ("NATURALGAS", "Natural gas", 1250, "1250 mmBtu"),
    ("NATGASMINI", "Natural gas mini", 250, "250 mmBtu"),
    ("GOLD", "Gold", 100, "1 kg"),
    ("GOLDM", "Gold mini", 10, "100 g"),
    ("GOLDTEN", "Gold 10 gram", 1, "10 g"),
    ("GOLDGUINEA", "Gold guinea", 1, "8 g"),
    ("GOLDPETAL", "Gold petal", 1, "1 g"),
    ("SILVER", "Silver", 30, "30 kg"),
    ("SILVERM", "Silver mini", 5, "5 kg"),
    ("SILVERMIC", "Silver micro", 1, "1 kg"),
    ("COPPER", "Copper", 2500, "2500 kg"),
    ("ZINC", "Zinc", 5000, "5000 kg"),
]
SESSION_OPEN = (9, 0)       # MCX day session starts 09:00
OR_END = (9, 30)            # opening range = first 30 minutes
LAST_SIGNAL = (23, 15)      # no new signals in the last minutes of the session
MIN_CHECKS = 3
PLAN_PCT = 0.01             # default: stop 1%, T1 1%, T2 2%, T3 3% of the entry price
PLAN_PCT_BY = {"CRUDEOIL": 0.015, "CRUDEOILM": 0.015, "NATURALGAS": 0.02, "NATGASMINI": 0.02}   # more volatile: stop 1.5% / 2%, targets 1x, 2x, 3x of it


def candidate_symbols(now):
    """Current month and the next three: Fyers MCX futures are named like MCX:CRUDEOIL26DECFUT."""
    out = []
    for name, *_ in ITEMS:
        for k in range(4):
            m = (now.month - 1 + k) % 12
            y = now.year + (now.month - 1 + k) // 12
            out.append((name, f"MCX:{name}{str(y)[2:]}{MONTHS[m]}FUT"))
    return out


def get_quotes(symbols, hdr):
    """{symbol: dict} for every symbol Fyers knows. Unknown contracts simply come back as errors and are skipped."""
    out = {}
    for i in range(0, len(symbols), 50):
        part = symbols[i:i + 50]
        try:
            r = requests.get(QUOTES_URL, headers=hdr, timeout=30, params={"symbols": ",".join(part)})
            j = r.json()
        except Exception as e:
            print(f"WARNING: Fyers quotes request failed ({e}).")
            return out, str(e)
        if not isinstance(j.get("d"), list):
            msg = str(j)[:200]
            print(f"WARNING: Fyers said: {msg} (token expired? Generate a new one).")
            return out, msg
        for q in j["d"]:
            try:
                v = q["v"]
                if q.get("s") != "ok" or not v.get("lp"):
                    continue
                out[q["n"]] = {
                    "lp": float(v["lp"]), "prev": float(v.get("prev_close_price") or 0) or None,
                    "open": float(v.get("open_price") or 0) or None, "high": float(v.get("high_price") or 0) or None,
                    "low": float(v.get("low_price") or 0) or None, "volume": int(v.get("volume") or 0),
                    "tt": float(v.get("tt") or 0)}
            except Exception:
                continue
        time.sleep(1.4)
    return out, None


CANDLE_MIN = 3             # candle size in minutes (Fyers supports 1, 2, 3, 5, 10 ...)


def get_candles(symbol, hdr, now, resolution=None):
    resolution = str(resolution or CANDLE_MIN)
    try:
        r = requests.get(HIST_URL, headers=hdr, timeout=25, params={
            "symbol": symbol, "resolution": resolution, "date_format": "1", "cont_flag": "1",
            "range_from": (now - timedelta(days=6)).strftime("%Y-%m-%d"), "range_to": now.strftime("%Y-%m-%d")})
        j = r.json()
    except Exception as e:
        print(f"WARNING: candles for {symbol} failed ({e}).")
        return None
    if j.get("s") != "ok" or len(j.get("candles") or []) < 30:
        print(f"WARNING: no usable candles for {symbol}: {str(j)[:120]}")
        return None
    df = pd.DataFrame(j["candles"], columns=["ts", "Open", "High", "Low", "Close", "Volume"])
    df.index = pd.to_datetime(df["ts"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    return df[["Open", "High", "Low", "Close", "Volume"]].astype(float)


def rsi14(close):
    d = close.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    au, ad = up.ewm(alpha=1 / 14, adjust=False).mean(), dn.ewm(alpha=1 / 14, adjust=False).mean()
    rs = au / ad.replace(0, float("nan"))
    r = 100 - 100 / (1 + rs)
    return float(r.iloc[-1]) if len(r) and pd.notna(r.iloc[-1]) else None


def atr14(df):
    pc = df["Close"].shift(1)
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - pc).abs(), (df["Low"] - pc).abs()], axis=1).max(axis=1)
    a = tr.ewm(alpha=1 / 14, adjust=False).mean()
    return float(a.iloc[-1]) if len(a) and pd.notna(a.iloc[-1]) else None


def analyse(df, quote, now, pct=PLAN_PCT):
    """All the numbers and the five checks for one contract. df = short-interval candles (IST index)."""
    last_day = df.index[-1].date()
    today = df[[x == last_day for x in df.index.date]]
    before = df[[x < last_day for x in df.index.date]]
    lp = quote["lp"]
    prev = quote.get("prev") or (float(before["Close"].iloc[-1]) if len(before) else None)
    t = today.index.time
    orb = today[[(x.hour, x.minute) < OR_END for x in t]]
    orh, orl = (float(orb["High"].max()), float(orb["Low"].min())) if len(orb) else (None, None)
    tp = (today["High"] + today["Low"] + today["Close"]) / 3
    vol = today["Volume"]
    vwap = float((tp * vol).sum() / vol.sum()) if vol.sum() > 0 else float(tp.mean())
    ema9 = float(df["Close"].ewm(span=9, adjust=False).mean().iloc[-1])
    ema20 = float(df["Close"].ewm(span=20, adjust=False).mean().iloc[-1])
    rsi, atr = rsi14(df["Close"]), atr14(df)
    after_or = (now.hour, now.minute) >= OR_END and last_day == now.date()
    checks = []

    def add(name, state, text):
        checks.append({"name": name, "state": state, "text": text})
    if orh is not None and after_or:
        add("Opening range", "bull" if lp > orh else "bear" if lp < orl else "neutral",
            f"{'above the high' if lp > orh else 'below the low' if lp < orl else 'inside'} ({orl:g} to {orh:g})")
    else:
        add("Opening range", "neutral", "not ready (first 30 minutes of the session)")
    add("VWAP", "bull" if lp > vwap else "bear", f"{'above' if lp > vwap else 'below'} {vwap:.2f}")
    add(f"{CANDLE_MIN}-min trend", "bull" if ema9 > ema20 else "bear", f"EMA9 {'above' if ema9 > ema20 else 'below'} EMA20")
    if rsi is not None:
        add(f"RSI ({CANDLE_MIN}-min)", "bull" if rsi > 55 else "bear" if rsi < 45 else "neutral", f"{rsi:.0f}")
    else:
        add(f"RSI ({CANDLE_MIN}-min)", "neutral", "n/a")
    if prev:
        add("Previous close", "bull" if lp > prev else "bear", f"{'above' if lp > prev else 'below'} {prev:g}")
    else:
        add("Previous close", "neutral", "n/a")
    bull = sum(c["state"] == "bull" for c in checks)
    bear = sum(c["state"] == "bear" for c in checks)
    signal, strength = "WAIT", ""
    can_signal = after_or and (now.hour, now.minute) <= LAST_SIGNAL
    if can_signal:
        if bull >= MIN_CHECKS and bear <= 1:
            signal, strength = "BUY", "strong" if bull >= 4 else "weak"
        elif bear >= MIN_CHECKS and bull <= 1:
            signal, strength = "SELL", "strong" if bear >= 4 else "weak"
    plan = None
    if lp:
        u = round(max(lp * pct, 0.01), 2)
        s = 1 if signal != "SELL" else -1
        plan = {"side": "BUY" if s == 1 else "SELL", "entry": round(lp, 2), "unit": u, "pct": pct,
                "stop": round(lp - s * u, 2), "t1": round(lp + s * u, 2),
                "t2": round(lp + s * 2 * u, 2), "t3": round(lp + s * 3 * u, 2)}
    last_bar = df.index[-1]
    stale = last_day != now.date() or (now - last_bar).total_seconds() > 20 * 60
    return {"lp": round(lp, 2), "prev": prev, "chg": round(lp - prev, 2) if prev else None,
            "chg_pct": round((lp / prev - 1) * 100, 2) if prev else None,
            "open": quote.get("open"), "high": quote.get("high"), "low": quote.get("low"), "volume": quote.get("volume"),
            "vwap": round(vwap, 2), "orh": orh, "orl": orl, "ema9": round(ema9, 2), "ema20": round(ema20, 2),
            "rsi": round(rsi, 1) if rsi is not None else None, "atr": round(atr, 2) if atr else None,
            "checks": checks, "bull": bull, "bear": bear, "signal": signal, "strength": strength, "plan": plan,
            "last_bar": last_bar.strftime("%Y-%m-%d %H:%M"), "stale": bool(stale),
            "day_closed": last_day != now.date()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="commodities.json")
    a = ap.parse_args()
    app_id, token = os.environ.get("FYERS_APP_ID", "").strip(), os.environ.get("FYERS_TOKEN", "").strip()
    if not (app_id and token):
        print("ERROR: FYERS_APP_ID / FYERS_TOKEN are not set.")
        sys.exit(1)
    hdr = {"Authorization": f"{app_id}:{token}"}
    now = datetime.now(IST)
    cands = candidate_symbols(now)
    quotes, err = get_quotes([s for _, s in cands], hdr)
    if not quotes:
        print("ERROR: no commodity prices received - nothing saved.")
        sys.exit(1)
    try:
        old = {i["key"]: i for i in json.load(open(a.json)).get("items", [])}
    except Exception:
        old = {}
    items, warn = [], []
    for name, label, mult, lot in ITEMS:
        found = [(s, quotes[s]) for n, s in cands if n == name and s in quotes]
        if not found:
            warn.append(f"{label}: no active contract found")
            continue
        sym, q = max(found, key=lambda x: x[1]["volume"])   # most traded month = the active contract
        df = get_candles(sym, hdr, now)
        time.sleep(1.3)
        if df is None:
            warn.append(f"{label}: no {CANDLE_MIN}-minute candles")
            continue
        try:
            r = analyse(df, q, now, PLAN_PCT_BY.get(name, PLAN_PCT))
        except Exception as e:
            warn.append(f"{label}: could not analyse ({e})")
            continue
        r.update({"key": name, "label": label, "symbol": sym, "mult": mult, "lot": lot})
        try:      # the last 90 candles, for the trade charts on the page
            tail = df.tail(90)
            r["candles"] = {"t": [x.strftime("%H:%M") for x in tail.index], "o": [round(float(v), 2) for v in tail["Open"]],
                            "h": [round(float(v), 2) for v in tail["High"]], "l": [round(float(v), 2) for v in tail["Low"]],
                            "c": [round(float(v), 2) for v in tail["Close"]]}
        except Exception:
            pass
        o = old.get(name)
        same = o and o.get("signal") == r["signal"] and o.get("last_bar", "")[:10] == r["last_bar"][:10]
        r["since"] = o.get("since") if same and o.get("since") else now.strftime("%H:%M")
        items.append(r)
    if not items:
        print("ERROR: no commodity could be analysed - nothing saved.")
        sys.exit(1)
    for w in warn:
        print("WARNING:", w)
    sig = ", ".join(f"{i['label']} {i['signal']}" for i in items if i["signal"] != "WAIT") or "none"
    print(f"Commodities: {len(items)} of {len(ITEMS)} analysed; signals: {sig}")
    out = {"updated": datetime.now(timezone.utc).isoformat(), "now_ist": now.strftime("%Y-%m-%d %H:%M"),
           "items": items, "warnings": warn}
    with open(a.json, "w") as f:
        json.dump(out, f)


if __name__ == "__main__":
    main()
