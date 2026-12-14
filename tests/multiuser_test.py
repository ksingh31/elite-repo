"""Multi-user save tests from the Dec 14 retest (run after every merge): 2 and 3 simulated people.
usage: python3 tests/multiuser_test.py [app.html]
Each person is a separate browser context; the room (presence) and the host's reload after a save are simulated
(tests/mu_common.py: tick() delivers presence, go() is the reload to the newest published page).
<<<<<<< HEAD
Scenarios owned by later batches (R8) print "XFAIL <id>" while they fail (not counted) and "XPASS <id>" once they pass:
=======
Scenarios owned by later batches (R10) print "XFAIL <id>" while they fail (not counted) and "XPASS <id>" once they pass:
>>>>>>> fix/rforms
switch them on (xf=None) when that batch lands.
M1  one save; 5 fast clicks on Save = 1 publish; 10 saves in a row: a colleague's tab does not redraw 10 times
M2  Save with nothing changed: "Everything is already saved", no publish
M3  two people change different lines and save a few seconds apart, before the second page reloads: both survive
M4  three people, each saving from a page that has not reloaded yet: all three changes survive
M5  two people change the same amount: the Yours / Theirs list
M6  Ana saves and closes; Ben saves from an old page (R3)
M7  delete versus add; a new version made at the same time; Manage item types from an old page (R10: stopped, then merged)
M8  two people press Finish on different client invoices at the same moment: unique numbers (R2)
M9  half-typed text survives a colleague's save (Invoices and payments, New version; other forms R8); a publish
    that never returns times out (R13)"""
