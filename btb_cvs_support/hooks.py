app_name = "btb_cvs_support"
app_title = "Btb Cvs Support"
app_publisher = "BizTBaa"
app_description = "BTB CVS Support"
app_email = "support@biztbaa.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "btb_cvs_support",
# 		"logo": "/assets/btb_cvs_support/logo.png",
# 		"title": "Btb Cvs Support",
# 		"route": "/btb_cvs_support",
# 		"has_permission": "btb_cvs_support.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/btb_cvs_support/css/btb_cvs_support.css"
app_include_js = [
    "/assets/btb_cvs_support/js/workspace_custom_cards.js",
    "/assets/btb_cvs_support/js/document_ready.js",  # background PDF ready / failed alert
]

# include js, css files in header of web template
# web_include_css = "/assets/btb_cvs_support/css/btb_cvs_support.css"
# web_include_js = "/assets/btb_cvs_support/js/btb_cvs_support.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "btb_cvs_support/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_js = {"Item": "public/js/item.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "btb_cvs_support/public/icons.svg"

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

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "btb_cvs_support.utils.jinja_methods",
# 	"filters": "btb_cvs_support.utils.jinja_filters"
# }

# Installation
# ------------


# before_install = "btb_cvs_support.install.before_install"
# after_install = "btb_cvs_support.install.after_install"

# OneCPQ User / OneCPQ Admin rights on every FTO* table (new tables included)
after_migrate = ["btb_cvs_support.fto_permissions.sync"]

# Uninstallation
# ------------

# before_uninstall = "btb_cvs_support.uninstall.before_uninstall"
# after_uninstall = "btb_cvs_support.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "btb_cvs_support.utils.before_app_install"
# after_app_install = "btb_cvs_support.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "btb_cvs_support.utils.before_app_uninstall"
# after_app_uninstall = "btb_cvs_support.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "btb_cvs_support.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

