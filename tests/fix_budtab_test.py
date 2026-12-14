"""Bug log batch "budtab" (B6 B7 B8 B9 B12 B14 B15 B16 B19 U5 U9 U12 U13): budget table figures and display.
One section per bug id. usage: python3 tests/fix_budtab_test.py [app.html]
(run it against the unfixed app to see the checks fail: python3 tests/fix_budtab_test.py /path/to/old/index.html)"""
import os, sys, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
from tcmock import TCI
from playwright.sync_api import sync_playwright
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
SHOTS = os.path.join(paths.OUT, 'fix_budtab'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n, d=''):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n, d)

ST = "window.__co.store()"
CUR = "(()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id===s.curBudget)||s.budgets[0];return b.versions[b.versions.length-1];})()"
def J(x): return json.dumps(x)

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=1300, dark=False, h=900, hash='#budget', init=None):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(init or INIT)
        if dark: pg.add_init_script("localStorage.setItem('ec-theme','dark');")
        pg.goto('file://' + APP + hash); pg.wait_for_timeout(1000)
        return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=250: pg.wait_for_timeout(t)
    def rr(pg):  # draw the Budget page again from the store (works the same in the old and the new app)
        E(pg, "location.hash='#home'"); W(pg, 300); E(pg, "location.hash='#budget'"); W(pg, 500)
    def item(pg, iid): return E(pg, "id=>JSON.parse(JSON.stringify(%s.items.find(i=>i.id===id)||null))" % CUR, iid)
    def tile(pg, label): return E(pg, "l=>{const t=[...document.querySelectorAll('#v-budget .tile')].find(x=>(x.querySelector('.lbl')||{}).textContent.trim().startsWith(l));return t?t.textContent:null}", label)
    def section(name, fn):
        print('--', name)
        try: fn()
        except Exception as e:
            traceback.print_exc(limit=2); ck(False, name + ': ran to the end', str(e)[:200])

    # ---------------- B6: project pinned to v1 still counts invoices added in v2 ----------------
    def b6():
        pg = page()
        r = E(pg, """()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-demo'),v1=b.versions[0],v2=structuredClone(v1);v2.id='v2-b6';v2.label='v2';b.versions.push(v2);
          const f=v2.items.find(i=>i.id==='i14');f.invs.push({id:'b6inv',vendor:'Fix Test Framing',no:'B6',date:'2026-12-01',amt:20000});f.act=Math.round((+f.act+20000)*100)/100;
          const p=s.projects.find(x=>x.id==='maple');const out={};
          for(const src of ['inv','proj']){p.budget={use:true,id:'b-demo',ver:v1.id,src,cont:0};out[src]=window.__wm.resolveBudget(p).total;}
          const sum=(v,f)=>v.items.reduce((t,i)=>t+f(i),0);
          out.inv2=sum(v2,i=>+i.act||0);out.inv1=sum(v1,i=>+i.act||0);
          out.proj2=sum(v2,i=>{const a=(+v1.items.find(x=>x.id===i.id).amt||0)+((v1.items.find(x=>x.id===i.id).ups||[]).reduce((t,u)=>t+(u.yes?+u.amt||0:0),0)),x=+i.act||0;return i.done?x:Math.max(a,x);});
          out.budget1=sum(v1,i=>+i.amt||0);p.budget={use:true,id:'b-demo',ver:v1.id,src:'budget',cont:0};out.budget=window.__wm.resolveBudget(p).total;
          p.budget={use:true,id:'b-demo',ver:v1.id,src:'inv',cont:0};
          return out;}""")
        ck(abs(r['inv'] - r['inv2']) < 0.01, 'B6 "Invoiced so far" on a project pinned to v1 includes the invoice added in v2', r)
        ck(abs(r['proj'] - r['proj2']) < 0.01, 'B6 "Expected final cost": v1 budget amounts, v2 invoices', r)
        ck(abs(r['budget'] - r['budget1']) < 0.01, 'B6 "Budget only" still uses the pinned v1 amounts', r)
        # the backup's own copy (Projects tab / Summary) gives the same build cost
        bk = E(pg, """()=>{try{const o=buildBackup(window.__co.store(),calc,'test',new Date());return JSON.stringify(o);}catch(e){return 'ERR '+e.message;}}""")
        want = '%.2f' % r['inv2']
        ck(bk and not bk.startswith('ERR') and (want in bk or str(round(r['inv2'], 2)) in bk), 'B6 the backup gives the same pinned build cost', bk[:200] if bk else bk)
        pg.close()

    # ---------------- B7: To check shows markup as text ----------------
    def b7():
        X = '<b data-xss="1">X</b>'
        pg = page(hash='#tocheck', init=TCI + "window.__tcRows.push(['Trade','90','Nopay Co','','%s','$0.00','$55.00','Trade','Framing','Payment with no invoice: which invoice did it pay?']);" % X.replace('"', '\\"'))
        W(pg, 700)
        E(pg, """X=>{const s=window.__co.store(),v=s.budgets[0].versions[s.budgets[0].versions.length-1];
          const it=v.items.find(i=>i.name==='Site refreshments (coffee)');it.name='Site refreshments (coffee) '+X;
          const ap=v.items.find(i=>i.name==='Appliances');(ap.invs||[]).forEach(iv=>{iv.date='2026-12-01'+X;});tcPaint();}""", X)
        W(pg, 300)
        n = E(pg, "document.querySelectorAll('#v-tocheck [data-xss], #tcdlg [data-xss]').length")
        txt = E(pg, "document.querySelector('#v-tocheck').textContent")
        ck(n == 0, 'B7 no markup from item names, sheet dates or invoice dates runs on the To check page', n)
        ck(X in txt, 'B7 the markup shows as plain text', '')
        eff = E(pg, "X=>tcEffect([{op:'field',item:'i01',iv:'x',key:'date',from:'',to:'2026-01-01'+X},{op:'pfield',item:'i01',py:'y',key:'inv',from:null,to:'z',label:'Vendor '+X}])", X)
        ck('<b data-xss' not in eff, 'B7 "When saved" preview escapes dates and invoice labels', eff)
        pg.close()

    # ---------------- B8: Still owed adds up per line ----------------
    def b8():
        pg = page()
        E(pg, """()=>{const s=window.__co.store();s.budgets.push({id:'b-b8',name:'B8 test budget',versions:[{id:'b8v1',label:'v1',date:'2026-12-01',cats:['Work'],items:[
          {id:'b8a',cat:'Work',name:'Line A',amt:10000,act:10000,invs:[{id:'b8ia',vendor:'A Co',no:'1',date:'2026-12-01',amt:10000}],pays:[]},
          {id:'b8b',cat:'Work',name:'Line B',amt:10000,act:0,invs:[],pays:[{id:'b8pb',date:'2026-12-01',amt:10000,method:'Cheque',inv:null}]}]}]});s.curBudget='b-b8';}""")
        rr(pg)
        t = tile(pg, 'Still owed on invoices') or ''
        ck('$10,000' in t, 'B8 tile "Still owed on invoices" shows $10,000', t)
        tot = E(pg, "(document.querySelector('#v-budget tr.tot td.c-paid')||{}).textContent||''")
        ck('Paid in full' not in tot and '10,000.00 owed' in tot, 'B8 Total row says $10,000.00 owed (not "Paid in full")', tot)
        cat = E(pg, "(document.querySelector('#v-budget tr.cat td.c-paid')||{}).textContent||''")
        ck('10,000.00 owed' in cat, 'B8 category row says $10,000.00 owed', cat)
        n = E(pg, "(document.querySelector('[data-act=b-flt][data-f=owed] b')||{}).textContent")
        ck(n == '1', 'B8 the Still owed filter (1 line) agrees with the tile', n)
        pg.close()

    # ---------------- B9: Compare lists lines deleted since the compared version ----------------
    def b9():
        pg = page()
        E(pg, """()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-demo'),v2=structuredClone(b.versions[0]);v2.id='v2-b9';v2.label='v2';
          v2.items=v2.items.filter(i=>i.id!=='i14');b.versions.push(v2);}""")
        rr(pg)
        pg.click('[data-act="b-view"][data-v="v2-b9"]'); W(pg)
        pg.select_option('#bcmp', 'demo-v1'); W(pg, 400)
        row = E(pg, "[...document.querySelectorAll('#v-budget tr')].map(r=>r.textContent).find(t=>t.includes('Removed in'))||''")
        ck('Removed in v2' in row and 'Framing' in row, 'B9 a "Removed in v2" row for Framing', row[:200])
        ck('−$59,250.00' in row, 'B9 the removed row shows −$59,250.00', row[:200])
        cc = E(pg, "(()=>{const c=[...document.querySelectorAll('#v-budget tr.cat')].find(r=>r.textContent.includes('Structure and envelope'));return c?c.querySelector('td.c-chg').textContent:''})()")
        ck('59,250.00' in cc, 'B9 the category change includes it', cc)
        tot = E(pg, "(document.querySelector('#v-budget tr.tot td.c-chg')||{}).textContent")
        ck('59,250.00' in (tot or ''), 'B9 Total change still −$59,250.00', tot)
        pg.screenshot(path=os.path.join(SHOTS, 'b9_1300.png'), full_page=False)
        pg.close()

    # ---------------- B12: Back / Find ask about typed text before switching budget ----------------
    def b12():
        pg = page()
        E(pg, """()=>{const s=window.__co.store(),b=structuredClone(s.budgets[0]);b.id='b-two';b.name='Budget two';b.sheetId='';b.versions.forEach(v=>v.items.forEach(i=>{if(i.id==='i52')i.name='Zzunique misc line';}));s.budgets.push(b);}""")
        rr(pg); E(pg, "fillBar()")
        pg.select_option('#bsel', 'b-two'); W(pg, 400)
        pg.select_option('#bsel', 'b-demo'); W(pg, 400)
        ck(E(pg, ST + ".curBudget") == 'b-demo', 'B12 setup: on budget A')
        pg.fill('#bnewcat', 'Fix Test Category'); W(pg, 100)
        pg.click('#nh-back'); W(pg, 500)
        dm = E(pg, "!document.querySelector('#dmodal').hidden")
        ck(dm and E(pg, ST + ".curBudget") == 'b-demo', 'B12 Back: "Discard what you typed?" shows and the app is still on budget A', E(pg, ST + ".curBudget"))
        if dm: pg.click('#d-keep'); W(pg, 300)
        ck(E(pg, ST + ".curBudget") == 'b-demo', 'B12 Go back: still on budget A')
        pg.click('[data-act="b-addcat"]'); W(pg, 300)
        q = E(pg, "!document.querySelector('#qmodal').hidden")
        if q: pg.click('#qmok'); W(pg, 300)
        cats = E(pg, "()=>{const s=window.__co.store();return s.budgets.map(b=>[b.id,b.versions[b.versions.length-1].cats.includes('Fix Test Category')])}")
        ck(cats == [['b-demo', True], ['b-two', False]], 'B12 Add puts the category on budget A, not B', cats)
        # Back with typed text, Discard: switches after the answer
        pg.fill('#bnewcat', 'Another typed'); pg.click('#nh-back'); W(pg, 400)
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg, 600)
        ck(E(pg, ST + ".curBudget") == 'b-two', 'B12 Discard: then Back goes to budget B', E(pg, ST + ".curBudget"))
        # Find: jump to a line in another budget with typed text asks first
        pg.select_option('#bsel', 'b-demo'); W(pg, 400)
        pg.fill('#bnewcat', 'Typed again'); W(pg, 100)
        pg.keyboard.press('Control+k'); W(pg, 300); pg.fill('#fd-q', 'Zzunique'); W(pg, 500)
        hit = pg.query_selector('#fdbox .fd-hit')
        if hit: hit.click(); W(pg, 600)
        ck(hit and E(pg, "!document.querySelector('#dmodal').hidden") and E(pg, ST + ".curBudget") == 'b-demo', 'B12 Find to a line in budget B asks first and stays on A', E(pg, ST + ".curBudget"))
        if E(pg, "!document.querySelector('#dmodal').hidden"): pg.click('#d-discard'); W(pg, 800)
        ck(E(pg, ST + ".curBudget") == 'b-two', 'B12 Find, Discard: then goes to budget B')
        pg.close()

    # ---------------- B14: split across 7 lines ----------------
    def b14():
        pg = page(hash='#tocheck', init=TCI); W(pg, 600)
        pg.click('#tc-r6 [data-act=tc-do][data-k=split]'); W(pg, 300)
        for _ in range(5): pg.click('#tcdlg [data-act=tc-splitadd]'); W(pg, 120)
        ids = E(pg, "[...document.querySelectorAll('#tcsl0 option')].map(o=>o.value).filter(v=>v&&v!=='i46')")[:7]
        amts = ['1248.65'] * 6 + ['1248.69']
        for k in range(7):
            pg.select_option('#tcsl%d' % k, ids[k]); W(pg, 60)
            pg.fill('#tcsa%d' % k, amts[k]); pg.dispatch_event('#tcsa%d' % k, 'change'); W(pg, 60)
        ops = E(pg, "JSON.parse(JSON.stringify(tcDlgOps()))")
        parts = ops[0]['parts'] if ops else []
        ck(len(parts) == 7 and all(x.get('iv') for x in parts) and len(set(x['iv'] for x in parts)) == 7, 'B14 all 7 split rows get their own new invoice id', parts)
        pg.close()

    # ---------------- B15: Odd date guess is a real date ----------------
    def b15():
        pg = page()
        r = E(pg, "[tcSugDate({date:'2026-03-31'},null),tcSugDate({date:'2024-03-30'},null),tcSugDate({date:'2026-01-15'},null),tcSugDate({date:'2026-07-31'},null)]")
        ck(r == ['2026-02-28', '2024-02-29', '2025-12-15', '2026-06-30'], 'B15 Mar 31 -> Feb 28, leap Feb 29, Jan -> Dec, Jul 31 -> Jun 30', r)
        pg.close()

    # ---------------- B16: Quoted / No status turns Yes off; negative price shows −$ ----------------
    def b16():
        pg = page()
        pg.click('[data-act="b-ups"][data-id="i15"]'); W(pg)
        pg.click('[data-act="b-upadd"][data-id="i15"]'); W(pg)
        u = item(pg, 'i15')['ups'][0]['id']; key = 'i15:' + u
        pg.fill('[data-up="%s:name"]' % key, 'Oak treads'); pg.dispatch_event('[data-up="%s:name"]' % key, 'change'); W(pg)
        pg.fill('[data-up="%s:amt"]' % key, '500'); pg.dispatch_event('[data-up="%s:amt"]' % key, 'change'); W(pg)
        pg.click('[data-act="b-upyn"][data-u="%s"][data-v="1"]' % u); W(pg)
        x = item(pg, 'i15')['ups'][0]
        ck(x['yes'] and x['status'] == 'Approved', 'B16 setup: Yes = Approved', x)
        pg.select_option('[data-up="%s:status"]' % key, 'Quoted'); W(pg, 300)
        x = item(pg, 'i15')['ups'][0]
        ck(not x['yes'], 'B16 status Quoted turns Yes off (not counted)', x)
        pg.click('[data-act="b-upyn"][data-u="%s"][data-v="1"]' % u); W(pg)
        pg.select_option('[data-up="%s:status"]' % key, ''); W(pg, 300)
        x = item(pg, 'i15')['ups'][0]
        ck(not x['yes'], 'B16 "No status" turns Yes off too', x)
        pg.click('[data-act="b-upyn"][data-u="%s"][data-v="1"]' % u); W(pg)
        x = item(pg, 'i15')['ups'][0]
        ck(x['yes'] and x['status'] == 'Approved', 'B16 Yes with no status makes it Approved', x)
        pg.fill('[data-up="%s:amt"]' % key, '-500'); pg.dispatch_event('[data-up="%s:amt"]' % key, 'change'); W(pg, 300)
        t = E(pg, "document.querySelector('#v-budget').textContent")
        ck('+-$' not in t and '+−$' not in t, 'B16 no "+-$" anywhere on the page', '')
        chip = E(pg, "(document.querySelector('[data-act=b-ups][data-id=i15]')||{}).textContent||''")
        ck('−$500' in chip, 'B16 the upgrade chip shows −$500', chip)
        pg.close()

    # ---------------- B19: Move line preview counts Yes upgrades ----------------
    def b19():
        pg = page()
        r = E(pg, """()=>{const v=%s;const it=v.items.find(i=>i.id==='i15');it.ups=[{id:'u19',name:'Oak',amt:1000,yes:true,status:'Approved',by:'Buyer',note:''}];
          const lt=i=>(+i.amt||0)+(i.ups||[]).reduce((t,u)=>t+(u.yes?+u.amt||0:0),0);const sub=c=>v.items.filter(i=>i.cat===c).reduce((t,i)=>t+lt(i),0);
          const r=moveEntry({fromItem:'i15',toCat:'Site operations',toName:'Stairs',dry:true});return {lines:r.lines,s0:sub('Structure and envelope'),s1:sub('Site operations'),lt:lt(it)};}""" % CUR)
        fmt = lambda x: '${:,.2f}'.format(x)
        want0 = 'Structure and envelope subtotal: %s → %s' % (fmt(r['s0']), fmt(r['s0'] - r['lt']))
        want1 = 'Site operations subtotal: %s → %s' % (fmt(r['s1']), fmt(r['s1'] + r['lt']))
        ck(want0 in r['lines'] and want1 in r['lines'], 'B19 subtotals in the preview match the table (line totals with Yes upgrades)', [r['lines'], want0, want1])
        ck(any('budget of $3,050.00' in x for x in r['lines']), 'B19 the moved amount includes the upgrade ($3,050.00)', r['lines'])
        pg.close()

    # ---------------- U5: Undo on the message ----------------
    def u5():
        pg = page()
        E(pg, "()=>{const v=%s;v.items.find(i=>i.id==='i15').ups=[{id:'u5a',name:'Oak treads',amt:700,yes:true,status:'Approved',by:'Buyer',note:''},{id:'u5b',name:'Glass rail',amt:300,yes:false,status:'Quoted',by:'Buyer',note:''}];}" % CUR)
        rr(pg)
        pg.click('[data-act="b-ups"][data-id="i15"]'); W(pg)
        pg.click('[data-act="b-uprm"][data-u="u5a"]'); W(pg)
        ck([u['id'] for u in item(pg, 'i15')['ups']] == ['u5b'], 'U5 setup: upgrade removed')
        btn = pg.query_selector('#toasts .toast button:text-is("Undo")')
        ck(btn is not None, 'U5 the message has an Undo button')
        if btn:
            bb = btn.bounding_box(); ck(bb and bb['height'] >= 44, 'U5 Undo button is at least 44 px tall', bb)
            btn.click(); W(pg)
        ck([u['id'] for u in (item(pg, 'i15').get('ups') or [])] == ['u5a', 'u5b'], 'U5 Undo brings back just that upgrade', item(pg, 'i15').get('ups'))
        # delete a line with no money, then Undo
        n0 = E(pg, CUR + ".items.length")
        pg.click('[data-act="b-delitem"][data-id="i08"]'); W(pg)
        if E(pg, "!document.querySelector('#cmodal').hidden"): pg.click('#cmok'); W(pg)
        ck(E(pg, CUR + ".items.length") == n0 - 1, 'U5 setup: line deleted')
        btn = pg.query_selector('#toasts .toast button:text-is("Undo")')
        if btn: btn.click(); W(pg)
        ck(btn is not None and E(pg, CUR + ".items.map(i=>i.id).indexOf('i08')") == 7, 'U5 Undo puts the deleted line back in its place')
        pg.close()

    # ---------------- U9: a line added / edited under a filter stays in view ----------------
    def u9():
        pg = page()
        pg.click('[data-act="b-flt"][data-f="over"]'); W(pg)
        ids0 = set(E(pg, CUR + ".items.map(i=>i.id)"))
        pg.click('[data-act="b-additem"][data-cat="Structure and envelope"]'); W(pg, 400)
        new = [x for x in E(pg, CUR + ".items.map(i=>i.id)") if x not in ids0]
        ck(len(new) == 1, 'U9 setup: line added')
        row = E(pg, "id=>{const r=document.querySelector('#v-budget tr.bitem[data-iid=\"'+id+'\"]');return r?r.textContent:null}", new[0] if new else '')
        ck(row is not None, 'U9 the added line is on screen under "Over budget"', row)
        ck(row is not None and 'Kept in view' in row, 'U9 it is marked as kept in view', row)
        # edit: a line that is over budget, give it a budget above its invoices -> stays while editing
        sel = '#v-budget input[data-b="item:i20:amt"]'
        pg.fill(sel, '60000'); pg.dispatch_event(sel, 'change'); W(pg, 500)
        ck(E(pg, "!!document.querySelector('#v-budget tr.bitem[data-iid=\"i20\"]')"), 'U9 an edited line no longer over budget stays in view')
        # a new filter starts clean
        pg.click('[data-act="b-flt"][data-f="owed"]'); W(pg); pg.click('[data-act="b-flt"][data-f="over"]'); W(pg)
        ck(not E(pg, "!!document.querySelector('#v-budget tr.bitem[data-iid=\"i20\"]')"), 'U9 after choosing a filter again, the filter applies as usual')
        pg.close()

    # ---------------- U12: Show upgrades off keeps the amount box ----------------
    def u12():
        pg = page()
        E(pg, "()=>{const v=%s;v.items.find(i=>i.id==='i15').ups=[{id:'u12',name:'Oak',amt:800,yes:true,status:'Approved',by:'Buyer',note:''}];}" % CUR)
        rr(pg)
        pg.click('#bups'); W(pg, 400)
        inp = E(pg, "(document.querySelector('#v-budget input[data-b=\"item:i15:amt\"]')||{}).value")
        ck(inp == '2,050', 'U12 the budget box is there with Show upgrades off', inp)
        cap = E(pg, "(()=>{const r=document.querySelector('#v-budget tr.bitem[data-iid=\"i15\"] td.c-amt');return r?r.textContent:''})()")
        ck('+$800 upgrades' in cap, 'U12 "+$800 upgrades" under the box', cap)
        sel = '#v-budget input[data-b="item:i15:amt"]'
        pg.fill(sel, '2100'); pg.dispatch_event(sel, 'change'); W(pg, 300)
        ck(item(pg, 'i15')['amt'] == 2100, 'U12 the box saves')
        pg.close()

    # ---------------- U13: unpriced lines show an empty box ----------------
    def u13():
        pg = page()
        tot0 = E(pg, "(document.querySelector('#v-budget tr.tot td.c-lt, #v-budget tr.tot td.c-amt')||{}).textContent")
        v = E(pg, "(document.querySelector('#v-budget input[data-b=\"item:i08:amt\"]')||{}).value")
        ck(v == '', 'U13 a line with no budget (saved as 0) shows an empty box', v)
        ck(E(pg, "(document.querySelector('#v-budget input[data-b=\"item:i08:amt\"]')||{}).placeholder") == 'No budget', 'U13 placeholder "No budget"')
        ck(E(pg, "(document.querySelector('#v-budget input[data-b=\"item:i15:amt\"]')||{}).value") == '2,050', 'U13 priced lines unchanged')
        sel = '#v-budget input[data-b="item:i08:amt"]'
        pg.fill(sel, '0'); pg.dispatch_event(sel, 'change'); W(pg, 400)
        ck(E(pg, "(document.querySelector('#v-budget input[data-b=\"item:i08:amt\"]')||{}).value") == '0', 'U13 a 0 typed on purpose shows 0')
        it = item(pg, 'i08'); ck(it['amt'] == 0, 'U13 amounts stay numbers (0)', it)
        tot1 = E(pg, "(document.querySelector('#v-budget tr.tot td.c-lt, #v-budget tr.tot td.c-amt')||{}).textContent")
        ck(tot0 == tot1, 'U13 totals unchanged', [tot0, tot1])
        b = pg.query_selector('[data-act="b-flt"][data-f="nob"]')
        ck(b is not None, 'U13 a "No budget yet" filter')
        if b:
            b.click(); W(pg, 300)
            ids = E(pg, "[...document.querySelectorAll('#v-budget tr.bitem[data-iid]')].map(r=>r.dataset.iid)")
            ck('i18' in ids and 'i54' in ids and 'i08' not in ids and 'i15' not in ids, 'U13 the filter shows unpriced lines only', ids)
        pg.close()

    # ---------------- layout: 375/390/768/1300, light + dark ----------------
    def lay():
        for w in (375, 390, 768, 1300):
            for dark in (False, True):
                pg = page(w=w, dark=dark)
                E(pg, """()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-demo'),v2=structuredClone(b.versions[0]);v2.id='v2-lay';v2.label='v2';
                  v2.items=v2.items.filter(i=>i.id!=='i14');v2.items.push({id:'lay-n',cat:'Soft costs',name:'New thing',amt:0,act:0,note:'',invs:[],pays:[]});b.versions.push(v2);}""")
                rr(pg); pg.click('[data-act="b-view"][data-v="v2-lay"]'); W(pg); pg.select_option('#bcmp', 'demo-v1'); W(pg, 400)
                hs = E(pg, "document.scrollingElement.scrollWidth-innerWidth")
                ck(hs <= 1, 'layout %d %s: no horizontal scroll (compare + removed row)' % (w, 'dark' if dark else 'light'), hs)
                cut = E(pg, "[...document.querySelectorAll('#v-budget tr.btgone td')].filter(td=>td.offsetParent&&td.scrollWidth>td.clientWidth+1).map(td=>td.className)")
                ck(cut == [], 'layout %d %s: removed row money not cut off' % (w, 'dark' if dark else 'light'), cut)
                el = pg.query_selector('#v-budget tr.btgone')
                if el:
                    el.scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SHOTS, 'gone_%d_%s.png' % (w, 'dark' if dark else 'light')))
                pg.close()

    for name, fn in [('B6', b6), ('B7', b7), ('B8', b8), ('B9', b9), ('B12', b12), ('B14', b14), ('B15', b15), ('B16', b16),
                     ('B19', b19), ('U5', u5), ('U9', u9), ('U12', u12), ('U13', u13), ('layout', lay)]:
        section(name, fn)
    ck(not errs, 'no page errors', errs[:5])
    br.close()
print('%d / %d' % (ok, ok + len(bad)))
sys.exit(1 if bad else 0)
