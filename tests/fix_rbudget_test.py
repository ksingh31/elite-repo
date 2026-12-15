"""Retest batch "rbudget" (Dec 14 retest log, batch G: budget screens): R29 R33 R34 R35.
usage: python3 tests/fix_rbudget_test.py [app.html]
Each section prints its bug id. Run it against the unfixed app to see the failures it reproduces.
R29  a one-off item type is not added to new budgets ("Only this budget"; Manage item types "New budgets" box);
     categories can be renamed (every line, Undo, Discard, two and three people after a save).
R33  To check: rows a filter hides are not answered by the bulk bar.
R34  small windows scroll inside the screen (375/390/1300, light + dark).
R35  the search mark stays after clicks and redraws until a new search or Esc, one at a time; the budget search
     "Matches: ..." marks the matching invoice / payment in the window (Activity rows on phones, cards on wide screens).
R32  owner decision: keep as is (not tested here)."""
import sys, os, json
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from tcmock import TCI
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_rbudget'); os.makedirs(TMP, exist_ok=True)
SHOTS = os.path.join(TMP, 'shots'); os.makedirs(SHOTS, exist_ok=True)
OK = BAD = 0
def ck(c, msg, extra=''):
    global OK, BAD
    if c: OK += 1; print('ok   ' + msg)
    else: BAD += 1; print('FAIL ' + msg + (('  ' + str(extra)[:300]) if extra != '' else ''))
def sec(t): print('\n== ' + t, flush=True)
def S(pg, js, a=None):
    try: return pg.evaluate(js, a) if a is not None else pg.evaluate(js)
    except Exception as e: return 'ERR ' + str(e)[:200]
