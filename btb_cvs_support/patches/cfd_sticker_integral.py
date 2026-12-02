"""Curtain Fire Dampers, from the customer's 30 Nov feedback (decided 2026-12-02).

1. Sticker cost: read from the cost row 'UL Sticker (AED/Pc), CVS Labels, etc' (FTOCountryWiseCost279; UAE 8,
   Qatar 10, KSA 10, Egypt 145) instead of the fixed 7.
2. Integral sleeve models: 'External Sleeve Required' is set to No (and stays hidden). Before, rule 995 only reset
   it, which did not clear a 'Yes' carried over from an optional-sleeve model (the field is in Lock Field), so
   the sleeve-thickness error showed. The sleeve-thickness error (rule 998) no longer fires for Integral models.

Saved quote lines keep their prices until configured again. Safe to run again.
"""

import frappe

from btb_cvs_support.onecpq_rule_text import OptionIndex, compile_expr, edit_text

TAG = "cfd_sticker_integral"
BUNDLE, ACTION, RULE = "BUN7", "BtbImplementationConstraintAction", "BtbImplementationConstraint"

STICKER_OLD = "IIF((COUNT(modelDescription) > 0),7,0)"
STICKER_NEW = ("IIF((COUNT(modelDescription) > 0),CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,"
	"'$[UL Sticker (AED/Pc), CVS Labels, etc]','cost')),0)")
INTEGRAL_RULE, ERROR_RULE = "995", "998"
ERROR_OLD = "(CONTAINS(sleeveRequired,'$[Yes]')) && (COUNT(sectionSleeveThickness) == 0)"
ERROR_NEW = ("(CONTAINS(sleeveRequired,'$[Yes]')) && (COUNT(sectionSleeveThickness) == 0) "
	"&& NOT(CONTAINS(sleeveType,'$[Integral]'))")


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	index = OptionIndex(BUNDLE)
	sticker(index)
	integral(index)


def both(doctype, name, old, new, index):
	"""Edit readable and compiled text; the compiled side gets the option ids of this site."""
	new_formula = compile_expr(new, index)
	if "$[undefined]" in new_formula:
		frappe.throw(f"{TAG}: could not resolve the options in {new!r} on this site")
	a = edit_text(doctype, name, [(old, new)], TAG, fields=("constraint",))
	b = edit_text(doctype, name, [(compile_expr(old, index), new_formula)], TAG, fields=("formula",))
	return a or b


def sticker(index):
	rows = frappe.db.sql(f"""select a.name from `tab{ACTION}` a join `tab{RULE}` c on c.name=a.implementation_constraint
		where c.bundle=%s and a.type='Change Value' and a.impact_fields='stickerCost'""", BUNDLE, pluck=True)
	if len(rows) != 1:
		frappe.throw(f"{TAG}: expected one stickerCost action in {BUNDLE}, found {rows}")
	log("sticker cost: " + ("now read from the UL Sticker cost row" if both(ACTION, rows[0], STICKER_OLD,
		STICKER_NEW, index) else "already reads the cost row"))


def integral(index):
	for rule in (INTEGRAL_RULE, ERROR_RULE):
		if frappe.db.get_value(RULE, rule, "bundle") != BUNDLE:
			frappe.throw(f"{TAG}: rule {rule} is not a {BUNDLE} rule on this site")
	no = index.resolve("sleeveRequired", "No")
	if no == "undefined":
		frappe.throw(f"{TAG}: sleeveRequired has no single option 'No'")
	acts = frappe.get_all(ACTION, filters={"implementation_constraint": INTEGRAL_RULE, "impact_fields": "sleeveRequired",
		"result": 1, "type": ["in", ["Reset Field", "Include"]]}, fields=["name", "type", "impact_options"])
	if len(acts) != 1:
		frappe.throw(f"{TAG}: expected one Reset Field/Include action for sleeveRequired in rule {INTEGRAL_RULE}, "
			f"found {acts}")
	a = acts[0]
	if a.type == "Include" and (a.impact_options or "") == no:
		log("integral: External Sleeve Required already set to No")
	elif a.type == "Reset Field":
		frappe.db.set_value(ACTION, a.name, {"type": "Include", "impact_options": no}, update_modified=False)
		log(f"integral: action {a.name} now sets External Sleeve Required to No ({no}) instead of resetting it")
	else:
		frappe.throw(f"{TAG}: action {a.name} is an Include of {a.impact_options!r}, expected {no}")
	log("sleeve thickness error: " + ("skipped for Integral" if both(RULE, ERROR_RULE, ERROR_OLD, ERROR_NEW, index)
		else "already skipped for Integral"))
