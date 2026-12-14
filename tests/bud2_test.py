"""bud2: Job budget setup cards fold to one-line headers so "Items" comes up the page.
usage: python3 tests/bud2_test.py out/ALL-test.html  (test store: b-karan being built, b-long with 3 build options)"""
import sys, os, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
INIT = open(os.path.join(HERE, 'mock_init.js')).read()
F = 'file://' + os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'ALL-test.html'))
SHOTS = os.path.join(HERE, 'out'); os.makedirs(SHOTS, exist_ok=True)
ok = []; bad = []
def ck(c, n, extra=''):
    (ok if c else bad).append(n); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(extra)) if extra and not c else ''))

ITEMS_Y = "(()=>{const h=[...document.querySelectorAll('#v-budget .card > h2')].find(x=>x.textContent.trim()==='Items');return h?Math.round(h.getBoundingClientRect().top+scrollY):null})()"
def tg(k): return f'#v-budget [data-act=bud2-tg][data-k={k}]'
def exp(pg, k): return pg.get_attribute(tg(k), 'aria-expanded')
def body_hidden(pg, k): return pg.evaluate(f"document.getElementById('bud2-b-{k}').hidden")
def go_budget(pg, bid):
    pg.select_option('#bsel', bid); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelectorAll('.modal:not([hidden]) button').forEach(x=>{if(/discard|continue|switch/i.test(x.textContent))x.click()})"); pg.wait_for_timeout(300)

