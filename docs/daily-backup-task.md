# Daily backup scheduled task (Claude) — and its AWS twin

The live artifact is backed up every night by a **Claude scheduled task** ("Daily calculator backup",
id `trig_01CxgMgXFeY3u2jomGeCi1fi`). In the AWS build the same job is the `DailyBackupFunction` Lambda
(`api/src/backup.mjs`), triggered by EventBridge Scheduler with the same schedule.

| Setting | Value |
|---|---|
| Schedule | `CRON_TZ=America/Edmonton 37 22 * * *` (every day 22:37 Edmonton) |
| Connectors | Google Sheets, Google Drive, Claude Docs, Claude Code Remote |
| Permission mode | auto (runs without approvals) |
| Model | claude-opus-5-5 |
| Persistent session | no (fresh session each run) |
| Notifications | none |

It extracts the ENGINE / BACKUP / SHEETS sections from the live artifact HTML (markers `/*ENGINE*/…/*END*/`,
`/*BACKUP*/…/*ENDBACKUP*/`, `/*SHEETS*/…/*ENDSHEETS*/`), so builder changes in the app propagate automatically and the
prompt never needs to change when the sheet layout changes.

## Prompt (verbatim; ids replaced by placeholders)
Placeholders: `<ARTIFACT_SLUG>` = the artifact's slug, `<MASTER_SHEET_ID>` = retired master sheet,
`<INVOICE_SHEET_ID>` = the team's invoice sheet, `<BACKUP_FOLDER_ID>` = backup Drive folder. Real values are in the
team's private config (`config/private.json`, never committed) — see [config.md](config.md).

