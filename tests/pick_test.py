"""pick: every dropdown uses the app's look and the app's own open list (mods/pick.js / pick.css).
usage: python3 tests/pick_test.py [out/ALL-test.html]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
URL = 'file://' + APP
# the budget picker needs two budgets: the repo's sample store has one, so a copy gets a made-up second budget
import json as _json
_h = open(APP, encoding='utf-8').read(); _T = '<script id="store" type="application/json">'
_x = _h.index(_T) + len(_T); _y = _h.index('</script>', _x); _st = _json.loads(_h[_x:_y])
if len(_st['budgets']) < 2:
    _b2 = _json.loads(_json.dumps(_st['budgets'][0])); _b2['id'] = 'b-pick2'; _b2['name'] = 'Second test budget'; _st['budgets'].append(_b2)
    _f = os.path.join(__import__('paths').OUT, 'pick-2budgets.html')
    open(_f, 'w', encoding='utf-8').write(_h[:_x] + _json.dumps(_st).replace('<', '\\u003c') + _h[_y:]); URL = 'file://' + _f
# type-ahead target: a project whose first two letters no other project shares, not the first entry
_names = [p.get('name') or '' for p in _st['projects']]
TA = next((n for n in _names[1:] if n[:2].strip() and sum(1 for m in _names if m[:2].lower() == n[:2].lower()) == 1), _names[-1])
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read()
P = F = 0
fails = []
def ok(c, n):
    global P, F
    if c: P += 1; print('PASS', n)
    else: F += 1; fails.append(n); print('FAIL', n)
errs = []

def page(b, w=1300, h=900, dark=False, hsh='#inputs'):
    pg = b.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.dismiss())
    pg.add_init_script(INIT)
    pg.goto(URL + hsh); pg.wait_for_timeout(900)
    return pg

def go(pg, h):
    pg.evaluate("location.hash=%r" % h); pg.wait_for_timeout(500)

LOOK = """s=>{const e=document.querySelector(s),c=getComputedStyle(e),r=e.getBoundingClientRect();return {h:Math.round(r.height),bw:c.borderTopWidth,
  rad:c.borderTopLeftRadius,pr:parseFloat(c.paddingRight),fw:+c.fontWeight,app:c.appearance,bg:c.backgroundColor,img:c.backgroundImage.slice(0,20),
  right:r.right,cw:document.documentElement.clientWidth}}"""
LIST = """()=>{const b=document.getElementById('pk-list');if(!b||b.hidden)return null;const r=b.getBoundingClientRect(),o=[...b.querySelectorAll('[role=option]')];
  return {role:b.getAttribute('role'),n:o.length,sel:o.filter(x=>x.getAttribute('aria-selected')==='true').map(x=>x.textContent.trim()),
  minh:Math.min(...o.map(x=>Math.round(x.getBoundingClientRect().height))),l:r.left,r:r.right,t:r.top,b:r.bottom,cw:document.documentElement.clientWidth,ih:innerHeight,
  bg:getComputedStyle(b).backgroundColor,act:(b.querySelector('.pk-o.on')||{}).textContent||''}}"""
HS = "document.documentElement.scrollWidth-document.documentElement.clientWidth"
EXP = "s=>document.querySelector(s).getAttribute('aria-expanded')"

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---------- 1. closed look of both pickers: 44px, 1px line border, 10px corners, room for the chevron, bold ----------
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            T = '%d%s ' % (w, ' dark' if dark else '')
            pg = page(b, w, dark=dark)
            for h, s in (('#inputs', '#proj'), ('#budget', '#bsel')):
                go(pg, h)
                L = pg.evaluate(LOOK, s)
                ok(L['h'] == 44 and L['bw'] == '1px' and L['rad'] == '10px' and L['pr'] >= 40 and L['fw'] >= 700 and L['app'] == 'none' and 'url(' in L['img'],
                   T + s + ' closed: 44px, 1px border, 10px radius, chevron room, bold ' + str(L))
                card = pg.evaluate("getComputedStyle(document.querySelector('.top.h2 .ctxbar .btn')).backgroundColor")
                ok(L['bg'] == card, T + s + ' same background as the band buttons')
                bh = pg.evaluate("s=>Math.round(document.querySelector(s+' .btn').getBoundingClientRect().height)", '#projbar' if s == '#proj' else '#budbar')
                ok(bh == L['h'], T + s + ' same height as the band buttons (%s/%s)' % (bh, L['h']))
                ok(L['right'] <= L['cw'] + 0.5, T + s + ' inside the window')
                ok(pg.evaluate(HS) <= 0, T + h + ' no horizontal scroll closed')
                pg.click(s); pg.wait_for_timeout(150)
                Li = pg.evaluate(LIST)
                ok(Li is not None and Li['l'] >= 0 and Li['r'] <= Li['cw'] + 0.5 and Li['b'] <= Li['ih'] + 0.5, T + s + ' open list inside the window ' + str(Li and [Li['l'], Li['r'], Li['b']]))
                ok(Li is not None and Li['minh'] >= 44, T + s + ' options at least 44px')
                ok(pg.evaluate(HS) <= 0, T + h + ' no horizontal scroll open')
                if dark: ok(Li is not None and Li['bg'] == card, T + s + ' list uses the card colour in dark')
                if w <= 390: ok(Li is not None and Li['r'] - Li['l'] >= Li['cw'] - 17, T + s + ' phone: list is full width')
                pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
            pg.close()

    # ---------- 2. mouse: open, ARIA, click outside closes, pick switches project ----------
    pg = page(b, 1300)
    ok(pg.evaluate("document.querySelector('#proj').getAttribute('aria-haspopup')") == 'listbox', 'project picker has aria-haspopup=listbox')
    ok(pg.evaluate(EXP, '#proj') == 'false', 'aria-expanded false when closed')
    pg.click('#proj'); pg.wait_for_timeout(150)
    Li = pg.evaluate(LIST)
    nopt = pg.evaluate("document.querySelector('#proj').options.length")
    cur = pg.evaluate("document.querySelector('#proj').selectedOptions[0].text")
    ok(Li is not None and Li['role'] == 'listbox' and Li['n'] == nopt, 'click opens the app list with every project (%s)' % nopt)
    ok(Li is not None and Li['sel'] == [cur], 'current project is the one marked (check)')
    ok(pg.evaluate(EXP, '#proj') == 'true' and pg.evaluate("document.querySelector('#proj').getAttribute('aria-controls')") == 'pk-list', 'aria-expanded true + aria-controls while open')
    ok(pg.evaluate("document.activeElement.id") == 'proj', 'focus stays on the picker while open')
    pg.mouse.click(900, 600); pg.wait_for_timeout(150)
    ok(pg.evaluate(LIST) is None and pg.evaluate(EXP, '#proj') == 'false', 'click outside closes')
    pg.click('#proj'); pg.wait_for_timeout(150); pg.click('#proj'); pg.wait_for_timeout(150)
    ok(pg.evaluate(LIST) is None, 'second click on the picker closes')
    to = pg.evaluate("[...document.querySelector('#proj').options].find(o=>!o.selected).text")
    pg.click('#proj'); pg.wait_for_timeout(150)
    pg.locator('#pk-list [role=option]', has_text=to).first.click(); pg.wait_for_timeout(400)
    ok(pg.evaluate("window.__dbg.P().name") == to and pg.evaluate("document.querySelector('#proj').selectedOptions[0].text") == to, 'clicking an entry switches project to ' + to)
    ok(pg.evaluate(LIST) is None and pg.evaluate("document.activeElement.id") == 'proj', 'list closes, focus back on the picker')
    wk = pg.evaluate("(document.querySelector('#hd-work')||{}).textContent||''")
    ok(to in wk, 'side menu "Working on" follows the pick')
    # re-render: the band was re-filled; it still opens
    pg.click('#proj'); pg.wait_for_timeout(150)
    ok((pg.evaluate(LIST) or {}).get('sel') == [to], 'after re-render the list opens again and marks the new project')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    pg.close()

    # ---------- 3. keyboard on Working on budget ----------
    pg = page(b, 1300, hsh='#budget')
    b0 = pg.evaluate("window.__co.store().curBudget")
    pg.focus('#bsel'); pg.keyboard.press('Enter'); pg.wait_for_timeout(120)
    ok(pg.evaluate(LIST) is not None, 'Enter opens')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(120)
    ok(pg.evaluate(LIST) is None and pg.evaluate("document.activeElement.id") == 'bsel', 'Esc closes and focus is on the picker')
    pg.keyboard.press(' '); pg.wait_for_timeout(120)
    ok(pg.evaluate(LIST) is not None, 'Space opens')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    pg.keyboard.press('Alt+ArrowDown'); pg.wait_for_timeout(120)
    ok(pg.evaluate(LIST) is not None, 'Alt+Down opens')
    a0 = pg.evaluate(LIST)['act']
    pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(80)
    a1 = pg.evaluate(LIST)['act']
    ok(a1 != a0 and pg.evaluate("document.querySelector('#bsel').getAttribute('aria-activedescendant')") == pg.evaluate("document.querySelector('#pk-list .pk-o.on').id"), 'Arrow Down moves the highlight (aria-activedescendant follows)')
    ok(pg.evaluate("window.__co.store().curBudget") == b0, 'moving the highlight does not switch yet')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    b1 = pg.evaluate("window.__co.store().curBudget")
    ok(b1 != b0 and pg.evaluate("document.querySelector('#bsel').value") == b1, 'Enter picks: budget switched %s -> %s' % (b0, b1))
    ok(pg.evaluate(LIST) is None and pg.evaluate("document.activeElement.id") == 'bsel', 'list closed, focus on the picker after picking')
    ok(pg.evaluate("[...document.querySelectorAll('.modal')].every(m=>m.hidden)"), 'no popup when nothing would be lost')
    pg.close()

    # type-ahead on the project list
    pg = page(b, 1300)
    pg.focus('#proj'); pg.keyboard.press('Enter'); pg.wait_for_timeout(100)
    pg.keyboard.type(TA[:2].lower()); pg.wait_for_timeout(80)
    ok(pg.evaluate(LIST)['act'].strip().startswith(TA), 'type-ahead "%s" highlights %s' % (TA[:2].lower(), TA))
    pg.keyboard.press('Home'); pg.wait_for_timeout(50)
    first = pg.evaluate("document.querySelector('#proj').options[0].text")
    ok(pg.evaluate(LIST)['act'].strip() == first, 'Home goes to the first entry')
    pg.keyboard.press('Tab'); pg.wait_for_timeout(100)
    ok(pg.evaluate(LIST) is None, 'Tab closes the list')
    pg.close()

    # ---------- 4. unsaved typed text still asks before switching (wnav) ----------
    pg = page(b, 1300, hsh='#budget')
    has = pg.evaluate("(()=>{const e=document.querySelector('#v-budget #bnewcat');if(!e||!e.offsetParent)return false;e.value='Typed but not added';return true})()")
    if has:
        b0 = pg.evaluate("window.__co.store().curBudget")
        pg.click('#bsel'); pg.wait_for_timeout(150)
        pg.click('#pk-list [role=option][aria-selected=false]'); pg.wait_for_timeout(300)
        ok(pg.evaluate("!document.querySelector('#dmodal').hidden"), 'typed text: picking another budget asks first (same popup)')
        ok(pg.evaluate("window.__co.store().curBudget") == b0, 'and nothing switched yet')
        pg.click('#d-keep'); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__co.store().curBudget") == b0 and pg.evaluate("document.querySelector('#bsel').value") == b0, 'Go back keeps the budget and the picker value')
    else:
        ok(False, 'could not find the add-category field to type in')
    pg.close()

    # ---------- 5. any other select: same list, same events, Esc in a dialog only closes the list ----------
    pg = page(b, 1300, hsh='#payables')
    pg.evaluate("payCoOpen()"); pg.wait_for_timeout(400)
    pg.evaluate("window.__pkev=[];const s=document.querySelector('#pay-c-method');['input','change'].forEach(t=>s.addEventListener(t,()=>__pkev.push(t)))")
    pg.click('#pay-c-method'); pg.wait_for_timeout(150)
    Li = pg.evaluate(LIST)
    ok(Li is not None and Li['n'] == pg.evaluate("document.querySelector('#pay-c-method').options.length"), 'dialog select (How) opens the app list')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    ok(pg.evaluate(LIST) is None and pg.is_visible('#pay-c-method'), 'Esc closes only the list; the dialog stays open')
    pg.click('#pay-c-method'); pg.wait_for_timeout(150)
    target = pg.evaluate("[...document.querySelector('#pay-c-method').options].find(o=>!o.selected&&!o.disabled&&o.value).text")
    pg.locator('#pk-list [role=option]', has_text=target).first.click(); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelector('#pay-c-method').selectedOptions[0].text") == target, 'picking sets the real select (%s)' % target)
    ok(pg.evaluate("__pkev") == ['input', 'change'], 'input then change events sent, like a normal pick ' + str(pg.evaluate("__pkev")))
    pg.close()

    # filter select on a page (Trades and suppliers sort) keeps working through the list
    pg = page(b, 390, hsh='#vendors')
    s0 = pg.evaluate("document.querySelector('#ven-sort').value")
    pg.locator('#ven-sort').scroll_into_view_if_needed(); pg.click('#ven-sort'); pg.wait_for_timeout(150)
    pg.click('#pk-list [role=option][aria-selected=false]'); pg.wait_for_timeout(400)
    ok(pg.evaluate("document.querySelector('#ven-sort').value") != s0, 'vendors sort changes through the list (phone)')
    ok(pg.evaluate(HS) <= 0, '390 vendors: no horizontal scroll')
    pg.close()

    # ---------- 6. exclusions and re-renders ----------
    pg = page(b, 1300)
    pg.evaluate("""(()=>{const m=document.createElement('select');m.multiple=true;m.id='pkmul';m.innerHTML='<option>a</option><option>b</option>';
      const d=document.createElement('select');d.id='pkdis';d.disabled=true;d.innerHTML='<option>a</option>';
      const n=document.createElement('select');n.id='pknew';n.innerHTML='<option value=1>One</option><option value=2>Two</option>';
      const box=document.querySelector('#v-inputs');box.prepend(n);box.prepend(d);box.prepend(m);})()""")
    pg.wait_for_timeout(200)
    pg.click('#pkmul'); pg.wait_for_timeout(120)
    ok(pg.evaluate(LIST) is None and pg.evaluate("document.querySelector('#pkmul').getAttribute('aria-haspopup')") is None, 'multiple select left alone')
    ok(pg.evaluate("document.querySelector('#pknew').getAttribute('aria-haspopup')") == 'listbox', 'select added later gets the ARIA marks (re-render)')
    pg.click('#pknew'); pg.wait_for_timeout(120)
    pg.click('#pk-list [role=option][aria-selected=false]'); pg.wait_for_timeout(120)
    ok(pg.evaluate("document.querySelector('#pknew').value") == '2', 'select added later works')
    pg.click('#pknew'); pg.wait_for_timeout(120)
    pg.evaluate("document.querySelector('#pknew').remove()"); pg.wait_for_timeout(200)
    ok(pg.evaluate(LIST) is None, 'open list closes when its select is removed by a re-render')
    pg.close()

    # ---------- 7. dense rows keep their size ----------
    pg = page(b, 1300, hsh='#budget')
    r = pg.evaluate("[...document.querySelectorAll('#v-budget td select')].filter(s=>s.offsetParent).slice(0,5).map(s=>[Math.round(s.getBoundingClientRect().height),getComputedStyle(s).appearance])")
    ok(r and all(x[0] >= 40 and x[1] == 'none' for x in r), 'budget line selects restyled, size kept ' + str(r))
    pg.close()

    # ---------- 8. touch (iPhone / Android): only the app list opens, never the phone's own picker ----------
    # The phone opens its picker when a tap ends on a select (focus + click). The tap must be cancelled at touchend:
    # the select never gets focus, no mousedown/click reaches it, and a swipe that starts on a select still scrolls.
    SPY = """s=>{window.__tk={foc:0,md:0,ck:0,te:[]};const e=document.querySelector(s);
      e.addEventListener('focus',()=>__tk.foc++);e.addEventListener('mousedown',()=>__tk.md++);e.addEventListener('click',()=>__tk.ck++);
      e.addEventListener('touchend',ev=>setTimeout(()=>__tk.te.push(ev.defaultPrevented),0));}"""
    def swipe(pg, sel, dy):
        r = pg.evaluate("s=>{const r=document.querySelector(s).getBoundingClientRect();return [r.left+r.width/3,r.top+r.height/2]}", sel)
        cdp = pg.context.new_cdp_session(pg)
        x, y = r
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
        for k in range(1, 11):
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y - dy * k / 10}]})
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        pg.wait_for_timeout(300)
    devs = [('iPhone 13', p.devices['iPhone 13']), ('Pixel 5', p.devices['Pixel 5'])]
    for dn, dev in devs:
        for dark in (False, True):
            T = dn + (' dark ' if dark else ' ')
            ctx = b.new_context(**dev, color_scheme='dark' if dark else 'light')
            pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.dismiss())
            pg.add_init_script(INIT); pg.goto(URL + '#inputs'); pg.wait_for_timeout(900)
            pg.evaluate(SPY, '#proj')
            pg.tap('#proj'); pg.wait_for_timeout(250)
            Li = pg.evaluate(LIST); tk = pg.evaluate("__tk")
            ok(Li is not None and pg.evaluate(EXP, '#proj') == 'true', T + 'tap opens the app list')
            ok(pg.evaluate("document.activeElement&&document.activeElement.id") != 'proj' and tk['foc'] == 0, T + 'tap never focuses the real select (no phone picker) ' + str(tk))
            ok(tk['te'] == [True] and tk['md'] == 0 and tk['ck'] == 0, T + 'tap default cancelled: no mousedown/click reach the select ' + str(tk))
            ok(pg.evaluate("document.querySelectorAll('#pk-list:not([hidden])').length") == 1, T + 'exactly one list open')
            if dark: ok(Li is not None and Li['bg'] == pg.evaluate("getComputedStyle(document.querySelector('.top.h2 .ctxbar .btn')).backgroundColor"), T + 'list uses the card colour')
            ok(Li is not None and Li['l'] >= 0 and Li['r'] <= Li['cw'] + 0.5 and Li['minh'] >= 44 and pg.evaluate(HS) <= 0, T + 'list inside the window, 44px options, no side scroll')
            pg.tap('#proj'); pg.wait_for_timeout(200)
            ok(pg.evaluate(LIST) is None and pg.evaluate("__tk.foc") == 0, T + 'second tap on the select closes the list, still no focus')
            # pick by tap: change fires, value updates, focus is not handed back to the select (that would open the picker)
            pg.evaluate("window.__pkev=[];const s=document.querySelector('#proj');['input','change'].forEach(t=>s.addEventListener(t,()=>__pkev.push(t)))")
            pg.tap('#proj'); pg.wait_for_timeout(200)
            to = pg.evaluate("[...document.querySelectorAll('#pk-list [role=option][aria-selected=false]')].map(o=>o.textContent.trim())[0]")
            pg.locator('#pk-list [role=option][aria-selected=false]').first.tap(); pg.wait_for_timeout(600)
            ok(pg.evaluate("__pkev") == ['input', 'change'], T + 'tap pick sends input then change ' + str(pg.evaluate("__pkev")))
            ok(pg.evaluate("document.querySelector('#proj').selectedOptions[0].text").strip() == to, T + 'tap pick switches the project to ' + str(to))
            ok(pg.evaluate("document.activeElement&&document.activeElement.tagName") != 'SELECT' and pg.evaluate(LIST) is None, T + 'after the pick the list is closed and no select has focus')
            # tap outside closes
            pg.tap('#proj'); pg.wait_for_timeout(200)
            r = pg.evaluate("(()=>{const r=document.querySelector('#pk-list').getBoundingClientRect();return [Math.round(r.left+r.width/2),Math.min(innerHeight-60,Math.round(r.bottom+40))]})()")
            pg.touchscreen.tap(r[0], r[1]); pg.wait_for_timeout(200)
            ok(pg.evaluate(LIST) is None, T + 'tap outside closes the list')
            # a swipe that starts on a select scrolls the page and opens nothing
            sel = '#ven-sort'
            pg.evaluate("location.hash='#vendors'"); pg.wait_for_timeout(600)
            pg.evaluate("s=>{const e=document.querySelector(s);e.scrollIntoView({block:'center'});}", sel); pg.wait_for_timeout(200)
            pg.evaluate(SPY, sel)
            y0 = pg.evaluate("scrollY")
            swipe(pg, sel, 160)
            y1 = pg.evaluate("scrollY")
            ok(y1 > y0 + 20, T + 'swipe starting on a select scrolls the page (%s -> %s)' % (y0, y1))
            ok(pg.evaluate(LIST) is None and pg.evaluate("__tk.foc") == 0, T + 'swipe opens neither list nor picker')
            pg.evaluate("s=>{document.querySelector(s).scrollIntoView({block:'center'})}", sel); pg.wait_for_timeout(200)
            s0 = pg.evaluate("s=>document.querySelector(s).value", sel)
            pg.tap(sel); pg.wait_for_timeout(200)
            ok(pg.evaluate(LIST) is not None and pg.evaluate("__tk.foc") == 0, T + 'then a tap on the same select opens the list')
            pg.locator('#pk-list [role=option][aria-selected=false]').first.tap(); pg.wait_for_timeout(400)
            ok(pg.evaluate("s=>document.querySelector(s).value", sel) != s0, T + 'vendors sort changes by tap')
            ctx.close()

    # desktop after touch-capable code: mouse still focuses the select, keyboard still works from there
    pg = page(b, 1300)
    pg.click('#proj'); pg.wait_for_timeout(150)
    ok(pg.evaluate(LIST) is not None and pg.evaluate("document.activeElement.id") == 'proj', 'desktop mouse: list opens and the select keeps focus (keyboard works)')
    pg.keyboard.press('ArrowDown'); pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    ok(pg.evaluate(LIST) is None and pg.evaluate("document.activeElement.id") == 'proj', 'desktop mouse then keyboard: Esc closes, focus stays')
    pg.close()

    ok(not errs, 'no page errors ' + str(errs[:3]))
    b.close()
print('%d passed, %d failed' % (P, F))
if F:
    for x in fails: print('FAIL', x)
    sys.exit(1)
print('ALL PASSED')
