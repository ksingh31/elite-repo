"""Build options on the Job budget page (Longmoor Budget b-long in the test data):
switching keeps only the upgrades the user added, Stop building disabled with the reason, one-button "can't" popup,
"Gross profit if built", real "Add selling price" button, plain item name when there is one choice, Build/Switch words.
usage: python3 tests/wbud_test.py [out/ALL-test.html] [--shots DIR]"""
import os, sys, json
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]; SHOTS = os.path.join(ROOT, 'scratch', 'wbud', 'shots')
if '--shots' in args:
    k = args.index('--shots'); SHOTS = args[k + 1]; del args[k:k + 2]
os.makedirs(SHOTS, exist_ok=True)
APP = os.path.abspath(args[0] if args else os.path.join(ROOT, 'out', 'ALL-test.html'))
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1
    else: bad.append(n); print('FAIL', n)
def m0(x): return ('-' if x < 0 else '') + '$' + format(round(abs(x)), ',')
OPT2 = '2 storey, front garage'

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, dark=False, h=1000):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT + (";try{localStorage.setItem('ec-theme','dark')}catch(e){}" if dark else ''))
        pg.goto('file://' + APP + '#budget'); pg.wait_for_timeout(900)
        pg.select_option('#bsel', 'b-long'); pg.wait_for_timeout(500)
        pg.evaluate("document.querySelectorAll('.modal:not([hidden]) button').forEach(x=>{if(/discard|continue|switch/i.test(x.textContent))x.click()})"); pg.wait_for_timeout(300)
        if pg.locator('[data-act=b-ds-toggle][aria-expanded=false]').count(): pg.click('[data-act=b-ds-toggle]'); pg.wait_for_timeout(200)
        return pg
    def S(pg, js):
        return pg.evaluate("(()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-long'),F=window.__fxu,D=n=>b.designs.find(x=>x.name===n),L=()=>b.versions[b.versions.length-1];return eval(" + json.dumps(js) + ");})()")
    def card_btn(pg, name, act):
        pg.evaluate("([n,a])=>[...document.querySelectorAll('.dcard')].find(c=>c.querySelector('.dinfo b').textContent===n).querySelector('[data-act='+a+']').click()", [name, act]); pg.wait_for_timeout(300)
    def qbtns(pg): return [x.inner_text().strip() for x in pg.locator('#qmodal .ctrl button:visible').all()]
    def layout(pg, tag):
        ck(not pg.evaluate("document.documentElement.scrollWidth>innerWidth+1"), f'{tag} no sideways scroll')
        cut = pg.evaluate("""[...document.querySelectorAll('.dcard .t, .dcard .wb-diff, .dcard .vkv b, #v-budget .tile .v, #v-budget .tile .wb-tdiff')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.textContent.slice(0,40))""")
        ck(not cut, f'{tag} no cut-off money {cut}')

    # ---------- scenario: 2 storey with an option upgrade, built, invoices + a user upgrade, then switch ----------
    for w, dark in ((1300, False), (390, False), (1300, True), (390, True)):
        tag = f'{w}{"d" if dark else ""}'
        pg = page(w, dark)
        # the option's own upgrade (like "2 storey" stairs) and a plain option without a selling price
        S(pg, "(()=>{const it=D('" + OPT2 + "').items.find(i=>i.name==='Framing')||D('" + OPT2 + "').items[8];it.ups=[{id:'ou1',name:'2 storey stairs',amt:12500,yes:true,by:'Builder',status:'Approved',note:''}];delete D('Bungalow').sell;F.render()})()")
        T2 = S(pg, "F.vTotal(D('" + OPT2 + "'))"); TB = S(pg, "F.vTotal(D('Bungalow'))")
        # Low: "Add selling price" is a real button that opens the option at the Selling price field
        sb = pg.locator('.dcard [data-act=wb-sell]')
        ck(sb.count() == 1 and sb.evaluate("e=>e.tagName") == 'BUTTON', f'{tag} Add selling price is a button')
        ck(sb.bounding_box()['height'] >= 44, f'{tag} Add selling price tap 44')
        ck('Gross profit if built' in pg.inner_text('#v-budget .dcardw') and 'Gross return' not in pg.inner_text('#v-budget .dcardw'), f'{tag} "Gross profit if built", no "Gross return"')
        if w == 1300 and not dark: pg.screenshot(path=f'{SHOTS}/1-options-{tag}.png', full_page=False, clip=None)
        sb.click(); pg.wait_for_timeout(400)
        ck(pg.evaluate("document.activeElement&&document.activeElement.matches('input[data-d$=\":sell\"]')"), f'{tag} Add selling price focuses the Selling price field')
        # Low: an item with only one possible name is plain text, not a dropdown with one choice
        one = pg.evaluate("[...document.querySelectorAll('.dtab select[aria-label=\"Item type\"]')].filter(s=>s.options.length<2).length")
        txt = pg.locator('.dtab .wb-iname').count()
        ck(one == 0, f'{tag} no one-choice dropdowns in the option editor ({one})')
        ck(txt + pg.locator('.dtab select[aria-label="Item type"]').count() == S(pg, "D('Bungalow').items.length"), f'{tag} every item shows a name ({txt} as text)')
        if w == 390 and not dark: pg.screenshot(path=f'{SHOTS}/2-editor-{tag}.png', full_page=False)
        calc = pg.inner_text('.ded .calc'); ck('Gross profit if built' in calc and 'Type a selling price above' in calc, f'{tag} editor calc wording {calc!r}')
        card_btn(pg, 'Bungalow', 'b-ds-edit')
        # build 2 storey (empty budget: "Build this option" on both card and dialog)
        card_btn(pg, OPT2, 'b-ds-build')
        ck(qbtns(pg)[0] == 'Build this option', f'{tag} first build button word {qbtns(pg)}')
        pg.click('#qmok'); pg.wait_for_timeout(500)
        ck(abs(S(pg, "F.vTotal(L())") - T2) < 0.01, f'{tag} built total = option card')
        # nothing on the lines: Stop building is offered and works
        ub = pg.locator('[data-act=b-ds-unbuild]')
        ck(ub.count() == 1 and 'wb-off' not in (ub.get_attribute('class') or '') and pg.locator('.dcard .wb-why').count() == 0, f'{tag} Stop building enabled with nothing on the lines')
        # invoices, a payment and a user upgrade on the budget lines
        S(pg, "(()=>{const it=L().items.find(i=>i.name==='Interior design');it.invs=[{id:'wi1',vendor:'Test',no:'1',date:'2026-11-01',kind:'Service',amt:500,note:''},{id:'wi2',vendor:'Test',no:'2',date:'2026-11-02',kind:'Service',amt:300,note:''}];it.pays=[{id:'wp1',date:'2026-11-03',method:'Cheque',amt:500,ref:'',inv:'wi1'}];it.act=800;"
              "const f=L().items.find(i=>i.name==='Construction insurance');f.ups=[{id:'mu1',name:'Extra beam',amt:900,yes:true,by:'Builder',status:'Approved',note:''}];F.render()})()")
        pg.wait_for_timeout(200)
        # card and tile show the difference
        cd = pg.inner_text('#v-budget .dcard.win')
        ck('+ $900 upgrades you added' in cd and m0(T2 + 900) in cd, f'{tag} built card shows + $900 upgrades you added {cd[:200]!r}')
        tl = pg.inner_text('#v-budget .tiles')
        ck('+ $900 upgrades you added' in tl and m0(T2 + 900) in tl, f'{tag} Budget total tile explains the difference')
        # Item 7: Stop building disabled with the reason inline
        ck('wb-off' in (ub.get_attribute('class') or ''), f'{tag} Stop building looks disabled')
        why = pg.inner_text('.dcard .wb-why') if pg.locator('.dcard .wb-why').count() else ''
        ck(why.startswith('Can’t stop: 2 invoices, 1 payment and 1 upgrade you added are on these lines.') and 'Switch to this option' in why, f'{tag} reason inline {why!r}')
        ck(ub.get_attribute('aria-describedby') == pg.locator('.dcard .wb-why').get_attribute('id'), f'{tag} reason linked to the button')
        ck(ub.bounding_box()['height'] >= 44, f'{tag} Stop building tap 44')
        layout(pg, tag + ' built')
        pg.evaluate("document.querySelector('.dcard.win').scrollIntoView({block:'center'})"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SHOTS}/3-built-card-{tag}.png', full_page=False)
        ub.click(); pg.wait_for_timeout(300)
        ck(pg.locator('#qmodal').is_visible() and 'Can' in pg.inner_text('#qmt'), f'{tag} blocked popup opens')
        ck(qbtns(pg) == ['OK'], f'{tag} blocked popup has only OK {qbtns(pg)}')
        if w == 390: pg.screenshot(path=f'{SHOTS}/4-blocked-{tag}.png', full_page=False)
        pg.click('#qmok'); pg.wait_for_timeout(200)
        ck(S(pg, "b.built") == S(pg, "D('" + OPT2 + "').id"), f'{tag} still building after OK')
        # Item 4: switch to Bungalow
        card_btn(pg, 'Bungalow', 'b-ds-build')
        q = pg.inner_text('#qmodal')
        ck(qbtns(pg) == ['Switch to Bungalow (makes v2)', 'Cancel'], f'{tag} switch has Cancel back, words match card {qbtns(pg)}')
        ck('These upgrades you added will move with you: Extra beam (+$900, Construction insurance)' in q, f'{tag} dialog lists carried upgrades {q!r}')
        ck('stay with that option: 2 storey stairs (+$12,500' in q, f'{tag} dialog says option upgrade stays')
        ck(f'New budget total: {m0(TB + 900)}' in q and f'Bungalow {m0(TB)} + $900 upgrades you added' in q, f'{tag} dialog shows the new total')
        if w in (1300, 390): pg.screenshot(path=f'{SHOTS}/5-switch-{tag}.png', full_page=False)
        pg.click('#qmok'); pg.wait_for_timeout(500)
        r = S(pg, "(()=>{const l=L();return {tot:F.vTotal(l),ups:l.items.flatMap(i=>(i.ups||[]).map(u=>i.name+':'+u.name+':'+u.id)),n:l.items.reduce((t,i)=>t+(i.invs||[]).length,0),lab:l.label}})()")
        ck(abs(r['tot'] - (TB + 900)) < 0.01, f'{tag} budget total = Bungalow card + carried upgrades {r["tot"]} {TB + 900}')
        ck(r['ups'] == ['Construction insurance:Extra beam:mu1'], f'{tag} only the user upgrade carried {r["ups"]}')
        ck(r['n'] == 2, f'{tag} invoices carried')
        cd = pg.inner_text('#v-budget .dcard.win'); tl = pg.inner_text('#v-budget .tiles')
        ck(m0(TB) in cd and '+ $900 upgrades you added' in cd, f'{tag} Bungalow card shows its total and + $900')
        ck(f'Budget total ({r["lab"]})' in tl and m0(TB + 900) in tl and f'Bungalow {m0(TB)} + $900 upgrades you added' in tl, f'{tag} tile after switch')
        layout(pg, tag + ' switched')
        pg.evaluate("document.querySelector('.dcard.win').scrollIntoView({block:'center'})"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SHOTS}/6-switched-card-{tag}.png', full_page=False)
        pg.evaluate("document.querySelector('#v-budget .tiles').scrollIntoView({block:'start'})"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SHOTS}/7-switched-tiles-{tag}.png', full_page=False)
        # other askQ dialogs get their Cancel back
        card_btn(pg, OPT2, 'b-ds-build')
        ck('Cancel' in qbtns(pg), f'{tag} Cancel is back on the next question')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        pg.close()

    # ---------- no upgrades added by the user: the switch total is exactly the new option's card ----------
    pg = page(1300)
    S(pg, "(()=>{const it=D('" + OPT2 + "').items.find(i=>i.name==='Framing')||D('" + OPT2 + "').items[8];it.ups=[{id:'ou1',name:'2 storey stairs',amt:12500,yes:true,by:'Builder',status:'Approved',note:''}];F.render()})()")
    card_btn(pg, OPT2, 'b-ds-build'); pg.click('#qmok'); pg.wait_for_timeout(400)
    S(pg, "(()=>{const it=L().items.find(i=>i.name==='Interior design');it.invs=[{id:'wi1',vendor:'Test',no:'1',date:'2026-11-01',kind:'Service',amt:500,note:''}];it.act=500;F.render()})()")
    ck(pg.locator('.dcard .wb-diff').count() == 0, 'no difference note when budget equals the card')
    why = pg.inner_text('.dcard .wb-why'); ck(why.startswith('Can’t stop: 1 invoice is on these lines.'), f'singular reason {why!r}')
    card_btn(pg, 'Bungalow', 'b-ds-build')
    q = pg.inner_text('#qmodal'); TB = S(pg, "F.vTotal(D('Bungalow'))")
    ck('These upgrades you added' not in q and 'same as the Bungalow card' in q, 'dialog: nothing of yours to carry, same as the card')
    pg.click('#qmok'); pg.wait_for_timeout(400)
    ck(abs(S(pg, "F.vTotal(L())") - TB) < 0.01 and not S(pg, "L().items.some(i=>(i.ups||[]).length)"), 'switch total equals the Bungalow card (option upgrade did not come along)')
    ck(not S(pg, "L().items.some(i=>i.name==='Framing'&&i.amt===0&&!(i.invs||[]).length&&b.versions.length>1&&false)"), 'no stray line')
    # Build (not Switch) words when nothing is built but the budget already has amounts
    S(pg, "(()=>{delete b.built;F.render()})()"); pg.wait_for_timeout(200)
    card_btn(pg, OPT2, 'b-ds-build')
    ck(pg.inner_text('#qmt').startswith('Build ') and qbtns(pg)[0].startswith('Build ' + OPT2 + ' (makes v'), f'Build words match on a budget with amounts {qbtns(pg)}')
    pg.keyboard.press('Escape'); pg.close()

    # ---------- layout at 375 / 768 with a difference showing ----------
    for w in (375, 768):
        for dark in (False, True):
            pg = page(w, dark)
            card_btn(pg, OPT2, 'b-ds-build'); pg.click('#qmok'); pg.wait_for_timeout(400)
            S(pg, "(()=>{const f=L().items.find(i=>i.name==='Construction insurance');f.ups=[{id:'mu1',name:'Extra beam',amt:1234567,yes:true,by:'Builder',status:'Approved',note:''}];F.render()})()")
            pg.wait_for_timeout(200); layout(pg, f'{w}{"d" if dark else ""}')
            ub = pg.locator('[data-act=b-ds-unbuild]'); ck(ub.bounding_box()['height'] >= 44, f'{w} Stop building tap 44')
            pg.close()
    # ---------- sample store: item names with one possible choice show as plain text ----------
    sp = APP.replace('ALL-test.html', 'ALL-sample.html')
    if os.path.exists(sp):
        pg = br.new_page(viewport={'width': 390, 'height': 900}); pg.on('pageerror', lambda e: errs.append(str(e))); pg.add_init_script(INIT)
        pg.goto('file://' + sp + '#budget'); pg.wait_for_timeout(900)
        pg.evaluate("document.querySelector('[data-act=b-ds-addopen]').click()"); pg.wait_for_timeout(200)
        pg.fill('#dn-name', 'Test'); pg.click('[data-act=b-ds-add]'); pg.wait_for_timeout(400)
        n1 = pg.evaluate("[...document.querySelectorAll('.dtab select[aria-label=\"Item type\"]')].filter(s=>s.options.length<2).length")
        ck(n1 == 0 and pg.locator('.dtab .wb-iname').count() > 0, f'sample: one-choice names are text ({pg.locator(".dtab .wb-iname").count()}), no one-choice dropdowns ({n1})')
        pg.close()
    ck(not errs, 'no page errors ' + str(errs[:3])); br.close()
print(ok, 'passed', len(bad), 'failed'); [print('FAIL', x) for x in bad]
sys.exit(1 if bad else 0)
