"""invsave: client invoices save for the team on their own and back up to Drive; sends can't be lost; Resend; Mark as sent;
Send window survives the reload after a save; new drafts due in 30 days.
usage: python3 tests/invsave_test.py out/ALL-test.html
a  root cause: a send was only an unsaved change -> Discard dropped it. Now: send saved at once, Discard keeps invoices.
b  auto-save after create / draft typing (2 s after the last key, typing not interrupted) / number / void / payment /
   payment removed / settings / clients, billing-only (other unsaved changes stay unsaved), then the Drive backup;
   status line Saving… / Saved · backed up / Couldn't save – Retry / couldn't back up – Retry
c  Gmail send saved at once, kept through Discard, in the "Emails sent" tab of the backup sheet
d  sent invoices: Resend / Send a reminder (list: Send reminder), same recipient, same Gmail thread, every send in history
e  More > Mark as sent (already emailed): date + recipient, no email
f  Send window after numbering stays open; after the host reloads from the save it comes back with what was typed
g  new drafts due in 30 days, old drafts / corrected copies keep their terms
Plus 375/390/768/1300 light + dark: no sideways scroll, 44 px taps, money not cut off."""
import sys, os, subprocess, datetime as dt
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-isseed.html'))
PUBF = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-ispub.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
# test only: __pubFail makes the publish fail; Gmail answers with a thread id (__gmFail fails it); __shFail fails sheet writes
INIT += r"""
;(function(){const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(!x)return x;
  if(n==='artifact'){const p=x.publish;return {publish:async h=>{if(window.__pubFail){await new Promise(r=>setTimeout(r,50));throw {code:'network_error'};}return p(h);}};}
  if(n==='mcp')return {callTool:async(s,t,i)=>{if(s==='Gmail'){window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:window.__gmFail};return {payload:{id:'m'+window.__calls.length,threadId:'th1'}};}
    if(s==='Google Sheets'&&t==='update_values'&&window.__shFail)throw {code:'tool_error',message:'simulated sheet failure'};return x.callTool(s,t,i);}};
  return x;});})();
"""
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/invsave/shots'); os.makedirs(SHOTS, exist_ok=True)
ok = fail = 0
def check(c, msg):
    global ok, fail
    if c: ok += 1; print('ok  ', msg)
    else: fail += 1; print('FAIL', msg)

def page(br, w=1300, scheme='light', app=SEED, h='#billing'):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.dismiss())
    pg.add_init_script(INIT); pg.goto('file://' + app + h); pg.wait_for_timeout(900)
    return pg
