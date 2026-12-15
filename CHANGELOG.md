# Changelog

## 2026-12-14 — Opening the planner no longer shows Gmail enquiries as unsaved (batch openfix: O1–O4)
- O1: enquiries the automatic Gmail check finds are saved for the team on their own even when the host hands the page
  its save connection late (the on-open save keeps waiting for it; a 15 s safety net saves any enquiry change that has
  no save planned, running or failed). The check no longer leaves a "recheck" bookkeeping change for the next open.
- O2: the check changes an enquiry only for a really new email (nothing is rewritten on records with nothing new); a
  reply sent from here and read back from Gmail replaces its local copy instead of being added twice; a new Gmail
  enquiry's id comes from its Gmail conversation and its notes / times from the emails, so two devices make the same
  record; two people opening at once: only one reads Gmail (room claim, like the morning run).
- O3: the pill leaves "Saving…" after every automatic save (saved, nothing to save, refused, failed, timed out) — checked.
- O4: what the app changes by itself (Gmail check, morning run, automatic Typeform sync / reply checks, the daily client
  invoice reply check) is not counted as the person's own unsaved change: no yellow bar or pill count for it, leaving
  and Discard ask only about own edits; the yellow bar names the page when the own edits are on another page
  ("1 unsaved change on Job budget"); See what changed lists everything grouped by page, background lines marked
  "Found in Gmail, saving automatically" (new module mods/bgchg; device note localStorage ec-bg).
- Tests: `tests/fix_openfix_test.py`.

## 2026-12-14 — Search that takes you to the box (UI batch uisearch: UI1, UI14)
- UI1: the budget search and Find go to the exact box (amount cell, line row, category row, invoice / payment card or
  Activity row) and mark it, one at a time; "3 of 7" bar with Previous / Next; Enter / Down and Shift+Enter / Up;
  focus moves to the marked box with an aria-live "Match 3 of 7, Framing amount"; phones open the folded line and
  category; "/" and Ctrl+F put the cursor in search (not while typing in a field); last 5 searches on this device only;
  Find results grouped by type with the typed words in bold. Esc in Find now also clears its search.
- UI14: "No lines match “roofng”. Did you mean Roofing?" in the budget search, Find and the invoices and payments
  window search; empty filters say why and offer Show all lines / Search all lines / Show all categories.
- Tests: `tests/ui_uisearch_test.py`.

## 2026-12-14 — Undo, keyboard entry, line history, empty states (UI batch uiedit: UI6 UI10 UI13 UI14)
- UI6: Undo on the message after every delete and bulk change (invoices, payments, versions, budgets, projects, vendors,
  vendor merges, company payments, client invoice drafts / payments, Mark ... finished, Bills to pay bulk payments); the
  typed "delete" only for a large delete (a budget or project, $25,000 or more, more than 5 entries). Undo is an ordinary
  unsaved edit and saves / merges like one.
- UI10: Enter adds the invoice / Money in / out entry / budget line and puts the cursor in a new empty row; New invoice
  Tab order Vendor -> Invoice no. -> Amount -> Date.
- UI13: line History (who changed the budget amount, from what to what, when; last 20; `item.amtLog`, additive).
- UI14: empty budget, empty category, no vendors, no supplier invoices say why and what to do.
- Tests: `tests/ui_uiedit_test.py`; fix_budact_test, inv_test and gtab_test type "delete" only when it is asked (small
  deletes are now plain Delete / Cancel).

## 2026-12-14 — Saving and working together, made visible (UI batch uisave: UI2 UI5 UI11 UI12)
- UI2: the header pill is the one save status: "All changes saved · 4:12 pm", "Unsaved changes (3)", "Saving…",
  "Couldn’t save, try again" (also on the yellow bar; the pill retries).
- UI5: "Ana is editing Framing" at the top and a tag on the line (presence carries name + what is being edited); a name
  is asked once, on the device, only when someone else is here.
