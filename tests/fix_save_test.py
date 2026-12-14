"""Bug-fix batch "save": the save path, locks and what gets published (bug log S2 S3 S5 S7 S14 S16 S17 K3 C4).
usage: python3 tests/fix_save_test.py [app.html]
Each section reproduces one bug from the log and prints its id. Run it against the unfixed app to see the
sections fail, and against the fixed app to see them pass. Several people = separate browser contexts; the host's
reload = navigating the other pages to the HTML that was just published (as in coedit_test / sync_test).
S2   A saves 3 new lines; B (page not reloaded yet, host without its own version check) saves an old copy + one change.
     A's lines come back on A's page as unsaved changes with a note (3 people: C only reads). A page that knows a
     newer copy is open elsewhere (room presence) refuses its save instead.
S3   two tabs: a client invoice autosave waiting while its tab is typed in is built after the wait, from the newest
     copy, so it keeps the other tab's Save for team.
S5   a half-typed invoice (Invoices and payments) and New version window come back after the host reload; an open form
     with typed text counts as busy for the others' saves.
S7   a change made while Save for team runs stays unsaved (bar + device copy).
S14  view only: after the first refusal nothing is retried, Discard drops the drafts, Send is off with a reason.
C4   restore point showing: Send, numbering and the inbox check are off with a reason.
K3   a failed Save for team does not start the Google Sheets backup.
S16  host answers after 12 s: the typing gate and the tab lock are both on.
S17  the published page is a clean copy: no device colour mode, nothing an extension added; it loads and works."""
import sys, os, json, re, subprocess
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_save'); os.makedirs(TMP, exist_ok=True)
SEED = os.path.join(TMP, 'seed.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
MOCK = open(os.path.join(T, 'mock_init.js')).read()
TAG = '<script id="store" type="application/json">'
# test hosts layered on the mock: __pubMode 'conflict' | 'not_writer' | 'fail'; __pubTries counts every publish call
HOST = MOCK + r"""
;(function(){const u=window.claude.use;window.__pubTries=0;window.claude.use=n=>{
  const d=n==='artifact'?(window.__artDelay||0):0;
  return u(n).then(x=>new Promise(r=>setTimeout(()=>{if(!x||n!=='artifact')return r(x);const p=x.publish;
    r({publish:async h=>{window.__pubTries++;const m=window.__pubMode;await new Promise(q=>setTimeout(q,40));
      if(m)throw {code:m==='fail'?'upstream_error':m,message:m};return p(h);}});},d)));};})();
"""
ROOM = r'''(()=>{const u=window.claude.use;window.__peers=[];window.__pres=[];
window.claude.use=n=>n==='room'?Promise.resolve({presence:async p=>{window.__pres.push(p);},peers:()=>window.__peers,onPeers:()=>()=>{},
  emit:async()=>{},on:()=>()=>{},connected:()=>true}):u(n);})();'''
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1

def store_of(html):
    x = html.index(TAG) + len(TAG); return json.loads(html[x:html.index('</script>', x)])
def save_file(name, html):
    p = os.path.join(TMP, name); open(p, 'w', encoding='utf-8').write(html); return p
def ev(pg, js, default=None):
    try: return pg.evaluate(js)
    except Exception as e: return default
ITEMS = 'window.__co.store().budgets[0].versions.at(-1).items'
toasts = lambda pg: ' | '.join(ev(pg, "[...document.querySelectorAll('#toasts .toast span')].map(x=>x.textContent)", []))

with sync_playwright() as p:
    br = p.chromium.launch()
    def ctx(w=1300, room=False, extra='', scheme='light'):
        c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
        c.add_init_script(extra + HOST)
        if room: c.add_init_script(ROOM)
        return c
    def page(c, path=APP, h='#budget', wait=800):
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait)
        return pg
    def go(pg, path, h='#budget', wait=1100):
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait)
    def save(pg, timeout=15000):
        n = ev(pg, 'window.__pub', 0)
        pg.evaluate('window.__co2.save()')
        pg.wait_for_function('window.__pub>%d' % n, timeout=timeout)
        pg.wait_for_timeout(150)
        return pg.evaluate('window.__html')
    V0 = save_file('v0.html', open(APP, encoding='utf-8').read())

    # ---------------- S2: two saves a few seconds apart ----------------
    print('== S2')
    cA, cB, cC = ctx(), ctx(), ctx()
    A, B, C = page(cA, V0), page(cB, V0), page(cC, V0)
    A.evaluate("""window.__sync.edit(s=>{const v=s.budgets[0].versions.at(-1);['s2a','s2b','s2c'].forEach((id,k)=>v.items.push({id,cat:v.items[0].cat,name:'A line '+(k+1),amt:100*(k+1),act:0,note:'',pays:[],invs:[]}));})""")
    X = save_file('s2-x.html', save(A))
    check('S2', sum(1 for i in store_of(open(X).read())['budgets'][0]['versions'][-1]['items'] if i['id'].startswith('s2')) == 3, 'A saved its 3 lines')
    go(A, X); go(C, X)
    # B has not reloaded yet: one amount changed and saved on the old copy (this host takes it)
    B.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[1].amt=4321;})")
    Y = save_file('s2-y.html', save(B))
    for pg in (A, B, C): go(pg, Y)
    ids = lambda pg: [i['id'] for i in ev(pg, ITEMS, []) if str(i['id']).startswith('s2')]
    check('S2', len(ids(A)) == 3, "A's 3 lines are back on A's page after B's old-copy save", ids(A))
    check('S2', ev(A, 'window.__co.isDirty()') is True and 'Your last save was replaced' in ev(A, "document.getElementById('sync-ban')&&!document.getElementById('sync-ban').hidden?document.getElementById('sync-ban').innerText:''", ''),
          'A is told, and the lines are unsaved changes (Save for team saves them)')
    check('S2', ev(A, ITEMS + '[1].amt') == 4321, "A also has B's change")
    if len(ids(A)) == 3:
        Z = save_file('s2-z.html', save(A)); zs = store_of(open(Z).read())['budgets'][0]['versions'][-1]['items']
        check('S2', sum(1 for i in zs if i['id'].startswith('s2')) == 3 and zs[1]['amt'] == 4321, "A saves again: the team copy has A's lines and B's change")
        go(C, Z); check('S2', len(ids(C)) == 3 and not ev(C, 'window.__co.isDirty()'), 'third person (C) reloaded: sees everything, nothing unsaved')
        go(A, Z); check('S2', ev(A, 'window.__sync.last()&&window.__sync.last().at', None) == store_of(open(Z).read())['savedAt'] and not ev(A, 'window.__co.isDirty()'), "A's own save loaded: kept as the last save, nothing unsaved")
    else:
        check('S2', False, "A saves again: the team copy has A's lines and B's change"); check('S2', False, 'third person (C) sees everything'); check('S2', False, 'own save loaded')
    check('S2', not A.errs and not B.errs and not C.errs, 'no page errors', A.errs + B.errs + C.errs)
    for c in (cA, cB, cC): c.close()
    # page side: B knows (room presence) that someone has a newer copy built on B's copy -> B's save is refused
    cA, cB = ctx(), ctx(room=True)
    A, B = page(cA, V0), page(cB, V0)
    v0at = store_of(open(V0).read())['savedAt']
    A.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[2].note='A note';})"); X = save_file('s2-x2.html', save(A))
    xat = store_of(open(X).read())['savedAt']
    B.evaluate("([x,v])=>{window.__peers=[{peer:'a',sameTab:false,isMe:false,kind:'viewer',presence:{typing:false,ver:x,chain:[v]},updatedAt:Date.now()}];}", [xat, v0at])
    B.mouse.click(5, 5)
    B.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[3].amt=999;})")
    B.evaluate('window.__co2.save()'); B.wait_for_timeout(1500)
    check('S2', ev(B, 'window.__pub') == 0 and ev(B, 'window.__co.isDirty()') is True, 'a save built on a copy someone already saved over is refused; the change stays unsaved')
    go(B, X)
    check('S2', ev(B, ITEMS + '[3].amt') == 999 and ev(B, ITEMS + '[2].note') == 'A note', "after the host's reload B has A's save and B's change (unsaved)")
    cA.close(); cB.close()

    # ---------------- S3: an autosave waiting for typing is built from the newest copy ----------------
    print('== S3')
    c = ctx(); T1 = page(c, SEED, '#billing'); T2 = page(c, SEED, '#billing')
    # tab 2: typing in a field, then a client invoice change: its autosave waits until the field is left
    T2.evaluate("()=>{const i=document.createElement('input');i.id='s3f';document.body.prepend(i);}")
    T2.click('#s3f'); T2.keyboard.type('abc')
    T2.evaluate("window.__sync.edit(s=>{s.billing.invoices[0].note='S3 tab 2';})"); T2.wait_for_timeout(1200)
    check('S3', ev(T2, 'window.__pub') == 0, 'tab 2: the client invoice save waits while its field is being typed in')
    # tab 1: a budget change, Save for team
    T1.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].amt=31337;})")
    save(T1); T2.wait_for_timeout(600)
    T2.mouse.click(700, 5); T2.wait_for_timeout(4000)
    # the last thing published (tab 2's waiting save, or nothing more when tab 1's save already held tab 2's change)
    last = T2 if ev(T2, 'window.__pub', 0) > 0 else T1
    Y = store_of(last.evaluate('window.__html'))
    check('S3', Y['budgets'][0]['versions'][-1]['items'][0]['amt'] == 31337, "tab 2's save keeps tab 1's Save for team (built after the wait, from the newest copy)", Y['budgets'][0]['versions'][-1]['items'][0]['amt'])
    check('S3', any(iv.get('note') == 'S3 tab 2' for iv in Y['billing']['invoices']), "the team copy holds tab 2's change too")
    T3 = page(c, save_file('s3-y.html', last.evaluate('window.__html')), '#budget')
    check('S3', ev(T3, ITEMS + '[0].amt') == 31337, 'a third tab opening the result sees both')
    check('S3', not T1.errs and not T2.errs and not T3.errs, 'no page errors', T1.errs + T2.errs + T3.errs)
    c.close()

    # ---------------- S5: a half-typed invoice survives a colleague's save ----------------
    print('== S5')
    cA, cB = ctx(), ctx(room=True)
    A, B = page(cA, V0), page(cB, V0)
    item = B.evaluate(ITEMS + '[4].id')
    B.evaluate("id=>{const b=document.querySelector('[data-act=\"b-pay\"][data-id=\"'+id+'\"]');if(b)b.click();}", item); B.wait_for_timeout(300)
    opened = ev(B, "!document.getElementById('pmodal').hidden")
    check('S5', opened, 'B opened Invoices and payments for a line')
    B.evaluate("()=>{const b=document.querySelector('#pbody [data-act=\"p-showinv\"]');if(b)b.click();}"); B.wait_for_timeout(200)
    B.click('#in-vendor'); B.keyboard.type('Acme Lumber'); B.click('#in-no'); B.keyboard.type('INV-77'); B.click('#in-amt'); B.keyboard.type('1250')
    B.wait_for_timeout(7500)   # pauses to check the paper invoice (longer than the 6 s typing note)
    pres = ev(B, 'window.__pres', []) or []
    check('S5', bool(pres) and pres[-1].get('typing') is True, 'an open form with typed text still counts as typing for the others', pres[-1:] if pres else pres)
    A.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].note='S5 A 1';})")   # (R12: a save with nothing changed publishes nothing)
    X = save_file('s5-x.html', save(A))
    go(B, X, wait=1500)
    vals = ev(B, "(()=>{const g=id=>{const e=document.getElementById(id);return e?e.value:null};return {open:!document.getElementById('pmodal').hidden,v:g('in-vendor'),n:g('in-no'),a:g('in-amt')}})()", {})
    check('S5', vals.get('open') and vals.get('v') == 'Acme Lumber' and vals.get('n') == 'INV-77' and str(vals.get('a') or '').replace(',', '') == '1250',
          "after the host's reload B's Invoices and payments window is back with what was typed", vals)
    # New version window
    B.keyboard.press('Escape'); B.wait_for_timeout(200)
    if ev(B, "!document.getElementById('dmodal').hidden"): B.click('#d-discard'); B.wait_for_timeout(200)
    B.evaluate("()=>{const b=document.querySelector('[data-act=\"b-newver\"]');if(b)b.click();}"); B.wait_for_timeout(300)
    check('S5', ev(B, "!document.getElementById('vmodal').hidden"), 'B opened New version')
    B.fill('#vm-label', 'v2 after tender'); B.fill('#vm-note', 'Framing re-quoted')
    A.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].note='S5 A 2';})")
    X2 = save_file('s5-x2.html', save(A))
    go(B, X2, wait=1500)
    vv = ev(B, "({open:!document.getElementById('vmodal').hidden,l:document.getElementById('vm-label').value,n:document.getElementById('vm-note').value})", {})
    check('S5', vv.get('open') and vv.get('l') == 'v2 after tender' and vv.get('n') == 'Framing re-quoted', "after the reload the New version window is back with what was typed", vv)
    B.keyboard.press('Escape'); B.wait_for_timeout(200)
    if ev(B, "!document.getElementById('dmodal').hidden"): B.click('#d-discard'); B.wait_for_timeout(200)
    go(B, X2, wait=1200)
    check('S5', ev(B, "document.getElementById('vmodal').hidden") and ev(B, "document.getElementById('pmodal').hidden"), 'a window closed on purpose does not come back')
    B.evaluate("id=>{const b=document.querySelector('[data-act=\"b-pay\"][data-id=\"'+id+'\"]');if(b)b.click();}", item); B.wait_for_timeout(300)
    B.evaluate('location.reload()'); B.wait_for_timeout(1200)
    check('S5', ev(B, "document.getElementById('pmodal').hidden") is True, 'a window left open with nothing typed is not brought back after a reload')
    check('S5', not A.errs and not B.errs, 'no page errors', A.errs + B.errs)
    cA.close(); cB.close()

    # ---------------- S7: a change made while saving stays unsaved ----------------
    print('== S7')
    c = ctx(); pg = page(c, V0)
    pg.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[5].amt=555;})")
    pg.evaluate('window.__pubDelay=1500'); pg.evaluate('window.__co2.save()'); pg.wait_for_timeout(500)
    pg.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[6].note='typed while saving';})")
    pg.wait_for_function('window.__pub>0', timeout=15000); pg.wait_for_timeout(400)
    d = ev(pg, "JSON.parse(localStorage.getItem('ec-calc5')||'null')")
    check('S7', ev(pg, 'window.__co.isDirty()') is True and 'Unsaved' in ev(pg, "document.getElementById('savestate').innerText", ''), 'the change made during the save is still an unsaved change')
    check('S7', bool(d) and d['data']['budgets'][0]['versions'][-1]['items'][6].get('note') == 'typed while saving' and d['base'] == store_of(pg.evaluate('window.__html'))['savedAt'],
          'the device copy keeps it, on top of the new save')
    check('S7', store_of(pg.evaluate('window.__html'))['budgets'][0]['versions'][-1]['items'][5]['amt'] == 555, 'the save itself went out')
    c.close()

    # ---------------- S14: view only ----------------
    print('== S14')
    c = ctx(extra='window.__pubMode="not_writer";'); pg = page(c, SEED, '#billing', 1200)
    pg.evaluate("window.__sync.edit(s=>{s.billing.invoices[0].note='view-only test';})"); pg.wait_for_timeout(2500)
    t0 = ev(pg, 'window.__pubTries', 0)
    pg.evaluate("window.__sync.edit(s=>{s.billing.invoices[0].note='again';})"); pg.wait_for_timeout(2500)
    check('S14', t0 >= 1 and ev(pg, 'window.__pubTries', 0) == t0, 'after the first "view only" refusal, later edits are not retried', (t0, ev(pg, 'window.__pubTries')))
    pg.evaluate('window.__sync.discard()'); pg.wait_for_timeout(400)
    note = ev(pg, "window.__co.store().billing.invoices[0].note")
    check('S14', note not in ('view-only test', 'again') and not ev(pg, 'window.__co.isDirty()'), 'Discard drops the draft change', note)
    check('S14', 'saved on their own' not in toasts(pg), 'no "saved on their own" message', toasts(pg))
    pg.evaluate("()=>{window.__bil.go('detail','iv6');const b=document.querySelector('#v-billing [data-act=\"bil-send\"]');if(b)b.click();}"); pg.wait_for_timeout(400)
    check('S14', not ev(pg, "!document.getElementById('comodal').hidden&&!!document.querySelector('#comodal #bil-send')") and 'view-only' in toasts(pg), 'Send is off, with a short reason', toasts(pg))
    pg.evaluate("window.irepRun&&window.irepRun({how:'manual'})"); pg.wait_for_timeout(300)
    check('S14', not pg.errs, 'no page errors', pg.errs)
    c.close()

    # ---------------- C4: restore point showing ----------------
    print('== C4')
    # the restore point is put on this device before the page's code runs (a localStorage write made just before a
    # reload can be lost by the browser, which made this check flaky)
    s4 = store_of(open(SEED, encoding='utf-8').read())
    d4 = json.dumps({'base': s4['savedAt'], 'data': s4, 'at': '2026-12-01T16:00:00.000Z', 'restore': {'when': 'Dec 1, 9:00 AM', 'source': 'Daily backup'}})
    c = ctx(extra="if(location.search.indexOf('c4=1')>=0&&!sessionStorage.getItem('c4done')){sessionStorage.setItem('c4done','1');localStorage.setItem('ec-calc5',%s);}\n" % json.dumps(d4))
    pg = c.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.goto('file://' + SEED + '?c4=1#billing'); pg.wait_for_timeout(1500)
    pg.evaluate("()=>{window.__bil.go('detail','iv6');const b=document.querySelector('#v-billing [data-act=\"bil-send\"]');if(b)b.click();}"); pg.wait_for_timeout(400)
    check('C4', not ev(pg, "!document.getElementById('comodal').hidden&&!!document.querySelector('#comodal #bil-send')") and 'restore point' in toasts(pg), 'Send is off while a restore point is showing, with the reason', toasts(pg))
    n0 = len([x for x in ev(pg, 'window.__calls', []) if x[0] == 'Gmail'])
    pg.evaluate("window.irepRun&&window.irepRun({how:'manual'})"); pg.wait_for_timeout(600)
    check('C4', len([x for x in ev(pg, 'window.__calls', []) if x[0] == 'Gmail']) == n0 and 'inbox check' in toasts(pg).lower(), 'the inbox check does not run against the restore point', toasts(pg))
    pg.evaluate("window.__sync.discard()"); pg.wait_for_timeout(500)
    pg.evaluate("()=>{window.__bil.go('detail','iv6');const b=document.querySelector('#v-billing [data-act=\"bil-send\"]');if(b)b.click();}"); pg.wait_for_timeout(400)
    check('C4', ev(pg, "!document.getElementById('comodal').hidden&&!!document.querySelector('#comodal #bil-send')"), 'after leaving the restore point Send works again')
    check('C4', not pg.errs, 'no page errors', pg.errs)
    c.close()

    # ---------------- K3: no background backup after a failed save ----------------
    print('== K3')
    c = ctx(extra='window.__pubMode="fail";'); pg = page(c, V0)
    has_sheet = ev(pg, "window.__co.store().budgets.every(b=>!!b.sheetId)")
    pg.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].amt=777;})")
    n0 = len(ev(pg, 'window.__calls', []))
    pg.evaluate('window.__co2.save()'); pg.wait_for_timeout(2500)
    n1 = len(ev(pg, 'window.__calls', []))
    check('K3', has_sheet and n1 == n0, 'Save for team failed: no Google Sheets backup was started', (has_sheet, n0, n1))
    check('K3', 'Saved for the team' not in toasts(pg), 'no "Saved for the team" message after a failed save', toasts(pg))
    pg.evaluate('window.__pubMode=null'); pg.evaluate('window.__co2.save()'); pg.wait_for_function('window.__pub>0', timeout=15000); pg.wait_for_timeout(2500)
    check('K3', len(ev(pg, 'window.__calls', [])) > n1, 'a save that worked still backs up in the background')
    c.close()

    # ---------------- S16: the host answers late ----------------
    print('== S16')
    c = ctx(extra='window.__artDelay=12000;'); pg = page(c, V0, wait=500)
    pg.wait_for_timeout(12500)
    pg.evaluate("()=>{const i=document.createElement('input');i.id='s16f';document.body.prepend(i);}")
    pg.click('#s16f'); pg.keyboard.type('x')
    pg.evaluate("()=>{window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].note='late';});window.__s16=window.__co2.pub('<!DOCTYPE html><html></html>');}")
    pg.wait_for_timeout(1200)
    check('S16', ev(pg, 'window.__pub') == 0, 'host answered after 12 s: the typing gate still holds an automatic save while in a field')
    pg.mouse.click(700, 5); pg.wait_for_timeout(1500)
    check('S16', ev(pg, 'window.__pub') == 1 and ev(pg, 'window.__sync.wrapped()'), 'it goes once the field is left, through the tab lock wrapper')
    c.close()
    c = ctx(extra='window.__artDelay=3500;'); A1 = page(c, V0, wait=500); A2 = page(c, V0, wait=500)
    A1.wait_for_timeout(4500)
    A1.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].amt=1616;})"); A2.wait_for_timeout(500)
    save(A1); A2.wait_for_timeout(800)
    check('S16', ev(A2, 'window.__sync.pristine()') == ev(A1, 'window.__sync.pristine()') and not ev(A2, 'window.__co.isDirty()'), 'host answered after 3.5 s: the other tab still follows the save (sync messages on)')
    OWN = save_file('s16-own.html', A1.evaluate('window.__html')); go(A1, OWN)
    check('S16', 'Someone else' not in ev(A1, "document.getElementById('sync-ban').innerText", ''), 'own save reloads without "Someone else saved"')
    c.close()

    # ---------------- S17: a clean copy is published ----------------
    print('== S17')
    EXT = r"""localStorage.setItem('ec-theme','dark');
document.addEventListener('readystatechange',()=>{},{once:true});
(function(){const add=()=>{if(!document.documentElement||!document.head){return setTimeout(add,0);}
  document.documentElement.style.colorScheme='dark';
  const x=document.createElement('grammarly-desktop-integration');x.setAttribute('data-grammarly-shadow-root','true');document.documentElement.appendChild(x);
  const s=document.createElement('script');s.src='chrome-extension://abcdefgh/inject.js';s.setAttribute('data-ext','1');document.head.appendChild(s);
  const st=document.createElement('style');st.setAttribute('data-ext','1');st.textContent='.ext-x{color:red}';document.head.appendChild(st);};
  new MutationObserver((m,o)=>{if(document.head){o.disconnect();add();}}).observe(document,{childList:true,subtree:true});})();"""
    c = ctx(extra=EXT, scheme='dark'); pg = page(c, V0)
    check('S17', ev(pg, "document.documentElement.getAttribute('data-theme')") == 'dark', 'this device shows dark mode')
    pg.evaluate("window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[0].note='S17';})"); h = save(pg)
    head = h[:h.index('<head>')]
    check('S17', 'data-theme="dark"' not in head and 'color-scheme' not in head, "the published page does not carry this device's colour mode", head[-120:])
    check('S17', 'grammarly-desktop-integration' not in h and 'chrome-extension://' not in h and '.ext-x' not in h, 'nothing an extension added is published')
    P = save_file('s17-pub.html', h)
    c2 = ctx(); q = page(c2, P)
    check('S17', ev(q, ITEMS + '[0].note') == 'S17' and ev(q, "document.documentElement.getAttribute('data-theme')") == 'light' and not q.errs, 'the published page loads and works on another device (light there)', q.errs)
    h2 = save(q) if ev(q, "window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[1].note='again';})", 0) is None else ''
    check('S17', h2[:h2.index("const TEMPLATE='")].count(TAG) == 1 and h2[:h2.index("const TEMPLATE='")].count('id="ec-pub"') == 1 and store_of(h2)['budgets'][0]['versions'][-1]['items'][1]['note'] == 'again', 'saving again from it works (one data block)')
    c.close(); c2.close()
    br.close()
print('fix_save: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
