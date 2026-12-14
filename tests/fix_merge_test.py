"""Bug-fix batch "merge": how two or three people's copies are combined after a reload (bug log S4 S6 S8 S9 S10 S11
S12 S15 U10 O6).
usage: python3 tests/fix_merge_test.py [app.html]
Each section reproduces one bug from the log and prints its id. Run it against the unfixed app to see the sections
fail, and against the fixed app to see them pass. Several people = separate browser contexts; the host's reload =
navigating the other pages to the HTML that was just published (as in coedit_test / sync_test / fix_save_test).
S6   A adds a $50 invoice, B adds $30 and saves, A reloads: both kept and Invoiced = old + $80 (3 people: C adds $20).
S4   B adds a $200 invoice to v1, A makes v2 and saves: B's invoice lands in v2. Both make "v2": B's is called v3 and is
     the current one, with A's new invoice copied in.
S8   A and B change the same amount: A sees yours / theirs with values and the on-screen field name, "Use theirs" works;
U10  B is told after A saves; no internal words ("spent", "hist", "act"); the number of others here (room presence).
S9   B deletes a line / the budget, A had changed it: it is back with "Keep it" / "Remove it again"; the project that
     used the budget uses it again; B is told when it comes back.
S10  the same invoice entered twice: warned on entry; after a merge flagged with "Delete my copy"; Paid in full by
     both: flagged with "Remove my payment".
S11  send history, enquiry status history, investors and draws (lists without ids): both people's entries kept,
     saved shape unchanged.
S12  both add the same line to a category: flagged after the merge with "Remove my line".
S15  two tabs change the same field at the same moment: both end up with the same (newer) value.
O6   the same Gmail conversation synced by two people: one record with both sets of emails; morning marker kept once.
UI   the banner at 375/390/768/1300, light + dark: no sideways scroll, buttons >= 44 px, money not cut off."""
import sys, os, json, re, subprocess
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_merge'); os.makedirs(TMP, exist_ok=True)
SEED0 = os.path.join(TMP, 'seed0.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEED0], check=True, capture_output=True)
MOCK = open(os.path.join(T, 'mock_init.js')).read()
TAG = '<script id="store" type="application/json">'
ROOM = r'''(()=>{const u=window.claude.use;window.__peers=[];window.__pres=[];
window.claude.use=n=>n==='room'?Promise.resolve({presence:async p=>{window.__pres.push(p);},peers:()=>window.__peers,onPeers:()=>()=>{},
  emit:async()=>{},on:()=>()=>{},connected:()=>true}):u(n);})();'''
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:400]) if not c and extra != '' else ''))
    if not c: F += 1
def store_of(html):
    x = html.index(TAG) + len(TAG); return json.loads(html[x:html.index('</script>', x)])
def write_store(src, dst, fn):
    h = open(src, encoding='utf-8').read(); x = h.index(TAG) + len(TAG); y = h.index('</script>', x)
    st = json.loads(h[x:y]); fn(st)
    open(dst, 'w', encoding='utf-8').write(h[:x] + json.dumps(st).replace('<', '\\u003c') + h[y:]); return dst
def save_file(name, html):
    p = os.path.join(TMP, name); open(p, 'w', encoding='utf-8').write(html); return p
def ev(pg, js, arg=None, default=None):
    try: return pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)
    except Exception as e: return default

# the team copy everyone starts from: the seeded app, the Maple project linked to the budget, an enquiry, Gmail records
def seed(st):
    st['savedAt'] = '2026-12-01T10:00:00.000Z'
    for p in st['projects']:
        if p['id'] == 'maple': p['budget'] = {'use': True, 'id': 'b-demo', 'ver': 'latest', 'src': 'proj'}
    it = {i['id']: i for i in st['budgets'][0]['versions'][-1]['items']}
    # a $1,000 invoice with $500 paid (S10 Paid in full by both)
    it['i08']['invs'] = [{'id': 'iv-s10', 'vendor': 'Acme Lumber', 'no': '100', 'date': '2026-11-20', 'kind': 'Material', 'amt': 1000, 'note': ''}]
    it['i08']['pays'] = [{'id': 'py-s10', 'date': '2026-11-21', 'method': 'Cheque', 'amt': 500, 'ref': '', 'inv': 'iv-s10'}]
    it['i08']['act'] = 1000
    st['enquiries'] = [{'id': 'enq-1', 'source': 'manual', 'createdAt': '2026-11-01T10:00:00.000Z', 'name': 'Pat Example', 'email': 'pat@example.com',
                        'phone': '', 'status': 'new', 'emails': [], 'replies': [], 'notes': [], 'statusHistory': []}]
    ss = st.setdefault('salesSettings', {}); ss['gmailEnquiries'] = []
