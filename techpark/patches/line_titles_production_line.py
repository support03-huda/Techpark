# Last edited: 2026-12-24
# Copyright (c) 2026, Techpark International
"""2026-12-24 (client): Opportunities get the Production Line of their Technical Lead, and Opportunities / Visits get
the title Customer · Application · Prod. Line · Spec · Size, so lines with the same customer and application can be
told apart in the lists. Written straight to the database (no modified date change)."""

import frappe  # 2026-12-24: Frappe API


def _title(parts):
	"""2026-12-24: the non-empty parts joined with " · "."""
	return " · ".join(p.strip() for p in parts if p and str(p).strip())  # 2026-12-24: empty parts left out


def execute():
	opportunities = frappe.get_all(  # 2026-12-24: every opportunity
		"TP Opportunity",  # 2026-12-24: doctype
		fields=["name", "customer_name", "application", "production_line", "spec", "size", "principal", "last_dvr"],  # 2026-12-24
	)
	for o in opportunities:  # 2026-12-24: each line
		lead = frappe.db.sql(  # 2026-12-24: lead of its latest submitted visit
			"""select r.technical_lead from `tabDVR Principal` r join `tabDaily Visit Report` d on d.name = r.parent
			where r.opportunity = %s and r.parenttype = 'Daily Visit Report' and d.docstatus = 1 and r.technical_lead is not null
			order by d.visit_date desc, d.creation desc limit 1""",  # 2026-12-24: latest first
			o.name,  # 2026-12-24: this opportunity
		)
		if lead:  # 2026-12-24: a lead is linked
			o.production_line = frappe.db.get_value("TP Technical Lead", lead[0][0], "production_line")  # 2026-12-24: its line
		title = _title((o.customer_name, o.application, o.production_line, o.spec, o.size, o.principal))  # 2026-12-24: new title
		frappe.db.set_value("TP Opportunity", o.name, {"production_line": o.production_line, "title": title}, update_modified=False)  # 2026-12-24
	for v in frappe.get_all(  # 2026-12-24: every visit
		"Daily Visit Report",  # 2026-12-24: doctype
		fields=["name", "customer_name", "application", "production_line", "spec", "size"],  # 2026-12-24: title parts
	):
		title = _title((v.customer_name, v.application, v.production_line, v.spec, v.size)) or v.customer_name  # 2026-12-24: new title
		frappe.db.set_value("Daily Visit Report", v.name, "title", title, update_modified=False)  # 2026-12-24: stored
