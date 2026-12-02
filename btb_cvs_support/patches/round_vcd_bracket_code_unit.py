"""Round VCD: the bracket cost row gets the workbook's item code and unit (decided 2026-12-02, QTN-26-1696 BOQ check).

Cost row FTOCountryWiseCost475 ('Bracket Cost', used only by Round VCD) had item code 'Bracket Cost' and unit m on
every site, so the BOQ listed '16 m' of brackets. The Round VCD workbook's BOQ sheet lists them as 2230115/2230103,
Ea. The item code and unit are set to those; the name, BOQ identifier (rules use it) and cost stay. The BOQ takes
the item code and unit from the cost row, so BOQs generated after this patch show the new values. Safe to run again.
"""

import frappe

TAG = "round_vcd_bracket_code_unit"
DOCTYPE, ROW, IDENTIFIER = "FTOCountryWiseCost", "FTOCountryWiseCost475", "Bracket Cost"
OLD = {"item_code": "Bracket Cost", "unit": "m"}
NEW = {"item_code": "2230115/2230103", "unit": "Ea"}


def log(msg):
	print(f"[{TAG}] {msg}")


def execute():
	row = frappe.db.get_value(DOCTYPE, ROW, ["boq_identifier", "item_code", "unit"], as_dict=True)
	if not row:
		log(f"{ROW} is not on this site: nothing to do")
		return
	if row.boq_identifier != IDENTIFIER:
		frappe.throw(f"{TAG}: {ROW} is {row.boq_identifier!r}, expected {IDENTIFIER!r}")
	now = {k: row[k] for k in NEW}
	if now == NEW:
		log(f"{ROW}: already {NEW['item_code']}, {NEW['unit']}")
		return
	if now != OLD:
		frappe.throw(f"{TAG}: {ROW} has item code {row.item_code!r}, unit {row.unit!r}; expected {OLD} or {NEW}")
	if not frappe.db.exists("UOM", NEW["unit"]):
		frappe.throw(f"{TAG}: UOM {NEW['unit']!r} does not exist on this site")
	frappe.db.set_value(DOCTYPE, ROW, NEW, update_modified=False)
	log(f"{ROW}: item code {NEW['item_code']}, unit {NEW['unit']} (was {row.item_code}, {row.unit})")
