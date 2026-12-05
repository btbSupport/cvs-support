"""Production Sheet from an Order Processing Request (ADR-0002).

The rows are traced to their cart items exactly as for the OPR BOQ (ADR-0001)
and `cartQty` is swapped for the OPR row quantity, so the sheet is sized to
this release. The workbook itself comes from the Quotation Production Sheet's
builder and layouts, unchanged apart from an `OPR No.` header cell.
"""

import frappe
from typing import Dict, List

from .btb_quotation import populate_cart_item_model_by_cart_items
from .opr_boq import apply_row_quantities, header_quotation, resolve_rows
from .production_format import build_workbook, save_sheet


@frappe.whitelist()
def provide(opr_name: str) -> Dict:
    opr = frappe.get_doc("Order Processing Request", opr_name)
    opr.check_permission("read")  # P6a - anyone who can open the OPR
    resolved, skipped = resolve_rows(opr)
    nothing = {"status": "Nothing to generate", "traced": 0, "skipped": skipped}
    if(not resolved): return nothing

    ciModels = populate_cart_item_model_by_cart_items(list(resolved.keys()))
    if(ciModels == None): return nothing
    apply_row_quantities(ciModels, resolved)  # P1

    content = build_workbook(ciModels, get_header(opr, list(resolved.keys())), opr_no=opr.name)
    if(content == None): return nothing
    file_url = save_sheet("Order Processing Request", opr.name, "Production Sheet_"+opr.name+".xlsx", content)
    return {"status": "Success", "file_url": file_url, "traced": len(ciModels), "skipped": skipped}


def get_header(opr, cart_items: List[str]) -> Dict:
    """Header values in the shape the Quotation sheet reads (P4, P4a, P4b).
    `company` fills the cell labelled Customer Name, as on the Quotation; the OPR
    has no company of its own, so it is the Sales Order's."""
    company = frappe.db.get_value("Sales Order", opr.sales_order, "company") if opr.sales_order else None
    return frappe._dict({
        "company": company,
        "project": opr.project,
        "name": ", ".join(traced_quotations(opr, cart_items)),
    })


def traced_quotations(opr, cart_items: List[str]) -> List[str]:
    """The Quotations the traced rows came from: through the item-level link
    where it exists, plus the Sales Order's Quotation Reference when any cart
    item was reached through that fallback."""
    so_details = [row.so_detail for fieldname in ("quantities_required", "accessories")
                  for row in (opr.get(fieldname) or []) if row.get("so_detail")]
    quotations = set()
    covered = set()
    if(so_details):
        rows = frappe.db.sql("""
            select qi.parent, qi.custom_cart_item
            from `tabSales Order Item` soi
            join `tabQuotation Item` qi on qi.name = soi.quotation_item
            where soi.name in %(so_details)s and qi.custom_cart_item in %(cart_items)s
        """, {"so_details": so_details, "cart_items": cart_items}, as_dict=1)
        for r in rows:
            quotations.add(r.parent)
            covered.add(r.custom_cart_item)
    if(set(cart_items) - covered):
        quotation = header_quotation(opr.sales_order)
        if(quotation): quotations.add(quotation)
    return sorted(quotations)
