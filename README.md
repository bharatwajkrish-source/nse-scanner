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
