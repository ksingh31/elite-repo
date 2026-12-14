"""bkspeed: faster Google Sheets backup writes exactly the same thing as the old path, skips unchanged budgets
on Save for team only, runs sheets side by side (one call at a time per sheet), shows progress.
usage: python3 tests/bkspeed_test.py [out/ALL-test.html]"""
import sys, os, json, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
INIT = open(os.path.join(HERE, 'mock_init.js')).read()
F = 'file://' + os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'ALL-test.html'))
# connector delay + in-flight tracking (overall and per spreadsheet)
WRAP = r"""(()=>{const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp'||!x)return x;const c=x.callTool;
  window.__fly=0;window.__flyMax=0;window.__per={};window.__perMax=0;window.__delay=0;
  return {callTool:async(s,t,i)=>{const id=i&&i.spreadsheetId||'';window.__fly++;window.__flyMax=Math.max(window.__flyMax,window.__fly);
    if(id){window.__per[id]=(window.__per[id]||0)+1;window.__perMax=Math.max(window.__perMax,window.__per[id]);}
    try{if(window.__delay)await new Promise(r=>setTimeout(r,window.__delay));return await c(s,t,i);}finally{window.__fly--;if(id)window.__per[id]--;}}};});})();"""
# company data + 2 extra budgets with known sheet ids (so ids match between the old and new run)
SEED = r"""(()=>{const s=window.__co.store();
  s.billing.customers.push({id:'c1',name:'Smith Family',contact:'Ann',phone:'403-555-0101',email:'ann@example.com',addr:'1 Test St'});
  s.billing.invoices.push({id:'iv1',no:'EC-0001',cust:'c1',job:'Kitchen',proj:null,date:'2026-10-01',terms:30,gst:true,gstRate:0.05,lines:[{d:'Cabinets',q:2,p:1500,src:null}],payments:[{id:'cp1',date:'2026-10-15',amt:1000,method:'E-transfer',ref:'ET-1'}],void:null,hist:[]});
  s.coPays.push({id:'k1',date:'2026-10-03',vendor:'Rona',cat:'Tools',amt:120.5,gst:5.74,method:'Visa',ref:'R-1',note:'drill'});
  const k=s.budgets.find(b=>b.id==='b-karan');for(let j=1;j<=2;j++){const c=structuredClone(k);c.id='b-copy'+j;c.name='Copy '+j;s.budgets.push(c);}
  s.budgets.forEach(b=>{b.sheetId='SHEET-'+b.id;});s.coSheet='CO-SHEET';s.bkFolders={budgets:'F1',company:'F2',snapshots:'F3'};return true;})()"""
ok, bad = [], []
def chk(n, c, extra=''):
    (ok if c else bad).append(n); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(extra)[:400]) if (extra and not c) else ''))

def page(br, old=False, seed=True):
    pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.goto(F + '#budget'); pg.wait_for_timeout(700)
    pg.evaluate("localStorage.clear()")
    if seed: pg.evaluate(SEED)
    pg.evaluate("on=>window.__bkspeed.old(on)", old)
    return pg, errs

def run(pg, src):
    return pg.evaluate("async src=>{try{return 'OK '+await window.__bkspeed.run(src);}catch(e){return 'ERR '+(e&&(e.step||'')+' '+(e.message||e.code||''));}}", src)

def capture(pg):
    """everything written: per sheet the ordered update_values, update_spreadsheet requests, appends, final cells/tabs"""
    return pg.evaluate("""()=>{const W=(window.__calls||[]).filter(c=>['update_values','update_spreadsheet','append_values'].includes(c[1]));
      const per={};W.forEach(([s,t,i])=>{const o=per[i.spreadsheetId]=per[i.spreadsheetId]||{vals:[],reqs:[],app:[]};
        if(t==='update_values')o.vals.push([i.range,i.values]);if(t==='update_spreadsheet')o.reqs.push(...i.requests);if(t==='append_values')o.app.push([i.range,i.values]);});
      return {per,cells:window.__cells,books:window.__books,log:Object.fromEntries(Object.entries(window.__books).map(([k,b])=>[k,b.log]))};}""")

