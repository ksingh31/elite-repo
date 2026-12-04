"""Backup module test: structured Drive folders, company backup sheet, skip when up to date, failures.
usage: python3 tests/backup_test.py [out/backup.html]"""
import sys, os, json
from playwright.sync_api import sync_playwright
INIT = open('/home/claude/bk_test.py').read().split("INIT=r'''")[1].split("'''")[0]
# extra: simulate Drive folder failures (window.__failFolder) on top of the shared connector mock
WRAP = r"""(()=>{const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp'||!x)return x;const c=x.callTool;
  return {callTool:async(s,t,i)=>{if(window.__failFolder&&s==='Google Drive'&&(String(i.query||'').includes('vnd.google-apps.folder')||i.contentMimeType==='application/vnd.google-apps.folder'))throw {code:'tool_error',message:'simulated folder failure'};return c(s,t,i);}};});})();"""
F = 'file://' + os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'out', 'backup.html'))
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scratch', 'backup', 'shots')
os.makedirs(SHOTS, exist_ok=True)
SEED = r"""(()=>{const s=window.__co.store();
  s.billing.customers.push({id:'c1',name:'Smith Family',contact:'Ann Smith',phone:'403-555-0101',email:'ann@example.com',addr:'1 Test St'});
  s.billing.invoices.push({id:'iv1',no:'EC-0001',cust:'c1',job:'Kitchen reno',proj:'lakeview',date:'2026-10-01',terms:30,gst:true,gstRate:0.05,
    lines:[{d:'Cabinets',q:2,p:1500,src:null},{d:'Permit',q:1,p:200,src:null}],payments:[{id:'cp1',date:'2026-10-15',amt:1000,method:'E-transfer',ref:'ET-1'}],void:null,
    hist:[{t:'created',at:'2026-10-01T10:00:00.000Z'},{t:'issued',at:'2026-10-01T11:00:00.000Z',no:'EC-0001'},{t:'sent',at:'2026-10-02T15:00:00.000Z',to:'ann@example.com'}]});
  s.billing.invoices.push({id:'iv2',no:'EC-0002',cust:'c1',job:'Deck',proj:null,date:'2026-11-01',terms:15,gst:false,gstRate:0.05,lines:[{d:'Deck boards',q:1,p:1000,src:null}],payments:[{id:'cp2',date:'2026-11-05',amt:1000,method:'Cheque',ref:''}],void:null,hist:[]});
  s.billing.invoices.push({id:'iv3',no:null,cust:'c1',job:'Draft job',proj:null,date:'2026-11-20',terms:15,gst:true,gstRate:0.05,lines:[{d:'Paint',q:1,p:500,src:null}],payments:[],void:null,hist:[]});
  s.coPays.push({id:'k1',date:'2026-10-03',vendor:'Rona',cat:'Tools',amt:120.5,gst:5.74,method:'Visa',ref:'R-1',note:'drill'});
  s.coPays.push({id:'k2',date:'2026-10-20',vendor:'Office Rent Co',cat:'Office',amt:1500,gst:71.43,method:'E-transfer',ref:'',note:''});
  s.coPays.push({id:'k3',date:'2026-11-02',vendor:'Rona',cat:'Tools',amt:80,gst:3.81,method:'Visa',ref:'R-2',note:''});
  s.vendors.push({id:'v1',name:'Rona',type:'Supplier',contact:'Desk',phone:'403-555-0199',email:'rona@example.com',gst:'123456789RT0001',wcb:'2027-01-01',ins:{exp:'2027-03-01'},pay:'Visa',tags:[],aka:[]});
  return true;})()"""

ok, bad = [], []
def chk(n, c, extra=''):
    (ok if c else bad).append(n); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(extra)) if (extra and not c) else ''))

def cells(pg, sid, tab):
    return pg.evaluate("""([sid,tab])=>{const o=[];const pre=sid+"|'"+tab+"'|";Object.keys(window.__cells).forEach(k=>{if(k.startsWith(pre))o.push([+k.slice(pre.length),window.__cells[k]]);});o.sort((a,b)=>a[0]-b[0]);return o.map(x=>x[1]);}""", [sid, tab])

