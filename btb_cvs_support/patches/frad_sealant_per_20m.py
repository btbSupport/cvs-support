"""Fire Rated Access Doors: one sealant tube per 20 m of frame gasket (decided 2026-12-02, workbook audit FRAD R1).

The FRAD workbook (Fire Rated Access Doors Costing_R2, new version) changed the Fire Rated Sealant quantity from
gasket length / 12 to gasket length / 20 (Pricing Model column AQ). CPQ still divided by 12 on every site; the
customer had changed it by hand on cvstest only. The sealantQty action of the calculation rule is set to /20,
readable and compiled alike; the sealant cost and the BOQ line follow from sealantQty. Saved quote lines keep
their values until they are configured again. Safe to run again.
"""

import frappe

from btb_cvs_support.onecpq_rule_text import edit_text

TAG = "frad_sealant_per_20m"
ACTION, BUNDLE, RULE, FIELD = "BtbImplementationConstraintAction", "BUN11", "IMC00007", "sealantQty"
OLD, NEW = "NUMBER(frameGasket)/12", "NUMBER(frameGasket)/20"


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	rows = frappe.get_all(ACTION, filters={"implementation_constraint": RULE, "type": "Change Value",
		"impact_fields": FIELD}, pluck="name")
	if len(rows) != 1:
		frappe.throw(f"{TAG}: expected one Change Value action for {FIELD} in rule {RULE}, found {rows}")
	changed = edit_text(ACTION, rows[0], [(OLD, NEW)], TAG)
	log(f"{FIELD} ({rows[0]}): " + ("now frame gasket / 20" if changed else "already frame gasket / 20"))
