"""Access Doors: default Duct Opening Undersize 'W-25mm, H-25mm' (decided 2026-12-01, workbook audit AD Q2).

The Access Doors R7 workbook defaults Duct Opening Undersize to 25 mm. Qatar's defaults rule (1121, the Include
action that sets material, door depth, gasket, finish, insulation and safety wire) also sets it; UAE, KSA and
Egypt leave it empty. The option ids differ per site, so the option is looked up by its text and added to the
Include action. Saved quote lines are not changed. Safe to run again.
"""

import frappe

from btb_cvs_support.onecpq_rule_text import OptionIndex

TAG = "ad_duct_opening_default"
BUNDLE, RULE, FIELD, TEXT = "BUN10", "1121", "ductOpeningUndersize", "W-25mm, H-25mm"
ACTION = "BtbImplementationConstraintAction"


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	index = OptionIndex(BUNDLE)
	option = index.resolve(FIELD, TEXT)
	if option == "undefined":
		frappe.throw(f"{TAG}: {FIELD} has no single option '{TEXT}' on this site")
	rows = [a for a in frappe.get_all(ACTION, filters={"implementation_constraint": RULE, "type": "Include"},
		fields=["name", "impact_fields", "impact_options"]) if FIELD in (a.impact_fields or "").split(",")]
	if len(rows) != 1:
		frappe.throw(f"{TAG}: expected one Include action for {FIELD} in rule {RULE}, found {[r.name for r in rows]}")
	a = rows[0]
	opts = [o.strip() for o in (a.impact_options or "").split(",") if o.strip()]
	field_opts = {oid for ft in index.field_fts.get(FIELD, []) for oid, _t in index.opts.get(ft, [])}
	other = [o for o in opts if o in field_opts and o != option]
	if other:
		frappe.throw(f"{TAG}: action {a.name} already sets {FIELD} to {other}")
	if option in opts:
		log(f"rule {RULE}: {FIELD} already defaults to '{TEXT}'")
		return
	frappe.db.set_value(ACTION, a.name, "impact_options", ",".join(opts + [option]), update_modified=False)
	log(f"rule {RULE} ({a.name}): {FIELD} now defaults to '{TEXT}' ({option})")
