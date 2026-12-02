"""Silencer: the 'if different from standard' fields start at the standard value (decided 2026-12-02, workbook
audit N3 / the Silencer workbook's Comments sheet).

Casing Thickness, Perf Thickness and Flange / Angle Size (if different from standard) were empty, listed every
option and only showed an error when a lower one was picked. Now, on all sites:
- each field is set to the model's standard (lookup) value when it is empty or lower than that value:
  casing = casing_thickness of the casing unique, perf = 0.60 (the calculation's minimum), flange / angle =
  flange_size or angle_size of the flange/angle unique (depending on Flange or Angle). Models whose standard
  angle is 25 mm (no 25 option in the list) get no default, as today, so their price does not change;
- options below the standard value are hidden (one rule per option; shown again when the standard is lower).
The labels already read '... (if different from standard)'. The existing errors stay as a safety net. The
calculation already uses max(standard, selected), so prices do not change. Saved quote lines are not changed.

New rules and actions get fixed names (SILTHK_*). Safe to run again: an existing rule with the same text is left
alone; one with a different text stops the patch.
"""

import frappe

from btb_cvs_support.onecpq_rule_text import OptionIndex, compile_expr

TAG = "silencer_thickness_defaults"
BUNDLE, RULE, ACTION = "BUN6", "BtbImplementationConstraint", "BtbImplementationConstraintAction"
SEQUENCE = 13  # after 'Cost Calculation' (925, sequence 12), which sets the casing and flange/angle uniques

CASING = "CFLOAT(OBJECTATTRIBUTEF(casingUnique,'casing_thickness'))"
FLANGE = ("IIF(CONTAINS(optionFlangeangle,'$[Angle]'),CFLOAT(OBJECTATTRIBUTEF(flangeangleUnique,'angle_size')),"
	"CFLOAT(OBJECTATTRIBUTEF(flangeangleUnique,'flange_size')))")

# (rule name, label, condition, [(action suffix, type, field, value expr or option texts, result)])
RULES = [
	("SILTHK_CASING", "Casing thickness starts at the standard value",
		f"(COUNT(casingUnique) > 0) && ((COUNT(customCasingThickness) == 0) || "
		f"(CFLOAT(SELECTEDVALUE(customCasingThickness)) < {CASING}))",
		[("A", "Include Value", "customCasingThickness", f"EVALUATE('return Number(input.arg1).toFixed(2);', {CASING})", 1)]),
	("SILTHK_PERF", "Perf thickness starts at 0.60",
		"(COUNT(perfSheetThickness) == 0)",
		[("A", "Include", "perfSheetThickness", ["0.60"], 1)]),
	("SILTHK_FLANGE", "Flange / angle size starts at the standard value",
		f"(COUNT(flangeangleUnique) > 0) && (COUNT(optionFlangeangle) > 0) && "
		f"EVALUATE('return [20,30,40,50,60].indexOf(Math.round(Number(input.arg1))) != -1;', {FLANGE}) && "
		f"((COUNT(customFlangeAngleSize) == 0) || (CFLOAT(SELECTEDVALUE(customFlangeAngleSize)) < {FLANGE}))",
		[("A", "Include Value", "customFlangeAngleSize",
			f"EVALUATE('return String(Math.round(Number(input.arg1)));', {FLANGE})", 1)]),
]
HIDE = [  # (field, option texts, standard expr, unique field)
	("customCasingThickness", ["0.80", "1.00", "1.20", "1.50"], CASING, "casingUnique"),
	("customFlangeAngleSize", ["20", "30", "40", "50", "60"], FLANGE, "flangeangleUnique"),
]
for _field, _texts, _std, _uniq in HIDE:
	for _t in _texts:
		RULES.append((f"SILTHK_{'CASING' if _uniq == 'casingUnique' else 'FLANGE'}_{_t.replace('.', '')}",
			f"Hide {_field} {_t} below the standard value",
			f"(COUNT({_uniq}) > 0) && ({_std} > {float(_t)})",
			[("H", "Hide Value", _field, [_t], 1), ("S", "Show Value", _field, [_t], 0)]))


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	index = OptionIndex(BUNDLE)
	created = 0
	for name, label, cond, actions in RULES:
		created += ensure_rule(index, name, label, cond, actions)
	log(f"{created} rules created" if created else "rules already in place")


def compiled(expr, index):
	out = compile_expr(expr, index)
	if "$[undefined]" in out:
		frappe.throw(f"{TAG}: could not resolve the options in {expr!r} on this site")
	return out


def option_ids(index, field, texts):
	ids = [index.resolve(field, t) for t in texts]
	if "undefined" in ids:
		frappe.throw(f"{TAG}: {field} has no single option for one of {texts} on this site")
	return ",".join(ids)


def ensure_rule(index, name, label, cond, actions):
	formula = compiled(cond, index)
	have = frappe.db.get_value(RULE, name, ["bundle", "formula"], as_dict=True)
	if have:
		if have.bundle != BUNDLE or "".join((have.formula or "").split()) != "".join(formula.split()):
			frappe.throw(f"{TAG}: rule {name} exists with different content; nothing changed")
		return 0
	frappe.get_doc({"doctype": RULE, "bundle": BUNDLE, "label": label, "active": 1, "result": 1,
		"sequence": SEQUENCE, "constraint": cond, "formula": formula}).insert(set_name=name, ignore_permissions=True)
	for seq, (suffix, typ, field, value, result) in enumerate(actions, 1):
		row = {"doctype": ACTION, "implementation_constraint": name, "type": typ, "impact_fields": field,
			"result": result, "active": 1, "sequence": seq}
		if isinstance(value, list):
			row["impact_options"] = row["old_impact_options"] = option_ids(index, field, value)
		else:
			row["constraint"], row["formula"] = value, compiled(value, index)
		frappe.get_doc(row).insert(set_name=f"{name}_{suffix}", ignore_permissions=True)
	return 1
