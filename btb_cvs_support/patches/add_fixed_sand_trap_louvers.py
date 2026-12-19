"""Adds the Fixed & Sand Trap Louvers bundle (BUN13) on every site, under the same record names everywhere.

Built once on a copy of UAE (19 Dec 2026) from bundles/Fixed & Sand Trap Louvers_CPQ_Costing_V3 with the
onecpq-bundle-setup skill and exported to bundle_specs/fixed_sand_trap_louvers/records.json: every record the bundle
needs, in insertion order, with fixed names (BUN13, FTY00037, FTI00422, FTO00132, FLB-300...) that no site's own
counter produces. spec.json next to it is the readable design the records were built from.

Same operations as add_acoustic_louvers:
- ensure Item: create the item only if it is missing. The product item keeps the document name SKU43 with item
  code FSL, the product code the BOQ Rules are keyed by; the 10 model items (STL4.2 ... FL-D-4) likewise.
- insert: create the record under its name, including the 55 FTOFixedLouverBlades rows (blade table FLB-300 ...
  FLB-3000) and the 10 FTOCVSUnique model rows. The item group is taken in the site's own spelling. An existing
  record with the same content is skipped; one with different content stops the patch (nothing of this patch is
  committed) and reports what differs.
- add_bundle: add BUN13 to the Bundles list of a shared cost row it reuses (its cost is not touched), among them
  the finish and colour rows Acoustical Louvers brought in and shared_finish_color_rows renamed, so this patch runs
  after both. A row whose BOQ identifier differs on a site stops the patch instead of leaving a rule that silently
  finds nothing.
- item_bundle_link: link the bundle to its anchor item (SKU43).

New cost rows get the cost of the site's own country from the workbook (UAE, Qatar, KSA, Egypt). The country comes
from site_config "cvs_country", else from the site name; a site that matches neither stops the patch. Units are
matched to the site's own UOM spelling. Afterwards the CPQ Cost Report gets its BUN13 mapping where the report is
installed (rows an admin already made are kept). Safe to run again: a second run finds everything identical and
changes nothing.
"""

import json

import frappe

PATCH = "add_fixed_sand_trap_louvers"
RECORDS = ("bundle_specs", "fixed_sand_trap_louvers", "records.json")
SITE_COUNTRY = {"cvsuae": "UAE", "cvsqatar": "Qatar", "cvsksa": "KSA", "badregypt": "Egypt"}
COMPARE_SKIP = {"product_family_description", "custom_product_family_description"}  # filled by the site itself


def log(msg):
	print(f"[{PATCH}] {msg}")


def execute():
	# post_model_sync: migrate has created FTOFixedLouverBlades already; this only matters when run on its own
	frappe.reload_doc("btb_cvs_support", "doctype", "ftofixedlouverblades")
	path = frappe.get_app_path("btb_cvs_support", *RECORDS)
	with open(path) as f:
		data = json.load(f)
	country = site_country()
	uoms = {u.lower(): u for u in frappe.get_all("UOM", pluck="name")}
	groups = frappe.get_all("Item Group", pluck="name")
	done = {"inserted": 0, "identical": 0, "items created": 0, "items kept": 0, "bundle added to shared rows": 0}
	priced = []
	for rec in data["records"]:
		op = rec["op"]
		if op == "ensure":
			if frappe.db.exists(rec["doctype"], rec["name"]):
				done["items kept"] += 1
			else:
				doc = site_item_group(site_uoms(dict(rec["doc"]), uoms), groups)
				item = frappe.get_doc(dict(doc, doctype=rec["doctype"])).insert(
					set_name=rec["name"], ignore_permissions=True)
				# Inserted under a fixed name, the item gets that name as item code too (SKU43, not FSL) on sites
				# that name items by series; the BOQ is keyed by the product code, so set it back.
				code = rec["doc"].get("item_code")
				if code and item.item_code != code:
					frappe.db.set_value("Item", item.name, "item_code", code, update_modified=False)
				done["items created"] += 1
		elif op == "insert":
			doc = site_uoms(dict(rec["doc"]), uoms)
			if rec["doctype"] == "FTOCountryWiseCost":
				doc = site_cost_row(doc, rec.get("site_costs"), country, uoms)
				priced.append(f"{rec['name']} {doc.get('boq_identifier')}: {doc.get('cost')}")
			if frappe.db.exists(rec["doctype"], rec["name"]):
				check_identical(rec["doctype"], rec["name"], doc)
				done["identical"] += 1
				continue
			frappe.get_doc(dict(doc, doctype=rec["doctype"])).insert(set_name=rec["name"], ignore_permissions=True)
			done["inserted"] += 1
		elif op == "add_bundle":
			row = frappe.get_doc(rec["doctype"], rec["name"])
			expected = rec.get("boq_identifier")  # added to records.json from UAE, after shared_finish_color_rows
			if expected and (row.get("boq_identifier") or "").strip() != expected:
				frappe.throw(f"{PATCH}: {rec['doctype']} {rec['name']} has BOQ identifier {row.get('boq_identifier')!r}, "
					f"Fixed & Sand Trap Louvers expects {expected!r} - align it on this site and migrate again.")
			if rec["bundle"] not in [b.bundle for b in row.bundles]:
				row.append("bundles", {"bundle": rec["bundle"]})
				row.save(ignore_permissions=True)
				done["bundle added to shared rows"] += 1
		elif op == "set_if_empty":
			for field, value in rec["values"].items():
				current = (frappe.db.get_value(rec["doctype"], rec["name"], field) or "").strip()
				if not current:
					frappe.db.set_value(rec["doctype"], rec["name"], field, value, update_modified=False)
					log(f"{rec['doctype']} {rec['name']}: {field} set to {value!r}")
				elif current != value:
					frappe.throw(f"{PATCH}: {rec['doctype']} {rec['name']} has {field} {current!r}, "
						f"Fixed & Sand Trap Louvers expects {value!r} - align it on this site and migrate again.")
		elif op == "item_bundle_link":
			link_item(rec["item"], rec["bundle"])
		else:
			frappe.throw(f"{PATCH}: unknown operation {op!r}")
	log(f"{data['bundle']} '{data['label']}' ({country} prices): " + ", ".join(f"{k} {v}" for k, v in done.items()))
	if priced and done["inserted"]:
		log(f"new cost rows priced from the workbook's {country} column: " + "; ".join(priced))
	cost_report_mapping(data["bundle"])


