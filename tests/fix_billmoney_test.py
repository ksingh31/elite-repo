"""Bug-fix batch "billmoney": client invoice money, display and PDFs (bug log C6 C7 C8 C11 C12 C13 C16).
usage: python3 tests/fix_billmoney_test.py [app.html]
C6   2 and 3 people record the same client payment (separate browser contexts, the host reloads the others to the copy
     just saved): the invoice says "Overpaid / credit $X" in the detail, the list (table and phone card) and the PDF
     (preview and file), and the payments of the same amount and date are flagged "Possible duplicate";
     layout at 375/390/768/1300 light + dark
C7   a $20.70 line gives GST $1.04; 1.5 x $0.15 gives $0.23 (whole-cent math); an invoice numbered before the fix keeps
     the totals it was issued with; a newly numbered one keeps whole-cent math (iv.cents)
C8   1,000 x $2.125 bills $2,125.00, 0.333 h x $90 bills $29.97; the price and quantity keep their decimals on screen and in the PDF
C11  a logo value that is not a picture (shared data / restored backup) never runs code; a real picture still shows
C12  deleting a corrected-copy draft says the original stays void and offers "Keep the copy"
C13  Home "Customers owe us" = "Clients owe us" on the invoices strip (GST rate 0 stays 0)
C16  invoice PDFs to Drive are made from the last team save (no unsaved payment), and a saved payment makes a new PDF
Google Drive and Gmail are mocks."""
import sys, os, json, subprocess, datetime as dt
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
OUT = os.path.join(paths.OUT, 'fix_billmoney'); os.makedirs(OUT, exist_ok=True)
SEED0 = os.path.join(OUT, 'seed0.html')
subprocess.run([sys.executable, os.path.join(T, 'seed_billing.py'), APP, SEED0], check=True, capture_output=True)
TAG = '<script id="store" type="application/json">'
H = open(SEED0, encoding='utf-8').read(); X = H.index(TAG) + len(TAG); Y = H.index('</script>', X); S0 = json.loads(H[X:Y])
def write(name, st):
    p = os.path.join(OUT, name); open(p, 'w', encoding='utf-8').write(H[:X] + json.dumps(st, ensure_ascii=False).replace('<', '\\u003c') + H[Y:]); return p
def clone(): return json.loads(json.dumps(S0))
def store_of(html): a = html.index(TAG) + len(TAG); return json.loads(html[a:html.index('</script>', a)])
INIT = open(os.path.join(T, 'mock_init.js')).read() + open(os.path.join(T, 'sc_auto.js')).read()
# Drive mock for the invoice backup folders (as in invarch_test), Gmail mock
WRAP = r'''(()=>{window.__drive=[];const u0=window.claude.use;window.claude.use=n=>u0(n).then(x=>{if(n==='artifact'&&x){const p=x.publish;return {publish:async h=>{if(window.__pubFail){await new Promise(r=>setTimeout(r,30));throw {code:'network',message:'offline'};}return p(h);}};}return x;});const MINE=['Client invoices','Client invoices backup','Invoice PDFs'];
const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Gmail'){window.__calls.push([s,t,i]);return {payload:{id:'m1',threadId:'th1'}};}
  if(s==='Google Drive'){const q=String(i.query||''),par=(q.match(/parentId = '([^']*)'/)||[])[1],ti=(q.match(/title = '((?:[^'\\]|\\.)*)'/)||[])[1],mi=(q.match(/mimeType = '([^']*)'/)||[])[1];
    const mine=t==='search_files'?(MINE.includes(ti)||window.__drive.some(f=>f.id===par)||mi==='application/pdf'):(MINE.includes(i.title)||i.contentMimeType==='application/pdf');
    if(mine){
      if(t==='search_files'){window.__calls.push([s,t,i]);const fs=window.__drive.filter(f=>f.parent===par&&(!ti||f.title===ti.replace(/\\'/g,"'"))&&(!mi||f.mime===mi));return {payload:{files:fs.map(f=>({id:f.id,title:f.title}))}};}
      if(t==='create_file'){const r=await x.callTool(s,t,i);const id=r.payload.id;window.__drive.push({id,title:i.title,parent:i.parentId,mime:i.contentMimeType,b64:i.base64Content||''});return r;}}}
  return x.callTool(s,t,i);}};});})();'''
