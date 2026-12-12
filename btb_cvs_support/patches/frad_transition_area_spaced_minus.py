"""Fire Rated Access Doors: write the '- 50' of the round transition area with spaces.

The configurator formula engine ignores a minus written without spaces after a closing bracket: in
(NUMBER(doorWidthWi)+NUMBER(doorHeightHi)-50) the -50 was dropped, so the door opening perimeter, and with it the
transition area, weight, cost and fitting minutes, came out too large. frad_transition_area (patch 34) wrote it
without spaces. This sets 'NUMBER(doorHeightHi) - 50' in the transitionArea action of rule IMC00007, readable and
compiled alike. onecpq_rule_text.edit_text compares texts ignoring whitespace, so it cannot make this change; the
text is replaced exactly here. Saved quote lines keep their values until they are configured again. Safe to run again.
"""

import frappe

TAG = "frad_transition_area_spaced_minus"
ACTION, RULE, FIELD = "BtbImplementationConstraintAction", "IMC00007", "transitionArea"
OLD, NEW = "NUMBER(doorHeightHi)-50", "NUMBER(doorHeightHi) - 50"
FIELDS = ("constraint", "formula")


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
	current = frappe.db.get_value(ACTION, rows[0], FIELDS, as_dict=True)
	changed = []
	for field in FIELDS:
		text = current.get(field) or ""
		if text.count(OLD) == 1:
			frappe.db.set_value(ACTION, rows[0], field, text.replace(OLD, NEW), update_modified=False)
			changed.append(field)
		elif NEW not in text:
			frappe.throw(f"{TAG}: {ACTION} {rows[0]} {field} has neither '{OLD}' nor '{NEW}':\n  {text}")
	log(f"{FIELD} ({rows[0]}): " + (f"spaced minus set in {', '.join(changed)}" if changed else "already spaced"))
