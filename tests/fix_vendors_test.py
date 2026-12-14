"""Bug log batch "vendors" (V1-V8): Bills to pay and Trades & suppliers.
One section per bug id. Seeds its own made-up vendors on the sample store's budget (b-demo) plus a second made-up budget.
usage: python3 tests/fix_vendors_test.py [app.html]
(run it against the unfixed app to see the checks fail: python3 tests/fix_vendors_test.py /path/to/old/index.html)"""
import os, re, sys, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
from playwright.sync_api import sync_playwright
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
# record what "Download list (CSV)" saves
SAVES = r"""window.__saves=[];(function(){const u=window.claude.use;window.claude.use=n=>n==='downloads'?Promise.resolve({save:async o=>{window.__saves.push({filename:o.filename,text:new TextDecoder().decode(o.data)});}}):u(n);})();"""
ok = 0; bad = []
def ck(c, n, d=''):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n, d)
money = lambda s: float(re.sub(r'[^\d.\-−]', '', s or '').replace('−', '-') or 0)

# made-up data: lines are [id, name, typed act or None (= sum of invoices), invoices, payments]
SEED = r"""(spec)=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-demo'),v=b.versions[b.versions.length-1];
  const mk=L=>L.map(([id,name,act,invs,pays])=>({id,cat:v.items[0].cat,name,amt:0,note:'',act:act==null?invs.reduce((t,x)=>t+x.amt,0):act,
    invs:invs.map(x=>Object.assign({no:'',date:'2026-11-01',kind:'Trade',note:''},x)),pays:pays.map(p=>Object.assign({date:'2026-11-05',method:'Cheque',ref:''},p))}));
  v.items=mk(spec.a);s.budgets=s.budgets.filter(x=>x.id==='b-demo');
  if(spec.b){const b2=structuredClone(b);b2.id='b-vt2';b2.name='Test budget B';delete b2.sheetId;const v2=b2.versions[b2.versions.length-1];v2.id='vt2-v';v2.items=mk(spec.b);b2.versions=[v2];s.budgets.push(b2);}
  s.vendorAlias={};s.vendors=[];s.coPays=[];persist();}"""
def go(pg, h):
    pg.evaluate("h=>{location.hash=h}", '#home' if h != '#home' else '#budget'); pg.wait_for_timeout(250)
    pg.evaluate("h=>{location.hash=h}", h); pg.wait_for_timeout(450)
def tile(pg, view, label):
    return pg.evaluate("""([v,l])=>{const t=[...document.querySelectorAll(v+' .tile')].find(x=>{const b=x.querySelector('.lbl');return b&&b.textContent.trim()===l;});
      return t?{v:t.querySelector('.v').textContent,sub:[...t.querySelectorAll('.upsub,.sub')].map(x=>x.textContent).join(' | ')}:null}""", [view, label])
