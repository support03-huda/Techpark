# Last edited: 2026-12-14
# Copyright (c) 2026, Techpark International
"""2026-12-14 (client): a lead's M/C Maker names are kept as text one per line (was comma separated), so the
customer's Technical Lead tab can pick them again. Rewrites the text of every lead from its M/C Maker rows and
copies it to the customer tab rows. Straight to the tables: frozen leads too, nothing else changes."""

import frappe


def execute():
	if not frappe.db.table_exists("TP Lead Machine Maker"):
		return
	rows = frappe.db.sql(
		"""select parent, machine_maker from `tabTP Lead Machine Maker`
		where parenttype = 'TP Technical Lead' and parentfield = 'machine_makers' order by parent, idx""",
		as_dict=True,
	)
	text = {}
	for r in rows:
		text.setdefault(r.parent, [])
		if r.machine_maker and r.machine_maker not in text[r.parent]:
			text[r.parent].append(r.machine_maker)
	for lead, names in text.items():
		frappe.db.set_value("TP Technical Lead", lead, "machine_maker", "\n".join(names), update_modified=False)
	frappe.db.sql(
		"""update `tabTP Customer Technical Lead` c join `tabTP Technical Lead` l on l.name = c.record
		set c.machine_maker = l.machine_maker"""
	)
