# Last edited: 2026-12-15
# Copyright (c) 2026, Techpark International
"""2026-12-15 (client: "make the sequence perfect"): Technical Lead IDs without gaps.

A deleted lead leaves its number unused (live: TL-00080 deleted, 106 leads up to TL-00107). Every lead after a gap
moves down one by one (TL-00081 -> TL-00080 ...) with Frappe's rename, which also changes every Link to it (visits,
visit principal lines, the customer's Technical Lead tab, comments, versions). Then the counter is set to the last
number, so the next lead continues the sequence. The prefix and number length come from the lead's naming
(autoname), nothing is fixed here. Runs once; with no gap it changes nothing."""

import re

import frappe
from frappe.model.rename_doc import rename_doc  # 2026-12-15: the full rename (frappe.rename_doc takes fewer options)

DOCTYPE = "TP Technical Lead"  # 2026-12-15: the doctype whose IDs are renumbered


def execute():
	autoname = frappe.get_meta(DOCTYPE).autoname or ""  # 2026-12-15: e.g. "TL-.#####"
	match = re.fullmatch(r"(.*?)\.?(#+)", autoname)  # 2026-12-15: prefix ("TL-") and the # digits
	if not match:
		return  # 2026-12-15: not a numbered series: nothing to renumber
	prefix, digits = match.group(1), len(match.group(2))  # 2026-12-15: "TL-", 5
	pattern = re.compile(re.escape(prefix) + r"(\d+)$")  # 2026-12-15: IDs made by that series

	numbered = []  # 2026-12-15: (number, name) of every lead in the series
	for name in frappe.get_all(DOCTYPE, pluck="name"):
		found = pattern.match(name)
		if found:
			numbered.append((int(found.group(1)), name))

	expected = 1  # 2026-12-15: the number the next lead in order should have
	for number, name in sorted(numbered):
		if number != expected:
			new = f"{prefix}{expected:0{digits}d}"  # 2026-12-15: e.g. TL-00080
			# 2026-12-15: force: leads are not renamed from the screen; the new number is always free (moving down in order)
			rename_doc(DOCTYPE, name, new, force=True, ignore_permissions=True, show_alert=False, rebuild_search=False)
		expected += 1

	# 2026-12-15: the counter continues after the last lead (next new lead = last + 1)
	frappe.db.sql("update `tabSeries` set current = %s where name = %s", (expected - 1, prefix))
