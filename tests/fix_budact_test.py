"""Bug-fix batch "budact": budget, version and project actions (B1 B2 B3 B4 B11 B17 B18 U7 U8 P1).
usage: python3 tests/fix_budact_test.py [app.html]
Each section prints its bug id. Run it against the unfixed app to see the failures it reproduces."""
import sys, os
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
OK = BAD = 0
def ck(c, msg):
    global OK, BAD
    if c: OK += 1; print('ok   ' + msg)
    else: BAD += 1; print('FAIL ' + msg)
def sec(t): print('\n== ' + t)

def S(pg, js, *a): return pg.evaluate(js, *a)
def modals(pg): return S(pg, "[...document.querySelectorAll('.modal')].filter(m=>!m.hidden).map(m=>m.id)")
def to_budget(pg, bid='b-demo'):
    S(pg, "id=>{const s=window.__co.store();s.curBudget=id;location.hash='#budget';renderBudget();}", bid); pg.wait_for_timeout(350)
def view_ver(pg, k):
    vid = S(pg, "k=>{const b=window.__co.store().budgets.find(x=>x.id==='b-demo');return b.versions[k<0?b.versions.length+k:k].id}", k)
    pg.click('[data-act="b-view"][data-v="%s"]' % vid); pg.wait_for_timeout(300)
def make_dirty(pg):
    S(pg, "()=>{const s=window.__co.store();s.projects[0].lawyer=(+s.projects[0].lawyer||0)+1;persist();}"); pg.wait_for_timeout(150)
def q_ok(pg):
    if 'qmodal' in modals(pg): pg.click('#qmok'); pg.wait_for_timeout(300); return True
    return False
