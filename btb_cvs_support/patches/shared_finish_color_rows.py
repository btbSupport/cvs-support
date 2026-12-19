"""Finish and colour factor cost rows shared by louver bundles (Fixed & Sand Trap Louvers grill Q4, 18 Dec 2026).

The 4 finish rates (FTO00087-90, 'Powder Coated Cost (AXL)' ...) and the 24 colour factors (FTO00091-114,
'RAL 9010 - Pure White Factor (AXL)' ... 'Special RAL Factor (AXL)') were created for Acoustical Louvers (BUN12).
Fixed & Sand Trap Louvers (BUN13) uses the same rates, so the rows become shared: their BOQ Identifier loses
' (AXL)' ('Powder Coated Cost', 'RAL 9010 - Pure White Factor'). Two BUN12 actions name them by text and change with
them: the colour factor lookup (tj8h14q83d, CONCAT(colour,' Factor')) and the readable text of the finish rate
(tj9d4kliei; its compiled formula stores row ids and does not change). Costs do not change.

Each field is set to its value in records.json only where it still holds the value it had before
(shared_finish_color_rows.json); a field changed on the site by hand is reported and left alone. Sites without the
rows change nothing. Safe to run again.
"""

import json
import os

import frappe

PATCH = "shared_finish_color_rows"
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
			# boq_identifier is set only once on the form; the rename is deliberate, so it is written directly
			frappe.db.set_value(doctype, name, field, new[field], update_modified=False)
			changed += 1
	print(f"[{PATCH}] fields updated: {changed}")
