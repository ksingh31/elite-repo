"""Gmail enquiries (gmenq). usage: python3 tests/gmenq_test.py out/ALL-test.html [out/BASE-test.html]
BASE = the same build without gmenq (for the "Typeform page unchanged" check; skipped if missing).
Mocked connectors: Zapier (Typeform), Gmail (search_threads, get_thread, send_message, create_draft), sample (on demand).
All names, emails and ids here are made up."""
import sys, os, re, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
BASE = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'out/BASE-test.html'))
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/gmenq'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read()
WRAP = r'''(()=>{window.__gsent=0;window.__drafts=[];
const iso=(d,h)=>{const x=new Date();x.setDate(x.getDate()-d);x.setHours(h||10,0,0,0);return x.toISOString();};
window.__T={
 'th-b1':[{id:'m-b1-1',sender:'Robin Testwood <robin.t@example.com>',labelIds:['INBOX'],date:iso(3,9),subject:'Custom home enquiry for our lot',viewUrl:'https://mail.google.com/mail/u/0/#all/m-b1-1',
   plaintextBody:'Hi there,\n\nWe have a lot in Sample Heights and want a two storey custom home with a basement suite. Could you give us a rough quote?\n\nThanks,\nRobin\nCell: 555-010-2233\n\nOn Mon, someone wrote:\n> old quoted text'}],
 'th-r1':[{id:'m-r1-1',sender:'Website <no-reply@builder.example>',labelIds:['INBOX'],date:iso(2,14),subject:'New RSVP: Open house Saturday',plaintextBody:'Name: Casey Sample\nEmail: casey.s@example.com\nPhone: (555) 010-4455\nGuests: 2\nMessage: See you Saturday!'}],
 'th-b2':[{id:'m-b2-1',sender:'jordan.example@example.com',labelIds:['INBOX'],date:iso(1,11),subject:'Inquiry about a duplex build',plaintextBody:'Hello, I would like a quote for a side by side duplex. Call me at 555 010 7788 any time.'}],
 'th-tf':[{id:'m-tf-1',sender:'Typeform <notifications@typeform.com>',labelIds:['INBOX'],date:iso(1,8),subject:'New response: Website quote request',plaintextBody:'Someone filled in your form.'}],
 'th-us':[{id:'m-us-1',sender:'Sales <sales@builder.example>',labelIds:['SENT'],date:iso(4,8),subject:'Quote for your build',plaintextBody:'Here is the quote you asked for.'}]};
const R1=[{response_id:'r-001',submitted_at:'2026-11-20T21:41:00Z',answers:[{field:{id:'f1',ref:'full_name',type:'short_text',title:'Your name'},type:'text',text:'Avery Quill'},{field:{id:'f2',ref:'email',type:'email',title:'Email'},type:'email',email:'avery.quill@example.com'},{field:{id:'f8',ref:'msg',type:'long_text',title:'Tell us about your project'},type:'text',text:'Three bedrooms.'}]},
 {response_id:'r-002',submitted_at:'2026-11-22T10:00:00Z',answers:[{field:{id:'f1',ref:'full_name',type:'short_text',title:'Your name'},type:'text',text:'Blake Fennimore'},{field:{id:'f2',ref:'email',type:'email',title:'Email'},type:'email',email:'blake.f@example.com'}]}];
const S=async(input,o)=>{window.__samp=(window.__samp||0)+1;if(/Answer with JSON only/.test(String(input))){window.__clsN=(window.__clsN||0)+1;const j=window.__aiCls?window.__aiCls(String(input)):null;if(!j)throw {code:'unavailable',message:'x'};return {text:JSON.stringify(j),truncated:false};}const t='Wants a two storey custom home with a suite. Asked for a rough quote and is waiting on us.';if(o&&o.onText)o.onText({text:t,delta:t});return {text:t,truncated:false};};
const u=window.claude.use;window.claude.use=n=>{if(n==='sample')return Promise.resolve(window.__sampleOn?S:null);return u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Zapier'){window.__calls.push([s,t,i]);if(t==='inspect_zapier_actions')return {payload:{content:[{type:'text',text:JSON.stringify([{params:[{key:'formId',dynamic_enum_values:[{value:'FORM1',label:'Website quote request'}]}]}])}]}};
    if(t==='execute_zapier_read_action')return {payload:{results:[{total_items:2,items:R1}]}};return {payload:{}};}
  if(s==='Gmail'){window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:window.__gmFail,message:window.__gmFail};
    if(t==='search_threads'){if(window.__searchEmpty)return {payload:{threads:[]}};const own=window.__own||[];if(/-from:me/.test(i.query))return {payload:{threads:Object.keys(window.__T).filter(id=>!own.includes(id)).map(id=>({id,messages:window.__T[id].slice(0,1)}))}};if(/subject:rsvp/.test(i.query))return {payload:{threads:own.map(id=>({id,messages:(window.__T[id]||[]).slice(0,1)}))}};return {payload:{threads:[]}};}
    if(t==='get_thread'&&window.__failThread===i.threadId)throw {code:'tool_error',message:'temporary error'};
    if(t==='get_thread')return {payload:{id:i.threadId,messages:window.__T[i.threadId]||[]}};
    if(t==='send_message'){window.__gsent++;const th=i.replyThreadId||('th-new-'+window.__gsent),id='m-out-'+window.__gsent;(window.__T[th]=window.__T[th]||[]).push({id,sender:'Sales <sales@builder.example>',labelIds:['SENT'],date:new Date().toISOString(),subject:i.subject,plaintextBody:i.body});return {payload:{id,threadId:th}};}
    if(t==='create_draft'){window.__drafts.push(i);return {payload:{id:'d-1'}};}
    return {payload:{}};}
  return x.callTool(s,t,i);}};});};})();'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def calls(pg, s=None, t=None): return [c for c in pg.evaluate('window.__calls') if (s is None or c[0] == s) and (t is None or c[1] == t)]
def gl(pg): return pg.evaluate('window.__gq.list()')
def layout(pg, tag):
    check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no horizontal scroll ' + tag)
    small = pg.evaluate('''[...document.querySelectorAll('#v-enq button,#v-enq select,#v-enq input,#v-enq summary,#v-enq textarea,#comodal:not([hidden]) .enq-m button,#comodal:not([hidden]) .enq-m input,#comodal:not([hidden]) .enq-m select')]
      .filter(e=>e.offsetParent&&e.getBoundingClientRect().height>0).filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||(r.width<43.5&&e.type!=='checkbox')}).map(e=>(e.dataset.act||e.id||e.tagName)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)).slice(0,6)''')
    check(not small, 'tap targets >= 44px ' + tag + ' ' + str(small))
    cut = pg.evaluate('''[...document.querySelectorAll('#v-enq .gq-tab,#v-enq .gq-chip,#v-enq .gq-tb,#v-enq .enq-chip,#v-enq .gq-nm,#v-enq .gq-who-b')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.textContent.trim().slice(0,30))''')
    check(not cut, 'no cut-off text ' + tag + ' ' + str(cut))
def page(br, W=1300, dark=False, app=APP, hash='#enq'):
    pg = br.new_page(viewport={'width': W, 'height': 900}, color_scheme='dark' if dark else 'light')
    pg.errs = []; pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.add_init_script("try{localStorage.setItem('ec-enq-mode','sales');%s}catch(_){}" % ("localStorage.setItem('ec-theme','dark');" if dark else ''))
    pg.goto('file://' + app + hash); pg.wait_for_timeout(1500)
    # most sections test the word rules; the AI check (on by default in the app) has its own section below
    pg.evaluate("window.__gq&&window.__gq.setS('aiCheck',false)")
    return pg
def tf_dom(pg):
    return pg.evaluate(r'''(()=>{const r=document.querySelector('#v-enq .enq');if(!r)return '';const c=r.cloneNode(true);c.querySelectorAll('.gq-tabs,.es-row,.es-st').forEach(x=>x.remove());
      return c.innerHTML.replace(/enq[a-z0-9]{10,}/g,'ID').replace(/\d{1,2}:\d{2}\s*(a\.m\.|p\.m\.|am|pm)?/gi,'T');})()''')

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------- parsing (pure) ----------
    pg = page(br)
    P = lambda js: pg.evaluate(js)
    check(P("window.__gq.parse.phone('Thanks,\\nRobin\\nCell: 555-010-2233')") == '555-010-2233', 'phone from a signature line')
    check(P("window.__gq.parse.phone('call me at (555) 010 7788 any time')") == '(555) 010 7788', 'phone in the body')
    check(P("window.__gq.parse.phone('Order #12345678901 shipped')") == '', 'order numbers are not phones')
    check(P("window.__gq.parse.name('\"Robin Testwood\" <robin.t@example.com>')") == 'Robin Testwood', 'name from the sender')
    check(P("window.__gq.parse.name('robin.t@example.com')") == '', 'bare address has no display name')
    check(P("window.__gq.parse.nameFromAddr('jordan.example@example.com')") == 'Jordan Example', 'name worked out from the address')
    fl = P("window.__gq.parse.fields('Name: Casey Sample\\nEmail: casey.s@example.com\\nPhone: (555) 010-4455')")
    check(fl.get('name') == 'Casey Sample' and fl.get('email') == 'casey.s@example.com' and fl.get('phone') == '(555) 010-4455', 'form notification fields read (RSVP form)')
    check('quoted' not in P("window.__gq.parse.clean('Hello\\n\\nOn Mon, X wrote:\\n> quoted')"), 'quoted text removed from the description')
    check(P("window.__gq.parse.type('New RSVP: Open house','')") == 'rsvp' and P("window.__gq.parse.type('Custom home quote','')") == 'build', 'type detection: RSVP words vs build')
    check(P("window.__gq.parse.type('Hello','We will come to the open house on Saturday')") == 'rsvp', 'RSVP words found in the body too')
    q = P('window.__gq.query()')
    check('-from:me' in q and 'in:inbox' in q and 'typeform' in q and 'RSVP' in q.upper() and '"open house"' in q and 'after:' in q, 'default search: inbox, not us, not Typeform, build + RSVP words, date ' + q[:90])
    pg.close()

    # ---------- Typeform page unchanged ----------
    if os.path.exists(BASE):
        a = page(br, app=BASE); b = page(br)
        a.wait_for_timeout(800); b.wait_for_timeout(800)
        da, db = tf_dom(a), tf_dom(b)
        check(da == db and len(da) > 500, 'Typeform enquiries page: same DOM as before (apart from the source tabs) %d/%d' % (len(da), len(db)))
        cols = lambda q: q.evaluate("[...document.querySelectorAll('#v-enq .enq-th [role=columnheader]')].map(x=>x.textContent)")
        check(cols(a) == cols(b) and len(cols(b)) == 7, 'Typeform columns unchanged ' + str(cols(b)))
        check(b.locator('.gq-tabs [data-v="tf"]').get_attribute('aria-selected') == 'true', 'Typeform is the default source')
        check(a.evaluate("JSON.stringify(window.__co.store().enquiries.map(e=>[e.responseId,e.name,e.status]))") == b.evaluate("JSON.stringify(window.__co.store().enquiries.map(e=>[e.responseId,e.name,e.status]))"), 'Typeform enquiry data unchanged')
        b.screenshot(path=SHOTS + '/tf-1300.png'); a.close(); b.close()
    else: print('skip BASE compare (no %s)' % BASE)

    # ---------- main flow ----------
    pg = page(br)
    check(pg.locator('.gq-tabs').count() == 1, 'source tabs above the Enquiries list')
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(300)
    check('No Gmail enquiries yet' in pg.locator('#v-enq').inner_text(), 'Gmail enquiries: empty state')
    check(pg.evaluate("localStorage.getItem('ec-gq-src')") == 'gm', 'source remembered on this device')
    pg.screenshot(path=SHOTS + '/empty-1300.png')
    pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1200)
    L = gl(pg)
    check(len(L) == 3, 'sync: 3 Gmail enquiries (Typeform notification and our own thread left out) %d' % len(L))
    by = {e['threadId']: e for e in L}
    check(set(by) == {'th-b1', 'th-r1', 'th-b2'}, 'one enquiry per thread ' + str(sorted(by)))
    b1, r1, b2 = by.get('th-b1', {}), by.get('th-r1', {}), by.get('th-b2', {})
    check(b1.get('name') == 'Robin Testwood' and b1.get('email') == 'robin.t@example.com' and b1.get('phone') == '555-010-2233', 'build enquiry: name, email, phone parsed')
    check(r1.get('name') == 'Casey Sample' and r1.get('email') == 'casey.s@example.com' and r1.get('phone') == '(555) 010-4455', 'RSVP form email: contact taken from the form fields, not the no-reply sender')
    check(b2.get('name') == 'Jordan Example' and b2.get('phone') == '555 010 7788', 'bare sender: name from the address, phone from the body')
    check(r1.get('type') == 'rsvp' and b1.get('type') == 'build' and b2.get('type') == 'build', 'types: Open house RSVP / Build enquiry')
    check('quoted' not in b1.get('description', '') and 'basement suite' in b1.get('description', ''), 'description is the cleaned first message')
    check(b1.get('summaryBy') == 'text' and 'basement suite' in b1.get('summary', ''), 'summary falls back to a plain excerpt when AI is not available')
    check(all(e['status'] == 'new' and e['msgCount'] == 1 and e['lastFrom'] == 'them' and e['needsReply'] for e in L), 'status New, 1 message, waiting on us')
    check(pg.evaluate('window.__co.store().enquiries.length') == 2 and not any(e.get('source') == 'gmail' for e in pg.evaluate('window.__co.store().enquiries')), 'Typeform enquiries untouched (Gmail ones are stored apart)')
    rows = pg.locator('#v-enq .gq-tr:not(.gq-th)')
    check(rows.count() == 3, 'list shows 3 rows')
    heads = pg.evaluate("[...document.querySelectorAll('#v-enq .gq-th [role=columnheader]')].map(x=>x.textContent.trim())")
    check(heads[1:] == ['Type', 'From', 'Subject and summary', 'Last reply', 'Status', 'Assigned to'], 'Gmail columns ' + str(heads))
    chip = lambda k: pg.locator('[data-act="gq-ft"][data-v="%s"]' % k).inner_text()
    check(chip('all').endswith('3') and chip('build').endswith('2') and chip('rsvp').endswith('1'), 'type chips with counts: %s / %s / %s' % (chip('all'), chip('build'), chip('rsvp')))
    check(pg.locator('#v-enq .gq-tb.gq-t-rsvp').count() == 1 and pg.locator('#v-enq .gq-tb.gq-t-build').count() == 2, 'type badge on each row')
    check(pg.locator('#v-enq .gq-who.gq-wait').count() == 3, '"Waiting on us" shown')
    pg.click('[data-act="gq-ft"][data-v="rsvp"]'); pg.wait_for_timeout(200)
    check(rows.count() == 1 and 'Casey Sample' in rows.first.inner_text(), 'RSVP chip filters to the RSVPs')
    pg.click('[data-act="gq-ft"][data-v="all"]'); pg.wait_for_timeout(200)
    pg.screenshot(path=SHOTS + '/list-1300.png', full_page=True)
    # ---------- sync again: dedupe and update ----------
    pg.evaluate("window.__T['th-b1'].push({id:'m-b1-2',sender:'Robin Testwood <robin.t@example.com>',labelIds:['INBOX'],date:new Date().toISOString(),subject:'Re: Custom home enquiry for our lot',plaintextBody:'Also, we would like to start next spring.'})")
    pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1200)
    L2 = gl(pg); e1 = [e for e in L2 if e['threadId'] == 'th-b1'][0]
    check(len(L2) == 3, 'sync again: still 3 (no duplicates)')
    check(e1['id'] == b1['id'] and e1['msgCount'] == 2 and len(e1['messages']) == 2 and e1['needsReply'], 'new reply added to the same enquiry')
    check(any('new message' in n['text'] for n in e1['notes']), 'note says a new message was read')
    check(pg.evaluate("window.__calls.filter(c=>c[0]==='Gmail'&&c[1]==='search_threads').every(c=>/after:\\d{4}\\/\\d{2}\\/\\d{2}/.test(c[2].query))"), 'every search has a date (since the last sync)')
    check(not [c for c in calls(pg, 'Gmail') if c[1] in ('send_message', 'create_draft')], 'syncing never sends or drafts email')
    # ---------- detail + reply in the same thread ----------
    pg.click('#v-enq .gq-tr[data-gid="%s"] [data-act="gq-open"]' % b1['id']); pg.wait_for_timeout(300)
    t = pg.locator('#v-enq').text_content()
    check('Emails in this conversation' in t and 'start next spring' in t and 'Summary of the emails' in t and 'Reply in this conversation' in t, 'detail: summary, thread messages, reply box')
    check('Details we found' in t and '555-010-2233' in t, 'detail: details we found')
    pg.screenshot(path=SHOTS + '/detail-1300.png', full_page=True)
    # summary with AI (sample on)
    pg.evaluate("window.__sampleOn=true;window.__aim.reset()")
    pg.click('[data-act="gq-sum"]'); pg.wait_for_timeout(500)
    check(pg.evaluate("window.__gq.get('%s').summaryBy" % b1['id']) == 'ai' and 'Wants a two storey' in pg.locator('.gq-sumbox').inner_text(), 'Refresh summary uses the AI helper')
    # unsaved reply: same popup
    pg.fill('#gq-r-body', 'Hi Robin, thanks. Would Tuesday suit for a call?')
    pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200)
    check(pg.locator('#dmodal').is_visible() and pg.locator('#d-keep').inner_text().strip() == 'Go back', 'leaving with a typed reply: Save / Discard / Go back popup')
    pg.click('#d-keep'); pg.wait_for_timeout(150)
    check(pg.evaluate("document.querySelector('#gq-r-body').value").startswith('Hi Robin, thanks'), 'Go back keeps the typed reply')
    pg.evaluate("window.__pub0=window.__pub")
    # "Send this email?" first: nothing is sent without "Send email"
    pg.click('[data-act="gq-send"]'); pg.wait_for_timeout(300)
    check(pg.locator('#qmodal').is_visible() and pg.locator('#qmt').inner_text() == 'Send this email?', 'Send reply asks "Send this email?"')
    qx = pg.locator('#qmx').inner_text()
    check('robin.t@example.com' in qx and 'Re: Custom home' in qx and 'Hi Robin, thanks' in qx, 'the question shows To, Subject and the first lines')
    check(pg.evaluate("document.activeElement&&document.activeElement.textContent") == 'Go back' and pg.locator('#qmok').inner_text() == 'Send email', 'buttons Send email / Go back, Go back has the focus')
    check(len(calls(pg, 'Gmail', 'send_message')) == 0, 'nothing sent while the question is open')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    check(len(calls(pg, 'Gmail', 'send_message')) == 0 and pg.evaluate("document.querySelector('#gq-r-body').value").startswith('Hi Robin, thanks') and pg.locator('#gq-r-err').is_hidden(), 'Esc = Go back: nothing sent, reply kept, no error')
    pg.click('[data-act="gq-send"]'); pg.wait_for_timeout(150)
    pg.evaluate("document.querySelector('[data-act=\"gq-send\"]')&&document.querySelector('[data-act=\"gq-send\"]').click()")
    pg.wait_for_timeout(150); pg.click('#qmok'); pg.wait_for_timeout(600)
    sm = calls(pg, 'Gmail', 'send_message')
    check(len(sm) == 1, 'double click, then Send email: sent exactly once (%d)' % len(sm))
    check(len(sm) == 1 and sm[0][2].get('replyThreadId') == 'th-b1' and sm[0][2].get('replyToMessageId') == 'm-b1-2', 'reply sent in the same thread (replyThreadId + replyToMessageId -> In-Reply-To/References) ' + json.dumps(sm[0][2] if sm else {})[:160])
    check(sm and sm[0][2]['to'] == ['robin.t@example.com'] and sm[0][2]['subject'].startswith('Re: Custom home'), 'to the client, subject Re: ...')
    e1 = pg.evaluate("window.__gq.get('%s')" % b1['id'])
    check(e1['messages'][-1]['ours'] and 'Tuesday' in e1['messages'][-1]['body'] and e1['lastFrom'] == 'us' and not e1['needsReply'] and e1['status'] == 'contacted', 'reply shows in the thread, status Contacted')
    check('Tuesday suit' in pg.locator('.gq-thread').inner_text(), 'sent reply visible in the thread')
    # Save as Gmail draft
    pg.fill('#gq-r-body', 'A draft for later.'); pg.click('[data-act="gq-draft"]'); pg.wait_for_timeout(300)
    check(pg.evaluate('window.__drafts.length') == 1 and pg.evaluate('window.__gsent') == 1, 'Save as Gmail draft makes a draft and sends nothing')
    # ---------- team save + backup tab ----------
    pg.wait_for_timeout(2500)
    for _ in range(30):
        if 'backed up' in (pg.evaluate("(window.__es.state().line||{}).t") or ''): break
        pg.wait_for_timeout(300)
    line = pg.evaluate("(window.__es.state().line||{}).t") or ''
    check(pg.evaluate('window.__pub') > pg.evaluate('window.__pub0'), 'saved for the team through the enquiry save')
    check('gmailEnquiries' in pg.evaluate('window.__html||""') and 'm-out-1' in pg.evaluate('window.__html||""'), 'published page holds the Gmail enquiries and the sent reply')
    check(line == 'Saved · backed up', 'status line: ' + line)
    ids = pg.evaluate('window.__es.state().ids') or {}
    sheet = ids.get('sheet')
    tabs = pg.evaluate("(window.__books[%s]||{tabs:[]}).tabs.map(t=>t.title)" % json.dumps(sheet or ''))
    check('Gmail enquiries' in tabs and 'Enquiries' in tabs and tabs.index('Gmail enquiries') < tabs.index('Read me'), 'backup sheet has a "Gmail enquiries" tab ' + str(tabs))
    hdr = pg.evaluate("window.__cells[%s]" % json.dumps((sheet or '') + "|'Gmail enquiries'|1")) or []
    check(hdr[:3] == ['Gmail enquiry id', 'Type', 'Received'] and 'Gmail thread id' in hdr, 'Gmail tab columns ' + str(hdr[:6]))
    rws = [pg.evaluate("window.__cells[%s]" % json.dumps((sheet or '') + "|'Gmail enquiries'|%d" % k)) for k in (2, 3, 4)]
    check(all(rws) and sorted(r[1] for r in rws) == ['Build enquiry', 'Build enquiry', 'Open house RSVP'], 'one row per Gmail enquiry with its type')
    wr = {c[2].get('spreadsheetId') for c in calls(pg, 'Google Sheets') if c[1] in ('update_values', 'update_spreadsheet', 'batch_clear_values', 'append_values')}
    check(wr == {sheet}, 'only the calculator\'s own backup sheet is written ' + str(wr))
    check(pg.evaluate("window.__co.curDiff?window.__co.curDiff().list.some(x=>/Sales settings changed/.test(JSON.stringify(x))):false") is False, 'unsaved-changes list does not call Gmail data "Sales settings"')
    # ---------- bulk: source choice ----------
    pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200)
    pg.click('.gq-tabs [data-v="tf"]'); pg.wait_for_timeout(200)
    opts = pg.evaluate("[...document.querySelectorAll('#bm-qp option')].map(o=>o.value)")
    check('gm:rsvp' in opts and 'gm:all' in opts and 'src:all' in opts, 'Quick pick offers Gmail enquiries, open house RSVPs and all enquiries')
    pg.select_option('#bm-qp', 'gm:rsvp'); pg.wait_for_timeout(200)
    check(pg.evaluate('window.__bulk.sel()') == [r1['id']], 'Quick pick "Gmail: open house RSVPs" picks the RSVP')
    pg.select_option('#bm-qp', 'src:all'); pg.wait_for_timeout(200)
    check(len(pg.evaluate('window.__bulk.sel()')) == 5, 'Quick pick "All enquiries" picks Typeform + Gmail (5)')
    pg.evaluate("window.__bulk.setGap(40)")
    pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(300)
    check(pg.locator('.gq-whobox').count() == 1 and pg.locator('[data-act="gq-bsrc"]').count() == 3, 'Bulk email window: Who gets it (Typeform / Gmail / All)')
    allb = pg.locator('[data-act="gq-bsrc"][data-v="all"]').inner_text()
    check('5 people' in allb, 'All enquiries button counts people once ' + allb.replace('\n', ' '))
    pg.click('[data-act="gq-bsrc"][data-v="gm"]'); pg.wait_for_timeout(200)
    check(sorted(pg.evaluate('window.__bulk.state().C.ids')) == sorted(e['id'] for e in L2), 'Gmail enquiries picked in the window')
    pg.click('[data-act="gq-bqp"][data-v="rsvp"]'); pg.wait_for_timeout(200)
    check(pg.evaluate('window.__bulk.state().C.ids') == [r1['id']], 'Quick pick chip: Open house RSVPs')
    check('reply in their own email conversation' in pg.locator('#comodal').inner_text(), 'note: Gmail enquiries get it in their own conversation')
    pg.screenshot(path=SHOTS + '/bulk-1300.png')
    pg.fill('#bm-sub', 'Open house reminder'); pg.fill('#bm-body', 'Hi {first name}, see you Saturday.')
    pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(200)
    check(pg.locator('#bm-go').inner_text().strip() == 'Send 1 email', 'confirm step states the count')
    check(pg.evaluate('window.__gsent') == 1, 'nothing sent before the confirm')
    pg.click('#bm-go'); pg.wait_for_timeout(1200)
    sm = calls(pg, 'Gmail', 'send_message')
    check(len(sm) == 2 and sm[1][2]['to'] == ['casey.s@example.com'] and sm[1][2].get('replyThreadId') == 'th-r1' and 'Casey' in sm[1][2]['body'], 'bulk email to the RSVP, in their thread, filled in')
    check('STOP' in sm[1][2]['body'] if len(sm) > 1 else False, 'Reply STOP line kept')
    er = pg.evaluate("window.__gq.get('%s')" % r1['id'])
    check(any(m.get('kind') == 'bulk' for m in er['emails']) and er['messages'][-1]['ours'], 'bulk email logged on the Gmail enquiry')
    check(pg.evaluate('window.__bulk.CAP') == 100, 'bulk cap still 100')
    pg.click('[data-act="bm-close"]'); pg.wait_for_timeout(200)
    # STOP reply marks Do not email
    pg.evaluate("window.__T['th-r1'].push({id:'m-r1-9',sender:'Casey Sample <casey.s@example.com>',labelIds:['INBOX'],date:new Date().toISOString(),subject:'Re: Open house reminder',plaintextBody:'STOP'})")
    pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1200)
    check(pg.evaluate("window.__gq.get('%s').noEmail" % r1['id']) is True, 'a STOP reply marks the Gmail enquiry Do not email')
    check(pg.evaluate("window.__bulk.split([%s]).skip.length" % json.dumps(r1['id'])) == 1, 'Do not email: left out of bulk email')
    # ---------- hide: not an enquiry ----------
    pg.evaluate("window.__gq.open(%s)" % json.dumps(b2['id'])); pg.wait_for_timeout(300)
    pg.select_option('#gq-type-sel', 'hide'); pg.wait_for_timeout(300); pg.click('[data-act="gq-dsave"]'); pg.wait_for_timeout(300)
    pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200)
    check(pg.locator('#v-enq .gq-tr:not(.gq-th)').count() == 2 and pg.locator('[data-act="gq-ft"][data-v="hide"]').count() == 1, '"Not an enquiry" hides it (Hidden chip)')
    pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1200)
    check(len(gl(pg)) == 3 and pg.evaluate("window.__gq.get('%s').type" % b2['id']) == 'hide', 'a hidden thread is not added again')
    # ---------- settings page ----------
    pg.click('[data-act="gq-set"]'); pg.wait_for_timeout(200)
    check('Gmail enquiries settings' in pg.locator('#enq-h').inner_text(), 'settings page opens')
    pg.fill('#gq-s-rsvpWords', 'RSVP, open house, show home, viewing day')
    pg.click('[data-act="gq-sback"]'); pg.wait_for_timeout(200)
    check(pg.locator('#dmodal').is_visible(), 'leaving changed settings: Save / Discard / Go back popup')
    pg.click('#d-keep'); pg.wait_for_timeout(100)
    pg.screenshot(path=SHOTS + '/settings-1300.png', full_page=True)
    pg.click('[data-act="gq-ssave"]'); pg.wait_for_timeout(200)
    check('viewing day' in pg.evaluate('window.__gq.set().rsvpWords') and 'viewing day' in pg.evaluate('window.__gq.query()'), 'settings saved; the search catches the new RSVP words')
    # ---------- daily auto sync ----------
    n0 = len(calls(pg, 'Gmail', 'search_threads'))
    pg.evaluate("(()=>{const s=window.__co.store();s.billing=s.billing||{};s.billing.settings=s.billing.settings||{};s.billing.settings.replyCheck=Object.assign({},s.billing.settings.replyCheck||{},{time:'00:00'});const g=s.salesSettings.gmail;g.lastSync=new Date(Date.now()-864e5*1.5).toISOString();})()")
    check(pg.evaluate('window.__gq.due()') is True, 'daily sync due when the last sync was before today\'s time')
    pg.evaluate('window.__gq.tick()'); pg.wait_for_timeout(1200)
    check(len(calls(pg, 'Gmail', 'search_threads')) == n0 + 2 and len(gl(pg)) == 3, 'daily sync ran once (main search + RSVP search), no duplicates')
    check(pg.evaluate('window.__gq.due()') is False, 'not due again the same day')
    pg.evaluate("window.__co.store().salesSettings.gmail.lastSync=new Date(Date.now()-864e5*1.5).toISOString();window.__co.store().salesSettings.gmail.autoOn=false")
    check(pg.evaluate('window.__gq.due()') is False, 'daily sync off: not due')
    check(not pg.errs, 'no page errors ' + str(pg.errs[:2]))
    pg.close()


    # ---------- one person = one enquiry: merge, To check, decisions, incremental sync ----------
    pg = page(br)
    pg.evaluate(r"""(()=>{const iso=(d,h)=>{const x=new Date();x.setDate(x.getDate()-d);x.setHours(h||10,0,0,0);return x.toISOString();};const B='We own a lot in Sample Heights and want a two storey custom home with a basement suite and a big kitchen. Could you send a rough quote and a timeline please?';
      window.__T={
       'th-a1':[{id:'a1',sender:'Priya Example <priya.e@example.com>',labelIds:['INBOX'],date:iso(6),subject:'Custom home enquiry',plaintextBody:B+'\nThanks, Priya\nPhone: 555-010-1111'}],
       'th-a2':[{id:'a2',sender:'Priya Example <priya.e@example.com>',labelIds:['INBOX'],date:iso(5),subject:'Following up on my build',plaintextBody:'Just checking you got my email about the build.'}],
       'th-a3':[{id:'a3',sender:'P Home <p.home@example.com>',labelIds:['INBOX'],date:iso(4),subject:'Build quote again',plaintextBody:'Sorry, sending again from my other email. Call me on 555 010 1111.'}],
       'th-a4':[{id:'a4',sender:'Priya Example <priya.work@example.com>',labelIds:['INBOX'],date:iso(3),subject:'Custom home enquiry',plaintextBody:B}],
       'th-a5':[{id:'a5',sender:'Priya Example <priya.other@example.com>',labelIds:['INBOX'],date:iso(2),subject:'Kitchen ideas',plaintextBody:'We want a big kitchen and a basement suite in the new home, plus a garden shed and solar panels on the roof.'}],
       'th-a6':[{id:'a6',sender:'Lee Neighbour <lee.n@example.com>',labelIds:['INBOX'],date:iso(2),subject:'Hello',plaintextBody:'Are you free for coffee next week? Cheers'}],
       'th-a7':[{id:'a7',sender:'Avery Quill <avery.quill@example.com>',labelIds:['INBOX'],date:iso(1),subject:'Quote for my build',plaintextBody:'Writing by email too about the quote for our lot and our budget.'}]};})()""")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200)
    pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1500)
    L = gl(pg); byT = lambda th: [e for e in gl(pg) if th in (e.get('threadIds') or [e['threadId']])]
    p1 = byT('th-a1')[0]
    check(set(p1['threadIds']) >= {'th-a1', 'th-a2'}, 'same sender, different subject, new thread: merged into one enquiry ' + str(p1['threadIds']))
    check('th-a3' in p1['threadIds'], 'other email address, same phone: merged')
    check('th-a4' in p1['threadIds'], 'same name and very similar message: merged')
    a5 = byT('th-a5')[0]
    check(a5.get('review') == 'check' and a5.get('matchId') == p1['id'] and 'similar' in a5.get('reviewWhy', ''), 'low confidence: To check with a reason (%s)' % a5.get('reviewWhy'))
    a6 = byT('th-a6')[0]
    check(a6.get('review') == 'check' and a6.get('reviewWhy') == 'Not sure this is a client', 'unsure email: To check "Not sure this is a client"')
    a7 = byT('th-a7')[0]
    check(a7.get('tfId') and pg.evaluate("window.__co.store().enquiries.some(e=>e.id===%s)" % json.dumps(a7['tfId'])), 'matches a Typeform enquiry by email: linked (Also in Typeform)')
    check(len(L) == 4, 'one person = one enquiry: 4 records for 7 threads (%d)' % len(L))
    chk = pg.locator('[data-act="gq-ft"][data-v="check"]')
    check(chk.count() == 1 and chk.inner_text().strip().endswith('2'), 'To check chip with count: ' + (chk.inner_text() if chk.count() else ''))
    check(pg.locator('#v-enq .gq-tr:not(.gq-th)').count() == 2, 'To check items are not in the main list')
    check(pg.evaluate("window.__bulk.split([%s]).skip[0][1]" % json.dumps(a5['id'])) == 'Waiting in To check', 'To check items are left out of bulk email')
    # bulk all: the Typeform-linked Gmail enquiry counts once
    pg.click('.gq-tabs [data-v="tf"]'); pg.wait_for_timeout(200); pg.select_option('#bm-qp', 'src:all'); pg.wait_for_timeout(200)
    selall = pg.evaluate('window.__bulk.sel()')
    check(len(selall) == 3 and a7['id'] not in selall, 'All enquiries: the Gmail enquiry that is also in Typeform is picked once (%d)' % len(selall))
    pg.evaluate("window.__bulk.state().sel.clear()"); pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200)
    chk.click(); pg.wait_for_timeout(200)
    t = pg.locator('#v-enq').inner_text()
    check('we remember and never ask again' in t and 'How syncing avoids duplicates' in t and 'Existing enquiry' in t, 'To check screen: intro, existing enquiry box, how-it-works note')
    check(pg.locator('[data-act="gq-rv"][data-v="merge"]').count() == 1 and pg.locator('[data-act="gq-rv"][data-v="keep"]').count() == 2 and pg.locator('[data-act="gq-rv"][data-v="not"]').count() == 2, 'buttons: Same person — merge / Keep as new enquiry / Not an enquiry')
    pg.screenshot(path=SHOTS + '/tocheck-1300.png', full_page=True)
    pg.click('[data-act="gq-rv"][data-v="merge"][data-id="%s"]' % a5['id']); pg.wait_for_timeout(200)
    pg.click('[data-act="gq-rv"][data-v="not"][data-id="%s"]' % a6['id']); pg.wait_for_timeout(200)
    p1 = [e for e in gl(pg) if e['id'] == p1['id']][0]
    check('th-a5' in p1['threadIds'] and not pg.evaluate("window.__gq.get(%s)" % json.dumps(a5['id'])), 'Same person — merge: moved into the enquiry')
    check(pg.evaluate("window.__gq.get(%s).review" % json.dumps(a6['id'])) == 'rejected', 'Not an enquiry: remembered')
    check(pg.locator('[data-act="gq-ft"][data-v="check"]').count() == 0, 'To check chip gone when empty')
    # detail: every conversation, reply to the latest
    pg.evaluate("window.__gq.open(%s)" % json.dumps(p1['id'])); pg.wait_for_timeout(300)
    t = pg.locator('#v-enq').text_content()
    check('5 conversations' in t and 'Conversation 1' in t and 'replies go here' in t, 'detail shows every conversation')
    pg.screenshot(path=SHOTS + '/detail-merged-1300.png', full_page=True)
    pg.fill('#gq-r-body', 'Hi Priya, thanks for all your emails.'); pg.click('[data-act="gq-send"]'); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(500)
    sm = calls(pg, 'Gmail', 'send_message')
    check(sm and sm[-1][2]['replyThreadId'] == 'th-a5' and sm[-1][2].get('replyToMessageId') == 'a5', 'reply goes to the latest conversation ' + json.dumps(sm[-1][2] if sm else {})[:120])
    pg.evaluate("window.__gq.open(%s)" % json.dumps(a7['id'])); pg.wait_for_timeout(300)
    check(pg.locator('[data-act="gq-tfopen"]').count() == 1, '"Also in Typeform" link on the detail')
    # sync again: nothing re-added, rejected thread not read again
    n0 = len(calls(pg, 'Gmail', 'get_thread'))
    pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1500)
    gt = [c[2]['threadId'] for c in calls(pg, 'Gmail', 'get_thread')[n0:]]
    check(len(gl(pg)) == 3 and 'th-a6' not in gt, 'sync again: nothing re-added; the "Not an enquiry" thread is not read again (%d records)' % len(gl(pg)))
    check(not [k for k in gt if k == 'th-x'], 'no unknown threads')
    # incremental: search window from the last sync minus one day; known threads re-checked even if search finds nothing
    last = pg.evaluate('window.__gq.set().lastSync')
    q = calls(pg, 'Gmail', 'search_threads')[-1][2]['query']
    exp = pg.evaluate("(()=>{const d=new Date(new Date(%s).getTime()-864e5);return d.getFullYear()+'/'+String(d.getMonth()+1).padStart(2,'0')+'/'+String(d.getDate()).padStart(2,'0');})()" % json.dumps(last))
    pg.evaluate("window.__T['th-a7'].push({id:'a7b',sender:'Avery Quill <avery.quill@example.com>',labelIds:['INBOX'],date:new Date().toISOString(),subject:'Re: Quote for my build',plaintextBody:'Any news?'});window.__searchEmpty=true")
    pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1500)
    check(any(m['id'] == 'a7b' for m in pg.evaluate("window.__gq.get(%s).messages" % json.dumps(a7['id']))), 'known conversation re-checked: new reply found even when the search finds nothing')
    sq = calls(pg, 'Gmail', 'search_threads')[-1][2]['query']
    exp = pg.evaluate("(()=>{const d=new Date(new Date(%s).getTime()-864e5);return d.getFullYear()+'/'+String(d.getMonth()+1).padStart(2,'0')+'/'+String(d.getDate()).padStart(2,'0');})()" % json.dumps(pg.evaluate("window.__lastBefore||null") or last))
    check(('after:' + exp) in sq, 'search window: last sync minus one day (%s in %s)' % (exp, sq[-20:]))
    last2 = pg.evaluate('window.__gq.set().lastSync')
    pg.evaluate("window.__failThread='th-a1';window.__T['th-a1'].push({id:'a1c',sender:'Priya Example <priya.e@example.com>',labelIds:['INBOX'],date:new Date().toISOString(),subject:'Re',plaintextBody:'x'})")
    pg.wait_for_timeout(50); pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1500)
    check(pg.evaluate('window.__gq.set().lastSync') == last2, 'last sync time kept only after a run with no errors')
    hdr = pg.evaluate("Object.keys(window.__cells).filter(k=>k.endsWith(\"|'Gmail enquiries'|1\")).map(k=>window.__cells[k])[0]||[]")
    check(not hdr or ('Review' in hdr and 'All Gmail thread ids' in hdr), 'backup columns: Review and all thread ids ' + str(hdr[-6:]))
    check(not pg.errs, 'no page errors (dedupe) ' + str(pg.errs[:2]))
    pg.close()


    # ---------- who is a client: rules, RSVP forms, AI, reset once, start over ----------
    pg = page(br)
    pg.evaluate(r"""(()=>{const iso=(d)=>{const x=new Date();x.setDate(x.getDate()-d);return x.toISOString();};let n=0;const m=(sender,subject,body)=>[{id:'c'+(++n),sender,labelIds:['INBOX'],date:iso(1),subject,plaintextBody:body}];
      window.__T={
       'v1':m('Sam Siding <sam@exterior-sample.test>','Exterior Construction Services for Upcoming Custom Home Projects','Hi, we are a siding and roofing company. We provide exterior services for your projects and would love to quote your next custom home build.'),
       'v2':m('Example Inspections <billing@inspect-sample.test>','Invoice 9062 from Example Inspections','Please find attached invoice 9062 for the new build home inspection. Payment is due in 30 days.'),
       'v3':m('Example Inspections <office@inspect-sample.test>','Appointment Reminder: New (Build) Home Inspection is on Tuesday at 12:30pm','This is a reminder of your new build home inspection appointment on Tuesday at 12:30pm.'),
       'v4':m('Pat Lens <pat@studio-sample.test>','Introduction - Sample Builders - photoshoot','Hello, I am a photographer and would love to do a photoshoot of your latest custom home.'),
       'v5':m('Alex Ventures <alex@ventures-sample.test>','Collaborative Opportunity','We would like to explore a collaborative opportunity with your building company.'),
       'v6':m('Reel Example <hello@reel-sample.test>','Video shoot','We make videos for home builders. Can we schedule a video shoot of your next build?'),
       'v7':m('Cabinet Example <sales@cabinet-sample.test>','A designer-led cabinet partner - Example Kitchens','We are a designer-led cabinet partner for builders. Our services include custom kitchens for your clients.'),
       'k1':m('Morgan Client <morgan.c@example.com>','New home','We just bought a lot in Sample Park and want to build a 2-storey with a suite, what would it cost?'),
       'k2':m('Taylor Home <taylor.h@example.com>','Bungalow','Thinking about a knock-down rebuild of our bungalow. Could you give us a rough idea of cost?'),
       'r1':m('Website <no-reply@builder.example>','Open house RSVP: Jane Example','Name: Jane Example\nEmail: jane.e@example.com\nPhone: 555-010-3001\nGuests: 2'),
       'r2':m('Website <no-reply@builder.example>','Show Home RSVP','Form: Show Home RSVP\nName: Kim Sample\nEmail: kim.s@example.com\nPhone: 555-010-3002'),
       'r3':m('Website <no-reply@builder.example>','RSVP - Saturday open house','Name: Lou Test\nEmail: lou.t@example.com'),
       'n1':m('Shop <no-reply@shop-sample.test>','Your order has shipped','Your order confirmation and shipping details.'),
       'v8':m('No Reply Aws <no-reply-aws@cloud-sample.test>','RE:[CASE 179603976600829] SES: Production Access','Hello, your support case about production access was updated. Thanks for building with us.'),
       'v9':m('Quote <quote@lumber-sample.test>','Quote 4471','Please find our quote for the lumber package for your custom home build.'),
       'v10':m('Aguito <aguito@stairs-sample.test>','Stairs for your next build','Hi, we build custom stairs and railings for new homes. We would like to quote your next custom home.'),
       'p1':m('Jordan Buyer <jordan.buyer@gmail.test>','Presale question','Hi, we are interested in the presale at Sample Lakeview. Is the lot on Sample Way still for sale and what is the price?'),
       'p2':m('Lee Biz <lee@acme-sample.test>','Show home','Is the show home for sale? Our clients may want it.')};})()""")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1800)
    L = gl(pg); byT = lambda th: ([e for e in gl(pg) if th in (e.get('threadIds') or [e['threadId']])] or [None])[0]
    for th in ('v1', 'v2', 'v3', 'v4', 'v5', 'v6', 'v7', 'n1', 'v8', 'v9', 'v10', 'p2'):
        e = byT(th)
        check(e is None or (e.get('review') == 'check'), 'not a client, not a Build enquiry: %s -> %s' % (th, 'left out' if e is None else 'To check: ' + e.get('reviewWhy', '')))
    skipm = pg.evaluate('window.__co.store().salesSettings.gmailSeen.skip')
    check(sum(1 for k in ('v1', 'v2', 'v3', 'v4', 'v5', 'v6', 'v7') if k in skipm) >= 6 and all(str(skipm.get(k, 'other')).startswith('other') for k in ('v1', 'v2')), 'left-out emails recorded with the reason ' + str({k: skipm.get(k) for k in ('v1', 'v2', 'v4')}))
    k1, k2 = byT('k1'), byT('k2')
    check(k1 and k1['type'] == 'build' and k1.get('review') != 'check', 'client: "We just bought a lot ... want to build" -> Build enquiry')
    check(k2 and k2['type'] == 'build' and k2.get('review') != 'check', 'client: "knock-down rebuild of our bungalow" -> Build enquiry')
    for th, em in (('r1', 'jane.e@example.com'), ('r2', 'kim.s@example.com'), ('r3', 'lou.t@example.com')):
        e = byT(th)
        check(e and e['type'] == 'rsvp' and e.get('review') != 'check' and e['email'] == em, 'RSVP form from a no-reply sender: %s -> Open house RSVP, email %s' % (th, e and e['email']))
    check(pg.locator('#v-enq .gq-tb.gq-t-rsvp').count() == 3, 'RSVP badges shown')
    p1 = byT('p1')
    check(p1 and p1['type'] == 'presale' and p1.get('review') != 'check', 'a person asking about the presale / a lot for sale -> Pre-sale enquiry')
    check(pg.locator('#v-enq .gq-tb.gq-t-presale').count() == 1 and pg.locator('[data-act="gq-ft"][data-v="presale"]').inner_text().strip().endswith('1'), 'Pre-sale badge and chip with count')
    for th in ('v8', 'v9', 'v10'): check(str(pg.evaluate("window.__co.store().salesSettings.gmailSeen.skip[%s]||''" % json.dumps(th))).startswith('other') or (byT(th) or {}).get('review') == 'check', 'support case / supplier quote / trade supplier left out: %s (%s)' % (th, pg.evaluate("window.__co.store().salesSettings.gmailSeen.skip[%s]||''" % json.dumps(th))))
    pg.click('.gq-tabs [data-v="tf"]'); pg.wait_for_timeout(200)
    check('gm:presale' in pg.evaluate("[...document.querySelectorAll('#bm-qp option')].map(o=>o.value).join(',')"), 'bulk Quick pick: Gmail pre-sale enquiries')
    pg.select_option('#bm-qp', 'gm:presale'); pg.wait_for_timeout(200)
    check(pg.evaluate('window.__bulk.sel()') == [p1['id']], 'Quick pick picks the pre-sale enquiry')
    pg.evaluate("window.__bulk.state().sel.clear()"); pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200)
    pg.screenshot(path=SHOTS + '/sorted-1300.png', full_page=True)
    check(pg.evaluate("window.__gq.rules('Invoice 9062','Payment due','billing@x.test').type") == 'other', 'rules: invoice is not a client')
    check(pg.evaluate("window.__gq.rules('Custom home','We build custom homes','a@x.test').type") == 'other' and pg.evaluate("window.__gq.rules('Custom home','We build custom homes','a@x.test').conf") == 'low', '"build" / "custom home" alone is not enough')
    # reply goes to the form's email
    pg.evaluate("window.__gq.open(%s)" % json.dumps(byT('r1')['id'])); pg.wait_for_timeout(300)
    pg.fill('#gq-r-body', 'Hi Jane, see you Saturday.'); pg.click('[data-act="gq-send"]'); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(400)
    sm = calls(pg, 'Gmail', 'send_message')
    check(sm and sm[-1][2]['to'] == ['jane.e@example.com'] and sm[-1][2]['replyThreadId'] == 'r1', 'reply to an RSVP form goes to the form email, in the same thread')
    # sync again: left-out emails are not read again
    n0 = len(calls(pg, 'Gmail', 'get_thread')); pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1500)
    gt = [c[2]['threadId'] for c in calls(pg, 'Gmail', 'get_thread')[n0:]]
    check(not [t for t in gt if t in skipm], 'left-out threads are never read again as new')
    # AI path
    pg.evaluate("window.__gq.setS('aiCheck',true)")
    pg.evaluate(r"""(()=>{window.__sampleOn=true;window.__aim.reset();const iso=new Date().toISOString();
      window.__T['a1']=[{id:'ai1',sender:'Drew Vendor <drew@vendor-sample.test>',labelIds:['INBOX'],date:iso,subject:'Quick question about your homes',plaintextBody:'Hello, I had a look at your homes and have a question.'}];
      window.__T['a2']=[{id:'ai2',sender:'Robin Prospect <robin.p@example.com>',labelIds:['INBOX'],date:iso,subject:'Question',plaintextBody:'Hello, can we talk about a house for our family on the acreage?'}];
      window.__T['a3']=[{id:'ai3',sender:'Casey Maybe <casey.m@example.com>',labelIds:['INBOX'],date:iso,subject:'Hi',plaintextBody:'Hello there, a question for you.'}];
      window.__aiCls=p=>/Drew Vendor/.test(p)?{type:'other',confidence:0.95,reason:'A supplier asking for business'}:/Robin Prospect/.test(p)?{type:'client_build',confidence:0.9,reason:'Wants a house built for their family'}:{type:'client_build',confidence:0.4,reason:'Unclear'};})()""")
    pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1800)
    check(pg.evaluate('window.__clsN||0') >= 3, 'the AI helper is asked to sort new emails (%d)' % pg.evaluate('window.__clsN||0'))
    check(byT('a1') is None and 'supplier' in str(pg.evaluate("window.__co.store().salesSettings.gmailSeen.skip['a1']")), 'AI says other with high confidence: left out, reason kept')
    a2 = byT('a2'); check(a2 and a2['type'] == 'build' and a2.get('review') != 'check', 'AI says client: Build enquiry (rules alone were not sure)')
    a3 = byT('a3'); check(a3 and a3.get('review') == 'check' and 'Not sure' in a3.get('reviewWhy', ''), 'AI not confident: To check (%s)' % (a3 and a3.get('reviewWhy')))
    # start over button
    pg.evaluate("window.__pub0=window.__pub")
    pg.evaluate("window.__gq.state().C=null"); pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-set"]'); pg.wait_for_timeout(200)
    pg.click('[data-act="gq-clear-all"]'); pg.wait_for_timeout(200)
    check(pg.locator('#qmodal').is_visible() and 'Gmail itself is not changed' in pg.locator('#qmodal').inner_text(), 'Clear and start over: confirm popup says Gmail is not changed')
    pg.click('#qmok'); pg.wait_for_timeout(300)
    st = pg.evaluate('window.__co.store().salesSettings')
    check(len(st.get('gmailEnquiries') or []) == 0 and not st.get('gmailSeen') and not st['gmail'].get('lastSync') and st['gmail'].get('clientWords'), 'cleared: no Gmail enquiries, nothing remembered, settings kept')
    for _ in range(20):
        if pg.evaluate('window.__pub') > pg.evaluate('window.__pub0'): break
        pg.wait_for_timeout(300)
    check(pg.evaluate('window.__pub') > pg.evaluate('window.__pub0') and '"gmailEnquiries":[]' in pg.evaluate('window.__html||""'), 'the clear is saved for the team')
    check(not pg.errs, 'no page errors (sorting) ' + str(pg.errs[:2]))
    pg.close()
    # reset once: a store from the earlier version is cleared on load, saved for the team, and not again
    pg = br.new_page(viewport={'width': 1300, 'height': 900}); pg.errs = []; pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.add_init_script(r"""(()=>{const u=window.claude.use;window.__old=true;})()""")
    html = open(APP).read()
    import re as _re
    m = _re.search(r'(<script id="store" type="application/json">)([\s\S]*?)(</script>)', html)
    st = json.loads(m.group(2)); ss = st.setdefault('salesSettings', {})
    ss['gmail'] = {'buildWords': 'enquiry, inquiry, custom home, build, quote, new home, renovation', 'rsvpWords': 'RSVP, open house, show home', 'lastSync': '2026-11-30T15:00:00Z', 'lastSyncN': 7, 'skipFrom': 'typeform, newsletter, mailchimp', 'days': 60}
    ss['gmailEnquiries'] = [{'id': 'gmeold1', 'source': 'gmail', 'threadId': 'old-1', 'name': 'Old Vendor', 'subject': 'Video shoot', 'type': 'build', 'status': 'new', 'messages': []}]
    ss['gmailSeen'] = {'skip': {'x': 'ours'}}
    old = os.path.join(SHOTS, 'old-store.html'); open(old, 'w').write(html[:m.start(2)] + json.dumps(st).replace('<', '\\u003c') + html[m.end(2):])
    pg.goto('file://' + old + '#enq'); pg.wait_for_timeout(2500)
    s2 = pg.evaluate('window.__co.store().salesSettings')
    check(len(s2.get('gmailEnquiries') or []) == 0 and not s2.get('gmailSeen') and not s2['gmail'].get('lastSync') and s2['gmail'].get('resetV') == 2, 'reset once: Gmail enquiries from the earlier version cleared on load')
    check(s2['gmail'].get('days') == 60 and 'buildWords' not in s2['gmail'] and 'private viewing' in s2['gmail'].get('rsvpWords', ''), 'reset keeps the settings and moves old default lists to the new ones')
    for _ in range(20):
        if pg.evaluate('window.__pub') > 0: break
        pg.wait_for_timeout(300)
    check(pg.evaluate('window.__pub') >= 1 and '"resetV":2' in pg.evaluate('window.__html||""'), 'reset reaches the team save')
    check(pg.evaluate('window.__gq.resetOnce()') is False, 'reset does not run again')
    check(not pg.errs, 'no page errors (reset) ' + str(pg.errs[:2]))
    pg.close()


    # ---------- round 3: chip counts follow filters, backup sheet link, staged changes, every send asks ----------
    pg = page(br)
    pg.evaluate("window.__T={'th-b1':window.__T['th-b1'],'th-r1':window.__T['th-r1'],'th-b2':window.__T['th-b2']}")
    # Typeform list: Assigned to "Me" with nobody assigned -> every chip 0, like the rows
    pg.evaluate("(()=>{const W=window.__co.store().salesSettings;W.team=[{id:'p1',name:'Kit Example'}];window.__as.setMe('p1');window.__enq.draw();})()"); pg.wait_for_timeout(200)
    c0 = dict(pg.evaluate('window.__as.chipCounts()'))
    check(c0.get('all') == 2 and c0.get('new') == 2, 'Typeform chips before filtering: ' + str(c0))
    pg.select_option('#as-filter', 'me'); pg.wait_for_timeout(250)
    c1 = dict(pg.evaluate('window.__as.chipCounts()'))
    check(all(v == 0 for v in c1.values()) and 'No enquiries match' in pg.locator('#v-enq').inner_text(), 'Assigned to Me (nobody assigned): every chip shows 0, like the rows ' + str(c1))
    pg.select_option('#as-filter', ''); pg.fill('#enq-q', 'Avery'); pg.wait_for_timeout(400)
    c2 = dict(pg.evaluate('window.__as.chipCounts()'))
    check(c2.get('all') == 1 and c2.get('new') == 1 and pg.locator('#v-enq .enq-tr:not(.enq-th)').count() == 1, 'search: chips count the 1 shown ' + str(c2))
    pg.fill('#enq-q', ''); pg.wait_for_timeout(300)
    # Gmail list chips follow Status / Assigned / search
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1500)
    gc = lambda: {b.get_attribute('data-v'): int(b.locator('b').inner_text()) for b in pg.locator('[data-act="gq-ft"]').all()}
    check(gc().get('all') == 3, 'Gmail chips before filtering ' + str(gc()))
    pg.fill('#gq-q', 'Casey'); pg.wait_for_timeout(400)
    check(gc() .get('all') == 1 and gc().get('rsvp') == 1 and gc().get('build') == 0, 'Gmail search: chips count what is shown ' + str(gc()))
    pg.fill('#gq-q', ''); pg.wait_for_timeout(300); pg.select_option('#gq-st', 'contacted'); pg.wait_for_timeout(250)
    check(gc().get('all') == 0 and 'No Gmail enquiries match' in pg.locator('#v-enq').inner_text(), 'Gmail status filter: chips 0 like the rows ' + str(gc()))
    pg.select_option('#gq-st', ''); pg.wait_for_timeout(250)
    # backup sheet: link on the status line and a card in Sales settings
    for _ in range(40):
        if pg.evaluate("(window.__es.state().line||{}).t") == 'Saved · backed up': break
        pg.wait_for_timeout(300)
    sid = (pg.evaluate('window.__es.state().ids') or {}).get('sheet')
    lk = pg.locator('#v-enq .es-st a.es-open')
    check(sid and lk.count() == 1 and lk.get_attribute('href') == 'https://docs.google.com/spreadsheets/d/%s/edit' % sid and lk.get_attribute('target') == '_blank' and lk.get_attribute('rel') == 'noopener', '"Open backup sheet" link on the status line with the sheet URL')
    check(lk.bounding_box()['height'] >= 44, 'link 44 px tall')
    pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(300)
    card = pg.locator('#v-enq .gq-bk')
    check(card.count() == 1 and 'Google Sheets backup' in card.inner_text() and 'Gmail enquiries' in card.inner_text() and 'never changed' in card.inner_text(), 'Sales settings: Google Sheets backup card with the tabs and the plain line')
    ob = card.locator('a.gq-bkopen')
    check(ob.count() == 1 and ob.get_attribute('href').endswith('/d/%s/edit' % sid) and ob.get_attribute('target') == '_blank' and ob.bounding_box()['height'] >= 44, '"Open in Google Sheets" button opens the sheet in a new tab')
    check(pg.locator('#v-enq .gq-bk').evaluate("e=>e.parentElement.firstElementChild===e"), 'the backup card is the first card in Sales settings')
    pg.screenshot(path=SHOTS + '/settings-backup-1300.png', full_page=True)
    # staged changes on a Gmail enquiry
    e0 = gl(pg)[0]; pg.evaluate("window.__gq.open(%s)" % json.dumps(e0['id'])); pg.wait_for_timeout(300)
    pub0 = pg.evaluate('window.__pub'); per0 = pg.evaluate("JSON.stringify(window.__gq.get(%s))" % json.dumps(e0['id']))
    check(pg.locator('.gq-dbar').count() == 0, 'no Save changes bar before a change')
    pg.focus('#gq-st-sel'); pg.keyboard.press('ArrowDown'); pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(200)
    pg.select_option('#gq-st-sel', 'quote'); pg.select_option('#gq-type-sel', 'presale'); pg.wait_for_timeout(200)
    check(pg.evaluate("JSON.stringify(window.__gq.get(%s))" % json.dumps(e0['id'])) == per0, 'changing Status / Type does not change the enquiry yet')
    check(pg.locator('.gq-dbar').count() == 1 and 'unsaved change' in pg.locator('.gq-dbar').inner_text(), 'Save changes / Discard bar appears')
    check(pg.locator('#gq-st-sel').input_value() == 'quote' and pg.locator('#gq-type-sel').input_value() == 'presale', 'the dropdowns show the picked values')
    pg.click('[data-act="gq-ddiscard"]'); pg.wait_for_timeout(200)
    check(pg.locator('#gq-st-sel').input_value() == (e0['status'] or 'new') and pg.locator('.gq-dbar').count() == 0, 'Discard puts the values back')
    pg.select_option('#gq-st-sel', 'meeting'); pg.click('[data-act="gq-edit"]'); pg.wait_for_timeout(150); pg.fill('#gq-c-phone', '555-010-9999'); pg.locator('#gq-c-phone').dispatch_event('change'); pg.wait_for_timeout(200)
    pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200)
    check(pg.locator('#dmodal').is_visible() and pg.locator('#d-keep').inner_text().strip() == 'Go back', 'leaving with unsaved changes: Save / Discard / Go back popup')
    pg.click('#d-keep'); pg.wait_for_timeout(150)
    check(pg.locator('.gq-dbar').count() == 1, 'Go back keeps the changes on screen')
    pg.screenshot(path=SHOTS + '/detail-staged-1300.png', full_page=True)
    pg.click('[data-act="gq-dsave"]'); pg.wait_for_timeout(400)
    e1 = pg.evaluate("window.__gq.get(%s)" % json.dumps(e0['id']))
    check(e1['status'] == 'meeting' and e1['phone'] == '555-010-9999' and any('Status:' in n['text'] for n in e1['notes']) and pg.locator('.gq-dbar').count() == 0, 'Save changes applies them (with the status note)')
    pg.wait_for_timeout(1500)
    check(pg.evaluate('window.__pub') > pub0, 'saved for the team after Save changes')
    # every send asks: Typeform enquiry Send from Gmail, bulk test email; the bulk run is not asked again
    pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200); pg.click('.gq-tabs [data-v="tf"]'); pg.wait_for_timeout(200)
    tid = pg.evaluate('window.__co.store().enquiries[0].id'); pg.evaluate("document.querySelector('[data-act=\"enq-open\"][data-id=\"%s\"]').click()" % tid); pg.wait_for_timeout(300)
    pg.click('#v-enq [data-act="enq-send"]'); pg.wait_for_timeout(400)
    for _ in range(20):
        if not pg.evaluate("window.__aim&&window.__aim.state()&&window.__aim.state().st==='busy'"): break
        pg.wait_for_timeout(200)
    n0 = len(calls(pg, 'Gmail', 'send_message'))
    pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(300)
    check(pg.locator('#qmodal').is_visible() and pg.locator('#qmt').inner_text() == 'Send this email?' and len(calls(pg, 'Gmail', 'send_message')) == n0, 'Typeform enquiry Send from Gmail asks first')
    pg.click('#qmodal [data-act="q-cancel"]'); pg.wait_for_timeout(300)
    check(len(calls(pg, 'Gmail', 'send_message')) == n0 and pg.locator('#comodal').is_visible() and pg.locator('#comodal .enq-err').count() == 0, 'Go back: nothing sent, the window stays, no error')
    pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(500)
    check(len(calls(pg, 'Gmail', 'send_message')) == n0 + 1, 'Send email: sent once')
    pg.evaluate("window.__bulk.setGap(40)"); pg.click('[data-act="enq-back"]'); pg.wait_for_timeout(200)
    pg.select_option('#bm-qp', 'gm:all'); pg.wait_for_timeout(200); pg.click('[data-act="bm-open"]'); pg.wait_for_timeout(300)
    pg.fill('#bm-me', 'me@example.com'); n1 = len(calls(pg, 'Gmail', 'send_message'))
    pg.click('[data-act="bm-test"]'); pg.wait_for_timeout(300)
    check(pg.locator('#qmodal').is_visible() and 'me@example.com' in pg.locator('#qmx').inner_text() and len(calls(pg, 'Gmail', 'send_message')) == n1, 'bulk "Send a test to yourself" asks first')
    pg.click('#qmok'); pg.wait_for_timeout(400)
    check(len(calls(pg, 'Gmail', 'send_message')) == n1 + 1, 'test email sent once after Send email')
    pg.fill('#bm-sub', 'Hello'); pg.fill('#bm-body', 'Hi {first name}.'); pg.click('[data-act="bm-review"]'); pg.wait_for_timeout(250)
    check(pg.evaluate("document.activeElement&&document.activeElement.dataset.act") == 'bm-back', 'bulk confirm step: Go back has the focus')
    pg.screenshot(path=SHOTS + '/bulk-confirm-1300.png')
    k = int(re.search(r'Send (\d+)', pg.locator('#bm-go').inner_text()).group(1)); n2 = len(calls(pg, 'Gmail', 'send_message'))
    pg.click('#bm-go'); pg.wait_for_timeout(1500)
    check(len(calls(pg, 'Gmail', 'send_message')) == n2 + k and pg.locator('#qmodal').is_hidden(), 'bulk run: its own confirm step, not asked again per person (%d sent)' % k)
    check(not pg.errs, 'no page errors (round 3) ' + str(pg.errs[:2]))
    pg.close()
    for W, dark in ((1300, False), (1300, True), (768, False), (768, True), (390, False), (390, True), (375, False), (375, True)):
        tag = '%d%s' % (W, '-dark' if dark else '')
        pg = page(br, W, dark); pg.evaluate("window.__T={'th-b1':window.__T['th-b1'],'th-r1':window.__T['th-r1']}")
        pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.evaluate('window.__gq.sync()'); pg.wait_for_timeout(1300)
        pg.evaluate("window.__gq.open(window.__gq.list()[0].id)"); pg.wait_for_timeout(300)
        pg.select_option('#gq-st-sel', 'quote'); pg.wait_for_timeout(200)
        layout(pg, 'staged ' + tag); pg.screenshot(path=SHOTS + '/staged-%s.png' % tag, full_page=False)
        pg.click('[data-act="gq-ddiscard"]'); pg.wait_for_timeout(150)
        pg.fill('#gq-r-body', 'Hi there, thanks for your email. Would Tuesday suit?'); pg.click('[data-act="gq-send"]'); pg.wait_for_timeout(300)
        pg.screenshot(path=SHOTS + '/sendq-%s.png' % tag); check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'send question: no horizontal scroll ' + tag)
        pg.keyboard.press('Escape'); pg.wait_for_timeout(150); pg.evaluate("window.__gq.state().C=null"); pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200)
        for _ in range(30):
            if pg.locator('#v-enq .es-open').count(): break
            pg.wait_for_timeout(300)
        layout(pg, 'list+link ' + tag); pg.screenshot(path=SHOTS + '/statuslink-%s.png' % tag)
        pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(300)
        layout(pg, 'settings backup ' + tag); pg.locator('#v-enq .gq-bk').screenshot(path=SHOTS + '/backupcard-%s.png' % tag)
        check(not pg.errs, 'no page errors ' + tag + ' ' + str(pg.errs[:2]))
        pg.close()

    # ---------- not connected ----------
    pg = page(br)
    pg.evaluate("window.__gmFail='server_not_connected'")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(600)
    check('not connected' in pg.locator('#v-enq').inner_text() and len(gl(pg)) == 0, 'Gmail not connected: plain message, nothing changed')
    pg.close()

    # ---------- RSVP form email sent from our own address (website form uses the company Gmail) ----------
    pg = page(br)
    pg.evaluate(r"""(()=>{const iso=new Date(Date.now()-3600e3).toISOString();
      window.__T={'th-own':[{id:'own1',sender:'Sample Show Home <info@builder.example>',labelIds:['INBOX','SENT'],date:iso,subject:'Open house RSVP: Sunday, December 6 \u00b7 1 guest \u00b7 Pat Visitor \u00b7 designer meet and greet',
        plaintextBody:'Open house RSVP\nComing on: Sunday, December 6, 1:00 PM \u2013 3:00 PM\nGuests: 1\nDesigner meet and greet: Yes, asked for one\nName: Pat Visitor\nExpected so far: Sunday, December 6: 1 guests\nSent from the show home page. Contact details are optional on this form.'}],
        'th-own2':[{id:'own2',sender:'Sample Show Home <info@builder.example>',labelIds:['INBOX'],date:iso,subject:'Open house RSVP: Saturday, December 5 \u00b7 2 guests',plaintextBody:'Open house RSVP\n\nComing on\nSaturday, December 5, 1:00 PM\n\nGuests\n2\n\nName\nLee Visitor\n\nSent from the show home page.'}],
        'th-ours':[{id:'ours1',sender:'Sales <info@builder.example>',labelIds:['SENT'],date:iso,subject:'Your quote',plaintextBody:'Here is the quote.'}]};
      window.__own=['th-own','th-own2','th-ours'];window.__T['th-ours'][0].sender='Sales <info@builder.example>';})()""")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1500)
    L = gl(pg)
    own = [e for e in L if e.get('threadId') == 'th-own']
    check(len(own) == 1 and own[0].get('type') == 'rsvp' and own[0].get('name') == 'Pat Visitor', 'RSVP form email sent from our own address is pulled as an Open house RSVP (name from the form) %s' % [(e.get('type'), e.get('name')) for e in own])
    o2 = [e for e in L if e.get('threadId') == 'th-own2']
    check(len(o2) == 1 and o2[0].get('type') == 'rsvp' and o2[0].get('name') == 'Lee Visitor', 'RSVP form with each label on its own line: name read from the next line %s' % [(e.get('type'), e.get('name')) for e in o2])
    check(not [e for e in L if e.get('threadId') == 'th-ours'], 'a normal email we sent is still left out')
    check(any('subject:rsvp' in c[2]['query'] and '-from:me' not in c[2]['query'] for c in calls(pg, 'Gmail', 'search_threads')), 'a second search finds RSVP emails from our own address')
    pg.close()

    # ---------- newsletters / promotions are never RSVPs (real case: a pet-store Santa photo promo) ----------
    pg = page(br)
    pg.evaluate(r"""(()=>{const iso=new Date(Date.now()-3600e3).toISOString();
      window.__T={'th-promo':[{id:'pr1',sender:'Info <info@petstore.example>',labelIds:['INBOX'],date:iso,subject:'Our 6th Annual Santa Pet Photoshoot is coming to Petland!',
        plaintextBody:'Join us Sat, Dec 12 at Petland. $20 Santa photos support rescue homes and include raffle entries. RSVP now to save your spot at our open house!\nView in browser | Unsubscribe'}],
        'th-promo2':[{id:'pr2',sender:'Events <news@venue.example>',labelIds:['INBOX'],date:iso,subject:'Holiday market - RSVP',plaintextBody:'Come to our holiday market. RSVP below.\nYou are receiving this email because you subscribed. Manage preferences'}]};window.__own=[];})()""")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1500)
    L = gl(pg)
    check(not [e for e in L if e.get('threadId') == 'th-promo'], 'a promotion with "RSVP" / "open house" in the body is not added')
    check(not [e for e in L if e.get('threadId') == 'th-promo2' and e.get('type') == 'rsvp' and e.get('review') != 'check'], 'a newsletter with RSVP in the subject is not an Open house RSVP')
    # a newsletter already pulled as an RSVP by the earlier rules is hidden once (not deleted)
    pg.evaluate(r"""(()=>{const st=window.__co.store();const W=st.salesSettings||(st.salesSettings={});W.gmailEnquiries=(W.gmailEnquiries||[]).concat([{id:'gmeold1',source:'gmail',threadId:'th-old',threadIds:['th-old'],type:'rsvp',typeBy:'rule',name:'Info',email:'info@petstore.example',subject:'Our 6th Annual Santa Pet Photoshoot is coming to Petland!',
      messages:[{id:'o1',from:'info@petstore.example',fromName:'Info',subject:'Our 6th Annual Santa Pet Photoshoot is coming to Petland!',body:'Join us Sat, Dec 12. RSVP now to our open house!\nView in browser',ours:false}],notes:[],emails:[],statusHistory:[],status:'new'}]);
      if(W.gmail)delete W.gmail.recheckV;})()""")
    n = pg.evaluate("window.__gq.recheckOnce()")
    e = pg.evaluate("window.__gq.get('gmeold1')")
    check(e and e.get('type') == 'hide' and e.get('review') == 'rejected', 'the earlier wrongly pulled newsletter is hidden by the one-time recheck %s' % str(e and (e.get('type'), e.get('review'))))
    check(pg.evaluate("window.__gq.recheckOnce()") is False, 'the recheck runs once')
    pg.close()

    # ---------- AI check before listing (on by default): nothing is listed without it ----------
    pg = page(br)
    pg.evaluate("window.__gq.setS('aiCheck',true)")
    pg.evaluate(r"""(()=>{const iso=new Date(Date.now()-3600e3).toISOString();
      window.__T={'c1':[{id:'c1m',sender:'Jordan Sample <jordan.sample@gmail.com>',labelIds:['INBOX'],date:iso,subject:'Building on our lot',plaintextBody:'Hi, we just bought a lot and want to build a two storey home with a basement suite. What would it cost roughly?'}],
        'c2':[{id:'c2m',sender:'Kim Sample <kim.sample@gmail.com>',labelIds:['INBOX'],date:iso,subject:'Looking to build',plaintextBody:'We are looking to build our family home next year and have a budget in mind. Could you call me?'}]};window.__own=[];window.__sampleOn=false;})()""")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(1500)
    L = gl(pg)
    check(len(L) == 2 and all(e.get('review') == 'check' and 'Not checked by AI' in (e.get('reviewWhy') or '') for e in L), 'AI not available: client emails wait in To check, not listed %s' % [(e.get('review'), e.get('reviewWhy')) for e in L])
    pg.close()
    pg = page(br)
    pg.evaluate("window.__gq.setS('aiCheck',true)")
    pg.evaluate(r"""(()=>{const iso=new Date(Date.now()-3600e3).toISOString();window.__sampleOn=true;window.__aim.reset();
      window.__T={'c1':[{id:'c1m',sender:'Jordan Sample <jordan.sample@gmail.com>',labelIds:['INBOX'],date:iso,subject:'Building on our lot',plaintextBody:'Hi, we just bought a lot and want to build a two storey home with a basement suite. What would it cost roughly?'}],
        'c3':[{id:'c3m',sender:'Promo Sample <promo.sample@gmail.com>',labelIds:['INBOX'],date:iso,subject:'Open house RSVP: our gallery night',plaintextBody:'Join our gallery night, RSVP to our open house.'}]};window.__own=[];
      window.__aiCls=p=>/Jordan Sample/.test(p)?{type:'client_build',confidence:0.92,reason:'Wants a home built on their lot'}:{type:'other',confidence:0.9,reason:'An invitation to someone else’s event'};})()""")
    pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-sync"]'); pg.wait_for_timeout(2000)
    L = gl(pg)
    j = [e for e in L if e.get('threadId') == 'c1']
    check(len(j) == 1 and not j[0].get('review') and (j[0].get('cls') or {}).get('by') == 'ai', 'AI available: a client email is listed and marked Checked by AI')
    check(pg.locator('.gq-aichk').count() >= 1, '"Checked by AI" shown on the row')
    c3 = [e for e in L if e.get('threadId') == 'c3']
    check(not c3 or c3[0].get('review') == 'check', 'RSVP words but the AI says not a client: not listed (To check at most) %s' % str([(e.get('type'), e.get('review')) for e in c3]))
    pg.close()

    # ---------- screens: 375/390/768/1300, light + dark ----------
    SEED = '''(()=>{window.__gq.sync();})()'''
    for W, dark in ((1300, False), (1300, True), (768, False), (768, True), (390, False), (390, True), (375, False), (375, True)):
        tag = '%d%s' % (W, '-dark' if dark else '')
        pg = page(br, W, dark)
        pg.evaluate("localStorage.setItem('ec-gq-src','gm')"); pg.click('.gq-tabs [data-v="gm"]'); pg.wait_for_timeout(200)
        pg.evaluate(SEED); pg.wait_for_timeout(1200)
        pg.evaluate("(()=>{const L=window.__gq.list();window.__bulk.state().sel.add(L[0].id);window.__gq.draw();})()"); pg.wait_for_timeout(200)
        layout(pg, 'list ' + tag); pg.screenshot(path=SHOTS + '/list-%s.png' % tag, full_page=True)
        pg.evaluate("window.__gq.open(window.__gq.list()[0].id)"); pg.wait_for_timeout(300)
        layout(pg, 'detail ' + tag); pg.screenshot(path=SHOTS + '/detail-%s.png' % tag, full_page=True)
        pg.click('[data-act="gq-back"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-set"]'); pg.wait_for_timeout(200)
        layout(pg, 'settings ' + tag); pg.screenshot(path=SHOTS + '/settings-%s.png' % tag, full_page=True)
        pg.click('[data-act="gq-sback"]'); pg.wait_for_timeout(200); pg.click('[data-act="gq-bmopen"]'); pg.wait_for_timeout(300)
        layout(pg, 'bulk ' + tag); pg.screenshot(path=SHOTS + '/bulk-%s.png' % tag)
        check(not pg.errs, 'no page errors ' + tag + ' ' + str(pg.errs[:2]))
        pg.close()
    br.close()
print('ALL PASSED' if F == 0 else '%d FAILED' % F)
sys.exit(1 if F else 0)
