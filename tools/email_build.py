#!/usr/bin/env python3
"""Builds the ALL U NEED email from one issue document. Standard library only.
Usage: python3 email_build.py issue.json <issue number> out.html [--full] [--list]
The first story is printed in full; the others carry their intro, chart, Noy's remark and a button to the page.
--list builds the copy for subscribers: it adds the unsubscribe link, which the mailing service fills in for each reader.
--full prints every story in full: use it when the issue could not be written to the page.
issue.json is the issue exactly as stored in the database (its "visual" field holds the cover and the charts).
Prints a JSON line with subject, text (the plain-text body), bytes and links; exits with an error if a check fails."""
import html, json, re, sys

PAGE = "https://all-u-need.pages.dev/"
# don't touch / every link to the magazine carries ?i= and never a "#": Gmail on a phone stopped on its own "you are being redirected" page for the "#" form (seen 2026-12-28)
# src=mail lets the site's counter tell readers who came from the mail; the page then removes it from the address
def to(day, story=0): return f"{PAGE}?i={day}" + (f"-{story}" if story else "") + "&src=mail"
SANS = "'IBM Plex Sans Hebrew','Segoe UI',Arial,sans-serif"
SERIF = "'Frank Ruhl Libre','David Libre',David,Georgia,serif"
FAT = "'Arial Black','Segoe UI',Arial,sans-serif"
INK, SOFT, RULE, LIT, WHITE = "#10131F", "#565C70", "#D9DCE5", "#FFE14D", "#FFFFFF"
# colour, the same colour lightened for the unlit dots and the empty part of a bar, section name
AREA = {"build": ("#2140DC", "#6B80E8", "בונים מערכות AI"), "research": ("#B01274", "#CC679F", "מודלים ולמידת מכונה"), "cs": ("#0A7566", "#5CA398", "תוכנה ומדעי המחשב"), "world": ("#A33B0B", "#C27E5E", "AI בעולם"),
        "learn": ("#0A7566", "#5CA398", "AI, למידה וקוגניציה"), "neuro": ("#B01274", "#CC679F", "מוח ורפואה")}
DAYS = ["יום שני", "יום שלישי", "יום רביעי", "יום חמישי", "יום שישי", "שבת", "יום ראשון"]
MON = ["בינו׳", "בפבר׳", "במרץ", "באפר׳", "במאי", "ביוני", "ביולי", "באוג׳", "בספט׳", "באוק׳", "בנוב׳", "בדצמ׳"]

def s(v): return v if isinstance(v, str) else ""
def l(v): return v if isinstance(v, list) else []
def area(it): return AREA.get(it.get("area"), AREA["build"])

def tidy(t):
    # don't touch / order matters: glue spaces first, then the invisible characters, then escape. The word joiner keeps a Hebrew
    # prefix with its English word, and the RLM keeps two English words around a comma in reading order inside a Hebrew line.
    t = re.sub(r"([A-Za-z0-9]) (?=[A-Za-z0-9])", "\\1\u00a0", t)
    t = re.sub(r"(\d%?) (?=[\u05d0-\u05ea])", "\\1\u00a0", t)
    # don't touch / a long English quote glued into one word was wider than a phone, and cut the side of the whole mail
    t = re.sub(r"[^ \n]{27,}", lambda m: m[0].replace("\u00a0", " "), t)
    t = re.sub(r"([\u05d0-\u05ea])-(?=[A-Za-z0-9])", "\\1-\u2060", t)
    t = re.sub(r"([A-Za-z]),(?= [A-Za-z0-9]|\u00a0)", "\\1,\u200f", t)
    t = re.sub(r"([A-Za-z]\)?)([:;])(?=[ \u00a0]\d)", "\\1\\2\u200f", t)
    t = re.sub(r"([A-Za-z])-(?=[A-Za-z0-9])", "\\1\u2011", t)
    return html.escape(t, quote=True).replace("\u00a0", "&nbsp;").replace("\u2060", "&#8288;").replace("\u200f", "&#8207;").replace("\u2011", "&#8209;")

