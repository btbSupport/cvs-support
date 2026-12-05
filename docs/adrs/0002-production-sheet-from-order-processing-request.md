# ADR-0002: Production Sheet from an Order Processing Request

- **Date:** 2026-12-05
- **Status:** Accepted. Decisions agreed with the stakeholder on 2026-12-05; built and verified on the four site copies the same day (branch `feature/opr-production-sheet`).
- **App:** btb_cvs_support
- **Customer:** CVS
- **Builds on:** [ADR-0001](0001-boq-generation-from-order-processing-request.md), BOQ generation from an OPR

## Context

### What exists today

The **Production Sheet** is an Excel workbook made from a Quotation
(Quotation → Output Documents → Production Sheet). It is built by
[`production_format.populate_cart_detail`](../../btb_cvs_support/api/production_format.py)
from the layout file
[`productionsheet_format.JSON`](../../btb_cvs_support/api/productionsheet_format.JSON).
That file defines one layout per product family: CFD, MSFD, ULRD, SIL, VCDA,
VCDR, AD and FRAD. The workbook has one worksheet per sub-category, and each
worksheet has:

- three header rows: sub-category, company, project, quote number, print date
  and "Prepared By"
- a totals row
- the column headings
- one row per configured cart item.

Every quantity in the sheet comes from the field `cartQty`, both in the detail
rows (for example `MUL(frameArea x cartQty)`) and in the totals row.

[ADR-0001](0001-boq-generation-from-order-processing-request.md) added a
**BOQ** to the Order Processing Request (OPR). It traces each OPR row to the
cart item behind it and puts the OPR row quantity in place of `cartQty`. ADR-0001
left the Production Sheet out of scope on purpose.

### The requirement

The shop floor works release by release, and each release is one OPR. The
customer wants a Production Sheet for an OPR, the same way the OPR already has a
BOQ. The sheet must cover only the quantities released on that OPR.

### Evidence that this is needed

Users already work around the gap. They generate the sheet on the Quotation and
attach it to the OPR by hand. These counts are `File` rows named
`Production Sheet_*` that are attached to an `Order Processing Request`, taken
from the site copies on 2026-12-05:

| Site copy | Attachments | Distinct OPRs | Latest |
|---|---|---|---|
| cvsqatarprod | 935 | 914 | 2026-11-22 |
| cvsqatar | 796 | 784 | 2026-10-13 |
| cvsksa | 24 | 24 | 2026-11-22 |
| cvsuae | 14 | 13 | 2026-10-08 |

These hand-attached sheets show the **full quotation quantity**, not the OPR
release quantity. That difference is the gap this ADR closes.

### Problems found in the current Production Sheet

1. **`subCategoryMap` is never cleared.** It is a module-level dict in
   `production_format.py`. `populateProductMap` writes to it and nothing clears
   it, so two runs in the same worker process can share sub-category →
   product-code entries. ADR-0001 §6 fixed the same bug in `boq.py`. A second
   caller makes the leak more likely.
2. **The micro-switch count is always 0.** The CFD column
   `# of Micro-Switch Package`, and its total, come from the `microSwitch` key
   in `getValue`:

   ```python
   if('limitSwitchRequired' in features and features['noofSections']['value'] == 'Yes'):
   ```

   It compares the *number of sections* with `'Yes'`, which can never be true,
   so the count is always 0. The BOQ rule for the same part (item 2290035,
   "Limit Switch", in `boq_format.JSON`) uses
   `limitSwitchRequired == 'Yes'` → `noofSections × cartQty`. On cvsqatarprod,
   31 cart-item answers have Limit Switch Required = Yes (FTV61), and every
   one of them shows 0 on its Production Sheet today. Only the CFD layout uses
   this column.
