"""Acoustic Louvers (BUN12): renamed 'Acoustical Louvers' - bundle title, product item, top structure and sub-category.

Sites that ran add_acoustic_louvers before the rename keep 'Acoustic Louvers', because that patch only inserts the
bundle and only creates the item when it is missing. This sets, to the values in records.json:
- the BtbBundle BUN12 label,
- the item name and description of SKU42,
- the label of the top structure STR00008,
- the sub-category calculation (formula and constraint of action tj8t4a3eko: 'Acoustical Louvers'),
- the product family text copied from the bundle title: product_family_description of the BUN12 model rows
  (FTOCVSUnique) and custom_product_family_description of every cost row used by BUN12 (FTOCountryWiseCost, also
  shared rows, rebuilt from their bundles as the row's validate does).
The product option (FTI00421) links item SKU42, so it shows the new item name. Only values that still read the old
text change. Safe to run again.
"""

import json

import frappe

PATCH = "acoustic_louvers_display_name"
RECORDS = ("bundle_specs", "acoustic_louvers", "records.json")
OLD = "Acoustic Louvers"
FIELDS = {
	("BtbBundle", "BUN12"): ["label"],
	("Item", "SKU42"): ["item_name", "description"],
	("BtbStructure", "STR00008"): ["label"],
	("BtbImplementationConstraintAction", "tj8t4a3eko"): ["formula", "constraint"],
}


def execute():
	with open(frappe.get_app_path("btb_cvs_support", *RECORDS)) as f:
		records = json.load(f)["records"]
	changed = 0
	for rec in records:
		fields = FIELDS.get((rec.get("doctype"), rec.get("name")))
		if not fields or not frappe.db.exists(rec["doctype"], rec["name"]):
			continue
		current = frappe.db.get_value(rec["doctype"], rec["name"], fields, as_dict=True)
		for field in fields:
			if current[field] in (OLD, f"'{OLD}'"):
				frappe.db.set_value(rec["doctype"], rec["name"], field, rec["doc"][field], update_modified=False)
				changed += 1
	changed += rename_family_text()
	print(f"[{PATCH}] fields renamed: {changed}")


def rename_family_text():
	label = frappe.db.get_value("BtbBundle", "BUN12", "label")
	if not label or label == OLD:
		return 0
	changed = 0
	for name in frappe.get_all("FTOCVSUnique", {"product_family": "BUN12", "product_family_description": OLD}, pluck="name"):
		frappe.db.set_value("FTOCVSUnique", name, "product_family_description", label, update_modified=False)
		changed += 1
	if not frappe.get_meta("FTOCountryWiseCost").has_field("custom_product_family_description"):
		return changed
	rows = frappe.get_all("FTOCostBundle", {"parenttype": "FTOCountryWiseCost", "bundle": "BUN12"}, pluck="parent")
	for name in set(rows):
		bundles = frappe.get_all("FTOCostBundle", {"parenttype": "FTOCountryWiseCost", "parent": name},
								 pluck="bundle", order_by="idx")
		text = ", ".join(frappe.db.get_value("BtbBundle", b, "label") or b for b in bundles if b)
		if frappe.db.get_value("FTOCountryWiseCost", name, "custom_product_family_description") != text:
			frappe.db.set_value("FTOCountryWiseCost", name, "custom_product_family_description", text,
								update_modified=False)
			changed += 1
	return changed