override_doctype_class = {
    "Sales Order": "btb_cvs_support.overrides.sales_order.CustomSalesOrder"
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

doc_events = {
    # Over-qty restrictions (see events/qty_restriction.py)
    "Purchase Receipt": {
        "validate": "btb_cvs_support.events.qty_restriction.validate_purchase_receipt"
    },
    "Sales Invoice": {
        "validate": "btb_cvs_support.events.qty_restriction.validate_sales_invoice"
    },
    "Purchase Invoice": {
        "validate": "btb_cvs_support.events.qty_restriction.validate_purchase_invoice"
    },
    # "Workflow Action": {
    #     "before_save": "btb_cvs_support.events.workflow_action.before_save"
    # },
    # "*":{
    #     "on_submit": "btb_cvs_support.events.workflow_action.before_save",
    #     "validate": "btb_cvs_support.events.workflow_action.before_save",
    #     "on_cancel": "btb_cvs_support.events.workflow_action.before_save",
    #     "before_save": "btb_cvs_support.events.workflow_action.before_save",
    #     "on_update": "btb_cvs_support.events.workflow_action.before_save"
    # },
    "Version": {
        "after_insert": "btb_cvs_support.events.version.after_upsert",
        "on_update": "btb_cvs_support.events.version.after_upsert"
    },
    "Delivery Note": {
        "validate": "btb_cvs_support.events.qty_restriction.validate_delivery_note",
        "after_insert": "btb_cvs_support.events.delivery_note.after_upsert",
        "on_update": "btb_cvs_support.events.delivery_note.after_upsert"
    },
    "Stock Entry": {
        "after_insert": "btb_cvs_support.events.stock_entry.after_upsert",
        "on_update": "btb_cvs_support.events.stock_entry.after_upsert"
    },
    "Quotation Item": {
        "before_save": "btb_cvs_support.events.quotation_item.before_upsert"
    },
    "Item": {
        "validate": "btb_cvs_support.events.item_code.remember_item_code",
        "on_update": "btb_cvs_support.events.item_code.restore_item_code"
    },
    "Quotation": {
        "before_save": "btb_cvs_support.events.onecpq_quote.before_save_quote",
        "on_submit": "btb_cvs_support.events.onecpq_quote.on_submit_quote",
        "on_cancel": "btb_cvs_support.events.onecpq_quote.on_cancel_quote",
        "on_update": "btb_cvs_support.events.quote_line_sequence.on_quote_update"
    },
    "BtbCartItem": {
        "before_save": "btb_cvs_support.events.onecpq_quote.before_save_cart",
        # "on_update": "btb_cvs_support.events.onecpq_quote.proceed_cart_item_link"
        "on_update": "btb_cvs_support.events.quote_line_sequence.on_cart_item_update"
    },
    "BtbCartItemLink": {
        "on_update": "btb_cvs_support.events.quote_line_sequence.on_cart_item_link_change",
        "after_delete": "btb_cvs_support.events.quote_line_sequence.on_cart_item_link_change"
    }
}
# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"btb_cvs_support.tasks.all"
# 	],
# 	"daily": [
# 		"btb_cvs_support.tasks.daily"
# 	],
# 	"hourly": [
# 		"btb_cvs_support.tasks.hourly"
# 	],
# 	"weekly": [
# 		"btb_cvs_support.tasks.weekly"
# 	],
# 	"monthly": [
# 		"btb_cvs_support.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "btb_cvs_support.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "btb_cvs_support.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "btb_cvs_support.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["btb_cvs_support.utils.before_request"]
# after_request = ["btb_cvs_support.utils.after_request"]
# Delivered Items To Be Billed: show non-stock items again (v16 filters them out).
before_request = ["btb_cvs_support.overrides.delivered_items_to_be_billed.apply"]

# Job Events
# ----------
# before_job = ["btb_cvs_support.utils.before_job"]
# Prepared reports run as background jobs, so patch there too.
before_job = ["btb_cvs_support.overrides.delivered_items_to_be_billed.apply"]
# after_job = ["btb_cvs_support.utils.after_job"]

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
# 	"btb_cvs_support.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# FTO cost tables export for OneCPQ Admin only (see api/fto_export.py)
override_whitelisted_methods = {
    "frappe.desk.reportview.export_query": "btb_cvs_support.api.fto_export.export_query",
    "frappe.core.doctype.data_export.exporter.export_data": "btb_cvs_support.api.fto_export.export_data",
    "frappe.core.doctype.data_import.data_import.download_template": "btb_cvs_support.api.fto_export.download_template",
}

# Each site maintains these records itself (they differ per site), so they are neither
# shipped nor exported: a migrate leaves the site's own version untouched.
SITE_OWNED_CLIENT_SCRIPTS = [
    "Sales Order-Client",
    "Order Processing Request-Client",
    "Delivery Note-Client",
]
SITE_OWNED_CUSTOM_FIELDS = [
    "Appraisal Goal-custom_employee_comments",
    "FTOCVSSpring-custom_unique_id",
    "Quotation-custom_onecpq_items",
    "Quotation-custom_cpq_amended",
    "Quotation-custom_apply_discount",
    "Quotation-custom_cart_discount",
    "Quotation-custom_created_from",
    "Quotation-custom_discount",
    "Quotation-custom_list_amount",
    "Quotation-custom_onecpq_total",
    "Quotation-custom_total_discount",
    "Quotation-custom_total_discount_amount",
    "Delivery Note-custom_opr",
    "Delivery Note-custom_sales_order",
    "Delivery Note-custom_total_pcs",
    "Delivery Note-custom_total_sqm",
    "Stock Entry-custom_opr",
    "Stock Entry-custom_sales_order",
]

fixtures = [
    {
        "doctype": "Client Script",
        "filters": [
            ["module","in",["Btb Cvs Support"]],
            ["name","not in",SITE_OWNED_CLIENT_SCRIPTS]
        ]
    },
    {
        "doctype": "Custom Field",
        "filters": [
            ["module","in",["Btb Cvs Support"]],
            ["name","not in",SITE_OWNED_CUSTOM_FIELDS]
        ]
    },
    {
        "doctype": "Property Setter",
        "filters": [
            ["module","in",["Btb Cvs Support"]]
        ]
    }
]

jinja = {
    "methods": [
        "btb_cvs_support.api.opr.get_stock_consumption_data",
        "btb_cvs_support.api.opr.get_delivery_note_data",
        "btb_cvs_support.api.quotation_format.populate_cart_detail"
    ]
}