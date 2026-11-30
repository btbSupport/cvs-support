"""Access Doors BOQ: the gasket line is measured off the gasket length, not the safety wire (decided 2026-11-30).

The AD rule '{gasket} Gasket' (Neoprene / Polyurethane Gasket) was seeded with the quantity safetyWire x cartQty,
copied from boq_format.JSON. Safety Wire is 0 on almost every door (1,784 of 1,811 AD carts on Qatar), so the
gasket line came out as 0 and was left off the BOQ. Its quantity is now frameGasket x cartQty: frameGasket is the
door perimeter in metres, the same length the AD cost formula prices the gasket with (gasket cost rows are per m).

The BOQ is built from the carts each time it is printed, so any AD quote or OPR printed after this shows the gasket;
saved BOQ PDFs stay as they were until they are printed again. Sites seeded after this change get the new quantity
from seed_ad_boq_rules. A rule whose quantity is neither the old nor the new one was edited by hand: it is left
and reported. Safe to run again.
"""

import json

import frappe

IDENTIFIER = "{gasket} Gasket"
OLD = {"logic": "SUM", "aggregate": [{"logic": "MUL", "fields": ["safetyWire", "cartQty"]}]}
NEW = {"logic": "SUM", "aggregate": [{"logic": "MUL", "fields": ["frameGasket", "cartQty"]}]}


def log(msg):
	print(f"[fix_ad_gasket_boq_qty] {msg}")


def execute():
	if not frappe.db.table_exists("BOQ Rule"):
		log("no BOQ Rule table on this site: nothing to do")
		return
	from btb_cvs_support.patches.seed_ad_boq_rules import GASKET_NOTES

	rules = frappe.get_all("BOQ Rule", filters={"product_family": "AD", "identifier_template": IDENTIFIER},
		fields=["name", "aggregate"])
	if not rules:
		log("no AD gasket BOQ rule on this site: nothing to do")
		return
	for r in rules:
		have = json.loads(r.aggregate or "{}")
		if have == NEW:
			log(f"{r.name} already measures the gasket by frameGasket")
		elif have == OLD:
			frappe.db.set_value("BOQ Rule", r.name, {"aggregate": json.dumps(NEW), "notes": GASKET_NOTES})
			log(f"{r.name}: gasket quantity changed from safetyWire x cartQty to frameGasket x cartQty")
		else:
			log(f"{r.name} has another quantity, left as it is: {r.aggregate}")
