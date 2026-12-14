"""wmoney test: the same money label shows the same number on every page (Home, Bills to pay, Trades and suppliers,
Bills and invoices strip), Home cards follow the project's budget link, refunds / overpaid explained, payment toast,
"+ Add payment" picks an invoice, layout at 375/390/768/1300 light + dark.
usage: python3 tests/wmoney_test.py out/ALL-test.html [out/ALL-sample.html]"""
import sys, os, re
from playwright.sync_api import sync_playwright
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
FILES = sys.argv[1:] or ['out/ALL-test.html', 'out/ALL-sample.html']
SH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scratch', 'wmoney')
os.makedirs(SH, exist_ok=True)
# "We owe vendors" recomputed from the store independently of payModel (same as tests/common.py WE_OWE_JS, bug V3)
WE_OWE_JS = r"""(()=>{const s=window.__co.store(),C=window.__co.vCanon,cl=n=>String(n==null?'':n).replace(/\s+/g,' ').trim(),V={},L=[];
  const add=(k,a)=>{V[k]=(V[k]||0)+a;};
  s.budgets.forEach(b=>{const v=b.versions[b.versions.length-1];if(!v)return;v.items.forEach(i=>{const invs=i.invs||[],pays=i.pays||[];
    invs.forEach(x=>add(C(x.vendor)||'(No vendor)',(+x.amt||0)-pays.filter(p=>p.inv===x.id).reduce((t,p)=>t+(+p.amt||0),0)));
    pays.forEach(p=>{if(!p.inv||!invs.some(x=>x.id===p.inv))L.push({i,p});});});});
  const names=Object.keys(V).filter(n=>n.length>=3),A=s.vendorAlias||{};
  const cands=names.map(n=>[n,n]).concat(Object.keys(A).map(o=>[cl(o),C(o)]).filter(([o,t])=>o.length>=3&&t!==o&&names.includes(t))).sort((a,b)=>b[0].length-a[0].length);
  L.forEach(({i,p})=>{let k=p.vendor?C(p.vendor):'';if(!k){const raw=(p.ref||'')+' '+(p.note||''),t=raw.toLowerCase(),h=cands.filter(c=>t.includes(c[0].toLowerCase()));
      if(h.length){const ln=new Set((i.invs||[]).map(x=>C(x.vendor)));k=(h.find(c=>raw.includes(c[0])&&ln.has(c[1]))||h.find(c=>ln.has(c[1]))||h.find(c=>raw.includes(c[0]))||h[0])[1];}}
    if(k)add(k,-(+p.amt||0));});
  return Math.round(Object.values(V).filter(x=>x>0.005).reduce((t,x)=>t+x,0)*100)/100;})()"""
ok = fail = 0
def check(c, msg):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print('FAIL:', msg)
def money(s):
    m = re.search(r'([−-])?\$([\d,]+(?:\.\d+)?)', s or '')
    if not m: return None
    v = float(m.group(2).replace(',', ''))
    return -v if m.group(1) else v
def tile(pg, root, label):
    return pg.evaluate("""([root,l])=>{const t=[...document.querySelectorAll(root+' .tile')].find(x=>x.offsetParent&&x.querySelector('.lbl')&&x.querySelector('.lbl').textContent.trim()===l);
      return t?{v:t.querySelector('.v').textContent,sub:(t.querySelector('.sub,.upsub')||{}).textContent||''}:null}""", [root, label])
def go(pg, h):
    pg.evaluate(f"location.hash='#{h}'"); pg.wait_for_timeout(500)

