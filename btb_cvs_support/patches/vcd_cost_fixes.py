"""Rectangular VCD costing fixes from the workbook audit and the 30 Nov feedback (decided 2026-12-01/02).

1. Total cost formulas (feedback 30 Nov; the customer changed them by hand on cvstest only):
   - totalMaterialCostBeforeMotors adds angleCost and transitionCost;
   - totalCost adds weldingCost and fireRatedCost.
   Before this, angle, transition, welding and fire rated cost were calculated but not in the price.
2. Self Bend welding length (audit Q3): (frame slit - 2 x SMF/angle size) / 1000 x 4 x sections. The old text had
   the brackets in the wrong place; cvstest has a hand edit with one ')' too many. Both are replaced.
3. Max single section size (audit Q4), as the workbook: width 1016 if the flow factor <= 1.35, 914 if < 1.45,
   else 762; height 1219 if < 1.35, 914 if < 1.45, else 762. Before, factor 1 gave 1200 x 1200.
4. Actuator torque table (audit Q1): UAE, KSA and Egypt have two rows for
   'BelimoNon Spring ReturnOn/Off + Floating2 Aux230V'; the old one (FTOVCDActuatorTorque6) has 180lbin-20Nm
   as Torque 3 instead of Torque 2. It is set to the same values as the correct row.
5. Blade table (audit Q2): FTOVCDBlades is set to the workbook table (data/vcd_blade_table.json, 60 heights x 50
   columns) on every site.
6. Qatar model data (audit Q5): CDW-165-* frame coil width 165 (was 243); CDS-175-* max height 400 (was 600).
7. Order: on UAE the list price action (sequence 127) ran before the total cost action (128), so it read the total
   cost of the previous pass; the other sites have total cost first. Where the list price comes first, the two
   actions swap sequences.

Rule texts are edited readable and compiled alike, and only when they still read as a known old version.
Saved quote lines keep their prices until they are configured again. Safe to run again.
"""

import json
import os

import frappe

from btb_cvs_support.onecpq_rule_text import edit_text

TAG = "vcd_cost_fixes"
ACTION, BUNDLE, RULE = "BtbImplementationConstraintAction", "BUN8", "1033"
WS = r"\s*"

TEXT_EDITS = {
	"totalMaterialCostBeforeMotors": [(
		"NUMBER(bladeCost)+NUMBER(sleeveCost)",
		"NUMBER(bladeCost)+NUMBER(sleeveCost)+NUMBER(angleCost)+NUMBER(transitionCost)")],
	"totalCost": [(
		"NUMBER(totalMaterialCostWithMotors)+NUMBER(totalAssemblyCost)+NUMBER(manufacturingOh)",
		"NUMBER(totalMaterialCostWithMotors)+NUMBER(totalAssemblyCost)+NUMBER(manufacturingOh)+NUMBER(weldingCost)+NUMBER(fireRatedCost)")],
	"maxSingleSectionWidth": [(
		"IIF((NUMBER(flowCorrectionFactor)==1),1200,IIF((NUMBER(flowCorrectionFactor)<1.45),914,762))",
		"IIF((NUMBER(flowCorrectionFactor)<=1.35),1016,IIF((NUMBER(flowCorrectionFactor)<1.45),914,762))")],
	"maxSingleSectionHeight": [(
		"IIF((NUMBER(flowCorrectionFactor)==1),1200,IIF((NUMBER(flowCorrectionFactor)<1.35),1219,IIF((NUMBER(flowCorrectionFactor)<1.45),914,762)))",
		"IIF((NUMBER(flowCorrectionFactor)<1.35),1219,IIF((NUMBER(flowCorrectionFactor)<1.45),914,762))")],
}
WELD_NEW = "((NUMBER(frameSlitSize) - (2*CFLOAT(SELECTEDVALUE(smfAngleSize))))/1000*4*NUMBER(noofSections)),"
WELD_OLD = [
	"(NUMBER(frameSlitSize) - (2*CFLOAT(SELECTEDVALUE(smfAngleSize)))/1000*4*NUMBER(noofSections)),",  # all sites
	"(NUMBER(frameSlitSize) - 2 * CFLOAT(SELECTEDVALUE(smfAngleSize)))/1000*4*NUMBER(noofSections)),",  # cvstest hand edit
]

TORQUE_LABEL = "BelimoNon Spring ReturnOn/Off + Floating2 Aux230V"
TORQUE = {"torque1": "45lbin-5Nm", "torque2": "180lbin-20Nm", "torque3": "", "torque4": ""}

QATAR_MODELS = [  # (unique id prefix, field, old, new)
	("CDW-165-", "frameoil_width", 243, 165),
	("CDS-175-", "max_height", 600, 400),
]


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	if not frappe.db.exists("BtbBundle", BUNDLE):
		log(f"{BUNDLE} is not on this site: nothing to do")
		return
	formulas()
	price_order()
	torque_table()
	blade_table()
	qatar_models()