def backup_now(pg, wait=6000):
    if not pg.locator('#bkmodal').is_visible():
        pg.click('[data-act="bk-open"]'); pg.wait_for_timeout(300)
    n0 = pg.evaluate('window.__calls.length')
    pg.click('[data-act="bk-now"]')
    pg.wait_for_function("()=>{const t=document.querySelector('#bkmsg').textContent;return t&&!/^Backing up/.test(t);}", timeout=wait * 4)
    pg.wait_for_timeout(300)
    return n0, pg.inner_text('#bkmsg')

def new_page(br, vw=1300):
    pg = br.new_page(viewport={'width': vw, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.goto(F + '#budget'); pg.wait_for_timeout(700)
    return pg, errs

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------- 1. no company data: company sheet skipped entirely ----------
    pg, errs = new_page(br)
    ROOT = pg.evaluate("document.querySelector('#bkmodal a.bkfolder').href.split('/').pop()")
    n0, msg = backup_now(pg)
    chk('no company data: budgets backed up', msg.startswith('Done'), msg)
    calls = pg.evaluate("window.__calls.slice(%d).map(c=>[c[0],c[1],c[2]])" % n0)
    chk('no company data: no company sheet made', not any(c[1] == 'create_file' and 'Company' in c[2].get('title', '') for c in calls) and not pg.evaluate('window.__co.store().coSheet'))
    created = [c[2] for c in calls if c[1] == 'create_file']
    chk('no company data: no folders created (old behaviour kept)', not any(c.get('contentMimeType', '').endswith('folder') for c in created), created)
    chk('no company data: "Budget sheets" folder looked up', any(c[1] == 'search_files' and "title = 'Budget sheets'" in c[2]['query'] and ("parentId = '%s'" % ROOT) in c[2]['query'] for c in calls))
    sheets = [c for c in created if c.get('contentMimeType') == 'application/vnd.google-apps.spreadsheet']
    chk('no folder yet: new budget sheet (b-long) made in the backup folder', len(created) == 1 and sheets[0]['parentId'] == ROOT and sheets[0]['title'].endswith('– backup'), created)
    K = pg.evaluate("window.__co.store().budgets.find(b=>b.id==='b-karan').sheetId")
    tabs = pg.evaluate("window.__books[%s].tabs.map(t=>t.title)" % json.dumps(K))
    chk('budget sheet layout unchanged', all(t in tabs for t in ['Read me', 'Summary', 'Budget', 'Backup log', 'Backup data']) and not any('(updating)' in t for t in tabs), tabs)
    chk('message asks to Save for team (new ids)', 'Save for team' in msg, msg)

    # ---------- 2. company data: sheet in Company folder, tabs + values ----------
    pg.evaluate(SEED); pg.evaluate("persist()") if False else None
    # invsave: client invoices save for the team on their own (and back up to their own Drive folder) as soon as they change;
    # let that finish first so this test still looks only at the budget / company backup (setup changed on purpose)
    if pg.evaluate('!!window.__is'):
        pg.evaluate('window.__is.persist()')
        pg.wait_for_function('()=>!window.__is.saving()&&!window.__is.queued()&&!(window.__ia&&window.__ia.busy())', timeout=20000); pg.wait_for_timeout(300)
    n0, msg = backup_now(pg)
    chk('company: backup done + company sheet reported', msg.startswith('Done') and 'Company sheet backed up' in msg, msg)
    calls = pg.evaluate("window.__calls.slice(%d).map(c=>[c[0],c[1],c[2]])" % n0)
    st = pg.evaluate('({f:window.__co.store().bkFolders,co:window.__co.store().coSheet,saved:window.__co.store().savedAt})')
    created = [c[2] for c in calls if c[1] == 'create_file']
    chk('"Company records" folder created under the backup folder', any(c['title'] == 'Company records' and c['parentId'] == ROOT and c['contentMimeType'].endswith('folder') for c in created), created)
    chk('"Company – backup" sheet created in the Company folder', any(c['title'] == 'Company – backup' and c['parentId'] == st['f'].get('company') for c in created), created)
    fold = [c for c in created if c.get('contentMimeType') == 'application/vnd.google-apps.folder']
    chk('company data: the 3 sub-folders are created under the backup folder', sorted(c['title'] for c in fold) == ['Budget sheets', 'Company records', 'Daily snapshots'] and all(c['parentId'] == ROOT for c in fold), fold)
    chk('folder ids remembered in store.bkFolders', all(st['f'].get(k) for k in ('budgets', 'company', 'snapshots')), st['f'])
    CO = st['co']
    chk('store.coSheet remembered', bool(CO))
    ctabs = pg.evaluate("window.__books[%s].tabs.map(t=>t.title)" % json.dumps(CO))
    want = ['Read me', 'Customer invoices', 'Invoice lines', 'Customer payments', 'Customers', 'Company payments', 'Vendors', 'Payables', 'Backup log']
    chk('company tabs', all(t in ctabs for t in want) and 'Sheet1' not in ctabs, ctabs)
    co_req = [r for c in calls if c[1] == 'update_spreadsheet' and c[2].get('spreadsheetId') == CO for r in c[2]['requests']]
    chk('company sheet never deletes a tab', not any('deleteSheet' in r for r in co_req))
    ci = cells(pg, CO, 'Customer invoices')
    chk('Customer invoices header', ci[0][:13] == ['Invoice no.', 'Status', 'Customer', 'Job', 'Project', 'Date', 'Due', 'Subtotal', 'GST', 'Total', 'Paid', 'Owing', 'Last sent'], ci[0])
    r1 = ci[1]
    chk('invoice EC-0001 recomputed like Billing (3,200 + GST 160 = 3,360; paid 1,000; owing 2,360; due = date + 30 days)', r1[:7] == ['EC-0001', 'Overdue', 'Smith Family', 'Kitchen reno', 'Lakeview 2631', '2026-10-01', '2026-10-31'] and r1[7:12] == [3200, 160, 3360, 1000, 2360] and r1[12] == '2026-10-02', r1)
    chk('paid invoice without GST', ci[2][:2] == ['EC-0002', 'Paid'] and ci[2][7:12] == [1000, 0, 1000, 1000, 0], ci[2])
    chk('draft shows as Draft and owes 0', ci[3][:2] == ['(draft)', 'Draft'] and ci[3][9] == 525 and ci[3][11] == 0, ci[3])
    chk('invoice totals row', ci[4][0].startswith('All invoices (3)') and ci[4][9] == 4885 and ci[4][11] == 2360, ci[4])
    il = cells(pg, CO, 'Invoice lines')
    chk('Invoice lines rows', il[1][:7] == ['EC-0001', 'Smith Family', 'Cabinets', 2, 1500, 3000, 'Yes'] and il[3][:7] == ['EC-0002', 'Smith Family', 'Deck boards', 1, 1000, 1000, 'No'], il[1:4])
    cp = cells(pg, CO, 'Customer payments')
    chk('Customer payments rows', cp[1][:5] == ['2026-10-15', 'EC-0001', 'Smith Family', 1000, 'E-transfer'] and cp[3][3] == 2000, cp[1:4])
    cu = cells(pg, CO, 'Customers')
    chk('Customers row (2 issued invoices, invoiced 4,360 paid 2,000 owing 2,360)', cu[1][0] == 'Smith Family' and cu[1][5:9] == [2, 4360, 2000, 2360], cu[1])
    cpy = cells(pg, CO, 'Company payments')
    chk('Company payments rows + total', cpy[1][:5] == ['2026-10-03', 'Rona', 'Tools', 120.5, 5.74] and cpy[4][3] == 1700.5, cpy[1:5])
    mi = [i for i, r in enumerate(cpy) if r and r[0] == 'Month']
    chk('Company payments monthly totals', mi and cpy[mi[0] + 1][:4] == ["'2026-10", 2, 1620.5, 77.17] and cpy[mi[0] + 2][:3] == ["'2026-11", 1, 80], cpy[mi[0]:mi[0] + 4] if mi else cpy)
    ve = cells(pg, CO, 'Vendors')
    rona = next((r for r in ve if r and r[0] == 'Rona'), None)
    exp_rona = pg.evaluate("(()=>{const L=window.__co.allInvs().filter(x=>x.vendor.toLowerCase()==='rona');return [Math.round(L.reduce((t,x)=>t+(+x.iv.amt||0),0)*100)/100,Math.round(L.reduce((t,x)=>t+Math.max(0,x.owed),0)*100)/100];})()")
    chk('Vendors: Rona record details + invoiced/owed recomputed + company payments', rona and rona[1] == 'Supplier' and rona[5] == "'123456789RT0001" or (rona and rona[5] == '123456789RT0001'), rona)
    chk('Vendors: Rona numbers', rona and rona[6] == '2027-01-01' and rona[7] == '2027-03-01' and abs(rona[9] - exp_rona[0]) < 0.01 and abs(rona[11] - exp_rona[1]) < 0.01 and rona[12] == 200.5, [rona, exp_rona])
    nv = pg.evaluate("new Set(window.__co.allInvs().map(x=>x.vendor.toLowerCase())).size")
    chk('Vendors lists every invoice vendor', len([r for r in ve[1:] if r and r[0] and not r[0].startswith('All vendors')]) >= nv - 1, (len(ve), nv))
    pa = cells(pg, CO, 'Payables')
    exp_owed = pg.evaluate("Math.round(window.__co.allInvs().filter(x=>x.owed>0.005).reduce((t,x)=>t+x.owed,0)*100)/100")
    exp_n = pg.evaluate("window.__co.allInvs().filter(x=>x.owed>0.005).length")
    tot = next((r for r in pa if r and str(r[0]).startswith('All unpaid invoices')), None)
    chk('Payables: unpaid invoices total recomputed', tot and abs(tot[8] - exp_owed) < 0.02 and tot[0] == 'All unpaid invoices (%d)' % exp_n, [tot, exp_owed, exp_n])
    exp_lp = pg.evaluate("window.__co.allLoosePays().length")
    um = next((r for r in pa if r and str(r[0]).startswith('All unmatched')), None)
    chk('Payables: unmatched payments listed', um and um[0] == 'All unmatched (%d)' % exp_lp, [um, exp_lp])
    log = pg.evaluate("window.__books[%s].log" % json.dumps(CO))
    info = pg.evaluate('window.__bk.coBackupInfo()')
    chk('company Backup log header + row with hash and savedAt', cells(pg, CO, 'Backup log')[0][5] == 'Data check' and log[-1][5] == info['hash'] and log[-1][6] == st['saved'] and log[-1][2:5] == [3, 3, 1], log)
    chk('company sheet backed up in "Read me"', any('Last backup' == r[0] for r in cells(pg, CO, 'Read me')))
    # Backups window shows the structure
    w = pg.inner_text('#bkwhere')
    links = pg.evaluate("[...document.querySelectorAll('#bkwhere a')].map(a=>[a.textContent,a.href])")
    chk('Backups window: folder, Budget sheets and Company sheet links', any(l[0].startswith('Backup folder') and ROOT in l[1] for l in links) and any(l[0].startswith('Budget sheets') and st['f']['budgets'] in l[1] for l in links) and any(l[0].startswith('Company sheet') and CO in l[1] for l in links), links)
    chk('Backups window: company sheet last backup time', 'Company sheet last backed up ' + log[-1][0] in w, w)

    # ---------- 3. no change: company sheet skipped ----------
    n0, msg = backup_now(pg)
    calls = pg.evaluate("window.__calls.slice(%d).map(c=>[c[0],c[1],c[2].spreadsheetId||'',c[2].range||''])" % n0)
    chk('second backup, nothing changed: company sheet skipped', 'already up to date' in msg and not any(c[2] == CO and c[1] in ('update_values', 'update_spreadsheet', 'append_values') for c in calls), msg)
    chk('budget sheets still backed up each time', any(c[2] == K and c[1] == 'append_values' for c in calls))
    chk('no folder searches once ids are known', not any(c[1] == 'search_files' for c in calls))

    # ---------- 3b. a new budget now goes into "Budget sheets" ----------
    pg.evaluate("(()=>{const s=window.__co.store();const b=JSON.parse(JSON.stringify(s.budgets[0]));b.id='b-new';b.name='Brand new';delete b.sheetId;s.budgets.push(b);persist();})()")
    n0, msg = backup_now(pg)
    calls = pg.evaluate("window.__calls.slice(%d).map(c=>[c[0],c[1],c[2]])" % n0)
    created = [c[2] for c in calls if c[1] == 'create_file']
    chk('new budget sheet created in "Budget sheets"', len(created) == 1 and created[0]['title'] == 'Brand new – backup' and created[0]['parentId'] == st['f']['budgets'], created)
    srch = [c[2]['query'] for c in calls if c[1] == 'search_files']
    chk('new budget sheet: root searched first, then "Budget sheets"', len(srch) == 2 and ("parentId = '%s'" % ROOT) in srch[0] and ("parentId = '%s'" % st['f']['budgets']) in srch[1], srch)
    chk('company data changed (new budget feeds Vendors/Payables): company sheet rewritten', 'Company sheet backed up' in msg, msg)
    # ---------- 4. change company data: rewritten in place, old cells blanked ----------
    pg.evaluate("(()=>{const s=window.__co.store();s.coPays.splice(1,2);s.coPays[0].amt=99;persist();})()")
    n0, msg = backup_now(pg)
    chk('changed company data: company sheet backed up again', 'Company sheet backed up' in msg, msg)
    calls = pg.evaluate("window.__calls.slice(%d).map(c=>[c[0],c[1],c[2]])" % n0)
    cpy = cells(pg, CO, 'Company payments')
    chk('Company payments rewritten (1 row, total 99)', cpy[1][3] == 99 and cpy[2][0].startswith('All company payments (1)'), cpy[:4])
    chk('rows of the old, longer table are blank now', all(all(v == '' for v in r) for r in cpy[9:]) and len(cpy) >= 9, cpy[8:12])
    resize = [r for c in calls if c[1] == 'update_spreadsheet' and c[2]['spreadsheetId'] == CO for r in c[2]['requests'] if 'updateSheetProperties' in r and 'gridProperties' in r['updateSheetProperties']['properties']]
    chk('existing company tabs resized in place (no new tabs, no deletes)', len(resize) == 8 and not any('addSheet' in r or 'deleteSheet' in r for c in calls if c[1] == 'update_spreadsheet' and c[2]['spreadsheetId'] == CO for r in c[2]['requests']), len(resize))
    chk('company log has 3 dated rows (1 per real backup, none for the skipped one)', len([r for r in pg.evaluate("window.__books[%s].log" % json.dumps(CO)) if r[0][:2] == '20']) == 3)

    # ---------- 5. Save for team keeps the ids ----------
    pg.evaluate("document.querySelector('[data-act=\"bk-close\"]').click()"); pg.wait_for_timeout(200)
    pg.click('[data-act="save"]'); pg.wait_for_function("()=>window.__pub>0", timeout=20000); pg.wait_for_timeout(300)
    h = pg.evaluate("window.__html")
    sj = json.loads(h.split('<script id="store" type="application/json">')[1].split('</script>')[0])
    chk('Save for team: published store keeps coSheet + bkFolders', sj.get('coSheet') == CO and sj.get('bkFolders', {}).get('company') == st['f']['company'], [sj.get('coSheet'), sj.get('bkFolders')])
    chk('no page errors (main flow)', not errs, errs[:3])

    # ---------- 6. company failure never loses the budget backups ----------
    pg2, errs2 = new_page(br)
    pg2.evaluate(SEED)
    pg2.evaluate("void (window.__failOn=r=>!!(r.addSheet&&r.addSheet.properties.title==='Customer invoices'))")
    n0, msg = backup_now(pg2)
    K2 = pg2.evaluate("window.__co.store().budgets.find(b=>b.id==='b-karan').sheetId")
    chk('company failure: budget backups done and reported', msg.startswith('Done') and 'company sheet stopped' in msg, msg)
    chk('company failure: budget restore point written', pg2.evaluate("window.__books[%s].data.length" % json.dumps(K2)) >= 1)
    CO2 = pg2.evaluate('window.__co.store().coSheet')
    chk('company failure: no company log row', CO2 and not [r for r in pg2.evaluate("(window.__books[%s]||{log:[]}).log" % json.dumps(CO2)) if r[0][:2] == '20'])
    pg2.click('[data-act="bk-close"]'); pg2.wait_for_timeout(100)
    pg2.click('[data-act="bk-open"]'); pg2.wait_for_timeout(400)
    chk('company failure shown in the Backups window', 'company sheet stopped' in pg2.inner_text('#bkwhere'), pg2.inner_text('#bkwhere'))
    pg2.evaluate("window.__failOn=null")
    n0, msg = backup_now(pg2)
    chk('after the failure, the next backup completes the company sheet', 'Company sheet backed up' in msg, msg)
    chk('no page errors (failure flow)', not errs2, errs2[:3])

    # ---------- 7. folder lookup failure falls back to the backup folder ----------
    pg3, errs3 = new_page(br)
    pg3.evaluate(SEED); pg3.evaluate("window.__failFolder=true")
    n0, msg = backup_now(pg3)
    calls = pg3.evaluate("window.__calls.slice(%d).map(c=>[c[0],c[1],c[2]])" % n0)
    created = [c[2] for c in calls if c[1] == 'create_file']
    chk('folder failure: backup still done', msg.startswith('Done') and 'Company sheet backed up' in msg, msg)
    chk('folder failure: budget + company sheets made in the backup folder', len(created) == 2 and all(c['parentId'] == ROOT for c in created), created)
    chk('folder failure: no folder id remembered', not pg3.evaluate('window.__co.store().bkFolders'))
    chk('no page errors (fallback flow)', not errs3, errs3[:3])

    # ---------- 8. pure helpers: snapshot name + retention ----------
    nm = pg3.evaluate("window.__bk.snapshotName('2026-11-28 22:37')")
    chk('snapshot file name', nm == 'planner-snapshot-2026-11-28-2237.json', nm)
    tr = pg3.evaluate("""(()=>{const f=[];for(let d=0;d<45;d++){const t=new Date(Date.UTC(2026,10,28)-d*864e5).toISOString().slice(0,10);f.push({id:'s'+d,title:'planner-snapshot-'+t+'-2237.json'});}
      f.push({id:'x1',title:'notes.json'},{id:'x2',title:'planner-snapshot-old.json'});return window.__bk.snapshotsToTrash(f,'2026-11-28 22:37').map(x=>x.id);})()""")
    chk('retention: trashes only snapshots older than 30 days', sorted(tr) == sorted('s%d' % d for d in range(31, 45)), tr)
    tr2 = pg3.evaluate("""window.__bk.snapshotsToTrash([{id:'a',title:'planner-snapshot-2026-01-01-0100.json'},{id:'b',title:'planner-snapshot-2026-01-02-0100.json'}],'2026-11-28 22:37').length""")
    chk('retention: always keeps the newest 7', tr2 == 0)

    # ---------- 9. layout of the Backups window ----------
    for vw in (375, 390, 768, 1300):
        for theme in ('light', 'dark'):
            pg.set_viewport_size({'width': vw, 'height': 900})
            pg.evaluate("t=>{document.documentElement.dataset.theme=t;}", theme)
            if not pg.locator('#bkmodal').is_visible():
                pg.click('[data-act="bk-open"]')
            pg.wait_for_timeout(350)
            pg.locator('#bkwhere').scroll_into_view_if_needed()
            pg.screenshot(path=os.path.join(SHOTS, 'bk-%d-%s.png' % (vw, theme)))
            hs = pg.evaluate("document.documentElement.scrollWidth>window.innerWidth+1||(()=>{const m=document.querySelector('#bkmodal .mbox');return m.scrollWidth>m.clientWidth+1;})()")
            chk('no horizontal scroll %d %s' % (vw, theme), not hs)
            if vw < 700:
                small = pg.evaluate("[...document.querySelectorAll('#bkwhere a')].filter(a=>a.getBoundingClientRect().height<44).length")
                chk('links >= 44px tall %d %s' % (vw, theme), small == 0, small)
    br.close()
print('%d / %d passed' % (len(ok), len(ok) + len(bad)))
sys.exit(1 if bad else 0)
