# Last edited: 2026-12-26
# Copyright (c) 2026, Techpark International
"""2026-12-12 (client): Technical Leads through Excel.

The salesperson fills the leads in an Excel file and the app reads them in:
- download_template: an .xlsx whose columns are the Technical Lead form's own fields, in form order (so a field
  added to the form shows up in the file), with drop-down lists of the masters. From a customer it is filled with
  that customer's leads, so the same file can be corrected and read in again.
- check_import (2026-12-14): reads the filled file first and lists every value that is not in its master
  (Principal, Product, Application, Category, Competitor ...). The person picks Create new or Skip for each.
- import_leads: makes only NEW leads. A lead already in the system (a row with an ID, or the same customer +
  principal + application + product + line) is skipped, so the same file can be read in again and only the
  missing leads are made. A value marked Create new is made in its master (filled from the row: principal,
  product ...); a row with a value marked Skip is skipped. Links may be typed as the name shown on screen
  (Noritake, Vit Conv) or as the code; a multiple select (M/C Maker) takes several values separated by commas
  (2026-12-14). Every row is checked like the form (permissions, duplicates, frozen
  leads). Returns a summary: imported, and every skipped row with the reason.
"""

import io

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, getdate


DOCTYPE = "TP Technical Lead"
SHEET = "Technical Leads"
LISTS = "Lists"
ID_COLUMN = "ID"
LAYOUT = ("Section Break", "Column Break", "Tab Break", "HTML", "Button", "Fold", "Heading")
NUMBER = ("Currency", "Float", "Percent")
MAX_LIST = 2000  # drop-down values per column (Excel keeps the list on the Lists sheet)


def _columns():
	"""Fields of the Technical Lead form that a person fills in, in form order."""
	out = []
	for df in frappe.get_meta(DOCTYPE).fields:
		# 2026-12-14: a multiple select (M/C Maker) is a column too: its values separated by commas
		if df.fieldtype in LAYOUT or df.fieldtype in ("Check", "Table", "Attach", "Attach Image"):
			continue
		if df.hidden or df.read_only:
			continue
		out.append(df)
	return out


def _multi_link(df):
	"""2026-12-14: for a multiple select, (link field of its rows, master), else (None, None)."""
	if df.fieldtype != "Table MultiSelect":
		return None, None
	link = next((f for f in frappe.get_meta(df.options).fields if f.fieldtype == "Link"), None)
	return (link.fieldname, link.options) if link else (None, None)


def _master_of(df):
	"""2026-12-14: the master a column picks from (a Link, or the rows of a multiple select)."""
	return df.options if df.fieldtype == "Link" else _multi_link(df)[1]


def _title_field(doctype):
	meta = frappe.get_meta(doctype)
	return meta.title_field if meta.title_field and meta.has_field(meta.title_field) else None


def _active_filter(doctype):
	return {"is_active": 1} if frappe.get_meta(doctype).has_field("is_active") else {}


def _list_values(doctype):
	"""Names shown on screen for a master (its title), for the drop-down."""
	title = _title_field(doctype) or "name"
	rows = frappe.get_all(doctype, filters=_active_filter(doctype), pluck=title, order_by=f"{title} asc", limit=MAX_LIST)
	return list(dict.fromkeys(cstr(r).strip() for r in rows if cstr(r).strip()))


def _shown(doctype, value):
	"""The name shown on screen for a stored link value."""
	if not value:
		return ""
	title = _title_field(doctype)
	return cstr(frappe.db.get_value(doctype, value, title) if title else value) or cstr(value)


