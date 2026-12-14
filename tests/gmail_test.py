"""Send from Gmail (client invoices). usage: python3 tests/gmail_test.py out/ALL-test.html"""
import sys, os, subprocess, base64
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SEED = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-gmseed.html'))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_billing.py'), APP, SEED], check=True, capture_output=True)
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/gmail'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read() + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sc_auto.js')).read()  # plays the user pressing Send email in "Send this email?"
WRAP = r'''(()=>{const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{if(s==='Gmail'){window.__calls.push([s,t,i]);if(window.__gmFail)throw {code:window.__gmFail,message:window.__gmFail};return {payload:{id:'m1',threadId:'th1'}};}return x.callTool(s,t,i);}};});})();'''
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def gm(pg): return [c for c in pg.evaluate('window.__calls') if c[0] == 'Gmail']
with sync_playwright() as p:
    br = p.chromium.launch()
    for W, dark in ((1300, False), (390, False), (390, True)):
        pg = br.new_page(viewport={'width': W, 'height': 900}, color_scheme='dark' if dark else 'light')
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.add_init_script(WRAP)
        pg.goto('file://' + SEED + '#billing'); pg.wait_for_timeout(1200)
        tag = '%d%s' % (W, ' dark' if dark else '')
        pg.locator('.bil-row:visible,.bil-icard:visible').filter(has_text='Basement wet bar').first.click(); pg.wait_for_timeout(200)
        pg.locator('[data-act="bil-send"]').first.click(); pg.wait_for_timeout(300)
        opt = pg.locator('[data-act="bil-sndopt"][data-v="gmail"]')
        check(opt.count() == 1 and opt.get_attribute('aria-pressed') == 'true', 'Gmail option shown and picked ' + tag)
        go = pg.locator('[data-act="bil-sndgo"]')
        check(go.inner_text().strip() == 'Send now', 'button says Send now ' + tag)
        bb = opt.bounding_box(); check(bb and bb['height'] >= 44, 'Gmail option tap height ' + tag)
        check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no horizontal scroll ' + tag)
        pg.screenshot(path='%s/send-%s.png' % (SHOTS, tag.replace(' ', '-')))
        if W == 1300:
            to0 = pg.locator('#bil-s-to').input_value()
            # failure: nothing marked
            pg.evaluate("window.__gmFail='tool_error'"); n0 = len(pg.evaluate("window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).hist"))
            go.click(); pg.wait_for_timeout(400)
            check(pg.locator('.gm-err').count() == 1 and 'Nothing was marked as sent' in pg.locator('.gm-err').inner_text(), 'error shown, nothing marked')
            check(len(pg.evaluate("window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).hist")) == n0, 'history unchanged after failure')
            pg.screenshot(path='%s/send-error.png' % SHOTS)
            pg.evaluate("window.__gmFail=null"); pg.locator('#bil-s-to').fill(to0 + ', boss@example.com')
            go.click(); pg.wait_for_timeout(600)
            c = gm(pg)[-1]
            check(c[1] == 'send_message' and c[2]['to'] == [to0, 'boss@example.com'], 'send_message to both: %s' % c[2].get('to'))
            a = c[2]['attachments'][0]
            check(base64.b64decode(a['content'])[:5] == b'%PDF-' and a['mimeType'] == 'application/pdf' and a['filename'].endswith('.pdf'), 'PDF attached')
            check(c[2]['subject'] and c[2]['body'] and '{' not in c[2]['body'], 'subject and body filled')
            h = pg.evaluate("window.__co.store().billing.invoices.find(i=>i.job&&i.job.includes('Basement wet bar')).hist.slice(-1)[0]")
            check(h['how'] == 'gmail' and h['gmThread'] == 'th1' and h['t'] in ('sent', 'resent', 'reminder'), 'history: %s %s' % (h.get('t'), h.get('how')))
            check(not pg.locator('#comodal').is_visible(), 'dialog closes after send')
            pg.wait_for_timeout(600)  # invsave: a recorded send is saved for the team right away (expectation changed on purpose)
            check(not pg.evaluate('window.__co.isDirty()') and pg.evaluate('window.__pub') >= 1, 'history saved for the team right after the send (invsave)')
            # next send on same invoice threads under the first email
            pg.locator('[data-act="bil-send"]').first.click(); pg.wait_for_timeout(300); go.click(); pg.wait_for_timeout(600)
            c = gm(pg)[-1]; check(c[2].get('replyThreadId') == 'th1', 'follow-up goes in the same Gmail thread')
            # not connected: falls back to email choice
            pg.locator('[data-act="bil-send"]').first.click(); pg.wait_for_timeout(300)
            pg.evaluate("window.__gmFail='server_not_connected'"); go.click(); pg.wait_for_timeout(400)
            check('not connected' in pg.locator('#comodal').inner_text() and pg.locator('[data-act="bil-sndopt"][data-v="gmail"]').count() == 0, 'not connected: Gmail choice removed, message shown')
        check(not errs, 'no page errors ' + tag + ' ' + str(errs[:2]))
        pg.close()
    br.close()
print('ALL PASSED' if not F else '%d FAILED' % F); sys.exit(1 if F else 0)
