# Last edited: 2026-12-17
app_name = "techpark"
app_title = "TechPark"
app_publisher = "SWSPL"
app_description = "Customer management and CRM."
app_email = "support03@softworld.co.in"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# TechPark tile on the /desk apps screen
add_to_apps_screen = [
	{
		"name": "techpark",
		"title": "TechPark",
		"route": "/desk/techpark-dashboard",
		# 2026-11-26: the App Icon of TechPark Settings > Branding (this URL redirects to it)
		"logo": "/api/method/techpark.branding.app_icon",
		"has_permission": "techpark.permission.has_app_permission",
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# 2026-12-10: bundles (bench build gives each a new hashed file name), because the live host caches
# /assets/... files for a year ("immutable"), so a changed plain techpark.js / css never reached the browsers
app_include_js = ["techpark.bundle.js"]
# 2026-12-10 (client): desk theme; colours picked in TechPark Settings > Branding > Theme
app_include_css = ["techpark_theme.bundle.css"]

# Expense Approvals menu only for users who can approve (see techpark/boot.py).
extend_bootinfo = "techpark.boot.extend_bootinfo"

# include js, css files in header of web template
# Bigger TechPark logo on the login page (the logo itself: patches/set_login_logo.py)
web_include_css = "/assets/techpark/css/techpark_web.css"
# web_include_js = "/assets/techpark/js/techpark.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "techpark/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "techpark/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": ["techpark.customer_card.get_customer_card", "techpark.branding.company_logo"],  # 2026-11-26: logo from settings
}

# Installation
# ------------

# before_install = "techpark.install.before_install"
after_install = "techpark.install.after_install"

# Frappe 16.54 menus: copy workspace_sidebar/techpark.json into the Sidebar on every migrate.
# 2026-11-26: every migrate makes missing dropdown master values (e.g. Stage: Development, Sales)
after_migrate = ["techpark.sidebar.sync_sidebar", "techpark.masters.seed", "techpark.branding.apply_branding"]  # 2026-11-26: branding

# Uninstallation
# ------------

# before_uninstall = "techpark.uninstall.before_uninstall"
# after_uninstall = "techpark.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "techpark.utils.before_app_install"
# after_app_install = "techpark.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "techpark.utils.before_app_uninstall"
# after_app_uninstall = "techpark.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "techpark.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "techpark.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["techpark.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# A Sales User sees only their own DVRs; managers and admins see all of them.
# Expenses follow the reporting line (TP Team Member): own, the team's, or all for approvers.
# Opportunities: a Sales User sees their own (Sales Person, or made by them); managers and admins see all.
permission_query_conditions = {
	"Daily Visit Report": "techpark.permission.dvr_query_conditions",
	"TP Expense": "techpark.permission.expense_query_conditions",
	"TP Opportunity": "techpark.permission.opportunity_query_conditions",
	"TP Pending Work": "techpark.permission.pending_work_query_conditions",
	"TP Customer": "techpark.permission.customer_query_conditions",  # 2026-11-23: only customers they handle
}

has_permission = {
	"Daily Visit Report": "techpark.permission.dvr_has_permission",
	"TP Expense": "techpark.permission.expense_has_permission",
	"TP Opportunity": "techpark.permission.own_record_has_permission",
	"TP Pending Work": "techpark.permission.pending_work_has_permission",
	"TP Customer": "techpark.permission.customer_has_permission",  # 2026-11-23
}

# Refuse changes to entries locked for salespeople.
_lock = {
	"validate": "techpark.permission.check_lock",
	"before_update_after_submit": "techpark.permission.check_lock",
	"before_cancel": "techpark.permission.check_lock",
	"on_trash": "techpark.permission.check_lock",
}

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# A login made through Sign Up waits for an approver before it can be used.
on_login = ["techpark.registration.check_approval", "techpark.login.on_login"]

# Keep the TP Customer Contacts / Plants / Production / Commercial / Visits tabs in step with the real records
_customer_tab_sync = {
	"on_update": "techpark.customer_sync.on_record_change",
	"after_delete": "techpark.customer_sync.on_record_change",
}
# The Plant field is hidden (one customer = one site): fill it with the customer's plant
_default_plant = {"before_validate": "techpark.customer_sync.set_default_plant"}
# 2026-11-27: every master gets its ID (e.g. PRN-0001) on insert
from techpark.masters import OTHER_ID_PREFIX as _OTHER_MASTERS

doc_events = {
	**{dt: {"before_insert": "techpark.masters.set_master_id_event"} for dt in _OTHER_MASTERS},
	# Sign Up: no set-password email yet, and a TP Registration for the approvers.
	"User": {
		"before_insert": "techpark.registration.on_user_before_insert",
		"after_insert": "techpark.registration.on_user_insert",
	},
	"Customer Contact": _customer_tab_sync,
	"Plant": _customer_tab_sync,
	"Customer Product Production": {**_customer_tab_sync, **_default_plant},
	"Customer Turnover": {**_customer_tab_sync, **_default_plant},
	"TP Technical Lead": _customer_tab_sync,
	"Customer Segment Application": _default_plant,
	"Wheel Specification": _default_plant,
	"Wheel Consumption": _default_plant,
	"Manufacturing Details": _default_plant,
	"Daily Visit Report": {
		**_customer_tab_sync,
		**_default_plant,
		**_lock,
		"on_submit": "techpark.customer_sync.on_record_change",
		"on_cancel": "techpark.customer_sync.on_record_change",
		"on_update_after_submit": "techpark.customer_sync.on_record_change",
	},
	"File": {"after_insert": "techpark.opportunity_files.on_file_insert"},  # 2026-12-17: a visit's attachment also goes to its opportunities
}

# Scheduled Tasks
# ---------------

# Reminder digests: bell notification + email to each salesperson / manager.
scheduler_events = {
	"cron": {
		# Every day at 09:00: overdue follow-ups escalated to managers.
		"0 9 * * *": ["techpark.reminders.daily", "techpark.pending_work.daily"],
		# Mondays at 09:00: cold prospects, customers not visited, pending actions by principal.
		"0 9 * * 1": ["techpark.reminders.weekly", "techpark.pending_work.weekly"],
		# 09:00 on the first day of every quarter: customer data still missing.
		"0 9 1 1,4,7,10 *": ["techpark.reminders.quarterly"],
	},
	# 2026-11-30: the daily report goes once a day at TechPark Settings > Daily Report > Send At (Hour)
	"hourly": ["techpark.daily_report.hourly"],
}

# scheduler_events = {
# 	"all": [
# 		"techpark.tasks.all"
# 	],
# 	"daily": [
# 		"techpark.tasks.daily"
# 	],
# 	"hourly": [
# 		"techpark.tasks.hourly"
# 	],
# 	"weekly": [
# 		"techpark.tasks.weekly"
# 	],
# 	"monthly": [
# 		"techpark.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "techpark.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "techpark.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "techpark.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "techpark.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["techpark.utils.before_request"]
# after_request = ["techpark.utils.after_request"]

# Job Events
# ----------
# before_job = ["techpark.utils.before_job"]
# after_job = ["techpark.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"techpark.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# 2026-11-26: every dropdown master lists its active values in Sort Order (masters.py)
from techpark.masters import SEED as _DROPDOWN_MASTERS  # noqa: E402

standard_queries = {doctype: "techpark.masters.master_query" for doctype in _DROPDOWN_MASTERS}
