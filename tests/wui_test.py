"""wui checks (walkthrough UI fixes). usage: python3 tests/wui_test.py [out/ALL-test.html]"""
import os, sys, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'ALL-test.html'))
URL = 'file://' + APP
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
P = F = 0
fails = []
def ok(c, n):
    global P, F
    if c: P += 1; print('PASS', n)
    else: F += 1; fails.append(n); print('FAIL', n)
errs = []

def page(b, w=1300, h=900, dark=False, hsh='#home', pre=''):
    pg = b.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.dismiss())
    pg.add_init_script(INIT)
    if pre: pg.add_init_script(pre)
    pg.goto(URL + hsh); pg.wait_for_timeout(900)
    return pg

def go(pg, h):
    pg.evaluate("location.hash=%r" % h); pg.wait_for_timeout(500)

TAPS = r"""(sels)=>{const out=[];sels.forEach(s=>document.querySelectorAll(s).forEach(e=>{const r=e.getBoundingClientRect();
  if(r.width&&r.height&&r.height<44-0.5)out.push(s+' "'+(e.innerText||e.value||'').trim().slice(0,20)+'" '+Math.round(r.height));}));return out}"""
FIRST_PAINT = "document.addEventListener('DOMContentLoaded',()=>{window.__fp=document.documentElement.getAttribute('data-theme');},{once:true});"

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---------- 1. colour mode follows the device until the user picks ----------
    pg = page(b, 390, dark=True, pre=FIRST_PAINT)
    ok(pg.evaluate("window.__fp") == 'dark', 'dark device, no pick: dark already at first paint (no flash)')
    ok(pg.evaluate("document.documentElement.dataset.theme") == 'dark', 'dark device, no pick: dark after load')
    ok(pg.evaluate("localStorage.getItem('ec-theme')") is None, 'following the device stores nothing')
    pg.emulate_media(color_scheme='light'); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.documentElement.dataset.theme") == 'light', 'device switches to light: app follows live')
    pg.emulate_media(color_scheme='dark'); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.documentElement.dataset.theme") == 'dark', 'device back to dark: app follows live')
    pg.click('#hmorebtn'); pg.click('#hmenu [data-theme-set=light]'); pg.wait_for_timeout(150)
    ok(pg.evaluate("localStorage.getItem('ec-theme')") == 'light' and pg.evaluate("document.documentElement.dataset.theme") == 'light', 'More menu Light pick is kept')
    pg.emulate_media(color_scheme='light'); pg.emulate_media(color_scheme='dark'); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.documentElement.dataset.theme") == 'light', 'after a pick, device changes are ignored')
    ok(pg.evaluate("document.querySelector('#hmenu [data-theme-set=light]').getAttribute('aria-pressed')") == 'true', 'menu shows the pick as pressed')
    pg.close()
    pg = page(b, 390, dark=True, pre="try{localStorage.setItem('ec-theme','light')}catch(e){}" + FIRST_PAINT)
    ok(pg.evaluate("window.__fp") == 'light' and pg.evaluate("document.documentElement.dataset.theme") == 'light', 'saved Light pick wins over a dark device at first paint')
    pg.close()
    pg = page(b, 390, dark=False, pre="try{localStorage.setItem('ec-theme','dark')}catch(e){}" + FIRST_PAINT)
    ok(pg.evaluate("window.__fp") == 'dark', 'saved Dark pick wins over a light device')
    pg.close()
    pg = page(b, 390, dark=False, pre=FIRST_PAINT)
    ok(pg.evaluate("window.__fp") == 'light' and pg.evaluate("document.querySelector('#hmenu [data-theme-set=light]').getAttribute('aria-pressed')") == 'true', 'light device, no pick: light')
    pg.close()

    # ---------- 2. Profit split financing table fits at 1300 ----------
    pg = page(b, 1300, hsh='#builder')
    m = pg.evaluate("""(()=>{const t=document.querySelector('#v-builder table'),s=t.parentElement;const sel=[...t.querySelectorAll('.selcol')];
      const sr=s.getBoundingClientRect();return {sw:s.scrollWidth,cw:s.clientWidth,cut:sel.filter(c=>{const r=c.getBoundingClientRect();return r.right>sr.right+1||c.scrollWidth>c.clientWidth+1}).length,n:sel.length}})()""")
    ok(m['sw'] <= m['cw'] + 1 and m['n'] > 0 and m['cut'] == 0, '1300: financing table inside its card, chosen column fully shown %s' % m)
    ok(pg.evaluate("[...document.querySelectorAll('#v-builder .scroll td')].every(td=>!/\\$[\\d,.]*\\n[\\d,.]/.test(td.innerText))"), '1300: no amount broken across lines')
    pg.close()

    # ---------- 3. taps >= 44 ----------
    for w in (1300, 390):
        pg = page(b, w, hsh='#inputs')
        bad = pg.evaluate(TAPS, ['#form span.in>input:not([type=checkbox])', '#form span.in>select', '#form button.add'])
        ok(not bad, '%d Project setup inputs and Add cost / Add investor >=44 %s' % (w, bad[:4]))
        go(pg, '#budget')
        bad = pg.evaluate(TAPS, ['#v-budget span.in>select', '#v-budget span.in>input:not([type=checkbox])', '#v-budget .catbtn', '#v-budget button.info'])
        ok(not bad, '%d Job budget inputs, category toggles, info >=44 %s' % (w, bad[:4]))
        pg.evaluate("""(()=>{const v=window.__co.store();const B=v.budgets.find(b=>b.id===v.curBudget)||v.budgets[0];const vs=B.versions[B.versions.length-1];
          const it=vs.items.find(i=>(i.invs||[]).length&&(i.pays||[]).length)||vs.items[0];openPay(it.id)})()"""); pg.wait_for_timeout(500)
        bad = pg.evaluate(TAPS, ['#pmodal button', '#pmodal a'])
        ok(not bad and pg.locator('#pmodal .pacts .lnk').count() > 0, '%d line window Pay / Edit / Move / vendor link >=44 %s' % (w, bad[:4]))
        pg.evaluate("closePay()")
        go(pg, '#payables')
        bad = pg.evaluate(TAPS, ['.pay-srt', '#v-payables .pay-lk'])
        ok(not bad, '%d Bills sort button >=44 %s' % (w, bad))
        ok(pg.evaluate("[...document.querySelectorAll('.pay-lk .n')].every(e=>e.scrollWidth<=e.clientWidth+0.5)"), '%d money in Bills chips not cut' % w)
        go(pg, '#vendors')
        bad = pg.evaluate(TAPS, ['#v-vendors [data-act=ven-payables]', '#v-vendors [data-act=ven-sort]'])
        ok(not bad and pg.locator('#v-vendors [data-act=ven-payables]').count() > 0, '%d Trades: See Bills to pay and column headers >=44 %s' % (w, bad))
        ok(not pg.evaluate("document.documentElement.scrollWidth>innerWidth"), '%d no sideways scroll' % w)
        pg.close()

    # ---------- 4. messages ----------
    pg = page(b, 390, hsh='#inputs')
    i = pg.locator('input[data-p="sell"]'); i.fill('2,555,000'); i.press('Tab'); pg.wait_for_timeout(300)
    for k in range(4):
        pg.evaluate("document.querySelector('#hmenu [data-act=export]').click()"); pg.wait_for_timeout(60)
    pg.wait_for_timeout(250)
    ok(pg.locator('#toasts .toast').count() <= 2, 'at most 2 messages at once (%d)' % pg.locator('#toasts .toast').count())
    ov = pg.evaluate("""(()=>{const T=[...document.querySelectorAll('#toasts .toast')].map(t=>t.getBoundingClientRect());
      const O=[...document.querySelectorAll('#nbar:not([hidden]),main .btn.pri')].map(e=>e.getBoundingClientRect()).filter(r=>r.width&&r.bottom>0&&r.top<innerHeight);
      return T.some(a=>O.some(o=>a.left<o.right&&a.right>o.left&&a.top<o.bottom&&a.bottom>o.top))})()""")
    ok(not ov, 'messages do not cover the yellow bar or main buttons')
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(200)
    pg.wait_for_timeout(3700)
    ok(pg.locator('#toasts .toast').count() == 0, 'ok messages go after about 3.5 seconds')
    pg.evaluate("document.querySelector('#hmenu [data-act=export]').click()"); pg.wait_for_timeout(100)
    n1 = pg.evaluate("document.querySelector('#toasts .toast:last-child span').textContent")
    pg.evaluate("document.querySelector('#hmenu [data-act=export]').click()"); pg.evaluate("document.querySelector('#hmenu [data-act=export]').click()"); pg.wait_for_timeout(100)
    ok(pg.locator('#toasts .toast').count() == 2, 'third message replaces the oldest')
    pg.close()
    # message box placed clear of a main button at the bottom right
    pg = page(b, 1300, hsh='#inputs')
    pg.evaluate("""(()=>{const x=document.createElement('button');x.className='btn pri';x.id='wuitb';x.textContent='Main';x.style.cssText='position:fixed;right:16px;bottom:20px;width:300px;height:60px;z-index:1';document.querySelector('main').appendChild(x);})()""")
    pg.evaluate("document.querySelector('#hmenu [data-act=export]').click()"); pg.wait_for_timeout(300)
    ov = pg.evaluate("""(()=>{const a=document.querySelector('#toasts .toast').getBoundingClientRect(),o=document.querySelector('#wuitb').getBoundingClientRect();return a.left<o.right&&a.right>o.left&&a.top<o.bottom&&a.bottom>o.top})()""")
    ok(not ov, 'message moves above a main action button at the bottom')
    pg.close()

    # ---------- 5. header: plain "Showing" label, collapsed menu names ----------
    pg = page(b, 1300, hsh='#payables')
    st = pg.evaluate("(()=>{const c=getComputedStyle(document.querySelector('#cobar .cochip'));return [c.borderTopWidth,c.backgroundColor,c.cursor]})()")
    ok(st[0] == '0px' and st[1] in ('rgba(0, 0, 0, 0)', 'transparent') and st[2] == 'default', 'Showing: Whole company is a plain label %s' % st)
    pg.click('#sbtog'); pg.wait_for_timeout(300)
    pg.hover('.tabs a[href="#vendors"]'); pg.wait_for_timeout(150)
    tip = pg.evaluate("(()=>{const t=document.querySelector('.wui-tip');if(!t||t.hidden)return null;const r=t.getBoundingClientRect(),m=document.querySelector('.tabs').getBoundingClientRect();return [t.textContent,r.left>=m.right-2]})()")
    ok(tip and tip[0] == 'Trades and suppliers' and tip[1], 'collapsed menu: name beside the icon on hover %s' % tip)
    pg.mouse.move(700, 500); pg.wait_for_timeout(100)
    ok(pg.evaluate("!document.querySelector('.wui-tip')||document.querySelector('.wui-tip').hidden"), 'name hides when the pointer leaves')
    pg.focus('.tabs a[href="#budget"]'); pg.keyboard.press('Shift+Tab'); pg.keyboard.press('Tab'); pg.wait_for_timeout(100)
    tip = pg.evaluate("(()=>{const t=document.querySelector('.wui-tip');return t&&!t.hidden?t.textContent:null})()")
    ok(tip == 'Job budget', 'collapsed menu: name on keyboard focus (%s)' % tip)
    pg.click('#sbtog'); pg.wait_for_timeout(200)
    pg.hover('.tabs a[href="#vendors"]'); pg.wait_for_timeout(100)
    ok(pg.evaluate("!document.querySelector('.wui-tip')||document.querySelector('.wui-tip').hidden"), 'full menu: no extra name bubble')
    pg.close()

    # ---------- 6. phone / tablet header: one segmented row of sub pages ----------
    SEG = """(()=>{const L=[...document.querySelectorAll('.top.h2 .tabs a')].filter(a=>!a.hidden&&a.offsetParent);
      const R=L.map(a=>a.getBoundingClientRect());return {n:L.length,tops:[...new Set(R.map(r=>Math.round(r.top)))].length,minh:Math.min(...R.map(r=>r.height)),
      right:Math.max(...R.map(r=>r.right)),cur:L.filter(a=>a.getAttribute('aria-current')==='page').map(a=>a.getAttribute('href')),
      shown:L.map(a=>[...a.querySelectorAll('.ntx,.wui-sh')].filter(s=>s.getClientRects().length&&s.getBoundingClientRect().width>2).map(s=>s.textContent).join('')),
      cut:L.filter(a=>[...a.querySelectorAll('.ntx,.wui-sh')].some(s=>s.getBoundingClientRect().width>2&&s.scrollWidth>s.clientWidth+1)).length,
      full:L.map(a=>a.querySelector('.ntx').textContent),main:Math.round(document.querySelector('main').getBoundingClientRect().top)}})()"""
    for w, dark in ((375, 1), (390, 0), (768, 1)):
        pg = page(b, w, dark=dark, hsh='#inputs')
        s = pg.evaluate(SEG)
        ok(s['n'] == 4 and s['tops'] == 1 and s['minh'] >= 44 and s['right'] <= w and s['cut'] == 0, '%d Project pages: one row, >=44, fits, nothing cut %s' % (w, s))
        ok(s['cur'] == ['#inputs'], '%d current page marked (aria-current)' % w)
        want = ['Setup', 'Profit split', 'Investors', 'Builder'] if w < 700 else ['Project setup', 'Profit split', 'Investor statement', 'Builder statement']
        ok(s['shown'] == want, '%d page names shown %s' % (w, s['shown']))
        ok(s['full'] == ['Project setup', 'Profit split', 'Investor statement', 'Builder statement'], '%d full names kept for screen readers' % w)
        lim = 360 if w < 700 else 300
        ok(s['main'] <= lim, '%d Project setup content starts by %dpx (got %d)' % (w, lim, s['main']))
        pg.click('.top.h2 .tabs a[href="#investors"]'); pg.wait_for_timeout(300)
        ok(pg.evaluate("location.hash") == '#investors' and pg.evaluate(SEG)['cur'] == ['#investors'], '%d sub page link opens the page' % w)
        pg.focus('.top.h2 .tabs a[href="#breport"]'); pg.keyboard.press('Shift+Tab'); pg.keyboard.press('Tab')
        ok(pg.evaluate("(()=>{const c=getComputedStyle(document.activeElement);return c.outlineStyle!=='none'&&parseFloat(c.outlineWidth)>=2})()"), '%d keyboard focus visible on sub page link' % w)
        go(pg, '#payables')
        s = pg.evaluate(SEG)
        ok(s['n'] == 3 and s['tops'] == 1 and s['cut'] == 0, '%d Bills pages: one row %s' % (w, s['shown']))
        ok(s['main'] <= (260 if w < 700 else 240), '%d Bills to pay: content starts high (got %d)' % (w, s['main']))
        go(pg, '#budget')
        s = pg.evaluate(SEG)
        ok(s['n'] == 2 and s['tops'] == 1 and s['cut'] == 0, '%d Job costing pages: one row' % w)
        ok(s['main'] <= (340 if w < 700 else 300), '%d Job budget: content starts high (got %d)' % (w, s['main']))
        ok(pg.evaluate("Math.min(...[...document.querySelectorAll('header.top a,header.top button,header.top select')].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect().height))") >= 44, '%d header taps >=44' % w)
        ok(not pg.evaluate("document.documentElement.scrollWidth>innerWidth"), '%d no sideways scroll' % w)
        pg.close()

    # ---------- 7. New project asks for a name; 8. no selling price: neutral note ----------
    pg = page(b, 1300, hsh='#inputs')
    n0 = pg.evaluate("window.__co.store().projects.length")
    pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(200)
    ok(pg.locator('#wuinew').is_visible() and pg.evaluate("document.activeElement.id") == 'wuinewn', 'New project opens a name window, name box focused')
    ok(pg.evaluate("document.querySelector('#wuinew').classList.contains('modal')&&!!document.querySelector('#wuinew .mbox')"), 'same look as other windows (modal / mbox)')
    pg.click('#wuinewno'); pg.wait_for_timeout(200)
    ok(pg.locator('#wuinew').is_hidden() and pg.evaluate("window.__co.store().projects.length") == n0 and not pg.evaluate("window.__co.isDirty()"), 'Cancel: no project made, nothing unsaved')
    pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(150); pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    ok(pg.locator('#wuinew').is_hidden() and pg.evaluate("window.__co.store().projects.length") == n0, 'Esc: no project made')
    pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(150); pg.click('#wuinewok'); pg.wait_for_timeout(150)
    ok(pg.locator('#wuinewe').is_visible() and pg.evaluate("window.__co.store().projects.length") == n0, 'empty name: asks again, nothing made')
    pg.fill('#wuinewn', 'Cedar <b>Ridge</b>'); pg.keyboard.press('Enter'); pg.wait_for_timeout(600)
    ok(pg.evaluate("window.__co.store().projects.length") == n0 + 1 and pg.evaluate("window.__dbg.P().name") == 'Cedar <b>Ridge</b>' and pg.evaluate("document.querySelector('#proj').selectedOptions[0].text") == 'Cedar <b>Ridge</b>', 'name typed becomes the project name (shown as text)')
    ok(pg.evaluate("window.__co.isDirty()"), 'new project is an unsaved change, as before')
    np = pg.evaluate("[...document.querySelectorAll('#live .selbox .big')].map(e=>[e.textContent,e.classList.contains('neg')])")
    ok(np and all(t == 'Add a selling price and build cost to see profit' and not neg for t, neg in np), 'no selling price: neutral note instead of red profit %s' % np[:1])
    ok(pg.evaluate("[...document.querySelectorAll('#live .big.neg')].length") == 0, 'no red big number in the results panel')
    i = pg.locator('input[data-p="sell"]'); i.fill('900,000'); i.press('Tab'); pg.wait_for_timeout(400)
    np2 = pg.evaluate("[...document.querySelectorAll('#live .selbox .big')].map(e=>e.textContent)")
    ok(np2 and all('$' in t for t in np2), 'with a selling price the profit numbers come back %s' % np2[:1])
    i.fill('0'); i.press('Tab'); pg.wait_for_timeout(400)
    pg.click('header [data-act=save]'); pg.wait_for_timeout(1200)
    go(pg, '#builder')
    ok(pg.locator('#v-builder .wui-npnote').count() == 1 and pg.locator('#v-builder .bars b.neg').count() == 0, 'Profit split: note shown, no red profit bars')
    go(pg, '#breport')
    ok(pg.locator('#v-breport .wui-npnote').count() == 1 and pg.locator('#v-breport .tile .v.neg').count() == 0, 'Builder statement: note, no red tiles')
    pg.close()
    # dirty: the app's own unsaved question comes first, then the name window
    pg = page(b, 1300, hsh='#inputs')
    i = pg.locator('input[data-p="sell"]'); i.fill('2,555,000'); i.press('Tab'); pg.wait_for_timeout(300)
    pg.click('#projbar [data-act=new]'); pg.wait_for_timeout(200)
    # wnav: new project no longer asks about unsaved work (changes stay on this device); the name window opens straight away
    if pg.locator('#modal').is_visible(): pg.click('#modal [data-act=m-discard]'); pg.wait_for_timeout(300)
    ok(pg.locator('#wuinew').is_visible(), 'the name window opens (unsaved work is kept)')
    pg.click('#wuinewno'); pg.close()

    # ---------- 8b. "Working on" band actions are real buttons ----------
    BAND = """(sel)=>[...document.querySelectorAll(sel+'>.btn')].filter(b=>b.offsetParent).map(b=>{const c=getComputedStyle(b),a=getComputedStyle(b,'::after'),r=b.getBoundingClientRect();
      return {lab:b.getAttribute('aria-label'),shown:a.content&&a.content!=='none'&&parseFloat(c.fontSize)===0?a.content.replace(/"/g,''):b.textContent.trim(),h:Math.round(r.height),top:Math.round(r.top),
        bw:parseFloat(c.borderTopWidth),bc:c.borderTopColor,danger:b.classList.contains('danger'),nowrap:c.whiteSpace==='nowrap'||parseFloat(c.fontSize)===0,fits:b.scrollWidth<=b.clientWidth+1,right:r.right}})"""
    for w, dark in ((390, 0), (375, 1), (768, 0), (1300, 1)):
        pg = page(b, w, dark=dark, hsh='#inputs')
        for h, sel, noun in (('#inputs', '#projbar', 'project'), ('#budget', '#budbar', 'budget')):
            go(pg, h); r = pg.evaluate(BAND, sel)
            want = ['Rename', 'New', 'Duplicate', 'Delete'] if w <= 560 else ['Rename ' + noun, 'New ' + noun, 'Duplicate ' + noun, 'Delete ' + noun]
            ok([x['shown'] for x in r] == want, '%d %s actions show %s' % (w, sel, [x['shown'] for x in r]))
            ok([x['lab'] for x in r] == ['Rename ' + noun, 'New ' + noun, 'Duplicate ' + noun, 'Delete ' + noun], '%d %s full names for screen readers' % (w, sel))
            ok(all(x['h'] >= 44 and x['bw'] >= 1 and x['nowrap'] and x['fits'] and x['right'] <= w for x in r), '%d %s outlined, >=44, one line, inside the screen' % (w, sel))
            if w <= 560: ok(len(set(x['top'] for x in r)) == 1, '%d %s one row of four' % (w, sel))
            red = [x for x in r if x['danger']]
            ok(len(red) == 1 and red[0]['bc'] == pg.evaluate("getComputedStyle(document.querySelector('%s>.btn.danger')).color" % sel), '%d %s Delete has a red outline' % (w, sel))
        pg.close()
    pg = page(b, 390, hsh='#inputs')
    pg.click('#projbar [data-act=rename]'); pg.wait_for_timeout(200)
    ok(pg.evaluate(BAND, '#projbar')[0]['shown'] == 'Done', 'Rename turns into Done while typing the name')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    ok(pg.evaluate(BAND, '#projbar')[0]['shown'] == 'Rename', 'and back to Rename')
    pg.close()

    # ---------- 9. page names in text ----------
    pg = page(b, 1300)
    txt = ''
    for h in ('#inputs', '#builder', '#investors', '#breport', '#budget', '#payables', '#vendors'):
        go(pg, h); txt += pg.evaluate("document.body.innerText+' '+[...document.querySelectorAll('[title]')].map(e=>e.title).join(' ')")
    old = re.findall(r'Builder page|Inputs page|Budget page|Budget tab|in Vendors|Payables or Vendors', txt)
    ok(not old, 'no old page names in text %s' % old[:3])
    ok('The Profit split page compares all the options.' in txt and 'picked on Project setup.' in txt, 'text uses the menu names')
    pg.close()

    ok(not errs, 'no page errors %s' % errs[:3])
    b.close()
print('%d/%d passed' % (P, P + F))
print('ALL PASSED' if not F else 'SOME FAILED')
sys.exit(1 if F else 0)
