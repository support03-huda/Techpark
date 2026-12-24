# Last edited: 2026-12-24
# Copyright (c) 2026, Techpark International
"""Developments / opportunities from the visits.

Every principal row of a visit is one application line (customer + application / line + principal +
product category + wheel spec), the way the client follows a development: Introduction -> Enquiry ->
Sent to Principal -> Offer -> Trial PO -> Sample -> Trial -> Bulk Trial PO -> Regularised. A submitted
visit finds or makes the line's TP Opportunity and the opportunity takes its status, next action and
stage history from the line's latest submitted visit.
"""

import frappe
from frappe.utils import cstr, getdate


def sync_visit(dvr):
	"""DVR on_submit / on_update_after_submit: link every principal row to its opportunity and refresh it."""
	for row in dvr.principals:
		name = row.opportunity or find_or_make(dvr, row)
		if row.opportunity != name:
			row.db_set("opportunity", name, update_modified=False)
		refresh_opportunity(name)
	from techpark.opportunity_files import copy_visit_files  # 2026-12-17: the visit's attachments (email PDFs)

	copy_visit_files(dvr.name)  # 2026-12-17: also on its opportunities (lines are linked now)


def find_or_make(dvr, row):
	"""2026-11-25: one line per Technical Lead (client: the same lead showed twice when its category / spec
	changed between visits). Product Category and Spec no longer split a line; they follow the latest visit."""
	customer, application, principal = dvr.customer, row.application, row.principal
	found = lead_opportunity(row.get("technical_lead"))
	if found:
		return found
	# 2026-11-26: a lead without a line yet gets its own (another production line of the same application is another lead)
	found = None if row.get("technical_lead") else frappe.db.sql(
		"""select name from `tabTP Opportunity`
		where customer = %s and application = %s and principal = %s
		order by visits desc, creation
		limit 1""",
		(customer, application, principal),
	)
	if found:
		return found[0][0]
	doc = frappe.get_doc(
		{
			"doctype": "TP Opportunity",
			"customer": customer,
			"application": application,
			"principal": principal,
			"supplier_product_category": row.supplier_product_category,
			"spec": row.spec,
			"size": row.size,
			"sales_person": dvr.visited_by,
		}
	)
	doc.flags.skip_duplicate_check = True  # 2026-11-26: the same application on another production line is its own line
	doc.insert(ignore_permissions=True)
	return doc.name


def lead_opportunity(lead):
	"""2026-11-25: the existing line of a Technical Lead (the lead's own link, else one of its visits')."""
	if not lead:
		return None
	found = frappe.db.get_value("TP Technical Lead", lead, "opportunity")
	if found and frappe.db.exists("TP Opportunity", found):
		return found
	found = frappe.db.sql(
		"""select r.opportunity from `tabDVR Principal` r join `tabTP Opportunity` o on o.name = r.opportunity
		where r.parenttype = 'Daily Visit Report' and r.technical_lead = %s
		order by o.creation limit 1""",
		lead,
	)
	return found[0][0] if found else None


def refresh_opportunity(name):
	"""Status, next action, visit dates and stage history of an opportunity from its submitted visits."""
	from techpark.statuses import stage_progress, statuses_counting_as  # 2026-11-26: statuses are masters now

	if not frappe.db.exists("TP Opportunity", name):
		return
	rows = frappe.db.sql(
		"""
		select r.stage, r.development_status, r.sales_status, r.size, r.spec, r.supplier_product_category, r.remark, r.technical_lead,
			r.next_action as row_next_action, r.next_action_date as row_next_action_date, r.follow_up as row_follow_up,
			d.name as dvr, d.visit_date, d.visited_by, d.next_action, d.next_action_date, d.follow_up,
			d.discussion_notes
		from `tabDVR Principal` r
		join `tabDaily Visit Report` d on d.name = r.parent and r.parenttype = 'Daily Visit Report'
		where r.opportunity = %s and d.docstatus = 1
		order by d.visit_date, d.creation
		""",
		name,
		as_dict=True,
	)
	doc = frappe.get_doc("TP Opportunity", name)
	doc.set("history", [])
	last_status = None
	for r in rows:
		status = r.sales_status or r.development_status
		if status != last_status:
			doc.append(
				"history",
				{"date": r.visit_date, "status": status, "stage": r.stage, "visit": r.dvr, "by": r.visited_by, "remark": r.remark},
			)
			last_status = status

	latest = rows[-1] if rows else frappe._dict()
	status = latest.get("sales_status") or latest.get("development_status")
	doc.stage = latest.get("stage")
	doc.status = status
	doc.progress = stage_progress().get(status, 0)
	doc.lead_status = (
		"Won" if status in statuses_counting_as("Won")
		else "Lost" if status in statuses_counting_as("Lost")
		else "On Hold" if status in statuses_counting_as("On Hold")
		else "Open"
	)
	# 2026-11-26: the lead's Progress can move the line to another stage (Regularised -> Sales board) or close it
	apply_lead_progress(doc, rows)
	doc.present_status = latest.get("discussion_notes")
	doc.next_action = latest.get("row_next_action") or latest.get("next_action")
	doc.next_action_date = latest.get("row_next_action_date") or latest.get("next_action_date")
	doc.follow_up = latest.get("row_follow_up") or latest.get("follow_up")
	doc.last_visit = latest.get("visit_date")
	doc.last_dvr = latest.get("dvr")
	doc.first_visit = rows[0].visit_date if rows else None
	doc.visits = len(rows)
	if latest.get("visited_by"):
		doc.sales_person = latest.visited_by
	# Colleagues on the latest visit (shown as "Santosh / Vedant")
	joint = frappe.get_all("DVR Joint Visitor", filters={"parent": latest.get("dvr") or "", "parenttype": "Daily Visit Report"}, pluck="user")
	doc.joint_with = ", ".join(frappe.utils.get_fullname(u) for u in joint) or None
	if latest.get("size"):
		doc.size = latest.size
	# 2026-11-25: category / spec of the latest visit that has them
	for field in ("spec", "supplier_product_category"):
		value = next((r.get(field) for r in reversed(rows) if r.get(field)), None)
		if value:
			doc.set(field, value)
	# 2026-12-24 (client): Production Line of the line's Technical Lead (lists / reports filter by it)
	lead = next((r.technical_lead for r in reversed(rows) if r.get("technical_lead")), None)  # 2026-12-24: latest visit's lead
	if lead:  # 2026-12-24: a lead is linked
		doc.production_line = frappe.db.get_value("TP Technical Lead", lead, "production_line")  # 2026-12-24: copied
	set_milestones(doc, rows)
	doc.flags.ignore_permissions = True
	doc.save()
	update_technical_lead(doc, rows)
	# 2026-11-22: Sent to Principal -> the principal's Notion database
	try:
		from techpark.notion import on_opportunity_refresh

		on_opportunity_refresh(doc)
	except Exception:
		frappe.log_error(title="Notion push not queued: " + doc.name)


