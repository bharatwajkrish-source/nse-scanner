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
    print("\nACCESS TOKEN (copy all of it into the GitHub secret FYERS_TOKEN):\n")
    print(j["access_token"])
else:
    sys.exit(f"Failed: {j}")
