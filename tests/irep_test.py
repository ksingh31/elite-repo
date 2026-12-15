"""Client invoice replies + daily inbox check (mods/irep.js), with a mocked Gmail connector.
usage: python3 tests/irep_test.py out/ALL-test.html"""
import sys, os, subprocess, json, datetime as dt
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED0 = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-irseed0.html')); SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-irseed.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED0], check=True, capture_output=True)
TAG = '<script id="store" type="application/json">'
h = open(SEED0, encoding='utf-8').read(); x = h.index(TAG) + len(TAG); y = h.index('</script>', x); s = json.loads(h[x:y])
INV = {i['id']: i for i in s['billing']['invoices']}
# iv2 and iv3 were sent from Gmail here (thread ids); iv5 was sent from "my email" (no thread: found by search)
for iid, th in (('iv2', 'thA'), ('iv3', 'thB')):
    for k, e in enumerate([e for e in INV[iid]['hist'] if e['t'] in ('sent', 'reminder')]):
        e['how'] = 'gmail'; e['gmThread'] = th; e['gmId'] = '%s-out%d' % (th, k)
NO = {k: v['no'] for k, v in INV.items()}
open(SEED, 'w', encoding='utf-8').write(h[:x] + json.dumps(s, ensure_ascii=False).replace('<', '\\u003c') + h[y:])
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/irep'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
ago = lambda d: (dt.datetime.utcnow() - dt.timedelta(days=d)).strftime('%a, %d %b %Y %H:%M:%S +0000')
THR = {
 'thA': [{'id': 'thA-out0', 'sender': 'EliteCraft <billing@elitecraft.example>', 'labelIds': ['SENT'], 'date': ago(53), 'plaintextBody': 'Hi Tom, attached is invoice ' + NO['iv2']},
         {'id': 'thA-c1', 'sender': 'Tom Brandt <tom.brandt@example.com>', 'labelIds': ['INBOX'], 'date': ago(2), 'subject': 'Re: Invoice',
          'plaintextBody': 'Hi,\nCould you send a breakdown of the gas line part?\n\nOn Mon someone wrote:\n> old text'}],
 'thB': [{'id': 'thB-c1', 'sender': 'Harpreet Dhillon <harpreet.dhillon@example.com>', 'labelIds': ['INBOX'], 'date': ago(1),
          'plaintextBody': 'Hello, we will e-transfer the rest by Friday. Thanks!'}],
 'thC': [{'id': 'thC-c1', 'sender': 'Lisa Chen <lisa.chen@example.com>', 'labelIds': ['INBOX'], 'date': ago(3),
          'plaintextBody': 'Hi, payment was sent by e-transfer yesterday.'},
         {'id': 'thC-c2', 'sender': 'Lisa Chen <lisa.chen@example.com>', 'labelIds': ['INBOX'], 'date': ago(1), 'subject': 'Automatic reply: Out of office',
          'plaintextBody': 'I am out of the office until Dec 5.'}],
}
WRAP = r'''(()=>{window.__thr=%s;window.__noMcp=false;const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;if(window.__noMcp)return null;
return {callTool:async(s,t,i)=>{if(s!=='Gmail')return x.callTool(s,t,i);window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:window.__gmFail,message:window.__gmFail};
 if(t==='get_thread')return {payload:{id:i.threadId,messages:window.__thr[i.threadId]||[]}};
 if(t==='search_threads')return {payload:/%s/.test(i.query)?{threads:[{id:'thC',messages:[]}]}:{}};
 if(t==='create_draft')return {payload:{id:'d1',threadId:'thA',viewUrl:'https://mail.google.com/mail/u/0/#drafts/d1'}};
 return {payload:{id:'m1',threadId:'thX'}};}};});})();''' % (json.dumps(THR), NO['iv5'])
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def gm(pg): return [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail']
def iv(pg, i): return pg.evaluate("window.__co.store().billing.invoices.find(x=>x.id==='%s')" % i)
def noscroll(pg): return pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
def small_taps(pg, sel):
    return pg.evaluate('''s=>[...document.querySelectorAll(s)].filter(e=>e.offsetParent&&getComputedStyle(e).visibility!=='hidden').map(e=>[e.textContent.trim().slice(0,30),e.getBoundingClientRect().height]).filter(x=>x[1]<44)''', sel)
def cut_money(pg):
    return pg.evaluate(r'''()=>[...document.querySelectorAll('.view.on *')].filter(e=>e.children.length===0&&/\$\d/.test(e.textContent)&&e.offsetParent&&(e.scrollWidth>e.clientWidth+1)&&getComputedStyle(e).overflow!=='visible').map(e=>e.textContent.trim()).slice(0,3)''')
TAPS = '#v-billing [data-act^="irep-"],#v-home [data-act^="irep-"],#ir-home button,.ir-set button,.ir-set select,.ir-set input[type=email],.ir-conv button,.ir-conv select,.ir-chip'
with sync_playwright() as p:
    br = p.chromium.launch()
    # ---------- behaviour (1300 light) ----------
    pg = br.new_page(viewport={'width': 1300, 'height': 900})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.add_init_script(WRAP)
    pg.goto('file://' + SEED + '#billing'); pg.wait_for_timeout(1200)
    check(sorted(pg.evaluate('window.__ir.eligible()')) == ['iv2', 'iv3', 'iv5'], 'eligible: sent, owing or paid in the last 30 days: %s' % pg.evaluate('window.__ir.eligible()'))
    check('has not run yet' in pg.locator('.ir-runbar').inner_text(), 'run bar says not run yet')
    check(pg.evaluate("window.__ir.cfg().time") == '08:00' and pg.evaluate("window.__ir.cfg().on") is True and pg.evaluate("window.__ir.cfg().drafts") == 'button', 'defaults: on, 8:00, drafts only on click')
    # classify
    K = lambda t: pg.evaluate('t=>window.__ir.kind(t)', t)
    check(K('Payment was sent by e-transfer today') == 'paid', 'kind paid')
    check(K('We will pay on Friday') == 'promise', 'kind promise')
    check(K('This amount is wrong, we were quoted less') == 'dispute', 'kind dispute')
    check(K('Can you send a copy of the permit?') == 'question', 'kind question')
    check(K('Thanks, got it') == 'other', 'kind other')
    # run the check
    pg.locator('.ir-runbar [data-act="irep-run"]').click(); pg.wait_for_timeout(800)
    c = gm(pg); tools = [x[1] for x in c]
    check(set(tools) <= {'get_thread', 'search_threads'}, 'check only reads: %s' % tools)
    check('send_message' not in tools and 'create_draft' not in tools, 'check never sends or drafts')
    check([x[2]['threadId'] for x in c if x[1] == 'get_thread'] == ['thA', 'thB', 'thC'], 'reads each thread: %s' % [x[2].get('threadId') for x in c])
    sq = [x[2]['query'] for x in c if x[1] == 'search_threads']
    check(len(sq) == 1 and '"%s"' % NO['iv5'] in sq[0] and 'from:lisa.chen@example.com' in sq[0], 'search by invoice number and client email: %s' % sq)
    a = iv(pg, 'iv2'); R = a['replies']
    check(isinstance(R, list) and len(R) == 1, 'iv2 one note (own email skipped)')
    n = R[0]
    check(set(['at', 'from', 'snippet', 'summary', 'kind', 'needsAction', 'threadId', 'msgId', 'seen']) <= set(n), 'note fields: %s' % sorted(n))
    check(n['kind'] == 'question' and n['needsAction'] is True and n['threadId'] == 'thA' and n['msgId'] == 'thA-c1' and n['seen'] is False, 'iv2 note is a question needing action')
    check('old text' not in n['snippet'] and n['summary'].startswith('Client asks'), 'quoted text dropped, plain summary: %s' % n['summary'])
    check(a['replyState']['flag'] == 'need', 'iv2 flagged Needs a reply')
    b = iv(pg, 'iv3'); check(b['replies'][0]['kind'] == 'promise' and b['replies'][0]['needsAction'] is False and b['replyState']['flag'] == 'prom', 'iv3 promise, no action needed')
    check('Friday' in b['replies'][0]['summary'] or 'payment will be sent by' in b['replies'][0]['summary'], 'promise summary in plain words: %s' % b['replies'][0]['summary'])
    e = iv(pg, 'iv5'); kinds = [r['kind'] for r in e['replies']]
    check(e['replyState'].get('thread') == 'thC' and kinds == ['paid', 'other'] and e['replies'][1].get('auto') and e['replies'][1]['needsAction'] is False, 'iv5 found by search; paid + auto-reply: %s' % kinds)
    check(e['replyState']['flag'] == 'paidc', 'iv5 flag Paid per client')
    check(any(h['t'] == 'replycheck' for h in a['hist']), 'history line for the check')
    # invsave (expectation changed on purpose): client invoices save for the team on their own, reply-check results included
    pg.wait_for_function('()=>!window.__is||(!window.__is.saving()&&!window.__is.queued())', timeout=20000); pg.wait_for_timeout(300)
    check(not pg.evaluate('window.__co.isDirty()') and pg.locator('#savestate').inner_text().strip().startswith('All changes saved'), 'reply-check results saved for the team on their own (invsave), chip clean')
    check('"replyRuns"' in pg.evaluate("(window.__html||'')") and 'thC' in pg.evaluate("(window.__html||'')"), 'team copy holds the check results')
    runs = pg.evaluate('window.__co.store().billing.replyRuns'); check(len(runs) == 1 and runs[0]['ok'] and runs[0]['threads'] == 3 and runs[0]['newMsgs'] == 3, 'run logged: %s' % runs[-1])
    # second run: nothing new, nothing duplicated
    pg.locator('.ir-runbar [data-act="irep-set"]').count()
    pg.evaluate('window.__ir.run({how:"manual",quiet:true})'); pg.wait_for_timeout(500)
    check(len(iv(pg, 'iv2')['replies']) == 1 and len(iv(pg, 'iv5')['replies']) == 2, 'second run adds no duplicates')
    # list UI
    pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(300)
    chips = {x.get_attribute('data-f'): x.inner_text() for x in pg.locator('.ir-chip').all()}
    check('Client replied' in chips.get('replied', '') and chips['replied'].strip().endswith('3'), 'chip Client replied 3: %s' % chips.get('replied'))
    check('Needs a reply' in chips.get('need', '') and chips['need'].strip().endswith('1'), 'chip Needs a reply 1: %s' % chips.get('need'))
    rows = pg.locator('.bil-itab tbody tr')
    check(rows.first.get_attribute('data-id') in ('iv7',) or 'iv2' in [rows.nth(i).get_attribute('data-id') for i in range(2)], 'flagged invoice near the top')
    check(pg.locator('.bil-itab tbody tr[data-id="iv2"] .ir-need').count() == 1 and pg.locator('.bil-itab tbody tr[data-id="iv2"] .ir-new').count() == 1, 'row shows flag and new reply')
    pg.locator('.ir-chip[data-f="need"]').click(); pg.wait_for_timeout(200)
    ids = [r.get_attribute('data-id') for r in pg.locator('.bil-itab tbody tr').all()]
    check(ids == ['iv2'], 'Needs a reply filter: %s' % ids)
    pg.locator('.ir-chip[data-f="replied"]').click(); pg.wait_for_timeout(200)
    ids = sorted(r.get_attribute('data-id') for r in pg.locator('.bil-itab tbody tr').all())
    check(ids == ['iv2', 'iv3', 'iv5'], 'Client replied filter: %s' % ids)
    pg.screenshot(path=SHOTS + '/list-1300.png', full_page=True)
    pg.locator('.ir-fnote [data-act="irep-flt"]').click(); pg.wait_for_timeout(200)
    # detail: Conversation, Draft a reply, Mark handled
    pg.locator('.bil-itab tbody tr[data-id="iv2"] [data-act="irep-open"]').click(); pg.wait_for_timeout(400)
    cv = pg.locator('#ir-conv'); check(cv.count() == 1, 'Conversation panel on the invoice')
    t = cv.inner_text()
    check('breakdown' in t and 'Needs a reply' in t and 'Open in Gmail' in t, 'panel shows the reply, note and flag')
    check(cv.locator('.ir-msg.ir-mout').count() == 1 and cv.locator('.ir-msg.ir-min').count() == 1, 'thread shows our email and the client reply')
    pg.screenshot(path=SHOTS + '/detail-1300.png', full_page=True)
    n0 = len(gm(pg)); cv.locator('[data-act="irep-reply"]').click(); pg.wait_for_timeout(400)
    d = gm(pg)[n0:]
    check(len(d) == 1 and d[0][1] == 'create_draft' and d[0][2].get('replyToMessageId') == 'thA-c1' and d[0][2]['to'] == ['tom.brandt@example.com'], 'Draft a reply makes one Gmail draft: %s' % [(x[1], x[2].get('replyToMessageId')) for x in d])
    check('Nothing was sent' in pg.locator('#ir-conv').inner_text(), 'draft message says nothing was sent')
    # staff note + Save / Discard / Go back
    pg.locator('#ir-note').fill('Called Tom.'); pg.wait_for_timeout(100)
    check(pg.locator('[data-act="irep-notesave"]').count() == 1, 'unsaved note shows Save note')
    pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(300)
    dm = pg.locator('#dmodal'); check(dm.is_visible() and 'Save note' in dm.inner_text() and 'Discard' in dm.inner_text() and 'Go back' in dm.inner_text(), 'leaving asks Save note / Discard / Go back')
    pg.locator('#d-keep').click(); pg.wait_for_timeout(200)
    check(pg.evaluate('location.hash') == '#billing' and pg.locator('#ir-note').input_value() == 'Called Tom.', 'Go back keeps the note on the invoice')
    pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(300); pg.locator('#d-discard').click(); pg.wait_for_timeout(400)
    check(iv(pg, 'iv2')['replyState'].get('note') == 'Called Tom.' and pg.evaluate('location.hash') == '#home', 'Save note saves and goes on')
    pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(300)
    pg.locator('#ir-conv [data-act="irep-handled"]').click(); pg.wait_for_timeout(300)
    a = iv(pg, 'iv2'); check(a['replyState']['flag'] == 'handled' and all(r['seen'] for r in a['replies']), 'Mark handled: flag Handled, notes seen')
    # a new client message later: new note, flag moves
    pg.evaluate("window.__thr.thA.push({id:'thA-c2',sender:'Tom Brandt <tom.brandt@example.com>',labelIds:['INBOX'],date:new Date().toUTCString(),plaintextBody:'This total is wrong, we were quoted less.'})")
    pg.evaluate('window.__ir.run({how:"manual",quiet:true})'); pg.wait_for_timeout(500)
    a = iv(pg, 'iv2'); check(len(a['replies']) == 2 and a['replies'][1]['kind'] == 'dispute' and a['replyState']['flag'] == 'disp', 'new reply: dispute note and flag')
    # settings
    pg.evaluate("bv=>0", None); pg.locator('[data-act="bil-back"]').first.click() if pg.locator('[data-act="bil-back"]').count() else None; pg.wait_for_timeout(200)
    pg.locator('[data-act="bil-settings"]').first.click(); pg.wait_for_timeout(300)
    st = pg.locator('.ir-set'); check(st.count() == 1, 'Invoice settings has a Daily inbox check section')
    if not st.get_attribute('open'): st.locator('summary').click(); pg.wait_for_timeout(100)
    check(st.locator('#ir-time option:checked').inner_text() == '8:00 AM', 'time shown as 8:00 AM')
    check(st.locator('[data-act="irep-run"]').inner_text().strip() == 'Check now', 'Check now button')
    check(st.locator('.ir-lastrun').inner_text().strip() not in ('', 'Not run yet'), 'last run time shown: %s' % st.locator('.ir-lastrun').inner_text())
    cb = st.locator('input[data-k="on"]'); st.locator('.ir-chk span').click(force=True); pg.wait_for_timeout(100)
    check(cb.is_checked(), 'clicking the word On does not toggle (box only)')
    cb.click(); pg.wait_for_timeout(100)
    check(pg.evaluate('window.__ir.cfg().on') is False, 'clicking the box turns the check off')
    check(pg.evaluate('window.__ir.due()') is False, 'off: no daily run')
    pg.locator('.ir-set input[data-k="on"]').click(); pg.wait_for_timeout(100)
    pg.locator('#ir-dr').select_option('off'); pg.wait_for_timeout(100)
    check(pg.evaluate('window.__ir.cfg().drafts') == 'off', 'reply drafts setting saved')
    pg.screenshot(path=SHOTS + '/settings-1300.png')
    pg.evaluate('coClose()') if pg.evaluate("typeof coClose==='function'") else pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    pg.locator('.bil-itab tbody tr[data-id="iv2"]').first.click(); pg.wait_for_timeout(300)
    check(pg.locator('#ir-conv [data-act="irep-reply"]').count() == 0, 'drafts off: no Draft a reply button')
    pg.evaluate("window.__co.store().billing.settings.replyCheck.drafts='button'")
    # daily run while open: due once a day after the time
    pg.evaluate("window.__co.store().billing.settings.replyCheck.time='00:00'")
    check(pg.evaluate('window.__ir.due()') is False, 'already ran today: not due again')
    pg.evaluate("window.__co.store().billing.replyRuns=[]")
    check(pg.evaluate('window.__ir.due()') is True, 'not run today and past the time: due')
    pg.evaluate("window.__co.store().billing.settings.replyCheck.time='08:00'")
    # home: section at the bottom, rows hook
    pg.evaluate("window.__ir.run({how:'manual',quiet:true})"); pg.wait_for_timeout(400)
    pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(400)
    hm = pg.locator('#ir-home')
    check(hm.count() == 1 and pg.evaluate("document.querySelector('.hm').lastElementChild.id") == 'ir-home', 'Home: Daily inbox check is the last section')
    ht = hm.inner_text(); check('Last check' in ht and 'Disputed' in ht, 'Home shows last check and what needs attention')
    pg.evaluate("window.__ir.addHomeRows(()=>[{pill:'Enquiry',t:'New enquiry from a buyer',d:'Test row',btn:'Open',hash:'#home'}])"); pg.wait_for_timeout(200)
    check('New enquiry from a buyer' in pg.locator('#ir-home').inner_text(), 'irepHomeRows hook adds rows')
    pg.screenshot(path=SHOTS + '/home-1300.png', full_page=True)
    hm.locator('[data-act="irep-goinv"][data-id="iv2"]').click(); pg.wait_for_timeout(500)
    check(pg.evaluate('location.hash') == '#billing' and pg.locator('#ir-conv').count() == 1, 'Home item opens the invoice')
    check(not [c for c in gm(pg) if c[1] == 'send_message'], 'no send_message call anywhere')
    check(not errs, 'no page errors ' + str(errs[:2]))
    pg.close()
    # ---------- not connected ----------
    for mode in ('fail', 'none'):
        pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.add_init_script(WRAP)
        pg.add_init_script("window.__gmFail='server_not_connected'" if mode == 'fail' else 'window.__noMcp=true')
        pg.goto('file://' + SEED + '#billing'); pg.wait_for_timeout(1200)
        pg.locator('.ir-runbar [data-act="irep-run"]').click(); pg.wait_for_timeout(500)
        check('Connect Gmail' in pg.locator('.ir-runbar').inner_text(), 'not connected (%s): Connect Gmail shown on the list' % mode)
        pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(300)
        check('not connected' in pg.locator('#ir-home').inner_text(), 'not connected (%s): Home says Gmail not connected' % mode)
        check(not errs, 'no page errors (%s) %s' % (mode, errs[:2]))
        pg.close()
    # ---------- layout ----------
    for W in (375, 390, 768, 1300):
        for dark in (False, True):
            tag = '%d%s' % (W, '-dark' if dark else '')
            pg = br.new_page(viewport={'width': W, 'height': 900}, color_scheme='dark' if dark else 'light'); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.add_init_script(INIT); pg.add_init_script(WRAP)
            pg.goto('file://' + SEED + '#billing'); pg.wait_for_timeout(1100)
            pg.evaluate("window.__ir.run({how:'manual',quiet:true})"); pg.wait_for_timeout(600)
            check(noscroll(pg) and not small_taps(pg, TAPS) and not cut_money(pg), 'list %s: no sideways scroll, taps >= 44, money whole %s %s' % (tag, small_taps(pg, TAPS)[:3], cut_money(pg)))
            if W in (390, 1300): pg.screenshot(path='%s/list-%s.png' % (SHOTS, tag), full_page=True)
            pg.evaluate("window.__co.store();"); pg.locator('[data-id="iv2"]:visible').first.click(); pg.wait_for_timeout(400)
            if pg.locator('#ir-conv').count() == 0: pg.evaluate("bv.view='detail';bv.id='iv2';renderBilling()") if False else None
            check(pg.locator('#ir-conv').count() == 1 and noscroll(pg) and not small_taps(pg, TAPS) and not cut_money(pg), 'detail %s: ok %s' % (tag, small_taps(pg, TAPS)[:3]))
            if W in (390, 1300): pg.screenshot(path='%s/detail-%s.png' % (SHOTS, tag), full_page=True)
            pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(400)
            check(pg.locator('#ir-home').count() == 1 and noscroll(pg) and not small_taps(pg, TAPS) and not cut_money(pg), 'home %s: ok %s' % (tag, small_taps(pg, TAPS)[:3]))
            if W in (390, 1300): pg.locator('#ir-home').screenshot(path='%s/home-%s.png' % (SHOTS, tag))
            pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(300)
            if pg.locator('[data-act="bil-back"]:visible').count(): pg.locator('[data-act="bil-back"]:visible').first.click(); pg.wait_for_timeout(200)
            pg.locator('[data-act="bil-settings"]:visible').first.click(); pg.wait_for_timeout(300)
            if not pg.locator('.ir-set').get_attribute('open'): pg.locator('.ir-set summary').click(); pg.wait_for_timeout(100)
            pg.locator('.ir-set').scroll_into_view_if_needed()
            check(noscroll(pg) and not small_taps(pg, TAPS), 'settings %s: ok %s' % (tag, small_taps(pg, TAPS)[:3]))
            if W in (390, 1300): pg.screenshot(path='%s/settings-%s.png' % (SHOTS, tag))
            check(not errs, 'no page errors %s %s' % (tag, errs[:2]))
            pg.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F); sys.exit(1 if F else 0)
