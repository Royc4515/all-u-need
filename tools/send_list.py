#!/usr/bin/env python3
"""Sends the newest issue to the subscribers, through Buttondown. Runs in GitHub Actions when data/index.json changes. Standard library only.
The owner gets a preview first and the list gets it an hour later, so a bad issue can still be stopped in Buttondown.
Needs two secrets: BUTTONDOWN_API_KEY and OWNER_EMAIL. Without them it does nothing and says so."""
import datetime, json, os, subprocess, sys, urllib.error, urllib.request
KEY, OWNER = os.environ.get("BUTTONDOWN_API_KEY", ""), os.environ.get("OWNER_EMAIL", ""); API = "https://api.buttondown.com/v1/emails"
def call(method, url, data=None):
    q = urllib.request.Request(url, method=method, data=json.dumps(data).encode() if data is not None else None, headers={"Authorization": f"Token {KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=60) as r: return json.loads(r.read() or b"{}")
def main():
    if not KEY or not OWNER: print("No mailing service is connected yet: nothing was sent."); return 0
    ids = sorted(json.load(open("data/index.json", encoding="utf-8"))); day = ids[-1]; age = (datetime.date.today() - datetime.date.fromisoformat(day)).days
    # don't touch / without this, importing the archive or fixing a typo in an old issue would mail it to everyone again
    if not 0 <= age <= 2: print(f"The newest issue is from {day}: too old to send."); return 0
    slug = "issue-" + day
    if any(e.get("slug") == slug for e in call("GET", API + "?ordering=-creation_date").get("results", [])): print(f"{slug} was already handed over."); return 0
    out = subprocess.run([sys.executable, "tools/email_build.py", f"data/issues/{day}.json", str(len(ids)), "/tmp/mail.html", "--list"], capture_output=True, text=True, encoding="utf-8")
    if out.returncode: print(out.stdout, out.stderr); return 1  # a mail that failed its own checks reaches nobody
    info = json.loads(out.stdout); body = open("/tmp/mail.html", encoding="utf-8").read()
    if "{{ unsubscribe_url }}" not in body: print("No unsubscribe link: not sending."); return 1
    mail = call("POST", API, {"subject": info["subject"], "body": body, "template": "naked", "slug": slug, "archival_mode": "disabled", "commenting_mode": "disabled", "status": "draft"})
    call("POST", f"{API}/{mail['id']}/send-draft", {"recipients": [OWNER]})
    at = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).isoformat(timespec="seconds")
    call("PATCH", f"{API}/{mail['id']}", {"status": "scheduled", "publish_date": at}); print(f"{slug}: preview sent to the owner, the list gets it at {at}"); return 0
try: sys.exit(main())
except urllib.error.HTTPError as e: print("Buttondown refused:", e.code, e.read().decode(errors="replace")[:500]); sys.exit(1)