def title(t):
    a, _, b = s(t).rpartition(" ")
    return tidy(a) + "&nbsp;" + tidy(b) if a and len(b) < 6 else tidy(s(t))

# don't touch / the mailing service paints every link in one colour, which hid the text of the dark buttons. A colour on a span inside the link survives it
def own(ink, text): return f'<span style="color:{ink};">{text}</span>'

def rich(text, anchors, ink):
    """Links every anchor phrase at its first appearance; an anchor is used up once linked."""
    out, rest = "", s(text)
    while True:
        best = min(((rest.find(a["text"]), i) for i, a in enumerate(anchors) if a["text"] in rest), default=None)
        if best is None: return out + tidy(rest)
        at, i = best; a = anchors.pop(i); pre = tidy(rest[:at])
        if re.search(r"[\u05d0-\u05ea]-$", rest[:at]) and re.match(r"[A-Za-z0-9]", a["text"]): pre += "&#8288;"
        out += pre + f'<a href="{html.escape(a["url"])}" style="color:{ink};text-decoration:underline;">{own(ink, tidy(a["text"]))}</a>'
        rest = rest[at + len(a["text"]):]

def div(css, inner, font=SANS): return f'<div style="font-family:{font};{css}">{inner}</div>'
def ltr(t): return f'<span dir="ltr">{html.escape(t)}</span>' if not re.search(r"[\u05d0-\u05ea]", t) else tidy(t)
def gap(h): return f'<tr><td style="height:{h}px;line-height:{h}px;font-size:0;">&nbsp;</td></tr>'
def cell(color, inner, pad="26px 22px"): return f'<tr><td bgcolor="{color}" style="background-color:{color};padding:{pad};text-align:right;">{inner}</td></tr>'
def table(inner, css="", extra=""): return f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" dir="rtl" {extra} style="{css}">{inner}</table>'

def dots(share, unlit):
    # a hundred text characters, one per percent: they survive Gmail, which strips canvas, svg and most css
    k, rows = max(0, min(100, round(share * 100))), ""
    for r in range(4):
        n = max(0, min(25, k - r * 25))
        rows += f'<div style="font-family:Arial,sans-serif;font-size:15px;line-height:15px;white-space:nowrap;"><span style="color:{LIT};">{"&#9679;" * n}</span><span style="color:{unlit};">{"&#9679;" * (25 - n)}</span></div>'
    return rows

def chart(c, unlit):
    rows = [r for r in l(c.get("rows")) if isinstance(r.get("value"), (int, float))]
    if not rows: return ""
    top = float(c.get("max") or max(r["value"] for r in rows) or 1)
    h = div("font-size:15px;line-height:1.4;font-weight:700;color:#FFFFFF;padding:20px 0 4px 0;", tidy(s(c.get("title"))))
    for r in rows:
        col, size = (LIT, 26) if r.get("hi") else (WHITE, 19)
        w = max(0, min(100, round(r["value"] / top * 100)))
        show = s(r.get("show")) or str(r["value"]); size = 18 if re.search(r"[\u05d0-\u05ea]", show) and not r.get("hi") else size
        h += table(f'<tr><td valign="bottom" style="font-family:{SANS};font-size:15px;line-height:1.3;color:#FFFFFF;padding:10px 0 5px 10px;text-align:right;">{tidy(s(r.get("label")))}</td>'
                   f'<td valign="bottom" style="font-family:{FAT};font-size:{size}px;line-height:1;font-weight:900;color:{col};padding:10px 0 5px 0;text-align:left;white-space:nowrap;">{ltr(show)}</td></tr>', "width:100%;", 'width="100%"')
        k = max(1, round(w / 4)) if w else 0  # 25 text dots, one per 4 percent: the exact number is printed beside them
        h += f'<div style="font-family:Arial,sans-serif;font-size:15px;line-height:15px;white-space:nowrap;"><span style="color:{col};">{"&#9679;" * k}</span><span style="color:{unlit};">{"&#9679;" * (25 - k)}</span></div>'
    return h

