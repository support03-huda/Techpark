# Last edited: 2026-12-17
# Copyright (c) 2026, Techpark International
"""2026-12-17 (client): a file attached to a visit (sidebar Attachments, e.g. the enquiry email saved as PDF) is
attached to the visit's opportunities too, so it can go to the principal's Notion from there.

The copy points to the same stored file (no second upload). A file attached to a draft visit is copied when the
visit is submitted (its lines get their opportunity then); one attached later is copied at once."""

import frappe  # 2026-12-17: Frappe API

VISIT = "Daily Visit Report"  # 2026-12-17: the visit doctype (DocType name, not a business value)
OPPORTUNITY = "TP Opportunity"  # 2026-12-17: the opportunity doctype


def _opportunities(visit):
	"""2026-12-17: the opportunities of a visit's principal lines."""
	return frappe.get_all(  # 2026-12-17: lines of the visit
		"DVR Principal",  # 2026-12-17: visit principal rows
		filters={"parent": visit, "parenttype": VISIT, "opportunity": ("is", "set")},  # 2026-12-17: linked lines only
		pluck="opportunity",  # 2026-12-17: the opportunity names
		distinct=True,  # 2026-12-17: each once
	)


def _copy(f, opportunity):
	"""2026-12-17: attach a visit's file to an opportunity (once)."""
	if frappe.db.exists("File", {"attached_to_doctype": OPPORTUNITY, "attached_to_name": opportunity, "file_url": f.file_url}):  # 2026-12-17
		return  # 2026-12-17: already there
	frappe.get_doc(  # 2026-12-17: new attachment row
		{
			"doctype": "File",  # 2026-12-17: Frappe attachment
			"file_name": f.file_name,  # 2026-12-17: same name
			"file_url": f.file_url,  # 2026-12-17: same stored file
			"is_private": f.is_private,  # 2026-12-17: same privacy
			"attached_to_doctype": OPPORTUNITY,  # 2026-12-17: on the opportunity
			"attached_to_name": opportunity,  # 2026-12-17: which one
		}
	).insert(ignore_permissions=True)  # 2026-12-17: system copy


def copy_visit_files(visit):
	"""2026-12-17: every file of a visit onto its opportunities (called when the visit is submitted / updated)."""
	opportunities = _opportunities(visit)  # 2026-12-17: the visit's lines
	if not opportunities:  # 2026-12-17: no line yet
		return  # 2026-12-17: nothing to do
	files = frappe.get_all(  # 2026-12-17: the visit's attachments
		"File",  # 2026-12-17: Frappe attachments
		filters={"attached_to_doctype": VISIT, "attached_to_name": visit, "is_folder": 0},  # 2026-12-17: this visit
		fields=["file_name", "file_url", "is_private"],  # 2026-12-17: what a copy needs
	)
	for f in files:  # 2026-12-17: each file
		for opportunity in opportunities:  # 2026-12-17: each line
			_copy(f, opportunity)  # 2026-12-17: attach


def on_file_insert(doc, method=None):
	"""2026-12-17: File after_insert: a file attached to a visit goes to its opportunities at once."""
	if doc.attached_to_doctype != VISIT or not doc.attached_to_name or doc.is_folder:  # 2026-12-17: not a visit's file
		return  # 2026-12-17: nothing to do
	for opportunity in _opportunities(doc.attached_to_name):  # 2026-12-17: lines of that visit (none on a draft)
		_copy(doc, opportunity)  # 2026-12-17: attach
