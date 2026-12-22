// Last edited: 2026-12-17
// Copyright (c) 2026, Techpark International
// Opportunity: open its visits, or add a visit for this application line.

frappe.provide("techpark");

frappe.ui.form.on("TP Opportunity", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("New Visit"), () => {
			// Picked up by the visit form on load (daily_visit_report.js)
			techpark.new_visit_row = {
				application: frm.doc.application,
				principal: frm.doc.principal,
				supplier_product_category: frm.doc.supplier_product_category,
				spec: frm.doc.spec,
				size: frm.doc.size,
				stage: frm.doc.stage,
			};
			frappe.new_doc("Daily Visit Report", { customer: frm.doc.customer });
		});
		// 2026-12-17 (client): once sent, only the link to the Notion page is shown
		frm.toggle_display("section_notion", !!frappe.boot.techpark_show_notion && !!frm.doc.notion_page_url); // 2026-12-22 (client): hidden while Use Notion is off
		if (!frappe.boot.techpark_show_notion) return; // 2026-12-22 (client): TechPark Settings > Use Notion off: no Notion buttons
		if (frm.doc.notion_page_url) {
			frm.add_custom_button(__("Open in Notion"), () => window.open(frm.doc.notion_page_url, "_blank")); // 2026-12-17: open the page
		} else if ((frm.doc.__onload || {}).notion_ready) {
			// 2026-12-17 (client): at "Sent to Principal": create the page in the principal's Notion (once)
			const btn = frm.add_custom_button(__("Send to Notion"), () =>
				frappe.confirm(__("Send this opportunity with its attached emails to {0}'s Notion? It can be sent only once.", [frm.doc.principal]), () =>
					frappe
						.call({ method: "techpark.notion.send_to_notion", args: { name: frm.doc.name }, freeze: true, freeze_message: __("Sending to Notion...") }) // 2026-12-17: server push
						.then((r) => {
							frm.reload_doc(); // 2026-12-17: hides the button, shows the link
							frappe.msgprint({ title: __("Sent to Notion"), indicator: "green", message: `<a href="${encodeURI(r.message || "")}" target="_blank">${__("Open in Notion")}</a>` }); // 2026-12-17
						})
				)
			);
			btn.addClass("btn-primary"); // 2026-12-17: main action of the form
		}
	},
});
