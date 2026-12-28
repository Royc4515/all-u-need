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
const words = h => h.replace(/<[^>]+>/g, "").replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&(nbsp|#8288|#8207);/g, m => m === "&nbsp;" ? " " : "").replace(/&#8209;/g, "-").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
// don't touch / the two invisible marks: Buttondown's archive page runs left to right, and without them the full stop of a Hebrew sentence jumps to its beginning
const rtl = t => t && "\u2067" + t + "\u2069", LOOK = 2; // raise LOOK to write the titles and descriptions of all entries again
const label = (m, lead) => { const t = /^(.*?) \| ALL U NEED(?:, גיליון (\d+))?$/.exec(m.subject); return { subject: rtl(t ? (t[2] ? `גיליון ${t[2]}: ` : "") + t[1] : m.subject), description: rtl(lead ? words(lead[1]) : "") }; };
// Buttondown's own archive: one entry an issue, added after the list has had it. It is a separate entry and not the mail itself, because the mail carries each reader's unsubscribe link
export async function shelve(env, now) {
  if (!env.BUTTONDOWN_API_KEY || resting(now)) return; const most = +(await env.STATE.get("archive") || 0); if (!most) return;
  const have = JSON.parse(await env.STATE.get("shelf") || "[]"), today = Date.parse(israel(now).day); let put = 0;
  for (const day of (await json("index.json")).filter(d => /^\d{4}-\d\d-\d\d$/.test(d)).sort()) {
    if (put >= most || Date.parse(day) > today) continue;
    const was = have.includes(day) && JSON.parse(await env.STATE.get("made:" + day) || "{}"); if (was && (!was.id || was.look === LOOK)) continue;
    if (!was && today - Date.parse(day) <= 2 * 864e5) { const s = JSON.parse(await env.STATE.get("issue:" + day) || "{}"); if (!s.done || Date.parse(s.at) > +now) continue; }
    const m = await json(`mail/${day}.json`), lead = /<div style="display:none[^>]*>(.*?)<\/div>/s.exec(m.body);
    const note = made => env.STATE.put("made:" + day, JSON.stringify({ id: made.id, look: LOOK }));
    if (was) { await call(env, "PATCH", "/" + was.id, label(m, lead)); await note(was); put++; continue; }
    const body = m.body.replace(/<style>.*?<\/style>/s, "").replace(lead ? lead[0] : "", "").replace(/<br><br>[^<]*<a href="\{\{ unsubscribe_url \}\}".*?<\/a>/s, "").replaceAll("src=mail", "src=archive");
    if (body.includes("{{")) throw new Error(`${day}: a personal link was left in the archive copy`);
    // don't touch / "archive_only" is what promises that an old issue is never mailed. Its date is set in a second step, because a date in the past is refused when an entry is created
    try {
      const made = await call(env, "POST", "", { ...label(m, lead), body: "<!-- buttondown-editor-mode: fancy -->" + body, slug: day, status: "imported", archival_mode: "archive_only", commenting_mode: "disabled", canonical_url: "https://all-u-need.pages.dev/?i=" + day });
      await note(made);
      await call(env, "PATCH", "/" + made.id, { publish_date: day + "T17:00:00Z" });
    } catch (e) { if (!/slug_invalid/.test(e.message)) throw e; } // it is there already, from a run that broke before it could write that down
    have.push(day); put++; await env.STATE.put("shelf", JSON.stringify(have));
  }
}
export default {
  async scheduled(event, env) {
    let said; try { said = await run(env, new Date(event.scheduledTime)); } catch (e) { said = "failed: " + String(e.message || e).slice(0, 400); }
    try { await shelve(env, new Date(event.scheduledTime)); } catch (e) { said += " | archive failed: " + String(e.message || e).slice(0, 400); }
    // written only when it changes: the free plan allows a thousand writes a day
    if (await env.STATE.get("said") !== said) await env.STATE.put("said", said, { metadata: { at: new Date().toISOString() } });
  },
  fetch: () => new Response("", { status: 404 })
};