SEED1 = write_store(SEED0, os.path.join(TMP, 'seed1.html'), seed)
CUR = "window.__co.store().budgets[0].versions.at(-1)"
def item(pg, iid): return ev(pg, "id=>window.__co.store().budgets[0].versions.at(-1).items.find(i=>i.id===id)", iid)
def ban(pg): return ev(pg, "(()=>{const e=document.getElementById('sync-ban');return e&&!e.hidden?e.innerText:''})()", default='')
def click_ban(pg, label, nth=0):
    b = pg.locator('#sync-ban button', has_text=label)
    if b.count() <= nth: return False
    b.nth(nth).click(); pg.wait_for_timeout(400); return True

with sync_playwright() as p:
    br = p.chromium.launch()
    def ctx(w=1300, room=False, scheme='light'):
        c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
        c.add_init_script(MOCK)
        if room: c.add_init_script(ROOM)
        return c
    def page(c, path=None, h='#budget', wait=900):
        path = path or SEED
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait)
        return pg
    def go(pg, path, h='#budget', wait=1300):
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait)
    def save(pg, name, timeout=20000):
        n = ev(pg, 'window.__pub', default=0) or 0
        pg.mouse.click(5, 5)
        pg.evaluate('window.__co2.save()')
        pg.wait_for_function('window.__pub>%d' % n, timeout=timeout)
        # an automatic save that follows (the enquiry backup note) is part of what the others reload to
        k = pg.evaluate('window.__pub')
        for _ in range(12):
            pg.wait_for_timeout(500); k2 = pg.evaluate('window.__pub')
            if k2 == k and _ >= 3: break
            k = k2
        return save_file(name, pg.evaluate('window.__html'))
    def edit(pg, js, arg=None):
        pg.evaluate('a=>window.__sync.edit(s=>{const b=s.budgets[0],v=b.versions.at(-1),I=id=>v.items.find(i=>i.id===id);' + js + '})', arg if arg is not None else 0)
    ADDINV = "const it=I(a.item);it.invs=it.invs||[];it.invs.push({id:a.id,vendor:a.vendor,no:a.no||'',date:a.date||'2026-12-01',kind:'Material',amt:a.amt,note:''});it.act=Math.round(it.invs.reduce((t,x)=>t+(+x.amt||0),0)*100)/100;"
    errs = []
    # the seed as the app saves it (every default filled in), so no automatic save starts when a page opens
    c = ctx(); pg = page(c, SEED1); pg.wait_for_timeout(2500)
    SEED = save(pg, 'seed.html'); c.close()
    S0 = store_of(open(SEED, encoding='utf-8').read())

    # ---------------- S6: invoices added by two (three) people: Invoiced is the sum of the invoices ----------------
    print('== S6')
    cA, cB, cC = ctx(), ctx(), ctx()
    A, B, C = page(cA), page(cB), page(cC)
    i01 = next(i for i in S0['budgets'][0]['versions'][-1]['items'] if i['id'] == 'i01')
    act0, n0 = i01['act'], len(i01['invs'])
    edit(A, ADDINV, {'item': 'i01', 'id': 's6-a', 'vendor': 'Vendor A', 'no': 'A-1', 'amt': 50})
    edit(C, ADDINV, {'item': 'i01', 'id': 's6-c', 'vendor': 'Vendor C', 'no': 'C-1', 'amt': 20})
    edit(B, ADDINV, {'item': 'i01', 'id': 's6-b', 'vendor': 'Vendor B', 'no': 'B-1', 'amt': 30})
    Y = save(B, 's6-y.html')
    go(A, Y); a = item(A, 'i01') or {}
    check('S6', len(a.get('invs', [])) == n0 + 2, 'A reloaded: both invoices are listed', len(a.get('invs', [])))
    check('S6', abs((a.get('act') or 0) - round(act0 + 80, 2)) < 0.005, 'A reloaded: Invoiced = %.2f + $80' % act0, a.get('act'))
    Z = save(A, 's6-z.html'); zs = next(i for i in store_of(open(Z).read())['budgets'][0]['versions'][-1]['items'] if i['id'] == 'i01')
    check('S6', abs(zs['act'] - round(act0 + 80, 2)) < 0.005, 'A saves: the team copy has the right Invoiced', zs['act'])
    go(C, Z); c3 = item(C, 'i01') or {}
    check('S6', len(c3.get('invs', [])) == n0 + 3 and abs((c3.get('act') or 0) - round(act0 + 100, 2)) < 0.005,
          '3 people: C reloaded: 3 new invoices, Invoiced = old + $100', (len(c3.get('invs', [])), c3.get('act')))
    tile = ev(C, "(()=>{const r=document.querySelector('[data-b=\"item:i01:act\"],tr[data-id=\"i01\"]');return r?r.innerText:''})()", default='')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- S4: a new version made while someone else works on the old one ----------------
    print('== S4')
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    edit(B, ADDINV, {'item': 'i02', 'id': 's4-b', 'vendor': 'Late Vendor', 'no': 'L-200', 'amt': 200})
    edit(A, "const nv=JSON.parse(JSON.stringify(v));nv.id='s4-v2a';nv.label='v2';b.versions.push(nv);")
    Y = save(A, 's4-y.html')
    go(B, Y)
    vs = ev(B, "window.__co.store().budgets[0].versions.map(v=>({id:v.id,label:v.label,inv:v.items.find(i=>i.id==='i02').invs.map(x=>x.id),act:v.items.find(i=>i.id==='i02').act}))", default=[])
    cur = vs[-1] if vs else {}
    check('S4', cur.get('id') == 's4-v2a' and 's4-b' in cur.get('inv', []), "B's $200 invoice is in v2, the current version", vs)
    old = next((i for i in S0['budgets'][0]['versions'][-1]['items'] if i['id'] == 'i02'), {})
    check('S4', abs((cur.get('act') or 0) - round(old.get('act', 0) + 200, 2)) < 0.005, 'v2 Invoiced includes it', cur.get('act'))
    check('S4', 'copied to v2' in ban(B), 'B is told where the invoice went', ban(B)[:300])
    errs += A.errs + B.errs
    cA.close(); cB.close()
    # variant: both click New version at the same time
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    edit(B, "const nv=JSON.parse(JSON.stringify(v));nv.id='s4-v2b';nv.label='v2';nv.items.find(i=>i.id==='i03').amt=12345;b.versions.push(nv);")
    edit(A, "const nv=JSON.parse(JSON.stringify(v));nv.id='s4-v2a';nv.label='v2';b.versions.push(nv);" + ADDINV.replace('I(a.item)', 'nv.items.find(i=>i.id===a.item)'),
         {'item': 'i04', 'id': 's4-a', 'vendor': 'A Vendor', 'no': 'A-9', 'amt': 75})
    Y = save(A, 's4-y2.html')
    go(B, Y)
    vs = ev(B, "window.__co.store().budgets[0].versions.map(v=>({id:v.id,label:v.label,inv:v.items.find(i=>i.id==='i04').invs.map(x=>x.id)}))", default=[])
    labels = [v['label'] for v in vs]
    check('S4', len(labels) == 3 and len(set(l.lower() for l in labels)) == 3, 'variant: no two versions with the same name', labels)
    check('S4', vs and vs[-1]['id'] == 's4-v2b' and vs[-1]['label'] == 'v3', "variant: B's version is the current one, called v3", vs)
    check('S4', vs and 's4-a' in vs[-1]['inv'], "variant: A's new invoice (added to A's v2) is copied into the current version", vs)
    check('S4', 'v3' in ban(B), 'variant: B is told', ban(B)[:300])
    Z = save(B, 's4-z.html'); go(A, Z)
    check('S4', ev(A, "window.__co.store().budgets[0].versions.map(v=>v.label).join(',')") == 'v1,v2,v3' and 'v3' not in ' '.join(x for x in ev(A, "(window.__sync.ban()||{flags:[]}).flags.map(f=>f.t)", default=[])),
          'A reloads B\'s save: v1, v2, v3 (nothing to fix)')
    errs += A.errs + B.errs
    cA.close(); cB.close()

    # ---------------- S8 / U10: same amount changed by two: yours / theirs, Use theirs, B told ----------------
    print('== S8 / U10')
    cA, cB, cC = ctx(room=True), ctx(), ctx()
    A, B, C = page(cA), page(cB), page(cC)
    edit(A, "I('i08').amt=12000;I('i07').note='A note';")
    edit(C, "I('i08').amt=13000;")
    edit(B, "I('i08').amt=11000;")
    Y = save(B, 's8-y.html')
    go(A, Y); A.wait_for_timeout(300)
    A.evaluate("()=>{window.__peers=[{peer:'b',sameTab:false,isMe:false,kind:'viewer',presence:{typing:false},updatedAt:Date.now()},{peer:'c',sameTab:false,isMe:false,kind:'viewer',presence:{typing:false},updatedAt:Date.now()}];}")
    t = ban(A)
    check('S8', 'Yours: $12,000' in t and 'Theirs: $11,000' in t, 'A sees yours and theirs with values', t[:400])
    check('S8', 'Engineering: budget amount' in t, 'with the line and the on-screen field name', t[:400])
    check('U10', not re.search(r'\b(spent|hist|act|amt)\b', t), 'no internal words in the note', t[:400])
    check('S8', A.locator('#sync-ban button', has_text='Use theirs').count() >= 1, 'a "Use theirs" button')
    A.wait_for_timeout(3200)
    check('U10', '2 other people have the planner open' in ban(A), 'who is here: the number of others (room presence)', ban(A)[:300])
    Z = save(A, 's8-z.html')   # A keeps its own amount
    go(B, Z); tb = ban(B)
    check('S8', 'someone else changed it after you saved' in tb and 'Yours: $11,000' in tb and 'Theirs: $12,000' in tb, 'B is told, with both values', tb[:400])
    # (the line's own entry; per-device Enquiries backup ids made by the mock in each context can be listed too)
    check('S8', B.locator('#sync-ban li', has_text='Engineering: budget amount').locator('button', has_text='Use yours').count() == 1, 'B can put its value back')
    go(C, Z)
    check('S8', 'Yours: $13,000' in ban(C) and 'Theirs: $12,000' in ban(C), '3 people: C sees its value and the team value', ban(C)[:300])
    click_ban(C, 'Use theirs')
    check('S8', (item(C, 'i08') or {}).get('amt') == 12000 and not ev(C, 'window.__co.isDirty()'), 'C: Use theirs takes the team value; nothing left unsaved')
    errs += A.errs + B.errs + C.errs
    for c in (cA, cB, cC): c.close()

    # ---------------- S9: a deleted line / budget comes back ----------------
    print('== S9')
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    edit(A, "I('i05').note='A was here';")
    edit(B, "v.items=v.items.filter(i=>i.id!=='i05');")
    Y = save(B, 's9-y.html'); go(A, Y)
    check('S9', (item(A, 'i05') or {}).get('note') == 'A was here', 'line: A\'s changed line is back on A\'s page')
    t = ban(A)
    check('S9', 'someone else deleted this' in t and A.locator('#sync-ban button', has_text='Remove it again').count() == 1 and A.locator('#sync-ban button', has_text='Keep it').count() == 1,
          'line: A is asked: Keep it / Remove it again', t[:400])
    click_ban(A, 'Remove it again')
    check('S9', item(A, 'i05') is None and not ev(A, 'window.__co.isDirty()'), 'line: Remove it again drops it (and A\'s change)')
    errs += A.errs + B.errs
    cA.close(); cB.close()
    # the whole budget: B deletes it (the Maple project switches to a typed cost), A had added a line
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    edit(A, "v.items.push({id:'s9-new',cat:v.items[0].cat,name:'A added',amt:500,act:0,note:'',pays:[],invs:[]});")
    B.evaluate("window.__sync.edit(s=>{const p=s.projects.find(x=>x.id==='maple');p.build=123456;p.budget.use=false;s.budgets=s.budgets.filter(x=>x.id!=='b-demo');s.curBudget=null;})")
    Y = save(B, 's9-y2.html'); go(A, Y)
    pj = ev(A, "window.__co.store().projects.find(x=>x.id==='maple').budget", default={})
    check('S9', ev(A, "window.__co.store().budgets.some(b=>b.id==='b-demo')") and (pj or {}).get('use') is True,
          'budget: back on A\'s page and Maple uses it again (drives the project cost)', pj)
    check('S9', 'Keep it' in ban(A) and 'uses it again' in ban(A), 'budget: A is asked, and told the project uses it again', ban(A)[:400])
    Z = save(A, 's9-z.html'); go(B, Z)
    check('S9', 'you deleted it, and someone who had changed it put it back' in ban(B), 'B is told the budget came back', ban(B)[:300])
    errs += A.errs + B.errs
    cA.close(); cB.close()

    # ---------------- S10: the same invoice / payment twice ----------------
    print('== S10')
    c = ctx(); pg = page(c)
    pg.evaluate("openInBudget('b-demo','i08')") if ev(pg, "typeof openInBudget") == 'function' else None
    pg.wait_for_timeout(300)
    opened = ev(pg, "(()=>{try{openPay('i08');return !document.getElementById('pmodal').hidden}catch(e){return String(e)}})()")
    if opened is True:
        pg.locator('#pbody [data-act="p-showinv"]').click(); pg.wait_for_timeout(200)
        pg.fill('#in-vendor', 'Acme Lumber'); pg.fill('#in-no', '100'); pg.fill('#in-amt', '1000')
        pg.locator('#pbody [data-act="p-invadd"]').click(); pg.wait_for_timeout(500)
    tt = ' | '.join(ev(pg, "[...document.querySelectorAll('#toasts .toast')].map(x=>x.innerText)", default=[]))
    check('S10', 'already on this line' in tt, 'on entry: "Acme Lumber #100 is already on this line"', (opened, tt[:300]))
    errs += pg.errs; c.close()
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    for pg, s in ((A, 'a'), (B, 'b')):
        edit(pg, ADDINV + "I('i08').pays.push({id:'s10-p'+a.s,date:'2026-12-02',method:'Cheque',amt:500,ref:'',inv:'iv-s10'});",
             {'item': 'i08', 'id': 's10-' + s, 'vendor': 'Fresh Paper', 'no': '77', 'amt': 640, 's': s})
    Y = save(B, 's10-y.html'); go(A, Y); t = ban(A)
    check('S10', 'Fresh Paper #77' in t and 'twice' in t, 'after the merge: the same invoice twice is flagged', t[:500])
    check('S10', '$1,500.00 paid on Acme Lumber #100 for $1,000.00' in t, 'after the merge: paid over the invoice is flagged', t[:500])
    click_ban(A, 'Delete my copy'); click_ban(A, 'Remove my payment')
    it8 = item(A, 'i08') or {}
    check('S10', [x['id'] for x in it8.get('invs', [])].count('s10-a') == 0 and 's10-pa' not in [x['id'] for x in it8.get('pays', [])] and abs(it8.get('act', 0) - 1640) < 0.005,
          'Delete my copy / Remove my payment: one of each left, Invoiced recalculated', (it8.get('act'), [x['id'] for x in it8.get('invs', [])]))
    errs += A.errs + B.errs
    cA.close(); cB.close()

    # ---------------- S11: lists without ids ----------------
    print('== S11')
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    def s11(pg, who):
        pg.evaluate("""w=>window.__sync.edit(s=>{const iv=s.billing.invoices[0];iv.hist=iv.hist||[];iv.hist.push({t:w==='A'?'reminder':'receipt',at:'2026-12-02T1'+(w==='A'?'0':'1')+':00:00.000Z',to:'x@example.com',subject:w});
          const e=s.enquiries[0];e.statusHistory=e.statusHistory||[];e.statusHistory.push(w==='A'?{at:'2026-12-02T10:00:00.000Z',kind:'assign',from:'',to:'t1',by:'A'}:{at:'2026-12-02T10:01:00.000Z',from:'new',to:'contacted',by:'B'});
          if(w==='B')e.status='contacted';
          const p=s.projects.find(x=>x.id==='maple');p.investors.push({name:'Investor '+w,amount:w==='A'?1000:2000});
          const d=p.cp&&p.cp.draws;if(d&&d.length>=2){if(w==='A')d[0].v=0.25;else d[1].v=0.5;}})""", who)
    s11(A, 'A'); s11(B, 'B')
    Y = save(B, 's11-y.html'); go(A, Y)
    st = A.evaluate('window.__co.store()')
    h = st['billing']['invoices'][0].get('hist', [])
    check('S11', sorted(x.get('subject') for x in h if x.get('subject') in ('A', 'B')) == ['A', 'B'], 'send history: both entries kept', [x.get('subject') for x in h])
    sh = st['enquiries'][0].get('statusHistory', [])
    check('S11', len(sh) == 2 and st['enquiries'][0]['status'] == 'contacted', 'enquiry status history: both kept (assign + status change)', sh)
    inv = [x['name'] for x in next(p for p in st['projects'] if p['id'] == 'maple')['investors']]
    check('S11', 'Investor A' in inv and 'Investor B' in inv and len(inv) == 4, 'investors: both new ones kept', inv)
    d = (next(p for p in st['projects'] if p['id'] == 'maple').get('cp') or {}).get('draws') or []
    check('S11', len(d) >= 2 and d[0]['v'] == 0.25 and d[1]['v'] == 0.5, 'draws: both edits kept', d)
    check('S11', all('id' not in x for x in h) and all('id' not in x for x in sh), 'saved shape unchanged (no ids added)')
    errs += A.errs + B.errs
    cA.close(); cB.close()

    # ---------------- S12: the same line added by two people ----------------
    print('== S12')
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    edit(A, "v.items.push({id:'s12-a',cat:'Framing',name:'Framing labour',amt:900,act:0,note:'',pays:[]});")
    edit(B, "v.items.push({id:'s12-b',cat:'Framing',name:'Framing labour',amt:1000,act:0,note:'',pays:[]});")
    Y = save(B, 's12-y.html'); go(A, Y); t = ban(A)
    check('S12', '2 lines called “Framing labour”' in t, 'after the merge: two lines with the same name are flagged', t[:500])
    click_ban(A, 'Remove my line')
    check('S12', item(A, 's12-a') is None and item(A, 's12-b') is not None, 'Remove my line: one line left (theirs)')
    errs += A.errs + B.errs
    cA.close(); cB.close()

    # ---------------- S15: two tabs, same field, same moment ----------------
    print('== S15')
    c = ctx(); A = page(c); B = page(c)
    same = 0
    for k in range(4):
        at = A.evaluate('Date.now()') + 400
        js = "([v,at])=>{setTimeout(()=>window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[9].amt=v;}),Math.max(0,at-Date.now()));}"
        A.evaluate(js, [1000 + k, at]); B.evaluate(js, [2000 + k, at])
        A.wait_for_timeout(1200)
        va, vb = ev(A, CUR + '.items[9].amt'), ev(B, CUR + '.items[9].amt')
        same += 1 if va == vb else 0
    check('S15', same == 4, 'both tabs show the same number after crossing changes (%d of 4)' % same)
    errs += A.errs + B.errs
    c.close()

    # ---------------- O6: the same Gmail conversation saved twice ----------------
    print('== O6')
    cA, cB = ctx(), ctx()
    A, B = page(cA), page(cB)
    def gm(pg, rid, msgs, by, at):
        pg.evaluate("""a=>window.__sync.edit(s=>{const ss=s.salesSettings;ss.gmailEnquiries=ss.gmailEnquiries||[];ss.gmail=Object.assign(ss.gmail||{},{resetV:2,recheckV:3});
          ss.gmailEnquiries.push({id:a.rid,source:'gmail',threadId:'th-1',threadIds:['th-1'],createdAt:'2026-12-02T08:00:00.000Z',name:'Sam Example',email:'sam@example.com',
            messages:a.msgs.map(m=>({id:m,at:'2026-12-02T0'+m.slice(-1)+':00:00.000Z',subject:'Build',body:'hi'})),notes:[],emails:[],statusHistory:[]});
          ss.morning={lastRun:'2026-12-02',by:a.by,at:a.at,state:'running'};})""", {'rid': rid, 'msgs': msgs, 'by': by, 'at': at})
    # A is still typing in a field, so A's automatic enquiry save waits (and never goes before the reload)
    A.evaluate("()=>{const i=document.createElement('input');i.id='o6f';document.body.prepend(i);}"); A.click('#o6f'); A.keyboard.type('x')
    gm(A, 'gme-a', ['m1'], 'dev-a', '2026-12-02T08:00:05.000Z')
    gm(B, 'gme-b', ['m1', 'm2'], 'dev-b', '2026-12-02T08:00:01.000Z')
    Y = save(B, 'o6-y.html'); go(A, Y)
    G = ev(A, "window.__co.store().salesSettings.gmailEnquiries", default=[]) or []
    th = [g for g in G if 'th-1' in (g.get('threadIds') or [g.get('threadId')])]
    check('O6', len(th) == 1, 'one record for the Gmail conversation', [g.get('id') for g in G])
    check('O6', th and sorted(m['id'] for m in th[0].get('messages', [])) == ['m1', 'm2'], 'with every email once', th and [m['id'] for m in th[0].get('messages', [])])
    check('O6', (ev(A, "window.__co.store().salesSettings.morning", default={}) or {}).get('by') == 'dev-b', 'the morning marker: the run that started first is kept')
    errs += A.errs + B.errs
    cA.close(); cB.close()

    # ---------------- UI: the banner at four widths, light and dark ----------------
    print('== UI')
    Y8 = os.path.join(TMP, 's8-y.html')
    for w in (375, 390, 768, 1300):
        for sc in ('light', 'dark'):
            c = ctx(w, scheme=sc); pg = page(c)
            edit(pg, "I('i08').amt=1234567.89;I('i08').invs.push({id:'ui-dup',vendor:'Fresh Paper',no:'77',date:'2026-12-01',kind:'Material',amt:640,note:''});")
            go(pg, Y8)
            m = pg.evaluate("""(()=>{const e=document.getElementById('sync-ban');if(!e||e.hidden)return null;const bs=[...e.querySelectorAll('button,summary')].map(b=>b.getBoundingClientRect());
              const money=[...e.querySelectorAll('.sync-yt b')].filter(b=>b.scrollWidth>b.clientWidth+1||b.getBoundingClientRect().right>innerWidth+1).length;
              return {sx:document.documentElement.scrollWidth-innerWidth,minh:bs.length?Math.min(...bs.map(r=>r.height)):0,out:bs.filter(r=>r.right>innerWidth+1).length,money,
                yt:e.querySelectorAll('.sync-yt').length}})()""")
            check('UI', m and m['sx'] <= 0 and m['minh'] >= 44 and m['out'] == 0 and m['money'] == 0 and m['yt'] >= 1,
                  '%d %s: banner fits, buttons >= 44 px, money not cut off' % (w, sc), m)
            pg.screenshot(path=os.path.join(TMP, 'ban-%d-%s.png' % (w, sc)), clip={'x': 0, 'y': 0, 'width': w, 'height': 700})
            errs += pg.errs; c.close()
    check('ALL', not errs, 'no page errors', errs[:3])
    br.close()
print('fix_merge: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
