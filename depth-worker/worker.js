/* Live market-depth proxy for the SMP SCANNERS pages.
 * Runs on a free Cloudflare Worker. Holds your Fyers token server-side (never sent to the browser)
 * and returns the live 5-level order book for one symbol.
 *
 * Routes:
 *   GET  /depth?symbol=NSE:NIFTY...  -> { s, ts, book:{ bids, ask, totbuy, totsell, ltp, chp } }  (CORS)
 *   POST /token   header "x-admin: <ADMIN_SECRET>"   body {app_id, token}   -> stores today's token in KV
 *   GET  /health                                                             -> { s:"ok", hasToken }
 *
 * Bindings to set in the Cloudflare dashboard (see SETUP.md):
 *   KV namespace  bound as  TOKENS
 *   Variable/Secret  ADMIN_SECRET   (any long random string; also goes in your token-sync config)
 *   Variable  ALLOW_ORIGIN         (e.g. https://smpscanners.in ; use * only while testing)
 */
const FY = "https://api-t1.fyers.in/data/depth";

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const cors = {
      "Access-Control-Allow-Origin": env.ALLOW_ORIGIN || "*",
      "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
      "Access-Control-Allow-Headers": "content-type,x-admin",
      "Cache-Control": "no-store",
    };
    if (req.method === "OPTIONS") return new Response(null, { headers: cors });

    // --- daily token update (called by fyers_token.py each morning) ---
    if (url.pathname === "/token" && req.method === "POST") {
      if ((req.headers.get("x-admin") || "") !== env.ADMIN_SECRET)
        return j({ s: "error", msg: "unauthorized" }, 401, cors);
      const b = await req.json().catch(() => ({}));
      if (!b.app_id || !b.token) return j({ s: "error", msg: "need app_id and token" }, 400, cors);
      await env.TOKENS.put("fyers", b.app_id + ":" + b.token);
      return j({ s: "ok" }, 200, cors);
    }

    if (url.pathname === "/health") {
      const t = await env.TOKENS.get("fyers");
      return j({ s: "ok", hasToken: !!t }, 200, cors);
    }

    // --- live depth for one symbol ---
    if (url.pathname === "/depth") {
      const sym = (url.searchParams.get("symbol") || "").trim();
      if (!/^(NSE|BSE|MCX|NFO|BFO):/.test(sym)) return j({ s: "error", msg: "bad symbol" }, 400, cors);
      const auth = await env.TOKENS.get("fyers");
      if (!auth) return j({ s: "error", msg: "no token yet - run fyers_token.py" }, 503, cors);
      let r, data;
      try {
        r = await fetch(FY + "?symbol=" + encodeURIComponent(sym) + "&ohlcv_flag=1", { headers: { Authorization: auth } });
        data = await r.json();
      } catch (e) {
        return j({ s: "error", msg: "fyers unreachable" }, 502, cors);
      }
      const d = (data && data.d && data.d[sym]) || {};
      return j({
        s: data && data.s === "ok" ? "ok" : "error",
        msg: data && data.message,
        ts: Date.now(),
        sym,
        book: {
          bids: (d.bids || []).map((x) => ({ p: x.price, q: x.volume, o: x.ord })),
          ask: (d.ask || []).map((x) => ({ p: x.price, q: x.volume, o: x.ord })),
          totbuy: d.totalbuyqty, totsell: d.totalsellqty,
          ltp: d.ltp, chp: d.chp, o: d.o, h: d.h, l: d.l, c: d.c, v: d.v,
        },
      }, 200, cors);
    }

    return j({ s: "error", msg: "not found" }, 404, cors);
  },
};

function j(obj, status, cors) {
  return new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json", ...cors } });
}
