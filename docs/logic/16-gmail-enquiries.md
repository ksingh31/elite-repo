# 16. Gmail enquiries (module `gmenq`)

A second source of enquiries in the Sales view, next to Typeform. Typeform enquiries, their data and their screens are not changed.

## Screens
- **Source tabs** above the Enquiries list: "Typeform enquiries · N" | "Gmail enquiries · N" (phones: "Typeform · N" | "Gmail · N"). Typeform is the default. The choice is remembered on the device (`localStorage ec-gq-src`). Follow-ups always shows Typeform.
- **Gmail list**: chips All · Build enquiries · Open house RSVPs · To check (amber, only when there are items) · Hidden (only when there are items), each with a count. "Sync Gmail now", plus "Last synced … / Syncs by itself every morning". Search, status filter (including "Waiting on us") and Assigned to filter. Columns: checkbox (only the box is clickable) · Type badge · From (name, email, phone, "Also in Typeform") · Subject and summary · Last reply ("Waiting on us" in red / They replied / We replied) · Status · Assigned to. Below 960 px the rows become cards. When people are ticked, a teal bar shows "N selected · Clear · Email selected (N)".
- **Detail**: name, type badge, email · phone, subject, "N emails (in K conversations) · first … · last … · Open in Gmail", "Also in Typeform" link. Status / Assigned to / Type (Build enquiry, Open house RSVP, Not an enquiry (hide)) / Make it a project. Summary box with Refresh summary. Every conversation with its messages; when there are several, each has a heading and "(replies go here)" marks the newest. "Reply in this conversation": Template… (First reply, Follow-up 1, Follow-up 2, Reply to their message, Blank, Saved draft), Write it for me (AI), Save as Gmail draft, Send reply. Side: Details we found (Edit details), Notes, Do not email.
- **To check**: one card per unsure email: the reason ("Looks like X's enquiry from <date> — N% similar" or "Not sure this is an enquiry"), the new email, the matching existing enquiry, and the buttons Same person — merge / Keep as new enquiry / Not an enquiry. A note explains how syncing avoids duplicates.
- **Settings** (Gmail list → Settings, or the "Gmail enquiries" card in Sales settings): build words, RSVP words, Skip emails from, First sync looks back (30/60/90/180 days), Sync every morning, AI summary, Advanced: the exact Gmail search (empty = built from the words). Save settings / Cancel.
- Leaving a typed reply or changed settings shows the same Save / Discard / Go back popup used elsewhere. Saving a reply keeps it as `draft` on the enquiry.

## Gmail use
Only `search_threads` and `get_thread` (read-only) are used by sync. `send_message` runs only on Send reply or in a confirmed bulk run. `create_draft` runs only on Save as Gmail draft. A reply is sent with `replyThreadId` (the enquiry's newest conversation) plus `replyToMessageId` (the client's last message in it), so Gmail sets In-Reply-To / References. If a send-only connection refuses the message id, the send is retried with only the thread id.

Built search: `in:inbox -from:me -from:typeform.com -from:typeform.io [-from:<skip addresses>] {build words + RSVP words} after:YYYY/MM/DD`.

## Sync
1. Search from the last successful sync minus one day (the first sync uses the lookback setting), up to 10 pages of 50.
2. Add every conversation already recorded (not the hidden ones) so new replies are found even when the search misses them.
3. For each thread: `get_thread`. Skipped: threads we started, senders on the skip list or from Typeform, and threads already on a Typeform enquiry. These are remembered in `salesSettings.gmailSeen.skip` (at most 3000) so they are not read again.
4. A known thread: new messages (by message id) are added. A new message from the client sets "Waiting on us" and adds a note.
5. A new thread is matched to an existing Gmail enquiry:
   - same email (not a no-reply sender) → merge automatically
   - same phone (last 10 digits) → merge
   - same name and message text ≥ 60% similar (word-set Dice; form labels and contact lines left out) → merge
   - same name and 35–60% similar, or a different name and ≥ 85% similar (8+ words) → **To check**
   - no build or RSVP word in the subject or cleaned first email → **To check** ("Not sure this is an enquiry")
   - otherwise a new enquiry. Same email or phone as a Typeform enquiry → `tfId` ("Also in Typeform"). Bulk email "All enquiries" counts that person once.