3. **Generating again keeps every earlier sheet, and the first attachment shows
   the wrong file.** `populate_cart_detail` uses pandas to write straight to
   `/private/files/Production Sheet_<quote>.xlsx`. It then inserts a `File` row
   that points at that URL. Frappe's `File.before_insert` reads the content and
   saves it again. On the first run that keeps the plain URL. On later runs the
   plain name is already taken, so the file is stored under a hash-tailed name
   (`Production Sheet_<quote><hash>.xlsx`). As a result:
   - each click adds a new attachment that is a real, separate file (on
     cvsqatarprod, 2,625 rows over 1,708 distinct URLs)
   - every run overwrites the plain-named file again, so the **first**
     attachment's URL always opens the **latest** sheet, not the one it was
     created as.

   A small number of rows were renamed by Frappe to
   `Production Sheet_<x> (n).xlsx` (95 on cvsqatarprod, 75 on cvsqatar, 3 on
   cvsksa, 1 on cvsuae).

## Decision

Add a **Production Sheet** action to the OPR. It uses the ADR-0001 tracer and
the same quantity substitution, and it uses the existing Production Sheet
layouts and formula code unchanged. The Quotation Production Sheet switches to
replacing its earlier file, and the two defects above are fixed.

Decisions agreed with the stakeholder on 2026-12-05:

| # | Decision |
|---|---|
| P1 | Quantity = **this OPR's row quantity**, which replaces `cartQty` everywhere in the sheet (same as ADR-0001 D1). |
| P1a | When several OPR rows trace to the same cart item, their quantities are **added into one sheet row** (the tracer already does this). |
| P2 | Rows that cannot be traced are **skipped**, and an on-screen warning names them (same as D2). Nothing about skipped rows is written into the workbook. |
| P3 | **Both** `Quantities Required` and `Accessories` are read (same as D5). |
| P4 | The header keeps the **Quotation sheet's layout**, with one addition: an **`OPR No.`** label and value on header row 2, right after `Quote No.` |
| P4a | Two things in today's header are **kept as they are**: the `Customer Name` cell shows the company, and `Prepared By:` shows the text `Current User`. |
| P4b | `Quote No.` = the Quotation(s) the traced rows came from, comma-separated (normally one). `Project` = the OPR's `project`. |
| P5 | Generating again **replaces** the earlier `Production Sheet_<OPR>.xlsx` (same idea as D7). |
| P5a | The **Quotation** Production Sheet also switches to **replace**. This is a behaviour change on the Quotation. |
| P6 | Button: **Create → Production Sheet** on the OPR form, next to BOQ. The `.xlsx` downloads directly. |
| P6a | **No role gate and no workflow-state gate** (same as D4 and D8). |
| P6b | **No draft marking.** A sheet made from a draft OPR looks the same as one made from a submitted OPR. |
| P7 | **Fix both defects:** clear `subCategoryMap` on every run, and correct the micro-switch rule to `noofSections × cartQty` when `limitSwitchRequired == 'Yes'`, else 0. On the OPR sheet, `cartQty` is the OPR quantity (P1). |
| P7a | Check the micro-switch fix against the BOQ's limit-switch line (2290035) on the same quotes, before and after the change. |
| P8 | Documented in this ADR. Built on its own feature branch off `v16`. Tested on the four CVS site copies. |

### Why the sheet is not marked as a draft (P6b)

The OPR BOQ is a PDF and carries a `DRAFT` watermark. An Excel sheet cannot carry
a watermark, and any marking would change the layout the shop floor knows. Anyone
can generate the sheet at any state (P6a), so a sheet from a draft OPR looks the
same as a final one. The stakeholder accepted this.

### Why the Quotation sheet changes too (P5a)

It keeps the two outputs consistent. It also fixes problem 3, where the first
attachment silently shows the latest sheet. As in ADR-0001's correction, the
earlier sheets are real, separate files, so replacing **throws away** earlier
versions of the Quotation sheet. The stakeholder chose this knowing that.

## Scope

### In scope

- New module `api/opr_production_sheet.py` with a whitelisted
  `provide(opr_name)`.
- A refactor of `production_format.py` so the Quotation and OPR paths share one
  workbook builder (§2).
- Quotation path: replace on regenerate (P5a), and no more direct writes into
  `/private/files` (§4).
- The `subCategoryMap` clear and the micro-switch fix (P7).
- The OPR button and its handler in the `opr_controller` Client Script fixture,
  hand-spliced, plus the live `tabClient Script` row through `bench migrate`.

### Out of scope

- **Any change to `productionsheet_format.JSON`.** The `OPR No.` cell is added
  in code, only on the OPR path (§3), so the Quotation sheet's header is
  unchanged byte for byte.
