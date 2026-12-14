// Last edited: 2026-12-14
// Copyright (c) 2026, Techpark International
// Helpers shared by the TechPark forms.

// 2026-12-10 (client): desk theme from TechPark Settings > Branding > Theme; css/techpark_theme.bundle.css keys on it.
// 2026-12-10: this file is now a bundle (techpark.bundle.js) so a new build reaches the browsers; the stylesheet
// comes only from hooks.py (app_include_css), the fallback that added an unversioned link is gone.
(function () {
	const theme = String((frappe.boot && frappe.boot.techpark_theme) || "Maroon").toLowerCase().replace(/\s+/g, "-");
	document.documentElement.setAttribute("data-tp-theme", theme);
})();

// 2026-12-12 (client: "filter nahi lag raha"): a child table's column filter compares the stored value, so Link
// columns that show a title (Product "243", Application "CAP-000016", Category) never matched the name typed.
// Also match the title shown on screen. Frappe does not export the Grid class, so it is patched from a grid
// once (techpark.title_filter(grid)); every grid of the desk gets it from then on.
frappe.provide("techpark");
techpark.title_filter = function (grid) {
	const proto = grid && Object.getPrototypeOf(grid);
	if (!proto || proto.__tp_title_filter || typeof proto.get_data_based_on_fieldtype !== "function") return;
	const base = proto.get_data_based_on_fieldtype;
	proto.get_data_based_on_fieldtype = function (df, data, value) {
		const hit = base.call(this, df, data, value);
		if (hit || df.fieldtype !== "Link" || !data[df.fieldname] || !df.options) return hit;
		const title = frappe.utils.get_link_title(df.options, data[df.fieldname]);
		return title && String(title).toLowerCase().includes(value) ? data : hit;
	};
	proto.__tp_title_filter = true;
};

// 2026-12-12 (client): Technical Leads through Excel (techpark/lead_excel.py): download the template (from a
// customer: filled with its leads), fill it, read it back in. Used by the Technical Lead list and the customer form.
// 2026-12-14 (client): reading in is two steps: check_import lists the values not in their masters and the person
// picks Create new / Skip for each; then import_leads makes only the new leads and a summary shows what was skipped.
techpark.lead_excel = {
	download(customer) {
		const args = customer ? `?customer=${encodeURIComponent(customer)}` : "";
		window.open(`/api/method/techpark.lead_excel.download_template${args}`);
	},
	upload(customer, after) {
		new frappe.ui.FileUploader({
			restrictions: { allowed_file_types: [".xlsx"] },
			allow_multiple: false,
			on_success: (file) => {
				const args = { file_url: file.file_url, customer: customer || null };
				frappe
					.call({ method: "techpark.lead_excel.check_import", args, freeze: true, freeze_message: __("Checking the file...") })
					.then(({ message: c }) => {
						const run = (decisions) => techpark.lead_excel.run(args, decisions, after);
						if ((c.missing || []).length) techpark.lead_excel.ask(c, run);
						else run({});
					});
			},
		});
	},
	run(args, decisions, after) {
		frappe
			.call({
				method: "techpark.lead_excel.import_leads",
				args: { ...args, decisions },
				freeze: true,
				freeze_message: __("Reading the Technical Leads..."),
			})
			.then(({ message: r }) => {
				techpark.lead_excel.show_result(r);
				after && after(r);
			});
	},
	// 2026-12-14: one line per value not in its master: Create new / Skip (Skip only when it cannot be made here)
	ask(c, run) {
		const esc = frappe.utils.escape_html;
		const rows = c.missing
			.map(
				(m, i) => `<tr>
					<td>${esc(m.label)}</td>
					<td><b>${esc(m.value)}</b></td>
					<td class="text-muted">${m.rows.join(", ")}</td>
					<td>${
						m.can_create
							? `<select class="form-control input-xs tp-xl-choice" data-i="${i}">
								<option value="create">${__("Create new")}</option>
								<option value="skip">${__("Skip")}</option></select>`
							: `<span class="indicator-pill gray">${__("Skip")}</span>
								<div class="text-muted small">${esc(__("Cannot create here: {0}", [m.reason]))}</div>`
					}</td></tr>`
			)
			.join("");
		const d = new frappe.ui.Dialog({
			title: __("Not in the masters"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "list" }],
			primary_action_label: __("Import"),
			primary_action() {
				const decisions = {};
				c.missing.forEach((m) => (decisions[m.key] = "skip"));
				d.$wrapper.find(".tp-xl-choice").each((_i, el) => (decisions[c.missing[el.dataset.i].key] = el.value));
				d.hide();
				run(decisions);
			},
			secondary_action_label: __("Cancel"),
			secondary_action: () => d.hide(),
		});
		d.fields_dict.list.$wrapper.html(`
			<p>${__("{0} rows in the file, {1} already in the system (will be skipped).", [c.rows, c.existing])}</p>
			<p>${__("These values are not in the masters. Create new adds them to the master; Skip leaves out the rows that use them.")}</p>
			<div class="btn-group btn-group-xs" style="margin-bottom:8px">
				<button class="btn btn-default btn-xs tp-xl-all" data-v="create">${__("Create all")}</button>
				<button class="btn btn-default btn-xs tp-xl-all" data-v="skip">${__("Skip all")}</button>
			</div>
			<table class="table table-bordered table-sm">
				<thead><tr><th>${__("Column")}</th><th>${__("Value")}</th><th>${__("Rows")}</th><th style="width:200px">${__("Action")}</th></tr></thead>
				<tbody>${rows}</tbody>
			</table>`);
		d.$wrapper.find(".tp-xl-all").on("click", (e) => d.$wrapper.find(".tp-xl-choice").val(e.currentTarget.dataset.v));
		d.show();
	},
	// 2026-12-14: summary: how many imported, how many skipped, and which rows were skipped and why
	show_result(r) {
		const esc = frappe.utils.escape_html;
		const link = (n) => `<a href="/desk/tp-technical-lead/${encodeURIComponent(n)}">${esc(n)}</a>`;
		const created = r.created || [];
		const skipped = r.skipped || [];
		const table = skipped.length
			? `<table class="table table-bordered table-sm" style="margin-top:10px">
				<thead><tr><th style="width:70px">${__("Row")}</th><th>${__("Why skipped")}</th></tr></thead>
				<tbody>${skipped
					.map((s) => `<tr><td>${s.row}</td><td>${esc(s.reason)}${s.lead ? ": " + link(s.lead) : ""}</td></tr>`)
					.join("")}</tbody></table>`
			: "";
		frappe.msgprint({
			title: __("Technical Leads from Excel"),
			indicator: created.length ? "green" : "orange",
			message:
				`<div style="margin-bottom:6px"><span class="indicator-pill green">${__("Imported")}: ${created.length}</span> ${created.map(link).join(", ")}</div>` +
				`<div><span class="indicator-pill gray">${__("Skipped")}: ${skipped.length}</span></div>` +
				table,
			wide: true,
		});
	},
};

