"""paybadge: Invoice / Payment / Refund / Not linked badges wherever payments are listed (Invoices and payments window,
Bills to pay, Trades and suppliers, Client invoices). Checks the badges and states, that amounts still match the store,
that the Job budget table rows are byte-for-byte the same as a build without paybadge, and layout at 375/390/768/1300
light and dark (no sideways scroll, money not cut, 44 px taps).
usage: python3 tests/paybadge_test.py [out/ALL-test.html]"""
import os, re, sys, subprocess
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out', 'ALL-test.html'))
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
SHOTS = os.path.join(ROOT, 'scratch', 'paybadge', 'shots'); os.makedirs(SHOTS, exist_ok=True)
# reference build without paybadge, to prove the Job budget rows are untouched
s = open(os.path.join(ROOT, 'build.py')).read()
ORDER = eval(re.search(r'ORDER = (\[.*\])', s).group(1))
REF = os.path.join(ROOT, 'out', 'NOPB-test.html')
r = subprocess.run([sys.executable, os.path.join(ROOT, 'build.py'), '--out', REF, '--store', 'test', '--mods', ','.join(x for x in ORDER if x != 'paybadge')], capture_output=True, text=True)
assert r.returncode == 0, r.stdout + r.stderr
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n)

ROWS = """()=>{const b=document.querySelector('#v-budget [data-act="b-pay"]');const t=b&&(b.closest('table')||b.closest('section'));
  return t?t.outerHTML.replace(/\\s+/g,' '):''}"""
