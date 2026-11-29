"""Regression audit guard (waudit): every swap / switch style control that existed in the early build
(payables,vendors,billing,backup,home on base.html) must still be visible and working in the full build.
  - Move line (two-arrow swap icon, data-act=b-moveline) on every editable Job budget line, 375/390/768/1300/1600
  - it opens the Move window (#mvmodal) and closing it changes nothing
  - Bills to pay "Sorted: ... ⇅" (data-act=pay-sort) cycles the sort
  - Build option "Switch to this option" (data-act=b-ds-build) after one option is built
  - Invoice window Move… buttons (p-invmove / p-paymove)
  - Invoice review saving card keeps its ⇄ "also marks this row in the sheet" line
  - Export / Import / Light / Dark (moved into the header More menu) are reachable and Dark works
  - Version buttons (b-view) and Compare with (#bcmp) are reachable on the Job budget page
usage: python3 tests/waudit_test.py [out/ALL-test.html]"""
import os, sys
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out', 'ALL-test.html'))
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1
    else: bad.append(n); print('FAIL', n)

REACH = """sel=>{const L=[...document.querySelectorAll(sel)];let n=0;L.forEach(e=>{e.scrollIntoView({block:'center'});
  const r=e.getBoundingClientRect();if(r.width<=0||r.height<=0)return;const t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
  if(t&&(t===e||e.contains(t)))n++;});return [L.length,n];}"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, h='#budget', init=INIT, dark=False):
        pg = br.new_page(viewport={'width': w, 'height': 900}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(init); pg.goto('file://' + APP + h); pg.wait_for_timeout(900); return pg

    # 1. Move line swap icon: present and tappable on every line, every width, light and dark
    for w in (375, 390, 768, 1300, 1600):
        for dark in (False, True):
            pg = page(w, dark=dark)
            tot, reach = pg.evaluate(REACH, '[data-act=b-moveline]')
            ck(tot > 0 and reach == tot, f'move-line icon on every line at {w} dark={dark}: {reach}/{tot}')
            box = pg.locator('[data-act=b-moveline]').first.bounding_box()
            ck(box and box['height'] >= 44 and box['width'] >= 44, f'move-line tap target >=44px at {w}')
            ck(pg.locator('[data-act=b-moveline] svg path[d^="M7 4 3 8"]').count() == tot, f'move-line keeps its two-arrow icon at {w}')
            pg.close()
    pg = page(1300)
    before = pg.evaluate('JSON.stringify(window.__co.store())')
    pg.locator('[data-act=b-moveline]').first.click(); pg.wait_for_timeout(300)
    ck(pg.locator('#mvmodal').is_visible(), 'move-line opens the Move window')
    ck(pg.locator('#mvmodal').get_attribute('hidden') is None and 'Move' in pg.inner_text('#mvbody'), 'Move window has its content')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    if pg.locator('#mvmodal').is_visible():
        pg.locator('#mvmodal [data-act=mv-cancel]').first.click(); pg.wait_for_timeout(200)
    ck(not pg.locator('#mvmodal').is_visible(), 'Move window closes')
    ck(pg.evaluate('JSON.stringify(window.__co.store())') == before and not pg.evaluate('window.__co.isDirty()'), 'opening and closing Move changes nothing')
    # change the category of a line through the swap icon, then discard
    iid = pg.locator('[data-act=b-moveline]').nth(2).get_attribute('data-id')
    cat0 = pg.evaluate("id=>{const b=window.__co.store().budgets.find(x=>x.id===window.__co.store().curBudget);const v=b.versions[b.versions.length-1];return v.items.find(i=>i.id===id).cat}", iid)
    pg.locator('[data-act=b-moveline]').nth(2).click(); pg.wait_for_timeout(300)
    to = pg.evaluate("c=>[...document.querySelectorAll('#mv-cat option')].map(o=>o.value).find(v=>v&&v!==c)", cat0)
    pg.select_option('#mv-cat', to); pg.wait_for_timeout(200)
    pg.click('#mv-ok'); pg.wait_for_timeout(400)
    cat1 = pg.evaluate("id=>{const b=window.__co.store().budgets.find(x=>x.id===window.__co.store().curBudget);const v=b.versions[b.versions.length-1];return v.items.find(i=>i.id===id).cat}", iid)
    ck(cat1 == to and cat1 != cat0, f'swap icon moves the line to another category ({cat0} -> {cat1})')
    ck(pg.evaluate('window.__co.isDirty()'), 'the move is an unsaved change')
    pg.close()

    # 2. Invoice window Move… buttons
    pg = page(1300)
    pg.evaluate("""()=>[...document.querySelectorAll('[data-act=b-pay]')].find(b=>/[1-9] invoice/.test(b.innerText)).click()""")
    pg.wait_for_timeout(500)
    ck(pg.locator('[data-act=p-invmove]:visible').count() > 0, 'invoice window: Move… on invoices')
    ck(pg.locator('[data-act=p-paymove]:visible').count() > 0, 'invoice window: Move… on payments')
    pg.close()

    # 3. Bills to pay sort (⇅) cycles
    pg = page(1300, '#payables')
    s = pg.locator('[data-act=pay-sort]')
    ck(s.count() == 1 and s.is_visible() and '⇅' in s.inner_text(), 'Bills to pay: ⇅ sort button visible')
    t0 = s.inner_text(); s.click(); pg.wait_for_timeout(300)
    ck(pg.locator('[data-act=pay-sort]').inner_text() != t0 and 'oldest' in pg.locator('[data-act=pay-sort]').inner_text(), 'Bills to pay: sort switches to oldest first')
    pg.close()

    # 4. Build option switch after building one
    for w in (1300, 390):
        pg = page(w)
        pg.select_option('#bsel', 'b-long'); pg.wait_for_timeout(500)
        pg.locator('[data-act=b-ds-build]').first.click(); pg.wait_for_timeout(300)
        pg.locator('#qmodal [data-act=q-ok]').click(); pg.wait_for_timeout(700)
        sw = pg.locator('[data-act=b-ds-build]:visible')
        ck(sw.count() == 2 and all('Switch to this' in sw.nth(i).inner_text() for i in range(sw.count())), f'build option "Switch to this option" on the other options at {w}')
        pg.close()

    # 5. Invoice review saving card keeps the ⇄ sheet line
    try:
        import tcmock
        pg = page(1300, '#tocheck', tcmock.TCI); pg.wait_for_timeout(600)
        pg.locator('[data-act=tc-do]:visible').first.click(); pg.wait_for_timeout(300)
        st = pg.locator('.st3').first
        ck(st.count() == 1 and st.is_visible() and '⇄' in st.inner_text(), 'Invoice review: ⇄ sheet line on the saving card')
        pg.close()
    except ImportError:
        print('SKIP Invoice review check (tests/tcmock.py missing)')

    # 6. Export / Import / Light / Dark in the More menu
    for w in (1300, 390):
        pg = page(w, '#home')
        pg.click('#hmorebtn'); pg.wait_for_timeout(200)
        for sel, n in (('[data-act=export]', 'Export'), ('#implbl', 'Import'), ('[data-theme-set=light]', 'Light'), ('[data-theme-set=dark]', 'Dark')):
            ck(pg.locator(sel).is_visible(), f'More menu: {n} reachable at {w}')
        pg.click('[data-theme-set=dark]'); pg.wait_for_timeout(200)
        ck(pg.evaluate("document.documentElement.getAttribute('data-theme')") == 'dark', f'Dark mode switch works at {w}')
        pg.close()

    # 7. Versions: Compare with visible, version buttons one tap away
    for w in (1300, 390):
        pg = page(w)
        ck(pg.locator('#bcmp').is_visible(), f'Compare with select visible at {w}')
        if not pg.locator('[data-act=b-view]').first.is_visible():
            pg.locator('[data-act=bud2-tg]', has_text='Versions').first.click(); pg.wait_for_timeout(300)
        ck(pg.locator('[data-act=b-view]').first.is_visible(), f'version buttons reachable at {w}')
        pg.close()

    ck(not errs, 'no page errors: ' + '; '.join(errs[:3]))
    br.close()
print(f'waudit_test: {ok} passed, {len(bad)} failed')
print('ALL PASSED' if not bad else 'FAILED: ' + '; '.join(bad))
sys.exit(1 if bad else 0)