with sync_playwright() as p:
    br = p.chromium.launch()
    def page(w, dark=False, extra=None):
        pg = br.new_page(viewport={'width': w, 'height': 900}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        pg.add_init_script(INIT)
        if dark: pg.add_init_script("localStorage.setItem('ec-theme','dark')")
        if extra: pg.add_init_script(extra)
        pg.goto(F + '#budget'); pg.wait_for_timeout(800); return pg, errs

    # ---------- 1. folded by default, summaries, Items high up ----------
    for w, lim in [(1300, 1200), (390, 2100)]:
        pg, errs = page(w); T = f'[{w}] '
        ck(pg.locator('#v-budget [data-act=bud2-tg]').count() == 3, T + 'three folds (Used by, Versions, Square footage)')
        ck(all(exp(pg, k) == 'false' and body_hidden(pg, k) for k in ['used', 'ver', 'sq']), T + 'all three start closed')
        s = {k: pg.inner_text(tg(k) + ' .bud2-s') for k in ['used', 'ver', 'sq']}
        ck(s['used'] == 'no project yet', T + 'Used by summary', s['used'])
        ck(re.fullmatch(r'v1 · \d{4}-\d\d-\d\d · current', s['ver']) is not None, T + 'Versions summary', s['ver'])
        ck(s['sq'] == '3,100 sq ft above grade + 1,400 basement · $282 / sq ft', T + 'Square footage summary', s['sq'])
        y = pg.evaluate(ITEMS_Y); print('   Items heading y at', w, '=', y)
        ck(y is not None and y < lim, T + f'Items heading is high up (< {lim}px)', y)
        hs = pg.evaluate("[...document.querySelectorAll('#v-budget [data-act=bud2-tg]')].map(b=>Math.round(b.getBoundingClientRect().height))")
        ck(min(hs) >= 44, T + 'fold buttons are >= 44px high', hs)
        ck(pg.get_attribute(tg('ver'), 'aria-controls') == 'bud2-b-ver' and pg.evaluate("document.querySelector('#v-budget .bud2-ver h2[data-vh] [data-act=bud2-tg]')!==null"), T + 'Versions toggle sits in the Versions heading (aria-controls, data-vh kept)')
        # actions stay on show while folded
        ck(pg.locator('[data-act="b-newver"]').is_visible() and pg.locator('[data-act="t-open"]').is_visible(), T + '+ New version and Manage item types visible while folded')
        ck(pg.locator('#blink').is_visible() and pg.locator('[data-act="b-link"]').is_visible(), T + 'no project yet: Link project row stays visible')
        # compare / show ticks moved to Items
        ck(pg.evaluate("!!document.querySelector('#bact').closest('.card').querySelector('.btable')") and pg.locator('#bact').is_visible() and pg.locator('#bups').is_visible() and pg.locator('#bcmp').is_visible(), T + 'Compare with and Show ticks are at the top of Items and visible')
        # no build options + amounts: one line at the bottom
        ck(pg.evaluate("(()=>{const d=document.querySelector('#v-budget > .dcardw.dnone');return !!d&&d.classList.contains('bud2-dl')&&d===document.querySelector('#v-budget').lastElementChild})()"), T + 'empty Build options card is one line at the bottom')
        ck('Comparing different homes for this lot?' in pg.inner_text('#v-budget .bud2-dl') and pg.locator('#v-budget .bud2-dl [data-act=b-ds-addopen]').is_visible(), T + 'one line says what it is for and has + Add build option')
        sw = pg.evaluate('document.documentElement.scrollWidth'); ck(sw <= w, T + 'no horizontal scroll', sw)
        if w == 390:
            pg.locator('#v-budget .bud2-dl').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SHOTS, 'bud2_dl_390.png'))
        ck(not errs, T + 'no page errors', errs[:3]); pg.close()

    # ---------- 2. open / close: mouse, keyboard, remembered, survives re-render and reload ----------
    pg, errs = page(1300)
    d0 = pg.evaluate('window.__co.isDirty()')
    pg.click(tg('sq')); pg.wait_for_timeout(150)
    ck(exp(pg, 'sq') == 'true' and not body_hidden(pg, 'sq') and pg.locator('#v-budget [data-b="ver:above"]').is_visible(), 'click opens Square footage and shows its fields')
    ck(pg.evaluate("JSON.parse(localStorage.getItem('bud2-folds')).sq===true"), 'open state saved on this device')
    pg.focus(tg('used')); pg.keyboard.press('Enter'); pg.wait_for_timeout(150)
    ck(exp(pg, 'used') == 'true' and pg.locator('#v-budget .bud2-used .bud2-body').is_visible(), 'Enter on the focused fold opens Used by')
    pg.keyboard.press('Space'); pg.wait_for_timeout(150)
    ck(exp(pg, 'used') == 'false' and body_hidden(pg, 'used'), 'Space closes it again')
    ck(pg.evaluate("document.activeElement.matches('[data-act=bud2-tg][data-k=used]')"), 'focus stays on the fold button')
    fo = pg.evaluate("(()=>{const b=document.querySelector('[data-act=bud2-tg][data-k=used]');const s=getComputedStyle(b);return s.outlineStyle+' '+s.outlineWidth})()")
    ck('solid' in fo, 'visible keyboard focus ring', fo)
    pg.click('#bact'); pg.wait_for_timeout(250); pg.click('#bact'); pg.wait_for_timeout(250)   # two re-renders
    ck(exp(pg, 'sq') == 'true' and exp(pg, 'used') == 'false' and exp(pg, 'ver') == 'false', 'fold states survive re-renders (Show invoices ticked off and on)')
    ck(pg.is_checked('#bact'), 'Show invoices and payments still works from its new place')
    ck(pg.evaluate('window.__co.isDirty()') == d0, 'opening and closing folds is not an unsaved change')
    pg.reload(); pg.wait_for_timeout(1600)
    ck(exp(pg, 'sq') == 'true' and exp(pg, 'ver') == 'false', 'fold states remembered after reload')
    # editing inside an open fold keeps it open after the re-render
    f = pg.locator('#v-budget [data-b="ver:above"]'); f.fill('3200'); f.press('Tab'); pg.wait_for_timeout(300)
    ck(exp(pg, 'sq') == 'true' and '3,200 sq ft above grade' in pg.inner_text(tg('sq') + ' .bud2-s'), 'summary follows the edit and the fold stays open', pg.inner_text(tg('sq') + ' .bud2-s'))
    f = pg.locator('#v-budget [data-b="ver:above"]'); f.fill('3100'); f.press('Tab'); pg.wait_for_timeout(300)
    # something inside a closed fold is clicked by script: it opens first
    pg.evaluate("document.querySelector('#bud2-b-ver [data-b=\"ver:note\"]').click()"); pg.wait_for_timeout(150)
    ck(exp(pg, 'ver') == 'true', 'a script click inside closed Versions opens it')
    pg.click(tg('ver')); pg.wait_for_timeout(100)
    # new version: Versions opens on its own so the new version is seen
    pg.click('[data-act="b-newver"]'); pg.wait_for_timeout(250); pg.click('[data-act="b-vcreate"]'); pg.wait_for_timeout(400)
    ck(exp(pg, 'ver') == 'true' and pg.locator('#v-budget [data-act="b-view"]').count() == 2, 'after + New version, Versions is open and shows both versions')
    ck(pg.inner_text(tg('ver') + ' .bud2-s').startswith('2 versions · showing v2'), 'Versions summary counts versions', pg.inner_text(tg('ver') + ' .bud2-s'))
    pg.click(tg('ver')); pg.wait_for_timeout(100)
    # view the locked v1 by script while folded: Versions opens so the way back is on show
    pg.evaluate("document.querySelector('#v-budget [data-act=\"b-view\"]').click()"); pg.wait_for_timeout(300)
    ck(exp(pg, 'ver') == 'true' and 'locked, view only' in pg.inner_text(tg('ver') + ' .bud2-s'), 'viewing a locked version opens Versions and says so')
    ck(not errs, 'no page errors', errs[:3]); pg.close()

    # ---------- 3. storage blocked: still works ----------
    pg, errs = page(1300, extra="Storage.prototype.setItem=function(){throw new Error('blocked')};const _g=Storage.prototype.getItem;Storage.prototype.getItem=function(k){if(k==='bud2-folds')throw new Error('blocked');return _g.call(this,k);};")
    pg.click(tg('ver')); pg.wait_for_timeout(150)
    ck(exp(pg, 'ver') == 'true' and pg.locator('#v-budget [data-b="ver:note"]').is_visible(), 'folds work when this device blocks storage')
    ck(not errs, 'no page errors with blocked storage', errs[:3]); pg.close()

    # ---------- 4. b-long: build options stay readable; Used by with a project ----------
    for w in (1300, 390):
        pg, errs = page(w); T = f'[{w}] b-long '
        go_budget(pg, 'b-long')
        ck(pg.inner_text(tg('used') + ' .bud2-s') == 'Longmoor - Imaan', T + 'Used by summary names the project', pg.inner_text(tg('used') + ' .bud2-s'))
        ck(not pg.locator('#blink').is_visible(), T + 'with a project, the link row is inside the fold')
        pg.click(tg('used')); pg.wait_for_timeout(150)
        ut = pg.inner_text('#v-budget .bud2-used')
        ck('No build option picked yet' in ut and 'Budget estimate' not in ut, T + '$0 build cost says no build option picked yet')
        ck("Unlink: the project keeps today's total as a fixed amount." in ut, T + 'Unlink note shown with a linked project')
        ck(pg.locator('#v-budget .dcardw').count() >= 1 and not pg.evaluate("!!document.querySelector('#v-budget .dcardw.bud2-dl')") and pg.locator('.dcard [data-act=b-ds-build]').count() == 3, T + 'Build options card not folded, 3 options with Build this option')
        if pg.locator('[data-act=b-ds-toggle][aria-expanded=false]').count(): pg.click('[data-act=b-ds-toggle]'); pg.wait_for_timeout(200)
        pg.evaluate("document.querySelector('.dcard [data-act=b-ds-build]').click()"); pg.wait_for_timeout(300)
        pg.evaluate("document.querySelector('#qmok')&&!document.querySelector('#qmodal').hidden&&document.querySelector('#qmok').click()"); pg.wait_for_timeout(500)
        ck(pg.locator('[data-act=b-ds-unbuild]').is_visible() and pg.locator('[data-act=b-ds-golines]').is_visible(), T + 'while building: Stop building and Go to budget lines visible')
        ck('You are building' in pg.inner_text('#v-budget .dcardw'), T + 'build options card keeps its explanation')
        pg.screenshot(path=os.path.join(SHOTS, f'bud2_built_{w}.png'), full_page=False)
        pg.click('[data-act=b-ds-golines]'); pg.wait_for_timeout(600)
        ck(pg.evaluate("document.activeElement.textContent.trim()") == 'Items', T + 'Go to budget lines still focuses Items')
        ck(pg.locator('#v-budget [data-act=bud2-tg]').count() == 3, T + 'after building, Versions and Square footage fold too')
        sw = pg.evaluate('document.documentElement.scrollWidth'); ck(sw <= w, T + 'no horizontal scroll', sw)
        ck(not errs, T + 'no page errors', errs[:3]); pg.close()

    # ---------- 5. widths and dark: no horizontal scroll, contrast of the summary ----------
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            pg, errs = page(w, dark, extra="localStorage.setItem('bud2-folds',JSON.stringify({used:true,ver:true,sq:true}))" if w == 768 else None)
            T = f'[{w} {"dark" if dark else "light"}] '
            sw = pg.evaluate('document.documentElement.scrollWidth'); ck(sw <= w, T + 'no horizontal scroll', sw)
            cr = pg.evaluate("""(()=>{const L=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(m[0])+.7152*f(m[1])+.0722*f(m[2])};
              const bg=el=>{while(el){const c=getComputedStyle(el).backgroundColor;if(c&&!/rgba\\(0, 0, 0, 0\\)|transparent/.test(c))return c;el=el.parentElement}return 'rgb(255,255,255)'};
              return [...document.querySelectorAll('#v-budget .bud2-s,#v-budget .bud2-t')].map(e=>{const a=L(getComputedStyle(e).color),b=L(bg(e));return Math.round((Math.max(a,b)+.05)/(Math.min(a,b)+.05)*100)/100})})()""")
            ck(min(cr) >= 4.5, T + 'fold text contrast >= 4.5', cr)
            if (w, dark) in [(390, True), (768, False)]:
                pg.locator(tg('used')).scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SHOTS, f'bud2_{w}_{"dark" if dark else "light"}.png'))
            ck(not errs, T + 'no page errors', errs[:3]); pg.close()
    br.close()
print(f'{len(ok)}/{len(ok) + len(bad)} passed')
print('ALL PASSED' if not bad else 'FAILED: ' + '; '.join(bad))
sys.exit(1 if bad else 0)
