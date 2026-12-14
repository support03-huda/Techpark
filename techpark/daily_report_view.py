# Last edited: 2026-12-15
# Copyright (c) 2026, Techpark International
"""2026-11-30 (client: "make it attractive"): the look of the daily report email. Plain Python (no Frappe), email-safe
inline styles and tables (Gmail / Outlook). daily_report.py passes the data; colours of stages / statuses come from
the masters (their Colour), the theme colours below are only the email's design."""

from html import escape

# Frappe colour names (masters' Colour field) -> email colours
HEX = {
	"blue": "#2563eb", "green": "#16a34a", "red": "#dc2626", "orange": "#ea580c", "yellow": "#ca8a04",
	"gray": "#6b7280", "grey": "#6b7280", "purple": "#7c3aed", "pink": "#db2777", "cyan": "#0891b2",
}
BRAND = "#8e2229"  # TechPark maroon (the boards' accent)
INK, MUTED, LINE, SOFT = "#1f2937", "#6b7280", "#e5e7eb", "#f8fafc"
FONT = "font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def e(v):
	return escape(str(v if v not in (None, "") else ""))


def hexc(colour, default="gray"):
	return HEX.get(colour or default, colour if (colour or "").startswith("#") else HEX[default])


def pill(text, colour):
	if not text:
		return ""
	c = hexc(colour)
	return (f"<span style='display:inline-block;padding:2px 9px;border-radius:999px;font-size:11px;font-weight:600;"
	        f"color:{c};background:{c}1a;border:1px solid {c}33;white-space:nowrap'>{e(text)}</span>")


def a(text, url, colour=BRAND):
	return f"<a href='{e(url)}' style='color:{colour};text-decoration:none;font-weight:600;white-space:nowrap'>{e(text)}</a>" if url else e(text)


def initials(name):
	parts = [p for p in str(name or "?").split() if p]
	return "".join(p[0] for p in parts[:2]).upper() or "?"


def box(title, icon, count, body, accent=BRAND):
	badge = (f"<span style='display:inline-block;margin-left:8px;padding:1px 8px;border-radius:999px;background:{accent}14;"
	         f"color:{accent};font-size:12px;font-weight:700'>{count}</span>") if count is not None else ""
	return (f"<table width='100%' cellpadding='0' cellspacing='0' style='border:1px solid {LINE};"
	        f"border-radius:12px;background:#fff'><tr><td style='padding:14px 18px;border-bottom:1px solid {LINE}'>"
	        f"<span style='font-size:16px;font-weight:700;color:{INK}'>{icon}&nbsp; {e(title)}</span>{badge}</td></tr>"
	        f"<tr><td style='padding:6px 18px 14px'>{body}</td></tr></table>")


# 2026-11-30 (client: "use the whole screen"): full-width rows, and two smaller cards side by side
def card(*args, **kw):
	return f"<tr><td style='padding:0 24px 18px'>{box(*args, **kw)}</td></tr>"


def pair(left, right):
	return (f"<tr><td style='padding:0 24px 18px'><table width='100%' cellpadding='0' cellspacing='0'><tr>"
	        f"<td width='50%' valign='top' style='padding-right:9px'>{left}</td>"
	        f"<td width='50%' valign='top' style='padding-left:9px'>{right}</td></tr></table></td></tr>")


def empty(text):
	return f"<p style='margin:10px 0 2px;color:{MUTED};font-size:13px'>{e(text)}</p>"


def table(headers, rows, align=None):
	align = align or {}
	head = "".join(f"<th align='{align.get(i, 'left')}' style='padding:9px 8px;font-size:12px;text-transform:uppercase;letter-spacing:.4px;"
	               f"color:{MUTED};border-bottom:1px solid {LINE};font-weight:600'>{e(h)}</th>" for i, h in enumerate(headers))
	body = "".join(
		f"<tr style='background:{'#fff' if n % 2 == 0 else SOFT}'>"
		+ "".join(f"<td align='{align.get(i, 'left')}' style='padding:10px 8px;font-size:14px;color:{INK};border-bottom:1px solid {LINE};vertical-align:top'>{c}</td>"
		          for i, c in enumerate(r)) + "</tr>"
		for n, r in enumerate(rows))
	return f"<table width='100%' cellpadding='0' cellspacing='0' style='border-collapse:collapse;margin-top:6px'><tr>{head}</tr>{body}</table>"


