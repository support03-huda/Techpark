# Last edited: 2026-12-31  (new: TechPark Settings > Boards: Default Show = All)
import frappe  # 2026-12-31: Frappe API


def execute():  # 2026-12-31: runs once on migrate
	frappe.reload_doc("techpark", "doctype", "techpark_settings")  # 2026-12-31: the new field must exist first
	frappe.db.set_single_value("TechPark Settings", "board_default_show", "All")  # 2026-12-31 (client): boards open on All
