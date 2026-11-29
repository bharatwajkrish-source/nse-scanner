# NSE Scanner (Netlify + GitHub Actions)

Upload ALL files in this folder to your GitHub repo (replace existing ones).
The workflow file must live at .github/workflows/scan.yml - if the web upload skips
the .github folder, create it with Add file > Create new file and paste scan-workflow.yml.

Then: Actions tab > Daily NSE scan > Run workflow. Netlify serves index.html;
the page reads results.json / history.json from GitHub, so data refreshes without redeploys.

Schedule: daily 4:00 PM IST. For intraday refresh, use the cron line shown in the workflow comment.
