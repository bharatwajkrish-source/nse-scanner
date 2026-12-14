# NSE Scanner (Netlify + GitHub Actions + optional live Dhan mode)

Upload ALL files/folders here to your GitHub repo (replace existing ones), including the
netlify/ folder and package.json. Put the text of scan-workflow.yml into .github/workflows/scan.yml.

Live mode setup (Netlify):
1. Site configuration > Environment variables > add APP_PASSWORD (any strong password). Do this BEFORE deploying.
2. After the GitHub upload, Netlify redeploys. Deploys > Functions should list "live" and "token".
3. GitHub > Actions > NSE scan > Run workflow (creates base.json).
4. Open the app > Live mode box: enter the app password, open "Save / renew Dhan token",
   enter Dhan Client ID + access token, Save, then choose Data = Live (Dhan).
Renew the Dhan token on the page whenever it expires - no redeploy needed.

## Live mode with Fyers (free)
1. Netlify site must be linked to the GitHub repo (functions folder: netlify/functions) and have the env var APP_PASSWORD.
2. In the page: Live box -> choose "Live (Fyers)", type the app password, open "Save / renew token", enter the
   Fyers App ID + today's access token (from fyers_token.py), tap Save token.
3. Prices refresh about every 20-30 s for the 600 most liquid stocks (Fyers free limit: 50 requests/minute).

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
