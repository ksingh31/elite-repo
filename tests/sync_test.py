"""sync: several people / several tabs at once.
usage: python3 tests/sync_test.py out/ALL-test.html
a  3-way merge rules (theirs wins on fields I didn't touch, mine kept on fields I changed, both -> mine + listed,
   items added on both sides kept, deleted-by-them-but-edited-by-me put back)
b  someone else saves while I have unsaved changes: the reload loads their copy and puts mine back on top,
   banner + list of places changed by both, nothing published on load, Save for team saves both
c  my save loses a conflict: the host reloads to the winner -> same merge + banner
d  my own save reloads the page: no "someone else" note, nothing set aside, edits made during the save kept
e  someone else saves and I had nothing unsaved: short note only
f  two tabs: an edit in one shows in the other (both ways), no ping-pong, Discard and Save for team follow,
   a tab being typed in redraws only after the field is left
g  banner at 375/390/768/1300 light + dark: no sideways scroll, 44 px buttons; no page errors"""
import sys, os, json, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import paths
# default: the repo app (sample store, or APP_HTML); screenshots and temp pages go to tests/out (or TEST_OUT)
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
SHOTS = os.path.join(paths.OUT, 'sync_shots'); os.makedirs(SHOTS, exist_ok=True)
TMP = os.path.join(paths.OUT, 'sync_tmp'); os.makedirs(TMP, exist_ok=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read() + r"""
;(function(){const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(!x||n!=='artifact')return x;const p=x.publish;
  return {publish:async h=>{if(window.__pubConflict){await new Promise(r=>setTimeout(r,30));throw {code:'conflict',message:'conflict'};}return p(h);}};});})();
"""
TAG = '<script id="store" type="application/json">'
H = open(APP, encoding='utf-8').read()
x = H.index(TAG) + len(TAG); y = H.index('</script>', x)
BASE = json.loads(H[x:y])
def write_html(path, st):
    open(path, 'w', encoding='utf-8').write(H[:x] + json.dumps(st).replace('<', '\\u003c') + H[y:])
def theirs(path, savedAt, fn):
    st = json.loads(json.dumps(BASE)); st['savedAt'] = savedAt; fn(st); write_html(path, st); return path
def items(st): return st['budgets'][0]['versions'][-1]['items']

ok = fail = 0
def check(c, msg):
    global ok, fail
    if c: ok += 1; print('ok  ', msg)
    else: fail += 1; print('FAIL', msg)

ITEMS = 'window.__co.store().budgets[0].versions.at(-1).items'
def it(pg, i): return pg.evaluate(f'{ITEMS}[{i}]')

def newpage(ctx, url=None):
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.goto(url or ('file://' + APP + '#budget')); pg.wait_for_timeout(700)
    return pg
def ctxnew(br, w=1300, scheme='light'):
    c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme); c.add_init_script(INIT); return c
def edit(pg, js):
    pg.evaluate('(()=>window.__sync.edit(s=>{const I=s.budgets[0].versions.at(-1).items;' + js + '}))()')
