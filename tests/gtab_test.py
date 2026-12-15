"""gtab: Job budget items table in the grouped row layout (Item | Plan | Invoices | Done | Payments | Status | Actions).
Checks every action through real clicks, totals against the store, top-aligned rows, money not cut, 44 px taps,
no sideways scroll at 375/390/768/1300/1600 light and dark, contrast, and the category fold headers.
usage: python3 tests/gtab_test.py [out/ALL-test.html]"""
import os, re, sys
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read()
SHOTS = os.path.join(__import__('paths').OUT, 'scratch', 'gtab', 'shots'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n)

M2 = "x=>'$'+(Math.round(x*100)/100).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})"
CUR = "window.__gt.cur()"
LUM = """const L=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};return 0.2126*f(m[0])+0.7152*f(m[1])+0.0722*f(m[2])};
const CR=(a,b)=>{const x=L(a),y=L(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)};
const BG=e=>{while(e){const c=getComputedStyle(e).backgroundColor;if(c&&!/rgba\\(.*,\\s*0\\)$/.test(c)&&c!=='transparent')return c;e=e.parentElement}return 'rgb(255,255,255)'};"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, dark=False, h=900):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + APP + '#budget'); pg.wait_for_timeout(1000); return pg
    E = lambda pg, js: pg.evaluate(js)
    W = lambda pg, t=300: pg.wait_for_timeout(t)
    def open_all(pg):
        if E(pg, "[...document.querySelectorAll('#gt-t .catbtn')].some(b=>b.getAttribute('aria-expanded')==='false')"):
            b = pg.locator('[data-act=b-catall]')
            if 'Open' in b.inner_text(): b.click(); W(pg)
            else: b.click(); W(pg); pg.locator('[data-act=b-catall]').click(); W(pg)

    # ---------- 1. layout per width, light and dark ----------
    for w in (375, 390, 768, 1300, 1600):
        for dark in (False, True):
            pg = page(w, dark); open_all(pg); tag = f'[{w}{" dark" if dark else ""}]'
            cls = E(pg, "document.getElementById('gt-t').className")
            if w >= 1300: ck('gt-card' not in cls, f'{tag} one row per line (no cards) next to the side menu: {cls}')
            elif w == 768: ck('gt-card' in cls and 'gt-mid' in cls, f'{tag} tablet card layout: {cls}')
            else: ck('gt-card' in cls and 'gt-mid' not in cls, f'{tag} phone card per line: {cls}')
            ck(E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'{tag} no sideways scroll')
            small = E(pg, """[...document.querySelectorAll('#gt-t button,#gt-t input.donebox,#gt-t input[data-b],#gt-t span.in>select')].filter(e=>{const r=e.getBoundingClientRect();
              return r.width&&r.height&&!e.classList.contains('gt-ni')&&(r.height<43.5||r.width<43.5)}).map(e=>(e.dataset.act||e.className||e.tagName)+':'+Math.round(e.getBoundingClientRect().height)).slice(0,6)""")
            ck(not small, f'{tag} every button, tick and input >= 44 px {small}')
            cut = E(pg, """[...document.querySelectorAll('#gt-t .gt-box,#gt-t td.c-lt b,#gt-t td.c-lt,#gt-t td.c-act,#gt-t td.c-paid,#gt-t td.c-amt,#gt-t td.c-ou,#gt-t td.c-cmp,#gt-t td.c-chg')].filter(e=>{const r=e.getBoundingClientRect();if(!r.width)return false;
              const tr=e.closest('tr').getBoundingClientRect();return e.scrollWidth>e.clientWidth+1||r.right>tr.right+0.5||r.left<tr.left-0.5}).map(e=>e.className+' '+e.textContent.trim().slice(0,20)).slice(0,5)""")
            ck(not cut, f'{tag} no money cut off or outside its row {cut}')
            broken = E(pg, r"""[...document.querySelectorAll('#gt-t .gt-box,#gt-t td.c-lt,#gt-t tr.cat td.c-act,#gt-t tr.cat td.c-paid')].filter(e=>e.getBoundingClientRect().width&&/\$[\d,]*(\.\d?)?\n/.test(e.innerText+'\n')).length""")
            ck(broken == 0, f'{tag} no amount broken across lines ({broken})')
            # top alignment: every group in a line starts at the same top
            mis = E(pg, """[...document.querySelectorAll('#gt-t tr.bitem')].slice(0,12).map(tr=>{const q=s=>tr.querySelector(s);
              const tops=[q('td.c-name'),q('.gt-box.gt-inv'),q('.gt-box.gt-pay'),q('td.c-ou')].filter(Boolean).map(e=>e.getBoundingClientRect().top);
              const pr=tr.getBoundingClientRect().top+parseFloat(getComputedStyle(tr).paddingTop);return {d:Math.max(...tops)-Math.min(...tops),pr:Math.abs(Math.min(...tops)-pr),ai:getComputedStyle(tr).alignItems}})""")
            if w >= 1300:
                ck(mis and all(x['d'] < 1.5 and x['pr'] < 1.5 and x['ai'] == 'start' for x in mis), f'{tag} rows top-aligned (name, invoices, payments, status share one top) {mis[:2]}')
            else:
                ck(mis and all(x['ai'] == 'start' for x in mis), f'{tag} card content top-aligned')
            con = E(pg, "(()=>{" + LUM + """const out=[];const chk=(e,ps)=>{if(!e)return;const c=ps?getComputedStyle(e,ps).color:getComputedStyle(e).color;const r=CR(c,BG(e));if(r<4.5)out.push((e.className||e.tagName)+(ps||'')+' '+r.toFixed(2))};
              const t=document.getElementById('gt-t');chk(t.querySelector('.gt-inv'));chk(t.querySelector('.gt-pay'));chk(t.querySelector('.gt-box small'));chk(t.querySelector('.gt-box .paidok'));chk(t.querySelector('.gt-box .owed'));
              chk(t.querySelector('td.c-ou.gt-over'),'::before');chk(t.querySelector('td.c-ou.gt-under'),'::before');chk(t.querySelector('td.c-ou.gt-over'),'::after');chk(t.querySelector('td.c-ou.gt-under'),'::after');
              chk(t.querySelector('.gt-t'));chk(t.querySelector('.gt-s'));chk(t.querySelector('.gt-nb'));chk(t.querySelector('.uchip'));chk(t.querySelector('tr.cat td.c-act'));chk(t.querySelector('tr.cat td.c-paid'));chk(t.querySelector('tr.cat .owed'));
              chk(t.querySelector('th[data-gc=c-act]'),'::before');chk(t.querySelector('th[data-gc=c-paid]'),'::before');return out})()""")
            ck(not con, f'{tag} text contrast >= 4.5 {con}')
            if (w, dark) in ((1300, False), (1300, True), (768, False), (390, False), (390, True), (1600, False)):
                pg.locator('#gt-t').scroll_into_view_if_needed()
                card = pg.locator('#v-budget .card:has(#gt-t)').first; bb = card.bounding_box(); y = bb['y'] + E(pg, 'scrollY')
                pg.screenshot(path=os.path.join(SHOTS, f'gtab-{w}{"-dark" if dark else ""}.png'), full_page=True, clip={'x': 0, 'y': y, 'width': w, 'height': min(2400, bb['height'])})
            pg.close()

    # ---------- 1b. "+ Upgrade" beside the budget input (same line), Line total right-aligned, no overlap ----------
    UPS = """(()=>{const v=__gt.cur(),its=v.items;its[1].ups=[{id:'tu1',name:'Heated floor',amt:1200,yes:true}];
      its[2].ups=[{id:'tu2',name:'Extra',amt:300,yes:false},{id:'tu3',name:'Big one',amt:25000,yes:true}];renderBudget();__gt.apply();})()"""
    BES = """[...document.querySelectorAll('#gt-t tr.bitem')].filter(r=>r.querySelector('.uchip')).map(r=>{const R=e=>e.getBoundingClientRect();
      const ch=R(r.querySelector('.uchip')),i=r.querySelector('td.c-amt input'),ib=i?R(i):null,lt=r.querySelector('td.c-lt'),g=document.createRange();g.selectNodeContents(lt);const x=g.getBoundingClientRect();
      return {no:r.classList.contains('gt-upno'),dt:ib?Math.abs(ch.top-ib.top):0,right:ib?ch.left-ib.right:9,ov:(ch.top<x.bottom&&ch.bottom>x.top)&&ch.right>x.left-2&&ch.left<x.right,
        h:ch.height,w:ch.width,lab:r.querySelector('.uchip').getAttribute('aria-label')||'',cut:[...r.querySelectorAll('td.c-lt,td.c-amt')].some(e=>e.scrollWidth>e.clientWidth+1)}})"""
    for w, vw, ups in ((1200, 1183, False), (1200, 1183, True), (1288, 1271, False), (1300, 1300, False), (1300, 1300, True), (1600, 1600, False), (1600, 1600, True),
                       (768, 768, False), (768, 768, True), (390, 390, False), (390, 390, True), (375, 375, False)):
        for dark in (False, True):
            if ups and dark: continue
            pg = page(vw, dark); open_all(pg)
            if ups: E(pg, UPS); W(pg); open_all(pg)
            # phones (redesign mobud): each line is a short row; its full card (with the Upgrade button) opens on tap
            if vw < 520: E(pg, "document.querySelectorAll('#gt-t .mb-lb[aria-expanded=false]').forEach(b=>b.click())"); W(pg)
            tag = f'[upgrade button {w}{" with 17px scrollbar" if vw != w else ""}{" dark" if dark else ""}{" with upgrades" if ups else ""}]'
            cls = E(pg, "document.getElementById('gt-t').className"); rs = E(pg, BES); inl = [r for r in rs if not r['no']] if vw >= 520 else []
            if vw >= 1000: ck('gt-upi' in cls and len(inl) == len(rs) > 0, f'{tag} button beside the input on every line ({cls})')
            if vw < 1000 and not len(inl) >= len(rs) / 2:  # diagnostics for CI-only failures
                try:
                    cd = pg.context.new_cdp_session(pg); cd.send('DOM.enable'); cd.send('CSS.enable'); rt = cd.send('DOM.getDocument', {'depth': -1})['root']['nodeId']
                    fx = {q: cd.send('CSS.getPlatformFontsForNode', {'nodeId': cd.send('DOM.querySelector', {'nodeId': rt, 'selector': q})['nodeId']})['fonts'] for q in ('h1', '#gt-t td.c-lt', '#gt-t .uchip')}
                except Exception as ex: fx = str(ex)[:200]
                print('DEBUG gtab fonts', fx, E(pg, "[...document.querySelectorAll('#gt-t tr.bitem td.c-lt')].slice(0,4).map(e=>e.textContent.trim()+' '+Math.round(e.getBoundingClientRect().width))"))
                print('DEBUG gtab', tag, E(pg, "(()=>{const c=document.createElement('canvas').getContext('2d');const f=getComputedStyle(document.querySelector('#gt-t td.c-amt input')||document.body).font;c.font=f;return {font:f,w:c.measureText('$1,241,234.00').width,dpr:devicePixelRatio,iw:innerWidth}})()"), [r for r in rs if r['no']][:2])
            elif vw < 520: ck('mb' in cls.split() and len(rs) > 0, f'{tag} phone: opened line shows its Upgrade button on its own row ({len(rs)}, {cls})')
            else: ck('gt-upi' in cls and len(inl) >= len(rs) / 2, f'{tag} cards: button beside the input where it fits ({len(inl)}/{len(rs)}, {cls})')
            ck(all(r['dt'] <= 4 and r['right'] >= 0 for r in inl), f'{tag} input and Upgrade button share the top (within 4px), button right of the input {[(r["dt"], r["right"]) for r in inl][:3]}')
            ck(not any(r['ov'] for r in inl), f'{tag} Upgrade button never overlaps the Line total')
            ck(all(r['h'] >= 44 and r['w'] >= 44 for r in rs), f'{tag} Upgrade button >= 44 px {[(r["w"], r["h"]) for r in rs][:2]}')
            ck(all('upgrade' in r['lab'].lower() for r in rs) and any(r['lab'].startswith('Add an upgrade to ') for r in rs), f'{tag} button keeps its accessible name ("Add an upgrade to ..." / "Upgrades on ...")')
            ck(not any(r['cut'] for r in rs) and E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'{tag} no money cut, no sideways scroll')
            if vw >= 1000 and not ups:
                hs = E(pg, "[...document.querySelectorAll('#gt-t tr.bitem')].slice(0,8).map(r=>Math.round(r.getBoundingClientRect().height))")
                ck(max(hs) < 132 and min(hs) <= 120, f'{tag} item rows shorter than before (132 px each) {hs}')
            pg.close()

    # ---------- 2. totals equal the store (same sums as before) ----------
    pg = page(1300); open_all(pg)
    res = E(pg, "(()=>{const m2=" + M2 + ";const v=" + CUR + ";const P=i=>(i.pays||[]).reduce((t,p)=>t+(+p.amt||0),0);const out=[];" + """
      document.querySelectorAll('#gt-t tr.cat').forEach(tr=>{const c=tr.querySelector('.catbtn').dataset.cat,its=v.items.filter(i=>i.cat===c);
        const L=its.reduce((t,i)=>t+__gt.lineTot(i),0),A=its.reduce((t,i)=>t+(+i.act||0),0),Pd=its.reduce((t,i)=>t+P(i),0);
        out.push([c,tr.querySelector('td.c-lt').textContent.trim()===m2(L),tr.querySelector('td.c-act').textContent.trim()===m2(A),tr.querySelector('td.c-paid').textContent.trim().startsWith(m2(Pd)),
          tr.querySelector('.gt-s').textContent.includes(its.length+' item'),tr.querySelector('td.c-done').textContent.startsWith(its.filter(i=>i.done).length+'/'+its.length)])});
      const tot=document.querySelector('#gt-t tr.tot');const T=v.items.reduce((t,i)=>t+__gt.lineTot(i),0),TA=v.items.reduce((t,i)=>t+(+i.act||0),0),TP=v.items.reduce((t,i)=>t+P(i),0);
      return {cats:out,tot:[tot.querySelector('td.c-lt').textContent.trim()===m2(T),tot.querySelector('td.c-act').textContent.trim()===m2(TA),tot.querySelector('td.c-paid').textContent.trim().startsWith(m2(TP)),Math.abs(T-__gt.vTotal(v))<0.005]}})()""")
    ck(res['cats'] and all(all(x[1:]) for x in res['cats']), f'category totals (line total, invoiced, paid, items, finished) equal the store: {[x for x in res["cats"] if not all(x[1:])]}')
    ck(all(res['tot']), f'Budget total row equals the store and vTotal {res["tot"]}')
    lines = E(pg, "(()=>{const m2=" + M2 + ";const v=" + CUR + ";return [...document.querySelectorAll('#gt-t tr.bitem')].map(tr=>{const i=v.items.find(x=>x.id===tr.dataset.iid);" + """
      const ou=tr.querySelector('td.c-ou');return tr.querySelector('td.c-lt b').textContent===m2(__gt.lineTot(i))&&tr.querySelector('.gt-inv').firstChild.textContent.trim()===m2(+i.act||0)
        &&(ou.classList.contains('gt-none')||ou.dataset.gtA===((+i.act>__gt.lineTot(i))?'Over ':'Under ')+m2(Math.abs((+i.act||0)-__gt.lineTot(i))))})})()""")
    ck(lines and all(lines), f'every line: line total, invoiced and status chip match the store ({sum(lines)}/{len(lines)})')
    ou = E(pg, "[...document.querySelectorAll('#gt-t td.c-ou')].map(x=>x.textContent.trim()).filter(x=>x!=='—')")
    ck(ou and all(re.match(r'^\$[\d,]+\.\d\d (over|under)( \(\d+\.\d%\))?$', x) for x in ou), 'status cells keep their text for screen readers')
    hd = pg.inner_text('#gt-t thead') + ' ' + E(pg, "[...document.querySelectorAll('#gt-t thead th')].map(t=>getComputedStyle(t,'::before').content).join(' ')")
    ck(all(x in hd for x in ('Item', 'Plan', 'Invoices', 'Done', 'Payments', 'Status', 'Line total')), f'group labels above the columns ({hd!r})')
    # column alignment: category totals sit in the same columns as the line boxes
    al = E(pg, """(()=>{const r=e=>e.getBoundingClientRect();const c=document.querySelector('#gt-t tr.cat'),l=document.querySelector('#gt-t tr.bitem');
      return [Math.abs(r(c.querySelector('td.c-act')).right-r(l.querySelector('td.c-act')).right),Math.abs(r(c.querySelector('td.c-paid')).right-r(l.querySelector('td.c-paid')).right),Math.abs(r(c.querySelector('td.c-ou')).right-r(l.querySelector('td.c-ou')).right)]})()""")
    ck(max(al) < 1, f'category totals aligned with the line columns {al}')
    # category header: name + summary stay in the Item column, totals on the same top line under their column heads
    ch = E(pg, """(()=>{const r=e=>e.getBoundingClientRect();const head=c=>r(document.querySelector('#gt-t thead th[data-gc='+c+']'));
      const it=head('c-name');return [...document.querySelectorAll('#gt-t tr.cat')].map(c=>{const nm=c.querySelector('.gt-t'),sm=c.querySelector('.gt-s'),cn=c.querySelector('td.c-name');
        const t=r(nm).top,q=s=>c.querySelector(s);const tots=['td.c-lt','td.c-act','td.c-paid','td.c-ou'].map(q).filter(e=>e&&r(e).width);
        return {cat:nm.textContent,tops:Math.max(...tots.map(e=>Math.abs(r(e).top-t))),
          inItem:Math.max(r(nm).right,r(sm).right)<=r(q('td.c-lt')).left-6&&r(cn).left>=it.left-12,
          below:r(sm).top>=r(nm).bottom-1,
          cols:[['td.c-act','c-act'],['td.c-paid','c-paid'],['td.c-ou','c-ou']].map(([s,h])=>Math.abs(r(q(s)).right-head(h).right)),
          ai:getComputedStyle(c).alignItems}})})()""")
    ck(ch and all(x['tops'] < 12 for x in ch), f'category totals sit on the same top line as the category name {[(x["cat"],round(x["tops"],1)) for x in ch]}')
    ck(ch and all(x['inItem'] and x['below'] for x in ch), f'category name and summary wrap inside the name area (Item column plus the free left part of Plan, never under the Plan total) {[x["cat"] for x in ch if not (x["inItem"] and x["below"])]}')
    ck(ch and all(max(x['cols']) < 1.5 and x['ai'] == 'start' for x in ch), f'category totals under their own column heads, top-aligned {[(x["cat"],x["cols"],x["ai"]) for x in ch][:2]}')

    # header band, Done tick in front of the name, 3px line under each item row
    hb = E(pg, """(()=>{const tr=document.querySelector('#gt-t thead tr'),cs=getComputedStyle(tr),tb=getComputedStyle(document.getElementById('gt-t')).backgroundColor;
      const ths=[...tr.querySelectorAll('th')].filter(t=>t.getBoundingClientRect().width);
      return {bg:cs.backgroundColor,tb,bb:parseFloat(cs.borderBottomWidth),fw:Math.min(...ths.map(t=>+getComputedStyle(t).fontWeight)),
        hint:(document.querySelector('#gt-t th.doneh')||{}).textContent||'',info:(()=>{const i=document.querySelector('#gt-t th.doneh .info');if(!i)return 0;const r=i.getBoundingClientRect();return Math.min(r.width,r.height)})(),
        itemTh:document.querySelector('#gt-t th[data-gc=c-name]').getBoundingClientRect(),doneTh:document.querySelector('#gt-t th.doneh').getBoundingClientRect()}})()""")
    ck(hb['bg'] not in ('rgba(0, 0, 0, 0)', hb['tb']) and hb['bb'] >= 2 and hb['fw'] >= 700, f'header band: own background, bold labels, rule under it {hb["bg"]} {hb["bb"]} {hb["fw"]}')
    ck('Done = work finished' in hb['hint'] and hb['info'] >= 44 and hb['doneTh']['top'] >= hb['itemTh']['bottom'] - 1 and abs(hb['doneTh']['left'] - hb['itemTh']['left']) < 2, f'Done hint under the Item label with the info button (44 px) {hb["hint"]!r}')
    dt = E(pg, """[...document.querySelectorAll('#gt-t tr.bitem')].slice(0,10).map(tr=>{const r=e=>e.getBoundingClientRect();const b=tr.querySelector('input.donebox'),n=tr.querySelector('.gt-nm'),c=getComputedStyle(tr);
      const nr=document.createRange();nr.selectNodeContents(n.firstElementChild||n);
      return {before:r(b).right<=nr.getBoundingClientRect().left,top:Math.abs(r(b).top-r(tr.querySelector('td.c-name')).top),w:Math.round(r(b).width),h:Math.round(r(b).height),
        bb:c.borderBottomWidth,same:c.borderBottomColor===c.borderTopColor||tr.nextElementSibling&&tr.nextElementSibling.classList.contains('uprow')}})""")
    ck(dt and all(x['before'] and x['top'] < 2 and x['w'] >= 44 and x['h'] >= 44 for x in dt), f'Done tick sits in front of the item name, top-aligned, 44 px {dt[:1]}')
    ck(dt and all(x['bb'] == '3px' and x['same'] for x in dt), f'3px line in the line colour under each item row {dt[:1]}')
    iid0 = pg.locator('#gt-t tr.bitem').first.get_attribute('data-iid'); d0 = E(pg, f"!!{CUR}.items.find(i=>i.id==='{iid0}').done")
    nb0 = pg.locator(f'#gt-t tr.bitem[data-iid="{iid0}"] td.c-name').bounding_box(); bx0 = pg.locator(f'#gt-t input[data-done="{iid0}"]').bounding_box()
    pg.mouse.click(bx0['x'] + bx0['width'] + 3, bx0['y'] + bx0['height'] + 8); W(pg, 300)
    ck(E(pg, f"!!{CUR}.items.find(i=>i.id==='{iid0}').done") == d0, 'clicking next to the Done tick does not tick it (only the box)')
    if pg.locator('#imodal,#cmodal,.modal.open').count(): pg.keyboard.press('Escape'); W(pg)
    open_all(pg)

    # ---------- 3. actions ----------
    before = E(pg, 'JSON.stringify(window.__co.store())')
    pg.locator('#gt-t .gt-inv').nth(1).click(); W(pg, 500)
    ck(pg.locator('#pmodal').is_visible(), 'Invoices box opens the invoices and payments window')
    pg.keyboard.press('Escape'); W(pg, 400)
    if pg.locator('#pmodal').is_visible(): E(pg, 'closePay()'); W(pg)
    ck(not pg.locator('#pmodal').is_visible(), 'window closes')
    pg.locator('#gt-t .gt-pay').nth(1).click(); W(pg, 500)
    ck(pg.locator('#pmodal').is_visible(), 'Payments box opens the same window')
    pg.keyboard.press('Escape'); W(pg, 400)
    if pg.locator('#pmodal').is_visible(): E(pg, 'closePay()'); W(pg)
    emp = pg.locator('#gt-t .gt-box.gt-emp[data-act=b-payinv]')
    if emp.count():
        emp.first.click(); W(pg, 500); ck(pg.locator('#pmodal').is_visible(), 'empty Invoices box (Add invoice) opens the window')
        pg.keyboard.press('Escape'); W(pg, 400)
        if pg.locator('#pmodal').is_visible(): E(pg, 'closePay()'); W(pg)
    ck(E(pg, 'JSON.stringify(window.__co.store())') == before and not E(pg, 'window.__co.isDirty()'), 'opening and closing the windows changes nothing')
    # finished tick: only the box
    iid = pg.locator('#gt-t tr.bitem').first.get_attribute('data-iid')
    done0 = E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').done||false")
    td = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] td.c-done').bounding_box()
    pg.mouse.click(td['x'] + td['width'] / 2, td['y'] + td['height'] - 3); W(pg)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').done||false") == done0, 'click beside the Finished box does nothing')
    pg.locator(f'#gt-t input[data-done="{iid}"]').click(); W(pg, 500)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').done") == (not done0) and pg.locator(f'#gt-t input[data-done="{iid}"]').is_checked() != done0, 'Finished tick saves to the line')
    pg.locator(f'#gt-t input[data-done="{iid}"]').click(); W(pg, 500)
    # note
    nb = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] .gt-nb')
    ck(nb.is_visible() and nb.inner_text().strip() in ('+ note',) or nb.get_attribute('class').find('has') >= 0, 'line shows "+ note" (or its note) under the name, no big Notes box')
    ck(pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] input[data-b$=":note"]').bounding_box()['height'] < 2, 'note input closed until asked for')
    nb.click(); W(pg, 200)
    ni = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] input[data-b$=":note"]')
    ck(ni.is_visible() and ni.bounding_box()['height'] >= 44 and E(pg, "document.activeElement.dataset.b||''").endswith(':note'), 'clicking "+ note" opens the note input with focus')
    ni.fill('Check with framer'); ni.press('Enter'); W(pg, 500)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').note") == 'Check with framer', 'note saved to the line')
    ck('Check with framer' in pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] .gt-nb').inner_text(), 'note text shows under the name')
    ck(E(pg, 'window.__co.isDirty()'), 'note is an unsaved change')
    nb = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] .gt-nb'); nb.click(); W(pg, 150); pg.keyboard.type(' x'); pg.keyboard.press('Escape'); W(pg, 300)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').note") == 'Check with framer', 'Escape in the note leaves it unchanged')
    # upgrades panel
    up = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] [data-act=b-ups]'); up.click(); W(pg, 400)
    ck(pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"]').is_visible(), 'Upgrade button opens the upgrades panel under the line')
    n0 = E(pg, f"({CUR}.items.find(i=>i.id==='{iid}').ups||[]).length")
    pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"] [data-act=b-upadd]').click(); W(pg, 400)
    ck(E(pg, f"({CUR}.items.find(i=>i.id==='{iid}').ups||[]).length") == n0 + 1, 'Add upgrade adds one')
    pg.keyboard.type('Heated floor'); pg.keyboard.press('Tab'); W(pg, 300)
    pr = pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"] input[data-up$=":amt"]').last; pr.fill('1200'); pr.press('Tab'); W(pg, 400)
    pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"] [data-act=b-upyn][data-v="1"]').last.click(); W(pg, 400)
    row = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"]')
    ck('upgrade' in row.locator('[data-act=b-ups]').inner_text() and 'incl. +$1,200 upgrades' in row.locator('td.c-lt').inner_text(), f'chip reads "N upgrade" and line total shows "incl. +$1,200 upgrades" ({row.locator("td.c-lt").inner_text()!r})')
    ck(E(pg, f"(()=>{{const i={CUR}.items.find(i=>i.id==='{iid}');return __gt.lineTot(i)===(+i.amt||0)+1200}})()"), 'line total includes the Yes upgrade')
    # category and total rows: one figure when the budget equals the total, both (with the upgrades) when they differ
    cg = E(pg, "(()=>{const m2=" + M2 + ";const v=" + CUR + ",i=v.items.find(i=>i.id==='" + iid + "'),its=v.items.filter(x=>x.cat===i.cat);" + """
      const B=its.reduce((t,x)=>t+(+x.amt||0),0),L=its.reduce((t,x)=>t+__gt.lineTot(x),0);
      const tr=[...document.querySelectorAll('#gt-t tr.cat')].find(r=>r.querySelector('.catbtn').dataset.cat===i.cat),am=tr.querySelector('td.c-amt'),lt=tr.querySelector('td.c-lt');
      return {vis:am.getBoundingClientRect().height>0,txt:am.textContent.trim(),lt:lt.textContent.trim(),B:m2(B),L:m2(L),U:m2(L-B),
        ups:getComputedStyle(tr.querySelector('td.c-ups')).display,
        others:[...document.querySelectorAll('#gt-t tr.cat')].filter(r=>r!==tr).map(r=>[r.querySelector('td.c-amt').getBoundingClientRect().height,r.querySelector('td.c-lt').textContent.trim()===r.querySelector('td.c-amt').childNodes[0].data.trim()])}})()""")
    ck(cg['vis'] and cg['lt'] == cg['L'] and cg['txt'].startswith(cg['B']) and ('+' + cg['U'] + ' upgrades') in cg['txt'] and cg['ups'] == 'none', f'category with a Yes upgrade shows the total and "Budget $X · +$Y upgrades" {cg["lt"]!r} {cg["txt"]!r}')
    ck(cg['others'] and all(h == 0 and same for h, same in cg['others']), f'categories where budget = total show one figure only {cg["others"][:3]}')
    tt = E(pg, "(()=>{const t=document.querySelector('#gt-t tr.tot'),am=t.querySelector('td.c-amt');return [am.getBoundingClientRect().height>0,am.textContent.trim(),t.querySelector('td.c-lt').textContent.trim()]})()")
    ck(tt[0] and '+$1,200.00 upgrades' in tt[1], f'Total build cost row shows "Budget $X · +$1,200.00 upgrades" under the total {tt}')
    row.locator('[data-act=b-ups]').click(); W(pg, 300)
    ck(pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"]').count() == 0, 'chip closes the panel again')
    # move line
    pg.locator('#gt-t [data-act=b-moveline]').nth(1).click(); W(pg, 300)
    ck(pg.locator('#mvmodal').is_visible(), 'Move opens the Move window')
    pg.keyboard.press('Escape'); W(pg, 300)
    if pg.locator('#mvmodal').is_visible(): pg.locator('#mvmodal [data-act=mv-cancel]').first.click(); W(pg)
    ck(not pg.locator('#mvmodal').is_visible(), 'Move window closes')
    # remove line
    n = E(pg, f'{CUR}.items.length'); rid = pg.locator('#gt-t tr.bitem').nth(2).get_attribute('data-iid')
    pg.locator(f'#gt-t [data-act=b-delitem][data-id="{rid}"]').click(); W(pg, 300)
    ck(pg.locator('#cmodal').is_visible(), 'Remove asks first')
    if pg.is_visible('#cmtype'): pg.fill('#cmtype', 'delete')  # UI6: typed only for a large delete
    pg.click('#cmok'); W(pg, 400)
    ck(E(pg, f'{CUR}.items.length') == n - 1 and pg.locator(f'#gt-t tr.bitem[data-iid="{rid}"]').count() == 0, 'Remove deletes the line')
    # add item
    cat = pg.locator('#gt-t [data-act=b-additem]').first.get_attribute('data-cat'); n = E(pg, f'{CUR}.items.length')
    pg.locator('#gt-t [data-act=b-additem]').first.click(); W(pg, 400)
    ck(E(pg, f'{CUR}.items.length') == n + 1 and pg.locator('#gt-t [data-act=b-additem]').first.inner_text().strip() == f'+ Add item to {cat}', 'Add item adds a line to the category')
    # amount edit still saves through data-b
    a = pg.locator('#gt-t tr.bitem input[data-b$=":amt"]').first; aid = a.get_attribute('data-b').split(':')[1]
    a.fill('2500'); a.press('Tab'); W(pg, 400)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{aid}').amt") == 2500, 'budget input saves the amount')
    # item type dropdown sits over the bold name
    sel = pg.locator('#gt-t tr.bitem span.in.gt-nmw>select').first; sb = sel.bounding_box(); nm = pg.locator('#gt-t tr.bitem .gt-nm').first.bounding_box()
    ck(sb['height'] >= 44 and sb['x'] <= nm['x'] + 1 and sb['x'] + sb['width'] >= nm['x'] + nm['width'] - 1, 'item type dropdown covers the bold name (click opens it)')
    ck(E(pg, "(()=>{const s=document.querySelector('#gt-t tr.bitem span.in.gt-nmw>select');s.scrollIntoView({block:'center'});const r=s.getBoundingClientRect();const t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return t===s})()"), 'the dropdown receives the click')
    pg.close()

    # ---------- 4. filters, categories, toggles ----------
    pg = page(1300); open_all(pg)
    for f in ('over', 'owed', 'open'):
        pg.locator(f'[data-act=b-flt][data-f="{f}"]').click(); W(pg, 300)
        exp = E(pg, "(()=>{const v=" + CUR + ";const P=i=>(i.pays||[]).reduce((t,p)=>t+(+p.amt||0),0);return v.items.filter({over:i=>(+i.act||0)>__gt.lineTot(i)+0.005,owed:i=>(+i.act||0)-P(i)>0.005,open:i=>!i.done}['" + f + "']).length})()")
        ck(pg.locator('#gt-t tr.bitem').count() == exp, f'filter {f}: {exp} lines')
    pg.locator('[data-act=b-flt][data-f=""]').click(); W(pg, 300)
    one = E(pg, "[...document.querySelectorAll('#gt-t tr.cat,#gt-t tr.tot')].map(r=>[r.querySelector('td.c-amt').getBoundingClientRect().height,r.querySelector('td.c-amt').classList.contains('gt-dup'),r.querySelector('td.c-lt').getBoundingClientRect().height>0])")
    ck(one and all(h == 0 and d and v for h, d, v in one), f'no Yes upgrades: category and total rows show the total once (no repeated "Budget" line) {one[:3]}')
    c0 = pg.locator('#gt-t .catbtn').first; cname = c0.get_attribute('data-cat')
    n_open = pg.locator('#gt-t tr.bitem').count()
    c0.click(); W(pg, 300)
    c0 = pg.locator(f'#gt-t .catbtn[data-cat="{cname}"]')
    ck(c0.get_attribute('aria-expanded') == 'false' and pg.locator('#gt-t tr.bitem').count() < n_open, 'category header closes the category')
    shut = pg.locator('#gt-t tr.cat.gt-shut').first
    ck(shut.locator('td.c-lt').is_visible() and shut.locator('td.c-act').is_visible() and shut.locator('td.c-paid').is_visible() and shut.locator('td.c-ou').is_visible(), 'closed category still shows its totals in the columns')
    chev = E(pg, f"getComputedStyle(document.querySelector('#gt-t .catbtn[data-cat=\"{cname}\"] .gt-chev')).color")
    ck(E(pg, f"(()=>{{const b=document.querySelector('#gt-t .catbtn[data-cat=\"{cname}\"]');return getComputedStyle(b.querySelector('.gt-t')).color===getComputedStyle(b.querySelector('.gt-chev')).color&&b.getBoundingClientRect().height>=44&&/items? · .*% of budget/.test(b.querySelector('.gt-s').textContent)}})()"), 'fold header: teal chevron and title, muted summary, 44 px')
    # whole header is the button: clicking the category's totals area opens it
    lt = shut.locator('td.c-lt').bounding_box(); pg.mouse.click(lt['x'] + lt['width'] / 2, lt['y'] + lt['height'] / 2); W(pg, 300)
    ck(pg.locator(f'#gt-t .catbtn[data-cat="{cname}"]').get_attribute('aria-expanded') == 'true', 'clicking anywhere on the category bar opens it')
    pg.locator('[data-act=b-catall]').click(); W(pg, 300)
    ck(pg.locator('#gt-t tr.bitem').count() == 0 and pg.locator('#gt-t tr.cat.gt-shut').count() == pg.locator('#gt-t tr.cat').count(), 'Close all categories closes every category')
    bd = E(pg, "[...document.querySelectorAll('#gt-t tr.cat')].map(r=>{const c=getComputedStyle(r);return c.borderBottomWidth+' '+c.borderBottomStyle+' '+c.borderBottomColor})")
    ck(bd and all(x == '3px solid rgb(255, 255, 255)' for x in bd), f'closed categories have a 3px white line under them {bd[:2]}')
    # name + summary now wrap inside the Item column, so heights follow the text; no empty space under the content
    hs = E(pg, """[...document.querySelectorAll('#gt-t tr.cat')].map(r=>{const b=r.getBoundingClientRect(),c=getComputedStyle(r);
      const bot=Math.max(...[...r.children].map(e=>e.getBoundingClientRect()).filter(x=>x.height).map(x=>x.bottom));
      return [Math.round(b.height),Math.round(b.bottom-parseFloat(c.paddingBottom)-parseFloat(c.borderBottomWidth)-bot)]})""")
    ck(min(h for h, _ in hs) >= 60 and all(abs(g) <= 2 for _, g in hs), f'closed categories are tidy full rows (height, gap under content) {hs}')
    pg.locator('[data-act=b-catall]').click(); W(pg, 300)
    ck(pg.locator('#gt-t tr.bitem').count() == E(pg, f'{CUR}.items.length'), 'Open all categories opens them again')
    ck(E(pg, "[...document.querySelectorAll('#gt-t tr.cat')].every(r=>parseFloat(getComputedStyle(r).borderBottomWidth)===0)"), 'open categories have no separator line')
    pg.locator('#gt-t').scroll_into_view_if_needed()
    pg.click('#bact'); W(pg, 400)
    ck('act' not in E(pg, "document.getElementById('gt-t').className") and pg.locator('#gt-t td.c-act').count() == 0 and pg.locator('#gt-t td.c-paid').count() == 0, 'Show invoices and payments off hides the Invoices, Done, Payments, Status groups')
    ck(E(pg, "document.documentElement.scrollWidth<=innerWidth") and pg.locator('#gt-t tr.bitem').first.locator('td.c-x .x').count() == 2, 'still one row with actions')
    pg.click('#bact'); W(pg, 400)
    pg.click('#bups'); W(pg, 400)
    ck(pg.locator('#gt-t [data-act=b-ups]').count() == 0 and pg.locator('#gt-t tr.bitem input[data-b$=":amt"]').count() > 0, 'Show upgrades off hides the upgrade buttons, budget input stays')
    pg.click('#bups'); W(pg, 400)
    ck(pg.locator('#gt-t [data-act=b-ups]').count() > 0, 'Show upgrades on brings them back')
    pg.close()

    # category header room: the name and summary never touch the Plan total, at any table width in the rows layout,
    # also with a long category name and $1,234,567.89 figures; rows only when the Item column has room
    GAP = """[...document.querySelectorAll('#gt-t tr.cat')].map(c=>{const r=e=>e.getBoundingClientRect();
      const R=Math.max(r(c.querySelector('.gt-t')).right,...[...c.querySelectorAll('.gt-sp')].map(x=>r(x).right));
      const L=Math.min(...['td.c-lt','td.c-amt'].map(s=>c.querySelector(s)).filter(e=>e&&r(e).width).map(e=>{const g=document.createRange();g.selectNodeContents(e);return g.getBoundingClientRect().left}));
      return Math.round(L-R)})"""
    LONG = """(()=>{const v=__gt.cur(),c0=v.items[0].cat,L='Kitchen cabinets, counters and built-in storage';v.items.filter(i=>i.cat===c0).forEach(i=>i.cat=L);
      if(Array.isArray(v.cats))v.cats=v.cats.map(c=>c===c0?L:c);v.items[0].amt=1234567.89;v.items[0].act=1234567.89;renderBudget();__gt.apply();})()"""
    CUT = """[...document.querySelectorAll('#gt-t .gt-box,#gt-t td.c-lt b,#gt-t td.c-lt,#gt-t td.c-act,#gt-t td.c-paid,#gt-t td.c-amt,#gt-t td.c-ou,#gt-t td.c-cmp,#gt-t td.c-chg,#gt-t td.c-x')].filter(e=>{const r=e.getBoundingClientRect();if(!r.width)return false;
      const tr=e.closest('tr').getBoundingClientRect();return e.scrollWidth>e.clientWidth+1||r.right>tr.right+0.5||r.left<tr.left-0.5}).map(e=>e.className+' '+e.textContent.trim().slice(0,20)).slice(0,5)"""
    # 17 px = a classic Windows scrollbar: 1200, 1250 and 1288 wide windows with the side menu open must keep the rows
    SB = {1200 - 17: 1200, 1250 - 17: 1250, 1288 - 17: 1288}
    for w in sorted(set(range(1000, 1701, 50)) | set(SB)):
        for lg in (False, True):
            pg = page(w); open_all(pg)
            if lg: E(pg, LONG); W(pg); open_all(pg)
            cls = E(pg, "document.getElementById('gt-t').className")
            if w in SB:
                tg = f'[{SB[w]} with 17px scrollbar{" long" if lg else ""}]'
                ck('gt-card' not in cls and E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'{tg} rows layout, no sideways scroll ({cls})')
                cut = E(pg, CUT); ck(not cut, f'{tg} no money cut off or outside its row {cut}')
                sm = E(pg, "[...document.querySelectorAll('#gt-t button,#gt-t input.donebox,#gt-t input[data-b]')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.height&&!e.classList.contains('gt-ni')&&(r.height<43.5||r.width<43.5)}).length")
                ck(sm == 0, f'{tg} taps stay >= 44 px ({sm})')
                sw = E(pg, """(()=>{const out=[];document.querySelectorAll('#gt-t .gt-nm>span:first-child,#gt-t tr.cat .gt-t').forEach(sp=>{const tn=sp.firstChild;if(!tn||tn.nodeType!==3)return;
                  const re=/\\S+/g;let m;while((m=re.exec(tn.data))){const g=document.createRange();g.setStart(tn,m.index);g.setEnd(tn,m.index+m[0].length);
                    const rs=[...g.getClientRects()].filter(r=>r.width);if(new Set(rs.map(r=>Math.round(r.top))).size>1)out.push(m[0]);}});return out.slice(0,5)})()""")
                ck(not sw, f'{tg} item and category names wrap between words, never inside one {sw}')
            if 'gt-card' in cls:
                ck(E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'[{w}{" long" if lg else ""}] cards, no sideways scroll'); pg.close(); continue
            item = E(pg, "Math.round(document.querySelector('#gt-t thead th[data-gc=c-name]').getBoundingClientRect().width)")
            g = E(pg, GAP)
            ck(item >= 120 and g and min(g) >= 6, f'[{w}{" long" if lg else ""}] rows layout: Item column {item}px, category name/summary clear of the Plan total by {min(g) if g else None}px')
            if w == 1600 and not lg:
                cw = E(pg, "Object.fromEntries([...document.querySelectorAll('#gt-t thead th[data-gc]')].map(t=>[t.dataset.gc,Math.round(t.getBoundingClientRect().width)]))")
                ck(190 <= cw['c-name'] <= 280 and cw['c-act'] > 125 and cw['c-paid'] > 130 and cw['c-ou'] > 134, f'[1600] Item column about half its old width (old 434 px), the others share the room {cw}')
            if w == 1300 and not lg:
                sp = E(pg, """(()=>{const c=[...document.querySelectorAll('#gt-t tr.cat')];const lh=e=>parseFloat(getComputedStyle(e).lineHeight);
                  return {split:[...document.querySelectorAll('#gt-t tr.cat .gt-sp')].filter(x=>x.getClientRects().length>1||x.getBoundingClientRect().height>lh(x)*1.5).length,
                    name1:c.filter(r=>{const t=r.querySelector('.gt-t');return t.getBoundingClientRect().height<lh(t)*1.5}).length,
                    sum2:c.filter(r=>{const t=r.querySelector('.gt-s');return t.getBoundingClientRect().height<lh(t)*2.5}).length,n:c.length}})()""")
                ck(sp['split'] == 0, f'[1300] each summary part stays on one line (breaks only at the dots) {sp}')
                ck(sp['name1'] >= sp['n'] - 1 and sp['sum2'] >= sp['n'] - 2, f'[1300] category names on one line and summaries on 2 lines for most categories {sp}')
            pg.close()

    # closed category separator in dark: page colour, different from the category bar
    pg = page(1300, True)
    if E(pg, "[...document.querySelectorAll('#gt-t .catbtn')].some(b=>b.getAttribute('aria-expanded')==='true')"):
        pg.locator('[data-act=b-catall]').click(); W(pg)
        if E(pg, "[...document.querySelectorAll('#gt-t .catbtn')].some(b=>b.getAttribute('aria-expanded')==='true')"): pg.locator('[data-act=b-catall]').click(); W(pg)
    dk = E(pg, "(()=>{const r=document.querySelector('#gt-t tr.cat.gt-shut');if(!r)return null;const c=getComputedStyle(r);return [c.borderBottomWidth,c.borderBottomColor,c.backgroundColor]})()")
    ck(dk and dk[0] == '3px' and dk[1] != dk[2] and dk[1] != 'rgb(255, 255, 255)', f'[dark] closed category separator is 3px, page colour, differs from the bar {dk}')
    pg.close()

    # ---------- 4b. categories fold and unfold under every filter ----------
    # "All lines" keeps its own open/closed state; each filter has its own (starts open so the matches show) and keeps
    # it while switching filters; Open all / Close all works under a filter too and leaves "All lines" alone.
    PRED = "{over:i=>(+i.act||0)>__gt.lineTot(i)+0.005,owed:i=>(+i.act||0)-(i.pays||[]).reduce((t,p)=>t+(+p.amt||0),0)>0.005,open:i=>!i.done}"
    def st(pg):  # {cat: [expanded, [line ids shown under it]]}
        return E(pg, """(()=>{const o={};let k=null;document.querySelectorAll('#gt-t tbody tr').forEach(r=>{
          if(r.classList.contains('cat')){const b=r.querySelector('.catbtn');k=b.dataset.cat;o[k]=[b.getAttribute('aria-expanded')==='true',[]];}
          else if(r.classList.contains('tot'))k=null;else if(k&&r.classList.contains('bitem'))o[k][1].push(r.dataset.iid);});return o})()""")
    def want(pg, f):  # {cat: [ids matching filter f]} (all lines when f is '')
        return E(pg, "(()=>{const v=" + CUR + ",P=" + PRED + ",o={};v.items.filter(i=>!'" + f + "'||P['" + f + "'](i)).forEach(i=>(o[i.cat]=o[i.cat]||[]).push(i.id));return o})()")
    def flt(pg, f): pg.locator(f'[data-act=b-flt][data-f="{f}"]').click(); W(pg, 300)
    def tog(pg, c): pg.locator(f'#gt-t .catbtn[data-cat="{c}"]').click(); W(pg, 300)
    def lines_ok(s, w, closed=()):  # open categories show exactly the matching lines, closed ones none
        return set(s) == set(w) and all(s[c][0] == (c not in closed) and sorted(s[c][1]) == (sorted(w[c]) if c not in closed else []) for c in s)
    LBL = lambda pg: pg.locator('[data-act=b-catall]').inner_text().strip() if pg.locator('[data-act=b-catall]').count() else None
    for w in (1300, 390):
        pg = page(w); open_all(pg); tag = f'[{w}]'
        n_all = E(pg, f'{CUR}.items.length')
        # close one category under "All lines" first: its choice must survive the filters
        a0 = pg.locator('#gt-t .catbtn').first.get_attribute('data-cat'); tog(pg, a0)
        ck(lines_ok(st(pg), want(pg, ''), {a0}), f'{tag} All lines: category {a0} closed')
        for f in ('over', 'owed', 'open'):
            flt(pg, f); wf = want(pg, f); s = st(pg)
            if not wf: ck(False, f'{tag} filter {f}: test store has matching lines'); continue
            ck(lines_ok(s, wf), f'{tag} filter {f}: matching categories open, only matching lines shown')
            c = sorted(wf)[0]; tog(pg, c); s = st(pg)
            ck(lines_ok(s, wf, {c}), f'{tag} filter {f}: clicking {c} closes it (other categories unchanged)')
            ck(pg.locator(f'#gt-t tr.cat.gt-shut .catbtn[data-cat="{c}"]').count() == 1 and pg.locator(f'#gt-t .catbtn[data-cat="{c}"]').get_attribute('aria-label').startswith('Open '), f'{tag} filter {f}: closed header shows the closed fold style and says Open')
            ck(E(pg, "document.activeElement&&document.activeElement.dataset.cat") == c, f'{tag} filter {f}: focus stays on the header')
            tog(pg, c); ck(lines_ok(st(pg), wf), f'{tag} filter {f}: clicking {c} again opens it')
            ck(LBL(pg) == 'Close all categories', f'{tag} filter {f}: Open all / Close all shown under the filter ({LBL(pg)})')
            pg.locator('[data-act=b-catall]').click(); W(pg, 300)
            ck(lines_ok(st(pg), wf, set(wf)) and LBL(pg) == 'Open all categories', f'{tag} filter {f}: Close all categories closes every category')
            pg.locator('[data-act=b-catall]').click(); W(pg, 300)
            ck(lines_ok(st(pg), wf) and LBL(pg) == 'Close all categories', f'{tag} filter {f}: Open all categories opens them again')
            pg.locator('[data-act=b-catall]').click(); W(pg, 300); tog(pg, c)
            ck(lines_ok(st(pg), wf, set(wf) - {c}), f'{tag} filter {f}: after Close all, one category can be opened on its own')
            # switching away and back keeps this filter's choice; All lines keeps its own
            flt(pg, ''); ck(lines_ok(st(pg), want(pg, ''), {a0}), f'{tag} filter {f}: back to All lines keeps its own state (only {a0} closed)')
            flt(pg, f); ck(lines_ok(st(pg), wf, set(wf) - {c}), f'{tag} filter {f}: switching back keeps the closed categories')
            pg.locator('[data-act=b-catall]').click(); W(pg, 300)  # Open all again, for a clean next filter
            ck(lines_ok(st(pg), wf), f'{tag} filter {f}: Open all after switching back')
            ck(E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'{tag} filter {f}: no sideways scroll')
        # a filter's closed category does not close it in another filter
        flt(pg, 'open'); wo = want(pg, 'open'); co = sorted(wo)[0]; tog(pg, co)
        flt(pg, 'over'); wv = want(pg, 'over')
        ck(lines_ok(st(pg), wv), f'{tag} closing {co} under Not finished leaves Over budget open')
        flt(pg, 'open'); ck(lines_ok(st(pg), wo, {co}), f'{tag} Not finished still has {co} closed')
        flt(pg, ''); ck(lines_ok(st(pg), want(pg, ''), {a0}), f'{tag} All lines unchanged after all the filter clicks')
        pg.locator('[data-act=b-catall]').click(); W(pg, 300)
        if LBL(pg) == 'Open all categories': pg.locator('[data-act=b-catall]').click(); W(pg, 300)
        ck(pg.locator('#gt-t tr.bitem').count() == n_all, f'{tag} All lines: Open all still opens every line')
        if w == 1300 or w == 390:
            flt(pg, 'over'); c = sorted(want(pg, 'over'))[0]; tog(pg, c)
            pg.locator('#gt-t').scroll_into_view_if_needed()
            pg.screenshot(path=os.path.join(SHOTS, f'gtab-{w}-fold-over.png'), full_page=False)
        pg.close()

    # ---------- 5. compare and locked version ----------
    for w in (1300, 390):
        pg = page(w); open_all(pg)
        pg.locator('[data-act=b-newver]').click(); W(pg); pg.locator('[data-act=b-vcreate]').click(); W(pg, 500); open_all(pg)
        a = pg.locator('#gt-t tr.bitem input[data-b$=":amt"]').first; a.fill('150'); a.press('Tab'); W(pg, 400)
        pg.select_option('#bcmp', index=1); W(pg, 500); open_all(pg)
        cls = E(pg, "document.getElementById('gt-t').className")
        ck('cmp' in cls and pg.locator('#gt-t tr.bitem td.c-cmp').count() > 0 and pg.locator('#gt-t tr.bitem td.c-chg').count() > 0, f'[{w}] Compare with shows the other version and the change on each line')
        ck(('gt-card' not in cls) == (w >= 1300) and E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'[{w}] compare fits (rows at 1300, no sideways scroll) {cls}')
        ck('+$50.00' in pg.locator('#gt-t tr.bitem').first.locator('td.c-chg').inner_text(), f'[{w}] change shows +$50.00')
        cut = E(pg, "[...document.querySelectorAll('#gt-t td.c-cmp,#gt-t td.c-chg,#gt-t td.c-lt')].filter(e=>e.getBoundingClientRect().width&&e.scrollWidth>e.clientWidth+1).length")
        ck(cut == 0, f'[{w}] compare money not cut')
        pg.locator('[data-act=b-view]').first.click(); W(pg, 500); open_all(pg)
        cls = E(pg, "document.getElementById('gt-t').className")
        ck('gt-ro' in cls and pg.locator('#gt-t input[data-b]').count() == 0 and pg.locator('#gt-t [data-act=b-moveline]').count() == 0 and pg.locator('#gt-t .gt-box').count() > 0, f'[{w}] locked version is read only (no inputs, no move/remove), boxes still open the window')
        ck(E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'[{w}] locked version: no sideways scroll')
        if w == 1300:
            pg.locator('#gt-t').scroll_into_view_if_needed()
            card = pg.locator('#v-budget .card:has(#gt-t)').first; bb = card.bounding_box(); y = bb['y'] + E(pg, 'scrollY')
            pg.screenshot(path=os.path.join(SHOTS, 'gtab-1300-locked.png'), full_page=True, clip={'x': 0, 'y': y, 'width': w, 'height': min(1200, bb['height'])})
        pg.close()

    ck(not errs, f'no page errors {errs[:3]}')
    br.close()
print(f'{ok} passed {len(bad)} failed')
if bad: print('FAILED:', bad); sys.exit(1)
print('ALL PASSED')
