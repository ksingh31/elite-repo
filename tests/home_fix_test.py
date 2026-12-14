"""Home page display fixes: helper text size, greyed profit with no build cost, money tiles, project card order and
"How is this worked out?" toggle, quick Add a vendor invoice form (input style, no extra Close, Paid by only when paid,
field order, Save reachable on phone), new labels. Usage: python3 tests/home_fix_test.py out/ALL-test.html"""
import sys, os
from playwright.sync_api import sync_playwright
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'out', 'ALL-test.html'))
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
ok = []; bad = []
def chk(n, c): (ok if c else bad).append(n); print(('PASS ' if c else 'FAIL ') + n, flush=True)

def page(b, w, sch, h=900):
    pg = b.new_page(viewport={'width': w, 'height': h})
    pg.add_init_script(INIT)
    pg.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % sch)
    pg.goto('file://' + APP + '#home'); pg.wait_for_timeout(900)
    return pg

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for w, sch in [(1300, 'light'), (1300, 'dark'), (768, 'light'), (390, 'dark'), (375, 'light')]:
        pg = page(b, w, sch); pg.on('pageerror', lambda e: errs.append(str(e)))
        t = f'{w} {sch}:'
        chk(f'{t} no horizontal scroll', not pg.evaluate('document.documentElement.scrollWidth>innerWidth'))
        chk(f'{t} no cut-off money', pg.evaluate("[...document.querySelectorAll('#v-home b,#v-home .v')].filter(e=>e.scrollWidth>e.clientWidth+1).length") == 0)
        chk(f'{t} every Home button at least 44px tall', pg.evaluate("[...document.querySelectorAll('#v-home button')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<43.5).map(b=>b.textContent)") == [])
        # 1. helper text normal size, profit greyed when no build cost
        r = pg.evaluate("""(()=>{const c=[...document.querySelectorAll('.hm-proj')].find(a=>a.querySelector('h3').textContent==='Longmoor - Imaan');if(!c)return null;
          const h=[...c.querySelectorAll('.hm-help')].find(x=>x.textContent.includes('Its budget is $0 so far'));const gp=c.querySelector('.hm-gp');
          return {fs:h?parseFloat(getComputedStyle(h).fontSize):0,fw:h?getComputedStyle(h).fontWeight:'',lbl:gp.querySelector('.lbl').textContent,
            col:getComputedStyle(gp.querySelector('.hm-gpv')).color,mute:getComputedStyle(document.querySelector('.hm .lbl')).color}})()""")
        chk(f'{t} $0-budget helper is normal size {r and r["fs"]}', r and 12 <= r['fs'] <= 14.5 and r['fw'] == '400')
        chk(f'{t} no-build profit labelled and grey', r and r['lbl'] == 'Gross profit (no build cost yet)' and r['col'] == r['mute'])
        # 2. tiles equal, right after Needs you today
        tl = pg.evaluate("[...document.querySelectorAll('.hm-tiles .tile')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.top),Math.round(r.height),Math.round(r.width)]})")
        if w >= 768:
            chk(f'{t} 3 tiles one row, equal height {tl}', len(tl) == 3 and len({x[0] for x in tl}) == 1 and len({x[1] for x in tl}) == 1)
        else:
            cw = pg.evaluate("document.querySelector('.hm-tiles').getBoundingClientRect().width")
            chk(f'{t} tiles stacked full width {tl}', len(tl) == 3 and all(abs(x[2] - cw) < 2 for x in tl))
        chk(f'{t} Money at a glance right after Needs you today', pg.evaluate("(()=>{const s=document.querySelector('#hm-t').closest('section');return s.nextElementSibling&&!!s.nextElementSibling.querySelector('#hm-m')})()"))
        # 3. card order and toggle
        order = pg.evaluate("""[...document.querySelectorAll('.hm-grid .hm-proj')].map(c=>[...c.children].map(x=>x.classList.contains('hm-ph')?'h':x.classList.contains('hm-next')?'n':x.classList.contains('hm-n3')?'3':x.classList.contains('hm-gp')?'g':x.classList.contains('hm-help')?'x':x.classList.contains('ctrl')?'c':'?').join(''))""")
        chk(f'{t} card order name, Next, figures, profit {order}', order and all(o in ('hn3gc', 'hnxgc', 'hn3c') for o in order))
        nob = pg.evaluate("[...document.querySelectorAll('.hm-proj')].filter(c=>c.querySelector('.pay-pill').textContent==='No budget yet').map(c=>c.querySelector('.hm-help').textContent)")
        chk(f'{t} no-budget cards say No budget yet + plain line ({len(nob)})', len(nob) >= 1 and all(x.startswith('This project has a plan but no budget yet.') for x in nob) and 'No budget linked' not in pg.inner_text('#v-home'))
        if w == 1300 and sch == 'light':
            hw = pg.locator('.hm-how').first
            fx = pg.locator('#' + hw.get_attribute('aria-controls'))
            chk('how toggle closed by default', hw.get_attribute('aria-expanded') == 'false' and not fx.is_visible())
            chk('how toggle tap >= 44px', hw.bounding_box()['height'] >= 44)
            hw.click(); pg.wait_for_timeout(100)
            chk('how toggle opens formula', hw.get_attribute('aria-expanded') == 'true' and fx.is_visible() and 'Sell ' in fx.inner_text() and ' lot ' in fx.inner_text())
            hw.click(); pg.wait_for_timeout(100)
            chk('how toggle closes again', hw.get_attribute('aria-expanded') == 'false' and not fx.is_visible())
            # 5. labels
            txt = pg.inner_text('#v-home')
            for s in ['+ Add a vendor invoice', 'See who we owe', 'Pay a vendor', 'Open Job budget', 'Project setup', 'See in Bills to pay']:
                chk(f'label "{s}" shown', s in txt)
            for s in ['See bills', 'Record a payment', 'Open budget', 'Open Billing', 'Projects and plans']:
                chk(f'old label "{s}" gone', s not in txt)
            chk('data-act values kept', pg.locator('[data-act=hm-addinv]').count() == 1 and pg.locator('[data-act=hm-go][data-hash="#payables"]').count() >= 2)
        # 4. quick add form
        pg.click('[data-act=hm-addinv]'); pg.wait_for_timeout(300)
        ids = ['hm-vendor', 'hm-amt', 'hm-date', 'hm-no', 'hm-bud', 'hm-line', 'hm-kind', 'hm-paid', 'hm-method']
        chk(f'{t} form ids present and in order', pg.evaluate("ids=>{const e=[...document.querySelectorAll('.hm-add input:not([type=hidden]):not(#hm-refund),.hm-add select')].map(x=>x.id);return JSON.stringify(e)===JSON.stringify(ids)}", ids))
        st = pg.evaluate("""[...document.querySelectorAll('.hm-add input:not(#hm-refund),.hm-add select')].map(x=>{const w=x.closest('.in');const s=w?getComputedStyle(w):null;return [x.id,!!w,s?s.borderRadius:'',s?s.borderTopStyle:'',parseFloat(getComputedStyle(x).fontSize)]})""")
        chk(f'{t} every field uses the app input box, font >= 16px', all(x[1] and x[2] == '8px' and x[3] == 'solid' and x[4] >= 16 for x in st))
        chk(f'{t} no extra Close text button; × present', pg.evaluate("[...document.querySelectorAll('.hm-add button')].filter(b=>b.textContent.trim()==='Close').length") == 0 and pg.locator('.hm-x[aria-label=Close]').count() == 1)
        chk(f'{t} × is 44px', pg.locator('.hm-x').bounding_box()['height'] >= 44)
        chk(f'{t} Paid by hidden while Not yet', not pg.locator('#hm-mw').is_visible() and pg.locator('#hm-method').input_value() == 'Cheque')
        pg.select_option('#hm-paid', 'full'); pg.wait_for_timeout(100)
        chk(f'{t} Paid by shown when paid', pg.locator('#hm-mw').is_visible())
        pg.select_option('#hm-method', 'Visa'); pg.select_option('#hm-paid', ''); pg.wait_for_timeout(100)
        chk(f'{t} Paid by hidden again, value kept', not pg.locator('#hm-mw').is_visible() and pg.locator('#hm-method').input_value() == 'Visa')
        sv = pg.locator('[data-act=hm-addsave]:not([data-more])').bounding_box()
        vh = pg.evaluate('innerHeight')
        chk(f'{t} Save button reachable on screen', sv and sv['y'] >= 0 and sv['y'] + sv['height'] <= vh and sv['height'] >= 44)
        chk(f'{t} form taps >= 44px', pg.evaluate("[...document.querySelectorAll('.hm-add button,.hm-add .in')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<43.5).length") == 0)
        chk(f'{t} no horizontal scroll with form open', not pg.evaluate('document.documentElement.scrollWidth>innerWidth'))
        pg.fill('#hm-vendor', 'X'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        # wnav: the first Esc after typing in the vendor field only closes its suggestion list
        chk(f'{t} first Esc in vendor field only closes the suggestions', pg.evaluate("document.querySelector('#dmodal').hidden") and pg.locator('#comodal').is_visible())
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        chk(f'{t} Esc with typed text asks first', pg.evaluate("!document.querySelector('#dmodal').hidden"))
        pg.close()
    # phone 390x800: Save reachable without scrolling the dialog
    pg = page(b, 390, 'light', 800); pg.click('[data-act=hm-addinv]'); pg.wait_for_timeout(300)
    sv = pg.locator('[data-act=hm-addsave]:not([data-more])').bounding_box()
    chk(f'390x800: Save visible at once ({round(sv["y"])})', sv['y'] + sv['height'] <= 800)
    pg.close()
    # Inputs gross bar: grey + label when build is $0
    pg = page(b, 1300, 'light')
    r = pg.evaluate("""(()=>{const s=window.__co.store();const p=s.projects.find(x=>x.name==='Longmoor - Imaan');if(!p)return null;s.cur=p.id;try{buildForm();refresh();}catch(e){}
      location.hash='#inputs';return true})()""")
    pg.wait_for_timeout(500)
    if r:
        gb = pg.evaluate("(()=>{const e=document.querySelector('#live .hm-gbar');return e?[e.querySelector('.lbl').textContent,e.querySelector('b').className]:null})()")
        chk(f'Inputs gross bar greyed for $0 build {gb}', gb and gb[0] == 'Gross profit (no build cost yet)' and gb[1] == 'nob')
    else:
        chk('Inputs gross bar: test project found', False)
    pg.close()
    errs = [e for e in errs if 'favicon' not in e]
    chk('no page errors ' + str(errs[:3]), not errs)
    b.close()
print(f'{len(ok)} passed, {len(bad)} failed'); sys.exit(1 if bad else 0)
