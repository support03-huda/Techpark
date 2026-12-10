// Last edited: 2026-12-10
// Copyright (c) 2026, Techpark International
// 2026-12-10 (client): new look from the approved design: light greeting banner with chips, pill tabs with
// icons, tinted KPI cards, sales pipeline strip, This week + follow-ups, Team follow-ups, High-priority lines.
// TechPark Dashboard (same look as the UG dashboard): greeting with the headline numbers, clickable KPI cards
// for follow-ups and the development funnel, charts of visits / pipeline / principals, what needs action,
// a sales-person table, customers and expenses. Salespeople see their own work, managers the team.
// Data: techpark.tp_dashboard.get_dashboard.

// 2026-11-27: master values by App Key (renameable); also in public/js/techpark.js
frappe.provide("techpark");
techpark.K = techpark.K || ((m, k) => ((frappe.boot.techpark_keys || {})[m] || {})[k] || k);
techpark.colour = techpark.colour || ((m, v, f) => ((frappe.boot.techpark_colours || {})[m] || {})[v] || f || "gray");

const TPD_COLORS = {
	maroon: "#8e2229", green: "#2f9e44", blue: "#1d6fb8", amber: "#e8a317", red: "#d64545",
	violet: "#6d5bd0", teal: "#0f9d8a", orange: "#f08c00", slate: "#64748b",
};
const TPD_STAGE_COLOR = { Development: "#f08c00", Sales: "#1d6fb8" };
const TPD_PALETTE = [TPD_COLORS.blue, TPD_COLORS.teal, TPD_COLORS.amber, TPD_COLORS.violet, TPD_COLORS.green, TPD_COLORS.orange, TPD_COLORS.slate, TPD_COLORS.maroon];
// 2026-12-10: design look: stroke icons (SVG path) and tint / ink pairs
const TPD_ICON = {
	today: "M3 12l9-8 9 8M5 10v10h14V10",
	development: "M8 6l-6 6 6 6M16 6l6 6-6 6",
	visits: "M12 21s-7-6.5-7-12a7 7 0 0 1 14 0c0 5.5-7 12-7 12zM12 11.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5",
	calendar: "M4 6h16v14H4zM4 10h16M9 3v4M15 3v4",
	team: "M16 20v-1a4 4 0 0 0-8 0v1M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6M20 20v-1a3 3 0 0 0-2-2.8M4 20v-1a3 3 0 0 1 2-2.8",
	customers: "M3 21V7l9-4 9 4v14M9 21v-6h6v6",
	expenses: "M4 7h16v12H4zM4 11h16M15 15h2",
	alert: "M12 8v5M12 16.5v.5M10.3 3.9 2.6 17a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0",
	check: "M20 6 9 17l-5-5",
	person: "M16 20v-1a4 4 0 0 0-8 0v1M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6",
	clock: "M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18",
	enquiry: "M4 5h16v11H8l-4 4z",
	order: "M6 7h12l-1 13H7zM9 7a3 3 0 0 1 6 0",
	delivery: "M3 7h11v9H3zM14 10h4l3 3v3h-7M7 19a2 2 0 1 0 0-.1M17 19a2 2 0 1 0 0-.1",
	payment: "M4 7h16v12H4zM4 11h16M15 15h2",
	phone: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2",
	flag: "M5 21V4h11l-2 4 2 4H5",
};
const TPD_TINT = {
	red: ["#FCE6E8", "#9B1C2C"], green: ["#E3F3EA", "#17663F"], amber: ["#FDF0D8", "#8A5300"],
	violet: ["#ECE8FB", "#4B3BA8"], blue: ["#E5EEFB", "#1F4FA8"], maroon: ["#F7E6E9", "#8E1B2A"],
};
const TPD_AVATARS = ["maroon", "blue", "green", "amber", "violet"];
const tpd_svg = (key, size) => `<svg width="${size || 18}" height="${size || 18}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${TPD_ICON[key] || ""}"></path></svg>`;

frappe.pages["techpark-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("TechPark Dashboard"), single_column: true });
	wrapper.tp_dashboard = new TPDashboard(page);
};

frappe.pages["techpark-dashboard"].on_page_show = function (wrapper) {
	if (wrapper.tp_dashboard && wrapper.tp_dashboard.loaded) wrapper.tp_dashboard.refresh();
};

class TPDashboard {
	constructor(page) {
		this.page = page;
		this.page.set_primary_action(__("New Visit"), () => frappe.new_doc("Daily Visit Report"), "add");
		this.page.set_secondary_action(__("Refresh"), () => this.refresh(), "refresh");
		this.page.add_inner_button(__("Development Board"), () => this.go("techpark-development-board"));
		this.page.add_inner_button(__("Sales Board"), () => this.go("techpark-sales-board"));
		this.page.add_inner_button(__("New Customer"), () => frappe.new_doc("TP Customer"));
		this.page.add_inner_button(__("New Expense"), () => frappe.new_doc("TP Expense"));
		this.visit_stage = "Development";
		try {
			this.tab = localStorage.getItem("techpark_dashboard_tab");
		} catch (e) {
			this.tab = null;
		}
		this.$body = $(`<div class="tpd"><div class="tpd-loading">${__("Loading dashboard...")}</div></div>`).appendTo(this.page.main);
		this.refresh();
	}

	refresh() {
		// 2026-11-23: admins pick a sales person to see that person's dashboard
		return frappe.call({ method: "techpark.tp_dashboard.get_dashboard", args: { sales_person: this.sales_person || null } }).then(({ message }) => {
			this.data = message;
			this.loaded = true;
			this.setup_sales_person(message);
			this.render();
		});
	}

