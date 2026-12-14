# 14. Sales view: enquiries

Modules `enq`, `enqsave`, `tfix`, `assign`, `aimail`, `morning`, `inboxglue` (build order in
[../architecture.md](../architecture.md#modules-and-build-order)). A separate area (`#enq`) behind an **Office | Sales**
switch in the header (the choice is remembered on this device). Office screens are unchanged.

Data (additive only): `store.enquiries[]`, `store.salesSettings {}`, `store.emailTemplates.sales {}`, and
`project.client` on a project made from an enquiry. Nothing else in the store is written. Shapes:
[../data-model.md](../data-model.md).

## 14.1 Where enquiries come from
* **Website form (Typeform), through Zapier.** The app calls the Zapier connector: `inspect_zapier_actions` lists the
  forms the team's Zapier account can see (for the picker), and `execute_zapier_read_action` with Typeform
  `lookup_responses` reads the answers. **No form id is written in the code**: a person picks the form in Sales settings
  and it is kept in `salesSettings.formId` / `formName`. Without a picked form, Sync says "Pick your Typeform form in
  Sales settings first".
* **Full import** (`enqsave`): pages through all responses, newest first (`until` = oldest seen minus 1 second, at most
  100 per page), until none are left. Runs on its own when the list is empty; "Import all" runs it by hand. Each response
  is added once (dedupe by Typeform response id, or a hash of the answers when there is no id). All answers are kept with
  their question titles (`raw`), and the known ones fill the enquiry fields through `salesSettings.fieldMap`. Imported
  answers older than 30 days get no follow-up date. `salesSettings.importedAt` / `importN` record the last import.
* **Sync now** pulls only new answers (also run when the Sales view opens, at most once an hour, and by the morning check).
* **Added by hand**: "+ Add enquiry" (name, email, phone, address or lot, project type, budget, timeline, message).
* **Repair** (`tfix`): enquiries an older sync read badly (raw "all_responses" text saved as answers, name equal to the
  email, project type and budget both empty) are read again once from the record kept with them, or from the old text
  when that record is cut short. Only empty fields are filled; anything a person typed stays. `e.tfixed = 1` marks it
  done. The detail page shows a **What they told us** card (each question and answer, in form order).

## 14.2 Statuses and follow-ups
Statuses: New · Contacted · Meeting / site visit · Quote sent · Gone quiet · Won · Lost. The first five are "open".
Lost asks for a reason (Budget too low, Went with another builder, Not ready yet, No reply, Not a fit for us, Other).
Won / Lost set `closedAt`. Every status change is a timeline note and a `statusHistory` entry
`{at, from, to, by, why, noteId}`.

* **Follow-ups**: a new enquiry is due for a reply today. After an email is sent (with "after sending" ticked) the
  status moves to Contacted and the next follow-up is set from `salesSettings.followUpDays` (default 3 and 7 days:
  Follow-up 1 after the first email, Follow-up 2 after the second, none after that).
* **Gone quiet**: when no reply came in `goneQuietDays` (default 14) after our last email, the daily check sets the
  status to Gone quiet (once per email).
* **List / Board**: tiles (new this week, need a reply, follow-ups due, ...), filter chips (All, Needs a reply,
  Follow-ups due, each status), search, and a List or Board view (remembered on this device). On the Board a card can be
  dragged to another column; "Move to…" does the same with keyboard or touch.
* **Convert to project**: uses the app's own New project action, names it from the enquiry, sets
  `project.client {name, email, phone, address, enquiryId}`, links `e.convertedProjectId` and sets the status to Won.
  The enquiry saves on its own and the new project goes in the same save (S13), so teammates never get a Won enquiry
  linked to a project they don't have (and never see Convert to project again). Later edits to that project stay
  unsaved changes until Save for team. If that save fails and the user discards, the project goes and the link is cleared
  with a note. Gmail enquiries' **Make it a project** works the same way.

## 14.3 Email (Gmail, never automatic)
* Templates First reply, Follow-up 1, Follow-up 2 (editable in Sales settings, stored in `emailTemplates.sales` only once
  edited) with fill-in words `{first_name} {name} {project} {address} {budget} {timeline} {owner} {email} {phone}`.
* **Send from Gmail** sends through the Gmail connector (`send_message`, in the same thread as earlier emails). Email is
  only ever sent when a person presses that button. Each send is logged on the enquiry
  (`emails[] {at, to, cc, subject, body, tpl, how:'gmail', gmId, gmThread}`).
* **Reply check** (`enqCheck`, read only: `get_thread`, `search_threads`): new messages from the client are added to
  `replies[]`, the enquiry is flagged **Needs a reply** and a suggested reply (quoting their message) is ready to edit.
  Nothing is sent. Turned off with Sales settings "Check for replies" (`checkOn`).

## 14.4 Assigned to and the Sales team (`assign`)
* Sales settings > **Sales team**: names typed in by users (`salesSettings.team [{id, name}]`); none are built in.
* "Who are you?" is asked once per browser (`localStorage ec-enq-me`) so the **Me** filter works and enquiries added by
  hand start assigned to that person.
* Each enquiry has **Assigned to** (`e.assignee` = a team id). Filter: Anyone / Me / Unassigned / a person. Chips show
  in the list and on the board. A change is a timeline note plus a `statusHistory` entry
  `{at, kind:'assign', from, to, fromName, toName, by, byId, why, noteId}`.

## 14.5 AI email writer (`aimail`)
* In the Send email window, for First reply, Follow-up 1, Follow-up 2 and Reply to their message (also "Use suggested
  reply"), the subject and message are written by a smaller Claude model through the **`sample` capability**
  (`claude.use('sample')`, quick tier). The first use asks for consent.
* The prompt is the instruction text from Sales settings > **AI email writer** with `{company}` and `{rep}` filled in
  from the names typed there, plus the email type and the lead's data (form answers, emails we sent, their latest reply).
  No company or person names live in the code. Settings: `salesSettings.ai {on, company, rep, instructions}`.
* Text streams into the Subject and Message boxes; they stay editable (typing stops the writing). **Rewrite** writes
  again. If `sample` is missing, declined or fails, the templates fill the boxes and a short note says why.
* Typing in Subject or Message, or pressing **Stop**, while it still says "Getting the AI writer ready" (the first-use
  consent wait) cancels that run: when the AI becomes ready nothing is written over the boxes and Send is not blocked (O1).
  Same in the Bulk email window and the Gmail reply ("Write it for me").
* `{company}` and `{rep}` are put in as plain text, so a `$` in a name stays as typed (O7; also in the bulk email prompt).
* Nothing is ever sent automatically: only Send from Gmail sends.

## 14.6 Saving and the Enquiries backup sheet (`enqsave`)
* **Enquiry-only save**, the same path as client invoices ([15](15-client-invoice-email.md#151-autosave)): the last team
  copy with only `enquiries`, `salesSettings`, `emailTemplates.sales` and the bulk email `campaigns` replaced (a campaign
  change on its own, say a run where every email failed, is saved too: O3), plus a project an enquiry was just converted
  into when the team copy doesn't have it yet (S13). Other unsaved changes stay unsaved on
  this device. At once after an email is sent, about 0.35 s after other changes, 2 s after the last key while typing.
  One publish at a time across the app (shared lock with the client invoice autosave; Save for team and item types wait).
* **Discard** keeps the enquiries. A sent email is also kept in a local pending record until a save holds it, so it is
  put back even if the device copy is lost.
* **Backup sheet**: after each save the "Enquiries backup" Google Sheet is rewritten. It lives in an "Enquiries" folder inside
  the company backup folder (7, was "Sales"); the app makes both itself. Tabs: **Enquiries** (last column Assigned to), **Emails sent**,
  **Replies**, **Status history**, **Read me**. Only the sheet this module made (or found in its own folder with its own
  Read me) is written. Queued and coalesced, resumes after a reload (the note `ec-es` — sheet ids, backup still to do — is kept in
  localStorage and mirrored in sessionStorage, newer wins, because a page reloaded right after a save can read an older
  localStorage copy), Retry on failure; a deleted sheet is made again.
  Ids in `salesSettings.backup {folder, sheet}`. Text that starts with `= + - @` is written as plain text.

## 14.7 Morning check (`morning`)
One daily run while the page is open. The first time anyone opens the app (any view) on or after the daily time (the
client invoice check's time and time zone, default **8:00 AM America/Edmonton**), and every 10 minutes while the page
stays open, it runs once a day, in order:
1. `enqSync`: new Typeform enquiries (the full import when the list is empty).
2. `enqCheck`: Gmail replies to enquiries (skipped when "Check for replies" is off).
3. `irepRun`: Gmail replies to client invoices (skipped when the Daily inbox check is off), see
   [15.4](15-client-invoice-email.md#154-invoice-reply-check).

Each part saves itself (autosave). It never sends email. A team-shared marker
`salesSettings.morning {lastRun:'YYYY-MM-DD', by, at, state:'running'|'done', doneAt, newEnq, enqReplies, invReplies,
errs[]}` is saved with the enquiries, so another device that opens the app later that day does nothing. A run that started
but never finished is tried again after 30 minutes. Result: a toast and a Home line ("Morning check done 8:05 AM · 2 new
enquiries · 2 replies"). With nothing to do (both checks off, no form) there is no run and no marker.
The run saves its "running" marker before it reads anything. On a copy that can't save (the save is refused as view
only, S14) it stops there, reads nothing, and that device skips the morning run for the rest of the day (localStorage
`ec-mn-ro`), so it does not start again after each reload (O5).
Two editors open at the set time (retest R30): with other people on the page (room presence), the run is claimed first
(`presence.claims.mn = {v:day, at, tab, ttl:30 min}`) and the page waits 1.5 s; when someone else here claimed today's
run first (or already holds a claim), this page does not run it (their marker reaches everyone with their save).

## 14.8 Home rows
`inboxglue` adds open enquiries to the Home **Daily inbox check** card ([12](12-home.md)): "<name> wrote back"
(needs a reply) and "Follow up with <name>" (follow-up due), each with Open enquiry.

## 14.9 Scheduled daily report (outside the app)
The team can run a scheduled task (for example a Claude scheduled task) that reads the saved page or the Enquiries
backup sheet once a day and sends a short report to the team. It only reads; it never changes the artifact or the store,
and never emails clients. Its prompt, recipients and ids are kept in the team's private notes, not in this repo.

## 14.10 Rules
* Never sends email without a person pressing Send. Gmail reads are `get_thread` / `search_threads` only.
* All names, emails and ids in tests are made up (example.com).
* Tests (build workspace): `enq_test.py`, `enqsave_test.py`, `tfix_test.py`, `assign_test.py`, `aimail_test.py`,
  `morning_test.py`.