- The ADR-0001 tracer (`resolve_rows` and its helpers). It is reused as is.
- The Quotation Format output. It keeps adding a new file on each run.
- Fixing the header quirks (P4a).
- **Removing the sheets already attached.** Replace only removes files that
  match the pattern of the document's own sheet (§4). The hand-attached
  Quotation sheets on OPRs (`Production Sheet_QTN-…`) are never touched,
  because their names do not match `Production Sheet_<OPR>`. Old
  `… (n).xlsx` rows on Quotations are not touched either. See Open questions.
- The `custom_manufactured_item` flag defect (see ADR-0001).

## Architecture

### 1. Entry point

```python
# btb_cvs_support/api/opr_production_sheet.py
@frappe.whitelist()
def provide(opr_name: str) -> dict
```

Returns `{"status", "file_url", "traced", "skipped": [...]}`. The shape of
`skipped` is the same as in the OPR BOQ, so the client can use the same warning.
It calls `opr.check_permission("read")` first, so "anyone who can open the OPR"
(P6a) is enforced on the server as well.

1. `opr_boq.resolve_rows(opr)` gives `{cart item: quantity}` and a list of
   skipped rows (P2, P3). Quantities of rows that land on the same cart item
   are added together (P1a).
2. If nothing resolves, return `"Nothing to generate"` with `skipped`. No file
   is created.
3. `populate_cart_item_model_by_cart_items(list(resolved))`, then
   `opr_boq.apply_row_quantities(ciModels, resolved)` (P1). The micro-switch
   rule reads `cartQty` from the model, so it picks up the OPR quantity with no
   extra code.
4. Header values (§3), then `production_format.build_workbook(...)` returns the
   `.xlsx` as bytes (§2).
5. `save_sheet(...)` replaces the earlier file and attaches the new one (§4).

Generation runs in the request. The Excel builder does not call OneDoc, so the
OneDoc queue in `generate_or_queue` does not apply.

### 2. Shared workbook builder

`populate_cart_detail(quote_name)` is split into:

```python
def build_workbook(ciModels, header_values: dict, opr_no: str = None) -> bytes
def save_sheet(doc_type, doc_name, file_name, content: bytes) -> str  # file_url
```

- `build_workbook` clears `subCategoryMap` first (P7). It then does what
  `populate_cart_detail` does today, with the same sheet names and the same
  header, totals and detail rows, but writes into a `BytesIO` instead of a path
  under `/private/files`.
- `populate_cart_detail(quote_name)` keeps its name and whitelisting, because
  the Quotation client script calls it. It becomes
  `build_workbook(...)` followed by `save_sheet("Quotation", quote_name, ...)`.
  Its return value does not change. One small difference: when no cart item
  belongs to a family with a layout, it now returns `None` (the client shows
  "Nothing to generate") instead of failing while writing an empty workbook.

### 3. Header values

`populateHeader` today reads four keys from the Quotation row:

| Placeholder | Quotation sheet (unchanged) | OPR sheet |
|---|---|---|
| `${compName}` (shown under "Customer Name", P4a) | `Quotation.company` | `Sales Order.company` of `opr.sales_order`. The OPR has no `company` field. |
| `${project}` | `Quotation.project` | `opr.project` (P4b) |
| `${qNo}` | `Quotation.name` | The traced quotations, comma-separated (P4b) |
| `${curUser}` | the text `Current User` | the same (P4a) |

The traced quotations come from the parents of the `Quotation Item` rows the
resolver matched. In practice this is a `select distinct parent` on the matched
cart items. When the resolver falls back to the header-level link, it is
`Sales Order.quotation_reference`.

**`OPR No.`** (P4): in all eight layouts, header row 2 has 32 cells, with
`${qNo}` at index 13 and indexes 14–16 empty before `Prepared By:`. When
`opr_no` is given, `build_workbook` sets index 14 to `OPR No.` and index 15 to
the OPR name after the header placeholders are filled in. On the Quotation path
`opr_no` is `None`, so its header is unchanged. If a future layout has
something in those cells, the builder raises an error rather than overwrite it.

