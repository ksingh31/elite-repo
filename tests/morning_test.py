"""morning: the daily morning run (mods/morning.js) with mocked Typeform (Zapier) and Gmail, and a fake clock.
usage: python3 tests/morning_test.py out/ALL-test.html
a  before 8:00 (Edmonton): nothing runs; the page stays open past 8:00 -> the 10-minute tick runs it
b  first open after 8:00 on Office Home: sync, enquiry check, invoice check run once each, in order; marker saved (publish);
   toast + Home line "Morning check done 8:0x AM · 2 new enquiries · 2 replies"; irep's own auto check does not run again
c  second open the same day (from the saved page): nothing runs
d  next day: runs again
e  off switches: Daily inbox check off -> no invoice threads read; Check for replies off -> no enquiry thread read
f  nothing to do (both off, no form): no run, no marker, no publish
g  errors: Gmail fails -> clear line, new enquiries kept, marker saved; Typeform fails -> invoice replies still read
h  Sales view open after 8:00: one sync only (enqAuto defers), never sends
i  Home line at 375/390/768/1300, light + dark: no sideways scroll"""
import sys, os, subprocess, json, datetime as dt
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED0 = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-mnseed0.html')); SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-mnseed.html')); PUBF = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-mnpub.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED0], check=True, capture_output=True)
TAG = '<script id="store" type="application/json">'
h0 = open(SEED0, encoding='utf-8').read(); x = h0.index(TAG) + len(TAG); y = h0.index('</script>', x); S0 = json.loads(h0[x:y])
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/morning'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
TZ = ZoneInfo('America/Edmonton')
DAY = (dt.datetime.now(TZ) + dt.timedelta(days=1)).date()  # "today" in the test: tomorrow, Edmonton
def _browser_offset_ms(day):
    # Edmonton's UTC offset as the browser sees it. Alberta moved to permanent UTC-6 in Nov 2026 (tzdata 2026c); a machine's
    # Python and Chromium can carry different time-zone data, so the test takes the offset from the browser that runs the app.
    noon = int(dt.datetime(day.year, day.month, day.day, 12, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        o = pg.evaluate("""ms=>{const f=new Intl.DateTimeFormat('en-US',{timeZone:'America/Edmonton',hourCycle:'h23',year:'numeric',month:'numeric',day:'numeric',hour:'numeric',minute:'numeric'});
          const q={};f.formatToParts(new Date(ms)).forEach(x=>q[x.type]=x.value);return Date.UTC(+q.year,+q.month-1,+q.day,+q.hour,+q.minute)-ms;}""", noon)
        b.close()
    return o
OFF = _browser_offset_ms(DAY)
def at(day, hh, mm): return int(dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=dt.timezone.utc).timestamp() * 1000) - OFF
ISO = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
RFC = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')
T730, T805 = at(DAY, 7, 30), at(DAY, 8, 5)

def seed(inv_on=True, check_on=True, form=True):
    s = json.loads(json.dumps(S0))
    I = {i['id']: i for i in s['billing']['invoices']}
    for iid, th in (('iv2', 'thA'), ('iv3', 'thB')):
        for k, e in enumerate([e for e in I[iid]['hist'] if e['t'] in ('sent', 'reminder')]):
            e['how'] = 'gmail'; e['gmThread'] = th; e['gmId'] = '%s-out%d' % (th, k)
    s['billing'].setdefault('settings', {})['replyCheck'] = {'on': inv_on, 'time': '08:00', 'tz': 'America/Edmonton'}
    two = ISO(T730 - 2 * 864e5)
    s['salesSettings'] = {'formId': 'FORMX' if form else '', 'formName': 'Website form' if form else '', 'checkOn': check_on, 'lastSync': two, 'importedAt': two, 'lastCheck': two}
    s['enquiries'] = [{'id': 'enqA', 'source': 'manual', 'responseId': '', 'createdAt': ISO(T730 - 5 * 864e5), 'name': 'Pat Example', 'email': 'pat@example.com',
                       'phone': '', 'address': '', 'projectType': 'New Build', 'budget': '', 'timeline': '', 'message': '', 'raw': None, 'status': 'contacted', 'owner': '',
                       'nextFollowUp': DAY.isoformat(), 'lostReason': '', 'convertedProjectId': '',
                       'emails': [{'id': 'em1', 'at': ISO(T730 - 3 * 864e5), 'subject': 'Your enquiry', 'gmId': 'thE-out0', 'gmThread': 'thE', 'to': 'pat@example.com'}],
                       'notes': [], 'replies': []}]
    return s
def write(path, s):
    open(path, 'w', encoding='utf-8').write(h0[:x] + json.dumps(s, ensure_ascii=False).replace('<', '\\u003c') + h0[y:])
write(SEED, seed())

THR = {
 'thA': [{'id': 'thA-out0', 'sender': 'EliteCraft <billing@elitecraft.example>', 'labelIds': ['SENT'], 'date': RFC(T730 - 20 * 864e5), 'plaintextBody': 'Invoice attached'},
         {'id': 'thA-c1', 'sender': 'Tom Brandt <tom.brandt@example.com>', 'labelIds': ['INBOX'], 'date': RFC(T730 - 864e5), 'plaintextBody': 'Could you send a breakdown?'}],
 'thB': [{'id': 'thB-out0', 'sender': 'EliteCraft <billing@elitecraft.example>', 'labelIds': ['SENT'], 'date': RFC(T730 - 20 * 864e5), 'plaintextBody': 'Invoice attached'}],
 'thE': [{'id': 'thE-out0', 'sender': 'sales@example.com', 'labelIds': ['SENT'], 'date': RFC(T730 - 3 * 864e5), 'plaintextBody': 'Thanks for your enquiry'},
         {'id': 'thE-c1', 'sender': 'Pat Example <pat@example.com>', 'labelIds': ['INBOX'], 'date': RFC(T730 - 864e5), 'subject': 'Re: Your enquiry', 'plaintextBody': 'Yes, Tuesday works.'}],
}
RESP = [{'id': 'resp-%d' % i, 'submitted_at': ISO(T730 - (i + 1) * 36e5)[:19] + 'Z', 'form_id': 'FORMX',
         'all_responses': '### Please share your name.\n\nNew Buyer %d\n\n\n### What is your email address?\n\nbuyer%d@example.com' % (i, i),
         'field_Fq06': 'New Buyer %d' % i, 'field_Fq07': 'buyer%d@example.com' % i} for i in range(2)]
CLOCK = r'''(()=>{const RD=Date;let T0=%d,R0=RD.now();const now=()=>T0+(RD.now()-R0);
class FD extends RD{constructor(...a){if(a.length===0)super(now());else super(...a);}static now(){return now();}}
window.Date=FD;window.__setNow=ms=>{T0=ms;R0=RD.now();};})();'''
WRAP = r'''(()=>{window.__thr=%s;window.__resp=%s;window.__seq=[];window.__toasts=[];
const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;
return {callTool:async(s,t,i)=>{
 if(s==='Zapier'){window.__calls.push([s,t,i]);if(t==='execute_zapier_read_action'&&!(i.params||{}).until)window.__seq.push('sync');if(window.__zapFail)throw {code:'tool_error',message:'Typeform timed out'};
   if(t==='execute_zapier_read_action'){const P=i.params||{};const L=window.__resp.filter(r=>(!P.until||r.submitted_at<=P.until)&&(!P.since||r.submitted_at>=P.since));return {payload:{results:[{responses:L}]}};}
   return {payload:{}};}
 if(s==='Gmail'){window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:'tool_error',message:'Gmail timed out'};
   if(t==='get_thread'){window.__seq.push(i.threadId==='thE'?'check':'inv');return {payload:{id:i.threadId,messages:window.__thr[i.threadId]||[]}};}
   if(t==='search_threads')return {payload:{threads:[]}};return {payload:{id:'x'}};}
 return x.callTool(s,t,i);}};});
new MutationObserver(()=>{document.querySelectorAll('#toasts .toast span').forEach(e=>{if(!e.__seen){e.__seen=1;window.__toasts.push(e.textContent);}});}).observe(document,{childList:true,subtree:true});})();''' % (json.dumps(THR), json.dumps(RESP))
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def calls(pg, srv=None): return [c for c in pg.evaluate('window.__calls') if c[0] in ('Zapier', 'Gmail') and (srv is None or c[0] == srv)]
def sends(pg): return [c for c in calls(pg) if c[1] in ('send_message', 'create_draft')]
def page(br, url, now, w=1300, scheme='light', pre=''):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []; pg.cons = []; pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('console', lambda m: pg.cons.append(m.type + ': ' + m.text[:300]) if m.type in ('error', 'warning') else None)
    pg.add_init_script(CLOCK % now); pg.add_init_script(INIT); pg.add_init_script(WRAP)
    if pre: pg.add_init_script(pre)
    pg.goto('file://' + url); return pg
def settle(pg, ms=4500):
    pg.wait_for_timeout(ms)
    for _ in range(40):
        if not pg.evaluate('window.__mn.busy()'): break
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(1200)  # autosaves
def wait_js(pg, js, ms=30000):
    # CI machines are slower: poll for the state instead of trusting a fixed sleep
    try: pg.wait_for_function(js, timeout=ms)
    except Exception: pass
def store(pg): return pg.evaluate('window.__co.store()')
def save_pub(pg):
    open(PUBF, 'w', encoding='utf-8').write(pg.evaluate('window.__html'))
def pubmark(pg):
    h = pg.evaluate("window.__html||''")
    if TAG not in h: return None
    a = h.index(TAG) + len(TAG); return (json.loads(h[a:h.index('</script>', a)]).get('salesSettings') or {}).get('morning')

with sync_playwright() as p:
    br = p.chromium.launch()
    # ======== a: before 8:00 nothing; staying open past 8:00 runs it
    pg = page(br, SEED + '#home', T730); settle(pg)
    check(pg.evaluate('new Date().getTime()') - T730 < 60000, 'fake clock works (7:30 Edmonton)')
    check(calls(pg) == [] and pg.evaluate('window.__mn.mark()') is None, 'before 8:00: no Typeform or Gmail call, no marker: %s' % [c[1] for c in calls(pg)])
    check(pg.evaluate('window.__mn.due()') is False and pg.locator('#mn-line').count() == 0, 'before 8:00: not due, no Home line')
    pg.evaluate('window.__setNow(%d)' % (T805 - 120000)); pg.evaluate('window.__mn.tick()'); wait_js(pg, "(window.__seq||[]).length>=4&&!window.__mn.busy()"); settle(pg, 500)
    if pg.evaluate('window.__seq') != ['sync', 'check', 'inv', 'inv']:  # diagnostics for CI-only failures
        print('DEBUG morning', pg.evaluate("({now:Date.now(),tz:Intl.DateTimeFormat().resolvedOptions().timeZone,loc:navigator.language,due:window.__mn.due(),busy:window.__mn.busy(),mark:window.__mn.mark(),seq:window.__seq})"), [c[:2] for c in pg.evaluate('window.__calls')][-12:], pg.errs[:5], pg.cons[:8])
    check(pg.evaluate('window.__seq') == ['sync', 'check', 'inv', 'inv'], 'page left open past 8:00: the tick runs it (%s)' % pg.evaluate('window.__seq'))
    pg.context.close()

    # ======== b: first open after 8:00 on Office Home
    pg = page(br, SEED + '#home', T805); settle(pg)
    wait_js(pg, "(window.__seq||[]).length>=4&&!window.__mn.busy()&&window.__pub>=1&&(window.__html||'').includes(%r)" % TAG); settle(pg, 500)
    seq = pg.evaluate('window.__seq')
    check(seq == ['sync', 'check', 'inv', 'inv'], 'order: Typeform sync, enquiry replies, invoice replies (each once): %s' % seq)
    st = store(pg); m = st['salesSettings'].get('morning') or {}
    check(m.get('lastRun') == DAY.isoformat() and m.get('state') == 'done' and m.get('by'), 'marker: lastRun today (Edmonton), done, by: %s' % m)
    check(m.get('newEnq') == 2 and m.get('enqReplies') == 1 and m.get('invReplies') == 1 and m.get('errs') == [], 'marker counts: 2 new, 1 + 1 replies, no errors')
    check(len([e for e in st['enquiries'] if e['source'] == 'typeform']) == 2, 'two new enquiries added from Typeform')
    e = [e for e in st['enquiries'] if e['id'] == 'enqA'][0]
    check(len(e['replies']) == 1 and e.get('needsReply') is True, 'enquiry reply read and flagged')
    iv2 = [i for i in st['billing']['invoices'] if i['id'] == 'iv2'][0]
    check(len(iv2.get('replies') or []) == 1 and (st['billing'].get('replyRuns') or [{}])[-1].get('how') == 'auto', 'invoice reply read, run logged as auto')
    pm = pubmark(pg)
    check(pg.evaluate('window.__pub') >= 1 and pm and pm.get('state') == 'done' and pm.get('lastRun') == DAY.isoformat(), 'marker saved for the team by autosave (publishes %d)' % pg.evaluate('window.__pub'))
    hp = pg.evaluate("window.__html||''"); a_ = hp.index(TAG) + len(TAG); ps = json.loads(hp[a_:hp.index('</script>', a_)])
    check(len(ps.get('enquiries') or []) == 3, 'new enquiries in the saved page')
    line = pg.locator('#ir-home #mn-line')
    check(line.count() == 1 and line.inner_text().startswith('Morning check done 8:0') and '· 2 new enquiries · 2 replies' in line.inner_text(), 'Home line: %s' % (line.inner_text() if line.count() else None))
    check(any(t.startswith('Morning check done 8:0') and '2 new enquiries · 2 replies' in t for t in pg.evaluate('window.__toasts')), 'toast shown: %s' % [t for t in pg.evaluate('window.__toasts') if 'Morning' in t])
    n0 = len(calls(pg)); pg.evaluate("window.irepRun({how:'auto',quiet:true})"); pg.evaluate('window.__mn.tick()'); pg.wait_for_timeout(800)
    check(len(calls(pg)) == n0, 'irep auto check and the tick do nothing more today')
    check(sends(pg) == [], 'nothing sent, no drafts')
    pg.screenshot(path=SHOTS + '/home-1300.png', full_page=True)
    check(pg.errs == [], 'no page errors: %s' % pg.errs[:2])
    save_pub(pg); pg.context.close()

    # ======== c: second open the same day: nothing
    pg = page(br, PUBF + '#home', at(DAY, 8, 40)); settle(pg)
    check(calls(pg) == [], 'second open same day: no Typeform or Gmail call: %s' % [c[1] for c in calls(pg)])
    check(pg.locator('#mn-line').count() == 1 and 'Morning check done' in pg.locator('#mn-line').inner_text(), 'Home still shows today\'s line')
    check(pg.evaluate('window.__pub') == 0, 'nothing saved')
    pg.evaluate("location.hash='#enq'"); pg.wait_for_timeout(2500)
    check(not [c for c in calls(pg, 'Zapier') if c[1] == 'execute_zapier_read_action'], 'opening Sales later: no second sync within the hour after the morning run')
    pg.context.close()

    # ======== d: next day: runs again
    pg = page(br, PUBF + '#home', at(DAY + dt.timedelta(days=1), 8, 1)); settle(pg)
    seq = pg.evaluate('window.__seq'); m = store(pg)['salesSettings'].get('morning') or {}
    check(seq[:1] == ['sync'] and 'inv' in seq and m.get('lastRun') == (DAY + dt.timedelta(days=1)).isoformat(), 'next day: runs again (%s, %s)' % (seq, m.get('lastRun')))
    pg.context.close()

    # ======== e: off switches
    P2 = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-mnoff.html')); write(P2, seed(inv_on=False))
    pg = page(br, P2 + '#home', T805); settle(pg)
    seq = pg.evaluate('window.__seq')
    check('inv' not in seq and 'sync' in seq and 'check' in seq, 'Daily inbox check off: no invoice thread read (%s)' % seq)
    check(not (store(pg)['billing'].get('replyRuns') or []), 'no invoice run logged')
    pg.context.close()
    write(P2, seed(check_on=False))
    pg = page(br, P2 + '#home', T805); settle(pg)
    seq = pg.evaluate('window.__seq')
    check('check' not in seq and 'sync' in seq and 'inv' in seq, 'Check for replies off: no enquiry thread read (%s)' % seq)
    pg.context.close()

    # ======== f: nothing to do: no run, no marker, no publish
    write(P2, seed(inv_on=False, check_on=False, form=False))
    pg = page(br, P2 + '#home', T805); settle(pg)
    check(calls(pg) == [] and pg.evaluate('window.__mn.mark()') is None and pg.evaluate('window.__pub') == 0, 'all off / no form: nothing runs, no marker, no publish')
    pg.context.close()

    # ======== g: errors
    pg = page(br, SEED + '#home', T805, pre='window.__gmFail=1;'); settle(pg)
    st = store(pg); m = st['salesSettings'].get('morning') or {}
    check(m.get('state') == 'done' and m.get('newEnq') == 2 and len(m.get('errs') or []) >= 1, 'Gmail fails: run finishes, errors kept: %s' % m.get('errs'))
    check(any(x.startswith('Enquiries:') for x in m.get('errs') or []) and any(x.startswith('Client invoices:') for x in m.get('errs') or []), 'both Gmail parts named in the errors')
    check(len(st['enquiries']) == 3, 'new enquiries kept (nothing lost)')
    line = pg.locator('#mn-line'); lt = line.inner_text() if line.count() else ''
    check('Not everything was read' in lt and 'Nothing was lost' in lt and 'bad' in (line.get_attribute('class') or ''), 'clear error line: %s' % lt)
    check(any('Not everything was read' in t for t in pg.evaluate('window.__toasts')), 'warning toast')
    check(pubmark(pg) and pubmark(pg).get('state') == 'done', 'marker saved even with errors')
    check(pg.errs == [], 'no page errors: %s' % pg.errs[:2])
    pg.screenshot(path=SHOTS + '/home-error-1300.png', full_page=True)
    pg.context.close()
    pg = page(br, SEED + '#home', T805, pre='window.__zapFail=1;'); settle(pg)
    st = store(pg); m = st['salesSettings'].get('morning') or {}
    check(m.get('invReplies') == 1 and m.get('enqReplies') == 1 and any('Typeform' in x for x in m.get('errs') or []), 'Typeform fails: replies still read, error says Typeform: %s' % m.get('errs'))
    pg.context.close()

    # ======== h: Sales view open after 8:00
    pg = page(br, SEED + '#enq', T805); settle(pg)
    seq = pg.evaluate('window.__seq')
    check(seq.count('sync') == 1 and seq.count('check') == 1 and seq.count('inv') == 2, 'Sales view: one sync, one enquiry check, invoices once (%s)' % seq)
    check(sends(pg) == [] and pg.errs == [], 'Sales: nothing sent, no errors')
    pg.context.close()

    # ======== i: layouts
    for w in (375, 390, 768, 1300):
        for sc in ('light', 'dark'):
            pg = page(br, SEED + '#home', T805, w=w, scheme=sc, pre='window.__gmFail=1;'); settle(pg)
            ln = pg.locator('#mn-line')
            ok = ln.count() == 1 and pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
            box = ln.bounding_box() if ln.count() else None
            check(ok and box and box['x'] >= 0 and box['x'] + box['width'] <= w, '%d %s: line shown, no sideways scroll' % (w, sc))
            if w in (390, 1300):
                ln.scroll_into_view_if_needed(); pg.screenshot(path=SHOTS + '/line-%d-%s.png' % (w, sc))
            pg.context.close()
    br.close()
print('ALL PASSED' if F == 0 else '%d FAILED' % F)
sys.exit(1 if F else 0)