def lens():
    # Noy's dark lens, the magazine's mark, as nested tables: it stands in for his portrait, which Gmail cannot show
    dot = f'<table role="presentation" width="8" cellpadding="0" cellspacing="0" border="0" align="center" bgcolor="{LIT}" style="width:8px;border-collapse:separate;background-color:{LIT};border-radius:4px;"><tr><td width="8" height="8" style="width:8px;height:8px;font-size:0;line-height:0;">&nbsp;</td></tr></table>'
    ring = f'<table role="presentation" width="20" cellpadding="0" cellspacing="0" border="0" align="center" style="width:20px;border-collapse:separate;border:2px solid #FFFFFF;border-radius:10px;"><tr><td width="16" height="16" align="center" valign="middle" style="width:16px;height:16px;font-size:0;line-height:0;">{dot}</td></tr></table>'
    return f'<table role="presentation" width="34" cellpadding="0" cellspacing="0" border="0" bgcolor="{INK}" style="width:34px;background-color:{INK};"><tr><td width="34" height="34" align="center" valign="middle" style="width:34px;height:34px;font-size:0;line-height:0;">{ring}</td></tr></table>'

def button(url, text, bg=INK, fg=WHITE):
    return table(f'<tr><td bgcolor="{bg}" style="background-color:{bg};padding:11px 20px;">{link(url, text, "font-family:" + SANS + ";font-size:16px;font-weight:700;color:" + fg + ";text-decoration:none;")}</td></tr>', "margin-top:20px;")

def wide(url, text):
    # the whole bar is the link, not only the words, so a thumb cannot miss it
    return f'<tr><td bgcolor="{LIT}" align="center" style="background-color:{LIT};padding:0;">' + link(url, text + "&nbsp;&nbsp;&larr;", f"display:block;padding:19px 22px;font-family:{SANS};font-size:20px;line-height:1.3;font-weight:700;color:{INK};text-decoration:none;text-align:center;") + '</td></tr>'

def link(url, text, css="color:#10131F;font-weight:700;"): return f'<a href="{html.escape(url)}" style="{css}">{own(re.search(r"(?:^|;)color:(#[0-9A-F]{6})", css)[1], text)}</a>'

