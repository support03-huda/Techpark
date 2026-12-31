# Last edited: 2026-12-31  (users in TechPark Settings > Leave Out These Users get no row in the report)
# Copyright (c) 2026, Techpark International
"""2026-11-30 (client): a daily email to the admins about the day before — visits (DVR), leads, the dashboard
numbers, every salesperson's progress and the follow-ups.

Who gets it, whether it goes and at what hour: TechPark Settings > Daily Report (nothing hard coded).
The hourly job sends it once a day, at that hour. To see it without sending:
	bench --site <site> execute techpark.daily_report.preview
"""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, formatdate, get_fullname, getdate, now_datetime, today

from techpark.masters import PRIORITY, STAGE, K
from techpark.reminders import has_outgoing_email, link
from techpark.techpark.doctype.techpark_settings.techpark_settings import get_setting

SENT_KEY = "techpark_daily_report_sent"


# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------


def hourly():
	"""Hourly job: send once a day at TechPark Settings > Send At (Hour)."""
	if not get_setting("daily_report") or now_datetime().hour != get_setting("daily_report_hour"):
		return
	if frappe.db.get_default(SENT_KEY) == today():
		return
	send()
	frappe.db.set_default(SENT_KEY, today())


def send(day=None):
	html, subject = build(day)
	recipients = report_recipients()
	if not recipients:
		return []
	if not has_outgoing_email():
		frappe.log_error(title="TechPark daily report: no outgoing email account")
		return []
	frappe.sendmail(recipients=recipients, subject=subject, message=html, reference_doctype="TechPark Settings")
	return recipients


def preview(day=None):
	"""Print the recipients and save the email as HTML in the site's private files folder (nothing is sent)."""
	html, subject = build(day)
	path = frappe.get_site_path("private", "files", "techpark_daily_report_preview.html")
	with open(path, "w") as f:
		f.write(html)
	print(subject)
	print("To:", ", ".join(report_recipients()) or "nobody (no enabled user has the Daily Report roles)")
	print("Saved:", path)


def report_recipients():
	from techpark.roles import report_roles

	users = frappe.get_all("Has Role", filters={"parenttype": "User", "role": ("in", list(report_roles()))}, pluck="parent", distinct=True)
	rows = frappe.get_all("User", filters={"name": ("in", users or [""]), "enabled": 1, "user_type": "System User"}, fields=["name", "email"])
	return sorted({r.email for r in rows if r.email and r.name not in ("Administrator", "Guest")})


# ---------------------------------------------------------------------------
# Data of the day
# ---------------------------------------------------------------------------


