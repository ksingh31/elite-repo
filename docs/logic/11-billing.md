# 11. Client invoices (customer invoices)

Shown in the menu as **Client invoices** (Payables and billing section; code and hash still say billing).

Tab **Client invoices** (`#billing`), after Trades and suppliers. For small jobs and after-sale
upgrades. Data in `store.billing` (see data-model). Never writes to budgets.

## 11.1 List
Tiles (each filters, click again clears): Outstanding · Overdue · Paid this month · To send. Chips: All / To send /
Sent / Overdue / Paid / Void; search. Table on desktop, cards under 900 px; each row shows its next step (Finish /
Send / Record payment / Remind). Drafts first, then numbers newest first.

## 11.2 Status (worked out, never stored)
Draft (no number) · Issued (not sent) · Sent · Partly paid · Paid · Overdue (issued or sent, owing > 0, past due) ·
Void. An issued-but-never-sent invoice offers Send, not Remind.

## 11.3 Editor (drafts only)
Customer (saved, or add new inline; Edit details), job, optional project, invoice date, terms (Due on receipt /
Net 15 / Net 30) → due date, lines qty × unit price, "Add from approved buyer upgrades" (budgets' upgrades with
`by:'Buyer'` and `status:'Approved'`; budget amounts include GST, so unit price = amount / 1.05 when GST is on, with
a note; upgrades already on an invoice are disabled), GST 5% (box-only) with GST number shown, notes, how to pay
(`null` = company default; frozen at Issue). The header says which number it will get. Leaving: an untouched new
draft is dropped; otherwise "Keep changes and close" / "Undo my changes and close" / "Go back".

## 11.4 Numbers
`PREFIX-YYYY-NNNN` (e.g. EC-2026-0001), per-year counter in `settings.counters`, year = year of issue. Given only
at Issue, skipping any number already used; never reused; a void keeps its number. Only drafts can be deleted.
Prefix locks after the first issue. Each device also keeps the highest number it issued per year (localStorage `ec-bill-hw`); the next number is max(counter, highest in store, that mark) + 1, so a number is never reused even if a failed save is discarded (that number is then skipped).
Two people (bug log C1, module `bilsend`): right before numbering, a save in progress is waited for and the next number is
worked out again from the newest copy on the page; if it is not the number the question showed, the question is shown
again with the new number. After a reload / merge, an invoice numbered on this device whose number another invoice in
the team copy already has, and that was never sent and has no payment, takes the next free number (history
`{t:'renumbered', at, from, no}`, "Number changed from … to …", warning toast). Any other two non-void invoices with one
number are flagged ("Same number twice" in the list, a red note above the list and on the invoice) and the first Send of
such an invoice opens "Give EC-… its own number first" (Fix a mistake) instead of the Send window.

## 11.5 Issue
Confirm dialog: the number is permanent, and issuing saves all unsaved changes for the team now. Needs company
name, address and (with GST) GST number, else Billing settings opens with those fields highlighted. Then: assign
number, freeze `issuedWith` (company + customer), history `issued`, `persist()`, `await saveTeam()` when the
artifact runtime exists (else "Saved on this device only; click Save for team"), then the Send dialog. If the team save fails, Send does not open; a red banner "EC-… is issued but NOT saved for the team yet" with its own Save for team button stays on the invoice and the list until a save works or Discard.

## 11.6 Fix a mistake / Void
Issued invoices cannot be edited. Not offered once payments exist. "Fix a mistake" voids and opens a linked draft
copy (`replaces` / `replacedBy`, both logged), which gets a new number when issued.

## 11.7 PDF
Own small Letter-size writer (Helvetica / Helvetica-Bold), reusing the app's `pdfW`, `pdfWrap`, `winA`: company
block, INVOICE, no. / date / due / terms, Bill to, Job, lines, subtotal / GST / total, Amount due box, How to pay,
notes, footer with GST no. and "Page x of y". PAID / VOID / DRAFT stamps. Long invoices continue with the table
header repeated. Download via `coSave`; on-screen HTML preview of the same layout.

## 11.8 Send, resend, reminder, receipt
To, + Add CC, Subject and Message from templates (fill-in words {name} {no} {amount} {due} {job} {company}
{howtopay}), PDF chip with Preview. "Send from my email" = download the PDF + open a `mailto:` draft; "Just
download the PDF"; "Copy the message instead". Step 2 asks "Did the email go out?"; only "Yes, mark as sent" writes
history `{t:'sent'|'resent'|'reminder'|'receipt', at, to, cc, subject, body, paidThen}`. "View what was sent"
redraws the frozen invoice with the paid amount at that time and the exact message (no PDF bytes stored).
Templates are stored only once edited (defaults at read time).
To is the client's email as it is now in the client list (bug log C5), not the copy frozen in `issuedWith`.
History dates of sends (`at` time stamps) are shown on the user's own calendar day, not the UTC day (C9).

## 11.9 Payments
Amount (default owing), date, method, reference; partial allowed; more than owing blocked; can open the receipt
send after. Removing a payment asks first and is logged.

## 11.10 Settings
Next-number preview per year, prefix lock, company details, how-to-pay defaults, the four templates with fill-in
words and reset.

## 11.10a Company logo
Billing settings > Company details > **Upload logo…** (PNG / JPG / WebP from the device). The picture is redrawn on
white at most 480 × 240 px and kept once as a small JPEG in `billing.logos[key]`; `settings.company.logo` = key (+
`logoW`, `logoH`). `issuedWith.company` copies only the key, so an issued invoice keeps its logo and the picture is
not duplicated; a replaced logo is dropped unless an issued invoice still uses it. Printed top left on the HTML
preview and embedded in the PDF as a `/DCTDecode` image. The invoice also has a navy band at the top and shaded
alternate rows.

## 11.11 Budget hook
In a budget line's upgrade panel (latest version only): Buyer + Approved → "Bill this upgrade" (new draft: blank
customer, job = upgrade name, linked project, the line with `src`). Already billed → "In draft invoice …" /
"Billed on EC-…" link. Quoted → "Can be billed once approved". Builder → nothing. Asks to save or discard first
when there are unsaved changes.

Known gaps: "Undo my changes" does not remove a customer added during that edit; no logo; history has no user
name. Tests: `tests/billing_test.py` in the build workspace (237 checks).

Newer: autosave, Drive backup, Gmail send, Resend / Send reminder / Mark as sent and the invoice reply check are in
[15-client-invoice-email.md](15-client-invoice-email.md). Payments on client invoices use the payment badges
([08-ui.md](08-ui.md#payment-badges)).
