"""Sales view / Enquiries. usage: python3 tests/enq_test.py out/ALL-test.html
Mocked connectors: Zapier (Typeform lookup_responses, inspect_zapier_actions) and Gmail (send_message, get_thread, search_threads).
All names, emails and ids here are made up."""
import sys, os, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/enq'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
WRAP = r'''(()=>{window.__threads={};window.__gsent=0;window.__zapShape='typeform';window.__irep=null;
/* irepHomeRows comes from the irep module */
const R1=[{response_id:'r-001',submitted_at:'2026-11-20T21:41:00Z',answers:[
  {field:{id:'f1',ref:'full_name',type:'short_text',title:'Your name'},type:'text',text:'Avery Quill'},
  {field:{id:'f2',ref:'email',type:'email',title:'Email'},type:'email',email:'avery.quill@example.com'},
  {field:{id:'f3',ref:'phone',type:'phone_number',title:'Phone'},type:'phone_number',phone_number:'+15550100001'},
  {field:{id:'f4',ref:'lot',type:'short_text',title:'Where is the lot?'},type:'text',text:'Lot 4, Sample Ridge'},
  {field:{id:'f5',ref:'build',type:'multiple_choice',title:'What would you like to build?'},type:'choice',choice:{label:'Custom bungalow'}},
  {field:{id:'f6',ref:'budget',type:'dropdown',title:'Budget range'},type:'choice',choice:{label:'$600k to $700k'}},
  {field:{id:'f7',ref:'when',type:'dropdown',title:'When would you like to start?'},type:'choice',choice:{label:'Spring 2027'}},
  {field:{id:'f8',ref:'msg',type:'long_text',title:'Tell us about your project'},type:'text',text:'Three bedrooms and a double garage.'}]},
 {response_id:'r-002',submitted_at:'2026-11-22T10:00:00Z',answers:[
  {field:{id:'f1',ref:'full_name',type:'short_text',title:'Your name'},type:'text',text:'Blake Fennimore'},
  {field:{id:'f2',ref:'email',type:'email',title:'Email'},type:'email',email:'blake.f@example.com'}]}];
const FLAT=[{'First name':'Casey','Last name':'Marlow','Email address':'casey.m@example.com','Budget':'$400k','Submitted At':'2026-11-25T08:00:00Z','Token':'flat-1'}];
const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Zapier'){window.__calls.push([s,t,i]);if(window.__zapFail)throw {code:window.__zapFail,message:window.__zapFail};
    if(t==='inspect_zapier_actions')return {payload:{content:[{type:'text',text:JSON.stringify([{app:'Typeform',actions:[{key:'lookup_responses',params:[{key:'formId',dynamic_enum_values:[{value:'FORM1',label:'Website quote request'},{value:'FORM2',label:'Display home sign-up'}]}]}]}])}]}};
    if(t==='execute_zapier_read_action'){if(window.__zapShape==='flat')return {payload:{results:FLAT}};
      if(window.__zapShape==='text')return {payload:{content:[{type:'text',text:JSON.stringify({results:[{items:R1}]})}]}};
      return {payload:{results:[{total_items:2,items:R1}]}};}
    return {payload:{}};}
  if(s==='Gmail'){window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:window.__gmFail,message:window.__gmFail};
    if(t==='send_message'){window.__gsent++;const th=i.replyThreadId||('th-'+window.__gsent);const id='m-out-'+window.__gsent;(window.__threads[th]=window.__threads[th]||[]).push({id,sender:'sales@example.com',labelIds:['SENT'],date:new Date().toISOString(),subject:i.subject,plaintextBody:i.body});return {payload:{id,threadId:th}};}
    if(t==='get_thread')return {payload:{id:i.threadId,messages:window.__threads[i.threadId]||[]}};
    if(t==='search_threads')return {payload:{threads:[]}};
    return {payload:{}};}
  return x.callTool(s,t,i);}};});})();'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def calls(pg, s=None, t=None): return [c for c in pg.evaluate('window.__calls') if (s is None or c[0] == s) and (t is None or c[1] == t)]
def enqs(pg): return pg.evaluate('window.__co.store().enquiries||[]')
def layout(pg, tag):
    hs = pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
    check(hs, 'no horizontal scroll ' + tag)
    small = pg.evaluate('''[...document.querySelectorAll('#v-enq button,#v-enq select,#v-enq input,#v-enq summary,#comodal:not([hidden]) .enq-m button,#comodal:not([hidden]) .enq-m input,#comodal:not([hidden]) .enq-m select,#enq-nav button,#enq-vsw button')]
      .filter(e=>e.offsetParent&&e.getBoundingClientRect().height>0).filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||(r.width<43.5&&e.type!=='checkbox')}).map(e=>(e.dataset.act||e.id||e.tagName)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)).slice(0,6)''')
    check(not small, 'tap targets >= 44px ' + tag + ' ' + str(small))
    cut = pg.evaluate('''[...document.querySelectorAll('#v-enq .enq-money,#v-enq .enq-stat .v')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).length''')
    check(cut == 0, 'no cut-off money/figures ' + tag)

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------- main flow at 1300 ----------
    pg = br.new_page(viewport={'width': 1300, 'height': 900})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.goto('file://' + APP + '#home'); pg.wait_for_timeout(1200)
    office_links = pg.evaluate("[...document.querySelectorAll('.tabs a')].filter(a=>a.offsetParent).length")
    sw = pg.locator('#enq-vsw')
    check(sw.count() == 1 and sw.is_visible(), 'Office | Sales switch in the side menu')
    check(pg.locator('[data-act="enq-mode"][data-v="office"]').get_attribute('aria-pressed') == 'true', 'Office is pressed on Office pages')
    check(pg.locator('#enq-nav').is_hidden(), 'sales menu hidden in Office view')
    check(office_links == 10, 'Office menu unchanged (10 links) %d' % office_links)
    pg.click('[data-act="enq-mode"][data-v="sales"]'); pg.wait_for_timeout(500)
    check(pg.evaluate('location.hash') == '#enq' and pg.evaluate("document.body.classList.contains('enq-on')"), 'Sales opens #enq')
    check(pg.evaluate("[...document.querySelectorAll('.tabs a')].filter(a=>a.offsetParent).length") == 0, 'Office links hidden in Sales view')
    check(pg.locator('#enq-nav').is_visible() and pg.locator('#v-enq').is_visible(), 'sales menu and Enquiries area shown')
    check(pg.locator('#projbar').is_hidden() and pg.locator('#cobar').is_hidden() and pg.locator('#budbar').is_hidden(), 'Office pickers hidden in Sales view')
    check(pg.evaluate("localStorage.getItem('ec-enq-mode')") == 'sales', 'Sales view remembered on this device')
    pg.wait_for_timeout(800)
    check('No enquiries yet' in pg.locator('#v-enq').inner_text() or len(enqs(pg)) == 2, 'empty state, or the automatic first import from the connected form (enqsave)')
    pg.screenshot(path=SHOTS + '/empty-1300.png')
    # settings: load forms, pick, sync
    pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(200)
    check('Sales settings' in pg.locator('#enq-h').inner_text(), 'settings page opens')
    pg.click('[data-act="enq-forms"]'); pg.wait_for_timeout(400)
    check(pg.locator('#enq-form option').count() == 3, 'forms loaded from Zapier into the picker')
    c = calls(pg, 'Zapier', 'inspect_zapier_actions')[-1]
    check(c[2].get('tool_name') == 'typeform_lookup_responses' and c[2].get('enum_property') == 'formId', 'form list via inspect_zapier_actions formId')
    pg.select_option('#enq-form', 'FORM1'); pg.wait_for_timeout(200)
    check(pg.evaluate('window.__co.store().salesSettings.formId') == 'FORM1', 'form saved in salesSettings')
    S = pg.evaluate('window.__co.store().salesSettings')
    check(S['followUpDays'] == [3, 7] and S['goneQuietDays'] == 14 and S['owner'] == '', 'defaults: follow-ups 3 and 7, gone quiet 14, owner unassigned')
    pg.click('[data-act="enq-sync"]'); pg.wait_for_timeout(600)
    c = calls(pg, 'Zapier', 'execute_zapier_read_action')[-1][2]
    check(c['selected_api'] == 'TypeformCLIAPI' and c['action'] == 'lookup_responses' and c['params']['formId'] == 'FORM1', 'lookup_responses called with formId')
    E = enqs(pg)
    check(len(E) == 2, '2 enquiries from Typeform: %d' % len(E))
    a = next((e for e in E if e['responseId'] == 'r-001'), {})
    check(a.get('name') == 'Avery Quill' and a.get('email') == 'avery.quill@example.com' and a.get('phone') == '+15550100001' and a.get('address') == 'Lot 4, Sample Ridge'
          and a.get('projectType') == 'Custom bungalow' and a.get('budget') == '$600k to $700k' and a.get('timeline') == 'Spring 2027' and 'garage' in a.get('message', ''), 'fields guessed from the form: %s' % {k: a.get(k) for k in ('name','email','address','projectType','budget','timeline')})
    check(a.get('status') == 'new' and a.get('source') == 'typeform' and a.get('owner') == '' and isinstance(a.get('raw'), dict), 'new enquiry: status New, source typeform, unassigned, raw kept')
    check(pg.evaluate('window.__co.store().salesSettings.lastSync') != '', 'last sync time saved')
    check(len(pg.evaluate('window.__co.store().salesSettings.fields')) >= 8, 'form questions remembered for the field map')
    pg.click('[data-act="enq-sync"]'); pg.wait_for_timeout(500)
    check(len(enqs(pg)) == 2, 'second sync: no duplicates (deduped by responseId)')
    check('since' in calls(pg, 'Zapier', 'execute_zapier_read_action')[-1][2]['params'], 'later syncs ask only for recent responses')
    pg.evaluate("window.__zapShape='text'"); pg.click('[data-act="enq-sync"]'); pg.wait_for_timeout(500)
    check(len(enqs(pg)) == 2, 'text-wrapped result shape read, still no duplicates')
    pg.evaluate("window.__zapShape='flat'"); pg.click('[data-act="enq-sync"]'); pg.wait_for_timeout(500)
    E = enqs(pg); f = next((e for e in E if e['responseId'] == 'flat-1'), {})
    check(f.get('name') == 'Casey Marlow' and f.get('email') == 'casey.m@example.com' and f.get('budget') == '$400k', 'flat row shape mapped (first + last name): %s' % f.get('name'))
    # field map editable
    pg.select_option('#enq-map-budget', 'when'); pg.wait_for_timeout(150)
    check(pg.evaluate('window.__co.store().salesSettings.fieldMap.budget') == 'when', 'field map saved')
    pg.select_option('#enq-map-budget', ''); pg.wait_for_timeout(150)
    tpl = pg.locator('#enq-t-first-s'); check(tpl.count() == 1, 'email templates editable in settings')
    layout(pg, 'settings 1300')
    pg.screenshot(path=SHOTS + '/settings-1300.png', full_page=True)
    # diff shows enquiries as unsaved changes
    d = pg.evaluate("curDiff().list.filter(x=>x.g==='Enquiries').map(x=>x.t)")
    pg.wait_for_timeout(2500)
    check('Avery Quill' in (pg.evaluate('window.__html') or '') and not any(x for x in d if 'Avery' in x and pg.evaluate('window.__co.isDirty()')), 'enquiries saved for the team on their own (enqsave), not left as unsaved changes')
    # list
    pg.click('[data-act="enq-nav"][data-v="list"]'); pg.wait_for_timeout(200)
    check(pg.locator('#v-enq .enq-tr[data-id]').count() == 3, 'list shows 3 rows')
    pg.fill('#enq-q', 'avery'); pg.wait_for_timeout(400)
    check(pg.locator('#v-enq .enq-tr[data-id]').count() == 1, 'search filters the list')
    pg.fill('#enq-q', ''); pg.wait_for_timeout(400)
    # add by hand + discard popup
    pg.click('[data-act="enq-add"] >> nth=0'); pg.wait_for_timeout(200)
    pg.fill('#enq-a-name', 'Drew Halloway'); pg.click('[data-act="enq-aclose"] >> nth=1'); pg.wait_for_timeout(200)
    check(pg.locator('#dmodal').is_visible() and pg.locator('#d-keep').inner_text().strip() == 'Go back', 'closing with typed text asks with the shared Discard / Go back popup')
    pg.click('#d-keep'); pg.wait_for_timeout(150)
    check(pg.locator('#comodal').is_visible(), 'Go back keeps the dialog')
    pg.fill('#enq-a-email', 'drew.h@example.com'); pg.fill('#enq-a-address', '12 Example Lane')
    pg.click('[data-act="enq-asave"]'); pg.wait_for_timeout(300)
    E = enqs(pg); dh = next((e for e in E if e['name'] == 'Drew Halloway'), None)
    check(dh is not None and dh['source'] == 'manual' and dh['status'] == 'new', 'manual enquiry added')
    check(pg.locator('#enq-h').inner_text().strip() == 'Drew Halloway', 'detail opens after adding')
    # send first email
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(250)
    check(pg.locator('[data-act="enq-mtpl"][data-v="first"]').get_attribute('aria-pressed') == 'true', 'first email uses First reply template')
    body = pg.locator('#enq-m-body').input_value()
    check('Hi Drew' in body and '{' not in body and '12 Example Lane' in body, 'fill-ins replaced in the message')
    check(pg.locator('#enq-m-to').input_value() == 'drew.h@example.com', 'To filled from the enquiry')
    layout(pg, 'compose 1300')
    pg.screenshot(path=SHOTS + '/compose-1300.png')
    pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(500)
    c = calls(pg, 'Gmail', 'send_message')[-1][2]
    check(c['to'] == ['drew.h@example.com'] and c['subject'] and 'Hi Drew' in c['body'] and 'replyThreadId' not in c, 'send_message called (no thread on first email)')
    dh = next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')
    check(len(dh['emails']) == 1 and dh['emails'][0]['gmThread'] == 'th-1' and dh['emails'][0]['how'] == 'gmail', 'email logged with Gmail thread like gmail.js')
    import datetime
    check(dh['status'] == 'contacted' and dh['nextFollowUp'] == (datetime.date.today() + datetime.timedelta(days=3)).isoformat(), 'status Contacted, follow-up in 3 days: %s %s' % (dh['status'], dh['nextFollowUp']))
    check(not pg.locator('#comodal').is_visible(), 'dialog closed after send')
    # follow-up goes in the same thread
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(250)
    check(pg.locator('[data-act="enq-mtpl"][data-v="fu1"]').get_attribute('aria-pressed') == 'true', 'second email suggests Follow-up 1')
    check(pg.locator('#enq-m-sub').input_value().startswith('Re: '), 'follow-up subject is a Re:')
    pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(500)
    c = calls(pg, 'Gmail', 'send_message')[-1][2]
    check(c.get('replyThreadId') == 'th-1', 'follow-up uses replyThreadId')
    dh = next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')
    check(dh['nextFollowUp'] == (datetime.date.today() + datetime.timedelta(days=4)).isoformat(), 'second follow-up lands on day 7')
    # Gmail failure: nothing logged
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(250)
    pg.evaluate("window.__gmFail='tool_error'"); pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(400)
    check(pg.locator('.enq-err').count() == 1 and 'Nothing was logged' in pg.locator('.enq-err').inner_text(), 'Gmail error shown')
    check(len(next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')['emails']) == 2, 'nothing logged on failure')
    pg.evaluate("window.__gmFail=null")
    pg.fill('#enq-m-body', 'Changed text'); pg.keyboard.press('Escape'); pg.wait_for_timeout(250)
    check(pg.locator('#dmodal').is_visible() and pg.locator('#d-discard').inner_text().strip() == 'Save' and not pg.locator('#d-undo').is_hidden() and pg.locator('#d-keep').inner_text().strip() == 'Go back',
          'closing a changed email asks Save / Discard / Go back')
    pg.click('#d-discard'); pg.wait_for_timeout(250)
    check(next(e for e in enqs(pg) if e['name'] == 'Drew Halloway').get('draft', {}).get('body') == 'Changed text', 'Save keeps the email as a draft')
    check(len(calls(pg, 'Gmail', 'send_message')) == 3, 'no extra email sent')
    # daily check: a reply comes in
    pg.evaluate("window.__threads['th-1'].push({id:'m-in-1',sender:'Drew Halloway <drew.h@example.com>',labelIds:['INBOX','UNREAD'],date:new Date().toISOString(),subject:'Re: Your enquiry',snippet:'Can we meet on Saturday?',plaintextBody:'Can we meet on Saturday?\\nThanks'})")
    sent0 = len(calls(pg, 'Gmail', 'send_message'))
    pg.evaluate('window.__enq.check()'); pg.wait_for_timeout(600)
    dh = next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')
    check(len(dh['replies']) == 1 and dh['replies'][0]['gmId'] == 'm-in-1' and dh.get('needsReply') is True, 'reply read from the Gmail thread and flagged Needs a reply')
    check(any(n['kind'] == 'check' for n in dh['notes']) and 'Thank you for your reply' in dh['suggest']['body'], 'note added and reply suggested')
    check(len(calls(pg, 'Gmail', 'send_message')) == sent0, 'daily check never sends')
    check(any(c[1] == 'get_thread' and c[2]['threadId'] == 'th-1' for c in calls(pg, 'Gmail')), 'get_thread used')
    check(any(c[1] == 'search_threads' for c in calls(pg, 'Gmail')), 'search_threads used for enquiries that wrote from their own address')
    # Home "Daily inbox check" (irep) lists the enquiry through the real page, and its button opens that enquiry
    pg.evaluate("location.hash='home'"); pg.wait_for_timeout(500)
    hr = pg.locator('#ir-home .ir-rows li', has_text='Drew Halloway')
    check(pg.locator('#ir-home').count() == 1 and hr.count() == 1 and hr.locator('.pay-pill').inner_text().strip() == 'Reply'
          and 'wrote back' in hr.inner_text() and 'Can we meet on Saturday?' in hr.inner_text(), 'enquiry needing a reply shows in the Home Daily inbox check')
    fu = pg.evaluate("[...document.querySelectorAll('#ir-home .ir-rows li')].map(li=>li.querySelector('.pay-pill').textContent.trim())")
    check(fu.count('Reply') == 1, 'one Reply row on Home, no duplicates %s' % fu)
    due_n = len([r for r in pg.evaluate('window.__enq.rows()') if r.get('pill') == 'Follow up'])
    check(fu.count('Follow up') == due_n, 'follow-ups due show on Home too (%d)' % due_n)
    dl = pg.evaluate('window.__dirty.list()')
    check('m-in-1' in (pg.evaluate('window.__html') or '') and not any(l.startswith('Other') for l in dl), 'reply check saved for the team on its own (enqsave), no "Other" lines %s' % dl)
    check(pg.locator('#savestate').inner_text().strip().startswith('Unsaved changes' if dl else 'All changes saved'), 'header chip agrees with the list')
    hb = hr.locator('button[data-act="enq-open"]')
    check(hb.count() == 1 and hb.get_attribute('data-id') == dh['id'] and hb.bounding_box()['height'] >= 43.5, 'Open enquiry button on the Home row (>= 44px)')
    hb.click(); pg.wait_for_timeout(500)
    check(pg.evaluate('location.hash') == '#enq' and 'Drew Halloway' in pg.locator('#enq-h').inner_text(), 'Home row opens that enquiry in Sales')
    pg.evaluate('window.__enq.check()'); pg.wait_for_timeout(500)
    check(len(next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')['replies']) == 1, 'second check does not add the same reply twice')
    check(pg.locator('#enq-vsw .enq-dot').inner_text().strip() == '1', 'switch shows 1 needing a reply')
    check(pg.locator('.enq-sugg').count() == 1, 'suggested reply card shown')
    layout(pg, 'detail 1300')
    pg.screenshot(path=SHOTS + '/detail-1300.png', full_page=True)
    pg.click('[data-act="enq-send"][data-tpl="reply"]'); pg.wait_for_timeout(250)
    check('Thank you for your reply' in pg.locator('#enq-m-body').input_value() and pg.locator('#enq-m-sub').input_value().startswith('Re:'), 'suggested reply opens in the editor')
    pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(500)
    dh = next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')
    check(dh.get('needsReply') is False and calls(pg, 'Gmail', 'send_message')[-1][2].get('replyThreadId') == 'th-1', 'sending the reply clears the flag, same thread')
    # gone quiet
    pg.evaluate("(()=>{const e=window.__co.store().enquiries.find(x=>x.name==='Drew Halloway');const d=new Date(Date.now()-20*864e5).toISOString();e.emails.forEach(m=>m.at=d);e.replies.forEach(r=>r.at=new Date(Date.now()-21*864e5).toISOString());})()")
    pg.evaluate('window.__enq.check()'); pg.wait_for_timeout(500)
    check(next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')['status'] == 'quiet', 'no reply for 14+ days: Gone quiet')
    # status buttons, lost with reason
    pg.click('[data-act="enq-st"][data-v="meeting"]'); pg.wait_for_timeout(200)
    check(next(e for e in enqs(pg) if e['name'] == 'Drew Halloway')['status'] == 'meeting', 'status set to Meeting / site visit')
    pg.click('[data-act="enq-back"]'); pg.wait_for_timeout(200)
    pg.click('[data-act="enq-view"][data-v="board"]'); pg.wait_for_timeout(200)
    check(pg.locator('.enq-col').count() == 5 and pg.locator('.enq-col[data-st="meeting"] .enq-bc').count() == 1, 'board: 5 open columns, card in Meeting')
    layout(pg, 'board 1300')
    pg.screenshot(path=SHOTS + '/board-1300.png', full_page=True)
    bid = next(e for e in enqs(pg) if e['name'] == 'Blake Fennimore')['id']
    pg.select_option('select[data-enq="move"][data-id="%s"]' % bid, 'quote'); pg.wait_for_timeout(200)
    check(next(e for e in enqs(pg) if e['id'] == bid)['status'] == 'quote', 'Move to… changes the stage')
    pg.select_option('select[data-enq="move"][data-id="%s"]' % bid, 'lost'); pg.wait_for_timeout(250)
    check(pg.locator('#enq-l-r').count() == 1, 'moving to Lost asks for a reason')
    pg.select_option('#enq-l-r', 'Budget too low'); pg.click('[data-act="enq-lsave"]'); pg.wait_for_timeout(250)
    b = next(e for e in enqs(pg) if e['id'] == bid)
    check(b['status'] == 'lost' and b['lostReason'].startswith('Budget too low'), 'lost with reason')
    pg.click('[data-act="enq-view"][data-v="list"]'); pg.wait_for_timeout(150)
    # convert to project
    np0 = pg.evaluate('window.__co.store().projects.length')
    aid = next(e for e in enqs(pg) if e['responseId'] == 'r-001')['id']
    pg.click('#v-enq [data-act="enq-open"][data-id="%s"]' % aid); pg.wait_for_timeout(200)
    pg.click('.enq-dacts [data-act="enq-convert"]'); pg.wait_for_timeout(600)
    st = pg.evaluate('window.__co.store()')
    newp = st['projects'][-1]; a = next(e for e in st['enquiries'] if e['id'] == aid)
    check(len(st['projects']) == np0 + 1 and newp['name'] == 'Avery Quill - Lot 4, Sample Ridge', 'new project made with name and address: %s' % newp['name'])
    check(newp.get('client', {}).get('enquiryId') == aid and a['convertedProjectId'] == newp['id'] and a['status'] == 'won', 'project and enquiry linked, enquiry Won')
    check(newp['sell'] == 0 and newp['build'] == 0 and newp['investors'] == [], 'project made by the app\'s own New project path (empty numbers)')
    check(pg.evaluate('location.hash') == '#enq' and pg.locator('[data-act="enq-proj"]').count() >= 1, 'stays in Sales with Open project')
    pg.click('.enq-dacts [data-act="enq-proj"]'); pg.wait_for_timeout(400)
    check(pg.evaluate('location.hash') == '#inputs' and pg.evaluate("document.body.classList.contains('enq-on')") is False, 'Open project goes to Project setup in Office view')
    check(pg.evaluate("[...document.querySelectorAll('.tabs a')].filter(a=>a.offsetParent).length") == 10, 'Office menu back')
    # connector not connected
    pg.click('[data-act="enq-mode"][data-v="sales"]'); pg.wait_for_timeout(300); pg.click('[data-act="enq-nav"][data-v="list"]'); pg.wait_for_timeout(200)
    pg.evaluate("window.__zapFail='server_not_connected'"); pg.click('#v-enq [data-act="enq-sync"]'); pg.wait_for_timeout(400)
    check('Connect Typeform in Zapier' in pg.locator('#v-enq').inner_text(), 'not connected: Connect Typeform in Zapier shown')
    pg.evaluate("window.__zapFail=null")
    pg.click('[data-act="enq-mode"][data-v="office"]'); pg.wait_for_timeout(300)
    check(pg.evaluate('location.hash') == '#home' and pg.evaluate("localStorage.getItem('ec-enq-mode')") == 'office', 'Office switch goes back to Home and is remembered')
    check(not errs, 'no page errors ' + str(errs[:3]))
    pg.close()
    # ---------- remembered + layouts at every width ----------
    for W, dark in ((1300, True), (768, False), (768, True), (390, False), (390, True), (375, False), (375, True)):
        tag = '%d%s' % (W, ' dark' if dark else '')
        pg = br.new_page(viewport={'width': W, 'height': 860}, color_scheme='dark' if dark else 'light')
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.add_init_script(WRAP)
        pg.add_init_script("try{localStorage.setItem('ec-enq-mode','sales');if(%s)localStorage.setItem('ec-theme','dark');}catch(_){}" % ('true' if dark else 'false'))
        pg.goto('file://' + APP + '#home'); pg.wait_for_timeout(1000)
        check(pg.evaluate('location.hash') == '#enq', 'opens in Sales view when last used ' + tag)
        if W < 1100:
            check(pg.locator('#enq-nav').is_visible() and pg.locator('#enq-nav #enq-vsw').count() == 1, 'phone/tablet: sales row with the switch ' + tag)
            check(pg.locator('.mainnav').is_hidden(), 'office section tabs hidden in Sales ' + tag)
        pg.evaluate('''(()=>{const S=window.__co.store();S.salesSettings={formId:'FORM1',followUpDays:[3,7],goneQuietDays:14,owner:'',checkOn:false,lastSync:new Date().toISOString(),fields:[]};
          const mk=(n,st,extra)=>Object.assign({id:'t'+n.replace(/\\W/g,''),source:'typeform',responseId:'x'+n,createdAt:new Date(Date.now()-3*864e5).toISOString(),name:n,email:n.split(' ')[0].toLowerCase()+'@example.com',phone:'555-0100',address:'Lot 9, Example Estate, Sampletown',projectType:'Two-storey custom home with a long description',budget:'$1,100,000 to $1,300,000',timeline:'Spring 2027',message:'Hello',status:st,owner:'Dana Example',nextFollowUp:new Date().toISOString().slice(0,10),lostReason:'',convertedProjectId:'',emails:[],notes:[],replies:[]},extra||{});
          S.enquiries=[mk('Morgan Testwell','new',{needsReply:true,replies:[{id:'r1',at:new Date().toISOString(),from:'morgan@example.com',snippet:'Could we see the lot?',gmId:'q1'}],suggest:{at:new Date().toISOString(),replyId:'r1',body:'Hi Morgan'}}),mk('Riley Sampleton','contacted'),mk('Jordan Placeholder','quote'),mk('Sky Dummyfield','won'),mk('Pat Fakerly','lost',{lostReason:'Budget too low'})];
          window.__enq.state().sub='list';window.__enq.draw();})()''')
        pg.wait_for_timeout(300)
        layout(pg, 'list ' + tag)
        pg.screenshot(path='%s/list-%s.png' % (SHOTS, tag.replace(' ', '-')), full_page=True)
        pg.click('[data-act="enq-view"][data-v="board"]'); pg.wait_for_timeout(200)
        layout(pg, 'board ' + tag)
        if W in (390, 1300): pg.screenshot(path='%s/board-%s.png' % (SHOTS, tag.replace(' ', '-')), full_page=True)
        pg.click('[data-act="enq-view"][data-v="list"]'); pg.wait_for_timeout(150)
        pg.click('#v-enq [data-act="enq-open"][data-id="tMorganTestwell"] >> nth=0'); pg.wait_for_timeout(250)
        layout(pg, 'detail ' + tag)
        pg.screenshot(path='%s/detail-%s.png' % (SHOTS, tag.replace(' ', '-')), full_page=True)
        pg.click('.enq-dacts [data-act="enq-send"] >> nth=0'); pg.wait_for_timeout(250)
        layout(pg, 'compose ' + tag)
        pg.screenshot(path='%s/compose-%s.png' % (SHOTS, tag.replace(' ', '-')))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
        if pg.locator('#dmodal').is_visible(): pg.click('#d-undo')
        pg.click('[data-act="enq-nav"][data-v="settings"]'); pg.wait_for_timeout(200)
        layout(pg, 'settings ' + tag)
        if W in (390, 768): pg.screenshot(path='%s/settings-%s.png' % (SHOTS, tag.replace(' ', '-')), full_page=True)
        # Office view on small screens: switch lives in the More menu, header row unchanged
        pg.click('[data-act="enq-mode"][data-v="office"]'); pg.wait_for_timeout(300)
        if W < 1100:
            check(pg.locator('#enq-nav').is_hidden() and pg.locator('#hmenu #enq-vsw').count() == 1, 'Office on small screens: switch in the More menu ' + tag)
            check(pg.locator('.mainnav').is_visible(), 'Office section tabs back ' + tag)
            pg.click('#hmorebtn'); pg.wait_for_timeout(150)
            check(pg.locator('#hmenu [data-act="enq-mode"][data-v="sales"]').is_visible(), 'Sales button in the More menu ' + tag)
            layout(pg, 'office menu ' + tag)
            pg.screenshot(path='%s/office-menu-%s.png' % (SHOTS, tag.replace(' ', '-')))
        check(not errs, 'no page errors ' + tag + ' ' + str(errs[:2]))
        pg.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F); sys.exit(1 if F else 0)
