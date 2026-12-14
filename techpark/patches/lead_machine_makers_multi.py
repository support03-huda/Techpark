# Last edited: 2026-12-14
# Copyright (c) 2026, Techpark International
"""2026-12-14 (client): Technical Lead M/C Maker became a multiple select (TP Lead Machine Maker rows).
The one maker each lead had (still in its machine_maker column) becomes its first row. Written straight to the
table so frozen leads are moved too and nothing else on the lead changes."""

import frappe


def execute():
	if not frappe.db.table_exists("TP Lead Machine Maker"):
		return
	leads = frappe.db.sql(
		"""select name, machine_maker from `tabTP Technical Lead` where ifnull(machine_maker, '') != ''""", as_dict=True
	)
	for lead in leads:
		if frappe.db.exists("TP Lead Machine Maker", {"parent": lead.name, "parentfield": "machine_makers"}):
			continue
		# a saved master value may itself hold commas ("JTEKT, Junker,Landis"): then it stays one maker
		whole = lead.machine_maker.strip()
		makers = [whole] if frappe.db.exists("TP Machine Maker", whole) else [m.strip() for m in whole.split(",") if m.strip()]
		for idx, maker in enumerate(dict.fromkeys(makers), 1):
			if not frappe.db.exists("TP Machine Maker", maker):
				continue
			row = frappe.get_doc(
				{
					"doctype": "TP Lead Machine Maker",
					"parent": lead.name,
					"parenttype": "TP Technical Lead",
					"parentfield": "machine_makers",
					"idx": idx,
					"machine_maker": maker,
				}
			)
			row.db_insert()
