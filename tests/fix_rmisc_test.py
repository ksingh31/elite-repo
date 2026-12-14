"""Retest batch "rmisc" (retest log Dec 14, batches E and F): backups and profit (R20 R21 R26 R27 R36).
usage: python3 tests/fix_rmisc_test.py [app.html]
Each section reproduces one bug from the retest log and prints its id. Run it against the unfixed app to see the
sections fail, and against the fixed app to see them pass. Google is never called: tests/mock_init.js plus a thin layer:
  * window.__gone[id]: Google answers "Requested entity was not found." for that spreadsheet (deleted for good)
  * window.__noCreate: Google Drive refuses to make files
  * window.__pubMode='fail': Save for team (artifact.publish) fails; a publish that works adds ['host','publish'] to
    window.__calls, so the order of the save and the Google calls can be checked
R20  a new budget with no sheet: a failed Save for team makes no Google call at all; a save that works publishes first,
     then the background backup makes the sheet; its id is kept without an unsaved change and the next save carries it.
     Two and three people: the others reload, one of them finds the same sheet (no second sheet), the third sees the id.
R21  a budget's backup sheet deleted in Google: Back up now and the background backup after Save for team make a new
     sheet, back up into it, remember it and say so (no 23-second retries); if the new sheet can't be made either,
     the message says the backup didn't happen and never "nothing was lost".
R26  New project from a project with financing asks "Copy financing too?" (unticked = clean financing: A Lender, no
     loans or draws, default months); ticked copies it; a project with clean financing is not asked. Only the box is
     clickable; 375/390 light and dark: no horizontal scroll, box tap area >= 44 px.
R27  build months 0 or blank: the draw start is capped (at lot held), no 33 months of interest; the page says why.
R36  a range where cash needed crosses $0: ROI shows "n/a – x%" (each end), not one number or a bare "n/a".
"""
import sys, os, json, time
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_rmisc'); os.makedirs(TMP, exist_ok=True)
K = paths.K
TAG = '<script id="store" type="application/json">'
MOCK = open(os.path.join(T, 'mock_init.js')).read()
LAYER = MOCK + r"""
;(function(){const u=window.claude.use;window.__gone={};window.__noCreate=0;window.__pubMode=window.__pubMode||null;
window.claude.use=n=>u(n).then(m=>{
  if(n==='artifact'&&m){const p=m.publish;return {publish:async h=>{await new Promise(q=>setTimeout(q,40));
    if(window.__pubMode)throw {code:'upstream_error',message:'simulated failed save'};const r=await p(h);window.__calls.push(['host','publish',{}]);return r;}};}
  if(n!=='mcp'||!m)return m;
  return {callTool:async(s,t,i)=>{i=i||{};const id=i.spreadsheetId||'';
    if(id&&window.__gone[id]){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'Requested entity was not found.'};}
    if(s==='Google Drive'&&t==='create_file'&&window.__noCreate){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'The user does not have sufficient permissions'};}
    return m.callTool(s,t,i);}};});})();
"""
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def ev(pg, js, default=None):
    try: return pg.evaluate(js)
    except Exception: return default
def until(pg, js, secs=60):
    t0 = time.time()
    while time.time() - t0 < secs:
        if ev(pg, js): return True
        pg.wait_for_timeout(250)
    return False
def store_of(html):
    x = html.index(TAG) + len(TAG); return json.loads(html[x:html.index('</script>', x)])
def save_file(name, html):
    p = os.path.join(TMP, name); open(p, 'w', encoding='utf-8').write(html); return p
ST = 'window.__co.store()'
toasts = lambda pg: ' | '.join(ev(pg, "[...document.querySelectorAll('#toasts .toast span')].map(x=>x.textContent)", []) or [])
GCALLS = "window.__calls.filter(c=>c[0]==='Google Sheets'||c[0]==='Google Drive').length"

