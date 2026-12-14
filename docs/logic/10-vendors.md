# 10. Vendors directory

Tab **Vendors** (`#vendors`), after Payables. The directory is **built automatically** from vendor names on invoices
(all budgets, current version, `allInvs()` / `vCanon`), `p.vendor` on payments, and `store.coPays[].vendor`.
`store.vendors[]` only holds optional details. Type = the record's type, else the most common invoice kind.

## 10.1 List
Tiles: Vendors · Invoiced · Paid (includes company payments) · Unpaid invoices (warn colour, "See Bills to pay"). Unpaid
invoices adds only vendors still owed on their invoices (invoiced − payments tied to them); overpaid vendors are a separate
"Not taken off" line (bug V4).
Purple "Tidy up names" strip with counts and "Review and fix". Search: name, trade, contact, tag, old spelling.
Sort from the select or column headers. Chips: All / Trade / Material / Service / Other / Owed money (sorts by most
owed) / Needs review, plus "Show archived". Desktop table; phone cards 10 first (25 on desktop), then "Show all".
Owed = invoice − payments tied to it. Unmatched payments are shown separately, never subtracted (same as Budget).
A payment without `p.vendor` is attributed when the first part of its reference is exactly a known vendor name;
the card says so.

Project filter (select "Project", shown when there are 2+ budgets): tiles, chips and rows show only invoices and
payments in that budget (company payments left out); "Show all projects" resets; the company bar names the project.
The vendor card and dialogs always show all projects.

## 10.2 Vendor card
Header (name, type, tags, flags, what they do = 2 most-used budget lines, projects, last invoice, "Also written
as"); Call / Text / Email only when saved; WCB / insurance warnings (red expired, amber within 30 days); tiles;
Contact & paperwork (Edit); By project; Invoices (newest first, 6 then Show all, chip Not fully paid, Open in
budget → `openInBudget`); unmatched payments; Payments (collapsed); Company payments.
More: Rename everywhere, Merge with another vendor, placeholder, Archive / bring back, Delete record (only when no
invoice or payment uses the name). "‹ All vendors" and browser Back return focus to the vendor's row.

## 10.3 Add / Edit details
Shared dialog; only the name is required. Typing an existing name shows "already in your list · Open it". Closing
with typed text asks Save / Discard / Go back.

## 10.4 Clean-up (four collapsed groups)
1. Same name written differently: same `vKey`.
2. Might be the same company: share the first two words, one name contains the other, or edit distance ≤ 2 on keys.
3. Looks misspelled: edit distance 1–2 to a much more used vendor key (rule-based, no fixed list).
4. Not a real vendor?: names containing missing, added by, estimate, unknown, test, tbd, or empty.
Answers are remembered: "these are different" → `store.vendorNotSame`; "name is correct" / "real vendor" → flags
on the record.

## 10.5 Merge / rename (one mechanism)
Tick names (box-only), choose the name to keep; the dialog states how many invoices and payments in which budgets
(and older versions) change. Confirm rewrites `iv.vendor` in all versions of all budgets, `p.vendor`,
`coPays[].vendor`; payments matched to a vendor only by their note keep matching through the alias (bug V1, the payment is not changed); merges saved records (kept values win, blanks filled, tags combined, old names into `aka`); sets
`store.vendorAlias[old] = kept` (loops prevented). "Merge all" for exact-key groups asks first and keeps the
spelling used on most invoices. Diff lines: Merged / Renamed (with counts), Edited details, Added, Archived, etc.

## 10.6 Hooks into existing screens
* Invoices & payments window: the vendor name on each invoice is a link → `closePay()` and open the vendor card.
* Add invoice: one hint line under `#in-vendor`: "Saved vendor · Type · N invoices · $X owed" / "Did you mean
  **Name**? Use this name" / "New vendor — it will appear in Vendors".
* Archived and placeholder vendors are left out of suggestions, including the `vendlist` datalist.

Not done: an archived vendor is not brought back automatically when a new invoice uses it.
Tests: `tests/vendors_test.py` in the build workspace (259 checks).


**Not a real vendor? cards** list the invoices behind each note (line · date · budget, amount; top 4) with a link to the vendor card for all of them, and order the choices: Type the real vendor name… / Mark as placeholder / It is a real vendor.

Each invoice row in a **Not a real vendor?** card has **Set vendor…** (inline box with vendor suggestions; Enter saves, Esc cancels; changes only that invoice's `vendor`, stays on the page) and **Open in budget**.

Payment badges (Invoice / Payment / Not linked, status pill) on the vendor card: see [08-ui.md](08-ui.md#payment-badges).
