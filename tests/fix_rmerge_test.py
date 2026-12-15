"""Retest batch "rmerge" (B: merge and recovery): R5 R6 R7 R9 R10 R14 R15 of the Dec 14 retest log, plus the reload check
behind fix_save_test C4.
usage: python3 tests/fix_rmerge_test.py [app.html]
Each section reproduces one bug and prints its id; run it against the unfixed app to see the sections fail.
Several people = separate browser contexts; the room and the host's reload are simulated (tests/mu_common.py). "Nobody
could know" = no room: the host takes an out-of-date save and the person whose save was replaced gets it back when they
open the planner again ("Your last save was replaced", syLostCheck).
R5   the replaced save is put back through the same merge: an amount someone changed after it is in a Yours / Theirs list
     (Use theirs works); 3 people: a third person who reloads sees the final save.
R6   a new version that carried invoices over is put back; an invoice added meanwhile to the old version is copied to it.
R7   "Delete it again" for a budget also stops its project using it; no internal field names ("financing") in the list.
R9   an invoice added to a version that someone's out-of-date save made old ends up on the new current version (when the
     replaced save is put back, and in the normal merge after Load their version).
R10  Manage item types from an old page: stopped like Save for team (window closes, Load their version reachable, the
     type change comes back on top of theirs, the teammate's amount stays); with nobody able to know, the teammate gets
     the amount back when they open again.
R14  the "your last save was replaced" note comes back after a reload until it is dealt with (Close / save / discard).
R15  two people add invoices to one line: no false "invoiced" clash.
RL   (fix_save_test C4) a device draft / restore point written just before a reload is there after it (10 reloads), and
     a discarded or cleared one does not come back."""
