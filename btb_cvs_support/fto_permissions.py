"""Role permissions for the OneCPQ feature type object tables (every non-child doctype named FTO*).

Runs after every migrate, so a new FTO table gets its permissions without a patch:
  OneCPQ User  - read
  OneCPQ Admin - read, write, create, delete, select, report, export, import, print
Rights are only added, never taken away, and other roles' rows are left as they are. The first time a
table gets a custom permission row, Frappe's setup_custom_perms copies its standard permissions (System
Manager) across, because custom rows replace the standard ones.

Users without OneCPQ Admin still keep FTO tables out of search and pages through the desk hiding in
onecpq_connect (permission.boot_session).
"""
import frappe
from frappe.permissions import setup_custom_perms

RIGHTS = {
	"OneCPQ User": ("read",),
	"OneCPQ Admin": ("read", "write", "create", "delete", "select", "report", "export", "import", "print"),
}
ALL_RIGHTS = ("read", "write", "create", "delete", "submit", "cancel", "amend", "mask", "report", "export", "import",
              "share", "print", "email", "select")


def fto_doctypes():
	return frappe.get_all("DocType", filters={"name": ("like", "FTO%"), "istable": 0}, pluck="name", order_by="name")


def sync():
	"""after_migrate: give the OneCPQ roles their rights on every FTO table."""
	roles = [role for role in RIGHTS if frappe.db.exists("Role", role)]
	changes = []
	for doctype in fto_doctypes():
		copied = setup_custom_perms(doctype)
		changed = []
		for role in roles:
			change = grant(doctype, role, RIGHTS[role])
			if change:
				changed.append(change)
		if changed or copied:
			frappe.clear_cache(doctype=doctype)
		if changed:
			changes.append(f"{doctype}: " + "; ".join(changed))
	if changes:
		print("[fto_permissions] " + " | ".join(changes))


def grant(doctype, role, rights):
	"""Add the missing `rights` to the role's level 0 row on `doctype`; return what changed, or None."""
	row = frappe.db.get_value(
		"Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0}, ["name", *rights], as_dict=True
	)
	if not row:
		# every right not granted is set to 0: Custom DocPerm defaults export (and read) to 1
		doc = frappe.get_doc(
			{"doctype": "Custom DocPerm", "parent": doctype, "parenttype": "DocType", "parentfield": "permissions",
			 "role": role, "permlevel": 0, **{right: int(right in rights) for right in ALL_RIGHTS}}
		)
		doc.insert(ignore_permissions=True)
		return f"{role} added ({', '.join(rights)})"
	missing = [right for right in rights if not row[right]]
	if not missing:
		return None
	frappe.db.set_value("Custom DocPerm", row.name, {right: 1 for right in missing}, update_modified=False)
	return f"{role} + {', '.join(missing)}"
