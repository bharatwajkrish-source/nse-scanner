"""Auto-trade DRY RUN.

This module sends NO orders. It reads the paper trades that the Options scan has already recorded for ONE strategy
(Renko, exit 3 bricks back, Nifty, one deep-in-the-money strike) and shows what an automated account would have done:

  * which trades the risk rules would have allowed or blocked (daily loss limit, weekly loss limit, stop-outs in a row, switch),
  * the exact orders it would have sent (entry, stop order, every stop move, exit), with a pretend order number,
  * the rupee profit or loss with the quantity of the chosen number of lots.

Everything is rebuilt from the saved trades at every scan, so it can be re-run safely. The result is saved inside options.json
under "autotrade" and is shown on the Options page ("Auto-trade dry run").

To go live later, only send_order() would change (it would call the Fyers order API); the rules above stay the same.
"""
from datetime import datetime

# ------------------------------------------------------------------ settings (change here, then upload the file again)
CONFIG = dict(
    enabled=True,                  # the master switch: False = every trade is blocked ("switch off")
    index="NIFTY",                 # Nifty only to start
    tracker="track4",              # Renko, exit 3 bricks back
    strike_no=4,                   # the 4th row of the table: spot rounded to 100, then 3 strikes in the money (call lower, put higher)
    lots=1,
    lot_qty={"NIFTY": 65},         # CHECK the current Nifty lot size with NSE / your broker and correct it here
    daily_limit=7500,              # rupees: no new trade if (loss so far today + the new trade's worst case) would pass this (7,500 from 17 Dec 2026 = room for 3 full stop-outs of about 2,340)
    weekly_limit=15000,            # rupees, same idea over the week (Monday to Friday)
    max_stopouts_in_row=3,         # no new trade after this many stop-outs in a row (3 from 17 Dec 2026: room for at least 3 trades a day)
)
# MCX commodity options (Gold mini to start). qty = rupees per 1 premium point per lot (Gold mini 10, Gold 100, Silver mini 5, Silver 30).
# CHECK these with your broker. Limits are bigger than Nifty because one Gold option trade can lose about Rs 5,000+ at its 15% stop.
MCX_CONFIG = dict(
    enabled=True,
    index="GOLDM",
    tracker="otrack4",             # Renko, exit 3 bricks back (MCX options)
    strike_no=1,                   # row 1 = nearest to the futures price; change to 4 if you want the 4th row
    lots=1,
    lot_qty={"GOLD": 100, "GOLDM": 10, "SILVER": 30, "SILVERM": 5},
    daily_limit=10000,
    weekly_limit=20000,
    max_stopouts_in_row=3,
    unit="Rs per point",
    market="MCX",
)
DRY_RUN = True                     # must stay True: this file never places an order


def _hm(s):
    return s if s else ""


def current_stop(g):
    """The stop level the trade has at the moment (same rules as the scan)."""
    st = g.get("status") or "Active"
    ts = [g.get("t%d" % k) for k in range(1, 6)]
    tb = g.get("tb")
    if st == "Active":
        return g["entry"] if g.get("be_hit") else g["stop"]
    if st.startswith("T") and st.endswith("hit"):
        k = int(st[1])
        if tb:
            return round(ts[k - 1] - tb, 2)
        return g["entry"] if k == 1 else ts[k - 2]
    return None


def leg_points(g):
    """Profit in premium points: the exit price when closed, otherwise now (never below the stop that is in force)."""
    e = g["entry"]
    if g.get("exit_price") is not None:
        return g["exit_price"] - e
    now = g.get("now")
    if now is None:
        return 0.0
    cs = current_stop(g)
    return (max(now, cs) if cs is not None else now) - e


def _closed(g):
    return g.get("exit_price") is not None


def _exit_time(g):
    for k in ("exit_at", "stop_at", "t5_at", "t4_at", "t3_at"):
        if g.get(k):
            return g[k]
    return ""


