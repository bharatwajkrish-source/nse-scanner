"""Exit slippage for the option paper trades (agreed with the user on 14 Dec 2026).

A real order rarely fills exactly at the stop / target / trail level or at the last traded price, so every option exit
is counted 0.5% worse: a bought option is sold 0.5% lower, a sold option is bought back 0.5% higher.
The level the tracker saw is kept in exit_raw; the adjusted price goes in exit_price (what the pages use for profit).
Safe to run on every save: a leg already adjusted is left alone, and re-adjusted only if the tracker changed its exit."""

SLIP = 0.005


def _leg(g, sold):
    ep = g.get("exit_price")
    if ep is None or g.get("entry") is None:
        return
    if g.get("slip_adj") is not None and abs(float(ep) - float(g["slip_adj"])) < 1e-9:
        return                                   # already done
    raw = float(ep)
    adj = round(raw * (1 + SLIP) if sold else raw * (1 - SLIP), 2)
    g["exit_raw"], g["exit_price"], g["slip_adj"] = raw, adj, adj


def _walk(o, sold=False):
    if isinstance(o, dict):
        if "entry" in o and "exit_price" in o:
            _leg(o, sold)
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                _walk(v, sold or k == "sh")
    elif isinstance(o, list):
        for v in o:
            _walk(v, sold)


def apply(out, prefixes):
    """Adjust every option leg under the top-level keys that start with one of `prefixes`."""
    for k, v in out.items():
        if any(k.startswith(p) for p in prefixes):
            _walk(v)
