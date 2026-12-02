"""Fire & Smoke: round to 6 decimals before rounding up (decided 2026-12-02, workbook audit F&S S1).

The customer's remark 'CPQ is giving 8 actuators instead of 6' (QTN-25-0597 line 2): for a 3214 x 2360 damper
with jack shafting the remaining width is 642.8 mm, which the browser stores as 642.8000000000002; divided by
642.8 that is 1.0000000000000004, and Math.ceil makes it 2 sections instead of 1, so 2 actuators too many. Excel
gets 1.

Every Math.ceil(x) in the F&S (BUN5) rule actions becomes Math.ceil(Math.round((x)*1000000)/1000000), readable
and compiled alike: a value within a millionth of a whole number counts as that number, anything else rounds up
as before. 10 actions, 21 round-ups, the same on all sites. Saved quote lines keep their values until they are
configured again. Safe to run again.
"""

import frappe

TAG = "fsd_ceil_rounding"
ACTION, BUNDLE = "BtbImplementationConstraintAction", "BUN5"
CALL = "Math.ceil("
WRAP_OPEN, WRAP_CLOSE = "Math.round((", ")*1000000)/1000000"
EXPECTED = {  # action: (field, round-ups); identical on all four sites (2 Dec 2026)
	"4158": ("heightForBladeTableLookup", 1), "4195": ("ofScrews", 1), "4353": ("remainingWidth", 1),
	"4359": ("noOfWidthSections", 4), "4360": ("noOfHeightSections", 3), "4365": ("ofWidthActuatorSectionsNo", 3),
	"4366": ("ofHeightActuatorSectionsNo", 6), "4376": ("ofWidthActuatorSections2", 1),
	"4377": ("ofHeightActuatorSections2", 1), "4426": ("ghost3HeightSection", 1),
}


def log(msg):
	print(f"[{TAG}] {msg}")


def wrap(text):
	"""Return (new text, wrapped, already) for every Math.ceil(...) call in a text."""
	out, i, wrapped, already = [], 0, 0, 0
	while True:
		j = text.find(CALL, i)
		if j < 0:
			out.append(text[i:])
			return "".join(out), wrapped, already
		start = j + len(CALL)
		depth, k = 1, start
		while depth:
			if k >= len(text):
				frappe.throw(f"{TAG}: unbalanced brackets after {CALL} in: {text}")
			depth += {"(": 1, ")": -1}.get(text[k], 0)
			k += 1
		arg = text[start:k - 1]
		if arg.startswith(WRAP_OPEN) and arg.endswith(WRAP_CLOSE):
			already += 1
			new_arg = arg
		else:
			wrapped += 1
			new_arg = f"{WRAP_OPEN}{arg}{WRAP_CLOSE}"
		out.append(text[i:j] + CALL + new_arg + ")")
		i = k


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	rows = frappe.db.sql(f"""select a.name, a.impact_fields, a.`constraint`, a.formula from `tab{ACTION}` a
		join `tabBtbImplementationConstraint` r on r.name = a.implementation_constraint
		where r.bundle = %s and (a.`constraint` like %s or a.formula like %s)""",
		(BUNDLE, f"%{CALL}%", f"%{CALL}%"), as_dict=True)
	found = {r.name: r for r in rows}
	if set(found) != set(EXPECTED):
		frappe.throw(f"{TAG}: F&S actions with {CALL} are {sorted(found)}; expected {sorted(EXPECTED)}")
	changed = 0
	for name, (field, count) in EXPECTED.items():
		r = found[name]
		if r.impact_fields != field:
			frappe.throw(f"{TAG}: action {name} sets {r.impact_fields}, expected {field}")
		new = {}
		for col in ("constraint", "formula"):
			text, wrapped, already = wrap(r[col] or "")
			if wrapped + already != count:
				frappe.throw(f"{TAG}: action {name} {col} has {wrapped + already} round-ups, expected {count}")
			if wrapped and already:
				frappe.throw(f"{TAG}: action {name} {col} is partly changed already; check it by hand")
			if wrapped:
				new[col] = text
		if new:
			frappe.db.set_value(ACTION, name, new, update_modified=False)
			changed += 1
	log(f"{changed} of {len(EXPECTED)} actions changed: Math.ceil rounds to 6 decimals first" if changed
		else "all round-ups already round to 6 decimals first")