def _reason(g):
    st = g.get("status") or ""
    return {"Stop hit": "stop loss hit", "Closed at entry": "stop at entry hit"}.get(st, st)


def build_day(sigs, cfg, week_before, today, label):
    """Go through today's recorded trades in time order and decide each one."""
    qty = cfg["lot_qty"].get(cfg["index"], 1) * cfg["lots"]
    sigs = sorted(sigs, key=lambda s: s.get("time", ""))
    trades, orders = [], []
    seq = [0]

    def oid():
        seq[0] += 1
        return "DRY-%03d" % seq[0]

    for s in sigs:
        legs = s.get("legs") or []
        i = cfg["strike_no"] - 1
        if i >= len(legs):
            continue
        g = legs[i]
        t0 = s.get("time", "")
        worst = max(0.0, g["entry"] - g["stop"]) * qty          # the most this trade can lose at its stop
        sym = "%s %d %s" % (label, int(g["strike"]), s["side"])
        # ---- risk checks, using only what was known at the entry time
        realised = 0.0
        row_stops = 0
        open_worst = 0.0
        done = []
        for tr in trades:
            if tr["status"] != "ALLOWED":
                continue
            lg = tr["_g"]
            if _closed(lg) and tr["exit_time"] and tr["exit_time"] <= t0:
                realised += tr["pnl"]
                done.append((tr["exit_time"], lg.get("status") == "Stop hit"))
            elif not (_closed(lg) and tr["exit_time"] and tr["exit_time"] <= t0):
                t1_at = lg.get("t1_at")
                if not (t1_at and t1_at <= t0):                    # before T1 the stop can still lose the full amount
                    open_worst += max(0.0, lg["entry"] - lg["stop"]) * tr["qty"]
        for _, so in sorted(done):
            row_stops = row_stops + 1 if so else 0
        day_loss = max(0.0, -realised)
        wk_loss = max(0.0, -(week_before + realised))
        reason = ""
        if not cfg["enabled"]:
            reason = "switch is off"
        elif day_loss + open_worst + worst > cfg["daily_limit"]:
            reason = "daily loss limit: loss so far Rs %d + open trades Rs %d + this trade's worst case Rs %d is over Rs %d" % (
                day_loss, open_worst, worst, cfg["daily_limit"])
        elif wk_loss + open_worst + worst > cfg["weekly_limit"]:
            reason = "weekly loss limit of Rs %d would be passed" % cfg["weekly_limit"]
        elif row_stops >= cfg["max_stopouts_in_row"]:
            reason = "%d stop-outs in a row" % row_stops
        tr = dict(time=t0, side=s["side"], symbol=sym, strike=g["strike"], qty=qty, entry=g["entry"], stop=g["stop"], worst=round(worst),
                  status="BLOCKED" if reason else "ALLOWED", reason=reason, spot=s.get("spot") or s.get("ref"), _g=g, exit_time="", exit_price=None,
                  exit_reason="", pnl=0.0, open=False, sw=s.get("sw"))
        if not reason:
            pts = leg_points(g)
            tr["pnl"] = round(pts * qty, 2)
            if _closed(g):
                tr["exit_time"], tr["exit_price"], tr["exit_reason"] = _exit_time(g), g["exit_price"], _reason(g)
            else:
                tr["open"] = True
            # ---- the orders an automated account would have sent
            orders.append(dict(time=t0, id=oid(), action="BUY", kind="Entry (limit at the ask)", symbol=sym, qty=qty, price=g["entry"], note="Renko brick signal; spot %s" % (s.get("spot") or s.get("ref"))))
            orders.append(dict(time=t0, id=oid(), action="SELL", kind="Stop order placed", symbol=sym, qty=qty, price=g["stop"], note="%.2f below the entry" % (g["entry"] - g["stop"])))
            if g.get("be_hit"):
                orders.append(dict(time=t0, id=oid(), action="MODIFY", kind="Stop moved to entry", symbol=sym, qty=qty, price=g["entry"],
                                   note="premium gained %.2f (half the stop distance); the exact time is not saved, it was between the entry and T1" % ((g["entry"] - g["stop"]) / 2)))
            tb = g.get("tb")
            last = 5 if g.get("t5") is not None else 4            # Nifty closes at T5, MCX options at T4
            for k in range(1, last + 1):
                at = g.get("t%d_at" % k)
                if not at or g.get("t%d" % k) is None:
                    continue
                if k == last:
                    break
                lvl = round(g["t%d" % k] - tb, 2) if tb else (g["entry"] if k == 1 else g["t%d" % (k - 1)])
                orders.append(dict(time=at, id=oid(), action="MODIFY", kind="Stop moved up after T%d" % k, symbol=sym, qty=qty, price=lvl,
                                   note="T%d %.2f reached" % (k, g["t%d" % k]) + (" (stop = T%d minus %d)" % (k, tb) if tb else "")))
            if tr["exit_time"] or tr["exit_price"] is not None:
                orders.append(dict(time=tr["exit_time"], id=oid(), action="SELL", kind="Exit", symbol=sym, qty=qty, price=tr["exit_price"], note=tr["exit_reason"]))
        else:
            orders.append(dict(time=t0, id="-", action="SKIP", kind="Trade blocked", symbol=sym, qty=qty, price=g["entry"], note=reason))
        trades.append(tr)
    return trades, orders


