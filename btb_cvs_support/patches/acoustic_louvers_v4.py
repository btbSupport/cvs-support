"""Acoustic Louvers (BUN12): the changes of the customer's V4 costing workbook (14 Dec 2026).

records.json now holds the V4 bundle, so a site that installs BUN12 from now on gets it from add_acoustic_louvers.
Sites that installed it before keep the earlier records, because that patch only inserts. This applies the
difference, listed in bundle_specs/acoustic_louvers/v4_changes.json (written by bundles/acoustic_louvers/apply_v4.py):

- formulas: multi-section lengths over the full height/width, clips per 400 mm; blade table read in 50 mm steps;
  bottom panel lip strip per section; wall frame sheet weight from both legs of the sheet; coating area 0 for Mill;
  fixed sleeve minutes per section; welding only when Construction Type = Welded (undoes
  acoustic_louvers_welding_always, as the customer's workbook now says);
- description 'W:.. H:.. L:<sleeve length or frame depth> - <material> <model name> - <finish> <RAL code>';
- notes: users type in the new field Note Input (shown as 'Notes'); `notes` is now calculated and hidden: the
  section details ('1008 X 1513 - 6 Sections') when the louver has more than one section, then the user's note;
- colours renamed 'RAL 9010 - Pure White' ..., in the customer's order; RAL 9016 is replaced by RAL 7035 (same option
  and cost row); the colour factor rows follow the new names and get the V4 factors;
- three BOQ lines: wall frame angle (RSA), wall frame sheet (kg), multi-section members (m).

Every update names the value it expects to find. A field that already has the new value is left alone; a field
with the old value is changed; a field with anything else was edited on the site and is reported, not touched.
New records are inserted under their fixed names unless they exist. Sites without BUN12 change nothing. Saved quote
lines keep their values until they are configured again. Safe to run again.
"""

import json

import frappe

from btb_cvs_support.patches.add_acoustic_louvers import site_country

PATCH = "acoustic_louvers_v4"
CHANGES = ("bundle_specs", "acoustic_louvers", "v4_changes.json")


def log(msg):
	print(f"[{PATCH}] {msg}")


def same(a, b):
	if isinstance(a, (int, float)) or isinstance(b, (int, float)):
		try:
			return abs(float(a or 0) - float(b or 0)) < 1e-9
		except (TypeError, ValueError):
			return False
	return (a or "") == (b or "")


def execute():
	if not frappe.db.exists("BtbBundle", "BUN12"):
		log("BUN12 not on this site - nothing to do")
		return
	with open(frappe.get_app_path("btb_cvs_support", *CHANGES)) as f:
		changes = json.load(f)
	country = None
	done = {"changed": 0, "already new": 0, "inserted": 0, "already there": 0}
	edited = []
	for u in changes["update"]:
		doctype, name, field = u["doctype"], u["name"], u["field"]
		if not frappe.db.exists(doctype, name):
			edited.append(f"{doctype} {name}: missing")
			continue
		old, new = u["old"], u["new"]
		if field == "site_costs":  # a cost row is priced in the site's own country
			country = country or site_country()
			field, old, new = "cost", (old or {}).get(country), new[country]
		current = frappe.db.get_value(doctype, name, field)
		if same(current, new):
			done["already new"] += 1
		elif same(current, old):
			frappe.db.set_value(doctype, name, field, new, update_modified=False)
			done["changed"] += 1
		else:
			edited.append(f"{doctype} {name}.{field}: site has {current!r}, expected {old!r}")
	for rec in changes["insert"]:
		if frappe.db.exists(rec["doctype"], rec["name"]):
			done["already there"] += 1
			continue
		frappe.get_doc(dict(rec["doc"], doctype=rec["doctype"])).insert(set_name=rec["name"], ignore_permissions=True)
		done["inserted"] += 1
	log(", ".join(f"{k}: {v}" for k, v in done.items()))
	for line in edited:
		log(f"left alone (edited on this site): {line}")
