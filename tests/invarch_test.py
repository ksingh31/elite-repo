"""Client invoices backup to Google Drive (module invarch). usage: python3 tests/invarch_test.py out/ALL-test.html"""
import sys, os, subprocess, base64, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-iaseed.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/invarch'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
# Drive mock that knows parents (only for this module's names / folders), Gmail mock; everything else goes to mock_init.js
WRAP = r'''(()=>{window.__drive=[];window.__iaDelay=0;const MINE=['Client invoices','Client invoices backup','Invoice PDFs'];
const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Gmail'){window.__calls.push([s,t,i]);return {payload:{id:'m1',threadId:'th1'}};}
  if(s==='Google Drive'){const q=String(i.query||''),par=(q.match(/parentId = '([^']*)'/)||[])[1],ti=(q.match(/title = '((?:[^'\\]|\\.)*)'/)||[])[1],mi=(q.match(/mimeType = '([^']*)'/)||[])[1];
    const mine=t==='search_files'?(MINE.includes(ti)||window.__drive.some(f=>f.id===par)||mi==='application/pdf'):(MINE.includes(i.title)||i.contentMimeType==='application/pdf');
    if(mine){if(window.__iaDelay)await new Promise(r=>setTimeout(r,window.__iaDelay));
      if(t==='search_files'){window.__calls.push([s,t,i]);const fs=window.__drive.filter(f=>f.parent===par&&(!ti||f.title===ti.replace(/\\'/g,"'"))&&(!mi||f.mime===mi));return {payload:{files:fs.map(f=>({id:f.id,title:f.title}))}};}
      if(t==='create_file'){const r=await x.callTool(s,t,i);const id=r.payload.id;window.__drive.push({id,title:i.title,parent:i.parentId,mime:i.contentMimeType,b64:i.base64Content||''});return r;}}}
  return x.callTool(s,t,i);}};});})();'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def wait_idle(pg, ms=15000):
    pg.wait_for_function('!window.__ia.busy()', timeout=ms); pg.wait_for_timeout(100)
TABS = ["'Invoices'", "'Payments'", "'Emails sent'", "'Read me'"]
def cells(pg, sid, tab):
    c = pg.evaluate('window.__cells'); out = {}
    for k, v in c.items():
        a, t, r = k.split('|')
        if a == sid and t == tab: out[int(r)] = v
    return [out[r] for r in sorted(out)]
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page(viewport={'width': 1300, 'height': 900})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.goto('file://' + SEED + '#billing'); pg.wait_for_timeout(1200)
    BF = pg.evaluate("document.documentElement.outerHTML.match(/BACKUP_FOLDER='([^']+)'/)[1]")
    line = pg.locator('#v-billing .ia-line')
    check(line.count() == 1 and 'after each change' in line.inner_text(), 'list header line before any backup (invsave wording): %r' % (line.inner_text() if line.count() else None))
    # a look-alike sheet in the backup folder root and a budget sheet: must never be used
    pg.evaluate("window.__drive.push({id:'STRAY',title:'Client invoices backup',parent:'%s',mime:'application/vnd.google-apps.spreadsheet'})" % BF)
    # formula injection: a client name starting with =
    iv0 = pg.evaluate("(()=>{const iv=window.__co.store().billing.invoices.find(i=>i.no&&i.issuedWith);iv.issuedWith.customer.name='=HYPERLINK(\"http://x\")';iv.job='+1 job';return iv.id;})()")
    n0 = len(pg.evaluate('window.__calls')); pub0 = pg.evaluate('window.__pub')
    pg.evaluate('window.__iaDelay=150')
    pg.evaluate('document.querySelector(\'[data-act="save"]\').click()')
    pg.wait_for_function('window.__pub>%d' % pub0, timeout=10000)
    pg.wait_for_function('window.__ia.busy()', timeout=10000)
    check(pg.evaluate('window.__ia.busy()') and pg.evaluate('window.__pub') == pub0 + 1, 'Save for team finished while the invoice backup still runs (not blocking)')
    chip = pg.locator('#fschip')
    # the budget's own Sheets backup may show in the same chip first (sample store); the invoice backup shows while it runs
    for _ in range(40):
        if chip.count() == 1 and 'client invoices' in chip.inner_text().lower() or not pg.evaluate('window.__ia.busy()'): break
        pg.wait_for_timeout(100)
    check(chip.count() == 1 and 'client invoices' in chip.inner_text().lower(), 'status chip shows invoice backup: %r' % (chip.inner_text() if chip.count() else None))
    wait_idle(pg, 30000); pg.evaluate('window.__iaDelay=0')
    calls = pg.evaluate('window.__calls')[n0:]
    ids = pg.evaluate('window.__ia.ids()')
    check(bool(ids and ids['folder'] and ids['sheet'] and ids['pdfs']), 'ids found/made: %s' % ids)
    D = pg.evaluate('window.__drive')
    fd = [f for f in D if f['id'] == ids['folder']][0]; sh = [f for f in D if f['id'] == ids['sheet']][0]; pd = [f for f in D if f['id'] == ids['pdfs']][0]
    check(fd['parent'] == BF and fd['title'] == 'Client invoices' and fd['mime'] == 'application/vnd.google-apps.folder', 'Client invoices folder made inside the backup folder')
    check(sh['parent'] == ids['folder'] and sh['title'] == 'Client invoices backup' and sh['mime'] == 'application/vnd.google-apps.spreadsheet', 'sheet made inside Client invoices folder (stray root sheet ignored)')
    check(pd['parent'] == ids['folder'] and pd['title'] == 'Invoice PDFs', 'Invoice PDFs folder inside Client invoices folder')
    srch = [c for c in calls if c[1] == 'search_files' and "title = 'Client invoices'" in c[2]['query']]
    check(srch and ("parentId = '%s'" % BF) in srch[0][2]['query'] and "trashed = false" in srch[0][2]['query'], 'folder searched first by parent + title')
    # sheet writes only to the invoices sheet
    sheetsc = [c for c in calls if c[0] == 'Google Sheets']
    mine = [c for c in sheetsc if c[2].get('spreadsheetId') == ids['sheet']]
    other_tabs = [c for c in sheetsc if c[2].get('spreadsheetId') != ids['sheet'] and (any(t in json.dumps(c[2]) for t in TABS[:3]) or 'Client invoices backup' in json.dumps(c[2]))]
    for c in other_tabs: print('   elsewhere', c[1], json.dumps(c[2])[:200])
    check(len(mine) >= 9 and not other_tabs, 'invoice tabs written only to the invoices sheet (%d calls, %d elsewhere)' % (len(mine), len(other_tabs)))
    check(not any(c[2].get('spreadsheetId') == 'STRAY' for c in calls), 'look-alike sheet never touched')
    check(not any('deleteSheet' in json.dumps(c[2]) for c in mine), 'no tab deleted')
    check(set(t['title'] for t in pg.evaluate("window.__books[%s].tabs" % json.dumps(ids['sheet']))) == {'Invoices', 'Payments', 'Emails sent', 'Read me'}, 'tabs: Invoices, Payments, Emails sent, Read me')
    # rows match the store
    st = pg.evaluate('window.__co.store().billing')
    inv = cells(pg, ids['sheet'], "'Invoices'")
    check(inv[0][:3] == ['Number', 'Status', 'Client'] and len(inv[0]) == 14, 'Invoices header: %s' % inv[0])
    numbered = [i for i in st['invoices'] if i['no']]
    rows = {r[0]: r for r in inv[1:] if r[0]}
    ok = True
    for i in numbered:
        T = pg.evaluate("window.__bil.tot(%s)" % json.dumps(i['id'])); r = rows.get(i['no']) or rows.get("'" + i['no'])
        if not r or abs(r[10] - T['total']) > 0.001 or abs(r[12] - T['owing']) > 0.001 or abs(r[11] - T['paid']) > 0.001: ok = False; print('   mismatch', i['no'], r and r[10:13], T)
    check(ok and len(rows) == len(numbered), 'Invoices rows match the store (%d numbered)' % len(numbered))
    bad = [r for r in inv[1:] if r[2].startswith('=HYPERLINK')]
    inj = [r for r in inv[1:] if r[2].startswith("'=HYPERLINK")]
    check(not bad and len(inj) == 1 and any(r[4] == "'+1 job" for r in inv[1:]), 'leading = and + written as plain text')
    pay = cells(pg, ids['sheet'], "'Payments'")
    npay = sum(len(i['payments']) for i in st['invoices'])
    check(len(pay) - 1 == npay and abs(sum(r[2] for r in pay[1:]) - sum(p['amt'] for i in st['invoices'] for p in i['payments'])) < 0.01, 'Payments rows match (%d)' % npay)
    em = cells(pg, ids['sheet'], "'Emails sent'")
    nsent = sum(1 for i in st['invoices'] for h in i['hist'] if h['t'] in ('sent', 'resent', 'reminder', 'receipt'))
    check(len(em) - 1 == nsent and em[0][6] == 'How', 'Emails sent rows match (%d)' % nsent)
    rd = cells(pg, ids['sheet'], "'Read me'")
    check(any('Last backup' in r[0] for r in rd), 'Read me written')
    # PDFs
    ups = [c for c in calls if c[1] == 'create_file' and c[2].get('contentMimeType') == 'application/pdf']
    # the PDF's name says what it shows: "(paid $X)" / "(paid)" / "(void)" after the usual name (C16)
    files = set(pg.evaluate("window.__co.store().billing.invoices.filter(i=>i.no).map(i=>window.__ia.title(i.id))"))
    check(len(ups) == min(15, len(files)) and all(c[2]['base64Content'].startswith('JVBERi') and c[2]['parentId'] == ids['pdfs'] and c[2]['disableConversionToGoogleType'] for c in ups), 'PDFs uploaded into Invoice PDFs, base64 starts JVBERi (%d of %d)' % (len(ups), len(files)))
    check(all(c[2]['title'] in files for c in ups) and base64.b64decode(ups[0][2]['base64Content'])[:5] == b'%PDF-', 'PDF titles match bilFile')
    if len(files) > 15:
        check(sum(1 for f in pg.evaluate('window.__drive') if f['mime'] == 'application/pdf') == len(files), 'rest of the PDFs uploaded in a follow-up run')
    check(not pg.evaluate('window.__co.isDirty()'), 'background backup leaves no unsaved changes')
    # line now shows folder link + time
    t = line.inner_text(); a = line.locator('a')
    check('Client invoices folder' in t and 'last backup' in t and a.get_attribute('href').endswith(ids['folder']) and a.get_attribute('target') == '_blank', 'header line: %r' % t)
    pg.screenshot(path=SHOTS + '/list-1300.png')
    # second save: no new folders/sheet/PDFs; ids reach the team copy; leftover rows cleared
    n1 = len(pg.evaluate('window.__calls'))
    pg.evaluate('document.querySelector(\'[data-act="save"]\').click()'); pg.wait_for_timeout(300); wait_idle(pg)
    # Drive files of the budget's own Sheets backup (Budget sheets / Daily snapshots / company backup) are not the invoice backup's
    BK = lambda c: c[1] == 'create_file' and (c[2].get('title') in ('Budget sheets', 'Daily snapshots') or str(c[2].get('title', '')).endswith(' – backup'))
    c2 = [c for c in pg.evaluate('window.__calls')[n1:] if not BK(c)]
    check(not any(c[1] == 'create_file' for c in c2), 'second backup makes nothing new in Drive')
    check(any(c[1] == 'batch_clear_values' and c[2]['spreadsheetId'] == ids['sheet'] for c in c2), 'leftover rows cleared on the invoices sheet only')
    check(pg.evaluate('window.__co.store().billing.settings.drive') == ids, 'ids saved in billing.settings.drive')
    # new session: found again by search, PDFs skipped by title
    pg.evaluate('window.__ia.reset()'); n2 = len(pg.evaluate('window.__calls'))
    pg.evaluate('document.querySelector(\'[data-act="save"]\').click()'); pg.wait_for_timeout(300); wait_idle(pg)
    c3 = [c for c in pg.evaluate('window.__calls')[n2:] if not BK(c)]
    check(not any(c[1] == 'create_file' for c in c3) and pg.evaluate('window.__ia.ids()') == ids, 'after reset: found by search, no duplicates, no PDF re-uploads')
    # guard: refuses any other spreadsheet
    r = pg.evaluate("window.__ia.sheets('update_values',{spreadsheetId:'OTHER',range:'A1',values:[[1]]}).then(()=>'wrote',e=>e.message)")
    check('refused' in r, 'write to another spreadsheet refused: %r' % r)
    # Gmail send: PDF uploaded if missing in Drive
    gone = pg.evaluate("(()=>{const iv=window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar'));const t=window.__ia.title(iv.id);window.__drive=window.__drive.filter(f=>f.title!==t);return t;})()")
    pg.evaluate('window.__ia.reset()'); n3 = len(pg.evaluate('window.__calls'))
    pg.locator('.bil-row:visible').filter(has_text='Basement wet bar').first.click(); pg.wait_for_timeout(200)
    pg.locator('[data-act="bil-send"]').first.click(); pg.wait_for_timeout(300)
    pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(500); wait_idle(pg)
    c4 = [c for c in pg.evaluate('window.__calls')[n3:] if c[1] == 'create_file']
    check(len(c4) == 1 and c4[0][2]['title'] == gone and c4[0][2]['base64Content'].startswith('JVBERi'), 'sent invoice PDF uploaded (%d)' % len(c4))
    # invsave: a recorded send is saved for the team at once, so the backups after that save run too (expectation changed on purpose)
    check(not pg.evaluate('window.__co.isDirty()'), 'send is saved for the team right away (invsave), the sheet backup follows that save %s' % pg.evaluate('[JSON.stringify(window.__is.state()),window.__is.bdiff(),window.__pub]'))
    # settings dialog line
    pg.evaluate("window.__bil.go('list')"); pg.wait_for_timeout(200)
    pg.locator('#v-billing [data-act="bil-settings"]').first.click(); pg.wait_for_timeout(300)
    sl = pg.locator('#bil-settings .ia-line')
    check(sl.count() == 1 and 'Client invoices folder' in sl.inner_text(), 'Invoice settings shows the backup line')
    pg.screenshot(path=SHOTS + '/settings-1300.png')
    check(not errs, 'no page errors ' + str(errs[:2]))
    pg.close()
    # layout: narrow + dark, after one backup
    for W, dark in ((375, False), (390, False), (390, True), (768, True), (1300, True)):
        pg = br.new_page(viewport={'width': W, 'height': 900}, color_scheme='dark' if dark else 'light'); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.add_init_script(WRAP)
        if dark: pg.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
        pg.add_init_script("try{localStorage.setItem('ec-ia',JSON.stringify({ids:{folder:'FOLDERX',sheet:'S',pdfs:'P'},last:new Date().toISOString()}))}catch(_){}")
        pg.goto('file://' + SEED + '#billing'); pg.wait_for_timeout(1000)
        tag = '%d%s' % (W, '-dark' if dark else '')
        ln = pg.locator('#v-billing .ia-line'); a = ln.locator('a')
        check(ln.is_visible() and a.get_attribute('href').endswith('FOLDERX'), 'line visible ' + tag)
        bb = a.bounding_box()
        if W <= 768: check(bb and bb['height'] >= 44, 'link tap height %s %s' % (tag, bb and bb['height']))
        check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no horizontal scroll ' + tag)
        cr = pg.evaluate(r'''(()=>{const lum=c=>{const v=c.match(/[\d.]+/g).slice(0,3).map(x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)});return .2126*v[0]+.7152*v[1]+.0722*v[2]};
          const bg=e=>{while(e){const c=getComputedStyle(e).backgroundColor;if(c&&!/rgba\(0, 0, 0, 0\)|transparent/.test(c))return c;e=e.parentElement}return 'rgb(255,255,255)'};
          return [...document.querySelectorAll('#v-billing .ia-line,#v-billing .ia-link')].map(e=>{const a=lum(getComputedStyle(e).color),b=lum(bg(e));return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)})})()''')
        check(min(cr) >= 4.5, 'contrast %s %s' % (tag, [round(x, 2) for x in cr]))
        pg.screenshot(path='%s/list-%s.png' % (SHOTS, tag))
        check(not errs, 'no page errors ' + tag)
        pg.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
