"""Bug log batch "money" (B5 B10 B13 U1 U2 U3 U4 U6 U11 U14): money boxes, Invoices and payments forms.
One section per bug id. usage: python3 tests/fix_money_test.py [app.html]
(run it against the unfixed app to see the checks fail: python3 tests/fix_money_test.py /path/to/old/index.html)"""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
from playwright.sync_api import sync_playwright
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
SHOTS = os.path.join(paths.OUT, 'fix_money'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n, d=''):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n, d)

LINE_ID = "()=>{const v=curVerOf(curBud());return Object.fromEntries(v.items.map(i=>[i.name,i.id]))}"
IT = "()=>{const {it}=payCtx();return JSON.parse(JSON.stringify({act:it.act,amt:it.amt,invs:it.invs||[],pays:it.pays||[]}))}"
TOAST = "()=>[...document.querySelectorAll('#toasts .toast')].map(t=>({w:t.classList.contains('warn'),t:t.textContent}))"

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=1300, dark=False, h=900, hash='#budget'):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + APP + hash); pg.wait_for_timeout(900)
        if dark: pg.evaluate("document.documentElement.dataset.theme='dark'")
        return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=250: pg.wait_for_timeout(t)
    def openLine(pg, name):
        ids = E(pg, LINE_ID); E(pg, "id=>openPay(id)", ids[name]); W(pg, 350)
    def clearToasts(pg): E(pg, "document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
    def invForm(pg):
        if not pg.query_selector('#in-amt'): pg.click('#pbody [data-act="p-showinv"]'); W(pg)
    def payForm(pg):
        if not pg.query_selector('#pn-amt'): pg.click('#pbody [data-act="p-showpay"]'); W(pg)
    def section(name, fn):
        print('--', name)
        try: fn()
        except Exception as e:
            traceback.print_exc(limit=1); ck(False, name + ': ran to the end', str(e)[:200])

    # ---------------- B5: one money parser; junk refused with a warning, never saved as another figure ----------------
    def b5():
        pg = page(); openLine(pg, 'Engineering review')
        for raw in ['1500,50', '1.5k', '2.000,00', '12abc', '(100)', 'abc']:
            invForm(pg); clearToasts(pg); before = E(pg, IT)
            pg.fill('#in-vendor', 'Fix Test Co'); pg.fill('#in-amt', raw); pg.click('#pbody [data-act="p-invadd"]'); W(pg)
            after = E(pg, IT); t = E(pg, TOAST)
            ck(len(after['invs']) == len(before['invs']), 'B5 invoice %r is refused (nothing saved)' % raw, [x['amt'] for x in after['invs'][len(before['invs']):]])
            ck(any(x['w'] and 'dot for cents' in x['t'] for x in t), 'B5 invoice %r: warning "Use ... a dot for cents, e.g. 1500.50"' % raw, t)
            ck(E(pg, "document.querySelector('#in-amt')&&document.querySelector('#in-amt').getAttribute('aria-invalid')") == 'true', 'B5 invoice %r: the amount box is marked' % raw)
        for raw, want in [('1,500.50', 1500.5), ('$2,000', 2000), ('10.555', 10.56), ('750', 750)]:
            invForm(pg); before = E(pg, IT)
            pg.fill('#in-vendor', 'Fix Test Co'); pg.fill('#in-amt', raw); pg.click('#pbody [data-act="p-invadd"]'); W(pg)
            new = E(pg, IT)['invs'][len(before['invs']):]
            ck(len(new) == 1 and abs(new[0]['amt'] - want) < 0.001, 'B5 valid invoice %r saves %s' % (raw, want), new)
        payForm(pg); clearToasts(pg); before = E(pg, IT)
        pg.select_option('#pn-inv', ''); pg.fill('#pn-amt', '1500,50'); pg.click('#pbody [data-act="p-add"]'); W(pg)
        ck(len(E(pg, IT)['pays']) == len(before['pays']), 'B5 payment "1500,50" refused')
        ck(any(x['w'] and 'dot for cents' in x['t'] for x in E(pg, TOAST)), 'B5 payment: warning shown')
        pg.fill('#pn-amt', '1,234.56'); pg.click('#pbody [data-act="p-add"]'); W(pg)
        new = E(pg, IT)['pays'][len(before['pays']):]
        ck(len(new) == 1 and abs(new[0]['amt'] - 1234.56) < 0.001, 'B5 payment "1,234.56" saves 1234.56', new)
        # very large: asks "Is $X right?" first
        invForm(pg); before = E(pg, IT)
        pg.fill('#in-vendor', 'Fix Test Co'); pg.fill('#in-amt', '2500000'); pg.click('#pbody [data-act="p-invadd"]'); W(pg)
        q = E(pg, "!document.querySelector('#qmodal').hidden&&document.querySelector('#qmt').textContent")
        ck(q and 'Is $2,500,000.00 right?' in q, 'B5 a very large amount asks "Is $2,500,000.00 right?"', q)
        if q:
            pg.click('#qmodal [data-act="q-cancel"]'); W(pg)
            ck(len(E(pg, IT)['invs']) == len(before['invs']), 'B5 Cancel: nothing added')
            pg.click('#pbody [data-act="p-invadd"]'); W(pg); pg.click('#qmok'); W(pg)
            new = E(pg, IT)['invs'][len(before['invs']):]
            ck(len(new) == 1 and new[0]['amt'] == 2500000, 'B5 Yes: added as typed', new)
        pg.close()
        # budget line box
        pg = page(); ids = E(pg, LINE_ID); iid = ids['Stairs']
        sel = '#v-budget input[data-b="item:%s:amt"]' % iid
        amt0 = E(pg, "id=>curVerOf(curBud()).items.find(i=>i.id===id).amt", iid)
        for raw in ['1500,50', '1.5k', '12abc']:
            clearToasts(pg); pg.fill(sel, raw); pg.press(sel, 'Tab'); W(pg, 350)
            a = E(pg, "id=>curVerOf(curBud()).items.find(i=>i.id===id).amt", iid)
            ck(a == amt0, 'B5 budget line %r refused (amount stays %s)' % (raw, amt0), a)
            ck(any(x['w'] and 'dot for cents' in x['t'] for x in E(pg, TOAST)), 'B5 budget line %r: warning' % raw)
        pg.fill(sel, '2,345.5'); pg.press(sel, 'Tab'); W(pg, 350)
        ck(E(pg, "id=>curVerOf(curBud()).items.find(i=>i.id===id).amt", iid) == 2345.5, 'B5 budget line "2,345.5" saves 2345.5')
        pg.fill(sel, '900000'); pg.press(sel, 'Tab'); W(pg, 350)
        ck(E(pg, "!document.querySelector('#qmodal').hidden") and E(pg, "id=>curVerOf(curBud()).items.find(i=>i.id===id).amt", iid) == 2345.5, 'B5 budget line 900000 asks first, not saved yet')
        if E(pg, "!document.querySelector('#qmodal').hidden"):
            pg.click('#qmok'); W(pg, 400)
            ck(E(pg, "id=>curVerOf(curBud()).items.find(i=>i.id===id).amt", iid) == 900000, 'B5 budget line: Yes saves 900000')
        # shared parser rules
        P = E(pg, "()=>window.__fm?['1,234.50','$ 1 234.5','-200','.5','5.','1,23','1500,50','1e5','+5','1,2345','−75'].map(x=>{const r=__fm.parse(x);return r.ok?r.v:null}):null")
        ck(P == [1234.5, 1234.5, -200, 0.5, 5, None, None, None, None, None, -75], 'B5 parser: accepts digits, one dot, proper thousands commas, minus; refuses the rest', P)
        pg.close()
        # Home quick add
        pg = page(hash='#home'); pg.click('[data-act="hm-addinv"]'); W(pg)
        n0 = E(pg, "()=>__co.allInvs().length")
        ids = E(pg, LINE_ID); pg.select_option('#hm-line', ids['Stairs']); pg.fill('#hm-vendor', 'Home Fix Co'); pg.fill('#hm-amt', '1500,50')
        pg.click('[data-act="hm-addsave"]:not([data-more])'); W(pg)
        ck(E(pg, "()=>__co.allInvs().length") == n0 and 'dot for cents' in E(pg, "document.querySelector('#hm-err').textContent"), 'B5 Home "Add a vendor invoice" refuses "1500,50"')
        ck(E(pg, "document.querySelector('#hm-amt').getAttribute('aria-invalid')") == 'true', 'B5 Home: amount box marked')
        pg.close()
    section('B5', b5)

    # ---------------- B10: editing a payment or invoice: same checks as Add, rounded to cents ----------------
    def b10():
        pg = page(); openLine(pg, 'Permit fees')
        it = E(pg, IT); py = it['pays'][0]; iv = it['invs'][0]
        pg.click('#pbody [data-act="p-payedit"][data-id="%s"]' % py['id']); W(pg)
        s = '#pbody input[data-pay="%s:amt"]' % py['id']
        for raw in ['abc', '(100)', '0']:
            clearToasts(pg); pg.fill(s, raw); pg.press(s, 'Tab'); W(pg)
            a = [x for x in E(pg, IT)['pays'] if x['id'] == py['id']][0]['amt']
            ck(a == py['amt'], 'B10 edit payment %r refused (stays %s)' % (raw, py['amt']), a)
            ck(any(x['w'] for x in E(pg, TOAST)), 'B10 edit payment %r: warning' % raw, E(pg, TOAST))
        pg.click('#pbody [data-act="p-done"]'); W(pg)
        ck(pg.query_selector(s) is not None, 'B10 Done waits while the amount is refused')
        pg.fill(s, '10.555'); pg.press(s, 'Tab'); W(pg)
        a = [x for x in E(pg, IT)['pays'] if x['id'] == py['id']][0]['amt']
        ck(a == 10.56, 'B10 edit payment "10.555" rounds to 10.56', a)
        if pg.query_selector('#pbody [data-act="p-done"]'): pg.click('#pbody [data-act="p-done"]'); W(pg)
        pg.click('#pbody [data-act="p-invedit"][data-id="%s"]' % iv['id']); W(pg)
        s = '#pbody input[data-inv="%s:vendor"]' % iv['id']; clearToasts(pg)
        pg.fill(s, '  '); pg.press(s, 'Tab'); W(pg)
        v = [x for x in E(pg, IT)['invs'] if x['id'] == iv['id']][0]['vendor']
        ck(v == iv['vendor'], 'B10 blank vendor refused (stays %r)' % iv['vendor'], v)
        ck(any(x['w'] and 'who the invoice is from' in x['t'] for x in E(pg, TOAST)), 'B10 blank vendor: warning')
        s = '#pbody input[data-inv="%s:amt"]' % iv['id']; pg.fill(s, 'abc'); pg.press(s, 'Tab'); W(pg)
        ck([x for x in E(pg, IT)['invs'] if x['id'] == iv['id']][0]['amt'] == iv['amt'], 'B10 edit invoice "abc" refused')
        pg.close()
    section('B10', b10)

    # ---------------- B13: Home quick add keeps Paid in full when the Budget is changed ----------------
    def b13():
        pg = page(hash='#home')
        E(pg, "()=>{const s=__co.store();const b=JSON.parse(JSON.stringify(s.budgets[0]));b.id='b-two';b.name='Second budget';b.versions.forEach(v=>v.items.forEach(i=>{i.id='t2-'+i.id;i.invs=[];i.pays=[];i.act=0;}));s.budgets.push(b);}")
        pg.click('[data-act="hm-addinv"]'); W(pg)
        pg.fill('#hm-vendor', 'B13 Vendor'); pg.fill('#hm-amt', '321'); pg.select_option('#hm-paid', 'full'); W(pg, 100); pg.select_option('#hm-method', 'E-transfer')
        pg.select_option('#hm-bud', 'b-two'); W(pg)
        ck(E(pg, "document.querySelector('#hm-paid').value") == 'full' and E(pg, "document.querySelector('#hm-method').value") == 'E-transfer', 'B13 Paid in full and E-transfer kept after changing the Budget')
        pg.select_option('#hm-line', index=1); pg.click('[data-act="hm-addsave"]:not([data-more])'); W(pg)
        r = E(pg, "()=>{const b=__co.store().budgets.find(x=>x.id==='b-two');for(const v of b.versions)for(const i of v.items){const iv=(i.invs||[]).find(x=>x.vendor==='B13 Vendor');if(iv)return {iv,p:(i.pays||[]).filter(y=>y.inv===iv.id)};}return null}")
        ck(r and len(r['p']) == 1 and r['p'][0]['method'] == 'E-transfer' and r['p'][0]['amt'] == 321, 'B13 saved as paid by E-transfer (not owed)', r)
        pg.close()
    section('B13', b13)

    # ---------------- U1: Refund / credit note switch (no minus key on iPhone keypads) ----------------
    def u1():
        pg = page(); openLine(pg, 'Engineering review'); payForm(pg); before = E(pg, IT)
        ck(E(pg, "!!document.querySelector('#pn-refund')"), 'U1 payment form has a "Refund / credit note" box')
        pg.select_option('#pn-inv', ''); pg.fill('#pn-amt', '200')
        if pg.query_selector('#pn-refund'): pg.check('#pn-refund')
        pg.click('#pbody [data-act="p-add"]'); W(pg)
        new = E(pg, IT)['pays'][len(before['pays']):]
        ck(len(new) == 1 and new[0]['amt'] == -200 and new[0]['method'] == 'Refund / credit', 'U1 ticked: saved as -200, method "Refund / credit" (as a typed minus did)', new)
        ck('Refund' in E(pg, "document.querySelector('#pbody').textContent"), 'U1 shows with the Refund badge')
        invForm(pg); before = E(pg, IT)
        ck(E(pg, "!!document.querySelector('#in-refund')"), 'U1 invoice form has the box too')
        pg.fill('#in-vendor', 'Credit Co'); pg.fill('#in-amt', '300')
        if pg.query_selector('#in-refund'): pg.check('#in-refund')
        pg.click('#pbody [data-act="p-invadd"]'); W(pg)
        new = E(pg, IT)['invs'][len(before['invs']):]
        ck(len(new) == 1 and new[0]['amt'] == -300, 'U1 invoice ticked: saved as a -300 credit note', new)
        ck(abs(E(pg, IT)['act'] - (before['act'] - 300)) < 0.005, 'U1 Invoiced total goes down by 300')
        ck('Credit note' in E(pg, "document.querySelector('#pbody').textContent"), 'U1 shows as a Credit note')
        # a typed minus still works, box unticked
        payForm(pg); before = E(pg, IT); pg.select_option('#pn-inv', ''); pg.fill('#pn-amt', '-50'); pg.click('#pbody [data-act="p-add"]'); W(pg)
        new = E(pg, IT)['pays'][len(before['pays']):]
        ck(len(new) == 1 and new[0]['amt'] == -50, 'U1 a typed minus amount still works', new)
        # only the box is clickable
        payForm(pg)
        if pg.query_selector('#pn-refund'):
            bb = pg.query_selector('.fm-chk small').bounding_box(); pg.mouse.click(bb['x'] + bb['width'] - 10, bb['y'] + bb['height'] / 2); W(pg, 100)
            ck(not E(pg, "document.querySelector('#pn-refund').checked"), 'U1 clicking the words does not tick the box')
        pg.close()
        # Home quick add
        pg = page(hash='#home'); pg.click('[data-act="hm-addinv"]'); W(pg)
        ck(E(pg, "!!document.querySelector('#hm-refund')"), 'U1 Home "Add a vendor invoice" has the box')
        pg.close()
    section('U1', u1)

    # ---------------- U2: "+ Pay" fills the box with the real amount; no separate "Pay remaining" ----------------
    def u2():
        pg = page(); openLine(pg, 'Glass work'); it = E(pg, IT); iv = it['invs'][0]
        pg.click('#pbody [data-act="p-invpay"][data-id="%s"]' % iv['id']); W(pg)
        v = E(pg, "document.querySelector('#pn-amt').value")
        ck(v == '%.2f' % iv['amt'], 'U2 + Pay fills the amount with what is left (%.2f)' % iv['amt'], v)
        ck(E(pg, "document.activeElement.id==='pn-amt'&&document.activeElement.selectionStart===0&&document.activeElement.selectionEnd===document.activeElement.value.length"), 'U2 the amount is selected (typing replaces it)')
        ck(not E(pg, "!!document.querySelector('#pn-rest')"), 'U2 no separate "Pay remaining" button')
        E(pg, "requestClose('pmodal')"); W(pg)
        ck(E(pg, "document.querySelector('#dmodal').hidden&&document.querySelector('#pmodal').hidden"), 'U2 the filled-in amount is not "something typed": Close does not ask')
        E(pg, "id=>openPay(id)", E(pg, LINE_ID)['Glass work']); W(pg, 300); pg.click('#pbody [data-act="p-invpay"][data-id="%s"]' % iv['id']); W(pg)
        pg.click('#pbody [data-act="p-add"]'); W(pg)
        new = E(pg, IT)['pays']
        ck(len(new) == 1 and abs(new[0]['amt'] - iv['amt']) < 0.005 and new[0]['inv'] == iv['id'], 'U2 Add payment pays it in full', new)
        pg.close()
    section('U2', u2)

    # ---------------- U3: + Add payment picks the oldest invoice with money owing ----------------
    def u3():
        pg = page(); openLine(pg, 'Stairs'); it = E(pg, IT); iv = it['invs'][0]
        pg.click('#pbody [data-act="p-showpay"]'); W(pg)
        ck(E(pg, "document.querySelector('#pn-inv').value") == iv['id'], 'U3 + Add payment picks the unpaid invoice')
        pg.fill('#pn-amt', '5000'); pg.click('#pbody [data-act="p-add"]'); W(pg)
        new = E(pg, IT)['pays']
        ck(len(new) == 1 and new[0]['inv'] == iv['id'], 'U3 the payment is tied to it', new)
        pg.close()
    section('U3', u3)

    # ---------------- U4: errors look like warnings, the field is marked with a note under it ----------------
    def u4():
        pg = page(); openLine(pg, 'Engineering review'); invForm(pg); clearToasts(pg)
        pg.fill('#in-amt', '100'); pg.click('#pbody [data-act="p-invadd"]'); W(pg)
        t = E(pg, TOAST)
        ck(any('who the invoice is from' in x['t'] for x in t) and all(x['w'] for x in t if 'who the invoice' in x['t']), 'U4 "Enter who the invoice is from" is a warning, not the teal bubble', t)
        ck(E(pg, "document.querySelector('#in-vendor').getAttribute('aria-invalid')") == 'true', 'U4 Vendor box marked red')
        note = E(pg, "(()=>{const x=document.getElementById('in-vendor-x');return x&&!x.hidden&&x.offsetParent?x.textContent:''})()")
        ck('who the invoice is from' in note, 'U4 short note under the Vendor box', note)
        col = E(pg, "getComputedStyle(document.querySelector('#in-vendor').closest('.in')).borderTopColor")
        ck(col and col != 'rgba(0, 0, 0, 0)', 'U4 red border', col)
        pg.fill('#in-vendor', 'x'); W(pg, 100)
        ck(E(pg, "document.querySelector('#in-vendor').getAttribute('aria-invalid')") is None, 'U4 the mark goes when the box is fixed')
        pg.screenshot(path=os.path.join(SHOTS, 'u4-1300.png'))
        pg.close()
        pg = page(); clearToasts(pg); cat = E(pg, "curVerOf(curBud()).cats[0]")
        pg.fill('#bnewcat', cat); pg.click('[data-act="b-addcat"]'); W(pg)
        t = E(pg, TOAST)
        ck(any(x['w'] and 'already in this budget' in x['t'] for x in t), 'U4 "already in this budget" is a warning', t)
        ck(E(pg, "document.querySelector('#bnewcat').getAttribute('aria-invalid')") == 'true', 'U4 New category box marked')
        pg.close()
    section('U4', u4)

    # ---------------- U6: plain Delete / Cancel for small things ----------------
    def u6():
        pg = page(); openLine(pg, 'Permit fees'); it = E(pg, IT); py = it['pays'][0]
        pg.click('#pbody [data-act="p-payedit"][data-id="%s"]' % py['id']); W(pg); pg.click('#pbody [data-act="p-del"]'); W(pg)
        ck(E(pg, "!document.querySelector('#cmodal').hidden&&!document.querySelector('#cmok').disabled&&!document.querySelector('#cmtype').offsetParent"), 'U6 deleting one payment: plain Delete / Cancel (no typing)')
        pg.click('#cmok'); W(pg)
        ck(len(E(pg, IT)['pays']) == len(it['pays']) - 1, 'U6 Delete removes the payment')
        E(pg, "requestClose('pmodal')"); W(pg)
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg)
        ids = E(pg, LINE_ID)
        pg.click('#v-budget [data-act="b-delitem"][data-id="%s"]' % ids['Engineering']); W(pg)
        ck(E(pg, "!document.querySelector('#cmodal').hidden&&!document.querySelector('#cmok').disabled&&!document.querySelector('#cmtype').offsetParent"), 'U6 deleting a $0 line: plain Delete')
        pg.click('#cmodal [data-act="c-cancel"]'); W(pg)
        pg.click('#v-budget [data-act="b-delitem"][data-id="%s"]' % ids['Framing']); W(pg)
        ck(E(pg, "!document.querySelector('#cmodal').hidden&&document.querySelector('#cmok').disabled&&!!document.querySelector('#cmtype').offsetParent"), 'U6 a line with money still needs "delete" typed')
        pg.click('#cmodal [data-act="c-cancel"]'); W(pg)
        pg.close()
    section('U6', u6)

    # ---------------- U11: the Invoices and payments window fits the visible screen on phones ----------------
    def u11():
        for w in (375, 390):
            pg = page(w=w, h=700); openLine(pg, 'Landscaping')
            E(pg, "document.documentElement.style.setProperty('--fm-vvh','520px')"); W(pg, 300)
            r = E(pg, "(()=>{const b=document.querySelector('#pmodal .mbox').getBoundingClientRect();return {t:b.top,b:b.bottom,h:b.height}})()")
            ck(r['b'] <= 700.5 and r['b'] >= 699 and r['h'] <= 521, 'U11 %d: window sits on the bottom and fits the visible height (Safari bar shown)' % w, r)
            pg.close()
    section('U11', u11)

    # ---------------- U14: small gaps ----------------
    def u14():
        pg = page(); openLine(pg, 'Engineering review'); payForm(pg); before = E(pg, IT)
        pg.select_option('#pn-inv', ''); pg.fill('#pn-amt', '12'); pg.press('#pn-amt', 'Enter'); W(pg)
        ck(len(E(pg, IT)['pays']) == len(before['pays']) + 1, 'U14 Go/Enter in the amount adds the payment')
        E(pg, "requestClose('pmodal')"); W(pg)
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg)
        n = E(pg, "curVerOf(curBud()).cats.length"); pg.fill('#bnewcat', 'Zz test cat'); pg.press('#bnewcat', 'Enter'); W(pg)
        q = E(pg, "!document.querySelector('#qmodal').hidden&&document.querySelector('#qmt').textContent")
        ck(q and 'for all budgets' in q, 'U14 Enter on a new category name asks the same "... for all budgets?" question as Add (B11)', q)
        if q: pg.click('#qmok'); W(pg)
        ck(E(pg, "curVerOf(curBud()).cats.length") == n + 1, 'U14 Go/Enter in New category adds it')
        ids = E(pg, LINE_ID)
        lab = E(pg, "id=>{const i=document.querySelector('#v-budget input[data-b=\"item:'+id+':amt\"]');return i&&i.getAttribute('aria-label')}", ids['Stairs'])
        ck(lab and lab != 'amt' and 'amount' in lab.lower(), 'U14 amount box is read as "%s", not "amt"' % lab)
        txt = E(pg, "document.querySelector('#vmodal')?document.querySelector('#vmodal').textContent:document.body.innerHTML")
        ck('amount, actual, note' not in txt, 'U14 New version window no longer says "actual"')
        E(pg, "localStorage.removeItem('ec-paynow')")
        pg.close()
        pg = page(); openLine(pg, 'Glass work'); pg.click('#pbody [data-act="pw-receipt"]'); W(pg)
        ck(E(pg, "document.querySelector('#pw-method').value") == 'Cheque', 'U14 Paid receipt defaults to Cheque like payments (no memory yet)')
        pg.close()
        pg = page(hash='#home'); pg.click('[data-act="hm-addinv"]'); W(pg); pg.select_option('#hm-paid', 'full'); W(pg, 100)
        ck(E(pg, "document.querySelector('#hm-method').value") == 'Cheque', 'U14 Home Paid in full defaults to Cheque')
        pg.close()
    section('U14', u14)

    # ---------------- layout: 375 / 390 / 768 / 1300, light and dark ----------------
    def layout():
        for w in (375, 390, 768, 1300):
            for dark in (False, True):
                tag = '%d-%s' % (w, 'dark' if dark else 'light')
                pg = page(w=w, h=800, dark=dark); openLine(pg, 'Glass work')
                pg.click('#pbody [data-act="p-showpay"]'); W(pg)
                pg.fill('#pn-amt', '12abc'); pg.click('#pbody [data-act="p-add"]'); W(pg)
                r = E(pg, """(()=>{const o={hs:document.documentElement.scrollWidth>innerWidth+1,small:[],cut:[]};
                  document.querySelectorAll('#pbody .fm-chk input,#pbody .addbox button,#pbody .addbox input,#pbody .addbox select').forEach(e=>{if(!e.offsetParent)return;const r=e.getBoundingClientRect();if(r.height<43.5&&r.width)o.small.push((e.id||e.textContent).slice(0,20)+':'+Math.round(r.height))});
                  document.querySelectorAll('#pbody .tile .v,#pbody .fm-x,#pbody .pb-mo').forEach(e=>{if(e.offsetParent&&e.scrollWidth>e.clientWidth+1)o.cut.push(e.textContent.slice(0,30))});
                  const x=document.getElementById('pn-amt-x');o.note=x&&!x.hidden&&x.offsetParent?x.textContent:'';return o})()""")
                ck(not r['hs'] and not r['small'] and not r['cut'] and 'dot for cents' in r['note'], 'layout %s: no side scroll, taps >= 44px, no cut money, note under the box' % tag, r)
                el = pg.query_selector('#pbody .addbox')
                if el: el.screenshot(path=os.path.join(SHOTS, 'payform-%s.png' % tag))
                pg.screenshot(path=os.path.join(SHOTS, 'pay-%s.png' % tag))
                pg.close()
    section('layout', layout)

    ck(not errs, 'no page errors', errs[:3])
    br.close()
print('%d / %d' % (ok, ok + len(bad)))
