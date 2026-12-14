"""wbill: client invoice walk-through fixes. usage: python3 tests/wbill_test.py out/ALL-test.html
1 back button works on the first click right after typing; 2 typed New client is added (move on / preview / finish / back) or
"Choose a client" points at it; 3 no "Company name" placeholder in the preview or PDF; 4 one back button on a draft preview;
5 Home "New client invoice" opens a new draft; 6 phone cards offer Record payment. Plus layout at 375/390/768/1300 light+dark."""
import sys, os, subprocess
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'out/ALL-test.html'))
SEED = APP.replace('.html', '-wbseed.html')
subprocess.run([sys.executable, os.path.join(HERE, 'scratch/billing/seed.py'), APP, SEED], check=True, capture_output=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read()
SHOTS = os.path.join(HERE, 'scratch/wb/shots'); os.makedirs(SHOTS, exist_ok=True)
ok = fail = 0
def check(c, msg):
    global ok, fail
    if c: ok += 1; print('ok  ', msg)
    else: fail += 1; print('FAIL', msg)

def page(br, w=1300, scheme='light', app=APP, h='#billing'):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.dismiss())
    pg.add_init_script(INIT); pg.goto('file://' + app + h); pg.wait_for_timeout(700)
    return pg
BV = 'window.__bil.bv()'
def new_inv(pg):
    pg.click('#v-billing [data-act="bil-new"]'); pg.wait_for_timeout(250)
def pick_new_client(pg):
    pg.select_option('#bil-cust', '__new'); pg.wait_for_timeout(250)

