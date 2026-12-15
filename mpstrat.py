"""Market-profile strategy (paper only), added 15 Dec 2026 at the user's request.
Uses only yesterday's value area (VAH / VAL / POC) and today's COMPLETED candles, last candle only, so nothing repaints.
Three setups, each used at most once a day (per side where it has one):
  1. 80% rule     - opened outside yesterday's value area, came back inside and stayed inside for 30 minutes
                    -> trade to the other side of the value area; stop = back outside the edge it came in through
  2. Edge reject  - from inside the value area a candle pokes beyond VAH / VAL and closes back inside
                    -> trade back to yesterday's POC; stop = beyond that candle's extreme
  3. Acceptance   - closes outside yesterday's value area for 30 minutes in a row (the 30 minutes start with the first close outside)
                    -> trade with the break; target = one value-area width beyond the edge; stop = back inside the edge
Returns candidates [name, 'UP'/'DOWN', stop level, target level, once-a-day key]."""


def candidates(op, hi, lo, cl, yvah, yval, ypoc, bars30):
    n = len(cl)
    if n < 2 or not (yvah and yval and ypoc) or yvah <= yval:
        return []
    w = yvah - yval
    ins = lambda x: yval <= x <= yvah
    out = []
    o0, c, h, l = op[0], cl[-1], hi[-1], lo[-1]
    # 1) 80% rule: opened outside, and the last 30 minutes of closes are all inside, and the close just before them was not
    if n > bars30 and (o0 > yvah or o0 < yval):
        win = cl[-bars30:]
        if all(ins(x) for x in win) and not ins(cl[-bars30 - 1]):
            if o0 > yvah:
                out.append(["80% rule (opened above value, back inside)", "DOWN", round(yvah, 2), round(yval, 2), "80"])
            else:
                out.append(["80% rule (opened below value, back inside)", "UP", round(yval, 2), round(yvah, 2), "80"])
    # 2) value-area edge rejection: previous close inside, this candle went beyond the edge and closed back inside
    if n >= 2 and ins(cl[-2]) and ins(c):
        if h > yvah:
            out.append(["VAH rejection (back to POC)", "DOWN", round(h, 2), round(ypoc, 2), "rejH"])
        elif l < yval:
            out.append(["VAL rejection (back to POC)", "UP", round(l, 2), round(ypoc, 2), "rejL"])
    # 3) acceptance outside: exactly 30 minutes of closes outside on one side (fires once, when the 30 minutes complete)
    if n >= bars30:
        up = 0
        for x in reversed(cl):
            if x > yvah:
                up += 1
            else:
                break
        dn = 0
        for x in reversed(cl):
            if x < yval:
                dn += 1
            else:
                break
        if up == bars30:
            out.append(["Acceptance above value (breakout)", "UP", round(yvah, 2), round(yvah + w, 2), "accU"])
        elif dn == bars30:
            out.append(["Acceptance below value (breakdown)", "DOWN", round(yval, 2), round(yval - w, 2), "accD"])
    return out
