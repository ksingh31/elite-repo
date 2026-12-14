"""Free page changes with unsaved changes + one Save / Discard / Go back popup (mods/wnav.*).
usage: python3 tests/wnav_test.py [out/ALL-test.html]"""
import sys, os
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'out/ALL-test.html'))
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read()
SHOTS = os.path.join(HERE, 'scratch/wnav/shots'); os.makedirs(SHOTS, exist_ok=True)
ok = fail = 0
def check(c, msg):
    global ok, fail
    if c: ok += 1; print('PASS', msg)
    else: fail += 1; print('FAIL:', msg)
def modals(pg): return pg.evaluate("[...document.querySelectorAll('.modal')].filter(m=>!m.hidden).map(m=>m.id)")
def btns(pg, sel): return [x.strip() for x in pg.evaluate("s=>[...document.querySelectorAll(s+' button')].filter(b=>!b.hidden).map(b=>b.textContent)", sel)]
def view(pg): return pg.evaluate('window.__co.curView()')
def edit(pg):
    pg.evaluate("location.hash='#inputs'"); pg.wait_for_timeout(300)
    i = pg.locator('#v-inputs input:visible').nth(1); i.fill('123457'); i.press('Tab'); pg.wait_for_timeout(250)
with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def newpage(w, dark=False, h='#home'):
        pg = br.new_page(viewport={'width': w, 'height': 900}, color_scheme='dark' if dark else 'light')
        pg.add_init_script(INIT)
        pg.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % ('dark' if dark else 'light'))
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: (errs.append('dialog ' + d.message), d.dismiss()))
        pg.goto('file://' + APP + h); pg.wait_for_timeout(900); return pg

    # ---- 1. moving between pages is never blocked by unsaved changes ----
    pg = newpage(1300); edit(pg)
    check(pg.evaluate('window.__co.isDirty()'), 'test made an unsaved change')
    pg.locator('a[href="#home"]:visible').first.click(); pg.wait_for_timeout(400)
    check(view(pg) == 'home' and modals(pg) == [], 'side menu Home: goes, no popup')
    check(pg.is_visible('#nbar') and pg.evaluate('window.__co.isDirty()'), 'yellow bar stays, changes kept')
    for h in ['budget', 'payables', 'vendors', 'billing', 'builder', 'tocheck', 'home']:
        pg.evaluate("h=>{location.hash=h}", '#' + h); pg.wait_for_timeout(350)
        check(view(pg) == h and modals(pg) == [], 'hash link to #%s: goes, no popup' % h)
    pg.go_back(); pg.wait_for_timeout(350)
    check(view(pg) == 'tocheck' and modals(pg) == [], 'browser Back: goes, no popup')
    pg.evaluate("location.hash='#payables'"); pg.wait_for_timeout(350)
    a = pg.locator('#bnav .bnav-tabs a[data-bn="vendors"]')
    if a.count():
        a.click(); pg.wait_for_timeout(400)
        check(view(pg) == 'vendors' and modals(pg) == [], 'Bills sub-tab: goes, no popup')
    # project switch / new project: no popup either
    pg.evaluate("location.hash='#inputs'"); pg.wait_for_timeout(300)
    opts = pg.evaluate("[...document.querySelectorAll('#proj option')].map(o=>o.value)")
    if len(opts) > 1:
        cur = pg.evaluate("window.__co.store().cur"); to = [o for o in opts if o != cur][0]
        pg.select_option('#proj', to); pg.wait_for_timeout(300)
        check(pg.evaluate("window.__co.store().cur") == to and modals(pg) == [], 'switching projects: no popup')
    check('projects or budgets' not in pg.content(), 'old "projects or budgets" wording gone')
    # Find (Ctrl K) result opens its page
    pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(300)

    # ---- typed but not added text on a page: asks with the one popup ----
    pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(500)
    if pg.locator('#bnewcat').count() == 0:
        e = pg.locator('[data-act="b-edit"]:visible')
        if e.count(): e.first.click(); pg.wait_for_timeout(300)
    if pg.locator('#bnewcat').count():
        pg.fill('#bnewcat', 'Landscaping extras')
        pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(400)
        check(view(pg) == 'budget' and modals(pg) == ['dmodal'], 'typed new category: leaving asks')
        check(btns(pg, '#dmodal') == ['Discard', 'Go back'], 'typed popup buttons Discard / Go back: %s' % btns(pg, '#dmodal'))
        pg.screenshot(path=SHOTS + '/typed-1300.png')
        pg.click('#d-keep'); pg.wait_for_timeout(200)
        check(view(pg) == 'budget' and pg.input_value('#bnewcat') == 'Landscaping extras', 'Go back keeps page and text')
        pg.locator('a[href="#home"]:visible').first.click(); pg.wait_for_timeout(400)
        check(modals(pg) == ['dmodal'], 'side menu with typed text asks too')
        pg.click('#d-discard'); pg.wait_for_timeout(400)
        check(view(pg) == 'home' and modals(pg) == [], 'Discard goes to the page')
    else:
        check(False, 'new category field not found')

    # ---- discard-all popup: Save for team / Discard / Go back ----
    pg.click('#nbar [data-act="nb-discard"]'); pg.wait_for_timeout(200)
    check(modals(pg) == ['qmodal'] and btns(pg, '#qmodal') == ['Save for team', 'Discard', 'Go back'], 'yellow bar Discard: %s' % btns(pg, '#qmodal'))
    pg.screenshot(path=SHOTS + '/discardall-1300.png')
    pg.click('#qmodal [data-act="q-cancel"]'); pg.wait_for_timeout(150)
    check(pg.evaluate('window.__co.isDirty()'), 'Go back keeps the changes')
    pg.click('#nbar [data-act="nb-discard"]'); pg.click('#qmok'); pg.wait_for_timeout(300)
    check(not pg.evaluate('window.__co.isDirty()'), 'Discard throws them away')
    # the old guard popup and the To check popup use the same words
    check(btns(pg, '#modal') == ['Save for team', 'Discard', 'Go back'], 'guard popup words %s' % btns(pg, '#modal'))
    check(btns(pg, '#tcleave') == ['Save', 'Discard', 'Go back'], 'To check leave popup words %s' % btns(pg, '#tcleave'))
    pg.close()

    # ---- line window: Esc on the vendor suggestions only closes the list; changed-window popup words ----
    pg = newpage(1300, h='#budget')
    pg.locator('#v-budget [data-act="b-pay"]').first.click(); pg.wait_for_timeout(400)
    add = pg.locator('#pmodal button:has-text("+ Add invoice")')
    if add.count():
        add.first.click(); pg.wait_for_timeout(200)
        pg.locator('#in-vendor').type('Oak', delay=20); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        check(modals(pg) == ['pmodal'], 'Esc in vendor suggestions: no popup, window stays (%s)' % modals(pg))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        check('dmodal' in modals(pg) and btns(pg, '#dmodal') == ['Discard', 'Go back'], 'second Esc: typed popup %s' % btns(pg, '#dmodal'))
        pg.click('#d-keep'); pg.wait_for_timeout(100)
        # Back while typing in the window asks, Discard closes the window and goes
        pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(400)
        check('dmodal' in modals(pg) and view(pg) == 'budget', 'page change with typed text in a window asks')
        pg.click('#d-discard'); pg.wait_for_timeout(400)
        check(view(pg) == 'home' and modals(pg) == [], 'Discard closes the window and goes')
    else:
        check(False, 'line window Add invoice not found')
    pg.close()
    # askDiscard with an undo: Save / Discard / Go back
    pg = newpage(1300)
    pg.evaluate("window.__wn.askDiscard(()=>{window.__k='save'},()=>{window.__k='undo'})"); pg.wait_for_timeout(100)
    check(btns(pg, '#dmodal') == ['Save', 'Discard', 'Go back'] and pg.inner_text('#dmt') == 'Keep your changes?', 'changed-window popup words %s' % btns(pg, '#dmodal'))
    pg.click('#d-discard'); check(pg.evaluate('window.__k') == 'save', 'Save keeps')
    pg.evaluate("window.__wn.askDiscard(()=>{window.__k='save'},()=>{window.__k='undo'})"); pg.click('#d-undo'); check(pg.evaluate('window.__k') == 'undo', 'Discard undoes')
    pg.close()

    # ---- yellow bar stays one line of buttons from 1100 wide; layout rules; screenshots ----
    for w, dark in [(1300, False), (1300, True), (1100, False), (768, False), (390, False), (390, True), (375, False)]:
        pg = newpage(w, dark); edit(pg); pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(300)
        t = '%d %s' % (w, 'dark' if dark else 'light')
        r = pg.evaluate("""()=>{const n=document.querySelector('#nbar'),bs=[...n.querySelectorAll('button')].map(b=>b.getBoundingClientRect());
          return {h:n.getBoundingClientRect().height,tops:[...new Set(bs.map(b=>Math.round(b.top)))],minh:Math.min(...bs.map(b=>b.height)),
          sx:document.documentElement.scrollWidth>innerWidth+1}}""")
        if w >= 1100: check(len(r['tops']) == 1 and r['h'] < 80, t + ' yellow bar buttons on one line, %dpx tall' % r['h'])
        check(not r['sx'], t + ' no sideways scroll')
        check(r['minh'] >= 40, t + ' bar buttons %dpx' % r['minh'])
        pg.screenshot(path=SHOTS + '/bar-%s.png' % t.replace(' ', '-'))
        pg.click('#nbar [data-act="nb-discard"]'); pg.wait_for_timeout(200)
        bb = pg.evaluate("[...document.querySelectorAll('#qmodal button')].filter(b=>!b.hidden).map(b=>{const r=b.getBoundingClientRect();return [r.height,r.right<=innerWidth]})")
        check(all(h >= 44 and inside for h, inside in bb), t + ' popup buttons >= 44px and on screen %s' % bb)
        pg.screenshot(path=SHOTS + '/popup-%s.png' % t.replace(' ', '-'))
        pg.close()
    check(errs == [], 'no page errors %s' % errs[:3])
    br.close()
print('wnav_test: %d passed, %d failed' % (ok, fail))
print('ALL PASSED' if not fail else 'FAILED')
sys.exit(1 if fail else 0)
