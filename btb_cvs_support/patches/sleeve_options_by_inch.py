"""Sleeve length dropdowns in inch order (decided 2026-12-01, Q1-Q5).

The configurator sorts options by BtbFeatureTypeItem.sequence. Options added later on the sites all got sequence 0
or 1, so the sleeve dropdowns came out mixed (UAE VCD: 18 ... 42, 18, 12, 14, 8, 10, 16).

- Q1 the three sleeve lists users see are numbered 1, 2, 3 ... by inch: FT38 Curtain Fire Damper Sleeve Selection,
  FT71 Fire & Smoke Damper Sleeve Length Selection, FT83 Rectangular VCD Sleeve Length Selection. The hidden CFD
  Sleeve Length list (FT24, filled from FT38's label) is left as it is.
- Q2 the wrong VCD option '18 Inch 254mm' (18 inch is 457 mm; '18 Inch 457mm' exists) is deleted where no saved
  line uses it; the patch stops if one does.
- Q3 FT83 gets 36, 38, 40 and 42 inch where they are missing (Qatar). Q5 FT71 gets 12 inch where it is missing
  (KSA, Egypt). Labels are the ones the other sites use: the rules read the mm from the label (VCD 5031, FSD 867).
- Q4 existing labels are not changed (12 inch stays 305mm in FT38 and 306mm in FT71/FT83).

Saved lines, prices and rules are not changed. Safe to run again.
"""

import re

import frappe

ITEM = "BtbFeatureTypeItem"
LISTS = {"FT38": "CFD Sleeve Selection", "FT71": "FSD Sleeve Length Selection", "FT83": "VCD Sleeve Length Selection"}
WRONG = ("FT83", "18 Inch 254mm")
ADD = {"FT83": ["36 Inch 914mm", "38 Inch 965mm", "40 Inch 1016mm", "42 Inch 1067mm"], "FT71": ["12 Inch 306mm"]}
INCH = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*Inch\b", re.I)


def log(msg):
	print(f"[sleeve_options_by_inch] {msg}")


def inch(value):
	m = INCH.match(value or "")
	return float(m.group(1)) if m else None


def options(ft):
	return frappe.db.sql(f"select name, value, sequence from `tab{ITEM}` where feature_type=%s order by sequence, name",
		ft, as_dict=True)


def used_in_lines(name):
	return frappe.db.sql("select count(*) from `tabBtbCartItemFeature` where value=%s", name)[0][0]


def used_in_rules(name):
	like = f"%{name}%"
	return frappe.db.sql("""select count(*) from `tabBtbImplementationConstraintAction`
		where impact_options like %s or formula like %s""", (like, like))[0][0] + frappe.db.sql(
		"select count(*) from `tabBtbImplementationConstraint` where formula like %s", like)[0][0]


def execute():
	present = [ft for ft in LISTS if frappe.db.exists("BtbFeatureType", ft)]
	if not present:
		log("no sleeve lists on this site: nothing to do")
		return
	for ft in present:
		bad = [o for o in options(ft) if inch(o.value) is None]
		if bad:
			frappe.throw(f"sleeve_options_by_inch: {ft} has options without an inch size: "
				+ ", ".join(f"{o.name} {o.value!r}" for o in bad))

	ft, label = WRONG
	wrong = [o for o in options(ft) if o.value.strip() == label] if ft in present else []
	for o in wrong:
		n, r = used_in_lines(o.name), used_in_rules(o.name)
		if n or r:
			frappe.throw(f"sleeve_options_by_inch: {o.name} '{label}' is used by {n} line(s) and {r} rule(s)")
		frappe.delete_doc(ITEM, o.name, ignore_permissions=True, force=True)
		log(f"{ft}: deleted {o.name} '{label}'")

	for ft, labels in ADD.items():
		if ft not in present:
			continue
		have = {inch(o.value) for o in options(ft)}
		for value in labels:
			if inch(value) in have:
				continue
			doc = frappe.get_doc({"doctype": ITEM, "feature_type": ft, "value": value, "sequence": 0,
				"price_editable": 0}).insert(ignore_permissions=True)
			log(f"{ft}: added {doc.name} '{value}'")

	for ft in present:
		opts = sorted(options(ft), key=lambda o: (inch(o.value), o.name))
		changed = 0
		for seq, o in enumerate(opts, 1):
			if o.sequence != seq:
				frappe.db.set_value(ITEM, o.name, "sequence", seq, update_modified=False)
				changed += 1
		order = ", ".join(f"{inch(o.value):g}" for o in opts)
		log(f"{ft} {LISTS[ft]}: {changed} of {len(opts)} options renumbered ({order})")
