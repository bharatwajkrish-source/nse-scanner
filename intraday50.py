"""Intraday ₹50,000 "best buy" fund (paper).

Rides the Triggered-5 best-buy stocks (top5.json, BUY side), confirmed by the live order book, and manages a
fixed ₹50,000 of capital on top of them:

  - Holds at most MAX_SLOTS stocks at once; the ₹50,000 is split equally across the slots (each new buy takes the remaining
    cash ÷ the remaining free slots, whole shares only). So 3 slots ≈ ₹16,700 each; extra best buys wait for a free slot.
  - A stock is only bought if the live order book has buyers ≥ 55%% (depth confirm).
  - It rides each pick's own trailing stop and R-based targets. When a position hits its stop or a target (the source
    trade exits), the money returns to the pool and the next scan fills the freed slot with the next best buy.
  - Owner-only Telegram on every exit (and on each new buy).

Paper only — no real orders, no brokerage or slippage. Refreshed each scan cycle (≈ every 3–5 minutes)."""

import json
import os
from datetime import datetime

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:                                      # pragma: no cover
    IST = None

BUDGET = 50000          # total capital
MAX_SLOTS = 3           # hold at most this many stocks at once; the fund is split equally across them (≈₹16.7k each)
MIN_BUYERS_PCT = 55     # depth confirm: the book's buyers must be at least this %
OPEN_T, STOP_NEW_T = "09:30", "15:00"   # add new buys only inside this window (exits still handled all day)


def _now(now):
    return now or (datetime.now(IST) if IST else datetime.now())


def _trig_buys(top5, today):
    """Today's Triggered-5 BUY trades (the best-buy source)."""
    day = ((top5 or {}).get("days") or {}).get(today) or {}
    tr = (day.get("rounds") or {}).get("trig") or {}
    return [t for t in (tr.get("trades") or []) if t.get("side") == "BUY" and t.get("symbol")]


def buyers_pct(sym, hdr):
    """Buyers % of the stock's live order book, or None if unavailable."""
    if not hdr:
        return None
    try:
        import strength
        b = strength.book("NSE:%s-EQ" % sym, hdr)
        return b.get("pct") if b else None
    except Exception as e:
        print("NOTE: book %s: %s" % (sym, str(e)[:60]))
        return None


def _exit_kind(status):
    s = str(status or "").lower()
    if "stop" in s:
        return "stop"
    if "hit" in s and "t" in s:
        return "target"
    return "close"


def update(path, top5, hdr, now=None, budget=BUDGET):
    """Advance the fund one cycle. Returns (state, alerts). alerts are owner-only Telegram strings."""
    now = _now(now)
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    st = {"day": today, "budget": budget, "cash": float(budget), "pos": [], "done": [], "realized": 0.0, "asof": hm}
    if path and os.path.exists(path):
        try:
            old = json.load(open(path))
            if old.get("day") == today:
                st = old
        except Exception:
            pass
    st["budget"], st["asof"] = budget, hm
    alerts = []
    trig = {t["symbol"]: t for t in _trig_buys(top5, today)}

    # 1) update open positions and take exits (ride the source trade's trailing stop / targets)
    still = []
    for h in st.get("pos", []):
        src = trig.get(h["sym"])
        if src:
            h["now"] = src.get("now", h.get("now", h["entry"]))
            h["stop"] = src.get("stop", h["stop"])
            h["t"] = src.get("t", h.get("t"))
        if src and src.get("exit") is not None:
            px = float(src["exit"])
            pnl = round((px - h["entry"]) * h["qty"], 2)
            st["cash"] = round(st["cash"] + px * h["qty"], 2)
            st["realized"] = round(st.get("realized", 0.0) + pnl, 2)
            kind = _exit_kind(src.get("status"))
            st["done"].append(dict(h, exit=round(px, 2), exit_at=src.get("exit_time", hm),
                                   status=src.get("status", "Closed"), pnl=pnl, kind=kind))
            icon = "\u2705" if kind == "target" else ("\u26d4" if kind == "stop" else "\U0001F514")
            alerts.append("%s %s \u00b7 %s: %d sh @ \u20b9%.2f \u2192 \u20b9%.2f  (P&L \u20b9%+.0f)  \u2014 \u20b950k fund" % (
                icon, h["sym"], src.get("status", "Closed"), h["qty"], h["entry"], px, pnl))
        else:
            still.append(h)
    st["pos"] = still

    # 2) fill free capacity with new best buys (depth-confirmed), inside the buy window
    if now.weekday() < 5 and OPEN_T <= hm <= STOP_NEW_T:
        held = {h["sym"] for h in st["pos"]}
        # best buys first by the source order (rank of trigger)
        for sym, t in trig.items():
            free = MAX_SLOTS - len(st["pos"])
            if free <= 0:
                break                                   # cap reached — extra best buys wait for a free slot
            if sym in held or st["cash"] < 500:
                continue
            if t.get("exit") is not None or t.get("status") != "Active":
                continue
            entry = t.get("now") or t.get("entry")
            stop = t.get("stop")
            if not entry or not stop or entry <= stop:
                continue
            bp = buyers_pct(sym, hdr)
            if bp is not None and bp < MIN_BUYERS_PCT:      # book disagrees → skip (unknown book is allowed through)
                continue
            per = st["cash"] / free                     # equal share of the remaining cash across the remaining free slots
            qty = int(per // entry)
            if qty < 1:
                continue
            inv = round(qty * entry, 2)
            st["cash"] = round(st["cash"] - inv, 2)
            why = "Triggered-5 best buy \u00b7 broke its opening range @ \u20b9%.2f" % entry + ((" \u00b7 book %s%% buyers" % bp) if bp is not None else "")
            st["pos"].append(dict(sym=sym, side="BUY", qty=qty, entry=round(entry, 2), stop=t.get("stop"),
                                  t=t.get("t"), now=round(entry, 2), inv=inv, at=hm, buyers=bp, why=why))
            held.add(sym)
            alerts.append("\U0001F7E2 Bought %s \u00b7 %d sh @ \u20b9%.2f (\u20b9%.0f, book %s)  \u2014 \u20b950k fund" % (
                sym, qty, entry, inv, ("%s%% buy" % bp if bp is not None else "n/a")))

    # 3) totals
    st["invested"] = round(sum(h["inv"] for h in st["pos"]), 2)
    st["mktval"] = round(sum(h["qty"] * (h.get("now") or h["entry"]) for h in st["pos"]), 2)
    st["unreal"] = round(st["mktval"] - st["invested"], 2)
    st["equity"] = round(st["cash"] + st["mktval"], 2)
    st["day_pnl"] = round(st.get("realized", 0.0) + st["unreal"], 2)
    if path:
        json.dump(st, open(path, "w"), separators=(",", ":"))
    return st, alerts
