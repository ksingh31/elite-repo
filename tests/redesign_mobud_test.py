"""redesign batch "mobud": the Job budget on phones (approved mockups "Main" and "Lines", Dec 14).
M1 card figures wrap inside their card, M2 no sideways scroll (and no iPhone zoom on tap), M3 4 summary tiles,
M4 compact category cards, M5 category chips (screen only), M6 opened category (summary + two-row lines that open the
full line), M7 tablet / desktop keep their layout. Every budget action is clicked at 390 wide.
Made-up names; magnitudes like the owner's job (7 categories, up to 14 lines, amounts to $355,153.30, one line overpaid
by $1,423.80, a category owing $27,078.14).
usage: python3 tests/redesign_mobud_test.py [app.html]   (default: app/artifact/index.html)"""
import os, sys, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
INIT = paths.INIT
SHOTS = os.path.join(paths.OUT, 'scratch', 'redesign_mobud'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n)

CUR = "window.__gt.cur()"
M0 = "x=>'$'+Math.round(x).toLocaleString('en-US')"
M2 = "x=>'$'+(Math.round(x*100)/100).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})"
# made-up job with the owner's magnitudes. Mechanical and electrical: owed $27,078.14 on three lines, Lighting
# overpaid $1,423.80 (the B8 / M1 text "$27,078.14 owed · $1,423.80 overpaid"); Interior finishes invoiced $355,153.30;
# one line with a 7-digit budget; long names.
SEED = """(()=>{const v=__gt.cur(),by=n=>v.items.find(i=>i.name===n);
  const pay=(i,a)=>{i.pays=[{id:'mbp-'+i.id,date:'2026-02-02',method:'Cheque',amt:a,ref:'',inv:''}];};
  const set=(n,amt,act,pd)=>{const i=by(n);if(!i)return;i.amt=amt;i.act=act;pay(i,pd);};
  set('Plumbing material',25000,25756.08,25756.08);set('Plumber',32000,37750.13,27723.99);set('Electrician',40000,42738.48,29916.93);
  set('HVAC + AC',33000,32056.50,27826.05);set('Lighting',19500,23440.45,24864.25);set('Fireplace',5000,6588.75,6588.75);
  const inf=v.items.filter(i=>i.cat==='Interior finishes'),s=inf.slice(1).reduce((t,i)=>t+(+i.act||0),0);inf[0].act=Math.round((355153.30-s)*100)/100;
  const big=v.items.find(i=>i.cat==='Structure and envelope');big.amt=1050389.25;big.act=1080073.11;pay(big,1050000);
  const lng=v.items.find(i=>i.cat==='Soft costs');lng.name='Supplementary engineering review for the walkout basement retaining wall and drainage';
  const oc='Exterior and garage',nc='Exterior, garage, driveway paving, fencing and landscaping allowance';v.cats=v.cats.map(c=>c===oc?nc:c);v.items.forEach(i=>{if(i.cat===oc)i.cat=nc;});
  renderBudget();__gt.apply();return v.items.length;})()"""
# every element inside a card / box / cell stays inside it, and nothing passes the right edge of the screen
BOUNDS = """(()=>{const vw=innerWidth,out=[];const nm=e=>e.tagName+'.'+(typeof e.className==='string'?e.className.split(' ')[0]:'')+' '+(e.textContent||'').trim().slice(0,28);
  document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect();if(!r.width||!e.getClientRects().length)return;if(e.closest('.gt-sr'))return;
    if(r.right>vw+0.5)out.push('screen: '+nm(e)+' '+Math.round(r.right));
    const c=e.parentElement&&e.parentElement.closest('#v-budget .mb-tile,#v-budget .mb-cc,#v-budget .mb-lb,#v-budget .gt-box,#v-budget td,#v-budget th,#v-budget tr,#v-budget .card,#v-budget .tile');
    if(c){const q=c.getBoundingClientRect();if(q.width&&r.right>q.right+0.5&&getComputedStyle(c).overflow==='visible')out.push('box: '+nm(e)+' '+Math.round(r.right)+'>'+Math.round(q.right)+' in '+nm(c));}});
  return {sw:document.documentElement.scrollWidth,vw,bad:[...new Set(out)].slice(0,8)};})()"""
