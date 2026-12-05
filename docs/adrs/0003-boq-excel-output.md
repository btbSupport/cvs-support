# ADR-0003: BOQ as an Excel workbook

- **Date:** 2026-12-05
- **Status:** Accepted. Decisions agreed with the stakeholder on 2026-12-05; built and verified on the site copies the same day (branch `feature/boq-excel`).
- **App:** btb_cvs_support
- **Customer:** CVS
- **Builds on:** [ADR-0001](0001-boq-generation-from-order-processing-request.md), BOQ generation from an OPR

## Context

The BOQ is a PDF, made on the Quotation (Output Documents → BOQ) and on the
Order Processing Request (Create → BOQ). Both build their rows with
`boq.populate_cart_detail` and send them to OneDoc with a Word template
(`boq.docx`, `boq_opr.docx`): one table per sub-category, titled
"<Sub-Category> - BOQ", with ERP Item Code, Product Description, Unit and Qty.
The customer wants the same BOQ as Excel.

## Decisions

| # | Decision |
|---|---|
| E1 | Both the Quotation and the OPR get it. The rows come from the same `populate_cart_detail`, so the Excel never shows different numbers from the PDF. The PDF is not changed. |
| E2 | One tab per sub-category. |
| E3 | Tab names use the Production Sheet rules (`production_format.get_sheet_name`): invalid characters are replaced, names are cut to 31 characters, and ` (2)` is added on a clash. Every tab repeats the header and the full title "<Sub-Category> - BOQ". |
| E4 | A **Summary** tab comes first and adds up quantities across all sub-categories. A sub-category called "Summary" gets the tab "Summary (2)". |
| E5 | The Summary groups rows by Item Code + Description + Unit, in order of first appearance. Rows without a code are grouped by Description + Unit. |
| E6 | Qty is a real number with the format `#,##0.00`. |
| E7 | Each row's Qty is the PDF's own 2-decimal value read back as a number, and the Summary adds those rounded values, so it matches the tabs and the PDF exactly. |
| E8 | A separate **BOQ (Excel)** button sits next to BOQ (Quotation: Output Documents, OPR: Create). The file downloads. |
| E9 | The header has the same fields as the PDF: Customer, Quote # / OPR #, Project, plus SO # on the OPR. Date is the day the file is made, formatted `d-mmm-yy` like the PDF's DATE field. A Status cell shows **DRAFT** in red until the document is submitted. Every tab has this header, the Summary included. |
| E10 | The file is attached as `BOQ_<name>.xlsx` and replaces the previous Excel; the PDF attachment is not touched. It is built while the user waits, with no background queue. |
| E11 | OPR: rows that can't be traced are left out and listed in the same orange message as the PDF and the Production Sheet (ADR-0001 D2). |
| E12 | The server checks read permission on the Quotation or OPR. |

The PDF header's Date was checked: it is a Word DATE field, so the PDF shows
the day it was made. "18-Sep-25" in the template is only the last shown
value, so no PDF change was needed.

## Implementation

- [`api/boq_excel.py`](../../btb_cvs_support/api/boq_excel.py): `provide(quote_name)`, `provide_opr(opr_name)`, `build_workbook` (openpyxl).
- The OPR path reuses `opr_boq.resolve_rows`, `apply_row_quantities` and `get_opr_details`. The attachment reuses `production_format.save_sheet`.
- [`fixtures/client_script.json`](../../btb_cvs_support/fixtures/client_script.json): the BOQ (Excel) button on both forms. In the OPR script, the Production Sheet download handler is now shared with the new button (`download_opr_output`). Its behaviour is unchanged.

## Verification results (2026-12-05)

Run on cvsuae, cvsqatarprod, cvsqatar, cvsksa and badregypt with a scratchpad harness.
Every run was rolled back, and Frappe removed the files written to disk.

- 20 configured Quotations and 10 traceable OPRs per site, plus one OPR that does not trace. Each workbook was compared with the datasource `build_boq` / `build_opr_boq` sends to OneDoc for the PDF: tab count and order, titles, every row's code, description and unit, and Qty (number, shown exactly as the PDF value, format `#,##0.00`). Summary groups, order and totals, header fields, Date, Status/DRAFT colour, OPR skipped list, and a single attachment after two runs were also checked. 5,954 rows, **0 failures**.
- A Website User is refused on both paths (PermissionError).
- Unit cases: a sub-category named "Summary", a long name with invalid characters, Summary grouping, and an empty BOQ (no file made).
- Both client scripts pass `node --check`. After `bench migrate`, the new scripts are loaded on all five sites. The buttons themselves have not been click-tested in the UI yet.
