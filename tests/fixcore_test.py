"""fixcore checks. usage: python3 tests/fixcore_test.py [out/ALL-test.html] [reference build without fixcore]
Covers: budget picker label, $0 build cost warning (shown / not shown / gone after a pick / not in the PDF),
top note in the invoices and payments window, compact pinned summary on phones, toasts vs dialogs,
Job budget column names + open buttons, grouped tiles (same numbers as the build without fixcore),
no horizontal scroll and >= 44 px taps at 375/390/768/1300 light + dark. Screenshots -> /home/claude/review/fixes/core/"""
import sys, os, re, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'ALL-test.html'))
REF = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'scratch', 'fixcore', 'NOFX-test.html'))
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
# capture PDF bytes handed to downloads.save
CAP = """;(()=>{const u=window.claude.use;window.__dl=[];window.claude.use=n=>n==='downloads'?Promise.resolve({save:async o=>{window.__dl.push({filename:o.filename,data:Array.from(o.data)});}}):u(n);})();"""
SHOTS = '/home/claude/review/fixes/core'
os.makedirs(SHOTS, exist_ok=True)
IMAAN, KARAN_P = 'p1795641367331', 'longmoor'
ZTXT = 'Build cost is $0 because no build option is picked yet. Pick one in the budget link above, or these numbers are not real.'
res, errs = [], []
def ok(c, msg):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + msg)

