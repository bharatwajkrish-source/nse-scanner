// Live NSE quotes via Dhan Market Quote API. Runs on Netlify's servers, so your Dhan
// token never reaches the browser. The page calls /.netlify/functions/live every few seconds.
const DHAN = "https://api.dhan.co/v2/marketfeed/quote";
const REPO = process.env.GH_REPO || "bharatwajkrish-source/nse-scanner";
let baseCache = null, baseAt = 0;

const json = (o, status = 200) =>
  new Response(JSON.stringify(o), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store" },
  });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pct = (a, b) => (b > 0 ? +((a / b - 1) * 100).toFixed(2) : null);

async function creds() {
  try {
    const { getStore } = await import("@netlify/blobs");
    const v = await getStore({ name: "dhan-config", consistency: "strong" }).get("dhan", { type: "json" });
    if (v && v.token) return v;
  } catch (e) { /* blobs not available - fall back to env vars */ }
  if (process.env.DHAN_ACCESS_TOKEN)
    return { clientId: process.env.DHAN_CLIENT_ID, token: process.env.DHAN_ACCESS_TOKEN };
  return null;
}

async function loadBase() {
  if (baseCache && Date.now() - baseAt < 30 * 60 * 1000) return baseCache;
  const r = await fetch(
    `https://raw.githubusercontent.com/${REPO}/main/base.json?t=${Math.floor(Date.now() / 300000)}`
  );
  if (!r.ok) throw new Error("base.json not found in GitHub - run the 'NSE scan' workflow once (Actions tab)");
  baseCache = await r.json();
  baseAt = Date.now();
  return baseCache;
}

export default async (req) => {
  const pw = process.env.APP_PASSWORD;
  if (!pw) return json({ error: "APP_PASSWORD is not set in Netlify environment variables" }, 500);
  if (req.headers.get("x-app-key") !== pw) return json({ error: "Wrong app password" }, 401);

  const c = await creds();
  if (!c) return json({ error: "No Dhan token saved yet - save it in the Live box on the page" }, 400);

  let base;
  try { base = await loadBase(); } catch (e) { return json({ error: String(e.message || e) }, 502); }

  const min = Number(new URL(req.url).searchParams.get("min") ?? 3);
  const entries = Object.entries(base.s); // [symbol, [id, prev, c5, c21, c63, c126, c250, avgvol]]
  const idToSym = {};
  for (const [s, a] of entries) idToSym[a[0]] = s;
  const ids = entries.map(([, a]) => a[0]);

  const quotes = {};
  for (let i = 0; i < ids.length; i += 1000) {
    if (i) await sleep(1100); // Dhan quote limit: 1 request per second
    const r = await fetch(DHAN, {
      method: "POST",
      headers: {
        "access-token": c.token,
        "client-id": String(c.clientId || ""),
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ NSE_EQ: ids.slice(i, i + 1000) }),
    });
    if (!r.ok) {
      const t = await r.text();
      return json({ error: `Dhan API ${r.status}: ${t.slice(0, 200)} (token expired? Data API plan active?)` }, 502);
    }
    Object.assign(quotes, ((await r.json()) || {}).data?.NSE_EQ || {});
  }
  const total = Object.keys(quotes).length;
  if (!total) return json({ error: "Dhan returned no quotes - token expired or Data API plan inactive?" }, 502);

  const rows = [];
  for (const [id, q] of Object.entries(quotes)) {
    const s = idToSym[id];
    if (!s) continue;
    const [, prev, c5, c21, c63, c126, c250, av] = base.s[s];
    const ltp = +q.last_price || 0;
    if (ltp <= 0 || !prev) continue;
    const d1 = pct(ltp, prev);
    if (d1 === null || d1 < min) continue;
    const buy = q.depth?.buy || [], sell = q.depth?.sell || [];
    const bq = buy.reduce((t, x) => t + (x.quantity || 0), 0) || q.buy_quantity || 0;
    const sq = sell.reduce((t, x) => t + (x.quantity || 0), 0) || q.sell_quantity || 0;
    const bb = (buy.find((x) => x.price > 0) || {}).price || 0;
    const ba = (sell.find((x) => x.price > 0) || {}).price || 0;
    const vol = +q.volume || 0, vw = +q.average_price || 0;
    const ucl = +q.upper_circuit_limit || 0, lcl = +q.lower_circuit_limit || 0;
    rows.push({
      s, ltp, d1, w1: pct(ltp, c5), m1: pct(ltp, c21), m3: pct(ltp, c63), m6: pct(ltp, c126), y1: pct(ltp, c250),
      vol, rvol: av > 0 ? +(vol / av).toFixed(1) : null, vw: vw > 0 ? pct(ltp, vw) : null,
      imb: bq + sq > 0 ? +(((bq - sq) / (bq + sq)) * 100).toFixed(1) : null, bb, ba,
      lock: ucl && ltp >= ucl * 0.999 ? "UC" : lcl && ltp <= lcl * 1.001 ? "LC" : "",
    });
  }
  rows.sort((a, b) => b.d1 - a.d1);
  return json({ ts: Date.now(), asof: base.asof, total, rows });
};
