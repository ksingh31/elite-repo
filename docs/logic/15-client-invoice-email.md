# 15. Client invoices: autosave, Drive backup, Gmail send and the inbox check

Modules `gmail`, `invarch`, `invsave`, `irep` (and `morning`, see [14.7](14-sales-enquiries.md#147-morning-check-morning)).
Extends [11-billing.md](11-billing.md). All data changes are additive.

## 15.1 Autosave
Client invoices save for the team on their own (`invsave`), so a send record can never be lost.
* **Billing-only save**: the same scoped publish as Manage item types (03.7): the last team copy (`PRISTINE`) with only
  `store.billing` replaced. Other unsaved changes (budgets, projects, ...) stay unsaved on this device, rebased on the
  new save. Runs after every billing change: at once for a send, about 0.35 s for other actions (create, number, void,
  payment, settings, clients), 2 s after the last key while typing in a draft or the settings. No busy overlay and no
  repaint of the editor, so typing goes on. Not while a restore point is shown, and not without team save.
* Status line: Saving… / Saved · backed up / Couldn't save (Retry) / couldn't back up (Retry).
* **Discard** on the yellow bar keeps the client invoices.
* Before each publish a note in `sessionStorage` keeps where the user was (invoice, open Send window with what was typed,
  focused field); after the host reloads from that save the page goes back there.
* New drafts are due in 30 days. Existing invoices and corrected copies keep their terms.

## 15.2 Drive backup (`invarch`)
After each billing save (and again on page open if the last one did not finish), in the background, one run at a time:
```
<backup folder>/Client invoices/
  ├─ "Client invoices backup"   calculator-owned Google Sheet: Invoices, Payments, Emails sent, Read me
  └─ Invoice PDFs/              one PDF per numbered invoice, named like the download (at most 15 new PDFs per run)
```
PDFs are drawn from the last team save (never from unsaved changes on the page). A PDF's name says what it shows:
the usual download name with no payment yet, then "… (paid $X).pdf", "… (paid).pdf" or "… (void).pdf"; a saved payment
or void therefore makes a new PDF next to the earlier one, which is kept (C16).
Writes only to the sheet found or made inside that folder. Never deletes a tab or a file. Ids are remembered on this
device at once (`localStorage ec-ia`) and in `billing.settings.drive {folder, sheet, pdfs}`. Text that starts with
`= + - @` is written as plain text, times in America/Edmonton.

## 15.3 Gmail send, Resend, Send reminder, Mark as sent
* **Send now from Gmail** (`gmail`): sends exactly what is shown (To, CC, Subject, Message, PDF attached) through the
  Gmail connector (`send_message`). History entry as before plus `how:'gmail', gmId, gmThread`. The send is saved at once
  and appears in the "Emails sent" tab of the backup sheet. "Send from my email" (download + `mailto:`) is still there.
* **Resend** and **Send reminder** on sent invoices (list: Send reminder) go to the client's current email and the same
  Gmail thread; CC is the last CC. When the last send went to another address, the note in the window says so
  ("The client's email is now …", bug log C5). Every send is in the invoice history.
* **More > Mark as sent (already emailed)**: asks for the date and recipient and records a send without any email. The
  date defaults to, and cannot be after, today on the user's own calendar (not the UTC date, C9). Sent to and CC are
  split on commas (and `;` or spaces) and every address must be valid; a bad one is named ("This email address is not
  valid: junk", retest R37).
* **Gmail answers `isError`** (the tool says the email was not sent, without throwing): every sender treats it as a failed
  send (retest R38): the invoice Send window shows "Gmail did not send it (Gmail reported an error: …)", nothing is
  recorded as sent, the bulk run marks that person failed. One place: the "Send this email?" wrapper (`scWrap`) around
  `send_message`, plus a check in the invoice send itself.
* **A mistyped address** in To or CC stops the Gmail send and is named ("This email address is not valid: …", C10).
* **While it says Sending** the window can't be closed (Esc, ×, Not now show "Wait a moment…"); what is sent is kept by the
  send itself, so the record always goes on the right invoice (C3).
* **A send cut off by a reload** (C2, module `bilsend`): once the person has pressed **Send email** in "Send this email?"
  and before Gmail is called (retest R23: not while the question is still open, so a reload then leaves no note and no
  false "may already have been sent"), a note `{id, no, mode, to, cc, subject,
  body, t}` is kept on this device (localStorage + sessionStorage `ec-bil-sending`, keyed by invoice id; `enq:<id>` for
  enquiry emails) and removed when Gmail answers. A note left after a reload (kept 14 days, dropped when the history
  already has the send) puts a red note on the invoice ("may already have gone … Check and record…") and the Send window
  (also the one put back after a save's reload, and the enquiry email window) first asks **Did the earlier email go out?**
  with what was sent and a link to Gmail Sent: **It's in Sent: record it** writes the history entry (`how:'gmail',
  checked:true`, time = when the send started) and saves; **It's not in Sent: send it** opens the Send window.

## 15.4 Invoice reply check (`irep`)
For each sent client invoice the check reads its Gmail thread (`get_thread`; `search_threads` finds the thread when the
invoice was not sent from Gmail here), skips our own emails (Sent / Draft labels, emails we sent, the set mailbox) and
adds a short plain-words note per new client reply.
* **Kind** by word patterns (no AI): dispute, promise (to pay), paid, question, other. Out-of-office replies are marked
  as auto-replies ("away until ..."). Each note: `{at, from, snippet, summary, kind, needsAction, threadId, msgId, seen,
  run, auto}` in `inv.replies`.
* **Flag** per invoice (`inv.replyState.flag`): Needs a reply · Disputed · Promised payment · Paid per client · No reply
  yet · Handled. The flag moves only when a new reply comes in; staff can set it by hand, add a note and mark it
  handled. "No reply yet" after `noReplyDays` (default 14) suggests a reminder.
* It **never sends email** and never records a payment. `create_draft` is used only when a person clicks **Draft a
  reply** (a draft in Gmail, same thread, that staff finish and send themselves; can be hidden in settings).
* Client invoices list: a Replies column and filter, rows that need staff highlighted; the invoice has a Conversation
  panel (our emails and theirs). Menu badge on Client invoices = invoices that need a reply or are disputed.
* Each run is logged (`billing.replyRuns`, last 30) and in the invoice history (`{t:'replycheck', at, n, flag}`).
  Only a run that worked (`ok`) counts as the day's check (C14): a failed one (say an expired Gmail sign-in) does not
  stop another person's page from checking. The morning run's marker with errors counts as done only on the device that
  ran it (that device notes the day in localStorage `ec-mn-fail` and doesn't retry every 10 minutes).
* Staff note and Mark handled save by themselves, so their message no longer says "Not saved for the team yet" (C15).

## 15.5 Daily inbox check on Home and the settings popup
* **Home > Daily inbox check** card: last run and status (Gmail not connected / Not run yet / Ran <time> / Last check
  failed), boxes Need a reply · Disputed · Paid per client · Promised payment · No reply in N days (first three client
  names, "See them"), enquiry rows from [14.8](14-sales-enquiries.md#148-home-rows), Check now, Check settings.
* **Inbox check settings** popup opens in place (Home and Client invoices, shared `#comodal`), Save / Cancel; leaving with
  changes asks Save / Discard / Go back. The same rows are also in Invoice settings > Daily inbox check.
* Settings (`billing.settings.replyCheck`, defaults): `on: true`, `time: '08:00'` (5:00 to 11:30 AM), `tz:
  'America/Edmonton'` (Canadian time zones), `mailbox` (the mailbox invoices are sent from; placeholder only in code),
  `noReplyDays: 14`, `drafts: 'button' | 'off'`. Saved for the team by the billing autosave.
* The daily run is part of the morning check (14.7): the first open after the set time runs it once a day.

Tests (build workspace): `gmail_test.py`, `invsave_test.py`, `invarch_test.py`, `irep_test.py`, `irset_test.py`.
