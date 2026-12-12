// Last edited: 2026-12-12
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
