"""Redesign batch "refund" (R1-R6): the Invoices and payments window of one budget line, phone first.
One section per item id. usage: python3 tests/redesign_refund_test.py [app.html]
R1 line header (status pill, Budget · Invoiced · Paid on phones) · R2 activity list · R3 Money in / out form
R4 refund expected (not received yet) · R5 overpaid line prompt (Vendor refunds it / Keep as credit)
R6 the 6 scenarios end to end: totals on the line, in the category and the budget, reload, team save, two people at once.
Made-up names; real-world magnitudes (7 categories, 14 lines, amounts to $355,153.30, one line overpaid by $1,423.80)."""
import os, sys, re, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
from playwright.sync_api import sync_playwright
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
SHOTS = os.path.join(paths.OUT, 'redesign_refund'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n, d=''):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n, str(d)[:600])

SEED = r"""(()=>{const s=window.__co.store();if(s.budgets.some(b=>b.id==='b-rf'))return;let n=0;const id=p=>p+(++n);
const I=(vendor,no,date,amt,kind)=>({id:id('ri'),vendor,no,date,kind:kind||'Trade',amt,note:''});
const P=(inv,date,amt,method,ref)=>({id:id('rp'),date,method:method||'Cheque',amt,ref:ref||'',inv:inv?inv.id:null});
const L=(cat,name,amt,invs,pays)=>({id:id('rl'),cat,name,amt,act:Math.round(invs.reduce((t,x)=>t+x.amt,0)*100)/100,invs,pays});
const C=['Site work','Structure','Envelope','Mechanical and electrical','Interior finishes','Kitchen and bath','Outside and landscaping'];
const items=[];
{const a=I('Granite Excavating','GE-118','2026-05-02',41250.00);items.push(L(C[0],'Excavation',45000,[a],[P(a,'2026-05-20',41250.00,'E-transfer')]));}
items.push(L(C[0],'Survey',3200,[],[]));
{const a=I('Northline Framing','NF-2207','2026-06-10',48200.00);items.push(L(C[1],'Framing',52000,[a],[]));}
{const a=I('Truss Works Ltd.','TW-55','2026-06-01',29875.60,'Material');items.push(L(C[1],'Lumber and trusses',31000,[a],[P(a,'2026-06-15',29875.60,'Cheque','CHQ-1201')]));}
{const a=I('Clearview Windows','CW-9001','2026-07-03',32500.00,'Material');items.push(L(C[2],'Windows and doors',34000,[a],[]));}
{const a=I('Summit Roofing','SR-77','2026-07-10',18900.00);items.push(L(C[2],'Roofing',19500,[a],[P(a,'2026-07-30',18900.00,'Visa')]));}
{const a=I('Lumen Supply','LS-2214','2026-10-21',2176.20,'Material'),b=I('Bright Home Lighting','7781','2026-09-22',8214.25),c=I('Bright Home Lighting','7790','2026-10-02',13050.00);
 items.push(L(C[3],'Lighting',19500,[a,b,c],[P(b,'2026-09-30',8214.25,'Cheque'),P(c,'2026-10-12',13050.00,'E-transfer'),P(null,'2026-10-28',3600.00,'E-transfer','Lumen Supply deposit')]));}
{const a=I('Flowright Plumbing','FP-31','2026-08-04',5000.00);items.push(L(C[5],'Plumbing fixtures',6500,[a],[P(a,'2026-08-10',6000.00,'Cheque','CHQ-1250')]));}
{const a=I('Volt Electric','VE-400','2026-08-20',27078.14);items.push(L(C[3],'Electrician',38000,[a],[]));}
{const a=I('Smooth Walls Inc.','SW-12','2026-09-01',12000.00);items.push(L(C[4],'Drywall',14000,[a],[P(a,'2026-09-15',13000.00,'Cheque','CHQ-1290')]));}
items.push(L(C[4],'Paint',18000,[],[]));
{const a=I('Oak and Ash Cabinets','OA-1','2026-09-10',355153.30);items.push(L(C[5],'Kitchen cabinets and millwork for the whole house, including the butler pantry',355153.30,[a],[P(a,'2026-09-20',200000.00,'E-transfer')]));}
{const a=I('Home Appliance Depot','HAD-5','2026-10-01',9000.00,'Material');items.push(L(C[5],'Appliances',9500,[a],[P(a,'2026-10-03',9800.00,'Visa')]));}
items.push(L(C[6],'Landscaping',22000,[],[]));
s.budgets.push({id:'b-rf',name:'Maple Ridge test house',versions:[{id:'rfv1',label:'v1',date:'2026-05-01',cats:C,items}]});s.curBudget='b-rf';window.__co2.persist();})()"""

def money(x):
    s = '{:,.2f}'.format(abs(x)); return ('-' if x < -0.004 else '') + '$' + s
def money0(x):
    s = '{:,.0f}'.format(abs(x)); return ('-' if x < -0.004 else '') + '$' + s
R2 = lambda x: round(x + 0.0, 2)

