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

## 11.2a Money (bug log C7 C8 C13)
Line amount = quantity × unit price rounded once to the cent; subtotal = sum of line cents; GST = subtotal × rate
rounded to the cent; all in whole cents (half a cent rounds away from zero, after float noise is cleaned, so a $20.70
line gives GST $1.04 and 1.5 × $0.15 gives $0.23). Quantity and unit price keep up to 4 decimals as typed (1,000 ×
$2.125 = $2,125.00; 0.333 h × $90 = $29.97) and are shown that way in the editor, the invoice and the PDF. Invoices
numbered from now on get `cents: 1` at Issue (additive). An invoice numbered before (no `cents`) keeps the old
arithmetic (each step `Math.round(x*100)/100`) so it shows the totals it was issued with. `bilTot` is the one total
used everywhere: list, detail, PDF, emails, Home "Customers owe us", the invoices strip, "See what changed" and the
Drive sheet (GST rate 0 stays 0).

## 11.3 Editor (drafts only)
Customer (saved, or add new inline; Edit details), job, optional project, invoice date, terms (Due on receipt /
Net 15 / Net 30) → due date, lines qty × unit price, "Add from approved buyer upgrades" (budgets' upgrades with
`by:'Buyer'` and `status:'Approved'`; budget amounts include GST, so unit price = amount / 1.05 when GST is on, with
a note; upgrades already on an invoice are disabled), GST 5% (box-only) with GST number shown, notes, how to pay
(`null` = company default; frozen at Issue). The header says which number it will get. Leaving: an untouched new
draft is dropped; otherwise "Keep changes and close" / "Undo my changes and close" / "Go back".

## 11.4 Numbers
`PREFIX-YYYY-NNNN` (e.g. EC-2026-0001), per-year counter in `settings.counters`, year = year of issue on the user's own calendar (`today()` = `localDay()`, retest R28: on Dec 31 in the evening in Alberta it is still this year's number). Given only
at Issue, skipping any number already used; never reused; a void keeps its number. Only drafts can be deleted.
Prefix locks after the first issue. Each device also keeps the highest number it issued per year (localStorage `ec-bill-hw`); the next number is max(counter, highest in store, that mark) + 1, so a number is never reused even if a failed save is discarded (that number is then skipped).
Two people (bug log C1, module `bilsend`): right before numbering, a save in progress is waited for and the next number is
worked out again from the newest copy on the page; if it is not the number the question showed, the question is shown
again with the new number. After a reload / merge, an invoice numbered on this device whose number another invoice in
the team copy already has, and that was never sent and has no payment, takes the next free number (history
`{t:'renumbered', at, from, no}`, "Number changed from … to …", warning toast). Any other two non-void invoices with one
number are flagged ("Same number twice" in the list, a red note above the list and on the invoice) and the first Send of
such an invoice opens "Give EC-… its own number first" (Fix a mistake) instead of the Send window.
Two people pressing Finish at the same moment (retest R2, module `bilsend`):
* **Room claim before numbering.** With other people on the page (room presence), Finish first announces the number it is
  about to use (`presence.claims.bilno = {v:no, at, tab, ttl:90 s}`, sent with the presence note) and waits 1.5 s
  ("Checking…"). Someone else claimed the same number first (earlier `at`, then the lower tab id): nothing is numbered and
  the question comes back with the next number and a red note "Someone else is finishing an invoice as EC-… right now.
  This one gets EC-… instead." The next number also skips numbers others here have claimed. Alone on the page: no wait.
* **The merge treats it as a clash.** Every merge (`sync.js syPost` → `bsnMergeClash`: a reload onto a newer team copy,
  our save replaced by an older copy, another tab's save) looks for two non-void invoices with one number where one of
  them has that number in the team copy: the team copy's keeps it; the other (never sent, no payment) gets the next free
  number, the year's counter moves on, history `{t:'renumbered', at, from, no}` (issued history kept), a "Please check"
  note in the banner and the toast "EC-… was already used by a teammate's invoice, so your invoice is now EC-…. … Press
  Save for team to keep it." A sent or paid one keeps its number and is flagged as above.

A **restore point** (retest R19) never takes back a number: loading one keeps every client invoice that is numbered now
(in this copy or the team copy) as it is now (number, history, payments, its client), and each year's counter keeps the
higher value; drafts are restored as before. The message adds "Client invoices numbered since then (N) are kept as they
are now, so no number is used twice."

## 11.5 Issue
Confirm dialog: the number is permanent, and issuing saves all unsaved changes for the team now. Needs company
name, address and (with GST) GST number, else Billing settings opens with those fields highlighted. Then: assign
number, freeze `issuedWith` (company + customer), history `issued`, `persist()`, `await saveTeam()` when the
artifact runtime exists (else "Saved on this device only; click Save for team"), then the Send dialog. If the team save fails, Send does not open; a red banner "EC-… is issued but NOT saved for the team yet" with its own Save for team button stays on the invoice and the list until a save works or Discard.

## 11.6 Fix a mistake / Void
Issued invoices cannot be edited. Not offered once payments exist. "Fix a mistake" voids and opens a linked draft
copy (`replaces` / `replacedBy`, both logged), which gets a new number when issued. Deleting that copy asks "Delete
this corrected copy?", says the original stays void and nothing is billed for the job, and offers **Keep the copy**
(the cancel button) or **Delete the copy** (C12).

## 11.7 PDF
Own small Letter-size writer (Helvetica / Helvetica-Bold), reusing the app's `pdfW`, `pdfWrap`, `winA`: company
block, INVOICE, no. / date / due / terms, Bill to, Job, lines, subtotal / GST / total, Amount due box, How to pay,
notes, footer with GST no. and "Page x of y". PAID / VOID / DRAFT stamps. Long invoices continue with the table
header repeated. Download via `coSave`; on-screen HTML preview of the same layout. When more was paid than the total,
an "Overpaid / credit $X" line is printed under Amount due ($0.00) (C6).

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
Overpaid (C6: two people record the same payment; each saw it still owing, and the merge after the reload keeps both):
the invoice stays Paid with an "Overpaid" pill, the list (table and phone card) shows "Overpaid / credit $X" under
the total, the detail shows an "Overpaid / credit" tile instead of "Still owing" and a red note, and payments with the
same amount and the same date received are each flagged "Possible duplicate". Nothing is changed automatically.

## 11.10 Settings
Next-number preview per year, prefix lock, company details, how-to-pay defaults, the four templates with fill-in
words and reset.

## 11.10a Company logo
Only a picture data URL (`data:image/png|jpeg|webp;base64,…`) is used; any other value in the shared data or a restored
backup is ignored and nothing is drawn, and the value is escaped where it is printed (C11).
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