import sys, os, json, re, subprocess
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from mu_common import Harness, store_of, write_store, ev, ban, toasts, item, items_of, ITEMS
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'multiuser'); os.makedirs(TMP, exist_ok=True)
SEEDB = os.path.join(TMP, 'seed-billing.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEEDB], check=True, capture_output=True)
F = 0; XF = []
def check(sc, c, msg, extra='', xf=None):
    global F
    if xf and not c:
        print('XFAIL %s %s %s' % (xf, sc, msg)); XF.append(xf); return
    tag = ('XPASS %s ' % xf) if xf else ''
    print(('ok   ' if c else 'FAIL ') + tag + sc + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1

with sync_playwright() as p:
    br = p.chromium.launch()
    H = Harness(br, TMP)
    V0 = H.file('v0.html', open(APP, encoding='utf-8').read())
    I0 = list(items_of(V0).keys())
    errs = []
    def load_theirs(pg, path):
        """the refused person presses Load their version; the host serves the newest copy"""
        ev(pg, "window.__ecReload=()=>{window.__rl=1;}")
        b = pg.locator('#sync-ban button', has_text='Load their version')
        if b.count(): b.click(); pg.wait_for_timeout(200)
        H.go(pg, path)

    # ---------------- M1 ----------------
    print('== M1 one save, 5 fast clicks, 10 saves in a row')
    c = H.ctx(); A = H.page(c, V0); A2 = H.page(c, V0); cB = H.ctx(); B = H.page(cB, V0)
    H.edit(A, "I(a).amt=1111;", I0[0])
    A.mouse.click(5, 5); A.evaluate("()=>{for(let i=0;i<5;i++)window.__co2.save();}"); A.wait_for_timeout(3500)
    check('M1', ev(A, 'window.__pub') == 1 and not ev(A, 'window.__co.isDirty()'), '5 fast clicks on Save: 1 publish', ev(A, 'window.__pub'))
    r0 = (ev(A2, 'window.__sync.stats()', default={}) or {}).get('redraws')
    for n in range(10):
        H.edit(A, "I(a).amt=%d;" % (2000 + n), I0[0]); ev(A, '()=>{window.__co2.save();}')
        try: A.wait_for_function('window.__pub>=%d' % (n + 2), timeout=15000)
        except Exception: pass
        A.wait_for_timeout(400)
    A2.wait_for_timeout(3500)
    r1 = (ev(A2, 'window.__sync.stats()', default={}) or {}).get('redraws')
    check('M1', ev(A, 'window.__pub') == 11, '10 saves in a row: 10 publishes', ev(A, 'window.__pub'))
    check('M1', r0 is not None and r1 is not None and r1 - r0 <= 3 and (item(A2, I0[0]) or {}).get('amt') == 2009, "a colleague's tab redraws a few times (not 10) and ends on the last save", (r0, r1))
    H.go(B, H.file('m1-last.html', A.evaluate('window.__html')))
    check('M1', (item(B, I0[0]) or {}).get('amt') == 2009, 'another person reloading sees the last save')
    errs += A.errs + A2.errs + B.errs; c.close(); cB.close()

    # ---------------- M2 ----------------
    print('== M2 save with nothing changed')
    c = H.ctx(); A = H.page(c, V0)
    X = H.save(A, wait=2000)
    check('M2', X is None and 'Everything is already saved' in toasts(A), '"Everything is already saved" and no publish', toasts(A))
    errs += A.errs; c.close()

    # ---------------- M3 ----------------
    print('== M3 two people, different lines, a few seconds apart')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
    H.tick([A, B, C])
    H.edit(A, "I(a).amt=12000;", I0[0]); H.edit(B, "I(a).amt=7777;", I0[1])
    X = H.save(A); H.tick([A, B, C]); B.wait_for_timeout(2000)
    Y = H.save(B)
    check('M3', X is not None and Y is None, "Ben's save from the page that hasn't reloaded is stopped (not saved over Ana's)")
    if Y is None and X: load_theirs(B, X); Y = H.save(B)
    its = items_of(Y) if Y else {}
    check('M3', bool(its) and its[I0[0]]['amt'] == 12000 and its[I0[1]]['amt'] == 7777, 'both changes survive in the team copy')
    if Y:
        for pg in (A, C): H.go(pg, Y)
        check('M3', all((item(pg, I0[0]) or {}).get('amt') == 12000 and (item(pg, I0[1]) or {}).get('amt') == 7777 and not ev(pg, 'window.__co.isDirty()') for pg in (A, C)), 'Ana and a third person reload: both changes, nothing unsaved')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- M4 ----------------
    print('== M4 three people, each saving from a page that has not reloaded')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
    H.tick([A, B, C])
    H.edit(A, "I(a).amt=111;", I0[0]); H.edit(B, "I(a).amt=222;", I0[1]); H.edit(C, "I(a).note='Cara';", I0[2])
    X = H.save(A); H.tick([A, B, C])
    Yb, Yc = H.save(B), H.save(C)
    check('M4', X is not None and Yb is None and Yc is None, "Ben's and Cara's saves from old pages are stopped")
    last = X
    if Yb is None and X:
        load_theirs(B, X); H.tick([A, B, C]); Yb = H.save(B); H.tick([A, B, C]); last = Yb or last
        Yc2 = H.save(C)
        check('M4', Yc2 is None, "Cara (still on the first copy) is stopped again after Ben's save")
        if Yb: load_theirs(C, Yb); Z = H.save(C); last = Z or last
    its = items_of(last) if last else {}
    check('M4', bool(its) and its[I0[0]]['amt'] == 111 and its[I0[1]]['amt'] == 222 and its[I0[2]].get('note') == 'Cara', 'all three changes survive', {k: (its[k]['amt'], its[k].get('note')) for k in I0[:3]} if its else '')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- M5 ----------------
    print('== M5 the same amount changed by two')
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0); H.tick([A, B])
    H.edit(A, "I(a).amt=12000;", I0[3]); H.edit(B, "I(a).amt=11000;", I0[3])
    X = H.save(A); H.tick([A, B]); Y = H.save(B)
    check('M5', Y is None, "Ben's save is stopped")
    if X: load_theirs(B, X)
    t = ban(B)
    check('M5', 'Yours: $11,000' in t and 'Theirs: $12,000' in t and B.locator('#sync-ban button', has_text='Use theirs').count() >= 1, 'Ben sees Yours / Theirs with Use theirs', t[:300])
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- M6 ----------------
    print('== M6 Ana saves and closes; Ben saves from an old page (R3)')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0); H.tick([A, B, C])
    H.edit(A, "I(a).amt=33333;", I0[4]); X = H.save(A); H.tick([A, C]); A.close(); H.tick([B, C]); B.wait_for_timeout(1200)
    H.edit(B, "I(a).note='Ben';", I0[5]); Y = H.save(B)
    check('M6', X is not None and Y is None, "Ben (never heard Ana, who has left; Cara passes it on) is stopped")
    if Y is None and X: load_theirs(B, X); Y = H.save(B)
    its = items_of(Y) if Y else {}
    check('M6', bool(its) and its[I0[4]]['amt'] == 33333 and its[I0[5]].get('note') == 'Ben', "Ana's change survives with Ben's")
    errs += B.errs + C.errs
    for c in (cA, cB, cC): c.close()
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0)
    H.edit(A, "I(a).amt=44444;", I0[4]); X = H.save(A); A.close()
    H.edit(B, "I(a).note='Ben 2';", I0[5]); Y = H.save(B)
    if Y:
        H.go(B, Y); A = H.page(cA, Y)
        check('M6', 'Your last save was replaced' in ban(A) and (item(A, I0[4]) or {}).get('amt') == 44444, 'nobody could know: Ana gets her change back with a note when she opens again', ban(A)[:200])
        H.tick([A, B]); B.wait_for_timeout(1500)
        check('M6', 'replaced a colleague' in ban(B), 'and Ben is told his save replaced hers', ban(B)[:200])
    else:
        check('M6', False, 'nobody could know: the host takes Ben\'s save')
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- M7 ----------------
    print('== M7 delete versus add, new version at the same time, item types from an old page')
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0); H.tick([A, B])
    H.edit(A, "v.items=v.items.filter(i=>i.id!==a);", I0[6])
    H.edit(B, "v.items.push({id:'m7-new',cat:v.items[0].cat,name:'Ben added',amt:900,act:0,note:'',pays:[],invs:[]});")
    X = H.save(A); H.tick([A, B]); Y = H.save(B)
    if Y is None and X: load_theirs(B, X); Y = H.save(B)
    its = items_of(Y) if Y else {}
    check('M7', bool(its) and I0[6] not in its and 'm7-new' in its, "delete versus add: Ana's delete and Ben's new line both kept")
    errs += A.errs + B.errs; cA.close(); cB.close()
    # a new version made at the same time as an invoice is added to the current one
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0); H.tick([A, B])
    H.edit(A, "const nv=JSON.parse(JSON.stringify(v));nv.id='m7-v2';nv.label='v2 m7';b.versions.push(nv);")
    H.edit(B, "const it=I(a);it.invs=it.invs||[];it.invs.push({id:'m7-inv',vendor:'Vendor M7',no:'M7-1',date:'2026-12-01',kind:'Material',amt:250,note:''});it.act=Math.round(it.invs.reduce((t,x)=>t+(+x.amt||0),0)*100)/100;", I0[0])
    X = H.save(A); H.tick([A, B]); Y = H.save(B)
    if Y is None and X: load_theirs(B, X); Y = H.save(B)
    st = store_of(open(Y, encoding='utf-8').read()) if Y else None
    cur = st['budgets'][0]['versions'][-1] if st else {}
    check('M7', bool(st) and cur.get('id') == 'm7-v2' and any(x.get('id') == 'm7-inv' for i in cur.get('items', []) for x in (i.get('invs') or [])), "new version at the same time: Ben's invoice is on the new current version")
    errs += A.errs + B.errs; cA.close(); cB.close()
    # R10: Ben saves an amount; Ana (old page, the room told her of Ben's save) adds an item type: her save is stopped like
    # Save for team, she loads their version and saves: Ben's amount stays and her type is added
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0); H.tick([A, B])
    H.edit(B, "I(a).amt=5150;", I0[2]); Y = H.save(B); H.tick([A, B])
    n = ev(A, 'window.__pub', default=0) or 0
    try:
        A.click('[data-act="t-open"]'); A.wait_for_timeout(200); A.fill('#tadd-2', 'M7 type'); A.click('[data-act="t-add"][data-c="2"]'); A.wait_for_timeout(1500)
    except Exception: pass
    check('M7', ev(A, 'window.__pub') == n and ev(A, "document.getElementById('tmodal').hidden"), 'Manage item types from an old page: stopped, window closed (Load their version reachable)')
    if Y: load_theirs(A, Y)
    Z = H.save(A); its = items_of(Z) if Z else {}
    st = store_of(open(Z, encoding='utf-8').read()) if Z else {}
    check('M7', bool(its) and its[I0[2]]['amt'] == 5150 and 'M7 type' in st['catalog'][2]['items'], "Manage item types from an old page keeps a teammate's amount", (its[I0[2]]['amt'] if its else None))
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- M8 ----------------
    print('== M8 Finish on two client invoices at the same moment (R2)')
    def two_drafts(st):
        ivs = st['billing']['invoices']; d = next(i for i in ivs if not i.get('no'))
        e = json.loads(json.dumps(d)); e['id'] = d['id'] + 'b'; e['job'] = d['job'] + ' (second)'; ivs.append(e)
    SB = write_store(SEEDB, os.path.join(TMP, 'seed-billing2.html'), two_drafts)
    drafts = [i['id'] for i in store_of(open(SB, encoding='utf-8').read())['billing']['invoices'] if not i.get('no')][:2]
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, SB, '#billing', 1200), H.page(cB, SB, '#billing', 1200); H.tick([A, B])
    def finish(pg, iid):
        n = ev(pg, 'window.__pub', default=0) or 0
        try:
            pg.evaluate("id=>window.__bil.go('detail',id)", iid); pg.wait_for_timeout(300)
            pg.locator('#v-billing [data-act="bil-issue"]').first.click(); pg.wait_for_timeout(200)
            pg.locator('[data-act="bil-issuego"]').first.click()
            pg.wait_for_function('window.__pub>%d' % n, timeout=6000); pg.wait_for_timeout(500)
            return H.file('m8-%s.html' % iid, pg.evaluate('window.__html'))
        except Exception: return None
    X = finish(A, drafts[0]); H.tick([A, B]); Y = finish(B, drafts[1])
    if Y is None and X:
        load_theirs(B, X); Y = H.save(B, wait=8000)
    last = Y or X
    nos = [i.get('no') for i in store_of(open(last, encoding='utf-8').read())['billing']['invoices'] if i['id'] in drafts] if last else []
    check('M8', len(nos) == 2 and all(nos) and nos[0] != nos[1], 'both invoices end up numbered, with different numbers', nos)
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- M9 ----------------
    print('== M9 half-typed text survives a colleague\'s save; a publish that never returns')
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0)
    it4 = I0[4]
    B.evaluate("id=>{const b=document.querySelector('[data-act=\"b-pay\"][data-id=\"'+id+'\"]');if(b)b.click();}", it4); B.wait_for_timeout(300)
    B.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"p-showinv\"]');if(b)b.click();}"); B.wait_for_timeout(200)
    try: B.click('#in-vendor'); B.keyboard.type('Half Typed Ltd')
    except Exception: pass
    H.edit(A, "I(a).note='M9';", I0[0]); X = H.save(A)
    if X: H.go(B, X, wait=1600)
    check('M9', ev(B, "(()=>{const e=document.getElementById('in-vendor');return !document.getElementById('pmodal').hidden&&e&&e.value})()") == 'Half Typed Ltd', 'Invoices and payments: the half-typed invoice comes back after the reload')
    B.keyboard.press('Escape'); B.wait_for_timeout(200)
    if ev(B, "!document.getElementById('dmodal').hidden"): B.click('#d-discard'); B.wait_for_timeout(200)
    B.evaluate("()=>{const b=document.querySelector('[data-act=\"b-newver\"]');if(b)b.click();}"); B.wait_for_timeout(300)
    try: B.fill('#vm-label', 'half typed version'); B.fill('#vm-note', 'half typed note')
    except Exception: pass
    H.edit(A, "I(a).note='M9 b';", I0[0]); X = H.save(A)
    if X: H.go(B, X, wait=1600)
    check('M9', ev(B, "(()=>{const e=document.getElementById('vm-label');return !document.getElementById('vmodal').hidden&&e&&e.value})()") == 'half typed version', 'New version: the half-typed name comes back after the reload', ev(B, "({vm:!document.getElementById('vmodal').hidden,pm:!document.getElementById('pmodal').hidden,dm:!document.getElementById('dmodal').hidden,l:(document.getElementById('vm-label')||{}).value})"))
    # only the name typed (no note yet): kept too (R8)
    B.keyboard.press('Escape'); B.wait_for_timeout(200)
    if ev(B, "!document.getElementById('dmodal').hidden"): B.click('#d-discard'); B.wait_for_timeout(200)
    B.evaluate("()=>{const b=document.querySelector('[data-act=\"b-newver\"]');if(b)b.click();}"); B.wait_for_timeout(300)
    try: B.fill('#vm-label', 'only the name')
    except Exception: pass
    H.edit(A, "I(a).note='M9 b2';", I0[0]); X = H.save(A)
    if X: H.go(B, X, wait=1600)
    check('M9', ev(B, "(()=>{const e=document.getElementById('vm-label');return !document.getElementById('vmodal').hidden&&e&&e.value})()") == 'only the name', 'New version with only the name typed: it comes back after the reload')
    cA.close(); cB.close()
    # Home "Add a vendor invoice" (R8)
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0, '#home')
    try: B.click('[data-act=hm-addinv]'); B.wait_for_timeout(300); B.click('#hm-vendor'); B.keyboard.type('Home Half'); B.wait_for_timeout(300)
    except Exception: pass
    H.edit(A, "I(a).note='M9 c';", I0[0]); X = H.save(A)
    if X: H.go(B, X, '#home', wait=1600)
    check('M9', ev(B, "(()=>{const e=document.getElementById('hm-vendor');return e&&e.value})()") == 'Home Half', 'Home "Add a vendor invoice": the half-typed text comes back after the reload')
    cA.close(); cB.close()
    # R13: a publish that never returns
    c = H.ctx(extra='window.__ecPubMax=3000;'); A = H.page(c, V0)
    H.edit(A, "I(a).amt=7777;", I0[0]); ev(A, "window.__pubMode='hang'"); ev(A, '()=>{window.__co2.save();}'); A.wait_for_timeout(5000)
    check('M9', ev(A, "document.getElementById('busy').hidden") is True and 'Couldn’t save, try again' in toasts(A) and ev(A, 'window.__co.isDirty()') is True,
          'a publish that never returns: "Couldn\'t save, try again" after the limit, the change kept, the page usable', toasts(A))
    ev(A, "window.__pubMode=null"); X = H.save(A, wait=6000)
    check('M9', X is not None, 'and the next save goes through')
    errs += A.errs; c.close()

    check('ALL', not errs, 'no page errors', errs[:3])
    br.close()
print('multiuser: ' + ('ALL PASSED' if not F else '%d FAILED' % F) + (' (expected to fail until their batch lands: %s)' % ', '.join(sorted(set(XF))) if XF else ''))
sys.exit(1 if F else 0)
