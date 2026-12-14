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
6. Errors: `not_granted|not_writer` → "You can view this calculator but not save it"; `conflict` → "Someone saved at the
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
until Save for team.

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
  (fields only they changed keep their value; a field both changed keeps theirs and is listed in the note).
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
  - **clean page** (S17): the page is the app as written, not the live page: `<html>` gets its written attributes back
    (`window.__ecH0`, `data-theme="light"`, no `style`), and nodes the app never writes are dropped (elements beside
    head/body, custom elements, scripts with attributes other than the data block, extension links/styles).
  - **which copy it was built on**: `<script id="ec-pub" type="application/json">{base, chain}</script>` right after the
    store script (not part of the data).
  - **the last save is kept on this device** (S2): `localStorage[<key>:last] = {at, base, ops, t}` (what this save
    changed). On a later load: our save is the team copy → keep; the team copy was built on it (chain) or holds those
    changes → drop; otherwise (someone saved over it from an older copy) the changes are put back as unsaved changes
    with the note *"Your last save was replaced. … Press Save for team to save them again."* Kept at most 7 days.
- **View only** (S14): the first `not_granted / not_writer / consent_required / capability_*` refusal marks the copy
  view only: client invoice and enquiry autosaves stop (no retries), Discard drops their changes, and Send / Mark as
  sent / numbering / bulk and Gmail-reply sends / the inbox check are off with a short reason.
- **Restore point showing** (C4): the same actions are off ("A restore point is showing. Sending, marking as sent and
  numbering are off until you click Save for team or Undo restore."), so no send record or invoice number is made on
  the restored copy and the inbox check does not run against old data.
- Tests: `tests/fix_save_test.py` (S2, S3, S5, S7, S14, C4, K3, S16, S17; 2 and 3 people).
- Nothing about what is saved changes: one shared copy, same data. Without `room` (signed out / public link) only the
  field rule applies.
