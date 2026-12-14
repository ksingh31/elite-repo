"""Retest batch "rinv" (Dec 14 retest log, batch D: client invoices and email): R2 R19 R22 R23 R28 R30 R31 R37 R38.
usage: python3 tests/fix_rinv_test.py [app.html]
R2   2 and 3 people press Finish on different drafts at the same moment and every save goes through (the host keeps
     the last one): after the reload the invoice that is not in the team copy gets the next free number, keeps its
     issued history, and its owner is told; the merged team copy has every number once
R19  a restore point from before an invoice was numbered, then Save: client invoices and the counter stay
R22  "Send to the N not sent", then another "Who gets it?": people who already got it are not sent again
R23  "Send this email?" left open while the page reloads: no "may already have been sent" note afterwards
R28  evening in Alberta on Dec 31 (UTC is already Jan 1): the invoice is EC-<this year>, dated Dec 31; the date
     helpers used for saved / shown dates are local
R30  two editors open at the set time: the second one sees the first one's claim in the room and does not run it
R31  "0 bulk emails sent" wording, company sheet replaced says to save, a negative change shows "-$500"
R37  Mark as sent: "a@b.com, junk" is refused
R38  the Gmail tool answering isError counts as a failed send
Gmail is never called for real: the connector is a mock that records calls."""
import sys, os, json, re, subprocess, datetime as dt
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
OUT = os.path.join(paths.OUT, 'fix_rinv'); os.makedirs(OUT, exist_ok=True)
SEED0 = os.path.join(OUT, 'seed0.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEED0], check=True, capture_output=True)
TAG = '<script id="store" type="application/json">'
H = open(SEED0, encoding='utf-8').read(); X = H.index(TAG) + len(TAG); Y = H.index('</script>', X); S0 = json.loads(H[X:Y])
YR = S0['billing']['invoices'][0]['no'].split('-')[1]
N = lambda n: 'EC-%s-%04d' % (YR, n)
def write(name, st):
    p = os.path.join(OUT, name); open(p, 'w', encoding='utf-8').write(H[:X] + json.dumps(st, ensure_ascii=False).replace('<', '\\u003c') + H[Y:]); return p
def save_html(name, html):
    p = os.path.join(OUT, name); open(p, 'w', encoding='utf-8').write(html); return p
def clone(): return json.loads(json.dumps(S0))
def draft(i, cust, job, amt):
    return {'id': 'iv%d' % i, 'no': None, 'issuedAt': None, 'cust': cust, 'job': job, 'proj': None, 'date': dt.date.today().isoformat(), 'terms': 15, 'gst': True, 'gstRate': 0.05,
            'lines': [{'d': job, 'q': 1, 'p': amt, 'src': None}], 'notes': '', 'etransfer': None, 'chequeTo': None, 'issuedWith': None, 'payments': [], 'void': None,
            'replaces': None, 'replacedBy': None, 'hist': [{'t': 'created', 'at': '2026-01-05T16:00:00.000Z'}]}
INIT = open(os.path.join(T, 'mock_init.js')).read() + open(os.path.join(T, 'sc_auto.js')).read() + r'''
;(function(){const u=window.claude.use;window.__gmDelay=0;window.__toasts=[];window.__gmErr=0;
window.claude.use=n=>u(n).then(x=>{
  if(n!=='mcp')return x;
  return {callTool:async(s,t,i)=>{if(s!=='Gmail')return x.callTool(s,t,i);window.__calls.push([s,t,i]);
    if(t==='send_message'){window.__sending=(window.__sending||0)+1;await new Promise(r=>setTimeout(r,window.__gmDelay||0));
      if(window.__gmErr)return {isError:true,content:[{type:'text',text:'Gmail refused the message'}]};
      return {payload:{id:'m'+window.__calls.length,threadId:'th1'}};}
    if(t==='get_thread')return {payload:{id:i.threadId,messages:[]}};
    if(t==='search_threads')return {payload:{threads:[]}};
    return {payload:{id:'x'}};}};});
new MutationObserver(()=>{document.querySelectorAll('#toasts .toast span').forEach(e=>{if(!e.__seen){e.__seen=1;window.__toasts.push(e.textContent);}});}).observe(document,{childList:true,subtree:true});})();'''
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def section(s): print('== ' + s)
def run(i): return not os.environ.get('ONLY') or i in os.environ['ONLY'].split(',')
# a room shared by several browser contexts (the host's presence): each page's presence note is kept here and the
# others read it every 150 ms (peers() is synchronous in the host API)
ROOM = {}
ROOM_JS = r'''(()=>{const me=Math.random().toString(36).slice(2);window.__peers=[];const u=window.claude.use;
setInterval(async()=>{try{window.__peers=JSON.parse(await window.roomPeers(me));}catch(_){}},150);
window.claude.use=n=>n==='room'?Promise.resolve({presence:async p=>{await window.roomPres(me,JSON.stringify(p));},peers:()=>window.__peers,onPeers:()=>()=>{},
  emit:async()=>{},on:()=>()=>{},connected:()=>true}):u(n);})();'''
def room_pres(me, j): ROOM[me] = json.loads(j)
def room_peers(me):
    import time
    return json.dumps([{'kind': 'viewer', 'sameTab': False, 'presence': v, 'updatedAt': int(time.time() * 1000)} for k, v in ROOM.items() if k != me])
def page(br, url, w=1300, scheme='light', tz=None, pre=None, clock=None, wait=1200, room=False):
    kw = dict(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    if tz: kw['timezone_id'] = tz
    c = br.new_context(**kw)
    if room:
        c.expose_function('roomPres', room_pres); c.expose_function('roomPeers', room_peers)
    if pre: c.add_init_script(pre)
    c.add_init_script(INIT)
    if room: c.add_init_script(ROOM_JS)
    pg = c.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    if clock is not None: pg.clock.install(time=clock)
    pg.goto('file://' + url); pg.wait_for_timeout(wait); return pg
def ev(pg, js, arg=None, default=None):
    try: return pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)
    except Exception: return default
def inv(pg, i): return pg.evaluate("id=>JSON.parse(JSON.stringify(window.__co.store().billing.invoices.find(x=>x.id===id)||null))", i)
def nos(pg): return [v['no'] for v in pg.evaluate("window.__co.store().billing.invoices.filter(v=>v.no&&!v.void).map(v=>({no:v.no}))")]
def gsend(pg): return [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'send_message']
def open_inv(pg, i):
    pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(300)
    if pg.locator('[data-act="bil-back"]').count(): pg.locator('[data-act="bil-back"]').first.click(); pg.wait_for_timeout(300)
    pg.locator('[data-act="bil-open"][data-id="%s"]:visible' % i).first.click(); pg.wait_for_timeout(400)
def issue(pg, i):
    open_inv(pg, i)
    pg.locator('[data-act="bil-issue"]:visible').first.click(); pg.wait_for_timeout(300)
    return pg.locator('#bil-issue [data-act="bil-issuego"]').inner_text().replace('Finish as', '').strip()
def store_of(html): a = html.index(TAG) + len(TAG); return json.loads(html[a:html.index('</script>', a)])
def wait(pg, js, ms=15000):
    try: pg.wait_for_function(js, timeout=ms); return True
    except Exception: return False
def toasts(pg): return ev(pg, 'window.__toasts', default=[]) or []

with sync_playwright() as p:
    br = p.chromium.launch()

    # ================= R2 =================
    for npl, view in (((2, 'billing'), (3, 'billing'), (2, 'budget'), (3, 'budget')) if run('R2') else ()):
        section('R2 %d people press Finish at the same moment (after the reload they are on %s)' % (npl, view))
        s = clone(); s['billing']['invoices'] += [draft(8, 'c1', 'Porch light swap', 410), draft(9, 'c4', 'Closet shelving', 980)]
        V0 = write('r2-%d-%s-v0.html' % (npl, view), s)
        ids = ['iv7', 'iv8', 'iv9'][:npl]
        P = [page(br, V0 + '#billing') for _ in ids]
        shown = [issue(pg, i) for pg, i in zip(P, ids)]
        check('R2', all(x == N(7) for x in shown), 'each page offers %s (nobody has the others yet)' % N(7), shown)
        # every save takes a moment at the host, so all press Finish before any save is back; every save goes through
        for pg in P: pg.evaluate('window.__pubDelay=700')
        for pg in P: pg.locator('#bil-issue [data-act="bil-issuego"]').click()
        for pg in P: wait(pg, 'window.__pub>=1', 20000)
        for pg in P: pg.wait_for_timeout(600)
        told = [any('numbered and saved' in t for t in toasts(pg)) for pg in P]
        H_ = [pg.evaluate('window.__html') for pg in P]
        # the host keeps the last save; every other page is reloaded to it
        last = save_html('r2-%d-%s-last.html' % (npl, view), H_[-1])
        for pg in P[:-1]: pg.evaluate('window.__pubDelay=0'); pg.goto('file://' + last + '#' + view); pg.wait_for_timeout(2500)
        # the reloaded pages put their invoice back and save it (the yellow bar's Save for team / the next autosave)
        cur = last
        for k, pg in enumerate(P[:-1]):
            if k: pg.goto('file://' + cur + '#' + view); pg.wait_for_timeout(2500)
            mine = inv(pg, ids[k])
            check('R2', bool(mine and mine['no']), 'person %d: their invoice %s still has a number after the reload' % (k + 1, ids[k]), mine and mine['no'])
            check('R2', bool(mine and any(h.get('t') == 'issued' for h in mine['hist'])), 'person %d: the "Numbered as" history is kept' % (k + 1), mine and mine['hist'][-3:])
            L = nos(pg)
            check('R2', len(L) == len(set(L)), 'person %d: no number is used twice on the page' % (k + 1), L)
            msg = ' '.join(toasts(pg)) + ' ' + (ev(pg, "(()=>{const e=document.getElementById('sync-ban');return e&&!e.hidden?e.innerText:''})()", default='') or '')
            check('R2', bool(mine and mine['no'] != N(7) and ('your invoice is now ' + mine['no']) in msg), 'person %d is told their invoice is now %s' % (k + 1, mine and mine['no']), msg[-300:])
            n = pg.evaluate('window.__pub')
            pg.evaluate('window.__co2.save()'); wait(pg, 'window.__pub>%d' % n, 20000); pg.wait_for_timeout(800)
            cur = save_html('r2-%d-%s-after%d.html' % (npl, view, k), pg.evaluate('window.__html'))
        fin = [v['no'] for v in store_of(open(cur, encoding='utf-8').read())['billing']['invoices'] if v['no'] and not v.get('void')]
        want = [N(6)] + [N(7 + k) for k in range(npl)]
        check('R2', sorted(fin) == sorted(set(fin)) and all(w in fin for w in want), 'the team copy at the end: %s, each once' % ', '.join(want), fin)
        errs = sum((pg.errs for pg in P), [])
        check('R2', not errs, 'no page errors', errs)
        for pg in P: pg.context.close()

    if run('R2m'):
        section('R2 the merge itself treats one number on two invoices as a clash')
        pg = page(br, write('r2m.html', clone()) + '#budget')
        r = pg.evaluate('''n=>{const T=JSON.parse(JSON.stringify(window.__co.store())),M=JSON.parse(JSON.stringify(T));
          const a=T.billing.invoices.find(v=>v.id==='iv7');a.no=n;a.hist.push({t:'issued',at:new Date().toISOString(),no:n});T.billing.settings.counters[n.split('-')[1]]=7;
          const tb=M.billing;const ta=tb.invoices.find(v=>v.id==='iv7');ta.no=n;ta.hist.push({t:'issued',no:n});tb.settings.counters[n.split('-')[1]]=7;
          const o=JSON.parse(JSON.stringify(tb.invoices.find(v=>v.id==='iv6')));o.id='ivMine';o.no=n;o.hist=[{t:'issued',no:n}];o.payments=[];tb.invoices.push(o);
          const R=window.__sync.post(M,null,T,[]);const x=R.M.billing.invoices;
          return {a:x.find(v=>v.id==='iv7').no,b:x.find(v=>v.id==='ivMine').no,h:x.find(v=>v.id==='ivMine').hist.map(h=>h.t),c:R.M.billing.settings.counters,f:R.flags.map(f=>f.t)};}''', N(7))
        check('R2', r['a'] == N(7) and r['b'] == N(8), "the team copy's invoice keeps %s, mine gets %s" % (N(7), N(8)), r)
        check('R2', r['h'][-1:] == ['renumbered'] and r['c'].get(YR) == 8, 'history "Number changed", the counter moves on to 8', r)
        check('R2', any(N(8) in t and N(7) in t for t in r['f']), 'the merge note names both numbers', r['f'])
        pg.context.close()

    # ================= R19 =================
    if run('R19'):
        section('R19 a restore point from before an invoice was numbered')
        s = clone(); s['budgets'][0]['sheetId'] = 'TEST-SHEET-R19'; s['billing']['invoices'].append(draft(8, 'c1', 'Porch light swap', 410))
        pg = page(br, write('r19.html', s) + '#billing')
        sid = pg.evaluate("(()=>{const b=window.__co.store().budgets[0];return b.sheetId||''})()")
        # the restore point: this copy as it is now (iv7 still a draft, counter at 6)
        pg.evaluate('''sid=>{const j=JSON.stringify(window.__co.store());window.__books[sid]=window.__books[sid]||{tabs:[{sheetId:0,title:'Sheet1'}],data:[],log:[]};
          window.__books[sid].data.push(['2026-12-01 09:00','Save for team',1,j]);}''', sid)
        issue(pg, 'iv7'); pg.locator('#bil-issue [data-act="bil-issuego"]').click(); wait(pg, 'window.__pub>=1'); pg.wait_for_timeout(800)
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        check('R19', inv(pg, 'iv7')['no'] == N(7), 'iv7 numbered %s and saved' % N(7))
        pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(400)
        pg.evaluate("document.querySelector('[data-act=\"bk-open\"]').click()"); pg.wait_for_timeout(400)
        if sid: pg.select_option('#bkbud', index=0)
        wait(pg, "document.querySelectorAll('#bklist [data-act=\"bk-load\"]').length>0", 20000)
        pg.click('#bklist [data-act="bk-load"] >> nth=0'); pg.wait_for_timeout(300); pg.click('#qmok')
        wait(pg, "document.querySelector('#bkmodal').hidden", 20000); pg.wait_for_timeout(500)
        iv7 = inv(pg, 'iv7'); se = pg.evaluate("window.__co.store().billing.settings.counters")
        check('R19', iv7 and iv7['no'] == N(7) and any(h['t'] == 'issued' for h in iv7['hist']), 'after the restore iv7 is still %s with its history' % N(7), iv7 and iv7['no'])
        check('R19', +se.get(YR, 0) >= 7, 'the counter stays at 7 or more', se)
        check('R19', any('kept' in t and 'Client invoices' in t for t in toasts(pg)), 'the message says client invoices are kept', toasts(pg)[-2:])
        n = pg.evaluate('window.__pub'); pg.evaluate('window.__co2.save()'); wait(pg, 'window.__pub>%d' % n, 20000); pg.wait_for_timeout(800)
        st = store_of(pg.evaluate('window.__html'))
        check('R19', any(v['id'] == 'iv7' and v['no'] == N(7) for v in st['billing']['invoices']) and +st['billing']['settings']['counters'].get(YR, 0) >= 7, 'the team save after the restore keeps %s and the counter' % N(7))
        pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(300)
        check('R19', issue(pg, 'iv8') == N(8), 'the next invoice is offered %s' % N(8))
        check('R19', not pg.errs, 'no page errors', pg.errs)
        pg.context.close()

    # ================= R22 / R31 (bulk email) =================
    BT = open(os.path.join(T, 'bulk_test.py'), encoding='utf-8').read()
    BWRAP = re.search(r"WRAP = r'''(.*?)'''", BT, re.S).group(1); BSEED = re.search(r"SEED = r'''(.*?)'''", BT, re.S).group(1)
    ISERR = r'''(()=>{const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp'||!x)return x;
      return {callTool:async(s,t,i)=>{if(s==='Gmail'&&t==='send_message'&&window.__gmIsErr){window.__calls.push([s,t,i]);return {isError:true,content:[{type:'text',text:'Gmail refused the message'}]};}return x.callTool(s,t,i);}};});})();'''
    def bulk_page(w=1300, scheme='light', extra=None):
        c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme); pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.add_init_script("try{localStorage.setItem('ec-enq-mode','sales');localStorage.setItem('ec-enq-list','list')}catch(_){}")
        pg.add_init_script(open(os.path.join(T, 'mock_init.js')).read() + open(os.path.join(T, 'sc_auto.js')).read()); pg.add_init_script(BWRAP)
        if extra: pg.add_init_script(extra)
        pg.add_init_script("window.__toasts=[];new MutationObserver(()=>{document.querySelectorAll('#toasts .toast span').forEach(e=>{if(!e.__seen){e.__seen=1;window.__toasts.push(e.textContent);}});}).observe(document,{childList:true,subtree:true});")
        pg.goto('file://' + APP + '#enq'); pg.wait_for_timeout(900)
        pg.evaluate(BSEED + '(0)'); pg.evaluate('window.__bulk.setGap(40)'); pg.wait_for_timeout(200); return pg
    bsends = lambda pg: [c[2]['to'][0] for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'send_message']
    def bulk_run(pg, ids):
        for i in ids: pg.click('#bm-c-' + i)
        pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(200)
        pg.click('[data-act="bm-type"][data-v="custom"]'); pg.wait_for_timeout(100)
        pg.fill('#bm-sub', 'News from us'); pg.fill('#bm-body', 'Hi {first name}, some news.')
        pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(150); pg.click('#bm-go')
        wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 15000); pg.wait_for_timeout(300)
    if run('R22'):
        section('R22 bulk email: "Send to the N not sent", then another "Who gets it?"')
        pg = bulk_page(); pg.evaluate("window.__gfail['fail@example.com']=1")
        bulk_run(pg, ['A', 'B', 'H'])
        check('R22', sorted(bsends(pg)) == ['avery@example.com', 'blake@example.com', 'fail@example.com'], 'first run: A and B sent, H failed', bsends(pg))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        cid = pg.evaluate("window.__co.store().campaigns[0].id")
        # "Send to the 1 not sent…" (Campaigns), then "Who gets it?" changed to everyone again
        pg.evaluate("id=>{const b=document.createElement('button');b.dataset.act='bm-again';b.dataset.id=id;b.id='t-again';document.body.appendChild(b);b.click();b.remove();}", cid); pg.wait_for_timeout(300)
        pg.evaluate("(()=>{const C=window.__bulk.state().C;C.ids=['A','B','H'];})()")
        pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(200)
        lbl = pg.locator('#bm-go').inner_text().strip(); facts = pg.locator('.bm-facts').inner_text()
        check('R22', lbl == 'Send 1 email' and 'already got this email' in facts, 'the confirm says Send 1 email and that 2 people already got it', [lbl, facts[-200:]])
        n0 = len(bsends(pg)); pg.click('#bm-go'); wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 15000); pg.wait_for_timeout(300)
        got = bsends(pg)[n0:]
        check('R22', got == ['fail@example.com'], 'only the person not sent yet gets it', got)
        check('R22', bsends(pg).count('avery@example.com') == 1 and bsends(pg).count('blake@example.com') == 1, 'nobody gets it twice', bsends(pg))
        check('R22', not pg.errs, 'no page errors', pg.errs)
        pg.context.close()
    if run('R31'):
        section('R31 bulk email where nothing was sent')
        pg = bulk_page(); pg.evaluate("window.__gfail['fail@example.com']=1")
        bulk_run(pg, ['H'])
        t = [x for x in toasts(pg) if 'bulk' in x.lower()]
        check('R31', t and not t[-1].startswith('0 ') and 'No bulk emails were sent' in t[-1] and '1 failed' in t[-1], 'the message says nothing was sent and 1 failed', t[-1:])
        pg.context.close()

    # ================= R23 =================
    if run('R23'):
        section('R23 "Send this email?" left open while the page reloads')
        V = write('r23.html', clone())
        pg = page(br, V + '#billing', pre='window.__scOff=1')
        open_inv(pg, 'iv6'); pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(300)
        pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(400)
        asked = pg.evaluate("(()=>{const q=document.getElementById('qmodal');return !!q&&!q.hidden&&document.getElementById('qmt').textContent})()")
        check('R23', asked == 'Send this email?', '"Send this email?" is open', asked)
        check('R23', pg.evaluate('Object.keys(window.__gm.pends()).length') == 0, 'nothing is noted as sending while the question is open', pg.evaluate('window.__gm.pends()'))
        pg.goto('file://' + V + '#billing'); pg.wait_for_timeout(1500)   # a colleague saved: the host reloads
        open_inv(pg, 'iv6')
        check('R23', pg.locator('.bil-banner:has-text("may already have been sent")').count() == 0, 'no "may already have been sent" on the invoice')
        pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(400)
        check('R23', pg.locator('#bsn-hold').count() == 0 and pg.locator('#bil-send').count() == 1, 'Send opens the normal Send window (no "Did the earlier email go out?")')
        check('R23', len(gsend(pg)) == 0, 'nothing was sent')
        # answered: the note is written right before Gmail is called (C2 still works)
        pg.evaluate('window.__gmDelay=60000'); pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(300)
        pg.locator('#qmok').click(); wait(pg, 'window.__sending>=1', 5000); pg.wait_for_timeout(200)
        check('R23', pg.evaluate("!!window.__gm.pends()['iv6']"), 'after Send email the send is noted before Gmail answers')
        check('R23', not pg.errs, 'no page errors', pg.errs)
        pg.context.close()

    # ================= R28 =================
    if run('R28'):
        section('R28 Dec 31, 8 pm in Alberta (already Jan 1 in UTC)')
        s = clone(); yr = int(YR)
        # a numbered invoice dated Dec 1, due in 30 days = due Dec 31: due today, not overdue
        o = s['billing']['invoices'][0]; o['date'] = '%d-12-01' % yr; o['terms'] = 30; o['payments'] = []
        V = write('r28.html', s)
        pg = page(br, V + '#billing', tz='America/Edmonton', clock='%d-12-31T20:00:00-07:00' % yr)
        check('R28', pg.evaluate('new Date().toISOString().slice(0,10)') == '%d-01-01' % (yr + 1), 'the test clock: UTC is already Jan 1')
        shown = issue(pg, 'iv7')
        check('R28', shown == N(7), 'Finish offers %s (not EC-%d-0001)' % (N(7), yr + 1), shown)
        pg.locator('#bil-issue [data-act="bil-issuego"]').click(); wait(pg, 'window.__pub>=1'); pg.wait_for_timeout(600)
        check('R28', inv(pg, 'iv7')['no'] == N(7), 'numbered %s' % N(7), inv(pg, 'iv7')['no'])
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(200)
        if pg.locator('[data-act="bil-back"]').count(): pg.locator('[data-act="bil-back"]').first.click(); pg.wait_for_timeout(300)
        row = pg.locator('[data-act="bil-open"][data-id="%s"]:visible' % o['id']).first.inner_text()
        check('R28', 'Overdue' not in row, 'an invoice due Dec 31 is not overdue on the evening of Dec 31', row.replace('\n', ' ')[:200])
        pg.locator('[data-act="bil-new"]:visible').first.click(); pg.wait_for_timeout(500)
        d = pg.evaluate("(()=>{const e=document.querySelector('#v-billing input[type=date]');return e?e.value:''})()")
        check('R28', d == '%d-12-31' % yr, 'a new draft is dated Dec 31', d)
        check('R28', not pg.errs, 'no page errors', pg.errs)
        pg.context.close()

    # ================= R30 =================
    if run('R30'):
        for npl in (2, 3):
            section('R30 %d editors open at the set time' % npl)
            ROOM.clear()
            s = clone(); two = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
            s['billing'].setdefault('settings', {})['replyCheck'] = {'on': False, 'time': '00:00', 'tz': 'America/Edmonton'}
            s['salesSettings'] = {'formId': 'FORMX', 'formName': 'Website form', 'checkOn': False, 'lastSync': two, 'importedAt': two, 'lastCheck': two}
            V = write('r30-%d.html' % npl, s)
            cs = []
            for _ in range(npl):
                c = br.new_context(viewport={'width': 1300, 'height': 900}); c.expose_function('roomPres', room_pres); c.expose_function('roomPeers', room_peers)
                c.add_init_script(INIT); c.add_init_script(ROOM_JS); pg = c.new_page(); pg.errs = []; pg.on('pageerror', lambda e, pg=pg: pg.errs.append(str(e))); cs.append(pg)
            for pg in cs: pg.goto('file://' + V + '#home')
            cs[0].wait_for_timeout(9000)
            runs = [len([c for c in pg.evaluate('window.__calls') if c[0] not in ('Google Sheets', 'Google Drive')]) for pg in cs]
            marks = [ev(pg, "(window.__co.store().salesSettings||{}).morning||null") for pg in cs]
            ran = [k for k in range(npl) if runs[k] > 0 or marks[k]]
            check('R30', len(ran) == 1, 'the morning run starts on one page only (runs started: %d)' % len(ran), marks)
            errs = sum((pg.errs for pg in cs), [])
            check('R30', not errs, 'no page errors', errs)
            for pg in cs: pg.context.close()

    if run('R31'):
        section('R31 the company sheet is replaced: the message says to save')
        FB = open(os.path.join(T, 'fix_backups_test.py'), encoding='utf-8').read()
        SHEETS = open(os.path.join(T, 'mock_init.js')).read() + re.search(r'SHEETS = MOCK \+ r"{3}(.*?)"{3}', FB, re.S).group(1)
        c = br.new_context(viewport={'width': 1300, 'height': 900}); c.add_init_script(SHEETS); pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.goto('file://' + SEED0); pg.wait_for_timeout(1500)
        pg.evaluate("()=>{window.__co.store().coSheet='DEAD-CO-SHEET';window.__gone['DEAD-CO-SHEET']=1;}")
        pg.evaluate("document.querySelector('[data-act=\"bk-open\"]').click()"); pg.wait_for_timeout(300)
        pg.click('[data-act="bk-now"]')
        wait(pg, "!/^Backing up|^Loading/.test(document.querySelector('#bkmsg').textContent.trim())&&document.querySelector('#bkmsg').textContent.trim()!==''", 150000)
        msg = pg.inner_text('#bkmsg')
        check('R31', 'Company sheet backed up' in msg and 'Save for team' in msg and 'new one' in msg, 'the message says a new company sheet was made and to click Save for team', msg[-220:])
        pg.context.close()
        section('R31 a negative upgrade in See what changed')
        s = clone()
        pg = page(br, write('r31.html', s) + '#budget')
        pg.evaluate("()=>{const it=window.__co.store().budgets[0].versions.at(-1).items[0];it.ups=(it.ups||[]).concat([{id:'up-n2',name:'Second credit',amt:-500,yes:true,status:'Approved',by:'Buyer',note:''}]);window.__co2.persist();}")
        pg.evaluate("document.querySelector('[data-act=\"ch-open\"]').click()"); pg.wait_for_timeout(600)
        ch = ev(pg, "(()=>{const e=document.getElementById('chmodal');return e?e.innerText:''})()", default='') or ''
        line = [l for l in ch.split('\n') if 'Second credit' in l]
        check('R31', bool(line) and '-$500.00' in line[0] and '+-' not in line[0] and '+$-' not in line[0], 'See what changed: "new upgrade ... -$500.00"', line[:1] or ch[-200:])
        check('R31', not pg.errs, 'no page errors', pg.errs)
        pg.context.close()

    # ================= R37 =================
    if run('R37'):
        section('R37 Mark as sent: "a@b.com, junk"')
        pg = page(br, write('r37.html', clone()) + '#billing')
        def mark(to, cc=''):
            open_inv(pg, 'iv6'); pg.evaluate("document.querySelector('[data-act=\"is-mark\"]').click()"); pg.wait_for_timeout(400)
            pg.fill('#is-m-to', to); pg.fill('#is-m-cc', cc); pg.locator('[data-act="is-markgo"]').click(); pg.wait_for_timeout(400)
            err = pg.locator('#is-m-err').inner_text() if pg.locator('#is-m-err:visible').count() else ''
            if pg.locator('#is-mark').count(): pg.locator('#is-mark [data-act="bil-x"]').first.click(); pg.wait_for_timeout(200)
            if pg.locator('#dmodal:visible').count(): pg.locator('#dmodal button', has_text='Discard').first.click(); pg.wait_for_timeout(200)
            return err
        n0 = len(inv(pg, 'iv6')['hist'])
        err = mark('a@b.com, junk')
        check('R37', len(inv(pg, 'iv6')['hist']) == n0 and 'junk' in err, '"a@b.com, junk" is refused and the bad part is named', err)
        n0 = len(inv(pg, 'iv6')['hist'])
        err = mark('a@b.com', 'c@d.com; nope')
        check('R37', len(inv(pg, 'iv6')['hist']) == n0 and 'nope' in err, 'a bad CC is refused too', err)
        n0 = len(inv(pg, 'iv6')['hist'])
        mark('a@b.com, c@d.com')
        h = inv(pg, 'iv6')['hist']
        check('R37', len(h) == n0 + 1 and h[-1]['to'] == 'a@b.com, c@d.com', 'two good addresses are accepted', h[-1:])
        check('R37', not pg.errs, 'no page errors', pg.errs)
        pg.context.close()

    # ================= R38 =================
    if run('R38'):
        section('R38 Gmail answers isError')
        pg = page(br, write('r38.html', clone()) + '#billing')
        pg.evaluate('window.__gmErr=1')
        open_inv(pg, 'iv6'); n0 = len(inv(pg, 'iv6')['hist'])
        pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(300)
        pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(1500)
        h = inv(pg, 'iv6')['hist']
        msg = (ev(pg, "(()=>{const e=document.querySelector('#bil-send .gm-err');return e?e.textContent:''})()", default='') or '') + ' ' + ' '.join(toasts(pg))
        check('R38', len(gsend(pg)) == 1 and len(h) == n0, 'the invoice is not recorded as sent', h[-1:])
        check('R38', 'did not send' in msg and 'refused' in msg and 'sent from Gmail' not in msg, 'the Send window says Gmail did not send it (with the reason)', msg[-300:])
        check('R38', pg.evaluate('Object.keys(window.__gm.pends()).length') == 0, 'no "may have been sent" note is left')
        pg.context.close()
        section('R38 bulk email: Gmail answers isError')
        pg = bulk_page(extra=ISERR)
        pg.evaluate('window.__gmIsErr=1'); bulk_run(pg, ['A'])
        rs = {r['enqId']: r for r in pg.evaluate("window.__co.store().campaigns[0].recipients")}
        E = {e['id']: e for e in pg.evaluate("window.__co.store().enquiries")}
        check('R38', rs['A']['status'] == 'failed' and not any(m.get('kind') == 'bulk' for m in E['A']['emails']), 'the bulk run records it as failed, not sent', rs['A'])
        pg.context.close()

    # room claims: nobody is told a number someone else got at the same moment
    for npl in ((2, 3) if run('R2r') else ()):
        section('R2 %d people in the room press Finish at the same moment' % npl)
        ROOM.clear()
        s = clone(); s['billing']['invoices'] += [draft(8, 'c1', 'Porch light swap', 410), draft(9, 'c4', 'Closet shelving', 980)]
        V0 = write('r2room-%d.html' % npl, s)
        ids = ['iv7', 'iv8', 'iv9'][:npl]
        P = [page(br, V0 + '#billing', room=True) for _ in ids]
        for pg in P: pg.wait_for_timeout(300)
        shown = [issue(pg, i) for pg, i in zip(P, ids)]
        for pg in P: pg.evaluate('window.__pubDelay=700')
        todo = list(range(npl))
        for rnd in range(npl):
            for k in todo: P[k].locator('#bil-issue [data-act="bil-issuego"]').click()
            P[0].wait_for_timeout(2600)
            todo = [k for k in todo if not (inv(P[k], ids[k]) or {}).get('no')]
            if rnd == 0:
                again = [P[k].locator('#bil-issue').count() == 1 and 'right now' in P[k].locator('#bil-issue').inner_text() for k in todo]
                check('R2', len(todo) == npl - 1 and all(again), 'one Finish goes ahead, the other%s asked again with the next number' % ('s are' if npl > 2 else ' is'), [todo, again])
            if not todo: break
        for pg in P: wait(pg, "window.__pub>=1||(window.__toasts||[]).some(t=>/numbered/.test(t))", 30000)
        got = [(inv(pg, i) or {}).get('no') for pg, i in zip(P, ids)]
        check('R2', sorted(got) == [N(7 + k) for k in range(npl)], 'numbers given: %s, each once' % ', '.join(N(7 + k) for k in range(npl)), got)
        said = [re.findall(r'EC-\d{4}-\d{4}(?= numbered)', ' '.join(toasts(pg))) for pg in P]
        flat = sum(said, [])
        check('R2', len(flat) == len(set(flat)), 'nobody is told "numbered" with a number someone else was told', said)
        errs = sum((pg.errs for pg in P), [])
        check('R2', not errs, 'no page errors', errs)
        for pg in P: pg.context.close()

    # ================= phone / desktop, light / dark: the new notes =================
    if run('UI'):
        for W in (375, 390, 768, 1300):
            for sch in ('light', 'dark'):
                tag = '%d %s' % (W, sch); ROOM.clear()
                pg = page(br, write('ui.html', clone()) + '#billing', w=W, scheme=sch, room=True)
                shown = issue(pg, 'iv7')
                ROOM['peer'] = {'typing': False, 'claims': {'bilno': {'v': shown, 'at': 0, 'tab': '0', 'ttl': 9e15}}}; pg.wait_for_timeout(500)
                pg.locator('#bil-issue [data-act="bil-issuego"]').click(); pg.wait_for_timeout(700)
                ban = pg.locator('#bil-issue .bsn-ban')
                check('R2', ban.count() == 1 and ban.first.is_visible() and 'right now' in ban.first.inner_text(), 'the "someone else is finishing" note shows ' + tag)
                check('R2', pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no sideways scroll ' + tag)
                bb = pg.locator('#bil-issue [data-act="bil-issuego"]').bounding_box()
                check('R2', bb and bb['height'] >= 44 and N(8) in pg.locator('#bil-issue [data-act="bil-issuego"]').inner_text(), 'Finish as %s, tap height >= 44 %s' % (N(8), tag), bb)
                pg.screenshot(path=os.path.join(OUT, 'r2-reask-%d-%s.png' % (W, sch)))
                pg.goto('file://' + os.path.join(OUT, 'ui.html') + '#billing'); pg.wait_for_timeout(1200)
                open_inv(pg, 'iv6'); pg.evaluate("document.querySelector('[data-act=\"is-mark\"]').click()"); pg.wait_for_timeout(400)
                pg.fill('#is-m-to', 'a@b.com, junk'); pg.locator('[data-act="is-markgo"]').click(); pg.wait_for_timeout(300)
                check('R37', pg.locator('#is-m-err').is_visible() and pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Mark as sent: the error shows, no sideways scroll ' + tag)
                pg.screenshot(path=os.path.join(OUT, 'r37-%d-%s.png' % (W, sch)))
                check('UI', not pg.errs, 'no page errors ' + tag, pg.errs)
                pg.context.close()
        for W, sch in ((375, 'dark'), (1300, 'light')):
            pg = bulk_page(w=W, scheme=sch); pg.evaluate("window.__gfail['fail@example.com']=1")
            bulk_run(pg, ['A', 'H']); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
            cid = pg.evaluate("window.__co.store().campaigns[0].id")
            pg.evaluate("id=>{const b=document.createElement('button');b.dataset.act='bm-again';b.dataset.id=id;document.body.appendChild(b);b.click();b.remove();}", cid); pg.wait_for_timeout(300)
            pg.evaluate("(()=>{window.__bulk.state().C.ids=['A','H'];})()"); pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(200)
            check('R22', pg.locator('.bm-got').is_visible() and pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'bulk confirm: "already got this email" line, no sideways scroll %d %s' % (W, sch))
            pg.screenshot(path=os.path.join(OUT, 'r22-%d-%s.png' % (W, sch)))
            pg.context.close()

    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
