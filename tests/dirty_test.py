"""Header "Unsaved changes" chip and the "Your unsaved changes" popup always agree (mods/dirtyfix.js).
usage: python3 tests/dirty_test.py [out/ALL-test.html]"""
import sys, os, json, subprocess
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-dirtyseed.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
WRAP = open(os.path.join(HERE, 'tests/gmail_test.py')).read().split("WRAP = r'''")[1].split("'''")[0]
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/dirty/shots'); os.makedirs(SHOTS, exist_ok=True)
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1

def popup(pg):
    """open the popup from the header chip; returns (chip text, popup text, visible buttons)"""
    chip = pg.locator('#savestate').inner_text().strip()
    pg.evaluate("document.querySelectorAll('.modal').forEach(m=>{if(m.id!=='chmodal')m.hidden=true})")
    pg.locator('#savestate').click(); pg.wait_for_timeout(150)
    body = pg.locator('#chbody').inner_text()
    b = [x.strip() for x in pg.evaluate("[...document.querySelectorAll('#chbtns button')].filter(b=>!b.hidden).map(b=>b.textContent)")]
    return chip, body, b
def idle(pg):
    # invsave: client invoices save for the team on their own (then invarch backs them up); wait for that before a reload
    if pg.evaluate('!!window.__is'):
        pg.wait_for_function('()=>!window.__is.saving()&&!window.__is.queued()&&!(window.__ia&&window.__ia.busy())', timeout=20000); pg.wait_for_timeout(300)
def close(pg): pg.locator('#chbtns [data-act="ch-close"]').click(); pg.wait_for_timeout(100)
def clean(pg, tag):
    chip, body, b = popup(pg)
    check(chip.startswith('All changes saved'), tag + ': chip says All changes saved (%s)' % chip)
    check('No unsaved changes' in body, tag + ': popup says no unsaved changes')
    check(b == ['Close'], tag + ': only a Close button %s' % b)
    check(not pg.is_visible('#nbar'), tag + ': no yellow bar')
    close(pg)
def listed(pg, tag, want):
    chip, body, b = popup(pg)
    check(chip.startswith('Unsaved changes'), tag + ': chip says Unsaved changes (%s)' % chip)
    check('No unsaved changes' not in body and want in body, tag + ': popup lists "%s" (%s)' % (want, body.replace('\n', ' | ')[-160:]))
    check('Save for team' in b and 'Discard all changes' in b, tag + ': Save / Discard offered %s' % b)
    close(pg)