	setup_sales_person(d) {
		if (!d.can_filter || this.sp_field) return;
		this.sp_field = this.page.add_field({
			fieldname: "sales_person",
			label: __("Sales Person"),
			fieldtype: "Select",
			options: [{ value: "", label: __("All (whole team)") }, ...(d.people || [])],
			change: () => {
				const v = this.sp_field.get_value() || null;
				if (v === (this.sales_person || null)) return;
				this.sales_person = v;
				this.refresh();
			},
		});
	}

	// 2026-11-23: with a Sales Person picked, the list / report / board a card opens shows only that person's records
	go(...args) {
		const sp = this.sales_person;
		if (sp) {
			const KEY = {
				"TP Customer": "Customer Agent.agent",
				"Daily Visit Report": "visited_by",
				"TP Opportunity": "sales_person",
				"TP Expense": "employee",
				ToDo: "allocated_to",
			};
			const [view, target, opts] = args;
			if (view === "List" && KEY[target]) args = [view, target, { ...(opts || {}), [KEY[target]]: sp }];
			else if (view === "query-report") args = [view, target, { ...(opts || {}), visited_by: sp }];
			else if (["techpark-development-board", "techpark-sales-board"].includes(view)) {
				args = [view];
				frappe.route_options = { sales_person: sp };
			}
		}
		frappe.set_route(...args);
	}

	// ------------------------------------------------------------ helpers
	esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	inr(value) {
		const v = Number(value) || 0;
		if (Math.abs(v) >= 1e7) return `₹ ${(v / 1e7).toFixed(2)} Cr`;
		if (Math.abs(v) >= 1e5) return `₹ ${(v / 1e5).toFixed(2)} L`;
		return `₹ ${format_number(v, null, 0)}`;
	}

	pct(part, whole) {
		return whole ? Math.min(100, Math.round((part / whole) * 100)) : 0;
	}

	days_to(date) {
		return date ? frappe.datetime.get_day_diff(date, this.data.today) : null;
	}

	due_pill(date) {
		const d = this.days_to(date);
		if (d === null) return `<span class="tpd-pill gray">${__("No date")}</span>`;
		// 2026-12-10: wording of the design ("1 day overdue", "Sat, 12 Dec")
		if (d < 0) return `<span class="tpd-pill solid-red">${-d === 1 ? __("1 day overdue") : __("{0} days overdue", [-d])}</span>`;
		if (d === 0) return `<span class="tpd-pill orange">${__("Today")}</span>`;
		if (d === 1) return `<span class="tpd-pill amber">${__("Tomorrow")}</span>`;
		return `<span class="tpd-pill blue">${this.esc(moment(date).format("ddd, D MMM"))}</span>`;
	}

	report(options) {
		this.go("query-report", "Application Development Status", Object.assign({ open_only: 0 }, options));
	}

	// ------------------------------------------------------------ layout
	render() {
		const d = this.data;
		const tabs = this.tabs(d);
		if (!tabs.some((t) => t.key === this.tab)) this.tab = tabs[0].key;
		this.$body.html(`
			${this.hero_html(d)}
			<nav class="tpd-tabs" aria-label="${__("Sections")}">${tabs
				.map((t) => `<button type="button" class="tpd-tab ${t.key === this.tab ? "active" : ""}" data-tab="${t.key}">${tpd_svg(t.key, 17)}<span>${this.esc(t.label)}</span>${
					t.count ? `<span class="tpd-tab-count ${t.alert ? "alert" : ""}">${t.count}</span>` : ""}</button>`)
				.join("")}</nav>
			<div class="tpd-pane"></div>
		`);
		this.$body.find(".tpd-tab").on("click", (e) => this.show_tab($(e.currentTarget).data("tab")));
		// 2026-12-10: banner buttons and chips
		this.$body.find(".tpd-hero [data-tab]").on("click", (e) => this.show_tab($(e.currentTarget).data("tab")));
		this.$body.find(".tpd-hero [data-visit]").on("click", (e) => this.go("Form", "Daily Visit Report", $(e.currentTarget).data("visit")));
		this.show_tab(this.tab);
	}

	// One tab at a time: only its blocks are in the page, so its charts are drawn at full width.
	tabs(d) {
		const f = d.follow_ups;
		return [
			{ key: "today", label: __("Today"), count: f.overdue + f.today, alert: f.overdue > 0 },
			{ key: "development", label: __("Development"), count: d.opportunities.open },
			{ key: "visits", label: __("Visits"), count: d.visits.this_month },
			{ key: "calendar", label: __("Calendar") },
			{ key: "team", label: __("Sales Team") },
			{ key: "customers", label: __("Customers"), count: d.customers.total },
			{ key: "expenses", label: __("Expenses"), count: d.expenses.pending_count, alert: d.expenses.pending_count > 0 },
		];
	}

