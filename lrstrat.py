"""SPM strategy: low-risk option buying (paper), from the user's script of 16 Dec 2026, with the user's changes:
risk Rs 1,500 per trade, Rs 3,000 maximum loss per day, reward:risk 1:2 with three targets T1/T2/T3 and a trailing stop.

Signal on the last COMPLETED 3-minute index candle (nothing repaints):
  BUY CALL: EMA9 > EMA21, close > VWAP, RSI 52-68, close above the high of the previous 5 candles
  BUY PUT : EMA9 < EMA21, close < VWAP, RSI 32-48, close below the low of the previous 5 candles
Index stop distance = the candle's own range to the close, kept between 0.6 and 1.0 x ATR(14)  (= R).
Targets on the index: T1 = 1R, T2 = 2R (the 1:2), T3 = 3R.
Trade: the at-the-money option of that side. Lots = Rs 1,500 / (option risk per lot), option risk ~ 0.5 x index R (ATM delta).
Booking: a third of the lots at T1 (stop moves to entry), a third at T2 (stop moves to T1), the rest at T3 (2 lots: 1 at T1, 1 at T3; 1 lot: at T3).
Also closed when the trade's loss reaches Rs 1,500, at 3:15 pm, or when the day's loss reaches Rs 3,000 (no more trades that day).
No new trade while the page marks the market SIDEWAYS. At most 2 trades a day, one at a time, new entries 9:15 am to 2:45 pm. VWAP = the scan's index-level VWAP (indices have no volume)."""
RISK_RS = 1500
DAY_LOSS_RS = 3000
MAX_TRADES = 2
DELTA = 0.5


def _ema(x, n):
    k, e, out = 2 / (n + 1), None, []
    for v in x:
        e = v if e is None else v * k + e * (1 - k)
        out.append(e)
    return out


def _wilder(x, n):
    a, e, out = 1 / n, None, []
    for v in x:
        e = v if e is None else a * v + (1 - a) * e
        out.append(e)
    return out


def signal(o, h, l, c, vwap):
    """Lists of completed candles (several days, oldest first). Returns dict or None."""
    n = len(c)
    if n < 30 or vwap is None:
        return None
    e9, e21 = _ema(c, 9), _ema(c, 21)
    d = [0] + [c[i] - c[i - 1] for i in range(1, n)]
    ag, al = _wilder([max(x, 0) for x in d], 14), _wilder([max(-x, 0) for x in d], 14)
    rsi = 100 - 100 / (1 + ag[-1] / al[-1]) if al[-1] > 0 else 100
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, n)]
    atr = _wilder(tr, 14)[-1]
    ph, pl = max(h[-6:-1]), min(l[-6:-1])
    x = c[-1]
    if atr <= 0:
        return None
    if e9[-1] > e21[-1] and x > vwap and 52 <= rsi <= 68 and x > ph:
        r = min(max(0.6 * atr, min(atr, x - l[-1])), atr)
        return dict(side="CE", e=x, r=r, rsi=round(rsi, 1), atr=round(atr, 2))
    if e9[-1] < e21[-1] and x < vwap and 32 <= rsi <= 48 and x < pl:
        r = min(max(0.6 * atr, min(atr, h[-1] - x)), atr)
        return dict(side="PE", e=x, r=r, rsi=round(rsi, 1), atr=round(atr, 2))
    return None


def _split(n):
    """lots booked at T1, T2, T3: thirds, any extra lot rides to T3; 2 lots = 1 at T1 + 1 at T3; 1 lot = all at T3"""
    if n <= 1:
        return [0, 0, n]
    if n == 2:
        return [1, 0, 1]
    return [n // 3, n // 3, n - 2 * (n // 3)]


def update(prev, key, spot, atm, prem_of, lot, now, sig, bar_t, stale=False):
    """prev: list of trades. prem_of(side, strike) -> option price now or None. Returns the new list."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    T = [t for t in (prev or []) if t.get("date") == today]

    def pnl(t, p=None):
        done = sum(b["q"] * (b["p"] - t["pe"]) for b in t["book"])
        left = t["qty"] - sum(b["q"] for b in t["book"])
        return done + (left * ((p if p is not None else t.get("pn", t["pe"])) - t["pe"]) if t["status"] == "Open" else 0)

    def close(t, p, why):
        left = t["qty"] - sum(b["q"] for b in t["book"])
        if left > 0:
            t["book"].append(dict(at=hm, why=why, q=left, p=p))
        t["status"], t["exit_at"], t["why"] = "Closed", hm, why

    for t in T:
        if t["status"] != "Open" or spot is None:
            continue
        p = prem_of(t["side"], t["k"])
        if p is not None:
            t["pn"] = p
        p = t.get("pn", t["pe"])
        up = t["side"] == "CE"
        hit = (lambda lvl: spot >= lvl) if up else (lambda lvl: spot <= lvl)
        lost = (lambda lvl: spot <= lvl) if up else (lambda lvl: spot >= lvl)
        parts = _split(t["lots"])
        if lost(t["sl"]):
            close(t, p, "Trailing stop" if t["stage"] else "Stop loss")
        else:
            for i, (nm, lvl) in enumerate((("T1", t["t1"]), ("T2", t["t2"]), ("T3", t["t3"]))):
                if t["stage"] == i and hit(lvl):
                    q = parts[i] * lot if i < 2 else t["qty"] - sum(b["q"] for b in t["book"])
                    if q > 0:
                        t["book"].append(dict(at=hm, why=nm, q=q, p=p))
                    t["stage"] = i + 1
                    t["sl"] = t["e"] if i == 0 else t["t1"] if i == 1 else t["sl"]
                    if i == 2 or sum(b["q"] for b in t["book"]) >= t["qty"]:
                        t["status"], t["exit_at"], t["why"] = "Closed", hm, nm + " hit"
                        break
        if t["status"] == "Open" and pnl(t, p) <= -RISK_RS:
            close(t, p, "Max loss Rs 1,500")
        if t["status"] == "Open" and hm >= "15:15":
            close(t, p, "3:15 pm exit")
    day = sum(pnl(t) for t in T)
    if day <= -DAY_LOSS_RS:
        for t in T:
            if t["status"] == "Open":
                close(t, t.get("pn", t["pe"]), "Day loss limit Rs 3,000")
    # new trade
    if sig and not stale and "09:15" <= hm <= "14:45" and len(T) < MAX_TRADES and day > -DAY_LOSS_RS \
       and not any(t["status"] == "Open" for t in T) and not any(t.get("bar") == bar_t for t in T) and atm is not None:
        pe = prem_of(sig["side"], atm)
        if pe:
            risk_lot = DELTA * sig["r"] * lot
            lots = int(RISK_RS // risk_lot) if risk_lot > 0 else 0
            if lots >= 1:
                s, r = 1 if sig["side"] == "CE" else -1, sig["r"]
                e = sig["e"]
                T.append(dict(date=today, time=hm, bar=bar_t, side=sig["side"], k=atm, lot=lot, lots=lots, qty=lots * lot, pe=pe, pn=pe,
                              e=round(e, 2), r=round(r, 2), sl=round(e - s * r, 2), sl0=round(e - s * r, 2),
                              t1=round(e + s * r, 2), t2=round(e + s * 2 * r, 2), t3=round(e + s * 3 * r, 2),
                              rsi=sig["rsi"], atr=sig["atr"], stage=0, book=[], status="Open"))
    for t in T:
        t["pnl"] = round(pnl(t), 0)
    return T
