# Last edited: 2026-12-07
# Copyright (c) 2026, Techpark International
"""Reporting line: who a user reports to. The person they report to approves their expenses first.
2026-11-26: Reports To by Principal: for these principals the work (customers, visits, lines) goes to another manager,
e.g. Shiv's Noritake customers -> Santosh, his Everloy customers -> Abhijeet. Reports To covers the rest."""

import frappe
from frappe import _
from frappe.model.document import Document


class TPTeamMember(Document):
	def validate(self):
		if self.reports_to and self.reports_to == self.user:
			frappe.throw(_("A person cannot report to themselves."))
		# 2026-11-26
		seen = set()
		for row in self.get("principal_reporting") or []:
			if row.reports_to == self.user:
				frappe.throw(_("Row {0}: a person cannot report to themselves.").format(row.idx))
			# 2026-12-07 (client): one principal may report to several managers (Noritake: Santosh and Abhijeet);
			# only the same principal + same manager twice is refused
			if (row.principal, row.reports_to) in seen:
				frappe.throw(_("Row {0}: {1} → {2} is entered twice.").format(row.idx, frappe.bold(row.principal), frappe.bold(row.reports_to)))
			seen.add((row.principal, row.reports_to))