def apply_lead_progress(doc, rows):
	"""2026-11-26: TP Lead Progress > Moves Lead to Stage / Closes the Lead, on the lead's opportunity."""
	from techpark.statuses import first_status, progress_effect, stage_progress, stage_statuses

	lead = next((r.technical_lead for r in reversed(rows) if r.get("technical_lead")), None)
	if not lead:
		return
	effect = progress_effect(frappe.db.get_value("TP Technical Lead", lead, "progress"))
	if effect.closes_lead:
		doc.lead_status = "Lost"  # closed: off the boards (they show open lines)
	stage = effect.moves_to_stage
	if stage and stage != doc.stage:
		doc.stage = stage
		statuses = stage_statuses(stage)
		if statuses and doc.status not in statuses:
			# 2026-11-27: the line starts at that stage's first status (Sales: Regularise, client)
			doc.status = first_status(stage)
			doc.progress = stage_progress().get(doc.status, doc.progress)


def update_technical_lead(doc, rows):
	"""Show the line's stage and current status on its Technical Lead and the customer's Technical Lead tab."""
	lead = next((r.technical_lead for r in reversed(rows) if r.get("technical_lead")), None) or frappe.db.get_value(
		"TP Technical Lead", {"customer": doc.customer, "principal": doc.principal, "application": doc.application}
	)
	if not lead or not frappe.db.exists("TP Technical Lead", lead):
		return
	from techpark.statuses import progress_effect

	# 2026-11-26: a line that ended (Closed / Cancelled: counts as Lost) or a closing Progress closes the lead
	closed = 1 if doc.lead_status == "Lost" or progress_effect(frappe.db.get_value("TP Technical Lead", lead, "progress")).closes_lead else 0
	frappe.db.set_value(
		"TP Technical Lead",
		lead,
		{"stage": doc.stage, "current_status": doc.status, "opportunity": doc.name, "last_visit": doc.last_visit, "is_closed": closed},
		update_modified=False,
	)
	frappe.db.set_value(
		"TP Customer Technical Lead", {"record": lead}, {"stage": doc.stage, "current_status": doc.status}, update_modified=False
	)


# Visit status -> value of the Samples / Trials / Bulk Trials PO / Regularised columns (the client's
# Development Status sheet). The latest matching visit wins.
# 2026-11-26: not used any more: the mapping is on the status masters (masters.MILESTONES seeds it)
MILESTONES = {
	"samples": {"Sample Received": "Received"},
	"trials": {
		"Trial PO Received": "To Try",
		"Sample Received": "To Try",
		"Trial in Progress": "In Progress",
		"Retest": "In Progress",
		"Successful Trial": "Successful",
		"Trial Failed": "Failed",
	},
	"bulk_trial_po": {"Bulk Trial PO": "Received"},
	"regularised": {"Regularization": "Regularised"},
}


def set_milestones(doc, rows):
	"""Fill the milestone columns from the visits. A value entered by hand that the visits cannot give
	(Supplied, Not Tried, Cost Problem ...) is kept, except that a regularisation always shows."""
	from techpark.statuses import milestones, statuses_counting_as
	from techpark.techpark.doctype.daily_visit_report.daily_visit_report import is_sales, trial_done as trial_done_status

	# 2026-11-26: which column a status fills is set on the TP Development / Sales Status masters
	mapping_by_field = milestones()
	trial_done = mapping_by_field["trials"].get(trial_done_status())  # 2026-11-27: by App Key
	trial_lost = {mapping_by_field["trials"].get(s) for s in statuses_counting_as("Lost")} - {None}
	found = {}
	for r in rows:
		status = r.sales_status or r.development_status
		for field, mapping in mapping_by_field.items():
			if status in mapping:
				found[field] = mapping[status]
		# In the Sales stage the trial was successful (also when a visit skipped the trial status).
		if is_sales(r.stage) and trial_done and found.get("trials") not in trial_lost:
			found["trials"] = trial_done
	for field, value in found.items():
		current = doc.get(field)
		if not current or current in mapping_by_field[field].values() or field == "regularised":
			doc.set(field, value)


def follow_up_state(opportunity, open_todos, today):
	"""Overdue / Due Soon / Planned while the follow-up is open; empty when done or none."""
	from frappe import _
	from frappe.utils import date_diff

	if not opportunity.next_action_date or (opportunity.follow_up and opportunity.follow_up not in open_todos):
		return ""
	days = date_diff(getdate(opportunity.next_action_date), today)
	if days < 0:
		return _("Overdue")
	return _("Due Soon") if days <= 3 else _("Planned")
