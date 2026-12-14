"""enqsave: enquiries save for the team on their own, back up to the app's own "Enquiries backup" Google Sheet,
full Typeform import with paging, status history, and the failure scenarios.
usage: python3 tests/enqsave_test.py out/ALL-test.html
Mocked connectors (all data made up, example.com): Zapier Typeform lookup_responses in the real result shape
({results:[{responses:[{id,submitted_at,all_responses,field_*}]}]}, newest first, size/since/until, at most 100 per page),
Gmail send_message/get_thread/search_threads, Google Drive search_files/create_file with parents, Google Sheets (tests/mock_init.js).
a  first open: automatic full import (paging, dedupe, all answers, progress), saved, backed up (5 tabs), sheet id in salesSettings
b  re-run import: no duplicates; Typeform not connected; connectors missing
c  status change / owner typing (2 s) / note / draft / reply check + gone quiet: each saved, status history kept
d  send: saved at once, only enquiries (unrelated change stays unsaved), Emails sent tab, Discard keeps it
e  two quick sends; send ok but save fails (pending record, reload, nothing lost); host reload after a save comes back
f  convert to project: enquiry saved, project stays an unsaved change; Discard clears the link with a note
g  Sheets write fails mid-way -> Retry; reload during a backup -> resumes; sheet deleted -> new one + message
h  very long message (cut in the sheet only), special characters, formulas
i  375/390/768/1300 light + dark: status line, cards, no sideways scroll, 44 px taps"""
import sys, os, json, datetime as dt
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
PUBF = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-espub.html'))
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/enqsave'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
WRAP = r'''(()=>{window.__drive=JSON.parse(sessionStorage.getItem('__drive')||'[]');window.__gone=[];window.__threads={};window.__gsent=0;window.__tfN=window.__tfN||0;window.__tfDelay=window.__tfDelay||0;window.__bkDelay=0;
const Q={Fq01:'Are you looking to build a new custom home or do an extensive renovation?',Fq02:"If you're building new, do you already have a lot or are you still searching?",Fq03:"What's your overall budget range?",
  Fq04:'What communities or areas are you considering? (optional)',Fq05:'When are you hoping to start your project?',Fq06:'Please share your name.',
  Fq07:'What is your email address?',Fq08:'What is your phone number?',Fq09:'How did you hear about Example Homes?'};
function tf(n){const L=[],b=Date.parse('2026-11-28T12:00:00Z');for(let i=0;i<n;i++){const f={Fq06:'Test Person '+i,Fq07:'person'+i+'@example.com',Fq08:'555-01'+String(i).padStart(3,'0'),
    Fq01:i%2?'Renovation':'New Build',Fq03:'$1M – $1.5M',Fq05:'Immediately',Fq09:'Google search'};
  if(i%2===0)f.Fq02='I already have land';if(i%3===0)f.Fq04='Sampletown';
  const r={id:'resp-'+String(i).padStart(4,'0'),submitted_at:new Date(b-i*77760000).toISOString().slice(0,19)+'Z',time_to_complete:'00:00:48',form_id:'FORMX',var_score:0,
    all_responses:Object.keys(Q).filter(k=>f[k]!=null).map(k=>'### '+Q[k]+'\n\n'+f[k]).join('\n\n\n')};Object.keys(f).forEach(k=>{r['field_'+k]=f[k];});L.push(r);}return L;}
window.__tfMk=tf;
const u=window.claude.use;window.claude.use=n=>{if(n==='mcp'&&window.__noMcp)return Promise.resolve(null);return u(n).then(x=>{if(!x)return x;
  if(n==='artifact'){const p=x.publish;return {publish:async h=>{if(window.__pubFail){await new Promise(r=>setTimeout(r,50));throw {code:'network_error'};}return p(h);}};}
  if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Zapier'){window.__calls.push([s,t,i]);if(window.__tfDelay)await new Promise(r=>setTimeout(r,window.__tfDelay));if(window.__zapFail)throw {code:window.__zapFail,message:window.__zapFail};
    if(t==='inspect_zapier_actions')return {payload:{content:[{type:'text',text:JSON.stringify([{app:'Typeform',actions:[{key:'lookup_responses',params:[{key:'formId',dynamic_enum_values:window.__twoForms?[{value:'FORMX',label:'Website form'},{value:'FORMY',label:'Display home sign-up'}]:[{value:'FORMX',label:'Website form'}]}]}]}])}]}};
    if(t==='execute_zapier_read_action'){const P=i.params||{};if(!window.__tfAll)window.__tfAll=tf(window.__tfN);
      let L=window.__tfAll.filter(r=>(!P.until||r.submitted_at<=P.until)&&(!P.since||r.submitted_at>=P.since)).sort((a,b)=>b.submitted_at.localeCompare(a.submitted_at)).slice(0,Math.min(+P.size||25,100));
      return {payload:{results:[{responses:L}]}};}
    return {payload:{}};}
  if(s==='Gmail'){window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:window.__gmFail,message:window.__gmFail};
    if(t==='send_message'){window.__gsent++;const th=i.replyThreadId||('th-'+window.__gsent);const id='m-out-'+window.__gsent;(window.__threads[th]=window.__threads[th]||[]).push({id,sender:'sales@example.com',labelIds:['SENT'],date:new Date().toISOString(),subject:i.subject,plaintextBody:i.body});return {payload:{id,threadId:th}};}
    if(t==='get_thread')return {payload:{id:i.threadId,messages:window.__threads[i.threadId]||[]}};
    if(t==='search_threads')return {payload:{threads:[]}};return {payload:{}};}
  if(s==='Google Drive'){const q=String(i.query||''),par=(q.match(/parentId = '([^']*)'/)||[])[1],ti=(q.match(/title = '((?:[^'\\]|\\.)*)'/)||[])[1],mi=(q.match(/mimeType = '([^']*)'/)||[])[1];
    if(t==='search_files'){window.__calls.push([s,t,i]);const fs=window.__drive.filter(f=>(!par||f.parent===par)&&(!ti||f.title===ti.replace(/\\'/g,"'"))&&(!mi||f.mime===mi)&&!window.__gone.includes(f.id));return {payload:{files:fs.map(f=>({id:f.id,title:f.title}))}};}
    if(t==='create_file'){window.__calls.push([s,t,i]);const r={payload:{id:'DRV'+Date.now().toString(36)+Math.random().toString(36).slice(2,6)}};window.__drive.push({id:r.payload.id,title:i.title,parent:i.parentId,mime:i.contentMimeType});sessionStorage.setItem('__drive',JSON.stringify(window.__drive));return r;}}
  if(s==='Google Sheets'){if(window.__gone.includes(i.spreadsheetId)){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'Requested entity was not found.'};}
    if(t==='update_values'&&window.__bkDelay)await new Promise(r=>setTimeout(r,window.__bkDelay));
    if(t==='update_values'&&window.__shFailTab&&String(i.range).startsWith("'"+window.__shFailTab+"'")){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'Invalid request: simulated failure'};}}
  return x.callTool(s,t,i);}};});};})();'''

