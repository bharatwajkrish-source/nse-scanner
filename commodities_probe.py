"""One-off test: what does Fyers offer for MCX commodity OPTIONS? Writes probe_commodity_options.txt (no secrets are written)."""
import csv, io, os, re, sys, json, datetime as dt
import requests

OUT = []
def say(*a):
    line = " ".join(str(x) for x in a)
    print(line); OUT.append(line)

APP, TOK = os.environ.get("FYERS_APP_ID", ""), os.environ.get("FYERS_TOKEN", "")
HDR = {"Authorization": f"{APP}:{TOK}"}
WANT = ["GOLDM", "GOLD", "GOLDPETAL", "GOLDGUINEA", "SILVERM", "SILVERMIC", "SILVER", "CRUDEOIL", "CRUDEOILM", "NATURALGAS", "NATGASMINI", "COPPER", "ZINC"]

def main():
    say("Probe run:", dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"))
    # 1) Fyers symbol master for MCX
    rows = []
    for url in ("https://public.fyers.in/sym_details/MCX_COM.csv",):
        try:
            r = requests.get(url, timeout=60)
            say("symbol master", url, "HTTP", r.status_code, "bytes", len(r.content))
            if r.ok:
                rows = list(csv.reader(io.StringIO(r.text)))
        except Exception as e:
            say("symbol master failed:", e)
    say("rows in master:", len(rows))
    for x in rows[:2]:
        say("sample row:", x)
    opts = [x for x in rows if len(x) > 10 and re.search(r"(CE|PE)$", x[9] if len(x) > 9 else "")]
    say("option rows found:", len(opts))
    by = {}
    for x in opts:
        und = x[13] if len(x) > 13 else "?"
        by.setdefault(und, []).append(x)
    say("underlyings with options:", sorted(by))
    for und in sorted(by):
        L = by[und]
        exps = sorted({int(x[8]) for x in L if x[8].isdigit()})
        say(f"--- {und}: {len(L)} option contracts; expiries:",
            [dt.datetime.utcfromtimestamp(e).strftime("%Y-%m-%d") for e in exps][:8])
        strikes = sorted({float(x[15]) for x in L if x[15] not in ("", "-1.0", "-1")})
        if len(strikes) > 2:
            gaps = sorted({round(b - a, 2) for a, b in zip(strikes, strikes[1:])})
            say("   strikes:", strikes[0], "...", strikes[-1], "| count", len(strikes), "| gaps seen:", gaps[:6])
        say("   lot size:", sorted({x[3] for x in L})[:3], "| tick:", sorted({x[4] for x in L})[:3])
        for x in L[:3]:
            say("   sample:", x[9], "|", x[1], "| expiry", dt.datetime.utcfromtimestamp(int(x[8])).strftime("%Y-%m-%d"), "| strike", x[15], x[16])
    # futures names for reference
    fut = [x for x in rows if len(x) > 13 and x[9].endswith("FUT") and x[13] in WANT]
    say("futures (name, expiry):", sorted({(x[9]) for x in fut})[:40])
    # 2) option chain endpoint on a futures contract
    cands = []
    for und in ("GOLDM", "SILVERM"):
        f = sorted({x[9] for x in fut if x[13] == und})[:2]
        cands += f
    cands = cands or ["MCX:GOLDM26DECFUT", "MCX:SILVERM26DECFUT"]
    for sym in cands[:4]:
        try:
            r = requests.get("https://api-t1.fyers.in/data/options-chain-v3", params={"symbol": sym, "strikecount": 3}, headers=HDR, timeout=30)
            say("options-chain-v3", sym, "HTTP", r.status_code, r.text[:700].replace("\n", " "))
        except Exception as e:
            say("options-chain-v3", sym, "failed", e)
    # 3) quote of a few option tickers from the master (premium check)
    pick = [x[9] for und in ("GOLDM", "SILVERM", "CRUDEOIL") for x in by.get(und, [])[:2]]
    if pick:
        try:
            r = requests.get("https://api-t1.fyers.in/data/quotes", params={"symbols": ",".join(pick[:6])}, headers=HDR, timeout=30)
            say("quotes", pick[:6], "HTTP", r.status_code, r.text[:900].replace("\n", " "))
        except Exception as e:
            say("quotes failed", e)
    open("probe_commodity_options.txt", "w").write("\n".join(OUT)[:60000])

main()
