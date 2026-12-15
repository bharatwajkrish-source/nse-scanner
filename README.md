# SMP SCANNERS (NSE + MCX scanner, paper trading only)

The app: **https://smpscanners.in** (GitHub Pages custom domain, built from the main branch; the old address
https://bharatwajkrish-source.github.io/nse-scanner/ forwards there). Domain from GoDaddy, DNS: 4 A records to GitHub Pages
and www CNAME to bharatwajkrish-source.github.io; the CNAME file in this repo holds the domain - do not delete it.
Scans run in GitHub Actions with the Fyers API (secrets FYERS_APP_ID, FYERS_TOKEN) and send Telegram alerts
(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID). No orders are ever sent: every trade in the app is a paper trade.

Live mode (Dhan / Fyers prices through Netlify functions) was removed on 14 Dec 2026; the files token.mjs, live.mjs
and package.json are gone. The old Netlify site is no longer used.

## Daily routine (Fyers + GitHub)
1. ~9:20 AM: get a new Fyers token (Colab) and update the GitHub secret `FYERS_TOKEN`.
2. Actions -> NSE scan -> Run workflow -> tick **loop** only (scans every ~10 min until 4:20 PM IST). Start a second loop run at ~2:30 PM.
3. Tick **full** only when history/chart data must be rebuilt (it also runs automatically after the close).

## Where the scan data lives (the `data` branch)
The workflows save their results (results, charts, journal, history, base, top5, swing, ohlc/, options, commodities,
morning, portfolio) to the **`data` branch**, not to main. That branch is always a single commit that is replaced at
every save, so the frequent updates no longer fill the history of main or trigger Netlify / GitHub Pages builds.
The pages read the files from `raw.githubusercontent.com/.../data/`. The live charts stay on the `live` branch.
- The last save of the previous day is kept on the **`data-prev`** branch. To roll back a broken file, copy it from there.
- The logic is in `.github/scripts/data.sh`. Each scan first restores its own files from `data`, then saves them back.
- To see the files: switch the branch selector on GitHub to `data`.

## Pages in the app
Filters and table (RSI, 20/50-day average, 52-week high/low, Open=Low/High), Intraday plan (opening-range breakout levels), Chart (3/5/15/60 min for top gainers, Day/Week/Month/1 Year for all stocks, from `ohlc/`), Day-wise performance, Track record.
Not trading advice. Levels are indicative.

## Options page (Nifty & Sensex option buying helper)
`options.html` + `options_scan.py` + `.github/workflows/options.yml`. Each morning (after updating FYERS_TOKEN):
Actions -> **Options scan** -> Run workflow (loop ticked). It refreshes `options.json` about every 3 minutes until 3:30 PM IST.
Shows Call / Put / Wait for Nifty and Sensex and the ATM, ATM+1, ATM+2, ATM+3 strikes with premiums. Indicative only.