// 2026-11-27: master values by App Key (renameable); also in public/js/techpark.js
frappe.provide("techpark");
techpark.K = techpark.K || ((m, k) => ((frappe.boot.techpark_keys || {})[m] || {})[k] || k);
techpark.colour = techpark.colour || ((m, v, f) => ((frappe.boot.techpark_colours || {})[m] || {})[v] || f || "gray");
techpark.key_of = techpark.key_of || ((m, n) => { const x = (frappe.boot.techpark_keys || {})[m] || {}; return Object.keys(x).find((k) => x[k] === n) || n; });
techpark.result_of = techpark.result_of || ((s) => (frappe.boot.techpark_status_results || {})[s]);

frappe.provide("techpark");

// 2026-11-27: a master value the app's logic uses, by its App Key (the client may rename it):
// techpark.K("TP Stage", "Sales") -> the current name. Colour of a value from its master.
techpark.K = function (master, key) {
	return ((frappe.boot.techpark_keys || {})[master] || {})[key] || key;
};
techpark.colour = function (master, value, fallback) {
	return ((frappe.boot.techpark_colours || {})[master] || {})[value] || fallback || "gray";
};
// App Key of a value's current name; what a Development / Sales Status counts as (Open / Won / Lost / On Hold)
techpark.key_of = function (master, name) {
	const m = (frappe.boot.techpark_keys || {})[master] || {};
	return Object.keys(m).find((k) => m[k] === name) || name;
};
techpark.result_of = function (status) {
	return (frappe.boot.techpark_status_results || {})[status];
};

// 2026-11-27 (client): a master's list shows its ID (DVS-0001) as the ID; Frappe's name column (= the name) is hidden
(frappe.boot.techpark_masters || []).forEach((doctype) => {
	frappe.listview_settings[doctype] = Object.assign(frappe.listview_settings[doctype] || {}, { hide_name_column: true });
	// 2026-11-30 (client): the form sidebar shows the ID (CPR-0001) under the title, never Frappe's internal name (206)
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			if (!frm.doc.master_id || frm.is_new()) return;
			const box = $(frm.page.sidebar).find(".sidebar-meta-details .form-name-copy");
			box.attr({ "data-copy": frm.doc.master_id, title: frm.doc.master_id }).find("span").text(frm.doc.master_id);
		},
	});
});

// An entry locked for salespeople (TechPark Settings > Lock Entries After) opens read-only with a note.
techpark.show_lock = function (frm) {
	if (!(frm.doc.__onload || {}).locked) return;
	frm.set_intro(
		__("This entry is locked: it is older than the edit limit. Ask a Sales Manager or an admin to change it."),
		"orange"
	);
	frm.disable_form();
};