F = 0
def check(c, msg, extra=''):
    global F
    print(('ok   ' if c else 'FAIL ') + msg + (('  ' + str(extra)[:300]) if not c and extra != '' else ''))
    if not c: F += 1
def section(s): print('--- ' + s)
def page(br, url, w=1300, scheme='light', drive=False):
    c = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    c.add_init_script(INIT)
    if drive: c.add_init_script(WRAP)
    pg = c.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.goto('file://' + url); pg.wait_for_timeout(1200); return pg
def inv(pg, i): return pg.evaluate("id=>JSON.parse(JSON.stringify(window.__co.store().billing.invoices.find(x=>x.id===id)||null))", i)
def to_list(pg):
    pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(300)
    for _ in range(3):
        if pg.locator('[data-act="bil-back"]:visible').count(): pg.locator('[data-act="bil-back"]:visible').first.click(); pg.wait_for_timeout(300)
def open_inv(pg, i):
    to_list(pg); pg.locator('[data-act="bil-open"][data-id="%s"]:visible' % i).first.click(); pg.wait_for_timeout(400)
def pay(pg, i, amt=None):
    open_inv(pg, i); pg.locator('[data-act="bil-pay"]:visible').first.click(); pg.wait_for_timeout(300)
    if amt is not None: pg.locator('#bil-p-amt').fill(amt)
    pg.locator('[data-act="bil-paygo"]').click(); pg.wait_for_timeout(300)
def save(pg):
    n = pg.evaluate('window.__pub'); pg.locator('[data-act="save"]:visible').first.click()
    try: pg.wait_for_function('window.__pub>%d' % n, timeout=15000)
    except Exception: pass
    pg.wait_for_timeout(800); return pg.evaluate("window.__html||''")
def pdf_text(pg, i): return pg.evaluate("id=>{const u=window.__bil.pdf(id);let s='';for(let k=0;k<u.length;k++)s+=String.fromCharCode(u[k]);return s;}", i)
def noscroll(pg): return pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
def cut(pg, sel): return pg.evaluate("s=>[...document.querySelectorAll(s)].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.className+': '+e.innerText)", sel)
def fits(pg, sel): return not cut(pg, sel)
def wait_ia(pg, ms=30000):
    try: pg.wait_for_function('!window.__ia.busy()', timeout=ms)
    except Exception: pass
    pg.wait_for_timeout(200)

