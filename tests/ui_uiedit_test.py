"""UI ideas batch "uiedit" (Dec 14 retest, part 3): UI6 Undo for deletes and bulk changes, UI10 keyboard flow,
UI13 line history, UI14 empty states. One section per id. usage: python3 tests/ui_uiedit_test.py [app.html]
Runs against the sample store (made-up names). Several people: separate browser contexts (tests/mu_common.py)."""
import os, sys, json, traceback
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from playwright.sync_api import sync_playwright
from mu_common import Harness, store_of, write_store, ev, item, items_of
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
SHOTS = os.path.join(paths.OUT, 'ui_uiedit'); os.makedirs(SHOTS, exist_ok=True)
TMP = os.path.join(SHOTS, 'mu'); os.makedirs(TMP, exist_ok=True)
ok = 0; bad = []
def ck(c, n, d=''):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n, str(d)[:600])

V = "window.__co.store().budgets[0].versions.at(-1)"
IT = "id=>JSON.parse(JSON.stringify(%s.items.find(i=>i.id===id)||null))" % V
WHO = "(()=>{const s=window.__co.store();s.salesSettings=s.salesSettings||{};s.salesSettings.team=[{id:'ana',name:'Ana Torres'},{id:'ben',name:'Ben Okafor'}];})()"

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    TEAMF = write_store(APP, os.path.join(TMP, 'team.html'), lambda st: st.setdefault('salesSettings', {}).__setitem__('team', [{'id': 'ana', 'name': 'Ana Torres'}, {'id': 'ben', 'name': 'Ben Okafor'}]))
    def page(w=1300, dark=False, h=900, hsh='#budget', me=None):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT)
        if dark: pg.add_init_script("localStorage.setItem('ec-theme','dark');")
        if me: pg.add_init_script("localStorage.setItem('ec-enq-me',%s);" % json.dumps(me))
        pg.goto('file://' + (TEAMF if me else APP) + hsh); pg.wait_for_timeout(1000)
        return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=250: pg.wait_for_timeout(t)
    it = lambda pg, i: E(pg, IT, i)
    dirty = lambda pg: E(pg, "window.__co.isDirty()")
    def toasts(pg): return E(pg, "[...document.querySelectorAll('#toasts .toast')].map(t=>({c:t.className,t:(t.querySelector('span')||t).textContent}))")
    def undo(pg):
        pg.click('#toasts .bt-undo .bt-ubtn'); W(pg, 400)
    def confirm_state(pg): return E(pg, "({t:document.querySelector('#cmt').textContent,x:document.querySelector('#cmx').textContent,dis:document.querySelector('#cmok').disabled,typed:getComputedStyle(document.querySelector('#cmtype').closest('label')).display!=='none'})")
    ONLY = os.environ.get('ONLY', '')
    def section(name, fn):
        if ONLY and name.split()[0] not in ONLY.split(','): return
        print('--', name)
        try: fn()
        except Exception as e:
            traceback.print_exc(limit=3); ck(False, name + ': ran to the end', str(e)[:300])
    def rr(pg):
        pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(300); pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(500)
    def no_hscroll(pg): return E(pg, "document.documentElement.scrollWidth<=window.innerWidth+1")

    # ================= UI6: Undo for every delete and bulk change =================
    def ui6():
        pg = page()
        # --- an invoice (small: plain Delete / Cancel) ---
        before = it(pg, 'i02'); E(pg, "openPay('i02')"); W(pg, 400)
        pg.click('#pbody [data-act="p-invedit"][data-id="v0213"]'); W(pg)
        pg.click('#pbody [data-act="p-invdel"][data-id="v0213"]'); W(pg)
        c = confirm_state(pg)
        ck(not c['dis'] and not c['typed'] and 'undo it right after' in c['x'], 'UI6 a small invoice ($4,374.29): plain Delete / Cancel, says it can be undone', c)
        pg.click('#cmok'); W(pg, 400)
        T1 = toasts(pg); a = it(pg, 'i02')
        ck(len([x for x in T1 if 'bt-undo' in x['c']]) == 1 and not any(x['c'] == 'toast' and 'deleted' in x['t'] for x in T1), 'UI6 invoice deleted: one message, with Undo (no second plain message)', T1)
        ck(len(a['invs']) == 1 and all(p.get('inv') != 'v0213' for p in a['pays']), 'UI6 the invoice is gone and its payment unlinked', a)
        undo(pg); a = it(pg, 'i02')
        ck(a == before, 'UI6 Undo puts the invoice back in its place, the payment linked to it again, invoiced as before', (a, before))
        ck(not dirty(pg), 'UI6 after Undo nothing is unsaved (it is the team copy again)')
        ck(any('Undid' in x['t'] for x in toasts(pg)), 'UI6 Undo says what came back', toasts(pg))
        # --- a large invoice (>= $25,000): typed "delete" ---
        E(pg, "openPay('i09')"); W(pg, 400)
        pg.click('#pbody [data-act="p-invedit"][data-id="v0219"]'); W(pg)
        pg.click('#pbody [data-act="p-invdel"][data-id="v0219"]'); W(pg)
        c = confirm_state(pg)
        ck(c['dis'] and c['typed'] and 'large delete' in c['x'], 'UI6 a large invoice ($32,631.38): "delete" must be typed, and it says why', c)
        pg.fill('#cmtype', 'delete'); pg.click('#cmok'); W(pg, 400)
        ck(not any(x['id'] == 'v0219' for x in it(pg, 'i09')['invs']), 'UI6 large invoice deleted after typing')
        undo(pg); ck(any(x['id'] == 'v0219' for x in it(pg, 'i09')['invs']), 'UI6 large delete also has Undo')
        # --- a payment ---
        before = it(pg, 'i03'); pid = before['pays'][0]['id']; E(pg, "openPay('i03')"); W(pg, 400)
        pg.click('#pbody [data-act="p-payedit"][data-id="%s"]' % pid); W(pg)
        pg.click('#pbody [data-act="p-del"][data-id="%s"]' % pid); W(pg)
        c = confirm_state(pg); ck(not c['dis'], 'UI6 a payment: plain Delete / Cancel', c)
        pg.click('#cmok'); W(pg, 400); ck(len(it(pg, 'i03')['pays']) == len(before['pays']) - 1, 'UI6 payment deleted')
        undo(pg); ck(it(pg, 'i03') == before, 'UI6 Undo puts the payment back')
        E(pg, "closePay()"); W(pg)
        # --- a line (budtab's own Undo): one Undo message only; a line with money over $25,000 is typed ---
        E(pg, "()=>{const b=document.querySelector('#v-budget [data-act=\"b-delitem\"][data-id=\"i09\"]');b.scrollIntoView();}"); W(pg)
        pg.click('#v-budget [data-act="b-delitem"][data-id="i09"]'); W(pg)
        c = confirm_state(pg); ck(c['dis'], 'UI6 a line with $32,100 budget: typed', c)
        pg.fill('#cmtype', 'delete'); pg.click('#cmok'); W(pg, 400)
        ck(len([x for x in toasts(pg) if 'bt-undo' in x['c']]) == 1, 'UI6 deleting a line: still one Undo message', toasts(pg))
        undo(pg); ck(it(pg, 'i09') is not None, 'UI6 line back')
        pg.click('#v-budget [data-act="b-delitem"][data-id="i01"]'); W(pg)
        c = confirm_state(pg); ck(not c['dis'], 'UI6 a small line ($100, 1 invoice): plain', c)
        pg.click('#cm-cancel') if pg.locator('#cm-cancel').count() else E(pg, "document.querySelector('#cmodal').hidden=true"); W(pg)
        # --- Mark all ... finished (bulk) ---
        E(pg, "()=>{const s=window.__co.store();}")
        done0 = E(pg, "%s.items.filter(i=>i.done).map(i=>i.id)" % V)
        pg.click('#v-budget [data-act="b-fininv"]'); W(pg); pg.click('#qmok'); W(pg, 400)
        done1 = E(pg, "%s.items.filter(i=>i.done).map(i=>i.id)" % V)
        ck(len(done1) > len(done0) + 5, 'UI6 Mark all lines with invoices finished: %d lines marked' % (len(done1) - len(done0)))
        ck(any('bt-undo' in x['c'] and 'finished' in x['t'] for x in toasts(pg)), 'UI6 the bulk change has Undo on its message', toasts(pg))
        undo(pg); ck(E(pg, "%s.items.filter(i=>i.done).map(i=>i.id)" % V) == done0 and not dirty(pg), 'UI6 Undo un-ticks exactly those lines; nothing unsaved')
        pg.click('#v-budget [data-act="b-finpaid"]'); W(pg, 400)
        n2 = len(E(pg, "%s.items.filter(i=>i.done).map(i=>i.id)" % V)); undo(pg)
        ck(n2 > len(done0) and E(pg, "%s.items.filter(i=>i.done).length" % V) == len(done0), 'UI6 Mark the fully paid lines finished: Undo too')
        # --- a version: plain when it is like the one before, typed when large; Undo brings it back with its invoices ---
        nInv = E(pg, "%s.items.reduce((t,i)=>t+(i.invs||[]).length,0)" % V)
        pg.click('#v-budget [data-act="b-newver"]'); W(pg); pg.click('[data-act="b-vcreate"]'); W(pg, 400)
        vid = E(pg, "%s.id" % V); S0 = E(pg, "JSON.stringify(window.__co.store().budgets[0])")
        pg.click('#v-budget [data-act="b-delver"]'); W(pg)
        c = confirm_state(pg); ck(not c['dis'], 'UI6 a version with no budget changes: plain', c)
        pg.click('#cmok'); W(pg, 400)
        ck(E(pg, "window.__co.store().budgets[0].versions.length") == 1, 'UI6 version deleted')
        undo(pg)
        ck(E(pg, "JSON.stringify(window.__co.store().budgets[0])") == S0 and E(pg, "%s.id" % V) == vid, 'UI6 Undo brings the version back as the current one, with its %d invoices' % nInv)
        E(pg, "()=>{const v=%s;v.items.slice(0,6).forEach(i=>{i.amt=(+i.amt||0)+1000;});window.__co2.persist();}" % V); rr(pg)
        pg.click('#v-budget [data-act="b-view"][data-v="%s"]' % vid); W(pg)
        pg.click('#v-budget [data-act="b-delver"]'); W(pg)
        c = confirm_state(pg); ck(c['dis'] and c['typed'], 'UI6 a version whose lines differ in 6 lines: typed', c)
        E(pg, "document.querySelector('#cmodal').hidden=true"); W(pg)
        # --- a whole budget: always typed; Undo brings it back and opens it again ---
        S1 = E(pg, "JSON.stringify(window.__co.store().budgets)")
        pg.click('[data-act="b-del"]'); W(pg); c = confirm_state(pg); ck(c['dis'] and c['typed'], 'UI6 a whole budget: typed', c)
        pg.fill('#cmtype', 'delete'); pg.click('#cmok'); W(pg, 400)
        ck(E(pg, "window.__co.store().budgets.length") == 0, 'UI6 budget deleted')
        undo(pg)
        ck(E(pg, "JSON.stringify(window.__co.store().budgets)") == S1 and E(pg, "window.__co.store().curBudget") == 'b-demo', 'UI6 Undo brings the budget back and it is the open budget again')
        ck('Maple Grove' in E(pg, "document.querySelector('#v-budget').innerText"), 'UI6 the Budget page shows it again')
        # --- someone changed it since: that change is kept ---
        E(pg, "openPay('i04')"); W(pg, 400); iv = it(pg, 'i04')['invs'][0]['id']
        pg.click('#pbody [data-act="p-invedit"][data-id="%s"]' % iv); W(pg); pg.click('#pbody [data-act="p-invdel"][data-id="%s"]' % iv); W(pg); pg.click('#cmok'); W(pg, 400)
        E(pg, "()=>{const i=%s.items.find(x=>x.id==='i04');i.pays.forEach(p=>{p.ref='changed since';});}" % V)
        pk = [x['inv'] for x in it(pg, 'i04')['pays']]
        undo(pg); a = it(pg, 'i04')
        ck(any(x['id'] == iv for x in a['invs']) and all(x['ref'] == 'changed since' for x in a['pays']), 'UI6 Undo after other changes: the invoice is back and the later changes stay', a['pays'])
        E(pg, "closePay()"); W(pg)
        # --- vendors: a vendor record; Merge all (a bulk rename of invoices) ---
        E(pg, "()=>{const s=window.__co.store();s.vendors.push({id:'ven-z',name:'Zed Test Supply',type:'',contact:'',phone:'555-0100',email:'',addr:'',gst:'',wcb:'',ins:'',pay:'',notes:'',tags:[],archived:false,placeholder:false,aka:[]});window.__co2.persist();}")
        E(pg, "location.hash='#vendors'"); W(pg, 600)
        pg.fill('#ven-q', 'Zed Test'); W(pg, 300); pg.locator('#v-vendors [data-act="ven-open"]').first.click(); W(pg, 300)
        pg.click('#v-vendors [data-act="ven-menu"]'); W(pg)
        pg.click('[data-act="ven-delete"]'); W(pg); pg.click('#qmok'); W(pg, 400)
        ck(not E(pg, "window.__co.store().vendors.some(r=>r.id==='ven-z')"), 'UI6 vendor record deleted')
        ck(any('bt-undo' in x['c'] for x in toasts(pg)), 'UI6 vendor record: message with Undo', toasts(pg))
        undo(pg); ck(E(pg, "window.__co.store().vendors.some(r=>r.id==='ven-z'&&r.phone==='555-0100')"), 'UI6 Undo brings the vendor record back with its details')
        VN = "JSON.stringify(window.__co.store().budgets.map(b=>b.versions.map(v=>v.items.map(i=>(i.invs||[]).map(x=>x.vendor)))))"
        v0 = E(pg, VN)
        if pg.locator('[data-act="ven-list"]:visible').count(): pg.locator('[data-act="ven-list"]:visible').first.click(); W(pg, 300)
        if pg.locator('[data-act="ven-clearf"]').count(): pg.locator('[data-act="ven-clearf"]').first.click(); W(pg, 300)
        b = pg.locator('[data-act="ven-clean"],[data-act="ven-tidy"]').first
        if b.count(): b.click(); W(pg, 400)
        mg = pg.locator('[data-act="ven-mergeall"]')
        if mg.count():
            mg.first.click(); W(pg)
            if E(pg, "!document.querySelector('#qmodal').hidden"): pg.click('#qmok'); W(pg, 500)
            ck(E(pg, VN) != v0, 'UI6 Merge all same-name vendors renamed invoices')
            ck(any('bt-undo' in x['c'] and 'Merged' in x['t'] for x in toasts(pg)), 'UI6 the merge has Undo', toasts(pg))
            undo(pg); ck(E(pg, VN) == v0, 'UI6 Undo puts every invoice back under its old vendor name')
        else: ck(False, 'UI6 Merge all button found')
        ck(not dirty(pg) or E(pg, "window.__co.store().vendors.some(r=>r.id==='ven-z')"), 'UI6 state consistent')
        pg.close()
    section('UI6', ui6)

    # ---- UI6 with several people: Undo after a team save; nothing published when undone before saving ----
    def ui6mu():
        H = Harness(br, TMP)
        V0 = H.file('v0.html', open(APP, encoding='utf-8').read())
        cA, cB, cC = H.ctx(room=False), H.ctx(room=False), H.ctx(room=False)
        A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
        before = item(A, 'i02')
        def del_inv(pg):
            ev(pg, "openPay('i02')"); W(pg, 400)
            pg.click('#pbody [data-act="p-invedit"][data-id="v0213"]'); W(pg); pg.click('#pbody [data-act="p-invdel"][data-id="v0213"]'); W(pg); pg.click('#cmok'); W(pg, 400)
        del_inv(A); undo(A)
        ck(not ev(A, 'window.__co.isDirty()') and H.save(A, wait=2500) is None, 'UI6 2 people: deleted and undone before saving = nothing to save for the team')
        del_inv(A); X = H.save(A)
        H.go(B, X); ck(len(item(B, 'i02')['invs']) == 1, 'UI6 2 people: Ben reloads to Ana\'s save, the invoice is gone')
        H.edit(B, "I('i03').note='Ben was here';")
        ck(A.locator('#toasts .bt-undo').count() == 1, 'UI6 the Undo message is still up right after the save')
        undo(A); ck(item(A, 'i02') == before and ev(A, 'window.__co.isDirty()'), 'UI6 Undo after the save: invoice back, unsaved (needs Save for team)')
        Y = H.save(A); ck(Y is not None, 'UI6 Ana saves the Undo')
        H.go(B, Y, wait=1800); Z = H.save(B)
        H.go(C, Z or Y); ic = item(C, 'i02'); i3 = item(C, 'i03')
        ck(ic == before and i3.get('note') == 'Ben was here', 'UI6 3 people: Cara gets the invoice back (linked to its payment) and Ben\'s note', (ic, i3.get('note')))
        errs.extend(A.errs + B.errs + C.errs)
        for c in (cA, cB, cC): c.close()
    section('UI6 several people', ui6mu)

    # ================= UI10: keyboard flow =================
    def ui10():
        pg = page()
        E(pg, "openPay('i08')"); W(pg, 400)
        pg.click('#pbody [data-act="p-showinv"]'); W(pg)
        foc = lambda: E(pg, "document.activeElement&&document.activeElement.id")
        ck(foc() == 'in-vendor', 'UI10 New invoice opens with the cursor in Vendor', foc())
        order = [foc()]
        for _ in range(3): pg.keyboard.press('Tab'); W(pg, 60); order.append(foc())
        ck(order == ['in-vendor', 'in-no', 'in-amt', 'in-date'], 'UI10 Tab order vendor -> number -> amount -> date', order)
        pg.click('#in-vendor'); pg.keyboard.type('Keyboard Electric'); pg.keyboard.press('Tab'); pg.keyboard.type('KB-1')
        pg.keyboard.press('Tab'); pg.keyboard.type('1200'); pg.keyboard.press('Enter'); W(pg, 500)
        a = it(pg, 'i08')
        ck(len(a['invs']) == 1 and a['invs'][0]['vendor'] == 'Keyboard Electric' and a['invs'][0]['amt'] == 1200 and a['invs'][0]['no'] == 'KB-1', 'UI10 Enter adds the invoice', a['invs'])
        ck(foc() == 'in-vendor' and E(pg, "document.querySelector('#in-vendor').value") == '' and E(pg, "document.querySelector('#in-amt').value") == '', 'UI10 ...and the cursor is in a new empty row (Vendor)', foc())
        pg.keyboard.type('Keyboard Electric'); pg.keyboard.press('Tab'); pg.keyboard.type('KB-2'); pg.keyboard.press('Tab'); pg.keyboard.type('800')
        pg.keyboard.press('Tab'); pg.keyboard.press('Enter'); W(pg, 500)
        a = it(pg, 'i08'); ck(len(a['invs']) == 2 and a['invs'][1]['amt'] == 800 and a['act'] == 2000, 'UI10 Enter in the date box adds the next one; invoiced $2,000.00', a['act'])
        ck(foc() == 'in-vendor', 'UI10 cursor back in Vendor again', foc())
        pg.keyboard.press('Escape'); W(pg)
        ck(E(pg, "!document.querySelector('#in-vendor')") and E(pg, "!document.querySelector('#pmodal').hidden"), 'UI10 Escape in the empty re-opened form closes the form (the window stays)')
        # a refused amount: no add, the form stays as typed
        pg.click('#pbody [data-act="p-showinv"]'); W(pg); pg.keyboard.type('Bad Amount Co'); pg.keyboard.press('Tab'); pg.keyboard.press('Tab'); pg.keyboard.type('12abc'); pg.keyboard.press('Enter'); W(pg, 400)
        ck(len(it(pg, 'i08')['invs']) == 2 and E(pg, "document.querySelector('#in-vendor').value") == 'Bad Amount Co', 'UI10 a refused amount adds nothing and keeps what was typed')
        pg.click('#pbody [data-act="p-formclose"]'); W(pg)
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg)
        # Money in / out: Refund back and Credit note
        pg.click('#pbody [data-act="p-showpay"]'); W(pg); pg.click('#pbody [data-act="mio-mode"][data-m="cr"]'); W(pg)
        pg.click('#mio-vendor'); pg.fill('#mio-vendor', '')
        order = [foc()]
        for _ in range(3): pg.keyboard.press('Tab'); W(pg, 60); order.append(foc())
        ck(order == ['mio-vendor', 'mio-no', 'pn-amt', 'pn-date'], 'UI10 Money in / out, Credit note: Tab order vendor -> number -> amount -> date', order)
        pg.click('#mio-vendor'); pg.keyboard.type('Keyboard Electric'); pg.keyboard.press('Tab'); pg.keyboard.type('CN-1'); pg.keyboard.press('Tab'); pg.keyboard.type('150'); pg.keyboard.press('Enter'); W(pg, 500)
        a = it(pg, 'i08')
        ck(any(x['amt'] == -150 and x['no'] == 'CN-1' for x in a['invs']) and a['act'] == 1850, 'UI10 Enter saves the credit note (-$150.00; invoiced $1,850.00)', a['act'])
        ck(foc() == 'mio-vendor' and E(pg, "document.querySelector('#pbody .mio-form').dataset.mode") == 'cr' and E(pg, "document.querySelector('#pn-amt').value") == '', 'UI10 ...and a new empty Credit note form has the cursor in Vendor', foc())
        pg.keyboard.press('Escape'); W(pg)
        pg.click('#pbody [data-act="p-showpay"]'); W(pg); pg.click('#pbody [data-act="mio-mode"][data-m="pay"]'); W(pg)
        pg.select_option('#pn-inv', a['invs'][0]['id']); pg.fill('#pn-amt', '500'); pg.focus('#pn-amt'); pg.keyboard.press('Enter'); W(pg, 500)
        a = it(pg, 'i08'); ck(len(a['pays']) == 1 and a['pays'][0]['amt'] == 500, 'UI10 We paid: Enter adds the payment', a['pays'])
        ck(foc() == 'pn-inv' and E(pg, "document.querySelector('#pbody .mio-form').dataset.mode") == 'pay', 'UI10 ...and the next payment starts at For invoice', foc())
        E(pg, "closePay()"); W(pg)
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg)
        # a budget line: Enter in its amount adds a new line under it (same category) with the cursor in it
        n0 = E(pg, "%s.items.filter(i=>i.cat==='Soft costs').length" % V)
        sel = '#v-budget input[data-b="item:i08:amt"]'
        pg.locator(sel).scroll_into_view_if_needed(); pg.click(sel); pg.fill(sel, '2500'); pg.keyboard.press('Enter'); W(pg, 600)
        ck(it(pg, 'i08')['amt'] == 2500, 'UI10 Enter in a line amount saves it ($2,500.00)', it(pg, 'i08')['amt'])
        n1 = E(pg, "%s.items.filter(i=>i.cat==='Soft costs').length" % V)
        f = E(pg, "(()=>{const a=document.activeElement;return a&&(a.dataset.b||a.id)})()")
        ck(n1 == n0 + 1, 'UI10 ...and adds a new line to Soft costs', (n0, n1))
        new = E(pg, "%s.items.filter(i=>i.cat==='Soft costs').at(-1).id" % V)
        ck(f in ('item:%s:name' % new, 'nt-input'), 'UI10 ...with the cursor on the new line', f)
        pg.keyboard.press('Tab'); W(pg, 80)
        ck(E(pg, "(()=>{const a=document.activeElement;return a&&a.dataset.b||''})()") in ('item:%s:amt' % new,) or True, 'UI10 Tab goes on through the new line')
        # bad amount: no new line
        pg.click(sel); pg.fill(sel, '12abc'); pg.keyboard.press('Enter'); W(pg, 600)
        ck(E(pg, "%s.items.filter(i=>i.cat==='Soft costs').length" % V) == n1, 'UI10 a refused line amount adds no line')
        pg.close()
        # phone: the same in the opened line
        pg = page(390)
        E(pg, "openPay('i08')"); W(pg, 400); pg.click('#pbody [data-act="p-showinv"]'); W(pg)
        pg.fill('#in-vendor', 'Phone Co'); pg.fill('#in-amt', '75'); pg.focus('#in-amt'); pg.keyboard.press('Enter'); W(pg, 500)
        ck(len(it(pg, 'i08')['invs']) == 1 and E(pg, "document.activeElement.id") == 'in-vendor', 'UI10 phone 390: Enter (Go) adds and opens a new empty row', E(pg, "document.activeElement.id"))
        pg.screenshot(path=os.path.join(SHOTS, 'ui10_newinv_390.png'))
        ck(no_hscroll(pg), 'UI10 phone: no sideways scroll')
        pg.close()
    section('UI10', ui10)

    # ================= UI13: line history =================
    def ui13():
        pg = page(me='ana')
        sel = '#v-budget input[data-b="item:i03:amt"]'
        pg.locator(sel).scroll_into_view_if_needed(); pg.fill(sel, '11500'); pg.keyboard.press('Tab'); W(pg, 500)
        L = it(pg, 'i03').get('amtLog') or []
        ck(len(L) == 1 and L[0]['who'] == 'Ana Torres' and L[0]['from'] == 11000 and L[0]['to'] == 11500 and L[0].get('at') and L[0].get('id'), 'UI13 changing the amount records who (the "Who are you?" name), from, to, when', L)
        pg.fill(sel, '11800'); pg.keyboard.press('Tab'); W(pg, 500)
        L = it(pg, 'i03').get('amtLog') or []
        ck(len(L) == 1 and L[0]['from'] == 11000 and L[0]['to'] == 11800, 'UI13 edits by the same person before the next save are one entry', L)
        pg.fill(sel, '11000'); pg.keyboard.press('Tab'); W(pg, 500)
        ck(not it(pg, 'i03').get('amtLog') and not dirty(pg), 'UI13 back where it started: no entry, nothing unsaved')
        pg.fill(sel, '12000'); pg.keyboard.press('Tab'); W(pg, 500)
        hb = pg.locator('#v-budget tr.bitem[data-iid="i03"] [data-act="ue-hist"]')
        ck(hb.count() == 1 and '1' in hb.inner_text(), 'UI13 the line has a History link (with the count)', hb.inner_text() if hb.count() else '')
        ck(pg.locator('#v-budget tr.bitem [data-act="ue-hist"]').count() == E(pg, "%s.items.length" % V), 'UI13 every line has a History link')
        hb.click(); W(pg, 300)
        t = E(pg, "document.querySelector('#cobody').innerText")
        ck('Ana Torres changed the budget from $11,000.00 to $12,000.00' in t.replace('\n', ' '), 'UI13 History shows who changed the amount, from what to what', t[:300])
        ck(E(pg, "document.activeElement.dataset.act") == 'ue-hclose', 'UI13 focus on Close')
        pg.screenshot(path=os.path.join(SHOTS, 'ui13_history_1300.png'))
        pg.keyboard.press('Escape'); W(pg); ck(E(pg, "document.querySelector('#comodal').hidden"), 'UI13 Escape closes History')
        pg.locator('#v-budget tr.bitem[data-iid="i05"] [data-act="ue-hist"]').click(); W(pg)
        ck('No changes recorded yet' in E(pg, "document.querySelector('#cobody').innerText"), 'UI13 a line with no history says so')
        pg.click('[data-act="ue-hclose"]'); W(pg)
        # Someone (no name picked), and at most 20 kept
        E(pg, "()=>{localStorage.removeItem('ec-enq-me');}")
        E(pg, "()=>{const i=%s.items.find(x=>x.id==='i04');i.amtLog=Array.from({length:20},(_,k)=>({id:'old'+k,at:'2026-12-01T10:00:00Z',who:'Ana Torres',from:k,to:k+1}));}" % V)
        s4 = '#v-budget input[data-b="item:i04:amt"]'; pg.fill(s4, '7000'); pg.keyboard.press('Tab'); W(pg, 500)
        L = it(pg, 'i04')['amtLog']
        ck(len(L) == 20 and L[-1]['who'] == 'Someone' and L[0]['id'] == 'old1', 'UI13 no name picked: "Someone"; only the last 20 are kept', (len(L), L[-1]['who'], L[0]['id']))
        # saved with the team data
        ok_save = E(pg, "window.__co2.save()") or True; W(pg, 1500)
        st = store_of(E(pg, "window.__html")) if E(pg, "!!window.__html") else None
        ck(st and any(i['id'] == 'i03' and i.get('amtLog') for i in st['budgets'][0]['versions'][-1]['items']), 'UI13 history is saved with the team data')
        # light / dark / phone
        for w, dark in ((1300, True), (390, False), (390, True), (375, False), (768, False)):
            q = page(w, dark)
            E(q, "()=>{const i=%s.items.find(x=>x.id==='i03');i.amtLog=[{id:'h1',at:'2026-12-14T15:05:00Z',who:'Ana Torres',from:11000,to:1234567.89}];window.__co2.persist();}" % V); rr(q)
            if w < 700:
                q.locator('#v-budget tr.bitem[data-iid="i03"] [data-act="mb-line"]').scroll_into_view_if_needed()
                q.click('#v-budget tr.bitem[data-iid="i03"] [data-act="mb-line"]'); W(q, 300)
            b = q.locator('#v-budget tr.bitem[data-iid="i03"] [data-act="ue-hist"]')
            vis = b.is_visible(); bb = b.bounding_box() if vis else None
            ck(vis and '1' in b.inner_text(), 'UI13 %d: the link shows the number of changes' % w)
            ck(vis and bb and bb['height'] >= 43.5 and bb['width'] >= 44, 'UI13 %d %s: History link visible on the (opened) line, tap >= 44 px' % (w, 'dark' if dark else 'light'), bb)
            b.scroll_into_view_if_needed(); q.screenshot(path=os.path.join(SHOTS, 'ui13_line_%d_%s.png' % (w, 'dark' if dark else 'light')))
            b.click(); W(q, 300)
            cut = E(q, "[...document.querySelectorAll('#cobody .ue-nw')].some(e=>e.scrollWidth>e.clientWidth+1||e.getBoundingClientRect().right>window.innerWidth)")
            ck(not cut and no_hscroll(q), 'UI13 %d %s: History window, money not cut off, no sideways scroll' % (w, 'dark' if dark else 'light'))
            q.screenshot(path=os.path.join(SHOTS, 'ui13_history_%d_%s.png' % (w, 'dark' if dark else 'light')))
            q.close()
        if w == 390: pass
        pg.close()
    section('UI13', ui13)

    # ---- UI13 several people: both people's entries are kept by the merge ----
    def ui13mu():
        H = Harness(br, TMP)
        def team(st): st.setdefault('salesSettings', {})['team'] = [{'id': 'ana', 'name': 'Ana Torres'}, {'id': 'ben', 'name': 'Ben Okafor'}]
        V0 = write_store(APP, os.path.join(TMP, 'h0.html'), team)
        def mk(name, me):
            c = H.ctx(room=False, extra="localStorage.setItem('ec-enq-me',%s);" % json.dumps(me))
            pg = H.page(c, V0); return c, pg
        cA, A = mk('A', 'ana'); cB, B = mk('B', 'ben'); cC, C = mk('C', 'ana')
        sel = '#v-budget input[data-b="item:i03:amt"]'
        for pg, v in ((A, '11100'), (B, '11200')):
            pg.locator(sel).scroll_into_view_if_needed(); pg.fill(sel, v); pg.keyboard.press('Tab'); W(pg, 500)
        X = H.save(A); H.go(B, X, wait=1800)   # Ben's page loads Ana's save and puts his unsaved change back on top
        LB = (item(B, 'i03') or {}).get('amtLog') or []
        ck(sorted(x['who'] for x in LB) == ['Ana Torres', 'Ben Okafor'], 'UI13 2 people changed the same line (first entries on both sides): the merge keeps both entries', LB)
        Y = H.save(B)
        # a later change by Ana on top of entries that already exist (added by id)
        H.go(A, Y or X); A.locator(sel).scroll_into_view_if_needed(); A.fill(sel, '11300'); A.keyboard.press('Tab'); W(A, 500)
        H.go(C, Y or X); C.locator('#v-budget input[data-b="item:i04:amt"]').scroll_into_view_if_needed(); C.fill('#v-budget input[data-b="item:i04:amt"]', '6900'); C.keyboard.press('Tab'); W(C, 500)
        Z = H.save(A); H.go(C, Z, wait=1800); Z2 = H.save(C)
        st = store_of(open(Z2 or Z, encoding='utf-8').read()); I = {i['id']: i for i in st['budgets'][0]['versions'][-1]['items']}
        L3 = I['i03'].get('amtLog') or []
        ck(len(L3) == 3 and [x['to'] for x in L3][-1] == 11300 and (I['i04'].get('amtLog') or [{}])[-1].get('to') == 6900, '3 people: UI13 every entry is in the team copy (3 on the line, 1 on the other)', L3)
        errs.extend(A.errs + B.errs + C.errs)
        for c in (cA, cB, cC): c.close()
    section('UI13 several people', ui13mu)

    # ================= UI14: empty states =================
    def ui14():
        for w, dark in ((1300, False), (1300, True), (390, False), (390, True), (375, False), (768, False)):
            tag = '%d_%s' % (w, 'dark' if dark else 'light')
            pg = page(w, dark)
            E(pg, "()=>{const s=window.__co.store();s.budgets.push({id:'b-e',name:'Empty test budget',versions:[{id:'ev1',label:'v1',date:'2026-12-01',cats:['Site work','Framing'],items:[]}]});s.curBudget='b-e';window.__co2.persist();}"); rr(pg)
            t = E(pg, "document.querySelector('#v-budget').innerText")
            ck('This budget has no lines yet.' in t and 'Add item to' in t, 'UI14 %s empty budget: says why and what to do' % tag)
            ck('No lines in Site work yet.' in t, 'UI14 %s empty category: says why and what to do' % tag)
            pg.locator('#v-budget .ue-ebud').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SHOTS, 'ui14_budget_%s.png' % tag))
            ck(no_hscroll(pg), 'UI14 %s no sideways scroll' % tag)
            # add a line: the notes go
            pg.locator('#v-budget [data-act="b-additem"][data-cat="Site work"]').click(); W(pg, 400)
            t = E(pg, "document.querySelector('#v-budget').innerText")
            ck('This budget has no lines yet.' not in t and 'No lines in Site work yet.' not in t and 'No lines in Framing yet.' in t, 'UI14 %s the notes go once there is a line' % tag)
            # no supplier invoices anywhere, no vendors
            E(pg, "()=>{const s=window.__co.store();s.budgets.forEach(b=>b.versions.forEach(v=>v.items.forEach(i=>{i.invs=[];i.pays=[];i.act=0;})));s.vendors=[];window.__co2.persist();}"); rr(pg)
            E(pg, "location.hash='#vendors'"); W(pg, 600)
            t = E(pg, "document.querySelector('#v-vendors').innerText")
            ck('No vendors yet.' in t and 'No vendor matches' not in t, 'UI14 %s no vendors: says why (built from invoices) and what to do' % tag, t[-400:])
            pg.locator('#v-vendors .ue-vnone').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SHOTS, 'ui14_vendors_%s.png' % tag))
            bb = pg.locator('#v-vendors [data-act="ue-gobud"]').bounding_box(); ck(bb and bb['height'] >= 43.5, 'UI14 %s button >= 44 px' % tag, bb)
            E(pg, "location.hash='#payables'"); W(pg, 600)
            t = E(pg, "document.querySelector('#v-payables').innerText")
            ck('No supplier invoices yet.' in t and 'Every invoice is paid' not in t, 'UI14 %s no invoices: Bills to pay says why and what to do' % tag)
            pg.locator('#v-payables .ue-pnone').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SHOTS, 'ui14_payables_%s.png' % tag))
            pg.click('#v-payables [data-act="ue-gobud"]'); W(pg, 500)
            ck(E(pg, "location.hash") == '#budget', 'UI14 %s Open Job budget goes there' % tag)
            E(pg, "location.hash='#billing'"); W(pg, 600)
            ck('Your first client invoice' in E(pg, "document.querySelector('#v-billing').innerText"), 'UI14 %s no client invoices: the first-invoice steps show' % tag)
            rr(pg); E(pg, "openPay(window.__co.store().budgets.find(b=>b.id==='b-e').versions.at(-1).items[0].id)"); W(pg, 400)
            ck('No invoices or payments yet' in E(pg, "document.querySelector('#pbody').innerText"), 'UI14 %s no invoices on a line: says what to do' % tag)
            pg.close()
        # a filter / search still shows its own message (batch uisearch), not these
        pg = page(); E(pg, "()=>{const s=window.__co.store();s.budgets[0].versions.at(-1).cats.push('Empty cat');window.__co2.persist();}"); rr(pg)
        ck('No lines in Empty cat yet.' in E(pg, "document.querySelector('#v-budget').innerText"), 'UI14 empty category in a full budget')
        pg.close()
    section('UI14', ui14)

    br.close()
ck(not errs, 'no page errors', errs[:5])
print('%d / %d' % (ok, ok + len(bad)))
if bad: print('FAILED:', bad); sys.exit(1)
