"""UI batch "uisave" (Part 3 of the Dec 14 retest): UI2 UI5 UI11 UI12.
usage: python3 tests/ui_uisave_test.py [app.html]
Several people = separate browser contexts; the room and the host's reload are simulated (tests/mu_common.py).
UI2   one save status in the header pill (#savestate): "All changes saved · <time>", "Unsaved changes (3)" (the same
      count as the yellow bar), "Saving…" while a save runs, "Couldn't save, try again" after a failed save (pill and
      yellow bar; the pill retries); Discard / a good save clears it.
UI5   who is editing, by name: "Ana is editing <line>" at the top and a tag on the line (2 and 3 people), the Invoices
      and payments window counts, the name comes from Sales "Who are you?" or is asked once (only with others here,
      never blocking; Not now is remembered on the device).
UI11  a page open a long time (or behind a newer copy someone here has) says "This page is out of date, reload to get
      the latest" before any edit, warns again when editing starts, Not now hides it; Reload keeps unsaved changes.
UI12  after a colleague's save: "Ana saved just now" turning into "Ana saved 2 minutes ago", with what that save
      changed (the saver's name even after the saver left), also on a merge with my own unsaved changes; 3 people.
Layout: 375 / 390 / 768 / 1300, light and dark: no horizontal scroll, taps >= 44 px on phones; screenshots in
tests/out/ui_uisave/."""
import sys, os, re
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from mu_common import Harness, store_of, write_store, ev, ban, toasts, item, items_of
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'ui_uisave'); SHOTS = os.path.join(TMP, 'shots'); os.makedirs(SHOTS, exist_ok=True)
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1

PILL = "document.getElementById('savestate').textContent"
WHO = "(()=>{const e=document.getElementById('us-who');return e&&!e.hidden?e.innerText:''})()"
OLD = "(()=>{const e=document.getElementById('us-old');return e&&!e.hidden?e.innerText:''})()"
NBAR = "(()=>{const e=document.getElementById('nbar');return e&&!e.hidden?e.innerText:''})()"
TAGS = "[...document.querySelectorAll('#v-budget tr[data-iid] .us-tag')].map(t=>t.closest('tr').dataset.iid+'='+t.textContent)"
NAME = lambda n: "try{localStorage.setItem('ec-my-name',%r)}catch(e){};" % n
DARK = "try{localStorage.setItem('ec-theme','dark')}catch(e){};"
LAYOUT = r"""()=>{const vw=document.documentElement.clientWidth,out=[];
  const sw=document.scrollingElement.scrollWidth;
  document.querySelectorAll('#savestate,#us-who button,#us-who input,#us-old button,#sync-ban button,#sync-ban summary').forEach(e=>{const r=e.getBoundingClientRect();if(!r.width)return;
    if(r.right>vw+1||r.left<-1)out.push('outside:'+(e.id||e.textContent.trim().slice(0,20)));if(vw<=600&&r.height<43.5)out.push('small:'+(e.id||e.textContent.trim().slice(0,20))+':'+Math.round(r.height));});
  document.querySelectorAll('#savestate .us-w,.us-tag,#us-who .us-p').forEach(e=>{if(e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflow!=='visible')out.push('cut:'+e.textContent.slice(0,20));});
  return {hscroll:sw>vw+1,bad:out};}"""

def amt_input(pg, iid):
    return pg.locator('#v-budget tr[data-iid="%s"] input[data-b="item:%s:amt"]' % (iid, iid)).first