6. Summary: the AI helper (`sample`, modelTier `quick`, at most 25 per manual sync). An automatic sync uses AI only if consent was already given in this session. Without AI it is a plain excerpt (`summaryBy:'text'`).
7. A reply that is just STOP / unsubscribe marks the enquiry Do not email.
8. `lastSync` is saved only when the run had no errors.

Decisions in To check are kept on the record (`review`: `check` / `kept` / `rejected`, or the record is merged away with its thread ids moved to the target). A thread id stays on a record for good, so it is never asked about or added again.

**Daily sync**: at the morning-check time (the irep/morning time and time zone), once a day, every 10 minutes while the page is open, and only after a first sync by hand. It waits while the morning run is busy. It also runs once when the Gmail list opens if the last sync is more than an hour old.
An unexpected error during a sync never leaves "Syncing…" on: the button and the daily sync work again, and a note says
the sync stopped (O4).

## Who counts as a client (sorting new emails)
Only prospective clients are added: someone building or renovating their own home (custom home, infill, rebuild, renovation, a quote for their lot, house plans, a site visit), someone buying one of our homes or lots (**Pre-sale enquiry**), and **Open house RSVPs**. Each new thread that is not the same person as an existing enquiry (email or phone) is sorted:
1. RSVP comes first. RSVP words (RSVP, open house, show home, showhome, private viewing, book a viewing) are matched in the subject or body, ignoring case and punctuation. Website form notifications ("Label: value" bodies) count even from a no-reply sender. Name, email and phone come from the form fields, and the reply goes to the form email. "Show home" together with a sale word and no RSVP word means pre-sale, not RSVP.
2. These are left out: automated or no-reply senders (unless it is the website form); support case, ticket, account, billing and security subjects; business senders whose domain or name sounds like a trade or supplier (lumber, stairs, cabinets, kitchens, windows, doors, flooring, roofing, concrete, plumbing, electric, HVAC, inspections, supply, millwork, trusses and so on); quotes or invoices sent to us (`quote@`, `sales@`… addresses, or a "Quote/Estimate/Invoice…" subject with no client words); newsletters and bulk mail; and emails with "Not a client" words but no client words.
3. Client words make it a Build enquiry: two or more, or one plus a website form. "Build" or "custom home" alone is never enough. Pre-sale words (presale, for sale, buy, purchase, listing, price…) count only from a person, meaning a free email service or the website form. A business address needs two client words and the person talking about their own home or lot.
4. Mixed or weak signals go to **To check** with the reason ("Looks like a supplier offering services, but it also mentions …", "Not sure this is a client").
5. The AI helper (same consent and cap as the summary, at most 40 per sync, the email fenced as untrusted data) answers `{type: client_build|presale|rsvp|other, confidence, reason}`. A confident answer (≥ 0.7) decides when the rules were weak. A clash with a strong rules result, or confidence below 0.7, goes to To check.
6. Left-out threads are recorded in `gmailSeen.skip` as `other: <reason>` and are never read again as new.

Settings: Client words, Not a client (skip) words, RSVP words, Skip emails from, lookback, daily sync, "Use AI to sort emails and write a short summary", Advanced search (the standard search is broad on purpose). At the bottom is **Clear Gmail enquiries and start over**. It asks to confirm, empties `gmailEnquiries`, `gmailSeen` and the last-sync fields, and keeps the settings. Gmail itself is never changed.

**One-time reset (`gmail.resetV = 2`)**: on load, a store that has Gmail data from the earlier version is cleared the same way. Old default word lists move to the new defaults, Gmail ids are taken out of the bulk selection, and the change goes through the enquiry-only team save. A store with no Gmail data is left alone, so nothing is published on load for teams that never used Gmail enquiries. It runs only once.

Types: Build enquiry, Pre-sale enquiry (green badge, "Pre-sale" chip, bulk Quick pick "Gmail: pre-sale enquiries" and a chip in the Bulk email window, its own value in the backup Type column), Open house RSVP, Not an enquiry (hide).