@frappe.whitelist()
def download_template(customer=None):
	"""The Excel file to fill; with a customer, filled with that customer's leads."""
	frappe.has_permission(DOCTYPE, "read", throw=True)
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Font
	from openpyxl.utils import get_column_letter
	from openpyxl.worksheet.datavalidation import DataValidation

	columns = _columns()
	wb = Workbook()
	ws = wb.active
	ws.title = SHEET
	lists = wb.create_sheet(LISTS)

	headers = [ID_COLUMN] + [_(df.label) + (" *" if df.reqd else "") for df in columns]
	ws.append(headers)
	for i, _h in enumerate(headers, start=1):
		cell = ws.cell(row=1, column=i)
		cell.font = Font(bold=True)
		cell.alignment = Alignment(vertical="center", wrap_text=True)
		ws.column_dimensions[get_column_letter(i)].width = 14 if i == 1 else max(16, min(34, len(cstr(_h)) + 6))
	ws.row_dimensions[1].height = 32
	ws.freeze_panes = "C2"

	if customer:
		frappe.has_permission("TP Customer", "read", doc=customer, throw=True)
		fields = ["name"] + [df.fieldname for df in columns if df.fieldtype != "Table MultiSelect"]
		for lead in frappe.get_list(DOCTYPE, filters={"customer": customer}, fields=fields, order_by="creation asc", limit_page_length=0):
			row = [lead.name]
			for df in columns:
				value = lead.get(df.fieldname)
				if df.fieldtype == "Table MultiSelect":  # 2026-12-14: its names, comma separated
					link, master = _multi_link(df)
					picked = frappe.get_all(df.options, filters={"parent": lead.name, "parentfield": df.fieldname}, pluck=link, order_by="idx asc") if link else []
					value = ", ".join(_shown(master, v) for v in picked if v)
				elif df.fieldtype == "Link":
					value = _shown(df.options, value)
				row.append(value)
			ws.append(row)

	# drop-downs: masters from the Lists sheet; a value typed that is not in the list is asked about on import (2026-12-14)
	last_row = 1000
	list_col = 0
	for i, df in enumerate(columns, start=2):
		if not _master_of(df):
			continue
		values = _list_values(_master_of(df))
		if not values:
			continue
		list_col += 1
		col = get_column_letter(list_col)
		lists[f"{col}1"] = _(df.label)
		for r, v in enumerate(values, start=2):
			lists[f"{col}{r}"] = v
		dv = DataValidation(type="list", formula1=f"='{LISTS}'!${col}$2:${col}${len(values) + 1}", allow_blank=True)
		# typed values not in the list are allowed: on import the person picks Create new or Skip (2026-12-14)
		dv.showErrorMessage = False
		ws.add_data_validation(dv)
		letter = get_column_letter(i)
		dv.add(f"{letter}2:{letter}{last_row}")
	lists.sheet_state = "hidden"

	out = io.BytesIO()
	wb.save(out)
	name = frappe.db.get_value("TP Customer", customer, "customer_name") if customer else ""
	frappe.response["filename"] = "Technical Leads" + (f" - {name}" if name else "") + ".xlsx"
	frappe.response["filecontent"] = out.getvalue()
	frappe.response["type"] = "binary"


# ---------------------------------------------------------------------------
# reading the file in
# ---------------------------------------------------------------------------


def _find(doctype, text, extra=None):
	"""Stored value for what was typed: the code itself, or the name shown on screen (case ignored)."""
	text = cstr(text).strip()
	if not text:
		return None
	if frappe.db.exists(doctype, text) and not extra:
		return text
	filters = dict(extra or {})
	title = _title_field(doctype)
	if title:
		match = frappe.get_all(doctype, filters={**filters, title: text}, pluck="name", limit=2)
		if not match:
			match = [
				r.name
				for r in frappe.get_all(doctype, filters=filters, fields=["name", title], limit_page_length=0)
				if cstr(r.get(title)).strip().lower() == text.lower()
			][:2]
		if match:
			return match[0]
	if extra and frappe.db.exists(doctype, {"name": text, **filters}):
		return text
	return None


class SkipRow(Exception):
	"""2026-12-14: the row is skipped on purpose (a value marked Skip, or the lead is already there)."""


def _key(fieldname, text):
	"""2026-12-14: one Create new / Skip choice per column + typed value (case and spaces ignored)."""
	return f"{fieldname}::{cstr(text).strip().lower()}"


def _master_info(doctype, lead_fields):
	"""2026-12-14: can a missing value be made in this master from an Excel row? {can_create, reason}.
	It can when the master is named by a text field (or a typed name) and every other mandatory field of it is
	also a column of the lead (principal, product, customer ...)."""
	meta = frappe.get_meta(doctype)
	autoname = cstr(meta.autoname)
	name_fields = {f for f in (_title_field(doctype), autoname[6:] if autoname.startswith("field:") else None) if f}
	if not name_fields and autoname.lower() != "prompt":
		return {"can_create": 0, "reason": _("it is numbered by the system, add it in {0}").format(_(doctype))}
	need = [
		_(df.label)
		for df in meta.fields
		if df.reqd and df.fieldtype not in LAYOUT and not df.default and df.fieldname not in name_fields
		and df.fieldname not in lead_fields and df.fieldname != "naming_series"
	]
	if need:
		return {"can_create": 0, "reason": _("it needs {0}, add it in {1}").format(", ".join(need), _(doctype))}
	if not frappe.has_permission(doctype, "create"):
		return {"can_create": 0, "reason": _("you may not create {0}").format(_(doctype))}
	return {"can_create": 1, "reason": ""}