with sync_playwright() as p:
    br = p.chromium.launch()

    # ================= C6 =================
    section('C6 two and three people record the same client payment')
    V0 = write('c6-v0.html', clone())
    tot2 = None
    A = page(br, V0 + '#billing'); B = page(br, V0 + '#billing'); C = page(br, V0 + '#billing')
    tot2 = A.evaluate("window.__bil.tot('iv2').total")
    pay(A, 'iv2'); htmlA = save(A)
    check(TAG in htmlA and len([q for q in store_of(htmlA)['billing']['invoices'] if q['id'] == 'iv2'][0]['payments']) == 1, 'A records %.2f on iv2 and saves' % tot2)
    V1 = os.path.join(OUT, 'c6-v1.html'); open(V1, 'w', encoding='utf-8').write(htmlA)
    pay(B, 'iv2')   # B still on the first copy: the full amount is still owing there
    B.goto('file://' + V1 + '#billing'); B.wait_for_timeout(2500)
    ivB = inv(B, 'iv2')
    check(ivB and len(ivB['payments']) == 2, 'B after the reload: both payments are on iv2 (the overpayment the log describes)', ivB and len(ivB['payments']))
    cr = B.evaluate("(()=>{const T=window.__bil.tot('iv2');return Math.round(-T.owing*100)/100})()")
    check(abs(cr - tot2) < 0.005, 'the credit is the second payment: %.2f' % cr, cr)
    money = '${:,.2f}'.format(tot2)
    to_list(B)
    lt = ' '.join((B.locator('.bil-itab tr[data-id="iv2"]').inner_text() if B.locator('.bil-itab tr[data-id="iv2"]').count() else '').split())
    check('Overpaid / credit ' + money in lt and 'Overpaid' in lt, 'list row says "Overpaid / credit %s"' % money, lt)
    open_inv(B, 'iv2')
    dt_ = B.locator('#v-billing .bil-v-detail').inner_text() if B.locator('#v-billing .bil-v-detail').count() else ''
    check('Overpaid / credit' in dt_ and money in B.locator('.bil-credtile').inner_text() if B.locator('.bil-credtile').count() else False, 'detail: an "Overpaid / credit" tile with %s' % money, dt_[:300])
    check(B.locator('.bil-credban').count() == 1 and 'recorded twice' in B.locator('.bil-credban').inner_text(), 'detail: a note says the payment may have been recorded twice')
    check(B.locator('.bil-dupp:visible').count() == 2, 'detail: both payments flagged "Possible duplicate"', B.locator('.bil-dupp').count())
    B.locator('[data-act="bil-pdf"]:visible').first.click(); B.wait_for_timeout(500)
    pt = B.locator('.bil-paper').inner_text() if B.locator('.bil-paper').count() else ''
    check('Overpaid / credit' in pt and money in pt.split('Overpaid / credit')[-1], 'PDF preview: "Overpaid / credit %s" under Amount due' % money, pt[-200:])
    check('(Overpaid / credit) Tj' in pdf_text(B, 'iv2'), 'PDF file: "Overpaid / credit" line')
    htmlB = save(B); V2 = os.path.join(OUT, 'c6-v2.html'); open(V2, 'w', encoding='utf-8').write(htmlB)
    check(TAG in htmlB and len([q for q in store_of(htmlB)['billing']['invoices'] if q['id'] == 'iv2'][0]['payments']) == 2, 'B saves: 2 payments in the team copy')
    # third person, also on the first copy
    pay(C, 'iv2'); C.goto('file://' + V2 + '#billing'); C.wait_for_timeout(2500)
    ivC = inv(C, 'iv2'); open_inv(C, 'iv2')
    check(ivC and len(ivC['payments']) == 3 and '${:,.2f}'.format(2 * tot2) in (C.locator('.bil-credtile').inner_text() if C.locator('.bil-credtile').count() else ''), 'third person: 3 payments, credit %s' % '${:,.2f}'.format(2 * tot2))
    check(C.locator('.bil-dupp:visible').count() == 3, 'third person: all 3 flagged', [C.locator('.bil-dupp:visible').count(), ivC and ivC['payments']])
    check(not (A.errs or B.errs or C.errs), 'no page errors (three people)', A.errs + B.errs + C.errs)
    for x in (A, B, C): x.context.close()
    # a real second payment on another day is not called a duplicate, and a part payment shows no credit
    s = clone(); iv5 = [q for q in s['billing']['invoices'] if q['id'] == 'iv3'][0]
    pg = page(br, write('c6-nodup.html', s) + '#billing'); open_inv(pg, 'iv3')
    check(pg.locator('.bil-dupp').count() == 0 and pg.locator('.bil-credban').count() == 0 and pg.locator('.bil-credtile').count() == 0, 'part-paid invoice: no credit, no duplicate flag')
    pg.context.close()
    # layout
    for W in (375, 390, 768, 1300):
        for sch in ('light', 'dark'):
            tag = '%d %s' % (W, sch); pg = page(br, V2 + '#billing', w=W, scheme=sch)
            check(noscroll(pg) and fits(pg, '.bil-credit, .bil-tot, .bil-tile .v'), 'list: no sideways scroll, money not cut ' + tag, [noscroll(pg), cut(pg, '.bil-credit, .bil-tot, .bil-tile .v')])
            if W < 700:
                cd = pg.locator('.bil-icard[data-id="iv2"]')
                check(cd.count() and 'Overpaid / credit' in ' '.join(cd.inner_text().split()), 'phone card says Overpaid / credit ' + tag)
            pg.screenshot(path=os.path.join(OUT, 'c6-list-%d-%s.png' % (W, sch)), full_page=True)
            open_inv(pg, 'iv2')
            check(noscroll(pg) and fits(pg, '.bil-dtiles .v, .bil-dl b, .bil-credban'), 'detail: no sideways scroll, money not cut ' + tag)
            xs = [b.bounding_box() for b in pg.locator('.bil-dl [data-act="bil-paydel"]:visible').all()]
            check(all(b and b['height'] >= 44 and b['width'] >= 44 for b in xs) if W < 700 else True, 'detail: remove-payment buttons >= 44 px ' + tag, xs[:1])
            pg.screenshot(path=os.path.join(OUT, 'c6-detail-%d-%s.png' % (W, sch)), full_page=True)
            pg.locator('[data-act="bil-pdf"]:visible').first.click(); pg.wait_for_timeout(400)
            check(noscroll(pg), 'PDF preview: no sideways scroll ' + tag)
            pg.screenshot(path=os.path.join(OUT, 'c6-pdf-%d-%s.png' % (W, sch)), full_page=True)
            check(not pg.errs, 'no page errors ' + tag, pg.errs)
            pg.context.close()

    # ================= C7 / C8 =================
    section('C7 C8 whole-cent math, quantity and price keep their decimals')
    pg = page(br, V0 + '#billing')
    to_list(pg); pg.locator('[data-act="bil-new"]:visible').first.click(); pg.wait_for_timeout(400)
    def line(q, pr, gst=True):
        if pg.locator('#bil-gstchk').is_checked() != gst: pg.locator('#bil-gstchk').set_checked(gst); pg.wait_for_timeout(200)
        pg.locator('[data-bilf="l.0.q"]').fill(q); pg.locator('[data-bilf="l.0.q"]').press('Tab')
        pg.locator('[data-bilf="l.0.p"]').fill(pr); pg.locator('[data-bilf="l.0.p"]').press('Tab'); pg.wait_for_timeout(150)
        r = {k: pg.locator('#' + k).inner_text() for k in ('bil-la-0', 'bil-sub', 'bil-gst', 'bil-tot')}
        r['q'] = pg.locator('[data-bilf="l.0.q"]').input_value(); r['p'] = pg.locator('[data-bilf="l.0.p"]').input_value(); return r
    r = line('1', '20.70')
    check(r['bil-gst'] == '$1.04' and r['bil-tot'] == '$21.74', 'C7 $20.70 line: GST $1.04, total $21.74', r)
    r = line('1.5', '0.15', gst=False)
    check(r['bil-la-0'] == '$0.23', 'C7 1.5 x $0.15 = $0.23', r)
    r = line('1000', '2.125', gst=False)
    check(r['bil-la-0'] == '$2,125.00' and r['p'] == '2.125', 'C8 1,000 x $2.125 = $2,125.00, price stays 2.125', r)
    r = line('0.333', '90', gst=False)
    check(r['bil-la-0'] == '$29.97' and r['q'] == '0.333', 'C8 0.333 h x $90 = $29.97, quantity stays 0.333', r)
    # finish it (customer + job) and check the PDF and the detail show the decimals
    pg.locator('#bil-cust').select_option('c2'); pg.wait_for_timeout(200)
    pg.locator('#bil-job').fill('Hourly helper'); pg.locator('#bil-job').press('Tab')
    pg.locator('[data-act="bil-issue"]:visible').first.click(); pg.wait_for_timeout(300)
    if pg.locator('#bil-issue [data-act="bil-issuego"]').count(): pg.locator('#bil-issue [data-act="bil-issuego"]').click(); pg.wait_for_timeout(1500)
    if pg.locator('#bil-send').count(): pg.locator('#bil-send [data-act="bil-x"]').first.click(); pg.wait_for_timeout(300)
    nid = pg.evaluate("window.__co.store().billing.invoices.filter(v=>v.job==='Hourly helper').map(v=>v.id)[0]||''")
    ivn = inv(pg, nid) if nid else None
    check(ivn and ivn['no'] and ivn['lines'][0]['q'] == 0.333 and abs(pg.evaluate("id=>window.__bil.tot(id).total", nid) - 29.97) < 1e-9, 'C8 numbered: 0.333 kept, total $29.97', ivn and ivn['lines'])
    if nid:
        check('0.333' in pdf_text(pg, nid) and '29.97' in pdf_text(pg, nid), 'C8 PDF file shows 0.333 and $29.97')
        check(ivn.get('cents') == 1, 'C7 a newly numbered invoice keeps whole-cent math (cents: 1)', ivn and ivn.get('cents'))
    # an invoice numbered before the fix keeps the totals it was issued with
    old = pg.evaluate("""(()=>{const B=window.__co.store().billing,o=JSON.parse(JSON.stringify(B.invoices.find(v=>v.id==='iv6')));o.id='ivOld';o.no=o.no.replace(/\\d+$/,'0099');delete o.cents;
      o.lines=[{d:'Old line',q:1,p:20.70,src:null}];B.invoices.push(o);const T=window.__bil.tot('ivOld');const n=JSON.parse(JSON.stringify(o));n.cents=1;n.id='ivNew';B.invoices.push(n);const N=window.__bil.tot('ivNew');
      B.invoices.splice(B.invoices.length-2,2);return {old:T.gst,oldT:T.total,neu:N.gst};})()""")
    check(abs(old['old'] - 1.03) < 1e-9 and abs(old['oldT'] - 21.73) < 1e-9, 'C7 an invoice numbered before the fix still shows GST $1.03 / $21.73 (what it was issued with)', old)
    # which existing invoices would change under the new math (none in the seeded / sample data)
    ch = pg.evaluate("""(()=>window.__co.store().billing.invoices.filter(v=>v.no).filter(v=>{const a=window.__bil.tot(v.id).total;const c=JSON.parse(JSON.stringify(v));c.cents=1;c.id='ivCmp';window.__co.store().billing.invoices.push(c);
      const b=window.__bil.tot('ivCmp').total;window.__co.store().billing.invoices.pop();return Math.abs(a-b)>1e-9;}).map(v=>v.no))()""")
    print('     existing numbered invoices whose total would differ under whole-cent math:', ch or 'none')
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C11 =================
    section('C11 the logo can carry code')
    s = clone(); bad = 'x" onerror="window.__xss=(window.__xss||0)+1'
    s['billing']['logos'] = {'lgbad': bad, 'lgjs': 'javascript:window.__xss=1'}
    s['billing']['settings']['company']['logo'] = 'lgbad'; s['billing']['settings']['company']['logoW'] = '1" onerror="window.__xss=1'
    for q in s['billing']['invoices']:
        if q.get('issuedWith'): q['issuedWith']['company'] = dict(q['issuedWith']['company'], logo='lgbad' if q['id'] != 'iv2' else 'lgjs')
    VL = write('c11.html', s)
    pg = page(br, VL + '#billing')
    open_inv(pg, 'iv6'); pg.locator('[data-act="bil-pdf"]:visible').first.click(); pg.wait_for_timeout(500)
    open_inv(pg, 'iv2'); pg.locator('[data-act="bil-pdf"]:visible').first.click(); pg.wait_for_timeout(500)
    to_list(pg); pg.locator('[data-act="bil-settings"]:visible').first.click(); pg.wait_for_timeout(600)
    pg.evaluate("window.__bil.pdf('iv6')")
    check(not pg.evaluate('window.__xss'), 'no code ran from the logo value (PDF preview, Invoice settings, PDF file)', pg.evaluate('window.__xss'))
    check(pg.evaluate("document.querySelectorAll('img[onerror],img.bil-logo,img.bil-logoprev').length") == 0, 'no picture is drawn from a value that is not a picture')
    # a real picture still shows
    ok = pg.evaluate("""(()=>{const c=document.createElement('canvas');c.width=20;c.height=10;const x=c.getContext('2d');x.fillStyle='#c00';x.fillRect(0,0,20,10);
      const u=c.toDataURL('image/jpeg',0.9),B=window.__bil.B();B.logos.lgok=u;Object.assign(B.settings.company,{logo:'lgok',logoW:20,logoH:10});return u.slice(0,15);})()""")
    pg.locator('[data-act="bil-x"]:visible').first.click(); pg.wait_for_timeout(200)
    if pg.locator('#qmodal:not([hidden])').count(): pg.locator('#qmodal [data-act="q-cancel"]').click()
    to_list(pg); pg.locator('[data-act="bil-settings"]:visible').first.click(); pg.wait_for_timeout(500)
    check(pg.locator('img.bil-logoprev').count() == 1, 'a real JPEG logo still shows in Invoice settings', ok)
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()

    # ================= C12 =================
    section('C12 deleting a corrected-copy draft')
    for W, sch in ((1300, 'light'), (375, 'dark')):
        tag = '%d %s' % (W, sch)
        pg = page(br, V0 + '#billing', w=W, scheme=sch)
        no6 = inv(pg, 'iv6')['no']
        open_inv(pg, 'iv6'); pg.locator('[data-act="bil-more"]:visible').first.click(); pg.wait_for_timeout(200)
        pg.locator('[data-act="bil-fix"]:visible').first.click(); pg.wait_for_timeout(300)
        pg.locator('[data-act="bil-voidgo"]').click(); pg.wait_for_timeout(1500)
        cid = inv(pg, 'iv6')['replacedBy']
        pg.locator('[data-act="bil-deldraft"]:visible').first.click(); pg.wait_for_timeout(300)
        q = pg.locator('#qmodal').inner_text() if pg.locator('#qmodal:not([hidden])').count() else ''
        check(no6 + ' stays void' in q and 'nothing is billed' in q, 'the question says %s stays void and nothing is billed %s' % (no6, tag), q[:300])
        kb = pg.locator('#qmodal [data-act="q-cancel"]')
        check(kb.count() and kb.inner_text().strip() == 'Keep the copy', 'it offers "Keep the copy" ' + tag, kb.inner_text() if kb.count() else '')
        check(noscroll(pg), 'no sideways scroll ' + tag)
        for b in pg.locator('#qmodal button:visible').all():
            bb = b.bounding_box(); check(bb and bb['height'] >= 44, 'question button tap height %s %s' % (b.inner_text()[:20], tag))
        pg.screenshot(path=os.path.join(OUT, 'c12-%d-%s.png' % (W, sch)))
        kb.click(); pg.wait_for_timeout(300)
        check(inv(pg, cid) is not None and pg.locator('[data-act="bil-deldraft"]:visible').count() == 1, 'Keep the copy: the copy stays open ' + tag)
        pg.locator('[data-act="bil-deldraft"]:visible').first.click(); pg.wait_for_timeout(300); pg.locator('#qmok').click(); pg.wait_for_timeout(400)
        check(inv(pg, cid) is None and inv(pg, 'iv6')['void'], 'Delete the copy: removed, the original stays void ' + tag)
        # a plain draft keeps the plain question
        open_inv(pg, 'iv7'); pg.locator('[data-act="bil-deldraft"]:visible').first.click(); pg.wait_for_timeout(300)
        check('stays void' not in pg.locator('#qmodal').inner_text() and pg.locator('#qmodal [data-act="q-cancel"]').inner_text().strip() != 'Keep the copy', 'a plain draft: the usual question ' + tag)
        pg.locator('#qmodal [data-act="q-cancel"]').click()
        check(not pg.errs, 'no page errors ' + tag, pg.errs)
        pg.context.close()

    # ================= C13 =================
    section('C13 Home "Customers owe us" = "Clients owe us"')
    s = clone(); d = json.loads(json.dumps([q for q in s['billing']['invoices'] if q['id'] == 'iv6'][0]))
    d.update({'id': 'iv0g', 'no': d['no'][:-4] + '0098', 'gstRate': 0, 'lines': [{'d': 'GST-free item', 'q': 1, 'p': 1000, 'src': None}]}); s['billing']['invoices'].append(d)
    VH = write('c13.html', s)
    for W, sch in ((1300, 'light'), (390, 'dark')):
        tag = '%d %s' % (W, sch)
        pg = page(br, VH + '#home', w=W, scheme=sch)
        hv = pg.evaluate("(()=>{const t=[...document.querySelectorAll('#v-home .tile')].find(e=>/Customers owe us/.test(e.innerText));return t?t.querySelector('.v').innerText:''})()")
        pg.evaluate("location.hash='#billing'"); pg.wait_for_timeout(600)
        sv = pg.locator('#bnav-cli-v').inner_text() if pg.locator('#bnav-cli-v').count() else ''
        num = lambda t: float(t.replace('$', '').replace(',', '') or 'nan')
        check(hv and sv and round(num(sv)) == num(hv), 'Home %s = strip %s (rounded to dollars) %s' % (hv, sv, tag))
        check(not pg.errs, 'no page errors ' + tag, pg.errs)
        pg.context.close()

    # ================= C16 =================
    section('C16 invoice PDFs on Drive come from the saved copy, and a saved payment makes a new PDF')
    pg = page(br, V0 + '#billing', drive=True)
    pg.evaluate('window.__pubFail=true')   # the team save does not work: the payment stays unsaved
    pay(pg, 'iv2', '500'); pg.wait_for_timeout(3000)
    check(not any(q['payments'] for q in store_of(H)['billing']['invoices'] if q['id'] == 'iv2') and pg.evaluate("!JSON.parse(window.__sync?window.__sync.pristine():'{}').billing||!JSON.parse(window.__sync.pristine()).billing.invoices.find(v=>v.id==='iv2').payments.length"), 'the $500 payment is not in the team copy')
    open_inv(pg, 'iv6'); pg.locator('[data-act="bil-send"]:visible').first.click(); pg.wait_for_timeout(400)
    if pg.locator('[data-act="bil-sndgo"]').count(): pg.locator('[data-act="bil-sndgo"]').click()
    pg.wait_for_timeout(800); wait_ia(pg)
    no2 = inv(pg, 'iv2')['no']
    f2 = pg.evaluate("n=>window.__drive.filter(f=>f.title.startsWith(n+' ')).map(f=>({t:f.title,b:atob(f.b64)}))", no2)
    check(len(f2) >= 1, 'the email send backed up the PDFs (%d for %s)' % (len(f2), no2), [x['t'] for x in f2])
    check(f2 and all('Paid to date' not in x['b'] for x in f2), "the PDF of %s does not show the unsaved $500 payment" % no2)
    pg.evaluate('window.__pubFail=false'); save(pg); wait_ia(pg, 45000)
    f2 = pg.evaluate("n=>window.__drive.filter(f=>f.title.startsWith(n+' ')).map(f=>({t:f.title,b:atob(f.b64)}))", no2)
    check(any('Paid to date' in x['b'] and '(paid $500.00)' in x['t'] for x in f2), 'after Save for team: a new PDF "%s … (paid $500.00).pdf" with the payment' % no2, [x['t'] for x in f2])
    check(len([x for x in f2 if 'Paid to date' not in x['b']]) == 1, 'the earlier PDF is kept (never deleted)', [x['t'] for x in f2])
    no6 = inv(pg, 'iv6')['no']
    check(pg.evaluate("n=>window.__drive.filter(f=>f.title.startsWith(n+' ')).length", no6) == 1, 'an invoice that did not change gets no second PDF')
    check(not pg.errs, 'no page errors', pg.errs)
    pg.context.close()
    br.close()

print('\nALL PASSED' if not F else '\n%d FAILED' % F)
sys.exit(1 if F else 0)
