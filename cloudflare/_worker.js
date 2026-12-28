// The website is whatever is on the main branch: a new issue is one commit, and nothing has to be deployed for it.
// Order of trust: fresh from GitHub, then the last good copy, then the copy that was deployed with this worker. A reader never sees an error page because GitHub is slow.
const SOURCE = "https://raw.githubusercontent.com/Royc4515/all-u-need/main";
const TYPES = { html: "text/html; charset=utf-8", json: "application/json; charset=utf-8", png: "image/png", txt: "text/plain; charset=utf-8", woff2: "font/woff2" };
// don't touch / only these paths exist: without the list, this address would hand out any file in the repository
const OPEN = /^\/(index\.html|og\.png|robots\.txt|data\/(index|site)\.json|data\/(issues|pics)\/[\w-]{1,60}\.json|fonts\/[\w-]{1,60}\.woff2)$/;
// ops-hub is the publisher's own counter and letters box; nothing else outside this address is loaded or called
const RULES = "default-src 'none'; script-src 'unsafe-inline' https://ops-hub-royc.vercel.app; style-src 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self' https://ops-hub-royc.vercel.app; form-action https://buttondown.com; base-uri 'none'; frame-ancestors 'none'";
const wrap = (body, path, age) => { const type = TYPES[path.split(".").pop()], h = { "content-type": type, "cache-control": `public, max-age=${age}`, "x-content-type-options": "nosniff", "referrer-policy": "strict-origin-when-cross-origin" }; if (path.endsWith(".html")) h["content-security-policy"] = RULES; return new Response(body, { headers: h }); };
// a half-written file on GitHub must not replace a good one
const sound = (path, buf) => { if (path.endsWith(".json")) { try { JSON.parse(new TextDecoder().decode(buf)); return true; } catch { return false; } } return buf.byteLength > 200 || path.endsWith(".txt"); };
const none = () => new Response("", { status: 404, headers: { "cache-control": "no-store" } }); // never remembered: the file may arrive a second later
export default {
  async fetch(req, env, ctx) {
    if (req.method !== "GET" && req.method !== "HEAD") return new Response("", { status: 405 });
    const url = new URL(req.url), path = url.pathname === "/" ? "/index.html" : url.pathname;
    if (!OPEN.test(path)) return /\.\w+$/.test(path) ? none() : Response.redirect(url.origin + "/", 302);
    const cache = caches.default, key = new Request(url.origin + path), hit = await cache.match(key); if (hit) return hit;
    // don't touch / twice: GitHub now and then fails a single request, and one missing file means a reader gets last week's issue
    for (const wait of [0, 350]) try {
      if (wait) await new Promise(go => setTimeout(go, wait));
      const r = await fetch(SOURCE + path, { signal: AbortSignal.timeout(5000) });
      if (r.ok) { const buf = await r.arrayBuffer(); if (sound(path, buf)) { const res = wrap(buf, path, path.startsWith("/fonts/") ? 2592000 : 300); ctx.waitUntil(Promise.all([cache.put(key, res.clone()), keep(env, path, buf, r.headers.get("etag"))])); return res; } }
      else if (r.status === 404 && path.startsWith("/data/pics/")) return none();
    } catch {}
    const old = env.LAST && await env.LAST.get(path, "arrayBuffer").catch(() => null); if (old) { const res = wrap(old, path, 60); ctx.waitUntil(cache.put(key, res.clone())); return res; } // held for a minute, so that readers do not all wait for a GitHub that is down
    const own = await env.ASSETS.fetch(new Request(url.origin + (path === "/index.html" ? "/" : path))); return own.ok ? wrap(await own.arrayBuffer(), path, 60) : none();
  }
};
// written only when the file really changed: the free plan allows a thousand writes a day
async function keep(env, path, buf, tag) { if (!env.LAST || !tag) return; const had = await env.LAST.getWithMetadata(path, "stream").catch(() => null); if (had && had.metadata && had.metadata.tag === tag) return; await env.LAST.put(path, buf, { metadata: { tag } }).catch(() => {}); }