def mclick(pg, sel, hold=60):
    """a real mouse click: move, press, release"""
    loc = pg.locator(sel).first; loc.scroll_into_view_if_needed()
    b = loc.bounding_box(); pg.mouse.move(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
    pg.mouse.down(); pg.wait_for_timeout(hold); pg.mouse.up()
BV = 'window.__bil.bv()'
pub = lambda pg: pg.evaluate('window.__pub')
dirty = lambda pg: pg.evaluate('window.__co.isDirty()')
ivof = lambda pg, i: pg.evaluate('(id=>JSON.parse(JSON.stringify(window.__bil.iv(id))))', i)
send_open = lambda pg: pg.evaluate("!document.getElementById('comodal').hidden&&!!document.querySelector('#comodal #bil-send')")
nbar = lambda pg: pg.evaluate("(()=>{const n=document.getElementById('nbar');return !!n&&!n.hidden&&n.innerText||''})()")
stline = lambda pg: pg.evaluate("(()=>{const e=document.querySelector('#v-billing .is-st');return e?e.innerText:''})()")
gm = lambda pg: [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail']
def wait_idle(pg, ms=8000):
    calm = 0
    for _ in range(ms // 150):
        idle = pg.evaluate("!window.__is.saving()&&!window.__is.queued()&&!window.__ia.busy()")
        calm = calm + 1 if idle else 0
        if calm >= 3: break
        pg.wait_for_timeout(150)
    pg.wait_for_timeout(100)
def make_draft(pg, job='Pot lights in basement'):
    mclick(pg, '#v-billing [data-act="bil-new"]'); pg.wait_for_timeout(300)
    pg.select_option('#bil-cust', 'c1'); pg.wait_for_timeout(150)
    pg.click('#bil-job'); pg.keyboard.type(job, delay=3)
    pg.click('[data-bilf="l.0.d"]'); pg.keyboard.type('Pot lights (6)', delay=3)
    pg.click('[data-bilf="l.0.p"]'); pg.keyboard.type('900', delay=3)
def project_change(pg):
    pg.evaluate("(()=>{const s=window.__co.store();s.projects[0].name=s.projects[0].name+' (renamed)';window.__is.persist();})()")
def emails_tab(pg):
    rows = []
    for c in pg.evaluate('window.__calls'):
        if c[0] == 'Google Sheets' and c[1] == 'update_values' and c[2]['range'].startswith("'Emails sent'!"): rows = c[2]['values']
    return rows
TODAY = dt.date.today(); YEST = TODAY - dt.timedelta(days=1)

with sync_playwright() as p:
    br = p.chromium.launch()
    # ======== a/c: Gmail send saved at once, kept through Discard, in the backup sheet
    pg = page(br)
    pg.evaluate("window.__bil.go('detail','iv6')"); pg.wait_for_timeout(200)
    check(ivof(pg, 'iv6')['no'] and not [h for h in ivof(pg, 'iv6')['hist'] if 'sent' in h['t'] or h['t'] == 'reminder'], 'a iv6 numbered, never sent')
    project_change(pg)
    check(dirty(pg), 'a an unrelated unsaved change (project name)')
    mclick(pg, '#v-billing [data-act="bil-send"]'); pg.wait_for_timeout(300)
    check(pg.locator('[data-act="bil-sndgo"]').inner_text().strip() == 'Send now', 'c Gmail is the default')
    p0 = pub(pg)
    mclick(pg, '[data-act="bil-sndgo"]'); pg.wait_for_timeout(400)
    hh = ivof(pg, 'iv6')['hist']
    check(hh[-1]['how'] == 'gmail' and hh[-1]['gmThread'] == 'th1', 'c send recorded with the Gmail thread')
    check(pub(pg) == p0 + 1, 'c send saved for the team at once (publish +%d)' % (pub(pg) - p0))
    html = pg.evaluate('window.__html')
    check('"gmThread":"th1"' in html and ' (renamed)' not in html, 'c the save holds the send, NOT the unrelated project change (billing-only save)')
    check(dirty(pg) and 'unsaved change' in nbar(pg), 'b the project change is still an unsaved change on this device')
    wait_idle(pg, 15000)
    em = emails_tab(pg)
    check(len(em) >= 2 and any(ivof(pg, 'iv6')['no'] in r and 'Gmail' in r for r in em), 'c the send is in the "Emails sent" tab of the Client invoices backup sheet (%d rows)' % len(em))
    check('Saved · backed up' in stline(pg), 'b status line: %r' % stline(pg))
    # Discard on the yellow bar
    pg.locator('#nbar [data-act="nb-discard"]').click(); pg.wait_for_timeout(150); pg.locator('#qmok').click(); pg.wait_for_timeout(800)
    hh = ivof(pg, 'iv6')['hist']
    check(any(h.get('how') == 'gmail' for h in hh), 'a/c Discard does NOT remove the send record')
    check(not pg.evaluate("window.__co.store().projects[0].name.endsWith(' (renamed)')") and not dirty(pg), 'a Discard still throws away the project change')
    check(pg.evaluate("window.__bil.st('iv6')") in ('sent', 'overdue') and 'Not sent yet' not in pg.locator('#v-billing').inner_text(), 'a status is not "Not sent yet"')
    # ======== d: Resend / reminder, same recipient + thread
    pg.evaluate("window.__bil.go('detail','iv6')"); pg.wait_for_timeout(200)
    sb = pg.locator('#v-billing [data-act="bil-send"]').first.inner_text()
    check(sb.startswith('Send a reminder') or sb.startswith('Resend'), 'd sent invoice offers %r, not Send invoice' % sb)
    to0 = hh[-1]['to']
    # change the recipient for this send: the next one reuses it
    mclick(pg, '#v-billing [data-act="bil-send"]'); pg.wait_for_timeout(300)
    check('before' in pg.locator('#bil-send .is-prev').inner_text() and 'same conversation' in pg.locator('#bil-send .is-prev').inner_text(), 'd Send window says it was sent before, same Gmail conversation')
    pg.fill('#bil-s-to', 'accounts@example.com'); mclick(pg, '[data-act="bil-sndgo"]'); pg.wait_for_timeout(500)
    c = gm(pg)[-1]
    check(c[2].get('replyThreadId') == 'th1', 'd follow-up goes in the same Gmail thread')
    mclick(pg, '#v-billing [data-act="bil-send"]'); pg.wait_for_timeout(300)
    # bug log C5 (expectation changed on purpose): the next send goes to the client's current email, and the window says
    # the last one went to another address (it used to reuse the last recipient, so a wrong address stuck)
    check(pg.input_value('#bil-s-to') == to0 and 'accounts@example.com' in pg.locator('#bil-send .is-prev').inner_text(), 'd the next send goes to the client email, the note names the last recipient (%s)' % pg.input_value('#bil-s-to'))
    mclick(pg, '#comodal [data-act="bil-x"]'); pg.wait_for_timeout(200)
    if pg.locator('#dmodal').is_visible(): mclick(pg, '#d-discard'); pg.wait_for_timeout(200)
    sends = [h for h in ivof(pg, 'iv6')['hist'] if h['t'] in ('sent', 'resent', 'reminder')]
    check(len(sends) == 2 and sends[0]['to'] == to0, 'd history keeps every send (%d)' % len(sends))
    pg.evaluate("window.__bil.go('list')"); pg.wait_for_timeout(200)
    nx = pg.locator('#v-billing .bil-itab [data-act="bil-next"]').all_inner_texts()
    check('Send reminder' in nx and 'Remind' not in nx, 'd list: overdue rows say Send reminder %s' % sorted(set(nx)))
    check(not pg.errs, 'a-d no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ======== e: Mark as sent (already emailed)
    pg = page(br)
    pg.evaluate("window.__bil.go('detail','iv6')"); pg.wait_for_timeout(200)
    n0 = len(gm(pg)); p0 = pub(pg)
    mclick(pg, '#v-billing [data-act="bil-more"]'); pg.wait_for_timeout(200)
    mi = pg.locator('#bil-morepop [data-act="is-mark"]')
    check(mi.count() == 1 and mi.inner_text().startswith('Mark as sent (already emailed)'), 'e More has "Mark as sent (already emailed)"')
    check(mi.bounding_box()['height'] >= 44, 'e menu item tap height')
    mclick(pg, '#bil-morepop [data-act="is-mark"]'); pg.wait_for_timeout(300)
    check(pg.locator('#is-mark').count() == 1 and pg.input_value('#is-m-to') == 'megan.kowalski@example.com', 'e dialog: To filled in with the client email')
    pg.fill('#is-m-date', (TODAY + dt.timedelta(days=3)).isoformat()); mclick(pg, '[data-act="is-markgo"]'); pg.wait_for_timeout(200)
    check(pg.locator('#is-m-err').is_visible() and 'future' in pg.locator('#is-m-err').inner_text(), 'e a future date is refused')
    pg.fill('#is-m-date', YEST.isoformat()); pg.screenshot(path=SHOTS + '/mark-1300.png')
    mclick(pg, '[data-act="is-markgo"]'); pg.wait_for_timeout(500); wait_idle(pg)
    h = ivof(pg, 'iv6')['hist'][-1]
    check(h['t'] == 'sent' and h['how'] == 'manual' and h['to'] == 'megan.kowalski@example.com' and h['at'][:10] in (YEST.isoformat(), TODAY.isoformat()), 'e recorded: %s %s %s' % (h['t'], h.get('how'), h['at'][:10]))
    check(len(gm(pg)) == n0, 'e no email sent')
    check(pub(pg) == p0 + 1 and not dirty(pg), 'e saved for the team')
    check('Marked as sent by hand' in pg.locator('#v-billing .bil-tl').inner_text(), 'e history says it was marked by hand')
    check(pg.evaluate("window.__bil.st('iv6')") != 'notsent', 'e no longer "Not sent yet"')
    # Escape with a changed field asks with the shared popup
    mclick(pg, '#v-billing [data-act="bil-more"]'); pg.wait_for_timeout(200); mclick(pg, '#bil-morepop [data-act="is-mark"]'); pg.wait_for_timeout(300)
    pg.fill('#is-m-to', 'x@example.com'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    btns = pg.locator('#dmodal button:visible').all_inner_texts()
    check(pg.locator('#dmodal').is_visible() and 'Discard' in btns and 'Go back' in btns, 'e Escape with typed text: same Discard / Go back popup %s' % btns)
    mclick(pg, '#d-discard'); pg.wait_for_timeout(200)
    check(not pg.errs, 'e no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ======== g + b + f: new draft, typing, numbering, Send window, reload
    for w in (1300, 390):
        pg = page(br, w)
        p0 = pub(pg)
        mclick(pg, '#v-billing [data-act="bil-new"]'); pg.wait_for_timeout(300)
        iid = pg.evaluate(BV + '.id')
        d = ivof(pg, iid)
        check(d['terms'] == 30, '%d g new draft is due in 30 days (terms %s)' % (w, d['terms']))
        due = pg.input_value('#bil-due'); exp = dt.date.fromisoformat(d['date']) + dt.timedelta(days=30)
        check(exp.strftime('%b') in due and str(exp.day) in due, '%d g due date = invoice date + 30 (%s)' % (w, due))
        pg.select_option('#bil-cust', 'c1'); pg.wait_for_timeout(700)
        check(pub(pg) == p0 + 1 and not dirty(pg), '%d b choosing the client creates the draft and saves it' % w)
        # typing: no save while typing or while still in the field; one save once the field is left
        p1 = pub(pg)
        pg.click('#bil-job')
        for ch in 'Pot lights':
            pg.keyboard.type(ch); pg.wait_for_timeout(250)
        check(pub(pg) == p1, '%d b no save while typing (publish +%d)' % (w, pub(pg) - p1))
        check('Saving' in stline(pg), '%d b status line says Saving… while waiting (%r)' % (w, stline(pg)))
        pg.wait_for_timeout(2600)
        check(pub(pg) == p1, '%d b still in the field: no save yet, even after a pause (publish +%d)' % (w, pub(pg) - p1))
        pg.evaluate("document.activeElement.blur()")   # clicks outside the field
        pg.wait_for_timeout(2600)
        check(pub(pg) == p1 + 1 and not dirty(pg), '%d b saved once the field is left (publish +%d)' % (w, pub(pg) - p1))
        check(pg.input_value('#bil-job') == 'Pot lights', '%d b text kept after the save' % w)
        pg.click('#bil-job'); pg.keyboard.press('End'); pg.keyboard.type(' in basement', delay=20)
        check(pg.input_value('#bil-job') == 'Pot lights in basement', '%d b can keep typing after the save' % w)
        pg.click('[data-bilf="l.0.d"]'); pg.keyboard.type('Pot lights (6)', delay=3)
        pg.click('[data-bilf="l.0.p"]'); pg.keyboard.type('900', delay=3)
        check('on their own' in pg.locator('#v-billing .bil-actbar').inner_text() or w < 700, '%d b action bar says drafts save on their own' % w)
        # f: number -> saved, Send open and stays open (real clicks)
        mclick(pg, '#v-billing [data-act="bil-issue"]'); pg.wait_for_timeout(300)
        check('saves the client invoices for the team now' in pg.locator('#bil-issue').inner_text(), '%d b Finish dialog: billing-only save wording' % w)
        p2 = pub(pg)
        mclick(pg, '[data-act="bil-issuego"]'); pg.wait_for_timeout(1200)
        iv = ivof(pg, iid)
        check(bool(iv['no']) and pub(pg) >= p2 + 1 and not dirty(pg), '%d b numbered %s and saved' % (w, iv['no']))
        check(send_open(pg), '%d f Send window open after numbering' % w)
        pg.wait_for_timeout(2500)
        check(send_open(pg), '%d f Send window still open 2.5 s later' % w)
        mclick(pg, '#bil-s-subj'); pg.keyboard.press('End'); pg.keyboard.type(' (A)', delay=3)
        mclick(pg, '#bil-s-body'); pg.wait_for_timeout(300)
        check(send_open(pg) and pg.input_value('#bil-s-subj').endswith(' (A)'), '%d f typing and clicking in the Send window keeps it open' % w)
        pg.screenshot(path=SHOTS + '/send-after-number-%d.png' % w)
        note = pg.evaluate('window.__is.note()')
        check(bool(note) and iid in note and '(A)' in note, '%d f the open Send window (with what was typed) is noted for a reload' % w)
        # the host reloads the page from the HTML it just saved
        open(PUBF, 'w', encoding='utf-8').write(pg.evaluate('window.__html'))
        pg.goto('file://' + PUBF + '#billing'); pg.wait_for_timeout(1600)
        check(send_open(pg), '%d f after the host reload the Send window is open again' % w)
        check(pg.locator('#bil-s-subj').count() == 1 and pg.input_value('#bil-s-subj').endswith(' (A)'), '%d f typed subject kept' % w)
        check(pg.evaluate(BV + '.view') == 'detail' and pg.evaluate(BV + '.id') == iid, '%d f behind it: the invoice' % w)
        check(not dirty(pg) and 'weren' not in nbar(pg), '%d f no unsaved changes, no stale-draft bar (%r)' % (w, nbar(pg)[:60]))
        if send_open(pg): mclick(pg, '#comodal [data-act="bil-x"]'); pg.wait_for_timeout(300)
        if pg.locator('#dmodal').is_visible(): mclick(pg, '#d-discard'); pg.wait_for_timeout(300)
        pg.reload(); pg.wait_for_timeout(1200)
        check(not send_open(pg), '%d f closed by the user: a later reload does not reopen it' % w)
        check(not pg.errs, '%d b/f/g no page errors %s' % (w, pg.errs[:2]))
        pg.context.close()

    # ======== f2: a reload while typing in a draft puts the cursor back
    pg = page(br)
    pg.evaluate("window.__bil.go('edit','iv7')"); pg.wait_for_timeout(200)
    check(ivof(pg, 'iv7')['terms'] == 15, 'g an old draft keeps its 15 days')
    pg.click('#bil-job'); pg.keyboard.press('End'); pg.keyboard.type(' now', delay=20); pg.wait_for_timeout(600)
    pg.evaluate("window.__co2.state().field=null")   # as if the 5-minute wait in one field ran out: the save goes while still typing
    pg.wait_for_timeout(2700)
    open(PUBF, 'w', encoding='utf-8').write(pg.evaluate('window.__html'))
    pg.goto('file://' + PUBF + '#billing'); pg.wait_for_timeout(1500)
    check(pg.evaluate(BV + '.view') == 'edit' and pg.evaluate(BV + '.id') == 'iv7' and pg.evaluate('document.activeElement.id') == 'bil-job', 'f after a reload from a draft save: back in the draft, cursor in the field')
    check(pg.input_value('#bil-job').endswith(' now'), 'f the typed text is there')
    pg.context.close()

    # ======== b: void, payment, payment removed, settings, client; status line; failures; queued save
    pg = page(br)
    def saved_after(label, fn, wait=900):
        p0 = pub(pg); fn(); pg.wait_for_timeout(wait); wait_idle(pg)
        check(pub(pg) >= p0 + 1 and not dirty(pg), 'b %s -> saved for the team (publish +%d, dirty %s)' % (label, pub(pg) - p0, dirty(pg)))
    pg.evaluate("window.__bil.go('detail','iv2')"); pg.wait_for_timeout(200)
    def pay():
        mclick(pg, '#v-billing [data-act="bil-pay"]'); pg.wait_for_timeout(300); pg.fill('#bil-p-amt', '100.00'); mclick(pg, '[data-act="bil-paygo"]')
    saved_after('payment', pay)
    def paydel():
        mclick(pg, '#v-billing [data-act="bil-paydel"]'); pg.wait_for_timeout(200); pg.locator('#qmok').click()
    saved_after('payment removed', paydel)
    def void():
        mclick(pg, '#v-billing [data-act="bil-more"]'); pg.wait_for_timeout(200); mclick(pg, '#v-billing [data-act="bil-void"]'); pg.wait_for_timeout(300); mclick(pg, '[data-act="bil-voidgo"]')
    saved_after('void', void)
    check(bool(ivof(pg, 'iv2')['void']), 'b iv2 is void')
    pg.evaluate("window.__bil.go('list')"); pg.wait_for_timeout(200)
    def settings():
        mclick(pg, '#v-billing [data-act="bil-settings"]'); pg.wait_for_timeout(300)
        pg.evaluate("document.querySelectorAll('#bil-settings details').forEach(d=>d.open=true)")
        pg.click('[data-bilf="co.phone"]'); pg.keyboard.press('End'); pg.keyboard.type('9', delay=30); pg.wait_for_timeout(900)
        check(pg.evaluate("window.__is.queued()"), 'b settings typing: save waits for the typing to stop')
        pg.evaluate("document.activeElement.blur()")   # leaves the field: now it saves
    saved_after('invoice settings', settings, 2800)
    mclick(pg, '#comodal [data-act="bil-setdone"]'); pg.wait_for_timeout(200)
    def client():
        pg.evaluate("window.__bil.go('edit','iv7')"); pg.wait_for_timeout(200); mclick(pg, '#v-billing [data-act="bil-ce"]'); pg.wait_for_timeout(200)
        pg.fill('[data-bilf="cu.phone"]', '403-555-0000'); pg.locator('[data-bilf="cu.phone"]').press('Tab')
    saved_after('client details', client, 2800)
    check(pg.evaluate("window.__co.store().billing.customers.find(c=>c.id==='c2').phone") == '403-555-0000' and '403-555-0000' in pg.evaluate('window.__html'), 'b client phone in the saved copy')
    # backup failure -> Retry
    pg.evaluate('window.__shFail=true')
    saved_after('a change while sheet writes fail', lambda: pg.evaluate("(()=>{window.__bil.iv('iv7').notes='Thanks';window.__is.persist();})()"))
    wait_idle(pg, 15000); pg.wait_for_timeout(300)
    check('couldn’t back up' in stline(pg) and pg.locator('#v-billing .is-st [data-act="is-retry"]').count() == 1, 'b status line: Saved · couldn’t back up + Retry (%r)' % stline(pg))
    rb = pg.locator('#v-billing .is-retry').bounding_box(); check(rb['height'] >= 44, 'b Retry tap height %d' % rb['height'])
    pg.screenshot(path=SHOTS + '/bk-fail-1300.png')
    pg.evaluate('window.__shFail=false'); mclick(pg, '#v-billing .is-st [data-act="is-retry"]'); pg.wait_for_timeout(500); wait_idle(pg, 15000)
    check('Saved · backed up' in stline(pg), 'b backup Retry works (%r)' % stline(pg))
    # save failure -> unsaved, Retry
    pg.evaluate('window.__pubFail=true'); pg.evaluate("window.__bil.go('detail','iv3')"); pg.wait_for_timeout(200)
    p0 = pub(pg); pay(); pg.wait_for_timeout(1200)
    check(pub(pg) == p0 and dirty(pg) and 'unsaved change' in nbar(pg), 'b failed save: the payment stays an unsaved change')
    check('Couldn’t save' in stline(pg) and pg.locator('#v-billing .is-st [data-act="is-retry"]').count() == 1, 'b status line: Couldn’t save + Retry (%r)' % stline(pg))
    pg.screenshot(path=SHOTS + '/save-fail-1300.png')
    pg.evaluate('window.__pubFail=false'); mclick(pg, '#v-billing .is-st [data-act="is-retry"]'); pg.wait_for_timeout(800); wait_idle(pg)
    check(pub(pg) == p0 + 1 and not dirty(pg), 'b Retry saves it')
    # a team save already running: the billing save waits, then runs
    project_change(pg); pg.evaluate('window.__pubDelay=1500'); p0 = pub(pg)
    pg.evaluate("document.querySelector('header [data-act=\"save\"]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("(()=>{window.__bil.iv('iv7').notes='Thanks again';window.__is.persist();})()"); pg.wait_for_timeout(200)
    check(pg.evaluate('window.__is.queued()'), 'b change during a running Save for team: the billing save is queued')
    wait_idle(pg, 15000); pg.evaluate('window.__pubDelay=0')
    # since the save batch (S3) Save for team builds its page when it really goes (after the typing gate, inside the lock),
    # so the change may already be in it (+1) or follow in the billing save (+2); either way the last copy holds it
    check(pub(pg) in (p0 + 1, p0 + 2) and not dirty(pg) and 'Thanks again' in pg.evaluate('window.__html'), 'b both changes saved, the last copy holds the change (publish +%d)' % (pub(pg) - p0))
    check(not pg.errs, 'b no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ======== b: an unfinished backup runs again after a reload; numbering with a failed save keeps the old safety banner
    pg = page(br)
    # give the browser time to store the flag before reloading (localStorage writes are committed async), then let the backup run
    # the flag is put in place by an init script on the reload itself (once), so it cannot be lost to the async localStorage commit
    pg.context.add_init_script("if(!sessionStorage.getItem('__iaPend')){sessionStorage.setItem('__iaPend','1');localStorage.setItem('ec-ia',JSON.stringify({pend:'2026-01-01T00:00:00Z'}));}")
    pg.reload(); pg.wait_for_timeout(1500); wait_idle(pg, 15000)
    for _ in range(40):
        if len(emails_tab(pg)) >= 2 and not pg.evaluate("JSON.parse(localStorage.getItem('ec-ia')||'{}').pend"): break
        pg.wait_for_timeout(250)
    check(len(emails_tab(pg)) >= 2 and not pg.evaluate("JSON.parse(localStorage.getItem('ec-ia')||'{}').pend"), 'b a backup that did not finish runs again when the page opens (rows %d, flag %s)' % (len(emails_tab(pg)), pg.evaluate("localStorage.getItem('ec-ia')")))
    pg.evaluate('window.__pubFail=true'); pg.evaluate("window.__bil.go('edit','iv7')"); pg.wait_for_timeout(200)
    mclick(pg, '#v-billing [data-act="bil-issue"]'); pg.wait_for_timeout(300); mclick(pg, '[data-act="bil-issuego"]'); pg.wait_for_timeout(1200)
    check(bool(ivof(pg, 'iv7')['no']) and dirty(pg) and not send_open(pg), 'b numbering with a failed save: numbered, unsaved, no Send window')
    check(pg.locator('.bil-unsaved').count() == 1, 'b red "numbered but NOT saved" banner')
    pg.evaluate('window.__pubFail=false'); mclick(pg, '.bil-unsaved [data-act="bil-teamsave"]'); pg.wait_for_timeout(1200)
    check(not dirty(pg) and pg.locator('.bil-unsaved').count() == 0 and send_open(pg), 'b banner Save for team saves, then Send opens')
    pg.context.close()

    # ======== g: corrected copy keeps the invoice's terms (iv6 has 0); numbered invoices unchanged
    pg = page(br)
    before = ivof(pg, 'iv1')
    pg.evaluate("window.__bil.go('detail','iv6')"); pg.wait_for_timeout(200)
    mclick(pg, '#v-billing [data-act="bil-more"]'); pg.wait_for_timeout(200); mclick(pg, '#v-billing [data-act="bil-fix"]'); pg.wait_for_timeout(300)
    mclick(pg, '[data-act="bil-voidgo"]'); wait_idle(pg)
    nid = pg.evaluate(BV + '.id')
    check(nid != 'iv6' and ivof(pg, nid)['terms'] == 0 and ivof(pg, nid)['replaces'] == 'iv6', 'g corrected copy keeps the terms of the invoice it replaces (%s)' % ivof(pg, nid)['terms'])
    check(ivof(pg, 'iv1') == before, 'g numbered invoices unchanged')
    pg.context.close()

    # ======== layout: 375/390/768/1300, light + dark
    for scheme in ('light', 'dark'):
        for w in (375, 390, 768, 1300):
            pg = page(br, w, scheme)
            tag = '%s %d' % (scheme, w)
            st = pg.locator('#v-billing .is-st')
            check(st.count() == 1 and st.is_visible() and st.bounding_box()['height'] >= 44, '%s status line visible' % tag)
            sw = pg.evaluate('document.documentElement.scrollWidth'); check(sw <= w, '%s list: no sideways scroll (%d)' % (tag, sw))
            pg.screenshot(path=SHOTS + '/list-%s-%d.png' % (scheme, w))
            pg.evaluate("window.__bil.go('detail','iv6')"); pg.wait_for_timeout(200)
            mclick(pg, '#v-billing [data-act="bil-more"]'); pg.wait_for_timeout(200)
            sw = pg.evaluate('document.documentElement.scrollWidth'); check(sw <= w, '%s detail + More: no sideways scroll (%d)' % (tag, sw))
            cut = pg.evaluate("[...document.querySelectorAll('#v-billing .num,#v-billing .tile .v')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.textContent)")
            check(not cut, '%s money not cut off %s' % (tag, cut[:3]))
            small = pg.evaluate("[...document.querySelectorAll('#v-billing .is-row button,#bil-morepop button')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<44).map(e=>e.textContent)")
            check(not small, '%s taps >= 44 px %s' % (tag, small[:3]))
            pg.screenshot(path=SHOTS + '/detail-%s-%d.png' % (scheme, w))
            mclick(pg, '#bil-morepop [data-act="is-mark"]'); pg.wait_for_timeout(300)
            sw = pg.evaluate('document.documentElement.scrollWidth'); check(sw <= w, '%s Mark as sent window: no sideways scroll (%d)' % (tag, sw))
            pg.screenshot(path=SHOTS + '/mark-%s-%d.png' % (scheme, w))
            check(not pg.errs, '%s no page errors %s' % (tag, pg.errs[:2]))
            pg.context.close()
    br.close()
for f in (SEED, PUBF):
    try: os.remove(f)
    except OSError: pass
print('\n%d passed, %d failed' % (ok, fail))
sys.exit(1 if fail else 0)
