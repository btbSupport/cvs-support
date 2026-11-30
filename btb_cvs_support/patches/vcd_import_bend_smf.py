"""Rectangular VCD import template: add Bend Type and SMF/Angle Size (decided 2026-11-30).

BUN8's import template (BtbBundle.export_template, a comma-separated list of feature fields) had neither field.
They go right after diameterDi, next to the size columns. The configurator splits the template on ',' only, so the
newline at the end of the template on KSA and Egypt made the Notes column 'notesInput\\n'; it is removed too.

Carts are not changed. Safe to run again.
"""

import frappe

BUNDLE, AFTER, FIELDS = "BUN8", "diameterDi", ["bendType", "smfAngleSize"]


def log(msg):
	print(f"[vcd_import_bend_smf] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	old = frappe.db.get_value("BtbBundle", BUNDLE, "export_template") or ""
	cols = [c.strip() for c in old.split(",") if c.strip()]
	have = set(frappe.db.sql("""select f.field from `tabBtbFeature` f join `tabBtbStructure` s on s.name=f.structure
		where s.bundle=%s""", BUNDLE, pluck=True))
	missing = [f for f in FIELDS + [AFTER] if f not in have]
	if missing:
		frappe.throw(f"vcd_import_bend_smf: {BUNDLE} has no field {', '.join(missing)} on this site")
	if AFTER not in cols:
		frappe.throw(f"vcd_import_bend_smf: {BUNDLE} import template has no {AFTER} column: {old!r}")
	add = [f for f in FIELDS if f not in cols]
	if add:
		at = cols.index(AFTER) + 1
		cols[at:at] = add
	new = ",".join(cols)
	if new == old:
		log(f"{BUNDLE} import template already has {', '.join(FIELDS)}")
		return
	frappe.db.set_value("BtbBundle", BUNDLE, "export_template", new, update_modified=False)
	log(f"{BUNDLE} import template: added {', '.join(add) or 'nothing'}"
		+ ("; stray whitespace removed" if old != old.strip() or any(c != c.strip() for c in old.split(",")) else ""))