import sys, os, json, subprocess
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from mu_common import Harness, store_of, write_store, ev, ban, toasts, item, items_of
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_rmerge'); os.makedirs(TMP, exist_ok=True)
SEEDB = os.path.join(TMP, 'seed-billing.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEEDB], check=True, capture_output=True)
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1

INV = "const it=I(a[0]);it.invs=it.invs||[];it.invs.push({id:a[1],vendor:'Vendor '+a[1],no:a[1],date:'2026-12-01',kind:'Material',amt:a[2],note:''});it.act=Math.round(it.invs.reduce((t,x)=>t+(+x.amt||0),0)*100)/100;"
VER = "id=>{const v=window.__co.store().budgets[0].versions;return {cur:v.at(-1).id,ids:v.map(x=>x.id),on:v.filter(x=>x.items.some(i=>(i.invs||[]).some(y=>y.id===id))).map(x=>x.id),n:v.at(-1).items.reduce((t,i)=>t+(i.invs||[]).length,0)}}"

with sync_playwright() as p:
    br = p.chromium.launch()
    H = Harness(br, TMP)
    V0 = H.file('v0.html', open(APP, encoding='utf-8').read())
    I0 = list(items_of(V0).keys())
    W = [k for k, i in items_of(V0).items() if i.get('invs')]
    errs = []
    def load_theirs(pg, path):
        ev(pg, "window.__ecReload=()=>{window.__rl=1;}")
        b = pg.locator('#sync-ban button', has_text='Load their version')
        try:
            if b.count(): b.click(timeout=3000); pg.wait_for_timeout(200)
        except Exception: pass  # (covered: the button must be reachable, R10)
        H.go(pg, path)

    # ---------------- R5 ----------------
    print('== R5')
    cA, cB, cC = H.ctx(room=False), H.ctx(room=False), H.ctx(room=False)
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
    H.edit(A, "I(a).amt=12000;", I0[3]); X = H.save(A); A.close()
    # Ben never heard of Ana's save: his out-of-date save replaces it, then he changes the same amount
    H.edit(B, "I(a).note='Ben';", I0[4]); Y = H.save(B); H.go(B, Y)
    H.edit(B, "I(a).amt=11000;", I0[3]); Y2 = H.save(B)
    A = H.page(cA, Y2); t = ban(A)
    check('R5', 'Your last save was replaced' in t and 'Yours: $12,000' in t and 'Theirs: $11,000' in t and A.locator('#sync-ban button', has_text='Use theirs').count() == 1,
          'Ana reopens: the amount Ben changed after her save is in a Yours / Theirs list', t[:400])
    check('R5', (item(A, I0[4]) or {}).get('note') == 'Ben', "Ben's other change is kept")
    if A.locator('#sync-ban button', has_text='Use theirs').count():
        A.locator('#sync-ban button', has_text='Use theirs').click(); A.wait_for_timeout(300)
    check('R5', (item(A, I0[3]) or {}).get('amt') == 11000, 'Use theirs puts back the later value', (item(A, I0[3]) or {}).get('amt'))
    Z = H.save(A); H.go(C, Z or Y2)
    check('R5', (item(C, I0[3]) or {}).get('amt') == 11000 and (item(C, I0[4]) or {}).get('note') == 'Ben', '3 people: Cara reloads and sees the final team copy')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- R14 ----------------
    print('== R14')
    cA, cB = H.ctx(room=False), H.ctx(room=False)
    A, B = H.page(cA, V0), H.page(cB, V0)
    H.edit(A, "I(a).amt=13000;", I0[3]); X = H.save(A); A.close()
    H.edit(B, "I(a).amt=14000;", I0[3]); Y = H.save(B)
    A = H.page(cA, Y)
    t0 = ban(A)
    A.reload(); A.wait_for_timeout(1300); t1 = ban(A)
    check('R14', 'Your last save was replaced' in t0 and 'Your last save was replaced' in t1 and 'Yours: $13,000' in t1, 'the note (with its list) is back after a reload', t1[:300])
    check('R14', (item(A, I0[3]) or {}).get('amt') == 13000 and ev(A, 'window.__co.isDirty()'), 'and the changes are still unsaved changes')
    if A.locator('#sync-ban [data-act="sync-x"]').count(): A.locator('#sync-ban [data-act="sync-x"]').first.click(); A.wait_for_timeout(300)
    A.reload(); A.wait_for_timeout(1300)
    check('R14', 'Your last save was replaced' not in ban(A), 'closed: it does not come back', ban(A)[:200])
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- R6 ----------------
    print('== R6')
    def two(st):
        b = st['budgets'][0]; v = json.loads(json.dumps(b['versions'][-1])); v['id'] = 'r6-v2'; v['label'] = 'v2'
        for i in b['versions'][0]['items']: i['invs'] = []; i['pays'] = []; i['act'] = 0
        b['versions'].append(v)
    V2 = write_store(V0, os.path.join(TMP, 'r6-v0.html'), two)
    cA, cB = H.ctx(room=False), H.ctx(room=False)
    A, B = H.page(cA, V2), H.page(cB, V2)
    n2 = ev(A, VER, 'x')['n']
    A.click('[data-act="b-newver"]'); A.wait_for_timeout(200); A.select_option('#vm-from', 'demo-v1'); A.click('[data-act="b-vcreate"]'); A.wait_for_timeout(300)
    v3 = ev(A, VER, 'x')['cur']
    X = H.save(A); A.close()
    H.edit(B, INV, [W[0], 'r6-ben', 175]); Y = H.save(B)
    A = H.page(cA, Y); r = ev(A, VER, 'r6-ben')
    check('R6', r['cur'] == v3 and r['n'] >= n2, 'the new version comes back as the current one with the invoices it carried', r)
    check('R6', v3 in r['on'] and 'copied to' in ban(A), "the invoice added to the old version meanwhile is copied to it (and Ana is told)", (r, ban(A)[:300]))
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- R9 ----------------
    print('== R9')
    cA, cB = H.ctx(room=False), H.ctx(room=False)
    A, B = H.page(cA, V0), H.page(cB, V0)
    H.edit(A, INV, [I0[0], 'r9-inv', 250]); X = H.save(A); A.close()
    H.edit(B, "const nv=JSON.parse(JSON.stringify(v));nv.id='r9-v2';nv.label='v2';b.versions.push(nv);"); Y = H.save(B)
    A = H.page(cA, Y); r = ev(A, VER, 'r9-inv')
    check('R9', r['cur'] == 'r9-v2' and 'r9-v2' in r['on'], "replaced save put back: Ana's invoice is on the new current version", r)
    Z = H.save(A)
    st = store_of(open(Z, encoding='utf-8').read()) if Z else None
    check('R9', bool(st) and any(x['id'] == 'r9-inv' for i in st['budgets'][0]['versions'][-1]['items'] for x in (i.get('invs') or [])), 'and it is saved there for the team')
    errs += A.errs + B.errs; cA.close(); cB.close()
    # the normal merge (the room tells Ben, he loads their version), 3 people
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0); H.tick([A, B, C])
    H.edit(A, INV, [I0[0], 'r9-inv2', 260]); X = H.save(A); H.tick([A, B, C])
    H.edit(B, "const nv=JSON.parse(JSON.stringify(v));nv.id='r9-v2b';nv.label='v2';b.versions.push(nv);"); Y = H.save(B)
    if Y is None and X: load_theirs(B, X); Y = H.save(B)
    st = store_of(open(Y, encoding='utf-8').read()) if Y else None
    check('R9', bool(st) and st['budgets'][0]['versions'][-1]['id'] == 'r9-v2b' and any(x['id'] == 'r9-inv2' for i in st['budgets'][0]['versions'][-1]['items'] for x in (i.get('invs') or [])),
          "after Load their version: Ana's invoice is on Ben's new current version")
    if Y:
        H.go(C, Y); check('R9', 'r9-v2b' in (ev(C, VER, 'r9-inv2') or {}).get('on', []), 'a third person reloads: the invoice counts in the current version')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- R7 ----------------
    print('== R7')
    def link(st):
        for pj in st['projects']:
            if pj['id'] == 'maple': pj['budget'] = {'use': True, 'id': 'b-demo', 'ver': 'latest', 'src': 'proj'}
    V7 = write_store(V0, os.path.join(TMP, 'r7-v0.html'), link)
    cA, cB = H.ctx(room=False), H.ctx(room=False)
    A, B = H.page(cA, V7), H.page(cB, V7)
    H.edit(A, "v.items.push({id:'r7-new',cat:v.items[0].cat,name:'A added',amt:500,act:0,note:'',pays:[],invs:[]});")
    B.evaluate("window.__sync.edit(s=>{const p=s.projects.find(x=>x.id==='maple');p.build=123456;p.budget.use=false;s.budgets=s.budgets.filter(x=>x.id!=='b-demo');s.curBudget=null;})")
    Y = H.save(B); H.go(A, Y); Z = H.save(A); H.go(B, Z)
    t = ban(B)
    check('R7', 'you deleted it, and someone who had changed it put it back' in t and 'financing' not in t and 'Yours: No' not in t,
          'Ben is told the budget came back, with no "financing: Yours No / Theirs Yes" line', t[:400])
    if B.locator('#sync-ban button', has_text='Delete it again').count():
        B.locator('#sync-ban button', has_text='Delete it again').first.click(); B.wait_for_timeout(300)
    st = ev(B, 'window.__co.store()') or {}
    pj = next((x for x in st.get('projects', []) if x['id'] == 'maple'), {})
    check('R7', not any(b['id'] == 'b-demo' for b in st.get('budgets', [])) and pj.get('budget', {}).get('use') is False and pj.get('build') == 123456,
          'Delete it again: the budget is gone and Maple no longer uses it (its typed cost is back)', pj)
    W7 = H.save(B)
    st = store_of(open(W7, encoding='utf-8').read()) if W7 else {}
    pj = next((x for x in st.get('projects', []) if x['id'] == 'maple'), {})
    check('R7', bool(W7) and pj.get('budget', {}).get('use') is False and not B.errs, 'saved for the team that way; the page works', B.errs)
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- R15 ----------------
    print('== R15')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0); H.tick([A, B, C])
    H.edit(A, INV, [W[0], 'r15-a', 250]); H.edit(B, INV, [W[0], 'r15-b', 100]); H.edit(C, "I(a).amt=777;", I0[6])
    X = H.save(A); H.tick([A, B, C]); Y = H.save(B)
    if Y is None and X: load_theirs(B, X); Y = H.save(B)
    H.tick([A, B, C]); Z = H.save(C)
    if Z is None and Y: load_theirs(C, Y); Z = H.save(C)
    H.go(A, Z or Y); t = ban(A)
    check('R15', 'invoiced' not in t.lower(), 'no "invoiced" clash for a line whose Invoiced is worked out from its invoices', t[:400])
    it = item(A, W[0]) or {}
    check('R15', {'r15-a', 'r15-b'} <= {x['id'] for x in it.get('invs') or []} and abs((it.get('act') or 0) - sum(x['amt'] for x in it['invs'])) < 0.005 and (item(A, I0[6]) or {}).get('amt') == 777,
          "both invoices kept, Invoiced is their sum, the third person's change is there", it.get('act'))
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- R10 ----------------
    print('== R10')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0); H.tick([A, B, C])
    H.edit(B, "I(a).amt=5150;", I0[2]); Y = H.save(B); H.tick([A, B, C])
    n = ev(A, 'window.__pub', default=0)
    A.click('[data-act="t-open"]'); A.wait_for_timeout(200); A.fill('#tadd-2', 'R10 type'); A.click('[data-act="t-add"][data-c="2"]'); A.wait_for_timeout(1500)
    cat = lambda pg: ev(pg, "window.__co.store().catalog[2].items", default=[]) or []
    check('R10', ev(A, 'window.__pub') == n and 'R10 type' in cat(A) and ev(A, 'window.__co.isDirty()'), 'item types from an old page: the save is stopped, the change is kept as unsaved')
    vis = ev(A, "(()=>{const b=document.querySelector('#sync-ban [data-act=\"sync-load\"]');if(!b||!document.getElementById('tmodal').hidden)return false;const r=b.getBoundingClientRect(),e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!e&&b.contains(e);})()")
    check('R10', vis is True, 'the item types window closes so Load their version can be clicked')
    load_theirs(A, Y)
    check('R10', 'R10 type' in cat(A) and (item(A, I0[2]) or {}).get('amt') == 5150, "after Load their version: the type change is on top of Ben's save")
    Z = H.save(A); its = items_of(Z) if Z else {}
    st = store_of(open(Z, encoding='utf-8').read()) if Z else {}
    check('R10', bool(its) and its[I0[2]]['amt'] == 5150 and 'R10 type' in st['catalog'][2]['items'], "saved: Ben's amount and Ana's type are both in the team copy")
    if Z:
        H.go(C, Z); check('R10', (item(C, I0[2]) or {}).get('amt') == 5150 and 'R10 type' in cat(C), 'a third person reloads: both')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()
    # nobody could know: the type save goes out; Ben gets his amount back when he opens the planner again
    cA, cB = H.ctx(room=False), H.ctx(room=False)
    A, B = H.page(cA, V0), H.page(cB, V0)
    H.edit(B, "I(a).amt=5151;", I0[2]); Y = H.save(B); B.close()
    n = ev(A, 'window.__pub', default=0)
    A.click('[data-act="t-open"]'); A.wait_for_timeout(200); A.fill('#tadd-2', 'R10 type b'); A.click('[data-act="t-add"][data-c="2"]')
    try: A.wait_for_function('window.__pub>%d' % n, timeout=8000); A.wait_for_timeout(300); Z = H.file('r10-types.html', A.evaluate('window.__html'))
    except Exception: Z = None
    B = H.page(cB, Z) if Z else None
    check('R10', bool(B) and 'Your last save was replaced' in ban(B) and (item(B, I0[2]) or {}).get('amt') == 5151 and 'R10 type b' in cat(B),
          'nobody could know: Ben opens again, his amount is back (unsaved) with the note, on top of the new type', ban(B)[:200] if B else '')
    errs += A.errs + (B.errs if B else []); cA.close(); cB.close()

    # ---------------- RL (fix_save_test C4): a device draft written just before a reload ----------------
    print('== RL')
    SET = "()=>{const s=JSON.parse(document.getElementById('store').textContent);localStorage.setItem('ec-calc5',JSON.stringify({base:s.savedAt,data:s,at:new Date().toISOString(),restore:{when:'Dec 1, 9:00 AM',source:'Daily backup'}}));}"
    miss = []
    for k in range(10):
        c = H.ctx(room=False); pg = H.page(c, SEEDB, '#billing', 1000)
        pg.evaluate(SET); pg.reload(); pg.wait_for_timeout(1200)
        if not ev(pg, 'window.__sync.noSend()'): miss.append(k)
        if k == 9:
            pg.evaluate("()=>{window.__bil.go('detail','iv6');const b=document.querySelector('#v-billing [data-act=\"bil-send\"]');if(b)b.click();}"); pg.wait_for_timeout(400)
            check('RL', 'restore point' in toasts(pg), 'C4 steps: Send is off while the restore point shows', toasts(pg))
            pg.evaluate('window.__sync.discard()'); pg.wait_for_timeout(300); pg.reload(); pg.wait_for_timeout(1200)
            check('RL', not ev(pg, 'window.__sync.noSend()') and not ev(pg, 'window.__co.isDirty()'), 'discarded, then reloaded: the restore point does not come back')
            pg.evaluate(SET); pg.wait_for_timeout(200); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(1200)
            check('RL', not ev(pg, 'window.__sync.noSend()'), 'device storage cleared, then reloaded: nothing comes back')
        errs += pg.errs; c.close()
    check('RL', not miss, 'a restore point written just before a reload is there after it, 10 times out of 10', 'missing on reload %s' % miss)

    check('ALL', not errs, 'no page errors', errs[:3])
    br.close()
print('fix_rmerge: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
