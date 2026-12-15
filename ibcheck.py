"""Initial Balance (IB) check, added 16 Dec 2026 at the user's request.
IB = high and low of the first hour (NSE 9:15-10:15, MCX 9:00-10:00). Once the first hour is over:
  - price broke out of the IB in the signal's direction  -> signal unchanged (the break confirms it)
  - price still inside the IB                            -> the signal can only be WEAK (range-bound risk)
  - price broke out of the IB AGAINST the signal         -> no trade: WAIT
Before the IB is complete the signal is unchanged."""
from datetime import date

START = date(2026, 12, 16)          # the check starts with the 16 Dec 2026 sessions


def levels(times, highs, lows, mkt="NSE"):
    """times: (hour, minute) of each of today's candles (candle start). Returns (ib_high, ib_low) or (None, None)."""
    a, b = ((9, 0), (10, 0)) if mkt == "MCX" else ((9, 15), (10, 15))
    hs = [h for t, h in zip(times, highs) if a <= t < b and h is not None]
    ls = [l for t, l in zip(times, lows) if a <= t < b and l is not None]
    return (round(max(hs), 2), round(min(ls), 2)) if hs and ls else (None, None)


def apply(signal, strength, price, ibh, ibl, now, mkt="NSE"):
    """signal: CE/PE (options) or BUY/SELL (MCX). Returns (signal, strength, note or None)."""
    if now.date() < START or ibh is None or ibl is None or price is None:
        return signal, strength, None
    done = (now.hour, now.minute) >= ((10, 0) if mkt == "MCX" else (10, 15))
    if not done:
        return signal, strength, f"IB still forming ({ibl:g} to {ibh:g}), check starts after the first hour"
    up, dn = signal in ("CE", "BUY"), signal in ("PE", "SELL")
    where = "above the IB high" if price > ibh else "below the IB low" if price < ibl else "inside the IB"
    rng = f"({ibl:g} to {ibh:g})"
    if not (up or dn):
        return signal, strength, f"IB: price {where} {rng}"
    if (up and price < ibl) or (dn and price > ibh):
        return "WAIT", "", f"IB: price {where} {rng}, against the {'buy' if up else 'sell'} side, so no trade"
    if ibl <= price <= ibh:
        return signal, "weak", f"IB: price {where} {rng}, so the signal is kept WEAK"
    return signal, strength, f"IB: price {where} {rng}, confirms the signal"
