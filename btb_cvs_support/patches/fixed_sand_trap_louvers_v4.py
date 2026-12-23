"""Fixed & Sand Trap Louvers (BUN13): the BOQ of the customer's V4 costing workbook (23 Dec 2026).

records.json now holds the V4 bundle, so a site that installs BUN13 from now on gets it from
add_fixed_sand_trap_louvers. Sites that installed it before get the difference from
bundle_specs/fixed_sand_trap_louvers/v4_changes.json (written by bundles/fixed_sand_trap_louvers/apply_v4.py):

- prices do not change;
- 10 hidden helper fields for the BOQ (formed frame area top & bottom / sides, blade slit, extended sill / flange /
  wall frame developed width, BOQ names of the extruded profiles) and their calculation;
- BOQ as the V4 BOQ sheet: formed sheet parts in sqm per material, thickness and developed width ('GI Frame 1.5 X 151',
  'GI Blade 1.5 X 150', U-channel, sand chute, bird screen frame, extended sill, filter frame, flange and wall frame
  angles), extruded frames and blades in kg per model (ERP code where the model has one, else 'FL-D-4 Extruded Top
  Frame'), finish lines '<finish> Coating', multi-section joints in m (quantity only). The coil kg lines go.

Every update names the value it expects to find. A field (or BOQ rule) that already has the new value is left alone;
one with the old value is changed; one with anything else was edited on the site and is reported, not touched. New
records are inserted under their fixed names unless they exist. Sites without BUN13 change nothing. Saved quote lines
get the new fields when they are configured again; until then their BOQ has no formed sheet lines. Safe to run again.
"""

import json

import frappe

from btb_cvs_support.patches.acoustic_louvers_v4 import same
from btb_cvs_support.patches.add_acoustic_louvers import site_uoms

PATCH = "fixed_sand_trap_louvers_v4"
CHANGES = ("bundle_specs", "fixed_sand_trap_louvers", "v4_changes.json")
BOQ_FIELDS = ("product_family", "active", "sequence", "condition_logic", "source_type", "aggregate",
              "identifier_template", "identifier_literal", "description_template", "uom")
CHILD = {"conditions": ("field", "operator", "value"), "dimensions": ("field", "value_format", "value_order")}


def log(msg):
	print(f"[{PATCH}] {msg}")


def boq_state(doc):
	"""A BOQ rule (stored or from the changes file) in one comparable shape."""
	get = doc.get if isinstance(doc, dict) else doc.get
	out = {}
	for f in BOQ_FIELDS:
		v = get(f)
		if f == "aggregate" and v:
			v = json.loads(v) if isinstance(v, str) else v
		out[f] = str(v) if f in ("sequence", "active") and v is not None else (v or None)
	if out["uom"]:  # sites spell the UOM their own way ('Sqm' / 'sqm')
		out["uom"] = out["uom"].lower()
	for table, cols in CHILD.items():
		out[table] = [tuple((row.get(c) or None) for c in cols) for row in (get(table) or [])]
	return out


def execute():
	if not frappe.db.exists("BtbBundle", "BUN13"):
		log("BUN13 not on this site - nothing to do")
		return
	with open(frappe.get_app_path("btb_cvs_support", *CHANGES)) as f:
		changes = json.load(f)
	uoms = {u.lower(): u for u in frappe.get_all("UOM", pluck="name")}
	done = {"changed": 0, "already new": 0, "inserted": 0, "already there": 0, "BOQ rules rewritten": 0}
	edited = []
	for u in changes["update"]:
		doctype, name, field = u["doctype"], u["name"], u["field"]
		if not frappe.db.exists(doctype, name):
			edited.append(f"{doctype} {name}: missing")
			continue
		current = frappe.db.get_value(doctype, name, field)
		if same(current, u["new"]):
			done["already new"] += 1
		elif same(current, u["old"]):
			frappe.db.set_value(doctype, name, field, u["new"], update_modified=False)
			done["changed"] += 1
		else:
			edited.append(f"{doctype} {name}.{field}: site has {current!r}, expected {u['old']!r}")
	for rec in changes["insert"]:
		if frappe.db.exists(rec["doctype"], rec["name"]):
			done["already there"] += 1
			continue
		frappe.get_doc(dict(site_uoms(dict(rec["doc"]), uoms), doctype=rec["doctype"])).insert(set_name=rec["name"], ignore_permissions=True)
		done["inserted"] += 1
	for r in changes["boq_replace"]:
		if not frappe.db.exists("BOQ Rule", r["name"]):
			edited.append(f"BOQ Rule {r['name']}: missing")
			continue
		doc = frappe.get_doc("BOQ Rule", r["name"])
		current = boq_state(doc)
		if current == boq_state(r["new"]):
			done["already new"] += 1
		elif current == boq_state(r["old"]):
			new = site_uoms(dict(r["new"]), uoms)
			for f in BOQ_FIELDS:
				doc.set(f, new.get(f))
			for table in CHILD:
				doc.set(table, [])
				for row in r["new"].get(table) or []:
					doc.append(table, row)
			doc.save(ignore_permissions=True)
			done["BOQ rules rewritten"] += 1
		else:
			edited.append(f"BOQ Rule {r['name']}: edited on this site")
	log(", ".join(f"{k}: {v}" for k, v in done.items()))
	for line in edited:
		log(f"left alone (edited on this site): {line}")
