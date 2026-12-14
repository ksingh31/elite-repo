# 7. Google Sheets backups, restore points, sync check, daily backup

**Permission rule (standing):** every sheet the team provided is an ORIGINAL and READ-ONLY. The only sheets ever written
are the calculator's own backup sheets: **one Google Sheet per budget**, named `<budget name> – backup` (en dash), inside
the backup Drive folder (`BACKUP_FOLDER` constant in the app; placeholder `YOUR_BACKUP_FOLDER_ID` in this repo). The
invoice sheet and the retired master sheet are never written (`TC_RO`, and the server deny list in the AWS build). There
is no master backup sheet any more (`opt.main` code path is kept but unused). The company records (customer invoices,
company payments, vendors, payables) have one more backup sheet, `Company – backup` (7.8).

**Where (company folder):** since Dec 2026 the backup folder is the company's own Drive folder (admin account:
My Drive › Elite Craft › Company › Project Budget › Invoices › Estimates; `BACKUP_FOLDER`/`ADMIN_FOLDER`, repo
placeholder `YOUR_BACKUP_FOLDER_ID`). The previous folder is `OLD_BACKUP_FOLDER` (`YOUR_OLD_BACKUP_FOLDER_ID`). Module
`drvroot`, once per page load when the connector is ready:
1. `get_file_metadata` on the company folder. Reachable with `canAddChildren` → it is used. Drive says not found /
   no permission, or `canAddChildren:false` → the old folder is used for this session and the Backups window shows
   *"This Google account can't add files to the company Estimates folder yet … Ask admin@elitecraftbuilders.com to
   share the Estimates folder with you (Editor), then reload."* Any other error keeps the company folder.
2. Tidy-up of the old folder (folders directly inside it only, nothing deleted): `Sales` → `Enquiries`,
   `Company` → `Company records`, and when the company folder is usable every sub-folder Drive lets us move
   (`canMoveItemWithinDrive`) is moved into it with `update_file parentId`. Ids do not change, so every remembered
   sheet and folder keeps working.
3. `bkFolder`, `sheetFor`, `esIds`, `iaIds` wait for steps 1–2 (at most 25 s) so nothing is made in the wrong place.

Final layout under the company folder: `Budget sheets`, `Company records`, `Daily snapshots`, `Enquiries`
(`Enquiries backup` sheet, 14), `Client invoices` (`Client invoices backup` sheet + `Invoice PDFs`, 15).
Files keep their creator as owner (Drive rule); the company folder's sharing decides who can open them.

**Folders (structured):** inside the backup folder the app and the daily task keep three sub-folders, found by title with
Drive `search_files` (`parentId = '<folder>' and title = '<name>' and trashed = false and mimeType =
'application/vnd.google-apps.folder'`) and made with `create_file` (folder mime type) when missing:

| Sub-folder | Holds | Store field |
|---|---|---|
| `Budget sheets` | new per-budget sheets (`sheetFor` creates them here; older sheets stay in the root and are still found there first) | `store.bkFolders.budgets` |
| `Company records` | `Company – backup` | `store.bkFolders.company` (sheet id: `store.coSheet`) |
| `Daily snapshots` | `planner-snapshot-YYYY-MM-DD-HHMM.json` files (7.9) | `store.bkFolders.snapshots` |

