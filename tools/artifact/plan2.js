// Runner used by the daily backup task (docs/daily-backup-task.md) and the coordinator. It cuts the app's own code
// out of the page (ENGINE, BACKUP, SHEETS markers), so sheet layout changes in the app need no change here.
//   node plan2.js page.html "Source" '<existing json>' list                     budgets [{id,name,sheetId,savedAt}]
//   node plan2.js page.html "Source" '<existing json>' main|<budgetId> '<files>' plan for one budget sheet (or the old main sheet)
//   node plan2.js page.html "Source" '<existing json>' coinfo                    {has,hash,savedAt,coSheet,folders,snapshot}
//   node plan2.js page.html "Source" '<existing json>' company                   plan for the "Company – backup" sheet (in place, no deletes)
//   node plan2.js page.html "Source" '-' snapshot <out.json>                     writes the full store JSON; prints {name,path,bytes,sha256,savedAt}
//   node plan2.js page.html "Source" '<files json>' retention                    snapshot files to move to trash [{id,title}] (30 days, keep newest 7)
// WHEN="YYYY-MM-DD HH:MM" overrides the Edmonton time.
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
