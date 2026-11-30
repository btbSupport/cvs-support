"""FRAD gets its own four fabrication/wastage cost rows instead of sharing Access Doors' (decided 2026-11-30, Q4).

FRAD (BUN11) reused four Access Doors rows (decision F2, 2026-11-23). The customer wants them bundle-specific,
with the FRAD workbook values (the same for UAE, Qatar, KSA and Egypt):

  shared row (stays AD only)   new FRAD row   BOQ identifier                                  cost
  FTOCountryWiseCost537 (15)   FTO00043       FRAD Min Door Fabrication Minutes                15
  FTOCountryWiseCost539 (35)   FTO00044       FRAD SS Door Fabrication Minutes (per sqm)       55
  FTOCountryWiseCost541 (5)    FTO00045       FRAD Fixed Frame Fabrication Minutes              5
  FTOCountryWiseCost560 (0.1)  FTO00046       FRAD Door Wastage                               0.10

Item code, product name, category, unit and cost type are copied from the shared row (names stay the workbook
description, decision F4); the identifier gets the 'FRAD ' prefix like FRAD's other own rows (FRAD Profit...).

FRAD's cost options FTI00046-FTI00049 are pointed at the new rows, so the compiled rules (which store the option
ids) are unchanged and now read the new rows; the readable rule text is renamed to the new identifiers. BUN11 is
removed from the four shared rows' Bundles; their costs are not touched, so Access Doors prices do not change.
SS FRAD doors price higher afterwards (55 instead of 35 minutes per sqm); existing FRAD carts keep their stored
prices until they are configured again.

The rows are created here and not in bundle_specs records.json: fto_boq_identifiers (which runs after
add_fire_rated_access_doors) requires every site to hold exactly its listed rows, so this patch runs after it.
Safe to run again; a site whose records differ from the plan stops the patch before anything is kept.
"""

import frappe

COST, OPTION, ACTION, RULE = "FTOCountryWiseCost", "BtbFeatureTypeItem", "BtbImplementationConstraintAction", \
	"BtbImplementationConstraint"
BUNDLE, COST_TYPE = "BUN11", "FTY00012"

# shared row, new row, option, cost per country
ROWS = [
	("FTOCountryWiseCost537", "FTO00043", "FTI00046", {"UAE": 15, "Qatar": 15, "KSA": 15, "Egypt": 15}),
	("FTOCountryWiseCost539", "FTO00044", "FTI00047", {"UAE": 55, "Qatar": 55, "KSA": 55, "Egypt": 55}),
	("FTOCountryWiseCost541", "FTO00045", "FTI00048", {"UAE": 5, "Qatar": 5, "KSA": 5, "Egypt": 5}),
	("FTOCountryWiseCost560", "FTO00046", "FTI00049", {"UAE": 0.1, "Qatar": 0.1, "KSA": 0.1, "Egypt": 0.1}),
]
COPY = ("item_code", "product_name", "category", "unit", "custom_cost_type")


def log(msg):
	print(f"[frad_bundle_specific_costs] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log("FRAD is not on this site yet: nothing to do")
		return
	from btb_cvs_support.patches.add_fire_rated_access_doors import site_country

	country = site_country()
	renames = {}
	for shared, row, option, costs in ROWS:
		old_ident = frappe.db.get_value(COST, shared, "boq_identifier")
		if not old_ident:
			frappe.throw(f"frad_bundle_specific_costs: shared row {shared} is missing or has no BOQ identifier")
		ident = f"FRAD {old_ident}"
		renames[old_ident] = ident
		create_row(shared, row, ident, costs[country])
		point_option(option, shared, row)
		drop_bundle(shared)
	rename_rule_text(renames)


def create_row(shared, row, ident, cost):
	if frappe.db.exists(COST, row):
		have = frappe.db.get_value(COST, row, "boq_identifier")
		if have != ident:
			frappe.throw(f"frad_bundle_specific_costs: {row} exists with BOQ identifier {have!r}, expected {ident!r}")
		log(f"{row} {ident!r} exists already")
		return
	clash = frappe.db.get_value(COST, {"boq_identifier": ident})
	if clash:
		frappe.throw(f"frad_bundle_specific_costs: BOQ identifier {ident!r} is already used by {clash}")
	src = frappe.db.get_value(COST, shared, COPY, as_dict=True)
	doc = frappe.get_doc(dict(src, doctype=COST, boq_identifier=ident, cost=cost, bundles=[{"bundle": BUNDLE}]))
	doc.insert(set_name=row, ignore_permissions=True)
	log(f"{row} created: {ident!r} = {cost:g} {src.unit}")


def point_option(option, shared, row):
	have = frappe.db.get_value(OPTION, option, ["feature_type", "object"], as_dict=True)
	if not have or have.feature_type != COST_TYPE or have.object not in (shared, row):
		frappe.throw(f"frad_bundle_specific_costs: option {option} is {have}, expected {COST_TYPE} on {shared} or {row}")
	if have.object == shared:
		frappe.db.set_value(OPTION, option, "object", row)
		log(f"FRAD cost option {option} now reads {row} (was {shared})")


def drop_bundle(shared):
	doc = frappe.get_doc(COST, shared)
	keep = [b for b in doc.bundles if b.bundle != BUNDLE]
	if len(keep) == len(doc.bundles):
		return
	doc.set("bundles", keep)
	doc.save(ignore_permissions=True)
	log(f"{shared}: {BUNDLE} removed from its bundles (now {', '.join(b.bundle for b in keep) or 'none'})")


def rename_rule_text(renames):
	"""Readable rule text names cost options by identifier ('$[Door Wastage]'); the compiled formula keeps the ids."""
	changed = 0
	actions = frappe.db.sql(f"""select a.name, a.constraint from `tab{ACTION}` a
		join `tab{RULE}` c on c.name = a.implementation_constraint where c.bundle = %s""", BUNDLE, as_dict=True)
	rules = frappe.db.sql(f"select name, `constraint` from `tab{RULE}` where bundle = %s", BUNDLE, as_dict=True)
	for doctype, rows in ((ACTION, actions), (RULE, rules)):
		for r in rows:
			text = new = r.constraint or ""
			for old, ident in renames.items():
				new = new.replace(f"'$[{old}]'", f"'$[{ident}]'")
			if new != text:
				frappe.db.set_value(doctype, r.name, "constraint", new, update_modified=False)
				changed += 1
	log(f"readable text of {changed} FRAD rules/actions now names the FRAD rows" if changed
		else "readable rule text names the FRAD rows already")
