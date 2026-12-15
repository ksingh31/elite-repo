"""Retest batch "rsync" (A: presence and stale check): R1 R3 R4 R11 R12 R13 of the Dec 14 retest log.
usage: python3 tests/fix_rsync_test.py [app.html]
Each section reproduces one bug and prints its id; run it against the unfixed app to see the sections fail.
Several people = separate browser contexts; the room and the host's reload are simulated (tests/mu_common.py).
R1   after a save the saver announces the NEW copy (ver + chain), so a colleague's out-of-date save is refused
     (2 and 3 people), and a tab that follows a save from another tab announces it too.
R3   the newest copy outlives the tab that saved it: a page that heard it (or heard it from someone else) still refuses
     an out-of-date save after the saver closed; when nobody could know, both people are told.
R4   a refused save: error style, "Load their version" keeps the unsaved changes and puts them on top of theirs.
R11  a newer build of the app opened elsewhere (or in another tab): saving from the old code is refused, changes kept,
     Reload offered.
R12  Save with nothing changed: "Everything is already saved", nothing published; 10 saves in a row redraw another
     tab a few times, not 10.
R13  a publish that never answers: "Couldn't save, try again" after the time limit, changes kept, screen and lock let go."""
import sys, os, json, re
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from mu_common import Harness, store_of, ev, ban, ban_cls, toasts, toast_kinds, item, items_of, ITEMS
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_rsync')
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1

