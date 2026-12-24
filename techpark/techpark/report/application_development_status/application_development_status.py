# Last edited: 2026-12-24
# Copyright (c) 2026, Techpark International
"""Where each development stands: one row per opportunity (customer + application / line + principal +
wheel spec), like the client's Development Status and Sales Follow-up sheets. The status is the line's
latest submitted visit (techpark/opportunity.py). Salespeople see their own opportunities."""

import frappe
from frappe import _
from frappe.utils import getdate, today

from techpark.opportunity import follow_up_state
from techpark.statuses import stage_progress  # 2026-11-26: statuses are masters now
from techpark.masters import STAGE, K  # 2026-11-27: stages by App Key

# 2026-11-26: importance order = Sort Order of the TP Priority master


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = get_data(filters)
	return get_columns(), data, None, get_chart(data)


def get_columns():
	return [
		{"fieldname": "opportunity", "label": _("Opportunity"), "fieldtype": "Link", "options": "TP Opportunity", "width": 105},
		{"fieldname": "salesperson", "label": _("Sales Person"), "fieldtype": "Data", "width": 130},
		{"fieldname": "region", "label": _("Region"), "fieldtype": "Data", "width": 100},
		{"fieldname": "customer_name", "label": _("Customer"), "fieldtype": "Data", "width": 180},
		{"fieldname": "industry", "label": _("Industry Domain"), "fieldtype": "Data", "width": 130},  # 2026-11-21: the customer's Industry Domain
		{"fieldname": "application", "label": _("Application / Line"), "fieldtype": "Data", "width": 180},
		{"fieldname": "production_line", "label": _("Production Line"), "fieldtype": "Data", "width": 130},  # 2026-12-24 (client)
		{"fieldname": "principal", "label": _("Principal"), "fieldtype": "Link", "options": "Principal", "width": 95},
		{"fieldname": "spec", "label": _("Principal Product Spec"), "fieldtype": "Data", "width": 150},
		{"fieldname": "size", "label": _("Principal Product Size"), "fieldtype": "Data", "width": 130},
		{"fieldname": "invoice_oc", "label": _("Invoice / OC"), "fieldtype": "Data", "width": 130},
		{"fieldname": "samples", "label": _("Samples"), "fieldtype": "Data", "width": 95},
		{"fieldname": "trials", "label": _("Trials"), "fieldtype": "Data", "width": 95},
		{"fieldname": "bulk_trial_po", "label": _("Bulk Trials PO"), "fieldtype": "Data", "width": 110},
		{"fieldname": "regularised", "label": _("Regularised"), "fieldtype": "Data", "width": 110},
		{"fieldname": "importance", "label": _("Priority"), "fieldtype": "Data", "width": 90},  # 2026-11-27: label Priority (client)
		{"fieldname": "stage", "label": _("Stage"), "fieldtype": "Data", "width": 100},
		{"fieldname": "lead_stage", "label": _("Status"), "fieldtype": "Data", "width": 140},
		{"fieldname": "present_status", "label": _("Present Status"), "fieldtype": "Data", "width": 260},
		{"fieldname": "stage_completed", "label": _("Progress"), "fieldtype": "Percent", "width": 85},
		{"fieldname": "next_action", "label": _("Next Action"), "fieldtype": "Data", "width": 220},
		{"fieldname": "next_action_date", "label": _("Next Action By"), "fieldtype": "Date", "width": 110},
		{"fieldname": "follow_up", "label": _("Follow-up"), "fieldtype": "Data", "width": 95},
		{"fieldname": "last_visit", "label": _("Last Visit"), "fieldtype": "Date", "width": 100},
		{"fieldname": "visits", "label": _("Visits"), "fieldtype": "Int", "width": 65},
		{"fieldname": "lead_status", "label": _("Result"), "fieldtype": "Data", "width": 80},
		{"fieldname": "remarks", "label": _("Status / Notes"), "fieldtype": "Data", "width": 220},
		{"fieldname": "customer", "label": _("Customer Code"), "fieldtype": "Link", "options": "TP Customer", "width": 105},
		{"fieldname": "dvr", "label": _("Latest Visit"), "fieldtype": "Link", "options": "Daily Visit Report", "width": 150},
	]


