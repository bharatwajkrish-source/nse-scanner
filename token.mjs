// Saves your Dhan client id + access token (server-side, in Netlify Blobs) so you can
// renew an expired token from the page without redeploying.
import { getStore } from "@netlify/blobs";

const json = (o, status = 200) =>
  new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

export default async (req) => {
  const pw = process.env.APP_PASSWORD;
  if (!pw) return json({ error: "APP_PASSWORD is not set in Netlify environment variables" }, 500);
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  let b;
  try { b = await req.json(); } catch (e) { return json({ error: "Bad request" }, 400); }
  if (b.key !== pw) return json({ error: "Wrong app password" }, 401);
  if (!b.token || !b.clientId) return json({ error: "Enter both Client ID and access token" }, 400);
  await getStore({ name: "dhan-config", consistency: "strong" }).setJSON("dhan", {
    clientId: String(b.clientId).trim(),
    token: String(b.token).trim(),
    savedAt: new Date().toISOString(),
  });
  return json({ ok: true });
};