	show_tab(key) {
		this.tab = key;
		try {
			localStorage.setItem("techpark_dashboard_tab", key);
		} catch (e) {
			// private window: the tab just isn't remembered
		}
		this.$body.find(".tpd-tab").removeClass("active").filter(`[data-tab="${key}"]`).addClass("active");
		const d = this.data;
		const panes = {
			// 2026-12-10: layout of the approved design
			today: `
				<div class="tpd-kpis tpd-action"></div>
				<section class="tpd-card">
					<div class="tpd-card-head"><div><h2>${__("Sales pipeline")}</h2><div class="tpd-muted">${__("Lines at each follow-up of the sales cycle")}</div></div>
						<a class="tpd-link" data-go="techpark-sales-board">${__("Open Sales Board")} →</a></div>
					<div class="tpd-pipe tpd-sales-fu"></div>
				</section>
				<div class="tpd-split">
					<section class="tpd-card tpd-split-main">
						<div class="tpd-card-head"><h2>${__("This week")}</h2><span class="tpd-muted tpd-week-range"></span></div>
						<div class="tpd-week"></div>
						<h3 class="tpd-h3">${__("Open follow-ups")} <span>· ${__("earliest first")}</span></h3>
						<div class="tpd-follow"></div>
					</section>
					<div class="tpd-split-side">
						<section class="tpd-card"><h2>${__("Team follow-ups")}</h2><div class="tpd-team"></div></section>
						<section class="tpd-card tpd-grow"><h2>${__("High-priority lines")}</h2><div class="tpd-hot"></div></section>
					</div>
				</div>`,
			development: `
				<div class="tpd-grid tpd-funnel"></div>
				<div class="tpd-row wide">
					<div class="tpd-panel"><h4>${__("Lines by status")}<span class="tpd-muted">${__("enquiry → trial → bulk trial PO → regularised")}</span></h4><div class="tpd-chart tpd-chart-pipeline"></div></div>
					<div class="tpd-panel"><h4>${__("Development vs Sales")}<span class="tpd-muted">${__("open lines")}</span></h4><div class="tpd-chart tpd-chart-split"></div></div>
				</div>
				<div class="tpd-panel"><h4>${__("High-priority lines")}<span class="tpd-muted"><a href="/desk/techpark-development-board">${__("Open Development Board")} →</a></span></h4><div class="tpd-hot"></div></div>`,
			visits: `
				<div class="tpd-subtabs">${["Development", "Sales"]
					.map((s) => `<div class="tpd-subtab ${s === this.visit_stage ? "active" : ""}" data-stage="${s}" style="--accent:${TPD_STAGE_COLOR[s]}">
						<span class="dot"></span>${this.esc(__(techpark.K("TP Stage", s)) + " " + __("Stage"))}<span class="n">${d.visits.stages[s].this_month}</span></div>`)
					.join("")}<span class="tpd-muted" style="margin-left:auto">${__("visits this month · a visit with both stages counts in both")}</span></div>
				<div class="tpd-visit-stage"></div>`,
			calendar: `<div class="tpd-cal"></div>`,
			team: `
				<div class="tpd-panel"><h4>${__("Sales person-wise")}<span class="tpd-muted">${__("application lines; click a row to open the Development Board")}</span></h4>
					<div class="tpd-table-wrap tpd-people"></div></div>`,
			customers: `
				<div class="tpd-grid tpd-cust-kpis"></div>
				<div class="tpd-row">
					<div class="tpd-panel"><h4>${__("Customers by region")}</h4><div class="tpd-chart tpd-chart-region"></div></div>
					<div class="tpd-panel"><h4>${__("Customers by status")}</h4><div class="tpd-chart tpd-chart-status"></div></div>
				</div>`,
			expenses: `
				<div class="tpd-grid tpd-money"></div>
				<div class="tpd-panel"><h4>${__("Expenses per month")}<span class="tpd-muted">${__("claimed amount")}</span></h4><div class="tpd-chart tpd-chart-expense"></div></div>`,
		};
		this.$body.find(".tpd-pane").html(panes[key] || "");
		// Each block draws only when its place is on the page.
		this.render_action(d);
		this.render_sales_follow_ups(d.pipeline.follow_ups || []);
		this.render_follow_ups(d.follow_ups.list);
		this.render_hot(d.opportunities.hot);
		this.render_week(d); // 2026-12-10
		this.render_team(d.follow_ups.by_owner || []); // 2026-12-10
		this.$body.find(".tpd-pane [data-go]").on("click", (e) => this.go($(e.currentTarget).data("go")));
		this.render_funnel(d);
		this.render_people(d.opportunities.by_person);
		this.render_customers(d);
		this.render_money(d.expenses);
		this.render_charts(d);
		if (key === "calendar") this.render_calendar();
		if (key === "visits") {
			this.$body.find(".tpd-subtab").on("click", (e) => this.show_visit_stage($(e.currentTarget).data("stage")));
			this.show_visit_stage(this.visit_stage);
		}
	}

