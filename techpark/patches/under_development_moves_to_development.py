# Last edited: 2026-12-10
# Copyright (c) 2026, Techpark International
# 2026-12-10 (client): a lead whose Progress is set to Under Development goes back to the Development stage.
# Fill "Moves Lead to Stage" on the Under Development progress (only if the client left it empty), then move the
# existing leads that are Under Development but still in another stage (e.g. Sales after a Regularised).
import frappe

from techpark.masters import LEAD_PROGRESS, K


def execute():
	progress = "Under Development"
	if not frappe.db.exists("TP Lead Progress", progress) or not frappe.db.has_column("TP Lead Progress", "moves_to_stage"):
		return
	if not frappe.db.get_value("TP Lead Progress", progress, "moves_to_stage"):
		stage = K("TP Stage", LEAD_PROGRESS[progress]["moves_to_stage"])
		if frappe.db.exists("TP Stage", stage):
			frappe.db.set_value("TP Lead Progress", progress, "moves_to_stage", stage, update_modified=False)
	stage = frappe.db.get_value("TP Lead Progress", progress, "moves_to_stage")
	if not stage:
		return
	from techpark.opportunity import refresh_opportunity

	for lead in frappe.get_all(
		"TP Technical Lead", filters={"progress": progress, "stage": ("!=", stage)}, fields=["name", "opportunity"]
	):
		frappe.db.set_value("TP Technical Lead", lead.name, "stage", stage, update_modified=False)
		if lead.opportunity:
			refresh_opportunity(lead.opportunity)
