#!/usr/bin/env python3
"""Generate today's Fyers access token (run once each morning on your computer).
   pip install requests
   python fyers_token.py
It asks for your App ID and Secret ID (typed here, never saved), prints a login link, then asks you to
paste the web address you are sent to after logging in. It prints the access token to copy into GitHub."""
import getpass
import hashlib
import re
import sys
from urllib.parse import quote

import requests

REDIRECT = "https://trade.fyers.in/api-login/redirect-uri/index.html"
BASE = "https://api-t1.fyers.in/api/v3"

app_id = input("App ID (e.g. ABCD1234E5-100): ").strip()
secret = getpass.getpass("Secret ID (hidden): ").strip()
print("\n1) Open this link, log in to Fyers (PIN/TOTP):\n")
print(f"{BASE}/generate-authcode?client_id={app_id}&redirect_uri={quote(REDIRECT, safe='')}&response_type=code&state=scan\n")
url = input("2) After login, copy the full address from the browser bar and paste it here:\n").strip()
m = re.search(r"auth_code=([^&]+)", url)
if not m:
    sys.exit("No auth_code found in that address.")
r = requests.post(f"{BASE}/validate-authcode", json={
    "grant_type": "authorization_code",
    "appIdHash": hashlib.sha256(f"{app_id}:{secret}".encode()).hexdigest(),
    "code": m.group(1)}, timeout=30)
j = r.json()
if j.get("access_token"):
    token = j["access_token"]
    print("\nACCESS TOKEN (copy all of it into the GitHub secret FYERS_TOKEN):\n")
    print(token)
    # Optional: if depth-worker.txt exists (line 1 = Worker URL, line 2 = admin secret),
    # also push today's token to the live-depth Worker so it stays authenticated. See depth-worker/SETUP.md.
    try:
        import os
        cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "depth-worker.txt")
        if os.path.exists(cfg):
            lines = [x.strip() for x in open(cfg) if x.strip()]
            if len(lines) >= 2:
                wr = requests.post(lines[0].rstrip("/") + "/token",
                                   headers={"x-admin": lines[1]},
                                   json={"app_id": app_id, "token": token}, timeout=20)
                print("\n\u2713 Sent to live-depth Worker." if wr.ok else f"\n\u26a0 Depth Worker said: {wr.status_code} {wr.text[:120]}")
    except Exception as e:
        print(f"\n\u26a0 Could not reach the depth Worker ({e}); market depth will be stale until this works.")
else:
    sys.exit(f"Failed: {j}")
