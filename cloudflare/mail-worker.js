// Hands a new issue to the mailing list (Buttondown). Runs by itself every ten minutes and has no public address.
// It lives here and not in GitHub Actions because its key must not be kept in GitHub: the publisher types it into Cloudflare himself.
// He gets the mail first and the list gets it an hour later, so a bad issue can still be stopped in Buttondown.
const SOURCE = "https://raw.githubusercontent.com/Royc4515/all-u-need/main/data/", API = "https://api.buttondown.com/v1/emails", HOUR = 36e5;
const israel = now => { const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jerusalem", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", weekday: "short", hourCycle: "h23" }).formatToParts(now).map(x => [x.type, x.value])); return { day: `${p.year}-${p.month}-${p.day}`, hour: +p.hour, week: p.weekday }; };
// don't touch / nothing goes out on Shabbat, also when a late run or a repaired issue lands on a Friday. Twelve and not later, because the list gets the mail an hour after this check
export const resting = now => { const t = israel(now); return (t.week === "Fri" && t.hour >= 12) || (t.week === "Sat" && t.hour < 20); };
const json = async path => { const r = await fetch(SOURCE + path, { signal: AbortSignal.timeout(8000), cf: { cacheTtl: 0 } }); if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); };
async function call(env, method, path, data) {
  const r = await fetch(API + path, { method, headers: { Authorization: "Token " + env.BUTTONDOWN_API_KEY, "Content-Type": "application/json", "X-API-Version": "2026-04-01" }, body: data ? JSON.stringify(data) : undefined, signal: AbortSignal.timeout(20000) });
  const text = await r.text(); if (!r.ok) throw new Error(`buttondown ${method} ${r.status} ${text.slice(0, 300)}`); return text ? JSON.parse(text) : {};
}
async function draft(env, day, slug, mark) {
  const m = await json(`mail/${day}.json`);
  if (typeof m.subject !== "string" || !m.subject || typeof m.body !== "string" || !m.body.includes("{{ unsubscribe_url }}")) throw new Error("the mail has no subject or no unsubscribe link"); // the law and the readers both need that link
  // don't touch / "classic" and not "naked": the free plan refuses "naked" (tried on 2026-12-28), and "modern" puts the mail in a padded box under a second headline
  return (await call(env, "POST", "", { subject: mark + m.subject, body: `<!-- buttondown-editor-mode: ${env.MODE || "fancy"} -->` + m.body, template: env.TEMPLATE || "classic", slug, status: "draft", archival_mode: "disabled", commenting_mode: "disabled" })).id;
}
export async function run(env, now) {
  if (!env.BUTTONDOWN_API_KEY) return "no key yet";
  // a test: one issue, to the publisher alone. "quiet <date>" mails nobody. The request is erased first, so that a failure cannot repeat every ten minutes
  const test = /^(quiet )?(\S+)$/.exec(await env.STATE.get("preview") || "");
  if (test) {
    await env.STATE.delete("preview"); const id = await draft(env, test[2], `test-${+now}`, "(ניסיון) ");
    if (!test[1]) await call(env, "POST", `/${id}/send-draft`, { recipients: [env.OWNER] });
    // scheduling is tried a year ahead and taken back at once: it is the one step that cannot be seen in a test mail
    await call(env, "PATCH", "/" + id, { status: "scheduled", publish_date: new Date(+now + 365 * 24 * HOUR).toISOString().slice(0, 19) + "Z" }); const back = await call(env, "PATCH", "/" + id, { status: "draft" });
    return `test of ${test[2]} ${test[1] ? "mailed to nobody" : "sent to the publisher"}, scheduling works, now ${back.status}`;
  }
  if (await env.STATE.get("hold")) return "on hold";
  if (resting(now)) return "resting";
  const days = (await json("index.json")).filter(d => /^\d{4}-\d\d-\d\d$/.test(d)).sort(), day = days[days.length - 1], age = (Date.parse(israel(now).day) - Date.parse(day)) / 864e5;
  // don't touch / without this, adding an old issue to the archive or fixing one would mail it to everyone again
  if (!(age >= 0 && age <= 2)) return "nothing new";
  const key = "issue:" + day, s = JSON.parse(await env.STATE.get(key) || "{}"); if (s.done) return "already handed over";
  const save = () => env.STATE.put(key, JSON.stringify(s));
  // every step is written down before the next, so that a run that broke in the middle goes on from there and nobody gets a mail twice
  if (!s.id) { s.id = await draft(env, day, "issue-" + day, ""); await save(); }
  if (!s.previewed) { await call(env, "POST", `/${s.id}/send-draft`, { recipients: [env.OWNER] }); s.previewed = now.toISOString(); await save(); }
  s.at = new Date(+now + HOUR).toISOString().slice(0, 19) + "Z"; await call(env, "PATCH", "/" + s.id, { status: "scheduled", publish_date: s.at }); s.done = true; await save();
  return `issue ${day}: the publisher has it, the list gets it at ${s.at}`;
}
export default {
  async scheduled(event, env) {
    let said; try { said = await run(env, new Date(event.scheduledTime)); } catch (e) { said = "failed: " + String(e.message || e).slice(0, 400); }
    // written only when it changes: the free plan allows a thousand writes a day
    if (await env.STATE.get("said") !== said) await env.STATE.put("said", said, { metadata: { at: new Date().toISOString() } });
  },
  fetch: () => new Response("", { status: 404 })
};
