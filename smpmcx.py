"""SMP: MCX Gold Mini option buying (paper), from the user's FYERS package of 16 Dec 2026 (mcx_strategy / risk / paper_engine / scanner).
Signal on COMPLETED 3-minute Gold Mini futures candles (the forming candle is never used):
  CALL: EMA9 > EMA21, close > session VWAP (futures volume), RSI14 52-68, close above the high of the previous 5 candles, ATR/price >= MIN_ATR_PCT
  PUT : EMA9 < EMA21, close < VWAP, RSI14 32-48, close below the low of the previous 5 candles
Option: nearest-expiry at-the-money Gold Mini option of that side. Entry at ask (or LTP) + slippage.
Stop = entry - INITIAL_STOP_ATR x option ATR (1-minute option candles; if not enough candles: 2% of premium, at least 1%).
Target = entry + TARGET_R x (entry - stop). Trailing stop only moves up: high-water - TRAIL_ATR x option ATR.
A stop/target crossed between scans is filled at the next observed bid (or LTP) less slippage, not at the level.
Risk: Rs 1,500 a trade (less a 10% buffer, cost reserve included per lot), Rs 3,000 day loss, 2 trades a day, one open at a time,
entries 9:30 am to 10:30 pm, square-off 11:15 pm, spread above 5% skipped. Costs Rs 40 an order are taken off the P&L.
The user's config.json was not included, so the numbers marked (*) are my defaults; change them here."""
from math import floor

CFG = dict(risk_per_trade=1500, risk_buffer_pct=0.10, max_daily_loss=3000, max_trades_per_day=2,
           initial_stop_atr=1.5,      # (*)
           trailing_atr=2.0,          # (*)
           target_r_multiple=1.5,     # as the README
           slippage_points=0.5,       # (*) premium points
           estimated_cost_per_order=40,   # (*) rupees
           max_spread_pct=0.05,       # (*)
           min_atr_pct=0.0002,        # (*)
           entry_start="09:30", last_entry="22:30", square_off="23:15")


def _ema(x, n):
    k, e, o = 2 / (n + 1), None, []
    for v in x:
        e = v if e is None else v * k + e * (1 - k)
        o.append(e)
    return o


def _wil(x, n):
    a, e, o = 1 / n, None, []
    for v in x:
        e = v if e is None else a * v + (1 - a) * e
        o.append(e)
    return o


def signal(df):
    """df: completed 3-minute futures candles (several days, IST index, Open/High/Low/Close/Volume)."""
    if df is None or len(df) < 30:
        return None
    h, l, c, v = [list(map(float, df[k])) for k in ("High", "Low", "Close", "Volume")]
    days = [x.date() for x in df.index]
    pv = vv = 0.0
    vw = None
    for i in range(len(c)):
        if i == 0 or days[i] != days[i - 1]:
            pv = vv = 0.0
        tp = (h[i] + l[i] + c[i]) / 3
        pv += tp * v[i]
        vv += v[i]
        vw = pv / vv if vv > 0 else None
    if vw is None:
        return None
    e9, e21 = _ema(c, 9), _ema(c, 21)
    d = [0] + [c[i] - c[i - 1] for i in range(1, len(c))]
    up, dn = _wil([max(x, 0) for x in d], 14)[-1], _wil([max(-x, 0) for x in d], 14)[-1]
    rsi = 100 - 100 / (1 + up / dn) if dn > 0 else 50
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
    atr = _wil(tr, 14)[-1]
    ph, pl, x = max(h[-6:-1]), min(l[-6:-1]), c[-1]
    info = dict(bar=df.index[-1].strftime("%H:%M"), day=str(days[-1]), close=round(x, 2), vwap=round(vw, 2), rsi=round(rsi, 1),
                e9=round(e9[-1], 2), e21=round(e21[-1], 2), atr=round(atr, 2), ph=round(ph, 2), pl=round(pl, 2), side=None)
    if atr / x < CFG["min_atr_pct"]:
        return info
    if e9[-1] > e21[-1] and x > vw and 52 <= rsi <= 68 and x > ph:
        info["side"] = "CE"
    elif e9[-1] < e21[-1] and x < vw and 32 <= rsi <= 48 and x < pl:
        info["side"] = "PE"
    return info


def _opt_atr(cd, ltp):
    a = None
    try:
        if cd is not None and len(cd) >= 15:
            h, l, c = list(map(float, cd["High"])), list(map(float, cd["Low"])), list(map(float, cd["Close"]))
            tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
            a = _wil(tr, 14)[-1]
    except Exception:
        a = None
    if not a:
        a = ltp * 0.02
    return max(a, ltp * 0.01)