LAYOUT = """sel=>{const R=document.querySelector(sel);if(!R)return {miss:1};const out={hs:document.documentElement.scrollWidth>innerWidth+1,cut:[],small:[]};
  R.querySelectorAll('.pb-pa,.pb-in2 b,.pb-mo,.pb-st,.pb-bd').forEach(e=>{if(e.offsetParent&&e.scrollWidth>e.clientWidth+1)out.cut.push(e.textContent.trim().slice(0,40))});
  R.querySelectorAll('.pb-pd').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&r.width<120)out.cut.push('narrow text:'+e.textContent.trim().slice(0,30))});
  R.querySelectorAll('.pb-q,.pb-btn,.pb-fl,.pb-paidbtn,.pb-key>summary').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&r.height<43.5)out.small.push(e.textContent.trim().slice(0,30)+':'+r.height)});
  const w=R.getBoundingClientRect();R.querySelectorAll('.pb-ic,.pb-pr').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&r.right>w.right+2)out.cut.push('overflow:'+e.textContent.trim().slice(0,30))});return out}"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, dark=False, h=900, app=APP, hash='#budget'):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + app + hash); pg.wait_for_timeout(1000); return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=300: pg.wait_for_timeout(t)
    def openLine(pg, name):
        pg.click(f'#v-budget [data-act="b-pay"][aria-label*="{name}"] >> nth=0'); W(pg, 500)

    # 1. Job budget rows are not changed by paybadge
    a = page(1300); b = page(1300, app=REF)
    ra, rb = E(a, ROWS), E(b, ROWS)
    ck(len(ra) > 1000 and ra == rb, 'Job budget table rows identical with and without paybadge (%d chars)' % len(ra))
    ck(E(a, "document.querySelectorAll('#v-budget .pb-bd,#v-budget .pb-st').length") == 0 or E(a, "!!document.querySelector('#pmodal.open, #pmodal[open]')"), 'no paybadge badges inside the Job budget page')
    b.close()

    # 2. Invoices and payments window: Moulding store (16 invoices, 1 not linked payment)
    pg = a; openLine(pg, 'Moulding store')
    it = E(pg, "()=>{const {it}=payCtx();return {invs:(it.invs||[]).length,pays:(it.pays||[]).map(p=>({id:p.id,inv:p.inv||'',amt:+p.amt||0})),ids:(it.invs||[]).map(i=>i.id),nos:Object.fromEntries((it.invs||[]).map(i=>[i.id,i.no||'']))}}")
    linked = [x for x in it['pays'] if x['inv'] in it['ids']]; loose = [x for x in it['pays'] if x['inv'] not in it['ids']]
    ck(E(pg, "document.querySelectorAll('#pbody .pb-ic[data-pbi]').length") == it['invs'], 'one card per invoice (%d)' % it['invs'])
    ck(E(pg, "document.querySelectorAll('#pbody .pb-ic[data-pbi] .pb-pr').length") == len(linked), 'every linked payment sits under its invoice (%d)' % len(linked))
    ck(E(pg, "[...document.querySelectorAll('#pbody .pb-ic[data-pbi] .pb-pr .pb-bd')].every(b=>/^(Payment|Refund)$/.test(b.textContent.trim()))"), 'payments under invoices carry a Payment / Refund badge')
    ck(E(pg, "[...document.querySelectorAll('#pbody .pb-ic[data-pbi] .pb-ih .pb-bd')].every(b=>/^(Invoice|Credit note)$/.test(b.textContent.trim()))"), 'invoice heads carry an Invoice / Credit note badge')
    lk = E(pg, "[...document.querySelectorAll('#pbody .pb-ic[data-pbi]')].map(c=>[c.dataset.pbi,[...c.querySelectorAll('.pb-pr .pb-pd small')].map(s=>s.textContent)])")
    ck(all(all(('Linked to invoice #' + it['nos'][iid]) in t if it['nos'][iid] else 'Linked to this invoice' in t for t in ts) for iid, ts in lk) and sum(len(t) for _, t in lk) == len(linked), 'each payment says "Linked to invoice #" with the right number')
    ck(E(pg, "document.querySelectorAll('#pbody .pb-unlg .pb-pr').length") == len(loose) == 1, 'not linked payment listed in its own group (%d)' % len(loose))
    ck(E(pg, "/Payment · not linked/.test(document.querySelector('#pbody .pb-unlg .pb-pr .pb-bd').textContent)"), 'not linked payment has the "Payment · not linked" badge')
    ck(E(pg, "!!document.querySelector('#pbody .pb-unlg [data-pblink]')"), 'not linked payment offers Link to invoice')
    shown = E(pg, "[...document.querySelectorAll('#pbody .pb-unlg .pb-pa')].map(e=>e.textContent)")
    ck(shown == ['$' + format(x['amt'], ',.2f') if x['amt'] >= 0 else '-$' + format(-x['amt'], ',.2f') for x in loose], 'not linked amount equals the store')
    # legend
    ck(E(pg, "!!document.querySelector('#pbody details.pb-key:not([open])')"), 'What the badges mean: closed by default')
    pg.click('#pbody details.pb-key > summary'); W(pg)
    ck(E(pg, "document.querySelectorAll('#pbody details.pb-key[open] li').length") == 6, 'legend opens with 6 badges')
    # filters
    pg.click('#pbody [data-pbf="unl"]'); W(pg)
    ck(E(pg, "document.querySelectorAll('#pbody .pb-ic[data-pbi]').length") == 0 and E(pg, "document.querySelectorAll('#pbody .pb-unlg .pb-pr').length") == 1, 'Not linked filter shows only the not linked payment')
    ck(E(pg, "!!document.querySelector('#pbody details.pb-key[open]')"), 'legend stays open after a re-draw')
    pg.click('#pbody [data-pbf="all"]'); W(pg)
    # Link to invoice opens the payment's edit form with the invoice list focused
    pg.click('#pbody .pb-unlg [data-pblink]'); W(pg, 500)
    ck(E(pg, "!!document.querySelector('#pbody .pline.edit') && /:inv$/.test(document.activeElement.dataset.pay||'')"), 'Link to invoice opens the edit form on the For invoice list')
    ck(E(pg, "window.__co.isDirty()") is False, 'opening Link to invoice changes no data')
    pg.close(); pg = page(1300); openLine(pg, 'Moulding store')
    # orphan payment (invoice no longer there): shown as not linked with a reason, no data change kept
    E(pg, "()=>{const {it}=payCtx();it.pays.push({id:'pbx-orph',date:'2026-11-01',method:'Cheque',ref:'',amt:10,inv:'gone-inv'});}")
    pg.click('#pbody [data-pbf="all"]'); W(pg)  # re-draw through the app (window.renderPay is the unwrapped copy)
    ck(E(pg, "/no longer on this line/.test((document.querySelector('#pbody [data-pbp=\"pbx-orph\"]')||{}).textContent||'')"), 'payment whose invoice is gone shows as not linked with a reason')
    E(pg, "()=>{const {it}=payCtx();it.pays=it.pays.filter(p=>p.id!=='pbx-orph');}")
    pg.close()

    # 3. Layout sweep of the window
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            pg = page(w, dark); openLine(pg, 'Moulding store'); pg.click('#pbody details.pb-key > summary'); W(pg)
            L = E(pg, LAYOUT, '#pbody')
            ck(not L.get('miss') and not L['hs'] and not L['cut'] and not L['small'], f'window {w} {"dark" if dark else "light"}: no sideways scroll, nothing cut, taps>=44 {L}')
            if w in (390, 1300):
                pg.locator('#pmodal .mbox').screenshot(path=os.path.join(SHOTS, f'pop-{w}{"-dark" if dark else ""}.png'))
            pg.close()

    # 4. Bills to pay: invoice badge + payments expand under the invoice
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            pg = page(w, dark, hash='#payables')
            for k in range(20):  # open vendor groups until one has an invoice with payments
                if not E(pg, "k=>{const x=document.querySelectorAll('#v-payables [data-act=\"pay-tog\"]')[k];if(!x)return false;if(x.getAttribute('aria-expanded')!=='true')x.click();return true}", k): break
                W(pg, 250)
                if E(pg, "!!document.querySelector('#v-payables [data-pbtog]')"): break
            if w == 1300 and not dark:
                ck(E(pg, "document.querySelectorAll('#v-payables .pay-it td.c-d .pb-bd').length") > 0, 'Bills to pay: invoice rows carry the Invoice badge')
            t = pg.locator('#v-payables [data-pbtog]').first
            if t.count():
                t.click(); W(pg)
                if w == 1300 and not dark:
                    ck(E(pg, "[...document.querySelectorAll('#v-payables tr.pb-sub .pb-pr')].every(r=>/Payment|Refund/.test(r.querySelector('.pb-bd').textContent)&&/Linked to invoice/.test(r.textContent))"), 'Bills to pay: expanded payments say Payment and Linked to invoice')
            L = E(pg, LAYOUT, '#v-payables')
            ck(not L.get('miss') and not L['hs'] and not L['cut'] and not L['small'], f'Bills to pay {w} {"dark" if dark else "light"} {L}')
            if w in (390, 1300): pg.screenshot(path=os.path.join(SHOTS, f'bills-{w}{"-dark" if dark else ""}.png'))
            pg.close()

    # 5. Trades and suppliers
    for w in (390, 1300):
        for dark in (False, True):
            pg = page(w, dark, hash='#vendors')
            E(pg, """()=>{const n=new Map();window.__co.allInvs().forEach(x=>{const v=x.vendor;if(v)n.set(v,(n.get(v)||0)+1)});
              const B=[...document.querySelectorAll('#v-vendors [data-act="ven-open"]')].sort((a,b)=>(n.get(b.dataset.v)||0)-(n.get(a.dataset.v)||0));B[0]&&B[0].click()}"""); W(pg, 600)
            n = E(pg, "document.querySelectorAll('#v-vendors .pb-venl .pb-pr').length")
            if w == 1300 and not dark:
                ck(n > 0 and E(pg, "[...document.querySelectorAll('#v-vendors .pb-venl .pb-pr')].every(r=>/Linked to invoice/.test(r.textContent))"), 'Trades and suppliers: payments under invoices with Linked to invoice (%d)' % n)
            L = E(pg, LAYOUT, '#v-vendors')
            ck(not L.get('miss') and not L['hs'] and not L['cut'] and not L['small'], f'Trades and suppliers {w} {"dark" if dark else "light"} {L}')
            pg.screenshot(path=os.path.join(SHOTS, f'vendor-{w}{"-dark" if dark else ""}.png'), full_page=True)
            pg.close()

    # 6. Client invoices: Payment received, and a void invoice that has payments (older data)
    pg = page(1300, hash='#billing')
    ids = E(pg, """()=>{const s=window.__co.store();const mk=(no,v)=>{const iv=bilBlank({job:'Sample job'});iv.no=no;iv.issuedAt=new Date().toISOString();iv.lines=[{d:'Draw',q:1,p:20000,src:null}];
      iv.payments=[{id:no+'p1',date:'2026-11-02',method:'E-transfer',amt:8000,ref:'ET-1'}];if(v)iv.void={date:'2026-11-10',reason:'Test'};s.billing.invoices.push(iv);return iv.id};
      const a=mk('INV-9001',0),b=mk('INV-9002',1);return [a,b]}""")
    E(pg, "location.hash='#home'"); W(pg, 300); E(pg, "location.hash='#billing'"); W(pg, 500)  # re-draw through the app
    ck(E(pg, "id=>/1 payment/.test([...document.querySelectorAll('#v-billing .bil-row[data-id=\"'+id+'\"],#v-billing .bil-icard[data-id=\"'+id+'\"]')].map(x=>x.textContent).join(' '))", ids[0]), 'client invoice list shows a Payment badge')
    ck(E(pg, "id=>/payment · void/.test([...document.querySelectorAll('#v-billing .bil-row[data-id=\"'+id+'\"],#v-billing .bil-icard[data-id=\"'+id+'\"]')].map(x=>x.textContent).join(' '))", ids[1]), 'void client invoice with payments shows "payment · void"')
    E(pg, "id=>document.querySelector('#v-billing [data-act=\"bil-open\"][data-id=\"'+id+'\"]').click()", ids[0]); W(pg, 500)
    ck(E(pg, "/Payment received/.test(document.querySelector('#v-billing .pb-bilpay .pb-pr .pb-bd').textContent)&&/Linked to invoice #INV-9001/.test(document.querySelector('#v-billing .pb-bilpay').textContent)"), 'client invoice detail: Payment received, Linked to invoice #')
    pg.close(); pg = page(1300, hash='#billing')
    ids = [E(pg, """no=>{const s=window.__co.store();const iv=bilBlank({job:'Sample job'});iv.no=no;iv.issuedAt=new Date().toISOString();iv.lines=[{d:'Draw',q:1,p:20000,src:null}];
      iv.payments=[{id:no+'p1',date:'2026-11-02',method:'E-transfer',amt:8000,ref:'ET-1'}];iv.void={date:'2026-11-10',reason:'Test'};s.billing.invoices.push(iv);return iv.id}""", 'INV-9002')] * 2
    E(pg, "location.hash='#home'"); W(pg, 300); E(pg, "location.hash='#billing'"); W(pg, 500)
    E(pg, "id=>document.querySelector('#v-billing [data-act=\"bil-open\"][data-id=\"'+id+'\"]').click()", ids[1]); W(pg, 500)
    ck(E(pg, "/invoice void/.test(document.querySelector('#v-billing .pb-bilpay .pb-pr .pb-bd').textContent)"), 'void client invoice detail: payment badge says invoice void')
    pg.close()

    ck(not errs, 'no page errors %s' % errs[:3])
    br.close()
print('\n%d passed, %d failed' % (ok, len(bad)))
if bad: print('FAILED:', bad); sys.exit(1)
print('ALL PASSED')
