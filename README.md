# Sai — NSE Gainer Scanner (Netlify + GitHub Actions)

1. Create a new GitHub repo and push everything in this folder (keep the .github folder).
2. GitHub repo -> Actions tab -> "Daily NSE scan" -> Run workflow (creates results.json).
3. Netlify -> Add new site -> Import from Git -> pick the repo. No build command; publish directory ".".
4. Done. The Action reruns Mon-Fri at 4:00 PM IST; each commit auto-redeploys the site.

Test locally: pip install -r requirements.txt && python scan.py --json results.json
then: python -m http.server  (open http://localhost:8000)

If the NSE symbol list download is blocked from GitHub's servers, add a symbols.txt
(one symbol per line) and change the workflow command to: python scan.py --symbols symbols.txt --json results.json

Install as an app: open the site on your phone or computer and tap "Download app"
(on iPhone/iPad: Safari Share button -> Add to Home Screen).