with sync_playwright() as p:
    br = p.chromium.launch()
    for F in FILES:
        tag = os.path.basename(F)
        errs = []
        pg = br.new_page(viewport={'width': 1300, 'height': 900})
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT)
        pg.goto('file://' + os.path.abspath(F) + '#home'); pg.wait_for_timeout(800)
        C = pg.evaluate("window.__wm.co()")
        # independent figures straight from the store
        S = pg.evaluate("""(()=>{const st=window.__wm.store();let act=0,all=0,tied=0;st.budgets.forEach(b=>{const v=b.versions[b.versions.length-1];if(!v)return;
          v.items.forEach(i=>{act+=+i.act||0;(i.pays||[]).forEach(p=>{all+=+p.amt||0;if(p.inv&&(i.invs||[]).some(x=>x.id===p.inv))tied+=+p.amt||0;});});});return {owe:act-all,paid:all,unpaid:act-tied,loose:all-tied};})()""")
        # bug V3: We owe vendors = what each vendor still owed is owed (open invoices less its own unmatched payments), added up;
        # bug V4: Unpaid invoices (Trades) = per vendor invoiced − payments tied to its invoices, only vendors still owed
        S['net'] = S['owe']
        S.update(pg.evaluate("""(()=>{const M=window.__wm.payModel(),st=window.__wm.store(),pos=M.vend.filter(o=>o.owed>0.005),V={};
          st.budgets.forEach(b=>{const v=b.versions[b.versions.length-1];if(!v)return;v.items.forEach(i=>(i.invs||[]).forEach(x=>{const k=window.__co.vCanon(x.vendor);
            V[k]=(V[k]||0)+(+x.amt||0)-(i.pays||[]).filter(p=>p.inv===x.id).reduce((t,p)=>t+(+p.amt||0),0);}));});
          return {owe:"""+WE_OWE_JS+""",onInv:pos.reduce((t,o)=>t+o.invOwed,0),vunpaid:Object.values(V).reduce((t,x)=>t+Math.max(0,x),0)};})()"""))
        check(abs(C['owe'] - S['owe']) < 0.01 and abs(C['paid'] - S['paid']) < 0.01 and abs(C['unpaid'] - S['unpaid']) < 0.01, f'{tag}: wmCo matches the store {C} {S}')
        # --- Home
        hO, hP = tile(pg, '#v-home', 'We owe vendors'), tile(pg, '#v-home', 'Paid to vendors')
        check(hO and round(money(hO['v'])) == round(S['owe']), f'{tag}: Home We owe vendors {hO} vs {S["owe"]}')
        check(hP and round(money(hP['v'])) == round(S['paid']), f'{tag}: Home Paid to vendors {hP} vs {S["paid"]}')
        todo = pg.evaluate("[...document.querySelectorAll('.hm-todo li b')].map(x=>x.textContent).find(t=>/owed to vendors/.test(t))||''")
        check(S['owe'] <= 0.5 or round(money(todo)) == round(S['owe']), f'{tag}: Home Needs you today owed {todo}')
        # --- Bills to pay
        go(pg, 'payables')
        bO = tile(pg, '#v-payables', 'We owe vendors')
        check(bO and money(bO['v']) == money(hO['v']), f'{tag}: Bills to pay We owe vendors {bO} = Home {hO}')
        if ' on unpaid invoices' in bO['sub']:
            check(round(money(bO['sub'].split(' on unpaid')[0])) == round(S['onInv']), f'{tag}: Bills to pay "on unpaid invoices" {bO["sub"]} vs {S["onInv"]}')
        strip = pg.evaluate("[document.querySelector('#bnav-owe .bnav-l').textContent,document.querySelector('#bnav-owe-v').textContent,document.querySelector('#bnav-owe').getAttribute('aria-label')]")
        check(strip[0] == 'We owe vendors' and money(strip[1]) == money(hO['v']) and strip[2].startswith('We owe vendors'), f'{tag}: strip We owe vendors {strip}')
        lt = pg.evaluate("(document.querySelector('.pay-ldiff')||{}).textContent||''")
        if lt:
            nums = [money(x) for x in re.findall(r'[−-]?\$[\d,]+', lt.split(':')[-1])]
            check(nums and abs(nums[0] - sum(nums[1:-1]) - nums[-1]) <= len(nums), f'{tag}: list note adds up {lt}')
            check(round(nums[-1]) == round(S['owe']), f'{tag}: list note ends at We owe vendors {lt}')
        pay_rows = pg.evaluate("""[...document.querySelectorAll('#v-payables [data-act=pay-tog]')].map(b=>[b.dataset.k,b.querySelector('.pay-vowed').firstChild.textContent])""")
        # --- Trades and suppliers
        go(pg, 'vendors')
        vP, vU = tile(pg, '#v-vendors', 'Paid to vendors'), tile(pg, '#v-vendors', 'Unpaid invoices')
        check(vP and money(vP['v']) == money(hP['v']), f'{tag}: Trades Paid to vendors {vP} = Home {hP}')
        check(vU and round(money(vU['v'])) == round(S['vunpaid']), f'{tag}: Trades Unpaid invoices {vU} vs {S["vunpaid"]}')
        if S['loose'] > 0.005:
            check(vU and round(money(vU['sub'].split('we owe vendors')[1].split('.')[0])) == round(S['owe']), f'{tag}: Trades says we owe vendors {vU}')
        strip2 = pg.evaluate("document.querySelector('#bnav-owe-v').textContent")
        check(money(strip2) == money(hO['v']), f'{tag}: strip on Trades {strip2}')
        # per vendor: Owed on Trades = owed on Bills to pay (data for every vendor, screen for every listed Bills row)
        D = pg.evaluate("""(()=>{const M=window.__wm.payModel(),V=window.__wm.venData().V,out=[];M.vend.forEach(o=>{const v=V.get(o.key);out.push([o.key,o.owed,v?v.owed:null,v?Math.round((v.invoiced-v.paid)*100)/100:null]);});return out;})()""")
        bad = [d for d in D if d[2] is None or abs(d[1] - d[2]) > 0.01 or abs(d[2] - d[3]) > 0.01]
        check(D and not bad, f'{tag}: per-vendor owed same on both pages and = invoiced - paid {bad[:4]}')
        pg.click('[data-act=ven-more]') if pg.locator('[data-act=ven-more]').count() else None
        pg.wait_for_timeout(200)
        miss = []
        for k, v in pay_rows:
            t = pg.evaluate("k=>{const r=[...document.querySelectorAll('.ven-row')].find(x=>x.dataset.v===k);return r?r.querySelectorAll(':scope > .c')[4].firstChild.nextSibling.textContent:null}", k)
            if t is None or abs(money(t) - money(v)) > 0.51: miss.append((k, v, t))
        check(pay_rows and not miss, f'{tag}: Trades row Owed = Bills to pay row {miss[:4]}')
        neg = pg.evaluate("[...document.querySelectorAll('.ven-row')].filter(r=>{const c=r.querySelectorAll(':scope > .c')[4];return c&&/^-/.test(c.firstChild.nextSibling.textContent)}).map(r=>r.querySelectorAll(':scope > .c')[4].innerText)")
        check(all('they owe us' in x for x in neg), f'{tag}: negative owed says they owe us {neg[:3]}')
        ref = pg.evaluate("[...document.querySelectorAll('.ven-row')].filter(r=>/^-/.test(r.querySelectorAll(':scope > .c')[3].firstChild.nextSibling.textContent)).map(r=>r.querySelectorAll(':scope > .c')[3].innerText)")
        check(all('refunds' in x for x in ref), f'{tag}: negative paid explained by refunds {ref[:3]}')
        # overpaid vendor card (first one, if any)
        ov = pg.evaluate("(()=>{const V=window.__wm.venData().V;const v=[...V.values()].find(x=>x.owed<-0.005&&!x.rec.archived);return v?v.name:null})()")
        if ov:
            pg.evaluate("n=>{const r=[...document.querySelectorAll('.ven-row')].find(x=>x.dataset.v===n);r.click();}", ov); pg.wait_for_timeout(300)
            lb = pg.eval_on_selector_all('#v-vendors .ven-tiles .tile .lbl', 'e=>e.map(x=>x.textContent)')
            vv = pg.eval_on_selector_all('#v-vendors .ven-tiles .tile .v', 'e=>e.map(x=>x.textContent)')
            po = [o for o in D if o[0] == ov][0]
            check(lb == ['Invoiced', 'Paid', 'Overpaid'] and round(money(vv[2])) == round(-po[1]), f'{tag}: card {ov} Overpaid {lb} {vv} vs Bills {po[1]}')
            check(pg.locator('.ven-tiles [data-act=ven-payables]').count() == 1, f'{tag}: overpaid card links to Bills to pay')
            pg.screenshot(path=f'{SH}/{tag}-card-over.png', full_page=True)
            go(pg, 'home'); go(pg, 'vendors')
            pg.evaluate("window.__ven.ui().view='list'"); go(pg, 'home'); go(pg, 'vendors')
        # --- Home card follows the budget link (item 2)
        go(pg, 'home')
        H = pg.evaluate("""(()=>{const st=window.__wm.store();return st.projects.filter(p=>p.budget&&p.budget.id).map(p=>{const b=document.querySelector('[data-act="hm-go"][data-hash="#inputs"][data-proj="'+CSS.escape(p.id)+'"]').closest('.hm-proj');
          return {id:p.id,use:!!p.budget.use,chip:b.querySelector('.hm-ph .pay-pill').textContent,n3:b.querySelector('.hm-n3')?b.querySelector('.hm-n3').innerText:''};});})()""")
        for h in H:
            if not h['use']:
                check(h['chip'] == 'No budget yet' and not h['n3'], f'{tag}: unlinked project card shows no budget {h}')
        if H:
            pid = H[0]['id']
            R = pg.evaluate("""id=>{const st=window.__wm.store(),p=st.projects.find(x=>x.id===id),keep=JSON.stringify(p.budget);p.budget.use=true;p.budget.src='proj';
              window.__wm.renderHome();const r=window.__wm.resolveBudget(p),b=document.querySelector('[data-act="hm-go"][data-hash="#inputs"][data-proj="'+CSS.escape(id)+'"]').closest('.hm-proj'),c=b.querySelector('.hm-n3 > div');
              const out={chip:b.querySelector('.hm-ph .pay-pill').textContent,lbl:c&&c.querySelector('.lbl').textContent,v:c&&c.querySelector('b').textContent,total:r&&r.total};
              p.budget=JSON.parse(keep);window.__wm.renderHome();return out;}""", pid)
            check(R['chip'].startswith('Budget:') and R['lbl'] == 'Build cost' and round(money(R['v'])) == round(R['total']), f'{tag}: linked card shows the Project setup build cost {R}')
            check(pg.evaluate("id=>document.querySelector('[data-act=\"hm-go\"][data-hash=\"#inputs\"][data-proj=\"'+CSS.escape(id)+'\"]').closest('.hm-proj').querySelector('.hm-ph .pay-pill').textContent", pid) == H[0]['chip'], f'{tag}: link restored')
            check(not pg.evaluate("window.__co.isDirty()"), f'{tag}: Home render leaves no unsaved change')
        # --- "+ Add payment" picks the oldest unpaid invoice
        it = pg.evaluate("""(()=>{const st=window.__wm.store();for(const b of st.budgets){const v=b.versions[b.versions.length-1];for(const i of v.items){const u=(i.invs||[]).filter(iv=>(+iv.amt||0)-(i.pays||[]).filter(p=>p.inv===iv.id).reduce((t,p)=>t+(+p.amt||0),0)>0.01);
          if(u.length)return {b:b.id,i:i.id,first:u.sort((a,c)=>(a.date||'9999').localeCompare(c.date||'9999'))[0].id};}}return null})()""")
        if it:
            pg.evaluate("b=>{window.__wm.store().curBudget=b;location.hash='#budget';}", it['b']); pg.wait_for_timeout(400)
            pg.evaluate(f"window.__ven.openPay('{it['i']}')"); pg.wait_for_timeout(200)
            pg.click('#pmodal [data-act=p-showpay]'); pg.wait_for_timeout(150)
            check(pg.input_value('#pn-inv') == it['first'], f'{tag}: Add payment preselects the oldest unpaid invoice')
            pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
            if pg.locator('#qmok').is_visible(): pg.click('#qmok')
        # --- toast for an invoice with no number
        go(pg, 'payables')
        k0 = pg.evaluate("(()=>{const o=window.__wm.payModel().vend.find(o=>o.open.some(r=>!r.iv.no&&r.owed>0.005));return o?o.key:null})()")
        btn = None
        if k0:
            pg.evaluate("k=>[...document.querySelectorAll('[data-act=pay-tog]')].find(b=>b.dataset.k===k).click()", k0); pg.wait_for_timeout(300)
            btn = pg.evaluate("(()=>{const b=[...document.querySelectorAll('[data-act=pay-payinv]')].find(x=>/^Pay invoice  from /.test(x.getAttribute('aria-label')));return b?[b.dataset.k,b.dataset.id]:null})()")
        if btn:
            pg.evaluate("([k,id])=>[...document.querySelectorAll('[data-act=pay-payinv]')].find(x=>x.dataset.k===k&&x.dataset.id===id).click()", btn); pg.wait_for_timeout(300)
            pg.click('#pay-dsave'); pg.wait_for_timeout(300)
            t = pg.evaluate("[...document.querySelectorAll('#toasts .toast')].map(x=>x.textContent).join(' | ')")
            check('for an invoice with no number.' in t and 'no invoice no.' not in t, f'{tag}: payment toast {t[:160]}')
        else:
            check(False, f'{tag}: no invoice without a number to pay')
        check(not errs, f'{tag}: page errors {errs[:3]}')
        pg.close()
        # --- layout
        for w in (375, 390, 768, 1300):
            for th in ('light', 'dark'):
                q = br.new_page(viewport={'width': w, 'height': 900}, color_scheme=th)
                q.add_init_script(INIT); q.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % th)
                q.goto('file://' + os.path.abspath(F) + '#home'); q.wait_for_timeout(600)
                for h in ('home', 'payables', 'vendors'):
                    go(q, h)
                    r = q.evaluate("""()=>({hs:document.documentElement.scrollWidth>innerWidth+1,trunc:[...document.querySelectorAll('.tile .v, .ven-num, .wm-ref, .hm-n3 b, .pay-ldiff')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.textContent.slice(0,30)),
                      small:innerWidth<700?[...document.querySelectorAll('.ven-tiles .tile button, .hm-tiles button')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<43.5).map(e=>e.textContent+':'+Math.round(e.getBoundingClientRect().height)):[]})""")
                    check(not r['hs'] and not r['trunc'] and not r['small'], f'{tag} {w} {th} {h}: layout {r}')
                    if h != 'home':
                        pass
                    if w in (390, 1300): q.screenshot(path=f'{SH}/{tag}-{h}-{w}-{th}.png', full_page=True)
                q.close()
    br.close()
print(f'wmoney_test: {ok} passed, {fail} failed')
sys.exit(1 if fail else 0)
