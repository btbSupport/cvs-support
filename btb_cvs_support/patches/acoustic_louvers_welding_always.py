"""Acoustic Louvers (BUN12): welding cost on every line, whatever the Construction Type, as the customer workbook.

The bundle was first built to charge welding only when Construction Type = Welded (Standard = 0). Decided 2026-12-12
to match the workbook: weldingCost = sections x (4 x frame depth + hype x blades) / 1000 x the AL/SS/GI welding rate,
always. Sites that ran add_acoustic_louvers before keep the old formula, because that patch only inserts. This sets
formula and constraint of the BUN12 weldingCost action to the text in records.json, but only where the current text
is that formula wrapped in IIF(CONTAINS(constructionType,...),...,0). Anything else is left alone. Saved quote lines
keep their values until they are configured again. Safe to run again.
"""

import json
import re

import frappe

PATCH = "acoustic_louvers_welding_always"
RECORDS = ("bundle_specs", "acoustic_louvers", "records.json")
DOCTYPE = "BtbImplementationConstraintAction"
FIELDS = ("formula", "constraint")
WRAPPED = re.compile(r"^IIF\(CONTAINS\(constructionType,'\$\[[^\]]+\]'\),(.*),0\)$", re.S)


def execute():
	with open(frappe.get_app_path("btb_cvs_support", *RECORDS)) as f:
		records = json.load(f)["records"]
	changed = 0
	for rec in records:
		if rec.get("doctype") != DOCTYPE or rec["doc"].get("impact_fields") != "weldingCost":
			continue
		current = frappe.db.get_value(DOCTYPE, rec["name"], FIELDS, as_dict=True)
		if not current:
			continue
		for field in FIELDS:
			target = rec["doc"].get(field)
			match = WRAPPED.match(current.get(field) or "")
			if not target or not match or match.group(1) != target:
				continue
			frappe.db.set_value(DOCTYPE, rec["name"], field, target, update_modified=False)
			changed += 1
	print(f"[{PATCH}] formula fields updated: {changed}")
