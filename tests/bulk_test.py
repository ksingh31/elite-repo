"""Bulk email to many enquiries (mods/bulk). usage: python3 tests/bulk_test.py out/ALL-test.html
Gmail send_message and the sample capability are mocked. All names and addresses here are made up."""
import sys, os, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/bulk'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
WRAP = r'''(()=>{window.__sp=[];window.__smode='ok';window.__gsent=0;window.__gfail={};
const S=async(input,opts)=>{opts=opts||{};window.__sp.push({input,tier:opts.modelTier});const m=window.__smode;await new Promise(r=>setTimeout(r,20));
  if(m==='denied')throw {code:'not_granted',message:'no'};
  const full='Subject: Come to our Open House\n\nHi {first name},\n\nJoin us on {event date} at {event time}, {event address}.\n\nRSVP: {rsvp link}\n\nKind regards,\n{rep}\n{company}';let t='';
  for(const c of full.match(/[\s\S]{1,12}/g)){if(opts.signal&&opts.signal.aborted)throw {code:'aborted'};await new Promise(r=>setTimeout(r,5));t+=c;if(opts.onText)opts.onText({text:t,delta:c});}
  return {text:t,truncated:false};};
const u=window.claude.use;window.claude.use=n=>{if(n==='sample')return Promise.resolve(S);return u(n).then(x=>{if(n!=='mcp'||!x)return x;
  return {callTool:async(s,t,i)=>{if(s==='Gmail'){window.__calls.push([s,t,JSON.parse(JSON.stringify(i))]);if(t==='send_message'){const to=(i.to||[])[0];(window.__pubAt=window.__pubAt||[]).push(window.__pub);
      if(window.__gfail[to]){window.__gfail[to]--;throw {code:'tool_error',message:'Recipient address rejected'};}window.__gsent++;return {payload:{id:'m-'+window.__gsent,threadId:'t-'+window.__gsent}};}return {payload:{}};}
    if(s==='Zapier'){window.__calls.push([s,t,i]);return {payload:{}};}return x.callTool(s,t,i);}};});};})();'''