with sync_playwright() as p:
    br = p.chromium.launch()
    # ---- 1. back button after typing (real mouse, no wait)
    pg = page(br)
    new_inv(pg)
    pg.click('#bil-job'); pg.keyboard.type('Pot lights', delay=5)
    box = pg.locator('[data-act="bil-leave"]').bounding_box()
    pg.mouse.click(box['x'] + 20, box['y'] + 15); pg.wait_for_timeout(400)
    moved = pg.locator('[data-act="bil-leave"]').count() == 0 or pg.locator('[data-act="bil-leave"]').bounding_box()['y'] != box['y']
    check(pg.locator('#dmodal').is_visible() or pg.evaluate(BV + '.view') == 'list', '1 first click on "All client invoices" right after typing acts (button moved: %s)' % moved)
    if pg.locator('#dmodal').is_visible():
        pg.click('#d-discard'); pg.wait_for_timeout(300)
    check(pg.evaluate(BV + '.view') == 'list', '1 back on the list')
    check(any(iv['job'] == 'Pot lights' for iv in pg.evaluate('window.__co.store().billing.invoices')), '1 typed draft kept')
    check(not pg.errs, '1 no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ---- 2a. typed new client added when moving on to another field
    pg = page(br)
    new_inv(pg); pick_new_client(pg)
    pg.fill('#bil-nc-name', 'Ana Testperson'); pg.fill('[data-bilf="nc.email"]', 'ana@example.com')
    pg.click('#bil-job'); pg.wait_for_timeout(300)
    B = pg.evaluate('window.__co.store().billing')
    c = [x for x in B['customers'] if x['name'] == 'Ana Testperson']
    check(len(c) == 1 and c[0]['email'] == 'ana@example.com', '2a client added on moving to the job field')
    check(pg.evaluate(BV + '.nc') is None and pg.input_value('#bil-cust') == (c[0]['id'] if c else 'x'), '2a client chosen, form closed')
    check(pg.evaluate('document.activeElement&&document.activeElement.id') == 'bil-job', '2a job field keeps the focus')
    # ---- 3/4. preview: no placeholder, one back button
    co_name = pg.evaluate('window.__co.store().billing.settings.company.name||""')
    pg.click('#v-billing [data-act="bil-pdf"]'); pg.wait_for_timeout(400)
    paper = pg.locator('.bil-paper').inner_text()
    check('Ana Testperson' in paper, '3 preview BILL TO shows the new client')
    if not co_name.strip():
        check('Company name' not in paper, '3 preview has no "Company name" placeholder')
        check('Add your company name in Invoice settings' in paper, '3 preview shows the note')
        pdf = bytes(pg.evaluate('id=>Array.from(window.__bil.pdf(id))', pg.evaluate(BV + '.id'))).decode('latin-1')
        check('(Company name)' not in pdf and 'Invoice settings' not in pdf, '3 PDF prints no placeholder and no note')
        pdf2 = bytes(pg.evaluate('''id=>{const S=window.__co.store().billing.settings.company;S.name='Test Builders Ltd';const r=Array.from(window.__bil.pdf(id));S.name='';return r;}''', pg.evaluate(BV + '.id'))).decode('latin-1')
        check('(Test Builders Ltd)' in pdf2, '3 PDF prints a real company name')
    else:
        print('note: company name set in the test store; placeholder checks skipped')
    backs = pg.locator('#v-billing [data-act="bil-back"]')
    check(backs.count() == 1, '4 draft preview has one back button (%d)' % backs.count())
    check(backs.first.inner_text().strip() == '← Back to editing', '4 it says "Back to editing"')
    pg.screenshot(path=os.path.join(SHOTS, 'preview-1300.png'))
    backs.first.click(); pg.wait_for_timeout(300)
    check(pg.evaluate(BV + '.view') == 'edit', '4 back returns to the editor')
    pg.context.close()

    # ---- 2b. preview right after typing the name (no other field)
    pg = page(br)
    new_inv(pg); pick_new_client(pg); pg.fill('#bil-nc-name', 'Bo Preview')
    pg.click('#v-billing [data-act="bil-pdf"]'); pg.wait_for_timeout(400)
    check(pg.evaluate(BV + '.view') == 'pdf', '2b Preview opens')
    check('Bo Preview' in pg.locator('.bil-paper').inner_text(), '2b client added before the preview')
    pg.context.close()
    # ---- 2c. Finish with name typed: client added, no "Choose a client" problem
    pg = page(br)
    new_inv(pg); pick_new_client(pg); pg.fill('#bil-nc-name', 'Cy Finish')
    pg.click('#v-billing [data-act="bil-issue"]'); pg.wait_for_timeout(400)
    s = pg.locator('#v-billing .brq-sum').inner_text() if pg.locator('#v-billing .brq-sum').count() else ''
    check(any(x['name'] == 'Cy Finish' for x in pg.evaluate('window.__co.store().billing.customers')), '2c client added on Finish')
    check('client' not in s.lower() and 'job a title' in s.lower(), '2c only the other missing things listed: %r' % s[:120])
    pg.context.close()
    # ---- 2d. Finish with the form open and no name: points at the name box
    pg = page(br)
    new_inv(pg); pick_new_client(pg)
    pg.click('#v-billing [data-act="bil-issue"]'); pg.wait_for_timeout(400)
    s = pg.locator('#v-billing .brq-sum').inner_text()
    check('new client’s name' in s, '2d red summary asks for the new client name')
    check(pg.get_attribute('#bil-nc-name', 'aria-invalid') == 'true', '2d name box marked invalid')
    check(pg.evaluate('document.activeElement&&document.activeElement.id') == 'bil-nc-name', '2d focus jumps to the name box')
    pg.click('#v-billing [data-brq="cust"]'); pg.wait_for_timeout(200)
    check(pg.evaluate('document.activeElement&&document.activeElement.id') == 'bil-nc-name', '2d summary link goes to the name box')
    pg.screenshot(path=os.path.join(SHOTS, 'ncmiss-1300.png'))
    # Cancel still cancels (typed name not added)
    pg.fill('#bil-nc-name', 'Not Me'); pg.click('#v-billing [data-act="bil-nc-cancel"]'); pg.wait_for_timeout(300)
    check(not any(x['name'] == 'Not Me' for x in pg.evaluate('window.__co.store().billing.customers')), '2d Cancel does not add the client')
    pg.context.close()
    # ---- 2e. back to the list with a typed name: client kept
    pg = page(br)
    new_inv(pg); pick_new_client(pg); pg.fill('#bil-nc-name', 'Di Back')
    pg.click('#v-billing [data-act="bil-leave"]'); pg.wait_for_timeout(300)
    if pg.locator('#dmodal').is_visible(): pg.click('#d-discard'); pg.wait_for_timeout(300)
    check(any(x['name'] == 'Di Back' for x in pg.evaluate('window.__co.store().billing.customers')) and pg.evaluate(BV + '.view') == 'list', '2e client kept when going back')
    check(not pg.errs, '2 no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ---- 5. Home "New client invoice"
    pg = page(br, h='#home')
    b = pg.locator('#v-home [data-act="hm-go"][data-hash="#billing"]', has_text='New client invoice')
    check(b.count() == 1, '5 Home has the button')
    b.click(); pg.wait_for_timeout(500)
    check(pg.evaluate('location.hash') == '#billing' and pg.evaluate(BV + '.view') == 'edit' and pg.locator('#bil-cust').count() == 1, '5 opens a new draft invoice')
    check(len(pg.evaluate('window.__co.store().billing.invoices')) == 0, '5 nothing added to the list until something is typed')
    pg.evaluate("location.hash='#home'"); pg.wait_for_timeout(400)
    if pg.locator('#dmodal').is_visible(): pg.click('#d-discard'); pg.wait_for_timeout(300)
    pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(400)
    check(pg.evaluate(BV + '.view') in ('list', 'edit'), '5 later visits are normal')
    check(not pg.errs, '5 no page errors %s' % pg.errs[:2])
    pg.context.close()

    # ---- 6 + layout on seeded data
    for w in (375, 390, 768, 1300):
        for sch in ('light', 'dark'):
            pg = page(br, w, sch, SEED); tag = '%d-%s' % (w, sch)
            if w <= 768:
                cards = pg.evaluate('''[...document.querySelectorAll('#v-billing .bil-icard')].map(c=>{const iv=window.__bil.iv(c.dataset.id),T=window.__bil.tot(c.dataset.id);
                  return {no:iv.no,void:!!iv.void,owing:T.owing,pay:!![...c.querySelectorAll('button')].find(b=>b.textContent.trim()==='Record payment')}})''')
                need = [c for c in cards if c['no'] and not c['void'] and c['owing'] > 0.005]
                check(need and all(c['pay'] for c in need), '6 %s every owing card has Record payment (%d)' % (tag, len(need)))
                check(not any(c['pay'] for c in cards if not c['no'] or c['void'] or c['owing'] <= 0.005), '6 %s none on drafts, paid or void' % tag)
                hs = pg.evaluate('''[...document.querySelectorAll('#v-billing .bil-icard button')].filter(b=>b.getClientRects().length).map(b=>b.getBoundingClientRect().height)''')
                check(hs and min(hs) >= 44, '6 %s card buttons >= 44px (%s)' % (tag, min(hs) if hs else None))
                if w == 390:
                    pb = pg.locator('#v-billing .bil-icard [data-act="bil-pay"]').first
                    pb.click(); pg.wait_for_timeout(400)
                    check(pg.locator('#comodal').is_visible() and 'payment' in pg.locator('#comodal').inner_text().lower(), '6 %s Record payment opens the payment window from the list' % tag)
                    pg.screenshot(path=os.path.join(SHOTS, 'pay-%s.png' % tag))
                    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
                    if pg.locator('#dmodal').is_visible(): pg.click('#d-discard'); pg.wait_for_timeout(200)
            check(not pg.evaluate('document.documentElement.scrollWidth>innerWidth'), 'no horizontal scroll list %s' % tag)
            pg.screenshot(path=os.path.join(SHOTS, 'list-%s.png' % tag), full_page=True)
            # draft preview with no client: notes, one back button
            pg.evaluate("window.__bil.go('list')"); new_inv(pg)
            pg.click('#v-billing [data-act="bil-pdf"]'); pg.wait_for_timeout(500)
            check(pg.locator('#v-billing [data-act="bil-back"]').count() == 1, 'one back button %s' % tag)
            check('No client chosen yet' in pg.locator('.bil-paper').inner_text(), 'empty BILL TO note %s' % tag)
            check(not pg.evaluate('document.documentElement.scrollWidth>innerWidth'), 'no horizontal scroll preview %s' % tag)
            pg.screenshot(path=os.path.join(SHOTS, 'preview-%s.png' % tag))
            check(not pg.errs, 'no page errors %s %s' % (tag, pg.errs[:2]))
            pg.context.close()
    br.close()
print('wbill_test: %d passed, %d failed' % (ok, fail))
print('ALL PASSED' if not fail else 'FAILED')
sys.exit(1 if fail else 0)