def _create(doctype, text, values):
	"""2026-12-14: make the missing master value, filled from the row's own values with the same field name."""
	meta = frappe.get_meta(doctype)
	text = cstr(text).strip()
	doc = {"doctype": doctype}
	for df in meta.fields:
		if df.fieldtype in LAYOUT or df.read_only or values.get(df.fieldname) in (None, ""):
			continue
		doc[df.fieldname] = values[df.fieldname]
	autoname = cstr(meta.autoname)
	for f in (_title_field(doctype), autoname[6:] if autoname.startswith("field:") else None):
		if f:
			doc[f] = text
	if autoname.lower() == "prompt":
		doc["__newname"] = text
	if meta.has_field("is_active"):
		doc["is_active"] = 1
	return frappe.get_doc(doc).insert().name


def _application(text, values):
	"""Customer Application for the typed name, preferring the row's product / principal."""
	text = cstr(text).strip()
	if frappe.db.exists("Customer Application", text):
		return text
	for extra in (
		{"product": values.get("product"), "principal": values.get("principal")},
		{"product": values.get("product")},
		{},
	):
		# 2026-12-12: last by the name alone (a lead may have another product than its application)
		extra = {k: v for k, v in extra.items() if v}
		found = _find("Customer Application", text, extra or None)
		if found:
			return found
	return None


def _lookup(df, text, values):
	if df.fieldname == "application_master":
		return _application(text, values)
	if df.options == "Supplier Product Category" and values.get("principal"):
		return _find(df.options, text, {"principal": values["principal"]}) or _find(df.options, text)
	return _find(df.options, text)


def _value(df, raw):
	if raw is None or cstr(raw).strip() == "":
		return None
	if df.fieldtype in NUMBER:
		return flt(raw)
	if df.fieldtype == "Int":
		return cint(raw)
	if df.fieldtype in ("Date", "Datetime"):
		return getdate(raw)
	return cstr(raw).strip()


def _row_values(columns, cells, decisions=None, missing=None):
	"""Field values of one Excel row, links turned into their stored codes.
	2026-12-14: a link not in its master is noted in `missing` (check step), or made / skipped as `decisions` says."""
	values = {}
	# masters others depend on first; the application is looked up under the product, so it comes last
	rank = {"customer": 0, "principal": 1, "product": 2, "supplier_product_category": 3, "application_master": 99}
	for df in sorted(columns, key=lambda d: rank.get(d.fieldname, 9)):
		v = _value(df, cells.get(df.fieldname))
		if v is None:
			continue
		if df.fieldtype == "Table MultiSelect":
			# 2026-12-14: several values separated by commas, each looked up (or asked about) like a link
			link, master = _multi_link(df)
			picked = []
			# a master value may itself hold commas ("JTEKT, Junker,Landis"): the whole cell is tried first
			texts = [v] if _find(master, v) else [t.strip() for t in cstr(v).split(",") if t.strip()]
			for text in dict.fromkeys(texts):
				found = _find(master, text)
				if not found:
					key = _key(df.fieldname, text)
					if missing is not None:
						missing.setdefault(key, {"key": key, "fieldname": df.fieldname, "label": _(df.label), "doctype": master, "value": text, "rows": []})
						continue
					if (decisions or {}).get(key) != "create":
						raise SkipRow(_("{0} {1} is not in the master").format(_(df.label), frappe.bold(text)))
					found = _create(master, text, values)
				picked.append({link: found})
			if picked:
				values[df.fieldname] = picked
			continue
		if df.fieldtype != "Link":
			values[df.fieldname] = v
			continue
		found = _lookup(df, v, values)
		if not found:
			key = _key(df.fieldname, v)
			if missing is not None:
				missing.setdefault(key, {"key": key, "fieldname": df.fieldname, "label": _(df.label), "doctype": df.options, "value": v, "rows": []})
				continue
			if (decisions or {}).get(key) != "create":
				raise SkipRow(_("{0} {1} is not in the master").format(_(df.label), frappe.bold(v)))
			found = _create(df.options, v, values)
		values[df.fieldname] = found
	return values


def _existing_lead(values):
	"""2026-12-12: the lead already in the system for this row, matched like the form's duplicate check
	(customer + principal + application + product + production line + product category), else None."""
	if not (values.get("customer") and values.get("principal") and values.get("application_master")):
		return None
	found = frappe.db.sql(
		"""select name from `tabTP Technical Lead`
		where customer = %s and principal = %s and application_master = %s
			and lower(trim(ifnull(production_line, ''))) = %s and ifnull(product, '') = %s
			and ifnull(supplier_product_category, '') = %s limit 1""",  # 2026-12-26: + category, like the form
		(
			values["customer"], values["principal"], values["application_master"],
			cstr(values.get("production_line")).strip().lower(), cstr(values.get("product")),
			cstr(values.get("supplier_product_category")),  # 2026-12-26: another wheel type = a new lead
		),
	)
	return found[0][0] if found else None


