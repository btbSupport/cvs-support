"""Rectangular VCD names and display, from the customer's 30 Nov feedback (decided 2026-12-02).

1. Model names AF -> EAL: the six (E) model options of Model Name (FT81; the same ids on every site) get the
   customer's texts, and so do the six Items (item name and description). Rules only read the '(E)' marker and the
   first word of the model text, which do not change. On cvstest two of the options (FTV360/361) had been
   overwritten by hand with CDW-165-AF (E) texts; they are restored to CDF-165-AF (E).
2. Thickness dropdown order: FT82 (VCD Frame Thickness and Blade Thickness, Round VCD Frame Thickness) is
   numbered 0.60 -> 3.00; it showed 1.60 and 3.00 first.
3. Hidden on the form: Sub Category Code, Blade Type, Blade Thickness for Quote Print (new action HIDEQP_BUN8 in
   the always-on rule 1045). The two actions that showed Blade Thickness for Quote Print for AF blades (rules 1060
   and IMC39317) are switched off.
4. Section Detail no longer lists Sub Category Code and the four max-section fields; Cost lists Angle Cost and
   Welding Cost (the customer's changes on cvstest).

Saved quote lines are not changed. Safe to run again.
"""

import re

import frappe

TAG = "vcd_names_display"
BUNDLE, ROOT_RULE, ACTION = "BUN8", "1045", "BtbImplementationConstraintAction"
OPTION = "BtbFeatureTypeItem"

NAMES = {  # option id: (item code, new text)
	"FTV348": ("CDF-100-AF-M (E)", "CDF-100-AF-M (E) VCD EAL 4 Inch Extruded Frame - Motorized"),
	"FTV349": ("CDF-100-AF-Q (E)", "CDF-100-AF-Q (E) VCD EAL 4 Inch Extruded Frame - Manual"),
	"FTV354": ("CDH-125-AF-M (E)", "CDH-125-AF-M (E) VCD EAL 5 Inch Hat Frame - Motorized"),
	"FTV355": ("CDH-125-AF-Q (E)", "CDH-125-AF-Q (E) VCD EAL 5 Inch Hat Frame - Manual"),
	"FTV360": ("CDF-165-AF-M (E)", "CDF-165-AF-M (E) VCD EAL 6.5 Inch Flanged Frame - Motorized"),
	"FTV361": ("CDF-165-AF-Q (E)", "CDF-165-AF-Q (E) VCD EAL 6.5 Inch Flanged Frame - Manual"),
}
# cvstest hand edit (2026-11-30) that replaced the CDF-165-AF (E) texts
CVSTEST_OVERWRITE = {"FTV360": "CDW-165-AF-M (E) VCD EAL 6.5 Inch Welded Frame - Motorized",
	"FTV361": "CDW-165-AF-Q (E) VCD EAL 6.5 Inch Welded Frame - Manual"}

SORT_FT = "FT82"
HIDE_NAME, HIDE_FIELDS = "HIDEQP_BUN8", ["subCategoryCode", "bladeType", "bladeThicknessForQuotePrint"]
SHOW_OFF = [("1060", "bladeThicknessForQuotePrint"), ("IMC39317", "bladeThicknessForQuotePrint")]
GROUPS = {"Section Detail": ([], ["subCategoryCode", "maxMultiSectionWidth", "maxMultiSectionHeight",
	"maxSingleSectionWidth", "maxSingleSectionHeight"]), "Cost": (["angleCost", "weldingCost"], [])}


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	model_names()
	sort_list()
	hide_fields()
	groups()


def model_names():
	changed = 0
	for oid, (code, text) in NAMES.items():
		have = frappe.db.get_value(OPTION, oid, ["feature_type", "value"], as_dict=True)
		if not have or have.feature_type != "FT81":
			frappe.throw(f"{TAG}: option {oid} is {have}, expected a FT81 Model Name option")
		value = (have.value or "").strip()
		if value != text:
			if not (value.startswith(code + " ") or value == CVSTEST_OVERWRITE.get(oid)):
				frappe.throw(f"{TAG}: option {oid} reads {have.value!r}; expected a {code} model text")
			frappe.db.set_value(OPTION, oid, "value", text, update_modified=False)
			changed += 1
		item = frappe.db.get_value("Item", code, ["item_name", "description"], as_dict=True)
		if not item:
			frappe.throw(f"{TAG}: Item {code} not found")
		if item.item_name != text or (item.description or "") != text:
			frappe.db.set_value("Item", code, {"item_name": text, "description": text}, update_modified=False)
			changed += 1
	log(f"model names: {changed} option/item texts set to EAL" if changed else "model names already EAL")


def sort_list():
	opts = frappe.db.sql(f"select name, value, sequence from `tab{OPTION}` where feature_type=%s", SORT_FT, as_dict=True)
	num = lambda o: float(re.match(r"\s*([\d.]+)", o.value).group(1))
	changed = 0
	for seq, o in enumerate(sorted(opts, key=lambda o: (num(o), o.name)), 1):
		if o.sequence != seq:
			frappe.db.set_value(OPTION, o.name, "sequence", seq, update_modified=False)
			changed += 1
	log(f"{SORT_FT}: {changed} of {len(opts)} options renumbered" if changed else f"{SORT_FT} already in order")


def hide_fields():
	rule = frappe.db.get_value("BtbImplementationConstraint", ROOT_RULE, ["bundle", "formula", "active"], as_dict=True)
	if not rule or rule.bundle != BUNDLE or (rule.formula or "").strip() != "true" or not rule.active:
		frappe.throw(f"{TAG}: rule {ROOT_RULE} is not the always-on rule of {BUNDLE} ({rule})")
	if not frappe.db.exists(ACTION, HIDE_NAME):
		frappe.get_doc({"doctype": ACTION, "implementation_constraint": ROOT_RULE, "type": "Hide Field",
			"impact_fields": ",".join(HIDE_FIELDS), "result": 1, "active": 1, "sequence": 0,
			"description": "Hidden on the form (vcd_names_display, customer feedback 2026-11-30)"}).insert(
			set_name=HIDE_NAME, ignore_permissions=True)
		log(f"{HIDE_NAME} created: {', '.join(HIDE_FIELDS)} hidden")
	for rule_name, field in SHOW_OFF:
		for a in frappe.get_all(ACTION, filters={"implementation_constraint": rule_name, "type": "Show Field",
				"impact_fields": field, "active": 1}, pluck="name"):
			frappe.db.set_value(ACTION, a, "active", 0, update_modified=False)
			log(f"rule {rule_name}: Show Field {field} ({a}) switched off")


def groups():
	for label, (add, remove) in GROUPS.items():
		rows = frappe.get_all("BtbBundleGroup", filters={"bundle": BUNDLE, "label": label}, fields=["name", "features"])
		if len(rows) != 1:
			frappe.throw(f"{TAG}: expected one '{label}' group in {BUNDLE}, found {[r.name for r in rows]}")
		have = [f.strip() for f in (rows[0].features or "").split(",") if f.strip()]
		new = [f for f in have if f not in remove] + [f for f in add if f not in have]
		if new != have:
			frappe.db.set_value("BtbBundleGroup", rows[0].name, "features", ",".join(new), update_modified=False)
			log(f"group {label}: " + ", ".join([f"+{f}" for f in add if f not in have]
				+ [f"-{f}" for f in remove if f in have]))