def action(field):
	rows = frappe.db.sql(f"""select name from `tab{ACTION}` where implementation_constraint=%s and type='Change Value'
		and impact_fields=%s""", (RULE, field), pluck=True)
	if len(rows) != 1:
		frappe.throw(f"{TAG}: expected one Change Value action for {field} in rule {RULE}, found {rows}")
	return rows[0]


def formulas():
	for field, edits in TEXT_EDITS.items():
		name = action(field)
		log(f"{field} ({name}): " + ("updated" if edit_text(ACTION, name, edits, TAG) else "already up to date"))
	name = action("weldingCost")
	text = frappe.db.get_value(ACTION, name, "constraint") or ""
	from btb_cvs_support.onecpq_rule_text import ws_pattern
	old = next((o for o in WELD_OLD if ws_pattern(o).search(text)), None)
	if old is None:
		edit_text(ACTION, name, [(WELD_NEW, WELD_NEW)], TAG)  # throws unless the new text is there
		log(f"weldingCost ({name}): already up to date")
		return
	edit_text(ACTION, name, [(old, WELD_NEW)], TAG)
	log(f"weldingCost ({name}): Self Bend length fixed")


def price_order():
	total = action("totalCost")
	prices = frappe.db.sql(f"""select name from `tab{ACTION}` where implementation_constraint=%s
		and impact_fields='listPrice' and type='Change Value'""", RULE, pluck=True)
	if len(prices) != 1:
		frappe.throw(f"{TAG}: expected one listPrice action in rule {RULE}, found {prices}")
	t_seq = frappe.db.get_value(ACTION, total, "sequence")
	p_seq = frappe.db.get_value(ACTION, prices[0], "sequence")
	if p_seq > t_seq:
		log("list price already comes after total cost")
		return
	frappe.db.set_value(ACTION, prices[0], "sequence", t_seq, update_modified=False)
	frappe.db.set_value(ACTION, total, "sequence", p_seq, update_modified=False)
	log(f"list price ({prices[0]}) moved after total cost ({total}): sequences {p_seq} <-> {t_seq}")


def torque_table():
	rows = frappe.get_all("FTOVCDActuatorTorque", filters={"custom_label": TORQUE_LABEL},
		fields=["name", *TORQUE])
	if not rows:
		frappe.throw(f"{TAG}: no FTOVCDActuatorTorque row '{TORQUE_LABEL}'")
	for r in rows:
		have = {k: (r.get(k) or "") for k in TORQUE}
		if have == TORQUE:
			continue
		if have != {"torque1": "45lbin-5Nm", "torque2": "", "torque3": "180lbin-20Nm", "torque4": ""}:
			frappe.throw(f"{TAG}: torque row {r.name} reads {have}; expected the known wrong values")
		frappe.db.set_value("FTOVCDActuatorTorque", r.name, TORQUE, update_modified=False)
		log(f"torque row {r.name}: 180lbin-20Nm moved to Torque 2")


def blade_table():
	path = os.path.join(os.path.dirname(__file__), "data", "vcd_blade_table.json")
	wanted = json.load(open(path))["rows"]
	cells = rows_changed = 0
	for w in wanted:
		names = frappe.get_all("FTOVCDBlades", filters={"damper_height_mm": w["damper_height_mm"]}, pluck="name")
		if not names:
			frappe.throw(f"{TAG}: FTOVCDBlades has no row for height {w['damper_height_mm']}")
		for name in names:
			have = frappe.db.get_value("FTOVCDBlades", name, [k for k in w if k != "damper_height_mm"], as_dict=True)
			diff = {k: v for k, v in w.items() if k != "damper_height_mm" and float(have.get(k) or 0) != float(v)}
			if diff:
				frappe.db.set_value("FTOVCDBlades", name, diff, update_modified=False)
				cells += len(diff)
				rows_changed += 1
	log(f"blade table: {cells} cells in {rows_changed} rows set to the workbook" if cells
		else "blade table already matches the workbook")


def qatar_models():
	for prefix, field, old, new in QATAR_MODELS:
		rows = frappe.get_all("FTOCVSUnique", filters={"custom_unique_id": ["like", f"{prefix}%"]},
			fields=["name", "custom_unique_id", field])
		todo = [r for r in rows if float(r.get(field) or 0) != new]
		bad = [r for r in todo if float(r.get(field) or 0) != old]
		if bad:
			frappe.throw(f"{TAG}: {field} of {[(r.custom_unique_id, r.get(field)) for r in bad]} is neither {old} "
				f"nor {new}")
		for r in todo:
			frappe.db.set_value("FTOCVSUnique", r.name, field, new, update_modified=False)
		if todo:
			log(f"{prefix}*: {field} {old} -> {new} on {len(todo)} models")
