"""AI email writer in the Sales Send email window (mods/aimail). usage: python3 tests/aimail_test.py out/ALL-test.html
The sample capability is mocked (streams a made-up answer, or fails / is missing on demand). All names here are made up."""
import sys, os, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/aimail'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
WRAP = r'''(()=>{window.__sp=[];window.__smode='ok';window.__sn=0;window.__aborted=0;window.__gsent=0;
const S=async(input,opts)=>{opts=opts||{};window.__sp.push({input,tier:opts.modelTier,cache:opts.cache,stream:typeof opts.onText==='function',signal:!!opts.signal});const m=window.__smode;
  await new Promise(r=>setTimeout(r,20));
  if(m==='denied')throw {code:'not_granted',message:'not granted'};if(m==='rate')throw {code:'rate_limited',message:'slow down'};if(m==='fail')throw {code:'error',message:'boom'};
  const n=++window.__sn;const full=(m==='nosub'?'':'Subject: AI subject '+n+'\n\n')+'Hi Avery,\n\nThis is AI body '+n+'.\n\nWarm regards,\nSam Rep';
  const step=m==='slow'?350:10;const ch=full.match(/[\s\S]{1,9}/g);let t='';
  for(const c of ch){if(opts.signal&&opts.signal.aborted){window.__aborted++;throw {code:'aborted',message:'aborted'};}await new Promise(r=>setTimeout(r,step));
    if(opts.signal&&opts.signal.aborted){window.__aborted++;throw {code:'aborted',message:'aborted'};}t+=c;if(opts.onText)opts.onText({text:t,delta:c});}
  return {text:t,truncated:m==='trunc'};};
const u=window.claude.use;window.claude.use=n=>{if(n==='sample')return Promise.resolve(window.__snull?null:S);return u(n).then(x=>{if(n!=='mcp'||!x)return x;
  return {callTool:async(s,t,i)=>{if(s==='Gmail'){window.__calls.push([s,t,i]);if(t==='send_message'){window.__gsent++;return {payload:{id:'m-'+window.__gsent,threadId:'th-1'}};}return {payload:{}};}
    if(s==='Zapier'){window.__calls.push([s,t,i]);return {payload:{}};}return x.callTool(s,t,i);}};});};})();'''
