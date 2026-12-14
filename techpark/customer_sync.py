# Last edited: 2026-12-14
# Copyright (c) 2026, Techpark International
"""Two-way sync between the TP Customer tabs and the real records.

The Contacts / Plants / Production / Commercial / Technical / Visits tabs on TP
Customer are editable child tables. The real Customer Contact, Plant, Customer
Product Production, Customer Turnover, Customer Segment Application, Wheel
Specification, Wheel Consumption, Manufacturing Details and Daily Visit Report
records stay the source of truth (reports, links and notifications use them):

* Saving a TP Customer pushes its rows to the records: new row -> new record,
  edited row -> record updated, removed row -> record deleted.
* Saving or deleting a record anywhere else rebuilds that customer's table
  (doc_events in hooks.py), so the tab never goes stale.

Each child row keeps the id of its record in `record`.

A segment's Applications / Competitors are tables themselves, which a child row
cannot hold: the row shows them as read-only text and they are edited on the record.

Visits are submittable: a new or draft row is submitted on save when
"Submit DVR on Save" is ticked; on submitted visits only Lead Status / Lead Stage
can be changed (Allow on Submit); anything else is amended or cancelled from the DVR itself.
"""

import frappe
from frappe import _
from frappe.utils import cstr, flt, now_datetime

# Order matters: plants first, the other tables may point to them.
TABLES = {
	"contacts": {
		"label": "Contacts",
		"child": "Company contacts",
		"doctype": "Customer Contact",
		"fields": ["person_name", "designation", "department", "phone", "email", "is_primary", "is_active", "notes"],
	},
	"plants": {
		"label": "Plants",
		"child": "TP Customer Plant",
		"doctype": "Plant",
		"fields": [
			"plant_name", "plant_location", "state", "pincode", "is_active", "country", "plant_address",
			"gstin", "gst_registration_type",
		],
	},
	"production": {
		"label": "Production",
		"child": "TP Customer Production",
		"doctype": "Customer Product Production",
		"fields": ["plant", "product", "production_volume", "unit", "frequency", "department", "remarks"],
	},
	"turnovers": {
		"label": "Commercial",
		"child": "TP Customer Turnover",
		"doctype": "Customer Turnover",
		"fields": ["financial_year", "plant", "amount", "unit", "frequency", "remarks"],
	},
	"technical_leads": {
		"label": "Technical Leads",
		"child": "TP Customer Technical Lead",
		"doctype": "TP Technical Lead",
		# read-only Stage / Current Status come from the lead (set from its opportunity)
		"display": lambda names: _lead_status(names),
		# 2026-11-26: shown on the tab but never written back to the lead
		"read_only": ("lead_created_on", "is_frozen"),  # 2026-11-27: Frozen is set with the Freeze button only
		# 2026-12-14 (client): M/C Maker is a multiple select on the lead; the tab keeps its names as text, one per
		# line (picked with pills on the tab), and they go to the lead's M/C Maker table
		"multi": {"machine_maker": ("machine_makers", "machine_maker")},
		"only_if_edited": ("stage",),  # 2026-12-10
		"fields": [
			"is_frozen",
			# 2026-12-10 (client): an admin's Stage change on this tab goes to the lead (TP Technical Lead
			# check_stage_change refuses it for others; an unchanged Stage is not written)
			"stage",
			"principal",
			"lead_created_on",  # 2026-11-26: shown on the tab (read only)
			"application_master",
			"application",
			"grinding_process",
			"supplier_product_category",
			"product",
			"production_line",
			"division",  # 2026-11-21: moved from the Application master
			# 2026-11-28 (client): Process Stage and X Layer taken off the Technical Lead
			"distribution_channel",
			"contact_person",
			"progress",
			"annual_demand_amount",
			"annual_quantity",
			"unit_price",
			"share_noritake",
			"share_tyrolit",
			"share_asahi",
			"share_tvmk",
			"share_gno",
			"share_cumi",
			"share_other",
			"principal_share",
			# 2026-11-22: Competitor 1-4 shown on the customer's tab too
			"competitor_1",
			"competitor_1_share",
			"competitor_2",
			"competitor_2_share",
			"competitor_3",
			"competitor_3_share",
			"competitor_4",
			"competitor_4_share",
			"other_competitors",
			"machine_maker",
			"machine_quantity",
			"wheel_speed",
			"size_od",
			"size_t",
			"size_id",
			"size",  # 2026-11-21: one Size field
			"spec",  # 2026-11-21: Spec / Size come from the DVR
			"dresser_details",
			"issue",
			"action_plan",
			"remarks",
		],
	},
	"visits": {
		"label": "Visits",
		"child": "TP Customer Visit",
		"doctype": "Daily Visit Report",
		"fields": [
			"visit_date",
			"plant",
			"visit_purpose",
			"dvr_type",
			"department",
			"principal_summary",
			"principal",
			"supplier_product_category",
			"contact_person",
			"lead_status",
			"lead_stage",
			"visited_by",
			"discussion_notes",
			"customer_requirement",
			"next_action",
			"next_action_date",
		],
		# 2026-11-26: Principal / Category of a visit come from its Technical Lead (changing the lead updates the visits);
		# pushing the tab's old value back failed on submitted visits ("Not allowed to change Product Category")
		"read_only": ("principal", "supplier_product_category", "principal_summary", "lead_stage"),
		"submittable": True,
	},
}
TABLE_BY_DOCTYPE = {cfg["doctype"]: table for table, cfg in TABLES.items()}
DOCSTATUS_LABEL = {0: "Draft", 1: "Submitted", 2: "Cancelled"}


