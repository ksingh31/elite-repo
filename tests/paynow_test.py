"""paynow: a receipt paid on the spot is entered in one step (invoice + linked payment), "Paid in full" on an unpaid
invoice, method remembered per vendor, one plain line in the change list, layout at 375/390/768/1300 light and dark.
usage: python3 tests/paynow_test.py [out/ALL-test.html]"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read()
SHOTS = os.path.join(__import__('paths').OUT, 'scratch', 'paynow', 'shots'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n)

LINE = 'Moulding store'
IT = "()=>{const {it}=payCtx();return JSON.parse(JSON.stringify({act:it.act,invs:it.invs||[],pays:it.pays||[]}))}"
LAYOUT = """()=>{const R=document.querySelector('#pbody');const out={hs:document.documentElement.scrollWidth>innerWidth+1,small:[],cut:[],over:[]};
  const w=R.getBoundingClientRect();
  R.querySelectorAll('.pbtns .btn,.addbox button,.addbox input,.addbox select,.pw-full,.pb-q,.pb-btn').forEach(e=>{if(!e.offsetParent)return;const r=e.getBoundingClientRect();if(r.width&&r.height<43.5)out.small.push((e.id||e.textContent.trim()).slice(0,30)+':'+Math.round(r.height));
    if(r.right>w.right+2)out.over.push((e.id||e.textContent.trim()).slice(0,30));});
  R.querySelectorAll('.pb-in2 b,.pb-pa,.pb-st,.pb-mo').forEach(e=>{if(e.offsetParent&&e.scrollWidth>e.clientWidth+1)out.cut.push(e.textContent.trim().slice(0,30))});
  return out}"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=1300, dark=False, h=900, hash='#budget'):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + APP + hash); pg.wait_for_timeout(1000); return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=250: pg.wait_for_timeout(t)
    def openLine(pg, name=LINE):
        pg.evaluate("document.querySelectorAll('#gt-t .mb-lb[aria-expanded=false]').forEach(b=>b.click())"); W(pg, 150)  # phones (redesign mobud): open the short line rows
        pg.click(f'#v-budget [data-act="b-pay"][aria-label*="{name}"] >> nth=0'); W(pg, 400)
    def typ(pg, sel, v):
        pg.fill(sel, v); W(pg, 60)

    # ---------- 1. Paid receipt: one step ----------
    pg = page(); openLine(pg)
    before = E(pg, IT)
    ck(E(pg, "!!document.querySelector('#pbody .pbtns [data-act=\"pw-receipt\"]')"), '"+ Paid receipt" button next to "+ Add invoice"')
    pg.click('#pbody [data-act="pw-receipt"]'); W(pg)
    ck(E(pg, "document.querySelector('#pbody .addbox h3').textContent") == 'New paid receipt', 'form says "New paid receipt"')
    ck(E(pg, "document.querySelector('#pw-now').checked && !document.querySelector('#pw-pf').hidden"), 'Paid now is ticked and the payment fields show')
    ck(E(pg, "document.querySelector('#pbody [data-act=\"p-invadd\"]').textContent") == 'Add invoice and payment', 'button says "Add invoice and payment"')
    ck(E(pg, "document.activeElement && document.activeElement.id") == 'in-vendor', 'focus goes to Vendor')
    ck(E(pg, "document.querySelector('#pw-method').value") == 'Cheque', 'method defaults to Cheque like other payments (no memory yet; U14)')
    ck(E(pg, "document.querySelector('#pw-date').value===document.querySelector('#in-date').value"), 'Paid on defaults to the invoice date')
    typ(pg, '#in-date', '2026-11-20')
    ck(E(pg, "document.querySelector('#pw-date').value") == '2026-11-20', 'Paid on follows the invoice date until changed')
    # only the box is clickable
    box = pg.query_selector('#pbody .pw-chk small').bounding_box()
    pg.mouse.click(box['x'] + box['width'] - 20, box['y'] + box['height'] / 2); W(pg, 100)
    ck(E(pg, "document.querySelector('#pw-now').checked"), 'clicking the words next to the box does not untick it')
    typ(pg, '#in-vendor', 'Test Hardware'); typ(pg, '#in-no', '123'); typ(pg, '#in-amt', '245.10')
    pg.select_option('#pw-method', 'Mastercard'); typ(pg, '#pw-ref', '1234')
    for w, dark in [(1300, False)]:
        pg.query_selector('#pbody .addbox').screenshot(path=os.path.join(SHOTS, 'form-1300.png'))
    pg.click('#pbody [data-act="p-invadd"]'); W(pg, 400)
    after = E(pg, IT)
    nI = [x for x in after['invs'] if x['id'] not in {y['id'] for y in before['invs']}]
    nP = [x for x in after['pays'] if x['id'] not in {y['id'] for y in before['pays']}]
    ck(len(nI) == 1 and len(nP) == 1, 'one invoice and one payment added (%d, %d)' % (len(nI), len(nP)))
    if nI and nP:
        iv, py = nI[0], nP[0]
        ck(sorted(iv.keys()) == ['amt', 'date', 'id', 'kind', 'no', 'note', 'vendor'] and iv['vendor'] == 'Test Hardware' and iv['no'] == '123' and iv['amt'] == 245.1 and iv['date'] == '2026-11-20' and iv['kind'] == 'Trade', 'invoice has the usual fields and values')
        ck(sorted(py.keys()) == ['amt', 'date', 'id', 'inv', 'method', 'ref'] and py['inv'] == iv['id'] and py['amt'] == 245.1 and py['method'] == 'Mastercard' and py['ref'] == '1234' and py['date'] == '2026-11-20', 'payment is linked to it with the same amount, method, date, ref')
        ck(abs(after['act'] - before['act'] - 245.1) < 0.005, 'Invoiced goes up by the invoice amount')
        card = "document.querySelector('#pbody .pb-ic[data-pbi=\"%s\"]')" % iv['id']
        ck(E(pg, card + "&&" + card + ".querySelector('.pb-ist').textContent.includes('Paid in full')"), 'card shows "Paid in full"')
        ck(E(pg, card + ".querySelectorAll('.pb-pl .pb-pr').length") == 1 and 'Mastercard' in E(pg, card + ".querySelector('.pb-pr').textContent"), 'the payment sits under the invoice card')
        ck(E(pg, card + ".querySelector('[data-act=\"pw-full\"]')") is None, 'no "Paid in full" button on a paid invoice')
        pg.query_selector('#pbody .pb-ic[data-pbi="%s"]' % iv['id']).screenshot(path=os.path.join(SHOTS, 'card-1300.png'))
    ck(E(pg, "window.__co.isDirty()") is True, 'it is an unsaved change')
    L = E(pg, "window.__dirty.list()")
    ck(any(x.endswith('Moulding store: added Test Hardware invoice #123 $245.10, paid by Mastercard') for x in L), 'change list: "added Test Hardware invoice #123 $245.10, paid by Mastercard"')
    ck(not any('new payment' in x or 'new invoice' in x for x in L) and len(L) == 1, 'and nothing else for it (%r)' % L)
    ck(E(pg, "!document.querySelector('#pbody .addbox')"), 'form closes after adding')
    mem = E(pg, "JSON.parse(localStorage.getItem('ec-paynow')||'{}')")
    ck(mem.get('v', {}).get('test hardware') == {'m': 'Mastercard', 'now': True}, 'method remembered for the vendor on this device')
    # window Discard undoes both together
    pg.click('#pbody [data-act="p-close"]'); W(pg, 300)
    ck(E(pg, "!document.querySelector('#dmodal').hidden"), 'closing asks Save / Discard / Go back')
    pg.click('#d-undo'); W(pg, 300)
    st = E(pg, "JSON.stringify(window.__co.store())")
    ck(nI and nI[0]['id'] not in st and nP[0]['id'] not in st, 'Discard takes away both the invoice and its payment')
    pg.close()

    # ---------- 2. memory prefills; plain Add invoice still works ----------
    pg = page(); E(pg, "localStorage.setItem('ec-paynow',JSON.stringify({v:{'test hardware':{m:'Mastercard',now:true}},last:'Mastercard'}))")
    openLine(pg); before = E(pg, IT)
    pg.click('#pbody [data-act="p-showinv"]'); W(pg)
    ck(not E(pg, "document.querySelector('#pw-now').checked") and E(pg, "document.querySelector('#pw-pf').hidden"), '"+ Add invoice": Paid now starts unticked')
    ck(E(pg, "document.querySelector('#pbody .addbox h3').textContent") == 'New invoice', 'form says "New invoice"')
    pg.type('#in-vendor', 'Test Hardware'); W(pg)
    ck(E(pg, "document.querySelector('#pw-now').checked && !document.querySelector('#pw-why').hidden"), 'a vendor paid on the spot last time gets the box ticked, with a note why')
    ck(E(pg, "document.querySelector('#pw-method').value") == 'Mastercard', 'method prefilled from the last time (Mastercard)')
    ck(E(pg, "!!document.querySelector('#vendlist option[value]')"), 'vendor field suggests existing vendors')
    pg.click('#pw-now'); W(pg)
    ck(not E(pg, "document.querySelector('#pw-now').checked") and E(pg, "document.querySelector('#pbody [data-act=\"p-invadd\"]').textContent") == 'Add invoice', 'unticking goes back to a plain invoice')
    typ(pg, '#in-amt', '50'); pg.click('#pbody [data-act="p-invadd"]'); W(pg, 400)
    after = E(pg, IT)
    ck(len(after['invs']) == len(before['invs']) + 1 and len(after['pays']) == len(before['pays']), 'plain Add invoice adds only the invoice (the other way still works)')
    ck(E(pg, "JSON.parse(localStorage.getItem('ec-paynow')).v['test hardware'].now") is False, 'and the vendor is no longer ticked by default')
    # switch between the two forms without closing
    pg.click('#pbody [data-act="pw-receipt"]'); W(pg); typ(pg, '#in-vendor', 'Keep me')
    pg.click('#pbody [data-act="p-showinv"]'); W(pg)
    ck(E(pg, "document.querySelector('#in-vendor') && document.querySelector('#in-vendor').value") == 'Keep me' and not E(pg, "document.querySelector('#pw-now').checked"), '"+ Add invoice" from the receipt form keeps what was typed and unticks the box')
    pg.close()

    # ---------- 3. Paid in full on an unpaid invoice ----------
    pg = page(); openLine(pg); before = E(pg, IT)
    tgt = E(pg, "()=>{const {it}=payCtx();const iv=it.invs.find(x=>(+x.amt||0)>0&&(+x.amt||0)-__pw.paid(it,x)>0.004&&__pw.paid(it,x)>0.004)||it.invs.find(x=>(+x.amt||0)-__pw.paid(it,x)>0.004);return {id:iv.id,left:Math.round(((+iv.amt||0)-__pw.paid(it,iv))*100)/100,amt:+iv.amt,no:iv.no,vendor:iv.vendor}}")
    sel = '#pbody .pb-ic[data-pbi="%s"] [data-act="pw-full"]' % tgt['id']
    ck(E(pg, "!!document.querySelector('%s')" % sel.replace("'", "\\'")), '"Paid in full" button on an unpaid invoice')
    pg.click(sel); W(pg)
    ck(E(pg, "!document.querySelector('#qmodal').hidden"), 'asks first')
    qt = E(pg, "document.querySelector('#qmodal').textContent")
    money = E(pg, "x=>__pw.money(x)", tgt['left'])
    ck(money in qt and money in E(pg, "document.querySelector('#qmok').textContent"), 'the question and the button show the amount left (%s)' % money)
    pg.query_selector('#qmodal .mbox').screenshot(path=os.path.join(SHOTS, 'full-q-1300.png'))
    pg.click('#qmodal [data-act="q-cancel"]'); W(pg)
    ck(len(E(pg, IT)['pays']) == len(before['pays']), 'Cancel adds nothing')
    pg.click(sel); W(pg); pg.select_option('#pw-qm', 'Cheque'); typ(pg, '#pw-qr', 'CHQ-9'); pg.click('#qmok'); W(pg, 400)
    after = E(pg, IT); nP = [x for x in after['pays'] if x['id'] not in {y['id'] for y in before['pays']}]
    ck(len(nP) == 1 and nP[0]['inv'] == tgt['id'] and abs(nP[0]['amt'] - tgt['left']) < 0.005 and nP[0]['method'] == 'Cheque' and nP[0]['ref'] == 'CHQ-9', 'adds one payment for the amount left, linked to the invoice')
    ck(E(pg, "document.querySelector('#pbody .pb-ic[data-pbi=\"%s\"] .pb-ist').textContent.includes('Paid in full')" % tgt['id']), 'the card now says "Paid in full"')
    L = E(pg, "window.__dirty.list()")
    ck(any('marked paid in full (' + money + ', Cheque)' in x for x in L) and len(L) == 1, 'change list: "... marked paid in full (%s, Cheque)" (%r)' % (money, L))
    pg.close()

    # ---------- 4. Home quick add uses the same memory ----------
    pg = page(hash='#home'); E(pg, "localStorage.setItem('ec-paynow',JSON.stringify({v:{'test hardware':{m:'Amex',now:true}},last:'Amex'}))")
    has = E(pg, "!!document.querySelector('[data-act=\"hm-addinv\"]')")
    if has:
        pg.click('[data-act="hm-addinv"] >> nth=0'); W(pg); pg.type('#hm-vendor', 'Test Hardware'); W(pg)
        ck(E(pg, "document.querySelector('#hm-paid').value") == 'full' and E(pg, "document.querySelector('#hm-method').value") == 'Amex' and not E(pg, "document.querySelector('#hm-mw').hidden"), 'Home "Add a vendor invoice": Paid in full and Amex prefilled for that vendor')
    else:
        ck(True, 'Home quick add not on this build (skipped)')
    pg.close()

    # ---------- 5. layout: 375/390/768/1300 light and dark ----------
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            pg = page(w, dark); openLine(pg); pg.click('#pbody [data-act="pw-receipt"]'); W(pg)
            typ(pg, '#in-vendor', 'Test Hardware'); typ(pg, '#in-amt', '1245678.10')
            r = E(pg, LAYOUT)
            tag = '%d%s' % (w, 'd' if dark else '')
            ck(not r['hs'] and not r['small'] and not r['cut'] and not r['over'], 'form %s: no sideways scroll, taps >= 44px, nothing cut %r' % (tag, r))
            pg.query_selector('#pbody .addbox').screenshot(path=os.path.join(SHOTS, 'form-%s.png' % tag))
            pg.click('#pbody [data-act="p-invadd"]'); W(pg, 400)
            if E(pg, "!document.querySelector('#qmodal').hidden"): pg.click('#qmok'); W(pg, 400)  # B5: "Is $1,245,678.10 right?"
            r = E(pg, LAYOUT)
            ck(not r['hs'] and not r['small'] and not r['cut'] and not r['over'], 'cards %s: no sideways scroll, taps >= 44px, money not cut %r' % (tag, r))
            c = pg.query_selector('#pbody .pb-ic.pw-new') or pg.query_selector('#pbody .pb-ic') or pg.query_selector('#pbody .mio-row.pw-new')  # phones: Activity list (redesign batch refund)
            c.screenshot(path=os.path.join(SHOTS, 'card-%s.png' % tag))
            o = pg.query_selector('#pbody [data-act="pw-full"]')
            if o and w in (375, 1300):
                o.scroll_into_view_if_needed()
                o.evaluate("e=>e.closest('.pb-ic,.mio-row').setAttribute('data-shot','1')")
                pg.query_selector('#pbody [data-shot]').screenshot(path=os.path.join(SHOTS, 'owed-%s.png' % tag))
                o.click(); W(pg); r2 = E(pg, """()=>{const q=document.querySelector('#qmodal .mbox');const s=[];q.querySelectorAll('button,input,select').forEach(e=>{const r=e.getBoundingClientRect();if(e.offsetParent&&r.height<43.5)s.push(e.id||e.textContent)});return {hs:document.documentElement.scrollWidth>innerWidth+1,s,over:q.scrollWidth>q.clientWidth+1}}""")
                ck(not r2['hs'] and not r2['s'] and not r2['over'], 'Paid in full question %s fits, taps >= 44px %r' % (tag, r2))
                pg.query_selector('#qmodal .mbox').screenshot(path=os.path.join(SHOTS, 'q-%s.png' % tag))
            pg.close()

    ck(not errs, 'no page errors %r' % errs[:3])
    br.close()
print('%d passed, %d failed' % (ok, len(bad)))
if bad: print('FAILED:', bad); sys.exit(1)
print('ALL PASSED')
