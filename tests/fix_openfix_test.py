"""Batch "openfix": opening the planner showed unsaved Gmail enquiry changes every time (owner report, Dec 14).
usage: python3 tests/fix_openfix_test.py [app.html]
Each section reproduces one bug and prints its id; run it against the unfixed app to see the sections fail.
The automatic Gmail enquiry check runs a few seconds after the page opens (mocked Gmail, the same mock as
tests/gmenq_test.py). Several people = separate browser contexts served over http; the room and the host's reload are
simulated (tests/mu_common.py). All names, emails and ids are made up.
O1  the check's new enquiries are saved for the team without anyone doing anything, also when the host hands the page its
    save connection late (a phone on a slow line); the pill goes Saving... -> All changes saved; opening the saved copy
    again shows nothing unsaved and changes nothing.
O2  the check changes an enquiry only for a really new email: a second check with nothing new changes no record; a reply
    sent from here is not added a second time when Gmail gives it back; two people opening at the same moment do not
    both add the same enquiry (one record, one id, no "your save may have replaced" note, nobody left unsaved).
O3  after any automatic save ends (saved, nothing to save, refused, failed, timed out) the pill leaves "Saving..."; while
    an automatic save waits for someone typing it does not say "Saving...".
O4  background changes are not the person's own unsaved changes: no yellow bar / pill count for them; the person's own
    edits on another page are named ("1 unsaved change on Job budget"); See what changed lists everything by page with the
    background lines marked "Found in Gmail, saving automatically"; at 375 / 390 / 768 / 1300, light and dark.
The page clock is set by an init script (Date moved to a fixed instant, then running), so the result does not depend
on when the test runs. The automatic check is daily at the morning time (8:00 America/Edmonton, the client invoice
check's time): the "clock" part of O1 checks 00:10 (not yet: intended), 23:50, and both sides of the UTC date change."""
import sys, os, json, re
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
from mu_common import Harness, store_of, write_store, ev, ban
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
TMP = os.path.join(paths.OUT, 'fix_openfix')
SHOTS = os.path.join(paths.OUT, 'scratch', 'openfix'); os.makedirs(SHOTS, exist_ok=True)
_g = open(os.path.join(T, 'gmenq_test.py'), encoding='utf-8').read()
WRAP = _g[_g.index("WRAP = r'''") + 11:_g.index("'''", _g.index("WRAP = r'''") + 11)]
# a reply sent from here that Gmail answers without a message id (the app keeps it as local-...)
WRAP = WRAP.replace("return {payload:{id,threadId:th}};", "return {payload:window.__noSendId?{threadId:th}:{id,threadId:th}};")
SALES = "try{localStorage.setItem('ec-enq-mode','sales');}catch(_){}"
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def pill(pg): return ev(pg, "(document.getElementById('savestate')||{}).innerText||''", default='') or ''
def nbar(pg): return ev(pg, "(()=>{const e=document.getElementById('nbar');return e&&!e.hidden?e.innerText:''})()", default='') or ''
def gm(pg): return ev(pg, "window.__gq?window.__gq.list().map(e=>({id:e.id,name:e.name,th:e.threadId,n:(e.messages||[]).length})):[]", default=[]) or []
def gm_of(path): return (store_of(open(path, encoding='utf-8').read()).get('salesSettings') or {}).get('gmailEnquiries') or []
def changes(pg): return ev(pg, "(()=>{try{return curDiff().list.map(x=>x.g+' · '+x.t)}catch(e){return []}})()", default=[]) or []
def watch(pg, ms, step=250):
    """the pill's texts over ms (each change once)"""
    seen = []
    for _ in range(ms // step):
        t = pill(pg).split('\n')[0].split(' · ')[0].strip()
        if t and (not seen or seen[-1] != t): seen.append(t)
        pg.wait_for_timeout(step)
    return seen
# the page's Date moved to a fixed instant (and running from there)
CLOCK = "(()=>{const D=Date,off=%d-D.now();class FD extends D{constructor(...a){if(a.length)super(...a);else super(D.now()+off);}static now(){return D.now()+off;}}window.Date=FD;})();"
def edm_off(br):
    """minutes America/Edmonton is ahead of UTC (negative), as this browser works it out"""
    pg = br.new_page()
    o = pg.evaluate("""(()=>{const d=new Date(Date.UTC(2026,11,15,12,0)),f=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Edmonton',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(d),
      g=t=>+f.find(x=>x.type===t).value;return (g('day')-15)*1440+g('hour')*60+g('minute')-720;})()""")
    pg.close(); return o
def edm(local, off):
    """'2026-12-15T10:00' in Edmonton -> epoch ms / ISO"""
    u = datetime.strptime(local, '%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc) - timedelta(minutes=off)
    return int(u.timestamp() * 1000), u.strftime('%Y-%m-%dT%H:%M:00.000Z')

with sync_playwright() as p:
    br = p.chromium.launch()
    OFF = edm_off(br)
    SALES0 = SALES
    SALES = CLOCK % edm('2026-12-15T10:00', OFF)[0] + SALES0
    YDAY = edm('2026-12-14T10:00', OFF)[1]
    H = Harness(br, TMP)
    A0 = H.file('a0.html', open(APP, encoding='utf-8').read())
    # ---- a team copy that already has Gmail enquiries (synced by hand once, saved) ----
    c0 = H.ctx(extra=SALES); c0.add_init_script(WRAP)
    s0 = H.page(c0, A0, '#home', 2500)
    ev(s0, "window.__gq&&window.__gq.setS('aiCheck',false)")
    ev(s0, "window.__gq.sync({})"); s0.wait_for_timeout(2000)
    ev(s0, "window.__es&&window.__es.saveNow()"); s0.wait_for_timeout(4000)
    P1 = H.file('p1.html', ev(s0, 'window.__html', default='') or open(A0, encoding='utf-8').read()); c0.close()
    # the check last ran yesterday; th-b2 (Jordan) is new mail since then
    def older(s):
        g = s.setdefault('salesSettings', {}); g.setdefault('gmail', {})['lastSync'] = YDAY
        g['gmailEnquiries'] = [e for e in g.get('gmailEnquiries', []) if e.get('threadId') != 'th-b2']
    P2 = write_store(P1, os.path.join(H.tmp, 'p2.html'), older)
    check('setup', len(gm_of(P2)) == 2, 'team copy with 2 Gmail enquiries, last check yesterday', [e.get('name') for e in gm_of(P2)])

    # ================= O1 =================
    print('== O1')
    # (a) the host hands over the save connection 12 s after the page opens (the check has already run by then)
    LATE = "(()=>{const u=window.claude.use;window.claude.use=n=>n==='artifact'?new Promise(r=>setTimeout(()=>r(u(n)),12000)).then(x=>x):u(n);})();"
    c1 = H.ctx(extra=SALES); c1.add_init_script(WRAP); c1.add_init_script(LATE)
    a = H.page(c1, P2, '#home', 500)
    a.wait_for_timeout(9000)
    check('O1', any(e['th'] == 'th-b2' for e in gm(a)), 'the automatic check found the new Gmail enquiry on open', gm(a))
    a.wait_for_timeout(16000)
    h = ev(a, 'window.__html', default='') or ''
    ok = bool(h) and any(e.get('threadId') == 'th-b2' for e in (store_of(h).get('salesSettings') or {}).get('gmailEnquiries', []))
    check('O1', ok, 'saved for the team without anyone doing anything, although the save connection came late', ev(a, 'window.__pub'))
    check('O1', pill(a).startswith('All changes saved') and not nbar(a), 'then: All changes saved, no yellow bar', (pill(a), nbar(a)))
    c1.close()
    # (b) normal phone: Saving... -> All changes saved, never "Unsaved changes" for what the check found
    c2 = H.ctx(w=390, extra=SALES + "window.__pubDelay=1500;"); c2.add_init_script(WRAP)
    b = H.page(c2, P2, '#home', 300)
    seen = watch(b, 14000)
    check('O1', 'Saving…' in seen and seen[-1] == 'All changes saved', 'pill: Saving… then All changes saved', seen)
    check('O4', not any(s.startswith('Unsaved') for s in seen), 'pill never says "Unsaved changes" for what the check found', seen)
    h = ev(b, 'window.__html', default='') or ''
    P3 = H.file('p3.html', h) if h else P2
    check('O1', any(e.get('threadId') == 'th-b2' for e in gm_of(P3)), 'the new enquiry is in the team copy', [e.get('name') for e in gm_of(P3)])
    c2.close()
    # (c) the next open (same day): nothing unsaved, nothing changed, nothing published
    c3 = H.ctx(extra=SALES); c3.add_init_script(WRAP)
    d = H.page(c3, P3, '#home', 9000)
    check('O1', not nbar(d) and pill(d).startswith('All changes saved') and not changes(d), 'next open: no unsaved changes', (nbar(d), pill(d), changes(d)))
    check('O1', (ev(d, 'window.__pub', default=0) or 0) == 0, 'next open: nothing to save', ev(d, 'window.__pub'))
    c3.close()

    # (d) the clock: the automatic check runs once a day from the morning time, by the Edmonton day (not the UTC day)
    for now, last, runs, why in (('2026-12-15T00:10', '2026-12-13T10:00', False, '00:10, last check 2 days ago: not before the morning time (intended)'),
                                 ('2026-12-14T23:50', '2026-12-13T10:00', True, '23:50, last check yesterday: runs'),
                                 ('2026-12-14T23:50', '2026-12-14T09:00', False, '23:50 (already the next day in UTC), checked at 9:00 today: not again'),
                                 ('2026-12-15T08:30', '2026-12-14T23:50', True, '8:30, last check 23:50 yesterday (the same UTC day): runs')):
        def lastsync(s, v=edm(last, OFF)[1]):
            s['salesSettings']['gmail']['lastSync'] = v
            s['salesSettings']['gmailEnquiries'] = [e for e in s['salesSettings'].get('gmailEnquiries', []) if e.get('threadId') != 'th-b2']
        PC = write_store(P1, os.path.join(H.tmp, 'pc.html'), lastsync)
        cc = H.ctx(extra=CLOCK % edm(now, OFF)[0] + SALES0); cc.add_init_script(WRAP)
        k = H.page(cc, PC, '#home', 9000)
        ran = len([c for c in (ev(k, 'window.__calls', default=[]) or []) if c[0] == 'Gmail' and c[1] == 'search_threads']) > 0
        ok = ran == runs and (not runs or any(e['th'] == 'th-b2' for e in gm(k)))
        k.wait_for_timeout(3000 if runs else 0)
        check('O1', ok and not nbar(k), 'clock ' + why, (ran, gm(k), nbar(k)))
        cc.close()

    # ================= O2 =================
    print('== O2')
    # (a) another check with no new email changes no enquiry (only the time of the check)
    def again(s): s['salesSettings']['gmail']['lastSync'] = YDAY
    P4 = write_store(P3, os.path.join(H.tmp, 'p4.html'), again)
    c4 = H.ctx(extra=SALES + "window.__pubMode='hang';window.__ecPubMax=1e9;"); c4.add_init_script(WRAP)
    e4 = H.page(c4, P4, '#home', 9000)
    ch = [x for x in changes(e4) if 'Gmail enquiry' in x or 'New Gmail' in x]
    ran = len([c for c in (ev(e4, 'window.__calls', default=[]) or []) if c[0] == 'Gmail' and c[1] == 'get_thread'])
    check('O2', ran > 0 and not ch, 'a check with nothing new: no enquiry changed', (ran, changes(e4)))
    # (b) a reply sent from here without a Gmail id, read back from Gmail by the next check: not added twice
    rid = 'gm-local-test'
    ev(e4, r"""()=>{const L=window.__gq.list(),e=L.find(x=>x.threadId==='th-b1');const at=new Date(Date.now()-3600e3).toISOString();
      e.messages.push({id:'local-x1',at,from:'',fromName:'',to:'robin.t@example.com',subject:'Re: Custom home enquiry for our lot',body:'Thanks Robin, we will call you this week.',ours:true,viewUrl:'',thread:'th-b1'});
      e.msgCount=e.messages.length;
      window.__T['th-b1'].push({id:'m-b1-out',sender:'Sales <sales@builder.example>',labelIds:['SENT'],date:at,subject:'Re: Custom home enquiry for our lot',plaintextBody:'Thanks Robin, we will call you this week.\n\nOn Mon, Robin wrote:\n> old'});}""")
    n0 = [x['n'] for x in gm(e4) if x['th'] == 'th-b1'][0]
    ev(e4, "window.__gq.sync({})"); e4.wait_for_timeout(2500)
    rb = [x for x in gm(e4) if x['th'] == 'th-b1'][0]
    check('O2', rb['n'] == n0, 'our reply read back from Gmail is not a second copy', (n0, rb['n']))
    c4.close()
    # (c) two people open at the same moment (2 and 3 people)
    for N in (2, 3):
        cs = [H.ctx(extra=SALES) for _ in range(N)]
        for c in cs: c.add_init_script(WRAP)
        pgs = [H.page(c, P2, '#home', 200) for c in cs]
        for _ in range(16):
            H.tick(pgs); pgs[0].wait_for_timeout(900)
        runs = [len([c for c in (ev(q, 'window.__calls', default=[]) or []) if c[0] == 'Gmail' and c[1] == 'search_threads']) > 0 for q in pgs]
        pubs = [ev(q, 'window.__html', default='') or '' for q in pgs]
        ids = set()
        for h in pubs:
            if h: ids |= {e['id'] for e in (store_of(h).get('salesSettings') or {}).get('gmailEnquiries', []) if e.get('threadId') == 'th-b2'}
        bans = [ban(q) for q in pgs]
        check('O2', sum(runs) == 1, '%d people opening at once: one of them reads Gmail' % N, runs)
        check('O2', len(ids) == 1, '%d people: the new email is one enquiry with one id in every saved copy' % N, ids)
        check('O2', not any('replaced' in x for x in bans), '%d people: no "your save may have replaced someone else\'s" note' % N, bans)
        # the host reloads everyone to the newest save: nobody is left with unsaved changes
        last = [h for h in pubs if h]
        if last:
            PL = H.file('p2-%d.html' % N, max(last, key=lambda h: store_of(h)['savedAt']))
            for q in pgs: H.go(q, PL, '#home', 2500)
            left = [(nbar(q), changes(q)) for q in pgs]
            check('O2', not any(x[0] or x[1] for x in left), '%d people after the reload: nobody has unsaved changes' % N, left)
        for c in cs: c.close()

    # ================= O3 =================
    print('== O3')
    c5 = H.ctx(extra=SALES); c5.add_init_script(WRAP)
    q = H.page(c5, P3, '#home', 2500)
    def auto_save(mode, setup=''):
        ev(q, "()=>{window.__pubMode=%s;%s}" % (json.dumps(mode), setup))
        ev(q, "()=>{const e=window.__gq.list()[0];e.notes=(e.notes||[]).concat([{id:'n'+Date.now(),at:new Date().toISOString(),kind:'note',text:'x'}]);window.__es.persist();}")
        seen = watch(q, 6000)
        return seen
    for mode, label, setup in ((None, 'saved', ''), ('fail', 'failed', ''), ('conflict', 'refused', ''), ('hang', 'timed out', 'window.__ecPubMax=2000;')):
        seen = auto_save(mode, setup)
        check('O3', seen and seen[-1] != 'Saving…', 'automatic save %s: the pill leaves "Saving…"' % label, seen)
        ev(q, "()=>{window.__pubMode=null;window.__ecPubMax=0;}"); q.wait_for_timeout(500)
    # nothing to save (the change was undone before the save went)
    ev(q, "()=>{window.__es.saveNow();}"); q.wait_for_timeout(1500)
    check('O3', pill(q) != 'Saving…', 'automatic save with nothing to save: not "Saving…"', pill(q))
    c5.close()
    # waiting for someone else typing: not "Saving…" yet
    c6 = H.ctx(extra=SALES); c6.add_init_script(WRAP)
    q = H.page(c6, P3, '#home', 2500)
    ev(q, "()=>{window.__peers=[{peer:'x',sameTab:false,isMe:false,kind:'viewer',presence:{typing:true},updatedAt:Date.now()+1e9}];}")
    ev(q, "()=>{const e=window.__gq.list()[0];e.notes=(e.notes||[]).concat([{id:'n2',at:new Date().toISOString(),kind:'note',text:'y'}]);window.__es.persist();}")
    seen = watch(q, 4000)
    check('O3', 'Saving…' not in seen, 'an automatic save waiting for someone typing does not say "Saving…"', seen)
    c6.close()

    # ================= O4 =================
    print('== O4')
    TYPING = "window.__holdTyping=1;"
    for W in (375, 390, 768, 1300):
        for sch in ('light', 'dark'):
            tag = '%d %s' % (W, sch)
            c = H.ctx(w=W, scheme=sch, extra=SALES); c.add_init_script(WRAP)
            g = H.page(c, P2, '#home', 300)
            # someone else is typing: the automatic save waits (up to 90 s), so the background changes stay unsaved meanwhile
            ev(g, "()=>{window.__peers=[{peer:'x',sameTab:false,isMe:false,kind:'viewer',presence:{typing:true},updatedAt:Date.now()+1e9}];}")
            g.wait_for_timeout(9000)
            found = any(x['th'] == 'th-b2' for x in gm(g))
            ch = changes(g)
            check('O4', found and any('Jordan' in x for x in ch), 'the check found a new enquiry, not saved yet ' + tag, ch)
            check('O4', not nbar(g), 'no yellow bar for what the check found ' + tag, nbar(g))
            check('O4', pill(g).startswith('All changes saved'), 'pill: All changes saved (no count for background changes) ' + tag, pill(g))
            # the person's own edit on the budget page, looked at from Home
            ev(g, "()=>{window.__sync.edit(s=>{const v=s.budgets[0].versions.at(-1);const i=v.items.find(x=>(+x.amt||0)>0)||v.items[0];i.amt=(+i.amt||0)+1234;});}")
            g.wait_for_timeout(600)
            nb = nbar(g)
            check('O4', bool(re.search(r'^1 unsaved change on \S', nb)), 'own edit on another page: "1 unsaved change on <page>" ' + tag, nb)
            check('O4', bool(re.search(r'Unsaved changes\s*\(1\)', pill(g))), 'pill counts only the own edit ' + tag, pill(g))
            check('O4', ev(g, "document.documentElement.scrollWidth<=innerWidth", default=False), 'no horizontal scroll ' + tag)
            cut = ev(g, "[...document.querySelectorAll('#nbar .sp b,#savestate .us-t,#savestate .us-d')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.textContent)", default=['?'])
            check('O4', not cut, 'bar and pill text not cut off ' + tag, cut)
            # See what changed: everything, by page, background lines marked
            ev(g, "()=>{const b=document.querySelector('#nbar [data-act=\"ch-open\"]');if(b)b.click();}"); g.wait_for_timeout(500)
            mt = ev(g, "(document.getElementById('chbody')||{}).innerText||''", default='') or ''
            heads = ev(g, "[...document.querySelectorAll('#chbody .bg-ph')].map(x=>x.textContent)", default=[]) or []
            check('O4', 'Jordan' in mt and 'Found in Gmail, saving automatically' in mt, 'See what changed lists the Gmail lines, marked ' + tag, mt[:300])
            check('O4', len(heads) >= 2 and any('Sales' in x for x in heads), 'See what changed is grouped by page ' + tag, heads)
            check('O4', ev(g, "document.documentElement.scrollWidth<=innerWidth", default=False), 'no horizontal scroll with the list open ' + tag)
            small = ev(g, "[...document.querySelectorAll('#chmodal:not([hidden]) button')].filter(e=>e.offsetParent).filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||r.width<43.5}).map(e=>e.textContent.trim())", default=['?'])
            check('O4', not small, 'buttons in the list >= 44 px ' + tag, small)
            ov = ev(g, "[...document.querySelectorAll('#chbody .bg-tag')].filter(e=>{const r=e.getBoundingClientRect(),m=document.querySelector('#chmodal .modal,#chmodal > div')||document.body;return r.right>innerWidth+1}).length", default=1)
            check('O4', not ov, 'labels inside the screen ' + tag, ov)
            g.screenshot(path=os.path.join(SHOTS, 'o4-%d-%s.png' % (W, sch)))
            ev(g, "()=>{const b=document.querySelector('#chmodal [data-act=\"ch-close\"],#chmodal .x,#chbtns [data-act=\"ch-close\"]');if(b)b.click();else document.getElementById('chmodal').hidden=true;}")
            if W == 1300 and sch == 'light':
                # leaving asks only about the own edit; Discard keeps what the check found
                n = ev(g, "typeof bgUserN==='function'?bgUserN():-1", default=-1)
                check('O4', n == 1, 'leave-page / Discard count only the own edit', n)
                ev(g, "()=>{const b=document.querySelector('#nbar [data-act=\"nb-discard\"]');if(b)b.click();}"); g.wait_for_timeout(400)
                ev(g, "()=>{const b=document.getElementById('qmok');if(b&&!document.getElementById('qmodal').hidden)b.click();}"); g.wait_for_timeout(800)
                check('O4', any(x['th'] == 'th-b2' for x in gm(g)) and not nbar(g), 'Discard drops the own edit, keeps the Gmail enquiry, no bar', (gm(g), nbar(g)))
                # the person typing stops: the background changes are saved
                ev(g, "()=>{window.__peers=[];}"); g.wait_for_timeout(9000)
                h = ev(g, 'window.__html', default='') or ''
                check('O4', bool(h) and any(e.get('threadId') == 'th-b2' for e in (store_of(h).get('salesSettings') or {}).get('gmailEnquiries', [])), 'then saved for the team on their own', ev(g, 'window.__pub'))
            errs = [e for e in g.errs if 'ResizeObserver' not in e]
            check('O4', not errs, 'no page errors ' + tag, errs)
            c.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