def build(day=None):
	day = getdate(day) if day else getdate(add_days(today(), -1))
	visits = frappe.db.sql(
		"""select d.name, d.visited_by, d.customer_name, d.dvr_stage, d.technical_lead, d.application, d.principal,
			coalesce(nullif(d.sales_status, ''), d.development_status) as status, d.next_action, d.next_action_date
		from `tabDaily Visit Report` d where d.docstatus = 1 and d.visit_date = %s order by d.visited_by, d.visit_time""",
		day,
		as_dict=True,
	)
	new_leads = frappe.db.sql(
		"""select name, customer_name, application, principal, owner from `tabTP Technical Lead`
		where date(lead_created_on) = %s order by name""",
		day,
		as_dict=True,
	)
	# Progress set by a visit (Regularised -> Sales, Evaluation Failed / Lost -> closed), noted on the lead's timeline
	progress = frappe.db.sql(
		"""select c.reference_name as lead, c.content, l.customer_name, l.application, l.stage, l.is_closed
		from `tabComment` c join `tabTP Technical Lead` l on l.name = c.reference_name
		where c.reference_doctype = 'TP Technical Lead' and c.comment_type = 'Info' and date(c.creation) = %s
			and c.content like 'Progress %%' order by c.creation""",
		day,
		as_dict=True,
	)
	follow_ups = frappe.db.sql(
		"""select t.allocated_to, t.status, t.date, d.customer_name, d.name as dvr,
			case when t.name = d.follow_up then d.next_action else t.description end as action
		from `tabToDo` t join `tabDaily Visit Report` d on d.name = t.reference_name
		where t.reference_type = 'Daily Visit Report' and d.docstatus = 1 and t.status != 'Cancelled'
			and t.date between %s and %s order by t.date, t.allocated_to""",
		(day, add_days(day, 1)),
		as_dict=True,
	)
	due_day = [f for f in follow_ups if getdate(f.date) == day]
	due_next = [f for f in follow_ups if getdate(f.date) == add_days(day, 1)]
	overdue = frappe.db.sql(
		"""select t.allocated_to, count(*) as n from `tabToDo` t join `tabDaily Visit Report` d on d.name = t.reference_name
		where t.reference_type = 'Daily Visit Report' and d.docstatus = 1 and t.status = 'Open' and t.date <= %s
		group by t.allocated_to""",
		day,
	)
	overdue = dict(overdue)
	board = dashboard_numbers(day)
	from techpark.masters import colours
	from techpark.roles import app_roles
	from techpark.statuses import status_rows

	stage_colour = colours().get("TP Stage", {})
	result_colour = {"Won": "green", "Lost": "red", "On Hold": "gray"}  # what a status counts as -> pill colour
	status_colour = {r.name: result_colour.get(r.result, "blue") for r in status_rows()}

	people = defaultdict(lambda: defaultdict(int))
	# 2026-12-31 (client): users picked in TechPark Settings > Daily Report > Leave Out These Users get no row in the report
	leave_out = set(frappe.get_all("TP Pending Work User", filters={"parenttype": "TechPark Settings",
	                                                               "parentfield": "daily_report_leave_out"}, pluck="user"))
	for user in frappe.get_all("Has Role", filters={"parenttype": "User", "role": ("in", list(app_roles()))}, pluck="parent", distinct=True):
		if frappe.db.get_value("User", user, "enabled") and user not in ("Administrator", "Guest"):
			people[user]
	for v in visits:
		people[v.visited_by]["visits"] += 1
		people[v.visited_by]["sales" if v.dvr_stage == K(STAGE, "Sales") else "dev"] += 1
	for lead in new_leads:
		people[lead.owner]["leads"] += 1
	for f in due_day:
		people[f.allocated_to]["due"] += 1
		people[f.allocated_to]["done" if f.status == "Closed" else "missed"] += 1
	for user, n in overdue.items():
		people[user]["overdue"] = n

	moved = [p for p in progress if p.stage == K(STAGE, "Sales") and not p.is_closed]
	closed = [p for p in progress if p.is_closed]
	missed = [f for f in due_day if f.status != "Closed"]
	url = lambda route, name: f"{frappe.utils.get_url()}/app/{route}/{name}" if name else ""
	fu = lambda rows: [{"person": get_fullname(f.allocated_to), "customer": f.customer_name, "action": frappe.utils.strip_html(f.action or "")[:160],
	                    "visit_url": url("daily-visit-report", f.dvr)} for f in rows]
	data = {
		"company": frappe.db.get_single_value("TechPark Settings", "email_sender_name") or "TechPark",
		"logo": logo_url(),
		"day": formatdate(day),
		"next_day": formatdate(add_days(day, 1)),
		"weekday": _(getdate(day).strftime("%A")),
		"stage_names": {k: K(STAGE, k) for k in ("Development", "Sales")},
		"stage_colours": {k: stage_colour.get(K(STAGE, k)) for k in ("Development", "Sales")},
		"tiles": [
			(_("Visits"), len(visits), "blue"), (_("New Leads"), len(new_leads), "green"),
			(_("Moved to {0}").format(K(STAGE, "Sales")), len(moved), "purple"), (_("Leads Closed"), len(closed), "red"),
			(_("Follow-ups Due"), len(due_day), "orange"), (_("Follow-ups Missed"), len(missed), "red" if missed else "gray"),
		],
		"dashboard": [
			(_("Open Lines"), board["open"], "blue"), (K(STAGE, "Development"), board["development"], stage_colour.get(K(STAGE, "Development"))),
			(K(STAGE, "Sales"), board["sales"], stage_colour.get(K(STAGE, "Sales"))), (_("High Priority"), board["high"], "red"),
			(_("Next Action Overdue"), board["overdue"], "orange"),
		],
		"people": [{"name": get_fullname(u), **{k: p[k] for k in ("visits", "dev", "sales", "leads", "due", "done", "missed", "overdue")}}
		           for u, p in sorted(people.items(), key=lambda kv: (-kv[1]["visits"], get_fullname(kv[0])))
		           if u not in leave_out],  # 2026-12-31 (client): TechPark Settings > Daily Report > Leave Out These Users
		"visits": [{"person": get_fullname(v.visited_by), "customer": v.customer_name, "stage": v.dvr_stage, "stage_colour": stage_colour.get(v.dvr_stage),
		            "status": v.status, "status_colour": status_colour.get(v.status, "blue"), "lead": v.technical_lead,
		            "lead_url": url("tp-technical-lead", v.technical_lead), "application": v.application, "next_action": v.next_action,
		            "due": formatdate(v.next_action_date) if v.next_action_date else "", "visit_url": url("daily-visit-report", v.name)} for v in visits],
		"new_leads": [{"lead": l.name, "lead_url": url("tp-technical-lead", l.name), "customer": l.customer_name, "application": l.application,
		               "principal": l.principal, "by": get_fullname(l.owner)} for l in new_leads],
		"progress": [{"lead": p.lead, "lead_url": url("tp-technical-lead", p.lead), "customer": p.customer_name, "application": p.application,
		              "change": frappe.utils.strip_html(p.content), "now": _("Closed") if p.is_closed else p.stage,
		              "now_colour": "red" if p.is_closed else stage_colour.get(p.stage)} for p in progress],
		"progress_moved": len(moved),
		"missed": fu(missed),
		"due_next": fu(due_next),
		"greeting": get_setting("daily_report_greeting"),  # 2026-12-15 (client): opens the email (TechPark Settings > Daily Report > Greeting)
		"dashboard_url": frappe.utils.get_url("/desk/techpark-dashboard"),
		"settings_url": frappe.utils.get_url("/app/techpark-settings"),
	}
	subject = _("TechPark daily report — {0}: {1} visits, {2} new leads, {3} follow-ups missed").format(
		formatdate(day), len(visits), len(new_leads), len(missed)
	)
	from techpark.daily_report_view import render as render_view

	return render_view(data, _), subject


def dashboard_numbers(day):
	opps = frappe.get_all("TP Opportunity", filters={"visits": (">", 0), "lead_status": ("in", ("Open", "On Hold"))},
	                      fields=["stage", "importance", "next_action_date"])
	return {
		"open": len(opps),
		"development": sum(1 for o in opps if o.stage == K(STAGE, "Development")),
		"sales": sum(1 for o in opps if o.stage == K(STAGE, "Sales")),
		"high": sum(1 for o in opps if o.importance == K(PRIORITY, "High")),
		"overdue": sum(1 for o in opps if o.next_action_date and getdate(o.next_action_date) <= day),
	}


def logo_url():
	from techpark.branding import company_logo

	logo = company_logo()
	return frappe.utils.get_url(logo) if logo and logo.startswith("/") else logo


@frappe.whitelist()
def preview_report(day=None):
	"""2026-11-30: TechPark Settings > Preview Daily Report (admins): the email as it would go out, nothing is sent."""
	from techpark.permission import is_manager

	if not is_manager():
		frappe.throw(_("Only an admin can preview the daily report."), frappe.PermissionError)
	html, subject = build(day)
	return {"subject": subject, "html": html, "recipients": report_recipients()}