	// ------------------------------------------------------------ Visits tab: Development / Sales stage
	show_visit_stage(stage) {
		this.visit_stage = stage;
		this.$body.find(".tpd-subtab").removeClass("active").filter(`[data-stage="${stage}"]`).addClass("active");
		const s = this.data.visits.stages[stage];
		const color = TPD_STAGE_COLOR[stage];
		const $el = this.$body.find(".tpd-visit-stage");
		$el.html(`
			<div class="tpd-grid tpd-stage-kpis" style="margin-bottom:16px"></div>
			<div class="tpd-row wide" style="margin-bottom:16px">
				<div class="tpd-panel"><h4>${__("{0} visits per month", [__(stage)])}<span class="tpd-muted">${__("last 12 months")}</span></h4><div class="tpd-chart tpd-chart-stage-monthly"></div></div>
				<div class="tpd-panel"><h4>${__("Where the lines stood")}<span class="tpd-muted">${__("status on the visits")}</span></h4><div class="tpd-chart tpd-chart-stage-status"></div></div>
			</div>
			<div class="tpd-row" style="margin-bottom:16px">
				<div class="tpd-panel"><h4>${__("By principal")}<span class="tpd-muted">${__("lines discussed")}</span></h4><div class="tpd-chart tpd-chart-stage-principal"></div></div>
				<div class="tpd-panel"><h4>${__("By sales person")}<span class="tpd-muted">${__("visits")}</span></h4><div class="tpd-chart tpd-chart-stage-person"></div></div>
			</div>
			<div class="tpd-row wide">
				<div class="tpd-panel"><h4>${__("Latest {0} visits", [__(stage)])}</h4><div class="tpd-stage-recent"></div></div>
				<div class="tpd-panel"><h4>${__("Type of visit")}</h4><div class="tpd-chart tpd-chart-stage-purpose"></div></div>
			</div>`);

		const delta = s.last_month ? Math.round(((s.this_month - s.last_month) / s.last_month) * 100) : null;
		const list = () => this.go("List", "Daily Visit Report", { docstatus: 1, dvr_stage: ["like", `%${stage}%`] });
		this.kpis(".tpd-stage-kpis", [
			[__("Visits This Month"), s.this_month, delta === null ? __("{0} last month", [s.last_month]) : `${delta >= 0 ? "▲" : "▼"} ${Math.abs(delta)}% ${__("vs last month")}`, color, list],
			[__("Customers Visited"), s.customers_this_month, __("this month"), TPD_COLORS.teal, list],
			[__("Lines Worked On"), s.lines_this_month, __("application lines this month"), TPD_COLORS.violet, () => this.go("techpark-development-board")],
			[__("Last 12 Months"), s.total, __("{0} visits", [__(stage)]), TPD_COLORS.slate, list],
		]);

		const bar = (selector, rows, colors, extra) => {
			if (!rows.length) return this.empty(selector);
			this.chart(selector, Object.assign({
				type: "bar",
				data: { labels: rows.map((r) => __(r.label)), datasets: [{ name: __("Count"), values: rows.map((r) => r.value) }] },
				colors,
				barOptions: { spaceRatio: 0.4 },
			}, extra || {}));
		};
		if (s.monthly.some((m) => m.value)) {
			this.chart(".tpd-chart-stage-monthly", {
				type: "axis-mixed",
				data: { labels: s.monthly.map((m) => m.month), datasets: [{ name: __("Visits"), values: s.monthly.map((m) => m.value), chartType: "bar" }] },
				colors: [color],
				barOptions: { spaceRatio: 0.45 },
			});
		} else {
			this.empty(".tpd-chart-stage-monthly", __("No {0} visits in the last 12 months.", [__(stage)]));
		}
		bar(".tpd-chart-stage-status", s.by_status, [color]);
		bar(".tpd-chart-stage-principal", s.by_principal, [TPD_COLORS.violet]);
		bar(".tpd-chart-stage-person", s.by_person, [TPD_COLORS.teal]);
		if (s.by_type.length) {
			this.chart(".tpd-chart-stage-purpose", {
				type: "donut",
				data: { labels: s.by_type.map((r) => __(r.label)), datasets: [{ values: s.by_type.map((r) => r.value) }] },
				colors: TPD_PALETTE,
			});
		} else {
			this.empty(".tpd-chart-stage-purpose");
		}

		const pill = stage === "Sales" ? "blue" : "orange";
		this.list(".tpd-stage-recent", s.recent,
			(r) => `<div class="main"><div class="n">${this.esc(r.customer)}
					<span class="tpd-muted" style="font-weight:normal"> · ${frappe.datetime.str_to_user(r.date)} · ${this.esc(r.by || "")}</span></div>
				<div class="d">${r.lines.map((l) => `${this.esc([l.application, l.principal].filter(Boolean).join(" · "))}: <span class="tpd-pill ${pill}">${this.esc(__(l.status))}</span>`).join(" &nbsp; ")}</div></div>`,
			(r) => this.go("Form", "Daily Visit Report", r.name),
			__("No {0} visits yet.", [__(stage)]));
	}

	// ------------------------------------------------------------ Calendar tab: a month of visits + follow-ups
	cal_add(date, days) {
		return moment(date).add(days, "days").format("YYYY-MM-DD");
	}

	render_calendar() {
		const $cal = this.$body.find(".tpd-cal");
		if (!$cal.length) return;
		this.cal_month = this.cal_month || moment().startOf("month").format("YYYY-MM-DD");
		const first = this.cal_month;
		const last = moment(first).endOf("month").format("YYYY-MM-DD");
		// The grid starts on the Monday on/before the 1st and ends on the Sunday on/after the last day
		const lead = (moment(first).isoWeekday() + 6) % 7;
		const grid_start = this.cal_add(first, -lead);
		const trail = (7 - moment(last).isoWeekday()) % 7;
		const grid_end = this.cal_add(last, trail);
		$cal.html(`<div class="tpd-loading">${__("Loading...")}</div>`);
		frappe.call({ method: "techpark.tp_dashboard.get_calendar", args: { start: grid_start, end: grid_end } }).then(({ message: m }) => {
			if (this.cal_month !== first) return; // month changed meanwhile
			const by_day = {};
			const add = (date, item) => (by_day[date] = by_day[date] || []).push(item);
			m.visits.forEach((v) => add(v.date, { ...v, kind: "visit" }));
			m.follow_ups.forEach((f) => add(f.date, { ...f, kind: "follow" }));
			(m.pending || []).forEach((p) => add(p.date, { ...p, kind: "pending" }));
			const head = [__("Mon"), __("Tue"), __("Wed"), __("Thu"), __("Fri"), __("Sat"), __("Sun")]
				.map((d) => `<div class="tpd-cal-dow">${d}</div>`).join("");
			let cells = "";
			for (let day = grid_start; day <= grid_end; day = this.cal_add(day, 1)) {
				const items = by_day[day] || [];
				const out = day < first || day > last;
				const chips = items.slice(0, 4).map((it, i) => this.cal_chip(it, day, m.today, `${day}-${i}`)).join("");
				const more = items.length > 4 ? `<div class="tpd-cal-more" data-day="${day}">+${items.length - 4} ${__("more")}</div>` : "";
				cells += `<div class="tpd-cal-day ${out ? "out" : ""} ${day === m.today ? "today" : ""}">
					<div class="tpd-cal-num">${moment(day).date()}</div>${chips}${more}</div>`;
			}
			const visits = m.visits.filter((v) => v.date >= first && v.date <= last);
			const follows = m.follow_ups.filter((f) => f.date >= first && f.date <= last);
			$cal.html(`
				<div class="tpd-cal-bar">
					<button class="btn btn-default btn-sm" data-nav="-1">‹</button>
					<div class="tpd-cal-title">${moment(first).format("MMMM YYYY")}</div>
					<button class="btn btn-default btn-sm" data-nav="1">›</button>
					<button class="btn btn-default btn-xs" data-nav="0">${__("Today")}</button>
					<div class="tpd-cal-legend">
						<span><i style="background:${TPD_STAGE_COLOR.Development}"></i>${__("Development visit")}</span>
						<span><i style="background:${TPD_STAGE_COLOR.Sales}"></i>${__("Sales visit")}</span>
						<span><i style="background:${TPD_COLORS.violet}"></i>${__("Follow-up")}</span>
						<span><i style="background:${TPD_COLORS.teal || "#0ca678"}"></i>${__("Pending work")}</span>
						<span><i style="background:${TPD_COLORS.red}"></i>${__("Overdue")}</span>
					</div>
					<div class="tpd-muted" style="margin-left:auto">${__("{0} visits · {1} follow-ups this month", [visits.length, follows.length])}</div>
				</div>
				<div class="tpd-cal-grid">${head}${cells}</div>`);
			this.cal_items = Object.values(by_day).flat();
			$cal.find("[data-nav]").on("click", (e) => {
				const n = Number($(e.currentTarget).data("nav"));
				this.cal_month = moment(first).add(n, "months").startOf("month").format("YYYY-MM-DD");
				if (!n) this.cal_month = moment().startOf("month").format("YYYY-MM-DD");
				this.render_calendar();
			});
			$cal.find(".tpd-cal-chip").on("click", (e) => {
				const it = $(e.currentTarget).data();
				this.go("Form", it.doctype, it.name);
			});
			$cal.find(".tpd-cal-more").on("click", (e) => this.cal_day_dialog($(e.currentTarget).data("day"), by_day, m.today));
		});
	}

