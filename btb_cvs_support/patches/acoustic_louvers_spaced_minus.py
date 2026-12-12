"""Acoustic Louvers (BUN12): write subtraction with spaces in the calculation formulas, e.g. (NUMBER(widthY) - 1).

The configurator formula engine ignores a minus written without spaces after a closing bracket: (NUMBER(widthY)-1)
is calculated as NUMBER(widthY), so blade, perforated, top/bottom panel and insulation areas and the multi-section
lengths came out too large. Sites that ran add_acoustic_louvers before this fix keep the old formulas, because that
patch only inserts. This sets formula and constraint of each BUN12 action to the text in records.json, but only where
the current text is the same formula without the spaces. Anything else is left alone. Safe to run again.
"""

import json
import re

import frappe

PATCH = "acoustic_louvers_spaced_minus"
RECORDS = ("bundle_specs", "acoustic_louvers", "records.json")
DOCTYPE = "BtbImplementationConstraintAction"
FIELDS = ("formula", "constraint")


def spaced(text):
	return re.sub(r"\)-(\d)", r") - \1", text or "")


def execute():
	with open(frappe.get_app_path("btb_cvs_support", *RECORDS)) as f:
		records = json.load(f)["records"]
	changed = 0
	for rec in records:
		if rec.get("doctype") != DOCTYPE:
			continue
		current = frappe.db.get_value(DOCTYPE, rec["name"], FIELDS, as_dict=True)
		if not current:
			continue
		for field in FIELDS:
			target = rec["doc"].get(field)
			now = current.get(field)
			if not target or now == target or spaced(now) != target:
				continue
			frappe.db.set_value(DOCTYPE, rec["name"], field, target, update_modified=False)
			changed += 1
	print(f"[{PATCH}] formula fields updated: {changed}")