def update(st, now, sig, rows, quotes, mult, opt_candles):
    """st: saved state {"date", "trades": [...], "last_bar"}. rows: {"CE": [ATM rows], "PE": [...]} with symbol/strike.
    quotes(symbols) -> {symbol: {lp, bid, ask}}; opt_candles(symbol) -> 1-minute candles DataFrame or None."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    st = st if isinstance(st, dict) and st.get("date") == today else {"date": today, "trades": [], "last_bar": None, "log": []}
    T, C = st["trades"], CFG
    slip, cost = C["slippage_points"], C["estimated_cost_per_order"]
    st["sig"] = sig

    def note(s):
        st.setdefault("log", []).append(f"{hm} {s}")
        del st["log"][:-15]

    # monitor the open position
    for t in T:
        if t["status"] != "Open":
            continue
        q = quotes([t["sym"]]).get(t["sym"]) or {}
        ltp, bid = q.get("lp"), q.get("bid")
        if not ltp:
            continue
        t["now"], t["seen"] = ltp, hm
        why = "Stop crossed" if ltp <= t["stop"] else "Target crossed" if ltp >= t["tgt"] else "Square-off 11:15 pm" if hm >= C["square_off"] else None
        if why:
            fill = max(0.05, float(bid if bid and bid > 0 else ltp) - slip)
            gross = (fill - t["entry"]) * t["qty"]
            t.update(status="Closed", exit=round(fill, 2), exit_at=hm, why=("Trailing stop" if why == "Stop crossed" and t["stop"] > t["stop0"] else why),
                     gross=round(gross, 0), costs=2 * cost, pnl=round(gross - 2 * cost, 0))
            continue
        t["hw"] = max(t["hw"], ltp)
        t["stop"] = round(max(t["stop"], t["hw"] - C["trailing_atr"] * t["atr"]), 2)
        t["pnl"] = round((ltp - t["entry"]) * t["qty"] - 2 * cost, 0)
    realized = sum(t.get("pnl", 0) for t in T if t["status"] == "Closed")
    # one decision per fresh completed 3-minute bar
    if sig and sig.get("bar") != st.get("last_bar") and sig.get("day") == today:
        st["last_bar"] = sig["bar"]
        side = sig.get("side")
        ok = side in ("CE", "PE") and C["entry_start"] <= sig["bar"] <= C["last_entry"] and realized > -C["max_daily_loss"] \
            and len(T) < C["max_trades_per_day"] and not any(t["status"] == "Open" for t in T)
        if ok:
            row = (rows.get(side) or [{}])[0]
            sym = row.get("symbol")
            q = quotes([sym]).get(sym) or {} if sym else {}
            ltp, bid, ask = q.get("lp"), q.get("bid"), q.get("ask")
            if not ltp:
                note(f"{side} signal: no option quote for {sym}")
            else:
                spread = (ask - bid) / ((ask + bid) / 2) if bid and ask and bid > 0 and ask > 0 else 0
                if spread > C["max_spread_pct"]:
                    note(f"{side} signal skipped: spread {spread * 100:.1f}% on {sym}")
                else:
                    atr = _opt_atr(opt_candles(sym), ltp)
                    est = float(ask or ltp)
                    stop = max(0.5, est - C["initial_stop_atr"] * atr)
                    tgt = est + C["target_r_multiple"] * (est - stop)
                    risk1 = max(0.0, est - stop) * mult + 2 * cost
                    lots = floor(C["risk_per_trade"] * (1 - C["risk_buffer_pct"]) / risk1) if risk1 > 0 else 0
                    if lots < 1:
                        note(f"{side} signal skipped: 1 lot risks Rs {risk1:,.0f}, more than the Rs 1,500 budget")
                    else:
                        fill = est + slip
                        T.append(dict(time=hm, bar=sig["bar"], side=side, sym=sym, k=row.get("strike"), lots=lots, qty=lots * mult,
                                      entry=round(fill, 2), stop=round(stop, 2), stop0=round(stop, 2), tgt=round(tgt, 2), atr=round(atr, 2),
                                      hw=round(fill, 2), now=ltp, fut=sig["close"], rsi=sig["rsi"], vwap=sig["vwap"], status="Open", pnl=-2 * cost))
                        note(f"BUY {side} {row.get('strike')} x{lots} at {fill:.2f}, stop {stop:.2f}, target {tgt:.2f}")
    st["day_pnl"] = round(sum(t.get("pnl", 0) for t in T), 0)
    return st