def build(d, number, full=False, mailing=False):
    items = [i for i in l(d.get("items")) if isinstance(i, dict)]; heads = [h for h in l(d.get("headlines")) if s(h.get("title"))]
    vis = d.get("visual") or {}; vit = l(vis.get("items")); cov = vis.get("cover") or {}; steps = [x for x in l(cov.get("steps")) if x.get("of")]
    wa = d.get("week_action") or {}; wn = min(max(int(wa.get("item") or 1), 1), len(items)) if s(wa.get("text")) else 0
    y, m, dd = map(int, d["date"].split("-")); import datetime
    day = DAYS[datetime.date(y, m, dd).weekday()]; date = f"{dd}.{m}.{y}"
    words = [d.get("editor_note"), d.get("lead_why"), d.get("question"), wa.get("text")] + [x for h in heads for x in (h["title"], h.get("text"))]
    for i in items: words += [i.get(k) for k in ("title", "deck", "fine_print", "action_how", "hed")] + l(i.get("body"))
    mins = max(1, round(len(" ".join(s(w) for w in words if s(w)).split()) / 120))
    C, U, name = area(items[0]); B = []
    # cover
    c = div("font-size:44px;line-height:1;font-weight:900;letter-spacing:-1px;color:#FFFFFF;white-space:nowrap;", '<span dir="ltr" lang="en">ALL U NEED</span>', FAT)
    c += div("font-size:15px;line-height:1.45;font-weight:700;color:#FFFFFF;padding-top:8px;", "כל מה שצריך לדעת בעולם הטק&nbsp;וה-&#8288;AI")
    c += div("font-size:13px;line-height:1.6;color:#FFFFFF;padding-top:2px;", " &nbsp; ".join(f"<b style=\"font-weight:400;white-space:nowrap;\">{x}</b>" for x in ([f"גיליון&nbsp;{number}"] if number else []) + [f"{day},&nbsp;{date}", f"{mins}&nbsp;דק׳&nbsp;קריאה"]))
    B.append(cell(C, c, "26px 22px 22px 22px")); B.append(wide(to(d["date"]), "לקריאה באתר")); c = ""
    c += div("font-size:13px;font-weight:700;color:#FFFFFF;", "כתבת השער · " + tidy(name))
    c += div("font-size:36px;line-height:1.08;font-weight:900;color:#FFFFFF;padding-top:8px;", title(d.get("lead") or items[0]["title"]), SERIF)
    if steps:
        z = steps[-1]
        c += div(f"font-size:{72 if len(s(z.get('show'))) < 5 else 60}px;line-height:1;font-weight:900;letter-spacing:-2px;color:{LIT};padding:26px 0 12px 0;", ltr(s(z.get("show"))), FAT)
        c += dots(z["value"] / z["of"], U)
        c += div("font-size:15px;line-height:1.5;font-weight:700;color:#FFFFFF;padding-top:12px;", tidy(s(cov.get("title"))))
        k = round(z["value"] / z["of"] * 100); c += div("font-size:14px;line-height:1.5;color:#FFFFFF;", (f"100 נקודות הן {tidy(s(cov['whole']))}. {k} מהן צהובות." if s(cov.get("whole")) else f"מתוך 100 נקודות, {k} צהובות."))
        c += div("font-size:15px;line-height:1.5;color:#FFFFFF;padding-top:8px;", "<br>".join(f"{tidy(s(x.get('label')))}: {ltr(s(x.get('show')))}" for x in steps))
    if s(d.get("lead_why")): c += div("font-size:17px;line-height:1.55;color:#FFFFFF;padding-top:18px;", tidy(d["lead_why"]))
    B.append(cell(C, c, "28px 22px 30px 22px"))
    # Noy's note
    if s(d.get("editor_note")):
        n = table(f'<tr><td valign="middle" style="padding:0 0 0 10px;">{lens()}</td><td valign="middle" style="font-family:{SANS};font-size:14px;font-weight:700;color:{INK};">דבר העורך · נוי רון</td></tr>')
        B.append(cell(LIT, n + div(f"font-size:20px;line-height:1.5;color:{INK};padding-top:12px;", tidy(d["editor_note"]), SERIF)))
    # the issue in numbers
    r = ""
    for k, i in enumerate(items):
        v = vit[k] if k < len(vit) else {}; co = area(i); key = s(v.get("key"))
        r += (f'<tr><td width="112" valign="top" style="width:112px;font-family:{FAT};font-size:{30 if len(key) < 5 else 24}px;line-height:1.1;font-weight:900;color:{co[0]};padding:15px 0 13px 10px;border-bottom:1px solid {RULE};text-align:right;white-space:nowrap;">{ltr(key) if key else "&#9678;"}</td>'
              f'<td valign="top" style="padding:13px 0;border-bottom:1px solid {RULE};text-align:right;">{div("font-size:18px;line-height:1.3;font-weight:700;", link(to(d["date"], k + 1), title(i["title"]), f"color:{INK};text-decoration:underline;"), SERIF)}'
              f'{div(f"font-size:14px;line-height:1.45;color:{SOFT};padding-top:2px;", title(s(v.get("key_label")) if key else co[2]))}</td></tr>')
    B.append(cell(WHITE, div(f"font-size:28px;line-height:1.1;font-weight:900;color:{INK};padding-bottom:10px;border-bottom:3px solid {INK};", "הגיליון במספרים", SERIF) + table(r, "width:100%;", 'width="100%"'), "34px 22px 30px 22px"))
    # stories
    for k, i in enumerate(items):
        v = vit[k] if k < len(vit) else {}; co, un, nm = area(i); an = [dict(a) for a in l(i.get("anchors")) if s(a.get("text")) and s(a.get("url")).startswith("http")]
        h = div("font-size:13px;font-weight:700;color:#FFFFFF;", tidy(nm) + (" · " + tidy(i["type"]) if s(i.get("type")) else ""))
        h += div("font-size:29px;line-height:1.12;font-weight:900;color:#FFFFFF;padding-top:7px;", title(i["title"]), SERIF)
        if s(i.get("deck")): h += div("font-size:16px;line-height:1.5;color:#FFFFFF;padding-top:10px;", rich(i["deck"], an, "#FFFFFF"))
        ch = chart(v["chart"], un) if v.get("chart") else ""
        if not ch and s(v.get("key")): ch = div(f"font-size:64px;line-height:1;font-weight:900;letter-spacing:-2px;color:{LIT};padding-top:22px;", ltr(v["key"]), FAT) + div("font-size:15px;line-height:1.4;font-weight:700;color:#FFFFFF;padding-top:8px;", tidy(s(v.get("key_label"))))
        B.append(cell(co, h + ch, "26px 22px 28px 22px"))
        whole = full or k == 0
        b = "".join(div(f"font-size:17px;line-height:1.7;color:{INK};padding-bottom:13px;", rich(p, an, INK)) for p in (l(i.get("body")) if whole else []))
        if s(i.get("hed")):
            b += table(f'<tr><td valign="top" style="padding:3px 0 0 12px;">{lens()}</td><td valign="top" style="font-family:{SERIF};font-size:18px;line-height:1.45;color:{INK};text-align:right;"><b style="font-family:{SANS};font-size:14px;">נוי:</b> {tidy(i["hed"])}</td></tr>', "margin-top:6px;")
        if whole and s(i.get("fine_print")): b += div(f"font-size:14px;font-weight:700;color:{INK};padding-top:20px;", "האותיות הקטנות") + div(f"font-size:15px;line-height:1.6;color:{SOFT};", rich(i["fine_print"], an, SOFT))
        if whole and s(i.get("action_kind")): b += div(f"font-size:16px;font-weight:700;color:{co};padding-top:18px;", ("משימת השבוע: " if wn == k + 1 else "") + tidy(i["action_kind"])) + div(f"font-size:15px;line-height:1.6;color:{INK};", tidy(s(i.get("action_how"))))
        if not whole: b += button(to(d["date"], k + 1), "להמשך הכתבה")
        # don't touch / one source per line, and a Hebrew letter (כ-) before the minutes: Gmail deletes RLM and word-joiner marks on arrival (seen 2026-12-27), so without the letter "arXiv" and "80" join into one left-to-right run and swap places
        ls = [link(i["url"], "למקור: " + tidy(s(i.get("source")))) + (f", <span style=\"white-space:nowrap;\">כ-{i['minutes']}&nbsp;דק׳</span> קריאה" if i.get("minutes") else "")] + [link(x["url"], tidy(x["label"])) for x in l(i.get("links")) if s(x.get("label")) and s(x.get("url")).startswith("http")]
        b += div(f"font-size:14px;line-height:1.9;color:{SOFT};padding-top:18px;", "<br>".join(x + "&#8207;" for x in ls))
        B.append(cell(WHITE, b, "24px 22px 36px 22px"))
    # news
    if heads:
        r = ""
        for h in heads:
            mm = re.match(r"\d{4}-(\d\d)-(\d\d)$", s(h.get("date"))); when = f"{int(mm[2])}&nbsp;{MON[int(mm[1]) - 1]}" if mm else ""
            tag = table(f'<tr><td bgcolor="{LIT}" style="background-color:{LIT};font-family:{SANS};font-size:13px;line-height:1.5;font-weight:700;color:{INK};padding:1px 8px;">{tidy(s(h.get("tag")))}</td><td style="font-family:{SANS};font-size:13px;color:{SOFT};padding:0 10px 0 0;">{when}</td></tr>')
            src = [link(h["url"], "למקור: " + tidy(s(h.get("source"))), f"color:{SOFT};font-weight:700;")] + [link(x["url"], tidy(x["label"]), f"color:{SOFT};font-weight:700;") for x in l(h.get("links")) if s(x.get("label"))]
            r += f'<tr><td style="padding:18px 0;border-top:1px solid {RULE};text-align:right;">{tag}{div("font-size:21px;line-height:1.25;font-weight:700;padding-top:7px;", link(h["url"], title(h["title"]), f"color:{INK};text-decoration:underline;"), SERIF)}{div(f"font-size:16px;line-height:1.6;color:{INK};padding-top:5px;", tidy(s(h.get("text"))))}{div("font-size:14px;line-height:1.9;", "<br>".join(x + "&#8207;" for x in src))}</td></tr>'
        B.append(cell(WHITE, div(f"font-size:32px;line-height:1.1;font-weight:900;color:{INK};padding:26px 0 14px 0;border-top:10px solid {INK};", "כותרות השבוע", SERIF) + table(r, "width:100%;", 'width="100%"'), "0 22px 24px 22px"))
    # the reader's turn
    t = ""
    if wn: t += div(f"font-size:15px;font-weight:700;color:{INK};padding-top:14px;", "משימת השבוע") + div(f"font-size:18px;line-height:1.6;color:{INK};padding-top:3px;", tidy(wa["text"]))
    if s(d.get("question")): t += div(f"font-size:15px;font-weight:700;color:{INK};padding-top:24px;", "נוי שואל") + div(f"font-size:24px;line-height:1.3;font-weight:700;color:{INK};padding-top:3px;", tidy(d["question"]), SERIF)
    if t:
        go = button(to(d["date"]), "למשימה ולשאלה בדף")
        B.append(cell(LIT, div(f"font-size:32px;line-height:1.1;font-weight:900;color:{INK};", "עכשיו תורכם", SERIF) + t + go, "30px 22px 32px 22px"))
    end = (tidy(d["note"]) + "<br>" if s(d.get("note")) else "") + "הגרפים המונפשים, הנושאים שחוזרים והארכיון נמצאים " + link(to(d["date"]), "באתר") + ". שאלה, בקשה או רעיון לנושא? " + link(PAGE + "?go=letters&src=mail", "כתבו למערכת") + ". המגזין נכתב ונערך אוטומטית, בעזרת AI, בכל יום חמישי. נוי רון הוא דמות בדויה. כל כתבה נכתבה לפי המקור הראשוני."
    # the ad stays the last thing and is marked as one, so that nobody takes it for journalism
    end += '<br><br>מודעה: המגזין הזה הוא פרויקט של רועי כרמלי. ' + link("https://roy-carmelli-portfolio.vercel.app/", "תיק עבודות") + " &nbsp; " + link("https://www.linkedin.com/in/roy-carmelli", "LinkedIn")
    if mailing: end += '<br><br>קיבלתם את המייל כי נרשמתם ל-ALL U NEED. ' + '<a href="{{ unsubscribe_url }}" style="color:#10131F;font-weight:700;">' + own("#10131F", "להסרה מהרשימה") + '</a>'
    B.append(cell(WHITE, div(f"font-size:13px;line-height:1.7;color:{SOFT};", end), "20px 22px 26px 22px"))
    pre = f'<div style="display:none;max-height:0;overflow:hidden;font-size:1px;line-height:1px;color:#FFFFFF;">{tidy(s(d.get("lead_why")))}</div>'
    # don't touch / max-width:none: the mailing service's free template limits every div to 600px, and on a wide screen the mail then sticks to one side
    # the free template puts the mail at the left edge of a wide screen; where this rule is kept, it is centred
    middle = "<style>.newsletter-container{margin:0 auto !important}</style>" if mailing else ""
    out = (f'{middle}<div dir="rtl" lang="he" style="margin:0;padding:0;max-width:none;background-color:#FFFFFF;">{pre}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#FFFFFF" style="background-color:#FFFFFF;"><tr><td align="center" style="padding:0;">'
           f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" dir="rtl" style="width:100%;max-width:600px;">{"".join(B)}</table></td></tr></table></div>')
    text = f"ALL U NEED - {'גיליון ' + str(number) + ', ' if number else ''}{date}\n{s(d.get('lead'))}\nבגיליון {len(items)} כתבות" + (f" ו-{len(heads)} כותרות" if heads else "") + f", {mins} דקות קריאה.\nלקריאה באתר: {to(d['date'])}"
    return out, s(d.get("lead")) + " | ALL U NEED" + (f", גיליון {number}" if number else ""), text

def check(out, d, full=False):
    """Fails loudly: a broken email is worse than a late one."""
    bad = []
    if re.search(r"background\s*:", out): bad.append('the "background:" shorthand, which Gmail strips')
    if len(out.encode()) > 100_000: bad.append(f"{len(out.encode())} bytes: Gmail clips a message over about 102 KB")
    for tag in ("div", "table", "tr", "td", "a", "span", "b"):
        if len(re.findall(rf"<{tag}[ >]", out)) != out.count(f"</{tag}>"): bad.append(f"unbalanced <{tag}>")
    if re.search(r'<a [^>]*>(?!<span style="color:#)', out): bad.append("a link whose text has no colour of its own")
    hrefs = [html.unescape(h) for h in re.findall(r'href="([^"]*)"', out)]
    if hrefs and hrefs[0] != to(d["date"]): bad.append("the first link in the message is not the button to the website")
    bad += [f"a magazine link with a #: {h}" for h in hrefs if h.startswith(PAGE) and "#" in h]
    bad += [f"not a clean https link: {h!r}" for h in hrefs if not re.match(r"https?://[\x21-\x7e]+$", h) and h != "{{ unsubscribe_url }}"]
    want = [i["url"] for i in d["items"]] + [a["url"] for i in (d["items"] if full else d["items"][:1]) for a in l(i.get("anchors"))] + [x["url"] for i in d["items"] for x in l(i.get("links"))] + [h["url"] for h in l(d.get("headlines"))]
    bad += [f"missing link: {u}" for u in want if u not in hrefs]
    seen = re.sub(r"\s+", " ", re.sub("[\u2060\u200f]", "", html.unescape(re.sub(r"<style>.*?</style>|<[^>]+>", "", out)))).replace("\u00a0", " ").replace("\u2011", "-")
    for k, i in enumerate(d["items"]):
        for t in [i["title"], i.get("deck"), i.get("hed")] + ([i.get("fine_print"), i.get("action_how")] + l(i.get("body")) if full or k == 0 else []):
            if s(t) and re.sub(r"\s+", " ", t.replace("\u2011", "-")).strip() not in seen: bad.append(f"text missing or changed: {t[:60]}")
    return bad, hrefs

if __name__ == "__main__":
    d = json.load(open(sys.argv[1], encoding="utf-8")); d = d.get("data", d) if "items" not in d else d
    full = "--full" in sys.argv; out, subject, text = build(d, int(sys.argv[2]), full, "--list" in sys.argv); bad, hrefs = check(out, d, full)
    open(sys.argv[3], "w", encoding="utf-8").write(out)
    print(json.dumps({"subject": subject, "text": text, "bytes": len(out.encode()), "links": len(hrefs), "problems": bad}, ensure_ascii=False))
    sys.exit(1 if bad else 0)
