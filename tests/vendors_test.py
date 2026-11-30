"""Vendors page test (Playwright, chromium headless).
usage: python3 tests/vendors_test.py [out/vendors.html]"""
import sys, os, json, re
from playwright.sync_api import sync_playwright
INIT = open('/home/claude/bk_test.py').read().split("INIT=r'''")[1].split("'''")[0]
HTML = sys.argv[1] if len(sys.argv) > 1 else 'out/vendors.html'
F = 'file://' + os.path.abspath(HTML)
SH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scratch', 'vendors', 'shots')
os.makedirs(SH, exist_ok=True)
ok = fail = 0
errs = []
def check(c, msg):
    global ok, fail
    if c: ok += 1
    else:
        fail += 1; print('FAIL:', msg)

# independent totals straight from the store (current version of each budget)
EXPECT = r"""(()=>{const st=window.__co.store(),A=st.vendorAlias||{};const canon=n=>{let x=String(n||'').replace(/\s+/g,' ').trim(),k=0;while(x&&A[x]&&A[x]!==x&&k++<6)x=A[x];return x;};
 const arch=new Set((st.vendors||[]).filter(r=>r.archived).map(r=>r.name));const per={};
 st.budgets.forEach(b=>{const v=b.versions[b.versions.length-1];v.items.forEach(it=>(it.invs||[]).forEach(iv=>{const n=canon(iv.vendor),pd=(it.pays||[]).filter(p=>p.inv===iv.id).reduce((t,p)=>t+(+p.amt||0),0);
   const o=per[n]=per[n]||{inv:0,paid:0,n:0};o.inv+=+iv.amt||0;o.paid+=pd;o.n++;}));});
 let inv=0,paid=0,owed=0,nOwed=0;Object.entries(per).forEach(([n,o])=>{if(arch.has(n))return;inv+=o.inv;paid+=o.paid;const w=Math.round((o.inv-o.paid)*100)/100;owed+=w;if(w>0)nOwed++;});
 // wmoney: company Paid to vendors = every payment on budget lines; Unpaid invoices = line actuals - payments tied to an invoice
 let pall=0,act=0,tied=0;st.budgets.forEach(b=>{const v=b.versions[b.versions.length-1];v.items.forEach(it=>{act+=+it.act||0;(it.pays||[]).forEach(p=>{pall+=+p.amt||0;if(p.inv&&(it.invs||[]).some(x=>x.id===p.inv))tied+=+p.amt||0;});});});
 let co=0;(st.coPays||[]).forEach(p=>{if(!arch.has(canon(p.vendor)))co+=+p.amt||0;});
 const f=x=>(x<0?'-':'')+'$'+Math.round(Math.abs(x)).toLocaleString('en-CA');return {inv:f(inv),paid:f(paid),owed:f(owed),pall:f(pall),unp:f(act-tied),co:f(co),coN:co,nOwed,per};})()"""

def tiles(pg):
    return pg.eval_on_selector_all('#v-vendors .ven-tiles .tile .v', 'e=>e.map(x=>x.textContent)')

def layout(pg, w, tag):
    r = pg.evaluate(r"""(w)=>{const out={hs:document.documentElement.scrollWidth>innerWidth+1,trunc:[],small:[]};
      document.querySelectorAll('#v-vendors .ven-num, #v-vendors .tile .v, #v-vendors .ven-t td.r, #comodal .ven-what b').forEach(e=>{if(e.offsetParent&&e.scrollWidth>e.clientWidth+1)out.trunc.push(e.textContent.slice(0,30));});
      if(w<700)document.querySelectorAll('#v-vendors button, #v-vendors a.go, .ven-quick a, #v-vendors select, #v-vendors input[type=search], #comodal .ven-dlg button, #comodal input:not([type=checkbox]), #comodal select').forEach(e=>{
        if(!e.offsetParent)return;const b=e.getBoundingClientRect();if(e.closest('.ven-contact dd'))return;if(b.height<43.5)out.small.push((e.textContent||e.id||e.tagName).trim().slice(0,30)+':'+Math.round(b.height));});
      document.querySelectorAll('#v-vendors .chk input, #comodal .chk input').forEach(e=>{if(!e.offsetParent)return;const b=e.getBoundingClientRect();if(b.height<36&&w<700)out.small.push('checkbox:'+Math.round(b.height));});
      return out;}""", w)
    check(not r['hs'], f'{tag}: horizontal scroll')
    check(not r['trunc'], f'{tag}: truncated money {r["trunc"][:5]}')
    check(not r['small'], f'{tag}: small taps {r["small"][:8]}')

def open_vendors(br, w=1300, theme='light', store_js=None):
    pg = br.new_page(viewport={'width': w, 'height': 900})
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
    pg.add_init_script(INIT)
    pg.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % theme)
    pg.goto(F + '#vendors'); pg.wait_for_timeout(700)
    return pg

def changes(pg):
    pg.click('#savestate'); pg.wait_for_timeout(200)
    t = pg.inner_text('#chbody'); pg.click('#chmodal [data-act="ch-close"]') if pg.locator('#chmodal [data-act="ch-close"]').count() else pg.keyboard.press('Escape')
    pg.wait_for_timeout(100); return t

def nchanges(pg):
    t = pg.inner_text('#nbar') if pg.locator('#nbar').is_visible() else ''
    mm = re.search(r'(\d+) unsaved change', t)
    return int(mm.group(1)) if mm else 0

def discard(pg):
    pg.click('#nbar [data-act="nb-discard"]'); pg.wait_for_timeout(150)
    pg.click('#qmok'); pg.wait_for_timeout(300)

