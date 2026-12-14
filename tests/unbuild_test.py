"""Stop building a build option, and the Job budget line filter not getting stuck (Longmoor budget in the test data)."""
import os,sys
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP=os.path.abspath(sys.argv[1] if len(sys.argv)>1 else os.path.join(ROOT,'out','ALL-test.html'))
INIT=open('/home/claude/elite-repo/tests/mock_init.js').read()
ok=0;bad=[]
def ck(c,n):
    global ok
    if c: ok+=1
    else: bad.append(n)
with sync_playwright() as p:
  b=p.chromium.launch();errs=[]
  for w in (1300,390):
    pg=b.new_page(viewport={'width':w,'height':900});pg.on('pageerror',lambda e:errs.append(str(e)));pg.add_init_script(INIT)
    pg.goto('file://'+APP+'#budget');pg.wait_for_timeout(900)
    S=lambda js:pg.evaluate(js)
    # pick a filter on the budget with invoices, then switch to the budget with build options
    S("document.querySelector('[data-act=b-flt][data-f=over]').click()");pg.wait_for_timeout(200)
    ck(S("window.__fxb.flt()")=='over',f'{w} filter set')
    pg.select_option('#bsel','b-long');pg.wait_for_timeout(500)
    S("document.querySelectorAll('.modal:not([hidden]) button').forEach(x=>{if(/discard|continue|switch/i.test(x.textContent))x.click()})");pg.wait_for_timeout(300)
    ck(S("window.__co.store().curBudget")=='b-long',f'{w} on Longmoor')
    # build Bungalow
    S("document.querySelector('[data-act=b-ds-toggle]')&&document.querySelector('[data-act=b-ds-toggle]').getAttribute('aria-expanded')==='false'&&document.querySelector('[data-act=b-ds-toggle]').click()");pg.wait_for_timeout(200)
    S("document.querySelector('.dcard [data-act=b-ds-build]').click()");pg.wait_for_timeout(300)
    S("document.querySelector('#qmok')&&!document.querySelector('#qmodal').hidden&&document.querySelector('#qmok').click()");pg.wait_for_timeout(500)
    ck(S("!!window.__co.store().budgets.find(x=>x.id==='b-long').built"),f'{w} built')
    rows=S("document.querySelectorAll('#v-budget .btable tr.cat').length");ck(rows>0 and not S("document.body.innerText.includes('No lines match this filter')"),f'{w} lines show after building (categories {rows})')
    ck(S("window.__fxb.flt()")=='',f'{w} filter reset on the new budget')
    ck(pg.locator('.dcard [data-act=b-ds-edit]').count()==0,f'{w} no Edit on any option while one is built')
    ck(pg.locator('.dcard [data-act=b-ds-build]').count()==2 and 'Switch to this option' in pg.inner_text('.dcard [data-act=b-ds-build] >> nth=0'),f'{w} others offer Switch to this option')
    pg.click('[data-act=b-ds-golines]');pg.wait_for_timeout(600);ck(S("document.activeElement.textContent.trim()")=='Items',f'{w} Go to budget lines focuses Items')
    btn=pg.locator('[data-act=b-ds-unbuild]');ck(btn.count()==1,f'{w} Stop building shown on the built option')
    ck(btn.bounding_box()['height']>=44,f'{w} Stop building tap 44')
    btn.click();pg.wait_for_timeout(200);ck(pg.locator('#qmodal').is_visible() and 'Stop building' in pg.inner_text('#qmt'),f'{w} asks first')
    pg.click('#qmok');pg.wait_for_timeout(400)
    bd=S("(()=>{const b=window.__co.store().budgets.find(x=>x.id==='b-long');const L=b.versions[b.versions.length-1];return [b.built||null,b.versions.length,L.items.reduce((t,i)=>t+(+i.amt||0),0),L.design||null]})()")
    ck(bd[0] is None and bd[2]==0 and bd[3] is None,f'{w} back to nothing picked {bd}')
    ck(pg.locator('.dcard [data-act=b-ds-build]').count()==3 and pg.locator('.dcard [data-act=b-ds-edit]').count()==3,f'{w} all 3 options can be edited and built again')
    ck(S("window.__co.isDirty()"),f'{w} unsaved change (Discard can undo)')
    # with invoices it refuses
    pg.goto('file://'+APP+'#budget');pg.wait_for_timeout(800)
    S("(()=>{const s=window.__co.store(),b=s.budgets.find(x=>x.id==='b-karan');b.designs=[{id:'dX',name:'Test',items:[]}];b.built='dX';})()")
    S("window.__fxb.render()");pg.wait_for_timeout(300)
    if pg.locator('[data-act=b-ds-toggle][aria-expanded=false]').count(): pg.click('[data-act=b-ds-toggle]');pg.wait_for_timeout(200)
    if pg.locator('[data-act=b-ds-unbuild]').count():
      pg.click('[data-act=b-ds-unbuild]');pg.wait_for_timeout(300);ck(pg.locator('#qmodal').is_visible() and 'Can' in pg.inner_text('#qmt') and S("window.__co.store().budgets.find(x=>x.id==='b-karan').built")=='dX',f'{w} refuses when invoices exist')
    ck(not S("document.documentElement.scrollWidth>innerWidth"),f'{w} no sideways scroll')
    pg.close()
  ck(not errs,'no page errors '+str(errs[:2]));b.close()
print(ok,'passed',len(bad),'failed');[print('FAIL',x) for x in bad]