def settings_field(pg, key, val):
    pg.locator('[data-act="bil-settings"]').first.click(); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelectorAll('#comodal details').forEach(d=>d.open=true)")
    f = pg.locator('[data-bilf="%s"]' % key); old = f.input_value(); f.fill(val); f.press('Tab'); pg.wait_for_timeout(700)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    return old

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def newpage(w=1300, dark=False, h='#billing', url=SEED):
        pg = br.new_page(viewport={'width': w, 'height': 900}, color_scheme='dark' if dark else 'light')
        pg.add_init_script(INIT); pg.add_init_script(WRAP)
        pg.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % ('dark' if dark else 'light'))
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.dismiss())
        pg.goto('file://' + url + h); pg.wait_for_timeout(1200); return pg

    # invsave (expectation changed on purpose): client invoices save for the team on their own a moment after each change,
    # so billing changes are no longer "unsaved". These sections check that the chip, bar and popup still agree, that the
    # team copy (the last published page) holds the autosaved invoices, and the list logic with non-billing changes.
    TEAM = "(()=>{const h=window.__html||'';const m=h.match(/<script id=\"store\" type=\"application\\/json\">([\\s\\S]*?)<\\/script>/);return m?JSON.parse(m[1]):null;})()"
    REN = "(()=>{const s=window.__co.store();s.projects[0].name=%s;persist();})()"
    # ---- 1. a change and the change back: nothing left to save
    pg = newpage()
    clean(pg, 'start')
    pname = pg.evaluate("window.__co.store().projects[0].name")
    pg.evaluate(REN % json.dumps(pname + ' (test)')); pg.wait_for_timeout(200)
    listed(pg, 'project renamed', 'Project')
    pg.evaluate(REN % json.dumps(pname)); pg.wait_for_timeout(200)
    clean(pg, 'project renamed back')
    check(pg.evaluate("localStorage.getItem('ec-calc5')") is None, 'no leftover draft kept on this device')
    # invoice setting changed: saved on its own, chip clean, team copy has it
    settings_field(pg, 'co.phone', '403-555-0199'); idle(pg)
    clean(pg, 'invoice setting saved on its own')
    t = pg.evaluate(TEAM)
    check(t and t['billing']['settings']['company'].get('phone') == '403-555-0199', 'team copy has the new invoice phone')
    idle(pg); pg.reload(); pg.wait_for_timeout(1200)
    clean(pg, 'after reload')

    # ---- 2. client invoice payment recorded then removed: each saved on its own, no stale chip
    pg.evaluate("window.__bil.go('detail',window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).id)"); pg.wait_for_timeout(300)
    no = pg.evaluate("window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).no")
    pg.locator('[data-act="bil-pay"]').first.click(); pg.wait_for_timeout(200)
    pg.locator('#bil-p-amt').fill('100'); pg.locator('[data-act="bil-paygo"]').click(); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelectorAll('#comodal [data-act=bil-x]').forEach(b=>b.click())")
    idle(pg); clean(pg, 'payment recorded (saved on its own)')
    t = pg.evaluate(TEAM); tv = [x for x in t['billing']['invoices'] if x.get('no') == no][0] if t else {}
    check(any(abs((+p.get('amt', 0)) - 100) < 0.01 for p in tv.get('payments', [])), 'team copy has the $100 payment')
    pg.locator('[data-act="bil-paydel"]').last.click(); pg.wait_for_timeout(200)
    check('$100.00' in pg.locator('#qmodal').inner_text(), 'removing the new $100 payment')
    pg.locator('#qmodal [data-act="q-ok"]').click(); pg.wait_for_timeout(400)
    idle(pg); clean(pg, 'payment removed (saved on its own)')
    # a non-billing change next to it: listed, the bar counts it, Discard clears it
    pg.evaluate(REN % json.dumps(pname + ' (test)')); pg.wait_for_timeout(200)
    listed(pg, 'project renamed next to invoices', 'Project')
    nbar = pg.locator('#nbar').inner_text() if pg.is_visible('#nbar') else ''
    check('1 unsaved change' in nbar, 'yellow bar counts the same 1 change (%s)' % nbar[:60])
    pg.locator('#savestate').click(); pg.locator('#chbtns [data-act="ch-discard"]').click(); pg.wait_for_timeout(150)
    pg.locator('#qmodal [data-act="q-ok"]').click(); pg.wait_for_timeout(400)
    clean(pg, 'after Discard all changes')
    pg.close()

    # ---- 3. Gmail send: saved for the team on its own (also after the background backups)
    pg = newpage()
    pg.evaluate("window.__bil.go('detail',window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).id)"); pg.wait_for_timeout(300)
    no = pg.evaluate("window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).no")
    pg.locator('[data-act="bil-send"]').first.click(); pg.wait_for_timeout(300)
    pg.locator('[data-act="bil-sndgo"]').click(); pg.wait_for_timeout(900)
    idle(pg); clean(pg, 'sent by Gmail (saved on its own)')
    t = pg.evaluate(TEAM); tv = [x for x in t['billing']['invoices'] if x.get('no') == no][0] if t else {}
    check(any(h.get('t') in ('sent', 'resent') for h in tv.get('hist', [])), 'team copy has the send record')
    pg.close()

    # ---- 4. kept drafts with changes the old list did not describe (loaded from this device)
    pg = newpage()
    base = pg.evaluate("JSON.stringify(window.__co.store())"); S = json.loads(base)
    def with_draft(mut, tag):
        d = json.loads(base); mut(d)
        # the kept draft is in place before the page starts (as after closing and reopening the page)
        q = br.new_page(viewport={'width': 1300, 'height': 900}); q.add_init_script(INIT); q.add_init_script(WRAP)
        q.add_init_script("if(!sessionStorage.getItem('dfd')){sessionStorage.setItem('dfd','1');localStorage.setItem('ec-calc5',JSON.stringify({base:%s,data:%s,at:new Date().toISOString()}))}" % (json.dumps(d['savedAt']), json.dumps(d)))
        q.on('pageerror', lambda e: errs.append(str(e))); q.on('dialog', lambda x: x.dismiss())
        q.goto('file://' + SEED + '#billing'); q.wait_for_timeout(1200); return q
    def billing_saved(q, tag, ok):
        """invsave: a kept draft with client invoice changes is saved for the team when the page opens"""
        idle(q); clean(q, tag + ' (saved on its own)')
        t = q.evaluate(TEAM); check(bool(t) and ok(t), tag + ': team copy has it')
    def m_cur(d):
        ids = [x['id'] for x in d['projects'] if x['id'] != d['cur']]; d['cur'] = ids[0] if ids else d['cur']
    q = with_draft(m_cur, 'cur'); clean(q, 'draft that only opens another project'); q.close()
    def m_same(d): d['billing']['settings']['company']['logo'] = ''   # '' and missing are the same
    q = with_draft(m_same, 'same'); clean(q, 'draft equal after normalising'); q.close()
    def m_sheet(d): d['budgets'][0]['sheetId'] = 'NEWSHEETID'
    q = with_draft(m_sheet, 'sheet'); listed(q, 'budget backup sheet id', 'Google Sheets backup'); q.close()
    def m_act(d):
        it = d['budgets'][0]['versions'][-1]['items'][0]; it['act'] = (it.get('act') or 0) + 250
    q = with_draft(m_act, 'act'); listed(q, 'spent amount typed', 'spent'); q.close()
    def m_drive(d): d['billing']['settings']['drive'] = {'folder': 'F1', 'sheet': 'S1', 'pdfs': 'P1'}
    q = with_draft(m_drive, 'drive'); billing_saved(q, 'invoice Drive folder', lambda t: (t['billing']['settings'].get('drive') or {}).get('folder') == 'F1'); q.close()
    def m_ctr(d):
        c = d['billing']['settings']['counters']; y = sorted(c)[-1]; c[y] = c[y] + 3; m_ctr.y = y; m_ctr.v = c[y]
    q = with_draft(m_ctr, 'ctr'); billing_saved(q, 'invoice numbering', lambda t: t['billing']['settings']['counters'][m_ctr.y] == m_ctr.v); q.close()
    def m_iv(d):
        iv = [x for x in d['billing']['invoices'] if x.get('no')][0]; iv['issuedWith']['customer']['phone'] = '000'; m_iv.no = iv['no']
    q = with_draft(m_iv, 'iv'); billing_saved(q, 'numbered invoice detail', lambda t: [x for x in t['billing']['invoices'] if x.get('no') == m_iv.no][0]['issuedWith']['customer']['phone'] == '000'); q.close()
    def m_other(d): d['someNewThing'] = {'x': 1}
    q = with_draft(m_other, 'other'); listed(q, 'unknown saved part', 'changed'); q.close()
    def m_enq(d): d['enquiries'] = [{'id': 'eq1', 'name': 'Test Person', 'status': 'new', 'emails': [], 'notes': [], 'replies': []}]
    q = with_draft(m_enq, 'enq'); billing_saved(q, 'enquiry kept on this device (enqsave)', lambda t: any(e.get('id') == 'eq1' for e in t.get('enquiries') or []))
    dl = q.evaluate("(()=>{const B=JSON.parse(JSON.stringify(window.__co.store())),A=JSON.parse(JSON.stringify(B));A.enquiries=[];return diffStores(A,B).list.map(x=>x.g+' · '+x.t)})()")
    check(dl == ['Enquiries · New enquiry: Test Person'], 'enquiry: one plain line, no "Other" line %s' % dl); q.close()
    pg.close()

    # ---- 5. popup layout, no changes and with changes
    for W in (375, 390, 768, 1300):
        for dark in (False, True):
            tag = '%d%s' % (W, '-dark' if dark else '')
            pg = newpage(W, dark)
            for mode in ('none', 'some'):
                if mode == 'some': pg.evaluate(REN % json.dumps('Popup test project')); pg.wait_for_timeout(200)  # non-billing (invoices save on their own)
                pg.evaluate("document.querySelectorAll('.modal').forEach(m=>{if(m.id!=='chmodal')m.hidden=true})")
                pg.locator('#savestate').click(); pg.wait_for_timeout(150)
                bs = pg.evaluate("[...document.querySelectorAll('#chbtns button')].filter(b=>!b.hidden&&b.offsetParent).map(b=>b.getBoundingClientRect().height)")
                check(bs and min(bs) >= 44, '%s %s: buttons >= 44px %s' % (tag, mode, bs))
                check(len(bs) == (1 if mode == 'none' else 3), '%s %s: %d button(s)' % (tag, mode, len(bs)))
                check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), '%s %s: no horizontal scroll' % (tag, mode))
                pg.screenshot(path='%s/popup-%s-%s.png' % (SHOTS, mode, tag))
                close(pg)
            pg.close()
    check(not errs, 'no page errors %s' % errs[:3])
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
