"""Configurator: two Rectangular VCD dropdowns get Lock Field (decided 2026-11-30, Q6).

Every editable main-structure dropdown keeps its selected option through the bundle's always-on Lock Field action
(onecpq-bundle-setup skill, references/data-model.md section 6, rule E5). On the four sites two BUN8 dropdowns
had none: Bend Type and SMF/Angle Size. They get a Lock Field action of their own, under a fixed name, in BUN8's
always-on rule 1045.

Deliberately NOT locked (E7/E8): number and text inputs (W/H/D, Tag Ref, Notes...), so a wrong entry can still
be cleared, and the Silencer 'if different from standard' overrides, so users can go back to standard.
Lock Field does not make a field read-only. Carts are not changed. Safe to run again.
"""

import frappe

ACTION = "BtbImplementationConstraintAction"
BUNDLE, RULE, NAME = "BUN8", "1045", "LOCKROOT_BUN8"
FIELDS = ["bendType", "smfAngleSize"]


def log(msg):
	print(f"[lock_root_fields] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	have = frappe.db.get_value("BtbImplementationConstraint", RULE, ["bundle", "formula", "active"], as_dict=True)
	if not have or have.bundle != BUNDLE or (have.formula or "").strip() != "true" or not have.active:
		frappe.throw(f"lock_root_fields: rule {RULE} is not the always-on rule of {BUNDLE} on this site ({have})")
	features = set(frappe.db.sql("""select f.field from `tabBtbFeature` f join `tabBtbStructure` s on s.name=f.structure
		where s.bundle=%s""", BUNDLE, pluck=True))
	missing = [f for f in FIELDS if f not in features]
	if missing:
		frappe.throw(f"lock_root_fields: {BUNDLE} has no field {', '.join(missing)} on this site")

	if frappe.db.exists(ACTION, NAME):
		doc = frappe.get_doc(ACTION, NAME)
		current = [f.strip() for f in (doc.impact_fields or "").split(",") if f.strip()]
		if doc.type != "Lock Field" or doc.implementation_constraint != RULE:
			frappe.throw(f"lock_root_fields: {NAME} exists as {doc.type} on rule {doc.implementation_constraint}")
		new = [f for f in FIELDS if f not in current]
		if not new:
			log(f"{NAME} already locks {', '.join(current)}")
			return
		doc.impact_fields = ",".join(current + new)
		doc.save(ignore_permissions=True)
		log(f"{NAME}: added {', '.join(new)}")
		return
	seq = frappe.db.sql(f"select coalesce(max(sequence), 0) from `tab{ACTION}` where implementation_constraint=%s",
		RULE)[0][0]
	frappe.get_doc({"doctype": ACTION, "active": 1, "result": 1, "type": "Lock Field",
		"implementation_constraint": RULE, "impact_fields": ",".join(FIELDS), "sequence": seq + 1,
		"description": "Main-structure dropdowns keep their option (lock_root_fields, 2026-11-30)"}).insert(
		set_name=NAME, ignore_permissions=True)
	log(f"{NAME} created: {', '.join(FIELDS)} locked")
