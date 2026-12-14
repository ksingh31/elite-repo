"""Bug-fix batch "backups": restore points and backup tables (bug log K1 K2 K4 K5 K6).
usage: python3 tests/fix_backups_test.py [app.html]
Each section reproduces one bug from the log and prints its id. Run it against the unfixed app to see the sections
fail, and against the fixed app to see them pass. Google is never called: tests/mock_init.js plus a thin layer that
behaves like Google Sheets where these bugs live:
  * a 'Backup data' tab has a column count (from addSheet / updateSheetProperties); cells past it are lost on append
  * cells are written "as typed" (USER_ENTERED): a leading apostrophe is eaten, text starting with = + - @ becomes a
    formula (#ERROR!); window.__entry='raw' writes cells as they are
  * update_values / get_values on any 'Backup data'!A<r>:<col><r> row
  * window.__gone[id]: Google answers "Requested entity was not found." for that spreadsheet
K1  a restore point of 13 pieces (> 360,000 characters) keeps every piece and restores; an old 9-piece row still restores;
    the Backup data tab is widened (never narrowed); a big copy (1.7 M characters) warns and still restores
K2  pieces that start with "=" survive a connector that writes as typed, and one that writes raw
K4  Save for team twice on one day: one restore point (the newest, nothing left of the wider earlier copy); another
    day's row and a Back up now row are kept
K5  company sheet deleted in Google: the next backup makes a new one and remembers it; folders and the company sheet
    found by the background backup after Save for team are remembered (not made twice)
K6  Budget items include Yes upgrades; a payment with no method counts as "Not recorded"
"""
import sys, os, json, subprocess, time
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_backups'); os.makedirs(TMP, exist_ok=True)
SEED = os.path.join(TMP, 'seed.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
K = paths.K
MOCK = open(os.path.join(T, 'mock_init.js')).read()
SHEETS = MOCK + r"""
;(function(){const u=window.claude.use;window.__entry='user';window.__dcols={};window.__gone={};
const colN=s=>{let n=0;for(const c of s)n=n*26+c.charCodeAt(0)-64;return n;};
const cell=v=>{if(window.__entry==='raw'||typeof v!=='string')return v;if(v[0]==="'")return v.slice(1);return /^[=+\-@]/.test(v)?'#ERROR!':v;};
const fit=(id,r)=>{const c=window.__dcols[id];r=r.map(cell);return c?r.slice(0,c):r;};
const book=id=>window.__books[id]||(window.__books[id]={tabs:[{sheetId:0,title:'Sheet1'}],data:[],log:[]});
window.claude.use=n=>u(n).then(m=>n!=='mcp'||!m?m:{callTool:async(s,t,i)=>{i=i||{};const id=i.spreadsheetId||'';
  if(id&&window.__gone[id]){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'Requested entity was not found.'};}
  const rg=String(i.range||'');
  if(s==='Google Sheets'&&/^'Backup data'!/.test(rg)){const B=book(id);
    if(t==='append_values'){window.__calls.push([s,t,i]);i.values.forEach(r=>B.data.push(fit(id,r)));return {payload:{}};}
    const m=rg.match(/^'Backup data'!A(\d+):([A-Z]+)(\d+)$/);
    if(m&&+m[1]===+m[3]&&+m[1]>=2){window.__calls.push([s,t,i]);
      if(t==='update_values'){B.data[+m[1]-2]=fit(id,i.values[0]);return {payload:{}};}
      if(t==='get_values'){const r=B.data[+m[1]-2];return {payload:{values:r?[r.slice(0,colN(m[2]))]:[]}};}}}
  if(s==='Google Sheets'&&t==='update_spreadsheet'){const B=book(id);
    (i.requests||[]).forEach(r=>{const p=r.addSheet?r.addSheet.properties:r.updateSheetProperties?r.updateSheetProperties.properties:null;if(!p)return;
      const tt=p.title||(B.tabs.find(x=>x.sheetId===p.sheetId)||{}).title;
      if(tt==='Backup data'&&p.gridProperties&&p.gridProperties.columnCount)window.__dcols[id]=p.gridProperties.columnCount;});}
  return m.callTool(s,t,i);}});})();
"""
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def ev(pg, js, default=None):
    try: return pg.evaluate(js)
    except Exception as e: return default
def until(pg, js, secs=60):
    t0 = time.time()
    while time.time() - t0 < secs:
        if ev(pg, js): return True
        pg.wait_for_timeout(250)
    return False
ST = 'window.__co.store()'
NOTE = ST + ".budgets[0].versions.at(-1).items[0].note"
def open_bk(pg):
    ev(pg, "document.querySelector('[data-act=\"bk-close\"]')&&!document.querySelector('#bkmodal').hidden&&document.querySelector('[data-act=\"bk-close\"]').click()")
    pg.evaluate("document.querySelector('[data-act=\"bk-open\"]').click()"); pg.wait_for_timeout(300)
    pg.select_option('#bkbud', 'b-demo'); pg.wait_for_timeout(400)
def back_up_now(pg, secs=90):
    open_bk(pg); pg.click('[data-act="bk-now"]')
    until(pg, "!/^Backing up|^Loading/.test(document.querySelector('#bkmsg').textContent.trim())&&document.querySelector('#bkmsg').textContent.trim()!==''", secs)
    pg.wait_for_timeout(300); return pg.inner_text('#bkmsg')
def restore(pg, nth):
    """restore the nth restore point of b-demo (0 = newest, -1 = oldest); returns the message shown"""
    open_bk(pg); until(pg, "document.querySelectorAll('#bklist [data-act=\"bk-load\"]').length>0", 20)
    pg.click('#bklist [data-act="bk-load"] >> nth=%d' % nth); pg.wait_for_timeout(300); pg.click('#qmok')
    until(pg, "document.querySelector('#bkmodal').hidden||!/^Loading/.test(document.querySelector('#bkmsg').textContent)", 60)
    pg.wait_for_timeout(400)
    return 'restored' if pg.evaluate("document.querySelector('#bkmodal').hidden") else pg.inner_text('#bkmsg')
def save_team(pg):
    pg.evaluate("window.__co2.save()")
    until(pg, "window.__pub>0&&!(window.__fs&&window.__fs.busy())", 5); pg.wait_for_timeout(500)
    until(pg, "!(window.__fs&&window.__fs.busy())", 120); pg.wait_for_timeout(300)
DATA = "window.__books['" + K + "'].data"

with sync_playwright() as p:
    br = p.chromium.launch()
    def page(src=APP, w=1300):
        c = br.new_context(viewport={'width': w, 'height': 900})
        c.add_init_script(SHEETS); pg = c.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + src); pg.wait_for_timeout(1500); pg.errs = errs; return pg

    # ---------------- K1 ----------------
    pg = page()
    # an old sheet: Backup data made 12 columns wide, holding an old-format restore point of exactly 9 pieces (no apostrophes)
    n_old = pg.evaluate("""()=>{const s=structuredClone(""" + ST + """);s.budgets[0].versions.at(-1).items[0].note='OLD9'+'o'.repeat(250000);
      const j=JSON.stringify(s),P=[];for(let i=0;i<j.length;i+=40000)P.push(j.slice(i,i+40000));
      const B=window.__books['""" + K + """']=window.__books['""" + K + """']||{tabs:[{sheetId:0,title:'Sheet1'}],data:[],log:[]};
      B.tabs.push({sheetId:90,title:'Backup log',hidden:true},{sheetId:91,title:'Backup data',hidden:true});window.__dcols['""" + K + """']=12;
      B.data.push(['2026-12-01 10:00','Back up now',P.length,...P]);return P.length;}""")
    check('K1', n_old == 9, 'test setup: the old restore point has 9 pieces', n_old)
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='K1-'+'x'.repeat(420000);window.__co2.persist();}")
    size = pg.evaluate("JSON.stringify(" + ST + ").length")
    msg = back_up_now(pg)
    row = pg.evaluate(DATA + ".at(-1)")
    n = int(row[2] or 0) if row else 0
    print('   K1 store %d characters, %d pieces; message: %s' % (size, n, msg[:120]))
    check('K1', size > 360000 and n == -(-size // 40000), 'Back up now: restore point of %d characters is cut into %d pieces' % (size, n), (size, n))
    check('K1', len(row) >= 3 + n and all(row[3:3 + n]), 'every piece is kept in the Backup data tab (tab widened past 12 columns)', (len(row), pg.evaluate("window.__dcols['" + K + "']")))
    r = restore(pg, 0)
    check('K1', r == 'restored' and pg.evaluate("(" + NOTE + "||'').length") == 420003, 'Restore this copy loads the 13-piece restore point', r)
    r = restore(pg, -1)
    check('K1', r == 'restored' and pg.evaluate("(" + NOTE + "||'').startsWith('OLD9')"), 'an old restore point with 9 pieces still restores', r)
    # buildSheets sizes the tab: wider when needed, never narrower; callers that don't say the size get room for 60
    sz = pg.evaluate("""()=>{const s=structuredClone(""" + ST + """);s.budgets[0].versions.at(-1).items[0].note='y'.repeat(420000);
      const W=c=>{const pl=buildSheets(s,calc,'T','2026-12-13 10:00',[{sheetId:91,title:'Backup data',...(c?{gridProperties:{columnCount:c}}:{})}],{budget:'b-demo'});
        const q=pl.structure.find(x=>x.updateSheetProperties&&x.updateSheetProperties.properties.sheetId===91);return q?q.updateSheetProperties.properties.gridProperties.columnCount:null;};
      const fresh=buildSheets(s,calc,'T','2026-12-13 10:00',[],{budget:'b-demo'}).structure.find(x=>x.addSheet&&x.addSheet.properties.title==='Backup data');
      return [W(12),W(40),W(0),fresh&&fresh.addSheet.properties.gridProperties.columnCount];}""")
    check('K1', sz == [16, None, 60, 16], 'Backup data tab sized to the pieces: 12 cols -> 16, 40 cols untouched, size unknown -> 60, new tab 16', sz)
    # warn before the limit: a 1.7 M character copy still backs up and restores, with a warning
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='W'.repeat(1700000);window.__co2.persist();}")
    msg = back_up_now(pg, 120)
    check('K1', 'restore copy is now' in msg and 'characters' in msg, 'a very big restore copy is reported before it reaches the limit', msg[:200])
    r = restore(pg, 0)
    check('K1', r == 'restored' and pg.evaluate("(" + NOTE + "||'').length") == 1700000, 'the 1.7 M character restore point (43 pieces) restores', r)
    check('K1', not pg.errs, 'no page errors', pg.errs[:2])
    pg.context.close()

    # ---------------- K2 ----------------
    pg = page()
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='='.repeat(100000)+'END';window.__co2.persist();}")
    back_up_now(pg)
    row = pg.evaluate(DATA + ".at(-1)")
    bad = [k for k, x in enumerate(row[3:]) if x == '#ERROR!']
    check('K2', not bad, 'no piece of the restore point is turned into a formula by Sheets (written as typed)', bad)
    r = restore(pg, 0)
    check('K2', r == 'restored' and pg.evaluate("(" + NOTE + "||'').endsWith('END')"), 'that restore point loads (written as typed)', r)
    pg.evaluate("window.__entry='raw'")
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='+'.repeat(90000)+'RAW';window.__co2.persist();}")
    back_up_now(pg)
    r = restore(pg, 0)
    check('K2', r == 'restored' and pg.evaluate("(" + NOTE + "||'').endsWith('RAW')"), 'a restore point written raw (apostrophes kept) loads', r)
    pg.context.close()

    # ---------------- K4 ----------------
    pg = page()
    pg.evaluate("()=>{const B=window.__books['" + K + "']=window.__books['" + K + "']||{tabs:[{sheetId:0,title:'Sheet1'}],data:[],log:[]};"
                "B.data.push(['2026-01-05 09:00','Save for team',1,\"'{}\"]);}")
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='SAVE-A '+'a'.repeat(420000);window.__co2.persist();}")
    save_team(pg)
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='SAVE-B';window.__co2.persist();}")
    save_team(pg)
    rows = pg.evaluate(DATA + ".map(r=>[r[0],r[1],r[2],r.length])")
    print('   K4 rows after two saves:', rows)
    today = [x for x in rows if x[1] == 'Save for team' and not x[0].startswith('2026-01-05')]
    check('K4', len(today) == 1, 'two Save for team on one day leave one restore point for that day', rows)
    check('K4', any(x[0].startswith('2026-01-05') for x in rows), "another day's restore point is kept", rows)
    last = pg.evaluate(DATA + ".at(-1)")
    check('K4', int(last[2]) <= 3 and all(c == '' for c in last[3 + int(last[2]):]), 'the replaced row has no piece left of the wider earlier copy', [len(last), last[2]])
    r = restore(pg, 0)
    check('K4', r == 'restored' and pg.evaluate(NOTE) == 'SAVE-B', "the day's restore point is the newest save", r)
    back_up_now(pg)
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='SAVE-C';window.__co2.persist();}")
    save_team(pg)
    rows2 = pg.evaluate(DATA + ".map(r=>r[1])")
    check('K4', rows2[-2:] == ['Back up now', 'Save for team'] and len(rows2) == len(rows) + 2, 'a Back up now row is never replaced (the next save adds its own row)', rows2)
    check('K4', not pg.errs, 'no page errors', pg.errs[:2])
    pg.context.close()

    # ---------------- K5 ----------------
    pg = page(SEED)
    has = pg.evaluate("window.__bk&&window.__bk.coBackupInfo().has")
    check('K5', bool(has), 'test setup: the store has company data', has)
    pg.evaluate("()=>{" + ST + ".coSheet='DEAD-CO-SHEET';window.__gone['DEAD-CO-SHEET']=1;}")
    msg = back_up_now(pg, 150)
    co = pg.evaluate(ST + ".coSheet")
    print('   K5 message:', msg[:200])
    check('K5', co and co != 'DEAD-CO-SHEET' and pg.evaluate("(window.__books['%s']||{log:[]}).log.length>0" % co), 'deleted company sheet: a new one is made, written and remembered', [co, msg[:160]])
    check('K5', 'Company sheet backed up' in msg, 'the message says the company sheet was backed up', msg[:200])
    check('K5', pg.evaluate("window.__co.isDirty()"), 'the new company sheet id is an unsaved change (Save for team remembers it)')
    pg.context.close()
    pg = page(SEED)
    pg.evaluate("()=>{const s=" + ST + ";delete s.coSheet;delete s.bkFolders;s.budgets[0].versions.at(-1).items[0].note='K5';window.__co2.persist();}")
    save_team(pg)
    got = pg.evaluate("[" + ST + ".coSheet||null,Object.keys(" + ST + ".bkFolders||{}).sort(),window.__co.isDirty()]")
    print('   K5 after Save for team:', got)
    # (save batch follow-up) ids found by the background backup are bookkeeping, not a change: kept in the store and in
    # the last team copy (so the next save of any kind carries them) and on this device, and the page stays saved
    check('K5', got[0] and got[1] == ['budgets', 'company', 'snapshots'] and not got[2] and got[0] in pg.evaluate('window.__sync.pristine()')
          and bool(pg.evaluate("localStorage.getItem('ec-bk-ids')")), 'folders and the company sheet found by the background backup are kept, without an unsaved change', got)
    pg.evaluate("()=>{const s=" + ST + ";s.budgets[0].versions.at(-1).items[0].note='K5 again';window.__co2.persist();}")
    save_team(pg)
    check('K5', got[0] in pg.evaluate('window.__html') and '"snapshots"' in pg.evaluate('window.__html'), 'the next save carries them')
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='K5b';window.__co2.persist();}")
    save_team(pg)
    made = pg.evaluate("window.__calls.filter(c=>c[1]==='create_file').map(c=>c[2].title)")
    dup = [t for t in set(made) if made.count(t) > 1]
    check('K5', not dup, 'a second Save for team makes no folder or sheet twice', made)
    check('K5', not pg.errs, 'no page errors', pg.errs[:2])
    pg.context.close()

    # ---------------- K6 ----------------
    pg = page(SEED)
    k6 = pg.evaluate("""()=>{const s=structuredClone(""" + ST + """);const b=s.budgets.find(x=>x.id==='b-demo')||s.budgets[0],v=b.versions.at(-1);
      const it=v.items.find(i=>(i.ups||[]).some(u=>u.yes)),py=v.items.flatMap(i=>i.pays||[])[0];py.method='';py.ref='K6-NOMETHOD';
      const bk=buildBackup(s,calc,'T','2026-12-13 10:00'),yes=(it.ups||[]).reduce((t,u)=>t+(u.yes?+u.amt||0:0),0);
      const ir=bk.items.find(r=>r[0]===b.name&&r[1]===v.label&&r[3]===it.name),pr=bk.payments.find(r=>r[7]==='K6-NOMETHOD');
      return {want:(+it.amt||0)+yes,got:ir&&ir[4],yes,method:pr&&pr[5]};}""")
    check('K6', k6['yes'] > 0 and abs(k6['got'] - k6['want']) < 0.005, 'Budget items amount includes the Yes upgrades', k6)
    check('K6', k6['method'] == 'Not recorded', 'a payment with no method is counted as "Not recorded"', k6)
    pg.context.close()
    br.close()

print('\nfix_backups: %s' % ('ALL OK' if F == 0 else '%d FAILED' % F))
sys.exit(1 if F else 0)
