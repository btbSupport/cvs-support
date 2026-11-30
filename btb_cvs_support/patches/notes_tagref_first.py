"""Configurator: Tag Ref and Notes are the first two fields of every bundle (decided 2026-11-30).

The configurator lists a bundle's main-structure fields by BtbFeature.sequence. Tag Ref and Notes were near the
end. They get sequence 1 and 2; every other main-structure field moves down by the same amount, so each site keeps
its own order (and its ties) for the rest. Sub-structure fields (e.g. the hidden 'Notes Display') are not touched.

Only the screen order changes: the import template, rules and carts are not touched. Safe to run again.
"""

import frappe

NOTES_FIELDS = ("notes", "notesInput")


def log(msg):
	print(f"[notes_tagref_first] {msg}")


def execute():
	roots = frappe.db.sql("""select s.bundle, s.name from `tabBtbStructure` s
		where ifnull(s.parent_structure, '') = '' and ifnull(s.bundle, '') != '' order by s.bundle""", as_dict=True)
	moved = 0
	for root in roots:
		feats = frappe.db.sql("""select name, field, label, sequence from `tabBtbFeature` where structure=%s
			order by sequence, name""", root.name, as_dict=True)
		tag = [f for f in feats if f.field == "tagRef"]
		notes = [f for f in feats if f.field in NOTES_FIELDS and (f.label or "").strip() == "Notes"]
		if not tag and not notes:
			continue
		if len(tag) != 1 or len(notes) != 1:
			frappe.throw(f"notes_tagref_first: {root.bundle} main structure {root.name} has "
				f"{len(tag)} Tag Ref and {len(notes)} Notes fields (expected 1 each)")
		tag, notes = tag[0], notes[0]
		others = [f for f in feats if f.name not in (tag.name, notes.name)]
		low = min((f.sequence for f in others), default=3)
		if tag.sequence < notes.sequence < low:
			log(f"{root.bundle}: Tag Ref and Notes are already first")
			continue
		shift = max(0, 3 - low)
		if shift:
			for f in others:
				frappe.db.set_value("BtbFeature", f.name, "sequence", f.sequence + shift, update_modified=False)
		frappe.db.set_value("BtbFeature", tag.name, "sequence", 1, update_modified=False)
		frappe.db.set_value("BtbFeature", notes.name, "sequence", 2, update_modified=False)
		moved += 1
		log(f"{root.bundle}: Tag Ref 1, Notes ({notes.field}) 2, {len(others)} other fields moved down by {shift}")
	log(f"done, {moved} bundle(s) changed")
