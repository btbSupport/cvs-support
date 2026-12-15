"""Items named apart from their item code (product items: name SKU42, item code AXL).

Item is named by its item code, and Frappe copies the name back into item_code on every save. For the product items
(SKU34..SKU42) that would turn AXL into SKU42 and break the quote format, production sheet and BOQ, which key on the
item code. These hooks keep the stored item code of an item whose name differs from it. New items are not affected
(ERPNext names them after their item code).
"""

import frappe


def remember_item_code(doc, method=None):
	if doc.is_new():
		return
	stored = frappe.db.get_value("Item", doc.name, "item_code")
	if stored and stored != doc.name:
		doc.flags.keep_item_code = stored


def restore_item_code(doc, method=None):
	stored = doc.flags.keep_item_code
	if stored and doc.item_code != stored:
		frappe.db.set_value("Item", doc.name, "item_code", stored, update_modified=False)
		doc.item_code = stored