Backup folder = the company Estimates folder (if this account can't open it, use `<OLD_BACKUP_FOLDER_ID>` and say so).
Drive layout (made by the app and by this task when missing; any folder problem falls back to the backup folder itself):

```
<backup folder>
├── Budget sheets/     "<budget name> – backup" (one Google Sheet per budget; older ones may still sit in the root)
├── Company records/   "Company – backup" (customer invoices, company payments, vendors, payables)
└── Daily snapshots/   planner-snapshot-YYYY-MM-DD-HHMM.json (full store, kept 30 days, newest 7 always kept)
```

````text
Daily backup of the "Project planner & budget tracker" artifact (slug <ARTIFACT_SLUG>) to Google Drive. Backup folder: <BACKUP_FOLDER_ID>, with sub-folders "Budget sheets", "Company records" and "Daily snapshots". Each budget has its OWN Google Sheet; the company records have the sheet "Company – backup". There is NO master sheet: never write to spreadsheet <MASTER_SHEET_ID>, and never touch <INVOICE_SHEET_ID> (the team's own invoice sheet, read-only forever). Do not change the artifact. Only write to the calculator's own backup sheets. NEVER delete any tab except the six budget data tabs (Summary, Budget, Trade, Material, Service, Other) and their " (updating)" copies; "To check", "Read me", "Backup log", "Backup data", every tab of "Company – backup" and any other tab must be left alone. In Drive, never trash or move anything except old snapshot files as described in step 7.

Steps:
1. Read the artifact with read_artifact (all parts, using offset/limit if needed) and save the exact HTML to page.html. Write this runner to plan2.js:
```
const fs=require('fs');const h=fs.readFileSync(process.argv[2],'utf8');
const calc=new Function(h.split('/*ENGINE*/')[1].split('/*END*/')[0]+';return calc;')();
const src=h.split('/*BACKUP*/')[1].split('/*ENDBACKUP*/')[0]+h.split('/*SHEETS*/')[1].split('/*ENDSHEETS*/')[0];
const X=new Function(src+';return {buildSheets,'+['buildCompanySheets','coBackupInfo','snapshotName','snapshotsToTrash'].map(k=>k+':typeof '+k+"==='function'?"+k+':null').join(',')+'};')();
const store=JSON.parse(h.split('<script id="store" type="application/json">')[1].split('</script>')[0]);
const f=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Edmonton',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date()),g=t=>(f.find(x=>x.type===t)||{}).value;
const when=process.env.WHEN||(g('year')+'-'+g('month')+'-'+g('day')+' '+g('hour')+':'+g('minute'));
const which=process.argv[5]||'main',source=process.argv[3]||'Daily backup',arg=process.argv[4]||'[]';
const out=o=>{process.stdout.write(JSON.stringify(o));process.exit(0);};
const need=k=>{if(!X[k]){process.stderr.write('This version of the app has no '+k+' (company backup not published yet).\n');out({unavailable:k});}};
if(which==='list')out((store.budgets||[]).map(b=>({id:b.id,name:b.name,sheetId:b.sheetId||null,savedAt:store.savedAt})));
if(which==='coinfo'){need('coBackupInfo');const i=X.coBackupInfo(store);out({...i,savedAt:store.savedAt||'',coSheet:store.coSheet||null,folders:store.bkFolders||{},snapshot:X.snapshotName?X.snapshotName(when):null,when});}
if(which==='company'){need('buildCompanySheets');out(X.buildCompanySheets(store,source,when,JSON.parse(arg)));}
if(which==='snapshot'){need('snapshotName');const p=process.argv[6]||'snapshot.json',json=JSON.stringify(store);fs.writeFileSync(p,json);
  out({name:X.snapshotName(when),path:require('path').resolve(p),bytes:Buffer.byteLength(json),sha256:require('crypto').createHash('sha256').update(json).digest('hex'),savedAt:store.savedAt||''});}
if(which==='retention'){need('snapshotsToTrash');out(X.snapshotsToTrash(JSON.parse(arg),when,30,7));}
const opt=which==='main'?{main:true}:{budget:which};
out(X.buildSheets(store,calc,source,when,JSON.parse(arg),opt,JSON.parse(process.argv[6]||'{}')));
```
2. Folders: run `node plan2.js page.html "Daily backup" '[]' coinfo` (JSON: has, hash, savedAt, coSheet, folders, snapshot, when). For each of "Budget sheets", "Company records", "Daily snapshots": use folders.budgets / folders.company / folders.snapshots if set; otherwise Google Drive search_files with query `parentId = '<BACKUP_FOLDER_ID>' and title = '<name>' and trashed = false and mimeType = 'application/vnd.google-apps.folder'`; otherwise create_file {title:'<name>', contentMimeType:'application/vnd.google-apps.folder', parentId:'<BACKUP_FOLDER_ID>'}. If a folder can't be found or made, use <BACKUP_FOLDER_ID> instead and say so in the report.
3. (a) Budgets. Run `node plan2.js page.html "Daily backup" '[]' list` to get the budgets. For each budget, find its sheet: use sheetId if set; otherwise search_files with query `parentId = '<BACKUP_FOLDER_ID>' and title = '<budget name> – backup' and trashed = false` (en dash), then the same query with the "Budget sheets" folder id; otherwise create it with create_file {title:'<budget name> – backup', contentMimeType:'application/vnd.google-apps.spreadsheet', parentId:'<Budget sheets folder id>'}.
4. Skip check per budget sheet: get_values 'Backup log'!A1:G on that sheet (ignore errors if the tab doesn't exist). If the last dated row's time (column A, Edmonton time "YYYY-MM-DD H:MM") is less than 2 hours old, skip that budget (someone just saved). If column G of that row equals the store savedAt, nothing changed: skip too.
5. Otherwise: get_spreadsheet with fields ["sheets.properties.sheetId","sheets.properties.title","sheets.properties.gridProperties"], pass the list of {sheetId,title,gridProperties} as JSON to `node plan2.js page.html "Daily backup" '<existing>' <budgetId>` and parse the output plan {structure, perTab, finalize, log, data}. Write (safe swap, so a failure never leaves empty tabs): if plan.structure is non-empty, update_spreadsheet with requests=plan.structure (this adds hidden "<tab> (updating)" tabs). For each perTab entry t: update_values of t.values to range "'<t.title>'!A1:<lastcol><rows>" in chunks of 250 rows, then update_spreadsheet with t.requests in chunks of 400. Then get_values "'Summary (updating)'!A2" and confirm it is not empty (if empty, stop for this budget; the old tabs are still intact). Then get_spreadsheet again and call update_spreadsheet with: a deleteSheet for each current tab whose title is exactly one of the perTab t.final values (Summary, Budget, Trade, Material, Service, Other), followed by every request in plan.finalize that is NOT a deleteSheet. Then get_values 'Summary'!A2 and confirm it contains the backup time. Then append_values plan.data to 'Backup data'!A1 and plan.log to 'Backup log'!A1 on that same sheet.
6. (b) Company sheet. If coinfo.has is false, skip ("no company data yet"). If coinfo says {"unavailable":...}, skip ("this version of the app has no company backup"). Find the sheet: coinfo.coSheet if set; otherwise search_files for title 'Company – backup' (en dash) in <BACKUP_FOLDER_ID>, then in the "Company records" folder; otherwise create_file {title:'Company – backup', contentMimeType:'application/vnd.google-apps.spreadsheet', parentId:'<Company folder id>'}. Skip check: get_values 'Backup log'!A1:G (ignore errors); if the last dated row's column F equals coinfo.hash AND (its column G equals coinfo.savedAt OR its time is less than 2 hours old), skip ("up to date"). Otherwise get_spreadsheet (same fields), run `node plan2.js page.html "Daily backup" '<existing>' company`, and write IN PLACE: update_spreadsheet with plan.structure (if non-empty); for each perTab entry t: update_values of t.values to "'<t.title>'!A1:<lastcol><rows>" in chunks of 250 rows, then update_spreadsheet with t.requests in chunks of 400; then append_values plan.log to 'Backup log'!A1. plan.finalize is null: never delete a tab of this sheet.
7. (c) Daily snapshot. In the "Daily snapshots" folder: search_files with query `parentId = '<Daily snapshots folder id>' and title contains 'planner-snapshot-' and trashed = false` (pageSize 100, follow nextPageToken). Run `node plan2.js page.html "Daily backup" '-' snapshot snapshot.json` (JSON: name, path, bytes, sha256, savedAt). Take the newest snapshot file (largest name); if its createdTime (from the search result, or get_file_metadata) is later than the store savedAt, it already holds this saved version: skip ("snapshot up to date"; the store only changes when someone clicks Save for team). Do not download snapshot files. Otherwise create_file {title:<name>, parentId:'<Daily snapshots folder id>', contentMimeType:'application/json', disableConversionToGoogleType:true, base64Content:'sha256:<sha256>:<path>'} (the file reference uploads snapshot.json as is; if file references are not available, use textContent with the exact file content).
   (d) Retention, in "Daily snapshots" ONLY: pass the list of files found above as JSON [{id,title}] to `node plan2.js page.html "Daily backup" '<files json>' retention`; it returns only files named planner-snapshot-YYYY-MM-DD-HHMM.json older than 30 days, always keeping the newest 7. Move exactly those to trash with trash_file (check canTrash first; skip a file Drive refuses). Never trash or move anything else.
8. If a Google call fails with a temporary error, wait and retry up to 3 times. (e) Finish with one short line per item: each budget, the company sheet, the snapshot and the retention: backed up / skipped (why) / failed (why, and which step), plus the link (sheets https://docs.google.com/spreadsheets/d/<id>/edit, folders https://drive.google.com/drive/folders/<id>). If a sheet or folder had to be created, say so and remind the team to click Back up now or Save for team in the calculator so it remembers the new ids.
````

The runner above is also kept as `tools/artifact/plan2.js` (with a usage header; options `list`, `main`, `<budgetId>`,
`coinfo`, `company`, `snapshot`, `retention`). With an app version that has no company builders yet, `coinfo` /
`company` print `{"unavailable":"…"}` and the task skips the company sheet.

## Restoring
* **One budget or everything, from a sheet**: calculator → Backups → pick a budget → Restore points → **Restore this copy**
  (each restore point is the full store: all budgets and projects). It loads as unsaved changes; **Undo restore** on the
  yellow bar brings back what was on screen; Save for team makes it final.
* **From a daily snapshot**: download `planner-snapshot-YYYY-MM-DD-HHMM.json` from the "Daily snapshots" folder, then in
  the calculator click **Import** and pick the file (it replaces what is on screen; Discard undoes it until you click
  Save for team). The snapshot is the saved store at that time (`savedAt` inside the file).
* The company sheet and the budget sheets are read-only copies for people; they are not restore sources (except Bring
  changes back for a budget sheet, see 7.6 in [logic/07-backups-sheets.md](logic/07-backups-sheets.md)).

## Re-creating the task
In a Claude Code session with the Claude Code Remote connector: create a scheduled task named "Daily calculator backup",
cron `CRON_TZ=America/Edmonton 37 22 * * *`, connectors Google Sheets + Google Drive (+ Claude Docs, Claude Code Remote),
permission mode auto, and paste the prompt above with the real ids filled in.

## AWS twin (`DailyBackupFunction`)
Same steps without an AI in the loop: reads `store/store.json` from the data bucket and the deployed `index.html` from the
site bucket (engine markers), runs `buildSheets` with source `Daily backup`, applies the same skip rules and safe swap
through the same write guard, retries temporary Google errors (0/2/6/15 s), logs one JSON line per budget and **fails the
invocation** (→ CloudWatch alarm → email) if any budget failed. It never changes the store; a newly created sheet is
reported in the log ("click Back up now or Save for team so it stores the sheet id"). After the budgets it backs up the
**company sheet** the same way as step 6 (finds or makes the "Company records" folder and the "Company – backup" sheet, skips when
the data check and savedAt match, writes every tab in place, appends the log); it uses `buildCompanySheets` cut out of the
deployed page, so it does nothing until a page with the company builders is deployed. The write guard allows sheets in
direct sub-folders of the backup folder, folders only directly in the backup folder, JSON files only as
`planner-snapshot-*.json` in "Daily snapshots", and `trash_file` only for those snapshot files.

**Follow-up (not done in AWS yet): daily snapshots + retention.** `api/src/google.mjs` has no media upload or trash call
and `api/src/tools.mjs` does not route `trash_file` / `create_file` content, so the Lambda does not write snapshot files.
To add: `driveUpload(meta, text)` (multipart upload, `uploadType=multipart`) and `driveTrash(id)` (`PATCH {trashed:true}`)
in google.mjs, route them in tools.mjs, then in backup.mjs reuse `snapshotName` / `snapshotsToTrash` from the SHEETS
section exactly like steps 7(c)/(d). The guard rules for them are already in place and tested. Manual run:
`aws lambda invoke --function-name <DailyBackupFunctionName> out.json && cat out.json`.
