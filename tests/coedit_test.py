"""Several people at once (module coedit, with sync). usage: python3 tests/coedit_test.py [app.html]
2. Two devices: A has unsaved budget changes, B saves a billing / enquiry change. A is reloaded to B's version
   (as the host does) and A's unsaved changes are still there, together with B's, with no "weren't loaded" bar.
3. Saves wait while someone else is typing (room presence) and go once they pause.
4. An automatic save waits while this person is still in a text field and goes when they click outside it."""
import sys, os, re, json
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = open(os.path.join(T, 'mock_init.js')).read()
TMP = os.path.join(paths.OUT, 'scratch/coedit'); os.makedirs(TMP, exist_ok=True)
F = 0
def check(c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + msg + (('  ' + str(extra)) if not c and extra != '' else ''))
    if not c: F += 1

# a fake room: peers come from window.__peers (set by the test)
ROOM = r'''(()=>{const u=window.claude.use;window.__peers=[];window.__pres=[];
window.claude.use=n=>n==='room'?Promise.resolve({presence:async p=>{window.__pres.push(p);},peers:()=>window.__peers,onPeers:()=>()=>{},
  emit:async()=>{},on:()=>()=>{},connected:()=>true}):u(n);})();'''

with sync_playwright() as p:
    b = p.chromium.launch()
    html0 = open(APP, encoding='utf-8').read()
    def ctx_page(path, room=False):
        c = b.new_context(viewport={'width': 1300, 'height': 900}); c.add_init_script(INIT)
        if room: c.add_init_script(ROOM)
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.goto('file://' + path + '#budget'); pg.wait_for_timeout(700)
        return c, pg

    v0 = os.path.join(TMP, 'v0.html'); open(v0, 'w').write(html0)
    # ---------- 2. two devices ----------
    cA, A = ctx_page(v0); cB, B = ctx_page(v0)
    S = "window.__co.store()"
    # A: unsaved budget change (rename the first line, change its amount)
    a = A.evaluate("""()=>{const s=window.__co.store(),b=s.budgets[0],v=b.versions[b.versions.length-1],it=v.items[0];it.name='A renamed this';it.amt=(+it.amt||0)+111;window.__co2.persist();
      return {bud:b.id,item:it.id,amt:it.amt};}""")
    A.wait_for_timeout(300)
    check(A.evaluate('window.__co2.dirty()'), 'A has unsaved changes')
    # B: changes something else and saves for the team (a different line)
    B.evaluate("""()=>{const s=window.__co.store(),b=s.budgets[0],v=b.versions[b.versions.length-1],it=v.items[1];it.note='B note';window.__co2.persist();}""")
    B.evaluate("window.__co2.save()"); B.wait_for_function('window.__pub>0', timeout=15000)
    v1 = os.path.join(TMP, 'v1.html'); open(v1, 'w').write(B.evaluate('window.__html'))
    A.goto('file://' + v1 + '#budget'); A.wait_for_timeout(900)   # the host reloads A to B's version
    got = A.evaluate("""x=>{const s=window.__co.store(),b=s.budgets.find(q=>q.id===x.bud),v=b.versions[b.versions.length-1];return {n:v.items[0].name,amt:v.items[0].amt,note:v.items[1].note}}""", a)
    check(got['n'] == 'A renamed this' and got['amt'] == a['amt'], 'A reloaded: its unsaved change is still there', got)
    check(got['note'] == 'B note', 'A reloaded: B\'s saved change is there too', got)
    check(A.evaluate('window.__co2.dirty()') and A.evaluate("!localStorage.getItem('ec-calc5-stale')"), 'A: still unsaved (yellow bar), no "weren\'t loaded" copy left')
    nb = A.evaluate("document.getElementById('nbar').innerText")
    check('unsaved change' in nb and 'weren' not in nb, 'A: the bar shows the unsaved changes, not "weren\'t loaded"', nb)
    # A saves: B's note is not lost
    A.evaluate("window.__co2.save()"); A.wait_for_function('window.__pub>0', timeout=15000)
    v2 = json.loads(re.search(r'<script id="store" type="application/json">([\s\S]*?)</script>', A.evaluate('window.__html')).group(1))
    bb = next(q for q in v2['budgets'] if q['id'] == a['bud']); vv = bb['versions'][-1]
    check(vv['items'][0]['name'] == 'A renamed this' and vv['items'][1].get('note') == 'B note', 'A saves: both changes in the team copy')
    check(not A.errs and not B.errs, 'no page errors (two devices)', A.errs + B.errs)
    cA.close(); cB.close()

    # ---------- 3. someone else typing: save waits ----------
    c, pg = ctx_page(v0, room=True)
    pg.wait_for_timeout(300)
    pg.evaluate("()=>{window.__peers=[{peer:'me',sameTab:true,isMe:true,kind:'viewer',presence:{},updatedAt:Date.now()},{peer:'k2',sameTab:false,isMe:false,kind:'viewer',presence:{typing:true},updatedAt:Date.now()}];}")
    pg.mouse.click(5, 5)   # this page has been used
    pg.evaluate("()=>{const v=window.__co.store().budgets[0].versions.at(-1);v.items[0].note='wait';window.__co2.persist();window.__co2.save();}")
    pg.wait_for_timeout(2500)
    check(pg.evaluate('window.__pub') == 0, 'save waits while someone else is typing')
    check('typing' in pg.evaluate("(document.getElementById('status')||document.body).innerText"), 'a note says someone else is typing')
    pg.evaluate("()=>{window.__peers=[window.__peers[0],{...window.__peers[1],presence:{typing:false},updatedAt:Date.now()}];}")
    pg.wait_for_function('window.__pub>0', timeout=5000)
    check(pg.evaluate('window.__pub') == 1, 'save goes once they pause')
    # stale typing (no update for > 12 s) does not block
    check(pg.evaluate("()=>{window.__peers=[window.__peers[0],{...window.__peers[1],presence:{typing:true},updatedAt:Date.now()-20000}];return window.__co2.busy()}") is False, 'an old "typing" (over 12 s) does not hold saves')
    check(any(x.get('typing') is False for x in pg.evaluate('window.__pres')), 'this page tells the room it is not typing')
    pg.evaluate("()=>{const i=document.createElement('input');i.id='cot';document.body.prepend(i);}")
    pg.click('#cot'); pg.keyboard.type('ab'); pg.wait_for_timeout(200)
    check(any(x.get('typing') is True for x in pg.evaluate('window.__pres')), 'typing here is announced to the room')
    c.close()

    # ---------- 4. my own field: automatic save waits until I click outside ----------
    c, pg = ctx_page(v0)
    pg.evaluate("()=>{const i=document.createElement('input');i.id='cofld';document.body.prepend(i);}")
    pg.click('#cofld'); pg.keyboard.type('x')
    pg.evaluate("()=>{const v=window.__co.store().budgets[0].versions.at(-1);v.items[0].note='mine';window.__co2.persist();window.__pr=window.__co2.pub('<!DOCTYPE html><html></html>');}")
    pg.wait_for_timeout(1500)
    check(pg.evaluate('window.__pub') == 0, 'still in a field: the save waits')
    pg.mouse.click(600, 5); pg.wait_for_timeout(1500)
    check(pg.evaluate('window.__pub') == 1, 'clicked outside the field: the save goes')
    check(not pg.errs, 'no page errors', pg.errs)
    c.close()
    b.close()
print('coedit: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