with sync_playwright() as p:
    br = p.chromium.launch()
    pg = open_vendors(br)
    E = pg.evaluate(EXPECT)
    T = tiles(pg)
    check(T[1] == E['inv'] and T[2] == E['pall'] and T[3] == E['unp'], f'list tiles {T} vs {E["inv"],E["pall"],E["unp"]}')  # wmoney: all payments / unpaid invoices
    check('See Bills to pay' in pg.inner_text('.ven-tiles .tile.warn .sub'), 'unpaid tile links to Bills to pay')
    check(pg.eval_on_selector_all('#v-vendors .ven-tiles .tile .lbl', 'e=>e.map(x=>x.textContent)')[2] == 'Paid to vendors', 'list tile says Paid to vendors')
    if E['coN']:
        check(E['co'] in pg.inner_text('.ven-coline') and 'Company payments' in pg.inner_text('.ven-coline'), 'company payments own figure on list')
    col = pg.evaluate("getComputedStyle(document.querySelector('#ven-h')).color")
    check(col == pg.evaluate("(()=>{const d=document.createElement('span');d.style.color='var(--teal)';document.body.appendChild(d);const c=getComputedStyle(d).color;d.remove();return c})()"), f'page title in the app page-title colour (teal) {col}')
    # "See in Payables" on the list tile: payOpenFor called with back:'vendors', no vendor
    pg.evaluate("window.scrollTo(0,400)")
    pg.click('.ven-tiles .tile.warn [data-act=ven-payables]'); pg.wait_for_timeout(250)
    check(pg.evaluate('location.hash') == '#payables' and pg.evaluate('scrollY') == 0, 'list See in Payables: opens Payables at top')
    pg.evaluate("location.hash='#vendors'"); pg.wait_for_timeout(300)
    check(pg.locator('.ven-tidy').count() == 1 and 'look like the same company' in pg.inner_text('.ven-tidy'), 'tidy strip')
    check(pg.locator('.ven-row').count() == 25, 'desktop shows 25 rows first')
    pg.screenshot(path=f'{SH}/t01-list-1300.png', full_page=True)
    # row numbers vs store
    row = pg.evaluate("(()=>{const r=document.querySelector('.ven-row[data-v=\"Alternative Solutions Electric\"]');return r?[...r.querySelectorAll('.c')].map(x=>x.lastChild.textContent):null})()")
    o = E['per']['Alternative Solutions Electric']
    check(row and row[2] == '$' + format(round(o['inv']), ',') and row[4] == '$' + format(round(o['inv'] - o['paid']), ','), f'row numbers {row}')
    # search (name / old spelling later), owed chip, sort
    pg.fill('#ven-q', 'sunder'); pg.wait_for_timeout(150)
    names = pg.eval_on_selector_all('.ven-row', 'e=>e.map(x=>x.dataset.v)')
    check(names and all('sunder' in n.lower() for n in names), f'search sunder {names}')
    check(pg.locator('#ven-q').evaluate('e=>e===document.activeElement'), 'search keeps focus')
    pg.fill('#ven-q', 'electrician'); pg.wait_for_timeout(100)
    check('Alternative Solutions Electric' in pg.eval_on_selector_all('.ven-row', 'e=>e.map(x=>x.dataset.v)'), 'search by trade (budget line)')
    pg.fill('#ven-q', 'zzqq nothing'); pg.wait_for_timeout(100)
    check('No vendor matches' in pg.inner_text('#ven-rows') and pg.locator('[data-act=ven-add][data-v="zzqq nothing"]').count() == 1, 'empty state + add typed')
    pg.click('[data-act=ven-clearf]'); pg.wait_for_timeout(100)
    pg.click('[data-act=ven-fowed]'); pg.wait_for_timeout(150)
    ow = pg.eval_on_selector_all('.ven-row .ven-owed', 'e=>e.map(x=>x.lastChild.textContent)')
    check(len(ow) == pg.locator('.ven-row').count() and pg.input_value('#ven-sort') == 'owed', 'owed chip: all rows owe, sorted by most owed')
    vals = [float(re.sub(r'[^0-9.]', '', x)) for x in ow]
    check(vals == sorted(vals, reverse=True), 'sorted by owed')
    pg.screenshot(path=f'{SH}/t02-owed-1300.png', full_page=True)
    pg.click('[data-act=ven-fowed]'); pg.select_option('#ven-sort', 'name'); pg.wait_for_timeout(100)
    pg.click('[data-act=ven-ftype][data-v=Material]'); pg.wait_for_timeout(100)
    check(all(t == 'Material' for t in pg.eval_on_selector_all('.ven-row .pill.k', 'e=>e.map(x=>x.textContent)')), 'Material chip')
    pg.click('[data-act=ven-ftype][data-v=All]'); pg.wait_for_timeout(100)

    # ---- vendor card ----
    pg.fill('#ven-q', 'Sunder Lumber'); pg.wait_for_timeout(100)
    pg.click('.ven-row[data-v="Sunder Lumber Industries Ltd."]'); pg.wait_for_timeout(250)
    check(pg.inner_text('#ven-ch') == 'Sunder Lumber Industries Ltd.', 'card opens')
    check(pg.evaluate('document.activeElement.id') == 'ven-ch', 'focus on card heading')
    o = E['per']['Sunder Lumber Industries Ltd.']
    T = tiles(pg)
    check(T[0] == '$' + format(round(o['inv']), ',') and len(T) == 3, f'card tiles {T}')
    check(pg.locator('#ven-loose').count() == 1 and '$48,483.21' in pg.inner_text('#ven-loose'), 'unmatched payments listed (not subtracted)')
    ow = o['inv'] - o['paid'] - 48483.21  # wmoney: owed = invoices - tied payments - payments without an invoice number
    lb = pg.eval_on_selector_all('#v-vendors .ven-tiles .tile .lbl', 'e=>e.map(x=>x.textContent)')
    check(T[2] == '$' + format(round(abs(ow)), ',') and lb[2] == ('Overpaid' if ow < 0 else 'Still owed'), f'owed = invoices - all payments to the vendor {T} {lb} {ow}')
    n_rows = pg.locator('#ven-invs tbody tr, #ven-invs .pb-venl > .pb-ic').count()  # paybadge: invoice cards with payments under them
    check(n_rows == min(6, o['n']), f'6 invoices first ({n_rows})')
    if o['n'] > 6:
        pg.click('[data-act=ven-invall]'); pg.wait_for_timeout(100)
        check(pg.locator('#ven-invs tbody tr, #ven-invs .pb-venl > .pb-ic').count() == o['n'], 'show all invoices')
    dates = pg.eval_on_selector_all('#ven-invs tbody tr td:first-child', 'e=>e.map(x=>x.textContent)')
    check(dates == sorted(dates, reverse=True), 'newest first')
    pg.click('[data-act=ven-invf][data-v="1"]'); pg.wait_for_timeout(100)
    check(all(('Owes' in t or 'owed' in t) for t in pg.eval_on_selector_all('#ven-invs tbody tr, #ven-invs .pb-venl > .pb-ic', 'e=>e.map(x=>x.innerText)')), 'not fully paid chip')
    check(pg.locator('.ven-quick').count() == 0 and pg.locator('.ven-contact [data-act=ven-edit]').count() == 1, 'no call buttons before details saved; one Add contact details')
    check(pg.locator('details.ven-d:not([open])').count() >= 1 or pg.locator('#ven-invs .pb-venl').count() >= 1, 'payments collapsed (paybadge: or listed under their invoices)')
    pg.screenshot(path=f'{SH}/t03-card-1300.png', full_page=True)
    # back (in-page) -> list, focus on that row
    pg.click('[data-act=ven-list]'); pg.wait_for_timeout(250)
    check(pg.locator('.ven-row').count() > 0 and pg.evaluate('document.activeElement.dataset.v') == 'Sunder Lumber Industries Ltd.', 'Back returns focus to row')
    # browser back
    pg.click('.ven-row[data-v="Sunder Lumber Industries Ltd."]'); pg.wait_for_timeout(200)
    pg.go_back(); pg.wait_for_timeout(300)
    check(pg.locator('.ven-row').count() > 0 and pg.evaluate("location.hash") == '#vendors', 'browser Back returns to list')
    pg.fill('#ven-q', ''); pg.wait_for_timeout(100)

    # ---- edit details: Escape asks, Go back / Discard ----
    pg.click('.ven-row[data-v="Alternative Solutions Electric"]'); pg.wait_for_timeout(200)
    pg.click('.ven-hcard [data-act=ven-edit]'); pg.wait_for_timeout(150)
    check(pg.is_visible('#comodal') and 'Edit details' in pg.inner_text('#cobody'), 'edit dialog')
    pg.fill('#cobody [data-vf=contact]', 'Sam'); pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    check(pg.is_visible('#dmodal') and 'Discard what you typed?' in pg.inner_text('#dmt') and pg.locator('#cobody .ven-ask').count() == 0 and pg.is_visible('#cobody [data-vf=contact]'), 'Escape with typed text: standard Discard popup (#dmodal)')
    pg.screenshot(path=f'{SH}/t04b-askdiscard-1300.png')
    pg.click('#d-keep'); pg.wait_for_timeout(100)
    check(pg.is_hidden('#dmodal') and pg.is_visible('#comodal') and pg.input_value('#cobody [data-vf=contact]') == 'Sam', 'Keep editing keeps text')
    pg.click('#cobody [data-act=ven-x]'); pg.wait_for_timeout(80)
    check(pg.is_visible('#dmodal'), 'Cancel with typed text asks too')
    pg.click('#d-discard'); pg.wait_for_timeout(100)
    check(pg.is_hidden('#comodal') and not pg.evaluate('window.__co.isDirty()'), 'Discard closes without change')
    pg.click('.ven-hcard [data-act=ven-edit]'); pg.wait_for_timeout(150)
    pg.fill('#cobody [data-vf=contact]', 'Sam Volt'); pg.fill('#cobody [data-vf=phone]', '403-555-0101')
    pg.fill('#cobody [data-vf=email]', 'office@ase.example'); pg.fill('#cobody [data-vf=tags]', 'Preferred, Warranty')
    pg.fill('#cobody [data-vf=wcb]', '2026-01-31'); pg.fill('#cobody [data-vf=ins]', '2026-12-10')
    pg.screenshot(path=f'{SH}/t04-edit-1300.png')
    pg.click('[data-act=ven-fsave]'); pg.wait_for_timeout(250)
    check(pg.is_hidden('#comodal'), 'Save details closes')
    check(pg.get_attribute('.ven-quick a.go', 'href') == 'tel:4035550101' and pg.locator('.ven-quick a[href^="sms:"]').count() == 1 and pg.get_attribute('.ven-quick a[href^=mailto]', 'href') == 'mailto:office@ase.example', 'Call/Text/Email')
    check(pg.locator('.ven-warn.red').count() == 1 and 'WCB coverage expired' in pg.inner_text('.ven-warn.red'), 'WCB expired warning red')
    check(pg.locator('.ven-warn:not(.red):not(.pur)').filter(has_text='Insurance ends').count() == 1, 'insurance amber within 30 days')
    check(pg.locator('.ven-flag.tag').count() == 2, 'tags shown')
    check(pg.evaluate('window.__co.isDirty()') and 'Unsaved' in pg.inner_text('#savestate'), 'unsaved bar after edit')
    ch = changes(pg)
    check('Edited details of “Alternative Solutions Electric”' in ch, 'diff: edited details')
    pg.screenshot(path=f'{SH}/t05-card-details-1300.png', full_page=True)
    pg.click('[data-act=ven-list]'); pg.wait_for_timeout(150)
    pg.fill('#ven-q', 'warranty'); pg.wait_for_timeout(100)
    check('Alternative Solutions Electric' in pg.eval_on_selector_all('.ven-row', 'e=>e.map(x=>x.dataset.v)'), 'search by tag')
    pg.fill('#ven-q', 'Sam Volt'); pg.wait_for_timeout(100)
    check(pg.locator('.ven-row').count() == 1, 'search by contact')
    pg.fill('#ven-q', '')

    # ---- add vendor ----
    pg.click('.ven-head [data-act=ven-add]'); pg.wait_for_timeout(150)
    pg.fill('#cobody [data-vf=name]', 'RONA'); pg.wait_for_timeout(80)
    check('already in your list' in pg.inner_text('#ven-fhint'), 'existing name hint')
    pg.fill('#cobody [data-vf=name]', 'Bow River Glass Ltd.'); pg.wait_for_timeout(80)
    check(pg.inner_text('#ven-fhint') == '', 'new name: no hint')
    pg.screenshot(path=f'{SH}/t06-add-1300.png')
    pg.click('[data-act=ven-fsave]'); pg.wait_for_timeout(250)
    check(pg.inner_text('#ven-ch') == 'Bow River Glass Ltd.' and pg.evaluate("window.__co.store().vendors.some(r=>r.name==='Bow River Glass Ltd.')"), 'vendor added')
    check('Added vendor “Bow River Glass Ltd.”' in changes(pg), 'diff: added vendor')
    # delete record (no invoices) allowed
    pg.click('[data-act=ven-menu]'); pg.wait_for_timeout(80)
    check(pg.locator('[data-act=ven-delete]').is_enabled(), 'delete enabled with no invoices')
    pg.click('[data-act=ven-delete]'); pg.wait_for_timeout(100); pg.click('#qmok'); pg.wait_for_timeout(200)
    check(not pg.evaluate("window.__co.store().vendors.some(r=>r.name==='Bow River Glass Ltd.')") and pg.locator('.ven-row').count() > 0, 'record deleted')

    # ---- merge (same name group) ----
    before = pg.evaluate("window.__co.store().budgets.find(b=>b.id==='b-karan').versions.flatMap(v=>v.items.flatMap(i=>i.invs||[])).filter(i=>i.vendor==='sunder Lumber Industries Ltd.').length")
    pg.click('[data-act=ven-clean]'); pg.wait_for_timeout(200)
    check(pg.evaluate('document.activeElement.id') == 'ven-th', 'clean-up focus heading')
    pg.screenshot(path=f'{SH}/t07-clean-1300.png', full_page=True)
    # clean-up shows 4 cards per group, then "Show all N"
    check(pg.locator('details[data-k=same] .ven-grp').count() == min(4, pg.evaluate('window.__ven.issues().same.length')), 'clean-up: 4 cards first')
    if pg.locator('[data-act=ven-cleanall][data-v=same]').count():
        pg.click('[data-act=ven-cleanall][data-v=same]'); pg.wait_for_timeout(150)
        check(pg.locator('details[data-k=same] .ven-grp').count() == pg.evaluate('window.__ven.issues().same.length'), 'clean-up: Show all shows every group')
    kp = pg.evaluate("(()=>{const g=window.__ven.issues().same.find(g=>g.names.includes('sunder Lumber Industries Ltd.'));const el=[...document.querySelectorAll('details[data-k=same] .ven-grp')].find(e=>e.textContent.includes('sunder Lumber'));return g&&el?[g.names[0],el.querySelector('.ven-keeps b').textContent]:null})()")
    check(kp and kp[0] == kp[1] == 'Sunder Lumber Industries Ltd.', f'Keeps: shows the merge rule name {kp}')
    g = pg.locator('.ven-grp').filter(has_text='sunder Lumber Industries Ltd.').first
    g.locator('[data-act=ven-merge]').click(); pg.wait_for_timeout(150)
    check('Merge into one vendor' in pg.inner_text('#cobody') and 'Only the box is clickable' not in pg.inner_text('#cobody'), 'merge dialog (no "only the box" text)')
    boxes = pg.locator('#cobody .ven-pick input[type=checkbox]')
    check(boxes.count() == 2 and all(boxes.nth(i).is_checked() for i in range(2)), 'same-key names pre-ticked')
    # only the box is clickable: clicking the name text must not untick
    pg.locator('#cobody .ven-pick .n b').first.click(); pg.wait_for_timeout(80)
    check(boxes.nth(0).is_checked(), 'name text does not toggle the box')
    what = pg.inner_text('#ven-mwhat')
    check(f'{before} invoice' in what and 'Longmoor - Karan budget' in what, f'merge summary counts: {what[:120]}')
    pg.screenshot(path=f'{SH}/t08-merge-1300.png')
    n0 = nchanges(pg)
    pg.click('[data-act=ven-mgo]'); pg.wait_for_timeout(250)
    check(nchanges(pg) == n0 + 1, f'one merge = one unsaved change ({n0} -> {nchanges(pg)})')
    st = pg.evaluate("(()=>{const s=window.__co.store();return {left:s.budgets.flatMap(b=>b.versions.flatMap(v=>v.items.flatMap(i=>i.invs||[]))).filter(i=>i.vendor==='sunder Lumber Industries Ltd.').length,alias:s.vendorAlias['sunder Lumber Industries Ltd.']}})()")
    check(st['left'] == 0 and st['alias'] == 'Sunder Lumber Industries Ltd.', f'merge rewrote invoices + alias {st}')
    ch = changes(pg)
    check('Merged “sunder Lumber Industries Ltd.” into “Sunder Lumber Industries Ltd.” (1 invoice in Longmoor - Karan budget)' in ch, 'diff: merged line ' + ch[:300])
    check('— vendor' not in ch, 'no generic budget "— vendor" line next to the merge line')
    # old spelling is searchable + "Also written as"
    pg.click('[data-act=ven-list]'); pg.wait_for_timeout(100)
    pg.fill('#ven-q', 'sunder lumber'); pg.wait_for_timeout(100)
    check(pg.locator('.ven-row').count() == 1, 'merged into one row')
    pg.click('.ven-row'); pg.wait_for_timeout(150)
    check('Also written as: sunder Lumber Industries Ltd.' in pg.inner_text('.ven-sub'), 'also written as')
    pg.click('[data-act=ven-list]'); pg.fill('#ven-q', '')

    # ---- merge all (asks first) ----
    pg.click('[data-act=ven-clean]'); pg.wait_for_timeout(150)
    n_same = pg.evaluate('window.__ven.issues().same.length')
    big = pg.evaluate("(()=>{const g=window.__ven.issues().same.find(g=>g.names.includes('home depot'));return g?g.names[0]:null})()")
    pg.click('[data-act=ven-mergeall]'); pg.wait_for_timeout(100)
    check(pg.is_visible('#qmodal') and f'Merge all {n_same} groups' in pg.inner_text('#qmt'), 'merge all asks first')
    pg.click('#qmok'); pg.wait_for_timeout(300)
    check(pg.evaluate('window.__ven.issues().same.length') == 0, 'merge all cleared same-name groups')
    if big:
        check(pg.evaluate("window.__co.store().budgets[0].versions.flatMap(v=>v.items.flatMap(i=>i.invs||[])).filter(i=>i.vendor==='home depot').length") == 0 and big == 'Home depot', 'kept most-used spelling')
    # ---- these are different (maybe group) ----
    pg.click('details[data-k=maybe] > summary'); pg.wait_for_timeout(100)
    nm = pg.evaluate('window.__ven.issues().maybe.length')
    if nm:
        pg.locator('details[data-k=maybe] [data-act=ven-diff]').first.click(); pg.wait_for_timeout(200)
        check(pg.evaluate('window.__ven.issues().maybe.length') == nm - 1 and len(pg.evaluate('window.__co.store().vendorNotSame')) >= 1, 'these are different remembered')
        check('as different vendors' in changes(pg), 'diff: different vendors')
    # ---- not a real vendor: mark placeholder ----
    pg.click('details[data-k=ph] > summary'); pg.wait_for_timeout(100)
    ph = pg.evaluate('window.__ven.issues().ph[0]')
    pg.locator('details[data-k=ph] [data-act=ven-markph]').first.click(); pg.wait_for_timeout(100); pg.click('#qmok'); pg.wait_for_timeout(200)
    check(pg.evaluate(f"window.__co.store().vendors.some(r=>r.name==={json.dumps(ph)}&&r.placeholder)"), 'placeholder flag')
    # ---- typo rule (inject a misspelling of a frequent vendor) ----
    pg.evaluate("""(()=>{const s=window.__co.store(),it=s.budgets[0].versions[0].items.find(i=>(i.invs||[]).length);it.invs.push({id:'tz1',vendor:'Home deopt',no:'',date:'2026-11-01',kind:'Material',amt:10,note:''});})()""")
    pg.click('[data-act=ven-list]'); pg.wait_for_timeout(100); pg.click('[data-act=ven-clean]'); pg.wait_for_timeout(150)
    ty = pg.evaluate('window.__ven.issues().typo')
    check(any(t['name'] == 'Home deopt' and t['to'] == 'Home depot' for t in ty), f'typo rule {ty}')
    pg.click('details[data-k=typo] > summary'); pg.wait_for_timeout(100)
    pg.screenshot(path=f'{SH}/t09-typo-1300.png', full_page=True)
    pg.locator('details[data-k=typo] [data-act=ven-okspell]').first.click(); pg.wait_for_timeout(150)
    check(not any(t['name'] == 'Home deopt' for t in pg.evaluate('window.__ven.issues().typo')), 'name is correct remembered')
    # ---- rename everywhere ----
    pg.click('[data-act=ven-list]'); pg.wait_for_timeout(100)
    pg.click('.ven-row[data-v="Ace liquor"]'); pg.wait_for_timeout(150)
    pg.click('[data-act=ven-menu]'); pg.click('.ven-menu [data-act=ven-rename]'); pg.wait_for_timeout(150)
    pg.fill('#cobody [data-act=ven-rto]', 'Ace Liquor Store'); pg.wait_for_timeout(80)
    check('2 invoices' in pg.inner_text('#ven-rwhat') and pg.inner_text('#ven-rgo') == 'Rename', 'rename summary')
    pg.fill('#cobody [data-act=ven-rto]', 'Amazon'); pg.wait_for_timeout(80)
    check(pg.inner_text('#ven-rgo') == 'Rename and merge', 'rename to existing = merge')
    pg.fill('#cobody [data-act=ven-rto]', 'Ace Liquor Store'); n0 = nchanges(pg); pg.click('#ven-rgo'); pg.wait_for_timeout(200)
    check(nchanges(pg) == n0 + 1, f'rename of 2 invoices = one unsaved change ({n0} -> {nchanges(pg)})')
    check(pg.inner_text('#ven-ch') == 'Ace Liquor Store' and 'Renamed “Ace liquor” to “Ace Liquor Store”' in changes(pg), 'renamed everywhere')
    # ---- archive ----
    pg.click('[data-act=ven-menu]'); pg.click('.ven-menu [data-act=ven-archive]'); pg.wait_for_timeout(100)
    check(pg.locator('.ven-menu [data-act=ven-delete]').is_disabled(), 'delete disabled when invoices use it')
    pg.click('#qmok'); pg.wait_for_timeout(200)
    check(pg.locator('.ven-flag.ar').count() == 1 and 'Archived “Ace Liquor Store”' in changes(pg), 'archived')
    pg.click('[data-act=ven-list]'); pg.wait_for_timeout(100)
    pg.uncheck('#ven-arch'); pg.wait_for_timeout(100)
    check(pg.locator('.ven-row[data-v="Ace Liquor Store"]').count() == 0, 'archived hidden from list')
    check(pg.evaluate("window.__ven.hidden('Ace Liquor Store')"), 'archived = hidden from suggestions')
    # ---- Discard restores everything ----
    discard(pg)
    st = pg.evaluate("(()=>{const s=window.__co.store();return {v:s.vendors.length,a:Object.keys(s.vendorAlias).length,n:s.vendorNotSame.length,sun:s.budgets[0].versions.flatMap(v=>v.items.flatMap(i=>i.invs||[])).filter(i=>i.vendor==='sunder Lumber Industries Ltd.').length}})()")
    check(st == {'v': 0, 'a': 0, 'n': 0, 'sun': before} and not pg.evaluate('window.__co.isDirty()'), f'discard restores {st}')
    check(pg.locator('.ven-row[data-v="Ace liquor"]').count() == 1 or pg.locator('#ven-h').count() == 1, 'page re-rendered after discard')

    # ---- hooks in the Invoices & payments window ----
    pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(300)
    item = pg.evaluate("(()=>{const s=window.__co.store();s.curBudget='b-karan';const it=s.budgets.find(b=>b.id==='b-karan').versions[0].items.find(i=>(i.invs||[]).some(v=>v.vendor==='Rona'));return it.id})()")
    pg.evaluate(f"window.__ven.openPay({json.dumps(item)})")
    pg.wait_for_timeout(200)
    check(pg.is_visible('#pmodal') and pg.locator('#pmodal .ven-vlink').count() > 0, 'vendor link in invoices window')
    pg.screenshot(path=f'{SH}/t10-paywin-1300.png')
    # add invoice hint
    pg.click('#pmodal [data-act=p-showinv]'); pg.wait_for_timeout(150)
    pg.fill('#in-vendor', 'Rona'); pg.wait_for_timeout(80)
    check(pg.inner_text('#ven-inhint').startswith('Saved vendor · Material · '), 'hint: saved vendor ' + pg.inner_text('#ven-inhint'))
    pg.fill('#in-vendor', 'Home Depto'); pg.wait_for_timeout(80)
    check('Did you mean Home depot?' in pg.inner_text('#ven-inhint'), 'hint: did you mean ' + pg.inner_text('#ven-inhint'))
    pg.screenshot(path=f'{SH}/t11-hint-1300.png')
    pg.click('#ven-inhint [data-act=ven-use]'); pg.wait_for_timeout(80)
    check(pg.input_value('#in-vendor') == 'Home depot' and pg.inner_text('#ven-inhint').startswith('Saved vendor'), 'use this name fills the field')
    for typed, want in [('sunder lumber', 'Sunder Lumber Industries Ltd.'), ('rike plum', 'Rike Plumbing')]:
        pg.fill('#in-vendor', typed); pg.wait_for_timeout(80)
        ht = pg.inner_text('#ven-inhint')
        check(ht.startswith('Did you mean ' + want + '?') and 'New vendor' not in ht and pg.locator('#ven-inhint [data-act=ven-use]').count() == 1, f'partial name hint {typed!r}: {ht}')
    pg.fill('#in-vendor', 'Bow River Glass Ltd.'); pg.wait_for_timeout(80)
    check(pg.inner_text('#ven-inhint') == 'New vendor. It will appear in Trades and suppliers', 'hint: new vendor')
    pg.fill('#in-vendor', ''); pg.wait_for_timeout(50)
    check(pg.is_hidden('#ven-inhint'), 'hint hidden when empty')
    pg.click('#pmodal [data-act=p-formclose]'); pg.wait_for_timeout(100)
    vn = pg.locator('#pmodal .ven-vlink').first.get_attribute('data-v')
    pg.locator('#pmodal .ven-vlink').first.click(); pg.wait_for_timeout(400)
    check(pg.is_hidden('#pmodal') and pg.evaluate('location.hash') == '#vendors' and pg.inner_text('#ven-ch') == vn, 'vendor link opens Vendors card')
    check(pg.evaluate('scrollY') == 0, 'vendor card opened from elsewhere is at the top')
    bname = pg.evaluate("window.__co.store().budgets.find(b=>b.id==='b-karan').name")
    check(pg.locator('[data-act=ven-tobud]').count() == 1 and pg.inner_text('[data-act=ven-tobud]') == '← Back to ' + bname, 'Back to budget link on card')
    pg.click('[data-act=ven-tobud]'); pg.wait_for_timeout(500)
    check(pg.evaluate('location.hash') == '#budget' and pg.is_visible('#pmodal') and pg.evaluate('window.__co.store().curBudget') == 'b-karan', 'Back to budget reopens budget + Invoices window')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    pg.evaluate("location.hash='#vendors'"); pg.wait_for_timeout(300)
    check(pg.locator('[data-act=ven-tobud]').count() == 0, 'Back link gone after use')
    # card "See in Payables": payOpenFor({vendor, back:'vendors', backLabel}) when Payables provides it
    check(pg.locator('#ven-ch').count() == 1 and pg.inner_text('#ven-ch') == vn, 'coming back to Vendors shows the same vendor card')
    pg.evaluate("window.scrollTo(0,300)")
    if pg.locator('.ven-tiles .tile [data-act=ven-payables]').count():
        args = pg.evaluate("window.__ven.payArgs()")
        check(args == {'back': 'vendors', 'vendor': vn, 'backLabel': vn}, f'card payOpenFor args {args}')
        pg.click('.ven-tiles .tile [data-act=ven-payables]'); pg.wait_for_timeout(300)
        check(pg.evaluate('location.hash') == '#payables' and pg.evaluate('scrollY') == 0, 'card See in Payables opens Payables at top')
        if pg.evaluate("typeof window.__ven.hasPayOpenFor==='function'&&window.__ven.hasPayOpenFor()"):
            check(vn in pg.inner_text('#v-payables'), 'Payables shows this vendor')
        pg.evaluate("location.hash='#vendors'"); pg.wait_for_timeout(300)
        check(pg.locator('#ven-ch').count() == 1 and pg.inner_text('#ven-ch') == vn, 'back from Payables shows the vendor card again')
    # Open in budget from card
    pg.locator('[data-act=ven-inbud]').first.click(); pg.wait_for_timeout(500)
    check(pg.evaluate('location.hash') == '#budget' and pg.is_visible('#pmodal'), 'Open in budget opens the invoices window')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    # archived vendor excluded from suggestions
    pg.evaluate("(()=>{const s=window.__co.store();s.vendors.push({id:'vx',name:'Rona',tags:[],aka:[],archived:true});})()")
    pg.evaluate(f"window.__ven.openPay({json.dumps(item)})"); pg.wait_for_timeout(150)
    pg.click('#pmodal [data-act=p-showinv]'); pg.wait_for_timeout(100)
    check(pg.evaluate("![...document.querySelectorAll('#vendlist option')].some(o=>o.value==='Rona')"), 'archived vendor not in datalist')
    pg.fill('#in-vendor', 'Rona'); pg.wait_for_timeout(80)
    check('Saved vendor' not in pg.inner_text('#ven-inhint'), 'archived not suggested as saved')
    pg.close()

    # ---- company payments in totals + card ----
    pg = open_vendors(br)
    pg.evaluate("(()=>{const s=window.__co.store();s.coPays.push({id:'cp1',date:'2026-11-20',vendor:'Rona',cat:'Shop supplies',amt:250,gst:0,method:'Visa',ref:'',note:''});})()")
    pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(150); pg.evaluate("location.hash='#vendors'"); pg.wait_for_timeout(250)
    E = pg.evaluate(EXPECT)
    check(tiles(pg)[2] == E['pall'], 'list Paid to vendors excludes company payments')
    check(E['co'] in pg.inner_text('.ven-coline'), 'list company payments own figure ' + E['co'])
    pg.fill('#ven-q', 'rona'); pg.wait_for_timeout(80); pg.click('.ven-row[data-v="Rona"]'); pg.wait_for_timeout(150)
    o = E['per']['Rona']
    check(tiles(pg)[1] == '$' + format(round(o['paid']), ','), f'card Paid on invoices excludes company payments {tiles(pg)} vs {o}')
    check('$250' in pg.inner_text('.ven-coline') and 'Company payments' in pg.inner_text('.ven-coline') and 'incl.' not in pg.inner_text('.ven-tiles'), 'card company payments own line')
    check('Company payments' in pg.inner_text('#v-vendors') and 'Shop supplies' in pg.inner_text('#v-vendors'), 'company payments list on card')
    pg.close()

    # ---- "See in Payables" from a vendor card that owes money ----
    pg = open_vendors(br)
    pg.fill('#ven-q', 'Sunder Lumber'); pg.wait_for_timeout(80); pg.click('.ven-row[data-v="Sunder Lumber Industries Ltd."]'); pg.wait_for_timeout(200)
    sv = 'Sunder Lumber Industries Ltd.'
    check(pg.evaluate('window.__ven.payArgs()') == {'back': 'vendors', 'vendor': sv, 'backLabel': sv}, 'card payOpenFor args')
    pg.evaluate('window.scrollTo(0,500)')
    pg.click('.ven-tiles .tile [data-act=ven-payables]'); pg.wait_for_timeout(400)
    check(pg.evaluate('location.hash') == '#payables' and pg.evaluate('scrollY') == 0, 'card See in Payables opens Payables at top')
    if pg.evaluate('window.__ven.hasPayOpenFor()'):
        txt = pg.inner_text('#v-payables')
        check(sv in txt and '← Back to ' + sv in txt, 'Payables filtered to this vendor with a Back link')
        pg.click('#v-payables [data-act=pay-back]'); pg.wait_for_timeout(400)
        check(pg.evaluate('location.hash') == '#vendors' and pg.locator('#ven-ch').count() == 1 and pg.inner_text('#ven-ch') == sv, 'Back from Payables returns to the vendor card')
    pg.close()

    # ---- layouts ----
    for theme in ['light', 'dark']:
        for w in [375, 390, 768, 1300]:
            pg = open_vendors(br, w, theme)
            tag = f'{w}-{theme}'
            check(pg.locator('.ven-row').count() == (10 if w < 700 else 25), f'{tag}: first rows')
            layout(pg, w, tag + ' list')
            if w in (390, 1300): pg.screenshot(path=f'{SH}/L-list-{tag}.png', full_page=True)
            pg.evaluate("(()=>{const s=window.__co.store();s.vendors.push({id:'vr',name:'Sunder Lumber Industries Ltd.',type:'',contact:'Accounts desk',phone:'403-555-0177',email:'ar@sunder.example',addr:'1 Main St',gst:'',wcb:'2026-12-15',ins:'',pay:'Cheque',notes:'Statement monthly.',tags:['Preferred'],aka:[]});})()")
            pg.fill('#ven-q', 'Sunder Lumber'); pg.wait_for_timeout(80)
            pg.click('.ven-row[data-v="Sunder Lumber Industries Ltd."]'); pg.wait_for_timeout(200)
            layout(pg, w, tag + ' card')
            pg.screenshot(path=f'{SH}/L-card-{tag}.png', full_page=True)
            pg.click('[data-act=ven-menu]'); pg.wait_for_timeout(80)
            layout(pg, w, tag + ' menu')
            if w < 700: pg.screenshot(path=f'{SH}/L-menu-{tag}.png')
            pg.keyboard.press('Escape'); pg.wait_for_timeout(50)
            check(pg.is_hidden('.ven-menu'), f'{tag}: Escape closes menu')
            pg.click('[data-act=ven-list]'); pg.wait_for_timeout(100)
            pg.click('[data-act=ven-clean]'); pg.wait_for_timeout(150)
            pg.click('details[data-k=maybe] > summary'); pg.click('details[data-k=ph] > summary'); pg.wait_for_timeout(80)
            layout(pg, w, tag + ' clean')
            if w in (390, 768): pg.screenshot(path=f'{SH}/L-clean-{tag}.png', full_page=True)
            pg.locator('details[data-k=maybe] [data-act=ven-merge]').first.click(); pg.wait_for_timeout(150)
            layout(pg, w, tag + ' merge')
            pg.screenshot(path=f'{SH}/L-merge-{tag}.png')
            pg.keyboard.press('Escape'); pg.wait_for_timeout(80)
            check(pg.is_hidden('#comodal'), f'{tag}: Escape closes merge dialog')
            pg.click('[data-act=ven-list]'); pg.wait_for_timeout(100)
            pg.click('.ven-head [data-act=ven-add]'); pg.wait_for_timeout(100)
            layout(pg, w, tag + ' add')
            if w in (390, 1300): pg.screenshot(path=f'{SH}/L-add-{tag}.png')
            pg.keyboard.press('Escape'); pg.wait_for_timeout(80)
            check(pg.is_hidden('#comodal'), f'{tag}: Escape closes untouched add dialog')
            pg.close()
    # phones: vendor link in the Invoices window and the Payables links are >= 44px tall
    for w in [375, 390]:
        pg = open_vendors(br, w)
        hs = pg.eval_on_selector_all('.ven-tiles [data-act=ven-payables]', 'e=>e.map(x=>x.getBoundingClientRect().height)')
        check(hs and min(hs) >= 43.5, f'{w}: list See in Payables tap {hs}')
        pg.fill('#ven-q', 'Sunder Lumber'); pg.wait_for_timeout(80); pg.click('.ven-row[data-v="Sunder Lumber Industries Ltd."]'); pg.wait_for_timeout(200)
        hs = pg.eval_on_selector_all('.ven-tiles [data-act=ven-payables]', 'e=>e.map(x=>x.getBoundingClientRect().height)')
        check(hs and min(hs) >= 43.5, f'{w}: card See in Payables tap {hs}')
        pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(300)
        item = pg.evaluate("(()=>{const s=window.__co.store();s.curBudget='b-karan';return s.budgets.find(b=>b.id==='b-karan').versions[0].items.find(i=>(i.invs||[]).some(v=>v.vendor==='Rona')).id})()")
        pg.evaluate(f"window.__ven.openPay({json.dumps(item)})"); pg.wait_for_timeout(250)
        r = pg.eval_on_selector_all('#pmodal .ven-vlink', 'e=>e.filter(x=>x.offsetParent).map(x=>{const b=x.getBoundingClientRect();return [b.height,parseFloat(getComputedStyle(x).fontSize)]})')
        check(r and min(h for h, f in r) >= 43.5, f'{w}: invoices-window vendor link tap {r[:3]}')
        if w == 390: pg.screenshot(path=f'{SH}/t12-paywin-390.png')
        pg.close()
    # project filter: list tiles and rows show one project only; card keeps all projects; 'Show all projects' resets
    for w in [390, 1300]:
        pg = open_vendors(br, w)
        pg.evaluate("""(()=>{const st=window.__co.store();const b=st.budgets.find(x=>x.id==='b-long');const it=b.versions[b.versions.length-1].items[0];it.invs=[{id:'tx1',vendor:'Rike Plumbing',no:'T1',date:'2026-11-01',kind:'Trade',amt:1000}];it.act=1000;it.pays=[{id:'tp',date:'2026-11-02',method:'Cheque',amt:400,ref:'',inv:'tx1'}];})()""")
        pg.select_option('#ven-proj', ''); pg.wait_for_timeout(150)
        allv = pg.eval_on_selector_all('.ven-tiles .v', 'e=>e.map(x=>x.textContent)')
        pg.select_option('#ven-proj', 'b-long'); pg.wait_for_timeout(200)
        t = pg.eval_on_selector_all('.ven-tiles .v', 'e=>e.map(x=>x.textContent)')
        check(t == ['1', '$1,000', '$400', '$600'], f'{w}: project filter tiles {t}')
        check(pg.locator('.ven-row').count() == 1 and 'Rike Plumbing' in pg.inner_text('.ven-row'), f'{w}: project filter rows')
        check(not pg.evaluate('document.documentElement.scrollWidth>innerWidth'), f'{w}: project filter no h-scroll')
        check('Longmoor Budget' in pg.inner_text('#cobar .cochip'), f'{w}: company bar shows the project')
        h = pg.eval_on_selector('#ven-proj', 'e=>e.getBoundingClientRect().height'); check(h >= 43.5, f'{w}: project select tap {h}')
        pg.click('[data-act=ven-allproj]'); pg.wait_for_timeout(200)
        check(pg.eval_on_selector_all('.ven-tiles .v', 'e=>e.map(x=>x.textContent)') == allv and pg.input_value('#ven-proj') == '', f'{w}: Show all projects resets')
        if w == 390:
            pg.select_option('#ven-proj', 'b-long'); pg.wait_for_timeout(150); pg.screenshot(path=f'{SH}/t15-proj-390.png')
        pg.close()
    br.close()
errs = [e for e in errs if 'favicon' not in e]
check(not errs, f'page errors: {errs[:5]}')
print(f'vendors_test: {ok} passed, {fail} failed')
sys.exit(1 if fail else 0)
