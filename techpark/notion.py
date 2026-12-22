# Last edited: 2026-12-22
# Copyright (c) 2026, Techpark International
# 2026-11-22: an opportunity "Sent to Principal" is pushed to the principal's Notion database (client)
# 2026-12-17 (client): "Send to Notion" button on the opportunity, email PDF text, files, person; columns set on the Principal
"""Push to a principal's Notion database (e.g. Noritake's "TECHPARK Negotiation List").

Set up on the Principal: Push to Notion, the Notion Database ID, the Internal Integration Secret (made by the
workspace owner at notion.so/profile/integrations and connected to that database), Send to Notion at Status and
the Notion Columns (which Notion column gets which TechPark value).

When an opportunity of that principal has reached that status, its form shows "Send to Notion" (or it is sent by
itself with Send Automatically). One page is created in the database, once; the page link is kept on the
opportunity. The text of the PDFs attached to the opportunity (the emails saved as PDF on its visits) goes to the
"Email Text" column, the files themselves to the "Attached Files" column. A column missing in Notion is skipped.
"""

import io  # 2026-12-17: PDF bytes as a file for pypdf
import re  # 2026-12-17: tidy the text read from a PDF

import frappe  # 2026-11-22: Frappe API
import requests  # 2026-11-22: HTTP calls to Notion
from frappe import _  # 2026-11-22: translations
from frappe.utils import now_datetime, today  # 2026-11-22: send time / default start date

API = "https://api.notion.com/v1"  # 2026-11-22: Notion API address (protocol, not a business value)
NOTION_VERSION = "2022-06-28"  # 2026-11-22: Notion API version the calls are written for
TEXT_LIMIT = 2000  # 2026-12-17: Notion's limit of characters in one text piece (API rule)
PIECES_LIMIT = 100  # 2026-12-17: Notion's limit of text pieces in one property (API rule)

# 2026-12-17: the first rows of Principal > Notion Columns (seed only; changed on the Principal, not here)
DEFAULT_COLUMNS = (
	("Opportunity name", "Opportunity Name", ""),  # 2026-12-17: page title "customer : application"
	("Importance", "Importance", ""),  # 2026-12-17: opportunity importance
	("Agency", "Fixed Text", "TECHPARK"),  # 2026-12-17: who sends it
	("beginning of negotiations", "First Visit Date", ""),  # 2026-12-17: first visit of the line
	("Business negotiation details", "Email Text", ""),  # 2026-12-17: text of the attached email PDFs
	("Business negotiation details", "Visit Notes", ""),  # 2026-12-17: then the latest visit notes / spec / size
	("Product classification", "Product Classification", ""),  # 2026-12-17: segment of the application
	("Grinding method", "Grinding Method", ""),  # 2026-12-17: from the technical lead
	("Target process", "Application", ""),  # 2026-12-17: application / line
	("Customer requests", "Next Action", ""),  # 2026-12-17: next action of the line
	("Sales person", "Notion Person", "ABHIJIT KULKARNI_TECHPARK"),  # 2026-12-17: client: always Abhijit (name or email in Notion)
	("Files & Media", "Attached Files", ""),  # 2026-12-17: the attached PDFs themselves
	("Enduser name", "End User", ""),  # 2026-12-17: customer, linked to their customers table
)


def default_columns():
	"""2026-12-17: rows for Principal > Notion Columns."""
	return [{"notion_column": c, "source": s, "fixed_value": v} for c, s, v in DEFAULT_COLUMNS]  # 2026-12-17: as child rows


def _config(principal):
	"""2026-11-22: token, database and column rows of a principal, or None when it does not push."""
	p = frappe.db.get_value("Principal", principal, ["notion_enabled", "notion_database_id"], as_dict=True)  # 2026-11-22: settings
	if not p or not p.notion_enabled or not p.notion_database_id:  # 2026-11-22: not set up
		return None  # 2026-11-22: nothing to do
	doc = frappe.get_doc("Principal", principal)  # 2026-12-17: whole principal (secret + column rows)
	token = doc.get_password("notion_token", raise_exception=False)  # 2026-11-22: integration secret
	if not token:  # 2026-11-22: no secret yet
		return None  # 2026-11-22: nothing to do
	return frappe._dict(token=token, database=_database_id(p.notion_database_id), columns=doc.get("notion_columns") or [])  # 2026-12-17: + columns


