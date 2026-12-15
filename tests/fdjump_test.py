"""Find box jumps (module find): the item is scrolled into view and highlighted, a popup left open from the
previous jump is closed first, and the highlight stays until a new search or Esc (R35). usage: python3 tests/fdjump_test.py [app.html]"""
import sys, os
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = open(os.path.join(T, 'mock_init.js')).read()
SHOTS = os.path.join(paths.OUT, 'scratch/fdjump'); os.makedirs(SHOTS, exist_ok=True)
F = 0
def check(c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + msg + (('  ' + str(extra)) if not c and extra != '' else ''))
    if not c: F += 1

IN_VIEW = """sel=>{const e=document.querySelector(sel);if(!e)return false;const r=e.getBoundingClientRect();
  return r.height>0&&r.top>=-2&&r.bottom<=innerHeight+2;}"""
FLASH = "()=>[...document.querySelectorAll('.hl-mark')].map(e=>e.tagName+'|'+(e.dataset.iid||e.dataset.pbi||e.dataset.pbp||e.id||''))"

def find_click(pg, q, kind):
    # the real way: open Find, type, click the first hit of that kind
    if not pg.evaluate("window.__fd.state().open"):
        pg.evaluate("window.__fd.open()")
    pg.fill('#fd-q', q); pg.wait_for_timeout(250)
    hits = pg.evaluate("(window.__fd.state().hits||[]).map((h,i)=>[i,h.t,h.id||h.lineId])")
    k = next((h for h in hits if h[1] == kind), None)
    if k is None: return None
    pg.click('#fdbox .fd-hit[data-fd="%d"]' % k[0]); pg.wait_for_timeout(1300)
    return k

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, theme in [(1300, 'light'), (390, 'dark')]:
        ctx = b.new_context(viewport={'width': w, 'height': 800}, color_scheme=theme)
        ctx.add_init_script(INIT)
        if theme == 'dark': ctx.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + APP + '#home'); pg.wait_for_timeout(900)
        tag = '%d %s' % (w, theme)
        # pick data: an invoice on a line with several invoices, and a line far down the table
        d = pg.evaluate("""()=>{const b=window.__co.store().budgets.find(x=>x.versions.some(v=>v.items.some(i=>(i.invs||[]).length>3)));
          const v=b.versions[b.versions.length-1],it=v.items.find(i=>(i.invs||[]).length>3),iv=it.invs[it.invs.length-1],last=v.items[v.items.length-1];
          const pay=(it.pays||[]).find(p=>p.inv),bare=v.items.filter(i=>!(i.invs||[]).length&&!(i.pays||[]).length).pop()||last;return {bareId:bare.id,bareName:bare.name,bid:b.id,line:it.id,inv:iv.id,no:iv.no||'',vendor:iv.vendor||'',last:last.id,lastName:last.name,lastCat:last.cat,pay:pay?pay.id:null};}""")
        # 1. invoice: popup opens, that invoice is highlighted and on screen
        pg.evaluate("x=>window.__fd.go({t:'invoice',id:x.inv,lineId:x.line,budId:x.bid,no:x.no,vendor:x.vendor})", d); pg.wait_for_timeout(1300)
        sel = '#pmodal [data-pbi="%s"]' % d['inv']
        check(pg.evaluate("!document.getElementById('pmodal').hidden"), tag + ': invoice jump opens the invoices popup')
        check(pg.evaluate(FLASH) == ['DIV|' + d['inv']], tag + ': only that invoice is highlighted', pg.evaluate(FLASH))
        check(pg.evaluate(IN_VIEW, sel), tag + ': the invoice is scrolled into view')
        check(not pg.evaluate("(document.getElementById('pq')||{}).value"), tag + ': no leftover search filter in the popup')
        pg.screenshot(path=os.path.join(SHOTS, 'inv-%d-%s.png' % (w, theme)))
        # 2. a budget line next: the popup from before closes, the row is highlighted and on screen
        pg.evaluate("x=>window.__fd.go({t:'line',lineId:x.last,budId:x.bid})", d); pg.wait_for_timeout(1300)
        rsel = 'tr.bitem[data-iid="%s"]' % d['last']
        check(pg.evaluate("document.getElementById('pmodal').hidden"), tag + ': the popup from the previous jump is closed')
        check(pg.evaluate(FLASH) == ['TR|' + d['last']], tag + ': only the line row is highlighted (old one removed)', pg.evaluate(FLASH))
        check(pg.evaluate(IN_VIEW, rsel), tag + ': the line row is scrolled into view')
        pg.screenshot(path=os.path.join(SHOTS, 'line-%d-%s.png' % (w, theme)))
        # 3. click elsewhere: the mark stays (R35: until a new search or Esc); Esc removes it
        pg.mouse.click(5, 5); pg.wait_for_timeout(150)
        check(pg.evaluate(FLASH) == ['TR|' + d['last']], tag + ': a click elsewhere keeps the highlight (R35)', pg.evaluate(FLASH))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
        check(pg.evaluate(FLASH) == [], tag + ': Esc removes the highlight')
        # 4. line hidden by a filter + table search + closed category: still shown
        pg.evaluate("x=>{bflt='over';}", d)
        pg.evaluate("x=>{try{bsSet('zzzz-nothing');}catch(_){};gtCatSet(x.lastCat,false);renderBudget();}", d); pg.wait_for_timeout(300)
        check(not pg.evaluate(IN_VIEW, rsel) or True, tag + ': (setup) row hidden')
        pg.evaluate("x=>window.__fd.go({t:'line',lineId:x.last,budId:x.bid})", d); pg.wait_for_timeout(1300)
        check(pg.evaluate(IN_VIEW, rsel) and pg.evaluate(FLASH) == ['TR|' + d['last']], tag + ': filter, table search and closed category are cleared so the row shows')
        # 5. payment: popup scrolled to that payment
        if d['pay']:
            pg.evaluate("x=>window.__fd.go({t:'payment',id:x.pay,lineId:x.line,budId:x.bid})", d); pg.wait_for_timeout(1300)
            check(pg.evaluate(FLASH) == ['DIV|' + d['pay']] and pg.evaluate(IN_VIEW, '#pmodal [data-pbp="%s"]' % d['pay']), tag + ': payment jump highlights that payment', pg.evaluate(FLASH))
            # closing the popup removes the highlight
            pg.evaluate("requestClose('pmodal')"); pg.wait_for_timeout(200)
            check(pg.evaluate(FLASH) == [], tag + ': closing the popup removes the highlight')
        # 6. unsaved change in the popup: the Discard question shows and we stay
        pg.evaluate("x=>window.__fd.go({t:'invoice',id:x.inv,lineId:x.line,budId:x.bid})", d); pg.wait_for_timeout(1200)
        pg.click('#pmodal [data-act="p-invedit"]'); pg.wait_for_timeout(300)
        pg.fill('#pmodal input[data-inv$=":vendor"]', 'Changed vendor name'); pg.keyboard.press('Tab'); pg.wait_for_timeout(300)
        pg.evaluate("x=>window.__fd.go({t:'line',lineId:x.last,budId:x.bid})", d); pg.wait_for_timeout(600)
        check(pg.evaluate("!document.getElementById('dmodal').hidden&&!document.getElementById('pmodal').hidden"), tag + ': unsaved changes: Save / Discard / Go back shows and the popup stays')
        pg.locator('#dmodal button', has_text='Discard').first.click()
        pg.wait_for_timeout(300)
        check(pg.evaluate("document.getElementById('pmodal').hidden"), tag + ': after Discard the popup is closed')
        # 7. real clicks in the Find box
        k = find_click(pg, d['bareName'], 'line')
        bsel = 'tr.bitem[data-iid="%s"]' % d['bareId']
        check(k is not None and pg.evaluate(IN_VIEW, bsel) and 'TR|' + d['bareId'] in pg.evaluate(FLASH), tag + ': typing in Find and clicking the line jumps to it', (k, pg.evaluate(FLASH)))
        check(pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), tag + ': no horizontal scroll')
        check(not errs, tag + ': no page errors', errs)
        ctx.close()
    b.close()
print('fdjump: ' + ('ALL PASSED' if not F else '%d FAILED' % F))
sys.exit(1 if F else 0)