# Google's grid rules (added for the live "exceeds grid limits" failure): each tab has rowCount x columnCount (new tab 1000 x 26);
# update_values grows the grid like Google does; appendDimension grows it; batch_clear_values outside the grid is refused with
# Google's exact message; cleared cells are removed from window.__cells. window.__shErr = {tool, err} or {tool, res} injects errors.
GRID = r"""(()=>{window.__grid={};window.__clears=[];window.__shErr=null;const G=(id,t)=>window.__grid[id+'|'+t]||(window.__grid[id+'|'+t]={r:1000,c:26});
const cn=s=>{let n=0;for(const ch of s)n=n*26+ch.charCodeAt(0)-64;return n;};
const pr=a=>{const m=String(a).match(/^'?(.*?)'?!([A-Z]+)(\d*):([A-Z]+)(\d*)$/);return m&&{t:m[1].replace(/''/g,"'"),c1:cn(m[2]),r1:m[3]?+m[3]:1,c2:cn(m[4]),r2:m[5]?+m[5]:null};};
const title=(id,sid)=>{const b=window.__books[id];const x=b&&b.tabs.find(z=>z.sheetId===sid);return x&&x.title;};
const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp'||!x)return x;return {callTool:async(s,t,i)=>{
  if(s==='Google Sheets'){const id=i.spreadsheetId||'';const E=window.__shErr;
    if(E&&E.tool===t&&(E.n==null||E.n-->0)){window.__calls.push([s,t,i]);if(E.res)return E.res;throw E.err;}
    if(t==='batch_clear_values'){window.__calls.push([s,t,i]);(i.ranges||[]).forEach((a,k)=>{const q=pr(a),g=q&&G(id,q.t);
        if(!q)throw {code:'tool_error',message:'Unable to parse range: '+a};
        if(q.c2>g.c||(q.r2||0)>g.r)throw {code:'tool_error',message:'Invalid range['+k+']: Range ('+String(a).replace(/'/g,'')+') exceeds grid limits. Max rows: '+g.r+', max columns: '+g.c+'.'};});
      (i.ranges||[]).forEach(a=>{const q=pr(a),pre=id+"|'"+q.t+"'|";window.__clears.push(a);Object.keys(window.__cells).forEach(k=>{if(!k.startsWith(pre))return;const r=+k.slice(pre.length);
        if(r<q.r1||(q.r2&&r>q.r2))return;if(q.c1===1)delete window.__cells[k];else window.__cells[k]=window.__cells[k].slice(0,q.c1-1);});});return {payload:{}};}
    if(t==='update_values'){const q=pr(i.range);if(q){const g=G(id,q.t);
      const bk=window.__books[id];if(window.__strictGrid&&bk&&!bk.tabs.some(z=>z.title===q.t)){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'Unable to parse range: '+i.range};}
      if(window.__strictGrid&&(q.c2>g.c||(q.r2||0)>g.r)){window.__calls.push([s,t,i]);throw {code:'tool_error',message:'Invalid range: Range ('+String(i.range).replace(/'/g,'')+') exceeds grid limits. Max rows: '+g.r+', max columns: '+g.c+'.'};}
      g.c=Math.max(g.c,q.c2);g.r=Math.max(g.r,q.r2||0);}}
    if(t==='update_spreadsheet'){const r=await x.callTool(s,t,i);(i.requests||[]).forEach(q=>{if(q.addSheet)G(id,q.addSheet.properties.title);
        if(q.appendDimension){const a=q.appendDimension,g=G(id,title(id,a.sheetId));if(a.dimension==='COLUMNS')g.c+=a.length;else g.r+=a.length;}});return r;}
    if(t==='get_spreadsheet'){const r=await x.callTool(s,t,i);(r.payload.sheets||[]).forEach(z=>{const g=G(id,z.properties.title);z.properties.gridProperties={rowCount:g.r,columnCount:g.c};});return r;}}
  return x.callTool(s,t,i);}};});})();"""
# how many Sheets calls are in flight at once (one backup at a time: never more than 1)
INF = r"""(()=>{window.__inf=0;window.__maxInf=0;const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp'||!x)return x;return {callTool:async(s,t,i)=>{
  if(s!=='Google Sheets')return x.callTool(s,t,i);window.__inf++;window.__maxInf=Math.max(window.__maxInf,window.__inf);try{return await x.callTool(s,t,i);}finally{window.__inf--;}}};});})();"""
F = 0
def check(c, msg, extra=None):
    global F
    print(('ok   ' if c else 'FAIL ') + msg + ('  ' + str(extra)[:300] if (not c and extra is not None) else ''))
    if not c: F += 1
def page(br, w=1300, scheme='light', h='#enq', n=3, pre=''):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.add_init_script('window.__tfN=%d;%s' % (n, pre)); pg.add_init_script(INIT); pg.add_init_script(WRAP); pg.add_init_script(GRID); pg.add_init_script(INF)
    pg.cons = []; pg.on('console', lambda m: pg.cons.append(m.text) if m.type == 'error' else None)
    if scheme == 'dark': pg.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
    pg.goto('file://' + APP + h); pg.wait_for_timeout(900)
    return pg