def _read(file_url, customer=None):
	"""The Excel rows as {fieldname: cell} with their row numbers: [(row_no, data)]."""
	from openpyxl import load_workbook

	file = frappe.get_doc("File", {"file_url": file_url})
	wb = load_workbook(io.BytesIO(file.get_content()), data_only=True, read_only=True)
	ws = wb[SHEET] if SHEET in wb.sheetnames else wb.worksheets[0]
	rows = list(ws.iter_rows(values_only=True))
	if not rows:
		frappe.throw(_("The file is empty."))

	columns = _columns()
	by_label = {}
	for df in columns:
		by_label[cstr(_(df.label)).strip().lower()] = df.fieldname
		by_label[cstr(df.label).strip().lower()] = df.fieldname
		by_label[df.fieldname] = df.fieldname
	header = [cstr(h).replace("*", "").strip().lower() for h in rows[0]]
	index = {}
	for i, h in enumerate(header):
		if h == ID_COLUMN.lower():
			index["name"] = i
		elif h in by_label:
			index[by_label[h]] = i
	missing = [_(df.label) for df in columns if df.reqd and df.fieldname not in index and not (df.fieldname == "customer" and customer)]
	if missing:
		frappe.throw(_("These columns are missing in the file: {0}. Download the template again.").format(", ".join(missing)))

	out = []
	for n, cells in enumerate(rows[1:], start=2):
		if not any(cstr(c).strip() for c in cells if c is not None):
			continue
		data = {f: (cells[i] if i < len(cells) else None) for f, i in index.items()}
		if customer and not cstr(data.get("customer")).strip():
			data["customer"] = customer
		out.append((n, data))
	return columns, out


@frappe.whitelist()
def check_import(file_url, customer=None):
	"""2026-12-14: step 1 — what the file holds before anything is saved:
	{rows, existing, missing: [{key, label, doctype, value, rows, can_create, reason}]}."""
	frappe.has_permission(DOCTYPE, "create", throw=True)
	columns, rows = _read(file_url, customer)
	lead_fields = {df.fieldname for df in columns}
	missing, existing, info = {}, 0, {}
	for n, data in rows:
		if cstr(data.get("name")).strip():
			existing += 1  # a row with an ID is already in the system: not read
			continue
		found = {}
		try:
			values = _row_values(columns, data, missing=found)
		except Exception:
			frappe.clear_messages()
			continue  # a bad cell is reported by the import itself
		if not found and _existing_lead(values):
			existing += 1
			continue
		for key, m in found.items():
			row = missing.setdefault(key, m)
			row["rows"].append(n)
	for m in missing.values():
		if m["doctype"] not in info:
			info[m["doctype"]] = _master_info(m["doctype"], lead_fields)
		m.update(info[m["doctype"]])
	return {"rows": len(rows), "existing": existing, "missing": list(missing.values())}


@frappe.whitelist()
def import_leads(file_url, customer=None, decisions=None):
	"""Step 2: make the new leads. decisions = {key: "create" | "skip"} from check_import (no choice = skip).
	Returns {created: [names], skipped: [{row, reason, lead}]}."""
	frappe.has_permission(DOCTYPE, "create", throw=True)
	decisions = frappe.parse_json(decisions) if decisions else {}
	columns, rows = _read(file_url, customer)
	# 2026-12-12: leads already in the system are not read (no update from Excel): only new leads are made
	result = {"created": [], "skipped": []}
	for n, data in rows:
		# 2026-12-12: a row with an ID is a lead already in the system: skipped, not read
		lead_id = cstr(data.get("name")).strip()
		if lead_id:
			result["skipped"].append({"row": n, "reason": _("Already in the system"), "lead": lead_id})
			continue
		frappe.db.savepoint("tp_lead_row")
		try:
			values = _row_values(columns, data, decisions=decisions)
			# 2026-12-12: same customer + principal + application + product + line already there: skipped too
			existing = _existing_lead(values)
			if existing:
				frappe.db.rollback(save_point="tp_lead_row")  # a master made for this row is undone
				result["skipped"].append({"row": n, "reason": _("Already in the system"), "lead": existing})
				continue
			doc = frappe.get_doc({"doctype": DOCTYPE, **values}).insert()
			result["created"].append(doc.name)
		except Exception as e:
			frappe.db.rollback(save_point="tp_lead_row")
			frappe.clear_messages()
			message = cstr(getattr(e, "message", None) or e) or e.__class__.__name__
			result["skipped"].append({"row": n, "reason": frappe.utils.strip_html(message), "lead": None})
	return result
