# 9. Bills to pay (who we owe) and company payments

Shown in the menu as **Bills to pay** (Payables and billing section; code and hash still say payables). Older text below may say "Payables"; it means this page. The vendor page is now called **Trades and suppliers**.

Tab **Bills to pay** (`#payables`), after Invoice review. Reads every budget's **current version**; writes only payment rows,
invoice dates, and `store.coPays`. Everything goes through `persist()`, so the yellow bar, "See what changed",
Discard and Undo work as everywhere else.

## 9.1 Money rules
| Figure | Rule |
|---|---|
| Invoice owed | `amt − Σ payments with inv = invoice id` (`invPaidOf`) |
| We owe vendors (tile) | Added up from the vendors listed (bug V3): Σ over vendors still owed of (open invoices − that vendor's own unmatched payments) = "Listed below" with no filter. Same figure on Home and the Bills and invoices strip (`payModel().total`). Sub-line: "$X on unpaid invoices, less $Y already paid without an invoice number" (vendors still owed only). Never netted in, each its own line (`payOweNotes`): "Not included: $A typed as an actual cost with no invoice (N budget lines)" (line actual − its invoices, less payments with no vendor on that line), "Not taken off: N vendor paid too much, $Z", "Not taken off: $W paid with no vendor name". The old net figure (all actuals − all payments, = the Budget page "Still owed" tile summed) is kept as `payModel().net` |
| Vendor owed | its open-invoice owed − its unmatched payments. An unmatched payment belongs to a vendor when `p.vendor` is set, else when its reference or note contains the vendor name, or a name it had before a rename / merge (`store.vendorAlias`, bug V1) (case-insensitive) → pill "matched by note" |
| Overpaid vendor | shown in red "they owe us", no Record payment. Neither the list total nor the tile takes it off |
| Payments no vendor can be found for | listed under "Payments not matched to a vendor" |
| Age | days since invoice date. "Older than 30 days" takes unmatched payments off each vendor's oldest invoices first. No date → "No date" + "Add date" (writes the invoice date) |

## 9.2 Page
Tiles: We owe in total · Older than 30 days · Vendors we owe · Paid this month · Company payments this month.
Filters: project/budget, search (vendor / invoice no.), age (All / 0–30 / 31–60 / Over 60 / No date), type; on
phones behind "Filters (n)". "Needs a look" chips (spellings, no date, overpaid, unmatched). List by vendor
(default) or by project; sort cycles most owed / oldest / A to Z. A vendor opens to its invoices (project · budget
line · invoice no. · date + age · invoice · paid · owed · Pay · Open in budget ↗); cards on phones.
"Same vendor, 2 spellings?" (same `vKey`) links to Vendors (`#vendors`), which owns merging.
"Download list (CSV)" saves the filtered list (with unmatched rows and a total) via `coSave`. A text cell starting with
= + - @ (or tab / return) gets a leading apostrophe so a spreadsheet never runs it as a formula; plain numbers stay as they are (bug V5).
The company bar ("Showing") names the budget when filtered, else "Whole company · all projects"; every other company page resets it (bug V6).

## 9.3 Record payment
From a vendor (all open invoices ticked) or a row's Pay (that invoice only). Date, method (app list minus "Not
recorded"), reference, amount prefilled with what is owed. The amount splits oldest first; per-invoice amounts
editable; can span budgets; the dialog lists which budget lines get written. Above what is owed is blocked unless
"Pay more than owed" (box-only) is ticked; the extra becomes an unmatched row with `vendor`. A row typed above what its
invoice owes pays that invoice in full and the rest joins the extra (bug V2). Invoices with no vendor name: the extra row
gets no `vendor` (never "(No vendor)", bug V8). Each row:
`{id, date, method, amt, ref, inv, grp}` (`grp` shared by one cheque). Paid invoices stay visible as
"Paid · not saved yet" until saved. Diff line: "Payment $X to Vendor for INV …, Budget · Line".

## 9.4 Apply to invoices
For an unmatched lump payment: preview first; offers that vendor's open invoices **on the same budget line**,
oldest first. The lump row is reduced; new rows get `inv` and `from` = lump id; a row reduced to 0 is removed.
Line totals never change.

## 9.5 Budget hook
"See who we owe →" inside the Budget page "Still owed on invoices" tile (only when the budget has invoices) opens
Payables filtered to that budget, with "← Back to Budget" and "Show all projects".

## 9.5b Links and change count
`payOpenFor({vendor, budgetId, back, backLabel})` opens Payables filtered (used by the Budget tile and Vendors "See in Payables"), with "← Back to …"; the company bar shows the budget name when filtered. "Vendor details" / "Review on the Vendors page" open the vendor card / clean-up view. One action = one line in "See what changed": the readable Payables line replaces the generic Budget lines it created (wrapper around `diffStores`).

## 9.6 Company payments (`store.coPays`)
Spending not tied to a project or invoice (office rent, insurance, software / phone, vehicle & fuel, professional
fees, wages & contractors, marketing, bank & interest, other). Card below the list, grouped by month (newest first)
with monthly total and GST, search, category filter. Add / Edit / Delete (asks first) in the shared dialog: date,
paid to (suggestions from known vendors), category, amount incl. GST, GST (default amt × 5/105, shown as a hint),
method, reference, note. Not part of We owe. Shown on the vendor card (Vendors) and in the Company backup sheet.

Tests: `tests/payables_test.py` in the build workspace (193 checks).

## 9.7 Bulk payments checked against invoices (statement check)
One cheque often pays several invoices, so the payment has no invoice number. For every vendor on a budget line that has
such payments (`payStmtLine` / `payStatements`): total of its real invoices vs total paid (tied + bulk). Results: Matched,
Paid more than invoiced (invoices missing), Still owed. Estimates and "Missing ..." placeholders on the line count as
"expected, no invoice yet": they cover the overpaid amount and are never added to the invoices, so nothing is counted twice.
Each placeholder belongs to one vendor only (bug V7): its own vendor when that vendor has bulk payments on the line; a
"Missing ..." placeholder of no such vendor goes to the vendor paid most over its invoices.
Shown as a card on Payables, a "Needs a look" chip for mismatches, and a box in the line's Invoices & payments window.

## 9.8 One-time data patches (`store.seedPatch`)
An update copied from the team's invoice sheet is handed over as guarded ops (`set`, `del`, `add`, `pay`, `setpay`, `line`)
and applied to the latest version as unsaved changes; an op whose target is missing or changed is skipped. Applied ids are
kept in `store.patched`. A combined sheet row (many invoices in one row) becomes one invoice with `combined:true` and the
known invoice numbers in its note.

Payment badges (Invoice / Payment / Not linked, status pill) on the vendor invoice rows: see [08-ui.md](08-ui.md#payment-badges).