def budgets(pg): return S(pg, "window.__co.store().budgets.map(b=>b.name)")
# v2 of b-demo: a copy of v1 (same line ids), one budget amount changed, plus a $5,000 invoice and a $2,000 payment
ADD_V2 = """()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-demo'),v1=b.versions[0],v2=structuredClone(v1);
  v2.id='t-v2';v2.label='v2';const L=v2.items[3];L.amt=(+L.amt||0)+777;
  L.invs.push({id:'t-inv5',vendor:'Test Vendor',no:'T-5',date:'2026-12-01',kind:'Progress',amt:5000,note:''});
  L.pays.push({id:'t-pay2',amt:2000,date:'2026-12-02',method:'EFT',inv:'t-inv5'});L.act=(+L.act||0)+5000;
  b.versions.push(v2);persist();renderBudget();return L.id;}"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=1300, dark=False, h='#home'):
        ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme='dark' if dark else 'light')
        pg = ctx.new_page(); pg.add_init_script(paths.INIT)
        pg.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % ('dark' if dark else 'light'))
        pg.on('pageerror', lambda e: errs.append(str(e)[:200])); pg.on('dialog', lambda d: d.dismiss())
        pg.goto('file://' + APP + h); pg.wait_for_timeout(900); return pg

    # ---------------- B1 ----------------
    sec('B1 New budget / Duplicate budget with unsaved changes')
    pg = page(); to_budget(pg); make_dirty(pg); errs.clear(); n0 = len(budgets(pg))
    pg.click('#budbar [data-act="b-new"]'); pg.wait_for_timeout(400); q_ok(pg)
    ck(not any('call stack' in e for e in errs), 'B1 New budget: no "Maximum call stack" error')
    ck(len(budgets(pg)) == n0 + 1, 'B1 New budget made while there are unsaved changes')
    to_budget(pg); errs.clear()
    pg.click('#budbar [data-act="b-dup"]'); pg.wait_for_timeout(400); q_ok(pg)
    ck(not any('call stack' in e for e in errs) and len(budgets(pg)) == n0 + 2 and any(n.endswith('(copy)') for n in budgets(pg)), 'B1 Duplicate budget made while there are unsaved changes')
    # the typed-text question is still asked first
    to_budget(pg); pg.fill('#bnewcat', 'Typed not added'); pg.click('#budbar [data-act="b-new"]'); pg.wait_for_timeout(300)
    ck('dmodal' in modals(pg) and len(budgets(pg)) == n0 + 2, 'B1 typed but not added text: "Discard what you typed?" still asked first')
    pg.click('#d-keep'); pg.wait_for_timeout(200)
    ck(S(pg, "document.getElementById('bnewcat').value") == 'Typed not added', 'B1 Go back keeps the typed text')
    pg.context.close()

    # ---------------- B2 ----------------
    sec('B2 Duplicate project with unsaved changes')
    pg = page(h='#inputs'); make_dirty(pg); n0 = S(pg, "window.__co.store().projects.length"); nm = S(pg, "window.__co.store().projects.find(p=>p.id===window.__co.store().cur).name")
    pg.click('#projbar [data-act="dup"]'); pg.wait_for_timeout(400)
    ck(S(pg, "window.__co.store().projects.length") == n0 + 1 and S(pg, "window.__co.store().projects.some(p=>p.name===%r)" % (nm + ' (copy)')), 'B2 Duplicate project makes a copy while there are unsaved changes')
    ck(S(pg, "window.__co.isDirty()"), 'B2 unsaved changes are kept')
    pg.context.close()

    # ---------------- P1 ----------------
    sec('P1 New project starts empty')
    pg = page(h='#inputs')
    S(pg, "()=>{const s=window.__co.store(),p=s.projects.find(x=>x.id==='maple');s.cur='maple';p.budget={use:true,id:'b-demo',ver:'latest',src:'proj'};p.client={name:'Test Client',email:'client@example.com',phone:'',address:'',enquiryId:'enq-test'};persist();buildForm();}")
    pg.wait_for_timeout(200); n0 = S(pg, "window.__co.store().projects.length")
    pg.click('#projbar [data-act="new"]'); pg.wait_for_timeout(250)
    if pg.locator('#wuinewn').is_visible(): pg.fill('#wuinewn', 'Fresh Job'); pg.click('#wuinewok'); pg.wait_for_timeout(400)
    np = S(pg, "(()=>{const s=window.__co.store();return s.projects[s.projects.length-1];})()")
    ck(S(pg, "window.__co.store().projects.length") == n0 + 1, 'P1 project made')
    ck(not (np.get('budget') or {}).get('use') and not (np.get('budget') or {}).get('id'), 'P1 new project has no budget link')
    ck(not np.get('client'), 'P1 new project has no client / enquiry')
    ck(S(pg, "window.__co.store().projects.find(x=>x.id==='maple').budget.use") is True, 'P1 the original project keeps its budget link')
    pg.context.close()

    # ---------------- B3 ----------------
    sec('B3 New version copied from an older version keeps current invoices and payments')
    pg = page(); to_budget(pg); lid = S(pg, ADD_V2); to_budget(pg)
    v1amt = S(pg, "id=>window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].items.find(i=>i.id===id).amt", lid)
    ninv2 = S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[1].items.reduce((t,i)=>t+i.invs.length,0)")
    npay2 = S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[1].items.reduce((t,i)=>t+i.pays.length,0)")
    pg.click('[data-act="b-newver"]'); pg.wait_for_timeout(250)
    pg.select_option('#vm-from', S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].id")); pg.wait_for_timeout(150)
    note = S(pg, "(()=>{const e=document.getElementById('vm-carry');return e&&!e.hidden?e.textContent:''})()")
    ck('invoice' in note and 'stay on the current lines' in note, 'B3 the window says invoices and payments stay on the current lines: ' + note[:90])
    pg.click('[data-act="b-vcreate"]'); pg.wait_for_timeout(400)
    v3 = S(pg, "(()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-demo');return b.versions[b.versions.length-1];})()")
    L3 = [i for i in v3['items'] if i['id'] == lid][0]
    ck(any(x['id'] == 't-inv5' for x in L3['invs']) and any(y['id'] == 't-pay2' for y in L3['pays']), 'B3 the $5,000 invoice and $2,000 payment are in the new version')
    ck(sum(len(i['invs']) for i in v3['items']) == ninv2 and sum(len(i['pays']) for i in v3['items']) == npay2, 'B3 every current invoice and payment is in the new version, none doubled')
    ck(L3['amt'] == v1amt, 'B3 budget amounts come from the chosen older version')
    pg.context.close()

    # ---------------- B4 ----------------
    sec('B4 Delete version keeps its invoices and payments')
    pg = page(); to_budget(pg); lid = S(pg, ADD_V2); to_budget(pg)
    ninv2 = S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[1].items.reduce((t,i)=>t+i.invs.length,0)")
    view_ver(pg, -1); pg.click('[data-act="b-delver"]'); pg.wait_for_timeout(250)
    txt = S(pg, "document.getElementById('cmx').textContent")
    ck('invoice' in txt and 'payment' in txt, 'B4 the question counts the invoices and payments: ' + txt[-140:])
    if pg.is_visible('#cmtype'): pg.fill('#cmtype', 'delete')  # UI6: typed only for a large delete
    pg.wait_for_timeout(100); pg.click('#cmok'); pg.wait_for_timeout(400)
    vs = S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions")
    ck(len(vs) == 1, 'B4 version deleted')
    L1 = [i for i in vs[0]['items'] if i['id'] == lid][0]
    ck(any(x['id'] == 't-inv5' for x in L1['invs']) and any(y['id'] == 't-pay2' for y in L1['pays']), 'B4 its invoice and payment moved back to v1')
    ck(sum(len(i['invs']) for i in vs[0]['items']) == ninv2, 'B4 no invoice lost or doubled')
    pg.context.close()

    # ---------------- B18 ----------------
    sec('B18 Version names stay unique')
    pg = page(); to_budget(pg); S(pg, ADD_V2); S(pg, "()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-demo');b.versions[1].label='v3';persist();renderBudget();}"); to_budget(pg)
    pg.click('[data-act="b-newver"]'); pg.wait_for_timeout(250)
    ck(pg.input_value('#vm-label') not in ('v1', 'v3'), 'B18 suggested name is not already used: ' + pg.input_value('#vm-label'))
    pg.fill('#vm-label', 'V1'); pg.click('[data-act="b-vcreate"]'); pg.wait_for_timeout(300)
    labels = S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions.map(v=>v.label.toLowerCase())")
    ck(labels.count('v1') == 1 and not S(pg, "document.getElementById('vmodal').hidden"), 'B18 a used name is refused, the window stays open')
    pg.context.close()

    # ---------------- B17 ----------------
    sec('B17 Edited tags only on the line that changed')
    pg = page(); to_budget(pg)
    pg.click('#budbar [data-act="b-dup"]'); pg.wait_for_timeout(300); q_ok(pg)
    copy = S(pg, "window.__co.store().curBudget")
    ck(copy != 'b-demo', 'B17 budget duplicated')
    S(pg, "()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-demo');const i=b.versions[0].items[2];i.amt=(+i.amt||0)+111;persist();}")
    to_budget(pg, copy)
    ck(S(pg, "document.querySelectorAll('#v-budget tr.bitem.chg').length") == 0, 'B17 the copy shows no Edited tag for a change in the original')
    to_budget(pg, 'b-demo')
    ck(S(pg, "document.querySelectorAll('#v-budget tr.bitem.chg').length") == 1, 'B17 the original shows the Edited tag on the changed line')
    ids_a = set(S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].items.map(i=>i.id)"))
    ids_b = set(S(pg, "id=>window.__co.store().budgets.find(x=>x.id===id).versions[0].items.map(i=>i.id)", copy))
    ck(not (ids_a & ids_b), 'B17 the copied budget has its own line ids')
    pg.context.close()
    pg = page(); to_budget(pg); S(pg, "()=>{window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].items[5].amt+=222;persist();renderBudget();}")
    pg.click('[data-act="b-newver"]'); pg.wait_for_timeout(250); pg.click('[data-act="b-vcreate"]'); pg.wait_for_timeout(400)
    view_ver(pg, -1); ck(S(pg, "document.querySelectorAll('#v-budget tr.bitem.chg').length") == 0, 'B17 the new version (copied lines) shows no Edited tag for the change made in v1')
    view_ver(pg, 0); ck(S(pg, "document.querySelectorAll('#v-budget tr.bitem.chg').length") == 1, 'B17 v1 shows the Edited tag on its changed line')
    pg.context.close()

    # ---------------- U8 ----------------
    sec('U8 Budget names are unique')
    pg = page(); to_budget(pg)
    pg.click('#budbar [data-act="b-new"]'); pg.wait_for_timeout(300)
    asked = pg.locator('#bnm-in').is_visible()
    ck(asked, 'U8 New budget asks for the name')
    if asked:
        pg.fill('#bnm-in', 'maple grove - north budget'); pg.click('#qmok'); pg.wait_for_timeout(300)
        ck(pg.locator('#bnm-err').is_visible() and len(budgets(pg)) == 1, 'U8 a used name (any case) is refused, the window stays open')
        pg.fill('#bnm-in', 'Second job'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
        ck('Second job' in budgets(pg), 'U8 a new name is accepted (Enter)')
    else:
        q_ok(pg)
    to_budget(pg); pg.click('#budbar [data-act="b-new"]'); pg.wait_for_timeout(300); q_ok(pg)
    to_budget(pg); pg.click('#budbar [data-act="b-new"]'); pg.wait_for_timeout(300); q_ok(pg)
    nms = [n.lower() for n in budgets(pg)]
    ck(len(nms) == len(set(nms)), 'U8 no two budgets share a name: %s' % budgets(pg))
    # rename to a used name is refused
    pg.click('#brenbtn'); pg.wait_for_timeout(150); pg.fill('#bren', budgets(pg)[0]); pg.click('#brenbtn'); pg.wait_for_timeout(250)
    nms = [n.lower() for n in budgets(pg)]
    ck(len(nms) == len(set(nms)), 'U8 rename to a used name is refused')
    pg.context.close()

    # ---------------- B11 ----------------
    sec('B11 Empty category can be removed; ask before the shared list')
    pg = page(); to_budget(pg); cat0 = S(pg, "window.__co.store().catalog.length")
    pg.fill('#bnewcat', 'Framnig'); pg.click('[data-act="b-addcat"]'); pg.wait_for_timeout(300)
    ck('qmodal' in modals(pg) and S(pg, "window.__co.store().catalog.length") == cat0, 'B11 asks before a new category goes into the shared list')
    q_ok(pg)
    ck(S(pg, "window.__co.store().catalog.some(c=>c.cat==='Framnig')"), 'B11 category added after OK')
    if pg.locator('#nt-input').count():
        pg.fill('#nt-input', 'Oneoff thing'); pg.click('[data-act="b-ntadd"]'); pg.wait_for_timeout(300)
        ck('qmodal' in modals(pg) and not S(pg, "window.__co.store().catalog.find(c=>c.cat==='Framnig').items.includes('Oneoff thing')"), 'B11 asks before a new item type goes into the shared list')
        if 'qmodal' in modals(pg): pg.click('#qmodal [data-act="q-cancel"]'); pg.wait_for_timeout(200)
        ck(pg.locator('#nt-input').count() == 1 and pg.input_value('#nt-input') == 'Oneoff thing', 'B11 Cancel keeps the typed item type')
        if pg.locator('[data-act="b-ntcancel"]').count(): pg.click('[data-act="b-ntcancel"]'); pg.wait_for_timeout(300)
    rm = pg.locator('[data-act="b-delcat"][data-cat="Framnig"]')
    ck(rm.count() == 1, 'B11 the empty category has a Remove button')
    if rm.count():
        bb = rm.bounding_box(); ck(bb and bb['height'] >= 44, 'B11 Remove button is at least 44 px tall')
        rm.click(); pg.wait_for_timeout(250); q_ok(pg)
        ck(not S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].cats.includes('Framnig')"), 'B11 category removed from the budget')
        ck(not S(pg, "window.__co.store().catalog.some(c=>c.cat==='Framnig')"), 'B11 new unsaved category also off the shared list (new budgets do not get it)')
        ck(S(pg, "window.__co.store().catalog.length") == cat0, 'B11 shared list back as it was')
    # a category that has lines has no Remove button
    ck(pg.locator('[data-act="b-delcat"]').count() == 0, 'B11 categories with lines have no Remove button')
    pg.context.close()

    # ---------------- U7 ----------------
    sec('U7 Ask before marking all lines with invoices finished')
    SETUP = """()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-demo'),v=b.versions[0];v.items.forEach(i=>{i.done=true;});
      const L=v.items[1];delete L.done;L.amt=50000;L.ups=[];L.invs=[{id:'u7-inv',vendor:'Deposit Co',no:'D1',date:'2026-12-01',kind:'Deposit',amt:5000,note:''}];L.pays=[];L.act=5000;
      const M=v.items[2];delete M.done;M.amt=10000;M.ups=[];M.invs=[{id:'u7-inv2',vendor:'Paid Co',no:'P1',date:'2026-12-01',kind:'Progress',amt:1000,note:''}];M.pays=[{id:'u7-p',amt:1000,date:'2026-12-02',inv:'u7-inv2'}];M.act=1000;
      persist();renderBudget();}"""
    for w, dark in [(375, False), (390, True), (768, False), (1300, True)]:
        pg = page(w, dark); to_budget(pg); S(pg, SETUP); to_budget(pg)
        btn = pg.locator('[data-act="b-fininv"]')
        ck(btn.count() == 1, 'U7 %d%s: the button is there' % (w, ' dark' if dark else ''))
        if not btn.count(): pg.context.close(); continue
        btn.scroll_into_view_if_needed(); btn.click(); pg.wait_for_timeout(300)
        done = S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].items.filter(i=>i.done).length")
        txt = S(pg, "document.getElementById('qmx').innerText") if 'qmodal' in modals(pg) else ''
        ck('qmodal' in modals(pg) and done == S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].items.length") - 2, 'U7 %d: asks first, nothing marked yet' % w)
        ck('Deposit Co' not in txt and 'goes from' in txt and '$' in txt and txt.count('invoiced') >= 2, 'U7 %d: lists the lines and the before/after projected cost' % w)
        ck(S(pg, "document.documentElement.scrollWidth<=window.innerWidth"), 'U7 %d: no horizontal scroll' % w)
        ck(S(pg, "(()=>{const q=document.querySelector('#qmodal .mbox');return [...q.querySelectorAll('li')].every(li=>li.scrollWidth<=li.clientWidth+1)})()"), 'U7 %d: no truncated text in the list' % w)
        ck(S(pg, "[...document.querySelectorAll('#qmodal button')].filter(b=>b.offsetParent&&!b.hidden).every(b=>b.getBoundingClientRect().height>=44)"), 'U7 %d: buttons at least 44 px' % w)
        if w == 375: pg.screenshot(path=os.path.join(paths.OUT, 'fix_budact_u7_375.png'))
        q_ok(pg)
        ck(S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].items.every(i=>i.done)"), 'U7 %d: OK marks them finished' % w)
        pg.context.close()

    # ---------------- visual: the name window ----------------
    sec('U8 / B1 name window at 375 / 390 / 768 / 1300, light and dark')
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            pg = page(w, dark); to_budget(pg)
            pg.click('#budbar [data-act="b-dup"]'); pg.wait_for_timeout(300)
            if not pg.locator('#bnm-in').is_visible(): ck(False, 'name window %d' % w); pg.context.close(); continue
            ok = S(pg, """(()=>{const i=document.getElementById('bnm-in'),r=i.getBoundingClientRect(),q=document.querySelector('#qmodal .mbox').getBoundingClientRect();
              return document.documentElement.scrollWidth<=window.innerWidth&&r.right<=q.right+1&&r.height>=40&&
                [...document.querySelectorAll('#qmodal button')].filter(b=>b.offsetParent).every(b=>b.getBoundingClientRect().height>=44)})()""")
            ck(ok, 'name window %d%s: fits, no horizontal scroll, taps >= 44 px' % (w, ' dark' if dark else ''))
            if w == 375 and dark: pg.screenshot(path=os.path.join(paths.OUT, 'fix_budact_name_375_dark.png'))
            pg.context.close()
    # the New version window note fits on a phone
    pg = page(375, True); to_budget(pg); S(pg, ADD_V2); to_budget(pg); pg.click('[data-act="b-newver"]'); pg.wait_for_timeout(250)
    pg.select_option('#vm-from', S(pg, "window.__co.store().budgets.find(x=>x.id==='b-demo').versions[0].id")); pg.wait_for_timeout(150)
    ck(S(pg, "document.documentElement.scrollWidth<=window.innerWidth&&!document.getElementById('vm-carry').hidden"), 'B3 375 dark: the note shows, no horizontal scroll')
    pg.context.close()
    ck(not errs, 'no page errors: %s' % errs[:3])
    br.close()
print('\n%d / %d' % (OK, OK + BAD))
sys.exit(1 if BAD else 0)