# ---------------------------------------------------------------------------
# One customer = one site: its Plant is filled from the customer and hidden on
# every form; records that point to a plant get the customer's plant.
# ---------------------------------------------------------------------------


def default_plant(customer):
	"""The customer's plant (the first active one)."""
	if not customer:
		return None
	plants = frappe.get_all(
		"Plant", filters={"customer": customer}, fields=["name"], order_by="is_active desc, creation asc", limit=1
	)
	return plants[0].name if plants else None


def set_default_plant(doc, method=None):
	"""doc_events before_validate: an empty plant becomes the customer's plant."""
	field = "address" if doc.doctype == "Customer Segment Application" else "plant"
	if doc.docstatus == 0 and not doc.get(field):
		doc.set(field, default_plant(doc.get("customer")))


# ---------------------------------------------------------------------------
# TP Customer -> records
# ---------------------------------------------------------------------------


def push_to_records(customer):
	"""Called from TPCustomer.on_update."""
	before = customer.get_doc_before_save()
	frappe.flags.tp_customer_sync = True
	try:
		kept = {table: _upsert_rows(customer, table, cfg) for table, cfg in TABLES.items()}

		# Deletions last, dependants first (visits/turnover/production before plants).
		if before:
			for table in reversed(list(TABLES)):
				_delete_removed_rows(before, table, kept[table])
	finally:
		frappe.flags.tp_customer_sync = False


def _saved_row_value(customer, table, row, field):
	"""2026-12-10: the value a tab row had when the customer was last saved (None for a new row)."""
	before = customer.get_doc_before_save()
	old = next((r for r in (before.get(table) or []) if r.name == row.name), None) if before else None
	return old.get(field) if old else None