def line(pg, bid, iid):
    return pg.evaluate("([b,i])=>JSON.parse(JSON.stringify(window.__co.store().budgets.find(x=>x.id===b).versions.slice(-1)[0].items.find(x=>x.id===i)))", [bid, iid])

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=1300, dark=False, h=900, hash='#payables'):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.add_init_script(SAVES); pg.goto('file://' + APP + hash); pg.wait_for_timeout(900)
        if dark: pg.evaluate("document.documentElement.dataset.theme='dark'")
        return pg
    def section(name, fn):
        print('--', name)
        try: fn()
        except Exception as e:
            traceback.print_exc(limit=2); ck(False, name + ': ran to the end', str(e)[:200])

    # ---------------- V1: renaming a vendor keeps its payment matched by note ----------------
    def v1():
        pg = page()
        pg.evaluate(SEED, {'a': [['vt-l1', 'Plumbing', None, [{'id': 'vt-i1', 'vendor': 'Smith Plumbing', 'no': 'SP-1', 'amt': 5000}],
                                  [{'id': 'vt-p1', 'amt': 5000, 'inv': None, 'note': 'Smith Plumbing cheque 101'}]]]})
        go(pg, '#payables')
        t0 = tile(pg, '#v-payables', 'We owe vendors')
        ck(t0 and money(t0['v']) == 0, 'V1 before the rename: we owe $0', t0)
        pg.evaluate("()=>{venApplyRename(['Smith Plumbing'],'Smith Plumbing & Heating Ltd');persist();}")
        go(pg, '#payables')
        t1 = tile(pg, '#v-payables', 'We owe vendors')
        ck(t1 and money(t1['v']) == 0, 'V1 after renaming to "Smith Plumbing & Heating Ltd": still $0 owed', t1)
        ck(not pg.query_selector('#v-payables .pay-unattr'), 'V1 the payment is not under "Payments not matched to a vendor"')
        M = pg.evaluate("()=>{const M=payModel();return M.loose.map(r=>({k:r.key,g:r.guess}))}")
        ck(M == [{'k': 'Smith Plumbing & Heating Ltd', 'g': True}], 'V1 the payment is found for the renamed vendor (by its note)', M)
        S = pg.evaluate("()=>payStatements().map(r=>({v:r.vendor,st:r.st}))")
        ck(S == [{'v': 'Smith Plumbing & Heating Ltd', 'st': 'ok'}], 'V1 statement check still matches it', S)
        ck(line(pg, 'b-demo', 'vt-l1')['pays'][0].get('note') == 'Smith Plumbing cheque 101', 'V1 the payment itself is not changed')
        # merge works the same way
        pg.evaluate(SEED, {'a': [['vt-l1', 'Plumbing', None, [{'id': 'vt-i1', 'vendor': 'Smith Plumbing', 'amt': 5000}, {'id': 'vt-i2', 'vendor': 'Smith Plumbing & Heating', 'amt': 100}],
                                  [{'id': 'vt-p1', 'amt': 5000, 'inv': None, 'note': 'Smith Plumbing cheque 101'}]]]})
        pg.evaluate("()=>{venApplyRename(['Smith Plumbing','Smith Plumbing & Heating'],'Smith Plumbing & Heating');persist();}")
        go(pg, '#payables')
        t2 = tile(pg, '#v-payables', 'We owe vendors')
        ck(t2 and money(t2['v']) == 100 and not pg.query_selector('#v-payables .pay-unattr'), 'V1 after a merge the payment stays with the kept vendor', t2)
        pg.close()

    # ---------------- V2: Pay more than owed with a typed row amount ----------------
    def v2():
        pg = page()
        pg.evaluate(SEED, {'a': [['vt-l2', 'Drywall', None, [{'id': 'vt-i3', 'vendor': 'Acme Drywall', 'no': 'AD-7', 'amt': 1000}], []]]})
        go(pg, '#payables')
        pg.click('#v-payables [data-act="pay-rec"][data-k="Acme Drywall"]'); pg.wait_for_timeout(300)
        pg.fill('#cobody [data-pf="amt"][data-i="0"]', '1200'); pg.wait_for_timeout(100)
        pg.check('#pay-over'); pg.wait_for_timeout(150)
        sm = pg.text_content('#pay-sum')
        ck('$200.00 as a payment not matched' in sm and 'Writes 1 payment ($1,000.00)' in sm, 'V2 the dialog says $1,000 on the invoice and $200 not matched', sm)
        pg.click('#pay-dsave'); pg.wait_for_timeout(300)
        P = line(pg, 'b-demo', 'vt-l2')['pays']
        tied = [x for x in P if x.get('inv') == 'vt-i3']; loose = [x for x in P if not x.get('inv')]
        ck(len(tied) == 1 and tied[0]['amt'] == 1000, 'V2 the invoice gets $1,000 (not $1,200)', P)
        ck(len(loose) == 1 and loose[0]['amt'] == 200 and loose[0].get('vendor') == 'Acme Drywall', 'V2 the extra $200 is a payment not matched to an invoice', P)
        ck(round(sum(x['amt'] for x in P), 2) == 1200, 'V2 $1,200 paid in all')
        pg.close()

    # ---------------- V3 + V4: We owe vendors / Unpaid invoices are not netted ----------------
    SEED34 = {'a': [['vt-l3', 'Framing', None, [{'id': 'vt-i4', 'vendor': 'Alpha Framing', 'no': 'AF-1', 'amt': 3000}], []],
                    ['vt-l4', 'Typed only', 8000, [], []]],
              'b': [['vt-l5', 'Electrical', None, [{'id': 'vt-i5', 'vendor': 'Beta Electric', 'no': 'BE-1', 'amt': 1000}], [{'id': 'vt-p5', 'amt': 1500, 'inv': 'vt-i5'}]]]}
    def v3():
        pg = page()
        pg.evaluate(SEED, SEED34)
        go(pg, '#payables')
        t = tile(pg, '#v-payables', 'We owe vendors')
        ck(t and money(t['v']) == 3000, 'V3 We owe vendors = $3,000 (the invoices listed), not $10,500', t)
        ck(t and 'Not included: $8,000 typed as an actual cost with no invoice' in t['sub'], 'V3 the typed $8,000 is shown as its own line', t)
        ck(t and 'Not taken off: 1 vendor paid too much, $500' in t['sub'], 'V3 the $500 overpayment is shown as its own line', t)
        lt = pg.text_content('#v-payables .pay-lt')
        ck(money(lt.split(':')[1]) == 3000, 'V3 Listed below = We owe vendors', lt)
        strip = pg.evaluate("(document.querySelector('#bnav-owe-v')||{}).textContent")
        ck(strip is not None and money(strip) == 3000, 'V3 the Bills and invoices strip says the same', strip)
        # filtered to the other budget: Beta is overpaid there, nothing owed, the $3,000 elsewhere is not reduced
        pg.select_option('#pay-bud', 'b-vt2'); pg.wait_for_timeout(250)
        t = tile(pg, '#v-payables', 'We owe vendors')
        ck(t and money(t['v']) == 0, 'V3 budget B alone: $0 owed (overpayment not shown as a minus)', t)
        go(pg, '#home')
        h = tile(pg, '#v-home', 'We owe vendors')
        ck(h and money(h['v']) == 3000 and 'typed as an actual cost' in h['sub'], 'V3 Home says $3,000 with the typed cost beside it', h)
        pg.close()
    def v4():
        pg = page(hash='#vendors')
        pg.evaluate(SEED, SEED34)
        go(pg, '#vendors')
        t = tile(pg, '#v-vendors', 'Unpaid invoices')
        ck(t and money(t['v']) == 3000, 'V4 Unpaid invoices = $3,000 (A owes $3,000), not $2,500 or $10,500', t)
        ck(t and 'Not taken off: 1 vendor overpaid on invoices, $500' in t['sub'], 'V4 the overpaid vendor is its own line', t)
        pg.close()
    def layout():
        for w in (375, 390, 768, 1300):
            for dark in (False, True):
                pg = page(w=w, dark=dark)
                pg.evaluate(SEED, SEED34)
                for v in ('#payables', '#vendors', '#home'):
                    go(pg, v)
                    if dark: pg.evaluate("document.documentElement.dataset.theme='dark'")
                    r = pg.evaluate("""v=>{const el=document.querySelector('#v-'+v.slice(1));const cut=[...el.querySelectorAll('.tile .v')].filter(x=>x.scrollWidth>x.clientWidth+1).map(x=>x.textContent);
                      return {hs:document.documentElement.scrollWidth>innerWidth+1,cut}}""", v)
                    ck(not r['hs'] and not r['cut'], 'V3/V4 %s %d %s: no horizontal scroll, no cut money' % (v, w, 'dark' if dark else 'light'), r)
                pg.close()

    # ---------------- V5: CSV cells that start with = + - @ ----------------
    def v5():
        pg = page()
        pg.evaluate(SEED, {'a': [['vt-l6', '@Line', None, [{'id': 'vt-i6', 'vendor': '=HYPERLINK("http://example.com","x")', 'no': '+INV-1', 'amt': 900}],
                                  [{'id': 'vt-p6', 'amt': 100, 'inv': None, 'vendor': '-Minus Co', 'ref': '=1+1'}]],
                                 ['vt-l7', 'Trim', None, [{'id': 'vt-i7', 'vendor': '-Minus Co', 'amt': 50}], []]]})
        go(pg, '#payables')
        pg.click('#v-payables [data-act="pay-csv"]'); pg.wait_for_timeout(400)
        s = pg.evaluate("window.__saves.length?window.__saves[window.__saves.length-1].text:''")
        cells = [c for row in s.replace('﻿', '').split('\r\n') for c in re.findall(r'"(?:[^"]|"")*"|[^,]+|(?<=,)(?=,|$)', row)]
        cells = [c[1:-1].replace('""', '"') if c.startswith('"') else c for c in cells]
        risky = [c for c in cells if c and c[0] in '=+-@' and not re.match(r'^-?\d+(\.\d+)?$', c)]
        ck(s and not risky, 'V5 no CSV cell starts with = + - @ (apart from plain numbers)', risky)
        ck("'=HYPERLINK" in s and "'+INV-1" in s and "'@Line" in s and "'-Minus Co" in s, 'V5 those cells start with an apostrophe instead', s[:400])
        ck('-100.00' in s, 'V5 negative numbers stay plain numbers')
        pg.close()

    # ---------------- V6: the "Showing" label after the Vendors project filter ----------------
    def v6():
        # the app opened straight on Trades and suppliers (e.g. a reload there): no page change before the project is picked
        pg = page(hash='#vendors')
        pg.evaluate(SEED, SEED34); pg.evaluate("()=>renderVendors()"); pg.wait_for_timeout(250)
        pg.select_option('#ven-proj', 'b-vt2'); pg.wait_for_timeout(300)
        lb = lambda: pg.evaluate("document.querySelector('#cobar .cochip').textContent")
        ck(lb() == 'Test budget B · one project', 'V6 Vendors filtered: label names the project', lb())
        for h, nm in (('#billing', 'Client invoices'), ('#payables', 'Bills to pay'), ('#home', 'Home')):
            pg.evaluate("h=>{location.hash=h}", h); pg.wait_for_timeout(450)
            ck(lb() == 'Whole company · all projects', 'V6 %s says "Whole company · all projects"' % nm, lb())
        pg.evaluate("h=>{location.hash=h}", '#payables'); pg.wait_for_timeout(400)
        pg.select_option('#pay-bud', 'b-vt2'); pg.wait_for_timeout(250)
        ck(lb() == 'Test budget B', 'V6 Bills to pay filtered still names its budget', lb())
        pg.evaluate("h=>{location.hash=h}", '#billing'); pg.wait_for_timeout(400)
        ck(lb() == 'Whole company · all projects', 'V6 and Client invoices resets it', lb())
        pg.close()

    # ---------------- V7: one "Missing invoice" placeholder, two vendors on the line ----------------
    def v7():
        pg = page()
        pg.evaluate(SEED, {'a': [['vt-l8', 'Site work', None, [{'id': 'vt-i8', 'vendor': 'Alpha Framing', 'amt': 1000}, {'id': 'vt-i9', 'vendor': 'Beta Electric', 'amt': 1000},
                                                             {'id': 'vt-i10', 'vendor': 'Missing invoice', 'amt': 500}],
                                  [{'id': 'vt-p8', 'amt': 1500, 'inv': None, 'vendor': 'Alpha Framing'}, {'id': 'vt-p9', 'amt': 1300, 'inv': None, 'vendor': 'Beta Electric'}]]]})
        S = pg.evaluate("()=>payStatements().map(r=>({v:r.vendor,P:r.P,n:r.ph.length,cover:r.cover,unexpl:r.unexpl}))")
        ck(len(S) == 2 and round(sum(r['P'] for r in S), 2) == 500 and sum(r['n'] for r in S) == 1, 'V7 the $500 placeholder is counted once on the line, not once per vendor', S)
        a = [r for r in S if r['v'] == 'Alpha Framing']
        ck(a and a[0]['P'] == 500 and a[0]['cover'] == 500, 'V7 it goes to the vendor paid most over its invoices (Alpha, $500 over)', S)
        b = [r for r in S if r['v'] == 'Beta Electric']
        ck(b and b[0]['P'] == 0 and b[0]['unexpl'] == 300, 'V7 Beta: $300 over, no placeholder left for it', S)
        pg.close()

    # ---------------- V8: overpaying an invoice with no vendor ----------------
    def v8():
        pg = page()
        pg.evaluate(SEED, {'a': [['vt-l9', 'Misc', None, [{'id': 'vt-i11', 'vendor': '', 'amt': 1000}], []]]})
        go(pg, '#payables')
        pg.click('#v-payables [data-act="pay-rec"][data-k="(No vendor)"]'); pg.wait_for_timeout(300)
        pg.fill('#pay-p-amt', '1200'); pg.wait_for_timeout(100); pg.check('#pay-over'); pg.wait_for_timeout(150)
        pg.click('#pay-dsave'); pg.wait_for_timeout(300)
        P = line(pg, 'b-demo', 'vt-l9')['pays']; loose = [x for x in P if not x.get('inv')]
        ck(len(loose) == 1 and loose[0]['amt'] == 200 and not loose[0].get('vendor'), 'V8 the extra $200 has no vendor', P)
        names = pg.evaluate("()=>[...venData().V.keys()]")
        ck('(No vendor)' not in names, 'V8 no vendor called "(No vendor)" on Trades and suppliers', names)
        pg.close()

    for n, f in [('V1', v1), ('V2', v2), ('V3', v3), ('V4', v4), ('V3/V4 layout', layout), ('V5', v5), ('V6', v6), ('V7', v7), ('V8', v8)]:
        section(n, f)
    ck(not errs, 'no page errors', errs[:3])
    br.close()
print('fix_vendors_test: %d passed, %d failed' % (ok, len(bad)))
print('%d / %d' % (ok, ok + len(bad)))
sys.exit(1 if bad else 0)