### 4. Replace on regenerate (P5, P5a)

`save_sheet` follows the order from the ADR-0001 amendment of 2026-10-29:

1. Build the workbook in memory (§2). If this fails, the earlier sheet stays in
   place.
2. `delete_existing_attachment(doc_type, doc_name, file_name)`, the same
   shared helper the BOQ uses. It matches
   `^Production Sheet_<name>[0-9a-f]*\.xlsx$` among the document's own
   attachments, so a document whose name is a prefix of another
   (`QTN-26-0016` / `QTN-26-0016-1`) cannot remove its neighbour's sheet.
3. Insert a new `File` with `content=<bytes>`, `is_private=1`,
   `attached_to_doctype` and `attached_to_name`. Frappe writes the file itself.
   Nothing writes straight into `/private/files` any more, which ends the
   problem of the first attachment's URL being overwritten.

The old rows are deleted **before** the new file is written. If they were deleted
afterwards, `File.on_trash` (`_delete_file_on_disk`) could remove a file on
disk that the new row has just started using.

File name: `Production Sheet_<OPR name>.xlsx` for the OPR, and unchanged for the
Quotation.

### 5. Client button (P6, P6a)

In the `opr_controller` Client Script, inside `refresh`, after the
`if(old) return;` guard and next to BOQ:

```js
frm.add_custom_button(__('Production Sheet'), function () { create_production_sheet(frm); }, 'Create');
```

`create_production_sheet` calls `btb_cvs_support.api.opr_production_sheet.provide`
with a freeze message. It then:

- shows the skipped rows in the same dialog format as the OPR `create_boq`,
  titled "Production Sheet created without some rows" or "Nothing to generate"
- downloads `file_url` with a temporary `<a download>` element, as the Quotation
  form's `download_generated` does
- reloads the form so the attachment appears.

No tab is opened, because Excel files are downloaded, not shown. As in
ADR-0001 §5, both the fixture and the live row are updated, and the fixture is
hand-spliced.

### 6. Micro-switch fix (P7)

```python
if('limitSwitchRequired' in features and features['limitSwitchRequired']['value'] == 'Yes'):
    qty = Decimal(features['cartQty']['value'])
```

Everything else in that branch stays: `noOfSections × qty`, returned as a
string. The fix applies to both the Quotation and the OPR sheets, in the detail
column and the totals.

## Alternatives considered

- **A new JSON layout set for the OPR.** That would mean eight more header
  strings, all identical except for one cell. Adding the cell in code keeps one
  layout file and leaves the Quotation header unchanged.
- **Writing `OPR No.` into the shared JSON.** The Quotation sheet would then show
  an empty `OPR No.` label. Rejected because it changes the Quotation output for
  no gain.
- **One sheet row per OPR row** instead of adding them up (P1a). Rejected: the
  same Tag Ref would appear twice, and the totals would no longer match the BOQ.
- **Blocking generation when any row is untraced.** Rejected in favour of
  matching the BOQ (P2).

## Consequences

- An OPR gets a Production Sheet sized to its release. This should replace
  today's hand-attached Quotation sheets, which show the full quotation quantity.
- **The Quotation Production Sheet changes in two ways that users will see:**
  - Generating again removes the earlier sheet (P5a). Earlier versions are no
    longer kept.
  - The CFD `# of Micro-Switch Package` column and its total now show real
    counts for dampers with a limit switch (P7). Quotes generated before the
    release keep their old, wrong files until someone generates them again.
- The workbook's layout, sheet names and every value except the micro-switch
  column are unchanged for the Quotation. §Verification checks this.
- Sheets made from draft OPRs look final (P6b), which the stakeholder accepted.

## Open questions

1. **Old `… (n).xlsx` rows and the overwritten URLs.** Replace leaves them alone
   (Out of scope). Should a one-off clean-up remove superseded Production Sheet
   attachments on Quotations, keeping the latest per quote? Nothing is planned
   until the stakeholder asks for it.
2. **Hand-attached Quotation sheets on OPRs** (about 1,770 on the four site
   copies). Leave them as history (the default), or tell users that the OPR
   button replaces the manual step? This is a communication question, not code.

## Verification plan