Folder and sheet ids are additive store fields, saved like `budget.sheetId` (a new id = unsaved change, "click Save for
team so the calculator remembers it"). Any folder failure (search or create) falls back to the backup folder itself and
is not remembered, so a backup is never blocked by the folders (`bkFolder`, `bkSheetIn`).

## 7.1 When backups run
* **Save for team** → publishes first; only a save that worked starts the background backup of the saved copy
  (`fsBackup`; failure = warning only). A new budget with no sheet is no exception: its sheet is made by that
  background backup, never before the save (R20; a failed save makes no Google call).
* **Back up now** (Backups window) → every budget, includes unsaved changes ("This includes your unsaved changes").
* Both then back up the **company sheet** (7.8) when there is company data. A company failure is reported in the message
  ("The backup of the company sheet stopped while …") and in the Backups window; it never undoes or blocks the budget
  backups (a budget failure still lets the company sheet run, then the budget error is shown).
* **Daily** at 22:37 America/Edmonton: Claude scheduled task ([../daily-backup-task.md](../daily-backup-task.md)) or, in
  the AWS build, the EventBridge Scheduler Lambda (`api/src/backup.mjs`). Skips a budget whose last log row is < 2 h old
  or whose log column G equals the store `savedAt` (nothing changed). It then backs up the company sheet, writes a
  daily snapshot and applies the 30-day retention (7.9).

## 7.2 Pure builders (shared by app, daily task and Lambda)
`buildBackup(store, calc, source, when)` between `/*BACKUP*/ … /*ENDBACKUP*/` and
`buildSheets(store, calc, source, when, existing, opt, files)` between `/*SHEETS*/ … /*ENDSHEETS*/`.
`when` = Edmonton time `YYYY-MM-DD HH:MM` (`edmNow()`), `existing` = `[{sheetId, title}]` of the target sheet,
`opt = {budget: id}`. Output `{structure, perTab, finalize, log, data, head, tabs}`.

`buildBackup` also computes per-project rows (name, option, sell, net sell, lot, build, budget source, ranges, sale type,
overhead, cost, profit before financing, investor return lo/hi annualized, financing, profit, cash, ROI, investor cash and
earnings), investors, budgets/items/payments/invoices tables (with SUMIFS formulas) for the historical full-workbook
layout; today only `log` and `data` of it are used by the per-budget sheets:
* `log` row: `[when, source, #projects, #budgets, #payments, json length, store.savedAt]` → **Backup log** tab
  (header: When, What triggered it, Projects, Budgets, Payments, Data size (characters), Calculator saved at).
* `data` row: `[when, source, partsCount, part1, part2, …]` = the **whole store JSON** split in 40,000-character parts,
  **each part prefixed with `'`** so Sheets always keeps it as text (a connector that writes "as typed" drops the
  apostrophe itself; restore removes it otherwise) → **Backup data** tab (a restore point; header When, What triggered
  it, Parts, Data part 1…N). No limit on the number of parts: `buildSheets` makes a new Backup data tab
  `max(12, 3+parts)` columns wide, and widens an existing one with `updateSheetProperties gridProperties.columnCount`
  when `existing[].gridProperties.columnCount` is smaller (never narrows; when the caller doesn't pass the size and
  more than 12 columns are needed it widens to `max(3+parts, 60)`). The app, the Lambda and the daily task ask
  `get_spreadsheet` for `sheets.properties.gridProperties` too. A restore copy of 1,600,000+ characters still works
  (tested to 1.7 M / 43 parts) but the backup message warns "The restore copy is now N characters; … ask for the
  backups to be checked before it passes 2,000,000".
* Budget items (historical table): amount = base + Yes upgrades; Payments: a blank method is written as `Not recorded`
  (so it counts in the methods summary).

Text cells that start with `= + - @` are prefixed with `'` (`txt`) so Sheets never treats them as formulas; `uv()` also
quotes numeric-looking strings / leading zeros, keeps `YYYY-MM-DD` and `=HYPERLINK(`.

## 7.3 Per-budget sheet layout (latest version only)
Tab order after a backup: `Read me` (sheet id 0, renamed from Sheet1), `Summary`, `Budget`, `Trade`, `Material`,
`Service`, `Other` (type tabs only when they have rows), then any other tabs (To check, the team's own tabs), hidden
`Backup log`, `Backup data`.

**Summary** (teal): title = budget name; sub line "Project: <linked projects> · latest version vN (date) · last backup
<when>. Made from the calculator; anything typed here is replaced at the next backup." (row 2 — used to verify a backup);
big tiles Total amount invoiced / Total amount paid / Balance due / Budget (with upgrades when any) / Invoiced vs budget;
**Budget and upgrades** tiles (only with upgrades): Budget base, Upgrades (Yes), Budget total (incl. upgrades), Projected
final cost (incl. upgrades), Upgrades set to No (not counted); **By type** table (Type, Invoices, Total, Paid, Balance + All
types); **By category** (without upgrades: Category, Budget, Total invoiced, Amount paid, Balance due, Variance; with
upgrades: Category, Budget base, Upgrades (Yes), Budget (with upgrades), Total invoiced, Amount paid, Balance due,
Variance (invoiced − budget with upgrades), Projected final cost) + Total; **Upgrades** section (with upgrades): Category,
Budget line, Upgrade, Requested by, Status, Added to total, Price, Counted in budget, Note, total row "All upgrades (n) … n
Yes", No rows greyed; **Payments by method** (Method, Payments, Amount + All methods).

<a id="budget-tab"></a>**Budget** (navy, frozen row 1 + column 1): columns A–J = Item, Budget (header "Budget (lines: base, ↳
upgrades, line total)" when upgrades exist), Actual invoiced, Variance, Variance %, Amount paid, Balance due, Invoices,
Notes, Item id (don’t edit). Per category: a group row (category, Σ line totals, invoiced, variance, %, paid, balance,
"N items"), then per line:
* no upgrades: one row `    <name>` with base budget, invoiced, variance, %, paid, balance, #invoices, note, **item id**.
* with upgrades: `    <name> (base)` row (base in B, #invoices, note, item id), one italic sub-row per upgrade
  `   ↳ Upgrade: <name> (<by> · <status> · Yes|No)` (+ ` – $x not added` when No; B = price when Yes, 0 when No; I = note;
  **J = `up:<itemId>:<upgradeId>`**; No rows grey), then a bold `    Line total: <name> (base + Yes upgrades)` row with line
  total, invoiced, variance, %, paid, balance and **J = `sub:<itemId>`**.
* Final `Total` row: Σ line totals, invoiced, variance, %, paid, balance, #invoices. Conditional formats: variance > 0.5
  red, balance due > 0.5 bold red. Money `$#,##0.00;-$#,##0.00;"-"`, percent `0.0%`.

**Trade / Material / Service / Other** (one per invoice `kind`, colour per type, frozen 5 rows): title + filter hint,
totals block (Total amount, Amount paid, Balance due, Invoices), header (Category, Name, Invoice no., Date, Total amount,
Amount paid, Balance due, Mode of payment, Notes, Row id (don’t edit)) with a basic filter, rows grouped by budget line in
category order (group row "<line> · N invoices" with sums), invoices sorted by date. Row id = invoice id, or `pay:<id>` for
payments not tied to an invoice ("<ref> (no invoice)", negative balance, note "Deposit or payment not tied to an invoice",
placed in the line's first invoice kind). Mode of payment = methods/refs of the linked payments (`mode()` merges method
and reference sensibly); Notes = invoice note unless it repeats the mode/ref.

**Read me** (A1:B8): what this is, what each tab means, when it updates, last backup.

## 7.4 Safe swap (`writePlan`) — a failure never leaves empty tabs
1. `structure`: delete leftover `… (updating)` tabs of ours, rename sheet 0 to `Read me`, add every new tab hidden as
   `<Tab> (updating)` (sheet ids chosen to avoid existing ones: base id + 5000*n), add `Backup log` / `Backup data` (hidden,
   2000×12) when missing (+ their header rows).
2. For each `perTab`: `update_values` in chunks of **250 rows** (`'<title>'!A<r>:<lastCol><r+n-1>`), then the formatting
   requests in chunks of **400** (`repeatCell`, `updateBorders`, `updateDimensionProperties`, `setBasicFilter`,
   `addConditionalFormatRule`, all with remapped sheet ids).
3. Check `'Summary (updating)'!A2` is not empty (else stop: old tabs are intact).
4. Re-read tabs; if a staged tab is missing ("another backup ran at the same time") stop.
5. ONE `batchUpdate`: `deleteSheet` for the current tabs named exactly Summary/Budget/Trade/Material/Service/Other, then
   every `finalize` request except deletes (rename staged tabs to final names, unhide, order them from index 1, move other
   tabs after them).
6. Verify `'Summary'!A2` contains `when`; append `data` to `'Backup data'!A1` and `log` to `'Backup log'!A1`.
   **One Save for team restore point per day** (app, `bksSaveData`): when the sheet's last dated Backup data row is a
   `Save for team` row of the same Edmonton date and this backup is a Save for team, that row is replaced
   (`update_values 'Backup data'!A<r>:<col><r>`, padded with blanks to the old width so no older part is left).
   Back up now, the daily backup, a new day, or a refused update (the AWS guard keeps Backup data append-only) append a
   row as before. The Backup log always gets a row.
Only these six data tabs (and their "(updating)" copies) are ever deleted. "To check", "Read me", "Backup log", "Backup
data" and any team tab are left alone.

Sheet discovery (`sheetFor(b)`): `b.sheetId`, else Drive search `parentId = '<folder>' and title = '<name> – backup' and
trashed = false`, else `create_file` (Google Sheet in the folder). A new id is stored on the budget (Back up now: unsaved change, "click
Save for team so the calculator remembers it"; background backup after Save for team: kept like the folder ids below,
`bksSheetIds` → `ec-bk-ids.sheets`, no unsaved change).
**Deleted budget sheet (R21):** when Google says the remembered sheet no longer exists (not found), the backup finds or
makes a new `<name> – backup` (same search), backs up into it, remembers it and says so ("The Google sheet for X could
not be found (it may have been deleted), so a new sheet was made"). `sheetsCall` does not retry "not found". If no new
sheet can be made, the message says the backup didn't happen (never "nothing was lost").

Error text (`bkErr`) maps connector errors to plain words (connector not available, needs reconnect, etc.). Retries:
0 / 2 / 6 / 15 s, not for permanent errors (`server_not_connected|needs_reauth|denied|not_granted|consent`,
`invalid request|no sheet with|no grid with|already exists|duplicate`).

## 7.5 Backups window (`#bkmodal`)
Budget picker, Open sheet ↗ (or "No sheet yet"), **Back up now**, message line, **Restore points** list (last 30 rows of
`Backup data` with a date in A, newest first, "Latest" tag, source) each with a primary **Restore this copy** button →
confirmation (see 6.6). **Bring changes back from the sheet** (sync check).

**Where backups are kept** (`#bkwhere`, bottom of the window): links to the backup folder, Budget sheets, the Company
sheet and Daily snapshots (a grey label with "made at the next backup" when not known yet), the company sheet's last
backup time (read from its Backup log, Edmonton time) and the last company backup error if any.

## 7.6 Sync check (`syncCheck` / `syncApply`) — edits made in the backup sheet
Reads `Budget!A1:J400`, `Summary!A2`, `Backup log!A1:G`, each type tab `A1:J2000`, the spreadsheet title.
* Refuses old sheets without row ids (type tab header column J not "Row id").
* Budget tab rows whose J is an item id: amount (B) differs → `item-amt`; note (I) differs → `item-note`. Rows with J
  `up:…` / `sub:…` are made by the calculator and **never read back**.
* Type tab rows with an invoice id: vendor / invoice no. / date / amount / type (tab) / notes differences → `inv-upd`;
  paid (F) differs → `inv-paid` (adds a payment of the difference, method "Refund / credit" if negative else "Not recorded",
  ref "From project sheet"). Rows with `pay:` ids are skipped; group rows ("N invoices") skipped.
* Rows without id with an amount → `inv-new` (needs a budget line named like column A; otherwise flagged and not tickable).
* Invoices in the calculator not found in any type tab → `inv-del` (unticked by default).
* If the sheet's last log "Calculator saved at" is older than the store's `savedAt` (stale sheet) or there are > 40
  differences, nothing is pre-ticked and a warning explains why. "Compared with <sheet title> (last backup <when>)".
* Apply selected → changes are unsaved edits; `act` recomputed on touched lines.

## 7.7 Server-side guard (AWS build)
`api/src/guard.mjs` enforces the same rules for every write coming through `/api/mcp` and for the daily Lambda: deny list
always wins; target must be in the backup folder (Drive parent check) or the explicit allow list; only the request types
above; `deleteSheet` only for the six data tabs (or their "(updating)" copies); To check only one K:L row; Backup data / log
append-only. Drive: a sheet counts as a backup sheet when its parent is the backup folder **or a direct sub-folder of
it**; `create_file` makes folders only directly in the backup folder, Google Sheets in the backup folder or a direct
sub-folder, JSON only as `planner-snapshot-YYYY-MM-DD-HHMM.json` in `Daily snapshots`; `trash_file` only for those
snapshot files; `update_file` / `copy_file` / `share_file` refused. `deleteSheet` stays limited to the six budget data
tabs — the company sheet never needs it.


**Designs** tab (budget sheets only, when the budget has designs): one column per design (★ building), every line grouped
by category with category totals, Total budget, per sq ft, sq ft, selling price, lot price and Gross return. It is written
**in place** like `Read me` (added once, cleared and rewritten at each backup, never staged, never deleted), so backups
still delete only the six data tabs. All other tabs (Summary, Budget, Trade, Material, Service, Other) are unchanged.

## 7.8 Company sheet (`Company – backup`, in `Company`)
Built by `buildCompanySheets(store, source, when, existing)` inside `/*SHEETS*/ … /*ENDSHEETS*/` (pure, cut out by the
daily task and the Lambda), with `coBackupInfo(store)` → `{has, hash, invoices, coPays, vendors}`. `has` = any customer
invoice, customer, company payment or vendor record; with none, no company sheet is made or written. `hash` = FNV-1a
(8 hex) of everything the sheet is made from (billing, coPays, vendors, vendorAlias, project↔budget links, latest-version
lines with their invoices and payments).

**Written in place** (no safe swap, no deletes): `structure` renames sheet 0 to `Read me`, adds missing tabs once, and
for existing tabs sets index, unhides and resizes the grid to exactly rows + 20 (min 30) × columns
(`updateSheetProperties gridProperties`), so cells of a longer old table disappear; each `perTab` clears all formats
(`repeatCell` with empty format), writes the full padded grid of values, then formats (navy header row, white bold text,
frozen row 1, money `$#,##0.00;-$#,##0.00;"-"`, teal-light bold total rows, column widths, a basic filter on the main
table). No conditional formats (they would pile up). `finalize` is `null`.

| Tab | Content |
|---|---|
| Read me | what each tab is, when it updates, last backup |
| Customer invoices | Invoice no., Status, Customer, Job, Project, Date, Due, Subtotal, GST, Total, Paid, Owing, Last sent + total row. Subtotal = Σ lines (`amt`, else `qty × rate`); GST = taxable lines (not `gst:false`) × rate (`invoice.gstRate` → `billing.settings.gstRate` → `company.gstRate` → 5 %); void/cancelled owe 0; Last sent = newest history entry mentioning sent/email |
| Invoice lines | Invoice no., Customer, Description, Qty, Rate, Amount, GST applies |
| Customer payments | Date, Invoice no., Customer, Amount, Method, Reference, Note |
| Customers | Customer, Contact, Phone, Email, Address, Invoices, Invoiced, Paid, Owing |
| Company payments | Date, Paid to (vendor after alias merge), Category, Amount, GST, Method, Reference, Note + total; then **Monthly totals** (Month, Payments, Amount, GST) |
| Vendors | every vendor record plus every vendor name on budget invoices, unmatched payments and company payments: Vendor, Type, Contact, Phone, Email, GST no., WCB clearance, Insurance expires, Pay by, Invoiced (projects), Paid (projects, incl. unmatched payments with that vendor), Owed, Company payments, Projects |
| Payables | unpaid budget invoices (owed > $0.005): Vendor, Budget, Budget line, Invoice no., Date, Age (days, to the backup date), Amount, Paid, Owed + total; **Who we owe, by vendor**; **Payments not matched to an invoice** (Vendor, Budget, Budget line, Date, Amount, Method, Reference) |
| Backup log (hidden) | When, What triggered it, Customer invoices, Company payments, Vendors, Data check (hash), Calculator saved at |

**Deleted sheet (app):** when the remembered company sheet can't be read and Google says it no longer exists
(not found / 404), the backup finds or makes a new `Company – backup` (same search as above) and remembers its id.
Folder ids and the company sheet id found while backing up the copy taken at Save for team (background backup) are
kept without making the page "unsaved" (they are bookkeeping, not someone's change): they go into the store **and** the
last team copy (`PRISTINE`), and are kept on this device in `localStorage['ec-bk-ids']` (folded in again on every load
until a team copy holds them), so the next save of any kind (Save for team, client invoice / enquiry autosave, item
types) carries them. That backup looks folders up in its own copy, so nothing is made twice.

**Up to date:** the app skips the company sheet when the last dated Backup log row has the same hash (F) **and** the same
`savedAt` (G) ("Company sheet already up to date"). The daily task / Lambda skip when F matches and G matches or the row
is < 2 h old (a Save for team logs the pre-save `savedAt`).

A remembered company sheet that was deleted in Google is replaced by a new one at the next backup; the message then reads
"Company sheet backed up (the old one was missing, so a new one was made; click Save for team so the calculator remembers
it)" (retest R31).

## 7.9 Daily snapshots and retention (daily task)
After the sheets, the daily task writes the whole saved store as `planner-snapshot-YYYY-MM-DD-HHMM.json`
(`snapshotName(when)`, Edmonton time) into `Daily snapshots` when the newest snapshot is older than the store's `savedAt`.
Retention (`snapshotsToTrash(files, when, 30, 7)`): only files in `Daily snapshots` named exactly
`planner-snapshot-YYYY-MM-DD-HHMM.json`, dated (by name) more than 30 days before the backup day, and never the newest 7,
are moved to trash; nothing else is ever trashed. Restore: download the file and use **Import** in the calculator
(loads as unsaved changes). The AWS Lambda does the company sheet but not snapshots yet (follow-up in
[../daily-backup-task.md](../daily-backup-task.md)).

