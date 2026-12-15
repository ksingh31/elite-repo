# 6. Unsaved changes, drafts, stale drafts, undo restore, save flow

## 6.1 Where data lives
| what | where | who sees it |
|---|---|---|
| Team copy | artifact: `<script id="store">` of the published page · AWS: S3 `store/store.json` (versioned) | everyone |
| `PRISTINE` | the team copy as loaded/saved (string) — baseline for diffs and Discard | this tab |
| Device draft | `localStorage['ec-calc5'] = {base: savedAt, data: store, at, restore}` | this device |
| Stale draft | `localStorage['ec-calc5-stale'] = {at, data}` | this device |
| Undo restore | `localStorage['ec-calc5-undo'] = {data, dirty, restore, at}` | this device |
| View | `localStorage['ec-view'] = {cur, bud}` (project/budget being looked at) | this device |
| To check name | `localStorage['ec-tc-name']` | this device |
| Colour mode | `localStorage['ec-theme'] = 'light' \| 'dark'` (absent = light) | this device |
| Item types reopen | `sessionStorage['ec-types-reopen']` | this tab |
| Next view after reload | `sessionStorage['ec-next'] = {proj, bud, hash, at}` | this tab |

## 6.2 Load
`store = migrate(JSON.parse(PRISTINE))`. If a device draft exists with `base === store.savedAt` and `data.v === 4` →
load it (`dirty = true`, `draftLoaded`, `draftAt`, `restoreMark`). If a draft exists but its base differs (someone saved
since) → move it to `ec-calc5-stale` and drop it (+ the undo copy). Without a draft, the device view (`ec-view`) picks
the project/budget.
**A write just before a reload** (retest C4 investigation): Chromium can open the reloaded page before a localStorage
write made a moment earlier has landed; the new page then reads the old value and the write is dropped (reproduced on a
bare page that reads localStorage at start, about 1 reload in 6; and on the app before and after the retest fixes).
So every write / remove / clear of `ec-calc5` and `ec-calc5-undo` is also kept in this tab's sessionStorage
(`<key>:m = {t, v | gone}`) with its time also in localStorage (`<key>:t`). Before the draft is read, a mirror newer than
the localStorage time (this tab's own write that went missing) is written back; a later write from another tab wins.

## 6.3 Editing
`persist()` sets `dirty`, writes the device draft and repaints the save state (`#savestate`: "Unsaved changes" /
"All changes saved", click → See what changed). `persistClean()` (upgrades) clears `dirty` when the store equals the saved
copy again. `curDiff()` = `diffStores(migrate(PRISTINE), store)` (cached by JSON key) → plain-language list grouped by
Company / Projects / Budgets (project field words via `words`, money/months formatting, budget line edits, invoices,
payments, upgrades, versions, item types) and the set of changed item ids (row markers on the Budget page).

**Notice bar** (`#nbar`, `renderNbar`):
* dirty: "N unsaved changes (from <time>, kept on this device). Only you can see them until you save." [See what changed]
  [Save for team] [Discard]
* after a restore: "Showing the restore point from <when> (<source>). Nothing is saved for the team yet · N differences"
  [Undo restore] [See what changed] [Save for team]
* stale draft: "Your unsaved changes from <time> weren’t loaded because someone saved a newer version since."
  [Download my changes] (`my-unsaved-changes.json`) [Dismiss]

## 6.4 Leave / switch guards (same popup style everywhere)
* Changing page, project, budget, making/duplicating a budget while dirty → `guard(fn)` modal `#modal`
  "Save or discard your changes first": **Save for team / Discard changes / Cancel** (then continues with the action).
* Closing a window with typed-but-not-added values (`requestClose`: invoices & payments, item types, new version) →
  `#dmodal` "Discard what you typed?": **Discard and close / Undo my changes and close / Keep editing** (the second also
  restores the window's snapshot taken when it opened).
* Discard all → `askQ` "Discard your unsaved changes?" (lists the count) → `discard()` = reload `PRISTINE`, clear draft
  and undo, re-render, and `tcOnDiscard()`.
* Browser leave (`beforeunload`) warns while dirty (with real differences) and not saving, and while To check rows are staged.
* A refused (red) amount box (R16, `fixmoney`: `fmRed()` = a money box marked `fm-bad` / `aria-invalid` on the page
  being looked at or in an open window) blocks **Save for team**: nothing is published, an error toast "Not saved. Fix
  the amount marked in red first…", the box is opened (closed `<details>`), scrolled to, marked with the search highlight
  (`hlMark`) and focused. Leaving / reloading the page asks first (`beforeunload`); changing page in the planner asks
  "Leave the amount marked in red?" (Discard / Go back, `wnLost` → `wnLeave`).
* See what changed (`#chmodal`): the list + **Save for team / Discard all changes / Close**.
* Destructive actions (delete project/budget/version/item/invoice/type) use `confirmBox` with a typed word (`delete`).

## 6.5 Save for team (`saveTeam`)
1. If team save isn't available → toast "Changes stay on this device".
2. Busy overlay (`setBusy`: all save/backup/discard buttons disabled; double clicks ignored).
3. If Google Sheets is available: **back up first** (`writeBackup('Save for team', store)`); a backup failure is only a
   warning toast — the save continues.
   (Since the background backup (`fastsave`) only budgets without a sheet are backed up first; the message on failure is
   "The Google Sheets backup didn't work: …" — nothing is "saved" yet.)
4. `artifact.publish(build)`: the page is built by `build()` **when the save really goes** — inside the save lock,
   after any typing wait (6.9) — from the newest copy: `savedAt = now ISO`; `json = JSON.stringify({...store, savedAt})`
   with `<` escaped; `html = TEMPLATE` with the store script replaced. The publish wrapper (6.9) turns it into a clean
   page before it goes. Manage item types (`saveTypes`) and the client invoice / enquiry autosaves build the same way.
5. Success: `store.savedAt = savedAt; PRISTINE = json;` clear diff cache, `restoreMark = null`, remove undo / stale.
   If the store still equals what was saved: `dirty = false`, draft removed → "Saved for the team. Everyone now sees
   these numbers." Otherwise (something changed while it saved) it stays an unsaved change (`persist()`), with
   "Saved for the team. A change made while it was saving is not saved yet: click Save for team again." (S7)
   Only now does the background Google Sheets backup start, with the copy that was saved; a failed save starts no
   backup (K3).
6. Errors (all warning / error style, R18): `not_granted|not_writer` → "You can view this calculator but not save it"; `conflict` → "Someone saved at the
   same time. The page reloads to their version." (the AWS adapter reloads after 2.5 s; the draft then becomes a stale
   draft with Download); otherwise "Save failed. Your changes are still on this device."

AWS build: `publish(html)` extracts the JSON and `PUT /api/store {store, baseVersion}`; S3 `If-Match` makes concurrent
saves safe (409 → `conflict`). See [../architecture.md](../architecture.md).

## 6.6 Restore and Undo restore
Backups window → restore point → `askQ('Are you sure?' …)` → `loadBackup(row)`: reads `'Backup data'!A<row>:<last>`
(`L` for up to 9 parts, wider for more: the part count from the list's column C, re-read wider if C says more), joins
parts `D..` (count in C; each part's leading `'` is removed when the plain join is not JSON; a row with a missing part
says "This restore point is incomplete … Pick an earlier one."), requires `v === 4` and `projects[]`, keeps sheet ids the current
budgets know, saves the current screen (incl. unsaved edits) to `ec-calc5-undo`, keeps `savedAt` (so it is a draft on top of
the current team copy), migrates, keeps the selected project/budget when they exist, sets `restoreMark = {when, source}`,
persists → yellow bar. **Undo restore** puts back exactly the previous screen (dirty or clean). Nothing reaches the team
until Save for team. Client invoices numbered now and the invoice counters are kept as they are now (retest R19, see
[11.4](11-billing.md#114-numbers)).

## 6.7 Checkbox rule
Global handler: only the checkbox box itself toggles; clicking label text does nothing (applies to all current and future
checkboxes). Boxes are enlarged for touch instead of making labels clickable.

## 6.8 One list for "Unsaved changes" (`dirtyfix`)
The header chip, the yellow bar and the "Your unsaved changes" popup all go by the same list (`curDiff()`).
1. `diffStores` gets a last pass that writes a plain line for every saved change the other parts do not describe
   (client invoice details, invoice numbering, Google Drive / Sheets links, spent amounts, ...). If the two copies still
   differ and nothing was written, one "Other saved details changed" line is added, so nothing real is hidden.
   Null, empty and missing values count as the same.
2. When that list is empty (and no restore point is shown) the device copy is the team copy: the dirty flag and the kept
   draft are cleared and the chip says "All changes saved".
3. With no changes the popup shows only the message and Close.
Device-only state (open project, open budget) is not a change for the team. Client invoices and enquiries save on their
own (see [15.1](15-client-invoice-email.md#151-autosave), [14.6](14-sales-enquiries.md#146-saving-and-the-enquiries-backup-sheet-enqsave))
and are kept by Discard. Tests (build workspace): `dirty_test.py`.

## 6.9 Several people at once (`sync` + `coedit`)
Every save publishes a new version of the page and the host reloads every open copy (the saver's too).
- **Unsaved work survives the reload** (`sync`): this person's changes are put back on top of the new team copy
  (fields only they changed keep their value; a field both changed keeps yours and is
  listed in the note with both values and a **Use theirs** button — see 6.10).
- **Nobody is reloaded mid-word** (`coedit`, `room` capability): each open copy tells the others when it is typing
  (presence `typing:true`, cleared 6 s after the last key). Any save (Save for team or automatic) waits while someone
  else typed in the last 12 s, at most 90 s, with the note *"Someone else is typing. Your changes will save as soon as
  they pause."* A copy that just opened and has not been touched waits 15 s before an automatic save while others are
  here (no re-save loops).
- **Automatic saves wait for the person to finish** (`coedit`): client invoice and enquiry autosaves no longer fire
  ~2 s after the last key; they go when the person leaves the text field (clicks outside, closes the window, presses
  Save), at most 5 minutes in one field. Search boxes don't count. Budget lines etc. are saved only with Save for team.
- **Leaving the page** commits the field being typed in (`change` on `pagehide`), so it is in the device copy.
- **An open form counts as typing** (S5): while the Invoices and payments window has typed text in its new invoice /
  payment form, or the New version window has a typed note, the presence stays `typing:true`.
- **Windows come back after the reload** (S5, `coedit`): the Invoices and payments window (line, version, open form,
  everything typed, focus) and the New version window are kept in `sessionStorage['ec-win-reopen']` (on typing, on
  open / close, on `pagehide`) and reopened on the next load within 2 minutes, with a note — only when its form had
  typed text (what a reload would lose). A window closed on purpose, or left open with nothing typed, is not reopened;
  a line that no longer exists is not.
- **One publish wrapper** (`sync`, S16): set on `artifact` the moment the host answers (and re-checked every 0.2 s for as
  long as the page is open: no fixed time after which it gives up). In order: the typing gate (`coGate`), one save at a
  time across tabs (Web Locks), then the caller's `build()` (S3), then:
  - **refuse a stale save** (S2): presence also carries `ver` (this copy's team save) and `chain` (the saves it was built
    on). If another open copy's chain holds this copy's `ver`, this save is refused as `conflict`; the change stays
    unsaved and is merged after the host's reload.
  - **the saver announces the new copy** (R1): after a publish that worked the wrapper sends presence
    `{ver: <new savedAt>, chain: <its chain, last 12>, typing: false}` straight away (the page's own baseline only moves
    when the caller returns), and a tab that follows a save made in another tab (`syGot "saved"`) announces it too.
  - **the news outlives the saver's tab** (R3): every copy keeps the newest copies it has heard of in the room (in
    memory, at most 8; read when the room signals that the people changed (`onPeers`), and every 1 s as a fallback, so a
    copy announced by someone who leaves a moment later is still kept) and passes them on in its own presence (`top`: up
    to 3 `{ver, chain}`), so a stale save is
    refused even after the saver closed. A page whose last save (`:last`) was replaced passes that save on as well;
    the person whose save replaced it (built on the same copy, made later) is told once: *"Your save at … replaced a
    colleague's save from … They get their changes back as unsaved changes when they next open the planner."*
    The room keeps nothing once everyone has left: then only the S2 note on the saver's device is left.
  - **newer app code** (R11): the build id is a hash of the app's main script (`syBuild()`, the same code gives the
    same id). Presence carries `b` (build) and `t0` (when the page was opened) and the newest other build heard (`nb`);
    each page also leaves `localStorage[<key>:b:<build>] = t0` and tells the other tabs (`hello`). A page opened earlier
    than a page running other code refuses every publish (`conflict`, `err.build`): the change stays, and the note
    says the planner was updated, with **Reload**.
  - **a refused save** (R4): an error-style note above the yellow bar (*"Your save was stopped. Someone else saved a
    newer version. Your changes are kept on this device…"*) with **Load their version**: the device copy is written,
    the page reloads (no leave-page question), and the changes are put back on top of the newest copy (6.10). The
    callers' messages use `syErrText()` / `syErrKind()` (error style); enquiry autosaves don't retry a refused save.
  - **time limit** (R13): a publish that has not answered after 30 s (`SY_PUBMAX`) fails with `timeout`: *"Couldn't
    save, try again. …"*, the changes stay, the busy screen and the tab lock are let go.
  - **clean page** (S17): the page is the app as written, not the live page: `<html>` gets its written attributes back
    (`window.__ecH0`, `data-theme="light"`, no `style`), and nodes the app never writes are dropped (elements beside
    head/body, custom elements, scripts with attributes other than the data block, extension links/styles).
  - **which copy it was built on**: `<script id="ec-pub" type="application/json">{base, chain}</script>` right after the
    store script (not part of the data).
  - **the last save is kept on this device** (S2): `localStorage[<key>:last] = {at, base, ops, t}` (what this save
    changed). On a later load: our save is the team copy → keep; the team copy was built on it (chain) or holds those
    changes → drop; otherwise (someone saved over it from an older copy) the changes are put back as unsaved changes
    with the note *"Your last save was replaced. … Press Save for team to save them again."* Kept at most 7 days.
    This goes through the same merge as any other (R5 R6 R9): `:last` also keeps an outline of the copy the save was
    built on (`sk`: budgets, versions, lines, invoice / payment ids), passed to `syPost` as the base, so invoices and
    payments added meanwhile to a version that our new version made old are copied to it (and the other way round);
    places someone changed after our save are listed in the note (*"N places were also changed by someone else after
    your save. We kept yours."*, Yours / Theirs, **Use theirs**), with the "Please check" notes under it.
    The note itself (R14) is kept on this device (`<key>:lostban`, localStorage + sessionStorage, with the team copy it is
    on) and shown again after a reload while those unsaved changes are still here on the same team copy; it is dropped
    when it is dealt with (Close, Save for team, Discard / nothing left unsaved).
- **View only** (S14): the first `not_granted / not_writer / consent_required / capability_*` refusal marks the copy
  view only: client invoice and enquiry autosaves stop (no retries), Discard drops their changes, and Send / Mark as
  sent / numbering / bulk and Gmail-reply sends / the inbox check are off with a short reason.
- **Restore point showing** (C4): the same actions are off ("A restore point is showing. Sending, marking as sent and
  numbering are off until you click Save for team or Undo restore."), so no send record or invoice number is made on
  the restored copy and the inbox check does not run against old data.
- **Nothing changed** (R12): Save for team when the copy equals the team copy (`sySame`, restore point not showing, no
  budget waiting for its first backup sheet) publishes nothing and says *"Everything is already saved."*
- **Saves close together** (R12): a tab that follows team saves made in another tab moves its data at once, but redraws
  at the first save and then once 2.5 s after the last one (not once per save). The host's own reload after each
  publish is not the page's to delay.
- Tests: `tests/fix_save_test.py` (S2, S3, S5, S7, S14, C4, K3, S16, S17; 2 and 3 people), `tests/fix_rsync_test.py`
  (R1 R3 R4 R11 R12 R13) and `tests/multiuser_test.py` (the retest's multi-user save list, 2 and 3 people;
  scenarios of later batches print `XFAIL <id>`), `tests/fix_rmerge_test.py` (R5 R6 R7 R9 R10 R14 R15, reload RL).
- **Manage item types from an old page** (R10): the same stale check and merge as Save for team (built inside the lock
  from the newest team copy); when it is stopped the item types window closes (the change is kept as an unsaved change)
  so **Load their version** can be clicked.
- Nothing about what is saved changes: one shared copy, same data. Without `room` (signed out / public link) only the
  field rule applies.

### 6.9.R8 Half-typed text in every open form survives a reload (`coedit` 5, R8)
* Invoices and payments and New version: as before (`ec-win-reopen`); now also the Money in / out choice (We paid /
  Refund back / Credit note, Money already received) and New invoice's Invoice / Credit note, and the New version window
  counts as typed in when its name was changed (`verPending`).
* Every other window (`#comodal`: Home "Add a vendor invoice", Bills to pay, vendors, enquiries, client invoice windows…;
  `#qmodal`: New budget name…): the click that opened it is noted (only a click made while no window was open and that
  changed no data, `draftAt` / `dirty` unchanged) with the page, the window title and, once something is typed, the
  values (by id, else by position). Kept in sessionStorage `ec-form-keep` for 2 minutes. After the reload the page is
  shown, the same opener is clicked again and, if the same window opens, the values are put back (choices first, then
  text), focus returns, and a note says so. Page forms not added yet (`#dn-name`, `#bnewcat`, `#nt-input`) keep their
  text the same way. An open form with typed text counts as typing for the others' saves (`coForm`).
* Presence also carries `name` (the Sales "Who are you?" name on this browser) and `saved` (the team copy this
  browser saved last): the "someone saved" note says "Ana saved changes." when the person who saved it is known (R17).
* Waiting on someone typing: "Your changes save within 15 seconds" (Save for team) / "…when they pause, within 90
  seconds" (automatic saves) (R17).

## 6.10 Combining copies after a reload (`sync`, batch merge: S4 S6 S8 S9 S10 S11 S12 S15 U10 O6)
After the merge in 6.9 (`syApply`), `syPost` tidies the merged copy and makes the "Please check" notes. Nothing is
published on load; everything below is an unsaved change until Save for team.
- **Invoiced** (S6): every line whose invoices or Invoiced either side changed gets Invoiced = the sum of its invoices
  (as the Invoices and payments window keeps it). "Invoiced" clashes on such lines are not listed (worked out again).
- **New version made meanwhile** (S4): invoices and payments added (by anyone, since the copy this person started from)
  to a version that is no longer the current one are **copied** to the current version (same line id, else same
  category + item, else a new $0 line), with a note. Other changes to the old version stay there and are listed.
  Both made a new version: this person's goes last (current) and gets a free name (`v3`), with a note.
- **Places changed by both** (S8, U10): the note lists each place as "Budget › version › line: on-screen field name"
  (budget amount, invoiced, notes, invoice no., send history, status history…; never internal keys) with
  **Yours / Theirs** values and a **Use theirs** button (puts the team value back; when nothing differs any more the copy
  is clean and the note closes). The note says how many others have the planner open (room presence; no names, which
  the room does not give — owner decision for a full presence list).
- **The other person is told** (S8, S9): `:last` (our last save; now also in sessionStorage, and saves built straight on
  it add to it) is compared with the next team copy built on it: a value we saved that is now different is listed
  ("someone else changed it after you saved", Yours / Theirs, **Use yours**); a line or budget we deleted that is back
  is listed (**Delete it again**). Within 6 hours of our save. Invoiced on a line with invoices is never listed (R15:
  worked out from them). A budget we deleted (R7): our changes to the projects' links (uses the budget, build cost) are
  part of that delete, not listed on their own, and **Delete it again** also puts them back (projects that someone else
  linked to it stop using it, their build cost = the budget's total, as on delete). Link fields have on-screen names
  ("uses the budget", "budget version"…), never "financing" or internal keys.
- **Deleted but changed here** (S9): the line / budget comes back (as before) and the note asks **Keep it** /
  **Remove it again**. A budget that comes back is linked again to the projects that used it on this device.
- **Likely duplicates** (S10, S12): on the current version, the same invoice twice on a line (vendor + number, or
  vendor + amount + date without a number), an invoice paid over its amount, and two lines with the same category and
  item, where one came from each person, are listed with **Delete my copy** / **Remove my payment** / **Remove my
  line** (only for this person's record, and only when nothing hangs on it). On entry, adding an invoice already on the
  line, or a payment that takes an invoice over its amount, adds a warning note (the record is still added).
- **Lists without ids** (S11: send history, status history, invoice lines, investors, draws, loans…): when both
  changed one, it is merged entry by entry (same length: position by position; otherwise their list + the entries
  this person added − the ones removed). Saved shape unchanged; a real clash (same entry edited by both) is listed.
- **Two tabs, same field, same moment** (S15): each tab message carries a time; a tab keeps its own change when it is
  newer (same moment: the tab id decides, the same way in both), so both tabs end with the same value.
- **Gmail** (O6): two Gmail enquiry records for the same conversation become one (the team's), with both sets of emails,
  notes and status history; enquiry replies with the same Gmail id and client invoice replies with the same message id
  are kept once; the morning run marker keeps the finished run, else the one that started first.
- The device copy is also kept in this tab's sessionStorage (`<key>:mine`), because the localStorage copy can be lost in
  the reload; it is only read by the merge.
- Tests: `tests/fix_merge_test.py` (2 and 3 people, two tabs, banner at 375/390/768/1300 light + dark).

## 6.11 Save status, who is editing, out-of-date page, who saved (`uisave`, UI2 UI5 UI11 UI12)
- **UI2 one save status.** The header pill `#savestate` (same spot on every page; still opens See what changed) reads:
  `All changes saved · 4:12 pm` (time of the team copy on screen; date added when not today; on phones the time sits
  under the words), `Unsaved changes (3)` (the `curDiff()` count, the same as the yellow bar), `Saving…` (while any
  publish runs: Save for team and the automatic saves, via `usPubHook` in module sync's publish wrapper, or the Save for
  team overlay), `Couldn’t save, try again` (after a failed / timed-out / refused publish while changes remain; the
  yellow bar starts with the same words; clicking the pill saves again, or for a refused save goes to Load their version
  / Reload). A good save, Discard or no changes left clear it. No second bar.
- **UI5 who is editing.** Presence (`coPres` → `coMeNote`) also carries `name` (Sales "Who are you?", else
  localStorage `ec-my-name`, typed once on the device; `-` = Not now) and `ed` = what this page is editing:
  `{k:'line', b, bn, i, n, w:'pay'?}` (a budget line's field, or its Invoices and payments window) or `{k:'page', n}`
  (a field on another page / window; search, header pickers and buttons don't count). Others see a slim line above the
  yellow bar (`#us-who`: "Ana is editing Framing (invoices and payments) · Ben has the planner open") and a tag
  "Ana is editing" on that line of the budget on screen (also on a closed phone line). The name is asked in that line
  only when someone else is here; never a popup, never blocks. A typed name that is on the Sales team list also sets
  Sales "Who are you?" (if not picked).
- **UI11 out-of-date page.** Open 3 hours since load (`SY_T0`), or someone here has had a newer team copy for 30 s
  (`syStale`): `#us-old` "This page is out of date, reload to get the latest" with Reload (module sync's
  `syLoadTheirs`: draft + list of changes kept, no leave question) and Not now (1 hour). Starting to type in a field on
  an out-of-date page also shows a warning message. Not shown while sync's own "planner was updated" / refused note is.
- **UI12 who saved.** The published page's `#ec-pub` meta gets `us:{at, by, n, ch:[{g,t,c}] (≤30)}`: the saver's name
  and the save's change list (`diffStores(base, saved)`, the See what changed words). The receiving page's note says
  "Ana saved 2 minutes ago." (presence name first, else the page's `by`; relative time redrawn every 3 s) and lists the
  first 3 changes with "Show N more"; also on the merge note. Older pages without `us` keep "Someone else saved ...".
- Tests: `tests/ui_uisave_test.py` (2 and 3 people, 375/390/768/1300 light + dark).

## Background changes (openfix O4, module bgchg)
Changes the app makes by itself — the automatic Gmail enquiry check, the morning run (Typeform sync, enquiry reply
check, client invoice reply check), the Sales view's automatic Typeform sync / reply check — are saved for the team by
the usual autosaves (enqsave / invsave) and are **not** the person's own unsaved changes:
- each background run notes what it changed (syDiff of the parts it may change, before / after); the person's own edits
  are the differences from the team copy with those changes put on it (syApply). A background value the person edits
  afterwards counts as their edit again. The note is kept on this device (localStorage `ec-bg`) until the device copy is
  the team copy again.
- the yellow bar, the pill's "Unsaved changes (N)", the leave-page question and Discard's count use only own edits; with
  only background changes there is no yellow bar and the pill says "All changes saved" (tooltip: being saved on its own).
- own edits all on another page: "N unsaved changes on <page>".
- See what changed lists every line, grouped by page ("On this page (…)" first), background lines marked
  "Found in Gmail, saving automatically" or "Automatic check, saving automatically".
- enqsave: the on-open save waits for the host's save connection however late it comes, and a 15 s safety net saves an
  enquiry change with no save planned, running or failed.
