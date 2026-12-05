"""BOQ as an Excel workbook, next to the BOQ PDF (ADR-0003).

The rows come from the same `boq.populate_cart_detail` the PDF is made from,
and each quantity is read back from the 2-decimal text the PDF prints, so the
workbook can never show a number the PDF does not (E6, E7). The PDF itself is
not touched.

Workbook: a Summary tab first (E4, E5), then one tab per sub-category (E2, E3),
every tab with the PDF's header fields plus a Status cell (E9).
"""

from decimal import Decimal
from io import BytesIO
from typing import Dict, List, Optional

import frappe
from frappe.utils import getdate, nowdate
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .boq import get_quote_details, populate_cart_detail
from .btb_quotation import populate_cart_item_model, populate_cart_item_model_by_cart_items
from .opr_boq import apply_row_quantities, get_opr_details, resolve_rows
from .production_format import get_sheet_name, save_sheet

COLUMNS = ("ERP Item Code", "Product Description", "Unit", "Qty")
WIDTHS = (18, 70, 10, 14)
QTY_FORMAT = "#,##0.00"
DATE_FORMAT = "d-mmm-yy"  # the PDF header's DATE field: d-MMM-yy
SUMMARY = "Summary"

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=12)
DRAFT = Font(bold=True, color="FF0000")
HEAD_FILL = PatternFill("solid", fgColor="D9D9D9")
THIN = Side(style="thin", color="808080")
GRID = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


@frappe.whitelist()
def provide(quote_name: str) -> Optional[Dict]:
    """Quotation -> Output Documents -> BOQ (Excel)."""
    frappe.get_doc("Quotation", quote_name).check_permission("read")  # E12
    ciModels = populate_cart_item_model(quote_name, 1)  # same call as boq.build_boq
    if(ciModels == None): return None
    qt = get_quote_details(quote_name)
    header = [("Customer", qt.get("customer_name")), ("Quote #", qt.get("name")),
              ("Project", qt.get("project"))]
    content = build_workbook(populate_cart_detail(ciModels), header, qt.get("docstatus"))
    if(content == None): return None
    file_url = save_sheet("Quotation", quote_name, "BOQ_"+quote_name+".xlsx", content)  # E10
    return {"status": "Success", "file_url": file_url}


@frappe.whitelist()
def provide_opr(opr_name: str) -> Dict:
    """Order Processing Request -> Create -> BOQ (Excel), sized to the OPR rows
    exactly as the OPR BOQ PDF is (ADR-0001)."""
    opr = frappe.get_doc("Order Processing Request", opr_name)
    opr.check_permission("read")  # E12
    resolved, skipped = resolve_rows(opr)
    nothing = {"status": "Nothing to generate", "traced": 0, "skipped": skipped}  # E11
    if(not resolved): return nothing

    ciModels = populate_cart_item_model_by_cart_items(list(resolved.keys()))
    if(ciModels == None): return nothing
    apply_row_quantities(ciModels, resolved)

    qt = get_opr_details(opr)
    header = [("Customer", qt.get("customer_name")), ("OPR #", qt.get("name")),
              ("Project", qt.get("project")), ("SO #", qt.get("sales_order"))]
    content = build_workbook(populate_cart_detail(ciModels), header, qt.get("docstatus"))
    if(content == None): return nothing
    file_url = save_sheet("Order Processing Request", opr.name, "BOQ_"+opr.name+".xlsx", content)
    return {"status": "Success", "file_url": file_url, "traced": len(ciModels), "skipped": skipped}


def build_workbook(ci: Dict, header: List, docstatus) -> Optional[bytes]:
    """The workbook as .xlsx bytes, or None when no sub-category has a BOQ.
    `ci` is populate_cart_detail's output, `header` the (label, value) pairs of
    the PDF header, in its order."""
    if(not ci): return None
    blocks = [(node.get("subCategory") or "", [row_values(i) for i in node.get("items") or []])
              for node in ci.values()]

    wb = Workbook()
    used = {SUMMARY.lower()}  # a sub-category called Summary becomes "Summary (2)"
    write_sheet(wb.active, SUMMARY, header, docstatus, "Summary - BOQ", summarise(blocks))
    for sub_category, rows in blocks:
        ws = wb.create_sheet(get_sheet_name(sub_category, used))
        write_sheet(ws, ws.title, header, docstatus, sub_category+" - BOQ", rows)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def row_values(item: Dict) -> List:
    return [item.get("itemCode") or "", item.get("description") or "", item.get("uom") or "",
            to_qty(item.get("value"))]


def to_qty(value) -> Decimal:
    """The PDF's text ("1,234.00", "-" for nothing) back to a number (E6, E7)."""
    text = str(value or "").replace(",", "").strip()
    if(not text or text == "-"): return Decimal("0")
    return Decimal(text)


def summarise(blocks) -> List[List]:
    """Item Code + Description + Unit added up across sub-categories, in order
    of first appearance (E5). Rows without a code fall out the same way, by
    Description + Unit. The values added are the rounded ones (E7)."""
    totals: Dict[tuple, List] = {}
    for _, rows in blocks:
        for code, description, uom, qty in rows:
            key = (code, description, uom)
            if(key in totals): totals[key][3] += qty
            else: totals[key] = [code, description, uom, qty]
    return list(totals.values())


def write_sheet(ws, sheet_title: str, header: List, docstatus, title: str, rows: List[List]):
    ws.title = sheet_title
    r = 1
    # header: two label/value pairs per line, as on the PDF (E9)
    pairs = list(header) + [("Date", getdate(nowdate())),
                            ("Status", "DRAFT" if docstatus != 1 else "")]
    for i in range(0, len(pairs), 2):
        for offset, (label, value) in enumerate(pairs[i:i+2]):
            col = 1 + offset * 2
            ws.cell(r, col, label).font = BOLD
            cell = ws.cell(r, col + 1, value if value is not None else "")
            if(label == "Date"): cell.number_format = DATE_FORMAT
            if(label == "Status" and value): cell.font = DRAFT
            cell.alignment = Alignment(horizontal="left")
        r += 1

    r += 1
    ws.cell(r, 1, title).font = TITLE
    r += 1
    for col, name in enumerate(COLUMNS, 1):
        cell = ws.cell(r, col, name)
        cell.font = BOLD
        cell.fill = HEAD_FILL
        cell.border = GRID
    ws.freeze_panes = ws.cell(r + 1, 1)
    for row in rows:
        r += 1
        for col, value in enumerate(row, 1):
            cell = ws.cell(r, col, value)
            cell.border = GRID
            if(col == 2): cell.alignment = Alignment(wrap_text=True, vertical="top")
            else: cell.alignment = Alignment(vertical="top")
            if(col == 4): cell.number_format = QTY_FORMAT

    for col, width in enumerate(WIDTHS, 1):
        ws.column_dimensions[chr(64 + col)].width = width
