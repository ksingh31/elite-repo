"""sandbox: the app inside a locked-down frame (like the artifact frame on claude.ai, an opaque foreign origin).
usage: python3 tests/sandbox_test.py out/ALL-test.html
A hostile init script makes:
  - navigator.locks.request reject (SecurityError), BroadcastChannel throw when made, sessionStorage throw on any use,
  - the host `artifact` object a frozen object behind a Proxy that throws on any name it does not have, whose publish
    only works when called on that same object (this === the host object).
Checked (publish mode ok): the publish wrapper is in place, enquiry autosave publishes (window.__html has the change),
the enquiry backup sheet is written, Save for team works, client invoice autosave works, bulk send (mocked Gmail) is
logged and saved, the status line says Saved, no page errors.
d: the same with a frozen host object that answers undefined for unknown names.
Then publish rejects with {code:'conflict'} and with a generic Error: the right message, the enquiry kept on the device,
a conflict is not retried (the host reloads to the winner), a generic error is retried on its own and then saved.
All data is made up (example.com)."""
import sys, os, subprocess, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-sbseed.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
HOSTILE = r'''(()=>{
const deny=what=>{const e=new Error('Access to '+what+' is denied in this context.');e.name='SecurityError';return e;};
try{Object.defineProperty(navigator,'locks',{configurable:true,value:Object.freeze({request:()=>Promise.reject(deny('the Locks API')),query:()=>Promise.reject(deny('the Locks API'))})});}catch(e){window.__hostileErr=(window.__hostileErr||[]).concat('locks '+e);}
try{window.BroadcastChannel=function(){throw deny('BroadcastChannel');};}catch(e){window.__hostileErr=(window.__hostileErr||[]).concat('bc '+e);}
try{Object.defineProperty(window,'sessionStorage',{configurable:true,get(){throw deny('sessionStorage');}});}catch(e){window.__hostileErr=(window.__hostileErr||[]).concat('ss '+e);}
window.__pubMode='ok';window.__pubTries=0;window.__badThis=0;window.__unknown=[];
let HOST=null;
const target=Object.freeze({publish:async function(h){window.__pubTries++;
    if(this!==HOST){window.__badThis++;throw new TypeError('Illegal invocation');}
    await new Promise(r=>setTimeout(r,30));
    if(window.__pubMode==='conflict')throw {code:'conflict',message:'Someone else published first'};
    if(window.__pubMode==='error')throw new Error('Failed to fetch');
    window.__pub++;window.__html=h;}});
HOST=new Proxy(target,{get(t,k){if(k in t)return t[k];if(k==='then'||typeof k==='symbol')return undefined;window.__unknown.push(String(k));if(window.__hostLax)return undefined;throw new TypeError('artifact has no "'+String(k)+'"');},
  set(){throw new TypeError('artifact is read-only');},defineProperty(){throw new TypeError('artifact is read-only');}});
window.__host=HOST;
const u=window.claude.use;window.claude.use=n=>{if(n==='artifact')return Promise.resolve(HOST);
  return u(n).then(x=>{if(n!=='mcp'||!x)return x;return {callTool:async(s,t,i)=>{
    if(s==='Gmail'){window.__calls.push([s,t,JSON.parse(JSON.stringify(i))]);if(t==='send_message'){window.__gsent=(window.__gsent||0)+1;return {payload:{id:'m-'+window.__gsent,threadId:'t-'+window.__gsent}};}
      if(t==='get_thread')return {payload:{messages:[]}};return {payload:{threads:[]}};}
    if(s==='Zapier'){window.__calls.push([s,t,i]);return {payload:{}};}
    return x.callTool(s,t,i);}};});};})();'''