ST = "window.__co.store()"
BUD = "(()=>{const s=window.__co.store();return s.budgets.find(b=>b.id==='b-rf');})()"
LINE = "n=>{const b=%s,v=b.versions[b.versions.length-1],i=v.items.find(x=>x.name===n);return JSON.parse(JSON.stringify(i))}" % BUD
# sums straight from the store (the app's own definitions: invoiced = it.act, paid = sum of payments)
SUMS = """()=>{const b=%s,v=b.versions[b.versions.length-1],r=x=>Math.round(x*100)/100,C={};let I=0,P=0;
  v.items.forEach(i=>{const a=+i.act||0,p=(i.pays||[]).reduce((t,x)=>t+(+x.amt||0),0);I+=a;P+=p;const c=C[i.cat]=C[i.cat]||{inv:0,paid:0,owed:0,over:0};c.inv+=a;c.paid+=p;if(a-p>0.005)c.owed+=a-p;else if(p-a>0.005)c.over+=p-a;});
  Object.values(C).forEach(c=>{for(const k in c)c[k]=r(c[k]);});return {inv:r(I),paid:r(P),cats:C};}""" % BUD

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=390, dark=False, h=900, path=None, ctx=None):
        pg = (ctx or br).new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light') if not ctx else ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        if not ctx: pg.add_init_script(INIT)
        if dark: pg.add_init_script("localStorage.setItem('ec-theme','dark');")
        pg.goto('file://' + (path or APP) + '#budget'); pg.wait_for_timeout(900)
        return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=250: pg.wait_for_timeout(t)
    def rr(pg): E(pg, "location.hash='#home'"); W(pg, 300); E(pg, "location.hash='#budget'"); W(pg, 500)
    def seed(pg): E(pg, SEED); rr(pg)
    def openLine(pg, name):
        E(pg, "n=>{const b=%s,v=b.versions[b.versions.length-1];openPay(v.items.find(i=>i.name===n).id)}" % BUD, name); W(pg, 350)
    def closeWin(pg):
        E(pg, "()=>{const b=document.querySelector('#pbody [data-act=\"p-close\"]');if(b)b.click();}"); W(pg, 250)
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg, 200)
    line = lambda pg, n: E(pg, LINE, n)
    sums = lambda pg: E(pg, SUMS)
    paid = lambda it: R2(sum(x['amt'] for x in it.get('pays') or []))
    txt = lambda pg, sel: E(pg, "s=>{const x=document.querySelector(s);return x?x.innerText.replace(/\\s+/g,' ').trim():null}", sel)
    def rowsOf(pg): return E(pg, "[...document.querySelectorAll('#pbody .mio-row')].map(r=>({t:(r.querySelector('.mio-tag')||{}).textContent,who:r.querySelector('.mio-who').innerText,sub:r.querySelector('.mio-sub').innerText,amt:r.querySelector('.mio-am').innerText.replace(/\\s+/g,' '),k:(r.querySelector('[data-k]')||{dataset:{}}).dataset.k||''}))")
    def mode(pg, m): pg.click('#pbody [data-act="mio-mode"][data-m="%s"]' % m); W(pg, 150)
    def save(pg): pg.click('#pbody .mio-form [data-act="p-add"]'); W(pg, 350)
    def section(name, fn):
        print('--', name)
        try: fn()
        except Exception as e:
            traceback.print_exc(limit=2); ck(False, name + ': ran to the end', str(e)[:300])
    def budget_checks(pg, tag, exp):
        """exp: {'cats': {name: (inv, paid)}, 'inv': x, 'paid': y} checked in the store and on the Budget page"""
        S = sums(pg)
        for c, (iv, pd) in exp['cats'].items():
            got = S['cats'].get(c, {})
            ck(abs(got.get('inv', -1) - iv) < 0.005 and abs(got.get('paid', -1) - pd) < 0.005, '%s: category %s invoiced %s, paid %s' % (tag, c, money(iv), money(pd)), got)
        ck(abs(S['inv'] - exp['inv']) < 0.005 and abs(S['paid'] - exp['paid']) < 0.005, '%s: budget invoiced %s, paid %s' % (tag, money(exp['inv']), money(exp['paid'])), S)
        rr(pg); page_txt = E(pg, "document.querySelector('#v-budget').innerText.replace(/\\s+/g,' ')")
        for c, (iv, pd) in exp['cats'].items():
            ck((money(iv) in page_txt or money0(iv) in page_txt) and (money(pd) in page_txt or money0(pd) in page_txt), '%s: Budget page shows %s invoiced %s and paid %s' % (tag, c, money(iv), money(pd)))
        ck(money0(exp['inv']) in page_txt or money(exp['inv']) in page_txt, '%s: Budget page total invoiced %s' % (tag, money0(exp['inv'])))
        ck(money0(exp['paid']) in page_txt or money(exp['paid']) in page_txt, '%s: Budget page total paid %s' % (tag, money0(exp['paid'])))

    # starting figures of the made-up budget (independent of the app)
    BASE = {'Site work': (41250.00, 41250.00), 'Structure': (78075.60, 29875.60), 'Envelope': (51400.00, 18900.00),
            'Mechanical and electrical': (23440.45 + 27078.14, 24864.25), 'Interior finishes': (12000.00, 13000.00),
            'Kitchen and bath': (355153.30 + 5000 + 9000, 200000 + 6000 + 9800), 'Outside and landscaping': (0, 0)}
    BASE = {k: (R2(a), R2(b)) for k, (a, b) in BASE.items()}

    # ---------------- R1: line header ----------------
    def r1():
        pg = page(390); seed(pg); openLine(pg, 'Lighting')
        ck(txt(pg, '#pbody .mio-pill') == 'Overpaid $1,423.80', 'R1 status pill "Overpaid $1,423.80" under the name', txt(pg, '#pbody .mio-pill'))
        cols = E(pg, "[...document.querySelectorAll('#pbody .mio-cols > div')].map(d=>d.innerText.replace(/\\s+/g,' ').trim())")
        ck(cols == ['Budget $19,500.00', 'Invoiced $23,440.45', 'Paid $24,864.25'], 'R1 phone: Budget · Invoiced · Paid in 3 columns', cols)
        ck(E(pg, "getComputedStyle(document.querySelector('#pbody .mio-cols')).gridTemplateColumns.split(' ').length") == 3, 'R1 the three figures sit side by side')
        ck(E(pg, "!document.querySelector('#pbody > .tiles').offsetParent"), 'R1 phone: the big tiles give way to the compact header')
        closeWin(pg); openLine(pg, 'Electrician'); ck(txt(pg, '#pbody .mio-pill') == 'Owe $27,078.14', 'R1 pill "Owe $27,078.14"', txt(pg, '#pbody .mio-pill'))
        closeWin(pg); openLine(pg, 'Roofing'); ck(txt(pg, '#pbody .mio-pill') == 'Paid', 'R1 pill "Paid"', txt(pg, '#pbody .mio-pill'))
        closeWin(pg); openLine(pg, 'Survey'); ck(txt(pg, '#pbody .mio-pill') == 'Nothing invoiced yet', 'R1 pill for a line with nothing yet', txt(pg, '#pbody .mio-pill'))
        pg.close()
        pg = page(1300); seed(pg); openLine(pg, 'Lighting')
        ck(E(pg, "!!document.querySelector('#pbody > .tiles').offsetParent") and not E(pg, "!!document.querySelector('#pbody .mio-cols').offsetParent"), 'R1 wide screen: the Invoiced / Paid / Overpaid tiles stay')
        ck(txt(pg, '#pbody .mio-pill') == 'Overpaid $1,423.80', 'R1 wide screen: same pill')
        pg.close()

    # ---------------- R2: activity list ----------------
    def r2():
        pg = page(390); seed(pg); openLine(pg, 'Lighting')
        ck(E(pg, "!!document.querySelector('#pbody .mio-list')") and E(pg, "document.querySelector('#pbody [data-act=\"mio-view\"][data-v=\"act\"]').getAttribute('aria-pressed')") == 'true', 'R2 phone: Activity list is the default')
        R = rowsOf(pg)
        ck([r['t'] for r in R] == ['PAY', 'INV', 'PAY', 'INV', 'PAY', 'INV'], 'R2 newest first: deposit (28 Oct), LS-2214 (21 Oct), payment 12 Oct, invoice 2 Oct, ...', [(r['t'], r['sub']) for r in R])
        ck(R and R[1]['who'].endswith('Lumen Supply') and 'Invoice #LS-2214' in R[1]['sub'] and '21 Oct 2026' in R[1]['sub'] and R[1]['amt'] == '$2,176.20', 'R2 one row: tag, vendor, invoice no. + date, amount', R[1] if R else None)
        ck(R and 'E-transfer' in R[2]['sub'] and R[2]['amt'] == '$13,050.00', 'R2 payment row: date and method', R[2] if len(R) > 2 else None)
        # refunds and credit notes: minus and their own colour
        E(pg, """()=>{const {it}=payCtx();it.pays.push({id:'rx1',date:'2026-11-02',method:'Refund / credit',amt:-120,ref:'',inv:null,vendor:'Lumen Supply'});it.invs.push({id:'cx1',vendor:'Lumen Supply',no:'CN-4',date:'2026-11-01',kind:'Material',amt:-450,note:'returned fixtures'});syncAct(it);window.__mio.render();}""")
        R = rowsOf(pg)
        ck(R[0]['t'] == 'REF' and R[0]['amt'] == '-$120.00' and R[1]['t'] == 'CR' and R[1]['amt'] == '-$450.00' and 'returned fixtures' in R[1]['sub'], 'R2 refund and credit note show a minus, newest first', R[:2])
        col = E(pg, "['.mio-a-ref','.mio-a-cr','.mio-a-pay','.mio-a-inv'].map(s=>getComputedStyle(document.querySelector('#pbody '+s)).color)")
        ck(col[0] == col[1] and col[0] not in (col[2], col[3]), 'R2 refunds and credit notes have their own colour', col)
        # edit / delete / move stay reachable
        k = R[2]['k']; pg.click('#pbody [data-act="mio-tog"][data-k="%s"]' % k); W(pg)
        acts = E(pg, "k=>[...document.querySelector('#pbody [data-k=\"'+k+'\"]').closest('.mio-row').querySelectorAll('.mio-acts button')].map(b=>b.textContent)", k)
        ck('Edit' in acts and 'Move…' in acts, 'R2 tapping a row shows its actions (Edit, Move…)', acts)
        pg.click('#pbody .mio-row:has([data-k="%s"]) [data-act="%s"]' % (k, 'p-invedit' if k.startswith('i:') else 'p-payedit')); W(pg, 300)
        ck(E(pg, "!!document.querySelector('#pbody .mio-ed .ihead.edit, #pbody .mio-ed .pline.edit')"), 'R2 Edit opens the edit form inside the row')
        ck(E(pg, "!!document.querySelector('#pbody .mio-ed [data-act=\"p-del\"], #pbody .mio-ed [data-act=\"p-invdel\"]')"), 'R2 Delete is in the edit form')
        pg.click('#pbody .mio-ed [data-act="p-cancel"]'); W(pg)
        ck(not E(pg, "!!document.querySelector('#pbody .mio-ed')"), 'R2 Cancel closes the edit form')
        pg.click('#pbody [data-act="mio-view"][data-v="inv"]'); W(pg)
        ck(E(pg, "document.querySelectorAll('#pbody .pb-ic[data-pbi]').length") >= 4, 'R2 "By invoice" shows the invoice cards (all the old actions)')
        pg.click('#pbody [data-act="mio-view"][data-v="act"]'); W(pg)
        pg.close()
        # long list: latest few + Show N more (sample store line with 81 entries)
        pg = page(390); openLine_s = "n=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id===s.curBudget)||s.budgets[0],v=b.versions[b.versions.length-1];openPay(v.items.find(i=>i.name===n).id)}"
        E(pg, openLine_s, 'Landscaping'); W(pg, 400)
        n = E(pg, "document.querySelectorAll('#pbody .mio-row').length"); more = txt(pg, '#pbody .mio-more')
        tot = E(pg, "(()=>{const {it}=payCtx();return it.invs.length+it.pays.length})()")
        ck(n == 6 and more == 'Show %d more' % (tot - 6), 'R2 long list: latest 6 + "Show %d more"' % (tot - 6), (n, more))
        pg.click('#pbody .mio-more'); W(pg, 300)
        ck(E(pg, "document.querySelectorAll('#pbody .mio-row').length") == tot, 'R2 Show more lists them all')
        ck(E(pg, "!!document.querySelector('#pbody #pq')"), 'R2 long list has a search box')
        pg.fill('#pbody #pq', 'zzzz-no-such'); W(pg, 300)
        ck(E(pg, "document.querySelectorAll('#pbody .mio-row').length") == 0 and 'Nothing matches' in (txt(pg, '#pbody .mio-none') or ''), 'R2 search filters the rows')
        pg.close()

    # ---------------- R3: Money in / out ----------------
    def r3():
        pg = page(390); seed(pg); openLine(pg, 'Framing')
        sp = txt(pg, '#pbody .pbtns [data-act="p-showpay"]')
        ck(sp == '+ Money in / out', 'R3 "+ Add payment" is now "+ Money in / out"', sp)
        pg.click('#pbody [data-act="p-showpay"]'); W(pg, 300)
        rg = E(pg, "(()=>{const g=document.querySelector('#pbody .mio-form [role=radiogroup]');return g?[...g.querySelectorAll('[role=radio]')].map(b=>[b.textContent,b.getAttribute('aria-checked'),b.tagName,Math.round(b.getBoundingClientRect().height)]):null})()")
        ck(rg and [x[0] for x in rg] == ['We paid', 'Refund back', 'Credit note'] and all(x[2] == 'BUTTON' and x[3] >= 44 for x in rg) and rg[0][1] == 'true', 'R3 a real 3-way choice (radiogroup of buttons, >= 44 px), We paid first', rg)
        ck(not E(pg, "!!document.querySelector('#pn-refund')"), 'R3 the bare Refund tick box is gone')
        # keyboard: arrows move the choice
        pg.focus('#pbody .mio-mb[data-m="pay"]'); pg.keyboard.press('ArrowRight'); W(pg, 150)
        ck(E(pg, "document.querySelector('#pbody .mio-mb[data-m=\"ref\"]').getAttribute('aria-checked')") == 'true', 'R3 arrow keys move the choice')
        mode(pg, 'pay')
        # validation: a minus is refused, 0 is refused
        before = line(pg, 'Framing'); pg.fill('#pn-amt', '-500'); save(pg)
        ck(len(line(pg, 'Framing')['pays']) == len(before['pays']) and E(pg, "document.querySelector('#pn-amt').getAttribute('aria-invalid')") == 'true', 'R3 a minus amount is refused (enter it as a positive)', txt(pg, '#pn-amt-x'))
        pg.fill('#pn-amt', ''); save(pg)
        ck(len(line(pg, 'Framing')['pays']) == len(before['pays']), 'R3 an empty amount is refused')
        # preview
        pg.fill('#pn-amt', '20000'); W(pg, 150)
        pv = txt(pg, '#mio-prev')
        ck(pv and 'Paid $20,000.00' in pv and 'Owed $28,200.00' in pv and 'Overpaid $0.00' in pv, 'R3 live preview "After this: Paid · Owed · Overpaid"', pv)
        pg.close()
        # unsaved: typed text asks Save / Discard / Go back (the same question as elsewhere)
        pg = page(390); seed(pg); openLine(pg, 'Lighting'); pg.click('#pbody [data-act="p-showpay"]'); W(pg); mode(pg, 'ref')
        pg.fill('#mio-vendor', 'Somebody New'); pg.click('#pbody [data-act="p-close"]'); W(pg, 250)
        ck(E(pg, "!document.querySelector('#dmodal').hidden") and 'Discard' in (txt(pg, '#dmodal') or ''), 'R3 closing with typed text asks first (same popup as elsewhere)', txt(pg, '#dmodal'))
        pg.click('#d-keep'); W(pg)
        ck(E(pg, "!document.querySelector('#pmodal').hidden") and E(pg, "document.querySelector('#mio-vendor').value") == 'Somebody New', 'R3 Go back keeps the form and what was typed')
        # the form keeps what was typed when the window redraws
        E(pg, "window.__mio.render()"); W(pg)
        ck(E(pg, "document.querySelector('#mio-vendor').value") == 'Somebody New' and E(pg, "document.querySelector('.mio-mb[data-m=ref]').getAttribute('aria-checked')") == 'true', 'R3 a redraw keeps the choice and the typed vendor')
        pg.close()
        # New invoice form: Invoice / Credit note choice; the old fields still work
        pg = page(390); seed(pg); openLine(pg, 'Electrician'); pg.click('#pbody [data-act="p-showinv"]'); W(pg)
        ck(E(pg, "!!document.querySelector('#pbody .mio-ivk [data-m=cn]')") and not E(pg, "!!document.querySelector('#in-refund')"), 'R3 New invoice: the Refund tick is now an Invoice / Credit note choice')
        ck(all(E(pg, "id=>!!document.querySelector('#'+id)", i) for i in ['in-vendor', 'in-no', 'in-date', 'in-kind', 'in-amt', 'pw-now']), 'R3 New invoice keeps Vendor, Invoice no., Date, Type, Amount, Paid now')
        pg.click('#pbody .mio-ivk [data-m="cn"]'); W(pg, 150)
        ck(txt(pg, '#pbody [data-act="p-invadd"]') == 'Add credit note', 'R3 the button says Add credit note', txt(pg, '#pbody [data-act="p-invadd"]'))
        pg.fill('#in-vendor', 'Volt Electric'); pg.fill('#in-no', 'VE-CN1'); pg.fill('#in-amt', '78.14'); pg.click('#pbody [data-act="p-invadd"]'); W(pg, 350)
        it = line(pg, 'Electrician'); new = it['invs'][-1]
        ck(new['amt'] == -78.14 and new['vendor'] == 'Volt Electric' and new['no'] == 'VE-CN1' and it['act'] == 27000.00, 'R3 New invoice as Credit note saves a minus invoice (same data as the old tick)', new)
        pg.click('#pbody [data-act="p-showinv"]'); W(pg)
        ck(E(pg, "document.querySelector('#pbody .mio-ivk [data-m=inv]').getAttribute('aria-checked')") == 'true', 'R3 the next New invoice starts on Invoice')
        pg.fill('#in-vendor', 'Volt Electric'); pg.fill('#in-amt', '100'); pg.click('#pbody [data-act="p-invadd"]'); W(pg, 350)
        ck(line(pg, 'Electrician')['invs'][-1]['amt'] == 100, 'R3 plain invoice still saves a plus amount')
        pg.close()

    # ---------------- R4 + R5 on their own ----------------
    def r45():
        pg = page(390); seed(pg); E(pg, "window.__co2.save()"); pg.wait_for_function('window.__pub>0', timeout=15000); openLine(pg, 'Lighting')
        pr = txt(pg, '#pbody .mio-prompt')
        ck(pr and 'You paid $1,423.80 more than the invoices' in pr, 'R5 overpaid line: "You paid $1,423.80 more than the invoices"', pr)
        ck(E(pg, "[...document.querySelectorAll('#pbody .mio-prompt button')].map(b=>b.textContent)") == ['Vendor refunds it', 'Keep as credit'], 'R5 two choices: Vendor refunds it / Keep as credit')
        pg.click('#pbody [data-act="mio-overref"]'); W(pg, 300)
        ck(E(pg, "document.querySelector('.mio-mb[data-m=ref]').getAttribute('aria-checked')") == 'true' and E(pg, "document.querySelector('#pn-amt').value") == '1423.80', 'R5 Vendor refunds it opens Money in / out on Refund back with All overpaid filled')
        ck(txt(pg, '#pbody [data-act="mio-allover"]') == 'All overpaid $1,423.80' and E(pg, "!!document.querySelector('#pbody [data-act=\"mio-part\"]')"), 'R3 quick buttons All overpaid $1,423.80 and Part of it')
        pg.click('#pbody [data-act="mio-part"]'); W(pg, 100)
        ck(E(pg, "document.activeElement&&document.activeElement.id") == 'pn-amt', 'R3 Part of it puts the cursor in the amount')
        ck(E(pg, "document.querySelector('#mio-recv').checked"), 'R4 "Money already received" starts ticked')
        pg.click('#mio-recv'); W(pg, 150)
        ck(txt(pg, '#pbody .mio-form [data-act="p-add"]') == 'Save expected refund' and 'Nothing changes' in (txt(pg, '#mio-prev') or ''), 'R4 unticked: Save expected refund, the preview says nothing changes yet', txt(pg, '#mio-prev'))
        pg.click('#mio-recv'); W(pg, 100); pg.click('#mio-recv'); W(pg, 100)
        pg.fill('#mio-vendor', 'Lumen Supply'); before = line(pg, 'Lighting'); save(pg)
        it = line(pg, 'Lighting')
        ck(len(it['pays']) == len(before['pays']) and paid(it) == 24864.25, 'R4 nothing is paid until it arrives (no payment, Paid unchanged)', paid(it))
        x = (it.get('expRefunds') or [{}])[0]
        ck(x.get('amt') == 1423.80 and x.get('vendor') == 'Lumen Supply' and re.match(r'\d{4}-\d\d-\d\d$', x.get('date', '')), 'R4 the line keeps a "refund expected" note (amount, vendor, date)', x)
        R = rowsOf(pg); ck(R and R[0]['t'] == 'REF' and 'Refund expected $1,423.80' in R[0]['sub'], 'R4 the activity list shows "Refund expected $1,423.80" first', R[:1])
        ck(E(pg, "[...document.querySelectorAll('#pbody .mio-r-exp .mio-acts button')].map(b=>b.textContent)") == ['Mark received', 'Remove'], 'R4 Mark received and Remove')
        ck('Refund expected' in (txt(pg, '#pbody .mio-prompt') or ''), 'R5 the prompt now says a refund is expected (no more choices)', txt(pg, '#pbody .mio-prompt'))
        ck(txt(pg, '#pbody .mio-pill') == 'Overpaid $1,423.80', 'R4 the line is still overpaid until the money arrives')
        # Remove
        pg.click('#pbody .mio-r-exp [data-act="mio-xdel"]'); W(pg, 200)
        ck(E(pg, "!document.querySelector('#cmodal').hidden"), 'R4 Remove asks first')
        pg.click('#cmok'); W(pg, 300)
        ck(not line(pg, 'Lighting').get('expRefunds') and paid(line(pg, 'Lighting')) == 24864.25, 'R4 Remove takes the note away, Paid unchanged')
        # Keep as credit
        pg.click('#pbody [data-act="mio-keep"]'); W(pg, 300); it = line(pg, 'Lighting')
        ck((it.get('keepCredit') or {}).get('amt') == 1423.80, 'R5 Keep as credit stores a flag on the line', it.get('keepCredit'))
        ck(txt(pg, '#pbody .mio-pill') == 'Credit $1,423.80' and not E(pg, "!!document.querySelector('#pbody [data-act=\"mio-keep\"]')"), 'R5 the prompt hides and the line shows "Credit $1,423.80"')
        ck(paid(it) == 24864.25 and it['act'] == 23440.45, 'R5 no calculation change')
        pg.click('#pbody [data-act="mio-unkeep"]'); W(pg, 300)
        ck(not line(pg, 'Lighting').get('keepCredit') and E(pg, "!!document.querySelector('#pbody [data-act=\"mio-keep\"]')"), 'R5 Undo keep as credit brings the prompt back')
        # change list
        pg.click('#pbody [data-act="mio-keep"]'); W(pg, 300)
        cl = E(pg, "JSON.stringify(curDiff().list)")
        ck('kept as credit' in cl, 'R5 "See what changed" lists the credit kept', cl[-300:])
        pg.close()

    # ---------------- R6: the scenarios end to end ----------------
    STATE = {}
    def r6():
        pg = page(390); seed(pg)
        # 1. part payment
        openLine(pg, 'Framing'); pg.click('#pbody [data-act="p-showpay"]'); W(pg, 300)
        iv = line(pg, 'Framing')['invs'][0]
        ck(E(pg, "document.querySelector('#pn-inv').value") == iv['id'] and E(pg, "document.querySelector('#pn-amt').value") == '48200.00', 'S1 We paid picks the unpaid invoice and fills what is left')
        pg.fill('#pn-amt', '20000'); save(pg); it = line(pg, 'Framing'); p0 = it['pays'][-1]
        ck(len(it['pays']) == 1 and p0['amt'] == 20000 and p0['inv'] == iv['id'] and p0['method'] == 'Cheque', 'S1 part payment saved as a normal payment on the invoice', p0)
        ck(txt(pg, '#pbody .mio-pill') == 'Owe $28,200.00', 'S1 line: Owe $28,200.00', txt(pg, '#pbody .mio-pill'))
        closeWin(pg)
        # 2. full refund of the overpayment (linked to the deposit it came from)
        openLine(pg, 'Lighting'); pg.click('#pbody [data-act="mio-overref"]'); W(pg, 300)
        dep = [x for x in line(pg, 'Lighting')['pays'] if x['ref'] == 'Lumen Supply deposit'][0]
        pg.select_option('#mio-for', 'p:' + dep['id']); W(pg, 100); pg.fill('#mio-vendor', 'Lumen Supply'); W(pg, 100)
        pv = txt(pg, '#mio-prev')
        ck(pv and 'Paid $23,440.45' in pv and 'Owed $0.00' in pv and 'Overpaid $0.00' in pv, 'S2 preview: Paid $23,440.45 · Owed $0.00 · Overpaid $0.00', pv)
        save(pg); it = line(pg, 'Lighting'); rf = it['pays'][-1]
        ck(rf['amt'] == -1423.80 and rf['method'] == 'Refund / credit' and rf.get('forPay') == dep['id'] and rf.get('vendor') == 'Lumen Supply' and rf['inv'] is None, 'S2 full refund saved as a minus payment, method Refund / credit, linked to the deposit', rf)
        ck(paid(it) == 23440.45 and txt(pg, '#pbody .mio-pill') == 'Paid' and not E(pg, "!!document.querySelector('#pbody .mio-prompt')"), 'S2 line: Paid $23,440.45, pill Paid, no overpaid prompt')
        R = rowsOf(pg); ck(R[0]['t'] == 'REF' and R[0]['amt'] == '-$1,423.80' and 'for the $3,600.00 payment' in R[0]['sub'], 'S2 activity: REF -$1,423.80 for the $3,600.00 payment', R[0])
        closeWin(pg)
        # 3. partial refund, from the payment row ("Refund on this…"); more than was paid asks first
        openLine(pg, 'Plumbing fixtures'); py = line(pg, 'Plumbing fixtures')['pays'][0]
        pg.click('#pbody [data-act="mio-tog"][data-k="p:%s"]' % py['id']); W(pg); pg.click('#pbody [data-act="mio-refof"][data-id="%s"]' % py['id']); W(pg, 300)
        ck(E(pg, "document.querySelector('#mio-for').value") == 'p:' + py['id'] and E(pg, "document.querySelector('#mio-vendor').value") == 'Flowright Plumbing', 'S3 Refund on this… picks the payment and its vendor')
        pg.fill('#pn-amt', '7000'); save(pg)
        q = E(pg, "!document.querySelector('#qmodal').hidden&&document.querySelector('#qmt').textContent")
        ck(q == 'More than was paid?' and '$6,000.00' in (txt(pg, '#qmx') or ''), 'S3 a refund over what was paid to the vendor ($6,000.00) asks first', (q, txt(pg, '#qmx')))
        pg.click('#qmodal [data-act="q-cancel"]'); W(pg)
        ck(len(line(pg, 'Plumbing fixtures')['pays']) == 1, 'S3 Cancel: nothing saved')
        pg.click('#pbody [data-act="mio-part"]'); pg.keyboard.type('600'); W(pg, 100); save(pg)
        it = line(pg, 'Plumbing fixtures'); rf = it['pays'][-1]
        ck(rf['amt'] == -600 and rf['inv'] == it['invs'][0]['id'] and rf.get('forPay') == py['id'], 'S3 partial refund: -$600.00 on the same invoice, linked to the payment', rf)
        ck(paid(it) == 5400 and txt(pg, '#pbody .mio-pill') == 'Overpaid $400.00', 'S3 line: Paid $5,400.00, Overpaid $400.00')
        closeWin(pg)
        # 4. credit note on one invoice
        openLine(pg, 'Windows and doors'); pg.click('#pbody [data-act="p-showpay"]'); W(pg, 300); mode(pg, 'cr')
        cw = line(pg, 'Windows and doors')['invs'][0]
        pg.select_option('#mio-for', 'i:' + cw['id']); W(pg, 100)
        ck(E(pg, "document.querySelector('#mio-vendor').value") == 'Clearview Windows', 'S4 the invoice picked fills the vendor')
        pg.fill('#mio-no', 'CW-CN-17'); pg.fill('#pn-amt', '2150'); pg.fill('#pn-ref', 'Two units returned'); W(pg, 100)
        ck('Invoiced $30,350.00' in (txt(pg, '#mio-prev') or ''), 'S4 preview shows Invoiced $30,350.00', txt(pg, '#mio-prev'))
        save(pg); it = line(pg, 'Windows and doors'); cn = it['invs'][-1]
        ck(cn['amt'] == -2150 and cn.get('forInv') == cw['id'] and cn['vendor'] == 'Clearview Windows' and cn['no'] == 'CW-CN-17' and cn['kind'] == 'Material' and cn['note'] == 'Two units returned', 'S4 credit note saved as a minus invoice linked to its invoice', cn)
        ck(it['act'] == 30350 and txt(pg, '#pbody .mio-pill') == 'Owe $30,350.00', 'S4 line: Invoiced $30,350.00, Owe $30,350.00')
        R = rowsOf(pg); crow = [r for r in R if r['t'] == 'CR']
        ck(crow and crow[0]['amt'] == '-$2,150.00' and 'for invoice #CW-9001' in crow[0]['sub'], 'S4 activity: CR -$2,150.00 for invoice #CW-9001', crow)
        closeWin(pg)
        # 5. credit kept for the next invoice
        openLine(pg, 'Drywall'); pg.click('#pbody [data-act="mio-keep"]'); W(pg, 300)
        ck(txt(pg, '#pbody .mio-pill') == 'Credit $1,000.00', 'S5 Keep as credit: line shows Credit $1,000.00')
        pg.click('#pbody [data-act="p-showinv"]'); W(pg); pg.fill('#in-vendor', 'Smooth Walls Inc.'); pg.fill('#in-no', 'SW-19'); pg.fill('#in-amt', '2500'); pg.click('#pbody [data-act="p-invadd"]'); W(pg, 350)
        it = line(pg, 'Drywall')
        ck(it['act'] == 14500 and paid(it) == 13000 and not it.get('keepCredit'), 'S5 the next invoice uses the credit up (flag cleared, no calculation change)', it.get('keepCredit'))
        ck(txt(pg, '#pbody .mio-pill') == 'Owe $1,500.00', 'S5 line: Owe $1,500.00')
        closeWin(pg)
        # 6. refund promised, not received yet
        openLine(pg, 'Appliances'); pg.click('#pbody [data-act="mio-overref"]'); W(pg, 300); pg.click('#mio-recv'); W(pg, 100); save(pg)
        it = line(pg, 'Appliances')
        ck(paid(it) == 9800 and (it.get('expRefunds') or [{}])[0].get('amt') == 800 and it['expRefunds'][0].get('vendor') == 'Home Appliance Depot', 'S6 refund promised: noted, Paid still $9,800.00', it.get('expRefunds'))
        closeWin(pg)
        EXP = dict(BASE)
        EXP['Structure'] = (78075.60, R2(29875.60 + 20000)); EXP['Envelope'] = (R2(51400 - 2150), 18900.00)
        EXP['Mechanical and electrical'] = (R2(23440.45 + 27078.14), R2(24864.25 - 1423.80)); EXP['Interior finishes'] = (14500.00, 13000.00)
        EXP['Kitchen and bath'] = (BASE['Kitchen and bath'][0], R2(BASE['Kitchen and bath'][1] - 600))
        E2 = {'cats': EXP, 'inv': R2(sum(a for a, b in EXP.values())), 'paid': R2(sum(b for a, b in EXP.values()))}
        STATE['exp'] = E2
        budget_checks(pg, 'R6 after the 6 scenarios', E2)
        def persisted(pg, tag):
            it = line(pg, 'Lighting'); ck(paid(it) == 23440.45 and any(x['amt'] == -1423.80 and x.get('forPay') for x in it['pays']), tag + ': S2 refund and its link kept')
            it = line(pg, 'Plumbing fixtures'); ck(paid(it) == 5400, tag + ': S3 partial refund kept')
            it = line(pg, 'Windows and doors'); ck(it['act'] == 30350 and any(x.get('forInv') for x in it['invs']), tag + ': S4 credit note and its link kept')
            it = line(pg, 'Drywall'); ck(it['act'] == 14500 and not it.get('keepCredit'), tag + ': S5 kept')
            it = line(pg, 'Appliances'); ck((it.get('expRefunds') or [{}])[0].get('amt') == 800 and paid(it) == 9800, tag + ': S6 expected refund kept')
            it = line(pg, 'Framing'); ck(paid(it) == 20000, tag + ': S1 part payment kept')
            budget_checks(pg, tag, E2)
        pg.reload(); W(pg, 1000); persisted(pg, 'R6 reload (this device)')
        E(pg, "window.__co2.save()"); pg.wait_for_function('window.__pub>0', timeout=15000)
        html = E(pg, 'window.__html'); v1 = os.path.join(SHOTS, 'saved.html'); open(v1, 'w', encoding='utf-8').write(html)
        pg.close()
        pg = page(390, path=v1); E(pg, "localStorage.clear()"); pg.reload(); W(pg, 1000)
        persisted(pg, 'R6 team save, opened fresh')
        # 6 continued: the money arrives
        openLine(pg, 'Appliances'); pg.click('#pbody .mio-r-exp [data-act="mio-xrecv"]'); W(pg, 200)
        ck(E(pg, "!document.querySelector('#qmodal').hidden") and E(pg, "!!document.querySelector('#mio-xd')"), 'S6 Mark received asks for the date')
        pg.fill('#mio-xd', '2026-12-20'); pg.click('#qmok'); W(pg, 350)
        it = line(pg, 'Appliances'); rf = it['pays'][-1]
        ck(rf['amt'] == -800 and rf['date'] == '2026-12-20' and rf['method'] == 'Refund / credit' and rf.get('vendor') == 'Home Appliance Depot' and not it.get('expRefunds'), 'S6 Mark received saves the normal minus payment (with its date) and removes the note', rf)
        ck(paid(it) == 9000 and txt(pg, '#pbody .mio-pill') == 'Paid', 'S6 line: Paid $9,000.00, pill Paid')
        closeWin(pg)
        E3 = json.loads(json.dumps(E2)); E3['cats']['Kitchen and bath'] = [E2['cats']['Kitchen and bath'][0], R2(E2['cats']['Kitchen and bath'][1] - 800)]; E3['paid'] = R2(E2['paid'] - 800)
        budget_checks(pg, 'R6 after the refund arrived', E3)
        ck('marked received' in E(pg, "JSON.stringify(curDiff().list)"), 'S6 "See what changed": expected refund marked received')
        pg.close()

    # ---------------- R6: two people at once (co-editing merge) ----------------
    def coedit():
        c0 = br.new_context(viewport={'width': 390, 'height': 900}); c0.add_init_script(INIT); pg = page(ctx=c0); seed(pg)
        E(pg, "window.__co2.save()"); pg.wait_for_function('window.__pub>0', timeout=15000)
        v0 = os.path.join(SHOTS, 'co_v0.html'); open(v0, 'w', encoding='utf-8').write(E(pg, 'window.__html')); c0.close()
        cA = br.new_context(viewport={'width': 390, 'height': 900}); cA.add_init_script(INIT); A = page(path=v0, ctx=cA)
        cB = br.new_context(viewport={'width': 1300, 'height': 900}); cB.add_init_script(INIT); B = page(path=v0, ctx=cB)
        # A (unsaved): refund promised on Appliances, keeps the Lighting overpayment as credit
        openLine(A, 'Appliances'); A.click('#pbody [data-act="mio-overref"]'); W(A, 300); A.click('#mio-recv'); W(A, 100); save(A); closeWin(A)
        openLine(A, 'Lighting'); A.click('#pbody [data-act="mio-keep"]'); W(A, 300); closeWin(A)
        # B: another promised refund on the same line, a credit note on Windows, a refund on Plumbing; saves for the team
        openLine(B, 'Appliances'); B.click('#pbody [data-act="mio-overref"]'); W(B, 300); B.fill('#pn-amt', '300'); B.click('#mio-recv'); W(B, 100); save(B); closeWin(B)
        openLine(B, 'Windows and doors'); B.click('#pbody [data-act="p-showpay"]'); W(B, 300); mode(B, 'cr'); B.fill('#mio-vendor', 'Clearview Windows'); B.fill('#pn-amt', '2150'); save(B); closeWin(B)
        openLine(B, 'Plumbing fixtures'); B.click('#pbody [data-act="p-showpay"]'); W(B, 300); mode(B, 'ref'); B.fill('#pn-amt', '1000'); save(B); closeWin(B)
        E(B, "window.__co2.save()"); B.wait_for_function('window.__pub>0', timeout=15000)
        v1 = os.path.join(SHOTS, 'co_v1.html'); open(v1, 'w', encoding='utf-8').write(E(B, 'window.__html'))
        A.goto('file://' + v1 + '#budget'); W(A, 1200)   # the host reloads A to B's version
        def both(pg, tag):
            ap = line(pg, 'Appliances'); xs = sorted(x['amt'] for x in ap.get('expRefunds') or [])
            ck(xs == [300, 800] and paid(ap) == 9800, tag + ': both promised refunds on Appliances (A $800, B $300), Paid unchanged', xs)
            ck((line(pg, 'Lighting').get('keepCredit') or {}).get('amt') == 1423.80, tag + ': A\'s Keep as credit on Lighting')
            ck(line(pg, 'Windows and doors')['act'] == 30350, tag + ': B\'s credit note on Windows and doors')
            ck(paid(line(pg, 'Plumbing fixtures')) == 5000, tag + ': B\'s refund on Plumbing fixtures')
        both(A, 'R6 co-editing, A reloaded to B\'s save')
        ck(E(A, 'window.__co2.dirty()'), 'R6 co-editing: A\'s changes are still unsaved (yellow bar)')
        E(A, "window.__co2.save()"); A.wait_for_function('window.__pub>0', timeout=15000)
        v2 = os.path.join(SHOTS, 'co_v2.html'); open(v2, 'w', encoding='utf-8').write(E(A, 'window.__html'))
        cC = br.new_context(viewport={'width': 390, 'height': 900}); cC.add_init_script(INIT); C = page(path=v2, ctx=cC)
        both(C, 'R6 co-editing, the team copy after A saves')
        openLine(C, 'Lighting'); ck(txt(C, '#pbody .mio-pill') == 'Credit $1,423.80', 'R6 co-editing: Lighting shows Credit $1,423.80 for everyone')
        cA.close(); cB.close(); cC.close()

    # ---------------- old data: loads unchanged, nothing saved by looking ----------------
    def olddata():
        pg = page(1300)
        before = E(pg, "JSON.stringify(window.__co.store().budgets)")
        for n in ['Landscaping', 'Lumber + truss package', 'Engineering review']:
            E(pg, "n=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id===s.curBudget)||s.budgets[0],v=b.versions[b.versions.length-1];openPay(v.items.find(i=>i.name===n).id)}", n); W(pg, 300)
            pg.click('#pbody [data-act="p-showpay"]'); W(pg); mode(pg, 'ref'); mode(pg, 'cr'); mode(pg, 'pay'); closeWin(pg)
        ck(E(pg, "JSON.stringify(window.__co.store().budgets)") == before and not E(pg, 'window.__co2.dirty()'), 'old data loads unchanged; opening the window and the form changes nothing')
        pg.close()

    # ---------------- layout: 375/390/430/768/1300, light and dark ----------------
    def layout():
        LONG = 'Lighting fixtures, pot lights, exterior sconces and the chandelier over the stairs for the whole house'
        for w in [375, 390, 430, 768, 1300]:
            for dark in [False, True]:
                tag = '%d %s' % (w, 'dark' if dark else 'light')
                pg = page(w, dark, h=900); seed(pg)
                E(pg, """n=>{const b=%s,v=b.versions[0],it=v.items.find(i=>i.name==='Lighting');it.name=n;it.amt=1050389.25;it.invs[2].amt=1013622.29;it.invs[2].vendor='Bright Home Lighting and Electrical Supply Company of the Okanagan';syncAct(it);it.pays[1].amt=1015046.09;window.__co2.persist();}""" % BUD, LONG)
                openLine(pg, LONG); pg.click('#pbody [data-act="mio-overref"]'); W(pg, 300)
                if w > 640: pg.click('#pbody [data-act="mio-view"][data-v="act"]'); W(pg, 300)
                pg.click('#pbody [data-act="mio-tog"]'); W(pg, 200)
                res = E(pg, """()=>{const o={sw:[document.documentElement.scrollWidth,innerWidth],out:[],cut:[],small:[]};const box=document.querySelector('#pmodal .mbox').getBoundingClientRect();
                  if(document.querySelector('#pmodal .mbox').scrollWidth>document.querySelector('#pmodal .mbox').clientWidth+1)o.out.push('window scrolls sideways');
                  document.querySelectorAll('#pbody .mio-am,#pbody .mio-cols b,#pbody .mio-pill,#pbody .mio-prev b,#pbody .mio-prompt b,#pbody .mio-qb,#pbody .mio-who,#pbody .mio-sub,#pbody .tile .v,#pmt').forEach(e=>{if(!e.offsetParent)return;
                    const r=e.getBoundingClientRect(),c=(e.closest('.mio-list,.mio-cols,.mio-prompt,.mio-prev,.addbox,.tile,.mio-pillrow')||e.closest('.mbox')).getBoundingClientRect();
                    if(r.right>c.right+1||r.left<c.left-1||r.right>box.right)o.out.push(e.className+' '+e.textContent.slice(0,40));if(e.scrollWidth>e.clientWidth+1)o.cut.push(e.className+' '+e.textContent.slice(0,40));});
                  if(innerWidth<=640)document.querySelectorAll('#pbody .mio-w button,#pbody .mio-hd button,#pbody .pbtns button,#pbody .mio-form button,#pbody .mio-form input:not([type=checkbox]),#pbody .mio-form select,#pbody .mio-form input[type=checkbox]').forEach(e=>{if(!e.offsetParent)return;const r=e.getBoundingClientRect();if(r.height<43.5||r.width<43.5)o.small.push((e.dataset.act||e.id||e.tagName)+' '+Math.round(r.width)+'x'+Math.round(r.height));});
                  return o;}""")
                ck(res['sw'][0] <= res['sw'][1], tag + ': no horizontal page scroll', res['sw'])
                ck(not res['out'], tag + ': no money or text past its box', res['out'][:6])
                ck(not res['cut'], tag + ': nothing cut off (text wraps)', res['cut'][:6])
                ck(not res['small'], tag + ': taps >= 44 px', res['small'][:8])
                E(pg, "document.querySelector('#pmodal .mbox').style.maxHeight='none'")
                hh = E(pg, "document.querySelector('#pmodal .mbox').scrollHeight"); pg.set_viewport_size({'width': w, 'height': min(hh + 80, 6000)}); W(pg, 200)
                pg.screenshot(path=os.path.join(SHOTS, 'line_%d_%s.png' % (w, 'dark' if dark else 'light')))
                pg.close()

    # ---------------- R2 on phones: every action of the By invoice cards is reachable from the Activity rows ----------------
    def phone_actions():
        for w in (375, 390):
            pg = page(w); seed(pg); openLine(pg, 'Lighting')
            iv = [x for x in line(pg, 'Lighting')['invs'] if x['no'] == 'LS-2214'][0]
            pg.click('#pbody [data-act="mio-tog"][data-k="i:%s"]' % iv['id']); W(pg)
            acts = E(pg, "k=>[...document.querySelector('#pbody [data-k=\"'+k+'\"]').closest('.mio-row').querySelectorAll('.mio-acts [data-act]')].map(b=>b.dataset.act)", 'i:' + iv['id'])
            ck(all(a in acts for a in ['p-invpay', 'pw-full', 'p-invedit', 'p-invmove', 'ven-vlink']), '%d: invoice row offers + Pay, Paid in full, Edit, Move…, Vendor page' % w, acts)
            dep = [x for x in line(pg, 'Lighting')['pays'] if x['ref'] == 'Lumen Supply deposit'][0]
            pg.click('#pbody [data-act="mio-tog"][data-k="p:%s"]' % dep['id']); W(pg)
            acts = E(pg, "k=>[...document.querySelector('#pbody [data-k=\"'+k+'\"]').closest('.mio-row').querySelectorAll('.mio-acts [data-act]')].map(b=>b.dataset.act+(b.dataset.pblink?'+link':''))", 'p:' + dep['id'])
            ck(all(a in acts for a in ['mio-refof', 'p-payedit+link', 'p-payedit', 'p-paymove']), '%d: payment row offers Refund on this…, Link to invoice, Edit, Move…' % w, acts)
            ck(E(pg, "!!document.querySelector('#pbody [data-act=\"mio-view\"][data-v=\"inv\"]')"), '%d: "By invoice" (filters, badge key) is one tap away' % w)
            # Move… end to end: the invoice and its payments go to another line
            pg.click('#pbody .mio-row:has([data-k="i:%s"]) [data-act="p-invmove"]' % iv['id']); W(pg, 300)
            ck(E(pg, "!document.querySelector('#mvmodal').hidden"), '%d: Move… opens the move window' % w)
            tgt = E(pg, "n=>{const b=%s,v=b.versions[0];return v.items.find(i=>i.name===n).id}" % BUD, 'Electrician')
            pg.fill('#mv-q', 'Electrician'); W(pg, 150); pg.click('.mvopt[data-id="%s"]' % tgt); W(pg, 150); pg.click('#mv-ok'); W(pg, 400)
            L, X = line(pg, 'Lighting'), line(pg, 'Electrician')
            ck(not any(x['id'] == iv['id'] for x in L['invs']) and any(x['id'] == iv['id'] for x in X['invs']) and abs(X['act'] - (27078.14 + 2176.20)) < 0.005 and abs(L['act'] - 21264.25) < 0.005,
               '%d: Move… from the Activity row moved the invoice (Electrician invoiced $29,254.34)' % w, (L['act'], X['act']))
            ck(E(pg, "document.documentElement.scrollWidth<=innerWidth"), '%d: no horizontal scroll after the move' % w)
            pg.close()

    for name, fn in [('R1', r1), ('R2 phone actions', phone_actions), ('R2', r2), ('R3', r3), ('R4 R5', r45), ('R6 scenarios', r6), ('R6 co-editing', coedit), ('old data', olddata), ('layout', layout)]:
        section(name, fn)
    ck(not errs, 'no page errors', errs[:5])
    br.close()
print('redesign_refund: %d / %d' % (ok, ok + len(bad)))
sys.exit(1 if bad else 0)
