# Last edited: 2026-12-17
# Copyright (c) 2026, Techpark International
"""2026-12-17 (client): Notion by button. Principals that already push to Notion get the default Notion Columns
rows, and the files already attached to submitted visits are attached to their opportunities too."""

import frappe  # 2026-12-17: Frappe API


def execute():
	from techpark.notion import default_columns  # 2026-12-17: the first rows
	from techpark.opportunity_files import copy_visit_files  # 2026-12-17: visit files -> opportunities

	for name in frappe.get_all("Principal", filters={"notion_enabled": 1}, pluck="name"):  # 2026-12-17: principals that push
		doc = frappe.get_doc("Principal", name)  # 2026-12-17: the principal
		if doc.get("notion_columns"):  # 2026-12-17: set up already
			continue  # 2026-12-17: keep them
		for row in default_columns():  # 2026-12-17: each default column
			doc.append("notion_columns", row)  # 2026-12-17: added
		doc.save(ignore_permissions=True)  # 2026-12-17: stored
	visits = frappe.get_all(  # 2026-12-17: submitted visits that have attachments
		"File",  # 2026-12-17: attachments
		filters={"attached_to_doctype": "Daily Visit Report", "is_folder": 0},  # 2026-12-17: on visits
		pluck="attached_to_name",  # 2026-12-17: the visit names
		distinct=True,  # 2026-12-17: each once
	)
	for visit in visits:  # 2026-12-17: each visit
		if frappe.db.get_value("Daily Visit Report", visit, "docstatus") == 1:  # 2026-12-17: submitted (lines linked)
			copy_visit_files(visit)  # 2026-12-17: onto its opportunities