def modals(pg): return S(pg, "[...document.querySelectorAll('.modal')].filter(m=>!m.hidden).map(m=>m.id)")
LATEST = "window.__co.store().budgets.find(b=>b.id==='b-demo').versions.at(-1)"
NOHSCROLL = "document.documentElement.scrollWidth<=innerWidth+1"
MARKED = "()=>[...document.querySelectorAll('.hl-mark,.fd-flash')].map(e=>e.tagName+'|'+(e.dataset.iid||e.dataset.pbi||e.dataset.pbp||e.id||''))"

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def ctx(w=1300, h=900, dark=False, init=None):
        c = br.new_context(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        c.add_init_script(init or paths.INIT)
        c.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % ('dark' if dark else 'light'))
        return c
    def page(c, path=None, h='#budget', wait=1000):
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + (path or APP) + h); pg.wait_for_timeout(wait); return pg
    def new_budget(pg, name):
        pg.click('#budbar [data-act="b-new"]'); pg.wait_for_timeout(300)
        if S(pg, "!!document.getElementById('bnm-in')"): pg.fill('#bnm-in', name)
        if 'qmodal' in modals(pg): pg.click('#qmok'); pg.wait_for_timeout(400)
        return S(pg, "()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id===s.curBudget);return {name:b.name,items:b.versions.at(-1).items.map(i=>i.cat+'|'+i.name),cats:b.versions.at(-1).cats}}")
    def to_demo(pg):
        S(pg, "()=>{const s=window.__co.store();s.curBudget='b-demo';location.hash='#budget';renderBudget();}"); pg.wait_for_timeout(350)
    def save(pg, name):
        n = S(pg, 'window.__pub') or 0
        pg.mouse.click(5, 5); S(pg, 'window.__co2.save()')
        pg.wait_for_function('window.__pub>%d' % n, timeout=20000); pg.wait_for_timeout(1500)
        f = os.path.join(TMP, name); open(f, 'w', encoding='utf-8').write(S(pg, 'window.__html')); return f

    # =============================== R29 ===============================
    sec('R29 one-off item types are not added to new budgets')
    c = ctx(); pg = page(c)
    pg.click('[data-act="b-additem"][data-cat="Site and foundation"]'); pg.wait_for_timeout(300)
    if S(pg, "!!document.getElementById('nt-input')"):
        pg.fill('#nt-input', 'Rock removal one-off'); pg.click('[data-act="b-ntadd"]'); pg.wait_for_timeout(300)
    alt = pg.locator('#bt-qalt:visible')
    ck(alt.count() == 1 and 'Only this budget' in (alt.inner_text() if alt.count() else ''), 'R29 + New item type asks: Only this budget / Every new budget')
    pg.screenshot(path=os.path.join(SHOTS, 'r29-ask-1300.png'))
    if alt.count(): alt.click()
    elif 'qmodal' in modals(pg): pg.click('#qmok')
    pg.wait_for_timeout(300)
    line = S(pg, "()=>" + LATEST + ".items.some(i=>i.name==='Rock removal one-off')")
    once = S(pg, "()=>(window.__co.store().catalog.find(c=>c.cat==='Site and foundation').once||[])")
    ck(line is True, 'R29 the line is named Rock removal one-off in this budget')
    ck(isinstance(once, list) and 'Rock removal one-off' in once, 'R29 it is kept as a one-off type (catalog .once)', once)
    ck(S(pg, "()=>window.__co.store().catalog.find(c=>c.cat==='Site and foundation').items.includes('Rock removal one-off')") is True,
       'R29 it is still in the Site and foundation dropdown list')
    nb = new_budget(pg, 'R29 test budget')
    ck(isinstance(nb, dict) and 'Site and foundation|Rock removal one-off' not in nb['items'], 'R29 a new budget does not start with the one-off type', nb if not isinstance(nb, dict) else nb['name'])
    ck(isinstance(nb, dict) and 'Site and foundation|Foundation' in nb['items'] and len(nb['items']) >= 50, 'R29 a new budget still starts with every standard type', nb if not isinstance(nb, dict) else len(nb['items']))
    # "Every new budget": a standard type
    to_demo(pg)
    pg.click('[data-act="b-additem"][data-cat="Site and foundation"]'); pg.wait_for_timeout(300)
    if S(pg, "!!document.getElementById('nt-input')"):
        pg.fill('#nt-input', 'Shoring standard'); pg.click('[data-act="b-ntadd"]'); pg.wait_for_timeout(300)
    if 'qmodal' in modals(pg): pg.click('#qmok'); pg.wait_for_timeout(300)
    nb = new_budget(pg, 'R29 test budget 2')
    ck(isinstance(nb, dict) and 'Site and foundation|Shoring standard' in nb['items'] and 'Site and foundation|Rock removal one-off' not in nb['items'],
       'R29 "Every new budget" type is in the next new budget, the one-off is not')
    errs += pg.errs; c.close()

    sec('R29 Manage item types: an existing type can be made a one-off ("New budgets" box)')
    c = ctx(); pg = page(c)
    pg.click('[data-act="t-open"]'); pg.wait_for_timeout(300)
    box = S(pg, "()=>{const c=window.__co.store().catalog,ci=c.findIndex(x=>x.cat==='Structure and envelope'),ti=c[ci].items.indexOf('Metal roofing');return ci+':'+ti}")
    sel = '#tmodal input[data-tstd="%s"]' % box
    has = pg.locator(sel).count() == 1
    ck(has and pg.is_checked(sel), 'R29 Manage item types shows a ticked "New budgets" box per type')
    if has:
        lab = pg.locator(sel).locator('xpath=following-sibling::span[1]')
        r = S(pg, "s=>{const i=document.querySelector(s).getBoundingClientRect();return [i.width,i.height]}", sel)
        ck(isinstance(r, list) and r[0] >= 44 and r[1] >= 44, 'R29 the box is a 44 px tap target', r)
        n0 = S(pg, 'window.__pub') or 0
        try: lab.click(timeout=1500)
        except Exception: pass
        pg.wait_for_timeout(300)
        ck(pg.is_checked(sel), 'R29 only the box is clickable (clicking its text does nothing)')
        pg.click(sel); pg.wait_for_timeout(1500)
        ck((S(pg, 'window.__pub') or 0) > n0, 'R29 the change saves for the team like every Manage item types change')
        ck('Metal roofing' in (S(pg, "()=>window.__co.store().catalog.find(c=>c.cat==='Structure and envelope').once||[]") or []), 'R29 Metal roofing is now a one-off')
    for w, dark in ((375, False), (390, True), (768, False), (1300, True)):
        S(pg, "([w])=>0", [w]); pg.set_viewport_size({'width': w, 'height': 800}); pg.wait_for_timeout(250)
        pg.screenshot(path=os.path.join(SHOTS, 'r29-types-%d.png' % w))
        ck(S(pg, NOHSCROLL) is True and S(pg, "()=>{const m=document.querySelector('#tmodal .mbox');return m.scrollWidth<=m.clientWidth+1}") is True, 'R29 Manage item types at %d: no sideways scroll' % w)
    pg.set_viewport_size({'width': 1300, 'height': 900})
    S(pg, "requestClose('tmodal')"); pg.wait_for_timeout(300)
    if 'qmodal' in modals(pg) or 'dmodal' in modals(pg): S(pg, "()=>{for(const id of ['qmodal','dmodal'])document.getElementById(id).hidden=true}")
    nb = new_budget(pg, 'R29 test budget 3')
    ck(isinstance(nb, dict) and 'Structure and envelope|Metal roofing' not in nb['items'] and 'Structure and envelope|Framing' in nb['items'], 'R29 a new budget no longer starts with Metal roofing')
    errs += pg.errs; c.close()

    sec('R29 categories can be renamed')
    c = ctx(); pg = page(c)
    n_lines = S(pg, "()=>" + LATEST + ".items.filter(i=>i.cat==='Site operations').length")
    b = pg.locator('[data-act="b-rencat"][data-cat="Site operations"]')
    ck(b.count() == 1, 'R29 "Rename category" under the category')
    if b.count():
        b.click(); pg.wait_for_timeout(300)
        pg.fill('#brc-in', 'Soft costs'); pg.click('#qmok'); pg.wait_for_timeout(300)
        ck('There is already a category called' in (S(pg, "(document.getElementById('brc-err')||{}).innerText||''") or ''), 'R29 a name already used is refused')
        pg.fill('#brc-in', 'Site running costs'); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    st = S(pg, "()=>{const s=window.__co.store(),v=" + LATEST + ";return {n:v.items.filter(i=>i.cat==='Site running costs').length,old:v.items.filter(i=>i.cat==='Site operations').length,cats:v.cats,cat:s.catalog.map(c=>c.cat)}}")
    ck(isinstance(st, dict) and st['n'] == n_lines and st['old'] == 0, 'R29 every line of the category moved to the new name (%s lines)' % n_lines, st)
    ck(isinstance(st, dict) and 'Site running costs' in st['cats'] and 'Site operations' not in st['cats'] and 'Site running costs' in st['cat'] and 'Site operations' not in st['cat'],
       'R29 the budget and the shared list use the new name')
    ck(pg.locator('#v-budget .catbtn[data-cat="Site running costs"]').count() == 1, 'R29 the category shows with its new name')
    ck((S(pg, "document.getElementById('savestate').innerText") or '').startswith('Unsaved changes'), 'R29 the rename is an unsaved change (yellow bar)')
    u = pg.locator('#toasts .bt-undo .bt-ubtn')
    ck(u.count() >= 1, 'R29 the note has Undo')
    if u.count():
        u.first.click(); pg.wait_for_timeout(300)
        ck(S(pg, "()=>" + LATEST + ".items.filter(i=>i.cat==='Site operations').length") == n_lines and 'Site operations' in S(pg, "()=>window.__co.store().catalog.map(c=>c.cat)"), 'R29 Undo puts the old name back')
    # Discard also undoes it
    if pg.locator('[data-act="b-rencat"][data-cat="Site operations"]').count():
        pg.click('[data-act="b-rencat"][data-cat="Site operations"]'); pg.wait_for_timeout(200); pg.fill('#brc-in', 'Ops'); pg.click('#qmok'); pg.wait_for_timeout(300)
        pg.click('#nbar [data-act=nb-discard]'); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(1200)
        ck(S(pg, "()=>window.__co.store().catalog.some(c=>c.cat==='Site operations')") is True and S(pg, "()=>" + LATEST + ".items.filter(i=>i.cat==='Site operations').length") == n_lines, 'R29 Discard undoes a rename')
    for w, dark in ((375, False), (390, True)):
        c2 = ctx(w, 800, dark); p2 = page(c2)
        S(p2, "()=>{gtCatSet('Site operations',true);renderBudget()}"); p2.wait_for_timeout(300)
        bb = p2.locator('[data-act="b-rencat"][data-cat="Site operations"]')
        if bb.count():
            bb.scroll_into_view_if_needed(); r = bb.bounding_box()
            ck(r and r['height'] >= 44, 'R29 %d: Rename category is a 44 px tap target' % w, r)
            p2.screenshot(path=os.path.join(SHOTS, 'r29-rencat-%d.png' % w))
            bb.click(); p2.wait_for_timeout(300)
            r = S(p2, "()=>{const m=document.querySelector('#qmodal .mbox').getBoundingClientRect();return m.right<=innerWidth+1&&m.left>=-1}")
            ck(r is True and S(p2, NOHSCROLL) is True, 'R29 %d: rename window fits, no sideways scroll' % w)
            p2.screenshot(path=os.path.join(SHOTS, 'r29-rencat-ask-%d-%s.png' % (w, 'dark' if dark else 'light')))
        else: ck(False, 'R29 %d: Rename category shown on phones' % w)
        errs += p2.errs; c2.close()
    errs += pg.errs; c.close()

    sec('R29 a rename reaches 2 and 3 people (save, the others reload)')
    cA, cB, cC = ctx(), ctx(), ctx()
    A = page(cA); Bp = page(cB); Cp = page(cC)
    # C has an unsaved budget change on a line of that category
    cid = S(Cp, "()=>" + LATEST + ".items.find(i=>i.cat==='Site operations').id")
    S(Cp, "id=>window.__sync.edit(s=>{const v=s.budgets.find(b=>b.id==='b-demo').versions.at(-1);v.items.find(i=>i.id===id).amt=4321;})", cid)
    if A.locator('[data-act="b-rencat"][data-cat="Site operations"]').count():
        A.click('[data-act="b-rencat"][data-cat="Site operations"]'); A.wait_for_timeout(200); A.fill('#brc-in', 'Site running costs'); A.click('#qmok'); A.wait_for_timeout(300)
        Y = save(A, 'r29-y.html')
        for P in (Bp, Cp): P.goto('file://' + Y + '#budget'); P.wait_for_timeout(1500)
        ck(S(Bp, "()=>" + LATEST + ".items.filter(i=>i.cat==='Site running costs').length") == n_lines and Bp.locator('#v-budget .catbtn[data-cat="Site running costs"]').count() == 1,
           'R29 2 people: B reloads and sees the renamed category')
        r = S(Cp, "id=>{const v=" + LATEST + ",i=v.items.find(x=>x.id===id);return {cat:i.cat,amt:i.amt,old:v.items.filter(x=>x.cat==='Site operations').length,cats:v.cats}}", cid)
        ck(isinstance(r, dict) and r['cat'] == 'Site running costs' and r['amt'] == 4321 and r['old'] == 0 and 'Site operations' not in r['cats'],
           'R29 3 people: C keeps their unsaved amount and gets the new category name', r)
        Z = save(Cp, 'r29-z.html'); Bp.goto('file://' + Z + '#budget'); Bp.wait_for_timeout(1500)
        r = S(Bp, "id=>{const v=" + LATEST + ",i=v.items.find(x=>x.id===id);return [i.cat,i.amt]}", cid)
        ck(r == ['Site running costs', 4321], 'R29 3 people: C saves, B reloads: renamed category and C\'s amount', r)
    else: ck(False, 'R29 rename for several people (no Rename category)')
    for P in (A, Bp, Cp): errs += P.errs
    for x in (cA, cB, cC): x.close()

    # =============================== R33 ===============================
    sec('R33 To check: the bulk answer changes only the rows the filter shows')
    c = ctx(init=TCI); pg = page(c, h='#tocheck', wait=1500)
    fl0 = S(pg, "()=>window.__tcdbg.store().budgets[0].versions.at(-1).items.find(i=>i.name==='Flooring').act")
    pg.click('#tc-r8 .ck .cb'); pg.click('#tc-r9 .ck .cb'); pg.wait_for_timeout(200)
    ck('Move all to Miscellaneous' in pg.inner_text('#tcbulk'), 'R33 (setup) two Category rows selected: Move all to Miscellaneous')
    pg.click('[data-act=tc-grp][data-g=dup]'); pg.wait_for_timeout(250)
    hidden = S(pg, "()=>[8,9].every(r=>{const e=document.getElementById('tc-r'+r);return !e||!e.getClientRects().length})")
    btn = S(pg, "()=>{const b=document.querySelector('#tcbulk [data-act=tc-bulkdo][data-k=sugmove]');return !!(b&&b.getClientRects().length)}")
    ck(hidden is True, 'R33 (setup) the Duplicates filter hides both rows')
    ck(btn is False, 'R33 the bulk bar does not offer to move the rows the filter hides')
    S(pg, "()=>{const b=document.querySelector('#tcbulk [data-act=tc-bulkdo][data-k=sugmove]');if(b)b.click()}"); pg.wait_for_timeout(250)
    np = S(pg, "()=>window.__tcdbg.TC().items.filter(x=>x.pending).length")
    ck(np == 0, 'R33 the hidden rows are not answered (no move staged)', np)
    pg.click('[data-act=tc-grp][data-g=all]'); pg.wait_for_timeout(250)
    ck('Move all to Miscellaneous' in pg.inner_text('#tcbulk') and '2 selected' in pg.inner_text('#tcbulk'), 'R33 back on All: the two rows are still selected')
    if pg.locator('#tcbulk [data-act=tc-bulkdo][data-k=sugmove]').count(): pg.click('#tcbulk [data-act=tc-bulkdo][data-k=sugmove]'); pg.wait_for_timeout(250)
    ck(pg.locator('#tc-r8.staged').count() == 1 and pg.locator('#tc-r9.staged').count() == 1, 'R33 shown rows: Move all works as before (both staged)')
    pg.click('#tcpbar [data-act=tc-saveall]'); pg.wait_for_timeout(800)
    fl2 = S(pg, "()=>window.__tcdbg.store().budgets[0].versions.at(-1).items.find(i=>i.name==='Flooring').act")
    ck(abs((fl0 or 0) - (fl2 or 0) - 539.98) < 0.01, 'R33 saved: Flooring -$539.98 as before', (fl0, fl2))
    errs += pg.errs; c.close()

    # =============================== R34 ===============================
    sec('R34 small windows scroll')
    LONG = "<p>" + "A long explanation line that makes this question window taller than a phone screen. " * 40 + "</p>"
    for w, h, dark in ((375, 640, False), (390, 700, True), (1300, 520, False), (1300, 520, True)):
        c = ctx(w, h, dark); pg = page(c)
        tag = '%dx%d %s' % (w, h, 'dark' if dark else 'light')
        S(pg, "h=>askQ('A long question',h,'OK',()=>{})", LONG); pg.wait_for_timeout(250)
        r = S(pg, "()=>{const m=document.querySelector('#qmodal .mbox'),b=m.getBoundingClientRect();return {top:b.top,bottom:b.bottom,sh:m.scrollHeight,ch:m.clientHeight,oy:getComputedStyle(m).overflowY}}")
        ck(isinstance(r, dict) and r['top'] >= -1 and r['bottom'] <= h + 1, 'R34 %s: the question window stays inside the screen' % tag, r)
        pg.screenshot(path=os.path.join(SHOTS, 'r34-%d-%s.png' % (w, 'dark' if dark else 'light')))
        # the body scrolls: wheel over the window brings OK into view
        pg.mouse.move(w / 2, h / 2)
        for _ in range(30): pg.mouse.wheel(0, 400); pg.wait_for_timeout(30)
        pg.wait_for_timeout(200)
        r = S(pg, "()=>{const b=document.getElementById('qmok').getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight+1}")
        ck(r is True, 'R34 %s: scrolling the window reaches its OK button' % tag)
        ck(S(pg, NOHSCROLL) is True, 'R34 %s: no sideways scroll' % tag)
        S(pg, "document.getElementById('qmodal').hidden=true")
        # the New version window on a short screen
        pg.click('[data-act="b-newver"]'); pg.wait_for_timeout(300)
        r = S(pg, "()=>{const m=document.querySelector('#vmodal .mbox');if(document.getElementById('vmodal').hidden)return 'closed';const b=m.getBoundingClientRect();return b.top>=-1&&b.bottom<=innerHeight+1}")
        ck(r is True, 'R34 %s: New version window inside the screen' % tag, r)
        errs += pg.errs; c.close()

    # =============================== R35 ===============================
    sec('R35 the Find mark stays after clicks and redraws, one at a time, until a new search or Esc')
    for w, dark in ((1300, False), (390, True)):
        tag = '%d %s' % (w, 'dark' if dark else 'light')
        c = ctx(w, 850, dark); pg = page(c, h='#home', wait=1000)
        # invoice: window opens and the invoice is marked; a click inside and a redraw keep it
        S(pg, "()=>window.__fd.go({t:'invoice',id:'v0364',lineId:'i13',budId:'b-demo',no:'QOZ66-H346674',vendor:'Meridian Tile Ltd.'})"); pg.wait_for_timeout(1400)
        ck(S(pg, MARKED) == ['DIV|v0364'], tag + ': R35 (setup) invoice marked', S(pg, MARKED))
        pg.click('#pmt'); pg.wait_for_timeout(200)
        cur = S(pg, "(document.querySelector('#pmodal [data-act=mio-view][aria-pressed=true]')||{dataset:{}}).dataset.v")
        pg.click('#pmodal [data-act=mio-view][data-v=%s]' % ('inv' if cur == 'act' else 'act')); pg.wait_for_timeout(250)
        pg.click('#pmodal [data-act=mio-view][data-v=%s]' % cur); pg.wait_for_timeout(250)
        ck(S(pg, MARKED) == ['DIV|v0364'], tag + ': R35 the invoice stays marked after a click and a redraw', S(pg, MARKED))
        # line: the window closes, only the line is marked; clicks elsewhere and redraws keep it
        S(pg, "()=>window.__fd.go({t:'line',lineId:'i30',budId:'b-demo'})"); pg.wait_for_timeout(1400)
        ck(S(pg, MARKED) == ['TR|i30'], tag + ': R35 one mark at a time (the line, not the old invoice)', S(pg, MARKED))
        if w < 600: ck(S(pg, "document.querySelector('#gt-t tr.bitem[data-iid=\"i30\"]').classList.contains('mb-x')") is True, tag + ': R35 the marked line is opened on the phone layout')
        pg.mouse.click(5, 300); pg.wait_for_timeout(200)
        S(pg, "window.__bs.set('')"); pg.wait_for_timeout(250)
        ck(S(pg, MARKED) == ['TR|i30'], tag + ': R35 the line stays marked after a click elsewhere and a redraw', S(pg, MARKED))
        if w < 600: ck(S(pg, "document.querySelector('#gt-t tr.bitem[data-iid=\"i30\"]').classList.contains('mb-x')") is True, tag + ': R35 the marked line stays open after the redraw')
        bg = S(pg, """()=>{const e=document.querySelector('.hl-mark,.fd-flash');if(!e)return null;
          const L=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=x=>{x/=255;return x<=0.03928?x/12.92:Math.pow((x+0.055)/1.055,2.4)};return 0.2126*f(m[0])+0.7152*f(m[1])+0.0722*f(m[2]);};
          const a=L(getComputedStyle(e).backgroundColor),b=L(getComputedStyle(e.querySelector('.gt-nm,.mb-ln,select,td')||e).color);return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);}""")
        ck(isinstance(bg, (int, float)) and bg >= 4.5, tag + ': R35 marked text is readable (contrast %.1f)' % (bg if isinstance(bg, (int, float)) else 0), bg)
        pg.screenshot(path=os.path.join(SHOTS, 'r35-line-%d.png' % w))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        ck(S(pg, MARKED) == [], tag + ': R35 Esc removes the mark')
        # a new search removes the old mark
        S(pg, "()=>window.__fd.go({t:'line',lineId:'i30',budId:'b-demo'})"); pg.wait_for_timeout(1400)
        S(pg, "window.__fd.open()"); pg.fill('#fd-q', 'Paint'); pg.wait_for_timeout(300)
        ck(S(pg, MARKED) == [], tag + ': R35 typing a new search removes the old mark', S(pg, MARKED))
        errs += pg.errs; c.close()

    sec('R35 budget search "Matches: ..." marks the matching invoice or payment')
    for w, dark in ((1300, False), (390, False), (375, True)):
        for q, kind, eid in (('QOZ66-H346674', 'pbi', 'v0364'), ('Framing materials', 'pbp', 'p0380')):
            tag = '%d %s %s' % (w, 'dark' if dark else 'light', q)
            c = ctx(w, 850, dark); pg = page(c)
            pg.fill('#bs-q', q); pg.wait_for_timeout(400)
            if w < 600: S(pg, "()=>{const t=document.querySelector('#gt-t tr.bitem[data-iid=\"i13\"] .mb-lb');if(t&&!t.closest('tr').classList.contains('mb-x'))t.click()}"); pg.wait_for_timeout(200)
            m = pg.locator('#gt-t tr.bitem[data-iid="i13"] .bs-why')
            ck(m.count() == 1, tag + ': R35 (setup) "Matches: ..." on Lumber + truss package')
            if not m.count(): errs += pg.errs; c.close(); continue
            m.first.scroll_into_view_if_needed(); m.first.click(); pg.wait_for_timeout(1400)
            sel = '#pmodal [data-%s="%s"]' % (kind, eid)
            ck(S(pg, "!document.getElementById('pmodal').hidden") is True, tag + ': R35 the invoices and payments window opens')
            got = S(pg, MARKED)
            ck(got == ['DIV|' + eid], tag + ': R35 the matching %s is marked' % ('invoice' if kind == 'pbi' else 'payment'), got)
            vis = S(pg, "s=>{const e=document.querySelector(s);if(!e)return false;const r=e.getBoundingClientRect();return r.height>0&&r.top>=-2&&r.bottom<=innerHeight+2}", sel)
            ck(vis is True, tag + ': R35 and scrolled into view')
            view = S(pg, "()=>document.querySelector('#pmodal .mio-row.hl-mark,#pmodal .mio-row.fd-flash')?'activity':'cards'")
            ck(view == ('activity' if w < 640 else 'cards'), tag + ': R35 marks what is showing (%s)' % view)
            other = 'inv' if w < 640 else 'act'
            pg.click('#pmodal [data-act=mio-view][data-v=%s]' % other); pg.wait_for_timeout(300)
            ck(S(pg, MARKED) == ['DIV|' + eid], tag + ': R35 the window redraws in the other view (%s): still marked' % other, S(pg, MARKED))
            pg.click('#pmodal [data-act=mio-view][data-v=%s]' % ('act' if other == 'inv' else 'inv')); pg.wait_for_timeout(300)
            ck(S(pg, MARKED) == ['DIV|' + eid], tag + ': R35 and back: still marked')
            pg.screenshot(path=os.path.join(SHOTS, 'r35-bs-%d-%s-%s.png' % (w, kind, 'dark' if dark else 'light')))
            ck(S(pg, NOHSCROLL) is True, tag + ': R35 no sideways scroll')
            errs += pg.errs; c.close()
    br.close()

ck(not errs, 'no page errors', errs[:5])
print('\nfix_rbudget: %d ok, %d failed' % (OK, BAD))
print('fix_rbudget: ' + ('ALL PASSED' if not BAD else '%d FAILED' % BAD))
sys.exit(1 if BAD else 0)
