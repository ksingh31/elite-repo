"""proj2 checks (Project setup, #inputs). usage: python3 tests/proj2_test.py [out/ALL-test.html]
P4 budget link one step at a time + wording, "Use an older version" link; P5 flag under "Profit after financing";
P2 results panel sticky only when it fits; P11 phone pinned bar = profit after loans.
Also: same numbers, no horizontal scroll, taps >= 44 px, contrast, 375/390/768/1300 light + dark. Screenshots -> scratch/p2/test/"""
import sys, os, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'ALL-test.html'))
INIT = open(os.path.join(HERE, 'mock_init.js')).read()
SHOTS = os.path.join(HERE, '..', 'scratch', 'p2', 'test'); os.makedirs(SHOTS, exist_ok=True)
IMAAN, KARAN_P = 'p1795641367331', 'longmoor'
res, errs = [], []
def ok(c, msg):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + msg)
HS = "document.documentElement.scrollWidth-document.documentElement.clientWidth"
VIS = "(s=>{const e=document.querySelector(s);return !!(e&&e.offsetParent&&e.getBoundingClientRect().height>0)})"
CONTRAST = """(sel=>{const e=document.querySelector(sel);if(!e)return null;const rgb=c=>{const m=c.match(/[\\d.]+/g).map(Number);return m;};
  const L=c=>{const [r,g,b]=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4);});return .2126*r+.7152*g+.0722*b;};
  let n=e,bg=null;while(n&&n.nodeType===1){const c=rgb(getComputedStyle(n).backgroundColor);if(c.length<4||c[3]>0.9){bg=c;break;}n=n.parentElement;}
  bg=bg||[255,255,255];const fg=rgb(getComputedStyle(e).color);const a=L(fg),b=L(bg);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);})"""

