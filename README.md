# ALL U NEED

A weekly Hebrew magazine on AI, software and computer science, written from the primary sources.

**Read it: https://all-u-need.pages.dev**

- `index.html` - the whole page. Three reading modes: newspaper, bright, and dark with the colours turned inside out.
- `data/issues/` - one file per issue. `data/index.json` lists them, and adding a date there publishes the issue.
- `fonts/` - the three typefaces, under the SIL Open Font License.
- `data/pics/` - pictures, each under an open licence and credited on the page.
- `tools/email_build.py` - builds the email from an issue. `data/mail/` holds the copy for subscribers.
- `cloudflare/_worker.js` - serves the site from this branch and keeps the last good copy.
- `cloudflare/mail-worker.js` - hands a new issue to the mailing list. Its key is kept in Cloudflare, never here.

The magazine is written and edited by a team of AI agents and checked against its sources. The editor, נוי רון, is a fictional character.
