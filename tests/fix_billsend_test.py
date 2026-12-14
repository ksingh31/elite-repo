"""Bug-fix batch "billsend": client invoice numbers and email sending records (bug log C1 C2 C3 C5 C9 C10 C14 C15).
usage: python3 tests/fix_billsend_test.py [app.html]
C1   2 and 3 people number different drafts from the same copy: the save of the later ones loses (conflict), the host
     reloads them to the newer team copy, and their invoice gets the next free number (no number used twice);
     two invoices that already share a number are flagged in the list and on the invoice, and Send waits;
     the number is worked out again right before numbering (the question is asked again if it changed)
C2   the page reloads while Gmail is sending (invoice, invoice just numbered, enquiry): a note says it may have gone,
     Send waits until the user has looked in Gmail Sent; "It's in Sent" records it, "not in Sent" lets them send
C3   Esc / x while it says Sending: the window stays, the record is written for the right invoice, no page error
C5   reminder after the client's email was corrected goes to the new address, with a note
C9   evening in Alberta (browser time zone America/Edmonton): Mark as sent defaults to today, history shows today
C10  a mistyped address stops the Gmail send and is named
C14  another device's failed morning check (Gmail sign-in expired) does not skip the day here
C15  staff note / Mark handled: no "Not saved for the team yet" when the change saves by itself
Gmail is never called for real: the connector is a mock that records calls."""
import sys, os, json, re, subprocess, datetime as dt
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
OUT = os.path.join(paths.OUT, 'fix_billsend'); os.makedirs(OUT, exist_ok=True)
SEED0 = os.path.join(OUT, 'seed0.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEED0], check=True, capture_output=True)
TAG = '<script id="store" type="application/json">'
H = open(SEED0, encoding='utf-8').read(); X = H.index(TAG) + len(TAG); Y = H.index('</script>', X); S0 = json.loads(H[X:Y])
YR = S0['billing']['invoices'][0]['no'].split('-')[1]
N = lambda n: 'EC-%s-%04d' % (YR, n)
def write(name, st):
    p = os.path.join(OUT, name); open(p, 'w', encoding='utf-8').write(H[:X] + json.dumps(st, ensure_ascii=False).replace('<', '\\u003c') + H[Y:]); return p
def clone(): return json.loads(json.dumps(S0))
def draft(i, cust, job, amt):
    return {'id': 'iv%d' % i, 'no': None, 'issuedAt': None, 'cust': cust, 'job': job, 'proj': None, 'date': dt.date.today().isoformat(), 'terms': 15, 'gst': True, 'gstRate': 0.05,
            'lines': [{'d': job, 'q': 1, 'p': amt, 'src': None}], 'notes': '', 'etransfer': None, 'chequeTo': None, 'issuedWith': None, 'payments': [], 'void': None,
            'replaces': None, 'replacedBy': None, 'hist': [{'t': 'created', 'at': '2026-01-05T16:00:00.000Z'}]}
INIT = open(os.path.join(T, 'mock_init.js')).read() + open(os.path.join(T, 'sc_auto.js')).read() + r'''
;(function(){const u=window.claude.use;window.__gmDelay=0;window.__toasts=[];
window.claude.use=n=>u(n).then(x=>{
  if(n==='artifact'&&x){const p=x.publish;return {publish:async h=>{if(window.__pubConflict){await new Promise(r=>setTimeout(r,30));throw {code:'conflict',message:'conflict'};}return p(h);}};}
  if(n!=='mcp')return x;
  return {callTool:async(s,t,i)=>{if(s!=='Gmail')return x.callTool(s,t,i);window.__calls.push([s,t,i]);
    if(t==='send_message'){window.__sending=(window.__sending||0)+1;await new Promise(r=>setTimeout(r,window.__gmDelay||0));return {payload:{id:'m'+window.__calls.length,threadId:'th1'}};}
    if(t==='get_thread')return {payload:{id:i.threadId,messages:[]}};
    if(t==='search_threads')return {payload:{threads:[]}};
    return {payload:{id:'x'}};}};});
new MutationObserver(()=>{document.querySelectorAll('#toasts .toast span').forEach(e=>{if(!e.__seen){e.__seen=1;window.__toasts.push(e.textContent);}});}).observe(document,{childList:true,subtree:true});})();'''
F = 0
def check(c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def section(s): print('--- ' + s)
def page(br, url, w=1300, scheme='light', tz=None, pre=None, clock=None):
    kw = dict(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    if tz: kw['timezone_id'] = tz
    c = br.new_context(**kw)
    if pre: c.add_init_script(pre)
    c.add_init_script(INIT)
    pg = c.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    if clock is not None: pg.clock.set_fixed_time(clock)
    pg.goto('file://' + url); pg.wait_for_timeout(1200); return pg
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
def bbox(loc): return loc.first.bounding_box() if loc.count() else None
def store_of(html): a = html.index(TAG) + len(TAG); return json.loads(html[a:html.index('</script>', a)])
def wait(pg, js, ms=15000):
    try: pg.wait_for_function(js, timeout=ms); return True
    except Exception: return False

with sync_playwright() as p:
    br = p.chromium.launch()

    # ================= C1 =================
    section('C1 two and three people number different drafts')
    s = clone(); s['billing']['invoices'] += [draft(8, 'c1', 'Porch light swap', 410), draft(9, 'c4', 'Closet shelving', 980)]
    V0 = write('c1-v0.html', s)
    A = page(br, V0 + '#billing'); B = page(br, V0 + '#billing'); C = page(br, V0 + '#billing')
    shownA = issue(A, 'iv7'); A.locator('#bil-issue [data-act="bil-issuego"]').click()
    wait(A, "window.__pub>=1&&(window.__html||'').includes('%s')" % N(7)); A.wait_for_timeout(800)
    check(shownA == N(7) and inv(A, 'iv7')['no'] == N(7), 'A numbers iv7 as %s and saves' % N(7), shownA)
    V1 = os.path.join(OUT, 'c1-v1.html'); open(V1, 'w', encoding='utf-8').write(A.evaluate('window.__html'))
    # B never reloaded: it still sees 0007 as next; its save loses (someone saved first) and the host reloads it to A's copy
    B.evaluate('window.__pubConflict=true'); shownB = issue(B, 'iv8'); B.locator('#bil-issue [data-act="bil-issuego"]').click(); B.wait_for_timeout(1500)
    check(shownB == N(7), 'B (old copy) is offered %s' % N(7), shownB)
    B.goto('file://' + V1 + '#billing'); B.wait_for_timeout(2500)
    b8 = inv(B, 'iv8'); L = nos(B)
    check(b8 and b8['no'] == N(8) and inv(B, 'iv7')['no'] == N(7), "B after the reload: A's iv7 keeps %s, B's iv8 gets %s" % (N(7), N(8)), (b8 or {}).get('no'))
    check(len(L) == len(set(L)), 'B: no number is used twice', L)
    check(b8 and any(h.get('t') == 'renumbered' and h.get('from') == N(7) for h in b8['hist']), 'B: the history says the number changed', b8 and b8['hist'][-2:])
    check(any(N(8) in t and 'already used' in t for t in B.evaluate('window.__toasts')), 'B: a message says why', B.evaluate('window.__toasts')[-3:])
    wait(B, "window.__pub>=1&&(window.__html||'').includes('%s')" % N(8), 20000); B.wait_for_timeout(500)
    pub = B.evaluate("window.__html||''")
    pb = [v['no'] for v in store_of(pub)['billing']['invoices'] if v['no']] if TAG in pub else []
    check(N(8) in pb and len(pb) == len(set(pb)), "B's own save: %s and %s, each once" % (N(7), N(8)), pb)
    V2 = os.path.join(OUT, 'c1-v2.html'); open(V2, 'w', encoding='utf-8').write(pub if TAG in pub else open(V1).read())
    # a third person, also on the first copy
    C.evaluate('window.__pubConflict=true'); shownC = issue(C, 'iv9'); C.locator('#bil-issue [data-act="bil-issuego"]').click(); C.wait_for_timeout(1500)
    C.goto('file://' + V2 + '#billing'); C.wait_for_timeout(2500)
    L = nos(C)
    check(inv(C, 'iv9')['no'] == N(9) and len(L) == len(set(L)), 'third person: iv9 gets %s, numbers unique' % N(9), L)
    check(not (A.errs or B.errs or C.errs), 'no page errors (three people)', A.errs + B.errs + C.errs)
    for x in (A, B, C): x.context.close()

    section('C1 two invoices that already share a number')
    s = clone(); d = draft(8, 'c1', 'Porch light swap', 410); d.update({'no': N(6), 'issuedAt': '2026-01-06T16:00:00.000Z', 'etransfer': 'pay@elitecraft.example', 'chequeTo': 'EliteCraft Homes Ltd.',
        'issuedWith': {'company': s['billing']['settings']['company'], 'customer': s['billing']['customers'][0]}}); d['hist'].append({'t': 'issued', 'at': d['issuedAt'], 'no': N(6)})
    s['billing']['invoices'].append(d); VD = write('c1-dup.html', s)
    for W, sch in ((1300, 'light'), (390, 'dark')):
        pg = page(br, VD + '#billing', w=W, scheme=sch); tag = '%d %s' % (W, sch)
        check(pg.locator('.bsn-pill:visible').count() == 2, 'list: both invoices flagged "Same number twice" ' + tag)
        check(pg.locator('.bsn-ban:visible').count() == 1 and N(6) in pg.locator('.bsn-ban:visible').first.inner_text(), 'list: a note names the number ' + tag)
        check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no sideways scroll ' + tag)
        pg.screenshot(path=os.path.join(OUT, 'dup-list-%d-%s.png' % (W, sch)), full_page=True)
        open_inv(pg, 'iv8')
        check(pg.locator('.bsn-ban:visible').count() == 1 and 'Fix a mistake' in pg.locator('.bsn-ban:visible').inner_text(), 'invoice: the note says how to fix it ' + tag)
        check(inv(pg, 'iv8')['no'] == N(6) and inv(pg, 'iv6')['no'] == N(6), 'both were saved for the team: nothing renumbered on its own ' + tag)
        pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(400)
        check(pg.locator('#bsn-dup').is_visible() and pg.locator('#bil-send').count() == 0, 'Send waits: "Give it its own number first" ' + tag)
        bb = bbox(pg.locator('#bsn-dup [data-act="bsn-fix"]'))
        check(bb and bb['height'] >= 44, 'Fix a mistake button tap height ' + tag)
        pg.screenshot(path=os.path.join(OUT, 'dup-send-%d-%s.png' % (W, sch)))
        if W == 1300 and pg.locator('#bsn-dup [data-act="bsn-fix"]').count():
            pg.locator('#bsn-dup [data-act="bsn-fix"]').click(); pg.wait_for_timeout(400)
            check(pg.locator('#bil-void').is_visible(), 'Fix a mistake opens the usual void-and-copy window')
        check(not pg.errs, 'no page errors ' + tag, pg.errs)
        pg.context.close()

    section('C1 the number is worked out again right before numbering')
    pg = page(br, write('c1-ask.html', clone()) + '#billing')
    shown = issue(pg, 'iv7')
    # a teammate's invoice reaches this page while the question is open (as a save from another tab does)
    pg.evaluate("""n=>{const B=window.__co.store().billing,o=JSON.parse(JSON.stringify(B.invoices.find(v=>v.id==='iv6')));o.id='ivT';o.no=n;o.hist=[];o.issuedAt=new Date().toISOString();B.invoices.push(o);B.settings.counters[n.split('-')[1]]=7;}""", N(7))
    pg.locator('#bil-issue [data-act="bil-issuego"]').click(); pg.wait_for_timeout(800)
    asked = pg.locator('#bil-issue').count() == 1 and N(8) in pg.locator('#bil-issue').inner_text()
    check(shown == N(7) and asked and inv(pg, 'iv7')['no'] is None, 'the question comes back with %s (not numbered silently)' % N(8), inv(pg, 'iv7')['no'])
    if asked:
        pg.locator('#bil-issue [data-act="bil-issuego"]').click(); wait(pg, "window.__pub>=1"); pg.wait_for_timeout(500)
        check(inv(pg, 'iv7')['no'] == N(8), 'then it is numbered %s' % N(8))
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C2 =================
    section('C2 the page reloads while Gmail is sending')
    V = write('c2.html', clone())
    pg = page(br, V + '#billing')
    open_inv(pg, 'iv6'); pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(300)
    pg.evaluate('window.__gmDelay=60000'); subj = pg.locator('#bil-s-subj').input_value()
    pg.locator('[data-act="bil-sndgo"]').click(); wait(pg, 'window.__sending>=1', 5000); pg.wait_for_timeout(200)
    pg.goto('file://' + V + '#billing'); pg.wait_for_timeout(1500)   # the host reloads (a teammate saved)
    open_inv(pg, 'iv6')
    check(pg.locator('.bsn-pend:visible').count() == 1, 'after the reload the invoice says the email may already have gone')
    pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(400)
    held = pg.locator('#bsn-hold').is_visible() and pg.locator('#bil-send').count() == 0
    check(held, 'Send waits: "Did the earlier email go out?" instead of a ready Send window')
    check(held and subj in pg.locator('#bsn-hold').inner_text() and 'Sent' in pg.locator('#bsn-hold').inner_text(), 'it shows what was being sent and points to Gmail Sent')
    pg.screenshot(path=os.path.join(OUT, 'c2-hold-1300.png'))
    check(len(gsend(pg)) == 0, 'nothing sent again')
    if held:
        pg.locator('#bsn-hold [data-act="bsn-yes"]').click(); pg.wait_for_timeout(500)
        h = inv(pg, 'iv6')['hist'][-1]
        check(h['t'] == 'sent' and h.get('how') == 'gmail' and h.get('subject') == subj and h.get('checked'), "It's in Sent: recorded in the history", h)
        check(pg.locator('.bsn-pend').count() == 0 and not pg.evaluate("window.__bsn.pend('iv6')"), 'the note is gone')
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    section('C2 number a draft and click Send now straight away; the save reloads the page')
    for W, sch in ((1300, 'light'), (375, 'dark')):
        tag = '%d %s' % (W, sch)
        pg = page(br, V + '#billing', w=W, scheme=sch)
        issue(pg, 'iv7'); pg.locator('#bil-issue [data-act="bil-issuego"]').click()
        wait(pg, "window.__pub>=1&&!!document.querySelector('#bil-send [data-act=\"bil-sndgo\"]')"); pg.wait_for_timeout(400)
        v1 = os.path.join(OUT, 'c2-v1-%d.html' % W); open(v1, 'w', encoding='utf-8').write(pg.evaluate('window.__html'))
        pg.evaluate('window.__gmDelay=60000'); pg.locator('[data-act="bil-sndgo"]').click(); wait(pg, 'window.__sending>=1', 5000); pg.wait_for_timeout(200)
        pg.goto('file://' + v1 + '#billing'); pg.wait_for_timeout(2500)
        held = pg.locator('#bsn-hold').is_visible()
        check(held and pg.locator('#bil-send').count() == 0, 'after the reload: the question, not a ready Send window ' + tag)
        check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no sideways scroll ' + tag)
        for b in pg.locator('#bsn-hold .bil-mf button').all():
            bb = b.bounding_box(); check(bb and bb['height'] >= 44, 'button tap height %s %s' % (b.inner_text()[:20], tag))
        pg.screenshot(path=os.path.join(OUT, 'c2-reopen-%d-%s.png' % (W, sch)))
        if held and W == 1300:
            pg.locator('#bsn-hold [data-act="bsn-no"]').click(); pg.wait_for_timeout(400)
            check(pg.locator('#bil-send [data-act="bil-sndgo"]').is_visible(), '"not in Sent: send it" gives the Send window back')
            pg.evaluate('window.__gmDelay=0'); pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(800)
            sends = [h for h in inv(pg, 'iv7')['hist'] if h['t'] in ('sent', 'resent')]
            check(len(sends) == 1 and len(gsend(pg)) == 1, 'sent once and recorded once', sends)
        check(not pg.errs, 'no page errors ' + tag, pg.errs)
        pg.context.close()

    section('C2 enquiry email')
    s = clone(); now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    s['salesSettings'] = {'formId': '', 'checkOn': False, 'followUpDays': [3, 7], 'lastSync': now, 'fields': []}
    s['enquiries'] = [{'id': 'tDrew', 'source': 'manual', 'responseId': '', 'createdAt': now, 'name': 'Drew Example', 'email': 'drew@example.com', 'phone': '', 'address': '',
                       'projectType': 'Custom home', 'budget': '', 'timeline': '', 'message': 'Hello', 'raw': None, 'status': 'new', 'owner': '', 'nextFollowUp': '', 'lostReason': '',
                       'convertedProjectId': '', 'emails': [], 'notes': [], 'replies': []}]
    VE = write('c2-enq.html', s); PRE = "try{localStorage.setItem('ec-enq-mode','sales');}catch(_){}"
    pg = page(br, VE + '#enq', pre=PRE)
    def open_enq(pg):
        pg.locator('#v-enq [data-act="enq-open"][data-id="tDrew"]').first.click(); pg.wait_for_timeout(300)
        pg.locator('.enq-dacts [data-act="enq-send"]').first.click(); pg.wait_for_timeout(300)
    open_enq(pg); pg.evaluate('window.__gmDelay=60000'); pg.locator('[data-act="enq-mgo"]').click(); wait(pg, 'window.__sending>=1', 5000); pg.wait_for_timeout(200)
    pg.goto('file://' + VE + '#enq'); pg.wait_for_timeout(1500)
    open_enq(pg)
    held = pg.locator('#bsn-ehold').is_visible() and pg.locator('#enq-m-to').count() == 0
    check(held, 'enquiry: after the reload the email window asks first')
    pg.screenshot(path=os.path.join(OUT, 'c2-enq-1300.png'))
    if held:
        pg.locator('#bsn-ehold [data-act="bsn-eyes"]').click(); pg.wait_for_timeout(400)
        e = pg.evaluate("window.__co.store().enquiries.find(x=>x.id==='tDrew')")
        check(len(e['emails']) == 1 and e['emails'][0]['how'] == 'gmail' and len(gsend(pg)) == 0, "enquiry: It's in Sent records it, nothing sent again")
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C3 =================
    section('C3 closing the Send window while it says Sending')
    pg = page(br, V + '#billing')
    open_inv(pg, 'iv6'); pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(300)
    subj = pg.locator('#bil-s-subj').input_value(); n0 = len(inv(pg, 'iv6')['hist'])
    pg.evaluate('window.__gmDelay=1500'); pg.locator('[data-act="bil-sndgo"]').click(); wait(pg, 'window.__sending>=1', 5000)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    try: pg.locator('#bil-send .bil-mx').click(timeout=1000)
    except Exception: pass
    pg.wait_for_timeout(150)
    check(pg.locator('#bil-send').count() == 1 and pg.locator('#comodal').is_visible(), 'Esc and x do not close it while sending')
    pg.wait_for_timeout(2200)
    h = inv(pg, 'iv6')['hist']
    check(len(h) == n0 + 1 and h[-1]['t'] == 'sent' and h[-1]['subject'] == subj, 'when Gmail answers the send is recorded on this invoice', h[-1])
    check(not pg.locator('#comodal').is_visible(), 'then the window closes')
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C5 =================
    section('C5 reminder after the client email was corrected')
    pg = page(br, V + '#billing')
    pg.evaluate("()=>{window.__co.store().billing.customers.find(c=>c.id==='c2').email='tom.new@example.com';window.__co2.persist();}"); pg.wait_for_timeout(300)
    open_inv(pg, 'iv2'); pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(400)
    to = pg.locator('#bil-s-to').input_value()
    check(to == 'tom.new@example.com', 'To is the client\'s current email', to)
    pv = pg.locator('#bil-send .is-prev').inner_text() if pg.locator('#bil-send .is-prev').count() else ''
    check('tom.brandt@example.com' in pv and 'now tom.new@example.com' in pv, 'a note says the last send went to the old address', pv)
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C9 =================
    section('C9 evening in Alberta')
    # 03:30 UTC tomorrow = the evening of today in Alberta (UTC-6 or UTC-7, whatever the browser's time zone data says)
    tom = dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=1)
    clock = dt.datetime(tom.year, tom.month, tom.day, 3, 30, tzinfo=dt.timezone.utc)
    pg = page(br, V + '#billing', tz='America/Edmonton', clock=clock)
    loc = pg.evaluate("(()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')+' '+d.getHours()})()")
    day, hour = loc.split(' ')
    check(int(hour) >= 17 and day < pg.evaluate('new Date().toISOString().slice(0,10)'), 'browser: evening in Alberta, UTC already tomorrow (%s)' % loc)
    open_inv(pg, 'iv6'); pg.locator('[data-act="bil-more"]:visible').first.click(); pg.wait_for_timeout(200)
    pg.locator('[data-act="is-mark"]:visible').first.click(); pg.wait_for_timeout(300)
    dv, mx = pg.locator('#is-m-date').input_value(), pg.locator('#is-m-date').get_attribute('max')
    check(dv == day and mx == day, 'Mark as sent: date and latest date are today in Alberta (%s)' % day, (dv, mx))
    pg.locator('[data-act="is-markgo"]').click(); pg.wait_for_timeout(500)
    fmt = pg.evaluate("d=>new Date(d+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})", day)
    li = pg.locator('li:has-text("Marked as sent by hand") .bil-when').first.inner_text() if pg.locator('li:has-text("Marked as sent by hand")').count() else ''
    check(li == fmt, 'history shows today (%s)' % fmt, li)
    # an evening Gmail send also shows today
    pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(300); pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(800)
    w = pg.locator('.bil-hist li .bil-when, li .bil-when').first.inner_text() if pg.locator('li .bil-when').count() else ''
    check(w == fmt, 'evening Gmail send: history shows today', w)
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C10 =================
    section('C10 a mistyped address')
    pg = page(br, V + '#billing')
    open_inv(pg, 'iv6'); pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(300)
    pg.locator('#bil-s-to').fill('owner@example.com, office@example'); pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(500)
    err = pg.locator('#bil-send .gm-err').inner_text() if pg.locator('#bil-send .gm-err').count() else ''
    check(len(gsend(pg)) == 0, 'nothing sent', [c[2].get('to') for c in gsend(pg)])
    check('office@example' in err and pg.locator('#bil-send').is_visible(), 'the window stays and names the address that is not valid', err)
    if pg.locator('#bil-s-to').count():
        pg.locator('#bil-s-to').fill('owner@example.com, office@example.com'); pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(600)
    g = gsend(pg)
    check(len(g) == 1 and g[0][2]['to'] == ['owner@example.com', 'office@example.com'] and inv(pg, 'iv6')['hist'][-1]['to'] == 'owner@example.com, office@example.com', 'fixed: sent to both, both in the history')
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C14 =================
    section('C14 another device\'s failed morning check')
    tomE = dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=1)
    run_at = dt.datetime(tomE.year, tomE.month, tomE.day, 17, 0, tzinfo=dt.timezone.utc)  # 10 or 11 AM in Alberta
    def c14_seed():
        s = clone(); I = {i['id']: i for i in s['billing']['invoices']}
        for e in [e for e in I['iv2']['hist'] if e['t'] in ('sent', 'reminder')]: e['how'] = 'gmail'; e['gmThread'] = 'thA'
        s['billing']['settings']['replyCheck'] = {'on': True, 'time': '08:00', 'tz': 'America/Edmonton'}
        early = (run_at - dt.timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        s['salesSettings'] = {'formId': '', 'checkOn': False, 'lastSync': early, 'lastCheck': early}
        s['billing']['replyRuns'] = [{'at': early, 'how': 'auto', 'ok': False, 'noConn': True, 'threads': 0, 'newMsgs': 0, 'invoices': 0, 'err': 'Gmail needed sign-in again; nothing read.'}]
        return s
    VM = write('c14.html', c14_seed())
    CLK = r'''(()=>{const RD=Date;let T0=%d,R0=RD.now();const now=()=>T0+(RD.now()-R0);
      class FD extends RD{constructor(...a){if(a.length===0)super(now());else super(...a);}static now(){return now();}}window.Date=FD;})();''' % int(run_at.timestamp() * 1000)
    # the marker of the other device's failed run (lastRun = today in Alberta)
    pg0 = page(br, VM + '#home', tz='America/Edmonton', pre=CLK)
    day_e = pg0.evaluate("new Intl.DateTimeFormat('en-CA',{timeZone:'America/Edmonton',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date())"); pg0.context.close()
    s = c14_seed(); early = s['billing']['replyRuns'][0]['at']
    s['salesSettings']['morning'] = {'lastRun': day_e, 'by': 'dev-other', 'at': early, 'state': 'done', 'doneAt': early, 'newEnq': 0, 'enqReplies': 0, 'invReplies': 0,
                                     'errs': ['Gmail is not connected here, so client invoice replies were not read.']}
    VM = write('c14.html', s)
    pg = page(br, VM + '#home', tz='America/Edmonton', pre=CLK); pg.wait_for_timeout(5000)
    th = [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'get_thread']
    check(len(th) >= 1, 'this device still reads the client replies today', [c[1] for c in pg.evaluate('window.__calls') if c[0] == 'Gmail'])
    mk = pg.evaluate('window.__mn.mark()') or {}
    check(mk.get('state') == 'done' and mk.get('by') != 'dev-other' and not mk.get('errs'), 'the day is marked done by the run that worked', mk)
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()
    pg = page(br, VM + '#home', tz='America/Edmonton', pre=CLK + "try{localStorage.setItem('ec-mn-dev','dev-other');localStorage.setItem('ec-mn-fail','%s');}catch(_){}" % day_e); pg.wait_for_timeout(5000)
    th = [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'get_thread']
    check(len(th) == 0, 'the device whose check failed does not try again every 10 minutes')
    pg.context.close()

    # ================= C15 =================
    section('C15 staff note and Mark handled')
    s = clone(); I = {i['id']: i for i in s['billing']['invoices']}; I['iv2']['replyState'] = {'flag': 'need', 'flagBy': 'check'}
    VN = write('c15.html', s)
    pg = page(br, VN + '#billing')
    open_inv(pg, 'iv2')
    pg.locator('#ir-note').fill('Called Tom.'); pg.locator('[data-act="irep-notesave"]').click(); pg.wait_for_timeout(500)
    pg.locator('#ir-conv [data-act="irep-handled"]').click(); pg.wait_for_timeout(500)
    ts = [t for t in pg.evaluate('window.__toasts') if 'Note saved' in t or 'marked handled' in t]
    check(len(ts) == 2 and not any('Not saved for the team' in t for t in ts), 'no "Not saved for the team yet" (they save by themselves)', ts)
    wait(pg, "(window.__html||'').includes('Called Tom.')", 8000)
    check('Called Tom.' in (pg.evaluate("window.__html||''")), 'and the note really was saved for the team')
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()
    br.close()
print('fix_billsend: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