with sync_playwright() as p:
    br = p.chromium.launch()
    def ctx(w=1300, h=900, extra='', scheme='light'):
        c = br.new_context(viewport={'width': w, 'height': h}, color_scheme=scheme)
        c.add_init_script(extra + LAYER); return c
    def page(c, src=APP, hsh='#budget', wait=1500):
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + src + hsh); pg.wait_for_timeout(wait); return pg
    def save_team(pg, secs=120):
        n = ev(pg, 'window.__pub', 0)
        pg.evaluate("window.__co2.save()")
        until(pg, "window.__pub>%d" % n, 15); pg.wait_for_timeout(600)
        until(pg, "!(window.__fs&&window.__fs.busy())", secs); pg.wait_for_timeout(300)
        return ev(pg, 'window.__html', '')
    def open_bk(pg, bid):
        ev(pg, "!document.querySelector('#bkmodal').hidden&&document.querySelector('[data-act=\"bk-close\"]').click()")
        pg.evaluate("document.querySelector('[data-act=\"bk-open\"]').click()"); pg.wait_for_timeout(300)
        pg.select_option('#bkbud', bid); pg.wait_for_timeout(300)
    def back_up_now(pg, bid, secs=90):
        open_bk(pg, bid); t0 = time.time(); pg.click('[data-act="bk-now"]')
        until(pg, "!/^Backing up|^Loading/.test(document.querySelector('#bkmsg').textContent.trim())&&document.querySelector('#bkmsg').textContent.trim()!==''", secs)
        pg.wait_for_timeout(300); return pg.inner_text('#bkmsg'), time.time() - t0
    BID = None

    # ================= R20: no backup (and no new sheet) until the save worked =================
    print('== R20')
    V0 = save_file('v0.html', open(APP, encoding='utf-8').read())
    NEWB = """()=>{const s=window.__co.store();const b=structuredClone(s.budgets[0]);b.id='b-r20';b.name='R20 new budget';delete b.sheetId;
      b.versions.forEach(v=>v.items.forEach(i=>{i.invs=[];i.pays=[];}));s.budgets.push(b);window.__co2.persist();}"""
    TITLE = 'R20 new budget – backup'
    c = ctx(extra='window.__pubMode="fail";'); A = page(c, V0)
    BID = ev(A, ST + ".budgets[0].id")
    A.evaluate(NEWB)
    n0 = ev(A, GCALLS, 0)
    A.evaluate('window.__co2.save()'); A.wait_for_timeout(4000)
    n1 = ev(A, GCALLS, 0)
    check('R20', n1 == n0, 'Save for team failed: not a single Google Sheets / Drive call (no sheet made, nothing written)', (n0, n1))
    check('R20', not ev(A, ST + ".budgets.find(b=>b.id==='b-r20').sheetId"), 'Save for team failed: the new budget has no sheet yet')
    check('R20', 'Saved for the team' not in toasts(A) and 'Saved, but' not in toasts(A), 'no "Saved" message after the failed save', toasts(A))
    # the save works: publish first, then the background backup makes the sheet
    A.evaluate('window.__pubMode=null')
    nstart = ev(A, 'window.__calls.length', 0)
    X1 = save_file('r20-a1.html', save_team(A))
    calls = ev(A, "window.__calls.map(c=>[c[0],c[1],c[2]&&c[2].title||''])", [])[nstart:]
    ipub = next((k for k, x in enumerate(calls) if x[0] == 'host'), None)
    imake = next((k for k, x in enumerate(calls) if x[1] == 'create_file' and x[2] == TITLE), None)
    ifirst = next((k for k, x in enumerate(calls) if x[0] in ('Google Sheets', 'Google Drive')), None)
    check('R20', ipub is not None and imake is not None and ipub < imake and ifirst is not None and ipub < ifirst,
          'Save for team: the team save goes first; the new sheet is made (and backed up) only after it worked', (ipub, imake, ifirst))
    sid = ev(A, ST + ".budgets.find(b=>b.id==='b-r20').sheetId")
    check('R20', bool(sid) and len(ev(A, "(window.__books['%s']||{log:[]}).log" % sid, [])) > 0, 'the new sheet was written and the budget knows it', sid)
    check('R20', not ev(A, 'window.__co.isDirty()') and bool(sid) and sid in (ev(A, 'window.__sync.pristine()', '') or ''),
          'its id is kept like the other backup ids: page stays "All changes saved", the last team copy has it')
    check('R20', 'click Save for team so the calculator remembers it' not in toasts(A), 'no "click Save for team" nag after the backup', toasts(A))
    # A saves again (same session): the new sheet id goes into the team copy
    A.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[1].note='R20 by A';window.__co2.persist();}")
    X2 = save_file('r20-a2.html', save_team(A) or '')
    h2 = open(X2, encoding='utf-8').read()
    sA2 = store_of(h2) if TAG in h2 else {'budgets': []}
    check('R20', next((b.get('sheetId') for b in sA2['budgets'] if b['id'] == 'b-r20'), None) == sid, "A's next save carries the new sheet id")
    # 2 and 3 people: B reloaded to A's first save (made before the sheet existed); C reloads to A's second save
    cB, cC = ctx(), ctx()
    B, C = page(cB, X1), page(cC, X2)
    check('R20', ev(B, ST + ".budgets.find(b=>b.id==='b-r20')") is not None, 'B (on the first save) sees the new budget')
    # B and A share one Google Drive: B's search finds the sheet A made
    B.evaluate("([t,id])=>{window.__found[t]=id;}", [TITLE, sid])
    B.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='R20 by B';window.__co2.persist();}")
    save_team(B)
    madeB = ev(B, "window.__calls.filter(c=>c[1]==='create_file'&&c[2].title===%s).length" % json.dumps(TITLE), 0)
    check('R20', madeB == 0 and ev(B, ST + ".budgets.find(b=>b.id==='b-r20').sheetId") == sid, "B's backup finds A's sheet: no second sheet, B knows its id", (madeB, ev(B, ST + ".budgets.find(b=>b.id==='b-r20').sheetId")))
    check('R20', ev(C, ST + ".budgets.find(b=>b.id==='b-r20').sheetId") == sid and not ev(C, 'window.__co.isDirty()'), 'third person (C) reloads to A\'s save: the budget has its sheet, nothing unsaved')
    check('R20', not A.errs and not B.errs and not C.errs, 'no page errors', A.errs + B.errs + C.errs)
    for x in (c, cB, cC): x.close()

    # ================= R21: a budget's backup sheet deleted in Google =================
    print('== R21')
    c = ctx(); pg = page(c)
    bud = ev(pg, ST + ".budgets.find(b=>b.sheetId)||{}")
    bid, old = bud.get('id'), bud.get('sheetId')
    check('R21', bool(old), 'test setup: a budget with a backup sheet', bud.get('name'))
    pg.evaluate("id=>{window.__gone[id]=1;}", old)
    msg, secs = back_up_now(pg, bid, 120)
    new = ev(pg, ST + ".budgets.find(b=>b.id===%s).sheetId" % json.dumps(bid))
    print('   R21 Back up now (%.1f s): %s' % (secs, msg[:220]))
    check('R21', new and new != old and len(ev(pg, "(window.__books['%s']||{log:[]}).log" % new, [])) > 0, 'Back up now: a new sheet is made, written and remembered', [new, msg[:160]])
    check('R21', 'could not be found' in msg and 'new sheet' in msg, 'the message says the old sheet was missing and a new one was made', msg[:220])
    check('R21', 'nothing was lost' not in msg, 'no "nothing was lost"', msg[:220])
    check('R21', secs < 15, 'no 23 seconds of retries on "not found" (%.1f s)' % secs)
    check('R21', ev(pg, 'window.__co.isDirty()'), 'the new sheet id is an unsaved change (Save for team remembers it), as for the company sheet (K5)')
    c.close()
    # the background backup after Save for team
    c = ctx(); pg = page(c)
    pg.evaluate("id=>{window.__gone[id]=1;}", old)
    pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='R21';window.__co2.persist();}")
    t0 = time.time(); save_team(pg); secs = time.time() - t0
    new2 = ev(pg, ST + ".budgets.find(b=>b.id===%s).sheetId" % json.dumps(bid))
    tt = toasts(pg)
    print('   R21 Save for team (%.1f s): %s' % (secs, tt[-260:]))
    check('R21', new2 and new2 != old and len(ev(pg, "(window.__books['%s']||{log:[]}).log" % new2, [])) > 0, 'Save for team: the background backup makes a new sheet and backs up into it', new2)
    check('R21', 'could not be found' in tt and 'nothing was lost' not in tt, 'it says the sheet was missing and a new one was made (no "nothing was lost")', tt[-260:])
    check('R21', not ev(pg, 'window.__co.isDirty()') and new2 and new2 in (ev(pg, 'window.__sync.pristine()', '') or ''), 'the new id is kept without an unsaved change; the next save carries it')
    html = save_team(pg) if not ev(pg, 'window.__co.isDirty()') and pg.evaluate("()=>{" + ST + ".budgets[0].versions.at(-1).items[0].note='R21b';window.__co2.persist();return 1;}") else ''
    check('R21', bool(new2) and new2 in (html or ''), 'the next Save for team publishes the new sheet id')
    c.close()
    # the new sheet can't be made either: say the backup didn't happen
    c = ctx(); pg = page(c)
    pg.evaluate("id=>{window.__gone[id]=1;window.__noCreate=1;}", old)
    msg, secs = back_up_now(pg, bid, 120)
    print('   R21 no new sheet (%.1f s): %s' % (secs, msg[:220]))
    check('R21', 'nothing was lost' not in msg and 'didn’t happen' in msg, 'sheet gone and no new one: "didn\'t happen", never "nothing was lost"', msg[:220])
    check('R21', ev(pg, ST + ".budgets.find(b=>b.id===%s).sheetId" % json.dumps(bid)) == old, 'the budget keeps its old id (nothing made)')
    check('R21', not pg.errs, 'no page errors', pg.errs[:2])
    c.close()

    # ================= R26: New project asks "Copy financing too?" =================
    print('== R26')
    FIN = """()=>{const p=window.__dbg.P();p.use='ap';p.lotLoan.loans=[{label:'Lot top-up',amount:50000,rate:0.1,months:6}];p.lotLoan.months=30;
      p.ap.loans=[{label:'Private loan (R26)',amount:200000,rate:0.1,months:6}];p.ap.lotMonths=9;p.priv.first=50000;p.priv.loans=[{label:'pv',amount:1000,rate:0.1,months:3}];
      p.sched={before:7,draws:[0.5,0.5]};p.cp=p.cp||{};p.cp.loans=[{label:'cp',amount:1000,rate:0.1,months:3}];window.__co2.persist();return p.id;}"""
    NEWP = ST + ".projects.at(-1)"
    def make(pg, name, tick=None):
        pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(250)
        if tick: pg.click('#wuinewf'); pg.wait_for_timeout(100)
        pg.fill('#wuinewn', name); pg.click('#wuinewok'); pg.wait_for_timeout(600)
        return ev(pg, NEWP)
    c = ctx(); pg = page(c, hsh='#inputs')
    src = pg.evaluate(FIN); pg.evaluate("()=>{window.__dbg&&0;}"); pg.wait_for_timeout(200)
    pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(250)
    asked = ev(pg, "!!document.querySelector('#wuinewfw')&&!document.querySelector('#wuinewfw').hidden", False)
    check('R26', asked and 'Copy financing too?' in (ev(pg, "document.querySelector('#wuinew').innerText", '') or ''), 'a project with financing: the New project window asks "Copy financing too?"')
    check('R26', asked and not ev(pg, "document.querySelector('#wuinewf').checked"), 'it starts unticked (No)')
    if asked:
        # only the box is clickable
        lab = ev(pg, "(()=>{const s=document.querySelector('#wuinewfw label span');const r=s.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];})()")
        pg.mouse.click(lab[0], lab[1]); pg.wait_for_timeout(100)
        check('R26', not ev(pg, "document.querySelector('#wuinewf').checked"), 'clicking the words does not tick it (only the box is clickable)')
    pg.click('#wuinewno'); pg.wait_for_timeout(200)
    q = make(pg, 'R26 clean')
    loans = [len((q.get(k) or {}).get('loans') or []) for k in ('lotLoan', 'ap', 'priv', 'cp')] if q else None
    print('   R26 clean:', q and [q.get('use'), loans, q['lotLoan'].get('months'), q['ap'].get('lotMonths'), q['priv'].get('first'), q['sched']])
    check('R26', q and q['name'] == 'R26 clean' and q['use'] == 'lot' and loans == [0, 0, 0, 0] and q['lotLoan']['months'] == 18 and q['ap']['lotMonths'] == 6
          and q['priv']['first'] == 200000 and q['sched'] == {'before': 4, 'draws': [0.3333, 0.3333, 0.3334]} and len(q['cp']['draws']) == 3,
          'unticked: clean financing (A Lender, no loans or draws, default months)', q and [q.get('use'), loans])
    srcp = ev(pg, ST + ".projects.find(x=>x.id===%s)" % json.dumps(src))
    check('R26', q and q['ap']['rate'] == srcp['ap']['rate'] and q['priv']['ltv'] == srcp['priv']['ltv'], 'lender rates are kept')
    check('R26', srcp['use'] == 'ap' and len(srcp['ap']['loans']) == 1, 'the original project keeps its financing')
    # clean project: not asked
    pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(250)
    check('R26', ev(pg, "!document.querySelector('#wuinewfw')||document.querySelector('#wuinewfw').hidden"), 'a project with clean financing: not asked')
    pg.click('#wuinewno'); pg.wait_for_timeout(200)
    # ticked: copied
    pg.evaluate("id=>{" + ST + ".cur=id;}", src); pg.evaluate("()=>{try{window.__co2.persist()}catch(_){}}")
    q2 = make(pg, 'R26 copy', tick=asked) if asked else None
    check('R26', q2 and q2['use'] == 'ap' and len(q2['ap']['loans']) == 1 and len(q2['lotLoan']['loans']) == 1 and q2['lotLoan']['months'] == 30
          and q2['ap']['lotMonths'] == 9 and q2['priv']['first'] == 50000 and q2['sched'] == {'before': 7, 'draws': [0.5, 0.5]} and len(q2['cp']['loans']) == 1,
          'ticked: the financing, draw schedule and loans are copied', q2 and [q2.get('use'), q2.get('sched')])
    check('R26', q2 and q2['sell'] == 0 and q2['budget']['use'] is False and 'client' not in q2, 'ticked: the rest still starts empty (P1)')
    check('R26', not pg.errs, 'no page errors', pg.errs[:2])
    c.close()
    for w in (375, 390):
        for sch in ('light', 'dark'):
            c = ctx(w=w, h=800, scheme=sch); pg = page(c, hsh='#inputs')
            pg.evaluate(FIN); pg.wait_for_timeout(200)
            pg.evaluate("document.querySelector('[data-act=new]').click()"); pg.wait_for_timeout(300)
            r = ev(pg, """(()=>{const i=document.querySelector('#wuinewf'),w=document.querySelector('#wuinewfw');if(!i||!w||w.hidden)return null;const b=i.getBoundingClientRect(),m=document.querySelector('#wuinew .mbox').getBoundingClientRect();
              return {w:b.width,h:b.height,over:document.documentElement.scrollWidth>innerWidth,inbox:m.right<=innerWidth+0.5&&m.left>=-0.5,
                bg:getComputedStyle(document.querySelector('#wuinew .mbox')).backgroundColor,fg:getComputedStyle(document.querySelector('#wuinewfw label')).color}})()""")
            if sch == 'dark' and r: print('   R26 %d dark: box %s, text %s' % (w, r['bg'], r['fg']))
            check('R26', r and r['w'] >= 44 and r['h'] >= 44 and not r['over'] and r['inbox'], '%d px %s: box tap area >= 44 px, window fits, no horizontal scroll' % (w, sch), r)
            if r: pg.screenshot(path=os.path.join(TMP, 'r26-%d-%s.png' % (w, sch)))
            c.close()

    # ================= R27 / R36: the profit engine =================
    c = ctx(); pg = page(c, hsh='#inputs')
    TPL = {"name": "Engine test", "sell": 2400000, "lot": 700000, "build": 1000000, "close": 3, "lawyer": 4000, "buildGst": True,
           "sale": "both", "taxWait": True, "taxOv": None, "buildMonths": 12, "preBuild": 2,
           "sched": {"before": 4, "draws": [0.3333, 0.3333, 0.3334]}, "use": "ap",
           "lotLoan": {"ltv": 0.8, "rate": 0.04, "months": 18, "loans": []},
           "ap": {"lotMonths": 6, "ltv": 0.65, "fee": 0.03, "rate": 0.0702, "loans": []},
           "priv": {"ltv": 0.65, "fee": 0.04, "rate": 0.0902, "loans": [], "first": 200000, "ms": [0.3, 0.6, 1]},
           "cp": {"base": "lb", "ltv": 0.6, "rate": 0.1, "fee": 0.02, "mode": "pct", "draws": [{"at": 1, "v": 0.5}, {"at": 6, "v": 0.5}], "loans": []},
           "extras": [], "investors": [], "ohOv": None, "preBuildMax": None, "buildMonthsMax": None, "closeMax": None,
           "co": {"ohMode": "flat", "ohFlat": 40000, "salary": 65000, "raise": 0.035, "office": 12000, "misc": 7000, "projects": 1.5,
                  "gstRate": 0.05, "taxRate": 0.0068, "lawyerUp": 0.5, "tier": 100000, "firstRate": 0.035, "restRate": 0.015, "hdFlat": 750}}
    def proj(**ch):
        q = json.loads(json.dumps(TPL))
        for k, v in ch.items():
            if isinstance(v, dict) and isinstance(q.get(k), dict): q[k].update(v)
            else: q[k] = v
        return q
    CALC = lambda q, end='lo': pg.evaluate("([q,e])=>JSON.parse(JSON.stringify(__dbg.calc(e==='hi'?__dbg.hiP(q):__dbg.loP(q),q.co)))", [q, end])
    def load(q):
        pg.evaluate("q=>{const P=__dbg.P();Object.keys(P).forEach(k=>{if(!['id','name','budget'].includes(k))delete P[k];});Object.assign(P,JSON.parse(JSON.stringify(q)),{budget:{use:false,id:null,ver:'latest'}});}", q)
        pg.evaluate("()=>{const d=document.getElementById('codet');if(d)d.open=true;}")
        pg.locator('#usebox input[value="%s"]' % q['use']).dispatch_event('change'); pg.wait_for_timeout(300)
        i = pg.locator('#form input[data-p="lawyer"]'); i.fill(str(q['lawyer'])); i.dispatch_event('input'); pg.wait_for_timeout(300)

    print('== R27')
    ref = CALC(proj(buildMonths=0, sched={'before': 2}))
    for bm in (0, '', None):
        a = CALC(proj(buildMonths=bm, sched={'before': 30}))
        outs = [d['out'] for d in a['draws']]
        check('R27', max(outs) <= a['D'] + 1e-9 and a['T'] <= a['D'] + 1e-9, 'build months %r: no draw pays interest longer than the project (%s mo); was 33' % (bm, a['D']), (a['T'], outs))
        check('R27', a['beforeCut'] and abs(a['sel']['profit'] - ref['sel']['profit']) < 1e-6, 'build months %r: "Draw loan starts" 30 is capped at the lot held (2 mo), like other values' % (bm,), (a['beforeMax'], a['sel']['profit'], ref['sel']['profit']))
    same = CALC(proj(buildMonths=12, sched={'before': 30})); same14 = CALC(proj(buildMonths=12, sched={'before': 14}))
    check('R27', abs(same['sel']['profit'] - same14['sel']['profit']) < 1e-6, 'build months set: the cap is unchanged (P3: 30 counts as 14)')
    load(proj(buildMonths=0, sched={'before': 30}))
    w = pg.inner_text('#schedwarn') if pg.query_selector('#schedwarn') else ''
    check('R27', 'not set' in w and '2 mo' in w, 'page: the warning says build time is not set and the start is counted as 2 mo', w[:240])
    check('R27', not pg.errs, 'no page errors', pg.errs[:2])

    print('== R36')
    # Private loan: the shorter end of the range needs no cash (loan covers it), the longer end does
    found = None
    for k in range(0, 400):
        ltv = round(0.95 + k * 0.0025, 4)
        q = proj(use='priv', priv={'ltv': ltv}, close=3, closeMax=12, buildMonths=8, buildMonthsMax=14)
        lo_, hi_ = CALC(q, 'lo'), CALC(q, 'hi')
        if lo_['sel']['cash'] <= 0 < hi_['sel']['cash']: found = (q, lo_, hi_); break
    check('R36', found is not None, 'test setup: a range where cash needed crosses $0', None)
    if found:
        q, lo_, hi_ = found
        print('   R36 ltv %.4f: cash needed %.0f to %.0f, ROI %s to %s' % (q['priv']['ltv'], lo_['sel']['cash'], hi_['sel']['cash'], lo_['sel']['roi'], hi_['sel']['roi']))
        load(q)
        live = pg.inner_text('#live')
        roi = live.split('ROI on cash')[1].split('\n')[0 if live.split('ROI on cash')[1].split('\n')[0].strip() else 1].strip() if 'ROI on cash' in live else ''
        want = '%.2f%%' % (hi_['sel']['roi'] * 100)
        check('R36', roi.startswith('n/a') and want in roi and '–' in roi, 'summary "ROI on cash": n/a for the end where cash needed is $0 or less, %s for the other' % want, roi)
        opt = ev(pg, "[...document.querySelectorAll('#usebox .opt')].map(x=>x.innerText)", [])
        pv = [x for x in opt if 'Private' in x and 'Cash' not in x and 'Lender' not in x]
        check('R36', pv and 'ROI n/a – ' + want in pv[0].replace('\n', ' '), 'options list: Private shows "ROI n/a – %s"' % want, pv)
        b = ev(pg, "document.getElementById('v-builder').innerText", '')
        row = b.split('ROI on cash needed')[1].split('\n')[0] if 'ROI on cash needed' in b else ''
        check('R36', 'n/a – ' + want in row, 'comparison table: ROI on cash needed shows both ends for Private', row[:200])
        # both ends above $0: a plain range; both ends at $0 or less: n/a
        q2 = proj(use='priv', close=3, closeMax=12)
        load(q2); l2 = pg.inner_text('#live').split('ROI on cash')[1][:40]
        check('R36', 'n/a' not in l2 and '%' in l2, 'cash needed above $0 at both ends: no n/a', l2)
        q3 = proj(use='priv', priv={'ltv': 1.4}, close=3, closeMax=12)
        load(q3); l3 = pg.inner_text('#live').split('ROI on cash')[1].strip().split('\n')[0]
        check('R36', l3.strip() == 'n/a' or l3.strip().startswith('n/a') and '%' not in l3, 'cash needed $0 or less at both ends: n/a', l3)
    check('R36', not pg.errs, 'no page errors', pg.errs[:2])
    c.close()
    br.close()

print('\nALL PASSED' if F == 0 else '\n%d FAILED' % F)
sys.exit(1 if F else 0)
