"""Upgrades on build option lines before building (Longmoor Budget b-long in the test data).
usage: python3 tests/fixup_test.py [out/ALL-test.html] [--shots DIR]"""
import os, sys, json, re
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = [a for a in sys.argv[1:]]
SHOTS = None
if '--shots' in args:
    k = args.index('--shots'); SHOTS = args[k + 1]; del args[k:k + 2]; os.makedirs(SHOTS, exist_ok=True)
APP = os.path.abspath(args[0] if args else os.path.join(ROOT, 'out', 'ALL-test.html'))
INIT = open('/home/claude/elite-repo/tests/mock_init.js').read()
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1
    else: bad.append(n); print('FAIL', n)
def money0(x): return '$' + format(round(x), ',')
def money2(x): return '$' + format(x, ',.2f')
UPNAME = 'Feature <b>wall</b> & "trim"'

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, dark=False):
        pg = br.new_page(viewport={'width': w, 'height': 1000}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT + (";try{localStorage.setItem('ec-theme','dark')}catch(e){}" if dark else ''))
        pg.goto('file://' + APP + '#budget'); pg.wait_for_timeout(900)
        pg.select_option('#bsel', 'b-long'); pg.wait_for_timeout(500)
        pg.evaluate("document.querySelectorAll('.modal:not([hidden]) button').forEach(x=>{if(/discard|continue|switch/i.test(x.textContent))x.click()})"); pg.wait_for_timeout(300)
        if pg.locator('[data-act=b-ds-toggle][aria-expanded=false]').count(): pg.click('[data-act=b-ds-toggle]'); pg.wait_for_timeout(200)
        return pg
    S = lambda pg, js: pg.evaluate("(()=>{const F=window.__fxu,st=F.store(),b=st.budgets.find(x=>x.id==='b-long'),D=n=>b.designs.find(x=>x.name===n);return eval(" + json.dumps(js) + ");})()")
    def open_editor(pg, name='Bungalow'):
        pg.evaluate("n=>[...document.querySelectorAll('.dcard')].find(c=>c.querySelector('.dinfo b').textContent===n).querySelector('[data-act=b-ds-edit]').click()", name); pg.wait_for_timeout(300)
    def irow(pg): return pg.locator('.ded tr.fxu-li').filter(has=pg.locator('select option[selected]:text-is("Interior design")')).first
    def add_up(pg, name=UPNAME, amt='4500'):
        irow(pg).locator('[data-act=b-ups]').click(); pg.wait_for_timeout(200)
        pg.locator('.ded .fxu-uprow [data-act=b-upadd]').first.click(); pg.wait_for_timeout(200)
        f = pg.locator('.ded .fxu-uprow input[data-up$=":name"]').last; f.fill(name); f.press('Tab'); pg.wait_for_timeout(200)
        f = pg.locator('.ded .fxu-uprow input[data-up$=":amt"]').last; f.fill(amt); f.press('Tab'); pg.wait_for_timeout(200)
        pg.locator('.ded .fxu-uprow [data-act=b-upyn][data-v="1"]').last.click(); pg.wait_for_timeout(300)
    def shot(pg, name):
        if SHOTS: pg.screenshot(path=os.path.join(SHOTS, name + '.png'))

    for w, dark in ((1300, False), (390, False), (1300, True), (390, True), (768, False), (375, True)):
        tag = f'{w}{"-dark" if dark else ""}'
        pg = page(w, dark)
        T0 = S(pg, "F.vTotal(D('Bungalow'))"); sell = S(pg, "+D('Bungalow').sell||0"); lot = S(pg, "+D('Bungalow').lot||0")
        open_editor(pg)
        ck(pg.locator('.ded th:text-is("Upgrades")').count() == 1 or w <= 640, f'{tag} editor has an Upgrades column')
        chip = irow(pg).locator('[data-act=b-ups]')
        ck(chip.count() == 1 and '+ Upgrade' in chip.inner_text() and chip.get_attribute('aria-label') == 'Add an upgrade to Interior design', f'{tag} "+ Upgrade" on the line, same as the budget')
        ck(chip.bounding_box()['height'] >= 44, f'{tag} + Upgrade tap 44')
        ck(pg.locator('.ded tr.fxu-li [data-act=b-ups]').count() == S(pg, "D('Bungalow').items.length"), f'{tag} every option line has the upgrade control')
        add_up(pg)
        ups = S(pg, "D('Bungalow').items.find(i=>i.name==='Interior design').ups")
        ck(len(ups) == 1 and set(ups[0].keys()) == {'id', 'name', 'amt', 'yes', 'by', 'status', 'note'} and ups[0]['name'] == UPNAME and ups[0]['amt'] == 4500 and ups[0]['yes'] is True and ups[0]['status'] == 'Approved', f'{tag} upgrade saved on the option line with the budget shape {ups}')
        T1 = S(pg, "F.vTotal(D('Bungalow'))")
        ck(abs(T1 - T0 - 4500) < 0.01, f'{tag} option total includes the Yes upgrade {T0} -> {T1}')
        box = pg.locator('.ded .fxu-uprow .upbox')
        ck(box.locator('b b').count() == 0 and 'Feature <b>wall</b>' not in box.inner_html().replace('&lt;', '<') or box.locator('b b').count() == 0, f'{tag} upgrade name escaped')
        ck(pg.locator('.ded .fxu-uprow input[data-up$=":name"]').input_value() == UPNAME, f'{tag} name shown as typed')
        ck('Saved in build option Bungalow' in box.inner_text() and 'Add to total' in box.inner_html() and 'Extra price' in box.inner_html(), f'{tag} same panel wording as the budget')
        lt = irow(pg).locator('td.fxu-lt').inner_text()
        ck('$13,500.00' in lt and '$9,000 + $4,500' in lt, f'{tag} line total shows base + upgrade: {lt!r}')
        card = pg.evaluate("[...document.querySelectorAll('.dcard')].find(c=>c.querySelector('.dinfo b').textContent==='Bungalow').innerText")
        ck(money0(T1) in card, f'{tag} card total updated {money0(T1)}')
        ck(money0(sell - lot - T1) in card, f'{tag} card gross return uses the new total')
        ab, base, rate = S(pg, "[+D('Bungalow').above||0,+D('Bungalow').base||0,+D('Bungalow').rate||0]")
        if ab: ck(money0((T1 - base * rate) / ab) in card, f'{tag} per sq ft uses the new total')
        ed = pg.inner_text('.ded .calc'); ck(('this option ' + money0(T1)) in ed, f'{tag} editor header line uses the new total: {ed!r}')
        ck(money2(T1) in pg.inner_text('.ded tfoot'), f'{tag} editor Total row')
        cmp = pg.inner_text('.cmptab tfoot') if w > 640 else pg.inner_text('.cmpm')
        ck(money0(T1) in cmp, f'{tag} compare table total updated')
        ck(not pg.evaluate("document.documentElement.scrollWidth>innerWidth"), f'{tag} no sideways scroll with the upgrade open')
        r = pg.evaluate("(()=>{const b=document.querySelector('.ded .fxu-uprow .upbox').getBoundingClientRect(),t=document.querySelector('.ded').getBoundingClientRect(),x=document.querySelector('.ded .fxu-uprow [data-act=b-uprm]').getBoundingClientRect();return [b.right<=t.right+1,x.right<=t.right+1,x.height]})()")
        ck(r[0] and r[1] and r[2] >= 40, f'{tag} upgrade row fits inside the editor {r}')
        pg.evaluate("document.querySelector('.ded .fxu-uprow').scrollIntoView({block:'center'})"); pg.wait_for_timeout(100)
        shot(pg, f'1-editor-upgrade-{tag}')
        # No -> not counted, Yes -> counted again
        pg.locator('.ded .fxu-uprow [data-act=b-upyn][data-v="0"]').click(); pg.wait_for_timeout(200)
        ck(abs(S(pg, "F.vTotal(D('Bungalow'))") - T0) < 0.01, f'{tag} No: upgrade not in the total')
        pg.locator('.ded .fxu-uprow [data-act=b-upyn][data-v="1"]').click(); pg.wait_for_timeout(200)
        if w > 640:
            pg.evaluate("document.querySelector('.cmptab').scrollIntoView({block:'center'})"); pg.wait_for_timeout(100); shot(pg, f'2-compare-{tag}')
        # See what changed
        ch = S(pg, "F.diffStores(F.pristine(),st).list.map(x=>x.t)")
        ck(any(t.startswith('Build option Bungalow: upgrade “' + UPNAME + '” added on Interior design, +$4,500.00 (Yes)') for t in ch), f'{tag} See what changed: added {ch}')
        if w == 1300 and not dark:
            pg.click('text=See what changed'); pg.wait_for_timeout(300)
            body = pg.inner_text('body'); ck('Build option Bungalow: upgrade' in body, f'{tag} See what changed window lists the upgrade')
            shot(pg, f'3-see-what-changed-{tag}')
            pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
            ch2 = S(pg, "(()=>{const A=structuredClone(st),B=structuredClone(st);const u=B.budgets.find(x=>x.id==='b-long').designs.find(x=>x.name==='Bungalow').items.find(i=>i.name==='Interior design').ups[0];u.amt=5000;u.yes=false;const c=F.diffStores(A,B).list.map(x=>x.t);const C=structuredClone(B);delete C.budgets.find(x=>x.id==='b-long').designs.find(x=>x.name==='Bungalow').items.find(i=>i.name==='Interior design').ups;return [c,F.diffStores(B,C).list.map(x=>x.t)]})()")
            ck(any('Build option Bungalow: upgrade “' + UPNAME + '” changed on Interior design: price $4,500.00 → $5,000.00, Yes → No' in t for t in ch2[0]), f'changed wording {ch2[0]}')
            ck(any('Build option Bungalow: upgrade “' + UPNAME + '” removed from Interior design, was +$5,000.00' in t for t in ch2[1]), f'removed wording {ch2[1]}')
            # backup sheet Designs tab: totals include Yes upgrades (same as the app)
            sh = S(pg, "(()=>{const r=F.buildSheets(st,window.__dbg.calc,'test','now',[{sheetId:0,title:'Read me'},{sheetId:11,title:'Designs'}],{budget:'b-long'});const d=r.perTab.find(x=>x.title==='Designs');const h=d.values.find(r=>r[0]==='Item'),k=h.findIndex(x=>String(x).startsWith('Bungalow'));return {tot:d.values.find(r=>r[0]==='Total budget')[k],line:d.values.find(r=>String(r[0]).trim()==='Interior design')[k],del:r.structure.filter(x=>x.deleteSheet).length+r.finalize.filter(x=>x.deleteSheet).length}})()")
            ck(abs(sh['tot'] - T1) < 0.01 and abs(sh['line'] - 13500) < 0.01 and sh['del'] == 0, f'Designs sheet tab total and line include the upgrade {sh}')
            # Home: "choose a build option" range uses the same totals
            hm = S(pg, "F.hmTodo().filter(x=>x.pill==='Decide'&&x.bud==='b-long').map(x=>x.d)")
            tots = S(pg, "b.designs.map(F.vTotal)")
            ck(hm and money0(min(tots)) in hm[0] and money0(max(tots)) in hm[0], f'Home card range uses option totals with upgrades {hm} {tots}')
            # Add build option: copy of Bungalow keeps the upgrade (new ids, same total)
            pg.click('[data-act=b-ds-addopen]'); pg.wait_for_timeout(200)
            pg.fill('#dn-name', 'Bungalow B'); pg.select_option('#dn-src', S(pg, "D('Bungalow').id")); pg.click('[data-act=b-ds-add]'); pg.wait_for_timeout(300)
            cp = S(pg, "[F.vTotal(D('Bungalow B')),D('Bungalow B').items.find(i=>i.name==='Interior design').ups,D('Bungalow B').items.find(i=>i.name==='Interior design').amt,D('Bungalow').items.find(i=>i.name==='Interior design').ups[0].id]")
            ck(abs(cp[0] - T1) < 0.01 and len(cp[1]) == 1 and cp[1][0]['name'] == UPNAME and cp[1][0]['id'] != cp[3] and cp[2] == 9000, f'copy of a build option carries upgrades with new ids {cp}')
            S(pg, "(b.designs=b.designs.filter(x=>x.name!=='Bungalow B'),F.render())")
        # Build it
        pg.evaluate("[...document.querySelectorAll('.dcard')].find(c=>c.querySelector('.dinfo b').textContent==='Bungalow').querySelector('[data-act=b-ds-build]').click()"); pg.wait_for_timeout(300)
        ck(money0(T1) in pg.inner_text('#qmodal'), f'{tag} build question shows the total with upgrades')
        pg.click('#qmok'); pg.wait_for_timeout(500)
        bl = S(pg, "(()=>{const L=b.versions[b.versions.length-1];return {built:b.built===D('Bungalow').id,tot:F.vTotal(L),ups:L.items.find(i=>i.name==='Interior design').ups,oid:D('Bungalow').items.find(i=>i.name==='Interior design').ups[0].id}})()")
        ck(bl['built'], f'{tag} built')
        ck(bl['ups'] and len(bl['ups']) == 1 and bl['ups'][0]['name'] == UPNAME and bl['ups'][0]['amt'] == 4500 and bl['ups'][0]['yes'] and bl['ups'][0]['id'] != bl['oid'], f'{tag} budget line has the same upgrade (new id) {bl["ups"]}')
        ck(abs(bl['tot'] - T1) < 0.01, f'{tag} budget total equals the option total {bl["tot"]} {T1}')
        tiles = pg.inner_text('#v-budget .tiles'); ck(money0(T1) in tiles or money2(T1) in tiles, f'{tag} Budget total tile shows {money0(T1)}')
        brow = pg.locator('#v-budget .btable tr.bitem').filter(has=pg.locator('select option[selected]:text-is("Interior design")')).first
        bchip = brow.locator('[data-act=b-ups]')
        # gtab: the chip reads "N upgrade(s)"; the +$ amount shows under the line total ("incl. +$4,500 upgrades")
        ck(bchip.count() == 1 and 'upgrade' in bchip.inner_text() and '+$4,500' in brow.locator('td.c-lt').inner_text(), f'{tag} budget line shows the upgrade chip')
        bchip.click(); pg.wait_for_timeout(300)
        ck(pg.locator('#v-budget .btable tr.uprow input[data-up$=":name"]').first.input_value() == UPNAME, f'{tag} budget upgrade panel shows the upgrade')
        pg.evaluate("document.querySelector('#v-budget .btable tr.uprow').scrollIntoView({block:'center'})"); pg.wait_for_timeout(100)
        shot(pg, f'4-built-budget-line-{tag}')
        ck(not pg.evaluate("document.documentElement.scrollWidth>innerWidth"), f'{tag} no sideways scroll after building')
        # Stop building still allowed (the upgrade came from the option and stays on it)
        if w == 1300 and not dark:
            un = pg.locator('[data-act=b-ds-unbuild]')
            if un.count():
                un.click(); pg.wait_for_timeout(200); ck(pg.locator('#qmodal').is_visible(), 'Stop building asks (not blocked by the option upgrade)')
                ck(S(pg, "b.versions[b.versions.length-1].items.find(i=>i.name==='Interior design').ups.length") == 1, 'upgrade still on the line until confirmed')
                pg.click('#qmok'); pg.wait_for_timeout(300)
                r = S(pg, "[b.built||null,(b.versions[b.versions.length-1].items.find(i=>i.name==='Interior design').ups||[]).length,D('Bungalow').items.find(i=>i.name==='Interior design').ups.length]")
                ck(r[0] is None and r[1] == 0 and r[2] == 1, f'stopped: budget line cleared, option keeps its upgrade {r}')
                # an upgrade added on the budget itself still blocks stopping
                pg.evaluate("[...document.querySelectorAll('.dcard')].find(c=>c.querySelector('.dinfo b').textContent==='Bungalow').querySelector('[data-act=b-ds-build]').click()"); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(400)
                S(pg, "(b.versions[b.versions.length-1].items.find(i=>i.name==='Framing').ups=[{id:'zz1',name:'Extra beam',amt:900,yes:true,by:'Builder',status:'Approved',note:''}],F.render())")
                pg.click('[data-act=b-ds-unbuild]'); pg.wait_for_timeout(200)
                ck('Can' in pg.inner_text('#qmt') and S(pg, "!!b.built"), 'an upgrade added on the budget still blocks Stop building')
                # switching to another option keeps both: the option's upgrades and the carried budget ones, no doubles
                S(pg, "(()=>{const o=D('Two storey')||b.designs.find(x=>x.name!=='Bungalow');const it=o.items.find(i=>i.name==='Framing');it.ups=[{id:'o1',name:'Extra beam',amt:900,yes:true,by:'Builder',status:'Approved',note:''},{id:'o2',name:'Steel post',amt:300,yes:true,by:'Builder',status:'Quoted',note:''}];F.render()})()")
                oname = S(pg, "(D('Two storey')||b.designs.find(x=>x.name!=='Bungalow')).name")
                pg.evaluate("n=>[...document.querySelectorAll('.dcard')].find(c=>c.querySelector('.dinfo b').textContent===n).querySelector('[data-act=b-ds-build]').click()", oname); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(400)
                fu = S(pg, "b.versions[b.versions.length-1].items.find(i=>i.name==='Framing').ups.map(u=>u.name+':'+u.amt+':'+u.id)")
                ck(len(fu) == 2 and any(x.startswith('Extra beam:900:zz1') for x in fu) and any(x.startswith('Steel post:300') for x in fu), f'switch merges option and carried upgrades without doubles {fu}')
        pg.close()
    # data stays additive: the other budget and the other options are unchanged
    pg = page(1300)
    a = pg.evaluate("JSON.stringify(window.__fxu.pristine().budgets.find(x=>x.id==='b-karan'))") == pg.evaluate("JSON.stringify(window.__fxu.store().budgets.find(x=>x.id==='b-karan'))")
    ck(a, 'other budget untouched on load')
    open_editor(pg); add_up(pg, 'Plain', '100')
    keys = S(pg, "(()=>{const o=F.pristine().budgets.find(x=>x.id==='b-long').designs.find(x=>x.name==='Bungalow').items.find(i=>i.name==='Interior design'),n=D('Bungalow').items.find(i=>i.name==='Interior design');return [Object.keys(o),Object.keys(n)]})()")
    ck(all(k in keys[1] for k in keys[0]) and set(keys[1]) - set(keys[0]) == {'ups'}, f'only "ups" is added to the option line {keys}')
    pg.close()
    ck(not errs, 'no page errors ' + str(errs[:3])); br.close()
print(ok, 'passed', len(bad), 'failed'); [print('FAIL', x) for x in bad]
sys.exit(1 if bad else 0)
