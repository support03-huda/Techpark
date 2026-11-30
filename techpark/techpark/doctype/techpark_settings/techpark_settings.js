// Last edited: 2026-11-30
// Copyright (c) 2026, Techpark International
// 2026-11-30: Preview Daily Report: the admins' daily email (yesterday) as it would go out; nothing is sent

frappe.ui.form.on("TechPark Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Preview Daily Report"), () =>
			frappe.xcall("techpark.daily_report.preview_report").then((r) => {
				const d = new frappe.ui.Dialog({
					title: r.subject,
					size: "extra-large",
					fields: [{ fieldtype: "HTML", fieldname: "body" }],
				});
				d.fields_dict.body.$wrapper.html(
					`<p class="text-muted">${__("To")}: ${frappe.utils.escape_html((r.recipients || []).join(", ") || __("nobody yet"))}</p>${r.html}`
				);
				d.show();
			})
		);
	},
});
