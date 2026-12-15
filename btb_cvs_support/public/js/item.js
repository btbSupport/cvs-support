// Items named apart from their item code (product items: name SKU42, item code AXL).
// Item is named by its item code, so Frappe hides the Item Code field once the item is saved.
// Where the name differs from the item code, show the code read-only (events/item_code.py keeps it on save).
frappe.ui.form.on("Item", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.item_code || frm.doc.item_code === frm.doc.name) return;
		frm.toggle_display("item_code", true);
		frm.set_df_property("item_code", "read_only", 1);
		frm.set_df_property("item_code", "description", __("Item: {0}", [frm.doc.name]));
	},
});