ENQ = r'''(()=>{const s=window.__co.store();const now=new Date().toISOString();
s.salesSettings=Object.assign({},s.salesSettings||{},{formId:'FORMX',lastSync:now,importedAt:now,team:[{id:'p1',name:'Rep One'}]});
const mk=(id,name,email)=>({id,source:'manual',responseId:'',createdAt:now,name,email,phone:'',address:'Lot '+id,projectType:'Custom home',budget:'',timeline:'',message:'',raw:null,status:'new',owner:'',nextFollowUp:'',lostReason:'',convertedProjectId:'',emails:[],notes:[],replies:[]});
s.enquiries=[mk('A','Avery Quill','avery@example.com'),mk('B','Blake Fenn','blake@example.com')];
window.__enq.state().sub='list';window.__enq.state().f='all';window.__enq.draw();})()'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def page(br, w=1300, app=SEED, h='#enq', pre=''):
    ctx = br.new_context(viewport={'width': w, 'height': 900})
    pg = ctx.new_page(); pg.errs = []; pg.cons = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('console', lambda m: pg.cons.append(m.text) if m.type in ('error', 'warning') else None)
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.add_init_script("try{localStorage.setItem('ec-enq-mode','sales');localStorage.setItem('ec-enq-list','list')}catch(_){}")
    if pre: pg.add_init_script(pre)
    pg.add_init_script(INIT); pg.add_init_script(HOSTILE)
    pg.goto('file://' + app + h); pg.wait_for_timeout(1200)
    return pg
def wait(pg, js, ms=10000):
    for _ in range(ms // 150):
        if pg.evaluate(js): return True
        pg.wait_for_timeout(150)
    return bool(pg.evaluate(js))
def idle(pg, ms=20000):
    calm = 0
    for _ in range(ms // 150):
        b = pg.evaluate("window.__es.busy()||window.__is.queued()||window.__ia.busy()")
        calm = 0 if b else calm + 1
        if calm >= 4: break
        pg.wait_for_timeout(150)
line = lambda pg: pg.evaluate("(()=>{const e=document.querySelector('#v-enq .es-st');return e?e.innerText:''})()")
html_has = lambda pg, s: pg.evaluate("(s=>(window.__html||'').includes(s))", s)
def add_enq(pg, eid, name):
    pg.evaluate("((id,n)=>{const s=window.__co.store();s.enquiries.push({id,source:'manual',responseId:'',createdAt:new Date().toISOString(),name:n,email:id.toLowerCase()+'@example.com',phone:'',address:'',projectType:'',budget:'',timeline:'',message:'',raw:null,status:'new',owner:'',nextFollowUp:'',lostReason:'',convertedProjectId:'',emails:[],notes:[],replies:[]});window.__es.persist();window.__enq.draw();})('%s','%s')" % (eid, name))

with sync_playwright() as p:
    br = p.chromium.launch()
    # ======== a: everything allowed by the app is denied by the frame; publish works
    pg = page(br)
    hostile = pg.evaluate("""(()=>{const r={};try{sessionStorage.getItem('x');r.ss='open';}catch(e){r.ss=e.name;}
      try{new BroadcastChannel('x');r.bc='open';}catch(e){r.bc=e.name;}r.err=window.__hostileErr||[];return r;})()""")
    lk = pg.evaluate("navigator.locks.request('x',()=>1).then(()=>'open',e=>e.name)")
    check(hostile['ss'] == 'SecurityError' and hostile['bc'] == 'SecurityError' and lk == 'SecurityError' and not hostile['err'], 'a hostile frame in place: sessionStorage, BroadcastChannel and Web Locks all denied %s %s' % (hostile, lk))
    check(pg.evaluate("(()=>{try{window.__host.nope;return 'open'}catch(e){return 'throws'}})()") == 'throws', 'a host artifact object refuses unknown names')
    pg.evaluate('window.__unknown=[]')
    check(wait(pg, 'window.__sync.wrapped()'), 'a publish wrapper installed on the frozen host object')
    pg.evaluate(ENQ); pg.wait_for_timeout(200)
    add_enq(pg, 'SB1', 'Sandbox Person')
    check(wait(pg, "(window.__html||'').includes('Sandbox Person')", 12000), 'a enquiry autosave published (window.__html has the new enquiry, %d tries)' % pg.evaluate('window.__pubTries'))
    idle(pg)
    check('Saved' in line(pg), 'a status line says Saved (%r)' % line(pg))
    check(pg.evaluate('window.__badThis') == 0 and not pg.evaluate('window.__unknown'), 'a publish always called on the host object, no unknown names asked (%s)' % pg.evaluate('window.__unknown'))
    check(any('without the tab lock' in c for c in pg.cons), 'a lock denied: saved directly and said so in the console')
    # the Enquiries backup sheet is written through the mocked Sheets connector
    check(wait(pg, "window.__es.state().bk==='ok'", 20000), 'a enquiry backup sheet written (%s)' % pg.evaluate('window.__es.state().bk'))
    # Save for team (a project change)
    p0 = pg.evaluate('window.__pub')
    pg.evaluate("(()=>{const s=window.__co.store();s.projects[0].name=s.projects[0].name+' SBX';window.__is.persist();})()")
    check(pg.evaluate('window.__co.isDirty()'), 'a project change is an unsaved change')
    pg.evaluate("location.hash='#budget'"); pg.wait_for_timeout(400)
    nb = pg.locator('#nbar [data-act="save"]').first
    check(nb.is_visible(), 'a Save for team button shown in the unsaved-changes bar')
    nb.click()
    check(wait(pg, "!window.__co.isDirty()&&(window.__html||'').includes(' SBX')", 12000) and pg.evaluate('window.__pub') > p0, 'a Save for team published (publishes %d -> %d)' % (p0, pg.evaluate('window.__pub')))
    # client invoice autosave
    p0 = pg.evaluate('window.__pub')
    pg.evaluate("(()=>{const s=window.__co.store();s.billing.settings.co=s.billing.settings.co||{};s.billing.settings.co.phone='555-0199';window.__is.persist();})()")
    check(wait(pg, "(window.__html||'').includes('555-0199')", 12000) and pg.evaluate('window.__pub') > p0, 'a client invoice autosave published')
    idle(pg)
    # bulk send with mocked Gmail
    pg.evaluate("location.hash='#enq'"); pg.wait_for_timeout(300); pg.evaluate('window.__bulk.setGap(40)')
    pg.evaluate("window.__bulk.open(['A','B'])"); pg.wait_for_timeout(300)
    pg.click('[data-act="bm-type"][data-v="custom"]'); pg.wait_for_timeout(100)
    pg.fill('#bm-sub', 'Sandbox news'); pg.fill('#bm-body', 'Hi {first name}, a short note.'); pg.wait_for_timeout(250)
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(200); pg.click('#bm-go')
    check(wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 15000), 'a bulk run finished')
    sent = [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'send_message']
    check(len(sent) == 2, 'a bulk sent 2 emails through Gmail (%d)' % len(sent))
    check(wait(pg, "(window.__html||'').includes('Sandbox news')&&(window.__html||'').includes('\"kind\":\"bulk\"')", 15000), 'a bulk emails saved for the team')
    pg.keyboard.press('Escape'); idle(pg, 30000)
    em = [c for c in pg.evaluate('window.__calls') if c[0] == 'Google Sheets' and c[1] == 'update_values' and c[2]['range'].startswith("'Emails sent'")]
    check(em and em[-1][2]['values'][0][-1] == 'Campaign' and any('Sandbox news' in json.dumps(r) for r in em[-1][2]['values']), 'a Emails sent tab backed up with the Campaign column')
    check('Saved' in line(pg), 'a status line says Saved after bulk (%r)' % line(pg))
    check(not pg.errs, 'a no page errors %s' % pg.errs[:3])
    pg.context.close()

    # ======== b: publish rejects with {code:'conflict'}
    pg = page(br); pg.evaluate(ENQ); pg.wait_for_timeout(200)
    pg.evaluate("window.__pubMode='conflict'")
    add_enq(pg, 'SB2', 'Conflict Person')
    check(wait(pg, "window.__es.state().st==='fail'", 12000), 'b conflict: save failed')
    st = pg.evaluate('window.__es.state()')
    check('same time' in st['err'], 'b conflict message: %r' % st['err'])
    check(pg.evaluate("(localStorage.getItem('ec-calc5')||'').includes('Conflict Person')") and any(e['id'] == 'SB2' for e in pg.evaluate('window.__co.store().enquiries')), 'b enquiry kept on this device (draft) and in the page')
    n = pg.evaluate('window.__pubTries'); pg.wait_for_timeout(6500)
    check(pg.evaluate('window.__pubTries') == n, 'b conflict not retried on its own (the host reloads to the winner)')
    check(not pg.errs, 'b no page errors %s' % pg.errs[:3])
    pg.context.close()

    # ======== c: publish rejects with a generic error, then works again
    pg = page(br); pg.evaluate(ENQ); pg.wait_for_timeout(200)
    pg.evaluate("window.__pubMode='error'")
    add_enq(pg, 'SB3', 'Retry Person')
    check(wait(pg, "window.__es.state().st==='fail'", 12000), 'c generic error: save failed')
    st = pg.evaluate('window.__es.state()')
    check('kept on this device and saved again in a moment' in st['err'], 'c generic error message: %r' % st['err'])
    check(any('[enqsave] enquiry save failed:' in c and 'Failed to fetch' in c for c in pg.cons), 'c the real error is in the console')
    check(pg.evaluate("(localStorage.getItem('ec-calc5')||'').includes('Retry Person')"), 'c enquiry kept on this device (draft)')
    check(not html_has(pg, 'Retry Person'), 'c nothing published yet')
    pg.evaluate("window.__pubMode='ok'")
    check(wait(pg, "(window.__html||'').includes('Retry Person')", 12000), 'c retried on its own and saved (%d tries)' % pg.evaluate('window.__pubTries'))
    idle(pg)
    check('Saved' in line(pg) and pg.evaluate('window.__es.state().st') == 'saved', 'c status line says Saved again (%r)' % line(pg))
    check(not pg.errs, 'c no page errors %s' % pg.errs[:3])
    pg.context.close()

    # ======== d: a frozen host object that answers undefined for unknown names (the Proxy-invariant case:
    # a Proxy over a frozen object must return the object's own publish, so the old wrapper made every publish throw)
    pg = page(br, pre='window.__hostLax=true'); pg.evaluate(ENQ); pg.wait_for_timeout(200)
    check(wait(pg, 'window.__sync.wrapped()'), 'd wrapper installed on a lax frozen host object')
    add_enq(pg, 'SB4', 'Frozen Person')
    check(wait(pg, "(window.__html||'').includes('Frozen Person')", 12000) and pg.evaluate('window.__badThis') == 0, 'd enquiry autosave published through the wrapper')
    idle(pg)
    check('Saved' in line(pg) and not pg.errs, 'd status line says Saved, no page errors (%r)' % line(pg))
    pg.context.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
