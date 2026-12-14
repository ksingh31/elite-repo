"""Bug-fix batch "sales": Sales / email tools and other screens (bug log O1 O2 O3 O4 O5 O7 O8 S13).
usage: python3 tests/fix_sales_test.py [app.html]
O1   Stop, or typing, while the AI writer is "Getting ready" (enquiry Send email, Bulk email, Gmail reply): the text typed
     stays, the AI never writes over it, Send is not blocked by a hidden stream
O2   Campaigns: "Send to the N not sent" + a bigger "Who gets it?" group: everyone is emailed, the new people are added to
     the campaign, no page error
O3   a bulk run where every email failed: the campaign record is saved for the team on its own (no lasting unsaved change)
O4   an unexpected error during Sync Gmail now: the button is not left on "Syncing…", the next sync runs
O5   a view-only copy (the save is refused as not_writer): the morning run reads nothing, and not again after a reload
O7   "$" in the company or sales rep name: the AI prompt gets the names exactly as typed
O8   side menu collapsed on a 1150-1330 px window: each width rule matches as for the window minus the menu's real width
S13  Convert to project / Make it a project without Save for team: the enquiry save carries the new project, so a 2nd and a
     3rd person (loading the published page) see Open project, never Convert to project, and the project exists
The AI (sample) and Gmail / Typeform are mocks: nothing is sent and no AI is called. All names here are made up."""
import sys, os, json, re, subprocess, datetime as dt
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
OUT = os.path.join(paths.OUT, 'fix_sales'); os.makedirs(OUT, exist_ok=True)
TAG = '<script id="store" type="application/json">'
MOCK = open(os.path.join(T, 'mock_init.js')).read() + open(os.path.join(T, 'sc_auto.js')).read()
# sample (AI) mock: the handle comes after window.__hdelay ms (the consent wait), answers stream slowly; Gmail send recorded;
# __gfail[addr] makes a send fail; __pubMode 'not_writer' refuses every save (view-only copy)
WRAP = r'''(()=>{window.__sp=[];window.__gsent=0;window.__gfail={};window.__hdelay=0;window.__pubTries=0;
const S=async(input,opts)=>{opts=opts||{};window.__sp.push(input);const full='Subject: AI subject\n\nHi there,\n\nAI body text that is fairly long.\n\nRegards,\nSam';let t='';
  for(const c of full.match(/[\s\S]{1,6}/g)){if(opts.signal&&opts.signal.aborted)throw {code:'aborted'};await new Promise(r=>setTimeout(r,40));t+=c;if(opts.onText)opts.onText({text:t,delta:c});}
  return {text:t,truncated:false};};
const u=window.claude.use;window.claude.use=n=>{if(n==='sample')return new Promise(r=>setTimeout(()=>r(S),window.__hdelay||0));
  return u(n).then(x=>{if(n==='artifact'&&x){const p=x.publish;return {publish:async h=>{window.__pubTries++;if(window.__pubMode){await new Promise(q=>setTimeout(q,40));throw {code:window.__pubMode,message:window.__pubMode};}return p(h);}};}
  if(n!=='mcp'||!x)return x;
  return {callTool:async(s,t,i)=>{if(s==='Gmail'){window.__calls.push([s,t,JSON.parse(JSON.stringify(i||{}))]);
      if(t==='send_message'){const to=(i.to||[])[0];if(window.__gfail[to]){throw {code:'tool_error',message:'Recipient address rejected'};}window.__gsent++;return {payload:{id:'m-'+window.__gsent,threadId:'t-'+window.__gsent}};}
      if(t==='get_thread'&&window.__gtBad)return {payload:{id:i.threadId,messages:[{id:'x-bad',labelIds:{includes(){throw new Error('unexpected shape');}}}]}};
      return {payload:{}};}
    if(s==='Zapier'){window.__calls.push([s,t,i]);return {payload:{}};}return x.callTool(s,t,i);}};});};})();'''