- UI11: a page open 3 hours (or left behind a colleague's save) says "This page is out of date, reload to get the
  latest"; Reload keeps unsaved changes.
- UI12: "Ana saved 2 minutes ago" with what that save changed (carried in the published page's meta).
- Tests: `tests/ui_uisave_test.py`; pill wording checks in older tests now use startswith (time / count added);
  "Someone else saved changes" / "Ana Test saved changes" checks now "... saved".

## 2026-12-14 — Merge and recovery (retest batch rmerge: R5 R6 R7 R9 R10 R14 R15)
- R5: "Your last save was replaced" goes through the same merge: values someone changed after the save are listed
  (Yours / Theirs, Use theirs) instead of being overwritten without asking.
- R6 / R9: the last save keeps an outline of the copy it was built on; the recovery merge gets it as the base, so
  invoices / payments added to a version that a new version made old are copied to the current one.
- R7: Delete it again for a budget also stops its projects using it; link fields have plain names (no "financing").
- R10: Manage item types refused as out of date closes its window so Load their version can be reached; multiuser_test
  M7 R10 is now a real check (stopped, then merged).
- R14: the "replaced" note is kept on the device until Close / save / discard.
- R15: Invoiced on a line with invoices is left out of the "changed after you saved" list.
- Reload (fix_save_test C4): a device draft / restore point written just before a reload could be dropped by Chromium;
  it is mirrored in sessionStorage and put back. fix_save_test C4 uses its original steps again.
- Tests: `tests/fix_rmerge_test.py`.

## 2026-12-14 — Save messages and forms (retest batch rforms: R8 R16 R17 R18 R24 R25)
- R8: every open form keeps its half-typed text over a colleague's save (any #comodal / #qmodal window by replaying
  its opener, page forms, Money in / out mode, New invoice credit note, New version name).
- R16: a red (refused) amount blocks Save for team (scrolled to, highlighted, focused); leaving asks first.
- R17: "Press Save for team" said once; failure messages cleared by a successful save; "within 15 seconds"; the
  "someone saved" note names the person (Sales "Who are you?" name in presence).
- R18: failure messages use the warning / error style (explicit kinds + status() safety net).
- R24: phones with a window open: messages at the top of the visible screen, above the keyboard.
- R25: the Undo message stays 10 s and pauses on hover / focus.
- Tests: `tests/fix_rforms_test.py`; `multiuser_test` R8 checks are real checks now.

## 2026-12-14 — Presence and stale check (retest batch rsync: R1 R3 R4 R11 R12 R13)
- R1: after a save the saver announces the new copy (ver + chain), also from a tab that follows the save; a colleague's
  out-of-date save is refused instead of wiping the change (2 and 3 people).
- R3: copies heard of are kept and passed on in the room, so the check works after the saver closed; when nobody could
  know, the person whose save replaced another is told too.
- R4: a refused save shows an error-style note with "Load their version" (changes kept, put back on top after the reload).
- R11: the app code carries a build id; a page opened before newer code was published can't save (changes kept, Reload).
- R3 (follow-up): what the room says is read on its `onPeers` signal as well as every second: a copy announced by
  someone who left within the second was missed (multiuser_test M6 flaky). The test harness now serves its pages from
  one local http origin (file:// pages did not reliably share device storage) and its room fires `onPeers`.
- R12: Save with nothing changed: "Everything is already saved", nothing published; tabs following many saves redraw
  a few times, not once per save.
- R13: a publish with no answer for 30 s: "Couldn't save, try again", changes kept, screen and lock let go.
- Tests: `tests/fix_rsync_test.py`, `tests/multiuser_test.py` (new; later batches' scenarios print XFAIL);
  `fix_save_test` S5 changes data before each save (R12), C4 puts its restore point on the device before the page loads
  (a write just before a reload could be lost: flaky);
  `fix_merge_test` S8 checks the line's own "Use yours" button.

## 2026-12-14 — Backups and profit retest fixes (batch rmisc: R20 R21 R26 R27 R36)
- R20: Save for team with a new budget publishes first; the new sheet is made and backed up only after the save worked
  (a failed save makes no Google call). The new id is kept without an unsaved change and the next save carries it.
- R21: a budget backup sheet deleted in Google: a new sheet is made, backed up and remembered, and the message says so;
  no 23-second retries on "not found"; if no new sheet can be made the message says the backup didn't happen.
- R26: New project asks "Copy financing too?" when the project has financing (unticked = clean financing).
- R27: build months 0 or blank: the draw loan start is capped at the lot held; the warning says the build time isn't set.
- R36: ROI shows both ends of a range ("n/a – 24.51%"), n/a only for the end where cash needed is $0 or less.
- Tests: `tests/fix_rmisc_test.py`; `tests/fix_engine_test.py` lists build months 0 with a late draw start as an edge case.

## 2026-12-14 — Retest batch rbudget (budget screens: R29 R33 R34 R35; R32 kept as is, owner decision)
- R29: a new item type asks Only this budget (one-off) / Every new budget; Manage item types has a "New budgets" box
  per type (additive `catalog[i].once`); new budgets start with the standard types only. Rename category (every line,
  every budget, shared list; Undo, Discard; shared by Save for team, merged for other people).
- R33: To check bulk answers act only on the selected rows the filter shows.
- R34: small windows stay inside the screen and scroll (phones too).
- R35: one reusable search mark (`hlMark` / `hlClear`): kept after clicks and redraws until a new search or Esc; the
  budget search "Matches: ..." marks the matching invoice / payment (Activity row or By invoice card).
  Tests: `tests/fix_rbudget_test.py`; `tests/fdjump_test.py` now expects the mark to stay after a click (R35).

## 2026-12-14 — Client invoices and email (retest batch rinv: R2 R19 R22 R23 R28 R30 R31 R37 R38)
- R2: two people pressing Finish at the same moment no longer get one number: with others on the page, Finish claims the
  number in the room first (the later one is asked again with the next number); every merge treats one number on two
  invoices as a clash (the team copy keeps it, the other gets the next free number, history "Number changed", its owner
  is told). R19: a restore point keeps the client invoices numbered now and the counter.
- R22: bulk email never resends to people who already got that campaign, whatever "Who gets it?" says. R23: the
  "may already have been sent" note is written only after Send email is pressed. R38: `isError` from the Gmail tool is a
  failed send. R37: Mark as sent checks each address after splitting on commas.
- R28: one local-date helper (`localDay`, `today()`): no next-year number or tomorrow's dates in the Alberta evening.
- R30: the morning run is claimed in the room; a second editor open at the set time leaves it.
- R31: "No bulk emails were sent. 1 failed…", a replaced company sheet says to Save for team, a negative upgrade shows
  "-$500.00" in See what changed. Tests: `tests/fix_rinv_test.py`. Spec: 11.4, 6.6, 15.3, 14.7, 16 (Bulk email), 7.8, 4.

## 2026-12-14 — Job budget on phones (redesign batch mobud: M1–M7)
- Phones: 4 summary tiles, category chips (screen only), compact category cards with one bar, an opened category with
  its summary and two-row lines that open the full line card. Figures wrap inside their cards (the "$27,078.14 owed ·
  $1,423.80 overpaid" text no longer runs out of its box); no sideways scroll (note box 16 px so iPhone does not zoom,
  no text inflation, budget box never wider than its card). Tablet and desktop unchanged. Tests:
  `tests/redesign_mobud_test.py`; `tests/gtab_test.py`, `inv_test.py`, `up_test.py`, `up_sheet_test.py` and
  `th_test.py` open the phone lines before clicking a line button. Every jump to a line (Find, "Open in budget", the
  invoices and payments window, focus coming back) opens the line on phones. An opened category on phones is one outlined
  section (header + lines as inset-divided rows, opened line nested), with a short slide-in and chevron turn.

## 2026-12-14 — Line window on phones: activity, Money in / out, refunds (redesign batch refund: R1-R6)
- Invoices and payments window: status pill (Owe / Overpaid / Credit / Paid) and Budget · Invoiced · Paid on phones (R1);
  an Activity list newest first (INV / PAY / REF / CR, Show N more; the cards stay under "By invoice") (R2).
- "+ Money in / out" (was + Add payment): We paid / Refund back / Credit note, same data as before, optional links
  `forPay` / `forInv`, All overpaid / Part of it, live "After this" line, refund-over-paid warning; New invoice has an
  Invoice / Credit note choice instead of the Refund tick (R3). Refund promised but not received: `expRefunds` note with
  Mark received / Remove (R4). Overpaid line: Vendor refunds it / Keep as credit (`keepCredit`, display only) (R5).
  Spec: docs/logic/03-budget.md §3.5.2; tests: `tests/redesign_refund_test.py`; `fix_money_test` U1 and `paynow_test`
  follow the new controls.

## 2026-12-13 — Client invoice money, display and PDFs (bug-fix batch billmoney: C6 C7 C8 C11 C12 C13 C16)
- Invoice money in whole cents (GST on $20.70 = $1.04) (C7); quantity and unit price keep up to 4 decimals, only the
  line total is rounded (C8). New invoices get `cents: 1` at Issue; invoices numbered before keep their old totals.
- Overpaid invoices say "Overpaid / credit $X" in the list, detail and PDF; same-amount same-day payments are flagged
  "Possible duplicate" (C6). Home "Customers owe us" uses the same invoice total as the invoices strip (C13).
- The logo is used only when it is a picture data URL, and escaped (C11). Deleting a corrected copy says the original
  stays void and offers Keep the copy (C12). Drive invoice PDFs come from the last team save and a saved payment or
  void makes a new PDF named "(paid …)" / "(void)" (C16). Tests: `tests/fix_billmoney_test.py`; `tests/invarch_test.py`
  now expects those PDF names.

## 2026-12-13 — Budget table figures and small budget windows (bug-fix batch budtab)
- A project pinned to an older version keeps that version's budget amounts but counts the latest invoices (B6, also in the
  backup). To check shows item names, vendors, labels and dates as text (B7); its Odd date guess is a real date (B15) and
  a split over more than 6 lines works (B14).
- Still owed adds up per line; overpaid / paid ahead money is shown apart (B8). Compare shows lines removed since the
  compared version (B9). Back / Forward / Find ask about typed text before switching budget (B12).
- Upgrades: a status other than Approved turns Yes off, negative prices show −$ (B16); Move line preview counts Yes
  upgrades (B19); Show upgrades off keeps the budget box (U12).
- Undo on the message after removing an upgrade or a line (U5). Lines added / edited under a filter or search stay in
  view, marked (U9). Lines with no budget show an empty box and have a "No budget yet" filter (U13).
  Tests: `tests/fix_budtab_test.py`.

## 2026-12-13 — Bills to pay and Trades & suppliers (bug-fix batch vendors: V1–V8)
- Renaming or merging a vendor keeps payments matched by their note: notes are matched against the old names too (V1).
- Record payment, "Pay more than owed" with a typed row amount: the invoice gets what it owes, the rest is a payment not
  matched to an invoice (V2); for invoices with no vendor name that extra has no vendor, never "(No vendor)" (V8).
- "We owe vendors" (Bills to pay, Home, strip) adds up the vendors listed; typed costs with no invoice, overpaid vendors and
  payments with no vendor name are shown as their own lines, not netted (V3). Trades "Unpaid invoices" adds only vendors
  still owed; overpaid vendors are their own line (V4).
- CSV cells starting with = + - @ get an apostrophe (V5). The "Showing" label resets to the whole company when leaving the
  filtered Vendors page (V6). The statement check counts each placeholder for one vendor only (V7).
  Tests: `tests/fix_vendors_test.py`; `tests/wmoney_test.py` updated to the new V3/V4 figures.

## 2026-12-13 — Combining people's copies after a reload (bug-fix batch merge: S4 S6 S8 S9 S10 S11 S12 S15 U10 O6)
- Invoiced is worked out again from the invoices after every merge (S6). Invoices/payments added to a version that is no
  longer current are copied to the current one; two "v2"s become v2 + v3 (S4).
- The clash note shows each place with its on-screen name and Yours / Theirs values, with Use theirs; the other person is
  told when their saved value was changed; the number of others in the planner is shown (S8, U10).
- A deleted line/budget that comes back asks Keep it / Remove it again; the budget is linked to its projects again (S9).
- Likely duplicate invoices, overpaid invoices and same-name lines are flagged after a merge, with a one-click fix for
  your own copy; a warning on entry (S10, S12). Lists without ids keep both people's entries (S11). Two tabs end with the
  newer value (S15). The same Gmail conversation synced twice becomes one record (O6). Tests: `tests/fix_merge_test.py`.

## 2026-12-13 — Sales and email tools (bug-fix batch sales: O1 O2 O3 O4 O5 O7 O8 S13)
- AI writer: typing or Stop while it says "Getting the AI writer ready" keeps your text; the AI no longer writes over it
  (Send email, Bulk email, Gmail reply) (O1). `$` in the company or rep name reaches the AI as typed (O7).
- Campaigns: "Send to the N not sent" with a bigger "Who gets it?" group adds the new people to the campaign and emails
  everyone (O2). A campaign change on its own (say every email failed) autosaves with the enquiries (O3).
- Sync Gmail now is never left stuck on "Syncing…" after an unexpected error (O4). The morning run stops before reading
  anything on a view-only copy and is not retried there that day (O5).
- Collapsed side menu: pages lay out for the menu's real width (72 px) on wide windows (O8).
- Convert to project / Make it a project: the new project is saved together with the Won enquiry, so teammates see Open
  project, never Convert to project again (S13). Tests: `tests/fix_sales_test.py`; `tests/enqsave_test.py` part f updated.

## 2026-12-13 — Profit calculator edge cases (bug-fix batch engine: P2–P10)
- Months below 0 count as 0 in every calculation (P2). The draw loan can't start before the lot is bought: counted as lot
  held + build, with a warning (P3). First realtor rate only on the price up to the tier (P4).
- Cash needed leaves out a Cash + Private draw after the sale (P5) and counts only the drawn share when A Lender + Private
  draws add up to under 100 % (P6). Time ranges typed high-to-low read as low-to-high (P7, also in the backup Summary).
- ROI shows "n/a" when cash needed is 0 or less (P8). Red loss styling checks both ends of a range (P9). Formula overhead
  with 0/blank/negative projects per year keeps the flat charge and warns (P10). P11, P12 left for the owner.
- Normal projects give exactly the same numbers (checked against the frozen old engine). Tests: `tests/fix_engine_test.py`.

## 2026-12-13 — Backups (bug-fix batch backups: K1 K2 K4 K5 K6)
- Restore points of any size: the Backup data tab is sized to the number of 40,000-character pieces, restore reads all
  of them (old 9-piece rows still restore), a missing piece says so, and a restore copy over 1.6 M characters warns (K1).
- Every piece starts with an apostrophe, so Sheets never reads one as a formula (K2).
- One Save for team restore point per day and budget sheet again: a same-day save replaces that day's row (K4).
- The company backup makes a new sheet when its sheet was deleted; ids found by the background backup are kept (K5).
- Backup tables: Budget items include Yes upgrades; payments with no method count as "Not recorded" (K6).
  Tests: `tests/fix_backups_test.py`.

## 2026-12-13 — Client invoice numbers and email sending records (bug-fix batch billsend)
- No invoice number used twice by two people: the number is checked again right before numbering, an unsent invoice
  whose number a teammate's saved invoice already has gets the next one after the reload, and any number used twice is
  flagged in the list and on the invoice, with Send held until it is fixed (C1).
- A Gmail send cut off by a page reload is noted on the device: the invoice / enquiry asks the user to look in Gmail Sent
  before Send is offered again, and can record it (C2). The Send window can't be closed while sending; the record
  always goes on the right invoice (C3).
- Reminders and receipts go to the client's current email, with a note when the last send went elsewhere (C5).
- Mark as sent and send dates use the local day, not UTC (C9). A mistyped address stops the Gmail send (C10).
- A failed automatic inbox check no longer counts as the day's check for everyone (C14). Staff note / Mark handled no
  longer say "Not saved for the team yet" (C15). Tests: `tests/fix_billsend_test.py`; `tests/invsave_test.py` d now
  expects the client's current email instead of the last recipient.

## 2026-12-13 — Budget, version and project actions (bug-fix batch budact)
- New / Duplicate budget and Duplicate project work again with unsaved changes (B1, B2). New project starts empty (P1).
- New budgets ask for a unique name; rename refuses a used one (U8). Version names stay unique (B18).
- New version from an older version and Delete version keep invoices and payments on the current lines (B3, B4).
- Copied budgets get new line ids; Edited markers only on the changed budget/version line (B17).
- Ask before adding to the shared category / item-type list; remove an empty category (B11).
- "Mark all lines with invoices finished" asks first with the before/after projected cost (U7).
  Tests: `tests/fix_budact_test.py`.

## 2026-12-13 — Save path fixes (bug log batch "save": S2 S3 S5 S7 S14 S16 S17 K3 C4)
- Follow-up: an enquiry backup interrupted by the host's reload runs again (its note is mirrored in sessionStorage).
- Follow-up: ids found by the background backup (K5) no longer leave the page with unsaved changes; they are kept
  on the device and in the last team copy and go out with the next save.
- A save made from an older copy can no longer silently wipe your last save: it is kept on your device and put back
  as unsaved changes with a note; a copy that knows a newer one is open elsewhere refuses to save (S2).
- Client invoice / enquiry / item-type saves build their page when the save really goes, from the newest copy (S3).
- Invoices and payments and New version windows come back with what was typed after a colleague's save; an open form
  with typed text holds others' saves like typing (S5). A change made while saving stays unsaved (S7).
- View-only copies stop retrying, Discard drops their changes, sending/numbering is off with a reason (S14); the same
  while a restore point is showing, plus no inbox check (C4). No background backup after a failed save (K3).
- Typing gate and tab lock are one wrapper, installed whenever the host answers (S16); the published page is a clean
  copy (no device colour mode or extension nodes) (S17). Tests: `tests/fix_save_test.py`.

## 2026-12-13 — Money boxes and the Invoices and payments forms (bug log B5 B10 B13 U1 U2 U4 U6 U11 U14)
- One money parser for every money box: `1500,50`, `1.5k`, `12abc`… are refused with a warning and the box is marked red;
  nothing is saved as a different figure. Rounded to cents; "Is $X right?" at $250,000 or more. Editing an invoice or
  payment gets the same checks as adding one.
- "Refund / credit note" box on the invoice, payment and Home quick-add forms (phone keypads have no minus key).
- + Pay fills in what is left on the invoice (no separate Pay remaining button); errors look like warnings with a note
  under the field; plain Delete / Cancel for one payment or a $0 line; the window fits the visible phone screen; Home
  quick add keeps Paid in full when the Budget changes; Enter adds a payment / category. Tests: `tests/fix_money_test.py`.

## 2026-12-07 — Several people at once: no more reload while typing
- Saves wait while someone else is typing (room presence), with a note; a freshly opened copy doesn't auto-save for
  15 s while others are here.
- Client invoice / enquiry autosaves wait until the person leaves the field (click outside, close, Save) instead of
  firing 2 s after the last key (that reload cut off the typist's own page too).
- Leaving the page commits the field being typed in. Same shared data as before. Tests: `tests/coedit_test.py`.

## 2026-12-04 — Find: jump straight to the item
- Opening a Find match scrolls to the actual line / invoice / payment and highlights it (amber outline).
- Any popup still open from the previous jump is closed first (unsaved changes still ask first).
- The highlight goes on the next jump, a click elsewhere, or closing the popup. Budget-line jumps clear the line
  filter and table search and open the category so the row is visible. Tests: `tests/fdjump_test.py`.

## 2026-12-04 — Everything saves to the company Estimates folder
- New module `drvroot`: backups, budget sheets, the company sheet, daily snapshots, the Enquiries backup and client
  invoices (sheet + PDFs) now go under the company folder (admin account › Elite Craft › Company › Project Budget ›
  Invoices › Estimates), in labelled sub-folders: Budget sheets, Company records, Daily snapshots, Enquiries,
  Client invoices.
- One-time tidy-up: the old folder's sub-folders are renamed (Sales → Enquiries, Company → Company records) and moved
  into the company folder when this account can add files there. Ids stay the same; nothing is deleted.
- If the signed-in Google account can't open the company folder, saving uses the old folder and the Backups window
  says to ask admin for Editor access. Tests: `tests/drvroot_test.py`.

## 2026-12-01 - Send confirmation everywhere; staged dropdowns; backup sheet link
* Every email sent right away asks "Send this email?" first (To, Cc, Subject, attachment, first lines; Go back is the default):
  Typeform enquiry email, Gmail enquiry reply, client invoice Send now, bulk test send. Bulk campaigns keep their own step.
* Gmail enquiry: Status / Assigned to / Type / details / Do not email wait for Save changes (Discard; leave popup).
  Typeform enquiry Assigned to waits for Save too.
* Chip counts follow the Owner / Assigned to / search filters (Typeform and Gmail lists).
* "Open backup sheet" link on the Enquiries status line; "Google Sheets backup" card in Sales settings.
* Tests: tests/sc_auto.js presses "Send email" for suites that send (the app has no bypass).

## 2026-12-01 - Gmail: AI check before listing; theme fix
* Every new Gmail email is checked by the AI (Claude) before it is listed ("Checked by AI" on the row, the reason on the
  enquiry). If the AI cannot run, it waits in To check. Records listed before are checked once on the next sync; not a
  client -> hidden (never deleted). Setting: "Check every email with AI (Claude) before it is listed" (on).
* Newsletters and promotions are never Open house RSVPs; one-time recheck hides ones already pulled.
* Light / Dark: the page's own choice wins when the Claude app is in dark mode (color-scheme !important).

## 2026-12-01 - Light mode by default
* The app opens in Light mode on every device again (the device's dark setting is no longer followed, as logic/08 says);
  Dark only when picked in the header / More menu, kept on that device. Tests: a dark-mode browser stands for a Dark pick.

## 2026-12-01 - Gmail enquiries: client-only sorting
* Only prospective clients are added: **Build enquiry**, new **Pre-sale enquiry**, **Open house RSVP** (checked first; website
  form RSVPs from a no-reply sender count, the form email is used for replies). Suppliers/trades, automated and support-case
  emails, invoices, reminders, partnership and photo/video offers are left out and remembered; unsure ones go to To check.
  Rules first, then the AI helper ({type, confidence, reason}). Settings: Client words / Not a client words.
* One-time clear of Gmail enquiries pulled by the earlier version (settings kept); "Clear Gmail enquiries and start over".

## 2026-12-01 - Gmail enquiries (logic/16)
* **Enquiries office: Typeform enquiries | Gmail enquiries.** The Typeform page is unchanged. Gmail enquiries are read from
  the inbox (search + read only), one enquiry per person: chips All / Build enquiries / Open house RSVPs / To check, Sync
  Gmail now plus the daily morning sync (from the last sync, one day overlap, recorded threads re-checked).
* **Duplicates:** same email, then phone, then name + similar message merge into one enquiry; unsure ones go to To check
  (Same person — merge / Keep as new enquiry / Not an enquiry), remembered.
* **Reply in the same Gmail conversation**, templates and AI writer; **bulk email** to Typeform, Gmail or all enquiries.
* Saved for the team; backed up on a new "Gmail enquiries" tab of the enquiry backup sheet.

## 2026-11-30 - CI green, backup and layout fixes
* **Budget table**: category and total figures step down a size when the font draws wider digits than the column was sized for
  (Public Sans with a 17 px Windows scrollbar), instead of being cut off.
* **Enquiry backup**: a backup left pending when the page closed keeps retrying on open until it runs.
* **CI**: the modules job installs Inter as the fallback font; tests poll instead of fixed sleeps; the morning test takes
  Edmonton's offset from the browser (Alberta moved to permanent UTC-6 in Nov 2026, tzdata 2026c); `run_all.py` keeps each
  suite's full output in `tests/out/logs`.

## 2026-11-29 - Docs: recent features
* **Job budget grouped table** (logic/03.11): Item, Plan, Invoices, Done, Payments, Status, Actions; category rows in the
  fold style with totals on the name line; + Upgrade beside the budget input; the budget figure shown once
  ("Budget $X · +$Y upgrades" only when upgrades differ); each filter (All lines / Over budget / Still owed / Not
  finished) keeps its own open / closed categories.
* **Budget search** (03.12): matches categories, items, notes, upgrades, invoices, payments and amounts inside the chosen
  filter, with a "Matches:" hint; the saved fold state comes back when the search is cleared.
* **Paid receipt and Paid in full** (03.13): invoice and payment in one step, one change-list line, method remembered
  per vendor on the device.
* **Payment badges** (08) in the Invoices and payments window, Bills to pay, Trades and suppliers and Client invoices.
* **Dropdowns** (08): app-styled list everywhere; on phones a tap opens only the app's list, not the native picker too.
* **Client invoices** (logic/15): autosave for the team, Drive backup (sheet + PDFs), Send now from Gmail, Resend / Send
  reminder in the same thread, Mark as sent; invoice reply check (read only, never sends), Daily inbox check on Home and
  the Inbox check settings popup.
* **Sales view** (logic/14): enquiries from Typeform through Zapier (form picked in settings, no id in code), full
  import, Enquiries backup sheet (Enquiries, Emails sent, Replies, Status history, Read me), statuses and follow-ups,
  Gmail send (never automatic), Assigned to and Sales team, AI email writer (`sample`, `{company}` / `{rep}`), morning
  check after 8 AM Edmonton, optional scheduled daily report task.
* **Unsaved changes** (06.8): the chip, the yellow bar and the popup use one list; an empty list clears the dirty flag.
* Data model: additive `enquiries[]`, `salesSettings` (team, ai, morning, backup, ...), `emailTemplates.sales`,
  invoice `replies` / `replyState`, `billing.replyRuns`, `billing.settings.replyCheck` / `drive`, `project.client`.
  No schema change (the schema allows these keys).
* architecture.md: module build order and host capabilities (Sheets, Drive, Gmail, Zapier, `sample`); rebuild runbook
  updated.

## 2026-11-26 — Light/Dark switch, light by default
* Header **Light / Dark** switch; the app opens in **light** by default and no longer follows the OS
  `prefers-color-scheme`. The choice is saved per device in `localStorage['ec-theme']` (not in the team store or backups)
  and applied before first paint. Print / PDF stay light. Tap targets ≥ 44 px on phones.
* New `tests/th_test.py`; `lay_test`, `tc_test`, `report_test_src` now select dark via `ec-theme` instead of the
  browser colour scheme.

## 2026-11-26 — AWS-only infrastructure as code
* **Removed Azure / Bicep** (`infra/azure/`, `api/azure/`) and every mention of it: the team is on AWS and Bicep only
  targets Azure.
* IaC is AWS SAM / CloudFormation (decision D10): every tunable is a template parameter with a cheap default (env name,
  cost center, custom domain + ACM cert, CloudFront price class, backup hour/minute/time zone, budget, log retention,
  Lambda memory/timeout/runtime, API throttling, store version retention, write-guard ids); `infra/aws/samconfig.toml`
  with `dev` and `prod`; every resource tagged `App` / `Env` / `CostCenter`; resource names include the env so dev and
  prod can share an account.
* `make plan` (change set preview, nothing changes) → `make deploy` (preview, confirm, apply with automatic rollback,
  upload app), `make outputs`, `make drift`, `make events`, `make teardown` (asks for the stack name).
* Fixed a circular dependency (HTTP API ↔ user pool client ↔ CloudFront) by declaring the HTTP API as plain
  `AWS::ApiGatewayV2` resources; `make lint` also runs `sam validate --lint` when the SAM CLI is installed.

## 2026-11-26 — repository
* Rebuildable repo: verbatim app (sample data, id placeholders), standalone AWS build + `platform.js` adapter and
  re-export script, Lambda API (S3 store with ETag concurrency, Google Sheets/Drive proxy with server-side write guard,
  daily backup twin), SAM template + one-command deploy/teardown, JSON Schema + sample store,
  logic docs per section, operations / decisions / rebuild runbook, AGENTS.md, CI.

## 2026-11-25/26 — features published to the live artifact (overnight session)
* **Builder report + PDF**: new Builder report page (selected financing option: facts, draw tables, financing cost,
  builder cash and returns, breakdown); PDF download for Builder and Investor reports built from the on-screen report
  (hand-written PDF, Helvetica, page breaks, footer).
* **Readability**: calmer typography, number alignment, contrast fixes (audit ≥ 3:1).
* **Inputs sidebar + mobile** (Scope A): builder's actual profit after financing on top, investor-level profit before
  financing in its own box at the bottom (also on the phone mini summary); grouped from/to month inputs; multi-input rows
  stack in a 2-column grid on phones; draw tables keep labels on one line; compact phone header with scrolling tabs;
  seg controls don't wrap.
* **Budget + Backups redesign** (Scope B): compact "Finished" checkbox with hint; Link project button height; clean
  toolbar with version / compare; mobile-friendly budget header and item cards; Backups window lists restore points with
  a clear "Restore this copy" button and an "Are you sure?" confirmation.
* **Manage item types**: saves to the team instantly (only the item-type change; other unsaved edits stay unsaved);
  window stays open after add / delete / rename and **reopens after the host reloads** (sessionStorage state).
* **Upgrades** on budget lines (Pattern A inline rows): Yes/No, requested by, status, note; line total = base + Yes
  upgrades used everywhere (totals, projected, over/under, build cost); summary card; Show upgrades toggle; compare and
  See what changed; panel stays open after deleting the last upgrade; add+delete leaves the page clean (`persistClean`).
* **Upgrades in the backup sheet**: Budget tab sub-rows (`↳ Upgrade`, `Line total`, column J `up:`/`sub:`), Summary
  "Budget and upgrades" tiles and Upgrades section, category table with base / upgrades / projected; sync skips sub-rows.
* **To check** page: resolve rows of the backup sheet's To check tab (duplicates, category, no category, odd date,
  invoice sheet changed, placeholders, unlinked payments, own line) with staged answers, bulk actions, reversible budget
  effects, history in column L; only K:L written.
* **Move entries**: move an invoice (with its payments), a single payment or a whole line, with live preview incl.
  projected cost; **Cancel** on inline edits in the Invoices & payments window.
* **Table fit**: Budget table fits at ~1300 px with upgrades and invoices shown (Notes no longer cut off).
* **QA sweep**: all tabs and modals at 375–1440, light + dark; 9 bugs fixed (incl. card dropdown under the Move button).

## Not done / follow-ups
* To check "Not sure yet / Ask someone" (Waiting status) — sheet K holds only Open / Resolved.