SEED = r'''(()=>{const s=window.__co.store();const now=new Date().toISOString();
s.salesSettings=Object.assign({},s.salesSettings||{},{formId:'FORMX',lastSync:now,importedAt:now});
s.enquiries=[
 {id:'enqA',source:'typeform',responseId:'r1',createdAt:now,name:'Avery Quill',email:'avery@example.com',phone:'',address:'Lot 4, Sample Ridge',projectType:'Custom bungalow',budget:'$600k to $700k',timeline:'Spring 2027',
  message:'Three bedrooms and a double garage.',raw:{answers:[{key:'lot',title:'Do you own the lot?',value:'Yes, bought in May'},{key:'hear',title:'How did you hear about us?',value:'Drove past a site'}]},
  status:'new',owner:'Owner Person',nextFollowUp:'',lostReason:'',convertedProjectId:'',emails:[],notes:[],replies:[]},
 {id:'enqB',source:'manual',responseId:'',createdAt:now,name:'Blake Fennimore',email:'blake@example.com',phone:'',address:'12 Example Lane',projectType:'Renovation',budget:'',timeline:'',message:'',raw:null,
  status:'contacted',owner:'',nextFollowUp:'',lostReason:'',convertedProjectId:'',
  emails:[{id:'x1',t:'sent',at:now,to:'blake@example.com',subject:'Your enquiry about Renovation',body:'Hi Blake, thanks for reaching out about the renovation.',tpl:'first',how:'gmail',gmId:'g1',gmThread:'th-9'}],notes:[],
  replies:[{id:'r1',at:now,from:'blake@example.com',fromName:'Blake',subject:'Re: Your enquiry about Renovation',snippet:'Can you do a kitchen?',body:'Can you do a kitchen and a back deck? We want to start in March.',gmId:'g2',gmThread:'th-9'}],
  needsReply:true,suggest:{at:now,replyId:'r1',body:'Hi Blake,\n\nThank you for your reply.\n\n(Write your answer here.)\n\nKind regards,\nThe sales team'}}];
window.__enq.draw();})()'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def page(br, w=1300, scheme='light', pre=''):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.add_init_script("try{localStorage.setItem('ec-enq-mode','sales')}catch(_){};" + pre); pg.add_init_script(INIT); pg.add_init_script(WRAP)
    if scheme == 'dark': pg.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
    pg.goto('file://' + APP + '#enq'); pg.wait_for_timeout(900)
    pg.evaluate(SEED); pg.wait_for_timeout(300)
    return pg
def open_enq(pg, eid):
    pg.evaluate("(id=>{const S=window.__enq.state();S.sub='detail';S.id=id;window.__enq.draw();})('%s')" % eid); pg.wait_for_timeout(150)
def settings(pg):
    pg.evaluate("(()=>{const S=window.__enq.state();S.sub='settings';window.__enq.draw();})()"); pg.wait_for_timeout(150)
def wait_ai(pg, ms=6000):
    for _ in range(ms // 100):
        s = pg.evaluate('window.__aim.state()')
        if not s or s['st'] != 'busy': return s
        pg.wait_for_timeout(100)
    return pg.evaluate('window.__aim.state()')
val = lambda pg, sel: pg.locator(sel).input_value()
bar = lambda pg: pg.locator('#aim-tx').inner_text() if pg.locator('#aim-tx').count() else ''
gm = lambda pg: [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail' and c[1] == 'send_message']
def layout(pg, tag, scope):
    check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no horizontal scroll ' + tag)
    small = pg.evaluate('''(sc=>[...document.querySelectorAll(sc)].filter(e=>e.offsetParent&&e.getBoundingClientRect().height>0)
      .filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||(r.width<43.5&&e.type!=='checkbox')}).map(e=>(e.dataset.act||e.id||e.tagName)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)))''', scope)
    check(not small, 'tap targets >= 44px ' + tag + ' ' + str(small))

with sync_playwright() as p:
    br = p.chromium.launch()
    pg = page(br)
    # ---------- settings card: defaults, edit, saved as salesSettings.ai ----------
    settings(pg)
    check(pg.locator('#aim-h').inner_text() == 'AI email writer', 'AI email writer card in Sales settings')
    check(pg.locator('#aim-on').is_checked(), 'on by default')
    ins = val(pg, '#aim-ins')
    check(ins == pg.evaluate('window.__aim.DEF') and '{company}' in ins and '{rep}' in ins, 'default instruction text with {company} and {rep}')
    check(not (pg.evaluate('window.__co.store().salesSettings') or {}).get('ai'), 'nothing written until the user changes a setting')
    pg.fill('#aim-co', 'Example Homes Co'); pg.locator('#aim-co').blur()
    pg.fill('#aim-rep', 'Sam Rep'); pg.locator('#aim-rep').blur(); pg.wait_for_timeout(150)
    A = pg.evaluate('window.__co.store().salesSettings.ai')
    check(A == {'on': True, 'company': 'Example Homes Co', 'rep': 'Sam Rep', 'instructions': ins}, 'stored in salesSettings.ai {on, company, rep, instructions}: %s' % A)
    pg.screenshot(path=SHOTS + '/settings-1300.png', full_page=True)
    # Try it on an example lead
    n0 = len(pg.evaluate('window.__sp'))
    pg.click('[data-act="aim-try"]'); pg.wait_for_timeout(1200)
    check(len(pg.evaluate('window.__sp')) == n0 + 1, 'Try it asks the AI once')
    tp = pg.evaluate('window.__sp')[-1]
    check('Example Homes Co' in tp['input'] and 'Sam Rep' in tp['input'] and '{company}' not in tp['input'] and 'First reply' in tp['input'], 'Try it prompt: names filled, First reply')
    check('AI subject' in pg.locator('#aim-psub').inner_text() and 'AI body' in pg.locator('#aim-pbody').inner_text(), 'Try it shows the example subject and message')
    check('made-up lead' in pg.locator('#aim-tmsg').inner_text() and not gm(pg), 'Try it says it is a made-up lead; nothing sent')
    pg.screenshot(path=SHOTS + '/settings-try-1300.png', full_page=True)
    # instruction edit + Reset (asks first)
    pg.fill('#aim-ins', 'Write short emails for {company} as {rep}.'); pg.locator('#aim-ins').blur(); pg.wait_for_timeout(150)
    check(pg.evaluate('window.__co.store().salesSettings.ai.instructions').startswith('Write short emails'), 'edited instruction saved')
    pg.click('[data-act="aim-reset"]'); pg.wait_for_timeout(150)
    check(pg.locator('#qmodal').is_visible(), 'Reset asks first')
    pg.click('#qmok'); pg.wait_for_timeout(200)
    check(pg.evaluate('window.__co.store().salesSettings.ai.instructions') == ins and val(pg, '#aim-ins') == ins, 'Reset puts the default back')

    # ---------- First reply: AI writes subject and message ----------
    open_enq(pg, 'enqA')
    pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(100)
    check(pg.locator('#aim-bar').count() == 1, 'AI bar shown in the Send email window')
    s = wait_ai(pg)
    check(s and s['st'] == 'done' and s['tpl'] == 'first', 'AI finished for First reply: %s' % s)
    pr = pg.evaluate('window.__sp')[-1]
    check(pr['tier'] == 'quick' and pr['cache'] is False and pr['stream'], 'sample called with modelTier quick, cache false, streaming')
    I = pr['input']
    check('Act as a sales rep for Example Homes Co' in I and 'You will write as Sam Rep' in I and '{rep}' not in I, 'prompt starts with the instruction, names filled in')
    check('First reply' in I and 'Do you own the lot?: Yes, bought in May' in I and 'Custom bungalow' in I and 'Three bedrooms' in I, 'prompt has email type, form answers and lead fields')
    check('Emails we already sent (0 in total): none' in I and 'Their latest reply: none' in I, 'prompt says no emails yet')
    check(val(pg, '#enq-m-sub') == 'AI subject %d' % pg.evaluate('window.__sn') and 'This is AI body' in val(pg, '#enq-m-body'), 'subject and message written by AI')
    check(not pg.locator('#enq-m-sub').get_attribute('readonly') and not pg.locator('#enq-m-body').get_attribute('readonly'), 'boxes stay editable')
    check('Written by AI' in bar(pg) and pg.locator('#aim-rw').is_visible(), 'note says written by AI, Rewrite shown')
    check(not gm(pg), 'nothing sent automatically')
    pg.screenshot(path=SHOTS + '/compose-1300.png')
    # closing an untouched AI email does not ask
    pg.click('[data-act="enq-mclose"] >> nth=0'); pg.wait_for_timeout(200)
    check(pg.locator('#comodal').is_hidden() and pg.locator('#dmodal').is_hidden(), 'closing an untouched AI email closes without asking')
    pg.click('.enq-dacts [data-act="enq-send"]'); wait_ai(pg)
    # Follow-up 1 and 2
    for k, nm in (('fu1', 'Follow-up 1'), ('fu2', 'Follow-up 2')):
        pg.click('[data-act="enq-mtpl"][data-v="%s"]' % k); s = wait_ai(pg)
        I = pg.evaluate('window.__sp')[-1]['input']
        check(s['st'] == 'done' and ('Email to write: ' + nm) in I and 'AI body' in val(pg, '#enq-m-body'), nm + ' written by AI')
    # Blank stays a template (no AI call)
    n0 = len(pg.evaluate('window.__sp'))
    pg.click('[data-act="enq-mtpl"][data-v="blank"]'); pg.wait_for_timeout(300)
    check(len(pg.evaluate('window.__sp')) == n0 and pg.locator('#aim-bar').count() == 0, 'Blank does not call the AI')
    pg.click('[data-act="enq-mtpl"][data-v="first"]'); wait_ai(pg)
    # Rewrite: clean -> no question; edited -> asks
    n0 = pg.evaluate('window.__sn')
    pg.click('#aim-rw'); s = wait_ai(pg)
    check(pg.evaluate('window.__sn') == n0 + 1 and val(pg, '#enq-m-sub') == 'AI subject %d' % (n0 + 1), 'Rewrite writes a new version')
    pg.fill('#enq-m-body', 'My own words'); pg.click('#aim-rw'); pg.wait_for_timeout(150)
    check(pg.locator('#qmodal').is_visible(), 'Rewrite after editing asks first')
    pg.click('#qmok'); s = wait_ai(pg)
    check('My own words' not in val(pg, '#enq-m-body') and 'AI body' in val(pg, '#enq-m-body'), 'confirmed Rewrite replaces the text')
    # streaming: partial text appears, typing stops it and keeps the text, sending waits
    pg.evaluate("window.__smode='slow'"); pg.click('#aim-rw'); pg.wait_for_timeout(2600)
    s = pg.evaluate('window.__aim.state()')
    part = val(pg, '#enq-m-sub') + '|' + val(pg, '#enq-m-body')
    check(s['st'] == 'busy' and len(part) > 1 and 'Warm regards' not in part, 'text streams into the boxes: %r' % part)
    check(pg.locator('#aim-stop').is_visible() and pg.locator('#enq-m-body').get_attribute('aria-busy') == 'true', 'Stop shown while writing')
    pg.screenshot(path=SHOTS + '/compose-streaming-1300.png')
    pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(150)
    check(not gm(pg) and 'Still writing' in bar(pg), 'Send waits while the AI is writing')
    pg.locator('#enq-m-body').press('End'); pg.locator('#enq-m-body').type(' typed', delay=10); pg.wait_for_timeout(900)
    s = pg.evaluate('window.__aim.state()')
    check(s['st'] == 'done' and 'started typing' in bar(pg) and val(pg, '#enq-m-body').endswith(' typed'), 'typing stops the writing and keeps the text')
    check(pg.evaluate('window.__aborted') >= 1, 'the AI request was aborted')
    pg.evaluate("window.__smode='ok'")
    # Stop button
    pg.evaluate("window.__smode='slow'"); pg.click('#aim-rw'); pg.wait_for_timeout(150)
    if pg.locator('#qmodal').is_visible(): pg.click('#qmok')
    pg.wait_for_timeout(900); pg.click('#aim-stop'); pg.wait_for_timeout(700)
    check(pg.evaluate('window.__aim.state()')['st'] == 'done' and 'Stopped' in bar(pg), 'Stop ends the writing and keeps what is there')
    pg.evaluate("window.__smode='ok'")
    # errors fall back to the template with a note
    pg.evaluate("window.__smode='rate'"); pg.click('[data-act="enq-mtpl"][data-v="fu1"]'); s = wait_ai(pg)
    check(s['st'] == 'err' and 'busy right now' in bar(pg) and val(pg, '#enq-m-sub') == 'Following up on your enquiry' and 'Just checking in' in val(pg, '#enq-m-body'), 'rate limited: template used with a short note')
    pg.evaluate("window.__smode='fail'"); pg.click('[data-act="enq-mtpl"][data-v="first"]'); s = wait_ai(pg)
    check(s['st'] == 'err' and 'did not answer' in bar(pg) and 'Thank you for getting in touch' in val(pg, '#enq-m-body') and pg.locator('#aim-rw').is_visible(), 'failure: template used, Rewrite offered')
    pg.screenshot(path=SHOTS + '/compose-fallback-1300.png')
    pg.evaluate("window.__smode='nosub'"); pg.click('#aim-rw'); s = wait_ai(pg)
    check(val(pg, '#enq-m-sub') == 'Your enquiry about Custom bungalow' and 'AI body' in val(pg, '#enq-m-body'), 'answer without a subject line keeps the template subject')
    pg.evaluate("window.__smode='denied'"); pg.click('#aim-rw'); s = wait_ai(pg)
    check(s['st'] == 'na' and 'not allowed' in bar(pg) and pg.locator('#aim-rw').is_hidden() and 'Thank you for getting in touch' in val(pg, '#enq-m-body'), 'declined: template used, note, no Rewrite')
    pg.evaluate("window.__smode='ok';window.__aim.reset()")
    pg.click('[data-act="enq-mclose"] >> nth=0'); pg.wait_for_timeout(200)
    if pg.locator('#dmodal').is_visible(): pg.click('#d-undo') if pg.locator('#d-undo').is_visible() else None
    pg.wait_for_timeout(200)
    if pg.locator('#comodal').is_visible(): pg.evaluate('coClose()')

    # ---------- Use suggested reply (daily check) -> AI reply ----------
    open_enq(pg, 'enqB')
    pg.click('[data-act="enq-send"][data-tpl="reply"]'); s = wait_ai(pg)
    I = pg.evaluate('window.__sp')[-1]['input']
    check(s['st'] == 'done' and s['tpl'] == 'reply', 'Use suggested reply opens the AI reply')
    check('Reply to their message' in I and 'kitchen and a back deck' in I and 'Your enquiry about Renovation' in I and 'thanks for reaching out' in I, 'reply prompt has their latest reply and the email we sent')
    check('Re: Your enquiry about Renovation' in I, 'reply prompt keeps the thread subject')
    check(pg.locator('[data-act="enq-mtpl"][data-v="reply"]').inner_text() == 'Reply to their message', 'chip reads Reply to their message')
    check('AI body' in val(pg, '#enq-m-body') and not gm(pg), 'reply written by AI, not sent')
    # sending only on the user's press, with what is in the boxes
    pg.fill('#enq-m-body', 'Edited reply'); pg.click('[data-act="enq-mgo"]'); pg.wait_for_timeout(600)
    g = gm(pg)
    check(len(g) == 1 and g[0][2]['body'] == 'Edited reply' and g[0][2]['subject'].startswith('AI subject'), 'Send from Gmail sends exactly what the user approved')
    # a lead with replies but no flag still offers Reply to their message
    open_enq(pg, 'enqB'); pg.click('.enq-dacts [data-act="enq-send"]'); wait_ai(pg)
    check(pg.locator('[data-act="enq-mtpl"][data-v="reply"]').count() == 1, 'Reply to their message offered when the lead has replied')
    pg.evaluate('coClose()'); pg.wait_for_timeout(100)

    # ---------- AI off: templates, no call ----------
    settings(pg); pg.locator('#aim-on').click(); pg.wait_for_timeout(150)
    check(pg.evaluate('window.__co.store().salesSettings.ai.on') is False, 'turned off')
    n0 = len(pg.evaluate('window.__sp'))
    open_enq(pg, 'enqA'); pg.click('.enq-dacts [data-act="enq-send"]'); pg.wait_for_timeout(400)
    check(len(pg.evaluate('window.__sp')) == n0 and pg.locator('#aim-bar').count() == 0 and 'Thank you for getting in touch' in val(pg, '#enq-m-body'), 'AI off: template, no AI call')
    pg.evaluate('coClose()')
    d = pg.evaluate("curDiff().list.map(x=>x.t)")
    check(not pg.errs, 'no page errors: %s' % pg.errs[:3])
    pg.context.close()

    # ---------- sample missing ----------
    pg = page(br, pre='window.__snull=true;')
    open_enq(pg, 'enqA'); pg.click('.enq-dacts [data-act="enq-send"]'); s = wait_ai(pg)
    check(s and s['st'] == 'na' and 'not available here' in bar(pg) and pg.locator('#aim-rw').is_hidden(), 'sample missing: note, no Rewrite')
    check('Thank you for getting in touch' in val(pg, '#enq-m-body') and val(pg, '#enq-m-sub') == 'Your enquiry about Custom bungalow', 'sample missing: template used')
    check(not pg.errs, 'no page errors (sample missing)')
    pg.context.close()

    # ---------- layout ----------
    for scheme in ('light', 'dark'):
        for w in (375, 390, 768, 1300):
            pg = page(br, w, scheme)
            tag = '%s %d' % (scheme, w)
            settings(pg); pg.click('[data-act="aim-try"]'); pg.wait_for_timeout(1000)
            layout(pg, 'settings ' + tag, '#v-enq .aim-card button,#v-enq .aim-card input,#v-enq .aim-card textarea')
            for _ in range(5):  # the card can be redrawn (backup status arriving) while it is scrolled to
                try: pg.locator('.aim-card').scroll_into_view_if_needed(timeout=3000); break
                except Exception: pg.wait_for_timeout(300)
            pg.locator('.aim-card').screenshot(path='%s/card-%s-%d.png' % (SHOTS, scheme, w))
            open_enq(pg, 'enqB'); pg.click('[data-act="enq-send"][data-tpl="reply"]'); wait_ai(pg)
            layout(pg, 'compose ' + tag, '#comodal:not([hidden]) .enq-m button,#comodal:not([hidden]) .enq-m input')
            pg.screenshot(path='%s/compose-%s-%d.png' % (SHOTS, scheme, w))
            check(not pg.errs, 'no page errors ' + tag)
            pg.context.close()
    br.close()
print('FAILED %d' % F if F else 'ALL PASSED')
sys.exit(1 if F else 0)