SEED = r'''(()=>{const s=window.__co.store();const now=new Date().toISOString();
s.salesSettings=Object.assign({},s.salesSettings||{},{formId:'FORMX',lastSync:now,importedAt:now,lastCheck:now,ai:{on:true,company:'Example Homes',rep:'Sam Rep',instructions:'Write as {rep} for {company}.'}});
const mk=(id,name,email,st)=>({id,source:'typeform',responseId:'r'+id,createdAt:now,name,email,phone:'',address:'Lot '+id,projectType:'Custom home',budget:'',timeline:'',message:'Hello',raw:null,status:st,owner:'',nextFollowUp:'',lostReason:'',convertedProjectId:'',emails:[],notes:[],replies:[]});
s.enquiries=[mk('A','Avery Quill','avery@example.com','new'),mk('B','Blake Fenn','blake@example.com','contacted'),mk('C','Casey Moss','casey@example.com','new'),mk('H','Harper Fail','fail@example.com','quote')];
const W=s.salesSettings;W.gmail=Object.assign({},W.gmail||{},{resetV:2});W.gmailEnquiries=[{id:'gmeR',source:'gmail',threadId:'th-r1',threadIds:['th-r1'],type:'build',typeBy:'hand',name:'Robin Tester',email:'robin@example.com',subject:'Custom home',status:'new',createdAt:now,lastAt:now,lastFrom:'them',
  messages:[{id:'m-r1',at:now,from:'robin@example.com',fromName:'Robin Tester',to:'',subject:'Custom home',body:'Hi, we would like a custom home next year.',ours:false,thread:'th-r1'}],emails:[],notes:[],statusHistory:[]}];
window.__enq.state().sub='list';window.__enq.draw();})()'''
F = 0
def check(bug, c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + bug + ' ' + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def ev(pg, js, default=None):
    try: return pg.evaluate(js)
    except Exception: return default
def store_of(html):
    x = html.index(TAG) + len(TAG); return json.loads(html[x:html.index('</script>', x)])
def wait(pg, js, ms=8000):
    for _ in range(ms // 50):
        if ev(pg, js): return True
        pg.wait_for_timeout(50)
    return False

with sync_playwright() as p:
    br = p.chromium.launch()
    def ctx(w=1300, extra='', scheme='light', sales=True):
        c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
        c.add_init_script(("try{localStorage.setItem('ec-enq-mode','sales');localStorage.setItem('ec-enq-list','list')}catch(_){};" if sales else '') + extra)
        c.add_init_script(MOCK); c.add_init_script(WRAP)
        return c
    def page(c, path=APP, h='#enq', wait_ms=900, seed=True):
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait_ms)
        if seed: pg.evaluate(SEED); pg.wait_for_timeout(300)
        return pg
    def open_enq(pg, eid):
        pg.evaluate("(id=>{const S=window.__enq.state();S.sub='detail';S.id=id;window.__enq.draw();})('%s')" % eid); pg.wait_for_timeout(200)

    # ---------------- O1: Stop / typing while "Getting the AI writer ready" ----------------
    print('== O1')
    c = ctx(); pg = page(c)
    pg.evaluate('window.__hdelay=900')
    open_enq(pg, 'A')
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(200)
    check('O1', 'ready' in (ev(pg, "document.querySelector('#aim-tx')&&document.querySelector('#aim-tx').textContent", '') or ''), 'enquiry Send email says "Getting the AI writer ready"')
    pg.fill('#enq-m-body', 'My own words for Avery.'); pg.fill('#enq-m-sub', 'My subject')
    pg.wait_for_timeout(2200)
    check('O1', pg.input_value('#enq-m-body') == 'My own words for Avery.' and pg.input_value('#enq-m-sub') == 'My subject', 'typing while getting ready: the typed text stays', pg.input_value('#enq-m-body'))
    check('O1', len(ev(pg, 'window.__sp', [])) == 0 and (ev(pg, 'window.__aim.state()') or {}).get('st') != 'busy', 'typing while getting ready: the AI does not write', ev(pg, 'window.__aim.state()'))
    pg.click('[data-act="enq-mclose"] >> nth=0'); pg.wait_for_timeout(300)
    if ev(pg, "!!document.querySelector('#dmodal')&&!document.querySelector('#dmodal').hidden"): pg.click('#d-discard') if pg.locator('#d-discard').count() else None
    pg.wait_for_timeout(200)
    # Stop while getting ready
    pg.evaluate('window.__aim.reset()'); open_enq(pg, 'C')
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(200)
    sub0, body0 = pg.input_value('#enq-m-sub'), pg.input_value('#enq-m-body')
    stop_vis = ev(pg, "!!document.querySelector('#aim-stop')&&!document.querySelector('#aim-stop').hidden")
    if stop_vis: pg.click('#aim-stop')
    pg.wait_for_timeout(2200)
    check('O1', stop_vis and pg.input_value('#enq-m-sub') == sub0 and pg.input_value('#enq-m-body') == body0 and len(ev(pg, 'window.__sp', [])) == 0, 'Stop while getting ready: the boxes keep their text, no AI writing', [stop_vis, pg.input_value('#enq-m-body')[:60]])
    pg.close(); c.close()
    # bulk email
    c = ctx(); pg = page(c)
    pg.evaluate("window.__hdelay=900;window.__bulk.open(['A','B'])"); pg.wait_for_timeout(300)
    pg.click('#bm-aigo'); pg.wait_for_timeout(150)
    pg.fill('#bm-body', 'Hi {first name}, my bulk words.')
    pg.wait_for_timeout(2200)
    check('O1', pg.input_value('#bm-body') == 'Hi {first name}, my bulk words.' and len(ev(pg, 'window.__sp', [])) == 0, 'Bulk email: typing while getting ready keeps the text, the AI does not write', pg.input_value('#bm-body')[:80])
    check('O1', (ev(pg, 'window.__bulk.state().C.ai') or {}).get('st') != 'busy', 'Bulk email: not left "busy" (Review and send works)')
    pg.close(); c.close()
    # Gmail reply
    c = ctx(); pg = page(c)
    pg.evaluate("window.__hdelay=900;(()=>{const S=window.__enq.state();S.sub='gdetail';S.id='gmeR';window.__enq.draw();})()"); pg.wait_for_timeout(300)
    if pg.locator('#gq-ai').count():
        pg.click('#gq-ai'); pg.wait_for_timeout(150)
        pg.fill('#gq-r-body', 'Thanks Robin, my reply.')
        pg.wait_for_timeout(2200)
        check('O1', pg.input_value('#gq-r-body') == 'Thanks Robin, my reply.' and len(ev(pg, 'window.__sp', [])) == 0, 'Gmail reply: typing while getting ready keeps the text, the AI does not write', pg.input_value('#gq-r-body')[:80])
    else:
        check('O1', False, 'Gmail reply composer not found')
    check('O1', not pg.errs, 'no page errors', pg.errs)
    pg.close(); c.close()

    # ---------------- O7: "$" in the names ----------------
    print('== O7')
    c = ctx(); pg = page(c)
    pg.evaluate(r"""(()=>{const s=window.__co.store();s.salesSettings.ai={on:true,company:"Cash $& Carry $1 Homes",rep:"Dee $' Dollar",instructions:'Act for {company} as {rep}.'};})()""")
    pr = ev(pg, "window.__aim.prompt(window.__co.store().enquiries[0],'first')", '') or ''
    check('O7', "Act for Cash $& Carry $1 Homes as Dee $' Dollar." in pr, 'enquiry AI prompt has the names as typed', pr[:120])
    pg.evaluate("window.__bulk.open(['A','B'])"); pg.wait_for_timeout(300)
    bp = ev(pg, 'window.__bulk.prompt()', '') or ''
    check('O7', "Write as" not in bp and "Act for Cash $& Carry $1 Homes as Dee $' Dollar." in bp, 'bulk AI prompt has the names as typed', bp[:120])
    pg.close(); c.close()

    # ---------------- O2 + O3: campaigns ----------------
    print('== O2')
    c = ctx(); pg = page(c)
    pg.evaluate(r"""(()=>{const s=window.__co.store();const now=new Date().toISOString();
      s.campaigns=[{id:'cmpOld',name:'Spring news',type:'custom',subject:'News for {first name}',body:'Hi {first name},\n\nNews.\n\n{rep}',footer:true,ev:null,sentAt:now,startedAt:now,by:'',
        recipients:[{enqId:'A',name:'Avery Quill',email:'avery@example.com',status:'sent',error:''},{enqId:'H',name:'Harper Fail',email:'fail@example.com',status:'failed',error:'Gmail did not send it'}]}];
      window.__bulk.setGap(40);window.__enq.state().sub='campaigns';window.__enq.draw();})()"""); pg.wait_for_timeout(300)
    pg.click('[data-act="bm-again"][data-id="cmpOld"]'); pg.wait_for_timeout(300)
    # "Who gets it?" -> All enquiries: a bigger group than the campaign had
    pg.evaluate("(()=>{const C=window.__bulk.state().C;C.ids=['H','B','C'];})()")
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(300)
    pg.click('#bm-go'); wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 10000); pg.wait_for_timeout(300)
    sent = sorted(x[2]['to'][0] for x in ev(pg, 'window.__calls', []) if x[0] == 'Gmail' and x[1] == 'send_message')
    camp = [x for x in ev(pg, 'window.__co.store().campaigns', []) if x['id'] == 'cmpOld'][0]
    R = {r['enqId']: r['status'] for r in camp['recipients']}
    check('O2', sent == ['blake@example.com', 'casey@example.com', 'fail@example.com'], 'everyone in the new group is emailed', sent)
    check('O2', R.get('B') == 'sent' and R.get('C') == 'sent' and R.get('H') == 'sent' and R.get('A') == 'sent', 'the new people are added to the campaign as sent', R)
    check('O2', not pg.errs, 'no page error', pg.errs)
    pg.close(); c.close()

    print('== O3')
    c = ctx(); pg = page(c)
    pg.evaluate("window.__bulk.open(['A','B'])"); pg.wait_for_timeout(300); pg.evaluate("document.querySelector('#comodal [data-act=\"bm-close\"]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("window.__es.persist()")  # the seeded enquiries are saved first: the run itself changes no enquiry
    wait(pg, "(s=>!s.changed&&!s.run&&!s.timer)(window.__es.state())", 10000); pg.wait_for_timeout(500); pg.evaluate("window.__pub0=window.__pub")
    pg.evaluate("window.__gfail={'avery@example.com':1,'blake@example.com':1};window.__bulk.setGap(40);window.__bulk.open(['A','B'])"); pg.wait_for_timeout(300)
    pg.click('[data-act="bm-type"][data-v="custom"]'); pg.wait_for_timeout(200)
    pg.fill('#bm-sub', 'Hello {first name}'); pg.fill('#bm-body', 'Hi {first name},\n\nNews.\n\n{rep}')
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(300)
    pg.click('#bm-go', timeout=5000); wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 10000)
    wait(pg, "window.__pub>window.__pub0&&(window.__html||'').includes('\"campaigns\"')", 6000); pg.wait_for_timeout(600)
    h = ev(pg, 'window.__html', '') or ''
    pc = store_of(h).get('campaigns') if TAG in h else None
    check('O3', bool(pc) and all(r['status'] == 'failed' for r in pc[-1]['recipients']), 'the all-failed campaign is saved for the team on its own', (pc or [None])[-1])
    check('O3', ev(pg, 'window.__es.state().changed') is False and ev(pg, 'window.__co.isDirty()') is False, 'no unsaved change left (Save for team not needed)', ev(pg, 'window.__co.isDirty()'))
    pg.close(); c.close()

    # ---------------- O4: Sync Gmail now after an unexpected error ----------------
    print('== O4')
    c = ctx(); pg = page(c)
    pg.evaluate("window.__gtBad=1")
    r = ev(pg, "window.__gq.sync().then(()=>'ok',e=>'rejected')", 'err')
    pg.wait_for_timeout(200)
    check('O4', ev(pg, 'window.__gq.state().busy') is False, 'after an unexpected error the sync is not left busy', r)
    pg.evaluate("window.__gtBad=0")
    n0 = len([x for x in ev(pg, 'window.__calls', []) if x[0] == 'Gmail' and x[1] == 'get_thread'])
    pg.evaluate("window.__gq.sync()"); pg.wait_for_timeout(800)
    n1 = len([x for x in ev(pg, 'window.__calls', []) if x[0] == 'Gmail' and x[1] == 'get_thread'])
    check('O4', n1 > n0 and ev(pg, 'window.__gq.state().busy') is False, 'the next sync runs', [n0, n1])
    pg.close(); c.close()

    # ---------------- O5: morning run on a view-only copy ----------------
    print('== O5')
    SB = os.path.join(OUT, 'mn-seed.html')
    subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SB], check=True, capture_output=True)
    hs = open(SB, encoding='utf-8').read(); x = hs.index(TAG) + len(TAG); y = hs.index('</script>', x); st = json.loads(hs[x:y])
    two = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    st['billing'].setdefault('settings', {})['replyCheck'] = {'on': False, 'time': '00:00', 'tz': 'America/Edmonton'}
    st['salesSettings'] = {'formId': 'FORMX', 'formName': 'Website form', 'checkOn': False, 'lastSync': two, 'importedAt': two, 'lastCheck': two}
    st['enquiries'] = []
    MN = os.path.join(OUT, 'mn.html'); open(MN, 'w', encoding='utf-8').write(hs[:x] + json.dumps(st).replace('<', '\\u003c') + hs[y:])
    zap = lambda pg: len([x for x in ev(pg, 'window.__calls', []) if x[0] == 'Zapier'])
    c = ctx(sales=False, extra="window.__pubMode='not_writer';")
    pg = page(c, MN, '#home', 5000, seed=False)
    z1 = zap(pg)
    check('O5', z1 == 0, 'view-only copy: the morning run reads nothing (Typeform calls: %d)' % z1)
    # the view-only copy's own changes are dropped (Discard / a new session): the marker is gone with them
    pg.evaluate("localStorage.removeItem('ec-calc5')"); pg.goto('file://' + MN + '#home'); pg.wait_for_timeout(5000)
    z2 = zap(pg)
    check('O5', z2 == 0, 'after a reload: still no morning run (Typeform calls: %d)' % z2)
    pg.close(); c.close()
    # an editor still gets it (save allowed)
    c = ctx(sales=False)
    pg = page(c, MN, '#home', 5000, seed=False)
    check('O5', zap(pg) > 0, 'a copy that can save still runs the morning check')
    pg.close(); c.close()

    # ---------------- O8: collapsed side menu ----------------
    print('== O8')
    MQ = r'''(()=>{const W=innerWidth,mw=W>=1100?parseFloat(getComputedStyle(document.body).paddingLeft)||0:0,eff=W-mw,bad=[];
      const simple=t=>!/^\s*screen/.test(t)&&t.indexOf(',')<0&&/width/.test(t)&&!t.replace(/\(\s*m(in|ax)-width\s*:\s*[\d.]+px\s*\)/g,'').replace(/\band\b/g,'').trim();
      const want=t=>{const mn=/\(\s*min-width\s*:\s*([\d.]+)px\s*\)/.exec(t),mx=/\(\s*max-width\s*:\s*([\d.]+)px\s*\)/.exec(t);return (!mn||eff>=+mn[1])&&(!mx||eff<=+mx[1]);};
      const walk=(A,B)=>{for(let i=0;i<A.length&&i<B.length;i++){const a=A[i],b=B[i];if(a.media&&b.media&&a.cssRules){const t=a.media.mediaText;
          if(simple(t)){const got=matchMedia(b.media.mediaText).matches;if(got!==want(t))bad.push(t+' -> '+b.media.mediaText);}
          if(!/^\s*screen/.test(t))walk(a.cssRules,b.cssRules);}else if(a.cssRules&&b.cssRules)walk(a.cssRules,b.cssRules);}};
      document.querySelectorAll('style').forEach(s=>{if(!s.sheet)return;try{const o=new CSSStyleSheet();o.replaceSync(s.textContent);walk(o.cssRules,s.sheet.cssRules);}catch(_){}});
      return {mw,eff,bad:bad.slice(0,6),n:bad.length};})()'''
    for w in (1150, 1250, 1330):
        for scheme in ('light', 'dark'):
            c = ctx(w=w, sales=False, scheme=scheme, extra="try{localStorage.setItem('ec-sb','1')}catch(_){};")
            pg = page(c, APP, '#budget', 1000, seed=False)
            r = ev(pg, MQ, {})
            check('O8', r.get('mw') == 72 and r.get('n') == 0, '%d %s, menu collapsed at load: rules match as at %s px' % (w, scheme, r.get('eff')), r)
            check('O8', ev(pg, 'document.documentElement.scrollWidth<=innerWidth'), '%d %s collapsed: no horizontal scroll' % (w, scheme))
            if scheme == 'light':
                pg.screenshot(path=os.path.join(OUT, 'o8-collapsed-%d.png' % w))
                pg.click('#sbtog'); pg.wait_for_timeout(300)
                r = ev(pg, MQ, {})
                check('O8', r.get('mw') == 232 and r.get('n') == 0, '%d menu opened: rules match as at %s px' % (w, r.get('eff')), r)
                pg.click('#sbtog'); pg.wait_for_timeout(300)
                r = ev(pg, MQ, {})
                check('O8', r.get('mw') == 72 and r.get('n') == 0, '%d menu collapsed again: rules match as at %s px' % (w, r.get('eff')), r)
                check('O8', not pg.errs, 'no page errors', pg.errs)
            pg.close(); c.close()
    for w in (375, 390, 768):
        c = ctx(w=w, sales=False, extra="try{localStorage.setItem('ec-sb','1')}catch(_){};"); pg = page(c, APP, '#budget', 900, seed=False)
        r = ev(pg, MQ, {})
        check('O8', r.get('n') == 0 and ev(pg, 'document.documentElement.scrollWidth<=innerWidth'), '%d: width rules unchanged, no horizontal scroll' % w, r)
        pg.close(); c.close()

    # ---------------- S13: Convert to project / Make it a project, then no Save for team ----------------
    print('== S13')
    for kind in ('form', 'gmail'):
        c1 = ctx(); a = page(c1)
        a.wait_for_timeout(1200); a.evaluate("window.__pub0=window.__pub")
        if kind == 'form':
            open_enq(a, 'B'); a.evaluate("window.__enq.convert('B')")
        else:
            a.evaluate("(()=>{const S=window.__enq.state();S.sub='gdetail';S.id='gmeR';window.__enq.draw();})()"); a.wait_for_timeout(300)
            a.click('[data-act="gq-proj"]')
        a.wait_for_timeout(300)
        ok = wait(a, "window.__pub>window.__pub0", 8000); a.wait_for_timeout(800)
        h = ev(a, 'window.__html', '') or ''
        s1 = store_of(h) if TAG in h else {}
        e1 = [e for e in (s1.get('enquiries') or []) if e['id'] == 'B'] if kind == 'form' else [e for e in ((s1.get('salesSettings') or {}).get('gmailEnquiries') or []) if e['id'] == 'gmeR']
        pid = e1[0].get('convertedProjectId') if e1 else None
        check('S13', ok and pid and any(p['id'] == pid for p in s1.get('projects', [])), kind + ': the published copy holds the Won enquiry AND its new project', [pid, [p['id'] for p in s1.get('projects', [])][-3:]])
        tst = ' | '.join(ev(a, "[...document.querySelectorAll('#toasts .toast span')].map(x=>x.textContent)", []))
        check('S13', 'saved for the team' in tst and 'unsaved change: fill' not in tst, kind + ': the message says both are saved', tst[-200:])
        PUB = os.path.join(OUT, 's13-%s.html' % kind); open(PUB, 'w', encoding='utf-8').write(h or open(APP, encoding='utf-8').read())
        # 2nd and 3rd person load the published page
        for who in (2, 3):
            cx = ctx(w=1300 if who == 2 else 390); b = page(cx, PUB, '#enq', 1200, seed=False)
            if kind == 'form':
                open_enq(b, 'B')
                conv = b.locator('[data-act="enq-convert"]').count(); opn = b.locator('[data-act="enq-proj"]').count()
            else:
                b.evaluate("(()=>{const S=window.__enq.state();S.sub='gdetail';S.id='gmeR';window.__enq.draw();})()"); b.wait_for_timeout(300)
                t = b.locator('[data-act="gq-proj"]').inner_text() if b.locator('[data-act="gq-proj"]').count() else ''
                conv = 1 if 'Make it a project' in t else 0; opn = 1 if 'Open project' in t else 0
            hasp = ev(b, "window.__co.store().projects.some(p=>p.id===%s)" % json.dumps(pid or ''))
            check('S13', conv == 0 and opn >= 1 and hasp, '%s: person %d sees Open project (not Convert), the project is there' % (kind, who), [conv, opn, hasp])
            check('S13', not b.errs, '%s person %d: no page errors' % (kind, who), b.errs)
            b.close(); cx.close()
        check('S13', not a.errs, kind + ': no page errors', a.errs)
        a.close(); c1.close()
    br.close()
print('ALL PASSED' if F == 0 else '%d FAILED' % F)
sys.exit(1 if F else 0)