## Data (additive, inside `store.salesSettings`, so the existing enquiry-only save covers it)
- `gmail`: `{clientWords, notWords, rsvpWords, skipFrom, query, days, autoOn, aiSum, lastSync, lastSyncN, lastSyncU, resetV}`
- `gmailSeen`: `{skip:{threadId:'ours'|'from'|'typeform'|'other: <reason>'}}`
- `gmailEnquiries[]`: `{id:'gme…', source:'gmail', threadId, threadIds[], createdAt, name, email, phone, subject, description, summary, summaryBy, summaryAt, type:'build'|'presale'|'rsvp'|'hide', cls:{by,reason}, typeBy, msgCount, lastAt, lastFrom:'them'|'us', lastFromName, status (Typeform statuses), assignee (assign.js team id), owner, needsReply, review, reviewWhy, matchId, score, tfId, merged[], messages[{id,at,from,fromName,to,subject,body≤4000,ours,viewUrl,thread,bulk?}], emails[] (sent from the app, bulk ones with kind 'bulk'), notes[], statusHistory[], draft?, noEmail…, convertedProjectId?}`

`store.enquiries` is never touched. The unsaved-changes list shows "New Gmail enquiry: …", "Gmail enquiry … changed", "Gmail checked for enquiries" and "Gmail enquiry settings changed", not "Sales settings changed".

## Team save and backup
The data saves through enqsave's enquiry-only publish (`esPublish`/`ESS`) and its status line ("Saved · backed up"). The "Enquiries backup" sheet gets a tab named **Gmail enquiries**, placed before Read me, with these columns: Gmail enquiry id, Type, Received, From name, Email, Phone, Subject, Description, Summary, Summary by, Messages, Last message, Last message from, Status, Assigned to, Needs a reply, Do not email, Emails sent from the calculator, Notes, Review, Why (To check), Also in Typeform, Gmail thread id, All Gmail thread ids, Gmail link. It uses enqsave's writer (grid grown first, chunks, tidy-up inside the grid) and writes only to the verified backup sheet. A sheet made before this tab existed is still recognized by its five original tabs. Read me gets a "Gmail enquiries: N" line.

## Bulk email
The Quick pick in the list adds Gmail: all / build enquiries / open house RSVPs, and All enquiries (Typeform and Gmail). The Bulk email window gets "1. Who gets it?" (Typeform enquiries · Gmail enquiries · All enquiries, people counted once by address, "(K in both)") and Quick pick chips (Open house RSVPs · N, Build enquiries · N, New this month, Gone quiet). Gmail enquiries get the email as a reply in their own newest conversation. Unchanged: the 1.5 s gap, at most 100 per run, Do not email, the STOP line, the confirm step, and never sending on its own. To check and hidden enquiries are left out.
Campaigns > **Send to the N not sent** with a different "Who gets it?" group: people who were not in that campaign are added to it (pending, or skipped with the reason) before the run, so everyone is emailed and recorded (O2).
Whatever "Who gets it?" says, people who already got this campaign's email (`sent` in its recipients, or an email with this `campaignId` on their record) are left out on the confirm step ("N people already got this email and are left out", the count on Send N emails) and again right before the run (retest R22). The result message says what was and wasn't sent: "2 bulk emails sent from Gmail. 1 failed: see the summary." / "No bulk emails were sent. 1 failed: see the summary." (R31).

## Note for merging
bulk.js keeps its functions inside `__bmMod`, so it needs one hook line (`window.__bmX`, read and replace) for gmenq to extend it.

## Opening the planner (openfix O1/O2)
- A new record's id is `gmet<thread id>` (older random ids stay); notes written by the check have ids from the
  conversation / email and the email's time; `updatedAt` / `summaryAt` are the newest email's time. Two devices reading the
  same new email make the same record.
- A record changes only when its conversation has an email it does not have yet. A reply sent from here kept as
  `local-…` is replaced by the same email read back from Gmail (id, time, address), not added again.
- The automatic check (daily tick, opening the Gmail list) is claimed in the room first (key `gq`, 3 minutes): when
  someone else here claimed it, this page leaves it to them. Not run on a restore point.
- A successful check sets `gmail.recheckV = 3` (records it made follow the current rules), so the one-time recheck does
  not leave a change behind on the next open.
- Timing (unchanged, intended): the automatic daily check runs from the morning time (8:00 America/Edmonton, the client
  invoice check's time) once per Edmonton day (`lastSync` compared by the Edmonton day, not the UTC day). Opened between
  midnight and 8:00 it does not run on its own; opening the Gmail list still checks when the last check is over 1 hour old.