with sync_playwright() as p:
    br = p.chromium.launch()
    H = Harness(br, TMP)
    V0 = H.file('v0.html', open(APP, encoding='utf-8').read())
    I0 = list(items_of(V0).keys())
    NM = {k: v['name'] for k, v in items_of(V0).items()}
    errs = []

    # ---------------- UI2 ----------------
    print('== UI2 save status in one spot')
    c = H.ctx(); pg = H.page(c, V0)
    t0 = ev(pg, PILL, default='')
    clock = ev(pg, "window.__us.clock(window.__co.store().savedAt)", default='')
    check('UI2', t0.startswith('All changes saved') and clock and t0.endswith(' · ' + clock), 'clean: "All changes saved · <time of the team copy>"', t0)
    check('UI2', re.search(r'\d{1,2}:\d\d (am|pm)$', t0) is not None, 'the time reads like 4:12 pm', t0)
    H.edit(pg, "v.items[0].amt=1111;v.items[1].amt=2222;v.items[2].note='ui2 note';")
    pg.wait_for_timeout(200)
    n = ev(pg, 'window.__dirty.list().length'); t1 = ev(pg, PILL, default='')
    check('UI2', t1 == 'Unsaved changes (%d)' % n and n == 3, 'edited 3 things: "Unsaved changes (3)", the same count as the list', t1)
    check('UI2', ('%d unsaved change' % n) in ev(pg, NBAR, default=''), 'the yellow bar says the same count', ev(pg, NBAR))
    # Saving… while a save runs, then Couldn't save after the time limit
    ev(pg, "()=>{window.__pubMode='hang';window.__ecPubMax=2500;}")
    pg.mouse.click(5, 5); ev(pg, '()=>{window.__co2.save();}'); pg.wait_for_timeout(500)
    t2 = ev(pg, PILL, default='')
    check('UI2', t2 == 'Saving…' and 'us-saving' in ev(pg, "document.getElementById('savestate').className", default=''), 'while the save runs: "Saving…"', t2)
    try: pg.wait_for_function("document.getElementById('savestate').dataset.us==='err'", timeout=15000)
    except Exception: pass
    t3 = ev(pg, PILL, default='')
    check('UI2', t3 == 'Couldn’t save, try again' and 'Couldn’t save, try again' in ev(pg, NBAR, default=''), 'save got no answer: pill and yellow bar say "Couldn’t save, try again"', [t3, ev(pg, NBAR)])
    check('UI2', ev(pg, 'window.__co.isDirty()') is True and (item(pg, I0[0]) or {}).get('amt') == 1111, 'the changes are still here')
    shot_err = os.path.join(SHOTS, 'ui2-couldnt-save-1300.png'); pg.screenshot(path=shot_err)
    # the pill is the retry
    ev(pg, "()=>{window.__pubMode='';window.__ecPubMax=0;}"); n0 = ev(pg, 'window.__pub', default=0)
    pg.click('#savestate')
    try: pg.wait_for_function("n=>window.__pub>n&&!window.__co.isDirty()", arg=n0, timeout=10000)
    except Exception: pass
    pg.wait_for_timeout(400)
    t4 = ev(pg, PILL, default='')
    check('UI2', ev(pg, 'window.__pub', default=0) > n0 and t4.startswith('All changes saved · ') and 'Couldn' not in ev(pg, NBAR, default=''), 'clicking "Couldn’t save, try again" saves; back to "All changes saved · <time>"', t4)
    # a failed save then Discard: no stale "Couldn't save"
    H.edit(pg, "v.items[0].amt=1212;"); ev(pg, "()=>{window.__pubMode='fail';}"); ev(pg, '()=>{window.__co2.save();}')
    try: pg.wait_for_function("document.getElementById('savestate').dataset.us==='err'", timeout=15000)
    except Exception: pass
    t5 = ev(pg, PILL, default='')
    ev(pg, "()=>{window.__pubMode='';window.__sync.discard();}"); pg.wait_for_timeout(300)
    t6 = ev(pg, PILL, default='')
    check('UI2', t5 == 'Couldn’t save, try again' and t6.startswith('All changes saved'), 'a refused publish shows it; Discard goes back to "All changes saved"', [t5, t6])
    # the pill still opens See what changed while there are unsaved changes
    H.edit(pg, "v.items[0].amt=1313;"); pg.click('#savestate'); pg.wait_for_timeout(250)
    check('UI2', ev(pg, "!document.getElementById('chmodal').hidden") is True, '"Unsaved changes (1)" still opens See what changed')
    ev(pg, "()=>{document.getElementById('chmodal').hidden=true;}")
    errs += pg.errs; c.close()

    # ---------------- UI5 ----------------
    print('== UI5 who is editing, by name')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx(extra=NAME('Cara'))
    A, B = H.page(cA, V0), H.page(cB, V0)
    check('UI5', ev(A, WHO, default='') == '', 'alone: no line at the top, no name asked')
    H.tick([A, B]); A.wait_for_timeout(1200)
    wa = ev(A, WHO, default='')
    check('UI5', 'Let others see your name' in wa and '1 other person has the planner open' in wa, 'someone else here: the name is asked for once, in the line at the top', wa)
    # not blocking: B edits while the question is showing
    amt_input(B, I0[1]).fill('4321'); B.mouse.click(5, 5); B.wait_for_timeout(200)
    check('UI5', (item(B, I0[1]) or {}).get('amt') == 4321, 'the question never blocks editing')
    A.fill('#us-name', 'Ana'); A.click('[data-act="us-name-ok"]'); A.wait_for_timeout(200)
    check('UI5', ev(A, "localStorage.getItem('ec-my-name')") == 'Ana' and 'Let others see' not in ev(A, WHO, default=''), 'Save name: kept on this device, the question goes')
    B.click('[data-act="us-name-no"]'); B.wait_for_timeout(200)
    check('UI5', ev(B, "localStorage.getItem('ec-my-name')") == '-' and 'Let others see' not in ev(B, WHO, default=''), 'Not now: remembered on this device')
    amt_input(A, I0[0]).click(); A.wait_for_timeout(300); H.tick([A, B]); B.wait_for_timeout(1300)
    wb = ev(B, WHO, default=''); tg = ev(B, TAGS, default=[])
    check('UI5', ('Ana is editing ' + NM[I0[0]]) in wb, 'B sees "Ana is editing %s" at the top' % NM[I0[0]], wb)
    check('UI5', tg == [I0[0] + '=Ana is editing'], 'and a tag "Ana is editing" on that line', tg)
    # 3 people: Cara (name typed earlier on her device) edits another line
    C = H.page(cC, V0); amt_input(C, I0[2]).click(); C.wait_for_timeout(300)
    H.tick([A, B, C]); B.wait_for_timeout(1300)
    wb = ev(B, WHO, default=''); tg = sorted(ev(B, TAGS, default=[]))
    check('UI5', ('Ana is editing ' + NM[I0[0]]) in wb and ('Cara is editing ' + NM[I0[2]]) in wb, '3 people: B sees both, by name', wb)
    check('UI5', tg == sorted([I0[0] + '=Ana is editing', I0[2] + '=Cara is editing']), '3 people: both lines tagged', tg)
    wa = ev(A, WHO, default='')
    check('UI5', ('Cara is editing ' + NM[I0[2]]) in wa and 'has the planner open' in wa and 'Ana is editing' not in wa, 'A sees Cara editing and B (no name) just here, never herself', wa)
    # the Invoices and payments window counts as editing that line
    A.mouse.click(5, 5); A.locator('#v-budget [data-act="b-pay"][data-id="%s"]' % I0[3]).first.click()
    A.wait_for_timeout(1300); H.tick([A, B, C]); B.wait_for_timeout(1300)
    wb = ev(B, WHO, default='')
    check('UI5', ('Ana is editing ' + NM[I0[3]] + ' (invoices and payments)') in wb, 'the Invoices and payments window: "Ana is editing %s (invoices and payments)"' % NM[I0[3]], wb)
    ev(A, "()=>{const x=document.querySelector('#pmodal [data-act=\"p-close\"],#pmodal .x');if(x)x.click();}"); A.keyboard.press('Escape'); A.wait_for_timeout(1300)
    C.mouse.click(5, 5); C.wait_for_timeout(1300); H.tick([A, B, C]); B.wait_for_timeout(1300)
    tg = ev(B, TAGS, default=[])
    check('UI5', tg == [] and 'is editing' not in ev(B, WHO, default=''), 'when they stop editing the tags go', [tg, ev(B, WHO)])
    # Sales "Who are you?" name wins, and a typed name on the team list sets it
    cD, cE = H.ctx(), H.ctx()
    seedn = write_store(V0, os.path.join(TMP, 'named.html'), lambda s: s.setdefault('salesSettings', {}).update({'team': [{'id': 'pa', 'name': 'Ana Test'}, {'id': 'pb', 'name': 'Ben Test'}]}))
    D, E = H.page(cD, seedn), H.page(cE, seedn)
    ev(D, "localStorage.setItem('ec-enq-me','pa')"); H.tick([D, E]); D.wait_for_timeout(1200)
    check('UI5', 'Let others see' not in ev(D, WHO, default='') and 'Let others see' in ev(E, WHO, default=''), 'a Sales "Who are you?" name: not asked again')
    E.fill('#us-name', 'ben test'); E.click('[data-act="us-name-ok"]'); E.wait_for_timeout(200)
    check('UI5', ev(E, "localStorage.getItem('ec-enq-me')") == 'pb' and ev(E, 'window.__us.name()') == 'Ben Test', 'a typed name on the Sales team list is the Sales "Who are you?" too')
    amt_input(D, I0[0]).click(); D.wait_for_timeout(300); H.tick([D, E]); E.wait_for_timeout(1300)
    check('UI5', ('Ana Test is editing ' + NM[I0[0]]) in ev(E, WHO, default=''), 'the Sales name shows', ev(E, WHO))
    for pg in (A, B, C, D, E): errs += pg.errs
    for cx in (cA, cB, cC, cD, cE): cx.close()

    # ---------------- UI11 ----------------
    print('== UI11 out-of-date page')
    c = H.ctx(extra="window.__ecOldAfter=1500;"); pg = H.page(c, V0, wait=400)
    check('UI11', ev(pg, OLD, default='') == '', 'a fresh page: no note')
    pg.wait_for_timeout(2300)
    o = ev(pg, OLD, default='')
    check('UI11', 'This page is out of date, reload to get the latest' in o and 'Nothing is lost' in o, 'open longer than the limit: the note shows before any edit', o)
    amt_input(pg, I0[0]).click(); pg.wait_for_timeout(300)
    check('UI11', 'out of date' in toasts(pg), 'starting to edit: a message says it where the person is', toasts(pg))
    amt_input(pg, I0[0]).fill('7777'); pg.mouse.click(5, 5); pg.wait_for_timeout(1200)
    check('UI11', 'Your unsaved changes are kept' in ev(pg, OLD, default=''), 'with unsaved changes it says they are kept', ev(pg, OLD))
    pg.click('#us-old [data-act="us-old-x"]'); pg.wait_for_timeout(1200)
    check('UI11', ev(pg, OLD, default='') == '', 'Not now hides it')
    # Not now lasts an hour: bring the note back, then Reload keeps the unsaved change
    ev(pg, "()=>window.__us.unsnooze()"); pg.wait_for_timeout(200)
    shown = False
    try:
        with pg.expect_navigation(timeout=8000): pg.click('#us-old [data-act="us-reload"]')
        shown = True
    except Exception as e: print('  reload:', e)
    pg.wait_for_timeout(1500)
    check('UI11', shown and ev(pg, 'window.__co.isDirty()') is True and (item(pg, I0[0]) or {}).get('amt') == 7777, 'Reload reloads the page and the unsaved change is still there', [shown, ev(pg, 'window.__co.isDirty()'), (item(pg, I0[0]) or {}).get('amt')])
    errs += pg.errs; c.close()
    # someone here has a newer copy and this page did not reload
    cA, cB = H.ctx(), H.ctx(extra="window.__ecNewerWait=0;")
    A, B = H.page(cA, V0), H.page(cB, V0)
    H.tick([A, B]); H.edit(A, "v.items[0].amt=9191;"); X = H.save(A); H.tick([A, B]); B.wait_for_timeout(1500)
    o = ev(B, OLD, default='')
    check('UI11', X is not None and 'out of date' in o and 'Someone saved a newer version' in o, 'a page left behind a colleague\'s save says so too', o)
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- UI12 ----------------
    print('== UI12 "Ana saved 2 minutes ago" and what changed')
    cA, cB, cC = H.ctx(extra=NAME('Ana')), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
    H.tick([A, B, C])
    H.edit(B, "v.items[4].note='Ben own note';")
    H.edit(A, "v.items[0].amt=15000;v.items[1].note='Ana note';")
    X = H.save(A)
    meta = ev(A, "()=>{const m=(window.__html||'').match(/<script id=\"ec-pub\" type=\"application\\/json\">([\\s\\S]*?)<\\/script>/);return m?JSON.parse(m[1]):null}", default=None) or {}
    check('UI12', X is not None and (meta.get('us') or {}).get('by') == 'Ana' and (meta.get('us') or {}).get('n') == 2 and meta.get('chain') is not None, 'the saved page carries who saved and what changed (beside the copy ids)', meta.get('us'))
    # Ana leaves before the others reload: her name comes with the page
    A.close()
    H.go(C, X, wait=1600); H.go(B, X, wait=1600)
    tc = ban(C); tb = ban(B)
    check('UI12', 'Ana saved just now.' in tc and 'What changed (2)' in tc, 'C: "Ana saved just now." and what changed', tc[:400])
    check('UI12', NM[I0[0]] in tc and NM[I0[1]] in tc, 'the list names the lines Ana changed', tc[:400])
    check('UI12', 'Ana saved just now.' in tb and 'kept yours' in tb and 'What changed (2)' in tb and (item(B, I0[4]) or {}).get('note') == 'Ben own note', 'B (own unsaved change): merged note says who, when and what; B\'s change kept', tb[:400])
    ev(C, "()=>{window.__usSkew=125000;}"); C.wait_for_timeout(3500)
    check('UI12', 'Ana saved 2 minutes ago.' in ban(C), 'the time keeps up: "Ana saved 2 minutes ago."', ban(C)[:200])
    ev(C, "()=>{window.__usSkew=0;}")
    # phones: short and readable
    for w in (375, 390):
        C.set_viewport_size({'width': w, 'height': 800}); C.wait_for_timeout(300)
        L = C.evaluate(LAYOUT); C.screenshot(path=os.path.join(SHOTS, 'ui12-banner-%d.png' % w))
        check('UI12', not L['hscroll'] and not L['bad'], '%d: the note fits (no sideways scroll, taps >= 44 px)' % w, L)
    for pg in (B, C): errs += pg.errs
    for cx in (cA, cB, cC): cx.close()
    # many changes: 3 shown, the rest behind "Show N more"
    cA, cB = H.ctx(extra=NAME('Ana')), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0); H.tick([A, B])
    H.edit(A, "v.items.slice(0,7).forEach((x,i)=>{x.amt=1000+i*7;});"); X = H.save(A); H.go(B, X, wait=1600)
    t = ban(B); n_vis = ev(B, "document.querySelectorAll('#sync-ban .us-ch > ul > li').length", default=0)
    check('UI12', 'What changed (7)' in t and n_vis == 3 and 'Show 4 more' in t, 'a long list shows 3 and "Show 4 more"', [n_vis, t[:300]])
    errs += A.errs + B.errs; cA.close(); cB.close()

    # ---------------- layout ----------------
    print('== layout 375 / 390 / 768 / 1300, light and dark')
    for scheme in ('light', 'dark'):
        for w in (375, 390, 768, 1300):
            ex = (DARK if scheme == 'dark' else '') + "window.__ecOldAfter=1;"
            cA, cB = H.ctx(w=w, extra=ex + NAME('Ana')), H.ctx(w=w, extra=ex)
            A, B = H.page(cA, V0), H.page(cB, V0); H.tick([A, B])
            # phones show the line collapsed: put the cursor in its amount box the way the line's own editor does
            if not amt_input(A, I0[0]).is_visible(): A.locator('#v-budget tr[data-iid="%s"] [data-act="mb-line"]' % I0[0]).first.click(); A.wait_for_timeout(300)
            amt_input(A, I0[0]).click(); A.wait_for_timeout(300); H.tick([A, B]); B.wait_for_timeout(1300)
            H.edit(B, "v.items[2].amt=3333;v.items[3].amt=4444;v.items[5].note='x';"); B.wait_for_timeout(300)
            B.evaluate("()=>window.scrollTo(0,0)")
            L = B.evaluate(LAYOUT)
            B.screenshot(path=os.path.join(SHOTS, 'top-%s-%d.png' % (scheme, w)))
            check('LAYOUT', not L['hscroll'] and not L['bad'], '%s %d: pill, who line, out-of-date note fit (no sideways scroll, taps >= 44 px)' % (scheme, w), L)
            pill = ev(B, PILL, default='')
            check('LAYOUT', pill == 'Unsaved changes (3)', '%s %d: pill reads "Unsaved changes (3)"' % (scheme, w), pill)
            # the tag on the line: phone and table layouts
            tg = B.locator('#v-budget tr[data-iid="%s"] .us-tag' % I0[0]).first
            vis = tg.count() and tg.is_visible()
            if vis:
                tg.scroll_into_view_if_needed(); B.screenshot(path=os.path.join(SHOTS, 'tag-%s-%d.png' % (scheme, w)))
                bb = tg.bounding_box()
            check('LAYOUT', bool(vis) and bb['x'] >= 0 and bb['x'] + bb['width'] <= w + 1, '%s %d: the "Ana is editing" tag shows on the line' % (scheme, w))
            # clean pill with its time
            ev(A, "()=>window.__sync.discard()"); ev(B, "()=>window.__sync.discard()"); B.wait_for_timeout(300); B.evaluate("()=>window.scrollTo(0,0)")
            L = B.evaluate(LAYOUT)
            check('LAYOUT', not L['hscroll'] and not L['bad'], '%s %d: "All changes saved · time" fits' % (scheme, w), L)
            B.locator('header').first.screenshot(path=os.path.join(SHOTS, 'pill-%s-%d.png' % (scheme, w)))
            errs += A.errs + B.errs; cA.close(); cB.close()

    print('== page errors')
    check('ALL', not errs, 'no page errors', errs[:3])
    br.close()
print('screenshots:', SHOTS)
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