def get_data(filters):
	conditions = {"visits": (">", 0)}
	for field, column in (
		("customer", "customer"), ("principal", "principal"), ("visited_by", "sales_person"),
		("stage", "stage"), ("status", "status"), ("lead_status", "lead_status"), ("importance", "importance"),
	):
		if filters.get(field):
			conditions[column] = filters[field]
	if filters.open_only:
		conditions["lead_status"] = ("not in", ("Won", "Lost"))
	for field in ("application", "production_line", "spec", "size"):  # 2026-12-24 (client): text filters, part of the text is enough
		if filters.get(field):  # 2026-12-24: filled
			conditions[field] = ("like", f"%{filters[field].strip()}%")  # 2026-12-24: contains

	# get_list applies the permissions: a salesperson sees only their own opportunities.
	opportunities = frappe.get_list(
		"TP Opportunity",
		filters=conditions,
		fields=[
			"name", "customer", "customer_name", "application", "production_line", "principal",  # 2026-12-24: + production line "category_name", "spec", "size",
			"importance", "sales_person", "stage", "status", "progress", "lead_status", "next_action",
			"next_action_date", "follow_up", "last_visit", "last_dvr", "visits", "remarks", "present_status", "joint_with",
			"invoice_oc", "samples", "trials", "bulk_trial_po", "regularised",
		],
		limit_page_length=0,
	)
	customers = {
		c.name: c
		for c in frappe.get_all(
			"TP Customer",
			filters={"name": ("in", list({o.customer for o in opportunities}) or [""])},
			fields=["name", "territory_region", "industry_domain"],
		)
	}
	open_todos = set(
		frappe.get_all(
			"ToDo",
			filters={"name": ("in", [o.follow_up for o in opportunities if o.follow_up] or [""]), "status": "Open"},
			pluck="name",
		)
	)
	now = getdate(today())
	rows = []
	for o in opportunities:
		customer = customers.get(o.customer) or frappe._dict()
		rows.append(
			{
				"opportunity": o.name,
				"customer": o.customer,
				"customer_name": o.customer_name,
				"region": customer.territory_region,
				"industry": customer.industry_domain,
				"application": o.application,
				"production_line": o.production_line,  # 2026-12-24 (client)
				"principal": o.principal,
				"supplier_product_category": o.category_name,
				"spec": o.spec,
				"size": o.size,
				"importance": o.importance,
				"invoice_oc": o.invoice_oc,
				"samples": o.samples,
				"trials": o.trials,
				"bulk_trial_po": o.bulk_trial_po,
				"regularised": o.regularised,
				"stage": o.stage,
				"lead_stage": o.status,
				"present_status": " ".join((o.present_status or "").split()),
				"stage_completed": o.progress or stage_progress().get(o.status, 0),
				"lead_status": o.lead_status,
				"last_visit": o.last_visit,
				"visits": o.visits,
				"next_action": o.next_action,
				"next_action_date": o.next_action_date,
				"follow_up": follow_up_state(o, open_todos, now),
				"salesperson": " / ".join(
					filter(None, [frappe.utils.get_fullname(o.sales_person) if o.sales_person else "", (o.joint_with or "").replace(", ", " / ")])
				),
				"remarks": o.remarks,
				"dvr": o.last_dvr,
			}
		)
	from techpark.masters import priority_order

	order = priority_order()
	rows.sort(key=lambda r: (order.get(r["importance"], 9999), r["customer_name"] or "", r["application"] or ""))
	return rows


def get_chart(rows):
	"""Opportunities at each status (Development then Sales)."""
	stages = [s for s in stage_progress() if any(r["lead_stage"] == s for r in rows)]
	if not stages:
		return None
	return {
		"data": {
			"labels": stages,
			"datasets": [
				{"name": _(stage), "values": [sum(r["lead_stage"] == s and r["stage"] == stage for r in rows) for s in stages]}
				for stage in (K(STAGE, "Development"), K(STAGE, "Sales"))  # 2026-11-27: current names
			],
		},
		"type": "bar",
		"colors": ["#f59f00", "#228be6"],
		"barOptions": {"stacked": 1, "spaceRatio": 0.35},
	}
