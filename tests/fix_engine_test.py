"""Bug log batch "engine" (P2 P3 P4 P5 P6 P7 P8 P9 P10): the profit calculator at the edges.
One section per bug id, plus REGRESSION: normal projects must give exactly the same numbers as before.
usage: python3 tests/fix_engine_test.py [app.html]
(run it against the unfixed app to see the checks fail: python3 tests/fix_engine_test.py /path/to/old/index.html)

REGRESSION runs the frozen engine from before this batch (tests/fixtures/engine_before.js) next to the app's engine on
every project in the app's store and on 75 invented normal projects (short + long case of each time range), and checks
every number is identical. Projects whose inputs hit one of the fixed edge cases are listed and skipped."""
import json, os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
from playwright.sync_api import sync_playwright
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
OLD_ENGINE = open(os.path.join(paths.HERE, 'fixtures', 'engine_before.js'), encoding='utf-8').read()
ok = 0; bad = []
def ck(c, n, d=''):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n, d)

# a made-up project with every field (the shape the app saves); tests change a few fields of a copy
TPL = {"name": "Engine test", "sell": 2400000, "lot": 700000, "build": 1000000, "close": 3, "lawyer": 4000, "buildGst": True,
       "sale": "both", "taxWait": True, "taxOv": None, "buildMonths": 10, "preBuild": 2,
       "sched": {"before": 4, "draws": [0.3333, 0.3333, 0.3334]}, "use": "ap",
       "lotLoan": {"ltv": 0.8, "rate": 0.04, "months": 18, "loans": []},
       "ap": {"lotMonths": 6, "ltv": 0.65, "fee": 0.03, "rate": 0.0702, "loans": []},
       "priv": {"ltv": 0.65, "fee": 0.04, "rate": 0.0902, "loans": [], "first": 200000, "ms": [0.3, 0.6, 1]},
       "cp": {"base": "lb", "ltv": 0.6, "rate": 0.1, "fee": 0.02, "mode": "pct", "draws": [{"at": 1, "v": 0.5}, {"at": 6, "v": 0.5}], "loans": []},
       "extras": [], "investors": [], "ohOv": None,
       "co": {"ohMode": "flat", "ohFlat": 40000, "salary": 65000, "raise": 0.035, "office": 12000, "misc": 7000, "projects": 1.5,
              "gstRate": 0.05, "taxRate": 0.0068, "lawyerUp": 0.5, "tier": 100000, "firstRate": 0.035, "restRate": 0.015, "hdFlat": 750}}