	cal_chip(it, day, today, key) {
		if (it.kind === "visit") {
			const color = TPD_STAGE_COLOR[it.stage] || TPD_COLORS.slate;
			const title = [it.customer, it.application, it.status, it.by].filter(Boolean).join(" · ");
			return `<div class="tpd-cal-chip ${it.draft ? "draft" : ""}" style="--c:${color}" data-doctype="Daily Visit Report" data-name="${this.esc(it.name)}" title="${this.esc(title)}">
				${this.esc(it.customer || it.name)}${it.application ? ` <span>· ${this.esc(it.application)}</span>` : ""}</div>`;
		}
		if (it.kind === "pending") {
			const color = day < today ? TPD_COLORS.red : TPD_COLORS.teal || "#0ca678";
			return `<div class="tpd-cal-chip follow" style="--c:${color}" data-doctype="TP Pending Work" data-name="${this.esc(it.name)}" title="${this.esc([it.task, it.customer, it.by].filter(Boolean).join(" · "))}">
				📌 ${this.esc(it.task)}${it.customer ? ` <span>· ${this.esc(it.customer)}</span>` : ""}</div>`;
		}
		const color = day < today ? TPD_COLORS.red : TPD_COLORS.violet;
		return `<div class="tpd-cal-chip follow" style="--c:${color}" data-doctype="ToDo" data-name="${this.esc(it.name)}" title="${this.esc([it.customer, it.action, it.by].filter(Boolean).join(" · "))}">
			⏰ ${this.esc(it.customer || __("Follow-up"))} <span>· ${this.esc(it.action)}</span></div>`;
	}

	cal_day_dialog(day, by_day, today) {
		const d = new frappe.ui.Dialog({ title: frappe.datetime.str_to_user(day), fields: [{ fieldtype: "HTML", fieldname: "list" }] });
		const html = (by_day[day] || []).map((it, i) => this.cal_chip(it, day, today, i)).join("");
		d.fields_dict.list.$wrapper.html(`<div class="tpd-cal-daylist">${html}</div>`);
		d.fields_dict.list.$wrapper.find(".tpd-cal-chip").on("click", (e) => {
			const it = $(e.currentTarget).data();
			d.hide();
			this.go("Form", it.doctype, it.name);
		});
		d.show();
	}

	// 2026-12-10: light banner of the approved design: date pill, greeting, what needs attention, 3 chips
	hero_html(d) {
		const name = frappe.boot.user.first_name || (d.user.name || "").split(" ")[0];
		const hour = new Date().getHours();
		const greet = hour < 12 ? __("Good morning") : hour < 17 ? __("Good afternoon") : __("Good evening");
		const f = d.follow_ups;
		const whose = d.sales_person ? __("{0}'s day", [this.esc(d.user.name)]) : d.user.is_manager ? __("your team's day") : __("your day");
		const later = Math.max(0, f.week - f.today);
		const sub = (f.overdue
			? __("{0} follow-up(s) need attention right away", [f.overdue])
			: __("nothing is overdue")) + (later ? __(", and {0} more lined up for this week.", [later]) : ".");
		const next = (f.list || [])[0];
		const next_btn = next
			? `<button class="tpd-btn-solid" data-visit="${this.esc(next.visit)}">${this.esc(next.date && next.date < d.today
				? __("Call {0} now", [next.customer]) : __("Next: {0}", [next.customer]))}</button>`
			: "";
		const chip = (label, value, tab) => `<button type="button" class="tpd-chip" data-tab="${tab}"><span>${this.esc(label)}</span><b>${format_number(value || 0, null, 0)}</b></button>`;
		return `<section class="tpd-hero">
			<div class="tpd-blob one" aria-hidden="true"></div><div class="tpd-blob two" aria-hidden="true"></div>
			<div class="tpd-hero-text">
				<div class="tpd-hero-pill">${__("TechPark International")} · ${this.esc(moment(d.today).format("ddd, D MMM YYYY"))}</div>
				<h1>${this.esc(greet)}${name ? ", " + this.esc(name) : ""}</h1>
				<p>${__("Here's {0} at a glance", [whose])} — ${sub}</p>
				<div class="tpd-hero-btns">${next_btn}<button class="tpd-btn-line" data-tab="calendar">${__("View calendar")}</button></div>
			</div>
			<div class="tpd-chips">
				${chip(__("Customers"), d.customers.total, "customers")}
				${chip(__("Visits"), d.visits.this_month, "visits")}
				${chip(__("In development"), d.opportunities.development, "development")}
			</div>
		</section>`;
	}