SEED = r'''(n=>{const s=window.__co.store();const now=new Date().toISOString();
s.salesSettings=Object.assign({},s.salesSettings||{},{formId:'FORMX',lastSync:now,importedAt:now,team:[{id:'p1',name:'Rep One'},{id:'p2',name:'Rep Two'}],ai:{on:true,company:'Example Homes',rep:'Sam Rep',instructions:'Write as {rep} for {company}.'}});
const mk=(id,name,email,st,o)=>Object.assign({id,source:'typeform',responseId:'r'+id,createdAt:now,name,email,phone:'',address:'Lot '+id,projectType:'Custom home',budget:'',timeline:'',message:'',raw:null,status:st,owner:'',nextFollowUp:'',lostReason:'',convertedProjectId:'',emails:[],notes:[],replies:[]},o||{});
s.enquiries=[mk('A','Avery Quill','avery@example.com','new',{assignee:'p1',heardAbout:'Friend'}),mk('B','Blake Fenn','blake@example.com','contacted',{assignee:'p2',source:'manual'}),
 mk('C','Casey NoMail','','new'),mk('D','Drew Lost','drew@example.com','lost',{lostReason:'Other'}),mk('E','Emery Quiet','emery@example.com','new',{noEmail:true,noEmailWhy:'Marked by hand'}),
 mk('F','Finley Won','finley@example.com','won'),mk('G','Gray Dup','AVERY@example.com','meeting'),mk('H','Harper Fail','fail@example.com','quote')];
for(let i=0;i<n;i++)s.enquiries.push(mk('X'+i,'Extra Person '+i,'x'+i+'@example.com','new'));
window.__enq.state().sub='list';window.__enq.state().f='all';window.__enq.draw();})'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def page(br, w=1300, scheme='light', extra=0):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.add_init_script("try{localStorage.setItem('ec-enq-mode','sales');localStorage.setItem('ec-enq-list','list')}catch(_){}"); pg.add_init_script(INIT); pg.add_init_script(WRAP)
    if scheme == 'dark': pg.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
    pg.goto('file://' + APP + '#enq'); pg.wait_for_timeout(900)
    pg.evaluate(SEED + '(%d)' % extra); pg.evaluate('window.__bulk.setGap(40)'); pg.wait_for_timeout(200)
    return pg
gm = lambda pg: [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'send_message']
sel = lambda pg: sorted(pg.evaluate('window.__bulk.sel()'))
st = lambda pg: pg.evaluate('window.__co.store()')
def layout(pg, tag, scope):
    check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no horizontal scroll ' + tag)
    small = pg.evaluate('''(sc=>[...document.querySelectorAll(sc)].filter(e=>e.offsetParent&&e.getBoundingClientRect().height>0)
      .filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||r.width<43.5}).map(e=>(e.dataset.act||e.id||e.tagName)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)))''', scope)
    check(not small, 'tap targets >= 44px ' + tag + ' ' + str(small[:6]))
def wait(pg, js, ms=8000):
    for _ in range(ms // 50):
        if pg.evaluate(js): return True
        pg.wait_for_timeout(50)
    return False

with sync_playwright() as p:
    br = p.chromium.launch()
    pg = page(br)
    # ---------- list: checkboxes, only the box is clickable, the disabled ones ----------
    check(pg.locator('.bm-bar').count() == 1, 'bulk bar shows in the list')
    check(pg.locator('#bm-c-A').count() == 1 and pg.locator('#bm-c-C').is_disabled() and pg.locator('#bm-c-E').is_disabled(), 'row checkboxes; no-email and Do not email rows are disabled')
    bb = pg.locator('#bm-c-A').bounding_box(); check(bb['width'] >= 44 and bb['height'] >= 44, 'row checkbox is 44x44')
    check(pg.evaluate("getComputedStyle(document.querySelector('.bm-cbw')).pointerEvents") == 'none', 'only the box is clickable (wrapper ignores clicks)')
    pg.click('#bm-c-A'); pg.wait_for_timeout(150)
    check(sel(pg) == ['A'] and pg.locator('#bm-c-A').is_checked(), 'ticking a row picks it')
    check('Email selected (1)' in pg.locator('[data-act="bm-open"]').inner_text(), 'Email selected (1)')
    check(pg.evaluate("window.__enq.state().sub") == 'list', 'ticking does not open the enquiry')
    pg.click('[data-act="bm-clear"]'); pg.wait_for_timeout(100)
    # ---------- Select all shown follows the filters ----------
    pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
    check(sel(pg) == ['A', 'B', 'G', 'H'], 'Select all shown: open leads with email only (no Lost/Won, no Do not email, no missing email) ' + str(sel(pg)))
    pg.click('[data-act="bm-clear"]'); pg.click('.enq-f[data-v="contacted"]'); pg.wait_for_timeout(150)
    pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
    check(sel(pg) == ['B'], 'Select all shown respects the stage filter')
    pg.click('[data-act="bm-clear"]'); pg.click('.enq-f[data-v="all"]'); pg.wait_for_timeout(100)
    pg.select_option('#as-filter', 'p1'); pg.wait_for_timeout(150); pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
    check(sel(pg) == ['A'], 'Select all shown respects Assigned to')
    pg.select_option('#as-filter', ''); pg.click('[data-act="bm-clear"]'); pg.wait_for_timeout(100)
    pg.fill('#enq-q', 'Harper'); pg.wait_for_timeout(400); pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
    check(sel(pg) == ['H'], 'Select all shown respects the search')
    pg.fill('#enq-q', ''); pg.wait_for_timeout(400); pg.click('[data-act="bm-clear"]'); pg.wait_for_timeout(100)
    # ---------- Quick pick ----------
    pg.select_option('#bm-qp', 'open'); pg.wait_for_timeout(150)
    check(sel(pg) == ['A', 'B', 'G', 'H'], 'Quick pick: all open leads')
    check('Left out' in pg.locator('.bm-msg').inner_text(), 'Quick pick says who was left out: ' + pg.locator('.bm-msg').inner_text())
    pg.select_option('#bm-qp', 'st:lost'); pg.wait_for_timeout(150)
    check(sel(pg) == ['D'], 'Quick pick by stage Lost picks the lost lead on purpose')
    pg.select_option('#bm-qp', 'as:p2'); pg.wait_for_timeout(150); check(sel(pg) == ['B'], 'Quick pick by assignee')
    pg.select_option('#bm-qp', 'src:manual'); pg.wait_for_timeout(150); check(sel(pg) == ['B'], 'Quick pick by source')
    pg.select_option('#bm-qp', 'hear:Friend'); pg.wait_for_timeout(150); check(sel(pg) == ['A'], 'Quick pick by how they heard about us')
    pg.click('[data-act="bm-clear"]'); pg.click('#bm-incl'); pg.wait_for_timeout(100); pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
    check(sel(pg) == ['A', 'B', 'D', 'F', 'G', 'H'], 'Include Lost and Won adds them, still not no-email / Do not email')
    pg.click('#bm-incl'); pg.wait_for_timeout(150); check(sel(pg) == ['A', 'B', 'G', 'H'], 'untick Include Lost and Won takes them off again')
    # ---------- the window ----------
    n0 = len(gm(pg)); sp0 = pg.evaluate('window.__sp.length')
    pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(200)
    check(pg.locator('#comodal .bm-m').is_visible(), 'Bulk email window opens')
    check('3 people' in pg.locator('.bm-to').inner_text(), 'counts 3 people (same address twice goes once): ' + pg.locator('.bm-to').inner_text())
    check('Same email address' in pg.locator('.bm-skip').text_content(), 'the duplicate address is listed as left out')
    check(pg.locator('#bm-ev-date').count() == 1, 'Open House shows the event fields')
    pg.click('[data-act="bm-type"][data-v="custom"]'); pg.wait_for_timeout(100)
    check(pg.locator('#bm-ev-date').count() == 0, 'Custom hides the event fields')
    pg.click('[data-act="bm-type"][data-v="open"]'); pg.wait_for_timeout(100)
    check(pg.evaluate('window.__sp.length') == sp0, 'AI writer is not called until clicked')
    pg.fill('#bm-ev-date', '2026-12-12'); pg.fill('#bm-ev-time', '1 pm to 4 pm'); pg.fill('#bm-ev-addr', '1 Sample Street')
    pg.wait_for_timeout(250)
    pv = pg.locator('#bm-pvbox').inner_text()
    check('Hi Avery' in pv and 'December 12' in pv and '1 Sample Street' in pv and 'just reply to this email' in pv and 'Reply STOP' in pv, 'preview fills in first name, event date/address, RSVP fallback and the STOP line')
    check('Rep One' in pv and 'Example Homes' in pv, 'preview fills {rep} (assignee) and {company}')
    pg.click('[data-act="bm-pv"][data-v="1"]'); pg.wait_for_timeout(100)
    check('Hi Blake' in pg.locator('#bm-pvbox').inner_text() and '2 of 3' in pg.locator('#bm-pvn').inner_text(), 'preview steps to the next person')
    # validation
    pg.fill('#bm-body', 'Hi {frist name}, see you on {event date}'); pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(150)
    check('not fill-ins' in pg.locator('#bm-err').inner_text(), 'a misspelled fill-in stops the review')
    pg.fill('#bm-ev-date', ''); pg.fill('#bm-body', 'Hi {first name}, see you on {event date}'); pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(150)
    check('event date' in pg.locator('#bm-err').inner_text(), 'an empty event date used in the email stops the review')
    pg.fill('#bm-ev-date', '2026-12-12')
    # AI writer
    pg.click('[data-act="bm-ai"]')
    check(wait(pg, "(()=>{const s=document.querySelector('#bm-sub');return s&&s.value==='Come to our Open House'&&/\\{rsvp link\\}/.test(document.querySelector('#bm-body').value)&&!document.querySelector('#bm-aigo').hidden})()"), 'Write with AI fills the subject and message (fill-ins kept)')
    sp = pg.evaluate('window.__sp[window.__sp.length-1]')
    check(sp['tier'] == 'quick' and 'Write as Sam Rep for Example Homes' in sp['input'] and 'Open House' in sp['input'] and '1 Sample Street' in sp['input'] and '{first name}' in sp['input'], 'AI prompt uses the AI writer settings and event details')
    # test send to self
    pg.fill('#bm-me', 'me@example.com'); pg.click('[data-act="bm-test"]')
    check(wait(pg, "document.querySelector('#bm-testmsg').textContent.startsWith('Test sent')"), 'test email sent to myself')
    g = gm(pg); t = g[-1][2]
    check(len(g) == n0 + 1 and t['to'] == ['me@example.com'] and t['subject'].startswith('[Test]') and 'cc' not in t and 'bcc' not in t, 'test goes only to me with [Test]')
    check(all(len(e['emails']) == 0 for e in st(pg)['enquiries'] if e['id'] in 'ABGH'), 'test email is not logged on enquiries')
    # template save
    pg.click('[data-act="bm-tsave"]'); pg.fill('#bm-tn', 'Winter open house'); pg.click('#qmok'); pg.wait_for_timeout(150)
    tp = (st(pg)['salesSettings'].get('bulkTemplates') or [])
    check(len(tp) == 1 and tp[0]['name'] == 'Winter open house' and tp[0]['type'] == 'open' and tp[0]['subject'] == 'Come to our Open House', 'template saved in salesSettings.bulkTemplates')
    # confirm: nothing is sent until "Send 3 emails"
    n1 = len(gm(pg)); pub0 = pg.evaluate('window.__pub')
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(150)
    check(pg.locator('#bm-go').inner_text().strip() == 'Send 3 emails', 'confirm button states the count: Send 3 emails')
    check(len(gm(pg)) == n1, 'nothing sent on Review')
    pg.click('[data-act="bm-back"]'); pg.wait_for_timeout(100)
    check(pg.locator('#bm-sub').input_value() == 'Come to our Open House', 'Go back keeps the text')
    pg.evaluate("window.__gfail['fail@example.com']=1"); pg.evaluate('window.__bulk.setGap(250)')
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(100); pg.click('#bm-go')
    pg.wait_for_timeout(120)
    check(pg.locator('.bm-pbar').count() == 1 and pg.locator('[data-act="bm-stop"]').is_visible(), 'progress bar and Stop while sending')
    pg.screenshot(path=SHOTS + '/sending-1300.png')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(50)
    check(pg.locator('#comodal').is_visible(), 'the window cannot be closed while sending')
    check(wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active"), 'run finishes')
    pa = pg.evaluate('window.__pubAt.slice(-3)'); pub_run = pa[-1] - pa[0]
    g = gm(pg)[n1:]
    check(len(g) == 3 and all(len(c[2]['to']) == 1 and 'cc' not in c[2] and 'bcc' not in c[2] for c in g), 'one separate email per person, no Cc/Bcc')
    check(g[0][2]['subject'] == 'Come to our Open House' and 'Hi Avery' in g[0][2]['body'] and 'Reply STOP' in g[0][2]['body'], 'email is filled in per person with the STOP line')
    s = st(pg); E = {e['id']: e for e in s['enquiries']}
    camp = s.get('campaigns', [])
    check(len(camp) == 1 and camp[0]['type'] == 'open' and camp[0]['subject'] == 'Come to our Open House', 'campaign stored in store.campaigns')
    rs = {r['enqId']: r for r in camp[0]['recipients']}
    check(rs['A']['status'] == 'sent' and rs['B']['status'] == 'sent' and rs['H']['status'] == 'failed' and 'rejected' in rs['H']['error'] and rs['G']['status'] == 'skipped', 'recipients: sent / failed with reason / skipped ' + str({k: v['status'] for k, v in rs.items()}))
    em = E['A']['emails'][-1]
    check(em['kind'] == 'bulk' and em['campaign'] == camp[0]['name'] and em['campaignId'] == camp[0]['id'] and em['to'] == 'avery@example.com', 'sent email logged on the enquiry with kind bulk and campaign name')
    check(any(h.get('kind') == 'bulk' and camp[0]['name'] in h['why'] for h in E['A'].get('statusHistory', [])), 'statusHistory entry for the bulk email')
    check(len(E['H']['emails']) == 0, 'failed send not logged as an email')
    summ = pg.locator('.bm-sum').inner_text()
    check('2 sent' in summ.replace('\n', ' ') and '1 failed' in summ.replace('\n', ' '), 'results summary: ' + summ)
    pg.screenshot(path=SHOTS + '/done-1300.png')
    check(wait(pg, "!window.__es.busy()&&!window.__es.state().changed", 6000), 'enquiries + campaign saved for the team after the run')
    html = pg.evaluate('window.__html') or ''
    stj = json.loads(html.split('<script id="store" type="application/json">')[1].split('</script>')[0]) if 'id="store"' in html else {}
    check(len(stj.get('campaigns', [])) == 1 and any(m.get('kind') == 'bulk' for e in stj.get('enquiries', []) for m in e.get('emails', [])), 'published page holds the campaign and the bulk emails')
    check(pub_run == 0, 'no team save between the first and last email of the run (%d)' % pub_run)
    # retry failed
    n2 = len(gm(pg))
    pg.click('[data-act="bm-retry"]'); pg.wait_for_timeout(100)
    check(pg.locator('#bm-go').inner_text().strip() == 'Send 1 email', 'retry asks again: Send 1 email')
    check(len(gm(pg)) == n2, 'retry does not send before the confirm')
    pg.click('#bm-go'); check(wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active&&document.querySelector('.bm-sum')"), 'retry run finishes')
    rs = {r['enqId']: r for r in st(pg)['campaigns'][0]['recipients']}
    check(rs['H']['status'] == 'sent' and len(gm(pg)) == n2 + 1 and gm(pg)[-1][2]['to'] == ['fail@example.com'], 'retry sends only the failed one, now sent')
    # backup sheet rows
    rows = pg.evaluate('window.__es.rows()')
    es = rows['Emails sent']
    check(es[0][-1] == 'Campaign' and any(r[-1] == st(pg)['campaigns'][0]['name'] and 'Bulk email' in r for r in es[1:]), 'Emails sent tab: Bulk email template + Campaign column')
    check(len(set(len(r) for r in es)) == 1, 'Emails sent rows all have the same width')
    # campaigns view
    pg.click('[data-act="bm-hist"]'); pg.wait_for_timeout(200)
    check(pg.locator('.bm-camp').count() == 1 and '3 sent' in pg.locator('.bm-cnt').inner_text().replace('\n', ' '), 'Campaigns view lists the campaign with counts')
    pg.click('.bm-who summary >> nth=0'); pg.wait_for_timeout(100)
    check(pg.locator('.bm-wl li').count() == 4 and 'Same email address' in pg.locator('.bm-wl').inner_text(), 'Who got what shows each person and why skipped')
    # timeline on the enquiry
    pg.click('.bm-wl [data-act="enq-open"] >> nth=0'); pg.wait_for_timeout(200)
    check('Bulk email · ' in pg.locator('.enq-tl').inner_text(), 'enquiry timeline shows the bulk email with its campaign')
    # ---------- Do not email ----------
    pg.evaluate("(()=>{const S=window.__enq.state();S.sub='detail';S.id='B';window.__enq.draw();})()"); pg.wait_for_timeout(150)
    bb = pg.locator('#bm-dne').bounding_box(); check(bb and bb['height'] >= 44, 'Do not email checkbox 44px')
    check(pg.evaluate("getComputedStyle(document.querySelector('.bm-dne')).pointerEvents") == 'none', 'Do not email: only the box is clickable')
    pg.click('#bm-dne'); pg.wait_for_timeout(150)
    b = [e for e in st(pg)['enquiries'] if e['id'] == 'B'][0]
    check(b.get('noEmail') is True and pg.locator('.bm-dnechip').count() == 1, 'Do not email saved on the enquiry and shown')
    pg.click('[data-act="enq-send"] >> nth=0'); pg.wait_for_timeout(200)
    check(pg.locator('.bm-dnewarn').count() == 1, 'one-to-one Send email warns about Do not email')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    if pg.locator('#dmodal').is_visible(): pg.click('#d-undo')
    pg.evaluate("(()=>{const S=window.__enq.state();S.sub='list';window.__enq.draw();})()"); pg.wait_for_timeout(150)
    check(pg.locator('#bm-c-B').is_disabled(), 'Do not email lead cannot be ticked in the list')
    # STOP reply
    pg.evaluate("(()=>{const e=window.__co.store().enquiries.find(x=>x.id==='A');e.replies.push({id:'rs',at:new Date().toISOString(),from:'avery@example.com',subject:'Re: x',snippet:'STOP',body:'STOP\\n\\n> On ... wrote'});})()")
    check(pg.evaluate('window.__bulk.stopScan()') == 1 and [e for e in st(pg)['enquiries'] if e['id'] == 'A'][0].get('noEmailWhy') == 'Replied STOP', 'a reply that says STOP marks Do not email')
    check(pg.evaluate("window.__bulk.split(['A','B','G']).send").__len__() == 1, 'Do not email leads are skipped at send time')
    # ---------- close guard: Save / Discard / Go back ----------
    pg.click('[data-act="bm-clear"]') if pg.locator('[data-act="bm-clear"]').count() else None
    pg.click('#bm-c-G'); pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(150)
    pg.click('[data-act="bm-close"]'); pg.wait_for_timeout(100)
    check(pg.locator('#comodal').is_hidden() and pg.locator('#dmodal').is_hidden(), 'untouched window closes without asking')
    pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(150); pg.fill('#bm-sub', 'Draft subject'); pg.click('[data-act="bm-close"]'); pg.wait_for_timeout(100)
    check(pg.locator('#dmodal').is_visible() and pg.locator('#d-keep').inner_text() == 'Go back' and pg.locator('#d-undo').inner_text() == 'Discard' and pg.locator('#d-discard').inner_text() == 'Save', 'typed text: Save / Discard / Go back')
    pg.click('#d-keep'); pg.wait_for_timeout(100); check(pg.locator('#comodal').is_visible() and pg.locator('#bm-sub').input_value() == 'Draft subject', 'Go back keeps the window')
    pg.click('[data-act="bm-close"]'); pg.wait_for_timeout(100); pg.click('#d-discard'); pg.wait_for_timeout(100)
    check(pg.locator('#comodal').is_hidden(), 'Save closes')
    pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(150)
    check(pg.locator('#bm-sub').input_value() == 'Draft subject' and 'draft is back' in pg.locator('.bm-note').inner_text(), 'saved draft comes back')
    pg.click('[data-act="bm-close"]'); pg.wait_for_timeout(100)
    check(pg.locator('#comodal').is_hidden(), 'reopened draft closes without asking')
    check(not pg.errs, 'no page errors ' + str(pg.errs[:3]))
    pg.context.close()

    # ---------- Stop and the 100 cap ----------
    pg = page(br, extra=110)
    pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
    check(len(sel(pg)) == 114, 'select all shown picks 114')
    pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(150)
    check('Only 100' in pg.locator('.bm-to').inner_text(), 'window notes the 100 per run limit')
    pg.fill('#bm-ev-date', '2026-12-12'); pg.fill('#bm-ev-time', '2 pm'); pg.fill('#bm-ev-addr', '2 Sample Street')
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(100)
    check(pg.locator('#bm-go').inner_text().strip() == 'Send 100 emails' and 'Only 100' in pg.locator('.bm-facts').inner_text(), 'confirm: Send 100 emails with the cap note')
    pg.evaluate('window.__bulk.setGap(5)'); pg.click('#bm-go')
    check(wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 20000), 'capped run finishes')
    check(len(gm(pg)) == 100 and len(sel(pg)) == 13, '100 sent; the other 13 stay picked (the duplicate address is dropped) (%d sent, %d picked)' % (len(gm(pg)), len(sel(pg))))
    check('still picked' in pg.locator('.bm-left').inner_text(), 'summary says the rest are still picked')
    pg.click('[data-act="bm-close"]'); pg.wait_for_timeout(100)
    pg.evaluate('window.__bulk.setGap(400)')
    pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(150); pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(100)
    if pg.locator('#bm-err').count():  # draft text needs event fields again
        pg.fill('#bm-ev-date', '2026-12-12'); pg.fill('#bm-ev-time', '2 pm'); pg.fill('#bm-ev-addr', '2 Sample Street'); pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(100)
    pg.click('#bm-go'); pg.wait_for_timeout(150); pg.click('[data-act="bm-stop"]')
    check(wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active", 5000), 'Stop ends the run')
    c2 = st(pg)['campaigns'][-1]['recipients']
    ns = len([r for r in c2 if r['status'] == 'sent']); nst = len([r for r in c2 if r['status'] == 'stopped'])
    check(ns >= 1 and nst >= 10 and ns + nst == 13, 'Stop: %d sent, %d not sent' % (ns, nst))
    check('Stopped' in pg.locator('#comodal').inner_text(), 'summary says it was stopped')
    check(not pg.errs, 'no page errors ' + str(pg.errs[:3]))
    pg.context.close()

    # ---------- layout ----------
    for w in (375, 390, 768, 1300):
        for sc in ('light', 'dark'):
            pg = page(br, w, sc); tag = '%d %s' % (w, sc)
            pg.click('[data-act="bm-all"]'); pg.wait_for_timeout(150)
            layout(pg, 'list ' + tag, '.bm-bar button,.bm-bar select,.bm-bar input,.bm-cb')
            pg.screenshot(path=SHOTS + '/list-%d-%s.png' % (w, sc), full_page=False)
            pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(200)
            layout(pg, 'window ' + tag, '#comodal .bm-m button,#comodal .bm-m input:not([type=checkbox]),#comodal .bm-m select,#comodal .bm-m textarea,#comodal .bm-m input[type=checkbox],#comodal .bm-m summary')
            pg.screenshot(path=SHOTS + '/win-%d-%s.png' % (w, sc))
            pg.evaluate("document.querySelector('#comodal .bm-m .enq-mb').scrollTop=99999"); pg.wait_for_timeout(50)
            pg.screenshot(path=SHOTS + '/win2-%d-%s.png' % (w, sc))
            pg.fill('#bm-ev-date', '2026-12-12'); pg.fill('#bm-ev-time', '2 pm'); pg.fill('#bm-ev-addr', '2 Sample Street')
            pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(150)
            layout(pg, 'confirm ' + tag, '#comodal .bm-m button')
            pg.screenshot(path=SHOTS + '/confirm-%d-%s.png' % (w, sc))
            pg.click('#bm-go'); wait(pg, "window.__bulk.state().run&&!window.__bulk.state().run.active")
            pg.wait_for_timeout(100); layout(pg, 'done ' + tag, '#comodal .bm-m button,#comodal .bm-m summary')
            pg.screenshot(path=SHOTS + '/done-%d-%s.png' % (w, sc))
            pg.click('[data-act="bm-hist"]'); pg.wait_for_timeout(200)
            pg.click('.bm-who summary >> nth=0'); pg.wait_for_timeout(100)
            layout(pg, 'campaigns ' + tag, '.bm-camp button,.bm-camp summary')
            pg.screenshot(path=SHOTS + '/camps-%d-%s.png' % (w, sc), full_page=True)
            check(not pg.errs, 'no page errors ' + tag + ' ' + str(pg.errs[:3]))
            pg.context.close()
    br.close()
print('\n%s (%d failed)' % ('ALL PASSED' if not F else 'FAILED', F))
sys.exit(1 if F else 0)