def idle(pg, ms=20000):
    calm = 0
    for _ in range(ms // 150):
        b = pg.evaluate("window.__es.busy()||window.__is.queued()||window.__ia.busy()")
        calm = 0 if b else calm + 1
        if calm >= 4: break
        pg.wait_for_timeout(150)
    pg.wait_for_timeout(100)
pub = lambda pg: pg.evaluate('window.__pub')
dirty = lambda pg: pg.evaluate('window.__co.isDirty()')
enqs = lambda pg: pg.evaluate('window.__co.store().enquiries||[]')
saved = lambda pg: json.loads(pg.evaluate("window.__html.match(/<script id=\"store\" type=\"application\\/json\">([\\s\\S]*?)<\\/script>/)[1]").replace('\\u003c', '<'))
line = lambda pg: pg.evaluate("(()=>{const e=document.querySelector('#v-enq .es-st');return e?e.innerText:''})()")
calls = lambda pg, s=None, t=None: [c for c in pg.evaluate('window.__calls') if (s is None or c[0] == s) and (t is None or c[1] == t)]
def cells(pg, sid, tab):
    c = pg.evaluate('window.__cells'); out = {}
    for k, v in c.items():
        a, t, r = k.split('|')
        if a == sid and t == "'" + tab + "'": out[int(r)] = v
    return [out[r] for r in sorted(out)]
def cells_wait(pg, sid, tab, ms=30000):
    # slower CI machines: wait until the tab has been written (and stopped changing) before reading it
    last = None
    for _ in range(ms // 250):
        cur = cells(pg, sid, tab)
        if cur and cur == last: return cur
        last = cur; pg.wait_for_timeout(250)
    return last or []
def sheet_id(pg): return (pg.evaluate('window.__co.store().salesSettings||{}').get('backup') or {}).get('sheet')
def open_enq(pg, eid):
    pg.evaluate("(id=>{const S=window.__enq.state();S.sub='detail';S.id=id;window.__enq.draw();})('%s')" % eid); pg.wait_for_timeout(150)
def send(pg, eid, body=None):
    open_enq(pg, eid); pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(200)
    if body is not None: pg.fill('#enq-m-body', body)
    pg.click('[data-act="enq-mgo"]')
def nbar_discard(pg):
    pg.locator('#nbar [data-act="nb-discard"]').click(); pg.wait_for_timeout(150); pg.locator('#qmok').click(); pg.wait_for_timeout(700)
def project_change(pg):
    pg.evaluate("(()=>{const s=window.__co.store();s.projects[0].name=s.projects[0].name+' (renamed)';window.__es.persist();})()")

with sync_playwright() as p:
    br = p.chromium.launch()
    # ======== a: first open -> automatic full import with paging, saved, backed up
    pg = page(br, n=340, pre='window.__tfDelay=400;')
    seen = set()
    for _ in range(60):
        t = pg.evaluate("window.__es.state().impMsg||''")
        if t: seen.add(t)
        if pg.evaluate('!window.__enq.state().busy.sync') and len(seen) > 1: break
        pg.wait_for_timeout(100)
    check(any(s.startswith('Imported 100') for s in seen) and any(s.startswith('Imported 200') for s in seen), 'a progress shown while importing %s' % sorted(seen)[:3])
    pg.evaluate('window.__tfDelay=0'); idle(pg, 40000)
    E = enqs(pg)
    check(len(E) == 340 and len({e['responseId'] for e in E}) == 340, 'a all 340 Typeform answers imported, no duplicates (%d)' % len(E))
    zc = [c[2]['params'] for c in calls(pg, 'Zapier', 'execute_zapier_read_action')]
    check(len(zc) >= 4 and all(c['size'] == 1000 for c in zc) and 'until' not in zc[0] and all('until' in c for c in zc[1:]) and all('since' not in c for c in zc), 'a paged with size 1000 and until (%d pages)' % len(zc))
    check(all(c['formId'] == 'FORMX' for c in zc) and calls(pg, 'Zapier', 'inspect_zapier_actions'), 'a the only Typeform form was picked on its own (inspect_zapier_actions)')
    S = pg.evaluate('window.__co.store().salesSettings')
    check(S.get('formId') == 'FORMX' and S.get('formName') == 'Website form' and S.get('importedAt') and S.get('importN') == 340 and S.get('lastSync'), 'a salesSettings: form, importedAt, importN 340, lastSync')
    e0 = next(e for e in E if e['responseId'] == 'resp-0000')
    check(e0['name'] == 'Test Person 0' and e0['email'] == 'person0@example.com' and e0['phone'] == '555-01000' and e0['projectType'] == 'New Build'
          and e0['budget'] == '$1M – $1.5M' and e0['timeline'] == 'Immediately' and e0['address'] == 'Sampletown' and e0.get('lotStatus') == 'I already have land' and e0.get('heardAbout') == 'Google search',
          'a answers mapped by question wording (no ids): %s' % {k: e0.get(k) for k in ('name', 'phone', 'projectType', 'budget', 'address', 'timeline', 'lotStatus', 'heardAbout')})
    tt = {a['title']: a['value'] for a in e0['raw']['answers']}
    check(tt.get("If you're building new, do you already have a lot or are you still searching?") == 'I already have land' and tt.get('How did you hear about Example Homes?') == 'Google search' and len(tt) == 9, 'a every answer kept in raw with its question title (%d)' % len(tt))
    e1 = next(e for e in E if e['responseId'] == 'resp-0001')
    check(not any(a['key'] == 'field_Fq02' for a in e1['raw']['answers']) and e1['address'] == '' and e1.get('lotStatus') == '', 'a optional questions missing from a response are simply missing')
    old = next(e for e in E if e['responseId'] == 'resp-0300')
    check(old['nextFollowUp'] == '' and e0['nextFollowUp'] != '', 'a old answers are not "follow-up due today"; recent ones are')
    check(pub(pg) >= 1 and not dirty(pg), 'a imported enquiries saved for the team (publish %d, dirty %s)' % (pub(pg), dirty(pg)))
    sv = saved(pg)
    check(len(sv.get('enquiries', [])) == 340, 'a the team copy holds all 340')
    BF = pg.evaluate("document.documentElement.outerHTML.match(/BACKUP_FOLDER='([^']+)'/)[1]")
    D = pg.evaluate('window.__drive'); sid = sheet_id(pg)
    fo = [f for f in D if f['title'] == 'Enquiries' and f['parent'] == BF]; sh = [f for f in D if f['id'] == sid]
    check(len(fo) == 1 and len(sh) == 1 and sh[0]['title'] == 'Enquiries backup' and sh[0]['parent'] == fo[0]['id'], 'a "Enquiries backup" sheet made in a new "Enquiries" folder in the backup folder')
    check(sv['salesSettings'].get('backup', {}).get('sheet') == sid, 'a sheet id saved in salesSettings.backup (team copy)')
    tabs = [t['title'] for t in pg.evaluate("window.__books['%s'].tabs" % sid)]
    check(tabs == ['Enquiries', 'Emails sent', 'Replies', 'Status history', 'Gmail enquiries', 'Read me'], 'a tabs %s' % tabs)  # gmenq adds the Gmail enquiries tab
    en = cells_wait(pg, sid, 'Enquiries')
    check(len(en) == 341 and 'Form: How did you hear about Example Homes?' in en[0] and 'Lot status' in en[0] and 'Typeform response id' in en[0] and 'Converted project' in en[0], 'a Enquiries tab: header + 340 rows, form answers as columns')
    r0 = next(r for r in en if r and r[0] == e0['id']); hdr = en[0]
    check(r0[hdr.index('Email')] == 'person0@example.com' and r0[hdr.index("Form: If you're building new, do you already have a lot or are you still searching?")] == 'I already have land' and r0[hdr.index('How they heard about us')] == 'Google search' and r0[hdr.index('Status')] == 'New', 'a row has the details and raw answers')
    rd = cells(pg, sid, 'Read me')
    check(rd and rd[0][0] == 'Enquiries backup' and any('Enquiries: 340' in (r[0] if r else '') for r in rd), 'a Read me written')
    sh_writes = [c for c in calls(pg, 'Google Sheets') if c[1] in ('update_values', 'batch_clear_values', 'update_spreadsheet')]
    check(all(c[2]['spreadsheetId'] == sid for c in sh_writes), 'a every Sheets write went to the Enquiries backup sheet only')
    check('Saved · backed up' in line(pg), 'a status line: %r' % line(pg))
    pg.screenshot(path=SHOTS + '/list-after-import-1300.png')
    # ======== b: re-run import: no duplicates
    pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(200)
    lk = pg.locator('#v-enq .es-bkline a.es-link')
    check(lk.count() == 1 and sid in lk.get_attribute('href') and 'Backed up to Google Drive' in pg.locator('#v-enq .es-bkline').inner_text(), 'b settings: "Backed up to Google Drive · Open sheet"')
    p0 = pub(pg)
    pg.click('[data-act="es-import"]'); pg.wait_for_timeout(300); idle(pg, 30000)
    check(len(enqs(pg)) == 340 and 'Nothing was added twice' in pg.locator('#v-enq .es-imp').inner_text(), 'b running Import again adds nothing (%r)' % pg.locator('#v-enq .es-imp').inner_text())
    check(pub(pg) <= p0 + 1, 'b no extra enquiry changes to save')
    pg.screenshot(path=SHOTS + '/settings-1300.png', full_page=True)
    mp = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#v-enq select[data-map]')].map(s=>[s.dataset.map,s.options[s.selectedIndex].text]))")
    check(mp.get('name', '').startswith('Please share your name.') and '(matched by wording)' in mp.get('name', '') and mp.get('lotStatus', '').startswith("If you're building new")
          and mp.get('heardAbout', '').startswith('How did you hear') and mp.get('address', '').startswith('What communities') and mp.get('message', '') == 'No question matches (pick one)', 'b Field mapping shows the questions actually used %s' % mp)
    check('Guess for me' not in pg.locator('#v-enq').inner_text(), 'b no "Guess for me" left in the table')
    pg.select_option('#enq-map-address', 'field_Fq02'); pg.wait_for_timeout(300)
    check(pg.evaluate('window.__co.store().salesSettings.fieldMap.address') == 'field_Fq02' and not pg.locator('#enq-map-address option:checked').inner_text().endswith('(matched by wording)'), 'b a picked question is saved and shown as picked')
    pg.select_option('#enq-map-address', ''); pg.wait_for_timeout(300)
    # Typeform not connected
    n0 = len(enqs(pg)); pg.evaluate("window.__zapFail='server_not_connected'"); pg.click('[data-act="es-import"]'); pg.wait_for_timeout(500)
    check('not connected' in pg.locator('#v-enq .es-imp').inner_text() and len(enqs(pg)) == n0 and 'Connect Typeform in Zapier' in pg.locator('#v-enq').inner_text(), 'b Typeform not connected: message, nothing changed')
    pg.evaluate("window.__zapFail=null")
    # a sync after the import asks only for recent answers
    pg.evaluate("window.__tfAll.unshift(Object.assign(window.__tfMk(1)[0],{id:'resp-new',submitted_at:new Date().toISOString().slice(0,19)+'Z'}))")
    pg.click('#v-enq [data-act="enq-sync"]'); pg.wait_for_timeout(500); idle(pg)
    zc = calls(pg, 'Zapier', 'execute_zapier_read_action')[-1][2]['params']
    check('since' in zc and len(enqs(pg)) == 341 and not dirty(pg), 'b later Sync asks since the last sync, adds the new one and saves it')
    check(not pg.errs, 'a/b no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ======== b1: two forms in Typeform: none is picked, nothing imported
    pg = page(br, pre='window.__twoForms=true;'); pg.wait_for_timeout(800)
    check(not (pg.evaluate('window.__co.store().salesSettings||{}').get('formId')) and 'No enquiries yet' in pg.locator('#v-enq').inner_text() and not calls(pg, 'Zapier', 'execute_zapier_read_action'), 'b1 two forms: no form picked, nothing imported')
    check(len(pg.evaluate('window.__co.store().salesSettings.forms')) == 2, 'b1 both forms offered in the picker')
    pg.context.close()

    # ======== b2: connectors missing (no mcp): saves still work, backup waits
    pg = page(br, pre='window.__noMcp=true;')
    pg.click('#v-enq [data-act="enq-add"] >> nth=0'); pg.wait_for_timeout(200)
    pg.fill('#enq-a-name', 'Hand Added'); pg.fill('#enq-a-email', 'hand@example.com'); pg.click('[data-act="enq-asave"]'); pg.wait_for_timeout(900); idle(pg)
    check(pub(pg) == 1 and not dirty(pg) and 'Hand Added' in pg.evaluate('window.__html'), 'b2 no connectors: an enquiry added by hand is still saved for the team')
    check(line(pg).strip() == 'Enquiries saved', 'b2 status line: %r' % line(pg))
    pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(200)
    check('isn’t connected here' in pg.locator('#v-enq .es-bkline').inner_text(), 'b2 settings says Google Drive is not connected here')
    pg.click('[data-act="es-import"]'); pg.wait_for_timeout(300)
    check('not available here' in pg.locator('#v-enq .es-imp').inner_text(), 'b2 import: connectors not available, nothing synced')
    check(not pg.errs, 'b2 no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ======== c/d/f/h: status, typing, note, draft, check, send, Discard, convert, long text
    pg = page(br, n=3); idle(pg)
    E = enqs(pg); A, B, C = E[0]['id'], E[1]['id'], E[2]['id']
    sid = sheet_id(pg)
    open_enq(pg, A); p0 = pub(pg)
    pg.click('[data-act="enq-st"][data-v="meeting"]'); pg.wait_for_timeout(900); idle(pg)
    a = next(e for e in enqs(pg) if e['id'] == A)
    h = a.get('statusHistory') or []
    check(len(h) == 1 and h[0]['from'] == 'new' and h[0]['to'] == 'meeting' and h[0]['by'] == 'By hand' and h[0]['at'], 'c status history entry recorded %s' % h)
    check(pub(pg) == p0 + 1 and not dirty(pg) and 'statusHistory' in pg.evaluate('window.__html'), 'c status change saved at once')
    stt = cells(pg, sid, 'Status history')
    check(any(r[0] == A and r[3] == 'New' and r[4] == 'Meeting / site visit' and r[5] == 'By hand' for r in stt[1:]), 'c Status history tab row (enquiry, from → to, when, by)')
    # owner typing: saved 2 s after the last key, not while typing
    p0 = pub(pg); pg.click('#enq-ow')
    for ch in 'Dana Ex':
        pg.keyboard.type(ch); pg.wait_for_timeout(200)
    pg.keyboard.press('Tab'); pg.wait_for_timeout(700)
    check(pub(pg) == p0 and 'Saving' in line(pg), 'c owner typed: waits ~2 s (publish +%d, %r)' % (pub(pg) - p0, line(pg)))
    pg.wait_for_timeout(2200); idle(pg)
    check(pub(pg) == p0 + 1 and saved(pg)['enquiries'][0]['owner'] == 'Dana Ex', 'c owner saved after the pause')
    # contact edit with special characters and a formula-looking name
    pg.fill('#enq-c-name', '=SUM(1,2) "Quoted", O\'Neil'); pg.locator('#enq-c-name').press('Tab'); pg.wait_for_timeout(2600); idle(pg)
    en = cells_wait(pg, sid, 'Enquiries'); hdr = en[0]; ra = next(r for r in en if r[0] == A)
    check(ra[hdr.index('Name')] == '\'=SUM(1,2) "Quoted", O\'Neil' and saved(pg)['enquiries'][0]['name'].startswith('=SUM'), 'h special characters kept; a leading = is written as text in the sheet only')
    # note
    p0 = pub(pg); pg.fill('#enq-note', 'Called, wants a site visit.\nSecond line, with comma'); pg.click('[data-act="enq-note"]'); pg.wait_for_timeout(800); idle(pg)
    check(pub(pg) == p0 + 1 and 'Called, wants a site visit' in pg.evaluate('window.__html'), 'c note saved')
    # long message: full in the app and team copy, cut in the sheet with a note
    pg.evaluate("(id=>{const e=window.__co.store().enquiries.find(x=>x.id===id);e.message='Line one, \"two\"\\n'+'x'.repeat(60000);window.__es.persist();})('%s')" % B)
    pg.wait_for_timeout(800); idle(pg)
    en = cells_wait(pg, sid, 'Enquiries'); rb = next(r for r in en if r[0] == B); msg = rb[hdr.index('Message')]
    check(len(msg) < 50000 and 'cut here' in msg and msg.startswith('Line one, "two"\n'), 'h long message cut to fit a cell in the sheet (%d chars)' % len(msg))
    check(len(next(e for e in saved(pg)['enquiries'] if e['id'] == B)['message']) > 60000, 'h the full message stays in the saved copy')
    check(any('cut to fit' in (r[0] if r else '') for r in cells(pg, sid, 'Read me')), 'h Read me says text was cut')
    # draft kept (Save in the shared popup) -> saved
    open_enq(pg, A); p0 = pub(pg)
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(200); pg.fill('#enq-m-body', 'Draft text'); pg.keyboard.press('Escape'); pg.wait_for_timeout(250)
    check(pg.locator('#d-discard').inner_text().strip() == 'Save' and pg.locator('#d-keep').inner_text().strip() == 'Go back', 'c closing a changed email: same Save / Discard / Go back popup')
    pg.click('#d-discard'); pg.wait_for_timeout(800); idle(pg)
    check(pub(pg) == p0 + 1 and 'Draft text' in pg.evaluate('window.__html'), 'c draft saved')
    # d: unrelated unsaved change, then send: saved at once, only enquiries
    project_change(pg); check(dirty(pg), 'd an unrelated unsaved change (project name)')
    p0 = pub(pg); send(pg, A, 'Hello from the test'); pg.wait_for_timeout(500)
    check(pub(pg) >= p0 + 1, 'd email sent -> saved at once (publish +%d)' % (pub(pg) - p0))
    html = pg.evaluate('window.__html')
    check('Hello from the test' in html and ' (renamed)' not in html, 'd the save holds the email, not the project change')
    check(dirty(pg), 'd the project change is still unsaved')
    idle(pg)
    em = cells(pg, sid, 'Emails sent')
    check(len(em) == 2 and em[1][0] == A and em[1][6] == 'Hello from the test' and em[1][8] == 'Gmail' and em[1][9].startswith('m-out-') and em[1][10].startswith('th-'), 'd Emails sent tab row (enquiry, date, to, subject, body, Gmail ids)')
    check(not pg.evaluate('Object.keys(window.__es.pend()).length'), 'd pending send record cleared once saved')
    nbar_discard(pg)
    a = next(e for e in enqs(pg) if e['id'] == A)
    check(len(a['emails']) == 1 and not pg.evaluate("window.__co.store().projects[0].name.endsWith(' (renamed)')"), 'd Discard keeps the email, throws away the project change')
    check(not dirty(pg), 'd nothing unsaved after Discard')
    # reply check + gone quiet saved
    pg.evaluate("window.__threads['%s'].push({id:'m-in-1',sender:'Test Person <person2@example.com>',labelIds:['INBOX'],date:new Date().toISOString(),subject:'Re: hi',snippet:'Saturday works',plaintextBody:'Saturday works'})" % a['emails'][0]['gmThread'])
    p0 = pub(pg); pg.evaluate('window.__enq.check()'); pg.wait_for_timeout(800); idle(pg)
    check(pub(pg) >= p0 + 1 and 'Saturday works' in pg.evaluate('window.__html') and not dirty(pg), 'c reply check results saved')
    rp = cells(pg, sid, 'Replies')
    check(len(rp) == 2 and rp[1][0] == A and rp[1][5] == 'Saturday works' and rp[1][7] == 'Yes', 'c Replies tab row (date, from, snippet, note, needs reply)')
    pg.evaluate("(id=>{const e=window.__co.store().enquiries.find(x=>x.id===id);const d=new Date(Date.now()-20*864e5).toISOString();e.emails.forEach(m=>m.at=d);e.replies.forEach(r=>r.at=new Date(Date.now()-21*864e5).toISOString());e.status='contacted';window.__es.persist();})('%s')" % A)
    pg.wait_for_timeout(800); idle(pg); pg.evaluate('window.__enq.check()'); pg.wait_for_timeout(800); idle(pg)
    a = saved(pg)['enquiries']; a = next(e for e in a if e['id'] == A)
    check(a['status'] == 'quiet' and a['statusHistory'][-1]['by'] == 'Daily check', 'c gone quiet saved, history says Daily check')
    # f: convert to project
    np0 = pg.evaluate('window.__co.store().projects.length'); open_enq(pg, C); p0 = pub(pg)
    pg.click('.enq-dacts [data-act="enq-convert"]'); pg.wait_for_timeout(900); idle(pg)
    st = pg.evaluate('window.__co.store()'); newp = st['projects'][-1]; c = next(e for e in st['enquiries'] if e['id'] == C)
    sv = saved(pg); cs = next(e for e in sv['enquiries'] if e['id'] == C)
    check(len(st['projects']) == np0 + 1 and c['convertedProjectId'] == newp['id'], 'f project made and linked')
    check(cs['status'] == 'won' and cs['convertedProjectId'] == newp['id'] and cs['statusHistory'][-1]['by'] == 'Convert to project', 'f enquiry Won + link saved for the team')
    # S13 (batch sales): the new project goes in the same save, so teammates never get a Won enquiry linked to nothing
    check(any(p['id'] == newp['id'] for p in sv['projects']) and not dirty(pg), 'f the new project is saved with the enquiry (no unsaved change left)')
    check(any('saved for the team' in t for t in pg.locator('#toasts .toast span').all_inner_texts()), 'f message says the enquiry and the project are saved')
    en = cells_wait(pg, sid, 'Enquiries'); hdr = en[0]; rc = next(r for r in en if r[0] == C)
    check(rc[hdr.index('Converted project')] == newp['name'], 'f sheet: converted project name (%r)' % rc[hdr.index('Converted project')])
    # a save that fails: Discard still takes the unsaved project away and clears the link with a note
    pg.evaluate("(id=>{const s=window.__co.store(),e=s.enquiries.find(x=>x.id===id);s.projects=s.projects.filter(p=>p.id!==e.convertedProjectId);e.convertedProjectId='';e.status='new';window.__es.persist();})('%s')" % C)
    pg.wait_for_timeout(800); idle(pg); pg.evaluate('window.__pubFail=true')
    open_enq(pg, C)
    pg.click('.enq-dacts [data-act="enq-convert"]'); pg.wait_for_timeout(900)
    np2 = pg.evaluate("(id=>window.__co.store().enquiries.find(x=>x.id===id).convertedProjectId)('%s')" % C)
    nbar_discard(pg); pg.wait_for_timeout(300)
    c = pg.evaluate("(id=>window.__co.store().enquiries.find(x=>x.id===id))('%s')" % C)
    check(np2 and not pg.evaluate("(id=>window.__co.store().projects.some(p=>p.id===id))('%s')" % np2) and c['status'] == 'won' and c['convertedProjectId'] == '' and 'discarded before it was saved' in c['notes'][-1]['text'], 'f save failed + Discard: project gone, enquiry stays Won, link cleared with a note', [np2, c['status'], c['convertedProjectId'], c['notes'][-1:]])
    pg.evaluate('window.__pubFail=false'); pg.evaluate('window.__es.persist()'); pg.wait_for_timeout(800); idle(pg)
    check(not dirty(pg) and next(e for e in saved(pg)['enquiries'] if e['id'] == C)['convertedProjectId'] == '', 'f that is saved too', [dirty(pg), next(e for e in saved(pg)['enquiries'] if e['id'] == C)['convertedProjectId']])
    pg.evaluate("location.hash='home'"); pg.wait_for_timeout(300); pg.evaluate("location.hash='enq'"); pg.wait_for_timeout(300)
    check(not pg.errs, 'c/d/f/h no page errors %s' % pg.errs[:2])

    # ======== e: two quick sends while a save runs
    pg.evaluate('window.__pubDelay=900'); p0 = pub(pg)
    send(pg, B, 'Quick one'); pg.wait_for_timeout(200); send(pg, B, 'Quick two'); pg.wait_for_timeout(300)
    check(pg.evaluate('window.__es.state().run'), 'e second send while the first save is still running')
    idle(pg, 20000); pg.evaluate('window.__pubDelay=0')
    html = pg.evaluate('window.__html')
    check('Quick one' in html and 'Quick two' in html and not dirty(pg), 'e both sends in the team copy (publish +%d)' % (pub(pg) - p0))
    check(len(cells(pg, sid, 'Emails sent')) == 4, 'e both in the Emails sent tab')
    # host reload after a save: back on the same enquiry
    open_enq(pg, B); pg.evaluate("(id=>{const e=window.__co.store().enquiries.find(x=>x.id===id);e.timeline='Summer';window.__es.persist();})('%s')" % B); pg.wait_for_timeout(800); idle(pg)
    open(PUBF, 'w', encoding='utf-8').write(pg.evaluate('window.__html'))
    pg.goto('file://' + PUBF + '#home'); pg.wait_for_timeout(1500)
    check(pg.evaluate('location.hash') == '#enq' and pg.evaluate('window.__enq.state().id') == B and pg.evaluate('window.__enq.state().sub') == 'detail', 'e after the host reload from a save: back on the enquiry')
    check(not dirty(pg), 'e no unsaved changes, no stale copy after the reload')
    idle(pg)
    # send ok, save fails: pending record, reload, nothing lost
    pg.evaluate('window.__pubFail=true'); p0 = pub(pg)
    send(pg, B, 'Must not be lost'); pg.wait_for_function("/Couldn.t save/.test((document.querySelector('#v-enq')||{}).innerText||'')", timeout=8000)
    check(pub(pg) == p0 and 'Couldn’t save' in line(pg) and pg.locator('#v-enq .es-retry').count() == 1, 'e save failed: status line Couldn’t save + Retry (%r)' % line(pg))
    pend = pg.evaluate('window.__es.pend()')
    check(B in pend and any(m['body'] == 'Must not be lost' for m in pend[B]['emails']), 'e the sent email is kept in a pending record on this device')
    check(pg.locator('#v-enq .es-retry').bounding_box()['height'] >= 44, 'e Retry tap height')
    pg.screenshot(path=SHOTS + '/save-fail-1300.png')
    # the device copy is lost too (worst case), then the page reloads
    pg.evaluate("localStorage.removeItem('ec-calc5');localStorage.removeItem('ec-calc5-stale')")
    pg.reload(); pg.wait_for_timeout(1800)
    pg.wait_for_function("(window.__co.store().enquiries||[]).some(e=>(e.emails||[]).some(m=>m.body==='Must not be lost'))&&(window.__html||'').includes('Must not be lost')", timeout=15000); idle(pg)
    b = next(e for e in enqs(pg) if e['id'] == B)
    check(any(m['body'] == 'Must not be lost' for m in b['emails']), 'e after the reload the email is put back from the pending record')
    check('Must not be lost' in pg.evaluate('window.__html||""') and not pg.evaluate('Object.keys(window.__es.pend()).length'), 'e and saved for the team; pending record cleared')
    check(any('put back' in t for t in pg.locator('#toasts .toast span').all_inner_texts()), 'e the user is told it was put back')
    # g: Sheets write fails mid-way -> Retry
    sid = sheet_id(pg)
    pg.evaluate("window.__shFailTab='Replies'")
    pg.evaluate("(id=>{const e=window.__co.store().enquiries.find(x=>x.id===id);e.budget='$900k';window.__es.persist();})('%s')" % B); pg.wait_for_timeout(800); idle(pg)
    check('couldn’t back up' in line(pg) and pg.locator('#v-enq .es-retry').count() == 1 and not dirty(pg), 'g Sheets write failed mid-way: Saved · couldn’t back up + Retry (%r)' % line(pg))
    pg.evaluate("window.__shFailTab=null"); pg.click('#v-enq .es-retry'); pg.wait_for_timeout(500); idle(pg)
    for _ in range(120):  # slower CI machines: wait for the retried backup to finish
        if 'backed up' in line(pg) and cells(pg, sid, 'Enquiries'): break
        pg.wait_for_timeout(250)
    en = cells_wait(pg, sid, 'Enquiries'); hdr = en[0]
    check('Saved · backed up' in line(pg) and next(r for r in en if r[0] == B)[hdr.index('Budget')] == '$900k' and len(cells(pg, sid, 'Replies')) == 2, 'g Retry rewrites every tab (%r)' % line(pg))
    # reload during a backup: it runs again when the page opens
    pg.evaluate('window.__bkDelay=6000')  # long enough that the backup is still running when the page reloads, even on a fast machine
    pg.evaluate("(id=>{const e=window.__co.store().enquiries.find(x=>x.id===id);e.budget='$950k';window.__es.persist();})('%s')" % B)
    pg.wait_for_function('window.__es.state().bkRun', timeout=10000)
    check(bool(pg.evaluate("JSON.parse(localStorage.getItem('ec-es')).bkPend")), 'g backup running, remembered as pending')
    open(PUBF, 'w', encoding='utf-8').write(pg.evaluate('window.__html'))
    pg.goto('file://' + PUBF + '#enq'); pg.wait_for_timeout(1500); idle(pg, 30000)
    for _ in range(120):
        if cells(pg, sid, 'Enquiries'): break
        pg.wait_for_timeout(250)
    en = cells_wait(pg, sid, 'Enquiries')
    if not en: print('DEBUG', pg.evaluate('window.__es.state()'), pg.evaluate("localStorage.getItem('ec-es')"), [c[:2] for c in pg.evaluate('window.__calls')][-15:])
    hdr = en[0]
    check(next(r for r in en if r[0] == B)[hdr.index('Budget')] == '$950k' and not pg.evaluate("JSON.parse(localStorage.getItem('ec-es')).bkPend"), 'g after the reload the backup finished')
    nmk = len(calls(pg, 'Google Drive', 'create_file'))
    check(nmk == 0, 'g the sheet found again after the reload, nothing new made (%d)' % nmk)
    # sheet deleted by a user -> a new one is made and the user is told
    pg.evaluate("window.__gone.push('%s')" % sid)
    pg.evaluate("(id=>{const e=window.__co.store().enquiries.find(x=>x.id===id);e.budget='$990k';window.__es.persist();})('%s')" % B); pg.wait_for_timeout(800); idle(pg, 30000)
    sid2 = sheet_id(pg)
    check(sid2 and sid2 != sid and 'Saved · backed up' in line(pg), 'g sheet deleted: a new sheet made and written (%s, %r)' % (sid2, line(pg)))
    check(any('missing' in t for t in pg.locator('#toasts .toast span').all_inner_texts()), 'g the user is told the sheet was missing')
    check(len(cells(pg, sid2, 'Enquiries')) == 4 and saved(pg)['salesSettings']['backup']['sheet'] == sid2, 'g new sheet has every enquiry; new id saved for the team')
    pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(200)
    check('missing in Google Drive' in pg.locator('#v-enq .es-bkline').inner_text() and sid2 in pg.locator('#v-enq .es-bkline a').get_attribute('href'), 'g settings line explains and links the new sheet')
    # a look-alike sheet elsewhere or a budget sheet is never written
    r = pg.evaluate("window.__es.sheets('update_values',{spreadsheetId:'SOME-OTHER-SHEET',range:\"'Enquiries'!A1:A1\",values:[['x']]}).then(()=>'wrote',e=>String(e.message))")
    check('refused' in r, 'g writing any other sheet is refused')
    check(not pg.errs, 'e/g no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ======== k: Google's grid limits (the live failure), tidy inside the grid, error reasons, Retry redoes everything
    pg = page(br, n=6); idle(pg, 30000)
    sid = sheet_id(pg)
    clr = calls(pg, 'Google Sheets', 'batch_clear_values')
    check('Saved · backed up' in line(pg) and sid and clr, 'k first backup with grid rules: backed up (%r)' % line(pg))
    gr = pg.evaluate('window.__grid')
    check(all(':ZZ' not in a for c in clr for a in c[2]['ranges']), 'k tidy never asks for columns past the grid (%s)' % clr[0][2]['ranges'])
    ups = [r for c in calls(pg, 'Google Sheets', 'update_spreadsheet') for r in c[2]['requests'] if 'appendDimension' in r]
    hdr = cells(pg, sid, 'Enquiries')[0]
    check(len(hdr) > 26 and any(r['appendDimension']['dimension'] == 'COLUMNS' for r in ups), 'k Enquiries tab grown to %d columns before writing' % len(hdr))
    check(cells(pg, sid, 'Read me')[0][0] == 'Enquiries backup' and len(cells(pg, sid, 'Enquiries')) == 7, 'k every tab written, Read me last')
    # the live state: Enquiries tab already 37 columns wide (an earlier backup), data narrower now -> clear only inside the grid
    pg.evaluate("window.__grid['%s|Enquiries'].c=37" % sid)
    pg.evaluate("(()=>{const s=window.__co.store();s.enquiries.pop();window.__es.persist();})()"); pg.wait_for_timeout(800); idle(pg, 30000)
    last = [c for c in calls(pg, 'Google Sheets', 'batch_clear_values') if any("'Enquiries'!" in a for a in c[2]['ranges'])][-1][2]['ranges']  # gmenq: one more tab, so find the Enquiries tidy-up by name
    check('Saved · backed up' in line(pg) and len(cells(pg, sid, 'Enquiries')) == 6, 'k one enquiry fewer: old last row cleared (%d rows, %r)' % (len(cells(pg, sid, 'Enquiries')), line(pg)))
    check(any(':AK' in a for a in last) and not any(':ZZ' in a for a in last), 'k tidy clears up to column AK of a 37-column tab %s' % last)
    # one more column than the tab has (the "Assigned to" column on a 37-column tab): the grid is grown before the write
    w0 = len(cells(pg, sid, 'Enquiries')[0])
    pg.evaluate("window.__strictGrid=true;window.__grid['%s|Enquiries'].c=%d" % (sid, w0 - 1)); na = len(ups)
    pg.evaluate('window.__es.backup()'); idle(pg, 30000)
    ups = [r for c in calls(pg, 'Google Sheets', 'update_spreadsheet') for r in c[2]['requests'] if 'appendDimension' in r]
    check('Saved · backed up' in line(pg) and ups[-1]['appendDimension'] == dict(ups[-1]['appendDimension'], dimension='COLUMNS', length=1), 'k data one column wider than the tab: grid grown by 1 before writing (%r)' % line(pg))
    pg.evaluate('window.__strictGrid=false')
    # Google refuses a range (grid changed on another device): read the grid again and clear only what is there
    pg.evaluate("window.__shErr={tool:'batch_clear_values',n:1,err:{code:'tool_error',message:'Invalid range[1]: Range (Enquiries!AL1:ZZ24) exceeds grid limits. Max rows: 1000, max columns: 37.'}}")
    pg.evaluate('window.__es.backup()'); idle(pg, 30000)
    check('Saved · backed up' in line(pg), 'k out-of-grid refusal: grid read again, backup finished (%r)' % line(pg))
    # the exact live failure: an "exceeds grid limits" refusal that does not go away -> short reason, full text in the console
    live = 'Invalid range[1]: Range (Enquiries!AL1:ZZ24) exceeds grid limits. Max rows: 1000, max columns: 37.'
    pg.evaluate("window.__shErr={tool:'batch_clear_values',err:{code:'tool_error',message:%r}}" % live); n0 = len(pg.cons)
    pg.evaluate('window.__es.backup()'); idle(pg, 40000)
    check(pg.evaluate('window.__es.state().bk') == 'bad' and 'sheet too small for the data' in line(pg) and 'ZZ24' not in line(pg), 'k live refusal kept failing: short plain reason on the line (%r)' % line(pg))
    check(any('exceeds grid limits' in t for t in pg.cons[n0:]), 'k live refusal: full Google text in the console')
    pg.evaluate('window.__shErr=null')
    # strict grid from here on: every write and clear must fit the tab as it is
    pg.evaluate('window.__strictGrid=true')
    # 38+ columns on a fresh 26-column tab, and more rows than the tab has: the grid grows first (columns and rows)
    pg.evaluate("window.__grid['%s|Enquiries'].c=26;window.__grid['%s|Enquiries'].r=2" % (sid, sid)); nu0 = len(ups)
    pg.evaluate("(()=>{const s=window.__co.store();const e0=s.enquiries[0];e0.raw=e0.raw||{};e0.raw.answers=(e0.raw.answers||[]).concat(Array.from({length:14},(_,k)=>({key:'xq'+k,title:'Extra question '+k,value:'v'+k})));window.__es.persist();})()")
    pg.wait_for_timeout(800); idle(pg, 30000)
    ups = [r for c in calls(pg, 'Google Sheets', 'update_spreadsheet') for r in c[2]['requests'] if 'appendDimension' in r]
    en = cells_wait(pg, sid, 'Enquiries'); gw = pg.evaluate("window.__grid['%s|Enquiries'].c" % sid)
    check('Saved · backed up' in line(pg) and len(en[0]) >= 38 and gw >= len(en[0]) and en[0][-1] == 'Assigned to', 'k %d columns (Assigned to last) on a 26-column tab: grid grown to %d first (%r)' % (len(en[0]), gw, line(pg)))
    nsh = len(en)
    check(any(r['appendDimension']['dimension'] == 'ROWS' for r in ups[nu0:]) and nsh > 2 and pg.evaluate("window.__grid['%s|Enquiries'].r" % sid) >= nsh, 'k %d rows on a 2-row tab: rows added first (%s)' % (nsh, [r['appendDimension'] for r in ups[nu0:]]))
    # the Campaign column (module bulk) on an Emails sent tab narrower than the data: grown first, then written
    em = cells(pg, sid, 'Emails sent'); ew = len(em[0]) if em else 0
    if ew and em[0][-1] == 'Campaign':
        pg.evaluate("window.__grid['%s|Emails sent'].c=%d" % (sid, ew - 1)); nu0 = len(ups)
        pg.evaluate('window.__es.backup()'); idle(pg, 30000)
        ups = [r for c in calls(pg, 'Google Sheets', 'update_spreadsheet') for r in c[2]['requests'] if 'appendDimension' in r]
        esid = next(t['sheetId'] for t in pg.evaluate("window.__books['%s'].tabs" % sid) if t['title'] == 'Emails sent')
        check('Saved · backed up' in line(pg) and any(r['appendDimension'] == {'sheetId': esid, 'dimension': 'COLUMNS', 'length': 1} for r in ups[nu0:])
              and cells(pg, sid, 'Emails sent')[0][-1] == 'Campaign', 'k Campaign column on a %d-column Emails sent tab: grown by 1 first (%r)' % (ew - 1, line(pg)))
    else:
        print('note k: no Campaign column on Emails sent in this build (bulk not built in), grid check for it skipped')
    # a tab deleted in the sheet: made again and written
    pg.evaluate("(sid=>{const b=window.__books[sid];b.tabs=b.tabs.filter(t=>t.title!=='Replies');delete window.__grid[sid+'|Replies'];Object.keys(window.__cells).forEach(k=>{if(k.startsWith(sid+\"|'Replies'|\"))delete window.__cells[k];});})('%s')" % sid)
    pg.evaluate('window.__es.backup()'); idle(pg, 30000)
    adds = [r for c in calls(pg, 'Google Sheets', 'update_spreadsheet') for r in c[2]['requests'] if 'addSheet' in r]
    check('Saved · backed up' in line(pg) and adds and adds[-1]['addSheet']['properties']['title'] == 'Replies' and len(cells(pg, sid, 'Replies')) >= 1, 'k deleted Replies tab made again and written (%r)' % line(pg))
    # a tab deleted while the backup is writing (Google: "Unable to parse range"): tabs read again, whole write redone, no Retry needed
    pg.evaluate("window.__shErr={tool:'update_values',n:1,err:{code:'tool_error',message:\"Unable to parse range: 'Emails sent'!A1:K2\"}}"); ng = len(calls(pg, 'Google Sheets', 'get_spreadsheet'))
    pg.evaluate('window.__es.backup()'); idle(pg, 30000)
    check('Saved · backed up' in line(pg) and len(calls(pg, 'Google Sheets', 'get_spreadsheet')) >= ng + 2, 'k tab gone mid-write: tabs read again and backup finished on its own (%r)' % line(pg))
    # several saves and Retries at once: one backup at a time, never two writing together
    pg.evaluate('window.__maxInf=0;window.__es.backup();window.__es.backup();window.__es.persist();window.__es.backup()'); pg.wait_for_timeout(300); idle(pg, 40000)
    check('Saved · backed up' in line(pg) and pg.evaluate('window.__maxInf') == 1, 'k overlapping backups run one after another (max %d Sheets calls at once)' % pg.evaluate('window.__maxInf'))
    # a very big cell: cut to fit in the sheet, chunked writes, still inside the grid
    pg.evaluate("(()=>{const s=window.__co.store();s.enquiries.forEach(e=>e.message='Big '+'y'.repeat(120000));window.__es.persist();})()"); pg.wait_for_timeout(800); idle(pg, 40000)
    en = cells_wait(pg, sid, 'Enquiries'); mi = en[0].index('Message')
    check('Saved · backed up' in line(pg) and all(len(r[mi]) < 50000 for r in en[1:]), 'k very big cells cut to fit and written (%r)' % line(pg))
    pg.evaluate('window.__strictGrid=false')
    # errors: short plain reason on the line, full error in the console, Retry runs the whole flow again
    cases = [
        ("{tool:'update_values',err:{code:'tool_error',message:'Invalid range[1]: Range (Enquiries!AL1:ZZ24) exceeds grid limits. Max rows: 1000, max columns: 37.'}}", 'sheet too small'),
        ("{tool:'update_values',err:{code:'tool_error',message:'The caller does not have permission'}}", 'no access to the backup sheet'),
        ("{tool:'get_spreadsheet',err:{code:'server_not_connected',message:'server_not_connected'}}", 'Google Sheets not connected'),
        ("{tool:'update_values',err:{code:'needs_reauth',message:'needs_reauth'}}", 'sign in to Google again'),
        ("{tool:'update_values',err:{code:'tool_error',message:'Your input contains more than the maximum of 50000 characters in a single cell.'}}", 'a cell is too long'),
        ("{tool:'update_values',res:{isError:true,payload:{isError:true,content:[{type:'text',text:'Quota exceeded for quota metric Write requests'}]}}}", 'Google is busy'),
        ("{tool:'batch_clear_values',err:{code:'tool_error',message:'Something odd happened'}}", 'stopped while tidying the'),
    ]
    for js, want in cases:
        pg.evaluate('window.__shErr=' + js); n0 = len(pg.cons)
        pg.evaluate('window.__es.backup()'); idle(pg, 40000)
        st = pg.evaluate('window.__es.state()')
        check(st['bk'] == 'bad' and want in line(pg) and pg.locator('#v-enq .es-retry').count() == 1, 'k error shown in plain words: %r' % line(pg))
        check(any('[enqsave] Enquiries backup failed' in t for t in pg.cons[n0:]), 'k full error logged to the console (%s)' % want)
        tt = pg.locator('#toasts .toast span').all_inner_texts()
        check(any(want in t for t in tt) and not any('tool_error' in t or 'needs_reauth' in t for t in tt), 'k message in plain words too, no error codes (%s)' % want)
        pg.evaluate('window.__shErr=null'); nc = len(pg.evaluate('window.__calls'))
        pg.click('#v-enq .es-retry'); pg.wait_for_timeout(300); idle(pg, 40000)
        new = pg.evaluate('window.__calls')[nc:]
        nu = sum(1 for c in new if c[1] == 'update_values')
        check('Saved · backed up' in line(pg) and any(c[1] == 'get_spreadsheet' for c in new) and nu >= 5,
              'k Retry checks the sheet again and rewrites every tab (%r, %d writes)' % (line(pg), nu))
    check(any('backed up to Google Drive' in t for t in pg.locator('#toasts .toast span').all_inner_texts()), 'k Retry says when it worked')
    pg.screenshot(path=SHOTS + '/bk-retry-1300.png')
    # a sheet left half written by an earlier backup (five tabs, empty Read me) and no stored id: reused, not duplicated
    pg.evaluate("""(sid=>{Object.keys(window.__cells).forEach(k=>{if(k.startsWith(sid+"|'Read me'|"))delete window.__cells[k];});const s=window.__co.store();delete s.salesSettings.backup;
      const o=JSON.parse(localStorage.getItem('ec-es')||'{}');delete o.ids;delete o.madeAt;localStorage.setItem('ec-es',JSON.stringify(o));window.__es.reset();})('%s')""" % sid)
    nmk = len(calls(pg, 'Google Drive', 'create_file')); pg.evaluate('window.__es.backup()'); idle(pg, 30000)
    check(len(calls(pg, 'Google Drive', 'create_file')) == nmk and pg.evaluate('window.__es.state().ids.sheet') == sid and 'Saved · backed up' in line(pg), 'k half-written sheet found again and reused, no duplicate')
    # sheet moved to the trash: Drive search no longer lists it -> a new sheet is made (checked again after 10 minutes / on Retry)
    pg.evaluate("window.__gone.push('%s')" % sid); pg.evaluate('window.__es.backup()'); idle(pg, 30000)
    check(sheet_id(pg) != sid and 'Saved · backed up' in line(pg), 'k trashed sheet: a new one made and written')
    check(not pg.errs, 'k no page errors %s' % pg.errs[:2])
    pg.context.close()
    # the bad-state screen at phone width
    for w, scheme in ((375, 'light'), (390, 'dark')):
        pg = page(br, w, scheme, n=3); idle(pg, 30000)
        pg.evaluate("window.__shErr={tool:'update_values',err:{code:'tool_error',message:'The caller does not have permission'}}"); pg.evaluate('window.__es.backup()'); idle(pg, 30000)
        open_enq(pg, enqs(pg)[0]['id'])
        check('no access' in line(pg) and pg.evaluate('document.documentElement.scrollWidth') <= w and pg.locator('#v-enq .es-retry').bounding_box()['height'] >= 44, 'k %s %d: reason on the line, no sideways scroll, Retry 44 px' % (scheme, w))
        pg.screenshot(path='%s/bk-bad-%s-%d.png' % (SHOTS, scheme, w))
        pg.context.close()

    # ======== normaliser: real result shape, other shapes unchanged
    pg = page(br, h='#home', n=0)
    N = pg.evaluate("""window.__es.norm({id:'r9',submitted_at:'2026-11-29T09:55:52Z',time_to_complete:'00:00:48',form_id:'F',var_score:0,
      all_responses:'### What is your email address?\\n\\nsam@example.com\\n\\n\\n### Please share your name.\\n\\nSam Sample\\n\\n\\n### Anything else?\\n\\nTwo, three, "four"\\nfive',
      field_e1:'sam@example.com',field_n1:'Sam Sample'})""")
    check(N['responseId'] == 'r9' and N['createdAt'].startswith('2026-11-29T09:55:52') and [a['title'] for a in N['answers']] == ['What is your email address?', 'Please share your name.', 'Anything else?'], 'n field_* answers get their question titles; answers only in all_responses kept (%s)' % [a['title'] for a in N['answers']])
    check(N['answers'][2]['value'] == 'Two, three, "four"\nfive' and not any(a['key'] in ('var_score', 'time_to_complete', 'all_responses') for a in N['answers']), 'n multi-line answers kept; meta keys are not answers')
    N2 = pg.evaluate("window.__es.norm({response_id:'x1',submitted_at:'2026-11-20T21:41:00Z',answers:[{field:{id:'f1',ref:'full_name',type:'short_text',title:'Your name'},type:'text',text:'Avery'}]})")
    check(N2['responseId'] == 'x1' and N2['answers'][0]['title'] == 'Your name', 'n Typeform API shape still read by enq')
    pg.context.close()

    # ======== i: layouts
    for scheme in ('light', 'dark'):
        for w in (375, 390, 768, 1300):
            tag = '%s %d' % (scheme, w)
            pg = page(br, w, scheme, n=4); idle(pg)
            st = pg.locator('#v-enq .es-st')
            check(st.count() == 1 and st.is_visible() and st.bounding_box()['height'] >= 44 and 'Saved' in st.inner_text(), '%s list status line %r' % (tag, st.inner_text() if st.count() else None))
            check(pg.evaluate('document.documentElement.scrollWidth') <= w, '%s list: no sideways scroll' % tag)
            if w in (390, 1300): pg.screenshot(path='%s/list-%s-%d.png' % (SHOTS, scheme, w))
            open_enq(pg, enqs(pg)[0]['id'])
            st = pg.locator('#v-enq .es-st')
            check(st.count() == 1 and st.is_visible() and pg.evaluate('document.documentElement.scrollWidth') <= w, '%s detail: status line beside Back, no sideways scroll' % tag)
            if w in (390, 1300): pg.screenshot(path='%s/detail-%s-%d.png' % (SHOTS, scheme, w))
            pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(200)
            check(pg.evaluate('document.documentElement.scrollWidth') <= w, '%s settings: no sideways scroll' % tag)
            small = pg.evaluate("""[...document.querySelectorAll('#v-enq .es-card button,#v-enq .es-card a,#v-enq .es-st button')].filter(e=>e.offsetParent).filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||r.width<43.5}).map(e=>(e.dataset.act||e.className)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height))""")
            check(not small, '%s settings: taps >= 44 px %s' % (tag, small))
            cut = pg.evaluate("[...document.querySelectorAll('#v-enq .es-card, #v-enq .es-st')].filter(e=>e.scrollWidth>e.clientWidth+1).length")
            check(cut == 0, '%s cards not cut off' % tag)
            pg.locator('#v-enq .es-card').first.scroll_into_view_if_needed()
            if w in (375, 390, 768, 1300): pg.screenshot(path='%s/settings-%s-%d.png' % (SHOTS, scheme, w))
            check(not pg.errs, '%s no page errors %s' % (tag, pg.errs[:2]))
            pg.context.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F); sys.exit(1 if F else 0)
