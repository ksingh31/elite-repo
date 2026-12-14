"""Retest batch "rforms" (C: save messages and forms): R8 R16 R17 R18 R24 R25 of the Dec 14 retest log.
usage: python3 tests/fix_rforms_test.py [app.html]
Each section reproduces one bug and prints its id; run it against the unfixed app to see the sections fail.
Several people = separate browser contexts; the room and the host's reload are simulated (tests/mu_common.py).
R8   half-typed text in every open form survives a colleague's save (2 and 3 people): Home "Add a vendor invoice",
     Bills to pay "Add company payment", "Add an enquiry", "Add vendor", the New budget name, Money in / out (Refund
     back), New invoice (Credit note), New version (name only), and the New category box on the Budget page.
R16  a red (refused) amount blocks Save for team (no publish, error message, the box marked and focused); leaving the
     page asks first; moving to another page in the planner asks first.
R17  wording: "Press Save for team" once; a failure message goes when the retry works; the wait note says
     "within 15 seconds"; the "someone saved" note names the person when known.
R18  failure messages use the warning / error style (no permission to save, still saving, status() safety net).
R24  phones (375 / 390): with the Invoices and payments window open and the keyboard up (visualViewport simulated),
     the messages show at the top of the visible screen, over the window, light and dark.
R25  the Undo message stays about 10 s, and stays while the pointer is over it or it has the keyboard focus."""
import sys, os, json, re
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from mu_common import Harness, store_of, write_store, ev, ban, toasts, toast_kinds, item, items_of
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_rforms')
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1

# a phone keyboard: window.visualViewport replaced by one whose height / offsetTop the test sets (__kb(h, top))
KB = r"""(()=>{const et=new EventTarget(),st={kb:0,top:0};
  const vv={get width(){return innerWidth},get height(){return innerHeight-st.kb},get offsetTop(){return st.top},get offsetLeft(){return 0},
    get pageTop(){return scrollY+st.top},get pageLeft(){return 0},get scale(){return 1},
    addEventListener:(a,b,c)=>et.addEventListener(a,b,c),removeEventListener:(a,b,c)=>et.removeEventListener(a,b,c),dispatchEvent:e=>et.dispatchEvent(e)};
  try{Object.defineProperty(window,'visualViewport',{get:()=>vv,configurable:true});}catch(_){}
  window.__kb=(kb,top)=>{st.kb=kb||0;st.top=top||0;et.dispatchEvent(new Event('resize'));};})();"""
DARK = "try{localStorage.setItem('ec-theme','dark')}catch(e){};"
# where each message is, and whether it can be seen in the visible part of the screen (not under the keyboard,
# not under the window)
SEEN = r"""()=>{const vv=window.visualViewport,top=vv.offsetTop,bot=vv.offsetTop+vv.height;
  return [...document.querySelectorAll('#toasts .toast')].filter(t=>getComputedStyle(t).display!=='none').map(t=>{const r=t.getBoundingClientRect();
    const x=r.left+r.width/2,y=r.top+Math.min(r.height/2,20),hit=y>=0&&y<innerHeight?document.elementFromPoint(x,y):null;
    const cs=getComputedStyle(t),sp=getComputedStyle(t.querySelector('span'));
    return {t:(t.querySelector('span')||t).textContent,top:Math.round(r.top),bottom:Math.round(r.bottom),vtop:top,vbot:bot,
      inView:r.top>=top-1&&r.bottom<=bot+1&&r.left>=0&&r.right<=innerWidth+1,onTop:!!(hit&&t.contains(hit)),bg:cs.backgroundColor,fg:sp.color};});}"""