JS_LIB = r"""
window.__T=window.__T||{};
__T.old=new Function(OLD+';return calc;')();
// the range rule before this batch: low case = as typed, high case = the "to" values
__T.oldHi=p=>{const pk=(mx,mn)=>mx!==null&&mx!==undefined&&mx!==''&&!isNaN(mx)?+mx:mn;
  return {...p,preBuild:pk(p.preBuildMax,+p.preBuild||0),buildMonths:pk(p.buildMonthsMax,+p.buildMonths||0),close:pk(p.closeMax,+p.close||0)};};
__T.newLo=p=>__dbg.loP?__dbg.loP(p):p; __T.newHi=p=>__dbg.hiP?__dbg.hiP(p):__T.oldHi(p);
__T.co=p=>p.co||__co.store().company;
// why a project is not "normal" (it hits one of the edge cases this batch fixes)
__T.edge=(e)=>{const co=__T.co(e),why=[],n=v=>+v||0,pk=(mx,mn)=>mx!==null&&mx!==undefined&&mx!==''&&!isNaN(mx)?+mx:mn;
  const months=[e.close,e.buildMonths,e.preBuild,e.closeMax,e.buildMonthsMax,e.preBuildMax,e.lotLoan&&e.lotLoan.months,e.ap&&e.ap.lotMonths,e.sched&&e.sched.before,
    ...[e.lotLoan,e.ap,e.priv,e.cp].flatMap(x=>(x&&x.loans||[]).map(l=>l.months)),...((e.cp&&e.cp.draws)||[]).map(d=>d.at)];
  if(months.some(v=>+v<0))why.push('P2 negative months');
  if([['preBuild','preBuildMax'],['buildMonths','buildMonthsMax'],['close','closeMax']].some(([k,x])=>pk(e[x],n(e[k]))<n(e[k])))why.push('P7 range typed high-to-low');
  const H=__T.oldHi(e);
  for(const q of [e,H]){const bm=Math.max(0,n(q.buildMonths)),pre=Math.max(0,n(q.preBuild));if(Math.max(0,n(q.sched&&q.sched.before))>pre+bm)why.push(bm>0?'P3 draw loan starts before the lot is bought':'R27 build months 0 or blank, draw start past the lot held');}
  if(e.sell/(1+co.gstRate)<co.tier)why.push('P4 net price below the realtor tier');
  if(co.ohMode!=='flat'&&!(+co.projects>0))why.push('P10 projects per year 0 or less');
  for(const q of [e,H]){const r=__T.old(q,co);
    if(r.cpdraws.some(d=>d.late))why.push('P5 Cash + Private draw after the sale');
    if(r.drawTotal<0.9995)why.push('P6 draws under 100%');
    if(r.opts.some(o=>!(o.cash>0)||!(o.peak>0)))why.push('P8 cash needed 0 or less');}
  return [...new Set(why)];};
// every number of the old result must be the same in the new one (new keys are allowed)
__T.diff=(a,b,path,out)=>{if(a&&typeof a==='object'){for(const k in a)__T.diff(a[k],b==null?undefined:b[k],path+'.'+k,out);}
  else if(!(a===b||(typeof a==='number'&&typeof b==='number'&&isNaN(a)&&isNaN(b))))out.push(path+': '+a+' -> '+b);return out;};
__T.both=e=>{const co=__T.co(e);return {old:[__T.old(e,co),__T.old(__T.oldHi(e),co)],now:[__dbg.calc(__T.newLo(e),co),__dbg.calc(__T.newHi(e),co)]};};
"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w=1300, h=900, hash='#inputs', dark=False):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + APP + hash); pg.wait_for_timeout(900)
        if dark: pg.evaluate("document.documentElement.dataset.theme='dark'")
        pg.evaluate("OLD=>{window.OLD=OLD;}", OLD_ENGINE); pg.evaluate('()=>{' + JS_LIB.replace('OLD+', 'window.OLD+') + '}')
        return pg
    E = lambda pg, js, *a: pg.evaluate(js, *a)
    W = lambda pg, t=300: pg.wait_for_timeout(t)
    # calc of a made-up project: changes = dict merged into a copy of TPL (nested dicts merged one level)
    def proj(**ch):
        q = json.loads(json.dumps(TPL))
        for k, v in ch.items():
            if isinstance(v, dict) and isinstance(q.get(k), dict): q[k].update(v)
            else: q[k] = v
        return q
    def C(pg, q, path='lo'):  # the page's own engine on the low (or high) case, as refresh() does it
        return E(pg, "([q,w])=>{const e=w==='hi'?__T.newHi(q):__T.newLo(q);return JSON.parse(JSON.stringify(__dbg.calc(e,q.co)))}", [q, path])
    # put a made-up project into the open project and let the page redraw (types the lawyer fee again)
    def load(pg, q):
        E(pg, "q=>{const P=__dbg.P();Object.keys(P).forEach(k=>{if(!['id','name','budget'].includes(k))delete P[k];});Object.assign(P,JSON.parse(JSON.stringify(q)),{budget:{use:false,id:null,ver:'latest'}});}", q)
        E(pg, "()=>{const d=document.getElementById('codet');if(d)d.open=true;}")
        pg.locator('#usebox input[value="%s"]' % q['use']).dispatch_event('change'); W(pg)  # redraws the form (buildForm)
        E(pg, "()=>{const d=document.getElementById('codet');if(d)d.open=true;}")
        i = pg.locator('#form input[data-p="lawyer"]'); i.fill(str(q['lawyer'])); i.dispatch_event('input'); W(pg)
    def section(name, fn):
        print('--', name)
        try: fn()
        except Exception as e:
            traceback.print_exc(limit=2); ck(False, name + ': ran to the end', str(e)[:300])

    pg = page()

    # ---------------- REGRESSION: normal projects give exactly the same numbers as before ----------------
    def regression():
        st = E(pg, """()=>{const out=[];for(const p of __co.store().projects){const e=__dbg.effP(p),why=__T.edge(e);
            const b=__T.both(e),d=why.length?[]:__T.diff(b.old,b.now,'',[]);out.push({why,d:d.slice(0,5),n:d.length});}return out;}""")
        normal = [x for x in st if not x['why']]
        print('   store projects: %d, normal: %d, skipped (edge case): %s' % (len(st), len(normal), [x['why'] for x in st if x['why']]))
        ck(len(normal) >= 1, 'REGRESSION the store has normal projects to compare', st)
        ck(all(x['n'] == 0 for x in normal), 'REGRESSION every normal project in the store: identical numbers (low and high case)', [x['d'] for x in normal if x['n']])
        # invented normal projects: every financing option, both realtor choices, tax wait on/off, ranges, formula overhead, investors
        made = []
        sells = [900000, 1650000, 2600000, 3400000]; lots = [250000, 650000, 900000]; builds = [450000, 1100000]
        k = 0
        for use in ['lot', 'ap', 'priv', 'cp', 'cash']:
            for sale in ['hd', 'both']:
                for s_i, sell in enumerate(sells):
                    for rng in [0, 1]:
                        if (k % 7) == 6 and rng: k += 1; continue
                        k += 1
                        lot = lots[k % 3]; build = builds[k % 2]
                        q = proj(use=use, sale=sale, sell=sell, lot=lot, build=build, close=[0, 2, 3, 5][k % 4], buildMonths=[8, 10, 14][k % 3],
                                 preBuild=[0, 2, 4][k % 3], taxWait=bool(k % 2), buildGst=(k % 5) != 0,
                                 sched={'before': [2, 4, 6][k % 3], 'draws': [[0.3333, 0.3333, 0.3334], [0.5, 0.5], [0.25, 0.25, 0.25, 0.25]][k % 3]},
                                 lotLoan={'months': [12, 18, 24][k % 3]},
                                 priv={'ltv': [0.6, 0.65, 0.75][k % 3], 'first': [0, 200000][k % 2]},
                                 cp={'mode': 'pct' if k % 2 else 'amt', 'draws': [{'at': 1, 'v': 0.5 if k % 2 else 200000}, {'at': 5, 'v': 0.5 if k % 2 else 250000}]},
                                 investors=[{'name': 'Investor A', 'amount': 100000}] if k % 3 == 0 else [],
                                 extras=[{'label': 'Landscaping', 'amount': 25000, 'up': 1}] if k % 4 == 0 else [],
                                 ap={'loans': [{'label': 'Short loan', 'amount': 50000, 'rate': 0.1, 'months': 6, 'fee': 0.01}]} if k % 5 == 0 else {})
                        if k % 6 == 0: q['co'] = dict(q['co'], ohMode='calc', projects=[1.5, 2, 3][k % 3])
                        if rng: q.update(preBuildMax=q['preBuild'] + 2, buildMonthsMax=q['buildMonths'] + 3, closeMax=q['close'] + 1)
                        made.append(q)
        res = E(pg, """ms=>ms.map(e=>{const why=__T.edge(e),b=__T.both(e),d=__T.diff(b.old,b.now,'',[]);return {why,n:d.length,d:d.slice(0,4),name:e.use+'/'+e.sale+'/'+e.sell};})""", made)
        hit = [x for x in res if x['why']]
        print('   invented projects: %d, normal: %d' % (len(res), len(res) - len(hit)))
        ck(len(res) >= 60 and not hit, 'REGRESSION %d invented projects are all normal inputs' % len(res), [(x['name'], x['why']) for x in hit][:5])
        ck(all(x['n'] == 0 for x in res if not x['why']), 'REGRESSION every invented normal project: identical numbers (low and high case)',
           [(x['name'], x['d']) for x in res if x['n'] and not x['why']][:5])
    section('REGRESSION', regression)

    # ---------------- P2: a month below 0 counts as 0 ----------------
    def p2():
        a = C(pg, proj(use='lot', lotLoan={'months': -12}))
        ck(abs(a['sel']['lotInt']) < 1e-9, 'P2 Months until paid off -12 (A Lender): lot interest is $0', a['sel']['lotInt'])
        b0 = C(pg, proj(close=0, taxWait=True)); b = C(pg, proj(close=-6, taxWait=True))
        ck(abs(b['tax'] - b0['tax']) < 1e-9 and b['tax'] >= 0, 'P2 Months to close -6 with property tax on: tax same as 0 months, not lower', (b['tax'], b0['tax']))
        c = C(pg, proj(use='priv', preBuild=-5))
        ck(all(d['at'] >= 0 for d in c['pdraws']), 'P2 Lot held -5 (Private): no draw at a negative month', [d['at'] for d in c['pdraws']])
        c0 = C(pg, proj(use='priv', preBuild=0))
        ck(abs(c['D'] - c0['D']) < 1e-9 and abs(c['sel']['profit'] - c0['sel']['profit']) < 1e-6, 'P2 Lot held -5 gives the same project length and profit as 0', (c['D'], c0['D']))
        d = C(pg, proj(use='ap', ap={'loans': [{'label': 'x', 'amount': 100000, 'rate': 0.1, 'months': -6, 'fee': 0}]}))
        ck(abs(d['sel']['other']) < 1e-9, 'P2 short loan with -6 months: no negative interest', d['sel']['other'])
        # on the page: the Lot mortgage interest line
        load(pg, proj(use='lot', lotLoan={'months': -12}))
        t = pg.inner_text('#live')
        ck('Lot mortgage interest' in t and '− $0' in t.split('Lot mortgage interest')[1][:40], 'P2 page: Lot mortgage interest shows −$0', t.split('Lot mortgage interest')[1][:40] if 'Lot mortgage interest' in t else t[:200])
    section('P2', p2)

    # ---------------- P3: the draw loan can't start before the lot is bought ----------------
    def p3():
        q = proj(use='ap', preBuild=2, buildMonths=12, close=3, sched={'before': 30, 'draws': [0.3333, 0.3333, 0.3334]})
        a = C(pg, q); ok17 = C(pg, proj(use='ap', preBuild=2, buildMonths=12, close=3, sched={'before': 14, 'draws': [0.3333, 0.3333, 0.3334]}))
        ck(max(d['out'] for d in a['draws']) <= a['D'] + 1e-9, 'P3 no draw pays interest longer than the project (%s mo)' % a['D'], [d['out'] for d in a['draws']])
        ck(abs(a['sel']['profit'] - ok17['sel']['profit']) < 1e-6, 'P3 start 30 months before finish = start at lot purchase (14 months)', (a['sel']['profit'], ok17['sel']['profit']))
        load(pg, q)
        w = pg.inner_text('#schedwarn') if pg.query_selector('#schedwarn') else ''
        ck('before the lot is bought' in w and '14 mo' in w, 'P3 page: warning under the schedule says it is counted as 14 mo', w)
        load(pg, proj(use='ap', preBuild=2, buildMonths=12, close=3))
        ck((pg.inner_text('#schedwarn') if pg.query_selector('#schedwarn') else '') == '', 'P3 page: no warning for a normal start')
    section('P3', p3)

    # ---------------- P4: first realtor rate only on the part up to the tier ----------------
    def p4():
        a = C(pg, proj(sell=50000 * 1.05))
        ck(abs(a['side'] - 1750) < 0.01, 'P4 $50,000 net price, $100,000 tier at 3.5%%: $1,750 a side (was $3,500)', a['side'])
        b = C(pg, proj(sell=0, sale='both'))
        ck(abs(b['realtorBoth']) < 0.01, 'P4 no sell price: realtor (both sides) is $0 (was $7,350)', b['realtorBoth'])
        c = C(pg, proj(sell=2400000))
        ck(abs(c['side'] - (100000 * 0.035 + (2400000 / 1.05 - 100000) * 0.015)) < 1e-6, 'P4 above the tier: unchanged formula', c['side'])
    section('P4', p4)

    # ---------------- P5: a Cash + Private draw after the sale closes is left out of the cash figures ----------------
    def p5():
        late = C(pg, proj(use='cp', cp={'mode': 'pct', 'draws': [{'at': 1, 'v': 0.5}, {'at': 99, 'v': 0.5}]}))
        none = C(pg, proj(use='cp', cp={'mode': 'pct', 'draws': [{'at': 1, 'v': 0.5}]}))
        ck(abs(late['sel']['cash'] - none['sel']['cash']) < 1e-6, 'P5 a draw after the sale does not lower Cash needed', (late['sel']['cash'], none['sel']['cash']))
        ck(late['sel']['roi'] is not None and none['sel']['roi'] is not None and abs(late['sel']['roi'] - none['sel']['roi']) < 1e-9, 'P5 ...and does not raise ROI', (late['sel']['roi'], none['sel']['roi']))
        load(pg, proj(use='cp', cp={'mode': 'pct', 'draws': [{'at': 1, 'v': 0.5}, {'at': 99, 'v': 0.5}]}))
        w = pg.inner_text('#cpwarn') if pg.query_selector('#cpwarn') else ''
        ck('left out' in w, 'P5 page: the warning says the late draw is left out', w)
    section('P5', p5)

    # ---------------- P6: A Lender + Private with draws under 100% ----------------
    def p6():
        a = C(pg, proj(use='ap', sched={'before': 4, 'draws': [0.3, 0.3]}))
        o = a['sel']
        ck(abs(o['cash'] - (a['base'] - 0.6 * o['loan'] + o['fin'])) < 1e-6, 'P6 draws add up to 60%: Cash needed counts 60% of the loan', (o['cash'], a['base'] - 0.6 * o['loan'] + o['fin']))
        load(pg, proj(use='ap', sched={'before': 4, 'draws': [0.3, 0.3]}))
        w = pg.inner_text('#drawwarn') if pg.query_selector('#drawwarn') else ''
        ck('Cash needed counts only' in w, 'P6 page: the draws warning says Cash needed counts only what is drawn', w)
    section('P6', p6)

    # ---------------- P7: ranges typed high-to-low ----------------
    def p7():
        q = proj(use='priv', preBuild=2, preBuildMax=4, buildMonths=12, buildMonthsMax=None, close=6, closeMax=3)
        lo, hi = C(pg, q, 'lo'), C(pg, q, 'hi')
        ck(abs(lo['D'] - 17) < 1e-9 and abs(hi['D'] - 22) < 1e-9, 'P7 Lot held 2 to 4, Months to close 6 to 3: 17 to 22 months', (lo['D'], hi['D']))
        load(pg, q)
        t = pg.inner_text('#c-len') if pg.query_selector('#c-len') else ''
        ck(t.replace(' ', ' ') == '17 mo – 22 mo', 'P7 page: project length shows 17 mo – 22 mo', t)
        same = proj(use='priv', preBuild=2, preBuildMax=4, buildMonths=12, close=3, closeMax=6)
        ck(abs(C(pg, same, 'lo')['sel']['profit'] - lo['sel']['profit']) < 1e-6 and abs(C(pg, same, 'hi')['sel']['profit'] - hi['sel']['profit']) < 1e-6,
           'P7 6 to 3 gives the same numbers as 3 to 6')
    section('P7', p7)

    # ---------------- P8: ROI n/a when cash needed is 0 or less ----------------
    def p8():
        a = C(pg, proj(use='priv', priv={'ltv': 1.25}))
        ck(a['sel']['cash'] <= 0 and a['sel']['roi'] is None and a['sel']['annRoi'] is None, 'P8 125% private: ROI and annualized ROI are n/a (null), not 0', (a['sel']['cash'], a['sel']['roi']))
        load(pg, proj(use='priv', priv={'ltv': 1.25}))
        opt = E(pg, "()=>[...document.querySelectorAll('#usebox .opt')].map(x=>x.innerText)")
        pv = [x for x in opt if 'Private' in x and 'Cash' not in x and 'Lender' not in x]
        ck(pv and 'ROI n/a' in pv[0], 'P8 page: Private shows "ROI n/a" in the options', pv)
        ck('ROI on cash' in pg.inner_text('#live') and 'n/a' in pg.inner_text('#live').split('ROI on cash')[1][:20], 'P8 page: summary ROI on cash shows n/a')
        b = E(pg, "()=>document.getElementById('v-builder').innerText")
        ck('0.00%' not in b.split('ROI on cash needed')[1].split('\n')[0] if 'ROI on cash needed' in b else False, 'P8 page: comparison table has no 0.00% ROI for Private', b.split('ROI on cash needed')[1].split('\n')[0] if 'ROI on cash needed' in b else b[:100])
    section('P8', p8)

    # ---------------- P9: red loss styling checks both ends of a range ----------------
    def p9():
        # find a sell price where the short case makes money and the long case loses some
        q = proj(use='priv', close=0, closeMax=36, sale='both', investors=[])
        s = E(pg, """q=>{const f=S=>{const e={...q,sell:S};return [__dbg.calc(__T.newLo(e),q.co).sel.profit,__dbg.calc(__T.newHi(e),q.co).sel.profit];};
            let a=1e5,b=1e7;for(let i=0;i<80;i++){const c=(a+b)/2,[l,h]=f(c);if(h<0&&l>0)return c;if(h>=0)b=c;else a=c;}return null;}""", q)
        ck(s is not None, 'P9 found a project whose profit range crosses $0')
        q['sell'] = s; lo, hi = C(pg, q, 'lo'), C(pg, q, 'hi')
        print('   profit %s to %s' % (round(hi['sel']['profit']), round(lo['sel']['profit'])))
        load(pg, q)
        r = E(pg, """()=>{const v=document.getElementById('v-builder');const bar=[...v.querySelectorAll('.bars .bar')].find(b=>b.querySelector('span').textContent==='Private');
            const tr=[...v.querySelectorAll('tbody tr')].find(t=>t.cells[0]&&t.cells[0].textContent==='Profit');const hd=[...tr.closest('table').querySelectorAll('thead th')].map(t=>t.textContent);
            const st=[...v.querySelectorAll('tbody tr')].find(t=>t.cells[0]&&t.cells[0].textContent==='EliteCraft (company)');
            return {bar:bar&&bar.querySelector('b').className,barT:bar&&bar.querySelector('b').textContent,cmp:tr.cells[hd.indexOf('Private')].className,set:st&&st.cells[2].className,setT:st&&st.cells[2].textContent};}""")
        ck('–' in (r['barT'] or ''), 'P9 the Private bar shows a range', r)
        ck('neg' in (r['bar'] or ''), 'P9 bars: the loss-or-profit range is red', r)
        ck('neg' in r['cmp'], 'P9 comparison table: Profit cell is red', r)
        ck('neg' in (r['set'] or ''), 'P9 settlement table: company earnings cell is red', r)
    section('P9', p9)

    # ---------------- P10: projects per year 0 / blank / negative ----------------
    def p10():
        for n, lab in [(0, '0'), (None, 'blank'), (-2, '-2')]:
            a = C(pg, proj(co=dict(TPL['co'], ohMode='calc', projects=n)))
            ck(abs(a['overhead'] - 40000) < 1e-9, 'P10 formula overhead with projects per year %s keeps the flat $40,000' % lab, a['overhead'])
        b = C(pg, proj(co=dict(TPL['co'], ohMode='calc', projects=2)))
        ck(abs(b['overhead'] - (65000 * 1.035 + 12000 + 7000) / 2) < 1e-6, 'P10 projects per year 2: formula unchanged', b['overhead'])
        load(pg, proj(co=dict(TPL['co'], ohMode='calc', projects=0)))
        w = pg.inner_text('#ohwarn') if pg.query_selector('#ohwarn') else ''
        ck('more than 0' in w and '$40,000' in w, 'P10 page: warning says the flat charge is used', w)
        load(pg, proj(co=dict(TPL['co'], ohMode='calc', projects=2)))
        ck((pg.inner_text('#ohwarn') if pg.query_selector('#ohwarn') else '') == '', 'P10 page: no warning with 2 projects a year')
    section('P10', p10)

    # ---------------- layout: the new warnings at phone/tablet/desktop, light + dark ----------------
    def layout():
        q = proj(use='ap', preBuild=2, buildMonths=12, close=3, sched={'before': 30, 'draws': [0.3, 0.3]}, co=dict(TPL['co'], ohMode='calc', projects=0))
        for w in [375, 390, 768, 1300]:
            for dark in [False, True]:
                g = page(w=w, dark=dark); load(g, q)
                r = E(g, """()=>({sx:document.documentElement.scrollWidth-innerWidth,w:['#schedwarn','#ohwarn','#drawwarn'].map(s=>{const e=document.querySelector(s+' .warn');return e?e.scrollWidth<=e.clientWidth+1:false;})})""")
                ck(r['sx'] <= 0 and all(r['w']), 'layout %d %s: warnings shown, no horizontal scroll' % (w, 'dark' if dark else 'light'), r)
                if w == 375 and dark: g.locator('#schedwarn').scroll_into_view_if_needed(); g.screenshot(path=os.path.join(paths.OUT, 'fix_engine_375_dark.png'))
                g.close()
    section('layout', layout)

    ck(not errs, 'no page errors', errs[:3])
    br.close()
print('%d / %d' % (ok, ok + len(bad)))
