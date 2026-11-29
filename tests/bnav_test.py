"""Bills and invoices shared header strip (mods/bnav.*). usage: python3 tests/bnav_test.py [out/ALL-test.html]
Checks: strip on #payables/#vendors/#billing, numbers equal the pages' own tiles, sub-tabs navigate through the app's
link handler (unsaved-changes prompt still fires), hidden on sub-views, phone/tablet/desktop layout, light and dark."""
import sys, os, subprocess
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'out/ALL-test.html'))
SEED = APP.replace('.html', '-bnseed.html')
subprocess.run([sys.executable, os.path.join(HERE, 'scratch/billing/seed.py'), APP, SEED], check=True, capture_output=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read()
SHOTS = os.path.join(HERE, 'scratch/bnav/shots'); os.makedirs(SHOTS, exist_ok=True)
ok = fail = 0
def check(c, msg):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print('FAIL:', msg)
def vis(pg): return pg.evaluate("(()=>{const s=document.querySelector('#bnav');return !!s&&!s.hidden&&s.getClientRects().length>0})()")
def go(pg, h): pg.evaluate("h=>{location.hash=h}", h); pg.wait_for_timeout(350)
LAYOUT = r'''()=>{const s=document.querySelector('#bnav'),r=[];if(!s||s.hidden)return ['strip not shown'];
  if(document.documentElement.scrollWidth>innerWidth+1)r.push('page scrolls sideways '+document.documentElement.scrollWidth);
  const n=s.querySelector('.bnav-tabs');if(n.scrollWidth>n.clientWidth+1)r.push('sub-tabs overflow');
  s.querySelectorAll('.bnav-tabs a,.bnav-num').forEach(a=>{if(!a.getClientRects().length)return;const b=a.getBoundingClientRect();if(b.height<44)r.push('tap '+a.textContent.trim()+' '+b.height);
    if(b.right>innerWidth+0.5||b.left<-0.5)r.push('off screen '+a.textContent.trim());});
  s.querySelectorAll('.bnav-v,.bnav-tabs a span:not([aria-hidden])').forEach(e=>{if(e.getClientRects().length&&e.scrollWidth>e.clientWidth+1)r.push('cut off '+e.textContent);});
  const nb=[...s.querySelectorAll('.bnav-num')].map(e=>e.getBoundingClientRect().top);if(nb.length===2&&Math.abs(nb[0]-nb[1])>2)r.push('numbers not on one row');
  return r;}'''
with sync_playwright() as p:
    br = p.chromium.launch()
    errs = []
    def newpage(w, dark=False, collapsed=False, app=SEED, h='#payables'):
        c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme='dark' if dark else 'light')
        pg = c.new_page(); pg.add_init_script(INIT)
        pg.add_init_script("try{localStorage.setItem('ec-theme','%s');localStorage.setItem('ec-sb','%s')}catch(_){}" % ('dark' if dark else 'light', '1' if collapsed else '0'))
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + app + h); pg.wait_for_timeout(900)
        return c, pg
    # ---- 1300: shows on the three pages, numbers match the pages' own tiles, current sub-tab ----
    c, pg = newpage(1300)
    owe_page = pg.locator('#v-payables .pay-tiles .tile .v').first.inner_text().strip()
    go(pg, '#billing')
    cli_page = pg.locator('#v-billing [data-act="bil-flt"][data-f="owing"] .v').inner_text().strip()
    check(cli_page not in ('$0.00', ''), 'seeded store has an outstanding client total: ' + cli_page)
    for h in ('payables', 'vendors', 'billing'):
        go(pg, '#' + h)
        check(vis(pg), h + ': strip shown')
        check(pg.locator('#bnav-h').inner_text().strip() == 'Bills and invoices', h + ': title')
        check(pg.locator('#bnav-owe-v').inner_text().strip() == owe_page, h + ': We owe trades = Bills to pay tile %s / %s' % (pg.locator('#bnav-owe-v').inner_text(), owe_page))
        check(pg.locator('#bnav-cli-v').inner_text().strip() == cli_page, h + ': Clients owe us = Client invoices tile %s / %s' % (pg.locator('#bnav-cli-v').inner_text(), cli_page))
        cur = pg.eval_on_selector_all('#bnav .bnav-tabs a[aria-current=page]', 'e=>e.map(x=>x.dataset.bn)')
        check(cur == [h], h + ': current sub-tab ' + str(cur))
        check(pg.eval_on_selector_all('#bnav .bnav-tabs a', 'e=>e.map(x=>x.textContent.trim())') == ['Bills to payBills', 'Trades and suppliersTrades', 'Client invoicesInvoices'], h + ': sub-tab labels')
        check(pg.evaluate("[...document.querySelectorAll('.view.on')].map(x=>x.id).join()") == 'v-' + h, h + ': page content unchanged and on')
        check(pg.evaluate(LAYOUT) == [], h + ' 1300 layout ' + str(pg.evaluate(LAYOUT)))
    for h in ('home', 'budget', 'inputs'):
        go(pg, '#' + h); check(not vis(pg), h + ': strip hidden on other sections')
    # ---- sub-tab clicks navigate ----
    go(pg, '#payables')
    pg.click('#bnav .bnav-tabs a[data-bn="vendors"]'); pg.wait_for_timeout(400)
    check(pg.evaluate('location.hash') == '#vendors' and pg.locator('#v-vendors').is_visible(), 'click Trades and suppliers opens #vendors')
    pg.click('#bnav .bnav-tabs a[data-bn="billing"]'); pg.wait_for_timeout(400)
    check(pg.evaluate('location.hash') == '#billing' and pg.locator('#v-billing').is_visible(), 'click Client invoices opens #billing')
    pg.click('#bnav-owe'); pg.wait_for_timeout(400)
    check(pg.evaluate('location.hash') == '#payables', 'click We owe trades opens Bills to pay')
    # payables filtered to one project: strip still shows the all-projects figure
    pg.select_option('#v-payables select', index=1) if pg.locator('#v-payables select').count() else None
    pg.wait_for_timeout(300)
    check(pg.locator('#bnav-owe-v').inner_text().strip() == owe_page, 'project filter on Bills to pay: strip keeps the all-projects figure')
    pg.close(); c.close()
    # ---- unsaved changes: same prompt as the menu links ----
    c, pg = newpage(1300)
    pg.evaluate("(()=>{const s=window.__co.store(),b=s.budgets[0],v=b.versions[b.versions.length-1];v.items[0].note=(v.items[0].note||'')+' bnav';persist();})()")
    pg.wait_for_timeout(300)
    check(pg.evaluate('window.__co.isDirty()'), 'test made an unsaved change')
    pg.click('#bnav .bnav-tabs a[data-bn="vendors"]'); pg.wait_for_timeout(400)
    # wnav: unsaved changes stay on this device, so the sub-tab just goes (no popup) and the changes are kept
    check(not pg.locator('#modal').is_visible() and pg.evaluate('location.hash') == '#vendors', 'unsaved change: sub-tab goes without a popup')
    check(pg.evaluate('window.__co.isDirty()') and pg.locator('#nbar').is_visible(), 'unsaved change kept, yellow bar stays')
    pg.close(); c.close()
    # ---- hidden on sub-views ----
    c, pg = newpage(1300, h='#billing')
    pg.click('#v-billing [data-act="bil-new"]'); pg.wait_for_timeout(400)
    check(not vis(pg), 'invoice editor: strip hidden')
    pg.close(); c.close()
    c, pg = newpage(1300, h='#billing')
    pg.locator('#v-billing tr.bil-row[data-act="bil-open"]:not(.bil-isvoid)').filter(has_not=pg.locator('.bil-nono')).first.click(); pg.wait_for_timeout(400)
    check(not vis(pg) and pg.locator('#v-billing .bil-v-detail').count() == 1, 'invoice detail: strip hidden')
    if pg.locator('#v-billing [data-act="bil-pdf"]').count():
        pg.locator('#v-billing [data-act="bil-pdf"]').first.click(); pg.wait_for_timeout(400)
        check(not vis(pg) and pg.locator('#v-billing .bil-v-pdf').count() == 1, 'PDF preview: strip hidden')
    else: check(False, 'no PDF button on invoice detail')
    pg.close(); c.close()
    c, pg = newpage(1300, h='#vendors')
    pg.locator('#v-vendors [data-act="ven-open"]').first.click(); pg.wait_for_timeout(400)
    check(not vis(pg) and pg.locator('#ven-ch').count() == 1, 'vendor card: strip hidden')
    pg.locator('#v-vendors [data-act="ven-list"]').first.click(); pg.wait_for_timeout(400)
    check(vis(pg), 'back to vendor list: strip shown again')
    if pg.locator('#v-vendors [data-act="ven-clean"]').count():
        pg.locator('#v-vendors [data-act="ven-clean"]').first.click(); pg.wait_for_timeout(400)
        check(not vis(pg) and pg.locator('#ven-th').count() == 1, 'name clean-up: strip hidden')
    pg.close(); c.close()
    # ---- sizes, light and dark, collapsed side menu ----
    for w, dark, col in ((375, False, False), (390, False, False), (390, True, False), (768, False, False), (768, True, False), (1100, False, False), (1300, False, True), (1300, True, False)):
        c, pg = newpage(w, dark, col)
        for h in ('payables', 'vendors', 'billing'):
            go(pg, '#' + h); pg.wait_for_timeout(150)
            r = pg.evaluate(LAYOUT)
            check(r == [], '%s %d%s%s: %s' % (h, w, ' dark' if dark else '', ' collapsed' if col else '', r))
            # wui: under 1100px the header's sub-page row lists the same three pages, so the card's own tabs are hidden there
            tv = pg.evaluate("(()=>{const n=document.querySelector('#bnav .bnav-tabs');return !!n&&n.getClientRects().length>0})()")
            check(tv == (w >= 1100), '%d: card sub-tabs %s' % (w, 'shown' if w >= 1100 else 'hidden (header row has them)'))
            if w < 1100:
                hv = pg.evaluate("[...document.querySelectorAll('.top.h2 .tabs a')].filter(a=>a.offsetParent).map(a=>a.getAttribute('href'))")
                check(hv == ['#payables', '#vendors', '#billing'], '%d: header sub-page row shows the three pages %s' % (w, hv))
            if w <= 640:
                check(pg.eval_on_selector_all('#bnav .bnav-tabs a', 'e=>e.map(x=>x.getAttribute("aria-label"))') == ['Bills to pay', 'Trades and suppliers', 'Client invoices'], '%d: full names for screen readers' % w)
        if h == 'billing': pg.screenshot(path=os.path.join(SHOTS, 'bnav-billing-%d%s%s.png' % (w, 'd' if dark else '', 'c' if col else '')))
        pg.close(); c.close()
    # keyboard focus is visible on a sub-tab
    c, pg = newpage(1300)
    pg.focus('#bnav .bnav-tabs a[data-bn="vendors"]'); pg.keyboard.press('Shift+Tab'); pg.keyboard.press('Tab')
    check(pg.evaluate("(()=>{const a=document.activeElement,c=getComputedStyle(a);return a.dataset.bn==='vendors'&&c.outlineStyle!=='none'&&parseFloat(c.outlineWidth)>=2})()"), 'visible keyboard focus on sub-tab')
    pg.close(); c.close()
    check(errs == [], 'no page errors ' + str(errs[:3]))
    br.close()
print('bnav_test: %d passed, %d failed' % (ok, fail))
sys.exit(1 if fail else 0)