def update(out, old, now, cfg=None):
    """Build today's dry run from out[tracker] and keep the history of earlier days."""
    cfg = cfg or CONFIG
    today = now.strftime("%Y-%m-%d")
    old = old or {}
    days = dict(old.get("days") or {})
    iso = now.isocalendar()
    week = lambda d: datetime.strptime(d, "%Y-%m-%d").isocalendar()[:2]
    week_before = sum(v.get("pnl", 0) for d, v in days.items() if d < today and week(d) == tuple(iso)[:2])
    name = next((i.get("name") or i.get("label") for i in (out.get("indices") or []) + (out.get("items") or []) if i.get("key") == cfg["index"]), cfg["index"])
    sigs = [s for s in (out.get(cfg["tracker"], {}).get(cfg["index"]) or []) if s.get("date") == today]
    trades, orders = build_day(sigs, cfg, week_before, today, cfg["index"])
    for tr in trades:
        tr.pop("_g", None)
    orders.sort(key=lambda o: (o["time"] or "00:00", o["id"]))
    allowed = [t for t in trades if t["status"] == "ALLOWED"]
    realised = round(sum(t["pnl"] for t in allowed if not t["open"]), 2)
    unreal = round(sum(t["pnl"] for t in allowed if t["open"]), 2)
    day_pnl = round(realised + unreal, 2)
    days[today] = dict(pnl=day_pnl, realised=realised, trades=len(allowed), blocked=len(trades) - len(allowed))
    for d in sorted(days)[:-40]:
        del days[d]
    halted = next((t for t in trades if t["status"] == "BLOCKED"), None)
    return dict(dry_run=DRY_RUN, updated=now.strftime("%H:%M"), date=today, config=dict(
        index=cfg["index"], index_name=name, tracker=cfg["tracker"], strike_no=cfg["strike_no"], lots=cfg["lots"],
        qty=cfg["lot_qty"].get(cfg["index"], 1) * cfg["lots"], daily_limit=cfg["daily_limit"], weekly_limit=cfg["weekly_limit"],
        max_stopouts_in_row=cfg["max_stopouts_in_row"], enabled=cfg["enabled"], unit=cfg.get("unit", "qty"), market=cfg.get("market", "NSE")),
        trades=trades, orders=orders, realised=realised, unrealised=unreal, day_pnl=day_pnl, week_pnl=round(week_before + day_pnl, 2),
        halted_at=halted["time"] if halted else None, halted_reason=halted["reason"] if halted else "", days=days)


def update_mcx(out, old, now):
    """Same dry run for the MCX options (reads otrack4 of commodities.json)."""
    return update(out, old, now, MCX_CONFIG)
