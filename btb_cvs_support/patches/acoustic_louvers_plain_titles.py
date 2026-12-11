"""Acoustic Louvers (BUN12): constraint titles without the design question refs (Q8, Q13a, ...) and workbook wording.

Sites that ran add_acoustic_louvers before the titles were cleaned keep the old titles, because that patch only
inserts. This sets each BUN12 constraint title to the one in records.json. Sites that installed the bundle with the
clean titles, or do not have it, change nothing. Safe to run again.
"""

import json

import frappe

PATCH = "acoustic_louvers_plain_titles"
RECORDS = ("bundle_specs", "acoustic_louvers", "records.json")


def execute():
	with open(frappe.get_app_path("btb_cvs_support", *RECORDS)) as f:
		records = json.load(f)["records"]
	changed = 0
	for rec in records:
		if rec.get("doctype") != "BtbImplementationConstraint":
			continue
		title = rec["doc"]["label"]
		current = frappe.db.get_value(rec["doctype"], rec["name"], ["bundle", "label"], as_dict=True)
		if not current or current.bundle != rec["doc"]["bundle"] or current.label == title:
			continue
		frappe.db.set_value(rec["doctype"], rec["name"], "label", title, update_modified=False)
		changed += 1
	print(f"[{PATCH}] constraint titles updated: {changed}")