with sync_playwright() as p:
    br = p.chromium.launch()
    def page(w=1300, h=900, dark=False, q='p=' + IMAAN):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT + (";try{localStorage.setItem('ec-theme','dark')}catch(e){}" if dark else ''))
        pg.goto('file://' + APP + '?' + q + '#inputs'); pg.wait_for_timeout(700)
        return pg
    def shot(pg, n): pg.screenshot(path=os.path.join(SHOTS, n + '.png'))
    vis = lambda pg, s: pg.evaluate(VIS + "(%s)" % json.dumps(s))
    def pick(pg, k=0):
        pg.locator('#v-inputs .dpick button[data-dpick^="d:"]').nth(k).click(); pg.wait_for_timeout(400)

    # ---------- P4 + P5 at 1300: budget with build options, none picked ----------
    pg = page()
    bp = pg.inner_text('#v-inputs .bcpanel')
    ok('Take the build cost from a budget' in pg.inner_text('#form') and 'Use a budget for build cost' not in pg.inner_text('#form'), 'checkbox label reworded')
    ok('sets the Build cost above' not in bp, '"sets the Build cost above" dropped')
    order = pg.evaluate("""(()=>{const q=s=>document.querySelector('#v-inputs .bcpanel '+s);const a=q('select[data-bl="id"]'),b=q('.dpick'),c=q('.p2-src');
      const f=(x,y)=>!!(x&&y&&(x.compareDocumentPosition(y)&Node.DOCUMENT_POSITION_FOLLOWING));return f(a,b)&&f(b,c);})()""")
    ok(order, 'order inside the panel: Budget, build option, which number')
    ok(not vis(pg, '#v-inputs .p2-src') and pg.locator('#v-inputs input[data-radio="budget.src"]').count() == 4, 'which-number cards hidden before a build option is picked (still in the page)')
    ok(not vis(pg, '#v-inputs select[data-bl="ver"]') and pg.locator('#v-inputs select[data-bl="ver"]').count() == 1, 'Version select kept but tucked away')
    lk = pg.evaluate("(()=>{const b=document.querySelector('[data-p2=\"ver\"]');if(!b)return null;const r=b.getBoundingClientRect();return {t:b.textContent.trim(),h:r.height,exp:b.getAttribute('aria-expanded')}})()")
    ok(lk and lk['t'] == 'Use an older version' and lk['h'] >= 44 and lk['exp'] == 'false', '"Use an older version" link, >= 44 px tall (%s)' % lk)
    ok(pg.inner_text('#live .selbox.lvtop .big') == '$1,373,566', 'profit unchanged before a pick ($1,373,566)')
    zl = pg.evaluate("(()=>{const big=document.querySelector('#live .selbox.lvtop .big'),z=document.querySelector('#live .p2-zl');return z?{t:z.textContent,next:big.nextElementSibling===z}:null})()")
    ok(zl and zl['next'] and 'build cost is $0' in zl['t'], 'P5: flag right under "Profit after financing" (%s)' % zl)
    ok(pg.locator('#live .fxc-zero').count() == 1, 'fixcore warning box still there once (not duplicated)')
    ok(pg.evaluate(CONTRAST + "('#live .p2-zl')") >= 4.5, 'P5 flag contrast >= 4.5 (light %.2f)' % pg.evaluate(CONTRAST + "('#live .p2-zl')"))
    shot(pg, '1300_nopick')
    # the link shows the Version select and focuses it
    pg.click('[data-p2="ver"]'); pg.wait_for_timeout(150)
    f = pg.evaluate("(()=>{const a=document.activeElement;return {focus:!!(a&&a.matches('select[data-bl=\"ver\"]')),link:!!document.querySelector('[data-p2=\"ver\"]')}})()")
    ok(vis(pg, '#v-inputs select[data-bl="ver"]') and f['focus'] and not f['link'], 'link shows the Version select and focuses it')
    ok(all('$' not in t for t in pg.eval_on_selector_all('#v-inputs select[data-bl="ver"] optgroup option', 'o=>o.map(x=>x.textContent)')), 'build option entries in Version list have no cut-off amount')
    # pick a build option
    pick(pg, 0)
    bp = pg.inner_text('#v-inputs .bcpanel')
    ok(vis(pg, '#v-inputs .p2-src'), 'cards shown after a build option is picked')
    ok(all(x in bp for x in ['Expected final cost', 'Budget only', 'Invoiced so far', 'Type my own number', 'Budget for work not billed yet, actual invoices where they are higher or the line is finished.']), 'card labels reworded')
    ok('No option' in bp and 'use the budget without one' in bp and 'use the budget as is' not in bp, '"No option / use the budget without one"')
    ok(pg.inner_text('#v-inputs .bcwrap .in.ro small') == 'Budget only', 'source label under Build cost reworded')
    ok(pg.locator('#v-inputs input[data-radio="budget.src"][value="budget"]').is_checked(), 'stored source value unchanged (budget)')
    ok(pg.inner_text('#live .selbox.lvtop .big') == '$286,040' and pg.locator('#live .p2-zl').count() == 0, 'after Bungalow: profit $286,040, flag gone')
    ok(vis(pg, '#v-inputs select[data-bl="ver"]'), 'Version stays open after use on this project')
    shot(pg, '1300_pick')
    ok(pg.evaluate(HS) <= 0, '1300: no horizontal scroll')
    pg.close()
    # a non-latest version already selected: Version shows without the link
    pg = page()
    pg.evaluate("(()=>{const p=window.__co.store().projects.find(x=>x.id==='%s');const b=window.__co.store().budgets.find(x=>x.id===p.budget.id);delete p.budget.design;p.budget.ver=b.versions[0].id;})()" % IMAAN)
    pg.evaluate("buildForm();refresh()"); pg.wait_for_timeout(300)
    ok(vis(pg, '#v-inputs select[data-bl="ver"]') and pg.locator('[data-p2="ver"]').count() == 0, 'older version already selected: Version shown, no link')
    pg.close()
    # a budget with no build options: cards shown at once
    pg = page(q='p=' + KARAN_P)
    pg.locator('#v-inputs input[data-bl="use"]').check(); pg.wait_for_timeout(400)
    ok(vis(pg, '#v-inputs .p2-src') and pg.locator('#v-inputs .dpick').count() == 0, 'budget without build options: which-number cards shown at once')
    ok(pg.locator('#v-inputs input[data-radio="budget.src"][value="proj"]').is_checked(), 'new link still defaults to Expected final cost (proj)')
    pg.close()

    # ---------- P2: summary panel ----------
    for w, h in ((1300, 900), (1100, 800), (1024, 768), (1300, 2600)):
        pg = page(w, h)
        m = pg.evaluate("""(()=>{const l=document.querySelector('#live'),cs=getComputedStyle(l);return {pos:cs.position,sh:l.scrollHeight,ch:l.clientHeight,ih:innerHeight,top:parseFloat(cs.top)||16}})()""")
        fits = m['sh'] <= m['ih'] - m['top'] - 16 + 1
        if fits: ok(m['pos'] != 'sticky' and m['sh'] <= m['ch'] + 1, '%dx%d: panel scrolls with the page even when it fits (%s)' % (w, h, m))
        else: ok(m['pos'] != 'sticky' and m['sh'] <= m['ch'] + 1, '%dx%d: panel taller than window scrolls with the page, no inner scroll (%s)' % (w, h, m))
        if w == 1300 and h == 900:
            pg.evaluate("document.querySelector('#live .cmp').scrollIntoView({block:'center'})"); pg.wait_for_timeout(100)
            r = pg.evaluate("(()=>{const r=document.querySelector('#live .cmp').getBoundingClientRect();return {t:r.top,b:r.bottom}})()")
            ok(0 <= r['t'] and r['b'] <= 900, '"Compare financing" reachable by scrolling the page (%s)' % r)
            shot(pg, '1300_compare')
            pick(pg, 0)  # unsaved bar appears (top 76): still no inner scroll
            m = pg.evaluate("(()=>{const l=document.querySelector('#live');return {pos:getComputedStyle(l).position,sh:l.scrollHeight,ch:l.clientHeight}})()")
            ok(m['pos'] != 'sticky' and m['sh'] <= m['ch'] + 1, 'with the unsaved-changes bar: still no inner scroll (%s)' % m)
        pg.close()

    # ---------- P11 + layout at phone / tablet sizes ----------
    for w, h, dark in ((390, 844, False), (390, 844, True), (375, 812, False), (375, 812, True), (768, 1000, False), (768, 1000, True)):
        tag = '%d%s' % (w, ' dark' if dark else '')
        pg = page(w, h, dark)
        m = pg.evaluate("""(()=>{const ml=document.querySelector('#mlive'),row=ml.querySelector('.fxc-mlrow');return {h:ml.getBoundingClientRect().height,
          txt:row.querySelector('.fxc-mll').textContent.replace(/\\s+/g,' ').trim(),fold:[...ml.querySelectorAll(':scope > .hm-gbar')].every(e=>getComputedStyle(e).display==='none'),
          lblw:row.querySelector('.p2-mlt').scrollWidth<=row.querySelector('.p2-mlt').clientWidth+1,numw:row.querySelector('.fxc-mll b').scrollWidth<=row.querySelector('.fxc-mll b').clientWidth+1}})()""")
        ok(m['h'] <= 60 and m['fold'], '%s: only the one-line bar is pinned (%.0f px), Gross profit box not pinned' % (tag, m['h']))
        ok(m['txt'] == 'Not real yet: build cost is $0 $1,373,566', '%s: $0 build shows "not real yet" on the pinned bar (%s)' % (tag, m['txt']))
        ok(m['numw'], '%s: pinned figure not cut off' % tag)
        c = pg.evaluate(CONTRAST + "('#mlive .p2-mlt')"); ok(c >= 4.5, '%s: pinned label contrast %.2f' % (tag, c))
        ok(not vis(pg, '#v-inputs .p2-src') and vis(pg, '#v-inputs [data-p2="ver"]'), '%s: cards hidden, older-version link shown' % tag)
        shot(pg, 'nopick_' + tag.replace(' ', '_'))
        pick(pg, 1)
        m = pg.evaluate("""(()=>{const ml=document.querySelector('#mlive'),row=ml.querySelector('.fxc-mlrow');return {txt:row.querySelector('.fxc-mll').textContent.replace(/\\s+/g,' ').trim(),
          pf:document.querySelector('#live .selbox.lvtop .big').textContent,sn:document.querySelector('#live .selbox.lvtop .selhd b').textContent}})()""")
        ok(m['txt'] == 'Profit after loans (%s) %s' % (m['sn'], m['pf']), '%s: pinned bar = profit after loans (%s)' % (tag, m['txt']))
        ok(vis(pg, '#v-inputs .p2-src'), '%s: cards shown after a pick' % tag)
        # focused fields never under the pinned bar
        cov = pg.evaluate("""(()=>{const ml=document.querySelector('#mlive');const L=[...document.querySelectorAll('#v-inputs #form input:not([type=checkbox]):not([type=radio])')].filter(x=>x.offsetParent).slice(0,12);let bad=[];
          for(const f of L){f.scrollIntoView({block:'end'});window.scrollBy(0,40);f.focus();const a=f.getBoundingClientRect(),b=ml.getBoundingClientRect();if(a.bottom>b.top+1&&a.top<b.bottom)bad.push(f.dataset.p||f.id);}return {n:L.length,bad};})()""")
        ok(cov['n'] > 5 and not cov['bad'], '%s: focused fields not under the pinned bar (%s)' % (tag, cov))
        pg.evaluate("window.scrollTo(0,0)"); pg.locator('#v-inputs .bcpanel').scroll_into_view_if_needed(); shot(pg, 'pick_' + tag.replace(' ', '_'))
        pg.click('#mlive [data-act="fxc-mlx"]'); pg.wait_for_timeout(200)
        e = pg.evaluate("(()=>{const ml=document.querySelector('#mlive');return {main:getComputedStyle(ml.querySelector('.mlbtn .mlmain')).display,sec:ml.querySelector('.mlbtn .mlsec').textContent}})()")
        ok(e['main'] == 'none' and e['sec'].startswith('Before loans'), '%s: "More" shows details without repeating the profit (%s)' % (tag, e))
        pg.click('#mlive [data-act="fxc-mlx"]'); pg.wait_for_timeout(150)
        ok(pg.evaluate(HS) <= 0, '%s: no horizontal scroll' % tag)
        small = pg.evaluate("""[...document.querySelectorAll('#v-inputs [data-p2], #v-inputs .dpick button, #mlive button')].filter(b=>b.offsetParent).map(b=>b.getBoundingClientRect()).filter(r=>r.height<44).length""")
        ok(small == 0, '%s: taps >= 44 px (%d small)' % (tag, small))
        pg.close()
    # dark contrast of the P5 flag
    pg = page(1300, 900, True)
    c = pg.evaluate(CONTRAST + "('#live .p2-zl')"); ok(c >= 4.5, 'P5 flag contrast dark %.2f' % c)
    shot(pg, '1300_dark_nopick'); pg.close()
    br.close()
ok(not errs, 'no page errors %s' % errs[:3])
print('%d/%d passed' % (sum(res), len(res)))
print('ALL PASSED' if all(res) else 'SOME FAILED')
sys.exit(0 if all(res) else 1)
