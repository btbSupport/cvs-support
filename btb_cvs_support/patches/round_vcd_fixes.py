"""Round VCD fixes (decided 2026-12-01/02: workbook audit D10, D4 answered by the 30 Nov feedback).

1. Product description shows the frame depth like the workbook: 'D:250 L:150 RD - Round Seal Stop Damper ...'
   (before: 'D:250 RD - ...').
2. Frame depth for Balancing (ED) and Seal Stop (RD) dampers: 150-250 mm, as the workbook. Before it was 150 mm up
   to the diameter, so dampers below 150 mm diameter could never be valid (feedback: QTN-26-1696 line 4, D100 L150).
   The error text says 'between 150 and 250' on every site (Qatar said 100).

Saved quote lines keep their values; one deeper than 250 mm shows the error when it is opened again.
Safe to run again.
"""

import frappe

from btb_cvs_support.onecpq_rule_text import edit_text

TAG = "round_vcd_fixes"
BUNDLE, ACTION, RULE = "BUN9", "BtbImplementationConstraintAction", "BtbImplementationConstraint"

DESCRIPTION = [  # both branches (motorized and quadrant)
	("CONCAT('D:',NUMBER(diameter),' ',SELECTEDVALUE(modelNoDescription),' ',SELECTEDVALUE(actuatorBrand)",
	 "CONCAT('D:',NUMBER(diameter),' L:',NUMBER(frameDepth),' ',SELECTEDVALUE(modelNoDescription),' ',SELECTEDVALUE(actuatorBrand)"),
	("CONCAT('D:',NUMBER(diameter),' ',SELECTEDVALUE(modelNoDescription)))",
	 "CONCAT('D:',NUMBER(diameter),' L:',NUMBER(frameDepth),' ',SELECTEDVALUE(modelNoDescription)))"),
]
DEPTH_RULE = "1105"
DEPTH = [("(NUMBER(frameDepth) > NUMBER(diameter))", "(NUMBER(frameDepth) > 250)")]
MESSAGE_NEW = "'Frame Depth not in the limit between 150 and 250'"
MESSAGE_OLD = ["'Frame Depth not in the limit between 150 and diameter'",
	"'Frame Depth not in the limit between 100 and diameter'"]


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	desc = frappe.db.sql(f"""select a.name from `tab{ACTION}` a join `tab{RULE}` c on c.name=a.implementation_constraint
		where c.bundle=%s and a.type='Change Value' and a.impact_fields='productDescription'""", BUNDLE, pluck=True)
	if len(desc) != 1:
		frappe.throw(f"{TAG}: expected one productDescription action in {BUNDLE}, found {desc}")
	log("description: " + ("frame depth added" if edit_text(ACTION, desc[0], DESCRIPTION, TAG) else "already shows L:"))

	if frappe.db.get_value(RULE, DEPTH_RULE, "bundle") != BUNDLE:
		frappe.throw(f"{TAG}: rule {DEPTH_RULE} is not a {BUNDLE} rule on this site")
	log("frame depth: " + ("150-250 mm" if edit_text(RULE, DEPTH_RULE, DEPTH, TAG) else "already 150-250 mm"))
	errors = frappe.get_all(ACTION, filters={"implementation_constraint": DEPTH_RULE, "type": "Show Error"},
		fields=["name", "constraint"])
	if len(errors) != 1:
		frappe.throw(f"{TAG}: expected one Show Error action in rule {DEPTH_RULE}, found {[e.name for e in errors]}")
	text = (errors[0].constraint or "").strip()
	if text == MESSAGE_NEW:
		log("message already says 150 and 250")
		return
	old = next((o for o in MESSAGE_OLD if text == o), None)
	if old is None:
		frappe.throw(f"{TAG}: rule {DEPTH_RULE} error text is {text!r}")
	edit_text(ACTION, errors[0].name, [(old, MESSAGE_NEW)], TAG)
	log(f"message: {old} -> {MESSAGE_NEW}")