def norm(x):
    """replace the backup time(s) ('YYYY-MM-DD H:MM' minute stamps) so two runs a minute apart compare equal"""
    s = json.dumps(x, sort_keys=True)
    return re.sub(r'20\d\d-\d\d-\d\d \d{1,2}:\d\d', 'WHEN', s)

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------- 1. identical writes: old path vs new path, same store, two backups each (first adds tabs, second swaps) ----------
    A, ea = page(br, old=True); B, eb = page(br, old=False)
    for k in range(2):
        ra = run(A, 'Back up now'); rb = run(B, 'Back up now')
        chk('run %d: both paths finish' % (k + 1), ra.startswith('OK') and rb.startswith('OK'), [ra, rb])
        chk('run %d: same message' % (k + 1), norm(ra) == norm(rb), [ra, rb])
    ca, cb = capture(A), capture(B)
    chk('same sheets written', sorted(ca['per']) == sorted(cb['per']), [sorted(ca['per']), sorted(cb['per'])])
    for sid in sorted(ca['per']):
        a, b = ca['per'][sid], cb['per'][sid]
        chk(sid + ': same update_values (ranges + values, same order)', norm(a['vals']) == norm(b['vals']), (len(a['vals']), len(b['vals'])))
        chk(sid + ': same formatting/structure requests in the same order', norm(a['reqs']) == norm(b['reqs']), (len(a['reqs']), len(b['reqs'])))
        chk(sid + ': same restore point + log appends', norm(a['app']) == norm(b['app']), (len(a['app']), len(b['app'])))
    chk('final cells identical (window.__cells)', norm(ca['cells']) == norm(cb['cells']))
    chk('final tabs, restore points and logs identical (window.__books)', norm(ca['books']) == norm(cb['books']))
    nA = A.evaluate("window.__calls.filter(c=>c[1]==='update_spreadsheet').length"); nB = B.evaluate("window.__calls.filter(c=>c[1]==='update_spreadsheet').length")
    chk('fewer update_spreadsheet calls (%d -> %d)' % (nA, nB), nB < nA)
    rp = B.evaluate("window.__books['SHEET-b-karan'].data.at(-1)")
    chk('restore point is the whole store (so a change anywhere means back up)', json.loads(''.join(x[1:] if x[:1] == "'" else x for x in rp[3:]))['coPays'][0]['id'] == 'k1')  # K2: pieces start with an apostrophe
    chk('no page errors (compare)', not ea and not eb, ea + eb)
    A.close()

    # ---------- 2. skip only when nothing changed, on Save for team ----------
    pg = B
    calls = lambda n0, kind=None: pg.evaluate("n=>window.__calls.slice(n).map(c=>[c[1],c[2].spreadsheetId||'',c[2].range||''])", n0)
    writes = lambda cs: [c for c in cs if c[0] in ('update_values', 'update_spreadsheet', 'append_values')]
    budgets = ['SHEET-b-karan', 'SHEET-b-long', 'SHEET-b-copy1', 'SHEET-b-copy2']
    n0 = pg.evaluate('window.__calls.length'); r = run(pg, 'Save for team'); cs = calls(n0)
    chk('first Save for team after Back up now: every budget backed up (source differs)', r.startswith('OK Last backup') and all(any(c[0] == 'append_values' and c[1] == s for c in cs) for s in budgets), r)
    n0 = pg.evaluate('window.__calls.length'); log0 = pg.evaluate("window.__books['SHEET-b-karan'].log.length")
    r = run(pg, 'Save for team'); cs = calls(n0)
    chk('nothing changed: every budget skipped (no writes to budget sheets)', not [c for c in writes(cs) if c[1] in budgets], writes(cs)[:5])
    chk('nothing changed: only the Backup log is read to confirm', all(c[0] == 'get_values' and "Backup log" in c[2] for c in cs if c[1] in budgets) and len([c for c in cs if c[1] in budgets]) == 4, cs)
    chk('nothing changed: no new log row / restore point', pg.evaluate("window.__books['SHEET-b-karan'].log.length") == log0)
    # savedAt only (a Save with no edits) still skips
    pg.evaluate("window.__co.store().savedAt='2030-01-01T00:00:00.000Z'")
    n0 = pg.evaluate('window.__calls.length'); run(pg, 'Save for team')
    chk('only savedAt changed: still skipped', not [c for c in writes(calls(n0)) if c[1] in budgets])
    # a change in ONE budget: the restore point holds the whole store, so every budget is backed up
    pg.evaluate("(()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-long');b.versions.at(-1).items[0].amt=+b.versions.at(-1).items[0].amt+1;})()")
    n0 = pg.evaluate('window.__calls.length'); r = run(pg, 'Save for team'); cs = calls(n0)
    chk('one budget changed: every budget backed up (restore points hold the whole store)', all(any(c[0] == 'append_values' and c[1] == s for c in cs) for s in budgets), r)
    # company-only change (billing): every budget backed up too
    pg.evaluate("window.__co.store().coPays[0].amt=121")
    n0 = pg.evaluate('window.__calls.length'); r = run(pg, 'Save for team'); cs = calls(n0)
    chk('company data changed: every budget backed up too', all(any(c[0] == 'append_values' and c[1] == s for c in cs) for s in budgets) and 'Company sheet backed up' in r, r)
    # someone else backed up a sheet after us: that sheet is not skipped
    pg.evaluate("window.__books['SHEET-b-long'].log.push(['2031-01-01 9:00','Daily backup',1,1,1,1,''])")
    n0 = pg.evaluate('window.__calls.length'); run(pg, 'Save for team'); cs = calls(n0)
    chk('sheet written by someone else since: backed up again; others skipped', any(c[0] == 'append_values' and c[1] == 'SHEET-b-long' for c in cs) and not [c for c in writes(cs) if c[1] in ('SHEET-b-karan', 'SHEET-b-copy1')], writes(cs)[:4])
    # Back up now never skips
    n0 = pg.evaluate('window.__calls.length'); run(pg, 'Back up now'); cs = calls(n0)
    chk('Back up now backs up every budget', all(any(c[0] == 'append_values' and c[1] == s for c in cs) for s in budgets))
    # localStorage broken: backs up, no crash
    pg.evaluate("()=>{const no=function(){throw new Error('blocked')};Storage.prototype.getItem=no;Storage.prototype.setItem=no;return true;}")
    run(pg, 'Save for team'); n0 = pg.evaluate('window.__calls.length'); r = run(pg, 'Save for team'); cs = calls(n0)
    chk('storage blocked: never skips, still works', r.startswith('OK') and all(any(c[0] == 'append_values' and c[1] == s for c in cs) for s in budgets), r)
    chk('no page errors (skip)', not eb, eb)

    # ---------- 3. side by side: at most 2 sheets at once, one call at a time per sheet ----------
    P, ep = page(br)
    P.evaluate("window.__delay=60;window.__flyMax=0;window.__perMax=0")
    t = P.evaluate("async()=>{const t=performance.now();await window.__bkspeed.run('Back up now');return performance.now()-t;}")
    fm, pm = P.evaluate("[window.__flyMax,window.__perMax]")
    chk('two sheets at a time (max in flight %d)' % fm, fm == 2, fm)
    chk('one call at a time per sheet (steps of each sheet stay in order)', pm == 1, pm)
    P.evaluate("window.__bkspeed.lanes(1);window.__flyMax=0")
    t1 = P.evaluate("async()=>{const t=performance.now();await window.__bkspeed.run('Back up now');return performance.now()-t;}")
    chk('lanes(1): strictly one call at a time', P.evaluate('window.__flyMax') == 1)
    print('   timing with 60 ms per call: 2 lanes %.1fs, 1 lane %.1fs' % (t / 1000, t1 / 1000))
    P.evaluate("window.__bkspeed.lanes(2)")
    # a failing budget: error reported, bkBusy released, next backup works
    P.evaluate("void (window.__failOn=r=>!!(r.addSheet&&/Summary/.test(r.addSheet.properties.title||'')))")
    P.evaluate("window.__books['SHEET-b-copy1'].tabs=window.__books['SHEET-b-copy1'].tabs.filter(t=>t.title!=='Summary (updating)')")
    r = run(P, 'Back up now')
    chk('failure: reported with the step and budget', r.startswith('ERR') and 'preparing new tabs' in r, r)
    P.evaluate("window.__failOn=null")
    r = run(P, 'Back up now')
    chk('after a failure the next backup runs (bkBusy released)', r.startswith('OK'), r)
    P.evaluate("window.__delay=0")
    chk('no page errors (parallel)', not ep, ep)
    P.close()

    # ---------- 4. progress text ----------
    Q, eq = page(br)
    Q.evaluate("window.__delay=150")
    Q.click('[data-act="bk-open"]'); Q.wait_for_timeout(300)
    Q.evaluate("""window.__seen=[];new MutationObserver(()=>window.__seen.push(document.querySelector('#bkmsg').textContent)).observe(document.querySelector('#bkmsg'),{childList:true,characterData:true,subtree:true})""")
    Q.click('[data-act="bk-now"]')
    Q.wait_for_function("()=>{const t=document.querySelector('#bkmsg').textContent;return t&&!/^Backing up/.test(t);}", timeout=120000)
    seen = Q.evaluate('window.__seen')
    chk('Back up now shows "Backing up N of 5…"', any(re.match(r'^Backing up [1-5] of 5…$', s) for s in seen), seen[:6])
    Q.click('[data-act="bk-close"]'); Q.wait_for_timeout(200)
    Q.evaluate("window.__co.store().coPays[0].amt=7")
    Q.evaluate("window.__chip=[];new MutationObserver(()=>{const c=document.querySelector('#fschip');if(c)window.__chip.push(c.textContent);}).observe(document.body,{childList:true,characterData:true,subtree:true})")
    Q.evaluate("document.querySelector('[data-act=\"save\"]').click()")
    Q.wait_for_function("()=>window.__pub>=1&&window.__fs&&!window.__fs.busy()", timeout=120000)
    chips = Q.evaluate('window.__chip')
    chk('background backup: header chip shows "Backing up N of 5…"', any(re.match(r'^Backing up [1-5] of 5…$', s) for s in chips), sorted(set(chips))[:8])
    Q.set_viewport_size({'width': 375, 'height': 800})
    Q.evaluate("fsChip('run','Backing up 5 of 5…')"); Q.wait_for_timeout(100)
    sw = Q.evaluate("[document.documentElement.scrollWidth,innerWidth]")
    chk('375 px: progress chip causes no horizontal scroll', sw[0] <= sw[1], sw)
    Q.screenshot(path=os.path.join(HERE, '..', 'scratch', 'bkspeed', 'chip-375.png'))
    chk('no page errors (progress)', not eq, eq)
    br.close()
print('\n%d passed, %d failed' % (len(ok), len(bad)))
print('ALL PASSED' if not bad else 'FAILED: ' + ', '.join(bad))
sys.exit(1 if bad else 0)