	// 2026-12-10: Mon–Sun of this week; a dot on days with follow-ups (red: passed, blue: coming)
	render_week(d) {
		const $el = this.$body.find(".tpd-week");
		if (!$el.length) return;
		const days = d.follow_ups.days || {};
		const monday = moment(d.today).subtract((moment(d.today).isoWeekday() + 6) % 7, "days");
		const sunday = moment(monday).add(6, "days");
		this.$body.find(".tpd-week-range").text(`${monday.format("D")} – ${sunday.format("D MMM")}`);
		let html = "";
		for (let i = 0; i < 7; i++) {
			const day = moment(monday).add(i, "days");
			const key = day.format("YYYY-MM-DD");
			const dot = days[key] ? (key < d.today ? "past" : "next") : "";
			html += `<button type="button" class="tpd-day ${key === d.today ? "today" : ""}" title="${this.esc(days[key] ? __("{0} follow-up(s)", [days[key]]) : "")}">
				<span class="dow">${this.esc(day.format("ddd").toUpperCase())}</span><span class="num">${day.date()}</span><i class="${dot}"></i></button>`;
		}
		$el.html(html);
		$el.find(".tpd-day").on("click", () => this.show_tab("calendar"));
	}

	initials(name) {
		return (name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
	}

	avatar(name) {
		let h = 0;
		for (const c of name || "") h = (h * 31 + c.charCodeAt(0)) % 997;
		const [bg, fg] = TPD_TINT[TPD_AVATARS[h % TPD_AVATARS.length]];
		return `<span class="tpd-avatar" style="background:${bg};color:${fg}">${this.esc(this.initials(name))}</span>`;
	}

	// 2026-12-10: Team follow-ups panel
	render_team(rows) {
		const $el = this.$body.find(".tpd-team");
		if (!$el.length) return;
		if (!rows.length) {
			$el.html(`<div class="tpd-empty">${__("No open follow-ups.")}</div>`);
			return;
		}
		$el.html(rows.map((p) => `<div class="tpd-member">${this.avatar(p.name)}
			<div class="main"><div class="n">${this.esc(p.name)}</div><div class="d">${this.esc(__("{0} open follow-up(s)", [p.open]))}</div></div>
			<span class="tpd-pill ${p.overdue ? "red" : "green"}">${p.overdue ? __("{0} overdue", [p.overdue]) : __("On track")}</span></div>`).join(""));
	}

	kpis(selector, cards) {
		const $grid = this.$body.find(selector);
		cards.forEach(([label, value, sub, color, action, display]) => {
			$(`<div class="tpd-kpi" style="--accent:${color}">
				<div class="l"><span class="dot"></span>${this.esc(label)}</div>
				<div class="v">${display != null ? display : format_number(value || 0, null, 0)}</div>
				<div class="s">${this.esc(sub)}</div></div>`)
				.on("click", action)
				.appendTo($grid);
		});
	}

	// 2026-12-10: tinted cards with an icon and a tag, as in the approved design
	render_action(d) {
		const $grid = this.$body.find(".tpd-action");
		if (!$grid.length) return;
		const f = d.follow_ups;
		const today = frappe.datetime.get_today();
		const todo = (date) => () => this.go("List", "ToDo", { status: "Open", reference_type: "Daily Visit Report", date });
		const coming = (f.list || []).find((r) => r.date && r.date >= d.today);
		const cards = [
			[__("Overdue follow-ups"), f.overdue, f.overdue ? __("ACT NOW") : __("ALL CLEAR"), __("Date passed: call or visit"), f.overdue ? "red" : "green", f.overdue ? "alert" : "check", todo(["<", today])],
			[__("Due today"), f.today, f.today ? __("TODAY") : __("ALL CLEAR"), __("Follow-ups for today"), f.today ? "amber" : "green", "check", todo(today)],
			[__("Due this week"), f.week, __("7 DAYS"), coming ? `${coming.customer} · ${moment(coming.date).format("D MMM")}` : __("Next 7 days"), "amber", "calendar",
				todo(["between", [today, frappe.datetime.add_days(today, 7)]])],
			[__("Prospects waiting"), f.stale_prospects, __("{0}+ DAYS", [f.stale_days]), __("Idle for {0} days or more", [f.stale_days]), "violet", "person",
				() => this.go("List", "TP Customer", { customer_status: techpark.K("TP Customer Status", "Prospect") })],
			[__("Lines overdue"), d.opportunities.overdue, __("PAST DATE"), __("Next action date passed"), "blue", "clock", () => this.go("techpark-development-board")],
		];
		cards.forEach(([label, value, tag, sub, tint, icon, action]) => {
			const [bg, fg] = TPD_TINT[tint];
			$(`<button type="button" class="tpd-kcard" style="background:${bg}">
				<div class="top"><span class="ic" style="color:${fg}">${tpd_svg(icon, 20)}</span><span class="tag" style="background:${fg}">${this.esc(tag)}</span></div>
				<div class="v">${format_number(value || 0, null, 0)}</div><div class="l">${this.esc(label)}</div><div class="s">${this.esc(sub)}</div></button>`)
				.on("click", action)
				.appendTo($grid);
		});
	}

	// 2026-12-10: one strip, a filled segment for each follow-up with lines in it
	render_sales_follow_ups(rows) {
		const $el = this.$body.find(".tpd-sales-fu");
		if (!$el.length) return;
		const info = {
			"Enquiry Follow-up": [__("enquiry to follow up"), "#1F4FA8", "enquiry"],
			"Order Follow-up": [__("orders to follow up"), "#2D5BB8", "order"],
			"Delivery Follow-up": [__("deliveries to follow up"), "#0F766E", "delivery"],
			"Payment Follow-up": [__("payments to collect"), "var(--tp-accent, #8E1B2A)", "payment"], // 2026-12-10: theme colour
		};
		if (!rows.length) {
			$el.html(`<div class="tpd-empty">${__("No sales lines yet.")}</div>`);
			return;
		}
		// 2026-11-27: r.key = the App Key (the status may be renamed)
		$el.html(rows.map((r, i) => {
			const [sub, color, icon] = info[r.key || r.status] || ["", "#475569", "enquiry"];
			return `<button type="button" class="tpd-seg ${r.value ? "on" : ""}" data-i="${i}" style="--c:${color}">
				<span class="l">${tpd_svg(icon, 16)}${this.esc(__(r.status))}</span><span class="v">${format_number(r.value || 0, null, 0)}</span><span class="s">${this.esc(sub)}</span></button>`;
		}).join(""));
		$el.find(".tpd-seg").on("click", (e) => this.report({ status: rows[$(e.currentTarget).data("i")].status }));
	}

	list(selector, rows, render, open, empty) {
		const $el = this.$body.find(selector);
		if (!rows || !rows.length) {
			$el.html(`<div class="tpd-empty">${this.esc(empty)}</div>`);
			return;
		}
		$el.html(`<ul class="tpd-list">${rows.map((r, i) => `<li data-i="${i}">${render(r)}</li>`).join("")}</ul>`);
		$el.find("li").on("click", (e) => open(rows[$(e.currentTarget).data("i")]));
	}

	// 2026-12-10: avatar rows; overdue ones tinted red
	render_follow_ups(rows) {
		const $el = this.$body.find(".tpd-follow");
		if (!$el.length) return;
		if (!rows || !rows.length) {
			$el.html(`<div class="tpd-empty">${__("No open follow-ups. All caught up!")}</div>`);
			return;
		}
		$el.html(rows.map((r, i) => {
			const late = r.date && r.date < this.data.today;
			return `<div class="tpd-fu ${late ? "late" : ""}" data-i="${i}">${this.avatar(r.owner || r.customer)}
				<div class="main"><div class="n">${this.esc(r.customer)}</div>
					${r.note ? `<div class="d">“${this.esc(r.note)}”</div>` : ""}
					${r.owner ? `<div class="o">${this.esc(r.owner)}</div>` : ""}</div>
				${this.due_pill(r.date)}
				<button type="button" class="tpd-icon-btn" aria-label="${__("Open visit")}">${tpd_svg("phone", 17)}</button></div>`;
		}).join(""));
		$el.find(".tpd-fu").on("click", (e) => this.go("Form", "Daily Visit Report", rows[$(e.currentTarget).data("i")].visit));
	}

	// 2026-12-10: list, or the design's empty state with a "Set a priority" button
	render_hot(rows) {
		const $el = this.$body.find(".tpd-hot");
		if (!$el.length) return;
		if (!rows || !rows.length) {
			$el.html(`<div class="tpd-hot-empty"><span class="ic">${tpd_svg("flag", 26)}</span>
				<b>${__("Nothing flagged yet")}</b><span class="tpd-muted">${__("Set Priority on an opportunity to pin it here.")}</span>
				<button type="button" class="tpd-btn-outline">${__("Set a priority")}</button></div>`);
			$el.find("button").on("click", () => this.go("List", "TP Opportunity"));
			return;
		}
		$el.html(rows.map((r, i) => `<div class="tpd-fu" data-i="${i}">${this.avatar(r.customer)}
			<div class="main"><div class="n">${this.esc(r.customer)} · ${this.esc(r.application)}</div>
				<div class="o">${this.esc([r.principal, r.status].filter(Boolean).join(" · "))}</div></div>${this.due_pill(r.date)}</div>`).join(""));
		$el.find(".tpd-fu").on("click", (e) => this.go("Form", "TP Opportunity", rows[$(e.currentTarget).data("i")].name));
	}

	render_funnel(d) {
		const o = d.opportunities;
		const p = d.pipeline;
		const board = () => this.go("techpark-development-board");
		this.kpis(".tpd-funnel", [
			[__("In Development"), o.development, __("enquiry to trial"), TPD_COLORS.orange, () => this.report({ stage: techpark.K("TP Stage", "Development"), open_only: 1 })],
			[__("Trials Running"), p.trials, __("trial PO / sample / trial"), TPD_COLORS.teal, () => this.report({ stage: techpark.K("TP Stage", "Development") })],
			[__("Successful Trials"), p.successful, __("waiting for bulk trial PO"), TPD_COLORS.violet, () => this.report({ status: techpark.K("TP Development Status", "Successful Trial") })],
			[__("Bulk Trial Order"), p.won, __("first order after the trial"), TPD_COLORS.green, () => this.report({ status: techpark.K("TP Development Status", "Bulk Trial Order") })], // 2026-11-27
			[__("Regularised"), p.regularization, __("regular orders"), TPD_COLORS.blue, () => this.report({ status: techpark.K("TP Sales Status", "Regularise") })], // 2026-11-27
			[__("High Priority"), o.high, // 2026-11-27: Importance is called Priority (client)
			 __("open lines"), TPD_COLORS.red, board],
		]);
	}

	render_people(people) {
		const $el = this.$body.find(".tpd-people");
		if (!people.length) {
			$el.html(`<div class="tpd-empty">${__("No application lines yet.")}</div>`);
			return;
		}
		const max = Math.max(...people.map((p) => p.open), 1);
		const head = [__("Sales Person"), __("Open Lines"), __("Development"), __("Sales"), __("Won"), __("Lost"), __("Overdue"), __("Visits This Month")];
		const body = people.map((p, i) => `<tr data-i="${i}">
			<td><b>${this.esc(p.name)}</b></td>
			<td><div class="tpd-bar-cell"><span>${p.open}</span><div class="tpd-meter" style="--accent:${TPD_COLORS.maroon}"><span style="width:${this.pct(p.open, max)}%"></span></div></div></td>
			<td class="num">${p.development ? `<span class="tpd-pill orange">${p.development}</span>` : 0}</td>
			<td class="num">${p.sales ? `<span class="tpd-pill blue">${p.sales}</span>` : 0}</td>
			<td class="num">${p.won ? `<span class="tpd-pill green">${p.won}</span>` : 0}</td>
			<td class="num">${p.lost ? `<span class="tpd-pill gray">${p.lost}</span>` : 0}</td>
			<td class="num">${p.overdue ? `<span class="tpd-pill red">${p.overdue}</span>` : 0}</td>
			<td class="num">${p.visits}</td>
		</tr>`).join("");
		$el.html(`<table class="tpd-table"><thead><tr>${head.map((h, i) => `<th class="${i ? "num" : ""}">${this.esc(h)}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table>`);
		$el.find("tr[data-i]").on("click", () => this.go("techpark-development-board"));
	}

	render_customers(d) {
		const c = d.customers;
		const list = (status) => () => this.go("List", "TP Customer", status ? { customer_status: status } : {});
		this.kpis(".tpd-cust-kpis", [
			[__("All Customers"), c.total, __("in the customer master"), TPD_COLORS.slate, list()],
			[__("Active Customers"), c.active, __("buying from us"), TPD_COLORS.green, list(techpark.K("TP Customer Status", "Active Customer"))],
			[__("Prospects"), c.prospects, __("not buying yet"), TPD_COLORS.amber, list(techpark.K("TP Customer Status", "Prospect"))],
			// 2026-11-23: every customer status gets a card
			[__("Under Development"), c.under_development, __("trials / development going on"), TPD_COLORS.blue, list(techpark.K("TP Customer Status", "Under Development"))],
			[__("Inactive"), c.inactive, __("no longer active"), TPD_COLORS.red, list(techpark.K("TP Customer Status", "Inactive"))],
		]);
	}

	render_money(e) {
		const go = (opts) => () => this.go("List", "TP Expense", opts || {});
		this.kpis(".tpd-money", [
			[__("Claimed This Month"), 0, __("all claims"), TPD_COLORS.blue, go(), this.inr(e.this_month)],
			[__("Approved This Month"), 0, __("passed amount"), TPD_COLORS.green, go({ status: "Approved" }), this.inr(e.approved_this_month)],
			[__("Waiting for Approval"), e.pending_count, this.inr(e.pending_amount) + " " + __("pending"), TPD_COLORS.orange, () => this.go("tp-expense-approvals")],
		]);
	}

	// ------------------------------------------------------------ charts
	chart(selector, options) {
		const el = this.$body.find(selector)[0];
		if (!el || !frappe.Chart) return;
		try {
			new frappe.Chart(el, Object.assign({ height: 250, animate: 1 }, options));
		} catch (e) {
			this.empty(selector);
		}
	}

	empty(selector, text) {
		this.$body.find(selector).html(`<div class="tpd-empty">${this.esc(text || __("No data yet."))}</div>`);
	}

	render_charts(d) {
		// Lines by status, Development (orange) then Sales (blue)
		const stages = d.pipeline.stages.filter((s) => s.value);
		if (stages.length) {
			this.chart(".tpd-chart-pipeline", {
				type: "bar",
				data: { labels: stages.map((s) => __(s.stage)), datasets: [{ name: __("Lines"), values: stages.map((s) => s.value) }] },
				colors: [TPD_COLORS.maroon],
				barOptions: { spaceRatio: 0.35 },
			});
		} else {
			this.empty(".tpd-chart-pipeline", __("No application lines yet."));
		}
		const o = d.opportunities;
		if (o.development || o.sales) {
			this.chart(".tpd-chart-split", {
				type: "donut",
				data: { labels: [__("Development"), __("Sales")], datasets: [{ values: [o.development, o.sales] }] },
				colors: [TPD_COLORS.orange, TPD_COLORS.blue],
			});
		} else {
			this.empty(".tpd-chart-split");
		}

		const group_chart = (selector, rows, type, colors) => {
			if (!rows.length) return this.empty(selector);
			this.chart(selector, {
				type,
				data: { labels: rows.map((r) => __(r.label)), datasets: [{ name: __("Count"), values: rows.map((r) => r.value) }] },
				colors,
				barOptions: { spaceRatio: 0.4 },
			});
		};
		group_chart(".tpd-chart-region", d.customers.by_region, "bar", [TPD_COLORS.teal]);
		group_chart(".tpd-chart-status", d.customers.by_status, "pie", [TPD_COLORS.green, TPD_COLORS.amber, TPD_COLORS.blue, TPD_COLORS.red, TPD_COLORS.slate]);

		const e = d.expenses;
		if (e.monthly.some((m) => m.value)) {
			this.chart(".tpd-chart-expense", {
				type: "bar",
				data: { labels: e.monthly.map((m) => m.month), datasets: [{ name: __("Amount"), values: e.monthly.map((m) => m.value) }] },
				colors: [TPD_COLORS.amber],
				barOptions: { spaceRatio: 0.45 },
				tooltipOptions: { formatTooltipY: (value) => this.inr(value) },
			});
		} else {
			this.empty(".tpd-chart-expense", __("No expenses in the last 12 months."));
		}
	}
}