def _upsert_rows(customer, table, cfg):
	kept = set()
	duplicates = []
	for row in customer.get(table) or []:
		# 2026-11-26: a second row for the same record is dropped (a lead showed up to 14 times on one customer)
		if row.record and row.record in kept:
			duplicates.append(row)
			continue
		values = {f: row.get(f) for f in cfg["fields"] if f not in cfg.get("read_only", ())}  # 2026-11-26
		# 2026-12-10: these go to the record only when edited on the tab (row differs from its last saved copy),
		# so a Stage a visit changed meanwhile is not put back by an older screen
		for f in cfg.get("only_if_edited", ()):
			if not values.get(f) or (row.record and same_value(values.get(f), _saved_row_value(customer, table, row, f))):
				values.pop(f, None)
		# 2026-12-14: a multiple select kept as text on the tab (one name per line) is written as the record's table
		multi = {}
		for text_f, (table_f, link_f) in cfg.get("multi", {}).items():
			if text_f in values:
				multi[text_f] = (table_f, link_f, values.pop(text_f))
		_check_plant(customer, table, row, values)
		try:
			if row.record and frappe.db.exists(cfg["doctype"], row.record):
				record = frappe.get_doc(cfg["doctype"], row.record)
				if record.customer != customer.name:
					frappe.throw(_("{0} belongs to another customer.").format(row.record))
				changed = {f: v for f, v in values.items() if not same_value(record.get(f), v)}  # 2026-12-02
				for text_f, (table_f, link_f, text) in multi.items():  # 2026-12-14: only when the names changed
					if not same_value(record.get(text_f), text):
						changed[table_f] = _multi_rows(text, link_f)
				# 2026-12-02: a frozen lead is never saved from the tab (its row is read only on the screen);
				# saving it threw "frozen" and the whole customer, with the new rows, was not saved
				if changed and not record.get("is_frozen"):
					# Submitted records only accept their "Allow on Submit" fields (e.g. a DVR's lead status / stage)
					if record.docstatus != 0 and not set(changed) <= _allowed_on_submit(cfg["doctype"]):
						frappe.throw(
							_("{0} is {1} and cannot be edited here. Open it to amend.").format(
								frappe.bold(record.name), _(DOCSTATUS_LABEL[record.docstatus])
							)
						)
					record.update(changed)
					record.save()
			else:
				tables = {t: _multi_rows(text, link_f) for t, link_f, text in multi.values()}  # 2026-12-14
				record = frappe.get_doc({"doctype": cfg["doctype"], "customer": customer.name, **values, **tables}).insert()
				row.record = record.name
				row.db_set("record", record.name, update_modified=False)

			if cfg.get("submittable") and record.docstatus == 0 and row.submit_on_save:
				record.submit()
			_copy_back(row, record, cfg)
		except frappe.ValidationError as e:
			frappe.clear_messages()
			frappe.throw(_("{0} row #{1}: {2}").format(_(cfg["label"]), row.idx, cstr(e)))
		kept.add(record.name)
	for row in duplicates:
		customer.remove(row)
		frappe.db.delete(cfg["child"], {"name": row.name})
	return kept


def _multi_rows(text, link_field):
	"""2026-12-14: rows of a multiple select from its text, one name per line."""
	names = dict.fromkeys(n.strip() for n in cstr(text).split("\n") if n.strip())
	return [{link_field: n} for n in names]


def _delete_removed_rows(before, table, kept):
	cfg = TABLES[table]
	for old in before.get(table) or []:
		if not old.record or old.record in kept or not frappe.db.exists(cfg["doctype"], old.record):
			continue
		if cfg.get("submittable") and frappe.db.get_value(cfg["doctype"], old.record, "docstatus") == 1:
			frappe.throw(
				_("{0}: {1} is submitted and cannot be removed here. Cancel it from the visit itself.").format(
					_(cfg["label"]), frappe.bold(old.record)
				)
			)
		try:
			frappe.delete_doc(cfg["doctype"], old.record)
		except frappe.LinkExistsError:
			frappe.clear_messages()
			frappe.throw(
				_("{0}: {1} cannot be removed because other records (visits, wheel data, …) still use it.").format(
					_(cfg["label"]), frappe.bold(old.record)
				)
			)


def _copy_back(row, record, cfg):
	"""The record may adjust values on save (trimmed names, Won -> Order Won, …).
	Copy them back so the row matches its record, plus a DVR's status and stage %."""
	changes = {f: record.get(f) for f in cfg["fields"] if _norm(row.get(f)) != _norm(record.get(f))}
	if cfg.get("submittable"):
		changes.update(status=DOCSTATUS_LABEL[record.docstatus], stage_completed=record.stage_completed)
	if cfg.get("display"):
		changes.update(cfg["display"]([record.name]).get(record.name, {}))
	if changes:
		row.update(changes)
		row.db_set(changes, update_modified=False)