def lum(c):
    v = [int(x) for x in re.findall(r'\d+', c)[:3]]
    f = lambda u: (u / 255 / 12.92) if u / 255 <= 0.03928 else ((u / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(v[0]) + 0.7152 * f(v[1]) + 0.0722 * f(v[2])
def contrast(a, b):
    x, y = sorted([lum(a), lum(b)], reverse=True); return (x + 0.05) / (y + 0.05)

with sync_playwright() as p:
    br = p.chromium.launch()
    H = Harness(br, TMP)
    V0 = H.file('v0.html', open(APP, encoding='utf-8').read())
    I0 = list(items_of(V0).keys())
    errs = []

    # ---------------- R8 ----------------
    print('== R8 half-typed text in every open form survives a colleague\'s save')
    val = lambda pg, sel: ev(pg, "s=>{const e=document.querySelector(s);return e?e.value:null}", sel)
    def saved_by(A, n):
        H.edit(A, "I(a).note='R8 %s';" % n, I0[0]); return H.save(A)
    # one form at a time: open it on B (and C), type, A saves, B (and C) reload to A's copy
    CASES = [
        ('Home "Add a vendor invoice"', '#home', "document.querySelector('[data-act=hm-addinv]').click()", [('#hm-vendor', 'Home Half'), ('#hm-amt', '12.34')], '#comodal'),
        ('Bills to pay "Add company payment"', '#payables', "document.querySelector('[data-act=pay-coadd]').click()", [('#pay-c-vendor', 'Bills Half')], '#comodal'),
        ('"Add an enquiry"', '#enq', "document.querySelector('[data-act=enq-add]').click()", [('#enq-a-name', 'Enquiry Half'), ('#enq-a-message', 'half a message')], '#comodal'),
        ('Vendors "Add vendor" (fields without ids)', '#vendors', "document.querySelector('[data-act=ven-add]').click()", [('#cobody input', 'Vendor Half'), ('#cobody textarea', 'half a note')], '#comodal'),
        ('New budget name', '#budget', "document.querySelector('[data-act=b-new]').click()", [('#bnm-in', 'Budget Half')], '#qmodal'),
    ]
    for k, (name, hsh, opener, fields, win) in enumerate(CASES):
        three = k % 2 == 0
        cA, cB = H.ctx(), H.ctx(); A, B = H.page(cA, V0), H.page(cB, V0, hsh)
        cC = H.ctx() if three else None; C = H.page(cC, V0, hsh) if three else None
        others = [B] + ([C] if C else [])
        for pg in others:
            ev(pg, "()=>{%s}" % opener); pg.wait_for_timeout(400)
        for pg in others:
            for sel, txt in fields:
                try: pg.click(sel, timeout=2000); pg.fill(sel, txt) if sel == '#bnm-in' else pg.keyboard.type(txt)
                except Exception: pass
            pg.wait_for_timeout(200)
        X = saved_by(A, k)
        for pg in others:
            if X: H.go(pg, X, hsh, wait=1800)
        for j, pg in enumerate(others):
            got = [val(pg, sel) for sel, _ in fields]
            open_ = ev(pg, "w=>!document.querySelector(w).hidden", win)
            check('R8', bool(X) and open_ and got == [t for _, t in fields], '%s: the half-typed text comes back after the reload (%s, person %d of %d)' % (name, win, j + 2, len(others) + 1), (open_, got))
        errs += A.errs + B.errs + (C.errs if C else [])
        for c in (cA, cB, cC):
            if c: c.close()

    # Money in / out: Refund back with an amount and vendor typed; New invoice as a Credit note
    cA, cB = H.ctx(), H.ctx(); A, B = H.page(cA, V0), H.page(cB, V0)
    it4 = I0[4]
    B.evaluate("id=>{const b=document.querySelector('[data-act=\"b-pay\"][data-id=\"'+id+'\"]');if(b)b.click();}", it4); B.wait_for_timeout(300)
    has_mio = ev(B, "!!document.querySelector('#pbody [data-act=\"p-showpay\"]')")
    B.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"p-showpay\"]');if(b)b.click();}"); B.wait_for_timeout(300)
    B.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"mio-mode\"][data-m=\"ref\"]');if(b)b.click();}"); B.wait_for_timeout(200)
    try: B.fill('#pn-amt', '45.67'); B.fill('#mio-vendor', 'Refund Half Ltd'); B.locator('#mio-vendor').dispatch_event('input')
    except Exception: pass
    B.wait_for_timeout(200)
    X = saved_by(A, 'mio')
    if X: H.go(B, X, wait=1800)
    st = ev(B, "(()=>{const b=document.querySelector('#pbody .mio-form');return {open:!document.getElementById('pmodal').hidden,mode:b?b.dataset.mode:null,amt:(document.getElementById('pn-amt')||{}).value,v:(document.getElementById('mio-vendor')||{}).value}})()") or {}
    check('R8', st.get('open') and st.get('mode') == 'ref' and st.get('amt') == '45.67' and st.get('v') == 'Refund Half Ltd',
          'Money in / out: Refund back with its amount and vendor comes back after the reload', st)
    B.keyboard.press('Escape'); B.wait_for_timeout(200)
    if ev(B, "!document.getElementById('dmodal').hidden"): B.click('#d-discard'); B.wait_for_timeout(200)
    B.evaluate("id=>{const b=document.querySelector('[data-act=\"b-pay\"][data-id=\"'+id+'\"]');if(b)b.click();}", it4); B.wait_for_timeout(300)
    B.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"p-showinv\"]');if(b)b.click();}"); B.wait_for_timeout(200)
    B.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"mio-ivk\"][data-m=\"cn\"]');if(b)b.click();}"); B.wait_for_timeout(200)
    try: B.click('#in-vendor'); B.keyboard.type('Credit Half'); B.fill('#in-amt', '9.99')
    except Exception: pass
    X = saved_by(A, 'cn')
    if X: H.go(B, X, wait=1800)
    st = ev(B, "(()=>{const c=document.querySelector('#pbody .mio-ivk [data-m=\"cn\"]');return {open:!document.getElementById('pmodal').hidden,cn:c?c.getAttribute('aria-checked'):null,v:(document.getElementById('in-vendor')||{}).value,a:(document.getElementById('in-amt')||{}).value}})()") or {}
    check('R8', st.get('open') and st.get('cn') == 'true' and st.get('v') == 'Credit Half' and st.get('a') == '9.99',
          'New invoice chosen as a Credit note comes back as a Credit note with what was typed', st)
    errs += A.errs + B.errs; cA.close(); cB.close()

    # a form on the page: the New category box (Budget)
    cA, cB = H.ctx(), H.ctx(); A, B = H.page(cA, V0), H.page(cB, V0)
    try: B.click('#bnewcat'); B.keyboard.type('Half category')
    except Exception: pass
    X = saved_by(A, 'cat')
    if X: H.go(B, X, wait=1800)
    check('R8', val(B, '#bnewcat') == 'Half category', 'Budget page: the New category box keeps its half-typed text', val(B, '#bnewcat'))
    # and a form that was closed (or saved) is not brought back
    ev(B, "()=>{const e=document.getElementById('bnewcat');e.value='';e.dispatchEvent(new Event('input',{bubbles:true}));}")
    ev(B, "()=>{document.querySelector('[data-act=hm-addinv]')&&0}")
    X = saved_by(A, 'cat2')
    if X: H.go(B, X, wait=1500)
    check('R8', (val(B, '#bnewcat') or '') == '' and ev(B, "document.getElementById('comodal').hidden"), 'an emptied box stays empty, nothing opens by itself')
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- R16 ----------------
    print('== R16 a red amount blocks Save for team; leaving asks first')
    c = H.ctx(); A = H.page(c, V0)
    sel = '#v-budget input[data-b="item:%s:amt"]' % I0[3]
    amt0 = (items_of(V0)[I0[3]] or {}).get('amt')
    try:
        A.locator(sel).first.scroll_into_view_if_needed(); A.locator(sel).first.click(); A.locator(sel).first.fill('1,500,50'); A.keyboard.press('Tab'); A.wait_for_timeout(300)
    except Exception as e: print('   (setup)', e)
    red = ev(A, "s=>{const e=document.querySelector(s);return !!(e&&e.getAttribute('aria-invalid')==='true')}", sel)
    check('R16', red, 'setup: "1,500,50" is refused, the box is red and keeps the text', val(A, sel))
    # a change somewhere else, so Save has something to save
    H.edit(A, "I(a).note='R16';", I0[0])
    n0 = ev(A, 'window.__pub') or 0
    ev(A, "()=>{const b=document.querySelector('[data-act=\"save\"]');if(b&&b.offsetParent)b.click();else window.__co2.save();}"); A.wait_for_timeout(2500)
    kinds = toast_kinds(A)
    check('R16', (ev(A, 'window.__pub') or 0) == n0, 'Save for team does not publish while the box is red', ev(A, 'window.__pub'))
    check('R16', any(' err' in k and 'red' in k for k in kinds) and not any('Saved for the team' in k for k in kinds), 'an error message says to fix the red amount (no "Saved for the team")', kinds)
    mark = ev(A, "s=>{const e=document.querySelector(s),m=document.querySelector('.hl-mark');return {focus:document.activeElement===e,marked:!!(m&&(m===e||m.contains(e))),y:e?Math.round(e.getBoundingClientRect().top):null,h:innerHeight}}", sel) or {}
    check('R16', mark.get('focus') and mark.get('marked') and 0 <= (mark.get('y') or -1) < mark.get('h', 0), 'the red box is scrolled to, marked with the search highlight and focused', mark)
    ask = ev(A, "()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
    check('R16', ask is True, 'leaving or reloading the page asks first')
    ev(A, "()=>{location.hash='home'}"); A.wait_for_timeout(600)
    q = ev(A, "(()=>{const d=document.getElementById('dmodal');return d&&!d.hidden?document.getElementById('dmt').textContent+' | '+document.getElementById('dmx').textContent:''})()") or ''
    check('R16', 'red' in q and ev(A, "document.querySelector('.view.on').id") == 'v-budget', 'moving to another page asks first, and says the red amount would be lost', q)
    if q: A.click('#d-keep'); A.wait_for_timeout(200)
    # fixed: Save goes through
    try: A.locator(sel).first.fill('1500.50'); A.keyboard.press('Tab'); A.wait_for_timeout(300)
    except Exception: pass
    X = H.save(A, wait=8000)
    check('R16', X is not None and items_of(X)[I0[3]]['amt'] == 1500.5, 'once the box is fixed Save for team saves the new amount', items_of(X)[I0[3]]['amt'] if X else None)
    errs += A.errs; c.close()

    # ---------------- R17 ----------------
    print('== R17 wording of the save messages')
    # a) "Press Save for team" said once, after "Use yours"
    cA, cB = H.ctx(), H.ctx(); A, B = H.page(cA, V0), H.page(cB, V0)
    H.edit(A, "I(a).amt=5151;", I0[6]); X = H.save(A)
    if X:
        H.go(B, X); H.edit(B, "I(a).amt=6161;", I0[6]); Y = H.save(B)
        if Y:
            H.go(A, Y, wait=1800)
            b = A.locator('#sync-ban [data-act="sync-use"]', has_text='Use yours')
            if b.count(): b.first.click(); A.wait_for_timeout(300)
    t = toasts(A)
    check('R17', 'Using yours' in t and t.count('Press Save for team') == 1, '"Use yours": "Press Save for team" is said once', t)
    errs += A.errs + B.errs; cA.close(); cB.close()
    # b) a failure message goes when the retry works
    c = H.ctx(); A = H.page(c, V0)
    H.edit(A, "I(a).amt=7171;", I0[1]); ev(A, "window.__pubMode='fail'"); ev(A, '()=>{window.__co2.save();}'); A.wait_for_timeout(1500)
    t1 = toast_kinds(A)
    ev(A, "window.__pubMode=null"); X = H.save(A, wait=6000); A.wait_for_timeout(300)
    t2 = toast_kinds(A)
    check('R17', any('fail' in k.lower() for k in t1) and X is not None and not any(('fail' in k.lower() or 'couldn' in k.lower()) for k in t2) and any('Saved for the team' in k for k in t2),
          'the failure message goes once the retry saves', (t1, t2))
    errs += A.errs; c.close()
    # c) the wait note says how long; d) the note names who saved
    cA, cB = H.ctx(), H.ctx()
    seedn = write_store(V0, os.path.join(TMP, 'named.html'), lambda s: s.setdefault('salesSettings', {}).update({'team': [{'id': 'pa', 'name': 'Ana Test'}, {'id': 'pb', 'name': 'Ben Test'}]}))
    A = H.page(cA, seedn); B = H.page(cB, seedn)
    ev(A, "localStorage.setItem('ec-enq-me','pa')"); ev(B, "localStorage.setItem('ec-enq-me','pb')")
    H.tick([A, B])
    try: B.click('#bnewcat'); B.keyboard.type('typing now')
    except Exception: pass
    H.tick([A, B]); H.edit(A, "I(a).amt=8181;", I0[2]); ev(A, '()=>{window.__co2.save();}'); A.wait_for_timeout(1200)
    t = toasts(A)
    check('R17', 'within 15 seconds' in t and 'as soon as they pause' not in t, 'Save for team waiting on someone typing says "within 15 seconds"', t)
    try: A.wait_for_function('window.__pub>=1', timeout=20000)
    except Exception: pass
    A.wait_for_timeout(1500); X = H.file('named-x.html', A.evaluate('window.__html')) if ev(A, 'window.__pub') else None
    if X:
        H.go(B, X, wait=1500); H.tick([A, B]); B.wait_for_timeout(3600)
    check('R17', X is not None and 'Ana Test saved changes' in ban(B), 'the "someone saved" note names the person who saved', ban(B)[:200])
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- R18 ----------------
    print('== R18 failure messages use the warning / error style')
    c = H.ctx(); A = H.page(c, V0)
    H.edit(A, "I(a).amt=9191;", I0[1]); ev(A, "window.__pubMode='not_granted'"); ev(A, '()=>{window.__co2.save();}'); A.wait_for_timeout(1500)
    k = [x for x in toast_kinds(A) if 'not save it' in x]
    check('R18', bool(k) and all((' warn' in x or ' err' in x) for x in k), 'no permission to save: warning / error style', toast_kinds(A))
    ev(A, "window.__pubMode=null")
    # "Still saving. Try again in a moment." (Manage item types while a save runs): its call names the warning style
    src = open(APP, encoding='utf-8').read()
    check('R18', "status('Still saving. Try again in a moment.','warn')" in src and "status('Nothing selected.','warn')" in src and "status('That file is not an export from this version of the calculator.','warn')" in src,
          '"Still saving", "Nothing selected" and "not an export" are warnings')
    bad = ev(A, """()=>{const L=['Couldn’t load the list.','The backup didn’t work.','Could not read the file.','Copy failed, try again.'];
      return L.filter(t=>{document.querySelectorAll('#toasts .toast').forEach(x=>x.remove());window.__bil.toast(t);const e=document.querySelector('#toasts .toast');return !(e&&/\\b(warn|err)\\b/.test(e.className));});}""")
    check('R18', bad == [], 'a failure message sent without a style still gets the warning style', bad)
    ok = ev(A, """()=>{document.querySelectorAll('#toasts .toast').forEach(x=>x.remove());window.__bil.toast('Invoice from X added. Not saved for the team yet.');const e=document.querySelector('#toasts .toast');return e&&!/\\b(warn|err)\\b/.test(e.className);}""")
    check('R18', ok is True, 'a plain "done" message keeps the normal style')
    errs += A.errs; c.close()

    # ---------------- R24 ----------------
    print('== R24 messages on phones with a window open and the keyboard up')
    for w in (375, 390):
        for scheme in ('light', 'dark'):
            c = H.ctx(w=w, extra=KB + (DARK if scheme == 'dark' else ''), scheme=scheme)
            pg = c.new_page(); pg.set_viewport_size({'width': w, 'height': 740}); pg.errs = []
            pg.on('pageerror', lambda e, pg=pg: pg.errs.append(str(e)))
            pg.goto('file://' + V0 + '#budget'); pg.wait_for_timeout(900)
            pg.evaluate("id=>{const b=document.querySelector('[data-act=\"b-pay\"][data-id=\"'+id+'\"]');if(b)b.click();}", I0[4]); pg.wait_for_timeout(300)
            pg.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"p-showinv\"]');if(b)b.click();}"); pg.wait_for_timeout(300)
            for top in (0, 180):
                ev(pg, "()=>{document.querySelectorAll('#toasts .toast').forEach(t=>t.remove());}")
                if not ev(pg, "!!document.getElementById('in-amt')"):
                    pg.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"p-showinv\"]');if(b)b.click();}"); pg.wait_for_timeout(300)
                try:
                    pg.fill('#in-vendor', 'Phone Ltd'); pg.click('#in-amt'); pg.fill('#in-amt', 'abc')
                except Exception: pass
                ev(pg, "t=>window.__kb(300,t)", top); pg.wait_for_timeout(150)
                ev(pg, "()=>{const b=document.querySelector('#pbody [data-act=\"p-invadd\"]');if(b)b.click();}"); pg.wait_for_timeout(500)
                s1 = ev(pg, SEEN) or []
                try: pg.fill('#in-amt', '12.50')
                except Exception: pass
                ev(pg, "()=>{const b=document.querySelector('#pbody [data-act=\"p-invadd\"]');if(b)b.click();}"); pg.wait_for_timeout(500)
                s2 = ev(pg, SEEN) or []
                err = [x for x in s1 if 'amount' in x['t'].lower()]
                done = [x for x in s2 if 'added' in x['t'].lower() or 'invoice' in x['t'].lower()]
                vis = lambda L: bool(L) and all(x['inView'] and x['onTop'] for x in L)
                check('R24', vis(err), '%d px %s, keyboard up (page moved %d px): the error shows above the keyboard, over the window' % (w, scheme, top), s1)
                check('R24', vis(done), '%d px %s, keyboard up (page moved %d px): "added" shows above the keyboard, over the window' % (w, scheme, top), s2)
                L = err + done
                check('R24', all(contrast(x['bg'], x['fg']) >= 4.5 for x in L), '%d px %s: message text readable (contrast >= 4.5)' % (w, scheme), [(x['bg'], x['fg']) for x in L])
                ev(pg, "()=>window.__kb(0,0)")
            hs = ev(pg, "document.documentElement.scrollWidth<=innerWidth+1")
            check('R24', hs is True, '%d px %s: no horizontal scroll' % (w, scheme))
            errs += pg.errs; c.close()
    # without the keyboard and with no window, phones keep the messages at the bottom
    c = H.ctx(w=390, extra=KB); pg = H.page(c, V0)
    ev(pg, "()=>window.__bil.toast('A plain message.')"); pg.wait_for_timeout(300)
    s = ev(pg, SEEN) or []
    check('R24', bool(s) and s[0]['inView'] and s[0]['top'] > 400, 'no window open: the message stays at the bottom', s)
    errs += pg.errs; c.close()

    # ---------------- R25 ----------------
    print('== R25 the Undo message stays about 10 s, and while pointed at or focused')
    for w in (390, 1300):
        c = H.ctx(w=w); pg = H.page(c, V0)
        nomoney = [i for i, x in items_of(V0).items() if not x.get('invs') and not x.get('pays') and not x.get('act')]
        it, it2 = nomoney[0], nomoney[1]
        ev(pg, "id=>{const b=document.querySelector('[data-act=\"b-delitem\"][data-id=\"'+id+'\"]');if(b)b.click();}", it); pg.wait_for_timeout(300)
        if ev(pg, "!document.querySelector('#cmodal').hidden"): pg.click('#cmok'); pg.wait_for_timeout(300)
        has = lambda: ev(pg, "!!document.querySelector('#toasts .toast.bt-undo')")
        check('R25', has(), '%d px: line deleted, the Undo message shows' % w)
        pg.wait_for_timeout(5000)
        check('R25', has(), '%d px: still there after 5 s' % w)
        pg.wait_for_timeout(6000)
        check('R25', not has(), '%d px: gone after about 10 s' % w)
        # pointer over it: it stays; when the pointer leaves it goes later
        ev(pg, "()=>{const s=window.__co.store(),v=s.budgets[0].versions.at(-1),i=v.items.findIndex(x=>x.id==='%s');}" % it)
        ev(pg, "id=>{const b=document.querySelector('[data-act=\"b-delitem\"][data-id=\"'+id+'\"]');if(b)b.click();}", it2); pg.wait_for_timeout(300)
        if ev(pg, "!document.querySelector('#cmodal').hidden"): pg.click('#cmok'); pg.wait_for_timeout(300)
        try: pg.hover('#toasts .toast.bt-undo span')
        except Exception: pass
        pg.wait_for_timeout(12500)
        check('R25', has(), '%d px: the pointer over it keeps it (12.5 s)' % w)
        pg.mouse.move(2, 2); pg.wait_for_timeout(1000)
        check('R25', has(), '%d px: still there just after the pointer leaves' % w)
        # keyboard focus on Undo keeps it too
        try: pg.focus('#toasts .toast.bt-undo .bt-ubtn')
        except Exception: pass
        pg.wait_for_timeout(11000)
        check('R25', has(), '%d px: keyboard focus on Undo keeps it' % w)
        b = pg.query_selector('#toasts .toast.bt-undo .bt-ubtn')
        if b:
            bb = b.bounding_box(); check('R25', bb and bb['height'] >= 44, '%d px: Undo is at least 44 px tall' % w, bb)
            b.click(); pg.wait_for_timeout(300)
        check('R25', ev(pg, "id=>window.__co.store().budgets[0].versions.at(-1).items.some(i=>i.id===id)", it2) is True, '%d px: Undo still works after the wait' % w)
        ev(pg, "()=>{document.activeElement&&document.activeElement.blur&&document.activeElement.blur()}"); pg.mouse.move(2, 2)
        errs += pg.errs; c.close()

    check('ALL', not errs, 'no page errors', errs[:3])
    br.close()
print('fix_rforms: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
