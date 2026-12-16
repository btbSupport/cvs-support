"""Acoustical Louvers (BUN12), customer feedback 16 Dec 2026:
- finish option 'Powder Coating' reads 'Powder Coated' (FTI00144), and its cost row FTO00087 is 'Powder Coated Cost'
  with identifier 'Powder Coated Cost (AXL)' (item code unchanged). Prices pick the option and the row by record name,
  so they do not change.
- the description prints the colour as selected ('RAL 9010 - Pure White'), not only the RAL code (tjarm0h7su).

Each field is set to its value in records.json only where it still holds the value it had before
(acoustic_louvers_powder_coated.json); a field changed on the site by hand is reported and left alone. Sites without the
bundle change nothing. Safe to run again.
"""

import json
import os

import frappe

PATCH = "acoustic_louvers_powder_coated"
RECORDS = ("bundle_specs", "acoustic_louvers", "records.json")


def execute():
	with open(os.path.join(os.path.dirname(__file__), f"{PATCH}.json")) as f:
		before = json.load(f)
	with open(frappe.get_app_path("btb_cvs_support", *RECORDS)) as f:
		records = {(r.get("doctype"), r.get("name")): r for r in json.load(f)["records"]}
	changed = 0
	for key, fields in before.items():
		doctype, name = key.split("|")
		if not frappe.db.exists(doctype, name):
			continue
		new = records[(doctype, name)]["doc"]
		current = frappe.db.get_value(doctype, name, list(fields), as_dict=True)
		for field, old in fields.items():
			if current[field] == new[field]:
				continue
			if current[field] != old:
				print(f"[{PATCH}] {doctype} {name}.{field} was changed on this site - left as is")
				continue
			frappe.db.set_value(doctype, name, field, new[field], update_modified=False)
			changed += 1
	print(f"[{PATCH}] fields updated: {changed}")
