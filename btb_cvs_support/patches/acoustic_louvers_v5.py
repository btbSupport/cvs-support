"""Acoustical Louvers (BUN12): the changes of the customer's V5 costing workbook (21 Dec 2026).

records.json now holds the V5 bundle, so a site that installs BUN12 from now on gets it from add_acoustic_louvers.
Sites that installed it before get the difference from bundle_specs/acoustic_louvers/v5_changes.json (written by
bundles/acoustic_louvers/apply_v5.py):

- coating area on the frame slit width (was the frame depth); coating cost includes the accessories wastage (3%);
- packing: Wrapping + Cratting costs at least 'Min Cratting Cost' (new cost row FTO00146, 100); standard stretch
  film wrapping has no minimum;
- prices: Wrapping + Cratting 65 -> 25, Powder Coated 75 -> 30 (KSA 35), Standard Stretch Film Wrapping 15 -> 5
  (KSA 6), labour minutes (fixed frame 60, variable frame 10, fixed blade 30, fixed sleeve 10), per the site's
  country. The packing and finish rows are shared: Fixed & Sand Trap Louvers (BUN13) and FRAD (BUN11, wrapping)
  get the same prices (decided 21 Dec 2026);
- cost type of the bundle's own rows as the workbook lists them; colour factor item codes 'RAL 1013' ...;
- BOQ: one line per finish (Powder Coated, Painted, PVDF-Kynar, PVDF-Hylar; sqm of coating area).

Every update names the value it expects to find. A field that already has the new value is left alone; a field
with the old value is changed; a field with anything else was edited on the site and is reported, not touched.
New records are inserted under their fixed names unless they exist. Sites without BUN12 change nothing. Saved quote
lines keep their values until they are configured again. Safe to run again.
"""

import json

import frappe

from btb_cvs_support.patches.acoustic_louvers_v4 import same
from btb_cvs_support.patches.add_acoustic_louvers import site_cost_row, site_country, site_uoms

PATCH = "acoustic_louvers_v5"
CHANGES = ("bundle_specs", "acoustic_louvers", "v5_changes.json")


def log(msg):
	print(f"[{PATCH}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", "BUN12"):
		log("BUN12 not on this site - nothing to do")
		return
	with open(frappe.get_app_path("btb_cvs_support", *CHANGES)) as f:
		changes = json.load(f)
	country = site_country()
	uoms = {u.lower(): u for u in frappe.get_all("UOM", pluck="name")}
	done = {"changed": 0, "already new": 0, "inserted": 0, "already there": 0}
	edited = []
	for u in changes["update"]:
		doctype, name, field = u["doctype"], u["name"], u["field"]
		if not frappe.db.exists(doctype, name):
			edited.append(f"{doctype} {name}: missing")
			continue
		old, new = u["old"], u["new"]
		if field == "site_costs":  # a cost row is priced in the site's own country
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
		doc = site_uoms(dict(rec["doc"]), uoms)
		if rec["doctype"] == "FTOCountryWiseCost":
			doc = site_cost_row(doc, rec.get("site_costs"), country, uoms)
		frappe.get_doc(dict(doc, doctype=rec["doctype"])).insert(set_name=rec["name"], ignore_permissions=True)
		done["inserted"] += 1
	log(f"{country}: " + ", ".join(f"{k}: {v}" for k, v in done.items()))
	for line in edited:
		log(f"left alone (edited on this site): {line}")