def _database_id(value):
	"""Accepts the ID or the whole database link."""
	value = (value or "").strip().split("?")[0].rstrip("/")  # 2026-11-22: drop ?v=... and a trailing /
	return value.split("/")[-1].split("-")[-1] if "/" in value or len(value) > 36 else value  # 2026-11-22: last part of a link


def _call(method, path, token, body=None):
	"""2026-11-22: one JSON call to Notion; a Notion error is shown with Notion's message."""
	r = requests.request(  # 2026-11-22: the HTTP call
		method,  # 2026-11-22: GET / POST / PATCH
		API + path,  # 2026-11-22: full address
		json=body,  # 2026-11-22: request body
		headers={"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION, "Content-Type": "application/json"},  # 2026-11-22: auth
		timeout=60,  # 2026-12-17: longer: page with files and long text
	)
	return _answer(r)  # 2026-12-17: shared error handling


def _answer(r):
	"""2026-12-17: Notion's JSON answer, or an error with Notion's message."""
	data = r.json() if r.content else {}  # 2026-11-22: body of the answer
	if r.status_code >= 400:  # 2026-11-22: Notion refused
		raise frappe.ValidationError(_("Notion: {0}").format(data.get("message") or r.status_code))  # 2026-11-22: show why
	return data  # 2026-11-22: the answer


def _properties(cfg, database=None):
	"""{lower-case name: (real name, type, settings)} of a database's columns."""
	db = _call("GET", f"/databases/{database or cfg.database}", cfg.token)  # 2026-11-22: the table's schema
	return {name.strip().lower(): (name, prop["type"], prop) for name, prop in db.get("properties", {}).items()}  # 2026-12-17: + settings


def _match(props, column, source):
	"""2026-12-17: the Notion column of a row: same name (any case), else a column starting with it; the title for Opportunity Name."""
	key = (column or "").strip().lower()  # 2026-12-17: compared without case
	if key in props:  # 2026-12-17: exact name
		return props[key]  # 2026-12-17: found
	found = next((v for low, v in props.items() if key and low.startswith(key)), None)  # 2026-12-17: e.g. "Target process" -> "Target process and work"
	if not found and source == "Opportunity Name":  # 2026-12-17: the title column may be renamed in Notion
		found = next((v for v in props.values() if v[1] == "title"), None)  # 2026-12-17: the table's title column
	return found  # 2026-12-17: (name, type, settings) or None


def _text(value):
	"""2026-12-17: text as Notion text pieces (2000 characters each, at most 100)."""
	value = str(value or "").strip()  # 2026-12-17: clean
	pieces = [value[i : i + TEXT_LIMIT] for i in range(0, len(value), TEXT_LIMIT)][:PIECES_LIMIT]  # 2026-12-17: split
	return [{"type": "text", "text": {"content": p}} for p in pieces] or None  # 2026-12-17: None when empty


def _value(ptype, value):
	"""2026-11-22: a text value in the form a Notion column type takes."""
	value = str(value).strip()  # 2026-11-22: as text
	if not value:  # 2026-11-22: empty
		return None  # 2026-11-22: column left empty
	if ptype in ("title", "rich_text"):  # 2026-11-22: text columns
		return _text(value)  # 2026-12-17: long text split into pieces
	if ptype in ("select", "status"):  # 2026-12-17: status columns take a name too
		return {"name": value.replace(",", " ")[:100]}  # 2026-11-22: Notion: no commas, 100 characters
	if ptype == "multi_select":  # 2026-11-22: tags
		return [{"name": value.replace(",", " ")[:100]}]  # 2026-11-22: one tag
	if ptype == "date":  # 2026-11-22: date column
		return {"start": value[:10]}  # 2026-11-22: YYYY-MM-DD
	if ptype == "url":  # 2026-11-22: link column
		return value  # 2026-11-22: as is
	return None  # 2026-11-22: other types are not filled from text


def _pdf_files(opp):
	"""2026-12-17: the PDFs attached to the opportunity (copied there from its visits)."""
	files = frappe.get_all(  # 2026-12-17: attachments of the opportunity
		"File",  # 2026-12-17: Frappe attachments
		filters={"attached_to_doctype": "TP Opportunity", "attached_to_name": opp.name, "is_folder": 0},  # 2026-12-17: this opportunity
		fields=["name", "file_name", "file_url"],  # 2026-12-17: what is needed
		order_by="creation asc",  # 2026-12-17: oldest email first
	)
	return [f for f in files if (f.file_name or f.file_url or "").lower().endswith(".pdf")]  # 2026-12-17: PDFs only


def _pdf_text(file_name):
	"""2026-12-17: the text of a PDF (an email printed to PDF has its text inside; a scanned page has none)."""
	from pypdf import PdfReader  # 2026-12-17: PDF reader (comes with Frappe)

	try:  # 2026-12-17: a broken PDF must not stop the push
		reader = PdfReader(io.BytesIO(frappe.get_doc("File", file_name).get_content()))  # 2026-12-17: open from the stored file
		text = "\n".join(page.extract_text() or "" for page in reader.pages)  # 2026-12-17: every page's text
	except Exception:  # 2026-12-17: unreadable
		frappe.log_error(title=_("Notion: could not read PDF {0}").format(file_name))  # 2026-12-17: for the admin
		return ""  # 2026-12-17: no text
	text = re.sub(r"[ \t\xa0]+", " ", text)  # 2026-12-17: tabs / runs of spaces between words -> one space
	text = re.sub(r" *\n *", "\n", text)  # 2026-12-17: no spaces at line starts / ends
	return re.sub(r"\n{3,}", "\n\n", text).strip()  # 2026-12-17: at most one empty line


def _email_text(opp):
	"""2026-12-17: the text of all attached PDFs, each under its file name."""
	parts = []  # 2026-12-17: one part per PDF
	for f in _pdf_files(opp):  # 2026-12-17: every PDF
		text = _pdf_text(f.name)  # 2026-12-17: its text
		if text:  # 2026-12-17: scanned PDFs have no text
			parts.append(f"--- {f.file_name} ---\n{text}")  # 2026-12-17: file name, then the text
	return "\n\n".join(parts)  # 2026-12-17: all emails


def _visit_notes(opp):
	"""2026-11-22: notes of the latest visit with spec and size."""
	return "\n".join(  # 2026-11-22: one per line
		x  # 2026-11-22: the line
		for x in (  # 2026-11-22: candidates
			opp.present_status,  # 2026-11-22: latest visit notes
			_("Spec: {0}").format(opp.spec) if opp.spec else "",  # 2026-11-22: wheel spec
			_("Size: {0}").format(opp.size) if opp.size else "",  # 2026-11-22: wheel size
		)
		if x  # 2026-11-22: only filled ones
	)


def _lead(opp):
	"""2026-11-22: application master and grinding process of the opportunity's technical lead."""
	return frappe.db.get_value(  # 2026-11-22: the lead
		"TP Technical Lead",  # 2026-11-22: doctype
		{"customer": opp.customer, "principal": opp.principal, "application": opp.application},  # 2026-11-22: same line
		["application_master", "grinding_process"],  # 2026-11-22: needed fields
		as_dict=True,  # 2026-11-22: by name
	) or frappe._dict()  # 2026-11-22: none found


def _source_value(source, fixed, opp, lead):
	"""2026-12-17: the TechPark value of one Notion Columns row (text, or File rows for Attached Files)."""
	if source == "Opportunity Name":  # 2026-12-17: page title
		return f"{opp.customer_name or opp.customer} : {opp.application or ''}".strip(" :")  # 2026-11-22: "customer : application"
	if source == "Importance":  # 2026-12-17: importance
		return opp.importance  # 2026-11-22: TP Priority
	if source == "First Visit Date":  # 2026-12-17: start of the negotiation
		return opp.first_visit or today()  # 2026-11-22: today when no visit yet
	if source == "Email Text":  # 2026-12-17: the email PDFs
		return _email_text(opp)  # 2026-12-17: their text
	if source == "Visit Notes":  # 2026-12-17: notes / spec / size
		return _visit_notes(opp)  # 2026-11-22: as before
	if source == "Product Classification":  # 2026-12-17: segment
		return frappe.db.get_value("Customer Application", lead.application_master, "industry_domain") if lead.application_master else None  # 2026-11-22
	if source == "Grinding Method":  # 2026-12-17: from the lead
		return lead.grinding_process  # 2026-11-22: grinding process
	if source == "Application":  # 2026-12-17: target process
		return opp.application  # 2026-11-22: application / line
	if source == "Next Action":  # 2026-12-17: customer requests
		return opp.next_action  # 2026-11-22: next action
	if source == "End User":  # 2026-12-17: customer name
		return opp.customer_name or opp.customer  # 2026-12-17: matched in the related table
	if source == "Attached Files":  # 2026-12-17: the files
		return _pdf_files(opp)  # 2026-12-17: PDFs of the opportunity
	return fixed  # 2026-12-17: Fixed Text / Notion Person: the row's Fixed Value


def _person(cfg, who):
	"""2026-12-17: Notion user ID of a name / email / ID (the integration needs "Read user information" for names)."""
	who = (who or "").strip()  # 2026-12-17: clean
	if re.fullmatch(r"[0-9a-fA-F-]{32,36}", who):  # 2026-12-17: already a Notion user ID
		return who  # 2026-12-17: as is
	cursor = None  # 2026-12-17: paging
	while True:  # 2026-12-17: every page of the workspace's users
		data = _call("GET", "/users?page_size=100" + (f"&start_cursor={cursor}" if cursor else ""), cfg.token)  # 2026-12-17: users
		for u in data.get("results", []):  # 2026-12-17: each user
			email = ((u.get("person") or {}).get("email") or "").lower()  # 2026-12-17: email (if shared)
			if who.lower() in ((u.get("name") or "").strip().lower(), email):  # 2026-12-17: name or email matches
				return u["id"]  # 2026-12-17: found
		cursor = data.get("next_cursor")  # 2026-12-17: next page
		if not data.get("has_more") or not cursor:  # 2026-12-17: last page
			return None  # 2026-12-17: not found (e.g. a guest is not listed)


def _upload(cfg, f):
	"""2026-12-17: upload one attached file to Notion; returns its file-upload ID."""
	content = frappe.get_doc("File", f.name).get_content()  # 2026-12-17: the file's bytes
	if isinstance(content, str):  # 2026-12-17: text files come back as text
		content = content.encode()  # 2026-12-17: as bytes
	up = _call("POST", "/file_uploads", cfg.token, {"filename": f.file_name, "content_type": "application/pdf"})  # 2026-12-17: start
	r = requests.post(  # 2026-12-17: send the bytes (multipart, not JSON)
		API + f"/file_uploads/{up['id']}/send",  # 2026-12-17: upload address
		headers={"Authorization": f"Bearer {cfg.token}", "Notion-Version": NOTION_VERSION},  # 2026-12-17: auth
		files={"file": (f.file_name, content, "application/pdf")},  # 2026-12-17: the PDF
		timeout=120,  # 2026-12-17: big files
	)
	_answer(r)  # 2026-12-17: stop on a Notion error
	return up["id"]  # 2026-12-17: used in the page's files column


def _related_page(cfg, settings, name):
	"""2026-12-17: page of a related table (e.g. TECHPARK customers) whose title is the given name."""
	database = (settings.get("relation") or {}).get("database_id")  # 2026-12-17: the related table
	if not database or not name:  # 2026-12-17: nothing to look up
		return None  # 2026-12-17: skipped
	props = _properties(cfg, database)  # 2026-12-17: its columns
	title = next((n for n, t, s in props.values() if t == "title"), None)  # 2026-12-17: its title column
	if not title:  # 2026-12-17: no title column
		return None  # 2026-12-17: skipped
	data = _call("POST", f"/databases/{database}/query", cfg.token, {"filter": {"property": title, "title": {"equals": name}}, "page_size": 1})  # 2026-12-17
	rows = data.get("results") or []  # 2026-12-17: matches
	return rows[0]["id"] if rows else None  # 2026-12-17: first match


def _page_body(cfg, opp):
	"""2026-12-17: Notion properties of the page from Principal > Notion Columns, and the notes of skipped columns."""
	props = _properties(cfg)  # 2026-11-22: the table's columns
	lead = _lead(opp)  # 2026-11-22: the line's lead
	body, skipped, texts = {}, [], {}  # 2026-12-17: properties / notes / text per column (rows into one column are joined)
	for row in cfg.columns:  # 2026-12-17: every configured column
		match = _match(props, row.notion_column, row.source)  # 2026-12-17: the Notion column
		if not match:  # 2026-12-17: not in their table
			skipped.append(_("{0}: no such column in Notion").format(row.notion_column))  # 2026-12-17: note
			continue  # 2026-12-17: next row
		try:  # 2026-12-17: one column that fails (e.g. no "Read user information") does not stop the page
			_fill(cfg, opp, lead, row, match, body, skipped, texts)  # 2026-12-17: this column
		except Exception as e:  # 2026-12-17: Notion refused this column
			skipped.append(f"{match[0]}: {e}")  # 2026-12-17: note why
	for (name, ptype), parts in texts.items():  # 2026-12-17: joined text columns
		v = _text("\n\n".join(p for p in parts if p))  # 2026-12-17: one empty line between parts
		if v:  # 2026-12-17: not empty
			body[name] = {ptype: v}  # 2026-12-17: set
	return body, skipped  # 2026-12-17: properties and notes


def _fill(cfg, opp, lead, row, match, body, skipped, texts):
	"""2026-12-17: put one Notion Columns row into the page properties (text is collected in texts)."""
	name, ptype, settings = match  # 2026-12-17: real name, type, settings
	value = _source_value(row.source, row.fixed_value, opp, lead)  # 2026-12-17: TechPark value
	if value in (None, "", []):  # 2026-12-17: nothing to send
		return  # 2026-12-17: left empty
	if ptype == "files":  # 2026-12-17: Files & Media
		files = value if isinstance(value, list) else []  # 2026-12-17: only Attached Files gives files
		body[name] = {"files": [{"type": "file_upload", "file_upload": {"id": _upload(cfg, f)}, "name": f.file_name[:100]} for f in files]}  # 2026-12-17
	elif ptype == "people":  # 2026-12-17: Sales person
		user = _person(cfg, value)  # 2026-12-17: Notion user
		if user:  # 2026-12-17: found
			body[name] = {"people": [{"id": user}]}  # 2026-12-17: set
		else:  # 2026-12-17: not found
			skipped.append(_("{0}: Notion user {1} not found").format(name, value))  # 2026-12-17: note
	elif ptype == "relation":  # 2026-12-17: Enduser name -> their customers table
		page = _related_page(cfg, settings, str(value))  # 2026-12-17: matching customer page
		if page:  # 2026-12-17: found
			body[name] = {"relation": [{"id": page}]}  # 2026-12-17: linked
		else:  # 2026-12-17: not in their table
			skipped.append(_("{0}: {1} not found in the related table").format(name, value))  # 2026-12-17: note
	elif ptype in ("title", "rich_text") and not isinstance(value, list):  # 2026-12-17: text: rows into one column are joined
		texts.setdefault((name, ptype), []).append(str(value).strip())  # 2026-12-17: collected
	elif not isinstance(value, list):  # 2026-12-17: select / date / url ...
		v = _value(ptype, value)  # 2026-11-22: in Notion's form
		if v is not None:  # 2026-11-22: a usable value
			body[name] = {ptype: v}  # 2026-11-22: set


def push_opportunity(name, raise_errors=False):
	"""Create the opportunity's page in its principal's Notion database (once); returns the page link."""
	opp = frappe.get_doc("TP Opportunity", name)  # 2026-11-22: the line
	if opp.get("notion_page_url"):  # 2026-11-22: sent before
		return opp.notion_page_url  # 2026-12-17: only once
	cfg = _config(opp.principal)  # 2026-11-22: principal's Notion
	if not cfg:  # 2026-11-22: not set up
		if raise_errors:  # 2026-12-17: from the button
			frappe.throw(_("Notion is not set up on Principal {0}.").format(opp.principal))  # 2026-12-17: tell the user
		return None  # 2026-11-22: nothing to do
	try:  # 2026-11-22: Notion errors are logged
		body, skipped = _page_body(cfg, opp)  # 2026-12-17: properties from the Notion Columns
		page = _call("POST", "/pages", cfg.token, {"parent": {"database_id": cfg.database}, "properties": body})  # 2026-11-22: create
		frappe.db.set_value(  # 2026-11-22: keep the link (no second push)
			"TP Opportunity", name, {"notion_page_url": page.get("url"), "notion_pushed_on": now_datetime()}, update_modified=False  # 2026-11-22
		)
		note = "".join(f"<br>- {frappe.utils.escape_html(s)}" for s in skipped)  # 2026-12-17: columns not filled
		opp.add_comment("Info", _("Sent to {0}'s Notion: {1}").format(opp.principal, page.get("url")) + note)  # 2026-11-22: in the timeline
		return page.get("url")  # 2026-12-17: for the button
	except Exception:  # 2026-11-22: any failure
		frappe.log_error(title=_("Notion push failed: {0}").format(name))  # 2026-11-22: Error Log
		if raise_errors:  # 2026-12-17: from the button: show the reason
			raise  # 2026-12-17: the user sees Notion's message
		opp.add_comment("Info", _("Could not send to {0}'s Notion (see Error Log).").format(opp.principal))  # 2026-11-22: note


def _trigger(principal):
	"""2026-12-17: the status at which a principal's opportunities may go to Notion."""
	return frappe.db.get_value("Principal", principal, "notion_trigger_status") or frappe.get_meta("Principal").get_field("notion_trigger_status").default  # 2026-11-26


def notion_on():
	"""2026-12-22 (client): TechPark Settings > Use Notion (off = no button, no sending)."""
	from techpark.techpark.doctype.techpark_settings.techpark_settings import get_setting  # 2026-12-22: settings with defaults

	return bool(get_setting("show_notion"))  # 2026-12-22: the switch


def can_send(doc):
	"""2026-12-17: the opportunity may be sent: Notion set up on its principal, not sent yet, at the status (client)."""
	if not notion_on():  # 2026-12-22 (client): Notion hidden for now
		return False  # 2026-12-22: no button
	if doc.get("notion_page_url") or not doc.principal:  # 2026-12-17: sent already / no principal
		return False  # 2026-12-17: no button
	if not frappe.db.get_value("Principal", doc.principal, "notion_enabled"):  # 2026-12-17: principal does not push
		return False  # 2026-12-17: no button
	return doc.status == _trigger(doc.principal)  # 2026-12-17: only at e.g. Sent to Principal (old lines further on get no button)


@frappe.whitelist()
def send_to_notion(name):
	"""2026-12-17: the opportunity's "Send to Notion" button; returns the Notion page link."""
	doc = frappe.get_doc("TP Opportunity", name)  # 2026-12-17: the line
	doc.check_permission("write")  # 2026-12-17: only users who can edit it
	if doc.get("notion_page_url"):  # 2026-12-17: sent before
		return doc.notion_page_url  # 2026-12-17: only once
	if not can_send(doc):  # 2026-12-17: not at the status yet / not set up
		frappe.throw(_("This opportunity can be sent to Notion from status {0}.").format(_trigger(doc.principal)))  # 2026-12-17
	return push_opportunity(name, raise_errors=True)  # 2026-12-17: create the page now


def on_opportunity_refresh(doc):
	"""Called after an opportunity is refreshed from its visits: sends it only with Principal > Send Automatically."""
	if not notion_on():  # 2026-12-22 (client): Notion hidden for now: nothing is sent
		return  # 2026-12-22: off
	if not frappe.db.get_value("Principal", doc.principal, "notion_auto_send"):  # 2026-12-17: client: by the button
		return  # 2026-12-17: wait for the button
	if doc.status != _trigger(doc.principal) or doc.get("notion_page_url"):  # 2026-11-26: not at the status / sent
		return  # 2026-11-26: nothing to do
	if not frappe.db.get_value("Principal", doc.principal, "notion_enabled"):  # 2026-11-22: principal does not push
		return  # 2026-11-22: nothing to do
	frappe.enqueue("techpark.notion.push_opportunity", name=doc.name, enqueue_after_commit=True)  # 2026-11-22: in the background


@frappe.whitelist()
def test_connection(principal):
	"""The database's columns and which of them TechPark fills."""
	frappe.only_for(tuple(__import__("techpark.roles", fromlist=["admin_roles"]).admin_roles()))  # 2026-11-26
	cfg = _config(principal)  # 2026-11-22: principal's Notion
	if not cfg:  # 2026-11-22: not set up
		frappe.throw(_("Tick Push to Notion and fill the Database ID and the Integration Secret first."))  # 2026-11-22
	props = _properties(cfg)  # 2026-11-22: the table's columns
	filled = sorted({m[0] for r in cfg.columns for m in [_match(props, r.notion_column, r.source)] if m})  # 2026-12-17: from Notion Columns
	missing = sorted({r.notion_column for r in cfg.columns if not _match(props, r.notion_column, r.source)})  # 2026-12-17: not in Notion
	return {"columns": sorted(n for n, t, s in props.values()), "filled": filled, "missing": missing}  # 2026-12-17: + missing


def importance_options():
	"""2026-11-27: the Importance choices in Notion = the TP Priority master (its Colour; Notion has no cyan)."""
	from techpark.masters import colours  # 2026-11-27: master colours

	colour = colours().get("TP Priority", {})  # 2026-11-27: priority -> colour
	return [  # 2026-11-27: Notion select options
		{"name": p, "color": {"cyan": "blue"}.get(colour.get(p), colour.get(p) or "default")}  # 2026-11-27: Notion colour names
		for p in frappe.get_all("TP Priority", filters={"is_active": 1}, order_by="sort_order asc", pluck="name")  # 2026-11-27: active
	]


# 2026-11-22: make the Negotiation List table in Notion from TechPark (the token never leaves the server)
# 2026-12-17: + Sales person, Files & Media, stage (as in Noritake's list) for a test table
COLUMNS = {
	"Opportunity name": {"title": {}},  # 2026-11-22: title
	"Importance": {"select": {"options": []}},  # 2026-11-27: filled from the TP Priority master (importance_options)
	"Agency": {"select": {"options": [{"name": "TECHPARK", "color": "red"}]}},  # 2026-11-22: sender
	"beginning of negotiations": {"date": {}},  # 2026-11-22: start date
	"Business negotiation details": {"rich_text": {}},  # 2026-11-22: email text + notes
	"Product classification": {"select": {}},  # 2026-11-22: segment
	"Grinding method": {"rich_text": {}},  # 2026-11-22: grinding process
	"Target process": {"rich_text": {}},  # 2026-11-22: application
	"Customer requests": {"rich_text": {}},  # 2026-11-22: next action
	"Sales person": {"people": {}},  # 2026-12-17: Notion person
	"Files & Media": {"files": {}},  # 2026-12-17: attached PDFs
	"stage": {"select": {}},  # 2026-12-17: their stage (not filled unless a Notion Columns row is added)
}


@frappe.whitelist()
def create_database(principal, page):
	"""Create the table inside a Notion page (shared with the connection) and save its ID on the principal."""
	frappe.only_for(tuple(__import__("techpark.roles", fromlist=["admin_roles"]).admin_roles()))  # 2026-11-26
	doc = frappe.get_doc("Principal", principal)  # 2026-11-22: the principal
	token = doc.get_password("notion_token", raise_exception=False)  # 2026-11-22: secret
	if not token:  # 2026-11-22: not saved yet
		frappe.throw(_("Save the Notion Integration Secret first."))  # 2026-11-22: tell the user
	db = _call(  # 2026-11-22: create the table
		"POST",  # 2026-11-22: create
		"/databases",  # 2026-11-22: databases
		token,  # 2026-11-22: secret
		{
			"parent": {"type": "page_id", "page_id": _database_id(page)},  # 2026-11-22: inside that page
			"title": [{"type": "text", "text": {"content": f"TECHPARK Negotiation List ({principal})"}}],  # 2026-11-22: table name
			"properties": {**COLUMNS, "Importance": {"select": {"options": importance_options()}}},  # 2026-11-27: columns
		},
	)
	frappe.db.set_value("Principal", principal, {"notion_enabled": 1, "notion_database_id": db["id"]})  # 2026-11-22: saved
	return db.get("url")  # 2026-11-22: link to show