with sync_playwright() as p:
    br = p.chromium.launch()
    def page(w=1300, h=900, dark=False, q='', hsh='inputs', app=APP):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT + CAP + (";try{localStorage.setItem('ec-theme','dark')}catch(e){}" if dark else ''))
        pg.goto('file://' + app + ('?' + q if q else '') + '#' + hsh); pg.wait_for_timeout(700)
        return pg
    def go(pg, hsh):
        pg.evaluate("location.hash='#%s'" % hsh); pg.wait_for_timeout(300)
    def shot(pg, name, full=False):
        pg.screenshot(path=os.path.join(SHOTS, name + '.png'), full_page=full)
    hscroll = "document.documentElement.scrollWidth-document.documentElement.clientWidth"

    # ---------- 1. budget picker label ----------
    for w in (1300, 768, 390, 375):
        pg = page(w, q='p=' + IMAAN)
        info = pg.evaluate("""(()=>{const s=document.querySelector('#v-inputs select[data-bl="id"]');if(!s)return null;
          const o=s.options[s.selectedIndex],cs=getComputedStyle(s),c=document.createElement('canvas').getContext('2d');c.font=cs.fontWeight+' '+cs.fontSize+' '+cs.fontFamily;
          return {txt:o.textContent,all:[...s.options].map(x=>x.textContent),tw:c.measureText(o.textContent).width,
            avail:s.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight)};})()""")
        ok(info and info['txt'] == 'Longmoor Budget · 3 build options', '%d: picker label is "%s"' % (w, info and info['txt']))
        ok(info and not any('build option' in x and '$' in x for x in info['all']), '%d: no amount after "build options"' % w)
        ok(info and info['tw'] <= info['avail'] + 1, '%d: picker text fits (%.0f of %.0f px)' % (w, info['tw'], info['avail']) if info else '%d: picker found' % w)
        if w in (1300, 390):
            pg.locator('#v-inputs select[data-bl="id"]').scroll_into_view_if_needed(); shot(pg, 'picker_%d' % w)
        pg.close()

    # ---------- 2. $0 build cost warning ----------
    pg = page(1300, q='p=' + IMAAN)
    for hsh, sel in (('inputs', '#live'), ('builder', '#v-builder'), ('investors', '#v-investors'), ('breport', '#v-breport')):
        go(pg, hsh)
        z = pg.evaluate("""(s=>{const h=document.querySelector(s),z=h&&h.querySelector(':scope > .fxc-zero');if(!z)return null;
          const r=z.getBoundingClientRect();return {txt:z.querySelector('.fxc-ztx').textContent.replace(/\\s+/g,' ').trim(),btn:(z.querySelector('[data-act="fxc-pick"]')||{}).textContent,
          first:h.firstElementChild===z||(h.querySelector(':scope > .repbar')&&z.previousElementSibling===h.querySelector(':scope > .repbar')),
          inRep:!!z.closest('.rep,.rephead'),visible:r.height>0,h:(z.querySelector('[data-act="fxc-pick"]')||{getBoundingClientRect:()=>({height:0})}).getBoundingClientRect().height};})(%s)""" % json.dumps(sel))
        ok(z and z['txt'] == ZTXT and z['visible'], 'Imaan %s: warning shown with the exact text' % hsh)
        ok(z and z['btn'] == 'Pick a build option' and z['h'] >= 44, 'Imaan %s: "Pick a build option" button (>= 44 px)' % hsh)
        ok(z and z['first'] and not z['inRep'], 'Imaan %s: warning at the top, outside the report body' % hsh)
        shot(pg, 'zero_%s_1300' % hsh)
    # PDFs: warning is not in the file
    for hsh, rep in (('breport', 'builder'), ('investors', 'investor')):
        go(pg, hsh); pg.evaluate("window.__dl=[]")
        pg.click('#v-%s [data-act="pdf"]' % hsh); pg.wait_for_timeout(400)
        d = pg.evaluate("window.__dl.length?window.__dl[0]:null")
        txt = bytes(d['data']).decode('latin-1') if d else ''
        strs = ' '.join(re.findall(r'\(((?:\\.|[^\\)])*)\)\s*Tj', txt))
        ok(d and txt.startswith('%PDF') and ('Builder report' in strs if rep == 'builder' else 'Investor return report' in strs), '%s PDF made and has its title' % rep)
        ok(d and 'Build cost is' not in strs and 'build option' not in strs and 'Pick a build' not in strs and 'not real' not in strs, '%s PDF has no $0 warning text' % rep)
    # the button goes to Inputs and focuses the build option chooser
    go(pg, 'builder'); pg.click('#v-builder [data-act="fxc-pick"]'); pg.wait_for_timeout(900)
    f = pg.evaluate("(()=>{const a=document.activeElement;return {hash:location.hash,inPick:!!(a&&a.closest('.dpick')),top:a?a.getBoundingClientRect().top:-1}})()")
    ok(f['hash'] == '#inputs' and f['inPick'] and 0 <= f['top'] < 900, 'Pick a build option: goes to Inputs, focus on the chooser, on screen (%s)' % f)
    shot(pg, 'zero_pick_focus_1300')
    # picking an option removes every warning
    pg.click('#v-inputs .dpick button[data-dpick^="d:"]'); pg.wait_for_timeout(400)
    n = pg.evaluate("document.querySelectorAll('.fxc-zero').length")
    ok(n == 0, 'after picking a build option no warning is left (%d)' % n)
    pg.close()
    # not linked project: no warning anywhere
    pg = page(1300, q='p=' + KARAN_P)
    cnt = 0
    for hsh in ('inputs', 'builder', 'investors', 'breport'):
        go(pg, hsh); cnt += pg.evaluate("document.querySelectorAll('.fxc-zero').length")
    ok(cnt == 0, 'Longmoor - Karan (typed build cost): no warning on any page')
    pg.close()

    # ---------- 3. invoices and payments window ----------
    for w in (1300, 390):
        pg = page(w, q='b=b-karan', hsh='budget')
        pg.click('[data-act="b-pay"][aria-label*="Lumber + truss package"] >> nth=0'); pg.wait_for_timeout(300)
        exp = pg.evaluate("""(()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-karan'),v=b.versions[b.versions.length-1],i=v.items.find(x=>x.name==='Lumber + truss package');
          const t=(i.pays||[]).filter(p=>!p.inv||!(i.invs||[]).some(x=>x.id===p.inv)).reduce((s,p)=>s+(+p.amt||0),0);return '$'+t.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});})()""")
        nt = pg.evaluate("""(()=>{const n=document.querySelector('#pbody .fxc-pnote');if(!n)return null;const bar=document.querySelector('#pbody .pbar'),ic=document.querySelector('#pbody .icard');
          return {txt:n.firstElementChild.textContent.replace(/\\s+/g,' ').trim(),afterBar:bar.nextElementSibling===n,aboveCards:n.getBoundingClientRect().bottom<=ic.getBoundingClientRect().top,
            loose:!!document.querySelector('#pbody .icard.loose'),bh:n.querySelector('button').getBoundingClientRect().height};})()""")
        ok(nt and nt['txt'] == exp + ' was paid on this line without an invoice number, so some invoices marked DUE may already be paid. Check before paying.', '%d: top note text with real total %s' % (w, exp))
        ok(nt and nt['afterBar'] and nt['aboveCards'], '%d: note sits right under the totals, above the invoices' % w)
        ok(nt and nt['loose'], '%d: bottom section "Payments not tied to an invoice" kept' % w)
        ok(nt and nt['bh'] >= 44, '%d: "See these payments" tap >= 44 px' % w)
        shot(pg, 'pmodal_note_%d' % w)
        pg.click('#pbody [data-act="fxc-ploose"]'); pg.wait_for_timeout(1700)
        top = pg.evaluate("document.querySelector('#pbody .icard.loose').getBoundingClientRect().top")
        ok(0 <= top < (900 if w > 800 else 800), '%d: "See these payments" brings the bottom section into view' % w)
        pg.close()
    pg = page(1300, q='b=b-karan', hsh='budget')
    pg.click('[data-act="b-pay"][aria-label*="Construction insurance"] >> nth=0'); pg.wait_for_timeout(300)
    ok(pg.locator('#pbody .fxc-pnote').count() == 0, 'line with every payment tied to an invoice: no note')
    pg.close()

    # ---------- 4. phone: compact pinned summary ----------
    for w in (390, 375):
        for dark in (False, True):
            pg = page(w, 800, dark, q='p=' + KARAN_P)
            m = pg.evaluate("""(()=>{const ml=document.querySelector('#mlive'),r=ml.getBoundingClientRect(),row=ml.querySelector('.fxc-mlrow'),x=row.querySelector('[data-act="fxc-mlx"]').getBoundingClientRect();
              return {h:r.height,txt:row.querySelector('.fxc-mll').textContent.replace(/\\s+/g,' ').trim(),gp:(document.querySelector('#live .hm-gbar b')||{}).textContent,pf:(document.querySelector('#live .selbox.lvtop .big')||{}).textContent,sn:(document.querySelector('#live .selbox.lvtop .selhd b')||{}).textContent,
                xh:x.height,xw:x.width,pad:parseFloat(getComputedStyle(document.querySelector('#v-inputs')).paddingBottom),
                hidden:[...ml.querySelectorAll(':scope > .hm-gbar, :scope > .mlbtn')].every(e=>getComputedStyle(e).display==='none')};})()""")
            tag = '%d%s' % (w, ' dark' if dark else '')
            ok(m['h'] <= 60, '%s: pinned summary is compact (%.0f px, was about 190)' % (tag, m['h']))
            # proj2 (P11): the pinned line is the profit after loans, not "Gross profit" (was: 'Gross profit $715,000')
            ok(m['txt'] == 'Profit after loans (%s) %s' % (m['sn'], m['pf']) and m['gp'] == '$715,000', '%s: one line "%s"' % (tag, m['txt']))
            ok(m['xh'] >= 44 and m['xw'] >= 44 and m['hidden'], '%s: expand control >= 44 px, details folded' % tag)
            ok(abs(m['pad'] - m['h']) < 1.5, '%s: Inputs bottom padding equals the pinned height (%.0f / %.0f)' % (tag, m['pad'], m['h']))
            # a field scrolled to the bottom edge and focused is not under the pinned bar
            cov = pg.evaluate("""(()=>{const ml=document.querySelector('#mlive');const L=[...document.querySelectorAll('#v-inputs #form input:not([type=checkbox]):not([type=radio])')].filter(x=>x.offsetParent).slice(2,14);let bad=[];
              for(const f of L){f.scrollIntoView({block:'end'});window.scrollBy(0,40);f.focus();const a=f.getBoundingClientRect(),b=ml.getBoundingClientRect();if(a.bottom>b.top+1&&a.top<b.bottom)bad.push(f.dataset.p||f.id);}return {n:L.length,bad};})()""")
            ok(cov['n'] > 5 and not cov['bad'], '%s: focused fields are never under the pinned bar (%d checked, covered: %s)' % (tag, cov['n'], cov['bad']))
            pg.evaluate("window.scrollTo(0,600)"); pg.wait_for_timeout(100); shot(pg, 'pinned_%s' % tag.replace(' ', '_'))
            pg.click('#mlive [data-act="fxc-mlx"]'); pg.wait_for_timeout(200)
            e = pg.evaluate("""(()=>{const ml=document.querySelector('#mlive');return {exp:ml.querySelector('[data-act="fxc-mlx"]').getAttribute('aria-expanded'),
              shown:[...ml.querySelectorAll(':scope > .hm-gbar, :scope > .mlbtn')].filter(e=>getComputedStyle(e).display!=='none').length,h:ml.getBoundingClientRect().height,
              pad:parseFloat(getComputedStyle(document.querySelector('#v-inputs')).paddingBottom)};})()""")
            ok(e['exp'] == 'true' and e['shown'] == 2 and abs(e['pad'] - e['h']) < 1.5, '%s: expand shows the full summary and padding follows (%s)' % (tag, e))
            shot(pg, 'pinned_open_%s' % tag.replace(' ', '_'))
            pg.close()
    # Imaan on a phone: warning in the results panel
    pg = page(390, 800, q='p=' + IMAAN)
    pg.locator('#live > .fxc-zero').scroll_into_view_if_needed(); pg.wait_for_timeout(100)
    ok(pg.locator('#live > .fxc-zero').is_visible(), '390: Imaan warning at the top of the results panel')
    shot(pg, 'zero_inputs_390'); pg.close()

    # ---------- 5. toasts vs dialogs ----------
    for w in (375, 390, 768, 1300):
        pg = page(w, 800, q='b=b-karan', hsh='budget')
        pg.click('[data-act="b-pay"][aria-label*="Lumber + truss package"] >> nth=0'); pg.wait_for_timeout(300)
        pg.click('#pbody [data-act="p-showpay"]'); pg.wait_for_timeout(150)
        pg.fill('#pbody #pn-amt', '')  # the box is filled with what is left on the chosen invoice (bug log U2)
        for _ in range(3):
            pg.click('#pbody [data-act="p-add"]'); pg.wait_for_timeout(120)
        pg.wait_for_timeout(250)
        t = pg.evaluate("""(()=>{const box=document.querySelector('#toasts'),vis=[...box.children].filter(e=>getComputedStyle(e).display!=='none'),
          c=document.querySelector('#pbody [data-act="p-close"]').getBoundingClientRect(),r=vis.map(e=>e.getBoundingClientRect());
          const over=r.some(q=>q.left<c.right&&q.right>c.left&&q.top<c.bottom&&q.bottom>c.top);
          return {n:box.children.length,vis:vis.length,over,top:r.length?Math.min(...r.map(q=>q.top)):-1,txt:vis.map(e=>e.textContent).join('|'),z:+getComputedStyle(box).zIndex};})()""")
        ok(t['vis'] >= 1 and 'Enter an amount' in t['txt'], '%d: real toast shown while the dialog is open' % w)
        ok(not t['over'], '%d: toasts do not cover the dialog close button' % w)
        if w < 768:
            ok(t['top'] < 400 and t['vis'] <= 2, '%d: toasts at the top, at most 2 visible (%d of %d)' % (w, t['vis'], t['n']))
        if w in (375, 1300): shot(pg, 'toasts_dialog_%d' % w)
        pg.close()

    # ---------- 6. Job budget table ----------
    pg = page(1500, q='b=b-karan', hsh='budget')
    th = pg.evaluate("[...document.querySelectorAll('#v-budget .btable thead th')].map(x=>((x.childNodes[0]||{}).textContent||'').trim())")
    ok('Budget' in th and 'Invoiced' in th and 'Invoiced vs budget' in th, 'table heads: Budget / Invoiced / Invoiced vs budget (%s)' % th)
    allh = pg.inner_text('#v-budget .btable thead')
    ok('Base (' not in allh and 'Actual invoiced' not in allh and 'Over / under' not in allh, 'old heads gone')
    ou = pg.evaluate("[...document.querySelectorAll('#v-budget .btable td.c-ou')].map(x=>x.textContent.trim()).filter(x=>x!=='—')")
    ok(ou and all(re.match(r'^\$[\d,]+\.\d\d (over|under)( \(\d+\.\d%\))?$', x) for x in ou), 'over / under cells read "$X over" / "$X under" (%d cells, e.g. %s)' % (len(ou), ou[:2]))
    dl = pg.evaluate("[...new Set([...document.querySelectorAll('#v-budget .btable td[data-l]')].map(x=>x.dataset.l))]")
    ok(not any(x.startswith('Base') or x in ('Actual invoiced', 'Over / under') for x in dl), 'phone card labels renamed too (%s)' % dl)
    bt = pg.evaluate("""[...document.querySelectorAll('#v-budget .btable [data-act="b-pay"]')].map(b=>{const n=b.closest('tr').querySelector('.c-name select,.c-name');return {a:b.getAttribute('aria-label'),t:b.title,icon:getComputedStyle(b,'::after').content}})""")
    ok(bt and all(x['a'] and x['a'].startswith('Open invoices and payments for ') and x['t'] == x['a'] and x['icon'] not in ('none', 'normal') for x in bt), 'invoiced / paid buttons: open icon + "Open invoices and payments for <line>" (%d buttons)' % len(bt))
    pg.locator('#v-budget .btable').scroll_into_view_if_needed(); shot(pg, 'budget_table_1500')
    pg.close()

    # ---------- 7. tiles grouped, same numbers ----------
    def tiles(app):
        q = page(1300, q='b=b-karan', hsh='budget', app=app)
        r = q.evaluate("[...document.querySelectorAll('#v-budget .tile')].filter(t=>!t.closest('.modal')).map(t=>[t.querySelector('.lbl').textContent.trim(),t.querySelector('.v').textContent.trim()]).sort()")
        q.close(); return r
    a, b = tiles(APP), tiles(REF) if os.path.exists(REF) else None
    ok(b is None or a == b, 'tiles show the same labels and numbers as the build without fixcore (%d tiles)' % len(a))
    pg = page(1300, q='b=b-karan', hsh='budget')
    g = pg.evaluate("""[...document.querySelectorAll('#v-budget > .tiles > .fxc-tg')].map(s=>({h:s.querySelector('.fxc-tgh').textContent,t:[...s.querySelectorAll('.tile .lbl')].map(l=>l.textContent.trim()),note:!!s.querySelector(':scope > .pjnote')}))""")
    ok([x['h'] for x in g] == ['The plan', 'So far', 'Where it is heading'], 'three labelled groups')
    ok(g and g[0]['t'][0].startswith('Budget total') and any(x.startswith('Per sq ft') for x in g[0]['t']) and len(g[0]['t']) == 3, 'The plan: budget total + per sq ft')
    ok(len(g) > 1 and [x.split(' ')[0] for x in g[1]['t']] == ['Invoiced', 'Paid', 'Still'], 'So far: invoiced, paid, still owed')
    ok(len(g) > 2 and g[2]['t'][0] == 'Projected vs budget' and g[2]['t'][1].startswith('Projected final cost') and g[2]['note'], 'Where it is heading: projected pair + explanation box under it')
    pg.close()

    # ---------- layout: no horizontal scroll, taps ----------
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            for q, hsh in (('p=' + IMAAN, 'inputs'), ('p=' + IMAAN, 'builder'), ('p=' + IMAAN, 'investors'), ('p=' + IMAAN, 'breport'), ('b=b-karan', 'budget')):
                pg = page(w, 800 if w < 800 else 900, dark, q=q, hsh=hsh)
                hs = pg.evaluate(hscroll)
                small = pg.evaluate("""[...document.querySelectorAll('.fxc-zbtn,.fxc-mlx,.fxc-pgo')].filter(b=>b.offsetParent).map(b=>b.getBoundingClientRect()).filter(r=>r.height<44).length""")
                ok(hs <= 0 and small == 0, '%d%s #%s: no horizontal scroll (%d), small taps %d' % (w, ' dark' if dark else '', hsh, hs, small))
                if (w in (375, 768) or (w == 1300 and dark)) and hsh in ('inputs', 'budget', 'breport'):
                    shot(pg, '%s_%d%s' % (hsh, w, '_dark' if dark else ''))
                pg.close()
    br.close()

ok(not errs, 'no page errors %s' % errs[:3])
print('%d/%d passed' % (sum(res), len(res)))
print('ALL PASSED' if all(res) else 'SOME FAILED')
sys.exit(0 if all(res) else 1)