def ban(pg): return pg.evaluate('window.__sync.ban()')
def bantext(pg): return pg.evaluate("(()=>{const e=document.getElementById('sync-ban');return e&&!e.hidden?e.innerText:''})()")

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------- a: merge rules (pure) ----------
    c = ctxnew(br); pg = newpage(c)
    r = pg.evaluate(r"""(()=>{const S=window.__sync,cl=x=>JSON.parse(JSON.stringify(x));
      const base={a:1,b:1,c:1,list:[{id:'x',n:1},{id:'y',n:1},{id:'z',n:1}],tags:['p','q'],o:{k:1}};
      const mine=cl(base);mine.a=2;mine.c=5;mine.list[0].n=9;mine.list.push({id:'m',n:1});mine.tags.push('r');mine.list[2].n=7;mine.o.k=3;
      const their=cl(base);their.b=3;their.c=6;their.list.push({id:'t',n:1});their.tags.push('s');their.list=their.list.filter(e=>e.id!=='z');delete their.o;
      const ops=S.diff(base,mine),M=cl(their),res=S.apply(M,ops,'merge',mine);
      return {M,conf:res.conf.length,lost:res.lost.length,nops:ops.length};})()""")
    M = r['M']
    check(M['a'] == 2 and M['b'] == 3, 'merge: my field kept, their untouched field taken')
    check(M['c'] == 5 and r['conf'] >= 1, 'merge: field changed by both -> mine kept and listed')
    ids = [e['id'] for e in M['list']]
    check('m' in ids and 't' in ids and next(e for e in M['list'] if e['id'] == 'x')['n'] == 9, 'merge: items added on both sides kept, my edit in a list item kept')
    check('z' in ids and next(e for e in M['list'] if e['id'] == 'z')['n'] == 7, 'merge: item they deleted but I edited is put back (listed)')
    check(sorted(M['tags']) == ['p', 'q', 'r', 's'], 'merge: plain lists keep both additions')
    check(M.get('o', {}).get('k') == 3, 'merge: object they removed but I edited is put back')
    check(pg.evaluate('window.__sync.wrapped()'), 'publish wrapper installed')
    c.close()

    # ---------- b: someone else saves while I have unsaved changes ----------
    c = ctxnew(br); pg = newpage(c)
    i0, i1, i2 = it(pg, 0), it(pg, 1), it(pg, 2)
    edit(pg, 'I[0].amt=111111;I[2].amt=333333;I[2].note="mine";')
    rec = pg.evaluate('window.__sync.rec()')
    check(rec and rec['base'] == BASE['savedAt'] and len(rec['ops']) >= 3, 'draft kept as a list of changes against the team save (%d)' % (len(rec['ops']) if rec else -1))
    T1 = theirs(os.path.join(TMP, 'theirs1.html'), '2026-11-27T10:00:00.000Z',
                lambda st: (items(st)[1].update(amt=222222), items(st)[2].update(amt=444444), st['projects'][0].update(name=st['projects'][0]['name'] + ' (theirs)')))
    pg.goto('file://' + T1 + '#budget'); pg.wait_for_timeout(1200)
    a, b2, cc = it(pg, 0), it(pg, 1), it(pg, 2)
    check(a['amt'] == 111111, 'b: my change kept after their save (%s)' % a['amt'])
    check(b2['amt'] == 222222, 'b: their change on a line I did not touch loaded (%s)' % b2['amt'])
    check(cc['amt'] == 333333 and cc['note'] == 'mine', 'b: line changed by both keeps mine')
    check(pg.evaluate('window.__co.store().projects[0].name').endswith('(theirs)'), 'b: their project rename loaded')
    check(pg.evaluate('window.__co.store().savedAt') == '2026-11-27T10:00:00.000Z' and '2026-11-27T10:00:00' in pg.evaluate('window.__sync.pristine()'), 'b: their save is now the team copy (baseline)')
    check(pg.evaluate('window.__co.isDirty()'), 'b: my changes are unsaved changes')
    t = bantext(pg)
    check('Someone else saved changes' in t and 'kept yours' in t and 'Press Save for team' in t, 'b: banner says what happened')
    bn = ban(pg)
    check(bn and bn['kind'] == 'merged' and len(bn['conf']) == 1 and 'amount' in bn['conf'][0]['t'], 'b: the place changed by both is listed: %s' % (bn and bn['conf']))
    check(pg.evaluate("localStorage.getItem('ec-calc5-stale')") is None and pg.evaluate("document.getElementById('nbar').innerText").find('weren') < 0, 'b: draft not set aside as "not loaded"')
    nbt = pg.evaluate("document.getElementById('nbar').innerText")
    check('unsaved change' in nbt, 'b: unsaved bar shows my changes: ' + nbt[:60].replace('\n', ' '))
    pg.wait_for_timeout(1500)
    check(pg.evaluate('window.__pub') == 0, 'b: nothing published on load')
    pg.screenshot(path=os.path.join(SHOTS, 'merged-1300.png'))
    pg.locator('#sync-ban [data-act="save"]').click(); pg.wait_for_timeout(1500)
    check(pg.evaluate('window.__pub') >= 1, 'b: Save for team in the banner publishes')
    pub = pg.evaluate('window.__html'); px = pub.index(TAG) + len(TAG); P = json.loads(pub[px:pub.index('</script>', px)])
    check(items(P)[0]['amt'] == 111111 and items(P)[1]['amt'] == 222222 and P['projects'][0]['name'].endswith('(theirs)'), 'b: the saved copy holds their changes and mine')
    check(not pg.evaluate('window.__co.isDirty()') and bantext(pg) == '', 'b: after saving: clean, banner gone')
    check(not pg.errs, 'b: no page errors %s' % pg.errs[:2])
    c.close()

    # ---------- c: my save loses a conflict ----------
    c = ctxnew(br); pg = newpage(c)
    edit(pg, 'I[3].amt=12345;')
    pg.evaluate('window.__pubConflict=true')
    pg.locator('[data-act="save"]:visible').first.click(); pg.wait_for_timeout(900)
    T2 = theirs(os.path.join(TMP, 'theirs2.html'), '2026-11-27T11:00:00.000Z', lambda st: items(st)[4].update(amt=55555))
    pg.goto('file://' + T2 + '#budget')
    pg.wait_for_timeout(1200)
    check(it(pg, 3)['amt'] == 12345 and it(pg, 4)['amt'] == 55555, 'c: after losing a conflict: winner loaded, my change put back (%s, %s)' % (it(pg, 3)['amt'], it(pg, 4)['amt']))
    check('Someone else saved changes' in bantext(pg) and pg.evaluate('window.__co.isDirty()'), 'c: banner shown, my change is unsaved (Save again)')
    check(pg.evaluate('window.__pub') == 0, 'c: nothing published on load')
    c.close()

    # ---------- d: my own save reloads the page ----------
    c = ctxnew(br); pg = newpage(c)
    edit(pg, 'I[5].amt=777;')
    pg.evaluate('window.__pubDelay=1200')
    pg.locator('[data-act="save"]:visible').first.click(); pg.wait_for_timeout(300)
    edit(pg, 'I[6].note="typed during the save";')
    pg.wait_for_timeout(1800)
    pub = pg.evaluate('window.__html'); OWN = os.path.join(TMP, 'own.html'); open(OWN, 'w', encoding='utf-8').write(pub)
    pg.goto('file://' + OWN + '#budget'); pg.wait_for_timeout(1200)
    check(it(pg, 5)['amt'] == 777, 'd: own save loaded')
    check(it(pg, 6).get('note') == 'typed during the save', 'd: change typed during the save kept after the reload (%r)' % it(pg, 6).get('note'))
    check(bantext(pg) == '', 'd: no "someone else" note after my own save')
    # the change is either put back from this tab's list (with a note) or, since the S7 fix, still in the device copy
    # on top of the new save (loaded as a normal draft: the yellow bar shows it as unsaved)
    tt = pg.locator('#toasts .toast span').all_inner_texts(); bt = pg.evaluate("(()=>{const n=document.getElementById('nbar');return n&&!n.hidden?n.innerText:''})()")
    check(any('put back' in t for t in tt) or (pg.evaluate('window.__sync.boot().draftLoaded') and 'unsaved change' in bt), 'd: the user is told the change is not saved yet (note or yellow bar)')
    check(pg.evaluate("localStorage.getItem('ec-calc5-stale')") is None, 'd: nothing set aside')
    c.close()

    # ---------- e: someone else saves, nothing unsaved here ----------
    c = ctxnew(br); pg = newpage(c)
    T3 = theirs(os.path.join(TMP, 'theirs3.html'), '2026-11-27T12:00:00.000Z', lambda st: items(st)[7].update(amt=99))
    pg.goto('file://' + T3 + '#budget'); pg.wait_for_timeout(1000)
    bn = ban(pg)
    check(bn and bn['kind'] == 'info' and 'latest version' in bantext(pg) and not pg.evaluate('window.__co.isDirty()'), 'e: short note, nothing unsaved')
    pg.locator('#sync-ban [data-act="sync-x"]').click()
    check(bantext(pg) == '', 'e: Close hides the note')
    c.close()

    # ---------- f: two tabs ----------
    c = ctxnew(br); A = newpage(c); B = newpage(c)
    edit(A, 'I[0].amt=1010;'); A.wait_for_timeout(500)
    check(it(B, 0)['amt'] == 1010 and B.evaluate('window.__co.isDirty()'), 'f: edit in tab 1 shows in tab 2 (unsaved there too)')
    check('Unsaved' in B.evaluate("document.getElementById('savestate').innerText"), 'f: tab 2 header says Unsaved changes')
    edit(B, 'I[1].amt=2020;'); B.wait_for_timeout(500)
    check(it(A, 1)['amt'] == 2020 and it(A, 0)['amt'] == 1010, 'f: edit in tab 2 shows in tab 1, tab 1 keeps its own')
    s1 = (A.evaluate('window.__sync.stats()'), B.evaluate('window.__sync.stats()')); A.wait_for_timeout(1200)
    s2 = (A.evaluate('window.__sync.stats()'), B.evaluate('window.__sync.stats()'))
    check(s1 == s2 and s1[0]['sent'] <= 3 and s1[1]['sent'] <= 3, 'f: no ping-pong (messages A %d / B %d, stable)' % (s1[0]['sent'], s1[1]['sent']))
    # quick crossing edits
    A.evaluate('window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[2].amt=3030;})'); B.evaluate('window.__sync.edit(s=>{s.budgets[0].versions.at(-1).items[3].amt=4040;})')
    A.wait_for_timeout(600)
    check(it(A, 2)['amt'] == 3030 and it(A, 3)['amt'] == 4040 and it(B, 2)['amt'] == 3030 and it(B, 3)['amt'] == 4040, 'f: crossing edits end up the same in both tabs')
    d = json.loads(A.evaluate("localStorage.getItem('ec-calc5')"))['data']
    check(items(d)[2]['amt'] == 3030 and items(d)[3]['amt'] == 4040, 'f: the device draft holds both tabs\' edits')
    # typing in tab 2: redraw waits
    B.evaluate("(()=>{const i=document.createElement('input');i.id='sytest';document.body.appendChild(i);i.focus();})()")
    edit(A, 'I[4].amt=5050;'); A.wait_for_timeout(400)
    check(it(B, 4)['amt'] == 5050 and B.evaluate('window.__sync.stats().need'), 'f: tab being typed in gets the data, redraw waits')
    B.evaluate("document.getElementById('sytest').blur()"); B.wait_for_timeout(200)
    check(not B.evaluate('window.__sync.stats().need'), 'f: redraw done once the field is left')
    # discard in tab 1
    A.evaluate('window.__sync.discard()'); A.wait_for_timeout(500)
    check(not B.evaluate('window.__co.isDirty()') and it(B, 0)['amt'] == i0['amt'], 'f: Discard in tab 1 discards in tab 2')
    # save in tab 1
    edit(B, 'I[0].amt=6060;'); B.wait_for_timeout(400)
    A.locator('[data-act="save"]:visible').first.click(); A.wait_for_timeout(1500)
    check(A.evaluate('window.__pub') == 1 and B.evaluate('window.__pub') == 0, 'f: saved once, from tab 1')
    check(not B.evaluate('window.__co.isDirty()') and B.evaluate('window.__sync.pristine()') == A.evaluate('window.__sync.pristine()'), 'f: tab 2 follows the team save (same baseline, no unsaved changes)')
    check(not A.errs and not B.errs, 'f: no page errors %s %s' % (A.errs[:1], B.errs[:1]))
    c.close()

    # ---------- g: layout ----------
    for w in (375, 390, 768, 1300):
        for sc in ('light', 'dark'):
            c = ctxnew(br, w, sc); pg = newpage(c)
            edit(pg, 'I[2].amt=333333;')
            pg.goto('file://' + T1 + '#budget'); pg.wait_for_timeout(1000)
            pg.evaluate("document.querySelector('#sync-ban details')&&(document.querySelector('#sync-ban details').open=true)")
            m = pg.evaluate("""(()=>{const e=document.getElementById('sync-ban');const bs=[...e.querySelectorAll('button,summary')].map(b=>b.getBoundingClientRect());
              return {vis:!e.hidden&&e.offsetHeight>0,sx:document.documentElement.scrollWidth-innerWidth,minh:Math.min(...bs.map(r=>r.height)),
                out:bs.filter(r=>r.right>innerWidth+1).length}})()""")
            check(m['vis'] and m['sx'] <= 0 and m['minh'] >= 44 and m['out'] == 0, 'g: %d %s banner fits, buttons %dpx, sideways %d' % (w, sc, m['minh'], m['sx']))
            pg.screenshot(path=os.path.join(SHOTS, 'ban-%d-%s.png' % (w, sc)), clip={'x': 0, 'y': 0, 'width': w, 'height': 560})
            check(not pg.errs, 'g: no page errors')
            c.close()
    br.close()
print('\n%d ok, %d failed' % (ok, fail))
sys.exit(1 if fail else 0)
