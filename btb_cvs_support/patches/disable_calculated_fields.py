"""Configurator: calculated fields become read-only (decided 2026-11-30, Q2/Q3).

Rules (onecpq-bundle-setup skill, references/data-model.md section 6):
- E1 every field in a sub-structure (Factors, Cost, Lookups...) is read-only, hidden or not.
- E2 every main-structure field whose value comes from a formula or rule is read-only, even when it is hidden.
- Defaults the user may override (BUN9 Frame Depth, BUN6 Length (LI)) and inputs a rule only resets to 0
  (W/H/Diameter) stay editable, so they are not in the lists below.

The fields below had no always-on Disable Field on the four sites (counted 2026-11-30); in BUN5 this was the whole
Factors section (FS Model No, Unique Id, Density, Material Cost, Profit, Max Single/Multi Section...). Lock Field,
which most of them had, only keeps a dropdown's selected option; it does not make a field read-only.

Each bundle gets ONE new Disable Field action, under a fixed name, in the rule that already holds its always-on
Disable Field actions (formula 'true'). Rules keep calculating the fields; users can no longer type into them.
A field the site does not have (nrdprdCost exists on UAE only) or that is already disabled by an always-on action
is skipped. Carts are not changed. Safe to run again; to undo, delete the DISABLECALC_<bundle> actions.
"""

import frappe

ACTION = "BtbImplementationConstraintAction"

# bundle: (always-on root rule, fields)
FIELDS = {
	"BUN4": ("713", [
		# E1
		"notes", "actuatorCostLookup", "retainingPlateSize",
		# E2 (always hidden)
		"subCategoryCode", "unique"]),
	"BUN5": ("855", [
		"modelItem", "sqm", "variableBladeMin", "FixedBladeMin", "fuseLink", "profit", "fsModelId", "materialCost",
		"density", "cvsuniqueId", "leakageClass", "maxMultiSectionHeight", "maxMultiSectionWidth",
		"maxMultiSectionDiameter", "maxSingleSectionWidth", "maxSingleSectionHeight", "uniqueFuseLink",
		"countryWiseCost", "bladeDetails", "actuator", "cvsActuatorArea", "fuselinkCountrywiseCost", "modelBladeType",
		"actuatorbrandkey", "modelDescription", "bladeslits", "fuseLinkLookup"]),
	"BUN6": ("923", ["notes", "casingRange", "flangeRange"]),
	"BUN7": ("968", ["mounting", "rating", "modelNum", "cvsuniqueId"]),
	"BUN8": ("1045", [
		# E1 (nrdprdCost: UAE only)
		"notes", "bladeThicknessSelector", "frameThicknessSelector", "angleLength", "angleCost", "weldingCost",
		"fireRatedCost", "angleDetails", "nrdprdCost",
		# E2
		"flowCorrectionFactor", "bladeThicknessForQuotePrint"]),
	"BUN9": ("1097", [
		# E2 (always hidden)
		"subCategoryCode", "bladeTypeLookup", "frameStandoff", "quadrantOption"]),
}


def log(msg):
	print(f"[disable_calculated_fields] {msg}")


def action_name(bundle):
	return f"DISABLECALC_{bundle}"


def execute():
	for bundle, (rule, fields) in FIELDS.items():
		if not frappe.db.exists("BtbBundle", bundle):
			log(f"{bundle}: not on this site, skipped")
			continue
		have = frappe.db.get_value("BtbImplementationConstraint", rule, ["bundle", "formula", "active"], as_dict=True)
		if not have or have.bundle != bundle or (have.formula or "").strip() != "true" or not have.active:
			frappe.throw(f"disable_calculated_fields: rule {rule} is not the always-on rule of {bundle} on this site "
				f"({have}); nothing changed")
		add_fields(bundle, rule, fields)


def add_fields(bundle, rule, fields):
	features = set(frappe.db.sql("""select f.field from `tabBtbFeature` f join `tabBtbStructure` s on s.name=f.structure
		where s.bundle=%s""", bundle, pluck=True))
	disabled = set()
	for row in frappe.db.sql(f"""select a.name, a.impact_fields from `tab{ACTION}` a
			join `tabBtbImplementationConstraint` c on c.name=a.implementation_constraint
			where c.bundle=%s and c.active=1 and trim(c.formula)='true' and a.active=1 and a.type='Disable Field'""",
			bundle, as_dict=True):
		if row.name != action_name(bundle):
			disabled |= {f.strip() for f in (row.impact_fields or "").split(",") if f.strip()}
	missing = [f for f in fields if f not in features]
	wanted = [f for f in fields if f in features and f not in disabled]
	if missing:
		log(f"{bundle}: not on this site, skipped: {', '.join(missing)}")

	name = action_name(bundle)
	if frappe.db.exists(ACTION, name):
		doc = frappe.get_doc(ACTION, name)
		if doc.type != "Disable Field" or doc.implementation_constraint != rule:
			frappe.throw(f"disable_calculated_fields: {name} exists as {doc.type} on rule {doc.implementation_constraint}")
		current = [f.strip() for f in (doc.impact_fields or "").split(",") if f.strip()]
		new = [f for f in wanted if f not in current]
		if not new:
			log(f"{bundle}: {name} already disables {len(current)} fields")
			return
		doc.impact_fields = ",".join(current + new)
		doc.save(ignore_permissions=True)
		log(f"{bundle}: {len(new)} fields added to {name}: {', '.join(new)}")
		return
	if not wanted:
		log(f"{bundle}: every listed field is read-only already")
		return
	seq = frappe.db.sql(f"select coalesce(max(sequence), 0) from `tab{ACTION}` where implementation_constraint=%s",
		rule)[0][0]
	frappe.get_doc({"doctype": ACTION, "active": 1, "result": 1, "type": "Disable Field",
		"implementation_constraint": rule, "impact_fields": ",".join(wanted), "sequence": seq + 1,
		"description": "Calculated fields are read-only (disable_calculated_fields, 2026-11-30)"}).insert(
		set_name=name, ignore_permissions=True)
	log(f"{bundle}: {name} created, {len(wanted)} fields read-only: {', '.join(wanted)}")
