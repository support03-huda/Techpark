# Last edited: 2026-12-17
# Copyright (c) 2026, Techpark International
"""Principal — the brands TechPark distributes for (Noritake, Everloy, ALMT)."""

from frappe.model.document import Document


class Principal(Document):
	def validate(self):
		self.principal_name = (self.principal_name or "").strip()
		if self.notion_enabled and not self.get("notion_columns"):  # 2026-12-17: Push to Notion ticked, no columns yet
			from techpark.notion import default_columns  # 2026-12-17: the first rows (changed here afterwards)

			for row in default_columns():  # 2026-12-17: each default column
				self.append("notion_columns", row)  # 2026-12-17: added