with sync_playwright() as p:
    br = p.chromium.launch()
    H = Harness(br, TMP)
    V0 = H.file('v0.html', open(APP, encoding='utf-8').read())
    v0at = store_of(open(V0, encoding='utf-8').read())['savedAt']
    first = lambda: items_of(V0)
    I0 = list(first().keys())

    # ---------------- R1 ----------------
    print('== R1')
    cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
    A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
    H.tick([A, B, C])
    H.edit(A, "I(a).amt=12000;", I0[0])
    X = H.save(A)
    check('R1', X is not None, 'Ana saved')
    xat = store_of(open(X).read())['savedAt'] if X else ''
    H.tick([A, B, C])
    me = ev(A, 'window.__me', default={}) or {}
    check('R1', me.get('ver') == xat and v0at in (me.get('chain') or []), "after the save Ana's presence names the new copy and what it was built on", me)
    H.edit(B, "I(a).note='Ben roofing';", I0[1])
    Y = H.save(B)
    check('R1', Y is None and ev(B, 'window.__co.isDirty()') is True, "Ben's save from the old page is refused; his change stays unsaved")
    H.edit(C, "I(a).note='Cara';", I0[2])
    Z = H.save(C)
    check('R1', Z is None, '3 people: Cara (old page) is refused too')
    # tab of the same browser follows the save and announces it
    A2 = H.page(cA, V0); H.tick([A2, B])
    H.edit(A, "I(a).amt=12500;", I0[0]); X2 = H.save(A); A2.wait_for_timeout(800)
    me2 = ev(A2, 'window.__me', default={}) or {}
    check('R1', X2 is not None and me2.get('ver') == store_of(open(X2).read())['savedAt'], "Ana's other tab moved onto the save (syGot) and announces it", me2)
    for c in (cA, cB, cC): c.close()

    # ---------------- R3 ----------------
    print('== R3')
    # a: Ana saves, everyone hears, Ana closes; b: Ben only hears it from Cara
    for label, deliver in (('a', 'all'), ('b', 'cara')):
        cA, cB, cC = H.ctx(), H.ctx(), H.ctx()
        A, B, C = H.page(cA, V0), H.page(cB, V0), H.page(cC, V0)
        H.tick([A, B, C])
        H.edit(A, "I(a).amt=22222;", I0[3]); X = H.save(A)
        # Ana leaves straight after her presence reaches the others (no time for a periodic check): the room's
        # "people changed" signal must be enough
        H.tick([A, B, C] if deliver == 'all' else [A, C])
        A.close()
        H.tick([B, C] if deliver == 'cara' else [B])
        H.edit(B, "I(a).note='Ben after Ana left';", I0[4])
        Y = H.save(B)
        why = 'everyone heard Ana, Ana closed, nobody else here' if deliver == 'all' else "Ben never heard Ana; Cara passes it on"
        check('R3', X is not None and Y is None, '%s: %s: Ben\'s out-of-date save is refused' % (label, why))
        if X and Y is None:
            H.go(B, X)
            Y2 = H.save(B)
            its = items_of(Y2) if Y2 else {}
            check('R3', bool(its) and its[I0[3]]['amt'] == 22222 and its[I0[4]].get('note') == 'Ben after Ana left', "%s: Ana's change survives with Ben's" % label)
        for c in (cA, cB, cC): c.close()
    # c: nobody could know (Ana closed before anyone heard): the host takes Ben's save; both are told
    cA, cB = H.ctx(), H.ctx()
    A, B = H.page(cA, V0), H.page(cB, V0)
    H.edit(A, "I(a).amt=33333;", I0[5]); X = H.save(A)
    H.edit(B, "I(a).note='Ben unaware';", I0[6]); Y = H.save(B)
    check('R3', X is not None and Y is not None, 'c: nobody heard Ana: the host takes Ben\'s save')
    if Y:
        H.go(B, Y); H.go(A, Y)
        check('R3', 'Your last save was replaced' in ban(A) and (item(A, I0[5]) or {}).get('amt') == 33333, "c: Ana opens again: told, her change is back as unsaved", ban(A)[:200])
        H.tick([A, B])
        check('R3', 'replaced a colleague' in ban(B), 'c: Ben is told his save replaced a colleague\'s', ban(B)[:300])
    cA.close(); cB.close()

    # ---------------- R4 ----------------
    print('== R4')
    for w, scheme in ((1300, 'light'), (390, 'dark'), (375, 'light')):
        cA, cB = H.ctx(), H.ctx(w=w, scheme=scheme)
        A, B = H.page(cA, V0), H.page(cB, V0)
        H.tick([A, B])
        H.edit(A, "I(a).amt=4444;", I0[0]); X = H.save(A); H.tick([A, B])
        H.edit(B, "I(a).note='Ben R4';", I0[1]); Y = H.save(B)
        kinds = toast_kinds(B)
        check('R4', Y is None and 'sync-err' in ban_cls(B) and B.locator('#sync-ban button', has_text='Load their version').count() == 1, '%d %s: refused save shows the error-style note with Load their version' % (w, scheme), ban(B)[:200])
        check('R4', any(' err' in k and 'newer version' in k for k in kinds) and not any('reloads to their version' in k for k in kinds), '%d %s: the message is an error, and does not promise a reload' % (w, scheme), kinds)
        geo = ev(B, "(()=>{const bs=[...document.querySelectorAll('#sync-ban button')].map(b=>b.getBoundingClientRect().height);return {sx:document.documentElement.scrollWidth-innerWidth,min:Math.min(...bs)}})()", default={}) or {}
        check('R4', geo.get('sx', 9) <= 0 and geo.get('min', 0) >= 44, '%d %s: no sideways scroll, buttons >= 44 px' % (w, scheme), geo)
        if w == 1300:
            ev(B, "window.__ecReload=()=>{window.__rl=1;}")
            if B.locator('#sync-ban button', has_text='Load their version').count(): B.locator('#sync-ban button', has_text='Load their version').click()
            B.wait_for_timeout(300)
            d = ev(B, "JSON.parse(localStorage.getItem('ec-calc5')||'null')", default=None)
            check('R4', ev(B, 'window.__rl') == 1 and d and any(i.get('note') == 'Ben R4' for i in d['data']['budgets'][0]['versions'][-1]['items']), 'Load their version reloads, with the unsaved change kept on the device')
            if X:
                H.go(B, X)
                check('R4', (item(B, I0[0]) or {}).get('amt') == 4444 and (item(B, I0[1]) or {}).get('note') == 'Ben R4' and ev(B, 'window.__co.isDirty()') is True,
                      "after the reload Ben has Ana's save with his change on top (unsaved)")
        check('R4', not A.errs and not B.errs, 'no page errors', A.errs + B.errs)
        cA.close(); cB.close()

    # ---------------- R11 ----------------
    print('== R11')
    h = open(APP, encoding='utf-8').read(); k = "const TEMPLATE='<!DOCTYPE html>\\n'+document.documentElement.outerHTML;"
    NEW = H.file('v0-newbuild.html', h.replace(k, '/*newer build*/' + k, 1))
    cA, cB = H.ctx(), H.ctx()
    A = H.page(cA, V0); A.wait_for_timeout(300); B = H.page(cB, NEW)
    check('R11', ev(A, 'window.__sync.build()') and ev(A, 'window.__sync.build()') != ev(B, 'window.__sync.build()'), 'the app code carries a build id (different code, different id)')
    H.tick([A, B]); A.wait_for_timeout(1300)
    H.edit(A, "I(a).note='old tab';", I0[2]); Y = H.save(A)
    check('R11', Y is None and ev(A, 'window.__co.isDirty()') is True, 'a page opened before a newer build was published cannot save (change kept)')
    check('R11', 'updated since you opened' in ban(A) and A.locator('#sync-ban button', has_text='Reload').count() == 1 and 'sync-err' in ban_cls(A), 'asked to reload, in the error style', ban(A)[:200])
    H.edit(B, "I(a).note='new tab';", I0[3]); X = H.save(B)
    check('R11', X is not None, 'the newer build saves normally')
    cA.close(); cB.close()
    c = H.ctx(room=False); A = H.page(c, V0); A.wait_for_timeout(300); B = H.page(c, NEW)
    H.edit(A, "I(a).note='old tab 2';", I0[2]); Y = H.save(A)
    check('R11', Y is None, 'same browser, no room: the old tab is refused too (device note)', (ev(A, 'window.__sync.newerBuild()'), ev(A, "Object.keys(localStorage).filter(k=>k.includes(':build')).map(k=>localStorage.getItem(k))"), ev(A, 'window.__sync.build()'), ev(B, 'window.__sync.build()'), toasts(A)))
    c.close()

    # ---------------- R12 ----------------
    print('== R12')
    c = H.ctx(); A = H.page(c, V0); A2 = H.page(c, V0)
    X = H.save(A, wait=2000)
    check('R12', X is None and 'Everything is already saved' in toasts(A), 'nothing changed: "Everything is already saved", nothing published', toasts(A))
    r0 = (ev(A2, 'window.__sync.stats()', default={}) or {}).get('redraws')
    for n in range(10):
        H.edit(A, "I(a).amt=%d;" % (1000 + n), I0[0]); ev(A, '()=>{window.__co2.save();}'); A.wait_for_function('window.__pub>=%d' % (n + 1), timeout=15000); A.wait_for_timeout(400)
    A2.wait_for_timeout(3500)
    r1 = (ev(A2, 'window.__sync.stats()', default={}) or {}).get('redraws')
    check('R12', r0 is not None and r1 is not None and r1 - r0 <= 3, '10 saves in a row: the other tab redraws a few times, not 10', (r0, r1))
    check('R12', (item(A2, I0[0]) or {}).get('amt') == 1009 and not ev(A2, 'window.__co.isDirty()'), 'the other tab ends on the last save')
    check('R12', not A.errs and not A2.errs, 'no page errors', A.errs + A2.errs)
    c.close()

    # ---------------- R13 ----------------
    print('== R13')
    c = H.ctx(extra='window.__ecPubMax=3000;'); A = H.page(c, V0)
    H.edit(A, "I(a).amt=7777;", I0[0]); ev(A, "window.__pubMode='hang'"); ev(A, '()=>{window.__co2.save();}'); A.wait_for_timeout(5000)
    check('R13', ev(A, "document.getElementById('busy').hidden") is True, 'the "Saving…" screen goes away when the publish never answers')
    check('R13', 'Couldn’t save, try again' in toasts(A) and (item(A, I0[0]) or {}).get('amt') == 7777 and ev(A, 'window.__co.isDirty()') is True, '"Couldn\'t save, try again", the change is kept', toasts(A))
    ev(A, "window.__pubMode=null"); X = H.save(A, wait=6000)
    check('R13', X is not None and items_of(X)[I0[0]]['amt'] == 7777, 'the lock was let go: the next save goes through')
    check('R13', 'SY_PUBMAX=30000' in open(APP, encoding='utf-8').read(), 'the real limit is 30 s')
    c.close()
    br.close()
print('fix_rsync: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
