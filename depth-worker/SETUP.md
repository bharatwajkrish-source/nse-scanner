# Live market-depth setup (one time, ~15 minutes)

This puts a tiny free server (a "Cloudflare Worker") between your pages and Fyers so the pages can show
the **live** 5-level order book. Your Fyers token stays on the Worker and is never sent to the browser.

You do this **once**. After that, `fyers_token.py` keeps the Worker authenticated automatically each morning.

---

## 1. Make a Cloudflare account (free)
1. Go to **dash.cloudflare.com/sign-up**, sign up, verify your email.

## 2. Create the Worker
1. Left menu → **Compute (Workers)** → **Workers & Pages** → **Create** → **Create Worker**.
2. Name it e.g. `smp-depth`. Click **Deploy** (it deploys a placeholder).
3. Click **Edit code** (top right). Delete everything in the editor.
4. Open **depth-worker/worker.js** from your repo, copy **all** of it, paste it into the editor.
5. Click **Deploy**.

## 3. Create a KV store (holds the daily token)
1. Workers & Pages → **KV** → **Create a namespace** → name it `TOKENS` → **Add**.
2. Open your `smp-depth` Worker → **Settings** → **Bindings** → **Add** → **KV namespace**.
   - Variable name: **`TOKENS`** (exactly)
   - KV namespace: pick the `TOKENS` one → **Deploy**.

## 4. Add two settings (Variables)
In the Worker → **Settings** → **Variables and Secrets** → **Add**:
- **`ADMIN_SECRET`** — type a long random password (e.g. 30+ random letters/numbers). **Keep a copy.** Mark it a *Secret*.
- **`ALLOW_ORIGIN`** — set to `https://smpscanners.in` (use `*` only while testing).

Click **Deploy**.

## 5. Get the Worker URL
At the top of the Worker page you'll see its address, like
`https://smp-depth.<your-name>.workers.dev`. **Copy it.**

Test it: open `https://smp-depth.<your-name>.workers.dev/health` in a browser →
you should see `{"s":"ok","hasToken":false}` (false is expected until step 6).

## 6. Make the morning token reach the Worker automatically
In the **same folder as `fyers_token.py`** on your computer, create a file named **`depth-worker.txt`** with
exactly two lines:
```
https://smp-depth.<your-name>.workers.dev
<the ADMIN_SECRET you chose in step 4>
```
From tomorrow, when you run `fyers_token.py` it will print **"✓ Sent to live-depth Worker."** and
`/health` will show `"hasToken":true`.

(If you want it working **today**, just run `fyers_token.py` again now after creating `depth-worker.txt`.)

## 7. Tell the scanner the Worker URL
On the scanner (options or commodities page) there is a **"Live depth"** box. Paste the Worker URL there once.
It's saved in your browser. Done — the order book goes live.

---

### Notes
- The Worker is **free** for this traffic (Cloudflare's free tier is 100,000 requests/day; polling every ~3s
  for a few hours is well under that).
- Only the **order book** is exposed, for valid NSE/MCX symbols, read-only. Your token never leaves the Worker.
- If depth stops updating, open `/health` — if `hasToken` is false, re-run `fyers_token.py`.
