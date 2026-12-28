# Last edited: 2026-12-26
# Copyright (c) 2026, Techpark International
"""One application of a customer (Demand Survey row). Filled once, then picked on visits."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, now_datetime

from techpark.shares import validate_shares


# 2026-11-26: the lead's main fields; a change is only noted on its timeline (no freeze for now, client)
FROZEN = ("principal", "product", "application_master", "production_line", "supplier_product_category", "size")


@frappe.whitelist()
def set_frozen(name, frozen):
	"""2026-11-27: Freeze: anybody who may edit the lead; Unfreeze: admins only (TechPark Settings > Admin Roles)."""
	from techpark.permission import is_manager

	frozen = frappe.utils.cint(frozen)
	doc = frappe.get_doc("TP Technical Lead", name)
	if frozen:
		if not frappe.has_permission("TP Technical Lead", "write", doc):
			frappe.throw(_("You may not freeze {0}.").format(name), frappe.PermissionError)
	elif not is_manager():
		frappe.throw(_("Only an admin can unfreeze a Technical Lead."), frappe.PermissionError)
	doc.db_set(
		{"is_frozen": frozen, "frozen_by": frappe.session.user if frozen else None, "frozen_on": now_datetime() if frozen else None},
		notify=True,
	)
	# 2026-11-27: the customer's Technical Leads tab row shows it too (its Freeze / Unfreeze button reads it)
	frappe.db.set_value("TP Customer Technical Lead", {"record": name}, "is_frozen", frozen, update_modified=False)
	doc.add_comment("Info", _("Frozen: no changes until an admin unfreezes it.") if frozen else _("Unfrozen."))
	return frozen


class TPTechnicalLead(Document):
	# 2026-11-26: leads can be made by hand (form / customer tab) and from a DVR (client: keep it flexible);
	# check_duplicate stops a second lead for the same application + production line either way.
	def onload(self):
		# 2026-11-27: the Freeze / Unfreeze button shows for admins (decided here, not in the browser)
		from techpark.permission import is_manager

		# 2026-11-27: Freeze for whoever may edit it, Unfreeze for admins
		self.set_onload("can_freeze", bool(frappe.has_permission("TP Technical Lead", "write", self)))
		self.set_onload("can_unfreeze", is_manager())

	def before_insert(self):
		self.lead_created_on = now_datetime()  # 2026-11-26: when the lead was made (client)
		if not self.progress:
			from techpark.statuses import default_lead_progress

			self.progress = default_lead_progress()  # 2026-11-27: To Start (TP Lead Progress > Default)
		if not self.stage:
			from techpark.masters import STAGE, K

			self.stage = K(STAGE, "Development")  # 2026-11-27 (client): a new lead starts in Development

	def validate(self):
		self.check_freeze()  # 2026-11-27
		self.check_duplicate()  # 2026-11-26
		self.check_frozen()  # 2026-11-26
		self.check_stage_change()  # 2026-12-10
		self.set_progress_effect()  # 2026-11-26
		# 2026-12-14 (client): M/C Maker is a multiple select; the names are also kept as text, one per line
		# (customer tab, where they are picked too, and print; a maker name may itself hold commas)
		self.machine_maker = "\n".join(dict.fromkeys(r.machine_maker for r in self.get("machine_makers") or [] if r.machine_maker))
		if self.application_master:
			# Common application list: the name (and defaults) come from the master
			master = frappe.db.get_value(
				"Customer Application", self.application_master, ["application_name", "grinding_process", "product"],
				as_dict=True,
			)
			if master:
				self.application = master.application_name
				self.grinding_process = master.grinding_process
				self.product = self.product or master.product
				# 2026-11-21: category / line no longer on the Application master (client)
		validate_shares(self)  # 2026-11-21: Principal + 4 competitors, max 100%
		self.application = cstr(self.application).strip()
		if not self.application:
			frappe.throw(_("Pick the Application."))
		if self.supplier_product_category and self.principal:
			principal = frappe.db.get_value("Supplier Product Category", self.supplier_product_category, "principal")
			if principal and principal != self.principal:
				frappe.throw(_("Principal Product Category {0} belongs to {1}, not {2}.").format(
					frappe.bold(self.supplier_product_category), principal, self.principal
				))

	def check_frozen(self):
		"""2026-11-26: a change to Principal, Product, Application, Production Line, Category or Size of a saved lead
		is allowed once the user confirmed it on the form ("Do you want to save?", lead form / customer tab);
		it is noted on the lead's timeline, since earlier visits were made with the old values."""
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if not before:
			return
		changed = [f for f in FROZEN if cstr(before.get(f)).strip() != cstr(self.get(f)).strip()]
		if changed:
			self.add_comment(
				"Info",
				_("Changed: {0}").format(
					", ".join(f"{_(self.meta.get_label(f))}: {before.get(f) or '-'} → {self.get(f) or '-'}" for f in changed)
				),
			)

	def set_progress_effect(self):
		"""2026-11-26: the Lead Progress master decides: Moves Lead to Stage (Regularised -> Sales), Closes the Lead
		(Evaluation Failed: not offered on visits, off the boards)."""
		from techpark.statuses import progress_effect

		effect = progress_effect(self.progress)
		self.is_closed = 1 if effect.closes_lead else 0
		# 2026-12-10: only when the Progress is new or changed, so an admin's Stage change (Sales -> Development
		# for bulk trials) is not undone by an unchanged Regularised
		if effect.moves_to_stage and (self.is_new() or self.has_value_changed("progress")):
			self.stage = effect.moves_to_stage

	def check_stage_change(self):
		"""2026-12-10 (client): the Stage of a saved lead is changed by hand only by admins
		(TechPark Settings > Admin Roles); visits and the Progress still move it for everyone."""
		if self.is_new() or not self.has_value_changed("stage"):
			return
		from techpark.permission import is_manager

		if not is_manager():
			frappe.throw(_("Only an admin can change the Stage of a Technical Lead."), frappe.PermissionError)
		before = self.get_doc_before_save()
		self.add_comment("Info", _("Stage changed: {0} → {1}").format(before.stage or "-", self.stage or "-"))

	def on_update(self):
		self.update_visits()  # 2026-11-26
		# 2026-11-26: its development line (board) follows a new progress
		if self.opportunity and self.has_value_changed("progress"):
			from techpark.opportunity import refresh_opportunity

			refresh_opportunity(self.opportunity)

	def update_visits(self):
		"""2026-11-26: the change (confirmed on the form: "this will affect N visits") goes to the lead's visits."""
		before = self.get_doc_before_save()
		if not before:
			return
		from techpark.application import LEAD_TO_VISIT, update_lead_visits

		changed = [f for f in LEAD_TO_VISIT if cstr(before.get(f)).strip() != cstr(self.get(f)).strip()]
		if not changed:
			return
		count = update_lead_visits(self, changed)
		if count:
			self.add_comment("Info", _("{0} visit(s) updated with the changed lead data.").format(count))

	def on_trash(self):
		if self.is_frozen:  # 2026-11-27
			frappe.throw(_("Technical Lead {0} is frozen: an admin must Unfreeze it before it can be deleted.").format(frappe.bold(self.name)))

	def check_freeze(self):
		"""2026-11-27: a frozen lead cannot be changed by anybody, admins too: an admin first presses Unfreeze
		(then Freeze again). Freeze / Unfreeze go through set_frozen (admins only), not through a save."""
		if self.is_new():
			return
		before = self.get_doc_before_save()
		# 2026-12-02: only a real change is refused: a save with the same values (e.g. the customer's tab
		# saved with other rows added) went through here too and the whole customer could not be saved
		if before and (before.is_frozen or self.is_frozen != before.is_frozen) and self.real_changes(before):
			frappe.throw(
				_("Technical Lead {0} is frozen: an admin must Unfreeze it before it can be changed.").format(frappe.bold(self.name))
			)  # a plain validation error, so the customer tab shows "Technical Leads row #n: ..."

	def real_changes(self, before):
		"""2026-12-02: the data fields whose value really differs from the saved lead (1 = 1.0, None = "")."""
		from frappe.model import no_value_fields

		from techpark.customer_sync import same_value

		return [
			df.fieldname
			for df in self.meta.fields
			if df.fieldtype not in no_value_fields and df.fieldtype != "Table"
			and not same_value(before.get(df.fieldname), self.get(df.fieldname))
		]

	def check_duplicate(self):
		"""2026-11-26: one Technical Lead per customer + principal + application + production line
		(one application can run on several lines: Ch-1, Ch-2 ...).
		2026-12-26 (client): + Supplier Product Category: another wheel type (e.g. Vit. Conv. -> Vit. CBN) on the same
		job is a new development, so it is its own lead (the old lead keeps its history)."""
		if not (self.customer and self.principal and self.application_master):
			return
		other = frappe.db.sql(
			"""select name from `tabTP Technical Lead`
			where customer = %s and principal = %s and application_master = %s
				and lower(trim(ifnull(production_line, ''))) = %s and ifnull(product, '') = %s
				and ifnull(supplier_product_category, '') = %s and name != %s limit 1""",  # 2026-12-26: + category
			(
				self.customer, self.principal, self.application_master,
				cstr(self.production_line).strip().lower(), cstr(self.product),
				cstr(self.supplier_product_category), self.name or "",  # 2026-12-26: category is part of the lead
			),  # 2026-11-26: Product is part of the lead too
		)
		if other:
			frappe.throw(
				_("This customer already has this Technical Lead (same application, product, production line and product category): {0}. Open it, or make a DVR for it.").format(  # 2026-12-26: + category
					frappe.get_desk_link("TP Technical Lead", other[0][0])
				),
				frappe.DuplicateEntryError,
			)