def _check_plant(customer, table, row, values):
	plant = values.get("plant") or values.get("address")  # segments call their plant "address"
	if table != "plants" and plant and frappe.db.get_value("Plant", plant, "customer") != customer.name:
		frappe.throw(
			_("{0} row #{1}: plant {2} does not belong to this customer.").format(
				_(TABLES[table]["label"]), row.idx, frappe.bold(plant)
			)
		)


def _allowed_on_submit(doctype):
	return {df.fieldname for df in frappe.get_meta(doctype).fields if df.allow_on_submit}


def _norm(value):
	if isinstance(value, (int, float)):
		return flt(value)
	return cstr(value)


def same_value(a, b):
	"""2026-12-02: equal for the sync: 1 = 1.0 = "1" (a Link to a numbered master), None = "", same date text."""
	if _norm(a) == _norm(b):
		return True
	a, b = cstr(a).strip(), cstr(b).strip()
	if a == b or {a, b} <= {"", "0", "0.0"}:  # an empty number field is 0 on one side, None on the other
		return True
	try:
		return flt(a) == flt(b) and a.replace(".", "", 1).isdigit() and b.replace(".", "", 1).isdigit()
	except Exception:
		return False


def _lead_status(names):
	names = [n for n in names if n]
	if not names:
		return {}
	return {
		r.name: {"stage": r.stage, "current_status": r.current_status}
		for r in frappe.get_all("TP Technical Lead", filters={"name": ("in", names)}, fields=["name", "stage", "current_status"])
	}


# ---------------------------------------------------------------------------
# records -> TP Customer
# ---------------------------------------------------------------------------


def on_record_change(doc, method=None):
	"""doc_events hook for the synced doctypes."""
	if frappe.flags.tp_customer_sync:
		return
	customers = {doc.get("customer")}
	before = doc.get_doc_before_save() if method == "on_update" else None
	if before:
		customers.add(before.get("customer"))  # record moved to another customer
	for customer in customers:
		if customer and frappe.db.exists("TP Customer", customer):
			if doc.doctype in TABLE_BY_DOCTYPE:
				pull_from_records(customer, [TABLE_BY_DOCTYPE[doc.doctype]])


def pull_from_records(customer, tables=None):
	"""Rebuild the customer's child tables from the real records."""
	for table in tables or TABLES:
		cfg = TABLES.get(table)
		if not cfg:  # an old patch may name a table that is no longer on the form
			continue
		submittable = cfg.get("submittable")
		fields = ["name", *cfg["fields"]] + (["docstatus", "stage_completed"] if submittable else [])
		filters = {"customer": customer}
		if submittable:
			filters["docstatus"] = ("<", 2)  # cancelled visits drop off the tab
		records = frappe.get_all(cfg["doctype"], filters=filters, fields=fields, order_by="creation asc")

		display = cfg["display"]([r.name for r in records]) if cfg.get("display") else {}

		frappe.db.delete(cfg["child"], {"parent": customer, "parenttype": "TP Customer", "parentfield": table})
		for idx, r in enumerate(records, 1):
			row = {f: r.get(f) for f in cfg["fields"]}
			row.update(display.get(r.name, {}))
			if submittable:
				row.update(
					status=DOCSTATUS_LABEL[r.docstatus],
					stage_completed=r.stage_completed,
					submit_on_save=1 if r.docstatus == 1 else 0,
				)
			frappe.get_doc(
				{
					"doctype": cfg["child"],
					"parent": customer,
					"parenttype": "TP Customer",
					"parentfield": table,
					"idx": idx,
					"record": r.name,
					**row,
				}
			).db_insert()
	# An open customer form is now out of date; bumping `modified` makes Frappe
	# ask the user to reload instead of saving stale rows over the change.
	frappe.db.set_value("TP Customer", customer, "modified", now_datetime(), update_modified=False)