# CPQ Cost Report columns for this bundle; every term of totalCost lands in exactly one cost column
COST_REPORT = {
	"material_cost": "totalMaterialCost",
	"material_with_motors": "totalMaterialCost",
	"assembly_cost": "totalAssemblyCost",
	"overhead_cost": "overhead",
	"other_costs": "totalOutsourcedCost + weldingCost",
	"total_cost": "totalCost",
}


def cost_report_mapping(bundle):
	try:
		from onecpq_connect.onecrm.cost_report_bundle import ensure_bundle_mapping
	except ImportError:
		log("CPQ Cost Report not installed on this site, no cost report mapping added")
		return
	if not frappe.db.table_exists("CPQ Cost Report Column"):
		log("CPQ Cost Report not installed on this site, no cost report mapping added")
		return
	ensure_bundle_mapping(bundle, COST_REPORT)


def site_country():
	if frappe.conf.get("cvs_country"):
		return frappe.conf.get("cvs_country")
	site = frappe.local.site or ""
	country = next((c for p, c in SITE_COUNTRY.items() if site.startswith(p)), None)
	if not country:
		frappe.throw(f"{PATCH}: cannot tell the country of site {site!r}. Set \"cvs_country\" "
			"(UAE, Qatar, KSA or Egypt) in its site_config.json and migrate again.")
	return country


def site_uoms(doc, uoms):
	"""UOM fields in the site's own spelling (Egypt has 'sqm' where UAE has 'Sqm')."""
	for field in ("uom", "stock_uom"):
		if doc.get(field):
			doc[field] = uoms.get(doc[field].lower(), doc[field])
	return doc


def site_item_group(doc, groups):
	"""Item group in the site's own spelling: UAE has '24-Louver Accessories', Qatar and KSA '24 Louver Accessories'."""
	group = doc.get("item_group")
	if group and group not in groups:
		key = lambda g: " ".join(g.replace("-", " ").lower().split())
		match = [g for g in groups if key(g) == key(group)]
		if len(match) != 1:
			frappe.throw(f"{PATCH}: Item Group {group!r} is missing on this site")
		doc["item_group"] = match[0]
	return doc


def site_cost_row(doc, site_costs, country, uoms):
	doc = dict(doc)
	if site_costs:
		doc["cost"] = site_costs[country]
	if doc.get("unit"):  # factor rows (colour factors) have no unit
		unit = uoms.get(doc["unit"].lower())
		if not unit:
			frappe.throw(f"{PATCH}: UOM {doc['unit']!r} is missing on this site")
		doc["unit"] = unit
	return doc


def check_identical(doctype, name, doc):
	"""The record exists already: fine if it is the same record, otherwise stop before anything is kept."""
	current = frappe.get_doc(doctype, name)
	diff = []
	for field, value in doc.items():
		if field.startswith("__") or field in COMPARE_SKIP or (doctype == "FTOCountryWiseCost" and field == "cost"):
			continue  # costs are each site's own once the row exists
		if isinstance(value, list):
			mine = [{k: v for k, v in row.items() if not k.startswith("__")} for row in value]
			theirs = [{k: row.get(k) for k in mine_row} for row, mine_row in zip(current.get(field) or [], mine)]
			if len(mine) != len(current.get(field) or []) or any(norm(a) != norm(b) for a, b in zip(mine, theirs)):
				diff.append(field)
		elif norm(value) != norm(current.get(field)):
			diff.append(field)
	if diff:
		frappe.throw(f"{PATCH}: {doctype} {name} already exists with different {', '.join(diff)} "
			"- another record uses this name; nothing was changed.")


def norm(v):
	if isinstance(v, dict):
		return {k: norm(x) for k, x in v.items()}
	if v in (None, ""):
		return None
	try:
		f = float(v)
		return int(f) if f == int(f) else round(f, 9)
	except (TypeError, ValueError):
		return " ".join(str(v).split())


def link_item(item, bundle):
	if frappe.db.exists("BtbBundleLink", {"parent": item, "parenttype": "Item", "parentfield": "custom_bundles",
			"bundle": bundle}):
		return
	idx = (frappe.db.sql("""select max(idx) from `tabBtbBundleLink`
		where parent=%s and parentfield='custom_bundles'""", item)[0][0] or 0) + 1
	frappe.get_doc({"doctype": "BtbBundleLink", "parent": item, "parenttype": "Item", "parentfield": "custom_bundles",
		"bundle": bundle, "sequence": 0, "idx": idx}).db_insert()
	log(f"Item {item} linked to {bundle}")