Run on all four CVS site copies (cvsuae, cvsqatarprod, cvsqatar, cvsksa) and on
dev. Do not restore cvstest.

1. **Quotation sheet baseline.** Before the change, generate the Production
   Sheet for a set of quotes that covers all eight families, including CFD
   quotes with Limit Switch = Yes. Save the workbooks.
2. **Quotation sheet regression.** After the change, generate them again and
   compare cell by cell. The only expected difference is the CFD micro-switch
   column and its total.
3. **Micro-switch check (P7a).** For each CFD quote in (1) that has Limit
   Switch = Yes, the micro-switch total must equal the BOQ quantity of item
   2290035 on the same quote.
4. **OPR sheet against the OPR BOQ.** For OPRs with partial releases, each
   sheet row's `Qty` must equal the OPR row quantity, added up per cart item.
   The micro-switch total must equal the OPR BOQ's 2290035 quantity.
5. **Header.** `OPR No.` and the OPR name sit at row 2, columns O–P.
   `Quote No.` holds the traced quote(s), `Project` the OPR project, and
   `Customer Name` the Sales Order's company.
6. **Untraced rows.** For an OPR that has a hand-keyed Sales Order line, the
   sheet is created without that row and the warning names it. When no row
   traces, no file is created and "Nothing to generate" is shown.
7. **Replace.** Generating twice leaves exactly one `Production Sheet_<OPR>`
   attachment on the OPR, and one current sheet on the Quotation. A neighbour
   with a prefix name (`QTN-…-1`) and the hand-attached `Production Sheet_QTN-…`
   files on the OPR are not touched.
8. **Failure.** If the build fails, for example because of a model with a
   broken formula, the earlier sheet is left in place.
9. **Worker reuse.** In the same process, generate a Quotation sheet, then an
   OPR sheet from a different quote, then the first Quotation again. The third
   workbook must equal the first, which shows the `subCategoryMap` fix works.
10. **Client.** The button appears under Create on new OPRs at every workflow
    state, not on legacy OPRs (pre-2025-03-20), and the download starts.

## Verification results (2026-12-05)

Run with the harness in the session scratchpad on cvsuae, cvsqatarprod,
cvsqatar and cvsksa. Every OPR and Quotation run was rolled back, so the site
copies were not changed.

| # | Result |
|---|---|
| 1–2 | 73 quotation workbooks, covering all families with quotes on each site (FRAD on cvsqatar only), compared cell by cell before and after. The only differences are in the CFD `# of Micro-Switch Package` column and its total, on the 16 quotes with Limit Switch = Yes. Sheet names, headers and every other cell are identical. |
| 3 | On all 16 quotes the micro-switch total was 0 before and now equals the BOQ quantity of item 2290035 (from 7 to 3,443). |
| 4 | 30 OPRs pass: 25 picked for traced rows and partial releases, plus 5 on cvsuae with limit switches. Sheet quantity = the OPR row quantities, for example KSA-SO-00536 released as 5 + 113 = 118. Micro-switch totals match the OPR BOQ (108, 31, 51, 22, 43). |
| 5 | Header checked on every sheet: `OPR No.` and the OPR name in O2–P2, the traced quote in `Quote No.`, the OPR project, and the Sales Order company. |
| 6 | OPRs with untraced rows produce the sheet without them and list them (for example OPR-26-02911: 12 traced, 12 skipped). OPRs whose cart items no longer exist return "Nothing to generate". |
| 7 | Generating twice leaves one sheet on the OPR and one on the Quotation. The prefix neighbour (QTN-26-1522 / QTN-26-1522-1) and the hand-attached `Production Sheet_QTN-…` files on OPRs are untouched. On cvsqatarprod, 1,513 of the 1,664 existing quotation sheet rows match the replace pattern. The other 151 (`(n)` names, and sheets named after a different quote) are left alone (Open question 1). |
| 8 | A simulated failure while building leaves the earlier sheet and its content in place. |
| 9 | Quote → OPR sheet from another quote → same quote again gives identical cells. |
| 10 | Client script spliced into the `opr_controller` fixture and syntax-checked. **Not yet clicked in the browser**: the live `tabClient Script` row updates on `bench migrate`. |