def render(d, _=lambda s: s):
	"""d: the report data (see daily_report.build)."""
	st = d["stage_names"]  # {"Development": current name, "Sales": current name}
	tiles = "".join(
		f"<td width='16.6%' style='padding:6px'><table width='100%' cellpadding='0' cellspacing='0' style='background:#fff;border:1px solid {LINE};"
		f"border-top:4px solid {hexc(c)};border-radius:10px'><tr><td style='padding:12px 14px'>"
		f"<div style='font-size:32px;font-weight:800;color:{hexc(c)};line-height:1.1'>{v}</div>"
		f"<div style='font-size:13px;color:{MUTED};margin-top:3px'>{e(label)}</div></td></tr></table></td>"
		for i, (label, v, c) in enumerate(d["tiles"]))

	# highlights
	notes = []
	top = max(d["people"], key=lambda p: p["visits"], default=None)
	if top and top["visits"]:
		notes.append(("#16a34a", "🏆", _("Top performer: {0} with {1} visit(s)").format(top["name"], top["visits"])))
	if d["missed"]:
		notes.append(("#dc2626", "⚠️", _("{0} follow-up(s) were missed — see the list below").format(len(d["missed"]))))
	if d["progress_moved"]:
		notes.append(("#7c3aed", "🚀", _("{0} lead(s) moved to {1}").format(d["progress_moved"], st["Sales"])))
	idle = [p["name"] for p in d["people"] if not p["visits"]]
	if idle and d["people"]:
		notes.append(("#ea580c", "💤", _("No visit from: {0}").format(", ".join(idle[:6]) + (" …" if len(idle) > 6 else ""))))
	if not notes:
		notes.append((MUTED, "ℹ️", _("A quiet day: nothing needs attention.")))
	highlight = "".join(
		f"<tr><td style='padding:6px 10px;border-left:4px solid {c};background:{c}0f;border-radius:6px;font-size:13px;color:{INK}'>{icon}&nbsp; {e(text)}</td></tr>"
		f"<tr><td style='height:6px'></td></tr>" for c, icon, text in notes)

	# dashboard
	dash = "".join(
		f"<td align='center' style='padding:10px 4px'><div style='font-size:26px;font-weight:800;color:{hexc(c)}'>{v}</div>"
		f"<div style='font-size:13px;color:{MUTED}'>{e(label)}</div></td>" for label, v, c in d["dashboard"])
	dash = f"<table width='100%' cellpadding='0' cellspacing='0'><tr>{dash}</tr></table>"

	# team
	most = max([p["visits"] for p in d["people"]] + [1])
	team_rows = []
	for p in d["people"]:
		bar = int(100 * p["visits"] / most)
		team_rows.append([
			f"<table cellpadding='0' cellspacing='0'><tr><td style='width:30px;height:30px;border-radius:15px;background:{BRAND};color:#fff;"
			f"font-size:11px;font-weight:700;text-align:center'>{e(initials(p['name']))}</td><td style='padding-left:8px;font-weight:600'>{e(p['name'])}</td></tr></table>",
			f"<div style='font-weight:700'>{p['visits']}</div><div style='background:{LINE};border-radius:4px;height:5px;width:80px'>"
			f"<div style='background:{BRAND};border-radius:4px;height:5px;width:{max(bar, 2 if p['visits'] else 0)}%'></div></div>",
			pill(f"{st['Development'][:3]} {p['dev']}", d["stage_colours"].get("Development")) + " " + pill(f"{st['Sales'][:3]} {p['sales']}", d["stage_colours"].get("Sales")),
			e(p["leads"]),
			f"<span style='color:#16a34a;font-weight:700'>{p['done']}</span> / {p['due']}"
			+ (f"&nbsp; <span style='color:#dc2626;font-weight:700'>✕{p['missed']}</span>" if p["missed"] else ""),
			f"<span style='color:{'#dc2626' if p['overdue'] else MUTED};font-weight:700'>{p['overdue']}</span>",
		])
	team = table([_("Salesperson"), _("Visits"), _("Stage"), _("New Leads"), _("Follow-ups done"), _("Overdue")], team_rows,
	             {3: "center", 5: "center"}) if team_rows else empty(_("No salespeople."))

	# visits
	vrows = []
	for v in d["visits"]:
		vrows.append([
			f"<div style='font-weight:700'>{e(v['customer'])}</div><div style='color:{MUTED};font-size:12px'>{e(v['person'])}</div>",
			f"{pill(v['stage'], v['stage_colour'])}<div style='margin-top:4px'>{pill(v['status'], v['status_colour'])}</div>",
			f"<div>{e(v['application'])}</div><div style='font-size:12px'>{a(v['lead'], v['lead_url'])}</div>",
			f"<div>{e(v['next_action'])}</div><div style='color:{MUTED};font-size:12px'>{e(v['due'])}</div>",
			a(_("Open"), v["visit_url"]),
		])
	visits = table([_("Customer"), _("Stage / Status"), _("Application / Lead"), _("Next Action"), ""], vrows) if vrows else empty(_("No visits were submitted."))

	leads = table([_("Lead"), _("Customer"), _("Application"), _("Principal"), _("By")],
	              [[a(l["lead"], l["lead_url"]), e(l["customer"]), e(l["application"]), e(l["principal"]), e(l["by"])] for l in d["new_leads"]]
	              ) if d["new_leads"] else empty(_("No new Technical Leads."))
	progress = table([_("Lead"), _("Customer"), _("Application"), _("Change"), _("Now")],
	                 [[a(p["lead"], p["lead_url"]), e(p["customer"]), e(p["application"]), e(p["change"]), pill(p["now"], p["now_colour"])] for p in d["progress"]]
	                 ) if d["progress"] else empty(_("No lead changed its Progress."))
	fu = lambda rows, none: table([_("Salesperson"), _("Customer"), _("Action"), ""],
	                               [[e(f["person"]), f"<b>{e(f['customer'])}</b>", e(f["action"]), a(_("Open"), f["visit_url"])] for f in rows]) if rows else empty(none)

	demo = (f"<tr><td style='padding:0 24px 14px'><div style='background:#fff7e6;border:1px solid #fde3a7;color:#8a5a00;border-radius:8px;"
	        f"padding:8px 12px;font-size:12px'>{e(d['demo'])}</div></td></tr>") if d.get("demo") else ""
	logo = (f"<img src='{e(d['logo'])}' alt='' style='height:44px;width:44px;border-radius:10px;background:#fff;padding:4px;vertical-align:middle'>"
	        if d.get("logo") else "")
	# 2026-12-15 (client): every daily report starts with the greeting (TechPark Settings > Daily Report > Greeting)
	greeting = (f"<tr><td style='padding:22px 26px 18px;font-size:20px;font-weight:700;color:{INK};background:#fff'>{e(d['greeting'])}</td></tr>"
	            if d.get("greeting") else "")
	return f"""<!doctype html><html><body style="margin:0;padding:0;background:#f1f3f6;{FONT}">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f1f3f6;padding:20px 10px"><tr><td align="center">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:1200px;width:100%;background:#f8f9fb;border-radius:16px;overflow:hidden;border:1px solid {LINE}">
{greeting}
<tr><td style="background:{BRAND};background-image:linear-gradient(135deg,{BRAND} 0%,#5c1218 100%);padding:24px 26px;color:#fff">
 <table width="100%" cellpadding="0" cellspacing="0"><tr>
  <td>{logo}<span style="font-size:13px;letter-spacing:1.5px;text-transform:uppercase;opacity:.85;vertical-align:middle;margin-left:10px">{e(d['company'])}</span></td>
  <td align="right" style="font-size:12px;opacity:.85">{e(d['weekday'])}</td></tr></table>
 <div style="font-size:32px;font-weight:800;margin-top:14px">{e(_('Daily Report'))}</div>
 <div style="font-size:14px;opacity:.9;margin-top:2px">{e(_('Visits, leads and follow-ups of {0}').format(d['day']))}</div>
</td></tr>
<tr><td style="height:18px"></td></tr>
{demo}
<tr><td style="padding:0 18px 12px"><table width="100%" cellpadding="0" cellspacing="0"><tr>{tiles}</tr></table></td></tr>
<tr><td style="padding:0 24px 18px"><table width="100%" cellpadding="0" cellspacing="0">{highlight}</table></td></tr>
{card(_('Pipeline right now'), '📊', None, dash)}
{card(_('Team progress'), '👥', len(d['people']), team)}
{card(_('Visits'), '📍', len(d['visits']), visits)}
{card(_('New Technical Leads'), '🆕', len(d['new_leads']), leads, '#16a34a')}
{card(_('Lead progress'), '🎯', len(d['progress']), progress, '#7c3aed')}
{pair(box(_('Follow-ups missed on {0}').format(d['day']), '⏰', len(d['missed']), fu(d['missed'], _('No follow-up was missed. 👍')), '#dc2626'),
      box(_('Follow-ups due on {0}').format(d['next_day']), '📅', len(d['due_next']), fu(d['due_next'], _('Nothing due.')), '#ea580c'))}
<tr><td align="center" style="padding:6px 24px 26px">
 <a href="{e(d['dashboard_url'])}" style="display:inline-block;background:{BRAND};color:#fff;text-decoration:none;font-weight:700;font-size:14px;padding:11px 26px;border-radius:999px">{e(_('Open Dashboard'))}</a>
 <div style="font-size:11px;color:{MUTED};margin-top:14px">{e(_('Sent automatically by TechPark every morning.'))} <a href="{e(d['settings_url'])}" style="color:{MUTED}">{e(_('Change in TechPark Settings › Daily Report'))}</a></div>
</td></tr>
</table></td></tr></table></body></html>"""