SMALLIN = """[...document.querySelectorAll('body input,body select,body textarea')].filter(e=>e.getClientRects().length&&!['checkbox','radio','file','range','color'].includes(e.type)&&parseFloat(getComputedStyle(e).fontSize)<15.5).map(e=>(e.id||e.dataset.b||e.className)+':'+getComputedStyle(e).fontSize)"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, dark=False, h=900, seed=True):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + APP + '#budget'); pg.wait_for_timeout(900)
        if seed: pg.evaluate(SEED); pg.wait_for_timeout(250)
        return pg
    E = lambda pg, js: pg.evaluate(js)
    W = lambda pg, t=300: pg.wait_for_timeout(t)
    def catall(pg, want):  # want 'Open' or 'Close'
        b = pg.locator('[data-act=b-catall]')
        if b.count() and want in b.first.inner_text(): b.first.click(); W(pg)
    def cat_tr(cat): return f'#gt-t tr.cat:has(.catbtn[data-cat="{cat}"])'
    def open_cat(pg, cat):
        if E(pg, f"(document.querySelector('{cat_tr(cat)} .catbtn')||{{}}).getAttribute?.('aria-expanded')") != 'true':
            pg.locator(f'{cat_tr(cat)} .catbtn').click(); W(pg)
    ME = 'Mechanical and electrical'
    def open_line(pg, iid):  # open a phone line unless it is open already
        b = pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] .mb-lb')
        if b.count() and b.get_attribute('aria-expanded') != 'true': b.click(); W(pg)
    def confirm_del(pg):  # typed "delete" for big things, a plain OK for small ones (U6)
        if pg.locator('#cmodal').is_visible():
            if pg.locator('#cmtype').is_visible(): pg.fill('#cmtype', 'delete')
            pg.click('#cmok'); W(pg, 400)

    # ---------- M1 + M2: figures inside their cards, no sideways scroll ----------
    for w in (320, 375, 390, 430):
        for dark in (False, True):
            if w == 320 and dark: continue
            tag = f'[{w}{" dark" if dark else ""}]'; pg = page(w, dark)
            states = []
            catall(pg, 'Close'); states.append(('closed', E(pg, BOUNDS)))
            catall(pg, 'Open'); states.append(('open', E(pg, BOUNDS)))
            E(pg, "document.querySelectorAll('#gt-t .mb-lb[aria-expanded=false]').forEach(b=>b.click())"); W(pg)
            states.append(('lines opened', E(pg, BOUNDS)))
            u = pg.locator('#gt-t [data-act=b-ups]')
            if u.count(): u.nth(3).scroll_into_view_if_needed(); u.nth(3).click(); W(pg); states.append(('upgrades panel', E(pg, BOUNDS)))
            nb = pg.locator('#gt-t [data-act=gt-note]')
            if nb.count(): nb.nth(1).scroll_into_view_if_needed(); nb.nth(1).click(); W(pg); states.append(('note typing', E(pg, BOUNDS)))
            small = E(pg, SMALLIN); pg.keyboard.press('Escape'); W(pg, 150)
            if pg.locator('#bs-q').count():
                pg.fill('#bs-q', 'plumb'); W(pg, 500); states.append(('search', E(pg, BOUNDS))); pg.fill('#bs-q', ''); W(pg, 300)
            for f in ('over', 'owed'):
                c = pg.locator(f'#v-budget [data-act=mb-flt][data-k={f}]')
                if c.count(): c.click(); W(pg, 200); states.append(('chip ' + f, E(pg, BOUNDS)))
            if pg.locator('#v-budget [data-act=mb-flt][data-k=""]').count(): pg.locator('#v-budget [data-act=mb-flt][data-k=""]').click(); W(pg, 200)
            # the B8 text on the owner's job: "$27,078.14 owed · $1,423.80 overpaid" stays in its box (compare cards too)
            m1 = [(s, r['bad']) for s, r in states if any(x.startswith('box:') for x in r['bad'])]
            ck(not m1, f'M1 {tag} every figure stays inside its card / box in every state {m1[:2]}')
            m2 = [(s, r) for s, r in states if r['sw'] > r['vw'] or any(x.startswith('screen:') for x in r['bad'])]
            ck(not m2, f'M2 {tag} no sideways scroll, nothing past the screen edge (closed, open, lines open, upgrades, note, search, chips) {m2[:1]}')
            ck(not small, f'M2 {tag} no text box under 16 px (iPhone zooms the page in on tap and it then scrolls sideways) {small}')
            if w in (375, 390) and not dark:
                ck(E(pg, "getComputedStyle(document.documentElement).webkitTextSizeAdjust||getComputedStyle(document.documentElement).textSizeAdjust") in ('100%',), f'M2 {tag} no text inflation in landscape (text-size-adjust 100%)')
            if w == 390: pg.screenshot(path=os.path.join(SHOTS, f'm12-{w}{"-dark" if dark else ""}.png'), full_page=True)
            pg.close()
    # Compare at 390 (phones keep the older cards there): the category Paid cell holds the B8 text inside its box
    pg = page(390)
    pg.click('[data-act="b-newver"]'); W(pg, 250); pg.click('[data-act="b-vcreate"]'); W(pg, 500)
    opts = E(pg, "[...document.querySelectorAll('#bcmp option')].map(o=>o.value).filter(Boolean)")
    if opts: pg.select_option('#bcmp', opts[0]); W(pg, 500)
    catall(pg, 'Open')
    txt = E(pg, f"(document.querySelector('{cat_tr(ME)} td.c-paid')||{{}}).textContent||''")
    r = E(pg, BOUNDS)
    ck(bool(opts) and '$27,078.14 owed' in txt and '$1,423.80 overpaid' in txt, f'M1 [390 compare] category shows "$27,078.14 owed · $1,423.80 overpaid" {txt!r}')
    ck(not r['bad'] and r['sw'] <= r['vw'], f'M1 [390 compare] owed / overpaid wrap inside the category Paid box, no sideways scroll {r["bad"][:3]}')
    pg.close()

    # ---------- M3, M4, M5, M6 at phone widths ----------
    for w in (375, 390, 430):
        for dark in (False, True):
            tag = f'[{w}{" dark" if dark else ""}]'; pg = page(w, dark); catall(pg, 'Close')
            on = E(pg, "!!document.querySelector('#gt-t.mb')")
            ck(on, f'M4 {tag} phone layout on (table class mb)')
            # M3 tiles: same totals as the page tiles
            T = E(pg, "(()=>{const f=" + M0 + ",v=" + CUR + ",P=i=>(i.pays||[]).reduce((t,p)=>t+(+p.amt||0),0);let o=0;v.items.forEach(i=>{const d=(+i.act||0)-P(i);if(d>0.005)o+=d;});"
                  "const T=__gt.vTotal(v),A=v.items.reduce((t,i)=>t+(+i.act||0),0),d=A-T;"
                  "const tiles=[...document.querySelectorAll('#v-budget .mb-tile')].map(e=>({l:e.querySelector('.mb-tl').textContent,v:e.querySelector('.mb-tv').textContent,s:(e.querySelector('.mb-ts')||{}).textContent||'',r:e.getBoundingClientRect()}));"
                  "const pt=l=>{const t=[...document.querySelectorAll('#v-budget .tiles .tile')].find(x=>x.querySelector('.lbl').textContent.trim().startsWith(l));return t?t.querySelector('.v').textContent.trim():null};"
                  "return {tiles,exp:[f(T),f(A),f(v.items.reduce((t,i)=>t+P(i),0)),f(o)],page:[pt('Budget total'),pt('Invoiced so far'),pt('Paid so far'),pt('Still owed')],"
                  "sub:f(Math.abs(d))+(d>0?' over':' under')+' ('+(Math.abs(d)/T*100).toFixed(1)+'%)'}})()")
            tl = T['tiles']
            ck(len(tl) == 4 and [t['l'].split(' (')[0] for t in tl] == ['Budget', 'Invoiced', 'Paid', 'Still owed'], f'M3 {tag} 4 tiles: Budget, Invoiced, Paid, Still owed {[t["l"] for t in tl]}')
            ck([t['v'] for t in tl] == T['exp'] == T['page'], f'M3 {tag} tiles show the existing totals {[t["v"] for t in tl]} page {T["page"]}')
            ck(len(tl) == 4 and tl[1]['s'] == T['sub'], f'M3 {tag} Invoiced tile says how much over / under and % ({tl[1]["s"] if len(tl) > 1 else None!r} vs {T["sub"]!r})')
            ck(len(tl) == 4 and abs(tl[0]['r']['top'] - tl[1]['r']['top']) < 1 and abs(tl[2]['r']['top'] - tl[3]['r']['top']) < 1 and tl[2]['r']['top'] > tl[0]['r']['bottom'] - 1
               and abs(tl[0]['r']['left'] - tl[2]['r']['left']) < 1, f'M3 {tag} tiles in 2 x 2')
            ck(E(pg, "(()=>{const t=document.querySelector('#v-budget .mb-top'),g=document.getElementById('gt-t');return !!t&&!!(t.compareDocumentPosition(g)&Node.DOCUMENT_POSITION_FOLLOWING)&&t.parentElement===g.closest('.card')})()"), f'M3 {tag} tiles at the top of the budget list (Items)')
            # M4 category cards
            C = E(pg, "(()=>{const f=" + M0 + ",v=" + CUR + ",P=i=>(i.pays||[]).reduce((t,p)=>t+(+p.amt||0),0);return [...document.querySelectorAll('#gt-t tr.cat')].map(tr=>{const b=tr.querySelector('.catbtn'),c=b.dataset.cat,its=v.items.filter(i=>i.cat===c);"
                  "const L=its.reduce((t,i)=>t+__gt.lineTot(i),0),A=its.reduce((t,i)=>t+(+i.act||0),0),Pd=its.reduce((t,i)=>t+P(i),0);let o=0,a=0;its.forEach(i=>{const d=(+i.act||0)-P(i);if(d>0.005)o+=d;else if(d<-0.005)a-=d;});"
                  "const d=A-L,pill=A<0.005?'Not invoiced yet':d>0.5?'Over '+f(d):d<-0.5?'Under '+f(-d):'On budget';const cc=b.querySelector('.mb-cc'),r=tr.getBoundingClientRect();"
                  "return {c,n:its.length,cc:!!cc&&cc.getBoundingClientRect().height>0,head:cc?cc.querySelector('.mb-nm').textContent:'',pill:cc?(cc.querySelector('.mb-pill')||{}).textContent:'',exp:pill,"
                  "bar:cc?cc.querySelectorAll('.mb-bar>span').length:0,fs:cc?(cc.querySelector('.mb-fs')||{}).textContent||'':'',want:['Budget '+f(L),'Invoiced '+f(A),'Paid '+f(Pd),o>0.5?'Owed '+f(o):'Paid in full'].concat(a>0.5?['overpaid '+f(a)]:[]),"
                  "h:r.height,tap:b.getBoundingClientRect().height,cells:[...tr.children].filter(td=>!td.classList.contains('c-name')&&td.getBoundingClientRect().height>0).length}})})()")
            ck(len(C) == 7 and all(x['cc'] and x['cells'] == 0 for x in C), f'M4 {tag} each of the 7 categories is one compact card {[(x["c"], x["cc"], x["cells"]) for x in C if not (x["cc"] and x["cells"] == 0)][:2]}')
            ck(all(x['c'] in x['head'] and f"{x['n']} item" in x['head'] for x in C), f'M4 {tag} card shows the name and item count')
            ck(all(x['pill'] == x['exp'] for x in C), f'M4 {tag} Over / Under / On budget pill {[(x["pill"], x["exp"]) for x in C if x["pill"] != x["exp"]][:2]}')
            ck(all(x['bar'] >= 2 for x in C), f'M4 {tag} one bar per category (paid, owed, over)')
            ck(all(all(s in x['fs'] for s in x['want']) for x in C), f'M4 {tag} one line "Budget · Invoiced · Paid · Owed (· overpaid)" or "Paid in full" {[(x["fs"], x["want"]) for x in C if not all(s in x["fs"] for s in x["want"])][:1]}')
            me = next((x for x in C if x['c'] == ME), {})
            ck('Owed $27,078' in me.get('fs', '') and 'overpaid $1,424' in me.get('fs', ''), f'M4 {tag} {ME}: "Owed $27,078 · overpaid $1,424" {me.get("fs")!r}')
            ck(all(x['tap'] >= 44 for x in C) and max(x['h'] for x in C) < 200, f'M4 {tag} cards are compact and easy to tap {[round(x["h"]) for x in C]}')
            ck(E(pg, "document.querySelectorAll('#v-budget .mb-leg').length===1&&document.querySelector('#v-budget .mb-leg').getBoundingClientRect().height>0&&document.querySelector('#v-budget .mb-leg').innerText.replace(/\\s+/g,' ').trim()==='Paid Owed Budget left Over'"), f'M4 {tag} small legend once above the list')
            # M5 chips
            ch = E(pg, "[...document.querySelectorAll('#v-budget [data-act=mb-flt]')].map(b=>({k:b.dataset.k,t:b.textContent.replace(/\\s+/g,' ').trim(),p:b.getAttribute('aria-pressed'),h:b.getBoundingClientRect().height}))")
            nO = sum(1 for x in C if x['exp'].startswith('Over')); nW = sum(1 for x in C if 'Owed $' in x['fs'])
            ck([x['t'] for x in ch] == ['All 7', f'Over budget {nO}', f'Still owed {nW}'] and ch[0]['p'] == 'true' and all(x['h'] >= 44 for x in ch), f'M5 {tag} chips All / Over budget / Still owed with counts, All first {ch}')
            st0 = E(pg, 'JSON.stringify(window.__co.store())'); d0 = E(pg, 'window.__co.isDirty()')
            vis = lambda: E(pg, "[...document.querySelectorAll('#gt-t tr.cat')].filter(r=>r.getBoundingClientRect().height>0).length")
            pg.locator('#v-budget [data-act=mb-flt][data-k=over]').click(); W(pg, 200); a1 = vis()
            pg.locator('#v-budget [data-act=mb-flt][data-k=owed]').click(); W(pg, 200); a2 = vis()
            pg.locator('#v-budget [data-act=mb-flt][data-k=""]').click(); W(pg, 200); a3 = vis()
            ck((a1, a2, a3) == (nO, nW, 7), f'M5 {tag} chips filter the categories on screen ({a1},{a2},{a3}) want ({nO},{nW},7)')
            ck(E(pg, 'JSON.stringify(window.__co.store())') == st0 and E(pg, 'window.__co.isDirty()') == d0, f'M5 {tag} chips change no data and nothing to save')
            # M6 opened category (the rows slide in, the chevron turns: snappy, short)
            open_cat(pg, ME)
            an = E(pg, "(()=>{const r=[...document.querySelectorAll('#gt-t tr.mb-in')].filter(x=>x.dataset.mbc===\"" + ME + "\");const a=r.filter(x=>x.classList.contains('mb-anim'));"
                   "const d=a.length?getComputedStyle(a[0]).animationDuration:'';return {n:r.length,a:a.length,d,chev:document.querySelector('" + cat_tr(ME) + "').classList.contains('mb-animo')}})()")
            ck(an['n'] > 0 and an['a'] == an['n'] and an['chev'] and an['d'] and float(an['d'].rstrip('s')) <= 0.25, f'M6 {tag} opening is a short slide-in with the chevron turning {an}')
            S = E(pg, "(()=>{const tr=document.querySelector('" + cat_tr(ME) + "'),cc=tr.querySelector('.mb-cc.mb-open');if(!cc)return null;return {g:[...cc.querySelectorAll('.mb-g4>span')].map(s=>s.textContent),pill:(cc.querySelector('.mb-pill')||{}).textContent,note:(cc.querySelector('.mb-note')||{}).textContent||''}})()")
            ck(S and [s for s in S['g']] == ['Budget$154,500', 'Invoiced$168,330', 'Paid$142,676', 'Owed$27,078'] and S['pill'] == 'Over $13,830', f'M6 {tag} opened category: Budget / Invoiced / Paid / Owed and the Over pill {S}')
            ck(S and 'Lighting was paid $1,424 more than invoiced' in S['note'], f'M6 {tag} overpaid line named under the summary {S and S["note"]!r}')
            L = E(pg, "[...document.querySelectorAll('#gt-t tr.bitem[data-mbc=\"" + ME + "\"]')].map(tr=>{const b=tr.querySelector('.mb-lb');return b?{n:b.querySelector('.mb-ln').textContent,p:(b.querySelector('.mb-pill')||{}).textContent||'',r2:b.querySelector('.mb-r2').textContent,h:b.getBoundingClientRect().height,w:b.getBoundingClientRect().width,"
                  "rows:tr.getBoundingClientRect().height,other:[...tr.children].filter(td=>!td.classList.contains('c-name')&&td.getBoundingClientRect().height>0).length}:null})")
            want = {'Plumbing material': ('Paid', 'Budget $25,000.00', 'Invoiced $25,756.08', '$756.08 over'), 'Plumber': ('Owe $10,026.14', 'Budget $32,000.00', 'Invoiced $37,750.13', '$5,750.13 over'),
                    'Electrician': ('Owe $12,821.55', 'Budget $40,000.00', 'Invoiced $42,738.48', '$2,738.48 over'), 'HVAC + AC': ('Owe $4,230.45', 'Budget $33,000.00', 'Invoiced $32,056.50', '$943.50 under'),
                    'Lighting': ('Overpaid $1,423.80', 'Budget $19,500.00', 'Invoiced $23,440.45', '$3,940.45 over'), 'Fireplace': ('Paid', 'Budget $5,000.00', 'Invoiced $6,588.75', '$1,588.75 over')}
            okl = L and all(x and x['n'] in want and x['p'] == want[x['n']][0] and all(s in x['r2'] for s in want[x['n']][1:]) for x in L) and len(L) == 6
            ck(okl, f'M6 {tag} each line: name + "Owe $X" / "Overpaid $X" / "Paid", then "Budget · Invoiced · $X over/under" {[(x["n"], x["p"], x["r2"]) for x in (L or []) if x][:2]}')
            ck(L and all(x and x['h'] >= 44 and x['other'] == 0 and x['rows'] < 120 for x in L), f'M6 {tag} lines are short rows (two lines, >= 44 px tap) {[round(x["rows"]) for x in (L or []) if x]}')
            ck(pg.locator(f'#gt-t [data-act=b-additem][data-cat="{ME}"]').is_visible(), f'M6 {tag} "+ Add item" kept under the lines')
            # tapping a line opens its full card; tapping again closes it
            tr = pg.locator('#gt-t tr.bitem[data-mbc="' + ME + '"]').nth(4); tr.locator('.mb-lb').click(); W(pg)
            ctr = E(pg, "(()=>{const tr=document.querySelectorAll('#gt-t tr.bitem[data-mbc=\"" + ME + "\"]')[4];const v=s=>{const e=tr.querySelector(s);return !!e&&e.getBoundingClientRect().height>0};"
                    "return {sel:v('select[data-b$=\":name\"]'),amt:v('input[data-b$=\":amt\"]'),note:v('[data-act=gt-note]'),ups:v('[data-act=b-ups]'),inv:v('.gt-inv'),pay:v('.gt-pay'),done:v('input.donebox'),mv:v('[data-act=b-moveline]'),rm:v('[data-act=b-delitem]'),"
                    "x:tr.querySelector('.mb-lb').getAttribute('aria-expanded'),paid:(tr.querySelector('.gt-pay')||{}).textContent||''}})()")
            ck(ctr['x'] == 'true' and all(ctr[k] for k in ('sel', 'amt', 'note', 'ups', 'inv', 'pay', 'done', 'mv', 'rm')), f'M6 {tag} tapping a line opens every control of the line {ctr}')
            # owner feedback: an opened category is ONE outlined section (header + every row inside one outer border)
            SEC = E(pg, "(()=>{const cs=getComputedStyle,cat=document.querySelector('" + cat_tr(ME) + "'),rows=[...document.querySelectorAll('#gt-t tbody>tr')].filter(r=>r!==cat&&r.dataset.mbc===cat.dataset.mbc&&r.getClientRects().length&&r.getBoundingClientRect().height>0);"
                  "const R=e=>e.getBoundingClientRect(),c=R(cat),last=rows[rows.length-1],box={l:c.left,r:c.right,t:c.top,b:R(last).bottom};"
                  "const out=[];rows.forEach(r=>{const q=R(r);if(Math.abs(q.left-box.l)>0.6||Math.abs(q.right-box.r)>0.6)out.push('edge '+(r.dataset.iid||r.className));"
                  "r.querySelectorAll('*').forEach(e=>{const x=R(e);if(x.width&&(x.left<box.l-0.5||x.right>box.r+0.5))out.push('out '+e.className)});});"
                  "const gaps=[];[cat,...rows].reduce((a,b)=>{const g=R(b).top-R(a).bottom;if(Math.abs(g)>0.6)gaps.push(Math.round(g));return b;});"
                  "const sl=rows.filter(r=>r.classList.contains('bitem')&&!r.classList.contains('mb-x'));"
                  "const own=sl.filter(r=>parseFloat(cs(r).borderTopWidth)>0||parseFloat(cs(r).borderBottomWidth)>0&&r!==last).length;"
                  "const sides=rows.every(r=>parseFloat(cs(r).borderLeftWidth)===1&&parseFloat(cs(r).borderRightWidth)===1&&cs(r).borderLeftColor===cs(cat).borderLeftColor);"
                  "const div=sl.filter(r=>parseFloat(cs(r.querySelector('td.c-name')).borderTopWidth)===1&&R(r.querySelector('td.c-name')).left>box.l+4).length;"
                  "const x=document.querySelectorAll('#gt-t tr.bitem[data-mbc=\"" + ME + "\"]')[4],xa=cs(x,'::after');"
                  "return {out:out.slice(0,4),gaps,own,sides,div,n:sl.length,catb:parseFloat(cs(cat).borderBottomWidth),lastb:parseFloat(cs(last).borderBottomWidth),lastr:cs(last).borderBottomLeftRadius,"
                  "inner:xa.content!=='none'&&xa.backgroundColor!==cs(x).backgroundColor&&xa.backgroundColor!=='rgba(0, 0, 0, 0)',xin:x.classList.contains('mb-in')}})()")
            ck(not SEC['out'] and not SEC['gaps'] and SEC['sides'] and SEC['catb'] == 0 and SEC['lastb'] == 1 and SEC['lastr'] != '0px',
               f'M6 {tag} opened category is one outlined section: header and every row share one outer border, no gaps, nothing outside {SEC}')
            ck(SEC['own'] == 0 and SEC['div'] == SEC['n'], f'M6 {tag} lines inside are rows with thin inset dividers, not their own cards ({SEC["own"]} own borders, {SEC["div"]}/{SEC["n"]} dividers)')
            ck(SEC['inner'] and SEC['xin'], f'M6 {tag} the opened line sits nested in the section with a subtle inner background')
            shut = E(pg, "[...document.querySelectorAll('#gt-t tr.cat.gt-shut')].filter(r=>r.getBoundingClientRect().height).map(r=>[getComputedStyle(r).borderBottomWidth,getComputedStyle(r).borderBottomLeftRadius])")
            ck(shut and all(b == '1px' and r != '0px' for b, r in shut), f'M4 {tag} closed categories stay compact cards {shut[:2]}')
            ck('$1,423.80' in ctr['paid'], f'M6 {tag} opened Lighting line shows the overpaid amount in its Paid box {ctr["paid"]!r}')
            r = E(pg, BOUNDS); ck(not r['bad'] and r['sw'] <= r['vw'], f'M1/M6 {tag} opened line fits its card {r["bad"][:3]}')
            if w == 390: pg.screenshot(path=os.path.join(SHOTS, f'm6-{w}{"-dark" if dark else ""}.png'), full_page=True)
            tr.locator('.mb-lb').click(); W(pg)
            ck(E(pg, "document.querySelectorAll('#gt-t tr.bitem[data-mbc=\"" + ME + "\"]')[4].querySelector('.mb-lb').getAttribute('aria-expanded')") == 'false', f'M6 {tag} tapping the line again closes it')
            pg.locator(f'{cat_tr(ME)} .catbtn').click(); W(pg)
            ck(E(pg, f"document.querySelector('{cat_tr(ME)} .catbtn').getAttribute('aria-expanded')") == 'false' and E(pg, "[...document.querySelectorAll('#gt-t tr.bitem[data-mbc=\"" + ME + "\"]')].filter(r=>r.getBoundingClientRect().height>0).length") == 0, f'M4 {tag} tapping the open category closes it (as before)')
            pg.close()

    # ---------- M7: tablet and desktop keep their layout ----------
    for w in (768, 1300):
        for dark in (False, True):
            tag = f'[{w}{" dark" if dark else ""}]'; pg = page(w, dark); catall(pg, 'Open')
            cls = E(pg, "document.getElementById('gt-t').className")
            ck('mb' not in cls.split() and ((w == 768 and 'gt-mid' in cls) or (w == 1300 and 'gt-card' not in cls)), f'M7 {tag} existing layout kept ({cls})')
            ck(E(pg, "[...document.querySelectorAll('#v-budget .mb-top,#v-budget .mb-leg,#gt-t .mb-cc,#gt-t .mb-lb')].every(e=>!e.getClientRects().length||e.getBoundingClientRect().height===0)"), f'M7 {tag} no phone summary / short rows shown')
            r = E(pg, BOUNDS)
            ck(r['sw'] <= r['vw'] and not [x for x in r['bad'] if x.startswith('screen:')], f'M7 {tag} no sideways scroll {r["bad"][:2]}')
            ck(not [x for x in r['bad'] if x.startswith('box:') and '$' in x], f'M7 {tag} no money past its box {r["bad"][:3]}')
            pg.close()

    # ---------- every budget action still works on a phone (390) ----------
    pg = page(390); catall(pg, 'Open'); tag = '[390 actions]'
    iid = E(pg, "document.querySelectorAll('#gt-t tr.bitem')[1].dataset.iid"); row = f'#gt-t tr.bitem[data-iid="{iid}"]'
    pg.locator(f'{row} .mb-lb').click(); W(pg)
    a = pg.locator(f'{row} input[data-b$=":amt"]'); a.fill('2500'); a.press('Tab'); W(pg, 400)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').amt") == 2500 and E(pg, 'window.__co.isDirty()'), f'{tag} edit a budget amount (line stays open: {pg.locator(row + " .mb-lb").get_attribute("aria-expanded")})')
    ck(pg.locator(f'{row} span.in.gt-nmw>select').is_visible(), f'{tag} item type dropdown reachable')
    pg.locator(f'{row} [data-act=gt-note]').click(); W(pg, 200); ni = pg.locator(f'{row} input[data-b$=":note"]'); ni.fill('Ask about delivery'); ni.press('Enter'); W(pg, 400)
    ck(E(pg, f"{CUR}.items.find(i=>i.id==='{iid}').note") == 'Ask about delivery', f'{tag} add a note')
    pg.locator(f'{row} [data-act=b-ups]').click(); W(pg, 300)
    ck(pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"]').is_visible(), f'{tag} Upgrade opens the upgrades panel')
    n0 = E(pg, f"({CUR}.items.find(i=>i.id==='{iid}').ups||[]).length"); pg.locator(f'#gt-t tr.uprow[data-iid="{iid}"] [data-act=b-upadd]').click(); W(pg, 300)
    ck(E(pg, f"({CUR}.items.find(i=>i.id==='{iid}').ups||[]).length") == n0 + 1, f'{tag} add an upgrade')
    pg.locator(f'{row} [data-act=b-ups]').click(); W(pg, 300)
    pg.locator(f'{row} .gt-inv').click(); W(pg, 500); ck(pg.locator('#pmodal').is_visible(), f'{tag} Invoiced box opens the invoices and payments window')
    E(pg, 'closePay()'); W(pg, 300)
    pg.locator(f'{row} .gt-pay').click(); W(pg, 500); ck(pg.locator('#pmodal').is_visible(), f'{tag} Paid box opens the window')
    E(pg, 'closePay()'); W(pg, 300)
    d0 = E(pg, f"!!{CUR}.items.find(i=>i.id==='{iid}').done"); pg.locator(f'{row} input.donebox').click(); W(pg, 400)
    ck(E(pg, f"!!{CUR}.items.find(i=>i.id==='{iid}').done") == (not d0), f'{tag} Finished tick')
    pg.locator(f'{row} [data-act=b-moveline]').click(); W(pg, 300); ck(pg.locator('#mvmodal').is_visible(), f'{tag} Move opens the Move window')
    pg.keyboard.press('Escape'); W(pg, 300)
    if pg.locator('#mvmodal').is_visible(): pg.locator('#mvmodal [data-act=mv-cancel]').first.click(); W(pg)
    n = E(pg, f'{CUR}.items.length'); pg.locator(f'{row} [data-act=b-delitem]').click(); W(pg, 300)
    confirm_del(pg)
    ck(E(pg, f'{CUR}.items.length') == n - 1, f'{tag} Remove deletes the line (after asking)')
    cat = 'Soft costs'; n = E(pg, f'{CUR}.items.length'); pg.locator(f'#gt-t [data-act=b-additem][data-cat="{cat}"]').click(); W(pg, 400)
    new = E(pg, f"{CUR}.items.slice(-1)[0].id")
    ck(E(pg, f'{CUR}.items.length') == n + 1 and pg.locator(f'#gt-t tr.bitem[data-iid="{new}"] input[data-b$=":amt"]').is_visible(), f'{tag} + Add item adds a line and opens it for typing')
    pg.locator('[data-act=b-flt][data-f=over]').click(); W(pg, 300)
    exp = E(pg, "(()=>{const v=" + CUR + ";return v.items.filter(i=>(+i.act||0)>__gt.lineTot(i)+0.005).length})()")
    ck(pg.locator('#gt-t tr.bitem').count() == exp, f'{tag} line filter Over budget ({exp} lines)'); pg.locator('[data-act=b-flt][data-f=""]').click(); W(pg, 300)
    pg.fill('#bs-q', 'Plumb'); W(pg, 500)
    ck(0 < E(pg, "[...document.querySelectorAll('#gt-t tr.bitem')].filter(r=>r.getBoundingClientRect().height>0).length") <= 6, f'{tag} search finds lines')
    pg.fill('#bs-q', ''); W(pg, 300)
    catall(pg, 'Close'); ck(E(pg, "[...document.querySelectorAll('#gt-t .catbtn')].every(b=>b.getAttribute('aria-expanded')==='false')"), f'{tag} Close all categories')
    catall(pg, 'Open'); ck(E(pg, "[...document.querySelectorAll('#gt-t .catbtn')].every(b=>b.getAttribute('aria-expanded')==='true')"), f'{tag} Open all categories')
    pg.locator('#bact').click(); W(pg, 400)
    ck(E(pg, "document.querySelectorAll('#v-budget .mb-tile').length") == 1 and not E(pg, "!!document.querySelector('#gt-t .mb-pill')"), f'{tag} Show invoices and payments off: budget only')
    pg.locator('#bact').click(); W(pg, 400); ck(E(pg, "document.querySelectorAll('#v-budget .mb-tile').length") == 4, f'{tag} Show invoices and payments back on')
    pg.locator('#bups').click(); W(pg, 400); ck(E(pg, "!!document.querySelector('#gt-t.mb')"), f'{tag} Show upgrades toggles'); pg.locator('#bups').click(); W(pg, 400)
    pg.fill('#bnewcat', 'Made-up extras'); pg.click('[data-act=b-addcat]'); W(pg, 400)
    if pg.locator('#qmodal [data-act=q-ok]').is_visible(): pg.click('#qmodal [data-act=q-ok]'); W(pg, 400)
    ck(pg.locator(cat_tr('Made-up extras')).is_visible(), f'{tag} + Add category shows a new category card')
    dc = pg.locator('[data-act=b-delcat][data-cat="Made-up extras"]')
    if not dc.is_visible(): open_cat(pg, 'Made-up extras')
    if dc.is_visible():
        b = E(pg, f"{CUR}.items.filter(i=>i.cat==='Made-up extras').length")
        if b:  # the new category starts with one line: remove it first
            rid = E(pg, f"{CUR}.items.find(i=>i.cat==='Made-up extras').id")
            open_line(pg, rid); pg.locator(f'#gt-t [data-act=b-delitem][data-id="{rid}"]').click(); W(pg, 300)
            confirm_del(pg)
    else:
        rid = E(pg, f"({CUR}.items.find(i=>i.cat==='Made-up extras')||{{}}).id")
        if rid:
            open_cat(pg, 'Made-up extras'); open_line(pg, rid)
            pg.locator(f'#gt-t [data-act=b-delitem][data-id="{rid}"]').click(); W(pg, 300)
            confirm_del(pg)
    dc = pg.locator('[data-act=b-delcat][data-cat="Made-up extras"]')
    if dc.count() and dc.is_visible():
        dc.click(); W(pg, 400)
        if pg.locator('#qmodal').is_visible(): pg.click('#qmodal [data-act=q-ok]'); W(pg, 400)
        confirm_del(pg)
    ck(not E(pg, f"{CUR}.cats.includes('Made-up extras')"), f'{tag} Remove empty category')
    pg.locator('[data-act=mb-flt][data-k=over]').click(); W(pg, 200); ck(E(pg, "window.__mb.flt()") == 'over', f'{tag} category chip Over budget')
    pg.locator('[data-act=mb-flt][data-k=""]').click(); W(pg, 200)
    for sel, name in (('[data-act=b-rename]', 'Rename budget'), ('[data-act=b-new]', 'New budget'), ('[data-act=b-dup]', 'Duplicate budget'), ('[data-act=b-del]', 'Delete budget'),
                      ('[data-act=pay-frombud]', 'See who we owe'), ('[data-act=b-newver]', '+ New version'), ('[data-act=t-open]', 'Manage item types'), ('#bcmp', 'Compare with')):
        el = pg.locator(sel + ':visible').first
        okv = el.count() > 0
        if okv:
            try: el.scroll_into_view_if_needed(timeout=2000)
            except Exception: pass
            bb = el.bounding_box(); okv = bool(bb) and bb['height'] >= 36 and bb['x'] >= 0 and bb['x'] + bb['width'] <= 390.5
        ck(okv, f'{tag} {name} is on screen and reachable')
    pg.click('[data-act="b-newver"]'); W(pg, 250); pg.click('[data-act="b-vcreate"]'); W(pg, 500)
    ck(E(pg, "curBud?1:1") and E(pg, "window.__gt.cur().label") != 'v1' or E(pg, "document.querySelectorAll('#bcmp option').length") > 1, f'{tag} + New version makes a version')
    opts = E(pg, "[...document.querySelectorAll('#bcmp option')].map(o=>o.value).filter(Boolean)")
    if opts:
        pg.select_option('#bcmp', opts[0]); W(pg, 500)
        r = E(pg, BOUNDS)
        ck('cmp' in E(pg, "document.getElementById('gt-t').className") and r['sw'] <= r['vw'] and not r['bad'], f'{tag} Compare with works on a phone (lines side by side, nothing cut) {r["bad"][:2]}')
        pg.select_option('#bcmp', ''); W(pg, 400)
    ck(E(pg, "!!document.querySelector('#gt-t.mb')"), f'{tag} back to the phone layout after Compare')
    pg.close()

    # ---------- every way that sends the user to a line opens it on a phone (390) ----------
    def fresh():
        pg = page(390, seed=False); catall(pg, 'Close'); return pg
    def shown(pg, iid, sel):  # the line is open and the target is on screen and clickable
        return E(pg, "(()=>{const tr=document.querySelector('#gt-t tr.bitem[data-iid=\"" + iid + "\"]');if(!tr)return 'no row';const e=tr.querySelector('" + sel + "');"
                 "if(!tr.classList.contains('mb-x'))return 'closed';if(!e||!e.getClientRects().length)return 'hidden';e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();"
                 "const t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return t&&(t===e||e.contains(t))?'ok':'covered'})()")
    J = '[390 jump]'
    bid = None
    pg = fresh(); bid = E(pg, "window.__co.store().curBudget"); iid = E(pg, f"{CUR}.items[20].id")
    E(pg, f"fdGo({{t:'line',budId:'{bid}',lineId:'{iid}'}})"); W(pg, 900)
    ck(shown(pg, iid, '.gt-pay') == 'ok', f'{J} Find: jump to a line opens it ({shown(pg, iid, ".gt-pay")})'); pg.close()
    pg = fresh(); iid = E(pg, f"{CUR}.items[30].id"); E(pg, f"fdGo({{t:'invoice',budId:'{bid}',lineId:'{iid}',id:'x'}})"); W(pg, 900)
    vis = pg.locator('#pmodal').is_visible(); E(pg, 'closePay()'); W(pg, 400)
    ck(vis and shown(pg, iid, '.gt-inv') == 'ok', f'{J} Find: an invoice opens its window, and the line is open behind it ({vis}, {shown(pg, iid, ".gt-inv")})'); pg.close()
    # Payables "Open in budget" (the same openInBudget as Vendors and Home): reached from "See who we owe"
    pg = fresh(); pb = pg.locator('#v-budget [data-act=pay-frombud]')
    ck(pb.count() > 0, f'{J} "See who we owe" is on the budget page')
    if pb.count():
        pb.first.scroll_into_view_if_needed(); pb.first.click(); W(pg, 800)
        ob = pg.locator('[data-act=pay-openb]:visible, [data-act=ven-inbud]:visible')
        if not ob.count():  # the lines are in folds on the Payables page: open them
            E(pg, "document.querySelectorAll('#v-payables [aria-expanded=false]').forEach(b=>b.click())"); W(pg, 400)
            ob = pg.locator('[data-act=pay-openb]:visible, [data-act=ven-inbud]:visible')
        ck(ob.count() > 0, f'{J} Payables shows "Open in budget" buttons')
        if ob.count():
            i2 = ob.first.get_attribute('data-i'); ob.first.scroll_into_view_if_needed(); ob.first.click(); W(pg, 1200)
            vis = pg.locator('#pmodal').is_visible()
            if vis: E(pg, 'closePay()'); W(pg, 400)
            ck(shown(pg, i2, '.gt-pay') == 'ok', f'{J} Payables "Open in budget" opens the line on the budget ({vis}, {shown(pg, i2, ".gt-pay")})')
    pg.close()
    pg = fresh(); open_cat(pg, 'Soft costs'); iid = E(pg, f"{CUR}.items[1].id")
    pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] .mb-lb').click(); W(pg); pg.locator(f'#gt-t tr.bitem[data-iid="{iid}"] .gt-pay').click(); W(pg, 500)
    E(pg, 'renderBudget();__gt.apply()'); W(pg, 300); E(pg, 'closePay()'); W(pg, 400)
    ck(shown(pg, iid, '.gt-pay') == 'ok' and E(pg, "document.activeElement&&document.activeElement.closest('tr.bitem')&&document.activeElement.closest('tr.bitem').dataset.iid") in (iid, None),
       f'{J} closing the window (after a re-render, as a sync does) leaves the line open ({shown(pg, iid, ".gt-pay")})')
    i3 = E(pg, f"{CUR}.items[2].id"); E(pg, f"document.querySelector('#gt-t tr.bitem[data-iid=\"{i3}\"] [data-act=b-ups]').focus()"); W(pg, 200)
    ck(shown(pg, i3, '[data-act=b-ups]') == 'ok', f'{J} focus sent to a button of a folded line (upgrades refocus, Back) opens the line')
    i4 = E(pg, f"{CUR}.items[3].id"); E(pg, f"document.querySelector('#gt-t tr.bitem[data-iid=\"{i4}\"]').scrollIntoView()"); W(pg, 200)
    ck(shown(pg, i4, 'input.donebox') == 'ok', f'{J} a scroll to a folded line (Find flash) opens it')
    i5 = E(pg, f"{CUR}.items[4].id"); E(pg, f"(()=>{{const w=document.querySelector('#gt-t tr.bitem[data-iid=\"{i5}\"] .tcchipw');w.innerHTML='<a class=\"tcchip\" href=\"#tocheck\"><span class=\"n\">2</span>to check</a>';}})()")
    ck(E(pg, f"(()=>{{const tr=document.querySelector('#gt-t tr.bitem[data-iid=\"{i5}\"]'),c=tr.querySelector('.tcchip');return !tr.classList.contains('mb-x')&&c.getClientRects().length>0&&c.getBoundingClientRect().right<=tr.getBoundingClientRect().right}})()"),
       f'{J} the To check flag shows on a folded line')
    pg.close()
    # Total build cost card on phones: owed and overpaid each on their own line, no lone "·"
    pg = page(390); catall(pg, 'Open')
    tp = E(pg, "(()=>{const td=document.querySelector('#gt-t tr.tot>td.c-paid'),s=td.querySelector('.psep');return {sep:s?getComputedStyle(s).display:'none',lines:td.innerText.split('\\n').map(x=>x.trim()).filter(Boolean)}})()")
    ck(tp['sep'] == 'none' and not any(x in ('·', '· ') for x in tp['lines']) and any(x.endswith(' owed') for x in tp['lines']) and any(x.endswith(' overpaid') for x in tp['lines']), f'M1 [390] Total card Paid box: owed and overpaid on their own lines, no lone "·" {tp}')
    pg.close()

    # reduced motion: no slide-in, no chevron spin
    pg = br.new_page(viewport={'width': 390, 'height': 900}, reduced_motion='reduce'); pg.add_init_script(INIT); pg.goto('file://' + APP + '#budget'); W(pg, 900)
    catall(pg, 'Close'); pg.locator(f'{cat_tr(ME)} .catbtn').click(); W(pg)
    ck(E(pg, "[...document.querySelectorAll('#gt-t tr.mb-in')].every(r=>getComputedStyle(r).animationName==='none')"), 'M6 [390 reduced motion] no animation when the phone asks for less motion')
    pg.close()

    # unsaved category chip is not kept: a fresh page starts on All
    pg = page(390); ck(E(pg, "window.__mb&&window.__mb.flt()") == '', 'M5 chips start on All (screen only, not saved)'); pg.close()
    ck(not errs, f'no page errors {errs[:3]}')
    br.close()

print(f'\n{ok}/{ok + len(bad)}')
sys.exit(1 if bad else 0)
