"""Fire Rated Access Doors: round transition area from the door size and the duct diameter (customer, 2026-12-02).

The customer confirmed a new formula for the workbook's Round Transition Area (Pricing Model column AH):
  IF(K7="No",0,((((WI+HI-50)*2)+(3.14*DI))/2*(DI+100))/1000000)
i.e. the average of the door opening perimeter (2 x (WI+HI-50)) and the duct circumference (3.14 x DI), times the
transition length DI+100, in sqm. CPQ used ((DI+DI)*2*(DI+250))/1000000 (the old workbook formula). The transitionArea
action of the calculation rule is changed, readable and compiled alike; 'Round Transition = No' still gives 0.
Transition weight, cost and fitting minutes follow from transitionArea. Saved quote lines keep their values until
they are configured again. Safe to run again.
"""

import frappe

from btb_cvs_support.onecpq_rule_text import edit_text

TAG = "frad_transition_area"
ACTION, RULE, FIELD = "BtbImplementationConstraintAction", "IMC00007", "transitionArea"
D, W, H = "NUMBER(ductDiameterDi)", "NUMBER(doorWidthWi)", "NUMBER(doorHeightHi)"
OLD = f"(({D}+{D})*2*({D}+250))/1000000"
NEW = f"(((({W}+{H}-50)*2)+(3.14*{D}))/2*({D}+100))/1000000"


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", "BUN11"):
		log("BUN11 is not on this site: nothing to do")
		return
	rows = frappe.get_all(ACTION, filters={"implementation_constraint": RULE, "type": "Change Value",
		"impact_fields": FIELD}, pluck="name")
	if len(rows) != 1:
		frappe.throw(f"{TAG}: expected one Change Value action for {FIELD} in rule {RULE}, found {rows}")
	changed = edit_text(ACTION, rows[0], [(OLD, NEW)], TAG)
	log(f"{FIELD} ({rows[0]}): " + ("now average perimeter x (DI+100)" if changed
		else "already average perimeter x (DI+100)"))
